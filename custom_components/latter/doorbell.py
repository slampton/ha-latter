"""Doorbell target resolution, ring auto-detection, camera popup reflex, and quick replies."""

from __future__ import annotations

import asyncio
from collections import deque
import contextlib
from dataclasses import dataclass, field
import logging
import secrets
import time
from typing import Any, Final
from weakref import WeakKeyDictionary

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util

from .cameras.capabilities import (
    resolve_camera_label,
    resolve_doorbell_targets as resolve_doorbell_targets,
)
from .identity import esphome_service
from .media.tts_queue import async_announce_on_targets, resolve_default_tts_entity
from .protocol_codec import parse_opt_float, utf8_safe_truncate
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


@dataclass(slots=True)
class _SpeakerLeaseState:
    """Per-entity lock, active lease tokens, and original pre-boost volume."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    leases: set[str] = field(default_factory=set)
    original_vol: float | None = None
    quick_reply_tokens: deque[str] = field(default_factory=deque)


class DoorSpeakerVolumeLease:
    """Refcounted per-speaker volume boost/restore manager preventing Quick Reply vs 2-way races."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Bind volume lease manager to `hass`."""
        self._hass = hass
        self._speakers: dict[str, _SpeakerLeaseState] = {}

    def _state_for(self, door_spk: str) -> _SpeakerLeaseState:
        st = self._speakers.get(door_spk)
        if st is None:
            st = _SpeakerLeaseState()
            self._speakers[door_spk] = st
        return st

    async def async_acquire(
        self, door_spk: str, *, quick_reply: bool = False
    ) -> tuple[str, float | None]:
        """Acquire a volume lease on `door_spk`, boosting `< 0.25 -> 0.80` once on first lease."""
        clean_spk = str(door_spk or "").strip()
        if not clean_spk:
            return ("", None)
        entry = self._state_for(clean_spk)
        lease_id = f"vol_{secrets.token_hex(6)}"
        async with entry.lock:
            if not entry.leases:
                entry.original_vol = None
                mp_st = self._hass.states.get(clean_spk)
                f_vol = (
                    parse_opt_float(mp_st.attributes.get("volume_level"))
                    if mp_st is not None
                    else None
                )
                if f_vol is not None and f_vol < _MIN_DOOR_SPEAKER_VOL:
                    try:
                        await self._hass.services.async_call(
                            "media_player",
                            "volume_set",
                            {
                                ATTR_ENTITY_ID: clean_spk,
                                "volume_level": _BOOSTED_DOOR_SPEAKER_VOL,
                            },
                            blocking=True,
                        )
                        entry.original_vol = f_vol
                    except Exception as err:  # noqa: BLE001
                        _LOGGER.debug(
                            "Doorbell speaker volume boost on %s skipped: %s",
                            clean_spk,
                            err,
                        )
            entry.leases.add(lease_id)
            if quick_reply and entry.original_vol is not None:
                entry.quick_reply_tokens.append(lease_id)
            return (lease_id, entry.original_vol)

    async def async_release(
        self,
        door_spk: str,
        lease_id: str | None = None,
        *,
        fallback_vol: float | None = None,
        stop_media: bool = False,
    ) -> None:
        """Release one lease on `door_spk`, restoring pre-boost volume when the last lease ends."""
        clean_spk = str(door_spk or "").strip()
        if not clean_spk:
            return
        entry = self._state_for(clean_spk)
        async with entry.lock:
            tok = lease_id
            if not tok and entry.quick_reply_tokens:
                tok = entry.quick_reply_tokens.popleft()
            if tok:
                entry.leases.discard(tok)
                with contextlib.suppress(ValueError):
                    entry.quick_reply_tokens.remove(tok)
            if stop_media and not entry.leases:
                with contextlib.suppress(Exception):
                    await self._hass.services.async_call(
                        "media_player",
                        "media_stop",
                        {ATTR_ENTITY_ID: clean_spk},
                        blocking=False,
                    )
            if entry.leases:
                return
            restore_vol = (
                entry.original_vol if entry.original_vol is not None else fallback_vol
            )
            entry.original_vol = None
            entry.quick_reply_tokens.clear()
            if restore_vol is not None:
                try:
                    await self._hass.services.async_call(
                        "media_player",
                        "volume_set",
                        {ATTR_ENTITY_ID: clean_spk, "volume_level": restore_vol},
                        blocking=False,
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug(
                        "Doorbell speaker volume restore on %s skipped: %s",
                        clean_spk,
                        err,
                    )


_VOLUME_LEASES: WeakKeyDictionary[HomeAssistant, DoorSpeakerVolumeLease] = (
    WeakKeyDictionary()
)


def get_door_speaker_volume_lease(hass: HomeAssistant) -> DoorSpeakerVolumeLease:
    """Return the per-`HomeAssistant` shared `DoorSpeakerVolumeLease` coordinator."""
    mgr = _VOLUME_LEASES.get(hass)
    if mgr is None:
        mgr = DoorSpeakerVolumeLease(hass)
        _VOLUME_LEASES[hass] = mgr
    return mgr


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


async def async_speak_to_doorbell_speaker(
    hass: HomeAssistant,
    door_spk: str,
    message: str,
    *,
    tts_lead_in: bool = False,
    reraise: bool = False,
) -> float | None:
    """Acquire a refcounted door-speaker volume boost lease, play TTS, and return prior volume if boosted."""
    clean_spk = str(door_spk or "").strip()
    spoken_text = (message or "").strip() or _DEFAULT_QUICK_REPLY
    if not clean_spk:
        return None
    lease_mgr = get_door_speaker_volume_lease(hass)
    lease_id, prev_vol = await lease_mgr.async_acquire(clean_spk, quick_reply=True)
    if prev_vol is None and lease_id:
        await lease_mgr.async_release(clean_spk, lease_id)
        lease_id = ""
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
        if lease_id:
            await lease_mgr.async_release(clean_spk, lease_id)
        if reraise:
            raise
        return None
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Doorbell TTS announce to %s failed: %s", clean_spk, err)
        if lease_id:
            await lease_mgr.async_release(clean_spk, lease_id)
        return None
    return prev_vol


def async_schedule_door_speaker_restore(
    hass: HomeAssistant,
    coordinator: Any,
    door_spk: str,
    message: str,
    prev_vol: float | None,
) -> None:
    """Release a quick-reply door-speaker volume lease after TTS playback finishes."""
    clean_spk = str(door_spk or "").strip()
    if not clean_spk or prev_vol is None:
        return
    spoken_text = (message or "").strip() or _DEFAULT_QUICK_REPLY
    max_wait_s = max(2.2, min(12.0, len(spoken_text) * 0.1 + 2.0))
    lease_mgr = get_door_speaker_volume_lease(hass)

    async def _restore_after_tts() -> None:
        await _async_wait_door_speaker_done(hass, clean_spk, max_wait_s)
        await lease_mgr.async_release(clean_spk, fallback_vol=prev_vol)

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


def _is_valid_ring_transition(event: Event[EventStateChangedData]) -> str | None:
    entity_id = event.data.get("entity_id")
    old_state = event.data.get("old_state")
    new_state = event.data.get("new_state")
    if not entity_id or new_state is None:
        return None
    if new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, "off"):
        return None
    if old_state is not None and old_state.state == new_state.state:
        return None
    if entity_id.startswith("event."):
        # HA `event.*` entities boot as `unknown` until their first firing; rely on
        # the ISO-8601 timestamp freshness window so the first ring after startup fires
        # while stale reconnect replays (`unavailable` -> old timestamp) stay ignored.
        ev_dt = dt_util.parse_datetime(new_state.state)
        if ev_dt is None:
            return None
        ev_utc = dt_util.as_utc(ev_dt)
        if abs((dt_util.utcnow() - ev_utc).total_seconds()) > _EVENT_FRESHNESS_S:
            return None
        return str(entity_id)
    if old_state is None or old_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    if entity_id.startswith("binary_sensor.") and new_state.state != "on":
        return None
    return str(entity_id)


@callback
def bind_coordinator_doorbell_listener(coordinator: Any) -> None:
    """Auto-detect sibling doorbell ring / visitor entities on configured cameras and subscribe."""
    ic = coordinator.intercom
    ic.replace_doorbell_ring_unsub(None)
    if coordinator.is_ble_tag:
        return

    visible_cams = coordinator.cfg.visible_camera_entities
    valid_cams = set(visible_cams)
    now_mono = time.monotonic()
    cooldowns = ic.doorbell_ring_cooldown_until
    for stale_cam in [
        cid
        for cid, until_ts in cooldowns.items()
        if cid not in valid_cams or until_ts <= now_mono
    ]:
        cooldowns.pop(stale_cam, None)
    ring_map = resolve_doorbell_ring_entities(coordinator.hass, visible_cams)
    ic.set_doorbell_ring_map(ring_map)
    if not ring_map:
        return

    @callback
    def _on_doorbell_ring(event: Event[EventStateChangedData]) -> None:
        entity_id = _is_valid_ring_transition(event)
        if not entity_id:
            return
        cam_ent = ic.doorbell_ring_map.get(entity_id) or coordinator.cfg.camera_entity
        if not cam_ent:
            return

        now_mono = time.monotonic()
        cooldowns = ic.doorbell_ring_cooldown_until
        for expired_cam in [
            cid for cid, until_ts in cooldowns.items() if until_ts <= now_mono
        ]:
            cooldowns.pop(expired_cam, None)
        if now_mono < cooldowns.get(cam_ent, 0.0):
            return
        cooldowns[cam_ent] = now_mono + _RING_COOLDOWN_S

        cam_friendly = resolve_camera_label(
            coordinator.hass, cam_ent, coordinator.cfg.camera_configs
        )
        title = "Doorbell Ringing"
        message = f"Visitor at {cam_friendly}"
        # D-068: Critical doorbell rings break through Bedtime; explicit DND (D-076) still silences chime.
        chime_flag = not bool(coordinator.prefs.do_not_disturb)

        coordinator.intercom.async_dispatch_notification(
            title=title,
            message=message,
            priority="critical",
            duration=_ALERT_DURATION_S,
            chime=chime_flag,
            camera_entity=cam_ent,
        )

        transport = getattr(coordinator, "transport", None)
        check_q = getattr(transport, "check_ota_quarantine", None)
        esp_notify_svc = (
            None
            if (callable(check_q) and check_q("latter_show_notification"))
            else esphome_service(
                coordinator.hass,
                coordinator.esphome_device_id,
                "latter_show_notification",
            )
        )
        if esp_notify_svc:
            payload = {
                "title": utf8_safe_truncate(title, _ALERT_TITLE_MAX_BYTES),
                "message": utf8_safe_truncate(message, _ALERT_MSG_MAX_BYTES),
                "priority": "critical",
                "duration": _ALERT_DURATION_S,
                "chime": chime_flag,
                "camera_url": ic.alert_camera_url,
                "camera_entity": ic.alert_camera_entity,
                "alert_id": ic.alert_id,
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

    ic.replace_doorbell_ring_unsub(
        async_track_state_change_event(
            coordinator.hass,
            list(ring_map.keys()),
            _on_doorbell_ring,
        )
    )
