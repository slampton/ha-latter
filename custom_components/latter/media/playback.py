"""Coordinator speaker listeners, speaker snapshot resolution, and active-speaker handoff."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import time
from typing import Any, Final

from homeassistant.const import (
    STATE_BUFFERING,
    STATE_IDLE,
    STATE_OFF,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, EventStateChangedData, State, callback
from homeassistant.helpers.event import async_track_state_change_event

from ..const import CONF_DEFAULT_SPEAKER, CONF_MUSIC_AUTO_OPEN, TRANSFER_HOLD_WINDOW_SECONDS
from ..hub_registry import (
    is_media_position_only_tick,
    is_volume_or_mute_changed,
    peek_domain_data,
)
from ..protocol_codec import parse_float
from .linking import (
    interpolate_speaker_position,
    resolve_ma_counterpart_entity,
)
from .lyrics import async_fetch_and_push_music_lyrics, build_lyrics_track_key
from .tts_queue import (
    async_execute_ma_queue_transfer,
    async_play_media_with_ma_fallback as async_play_media_with_ma_fallback,
    is_ephemeral_announcement_uri,
)
from .volume_control import resolve_volume_half_step_cap

_LOGGER = logging.getLogger(__name__)
_SPINUP_GUARD_S: Final[float] = 2.5
_MEDIA_POSITION_DRIFT_THRESHOLD_S: Final[float] = 2.5
_UNSET: Final = object()


@dataclass(slots=True)
class SpeakerMediaSnapshot:
    """Resolved live speaker state, Music Assistant counterpart attributes, and active track metadata."""

    state_obj: State | None
    ma_st: State | None
    ma_counterpart: str | None
    state: str
    attrs: dict[str, Any]
    m_attrs: dict[str, Any]
    title: str
    artist: str
    album: str
    duration: float
    position: float
    media_type: str
    is_local_flag: int


def resolve_speaker_media_snapshot(
    coordinator: Any,
    *,
    ma_counterpart: str | object | None = _UNSET,
) -> SpeakerMediaSnapshot:
    """Resolve live speaker state, counterpart attributes, and active track metadata without side effects."""
    hass = coordinator.hass
    active_spk = coordinator.media.active_speaker
    state_obj = hass.states.get(active_spk)
    resolved_ma = (
        resolve_ma_counterpart_entity(hass, active_spk)
        if ma_counterpart is _UNSET
        else (ma_counterpart if isinstance(ma_counterpart, str) else None)
    )
    ma_st = hass.states.get(resolved_ma) if resolved_ma and resolved_ma != active_spk else None
    if (state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)) and ma_st is not None:
        state_obj = ma_st

    is_local_flag = 1 if coordinator.is_local_speaker_entity(active_spk) else 0
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return SpeakerMediaSnapshot(
            None, ma_st, resolved_ma, "", {}, {}, "", "", "", 0.0, 0.0, "", is_local_flag
        )

    state = state_obj.state
    if (
        state in (STATE_IDLE, STATE_OFF)
        and ma_st is not None
        and ma_st.state in (STATE_PLAYING, STATE_PAUSED, STATE_BUFFERING)
    ):
        state = ma_st.state
    if state not in (STATE_PLAYING, STATE_PAUSED, STATE_IDLE, STATE_BUFFERING, STATE_OFF):
        state = STATE_IDLE

    attrs: dict[str, Any] = dict(state_obj.attributes)
    m_attrs: dict[str, Any] = dict(ma_st.attributes) if ma_st is not None else {}
    title = str(attrs.get("media_title") or "")
    artist = str(
        attrs.get("media_artist") or attrs.get("media_series_title") or attrs.get("media_album_artist") or ""
    )
    album = str(attrs.get("media_album_name") or "")
    duration = parse_float(attrs.get("media_duration"), 0.0)
    position = interpolate_speaker_position(state_obj)

    if not title and m_attrs.get("media_title"):
        title = str(m_attrs.get("media_title") or title)
        artist = str(
            m_attrs.get("media_artist")
            or m_attrs.get("media_series_title")
            or m_attrs.get("media_album_artist")
            or artist
        )
        album = str(m_attrs.get("media_album_name") or album)
    if duration <= 0 and m_attrs.get("media_duration"):
        duration = parse_float(m_attrs.get("media_duration"), duration)
    if position <= 0 and ma_st is not None:
        position = interpolate_speaker_position(ma_st) or position

    raw_type = str(attrs.get("media_content_type") or m_attrs.get("media_content_type") or "").lower()
    if not raw_type:
        media_type = ""
    elif "podcast" in raw_type:
        media_type = "podcast"
    elif "audiobook" in raw_type or "book" in raw_type:
        media_type = "audiobook"
    else:
        media_type = "music"

    return SpeakerMediaSnapshot(
        state_obj, ma_st, resolved_ma, state, attrs, m_attrs, title, artist, album, duration, position, media_type, is_local_flag
    )


@callback
def _sync_active_speaker_media_snapshot(coordinator: Any) -> None:
    snap = resolve_speaker_media_snapshot(coordinator)
    if (
        snap.state_obj is None
        or not snap.title
        or snap.state not in (STATE_PLAYING, STATE_PAUSED, STATE_BUFFERING)
    ):
        return
    local_cid = str(snap.attrs.get("media_content_id") or "")
    ma_cid = str(snap.m_attrs.get("media_content_id") or "")
    if is_ephemeral_announcement_uri(local_cid):
        return
    media = coordinator.media
    prev_track = (
        media.last_media_uri,
        media.last_media_title,
        media.last_media_artist,
    )
    for cand in (ma_cid, local_cid):
        if cand and not is_ephemeral_announcement_uri(cand):
            media.last_media_uri = cand
            break
    media.last_media_type = snap.media_type
    media.last_media_title = snap.title
    media.last_media_artist = snap.artist
    media.last_media_album = snap.album
    if snap.duration > 0:
        media.last_media_duration = snap.duration
    if snap.position > 0:
        media.last_media_position = snap.position
    new_track = (
        media.last_media_uri,
        media.last_media_title,
        media.last_media_artist,
    )
    if snap.state == STATE_PAUSED or new_track != prev_track:
        media.sync_persisted_media_position()


_SPEECH_MEDIA_TYPES: Final[frozenset[str]] = frozenset(
    {"podcast", "podcast_episode", "audiobook"}
)


def resolve_default_speaker_entity(coordinator: Any) -> str:
    """Return the Device's configured default speaker, falling back to `local_speaker` or active Area speaker."""
    raw = str(coordinator.get_opt(CONF_DEFAULT_SPEAKER) or "").strip()
    if raw:
        return raw
    local = str(coordinator.local_speaker or "").strip()
    if local:
        return local
    media = getattr(coordinator, "media", coordinator)
    area_fb = getattr(media, "resolve_area_fallback_speaker", None)
    return str(area_fb() or "").strip() if callable(area_fb) else ""


def is_default_speaker_entity(coordinator: Any, entity_id: str | None) -> bool:
    """Return True when `entity_id` matches the Device's default speaker or its MA counterpart."""
    ent = str(entity_id or "").strip()
    default_spk = resolve_default_speaker_entity(coordinator)
    if not ent or not default_spk:
        return False
    if ent == default_spk:
        return True
    if coordinator.is_local_speaker_entity(default_spk) and coordinator.is_local_speaker_entity(ent):
        return True
    ma_def = resolve_ma_counterpart_entity(coordinator.hass, default_spk)
    if ma_def and ent == ma_def:
        return True
    ma_ent = resolve_ma_counterpart_entity(coordinator.hass, ent)
    return bool(ma_ent and ma_ent == default_spk)


@callback
def _maybe_schedule_proactive_lyrics_push(
    coordinator: Any, prev_lyr_key: str, new_state: State | None
) -> None:
    media = coordinator.media
    new_lyr_key = build_lyrics_track_key(
        media.last_media_title, media.last_media_artist
    )
    if not new_lyr_key or coordinator.transport.is_transport_unavailable():
        return
    prefs = getattr(coordinator, "prefs", coordinator)
    power_state = getattr(prefs, "display_power_state", 0)
    if media.lyrics_watch_active and power_state != 0:
        media.lyrics_watch_active = False
    is_playable_music = (
        new_state is not None
        and new_state.state == STATE_PLAYING
        and media.last_media_type not in _SPEECH_MEDIA_TYPES
        and not bool(coordinator.get_device_pref("bedtime_active"))
    )
    watch_ok = media.lyrics_watch_active and is_playable_music and power_state == 0
    is_lyrics_auto = (
        is_default_speaker_entity(coordinator, media.active_speaker)
        and str(coordinator.get_device_pref(CONF_MUSIC_AUTO_OPEN) or "") == "lyrics"
        and is_playable_music
        and power_state != 2
    )
    if watch_ok:
        if new_lyr_key in (prev_lyr_key, media.last_pushed_lyrics_key):
            return
    elif is_lyrics_auto:
        if new_lyr_key == media.last_pushed_lyrics_key:
            return
    else:
        return
    media.last_pushed_lyrics_key = new_lyr_key
    coordinator.create_background_task(
        async_fetch_and_push_music_lyrics(
            coordinator.hass,
            coordinator,
            req_id=0,
            search=new_lyr_key,
            activate_watch=False,
        ),
        f"latter_lyrics_autopush_{coordinator.device_slug}",
    )


@callback
def _maybe_auto_switch_to_default_speaker(
    coordinator: Any,
    default_spk: str,
    old_state: State | None,
    new_state: State | None,
) -> bool:
    if new_state is None or new_state.state != STATE_PLAYING:
        return False
    if old_state is not None and old_state.state == STATE_PLAYING:
        return False
    if is_ephemeral_announcement_uri(
        str(new_state.attributes.get("media_content_id") or "")
    ):
        return False
    cur_spk = coordinator.media.active_speaker
    cur_st = coordinator.hass.states.get(cur_spk)
    if cur_st is not None and cur_st.state in (STATE_PLAYING, STATE_BUFFERING):
        return False
    _LOGGER.debug(
        "Switching %s active_speaker from idle '%s' to playing default_speaker '%s'",
        coordinator.device_slug,
        cur_spk,
        default_spk,
    )
    coordinator.media.apply_active_speaker_change(
        default_spk,
        update_last_speaker=True,
        clear_transfer_hold=True,
        reset_lyrics=True,
        persist=True,
    )
    bind_coordinator_speaker_listener(coordinator)
    _maybe_schedule_proactive_lyrics_push(coordinator, "", new_state)
    coordinator.async_notify_listeners()
    return True


@callback
def bind_coordinator_speaker_listener(coordinator: Any) -> None:
    """Subscribe to state changes on the active `media_player`, its volume/MA counterparts, and the default speaker."""
    media = coordinator.media
    media.replace_speaker_state_unsub(None)
    media.tracked_ma_counterpart = None
    if not media.active_speaker:
        return

    tracked = [media.active_speaker]
    vol_target = coordinator.prefs.get_volume_target_entity(media.active_speaker)
    if vol_target and vol_target != media.active_speaker:
        tracked.append(vol_target)
    ma_counterpart = resolve_ma_counterpart_entity(
        coordinator.hass, media.active_speaker
    )
    media.tracked_ma_counterpart = ma_counterpart
    if ma_counterpart and ma_counterpart not in tracked:
        tracked.append(ma_counterpart)

    default_spk = resolve_default_speaker_entity(coordinator)
    default_watched: set[str] = set()
    if default_spk and not is_default_speaker_entity(
        coordinator, media.active_speaker
    ):
        if default_spk not in tracked:
            tracked.append(default_spk)
            default_watched.add(default_spk)
        ma_default = resolve_ma_counterpart_entity(coordinator.hass, default_spk)
        if ma_default and ma_default not in tracked:
            tracked.append(ma_default)
            default_watched.add(ma_default)

    _sync_active_speaker_media_snapshot(coordinator)

    @callback
    def _on_speaker_state_change(event: Event[EventStateChangedData]) -> None:
        changed_eid = str(event.data.get("entity_id") or "")
        old_state, new_state = event.data.get("old_state"), event.data.get("new_state")
        if changed_eid in default_watched:
            _maybe_auto_switch_to_default_speaker(coordinator, default_spk, old_state, new_state)
            return

        if is_media_position_only_tick(old_state, new_state):
            if (
                old_state is not None
                and new_state is not None
                and new_state.state == STATE_PLAYING
            ):
                expected_pos = interpolate_speaker_position(old_state)
                actual_pos = interpolate_speaker_position(new_state)
                if actual_pos > 0:
                    media.last_media_position = actual_pos
                if abs(actual_pos - expected_pos) < _MEDIA_POSITION_DRIFT_THRESHOLD_S:
                    return
            coordinator.domain_cache.cached_media_anchor = None
            coordinator.domain_cache.clear("active_media")
            _sync_active_speaker_media_snapshot(coordinator)
            coordinator.schedule_debounced_notify()
            return

        prev_lyr_key = build_lyrics_track_key(
            media.last_media_title, media.last_media_artist
        )
        coordinator.domain_cache.cached_media_anchor = None
        coordinator.domain_cache.clear("active_media")
        _sync_active_speaker_media_snapshot(coordinator)
        if (
            new_state is None
            or new_state.state in (STATE_PAUSED, STATE_IDLE, STATE_OFF, "stopped")
        ):
            media.sync_persisted_media_position()
        _maybe_schedule_proactive_lyrics_push(coordinator, prev_lyr_key, new_state)
        if is_volume_or_mute_changed(old_state, new_state):
            handle_volume_state_change(coordinator, changed_eid, "active_media")
            return
        coordinator.async_notify_listeners()

    media.replace_speaker_state_unsub(
        async_track_state_change_event(coordinator.hass, tracked, _on_speaker_state_change)
    )


@callback
def handle_volume_state_change(
    coordinator: Any, changed_eid: str, domain_name: str
) -> None:
    """Learn half-step volume capability if newly seen and push `domain_name` immediately."""
    domain_data = peek_domain_data(coordinator.hass)
    was_known = bool(
        domain_data is not None
        and changed_eid in domain_data.half_step_volume_entities
    )
    learned_half = (
        not was_known
        and resolve_volume_half_step_cap(coordinator.hass, changed_eid)
    )
    coordinator.domain_cache.invalidate(
        domain_name,
        persist=learned_half,
        immediate=True,
    )


@callback
def enforce_local_speaker_if_remote_idle(coordinator: Any, reason: str) -> None:
    """Reset `active_speaker` to the Device's default speaker on boot/wake unless a non-default speaker is playing."""
    default_spk = resolve_default_speaker_entity(coordinator)
    if not default_spk:
        return
    media = coordinator.media
    if is_default_speaker_entity(coordinator, media.active_speaker):
        if (
            coordinator.local_speaker
            and coordinator.is_local_speaker_entity(default_spk)
            and media.active_speaker != coordinator.local_speaker
        ):
            coordinator.media.apply_active_speaker_change(
                coordinator.local_speaker,
                update_last_speaker=False,
                clear_transfer_hold=True,
                reset_lyrics=False,
                persist=True,
            )
            bind_coordinator_speaker_listener(coordinator)
        return

    remote_state = coordinator.hass.states.get(media.active_speaker)
    if not (remote_state and remote_state.state in (STATE_PLAYING, STATE_BUFFERING)):
        _LOGGER.debug(
            "Resetting active_speaker from idle '%s' (state=%s) to default_speaker '%s' (%s)",
            media.active_speaker,
            remote_state.state if remote_state else "missing",
            default_spk,
            reason,
        )
        media.apply_active_speaker_change(
            default_spk,
            update_last_speaker=True,
            clear_transfer_hold=True,
            reset_lyrics=True,
            persist=True,
        )
        bind_coordinator_speaker_listener(coordinator)


@callback
def _populate_transfer_hold_state(
    coordinator: Any,
    prev_speaker: str,
    prev_state: State | None,
    prev_ma_st: State | None,
    handoff_pos: float,
) -> dict[str, Any]:
    p_attrs = dict(prev_ma_st.attributes) if prev_ma_st is not None else {}
    if prev_state is not None:
        for k, v in prev_state.attributes.items():
            if v not in (None, "") or k not in p_attrs:
                p_attrs[k] = v
    media = coordinator.media
    prev_is_local = coordinator.is_local_speaker_entity(prev_speaker)
    media.transfer_hold_until = time.monotonic() + TRANSFER_HOLD_WINDOW_SECONDS
    media.transfer_hold_position = handoff_pos or (
        media.last_media_position if prev_is_local else 0.0
    )
    media.transfer_hold_title = str(
        p_attrs.get("media_title")
        or (media.last_media_title if prev_is_local else "")
        or ""
    )
    media.transfer_hold_artist = str(
        p_attrs.get("media_artist")
        or p_attrs.get("media_series_title")
        or p_attrs.get("media_album_artist")
        or (media.last_media_artist if prev_is_local else "")
        or ""
    )
    media.transfer_hold_album = str(
        p_attrs.get("media_album_name")
        or (media.last_media_album if prev_is_local else "")
        or ""
    )
    media.transfer_hold_duration = parse_float(
        p_attrs.get("media_duration"),
        media.last_media_duration if prev_is_local else 0.0,
    )
    media.transfer_hold_track_key = (
        f"{media.transfer_hold_title}|{media.transfer_hold_artist}|{media.transfer_hold_album}"
        if media.transfer_hold_title
        else ""
    )
    media.transfer_hold_source_speaker = prev_speaker
    return p_attrs


@callback
def _start_active_speaker_queue_transfer(
    coordinator: Any, prev_speaker: str, speaker_entity_id: str
) -> None:
    media = coordinator.media
    prev_state = coordinator.hass.states.get(prev_speaker)
    prev_ma = resolve_ma_counterpart_entity(coordinator.hass, prev_speaker)
    prev_ma_st = (
        coordinator.hass.states.get(prev_ma)
        if prev_ma and prev_ma != prev_speaker
        else None
    )
    active_states = (STATE_PLAYING, STATE_PAUSED, STATE_BUFFERING)
    was_playing = bool(
        (prev_state and prev_state.state in (STATE_PLAYING, STATE_BUFFERING))
        or (prev_ma_st and prev_ma_st.state in (STATE_PLAYING, STATE_BUFFERING))
    )
    was_active = bool(
        (prev_state and prev_state.state in active_states)
        or (prev_ma_st and prev_ma_st.state in active_states)
    )
    handoff_src = (
        prev_ma_st
        if prev_ma_st is not None
        and (prev_state is None or prev_state.attributes.get("media_position") is None)
        else prev_state
    )
    handoff_pos = interpolate_speaker_position(handoff_src)
    media.transfer_hold_spinup_until = (
        time.monotonic() + _SPINUP_GUARD_S if was_playing else 0.0
    )
    if not (was_active and (prev_state is not None or prev_ma_st is not None)):
        return
    p_attrs = _populate_transfer_hold_state(
        coordinator, prev_speaker, prev_state, prev_ma_st, handoff_pos
    )
    raw_prev_cid = str(p_attrs.get("media_content_id") or "")
    media_cid = str(
        ("" if is_ephemeral_announcement_uri(raw_prev_cid) else raw_prev_cid)
        or media.last_media_uri
        or ""
    )
    media_ctype = str(
        p_attrs.get("media_content_type") or media.last_media_type or "music"
    )

    gen = media.next_queue_transfer_gen()
    media.transfer_hold_in_flight = True
    hold_deadline = float(media.transfer_hold_until)
    schedule_expiry = getattr(media, "schedule_transfer_spinup_refresh", None)
    if callable(schedule_expiry):
        schedule_expiry(max(0.0, hold_deadline - time.monotonic()) + 0.05)

    async def _do_transfer() -> None:
        try:
            await async_execute_ma_queue_transfer(
                coordinator.hass,
                coordinator.local_speaker,
                prev_speaker,
                speaker_entity_id,
                was_playing,
                handoff_pos,
                media_cid,
                media_ctype,
            )
        finally:
            if media.queue_transfer_gen == gen:
                media.transfer_hold_in_flight = False
                coordinator.domain_cache.clear("active_media")
                coordinator.async_notify_listeners()

    task = coordinator.create_background_task(
        _do_transfer(), f"latter_queue_transfer_{coordinator.device_slug}"
    )
    media.track_queue_transfer_task(task)


@callback
def set_coordinator_active_speaker(
    coordinator: Any, speaker_entity_id: str, transfer_queue: bool = True
) -> None:
    """Switch the active target speaker, persist to Store, and optionally transfer active queue."""
    speaker_entity_id = speaker_entity_id.strip()
    if not speaker_entity_id:
        return

    media = coordinator.media
    prev_speaker = media.active_speaker
    if speaker_entity_id != prev_speaker:
        if transfer_queue:
            _start_active_speaker_queue_transfer(
                coordinator, prev_speaker, speaker_entity_id
            )
            coordinator.media.apply_active_speaker_change(
                speaker_entity_id,
                update_last_speaker=True,
                clear_transfer_hold=False,
                reset_lyrics=False,
                persist=True,
            )
        else:
            media.next_queue_transfer_gen()
            coordinator.media.apply_active_speaker_change(
                speaker_entity_id,
                update_last_speaker=True,
                clear_transfer_hold=True,
                reset_lyrics=True,
                persist=True,
            )

    bind_coordinator_speaker_listener(coordinator)
    coordinator.async_notify_listeners()
