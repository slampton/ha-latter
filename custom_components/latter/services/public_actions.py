"""Registration and flattened handlers for the 7 public Latter user actions."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import time

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, config_validation as cv
from homeassistant.util import dt as dt_util
from homeassistant.util.json import JsonObjectType, JsonValueType
import probatio as vol

from ..areas.registry import resolve_person_area_and_distance
from ..const import (
    CONF_BLE_SCANNER_OFFSETS,
    DOMAIN,
    PUBLIC_SERVICES,
    SERVICE_DUMP_BLE_DIAGNOSTICS,
    SERVICE_INTERCOM_BROADCAST,
    SERVICE_NAVIGATE,
    SERVICE_NOTIFY,
    SERVICE_RESET_DEVICE,
    SERVICE_SET_ACTIVE_AREA,
    SERVICE_SET_ACTIVE_SPEAKER,
    TargetKind,
    target_kind,
)
from ..coordinator import LatterCoordinator
from ..groups.device_groups import async_reset_device
from ..hub_registry import iter_coordinators, peek_global_config
from ..identity import esphome_service
from ..media.tts_queue import async_announce_on_targets, resolve_assist_satellite_entity
from ..presence.ble_registry import current_ble_scanners, resolve_scanner_area_id
from ..protocol_codec import parse_bool, parse_int, utf8_safe_truncate
from ..protocol_specs import PROTOCOL_LIMITS, normalize_navigate_route
from ..studio.settings_cleaners import system_settings_view
from .rpc_slots import (
    BASE_TARGET_FIELDS,
    async_execute_intercom_broadcast,
    require_admin_if_user_call,
    resolve_coordinator_from_call,
    resolve_occupied_area_ids,
)

_LOGGER = logging.getLogger(__name__)

_MIN_NOTIFY_DURATION_S = PROTOCOL_LIMITS["notify_duration_min_s"]
_MAX_NOTIFY_DURATION_S = PROTOCOL_LIMITS["notify_duration_max_s"]
_DEFAULT_NOTIFY_DURATION_S = PROTOCOL_LIMITS["notify_duration_default_s"]
_MAX_TITLE_UTF8_BYTES = PROTOCOL_LIMITS["notify_title_max_bytes"]
_MAX_MESSAGE_UTF8_BYTES = PROTOCOL_LIMITS["notify_message_max_bytes"]


@dataclass(slots=True)
class _NotifyEnvelope:
    """Normalized notification fields shared across targeted display coordinators."""

    title: str
    message: str
    priority: str
    duration: int
    card_chime: bool
    is_announce: bool
    cam_ent: str | None


def _resolve_display_targets(
    hass: HomeAssistant, call: ServiceCall
) -> tuple[list[LatterCoordinator], TargetKind]:
    """Resolve display `LatterCoordinator` targets and target kind for display actions."""
    raw_target = str(call.data.get("target_device") or "").strip()
    target_low = raw_target.lower()
    kind = target_kind(raw_target)

    all_coords = [
        c for c in iter_coordinators(hass) if not c.is_ble_tag
    ]
    if kind == "all":
        return list(all_coords), kind
    if kind in ("occupied_areas", "person"):
        occupied_areas = resolve_occupied_area_ids(hass, kind, target_low)
        return [
            c
            for c in all_coords
            if (
                kind == "person"
                and c.presence.assigned_person.lower() == target_low
                and not c.presence.is_device_away()
            )
            or (
                c.presence.active_area_id
                and c.presence.active_area_id in occupied_areas
            )
        ], kind
    return [resolve_coordinator_from_call(hass, call)], kind


async def _async_deliver_notify_to_coord(
    hass: HomeAssistant, coord: LatterCoordinator, env: _NotifyEnvelope
) -> None:
    """Deliver a single toast notification and optional TTS announcement to `coord`."""
    in_bedtime = bool(
        not coord.is_ble_tag
        and coord.get_device_pref("bedtime_active")
    )
    in_dnd = bool(
        not coord.is_ble_tag
        and coord.prefs.do_not_disturb
    )
    dnd_allow_crit = bool(coord.get_device_pref("dnd_allow_critical"))
    prio = env.priority if env.priority in ("normal", "warning", "critical") else "normal"
    if in_dnd and not (prio == "critical" and (dnd_allow_crit or env.cam_ent)):
        return

    suppress_quiet = (in_bedtime and env.priority != "critical") or (
        in_dnd and bool(env.cam_ent)
    )
    coord_chime = False if suppress_quiet else env.card_chime
    coord.intercom.async_dispatch_notification(
        title=env.title,
        message=env.message,
        priority=env.priority,
        duration=env.duration,
        chime=coord_chime,
        camera_entity=env.cam_ent,
    )

    is_reachable = (
        not coord.transport.is_hibernating
        and not coord.transport.is_transport_unavailable()
    )
    quarantined = bool(
        is_reachable
        and hasattr(coord.transport, "check_ota_quarantine")
        and coord.transport.check_ota_quarantine("latter_show_notification")
    )
    esp_notify_svc = (
        esphome_service(hass, coord.esphome_device_id, "latter_show_notification")
        if (is_reachable and not quarantined)
        else None
    )
    if esp_notify_svc:
        try:
            await hass.services.async_call(
                "esphome",
                esp_notify_svc,
                {
                    "title": utf8_safe_truncate(env.title, _MAX_TITLE_UTF8_BYTES),
                    "message": utf8_safe_truncate(env.message, _MAX_MESSAGE_UTF8_BYTES),
                    "priority": env.priority,
                    "duration": env.duration,
                    "chime": coord_chime,
                    "camera_url": coord.intercom.alert_camera_url,
                    "camera_entity": coord.intercom.alert_camera_entity,
                    "alert_id": coord.intercom.alert_id,
                },
                blocking=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Direct esphome.%s call skipped: %s", esp_notify_svc, err)

    if is_reachable and env.is_announce and env.message and not suppress_quiet and not in_dnd:
        sat_ent = resolve_assist_satellite_entity(hass, coord.local_speaker, coord)
        target_list = [
            ent
            for ent in dict.fromkeys((sat_ent, coord.local_speaker))
            if ent
        ]
        if target_list:
            await async_announce_on_targets(
                hass,
                speakers=target_list,
                message=env.message,
                blocking=False,
            )


async def _async_handle_notify(call: ServiceCall) -> None:
    """Dispatch a toast notification, chime, and optional camera snapshot to displays."""
    hass = call.hass
    target_coords, _kind = _resolve_display_targets(hass, call)
    if not target_coords:
        return

    data = call.data
    chime = parse_bool(data.get("chime"), default=True)
    is_announce = parse_bool(data.get("announce"), default=False)
    raw_prio = str(data.get("priority") or "normal").strip().lower()
    priority = raw_prio if raw_prio in ("normal", "warning", "critical") else "normal"
    env = _NotifyEnvelope(
        title=str(data.get("title") or "Notification").strip() or "Notification",
        message=str(data.get("message") or "").strip(),
        priority=priority,
        duration=max(
            _MIN_NOTIFY_DURATION_S,
            min(
                _MAX_NOTIFY_DURATION_S,
                parse_int(data.get("duration"), _DEFAULT_NOTIFY_DURATION_S),
            ),
        ),
        card_chime=False if is_announce else chime,
        is_announce=is_announce,
        cam_ent=str(data.get("camera_entity") or "").strip() or None,
    )
    if len(target_coords) == 1:
        await _async_deliver_notify_to_coord(hass, target_coords[0], env)
    else:
        await asyncio.gather(
            *(_async_deliver_notify_to_coord(hass, coord, env) for coord in target_coords)
        )


async def _async_handle_intercom_broadcast(call: ServiceCall) -> ServiceResponse:
    """Execute `latter.intercom_broadcast`."""
    res = await async_execute_intercom_broadcast(call.hass, call.data)
    out: JsonObjectType = {
        "delivered": res["delivered"],
        "targets": list(res["targets"]),
    }
    if isinstance(reason := res.get("reason"), str):
        out["reason"] = reason
    return out


async def _async_handle_set_active_area(call: ServiceCall) -> None:
    """Execute `latter.set_active_area`."""
    coord = resolve_coordinator_from_call(call.hass, call)
    coord.presence.set_active_area(str(call.data["area_id"]), sync_device_registry=True)


async def _async_handle_set_active_speaker(call: ServiceCall) -> None:
    """Execute `latter.set_active_speaker`."""
    speaker = str(call.data["entity_id"])
    transfer_queue = parse_bool(call.data.get("transfer_queue"), default=True)
    coord = resolve_coordinator_from_call(call.hass, call)
    coord.media.async_set_active_speaker(speaker, transfer_queue=transfer_queue)


async def _async_handle_reset_device(call: ServiceCall) -> None:
    """Reset a Latter Device: the settings saved on the device and/or its Latter options."""
    hass = call.hass
    await require_admin_if_user_call(hass, call)
    coord = resolve_coordinator_from_call(hass, call)
    await async_reset_device(
        hass,
        coord,
        device_settings=bool(call.data["device_settings"]),
        latter_options=bool(call.data["latter_options"]),
    )


async def _async_handle_navigate(call: ServiceCall) -> None:
    """Navigate one or more Latter displays to a canonical UI page or subpage."""
    raw_route = call.data.get("route")
    try:
        route = normalize_navigate_route(raw_route)
    except ValueError as err:
        bad_route = str(raw_route or "").strip() or "(empty)"
        raise ServiceValidationError(
            str(err),
            translation_domain=DOMAIN,
            translation_key="invalid_navigate_route",
            translation_placeholders={"route": bad_route},
        ) from err

    hass = call.hass
    target_coords, kind = _resolve_display_targets(hass, call)
    if not target_coords:
        return

    wake = parse_bool(call.data.get("wake"), default=True)
    is_multi_target = kind in ("all", "occupied_areas", "person")

    async def _nav_one(coord: LatterCoordinator) -> None:
        in_bedtime = bool(
            not coord.is_ble_tag
            and coord.get_device_pref("bedtime_active")
        )
        cmd = f"nav_silent:{route}" if (not wake or in_bedtime) else f"nav:{route}"
        await coord.transport.async_send_device_command(cmd, raise_if_offline=not is_multi_target)

    if len(target_coords) == 1:
        await _nav_one(target_coords[0])
    else:
        await asyncio.gather(*(_nav_one(coord) for coord in target_coords))


_SCANNER_STALE_DIAG_S = 90.0


def _build_ble_scanners_diagnostic(
    hass: HomeAssistant, now_mono: float, *, include_untracked: bool
) -> list[JsonValueType]:
    area_reg = ar.async_get(hass)
    raw_offsets = peek_global_config(hass).get(CONF_BLE_SCANNER_OFFSETS, {})
    offsets = (
        {str(k).strip().upper(): float(v) for k, v in raw_offsets.items()}
        if isinstance(raw_offsets, dict)
        else {}
    )
    rows: list[JsonValueType] = []
    for scanner in current_ble_scanners(hass):
        source = str(getattr(scanner, "source", "") or "").strip().upper()
        if not source:
            continue
        area_id = resolve_scanner_area_id(hass, source) or ""
        if not include_untracked and not area_id:
            continue
        area_obj = area_reg.async_get_area(area_id) if area_id else None
        dev_adv = getattr(scanner, "discovered_devices_and_advertisement_data", None)
        timestamps = getattr(scanner, "discovered_device_timestamps", None)
        last_age_s: float | None = None
        if isinstance(timestamps, dict) and timestamps:
            newest_ts = max(float(ts) for ts in timestamps.values())
            last_age_s = round(max(0.0, now_mono - newest_ts), 1)
        rows.append(
            {
                "source": source,
                "name": str(getattr(scanner, "name", "") or source),
                "area_id": area_id,
                "area_name": area_obj.name if area_obj else "",
                "floor_id": str(getattr(area_obj, "floor_id", "") or "")
                if area_obj
                else "",
                "offset_db": round(offsets.get(source, 0.0), 1),
                "discovered_count": len(dev_adv) if isinstance(dev_adv, dict) else 0,
                "last_seen_age_s": last_age_s,
                "is_stale": last_age_s is not None and last_age_s > _SCANNER_STALE_DIAG_S,
            }
        )
    return rows


def _build_ble_device_diagnostic(coord: LatterCoordinator) -> JsonObjectType:
    area_name, attrs = coord.presence.get_current_area_and_distance()
    pres = coord.presence
    bt = pres.ble_tracker
    scanner_rows: list[JsonValueType] = (
        list(bt.get_scanner_calibration_telemetry()) if bt is not None else []
    )
    return {
        "title": coord.device_title,
        "kind": "ble_tag" if coord.is_ble_tag else "device",
        "ble_beacon_enabled": pres.native_ble_tracking_enabled,
        "assigned_person": pres.assigned_person,
        "person_carry_rank": coord.person_carry_rank,
        "is_usb_docked": coord.is_usb_docked,
        "area_id": str(attrs.get("area_id") or ""),
        "area_name": str(area_name),
        "floor_id": str(attrs.get("floor_id") or ""),
        "floor_name": str(attrs.get("floor_name") or ""),
        "is_away": coord.presence.is_device_away(),
        "match_method": str(attrs.get("match_method") or ""),
        "closest_scanner": str(attrs.get("closest_proxy") or ""),
        "distance_m": attrs.get("distance_m"),
        "rssi": attrs.get("rssi"),
        "raw_rssi": attrs.get("raw_rssi"),
        "ref_power_dbm": attrs.get("ref_power_dbm"),
        "attenuation": pres.ble_attenuation,
        "max_radius_m": pres.ble_max_radius_m,
        "away_timeout_s": pres.ble_away_timeout_s,
        "packets_seen": int(bt.packets_seen) if bt is not None else 0,
        "last_seen": str(attrs.get("last_seen") or ""),
        "area_last_seen": str(attrs.get("area_last_seen") or ""),
        "scanners": scanner_rows,
    }


async def _async_handle_dump_ble_diagnostics(call: ServiceCall) -> ServiceResponse:
    """Return a structured BLE diagnostic snapshot of scanners, filtered distances, and Person resolution."""
    hass = call.hass
    raw_target = str(call.data.get("target_device") or "").strip()
    include_untracked = parse_bool(
        call.data.get("include_untracked_scanners"), default=True
    )
    coords = (
        [resolve_coordinator_from_call(hass, call)]
        if raw_target
        else sorted(iter_coordinators(hass), key=lambda c: c.device_slug)
    )
    now_mono = time.monotonic()
    sys_view = system_settings_view(peek_global_config(hass))

    devices_map: dict[str, JsonValueType] = {
        coord.device_slug: _build_ble_device_diagnostic(coord) for coord in coords
    }
    person_ids = sorted(
        {
            coord.presence.assigned_person
            for coord in coords
            if coord.presence.assigned_person
            and coord.presence.assigned_person.startswith("person.")
        }
    )
    persons_map: dict[str, JsonValueType] = {}
    for p_ent in person_ids:
        p_area_name, p_attrs = resolve_person_area_and_distance(hass, p_ent)
        persons_map[p_ent] = {
            "area_id": str(p_attrs.get("area_id") or ""),
            "area_name": str(p_area_name),
            "floor_id": str(p_attrs.get("floor_id") or ""),
            "floor_name": str(p_attrs.get("floor_name") or ""),
            "source_device": str(p_attrs.get("source_device") or ""),
            "distance_m": p_attrs.get("distance_m"),
            "match_method": str(p_attrs.get("match_method") or ""),
        }

    return {
        "generated_at": dt_util.utcnow().isoformat(timespec="seconds"),
        "system_settings": {
            "ble_attenuation": sys_view["ble_attenuation"],
            "ble_max_radius_m": sys_view["ble_max_radius_m"],
            "ble_max_velocity_mps": sys_view["ble_max_velocity_mps"],
            "ble_away_timeout_s": sys_view["ble_away_timeout_s"],
        },
        "scanners": _build_ble_scanners_diagnostic(
            hass, now_mono, include_untracked=include_untracked
        ),
        "devices": devices_map,
        "persons": persons_map,
    }


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register ONLY the 7 public Latter user actions on `hass.services`."""
    if hass.services.has_service(DOMAIN, SERVICE_NOTIFY):
        return

    hass.services.async_register(
        DOMAIN,
        SERVICE_NOTIFY,
        _async_handle_notify,
        schema=vol.Schema(
            {
                **BASE_TARGET_FIELDS,
                vol.Optional("title", default="Notification"): cv.string,
                vol.Required("message"): cv.string,
                vol.Optional("priority", default="normal"): vol.All(
                    cv.string, vol.Lower, vol.In(("normal", "warning", "critical"))
                ),
                vol.Optional("duration", default=8): vol.Coerce(int),
                vol.Optional("chime", default=True): vol.Any(bool, cv.string),
                vol.Optional("announce", default=False): vol.Any(bool, cv.string),
                vol.Optional("camera_entity"): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        _async_handle_intercom_broadcast,
        schema=vol.Schema(
            {
                **BASE_TARGET_FIELDS,
                vol.Optional("message"): cv.string,
                vol.Optional("media_url"): cv.string,
                vol.Optional("target_speakers"): vol.All(
                    cv.entity_ids, [cv.entity_domain("media_player")]
                ),
                vol.Optional("tts_entity"): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ACTIVE_AREA,
        _async_handle_set_active_area,
        schema=vol.Schema(
            {
                **BASE_TARGET_FIELDS,
                vol.Required("area_id"): vol.All(
                    cv.string, vol.Strip, vol.Length(min=1)
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_ACTIVE_SPEAKER,
        _async_handle_set_active_speaker,
        schema=vol.Schema(
            {
                **BASE_TARGET_FIELDS,
                vol.Required("entity_id"): vol.All(
                    cv.string, vol.Strip, cv.entity_domain("media_player")
                ),
                vol.Optional("transfer_queue", default=True): vol.Any(bool, cv.string),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RESET_DEVICE,
        _async_handle_reset_device,
        schema=vol.Schema(
            {
                vol.Required("target_device"): vol.All(
                    cv.string, vol.Strip, vol.Length(min=1)
                ),
                vol.Optional("device_settings", default=True): cv.boolean,
                vol.Optional("latter_options", default=True): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_NAVIGATE,
        _async_handle_navigate,
        schema=vol.Schema(
            {
                **BASE_TARGET_FIELDS,
                vol.Required("route"): cv.string,
                vol.Optional("wake", default=True): vol.Any(bool, cv.string),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DUMP_BLE_DIAGNOSTICS,
        _async_handle_dump_ble_diagnostics,
        schema=vol.Schema(
            {
                **BASE_TARGET_FIELDS,
                vol.Optional("include_untracked_scanners", default=True): cv.boolean,
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )


@callback
def _remove_service_if_present(hass: HomeAssistant, service: str) -> None:
    """Remove a single public action from `hass.services` when registered."""
    if not hass.services.has_service(DOMAIN, service):
        return
    hass.services.async_remove(DOMAIN, service)


async def async_unload_services(hass: HomeAssistant) -> None:
    """Unregister all 7 public Latter user actions from `hass.services`."""
    for svc in PUBLIC_SERVICES:
        _remove_service_if_present(hass, svc)
