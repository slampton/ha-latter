"""Unified media transport, favorite, shuffle/repeat, join, and slot playback commands."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import time
from typing import Any, Final

from homeassistant.const import (
    ATTR_ENTITY_ID,
    STATE_BUFFERING,
    STATE_IDLE,
    STATE_OFF,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError

from ..hub_registry import peek_domain_data
from ..protocol_codec import parse_opt_float
from .browse import async_lookup_ma_track_uri, invalidate_browse_cache
from .linking import resolve_ma_counterpart_entity
from .lyrics import async_fetch_and_push_music_lyrics
from .ma_backend import (
    async_set_favorite,
    find_ma_favorite_button_entity,
    is_radio_stream_song,
    normalize_repeat_mode as _ma_normalize_repeat_mode,
    parse_media_uri_type,
    read_live_ma_queue_state_sync,
)
from .playback import _sync_active_speaker_media_snapshot
from .tts_queue import (
    async_handle_queue_mutation_command,
    async_play_media_with_ma_fallback,
    async_resume_idle_speaker_queue,
    is_ephemeral_announcement_uri,
)
from .volume_control import async_execute_volume_action

_LOGGER = logging.getLogger(__name__)

_PLAY_GUARD_S: Final[float] = 2.5
_COLD_RESUME_GUARD_S: Final[float] = 3.5
_MAX_FAVORITE_OVERRIDES: Final[int] = 32


def normalize_repeat_mode(val: Any) -> str:
    """Normalize HA / Music Assistant repeat mode to `'off'`, `'all'`, `'one'`, or `''`."""
    return _ma_normalize_repeat_mode(val) or ""


def read_live_ma_queue_state(
    hass: HomeAssistant, ma_target: str | None
) -> tuple[bool | None, str, bool | None, int | None, str, bool]:
    """Read `(shuffle, repeat, favorite, queue_count, current_uri, is_dynamic)` via `MaBackendAdapter`."""
    st = read_live_ma_queue_state_sync(hass, ma_target)
    return st.shuffle, st.repeat or "", st.favorite, st.item_count, st.current_uri, st.is_dynamic


def resolve_raw_source_favorite(
    attrs: dict[str, Any], m_attrs: dict[str, Any], live_q_fav: bool | None
) -> bool | None:
    """Extract raw `favorite` boolean from MA state/queue attributes, or `None` when unreported."""
    for d in (m_attrs, attrs):
        for key in ("favorite", "media_favorite", "is_favorite"):
            val = d.get(key)
            if isinstance(val, bool):
                return val
            if isinstance(val, (int, str)) and str(val).strip().lower() in ("true", "false", "1", "0"):
                return str(val).strip().lower() in ("true", "1")
    return live_q_fav


def resolve_effective_favorite(
    coordinator: Any,
    title: str,
    artist: str,
    media_uri: str,
    raw_source_fav: bool | None,
) -> bool:
    """Resolve current track `favorite` state, honoring optimistic toggles until source updates."""
    overrides = coordinator.media.favorite_overrides
    keys = [
        k
        for k in (
            media_uri.strip(),
            f"{title.strip().lower()}|{artist.strip().lower()}" if title.strip() else "",
        )
        if k
    ]
    for k in keys:
        if (entry := overrides.get(k)) is not None:
            opt_val, snap_val = entry
            if (raw_source_fav is not None and raw_source_fav != snap_val) or (
                snap_val is True and raw_source_fav is None
            ):
                for drop_k in keys:
                    overrides.pop(drop_k, None)
                return bool(raw_source_fav)
            return bool(opt_val)
    return bool(raw_source_fav) if raw_source_fav is not None else False


@dataclass(slots=True, frozen=True)
class _FavoriteTogglePlan:
    item_uri: str
    raw_source_fav: bool | None
    target_fav: bool
    fav_keys: list[str]
    is_current_track: bool
    allow_now_playing_button: bool


async def _async_build_radio_song_favorite_plan(
    coordinator: Any,
    ma_target: str | None,
    attrs: dict[str, Any],
    m_attrs: dict[str, Any],
    title: str,
    artist: str,
) -> _FavoriteTogglePlan | None:
    hass = coordinator.hass
    raw_source_fav = resolve_raw_source_favorite(attrs, m_attrs, None)
    target_fav = not resolve_effective_favorite(coordinator, title, artist, "", raw_source_fav)
    needs_lookup = (not target_fav) or (find_ma_favorite_button_entity(hass, ma_target) is None)
    track_uri = (
        await async_lookup_ma_track_uri(hass, title, artist, require_artist_match=True)
        if needs_lookup
        else ""
    )
    if parse_media_uri_type(track_uri) == "radio":
        track_uri = ""
    if not target_fav and not track_uri:
        return None
    fav_keys = [k for k in (track_uri, f"{title.lower()}|{artist.lower()}") if k]
    return _FavoriteTogglePlan(
        item_uri=track_uri,
        raw_source_fav=raw_source_fav,
        target_fav=target_fav,
        fav_keys=fav_keys,
        is_current_track=target_fav,
        allow_now_playing_button=True,
    )


async def _async_resolve_favorite_toggle_plan(
    coordinator: Any,
    ma_target: str | None,
    attrs: dict[str, Any],
    m_attrs: dict[str, Any],
    explicit_media_id: str | None,
) -> _FavoriteTogglePlan | None:
    hass = coordinator.hass
    media = coordinator.media
    title = str(
        m_attrs.get("media_title")
        or attrs.get("media_title")
        or media.last_media_title
        or ""
    ).strip()
    artist = str(
        m_attrs.get("media_artist")
        or attrs.get("media_artist")
        or media.last_media_artist
        or ""
    ).strip()

    _shuf, _rep, live_q_fav, _q_cnt, live_q_uri, _is_dyn = read_live_ma_queue_state(hass, ma_target)
    raw_explicit = str(explicit_media_id or "").strip()
    candidate_uri = raw_explicit if "://" in raw_explicit else ""
    if raw_explicit and not candidate_uri and not title:
        title = raw_explicit
    if not candidate_uri:
        candidate_uri = next(
            (
                cand_uri
                for cand_uri in (
                    live_q_uri,
                    str(m_attrs.get("media_content_id") or "").strip(),
                    str(attrs.get("media_content_id") or "").strip(),
                    media.last_media_uri.strip(),
                )
                if cand_uri and "://" in cand_uri and not is_ephemeral_announcement_uri(cand_uri)
            ),
            "",
        )

    if not raw_explicit and is_radio_stream_song(candidate_uri, title, artist):
        return await _async_build_radio_song_favorite_plan(
            coordinator, ma_target, attrs, m_attrs, title, artist
        )

    radio_uri = parse_media_uri_type(candidate_uri) == "radio"
    item_uri = candidate_uri
    if not item_uri and title:
        item_uri = await async_lookup_ma_track_uri(hass, title, artist)

    raw_source_fav = resolve_raw_source_favorite(attrs, m_attrs, live_q_fav)
    target_fav = not resolve_effective_favorite(coordinator, title, artist, item_uri, raw_source_fav)
    title_key = f"{title.lower()}|{artist.lower()}" if (title and not radio_uri) else ""
    fav_keys = [k for k in (item_uri, title_key) if k]
    is_current_track = not bool(raw_explicit) or (bool(live_q_uri) and item_uri == live_q_uri)
    return _FavoriteTogglePlan(
        item_uri=item_uri,
        raw_source_fav=raw_source_fav,
        target_fav=target_fav,
        fav_keys=fav_keys,
        is_current_track=is_current_track,
        allow_now_playing_button=not radio_uri,
    )


async def _async_execute_favorite_toggle(
    coordinator: Any,
    targets: tuple[str, str | None],
    states: tuple[State | None, State | None],
    explicit_media_id: str | None,
) -> None:
    _target_spk, ma_target = targets
    state_obj, ma_state_obj = states
    hass = coordinator.hass
    attrs = dict(state_obj.attributes) if state_obj is not None else {}
    m_attrs = dict(ma_state_obj.attributes) if ma_state_obj is not None else {}
    plan = await _async_resolve_favorite_toggle_plan(
        coordinator, ma_target, attrs, m_attrs, explicit_media_id
    )
    if plan is None:
        return

    overrides = coordinator.media.favorite_overrides
    matches_source = (
        plan.raw_source_fav is not None and plan.target_fav == plan.raw_source_fav
    ) or (plan.raw_source_fav is None and not plan.target_fav)
    prev_overrides: dict[str, Any] = {
        k: overrides[k] for k in plan.fav_keys if k in overrides
    }
    for k in plan.fav_keys:
        overrides.pop(k, None)
        if not matches_source:
            overrides[k] = (plan.target_fav, plan.raw_source_fav)
    while len(overrides) > _MAX_FAVORITE_OVERRIDES:
        overrides.pop(next(iter(overrides)), None)

    fav_ok = await async_set_favorite(
        hass,
        ma_target,
        plan.item_uri,
        target_fav=plan.target_fav,
        is_current_track=plan.is_current_track,
        allow_now_playing_button=plan.allow_now_playing_button,
    )
    if not fav_ok:
        for k in plan.fav_keys:
            if k in prev_overrides:
                overrides[k] = prev_overrides[k]
            else:
                overrides.pop(k, None)
    else:
        invalidate_browse_cache(hass, "favorites")
    coordinator.async_notify_listeners()


async def _async_handle_shuffle_or_repeat_command(
    hass: HomeAssistant,
    cmd: str,
    cmd_target: str,
    ma_target: str | None,
    states: tuple[State | None, State | None],
) -> None:
    state_obj, ma_state_obj = states
    m_attrs = dict(ma_state_obj.attributes) if ma_state_obj is not None else {}
    s_attrs = dict(state_obj.attributes) if state_obj is not None else {}
    live_shuf, live_rep, _, _, _, live_is_dynamic = read_live_ma_queue_state(hass, ma_target)
    if live_is_dynamic:
        _LOGGER.debug("Ignoring %s on %s: MA queue is in dynamic mode", cmd, cmd_target)
        return
    if cmd == "shuffle_toggle":
        if "shuffle" in m_attrs and m_attrs.get("shuffle") is not None:
            cur_shuf = bool(m_attrs.get("shuffle"))
        elif "shuffle" in s_attrs and s_attrs.get("shuffle") is not None:
            cur_shuf = bool(s_attrs.get("shuffle"))
        else:
            cur_shuf = bool(live_shuf) if live_shuf is not None else False
        await hass.services.async_call(
            "media_player", "shuffle_set", {ATTR_ENTITY_ID: cmd_target, "shuffle": not cur_shuf}, blocking=False
        )
        return

    cur_rep = (
        normalize_repeat_mode(m_attrs.get("repeat"))
        or normalize_repeat_mode(s_attrs.get("repeat"))
        or live_rep
        or "off"
    )
    next_rep = {"off": "all", "all": "one", "one": "off"}.get(cur_rep, "all")
    await hass.services.async_call(
        "media_player", "repeat_set", {ATTR_ENTITY_ID: cmd_target, "repeat": next_rep}, blocking=False
    )


async def _async_handle_play_resume_command(
    coordinator: Any,
    targets: tuple[str, str | None, str],
    states: tuple[State | None, State | None, str],
) -> None:
    target_spk, ma_target, cmd_target = targets
    state_obj, ma_state_obj, cur_state = states
    hass = coordinator.hass
    media = coordinator.media
    now = time.monotonic()
    if now < media.resuming_guard_until:
        return
    media.resuming_guard_until = now + _PLAY_GUARD_S

    cmd_target_st = hass.states.get(cmd_target)
    has_loaded_media = bool(
        (ma_state_obj and (ma_state_obj.attributes.get("media_content_id") or ma_state_obj.attributes.get("media_title")))
        or (state_obj and (state_obj.attributes.get("media_content_id") or state_obj.attributes.get("media_title")))
    )
    play_failed_empty = bool(
        cmd_target_st is not None and cmd_target_st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
    )
    if not play_failed_empty:
        try:
            await hass.services.async_call(
                "media_player", "media_play", {ATTR_ENTITY_ID: cmd_target}, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.debug("media_play on %s failed (%s); attempting queue fallback", cmd_target, err)
            play_failed_empty = True

    is_local = coordinator.is_local_speaker_entity(target_spk)
    has_resumable_context = bool(
        media.last_media_uri
        or media.last_media_title
        or (ma_target and hass.services.has_service("music_assistant", "get_queue"))
    )
    if has_resumable_context and (
        play_failed_empty
        or (
            cur_state in (STATE_IDLE, STATE_OFF, "stopped")
            and (not has_loaded_media or (is_local and media.local_needs_cold_resume))
        )
    ):
        media.resuming_guard_until = time.monotonic() + _COLD_RESUME_GUARD_S
        resumed = await async_resume_idle_speaker_queue(
            hass,
            target_spk,
            media.last_media_uri,
            media.last_media_position,
            media.last_media_type,
            last_media_title=media.last_media_title,
            last_media_artist=media.last_media_artist,
            immediate=play_failed_empty,
            already_tried_ma=bool(ma_target and cmd_target == ma_target),
        )
        if resumed:
            media.local_needs_cold_resume = False
            _sync_active_speaker_media_snapshot(coordinator)
            coordinator.async_notify_listeners()


async def _async_execute_mute_toggle(
    coordinator: Any,
    target_spk: str,
    ma_target: str | None,
    cmd_target: str,
) -> None:
    vol_target = coordinator.prefs.get_volume_target_entity(target_spk)
    mute_entity = vol_target or cmd_target
    mute_st = coordinator.hass.states.get(mute_entity)
    if (
        (mute_st is None or mute_st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN))
        and mute_entity == target_spk
        and ma_target
    ):
        mute_entity = ma_target
    await async_execute_volume_action(coordinator.hass, mute_entity, "mute")


async def _async_execute_join_command(
    hass: HomeAssistant,
    cmd_target: str,
    ma_target: str | None,
    group_members: list[str] | str | None,
) -> None:
    raw_members = [group_members] if isinstance(group_members, str) else list(group_members or [])
    resolved_members: list[str] = []
    for item in raw_members:
        cand = str(item or "").strip()
        if not cand.startswith("media_player."):
            continue
        if ma_target:
            cand = resolve_ma_counterpart_entity(hass, cand) or cand
        if cand != cmd_target and cand not in resolved_members:
            resolved_members.append(cand)
    if resolved_members:
        await hass.services.async_call(
            "media_player", "join", {ATTR_ENTITY_ID: cmd_target, "group_members": resolved_members}, blocking=False
        )


async def _async_handle_group_or_transport_tail(
    coordinator: Any,
    cmd: str,
    targets: tuple[str, str | None, str],
    seek_position: float | None,
    group_members: list[str] | str | None,
) -> None:
    target_spk, ma_target, cmd_target = targets
    hass = coordinator.hass
    if cmd == "mute_toggle":
        await _async_execute_mute_toggle(coordinator, target_spk, ma_target, cmd_target)
        return
    simple_services = {
        "pause": "media_pause",
        "next": "media_next_track",
        "next_track": "media_next_track",
        "media_next_track": "media_next_track",
        "previous": "media_previous_track",
        "previous_track": "media_previous_track",
        "media_previous_track": "media_previous_track",
        "stop": "media_stop",
        "unjoin": "unjoin",
    }
    media = coordinator.media
    if cmd in ("pause", "stop"):
        media.transfer_hold_spinup_until = 0.0
        media.resuming_guard_until = 0.0
        media.sync_persisted_media_position()
    if svc_name := simple_services.get(cmd):
        await hass.services.async_call("media_player", svc_name, {ATTR_ENTITY_ID: cmd_target}, blocking=False)
    elif cmd == "clear_queue":
        media.transfer_hold_spinup_until = 0.0
        if ma_target and (domain_data := peek_domain_data(hass)) is not None:
            domain_data.ma_queue_counts[ma_target] = 0
        await hass.services.async_call("media_player", "clear_playlist", {ATTR_ENTITY_ID: cmd_target}, blocking=False)
    elif cmd == "seek" and seek_position is not None:
        safe_seek = parse_opt_float(seek_position)
        if safe_seek is not None and safe_seek >= 0.0:
            await hass.services.async_call(
                "media_player", "media_seek", {ATTR_ENTITY_ID: cmd_target, "seek_position": round(safe_seek, 1)}, blocking=False
            )
    elif cmd == "join":
        await _async_execute_join_command(hass, cmd_target, ma_target, group_members)


def _resolve_podcast_start_item(
    coordinator: Any,
    media_id: str,
    media_type: str | None,
    *,
    radio_mode: bool,
) -> str | None:
    """Start podcast container playback at the latest episode unless configured Oldest on Top."""
    if radio_mode:
        return None
    eff_type = (media_type or "").strip().lower() or parse_media_uri_type(media_id, play_media_safe=True)
    if eff_type != "podcast":
        return None
    get_pref = getattr(coordinator, "get_device_pref", None)
    pod_sort = str(get_pref("podcast_sort_order") or "").strip().lower() if callable(get_pref) else ""
    return None if pod_sort == "oldest on top" else "latest"


async def _async_execute_play_slot_command(
    coordinator: Any,
    target_spk: str,
    media_id: str,
    opts: tuple[str | None, str | None, bool],
) -> None:
    media_type, enqueue, radio_mode = opts
    media = coordinator.media
    media.local_needs_cold_resume = False
    media.resuming_guard_until = 0.0
    norm_enq = (enqueue or "").strip().lower()
    shuffle_flag: bool | None = None
    if norm_enq == "shuffle":
        shuffle_flag = True
        enqueue = "replace"
        norm_enq = "replace"

    play_payload_id: str | list[str] = media_id
    eff_media_type = media_type
    eff_enqueue = enqueue
    start_item = _resolve_podcast_start_item(
        coordinator, media_id, media_type, radio_mode=radio_mode
    )
    browsed = media.browsed_container
    if (
        not radio_mode
        and browsed is not None
        and (media_type or "").strip().lower() in ("track", "podcast_episode")
        and (norm_enq or "replace") in ("replace", "play")
        and media_id in browsed[2]
    ):
        play_payload_id = browsed[0]
        eff_media_type = browsed[1]
        eff_enqueue = "replace"
        start_item = media_id

    await async_play_media_with_ma_fallback(
        coordinator.hass,
        target_spk,
        play_payload_id,
        media_type=eff_media_type,
        enqueue=eff_enqueue,
        radio_mode=radio_mode,
        start_item=start_item,
        shuffle=shuffle_flag,
    )


async def execute_coordinator_media_command(
    coordinator: Any,
    command: str,
    speaker: str | None = None,
    seek_position: float | None = None,
    media_id: str | None = None,
    media_type: str | None = None,
    enqueue: str | None = None,
    group_members: list[str] | str | None = None,
    *,
    radio_mode: bool = False,
    queue_item_id: str | None = None,
    pos_shift: int | str | None = None,
) -> None:
    """Execute a unified media playback, queue, or player toggle command."""
    hass = coordinator.hass
    target_spk = (
        speaker or coordinator.media.active_speaker or coordinator.local_speaker
    ).strip()
    cmd = command.strip().lower()
    if not target_spk and cmd != "lyrics_fetch":
        return

    ma_target = resolve_ma_counterpart_entity(hass, target_spk) if target_spk else None
    cmd_target = ma_target or target_spk
    state_obj = hass.states.get(target_spk) if target_spk else None
    ma_state_obj = hass.states.get(ma_target) if ma_target and ma_target != target_spk else None
    cur_state = state_obj.state if state_obj else STATE_IDLE
    if (
        cur_state in (STATE_IDLE, STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN)
        and ma_state_obj is not None
        and ma_state_obj.state in (STATE_PLAYING, STATE_PAUSED, STATE_BUFFERING)
    ):
        cur_state = ma_state_obj.state
    if cmd == "toggle":
        cmd = "pause" if cur_state in (STATE_PLAYING, STATE_BUFFERING) else "play"

    if cmd in ("play_media", "play_slot") and media_id:
        await _async_execute_play_slot_command(
            coordinator, target_spk, media_id, (media_type, enqueue, radio_mode)
        )
        return

    handled_q, should_notify_q = await async_handle_queue_mutation_command(
        hass, cmd, ma_target, queue_item_id, pos_shift
    )
    if handled_q:
        if should_notify_q:
            coordinator.async_notify_listeners()
        return

    if cmd in ("shuffle_toggle", "repeat_cycle"):
        await _async_handle_shuffle_or_repeat_command(
            hass, cmd, cmd_target, ma_target, (state_obj, ma_state_obj)
        )
    elif cmd == "favorite_toggle":
        await _async_execute_favorite_toggle(
            coordinator, (target_spk, ma_target), (state_obj, ma_state_obj), media_id
        )
    elif cmd == "lyrics_fetch":
        await async_fetch_and_push_music_lyrics(
            hass, coordinator, req_id=0, speaker=target_spk, search=str(media_id or "").strip()
        )
    elif cmd == "play":
        await _async_handle_play_resume_command(
            coordinator, (target_spk, ma_target, cmd_target), (state_obj, ma_state_obj, cur_state)
        )
    else:
        await _async_handle_group_or_transport_tail(
            coordinator, cmd, (target_spk, ma_target, cmd_target), seek_position, group_members
        )
