"""Two-way synchronization between Latter on-device timers and Home Assistant `timer_list`."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from ..identity import find_device_entity_by_suffix

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)

TIMER_LIST_DOMAIN: Final = "timer_list"
SVC_CREATE_TIMER: Final = "create_timer"
SVC_PAUSE_TIMER: Final = "pause_timer"
SVC_UNPAUSE_TIMER: Final = "unpause_timer"
SVC_CANCEL_TIMER: Final = "cancel_timer"
SVC_ADD_TIME: Final = "add_time"
SVC_SUBTRACT_TIME: Final = "subtract_time"
SVC_GET_TIMERS: Final = "get_timers"

_SIMPLE_TIMER_SERVICES: Final[dict[str, str]] = {
    "pause": SVC_PAUSE_TIMER,
    "resume": SVC_UNPAUSE_TIMER,
    "cancel": SVC_CANCEL_TIMER,
}


def resolve_bound_timer_list_entity(
    hass: HomeAssistant, esphome_device_id: str | None
) -> str | None:
    """Return the bound ESPHome satellite's `timer_list.<slug>_timers` entity ID, if enabled."""
    return find_device_entity_by_suffix(
        hass,
        esphome_device_id,
        TIMER_LIST_DOMAIN,
        ("",),
        unique_id_suffixes=("-timer_list",),
    )


def _extract_created_timer_id(resp: Any, tl_entity: str) -> str:
    if not isinstance(resp, Mapping):
        return ""
    direct = resp.get("timer_id")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    scoped = resp.get(tl_entity)
    if isinstance(scoped, Mapping):
        nested = scoped.get("timer_id")
        if isinstance(nested, str) and nested.strip():
            return nested.strip()
    return ""


def _extract_timer_ids(resp: Any, tl_entity: str) -> list[str]:
    if not isinstance(resp, Mapping):
        return []
    raw_timers: Any = resp.get("timers")
    if not isinstance(raw_timers, list):
        scoped = resp.get(tl_entity)
        raw_timers = scoped.get("timers") if isinstance(scoped, Mapping) else None
    if not isinstance(raw_timers, list):
        return []
    out: list[str] = []
    for item in raw_timers:
        if isinstance(item, Mapping):
            tid = str(item.get("timer_id") or "").strip()
            if tid:
                out.append(tid)
    return out


def _evict_slot_timer_id(coord: LatterCoordinator, slot: int, timer_id: str) -> None:
    coord.slot_timer_ids.pop(slot, None)
    if not timer_id:
        return
    stale_slots = [k for k, v in coord.slot_timer_ids.items() if v == timer_id]
    for k in stale_slots:
        coord.slot_timer_ids.pop(k, None)


async def _async_start_timer(
    coord: LatterCoordinator,
    tl_entity: str,
    slot: int,
    duration_sec: int,
    name: str,
) -> None:
    if duration_sec <= 0 or not coord.hass.services.has_service(
        TIMER_LIST_DOMAIN, SVC_CREATE_TIMER
    ):
        return
    payload: dict[str, Any] = {
        "entity_id": tl_entity,
        "duration": duration_sec,
    }
    clean_name = name.strip()
    if clean_name:
        payload["name"] = clean_name
    try:
        resp = await coord.hass.services.async_call(
            TIMER_LIST_DOMAIN,
            SVC_CREATE_TIMER,
            payload,
            blocking=True,
            return_response=True,
        )
    except (ServiceValidationError, HomeAssistantError) as err:
        _LOGGER.debug(
            "Failed to create timer_list entry for %s (%s): %s",
            coord.device_slug,
            tl_entity,
            err,
        )
        return
    created_id = _extract_created_timer_id(resp, tl_entity)
    if created_id:
        coord.slot_timer_ids[slot] = created_id


async def _async_mutate_timer(
    coord: LatterCoordinator,
    tl_entity: str,
    action: str,
    slot: int,
    timer_id: str,
    delta_sec: int,
) -> None:
    eff_id = timer_id.strip() or coord.slot_timer_ids.get(slot, "")
    if action == "cancel":
        _evict_slot_timer_id(coord, slot, eff_id)
    if not eff_id:
        return

    payload: dict[str, Any] = {
        "entity_id": tl_entity,
        "timer_id": eff_id,
    }
    if action in _SIMPLE_TIMER_SERVICES:
        svc_name = _SIMPLE_TIMER_SERVICES[action]
    elif action == "add_time":
        if delta_sec == 0:
            return
        svc_name = SVC_ADD_TIME if delta_sec > 0 else SVC_SUBTRACT_TIME
        payload["duration"] = abs(delta_sec)
    else:
        return

    if not coord.hass.services.has_service(TIMER_LIST_DOMAIN, svc_name):
        return
    try:
        await coord.hass.services.async_call(
            TIMER_LIST_DOMAIN, svc_name, payload, blocking=True
        )
    except ServiceValidationError as err:
        if getattr(err, "translation_key", "") == "timer_not_found":
            _evict_slot_timer_id(coord, slot, eff_id)
        _LOGGER.debug(
            "timer_list.%s ignored for %s (%s, id=%s): %s",
            svc_name,
            coord.device_slug,
            tl_entity,
            eff_id,
            err,
        )
    except HomeAssistantError as err:
        _LOGGER.debug(
            "timer_list.%s failed for %s (%s, id=%s): %s",
            svc_name,
            coord.device_slug,
            tl_entity,
            eff_id,
            err,
        )


async def async_execute_timer_action(
    coord: LatterCoordinator,
    *,
    action: str,
    slot: int,
    timer_id: str,
    duration_sec: int,
    delta_sec: int,
    name: str,
) -> None:
    """Mirror an on-device touchscreen timer action onto the bound `timer_list` entity."""
    norm_action = action.strip().lower()
    if norm_action not in ("start", "pause", "resume", "cancel", "add_time"):
        return

    async with coord.timer_sync_lock:
        tl_entity = resolve_bound_timer_list_entity(
            coord.hass, coord.esphome_device_id
        )
        if not tl_entity:
            if norm_action == "cancel":
                _evict_slot_timer_id(coord, slot, timer_id.strip())
            return
        if norm_action == "start":
            await _async_start_timer(coord, tl_entity, slot, duration_sec, name)
            return
        await _async_mutate_timer(
            coord, tl_entity, norm_action, slot, timer_id, delta_sec
        )


async def async_cancel_all_bound_timers(coord: LatterCoordinator) -> None:
    """Cancel all active and paused timers on the bound `timer_list` entity."""
    async with coord.timer_sync_lock:
        remembered_ids = list(coord.slot_timer_ids.values())
        coord.slot_timer_ids.clear()

        tl_entity = resolve_bound_timer_list_entity(
            coord.hass, coord.esphome_device_id
        )
        if not tl_entity or not coord.hass.services.has_service(
            TIMER_LIST_DOMAIN, SVC_CANCEL_TIMER
        ):
            return

        timer_ids: list[str] = []
        if coord.hass.services.has_service(TIMER_LIST_DOMAIN, SVC_GET_TIMERS):
            try:
                resp = await coord.hass.services.async_call(
                    TIMER_LIST_DOMAIN,
                    SVC_GET_TIMERS,
                    {"entity_id": tl_entity, "status": ["active", "paused"]},
                    blocking=True,
                    return_response=True,
                )
                timer_ids.extend(_extract_timer_ids(resp, tl_entity))
            except (ServiceValidationError, HomeAssistantError) as err:
                _LOGGER.debug(
                    "timer_list.get_timers failed for %s (%s): %s",
                    coord.device_slug,
                    tl_entity,
                    err,
                )

        seen: set[str] = set()
        for tid in (*timer_ids, *remembered_ids):
            clean_tid = str(tid or "").strip()
            if not clean_tid or clean_tid in seen:
                continue
            seen.add(clean_tid)
            try:
                await coord.hass.services.async_call(
                    TIMER_LIST_DOMAIN,
                    SVC_CANCEL_TIMER,
                    {"entity_id": tl_entity, "timer_id": clean_tid},
                    blocking=True,
                )
            except (ServiceValidationError, HomeAssistantError) as err:
                _LOGGER.debug(
                    "timer_list.cancel_timer ignored for %s (%s, id=%s): %s",
                    coord.device_slug,
                    tl_entity,
                    clean_tid,
                    err,
                )
