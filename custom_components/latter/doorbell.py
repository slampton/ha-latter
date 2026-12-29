"""Doorbell target resolution, ring auto-detection, camera popup reflex, listen stream, and push-to-talk replies."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
import logging
import math
import time
from typing import Any, Final

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
)
from homeassistant.util import dt as dt_util

from .cameras.audio_streams import (
    async_stop_device_audio,
    get_camera_audio_manager,
)
from .const import DOMAIN, DOORBELL_NOISE_REDUCTION_LEVELS, normalize_noise_reduction
from .hub_registry import get_area_state_index, resolve_entity_display_name
from .identity import esphome_service
from .media.tts_queue import async_announce_on_targets, resolve_default_tts_entity
from .protocol_codec import utf8_safe_truncate
from .protocol_specs import PROTOCOL_LIMITS

_LOGGER = logging.getLogger(__name__)

_RING_KEYWORDS: Final[tuple[str, ...]] = (
    "doorbell",
    "visitor",
    "ring",
    "ding",
    "chime_button",
    "button_press",
)

_EXCLUDE_KEYWORDS: Final[tuple[str, ...]] = (
    "motion",
    "person",
    "package",
    "vehicle",
    "animal",
    "pet",
    "light",
    "dark",
    "battery",
    "tamper",
    "wifi",
    "signal",
    "volume",
    "status",
    "chime_duration",
    "chime_type",
)

_MIN_DOOR_SPEAKER_VOL: Final = 0.25
_BOOSTED_DOOR_SPEAKER_VOL: Final = 0.80
_RING_COOLDOWN_S: Final = 15.0
_EVENT_FRESHNESS_S: Final = 15.0
_ALERT_TITLE_MAX_BYTES: Final = PROTOCOL_LIMITS["notify_title_max_bytes"]
_ALERT_MSG_MAX_BYTES: Final = PROTOCOL_LIMITS["notify_message_max_bytes"]
_ALERT_DURATION_S: Final = 20
_DEFAULT_QUICK_REPLY: Final = "Please leave the package at the door, thank you."
_DOOR_SPK_START_WAIT_S: Final = 1.5
_DOOR_SPK_ACTIVE_STATES: Final[frozenset[str]] = frozenset({"playing", "buffering"})
_DOOR_SPK_DONE_STATES: Final[frozenset[str]] = frozenset(
    {"idle", "off", "paused", "standby", STATE_UNAVAILABLE, STATE_UNKNOWN}
)


def resolve_doorbell_targets(
    hass: HomeAssistant,
    camera_entity_id: str | None,
    volume_overrides: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve the door speaker `media_player` for a camera strictly by explicit override or exact `device_id`."""
    info: dict[str, Any] = {
        "camera_entity": "",
        "friendly_name": "Camera",
        "door_speaker": "",
        "platform": "",
        "tts_lead_in": False,
        "area_id": "",
    }
    if not camera_entity_id:
        return info

    cam_ent = camera_entity_id.strip()
    info["camera_entity"] = cam_ent
    cam_state = hass.states.get(cam_ent)
    if cam_state is not None:
        info["friendly_name"] = resolve_entity_display_name(hass, cam_ent, cam_state)

    if volume_overrides and cam_ent in volume_overrides:
        mapped_spk = str(volume_overrides[cam_ent]).strip()
        if mapped_spk.startswith("media_player."):
            info["door_speaker"] = mapped_spk

    ent_reg = er.async_get(hass)
    cam_entry = ent_reg.async_get(cam_ent)
    if cam_entry is not None:
        info["platform"] = str(cam_entry.platform or "")
        if cam_entry.device_id and not info["door_speaker"]:
            for sib in er.async_entries_for_device(ent_reg, cam_entry.device_id):
                if not sib.disabled_by and sib.domain == "media_player":
                    info["door_speaker"] = sib.entity_id
                    break

    spk_entry = (
        ent_reg.async_get(info["door_speaker"]) if info["door_speaker"] else None
    )
    info["tts_lead_in"] = info["platform"] == "unifiprotect" or bool(
        spk_entry is not None and spk_entry.platform == "unifiprotect"
    )
    info["area_id"] = (
        get_area_state_index(hass).resolve_entity_area_id(cam_ent) or ""
    )
    return info


def _entry_matches_ring_sensor(reg_ent: er.RegistryEntry) -> bool:
    if reg_ent.disabled_by is not None or reg_ent.domain not in (
        "binary_sensor",
        "event",
    ):
        return False
    meta_low = " ".join(
        filter(
            None,
            [
                reg_ent.entity_id.lower(),
                str(reg_ent.translation_key or "").lower(),
                str(reg_ent.original_device_class or "").lower(),
                str(reg_ent.device_class or "").lower(),
                str(reg_ent.original_name or "").lower(),
            ],
        )
    )
    return any(k in meta_low for k in _RING_KEYWORDS) and not any(
        ex in meta_low for ex in _EXCLUDE_KEYWORDS
    )


def resolve_doorbell_ring_entities(
    hass: HomeAssistant, camera_entities: list[str]
) -> dict[str, str]:
    """Discover sibling doorbell ring / visitor `binary_sensor` or `event` entities for configured cameras."""
    if not camera_entities:
        return {}

    ent_reg = er.async_get(hass)
    ring_to_cam: dict[str, str] = {}
    for cam_ent in camera_entities:
        if not cam_ent or not cam_ent.startswith("camera."):
            continue
        cam_entry = ent_reg.async_get(cam_ent)
        cam_dev_id = cam_entry.device_id if cam_entry else None
        if not cam_dev_id:
            continue

        event_matches: list[str] = []
        binary_matches: list[str] = []
        for reg_ent in er.async_entries_for_device(ent_reg, cam_dev_id):
            if not _entry_matches_ring_sensor(reg_ent):
                continue
            if reg_ent.domain == "event":
                event_matches.append(reg_ent.entity_id)
            else:
                binary_matches.append(reg_ent.entity_id)

        for ent_id in event_matches or binary_matches:
            ring_to_cam[ent_id] = cam_ent

    return ring_to_cam


def _cancel_pending_reply(coordinator: Any) -> None:
    prev_task = coordinator.doorbell_reply_task
    if (
        prev_task is not None
        and not prev_task.done()
        and prev_task is not asyncio.current_task()
    ):
        prev_task.cancel()
    coordinator.doorbell_reply_task = None
    coordinator.doorbell_reply_resume_listen = False


def _select_intercom_camera(
    coordinator: Any, camera_entity: str | None, camera_index: int | None
) -> str:
    cams = list(coordinator.visible_camera_entities or ())
    explicit_cam = (camera_entity or "").strip()
    if explicit_cam and explicit_cam not in set(cams):
        raise ServiceValidationError(
            f"Camera '{explicit_cam}' is not configured as visible on {coordinator.device_title}.",
            translation_domain=DOMAIN,
            translation_key="not_supported",
        )
    if camera_index is not None and cams and not isinstance(camera_index, bool):
        try:
            idx = max(0, min(len(cams) - 1, int(camera_index)))
            coordinator.active_carousel_camera = cams[idx]
        except (TypeError, ValueError):
            pass

    cam_set = set(cams)
    active_cam = coordinator.active_carousel_camera if coordinator.active_carousel_camera in cam_set else ""
    default_cam = coordinator.camera_entity if coordinator.camera_entity in cam_set else ""
    cam_ent = explicit_cam or active_cam or default_cam or (cams[0] if cams else "")
    if cam_ent:
        coordinator.active_carousel_camera = cam_ent
    return cam_ent


async def _async_stop_local_speaker(hass: HomeAssistant, local_spk: str) -> None:
    if not local_spk:
        return
    try:
        await hass.services.async_call(
            "media_player", "media_stop", {ATTR_ENTITY_ID: local_spk}, blocking=False
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Doorbell media_stop on %s skipped: %s", local_spk, err)


async def _async_boost_door_speaker_if_quiet(
    hass: HomeAssistant, door_spk: str
) -> float | None:
    mp_st = hass.states.get(door_spk)
    if mp_st is None:
        return None
    cur_vol = mp_st.attributes.get("volume_level")
    if cur_vol is None or isinstance(cur_vol, bool):
        return None
    try:
        f_vol = float(cur_vol)
    except (TypeError, ValueError):
        return None
    if math.isfinite(f_vol) and f_vol < _MIN_DOOR_SPEAKER_VOL:
        try:
            await hass.services.async_call(
                "media_player",
                "volume_set",
                {ATTR_ENTITY_ID: door_spk, "volume_level": _BOOSTED_DOOR_SPEAKER_VOL},
                blocking=True,
            )
            return f_vol
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Doorbell speaker volume boost on %s skipped: %s", door_spk, err)
    return None


async def _async_restore_door_speaker_volume(
    hass: HomeAssistant, door_spk: str, prev_vol: float | None
) -> None:
    if not door_spk or prev_vol is None:
        return
    try:
        await hass.services.async_call(
            "media_player",
            "volume_set",
            {ATTR_ENTITY_ID: door_spk, "volume_level": prev_vol},
            blocking=False,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Doorbell speaker volume restore on %s skipped: %s", door_spk, err)


async def _async_restore_saved_door_speaker_vol(
    hass: HomeAssistant, coordinator: Any
) -> None:
    saved = coordinator.doorbell_saved_speaker_vol
    coordinator.doorbell_saved_speaker_vol = None
    if saved is not None:
        await _async_restore_door_speaker_volume(hass, saved[0], saved[1])


async def async_speak_to_doorbell_speaker(
    hass: HomeAssistant,
    door_spk: str,
    message: str,
    *,
    tts_lead_in: bool = False,
    reraise: bool = False,
) -> float | None:
    """Statelessly boost a quiet door speaker, play TTS, and return prior volume if boosted."""
    clean_spk = str(door_spk or "").strip()
    spoken_text = (message or "").strip() or _DEFAULT_QUICK_REPLY
    if not clean_spk:
        return None
    prev_vol = await _async_boost_door_speaker_if_quiet(hass, clean_spk)
    tts_text = f"... {spoken_text}" if tts_lead_in else spoken_text
    tts_ent = resolve_default_tts_entity(hass)
    try:
        await async_announce_on_targets(
            hass,
            speakers=[clean_spk],
            message=tts_text,
            tts_entity=tts_ent,
            blocking=True,
        )
    except (HomeAssistantError, ServiceValidationError) as err:
        _LOGGER.debug("Doorbell TTS announce to %s failed: %s", clean_spk, err)
        await _async_restore_door_speaker_volume(hass, clean_spk, prev_vol)
        if reraise:
            raise
        return None
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Doorbell TTS announce to %s failed: %s", clean_spk, err)
        await _async_restore_door_speaker_volume(hass, clean_spk, prev_vol)
        return None
    return prev_vol


def async_schedule_door_speaker_restore(
    hass: HomeAssistant,
    coordinator: Any,
    door_spk: str,
    message: str,
    prev_vol: float | None,
) -> None:
    """Restore a temporarily boosted door speaker after stateless Studio quick-reply TTS ends."""
    clean_spk = str(door_spk or "").strip()
    if not clean_spk or prev_vol is None:
        return
    spoken_text = (message or "").strip() or _DEFAULT_QUICK_REPLY
    max_wait_s = max(2.2, min(12.0, len(spoken_text) * 0.1 + 2.0))

    async def _restore_after_tts() -> None:
        await _async_wait_door_speaker_done(hass, clean_spk, max_wait_s)
        await _async_restore_door_speaker_volume(hass, clean_spk, prev_vol)

    coordinator.create_background_task(
        _restore_after_tts(),
        f"latter_doorbell_vol_restore_{coordinator.device_slug}",
    )


async def _async_wait_door_speaker_done(
    hass: HomeAssistant, door_spk: str, max_wait_s: float
) -> None:
    """Wait for `door_spk` to finish playing TTS (bounded by `max_wait_s`)."""
    if not door_spk:
        await asyncio.sleep(min(2.2, max_wait_s))
        return
    started = asyncio.Event()
    finished = asyncio.Event()
    cur_st = hass.states.get(door_spk)
    if cur_st is not None and cur_st.state in _DOOR_SPK_ACTIVE_STATES:
        started.set()

    @callback
    def _on_spk_change(event: Event[EventStateChangedData]) -> None:
        new_st = event.data.get("new_state")
        st_val = new_st.state if new_st is not None else STATE_UNAVAILABLE
        if st_val in _DOOR_SPK_ACTIVE_STATES:
            started.set()
        elif started.is_set() and st_val in _DOOR_SPK_DONE_STATES:
            finished.set()

    unsub = async_track_state_change_event(hass, [door_spk], _on_spk_change)
    try:
        deadline = time.monotonic() + max_wait_s
        if not started.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    started.wait(), timeout=min(_DOOR_SPK_START_WAIT_S, max_wait_s)
                )
        remaining = deadline - time.monotonic()
        if started.is_set():
            if not finished.is_set() and remaining > 0.0:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(finished.wait(), timeout=remaining)
        elif remaining > 0.0:
            await asyncio.sleep(min(1.2, remaining))
    finally:
        unsub()


async def async_reset_doorbell_session(hass: HomeAssistant, coordinator: Any) -> None:
    """Reset doorbell intercom talk/listen state and reap any active FFmpeg audio stream."""
    async with coordinator.doorbell_talk_lock:
        coordinator.cancel_doorbell_listen_watchdog()
        _cancel_pending_reply(coordinator)
        await _async_restore_saved_door_speaker_vol(hass, coordinator)
        prev_state = coordinator.doorbell_talk_state
        coordinator.doorbell_talk_state = "idle"
        await async_stop_device_audio(hass, coordinator.subentry_id)
        if prev_state != "idle":
            coordinator.invalidate_domains("cameras_live")


async def _async_handle_doorbell_talk_locked(
    hass: HomeAssistant,
    coordinator: Any,
    *,
    cam_ent: str,
    local_spk: str,
    target_info: dict[str, Any],
    message: str,
    resume_listen: bool = False,
) -> dict[str, Any]:
    spoken_text = (message or "").strip() or _DEFAULT_QUICK_REPLY
    prev_task = coordinator.doorbell_reply_task
    inherit_resume = False
    if prev_task is not None and not prev_task.done():
        prev_task.cancel()
        inherit_resume = coordinator.doorbell_reply_resume_listen
    was_listening = (
        bool(resume_listen)
        or coordinator.doorbell_talk_state == "listening"
        or (coordinator.doorbell_talk_state == "talking" and inherit_resume)
    )
    coordinator.doorbell_reply_resume_listen = was_listening
    coordinator.doorbell_talk_state = "talking"
    coordinator.invalidate_domains("cameras_live")

    await async_stop_device_audio(hass, coordinator.subentry_id)
    if local_spk and was_listening:
        await _async_stop_local_speaker(hass, local_spk)

    door_spk = target_info["door_speaker"]
    if door_spk:
        prev_vol = await async_speak_to_doorbell_speaker(
            hass,
            door_spk,
            spoken_text,
            tts_lead_in=bool(target_info["tts_lead_in"]),
        )
        if prev_vol is not None:
            saved = coordinator.doorbell_saved_speaker_vol
            if saved is not None and saved[0] != door_spk:
                await _async_restore_saved_door_speaker_vol(hass, coordinator)
            if coordinator.doorbell_saved_speaker_vol is None:
                coordinator.doorbell_saved_speaker_vol = (door_spk, prev_vol)

    max_wait_s = max(2.2, min(12.0, len(spoken_text) * 0.1 + 2.0))

    async def _post_reply_restore() -> None:
        await _async_wait_door_speaker_done(hass, door_spk, max_wait_s)
        async with coordinator.doorbell_talk_lock:
            if coordinator.doorbell_talk_state != "talking":
                return
            await _async_restore_saved_door_speaker_vol(hass, coordinator)
            if was_listening and local_spk:
                cams = set(coordinator.visible_camera_entities or ())
                if cam_ent in cams:
                    await _async_start_camera_audio_listen(
                        hass, coordinator, local_spk, cam_ent
                    )
                    return
            coordinator.doorbell_talk_state = "idle"
            coordinator.doorbell_reply_resume_listen = False
            coordinator.doorbell_reply_task = None
            coordinator.invalidate_domains("cameras_live")

    coordinator.doorbell_reply_task = coordinator.create_background_task(
        _post_reply_restore(),
        f"latter_doorbell_reply_{coordinator.device_slug}",
    )
    return target_info


_LISTEN_CONNECT_WATCHDOG_S: Final[float] = 10.0


async def _async_start_camera_audio_listen(
    hass: HomeAssistant, coordinator: Any, local_spk: str, cam_ent: str
) -> None:
    if not local_spk or not cam_ent:
        return
    coordinator.cancel_doorbell_listen_watchdog()
    _cancel_pending_reply(coordinator)
    await _async_restore_saved_door_speaker_vol(hass, coordinator)
    coordinator.doorbell_talk_state = "listening"
    coordinator.invalidate_domains("cameras_live")
    nr_norm = normalize_noise_reduction(coordinator.doorbell_noise_reduction)
    stream_url = coordinator.build_camera_audio_url(cam_ent, nr_norm, "flac")

    @callback
    def _on_listen_connect_timeout(_now: Any) -> None:
        if (
            coordinator.doorbell_talk_state == "listening"
            and not get_camera_audio_manager(hass).has_active_stream(
                coordinator.subentry_id
            )
        ):
            coordinator.doorbell_talk_state = "idle"
            coordinator.invalidate_domains("cameras_live")

    coordinator.schedule_doorbell_listen_watchdog(
        async_call_later(hass, _LISTEN_CONNECT_WATCHDOG_S, _on_listen_connect_timeout)
    )
    try:
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                ATTR_ENTITY_ID: local_spk,
                "media_content_id": stream_url,
                "media_content_type": "music",
                "announce": True,
            },
            blocking=False,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Failed starting camera audio listen on %s: %s", local_spk, err)
        coordinator.cancel_doorbell_listen_watchdog()
        if coordinator.doorbell_talk_state == "listening":
            coordinator.doorbell_talk_state = "idle"
            coordinator.invalidate_domains("cameras_live")


async def async_execute_doorbell_intercom(
    hass: HomeAssistant,
    coordinator: Any,
    action: str,
    camera_entity: str | None = None,
    message: str = "",
    noise_reduction: str | None = None,
    camera_index: int | None = None,
    resume_listen: bool = False,
) -> dict[str, Any]:
    """Execute a doorbell listen or push-to-talk reply action."""
    act = (action or "").strip().lower()
    async with coordinator.doorbell_talk_lock:
        if (
            noise_reduction
            and (nr_val := noise_reduction.strip().lower())
            in DOORBELL_NOISE_REDUCTION_LEVELS
        ):
            coordinator.doorbell_noise_reduction = nr_val

        cam_ent = _select_intercom_camera(coordinator, camera_entity, camera_index)
        target_info = resolve_doorbell_targets(hass, cam_ent, coordinator.volume_overrides)
        local_spk = coordinator.local_speaker

        if act in ("talk_message", "quick_reply"):
            return await _async_handle_doorbell_talk_locked(
                hass,
                coordinator,
                cam_ent=cam_ent,
                local_spk=local_spk,
                target_info=target_info,
                message=message,
                resume_listen=resume_listen,
            )

        if act == "listen_stop":
            coordinator.cancel_doorbell_listen_watchdog()
            _cancel_pending_reply(coordinator)
            await _async_restore_saved_door_speaker_vol(hass, coordinator)
            coordinator.doorbell_talk_state = "idle"
            coordinator.invalidate_domains("cameras_live")
            await async_stop_device_audio(hass, coordinator.subentry_id)
            await _async_stop_local_speaker(hass, local_spk)
        elif act == "listen_start":
            await _async_start_camera_audio_listen(hass, coordinator, local_spk, cam_ent)
    return target_info


def _is_valid_ring_transition(event: Event[EventStateChangedData]) -> str | None:
    entity_id = event.data.get("entity_id")
    old_state = event.data.get("old_state")
    new_state = event.data.get("new_state")
    if not entity_id or new_state is None or old_state is None:
        return None
    if old_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    if new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, "off") or old_state.state == new_state.state:
        return None
    if entity_id.startswith("binary_sensor.") and new_state.state != "on":
        return None
    if entity_id.startswith("event."):
        ev_dt = dt_util.parse_datetime(new_state.state)
        if ev_dt is None or abs((dt_util.utcnow() - ev_dt).total_seconds()) > _EVENT_FRESHNESS_S:
            return None
    return str(entity_id)


def _resolve_doorbell_camera_label(coordinator: Any, cam_ent: str) -> str:
    cam_configs = coordinator.camera_configs
    if isinstance(cam_configs, dict):
        cfg = cam_configs.get(cam_ent)
        if isinstance(cfg, dict):
            custom = str(cfg.get("label") or "").strip()
            if custom:
                return custom
    cam_st = coordinator.hass.states.get(cam_ent)
    return resolve_entity_display_name(
        coordinator.hass,
        cam_ent,
        cam_st,
        fallback=cam_ent.split(".", 1)[-1].replace("_", " ").title(),
    )


@callback
def bind_coordinator_doorbell_listener(coordinator: Any) -> None:
    """Auto-detect sibling doorbell ring / visitor entities on configured cameras and subscribe."""
    coordinator.replace_doorbell_ring_unsub(None)
    if coordinator.is_ble_tag:
        return

    visible_cams = coordinator.visible_camera_entities
    valid_cams = set(visible_cams)
    now_mono = time.monotonic()
    cooldowns = coordinator.doorbell_ring_cooldown_until
    for stale_cam in [
        cid
        for cid, until_ts in cooldowns.items()
        if cid not in valid_cams or until_ts <= now_mono
    ]:
        cooldowns.pop(stale_cam, None)
    ring_map = resolve_doorbell_ring_entities(coordinator.hass, visible_cams)
    coordinator.set_doorbell_ring_map(ring_map)
    if not ring_map:
        return

    @callback
    def _on_doorbell_ring(event: Event[EventStateChangedData]) -> None:
        entity_id = _is_valid_ring_transition(event)
        if not entity_id:
            return
        cam_ent = coordinator.doorbell_ring_map.get(entity_id) or coordinator.camera_entity
        if not cam_ent:
            return

        now_mono = time.monotonic()
        cooldowns = coordinator.doorbell_ring_cooldown_until
        for expired_cam in [
            cid for cid, until_ts in cooldowns.items() if until_ts <= now_mono
        ]:
            cooldowns.pop(expired_cam, None)
        if now_mono < cooldowns.get(cam_ent, 0.0):
            return
        cooldowns[cam_ent] = now_mono + _RING_COOLDOWN_S

        cam_friendly = _resolve_doorbell_camera_label(coordinator, cam_ent)
        title = "Doorbell Ringing"
        message = f"Visitor at {cam_friendly}"
        # D-068: Critical doorbell rings break through Bedtime; explicit DND (D-076) still silences chime.
        chime_flag = not bool(coordinator.do_not_disturb)

        coordinator.async_dispatch_notification(
            title=title,
            message=message,
            priority="critical",
            duration=_ALERT_DURATION_S,
            chime=chime_flag,
            camera_entity=cam_ent,
        )

        esp_notify_svc = esphome_service(
            coordinator.hass, coordinator.esphome_device_id, "latter_show_notification"
        )
        if esp_notify_svc:
            payload = {
                "title": utf8_safe_truncate(title, _ALERT_TITLE_MAX_BYTES),
                "message": utf8_safe_truncate(message, _ALERT_MSG_MAX_BYTES),
                "priority": "critical",
                "duration": _ALERT_DURATION_S,
                "chime": chime_flag,
                "camera_url": coordinator.alert_camera_url,
                "camera_entity": coordinator.alert_camera_entity,
                "alert_id": coordinator.alert_id,
            }

            async def _async_push_doorbell_popup() -> None:
                try:
                    await coordinator.hass.services.async_call(
                        "esphome", esp_notify_svc, payload, blocking=True
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("Doorbell esphome.%s push failed: %s", esp_notify_svc, err)

            coordinator.create_background_task(
                _async_push_doorbell_popup(),
                f"latter_doorbell_notify_{coordinator.device_slug}",
            )

    coordinator.replace_doorbell_ring_unsub(
        async_track_state_change_event(
            coordinator.hass,
            list(ring_map.keys()),
            _on_doorbell_ring,
        )
    )
