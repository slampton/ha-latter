"""Sendspin/Music Assistant queue handoff, cold resume, container playback fallback, and Assist Satellite / TTS announcements."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Final

from homeassistant.const import (
    ATTR_ENTITY_ID,
    STATE_BUFFERING,
    STATE_IDLE,
    STATE_PAUSED,
    STATE_PLAYING,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from ..const import CONF_TTS_ENTITY, DOMAIN
from ..hub_registry import (
    get_area_state_index,
    iter_coordinators,
    peek_domain_data,
    peek_global_config,
)
from ..protocol_codec import parse_float
from .browse import async_lookup_ma_track_uri
from .linking import (
    interpolate_speaker_position,
    is_music_assistant_player,
    resolve_ma_counterpart_entity,
)
from .ma_backend import (
    async_fetch_native_get_queue_dict,
    async_queue_mutate,
    parse_media_uri_type,
    read_live_ma_queue_state_sync,
)

_LOGGER = logging.getLogger(__name__)

VALID_MA_ENQUEUE_MODES: Final[frozenset[str]] = frozenset(
    {"play", "next", "add", "replace", "replace_next"}
)
_RESUME_QUEUE_LIMIT: Final[int] = 50
_MIN_SEEK_RESUME_POS_S: Final[float] = 5.0
_SEEK_DRIFT_TOLERANCE_S: Final[float] = 4.0
_HANDOFF_TIMEOUT_S: Final[float] = 4.5
_SETTLE_WAIT_S: Final[float] = 1.2
_NATIVE_PLAY_WAIT_S: Final[float] = 2.5
_COUNTERPART_PLAY_WAIT_S: Final[float] = 1.5


def is_ephemeral_announcement_uri(uri: str) -> bool:
    """Return True for one-shot TTS, chime, or signed Latter URLs that must not overwrite media history."""
    low = str(uri or "").strip().lower()
    if not low:
        return False
    return (
        "/api/tts_proxy/" in low
        or low.startswith("media-source://tts")
        or "/api/latter/" in low
        or "/local/sounds/" in low
    )


def _extract_queue_entry_uri(entry: Any) -> str:
    if not isinstance(entry, dict):
        return ""
    media_item = entry.get("media_item")
    if isinstance(media_item, dict) and media_item.get("uri"):
        cand = str(media_item["uri"]).strip()
        if not is_ephemeral_announcement_uri(cand):
            return cand
    cand = str(entry.get("uri") or entry.get("media_content_id") or "").strip()
    return "" if is_ephemeral_announcement_uri(cand) else cand


def _extract_queue_entry_album_ref(entry: Any) -> str:
    if not isinstance(entry, dict):
        return ""
    media_item = entry.get("media_item")
    if isinstance(media_item, dict):
        album = media_item.get("album")
        if isinstance(album, dict):
            return str(album.get("uri") or album.get("name") or "").strip()
        if isinstance(album, str) and album.strip():
            return album.strip()
    return str(entry.get("media_album_name") or "").strip()


async def _async_query_ma_queue_for_resume(
    hass: HomeAssistant, ma_entity: str | None, last_media_position: float
) -> tuple[list[str], str, str, str, float]:
    ma_st = hass.states.get(ma_entity) if ma_entity else None
    ma_usable = bool(
        ma_entity
        and (ma_st is None or ma_st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN))
    )
    pos = last_media_position
    if not ma_entity or not ma_usable:
        return [], "", "", "", pos

    q_data = await async_fetch_native_get_queue_dict(
        hass, ma_entity, limit=_RESUME_QUEUE_LIMIT, offset=0
    )
    if not q_data:
        return [], "", "", "", pos
    cur_item = q_data.get("current_item") or q_data.get("next_item") or {}
    cur_uri = _extract_queue_entry_uri(cur_item)
    next_uri = (
        _extract_queue_entry_uri(q_data.get("next_item"))
        if q_data.get("current_item") and isinstance(q_data.get("next_item"), dict)
        else ""
    )
    album_ref = _extract_queue_entry_album_ref(cur_item)
    pos = parse_float(q_data.get("elapsed_time"), parse_float(last_media_position, 0.0))
    items_cand = q_data.get("queue_items")
    if isinstance(items_cand, list):
        list_uris = [u for u in (_extract_queue_entry_uri(x) for x in items_cand) if u]
        if len(list_uris) > 1:
            cur_idx = q_data.get("current_index")
            if isinstance(cur_idx, int) and 0 <= cur_idx < len(list_uris):
                start_idx = cur_idx
            elif cur_uri and cur_uri in list_uris:
                start_idx = list_uris.index(cur_uri)
            else:
                start_idx = 0
            return list_uris[start_idx:], cur_uri, next_uri, album_ref, pos
    return [], cur_uri, next_uri, album_ref, pos


async def async_find_queue_resume_items(
    hass: HomeAssistant,
    speaker_entity_id: str,
    last_media_uri: str,
    last_media_position: float,
    *,
    last_media_title: str = "",
    last_media_artist: str = "",
) -> tuple[list[str], float, str | None, str | None]:
    """Resolve a lightweight fallback replay target if MA's persistent queue is empty.

    Returns `(resume_uris, resume_pos, container_uri, start_item)`.
    """
    ma_entity = resolve_ma_counterpart_entity(hass, speaker_entity_id)
    direct_uris, cur_uri, next_uri, album_ref, pos = await _async_query_ma_queue_for_resume(
        hass, ma_entity, last_media_position
    )
    if direct_uris:
        return direct_uris, pos, None, None

    if not cur_uri and last_media_uri and not is_ephemeral_announcement_uri(last_media_uri):
        cur_uri = last_media_uri
        pos = last_media_position

    if not cur_uri and last_media_title:
        looked_up_uri = await async_lookup_ma_track_uri(hass, last_media_title, last_media_artist)
        if looked_up_uri:
            cur_uri = looked_up_uri
            pos = last_media_position

    if not cur_uri:
        return [], last_media_position, None, None

    # Use MA's native `start_item` when an album URI is available on the queue item.
    if (
        album_ref
        and "://" in album_ref
        and parse_media_uri_type(cur_uri, play_media_safe=True) in ("", "track")
    ):
        return [cur_uri], pos, album_ref, cur_uri

    if next_uri and next_uri != cur_uri:
        return [cur_uri, next_uri], pos, None, None
    return [cur_uri], pos, None, None


async def _async_try_ma_play_media(
    hass: HomeAssistant,
    ma_target: str | None,
    req: tuple[str | list[str], str, str],
    *,
    radio_mode: bool,
    start_item: str | None = None,
    shuffle: bool | None = None,
) -> bool:
    media_id, eff_type, norm_enqueue = req
    if not ma_target or not hass.services.has_service("music_assistant", "play_media"):
        return False
    ma_st = hass.states.get(ma_target)
    if ma_st is not None and ma_st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return False
    clean_start_item = (start_item or "").strip() if isinstance(media_id, str) else ""
    payload: dict[str, Any] = {
        ATTR_ENTITY_ID: ma_target,
        "media_id": media_id,
        **({"media_type": eff_type} if eff_type else {}),
        **({"enqueue": norm_enqueue} if norm_enqueue else {}),
        **({"radio_mode": True} if radio_mode else {}),
        **({"start_item": clean_start_item} if clean_start_item else {}),
        **({"shuffle": shuffle} if shuffle is not None else {}),
    }
    try:
        await hass.services.async_call("music_assistant", "play_media", payload, blocking=True)
        return True
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug(
            "music_assistant.play_media(%s, %s) on %s failed: %s",
            media_id,
            eff_type,
            ma_target,
            err,
        )
        return False


async def async_play_media_with_ma_fallback(
    hass: HomeAssistant,
    target_spk: str,
    media_id: str | list[str],
    media_type: str | None = None,
    enqueue: str | None = None,
    radio_mode: bool = False,
    start_item: str | None = None,
    shuffle: bool | None = None,
) -> None:
    """Play media natively via Music Assistant (with HA `media_player.play_media` fallback for non-Sendspin)."""
    if isinstance(media_id, list):
        cleaned_ids = [str(x).strip() for x in media_id if str(x or "").strip()]
        if not cleaned_ids:
            return
        media_id = cleaned_ids[0] if len(cleaned_ids) == 1 else cleaned_ids

    first_uri = media_id[0] if isinstance(media_id, list) else media_id
    ma_target = resolve_ma_counterpart_entity(hass, target_spk)
    spk_entry = er.async_get(hass).async_get(target_spk) if target_spk else None
    is_esphome_sendspin = bool(spk_entry and spk_entry.platform == "esphome")

    eff_type = (media_type or "").strip().lower()
    if isinstance(media_id, list):
        eff_type = "track"
    elif not eff_type or eff_type == "music":
        eff_type = parse_media_uri_type(first_uri, play_media_safe=True) or eff_type

    raw_enq = (enqueue or "").strip().lower()
    norm_enqueue = raw_enq if raw_enq in VALID_MA_ENQUEUE_MODES else ""

    if await _async_try_ma_play_media(
        hass,
        ma_target,
        (media_id, eff_type, norm_enqueue),
        radio_mode=radio_mode,
        start_item=start_item,
        shuffle=shuffle,
    ):
        return
    if is_esphome_sendspin:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="ma_counterpart_required",
            translation_placeholders={"speaker": target_spk},
        )

    if shuffle is not None:
        try:
            await hass.services.async_call(
                "media_player",
                "shuffle_set",
                {ATTR_ENTITY_ID: target_spk, "shuffle": shuffle},
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Fallback shuffle_set(%s) on %s skipped: %s", shuffle, target_spk, err)

    ha_play_payload: dict[str, Any] = {
        ATTR_ENTITY_ID: target_spk,
        "media_content_id": first_uri,
        "media_content_type": eff_type or "music",
        **({"enqueue": norm_enqueue} if norm_enqueue in ("play", "next", "add", "replace") else {}),
    }
    await hass.services.async_call("media_player", "play_media", ha_play_payload, blocking=False)


async def _async_wait_entities_playing(
    hass: HomeAssistant, watched_entities: list[str], timeout_s: float
) -> bool:
    """Wait reactively via `async_track_state_change_event` (zero sleep polling)."""

    def _is_playing() -> bool:
        return any(
            (st := hass.states.get(ent_id)) is not None
            and st.state in (STATE_PLAYING, STATE_BUFFERING)
            for ent_id in watched_entities
        )

    if _is_playing():
        return True
    if not watched_entities:
        return False
    woke = asyncio.Event()

    @callback
    def _on_watched_change(_event: Event[EventStateChangedData]) -> None:
        if _is_playing():
            woke.set()

    unsub = async_track_state_change_event(hass, watched_entities, _on_watched_change)
    try:
        if _is_playing():
            return True
        try:
            await asyncio.wait_for(woke.wait(), timeout=timeout_s)
            return True
        except TimeoutError:
            return _is_playing()
    finally:
        unsub()


async def _async_verify_transfer_position_and_state(
    hass: HomeAssistant,
    cmd_target: str,
    target_speaker: str,
    handoff_position: float,
    *,
    was_playing: bool,
) -> None:
    watched = [e for e in dict.fromkeys((cmd_target, target_speaker)) if e]
    try:
        async with asyncio.timeout(_HANDOFF_TIMEOUT_S):
            await _async_wait_entities_playing(hass, watched, _SETTLE_WAIT_S)
            updated_tgt = hass.states.get(cmd_target) or hass.states.get(target_speaker)
            if updated_tgt is None:
                return
            if was_playing and updated_tgt.state in (STATE_PAUSED, STATE_IDLE):
                try:
                    await hass.services.async_call(
                        "media_player",
                        "media_play",
                        {ATTR_ENTITY_ID: cmd_target},
                        blocking=False,
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("Queue transfer media_play on %s skipped: %s", cmd_target, err)

            tgt_pos = interpolate_speaker_position(updated_tgt)
            if (
                handoff_position > _MIN_SEEK_RESUME_POS_S
                and abs(tgt_pos - handoff_position) > _SEEK_DRIFT_TOLERANCE_S
            ):
                try:
                    await hass.services.async_call(
                        "media_player",
                        "media_seek",
                        {ATTR_ENTITY_ID: cmd_target, "seek_position": round(handoff_position, 1)},
                        blocking=False,
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("Position handoff media_seek failed: %s", err)
    except TimeoutError:
        _LOGGER.debug("Queue transfer handoff timed out for %s", target_speaker)


async def async_execute_ma_queue_transfer(
    hass: HomeAssistant,
    local_speaker: str,
    source_speaker: str,
    target_speaker: str,
    was_playing: bool,
    handoff_position: float,
    media_content_id: str,
    media_content_type: str,
) -> None:
    """Execute Music Assistant queue transfer, quiesce local Sendspin speaker, and verify position handoff."""
    src_ma = resolve_ma_counterpart_entity(hass, source_speaker)
    tgt_ma = resolve_ma_counterpart_entity(hass, target_speaker)
    local_ma = resolve_ma_counterpart_entity(hass, local_speaker) if local_speaker else None
    cmd_target = tgt_ma or target_speaker
    is_from_local = bool(
        local_speaker
        and (
            source_speaker == local_speaker
            or (local_ma and local_ma in (source_speaker, src_ma))
        )
    )

    transferred_via_ma = False
    if (
        src_ma
        and tgt_ma
        and src_ma != tgt_ma
        and hass.services.has_service("music_assistant", "transfer_queue")
    ):
        try:
            await hass.services.async_call(
                "music_assistant",
                "transfer_queue",
                {
                    ATTR_ENTITY_ID: tgt_ma,
                    "source_player": src_ma,
                    "auto_play": bool(was_playing),
                },
                blocking=True,
            )
            transferred_via_ma = True
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("music_assistant.transfer_queue failed: %s", err)

    if (
        is_from_local
        and target_speaker not in (source_speaker, local_speaker)
        and (not local_ma or tgt_ma != local_ma)
    ):
        try:
            await hass.services.async_call(
                "media_player", "media_pause", {ATTR_ENTITY_ID: local_speaker}, blocking=False
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Failed quiescing local speaker %s: %s", local_speaker, err)

    if not transferred_via_ma and media_content_id:
        try:
            if not is_from_local:
                await hass.services.async_call(
                    "media_player",
                    "media_pause",
                    {ATTR_ENTITY_ID: src_ma or source_speaker},
                    blocking=False,
                )
            await async_play_media_with_ma_fallback(
                hass,
                target_speaker,
                media_content_id,
                media_type=media_content_type or "music",
                enqueue="replace",
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Fallback play_media handoff failed: %s", err)

    await _async_verify_transfer_position_and_state(
        hass, cmd_target, target_speaker, handoff_position, was_playing=was_playing
    )


async def _async_try_counterpart_native_play(
    hass: HomeAssistant,
    speaker_entity_id: str,
    ma_entity: str | None,
    watched_entities: list[str],
    *,
    already_tried_ma: bool,
) -> bool:
    if await _async_wait_entities_playing(hass, watched_entities, _NATIVE_PLAY_WAIT_S):
        return True
    if not ma_entity or ma_entity == speaker_entity_id or already_tried_ma:
        return False
    try:
        await hass.services.async_call(
            "media_player", "media_play", {ATTR_ENTITY_ID: ma_entity}, blocking=True
        )
        return await _async_wait_entities_playing(hass, watched_entities, _COUNTERPART_PLAY_WAIT_S)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Idle speaker MA counterpart media_play on %s failed: %s", ma_entity, err)
        return False


async def async_resume_idle_speaker_queue(
    hass: HomeAssistant,
    speaker_entity_id: str,
    last_media_uri: str,
    last_media_position: float,
    last_media_type: str,
    *,
    last_media_title: str = "",
    last_media_artist: str = "",
    immediate: bool = False,
    already_tried_ma: bool = False,
) -> bool:
    """Resume playback on an idle speaker reactively without blocking sleep loops."""
    ma_entity = resolve_ma_counterpart_entity(hass, speaker_entity_id)
    watched_entities = [
        ent_id for ent_id in dict.fromkeys((speaker_entity_id, ma_entity)) if ent_id
    ]
    if not immediate and await _async_try_counterpart_native_play(
        hass,
        speaker_entity_id,
        ma_entity,
        watched_entities,
        already_tried_ma=already_tried_ma,
    ):
        return True

    live_q = read_live_ma_queue_state_sync(hass, ma_entity) if ma_entity else None
    if (
        immediate
        and ma_entity
        and live_q is not None
        and live_q.item_count is not None
        and live_q.item_count > 0
        and not already_tried_ma
    ):
        try:
            await hass.services.async_call(
                "media_player", "media_play", {ATTR_ENTITY_ID: ma_entity}, blocking=True
            )
            if await _async_wait_entities_playing(hass, watched_entities, _COUNTERPART_PLAY_WAIT_S):
                return True
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Persistent MA queue media_play on %s failed: %s", ma_entity, err)

    resume_uris, resume_pos, container_uri, start_item = await async_find_queue_resume_items(
        hass,
        speaker_entity_id,
        last_media_uri,
        last_media_position,
        last_media_title=last_media_title,
        last_media_artist=last_media_artist,
    )
    if not resume_uris:
        _LOGGER.debug("No resumable queue URI found for idle speaker '%s'", speaker_entity_id)
        return False

    play_payload: str | list[str] = (
        container_uri
        if container_uri
        else (resume_uris[0] if len(resume_uris) == 1 else resume_uris)
    )
    eff_media_type = (
        parse_media_uri_type(container_uri, play_media_safe=True) or "album"
        if container_uri
        else ("track" if len(resume_uris) > 1 else (last_media_type or "music"))
    )
    play_target = ma_entity or speaker_entity_id
    cur_state = hass.states.get(speaker_entity_id)
    try:
        if hass.services.has_service("music_assistant", "play_media") and (
            ma_entity or (is_music_assistant_player(hass, cur_state) if cur_state else False)
        ):
            await async_play_media_with_ma_fallback(
                hass,
                play_target,
                play_payload,
                media_type=eff_media_type,
                enqueue="replace" if (container_uri or len(resume_uris) > 1) else None,
                start_item=start_item,
            )
        else:
            await hass.services.async_call(
                "media_player",
                "play_media",
                {
                    ATTR_ENTITY_ID: play_target,
                    "media_content_id": resume_uris[0],
                    "media_content_type": last_media_type or "music",
                },
                blocking=True,
            )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Post-reboot play_media failed on %s: %s", play_target, err)
        return False

    if resume_pos > _MIN_SEEK_RESUME_POS_S:
        await _async_wait_entities_playing(hass, watched_entities, _SETTLE_WAIT_S)
        try:
            await hass.services.async_call(
                "media_player",
                "media_seek",
                {ATTR_ENTITY_ID: play_target, "seek_position": round(resume_pos, 1)},
                blocking=False,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Post-resume media_seek on %s skipped: %s", play_target, err)
    return True


async def async_handle_queue_mutation_command(
    hass: HomeAssistant,
    cmd: str,
    ma_target: str | None,
    queue_item_id: str | None,
    pos_shift: int | str | None,
) -> tuple[bool, bool]:
    """Handle `queue_play`, `queue_move`, and `queue_delete`; return `(handled, should_notify)`."""
    if cmd not in ("queue_play", "queue_move", "queue_delete"):
        return False, False
    clean_qid = str(queue_item_id or "").strip()
    if not clean_qid or not ma_target:
        return True, False
    mutated = await async_queue_mutate(
        hass, ma_target, cmd, clean_qid, pos_shift=pos_shift
    )
    if mutated and cmd == "queue_delete" and (domain_data := peek_domain_data(hass)) is not None:
        q_counts = domain_data.ma_queue_counts
        if q_counts.get(ma_target, 0) > 0:
            q_counts[ma_target] = q_counts[ma_target] - 1
    return True, mutated


def _collect_candidate_device_ids(
    hass: HomeAssistant,
    ent_reg: er.EntityRegistry,
    target: str,
    coordinator: Any,
) -> list[str]:
    cand_dev_ids: list[str] = []
    if coordinator is not None and (esp_dev_id := getattr(coordinator, "esphome_device_id", None)):
        cand_dev_ids.append(str(esp_dev_id))

    if target.startswith("media_player."):
        reg_ent = ent_reg.async_get(target)
        if reg_ent and reg_ent.device_id and reg_ent.device_id not in cand_dev_ids:
            cand_dev_ids.append(reg_ent.device_id)
        for val in iter_coordinators(hass):
            local_spk = getattr(val, "local_speaker", None)
            val_media = getattr(val, "media", val)
            matches_coord = (
                local_spk == target
                or getattr(val_media, "active_speaker", None) == target
                or bool(local_spk and resolve_ma_counterpart_entity(hass, str(local_spk)) == target)
            )
            if (
                matches_coord
                and (c_dev_id := getattr(val, "esphome_device_id", None))
                and str(c_dev_id) not in cand_dev_ids
            ):
                cand_dev_ids.append(str(c_dev_id))
    elif target and "." not in target and target not in cand_dev_ids:
        cand_dev_ids.append(target)
    return cand_dev_ids


def resolve_assist_satellite_entity(
    hass: HomeAssistant,
    speaker_or_device_id: str | None = None,
    coordinator: Any = None,
) -> str | None:
    """Resolve an `assist_satellite.*` entity for a speaker entity, HA `device_id`, or coordinator."""
    target = str(speaker_or_device_id or "").strip()
    if target.startswith("assist_satellite."):
        st = hass.states.get(target)
        if st is not None and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return target

    ent_reg = er.async_get(hass)
    for dev_id in _collect_candidate_device_ids(hass, ent_reg, target, coordinator):
        for entry in er.async_entries_for_device(ent_reg, dev_id):
            if entry.domain == "assist_satellite" and not entry.disabled_by:
                st = hass.states.get(entry.entity_id)
                if st is not None and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    return str(entry.entity_id)
    return None


def _partition_announce_targets(
    hass: HomeAssistant, speakers: list[str], *, has_sat_announce: bool
) -> tuple[list[str], list[str]]:
    ent_reg = er.async_get(hass)
    satellites: list[str] = []
    fallback_speakers: list[str] = []
    seen_device_ids: set[str] = set()

    for spk in speakers:
        if not spk:
            continue
        sat_ent = resolve_assist_satellite_entity(hass, spk) if has_sat_announce else None
        if sat_ent:
            sat_reg = ent_reg.async_get(sat_ent)
            sat_dev_id = sat_reg.device_id if sat_reg and sat_reg.device_id else sat_ent
            if sat_dev_id in seen_device_ids:
                continue
            seen_device_ids.add(sat_dev_id)
            if (spk_reg := ent_reg.async_get(spk)) and spk_reg.device_id:
                seen_device_ids.add(spk_reg.device_id)
            if sat_ent not in satellites:
                satellites.append(sat_ent)
            continue

        spk_reg = ent_reg.async_get(spk)
        spk_dev_id = spk_reg.device_id if spk_reg and spk_reg.device_id else spk
        if spk_dev_id in seen_device_ids:
            continue
        seen_device_ids.add(spk_dev_id)
        if spk not in fallback_speakers:
            fallback_speakers.append(spk)
    return satellites, fallback_speakers


async def _async_announce_media_url_on_fallbacks(
    hass: HomeAssistant, fallback_speakers: list[str], media_url: str, *, blocking: bool
) -> None:
    ma_speakers = [
        s
        for s in fallback_speakers
        if (st := hass.states.get(s)) is not None and is_music_assistant_player(hass, st)
    ]
    other_speakers = [s for s in fallback_speakers if s not in ma_speakers]

    if ma_speakers and hass.services.has_service("music_assistant", "play_announcement"):
        await hass.services.async_call(
            "music_assistant",
            "play_announcement",
            {ATTR_ENTITY_ID: ma_speakers, "url": media_url},
            blocking=blocking,
        )
    else:
        other_speakers = fallback_speakers

    if other_speakers:
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                ATTR_ENTITY_ID: other_speakers,
                "media_content_id": media_url,
                "media_content_type": "music",
                "announce": True,
            },
            blocking=blocking,
        )


_SAT_ANNOUNCE_TIMEOUT_S: Final[float] = 5.0


def _resolve_assist_pipeline_tts(
    hass: HomeAssistant, tts_states: list[Any]
) -> str:
    """Return the preferred Assist pipeline's `tts.*` entity when available, else `""`."""
    pipeline_data = hass.data.get("assist_pipeline")
    store = getattr(pipeline_data, "pipeline_store", None)
    if store is None:
        return ""
    get_pref = getattr(store, "async_get_preferred_item", None)
    pref_id = get_pref() if callable(get_pref) else None
    store_data = getattr(store, "data", None)
    pipeline = (
        store_data.get(pref_id)
        if isinstance(store_data, dict) and pref_id
        else None
    )
    pipe_tts = str(getattr(pipeline, "tts_engine", "") or "").strip()
    if not pipe_tts:
        return ""
    if pipe_tts.startswith("tts."):
        return pipe_tts if hass.states.get(pipe_tts) is not None else ""
    direct = f"tts.{pipe_tts}"
    if hass.states.get(direct) is not None:
        return direct
    ent_reg = er.async_get(hass)
    for st in sorted(tts_states, key=lambda s: s.entity_id):
        reg_ent = ent_reg.async_get(st.entity_id)
        if reg_ent is not None and reg_ent.platform == pipe_tts:
            return str(st.entity_id)
    return ""


def resolve_default_tts_entity(
    hass: HomeAssistant, explicit_tts_entity: str = ""
) -> str:
    """Resolve the TTS engine: explicit -> System `tts_entity` -> Assist default -> first available `tts.*`."""
    clean_explicit = str(explicit_tts_entity or "").strip()
    if clean_explicit.startswith("tts."):
        return clean_explicit
    tts_states = list(get_area_state_index(hass).states_for_domain("tts"))
    raw_cfg = peek_global_config(hass).get(CONF_TTS_ENTITY)
    cfg_tts = str(raw_cfg or "").strip()
    if cfg_tts.startswith("tts.") and (
        hass.states.get(cfg_tts) is not None or not tts_states
    ):
        return cfg_tts
    if pipe_tts := _resolve_assist_pipeline_tts(hass, tts_states):
        return pipe_tts
    if not tts_states:
        return ""
    ordered = sorted(tts_states, key=lambda s: s.entity_id)
    for st in ordered:
        if st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return str(st.entity_id)
    return str(ordered[0].entity_id)


async def _async_speak_tts_on_fallbacks(
    hass: HomeAssistant,
    fallback_speakers: list[str],
    message: str,
    tts_entity: str,
    *,
    blocking: bool,
) -> None:
    eff_tts = resolve_default_tts_entity(hass, tts_entity)
    if not eff_tts:
        return
    ma_speakers = [
        s
        for s in fallback_speakers
        if (st := hass.states.get(s)) is not None and is_music_assistant_player(hass, st)
    ]
    other_speakers = [s for s in fallback_speakers if s not in ma_speakers]
    if ma_speakers and hass.services.has_service("music_assistant", "play_announcement"):
        await hass.services.async_call(
            "music_assistant",
            "play_announcement",
            {
                ATTR_ENTITY_ID: ma_speakers,
                "message": message,
                "tts_entity_id": eff_tts,
            },
            blocking=blocking,
        )
    else:
        other_speakers = fallback_speakers
    if other_speakers and hass.services.has_service("tts", "speak"):
        await hass.services.async_call(
            "tts",
            "speak",
            {
                ATTR_ENTITY_ID: eff_tts,
                "media_player_entity_id": other_speakers,
                "message": message,
                "cache": True,
            },
            blocking=blocking,
        )


async def _async_execute_announce_with_fallback(
    hass: HomeAssistant,
    speakers: list[str],
    satellites: list[str],
    fallback_speakers: list[str],
    *,
    message: str,
    media_url: str,
    tts_entity: str,
    blocking: bool,
) -> None:
    if satellites and hass.services.has_service("assist_satellite", "announce"):
        sat_payload: dict[str, Any] = {
            ATTR_ENTITY_ID: satellites,
            **({"media_id": media_url} if media_url else {"message": message}),
        }
        try:
            async with asyncio.timeout(_SAT_ANNOUNCE_TIMEOUT_S):
                await hass.services.async_call(
                    "assist_satellite", "announce", sat_payload, blocking=True
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "assist_satellite.announce failed on %s, falling back: %s", satellites, err
            )
            fallback_speakers.extend(
                spk
                for spk in speakers
                if spk
                and not spk.startswith("assist_satellite.")
                and spk not in fallback_speakers
            )

    if not fallback_speakers:
        return
    if media_url:
        await _async_announce_media_url_on_fallbacks(
            hass, fallback_speakers, media_url, blocking=blocking
        )
    elif message:
        await _async_speak_tts_on_fallbacks(
            hass, fallback_speakers, message, tts_entity, blocking=blocking
        )


async def async_announce_on_targets(
    hass: HomeAssistant,
    speakers: list[str],
    message: str = "",
    media_url: str = "",
    tts_entity: str = "",
    blocking: bool = False,
) -> None:
    """Route announcements through `assist_satellite.announce` first, deduplicating by `device_id`."""
    if not speakers or (not message and not media_url):
        return

    has_sat_announce = hass.services.has_service("assist_satellite", "announce")
    satellites, fallback_speakers = _partition_announce_targets(
        hass, speakers, has_sat_announce=has_sat_announce
    )
    coro = _async_execute_announce_with_fallback(
        hass,
        speakers,
        satellites,
        fallback_speakers,
        message=message,
        media_url=media_url,
        tts_entity=tts_entity,
        blocking=blocking,
    )
    if not blocking and satellites and has_sat_announce:
        hass.async_create_background_task(coro, "latter_announce_with_fallback")
        return
    await coro
