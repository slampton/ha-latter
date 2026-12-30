"""Studio `devices` domain: Device read builders, Device settings/actions, onboarding, and reset."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import Any, Final

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
import probatio as vol

from ...areas.actions import async_execute_area_action
from ...areas.registry import resolve_area_ambient_light
from ...config_defaults import compute_hardware_defaults
from ...const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_CATEGORY,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_REF_POWER,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_DEVICE_SLUG,
    CONF_DOCK_ITEMS,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GAMES_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_MA_PLAYER_ENTITY,
    CONF_NATIVE_BLE_TRACKING,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_SYNC_DEVICE_AREA,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_DEVICE_GROUP,
    DOMAIN,
    GLOBAL_CONFIG_KEYS,
    SUBENTRY_DEVICE,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import (
    DeviceResetConflictError,
    active_group_keys,
    async_reset_device,
    coordinator_supports_group_key,
    coordinator_supports_pref,
    get_device_groups,
    get_device_groups_readonly,
)
from ...hub_registry import (
    get_global_config,
    get_system_config_lock,
    iter_coordinators,
    peek_domain_data,
)
from ...hub_sync import (
    async_broadcast_global_config,
    async_save_global_config,
    schedule_unbound_manifest_probes,
)
from ...identity import (
    bound_elsewhere,
    device_entities,
    device_title,
    device_unique_id,
    esphome_node_name,
    esphome_service,
    get_bound_esphome_device,
    is_esphome_device,
    is_latter_compatible_esphome_device,
    iter_unbound_latter_devices,
    peek_unbound_hello_manifest,
)
from ...media.linking import (
    async_refresh_ma_link,
    compatible_ma_player_entries,
    resolve_ma_counterpart_with_source,
)
from ...media.ma_backend import is_ma_non_speaker_entity
from ...presence.ble_discovery import inspect_companion_ble_transmitter
from ...presence.ble_registry import normalize_uuid_hex
from ...protocol_specs import (
    DEVICE_PREF_SPECS,
    humanize_device_model_label,
    normalize_pinned_items,
    normalize_pinned_page_titles,
    resolve_device_pref_value,
)
from ...wallpapers.models import VIRTUAL_COLLECTION_IDS
from ...wallpapers.pools import known_collection_ids, known_wallpaper_ids
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    non_bool_number as _non_bool_number,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..settings_cleaners import (
    MAX_IGNORED_DISCOVERED,
    MAX_PHOTO_POOL_IDS,
    clean_device_settings,
    clean_entity_id,
)
from ..state_gates import (
    ALLOWED_DEVICE_ACTIONS,
    DEFAULT_STUDIO_ACTOR,
    DEVICE_ENTITY_VERBS,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
    allowed_entity_targets,
    checked_entity_verb,
    find_by_subentry_id,
)
from .common import (
    CommandHandler,
    StudioCommandError,
    _DeviceEntityLookup,
    check_expected_system_rev_locked,
    evaluate_bedtime_if_ready,
    is_coordinator_online_for_studio,
    log_studio_event,
    resolve_target_coordinator,
    validate_device_camera_lists,
    validate_remote_group_choice,
)
from .photos import resolve_active_photo_thumb_urls
from .presence import (
    resolve_ble_tag_model_and_category,
    resolve_system_device_ble_hint_fields,
)

_OPT_STR_MAX_LEN: Final = 128
_DEFAULT_BLE_REF_POWER_DBM: Final = -59


# ---------------------------------------------------------------------------
# Device Payload & Read Builders
# ---------------------------------------------------------------------------


def build_device_prefs_payload(
    coordinator: LatterCoordinator,
) -> list[dict[str, Any]]:
    """Build the clean native typed `device_prefs` list for a `LatterCoordinator`."""
    if coordinator.is_ble_tag:
        return []

    dev_data = coordinator.device_data
    prefs: list[dict[str, Any]] = []
    for spec in DEVICE_PREF_SPECS:
        if not coordinator_supports_pref(coordinator, spec):
            continue
        val = resolve_device_pref_value(dev_data, spec.key)
        opts = list(spec.options)
        if (
            spec.key == "start_screen"
            and not resolve_device_pref_value(dev_data, "home_screen_enabled")
            and val == "Home"
        ):
            val = "Time App"
        prefs.append(
            {
                "key": spec.key,
                "label": spec.label,
                "section": spec.section,
                "group_tier": spec.group_tier,
                "domain": spec.domain,
                "value": val,
                "options": opts,
                "min": spec.min_val,
                "max": spec.max_val,
                "step": spec.step,
                "unit": spec.unit,
            }
        )
    return prefs


def build_speaker_volume_payload(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
) -> dict[str, Any] | None:
    """Return local speaker volume metadata outside `esphome.sections`."""
    if coordinator.is_ble_tag:
        return None
    local_spk = coordinator.local_speaker
    if not local_spk:
        return None
    spk_st = hass.states.get(local_spk)
    vol_raw = (
        spk_st.attributes.get("volume_level")
        if spk_st is not None and spk_st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        else None
    )
    vol_pct = (
        round(float(vol_raw) * 100)
        if isinstance(vol_raw, (int, float))
        else None
    )
    return {
        "entity_id": local_spk,
        "name": "Built-in Speaker Volume",
        "domain": "number",
        "state": str(vol_pct) if vol_pct is not None else "unavailable",
        "min": 0,
        "max": 100,
        "step": int(resolve_device_pref_value(coordinator.device_data, "volume_step_size")),
        "unit": "%",
    }


def build_quick_actions_payload(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    *,
    is_online: bool | None = None,
) -> list[dict[str, Any]]:
    """Return quick action buttons outside `esphome.sections`."""
    if coordinator.is_ble_tag:
        return []
    online = (
        is_online
        if is_online is not None
        else is_coordinator_online_for_studio(hass, coordinator)
    )
    can_run_cmd = online and bool(
        coordinator.is_online
        or esphome_service(hass, coordinator.esphome_device_id, "latter_device_command")
    )
    cmd_state = "unknown" if can_run_cmd else "unavailable"
    action_specs: list[tuple[str, str, str]] = [
        ("find_my", "Find My Device", "identify"),
        ("trigger_va", "Trigger Voice Assistant", ""),
        (
            ("deactivate_screensaver", "Exit Screensaver", "")
            if coordinator.prefs.screensaver_active
            else ("activate_screensaver", "Activate Screensaver", "")
        ),
        ("restart", "Restart Device", "restart"),
    ]

    return [
        {
            "key": cmd_key,
            "device_command": cmd_key,
            "label": label,
            "domain": "button",
            "state": cmd_state,
            "device_class": dclass,
        }
        for cmd_key, label, dclass in action_specs
    ]


def _parse_rounded_sensor_int(state_obj: Any) -> int | None:
    """Parse an integer sensor reading from an entity state, or `None` when unavailable."""
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    try:
        return round(float(state_obj.state))
    except ValueError:
        return None


def _select_primary_fw_update_entity(update_items: list[dict[str, Any]]) -> str:
    """Prefer the Latter Project Firmware `update` entity ahead of co-processor updates (ESP32-P4 C6)."""
    if not update_items:
        return ""
    for item in update_items:
        eid = str(item.get("entity_id") or "")
        if eid.endswith("_project_firmware"):
            return eid
    for item in update_items:
        eid = str(item.get("entity_id") or "")
        if "c6_co_processor" not in eid.lower():
            return eid
    return str(update_items[0].get("entity_id") or "")


def _has_esphome_firmware_update(
    hass: HomeAssistant,
    ent_reg: er.EntityRegistry,
    coord: LatterCoordinator,
    *,
    lookup: _DeviceEntityLookup | None = None,
) -> bool:
    """Return True when the bound ESPHome device has an active firmware update entity."""
    c_upd_st = (
        lookup.find_state(hass, "update", "_project_firmware")
        if lookup is not None
        else coord.device_state("update", "_project_firmware")
    )
    if c_upd_st is not None and c_upd_st.state == "on":
        return True
    c_dev_id = coord.esphome_device_id
    if not c_dev_id:
        return False
    entries = (
        lookup.all_entries
        if lookup is not None
        else er.async_entries_for_device(ent_reg, c_dev_id)
    )
    return any(
        e_reg.platform == "esphome"
        and e_reg.domain == "update"
        and (st_e := hass.states.get(e_reg.entity_id)) is not None
        and st_e.state == "on"
        for e_reg in entries
    )


def _resolve_system_device_area(
    area_reg: ar.AreaRegistry,
    coord: LatterCoordinator,
    c_dev_entry: dr.DeviceEntry | None,
    live_area_state: str,
    *,
    is_online: bool,
) -> tuple[str, str, bool]:
    """Resolve `(area_id, area_label, has_assigned_area)` for a `system_devices` row."""
    static_area_id = (
        str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
        or (str(c_dev_entry.area_id or "").strip() if c_dev_entry else "")
        if (not coord.is_ble_tag and not coord.presence.native_ble_tracking_enabled)
        else ""
    )
    a_obj = area_reg.async_get_area(static_area_id) if static_area_id else None
    if a_obj is not None:
        return static_area_id, a_obj.name, True
    if not (coord.presence.native_ble_tracking_enabled or coord.is_ble_tag):
        return "", "", False

    c_away = coord.is_device_away()
    tracker = coord.presence.ble_tracker
    roaming_aid = (
        str(tracker.current_area_id or "").strip()
        if coord.is_ble_tag and tracker is not None
        else str(coord.presence.active_area_id or "").strip()
    )
    roaming_area_obj = (
        area_reg.async_get_area(roaming_aid) if roaming_aid and not c_away else None
    )
    area_id = roaming_aid if roaming_area_obj is not None else ""
    if (
        not c_away
        and (not coord.is_ble_tag or is_online)
        and live_area_state not in ("", "Away", "Unassigned")
    ):
        return area_id, f"{live_area_state} (Roaming)", False
    return area_id, "Roaming", False


def _resolve_system_device_status(
    coord: LatterCoordinator, *, is_online: bool, has_update: bool
) -> tuple[str, str]:
    """Resolve `(status_code, status_label)` for a `system_devices` row."""
    if coord.is_ble_tag:
        if is_online:
            return "online", "Online"
        return ("away", "Away") if coord.is_device_away() else ("scanning", "Scanning")
    if not is_online:
        return (
            ("offline", "Sleeping")
            if coord.is_ble_sleep_expected()
            else ("offline", "Offline")
        )
    if has_update:
        return "update", "Update available"
    return "online", "Online"


def build_system_device_item(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    current_subentry_id: str,
    group_name_map: dict[str, str],
    registries: tuple[ar.AreaRegistry, dr.DeviceRegistry, er.EntityRegistry],
    *,
    is_online: bool | None = None,
    device_group: str | None = None,
    lookup: _DeviceEntityLookup | None = None,
    survey_subentry_id: str | None = None,
) -> dict[str, Any]:
    """Build one Device/BLE-tag summary dict for `system_devices`."""
    area_reg, dev_reg, ent_reg = registries
    c_area_name = coord.presence.active_area_name
    live_area_state, _ = coord.get_current_area_and_distance()
    c_grp = device_group if device_group is not None else coord.device_group
    c_manifest = coord.hardware_manifest
    c_dev_id = coord.esphome_device_id
    c_has_native_svc = bool(
        esphome_service(hass, c_dev_id, "latter_push_v1")
        or c_manifest
    )
    tracker = coord.presence.ble_tracker
    build_survey = survey_subentry_id is None or (
        bool(survey_subentry_id) and coord.subentry_id == survey_subentry_id
    )
    c_survey_rows = (
        tracker.get_scanner_calibration_telemetry()
        if build_survey
        and tracker is not None
        and hasattr(tracker, "get_scanner_calibration_telemetry")
        else []
    )
    raw_win_rssi = (
        getattr(tracker, "winning_rssi", None) if tracker is not None else None
    )
    c_win_rssi = (
        round(raw_win_rssi) if isinstance(raw_win_rssi, (int, float)) else None
    )
    raw_win_dist = (
        getattr(tracker, "winning_distance_m", None) if tracker is not None else None
    )
    c_win_dist = (
        round(float(raw_win_dist), 2) if raw_win_dist is not None else None
    )
    got_dev = dev_reg.async_get(c_dev_id) if c_dev_id else None
    c_dev_entry = got_dev if isinstance(got_dev, dr.DeviceEntry) else None
    if coord.is_ble_tag:
        c_model_label, c_ble_cat = resolve_ble_tag_model_and_category(
            hass, coord, ent_reg
        )
    else:
        raw_model = str((c_dev_entry.model if c_dev_entry else "") or "").strip()
        c_model_label = humanize_device_model_label(raw_model, c_manifest)
        c_ble_cat = ""

    def _state(domain: str, *suffixes: str) -> Any:
        if lookup is not None:
            return lookup.find_state(hass, domain, *suffixes)
        return coord.device_state(domain, *suffixes)

    def _entity(domain: str, *suffixes: str) -> str | None:
        if lookup is not None:
            return lookup.find_entity(domain, *suffixes)
        return coord.device_entity(domain, *suffixes)

    c_ip_st = _state("sensor", "_ip_address")
    c_ip_val = (
        str(c_ip_st.state)
        if (c_ip_st and c_ip_st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""))
        else ""
    )
    c_is_online = (
        is_online
        if is_online is not None
        else is_coordinator_online_for_studio(hass, coord, lookup=lookup)
    )
    c_has_update = (
        False
        if coord.is_ble_tag
        else _has_esphome_firmware_update(hass, ent_reg, coord, lookup=lookup)
    )
    c_area_id, c_area_label, c_has_assigned_area = _resolve_system_device_area(
        area_reg, coord, c_dev_entry, live_area_state, is_online=c_is_online
    )
    c_status_code, c_status_label = _resolve_system_device_status(
        coord, is_online=c_is_online, has_update=c_has_update
    )
    c_chg_st = _state("binary_sensor", "_battery_charging")
    c_usb_st = _state("binary_sensor", "_usb_power_connected")
    c_has_fw_upd_ent = (
        False if coord.is_ble_tag else (_entity("update", "_project_firmware") is not None)
    )
    c_has_ble = bool(
        coord.presence.native_ble_tracking_enabled
        or tracker is not None
        or c_has_native_svc
        or coord.has_ble_beacon
    )

    return {
        "subentry_id": coord.subentry_id,
        "device_config_rev": coord.prefs.device_config_rev,
        "device_slug": coord.device_slug,
        "title": coord.device_title,
        "model_label": c_model_label,
        "area_id": c_area_id,
        "has_assigned_area": c_has_assigned_area,
        "area_label": c_area_label,
        "status_code": c_status_code,
        "status_label": c_status_label,
        "is_online": c_is_online,
        "kind": "ble_tag" if coord.is_ble_tag else "device",
        "ble_category": c_ble_cat,
        "has_battery": coord.has_battery,
        "is_round": False if coord.is_ble_tag else coord.is_round_display,
        "has_imu": coord.has_imu,
        "is_roaming": coord.is_roaming_device,
        "hw_jpeg": coord.supports_hw_jpeg,
        "device_group": c_grp,
        "device_remote_group": coord.prefs.device_remote_group,
        "device_group_name": (
            ("Phones" if c_ble_cat == "phone" else "BLE tags")
            if coord.is_ble_tag
            else (
                "Custom"
                if c_grp == DEFAULT_DEVICE_GROUP
                else group_name_map.get(c_grp, c_grp.replace("_", " ").title())
            )
        ),
        "assigned_person": coord.presence.assigned_person,
        "pinned_count": 0 if coord.is_ble_tag else len(coord.prefs.pinned_items),
        "active_area_name": live_area_state if coord.is_ble_tag else c_area_name,
        "is_latter_native": bool(
            not coord.is_ble_tag and (c_has_native_svc or c_has_fw_upd_ent)
        ),
        "battery_level": _parse_rounded_sensor_int(_state("sensor", "_battery_level")),
        "is_charging": bool(c_chg_st and c_chg_st.state == "on"),
        "is_usb_connected": bool(c_usb_st and c_usb_st.state == "on"),
        "wifi_rssi": _parse_rounded_sensor_int(_state("sensor", "_wi_fi_signal")),
        "ip_address": c_ip_val,
        "has_ble": c_has_ble,
        "ble_tracked": bool(coord.is_ble_tag or coord.presence.native_ble_tracking_enabled),
        "ble_winning_rssi": c_win_rssi,
        "ble_winning_distance_m": c_win_dist,
        "ble_survey_rows": c_survey_rows,
        "ble_packets_seen": tracker.packets_seen if tracker is not None else 0,
        "is_current": coord.subentry_id == current_subentry_id,
        **resolve_system_device_ble_hint_fields(hass, coord, is_online=c_is_online),
    }


def build_discovered_latter_devices(
    hass: HomeAssistant, *, only_ignored: bool = False
) -> list[dict[str, Any]]:
    """Build Studio presentation rows for unbound (or ignored) Latter ESPHome devices."""
    area_reg = ar.async_get(hass)
    out: list[dict[str, Any]] = []
    missing_manifest_ids: list[str] = []
    for dev in iter_unbound_latter_devices(hass, only_ignored=only_ignored):
        manifest = peek_unbound_hello_manifest(hass, dev.id)
        has_dims = bool(
            manifest
            and int(manifest.get("w") or 0) > 0
            and int(manifest.get("h") or 0) > 0
        )
        esp_area_id = str(dev.area_id or "").strip()
        if has_dims:
            hw_defs = compute_hardware_defaults(manifest, esp_area_id=esp_area_id)
            default_group = str(
                hw_defs.get(CONF_DEVICE_GROUP) or DEFAULT_DEVICE_GROUP
            )
        else:
            default_group = ""
            if not only_ignored:
                missing_manifest_ids.append(dev.id)
        model_label = humanize_device_model_label(
            str(dev.model or "").strip(), manifest, fallback="Latter ESPHome Device"
        )
        area_obj = area_reg.async_get_area(esp_area_id) if esp_area_id else None
        out.append(
            {
                "esphome_device_id": dev.id,
                "node_name": esphome_node_name(hass, dev),
                "title": device_title(dev),
                "model_label": model_label,
                "area_name": area_obj.name if area_obj else "",
                "default_group": default_group,
            }
        )
    if missing_manifest_ids:
        schedule_unbound_manifest_probes(hass, missing_manifest_ids)
    return out


def build_device_capabilities(
    coordinator: LatterCoordinator,
) -> dict[str, Any]:
    """Build capability flags for the targeted `coordinator`."""
    return {
        "has_imu": coordinator.has_imu,
        "is_round": coordinator.is_round_display,
        "has_battery": coordinator.has_battery,
        "has_ble_beacon": coordinator.has_ble_beacon,
        "is_roaming_device": coordinator.is_roaming_device,
        "hw_jpeg": coordinator.supports_hw_jpeg,
        "screen_w": coordinator.screen_width,
        "screen_h": coordinator.screen_height,
        "corner_r": coordinator.screen_corner_r,
        "grid_cols": coordinator.grid_cols,
        "grid_rows": coordinator.grid_rows,
    }


def build_device_config_data(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    clean_wallpaper_favorites: list[str],
    clean_screensaver_photo_ids: list[str],
    *,
    dev_reg: dr.DeviceRegistry | None = None,
    resolved_device_group: str | None = None,
    resolved_ble_category: str | None = None,
) -> dict[str, Any]:
    """Build the Device `config` view dictionary for Studio."""
    local_spk_id = coordinator.local_speaker
    local_ma_id = coordinator.local_ma_speaker
    raw_def_spk = str(coordinator.get_opt(CONF_DEFAULT_SPEAKER, "") or "").strip()
    if (
        raw_def_spk
        and local_spk_id
        and local_ma_id
        and raw_def_spk == local_ma_id
    ):
        raw_def_spk = local_spk_id

    dev_pref_data = coordinator.device_data
    effective_default_area = str(
        coordinator.get_opt(CONF_DEFAULT_AREA, "") or ""
    ).strip()
    if (
        not coordinator.is_ble_tag
        and not coordinator.presence.native_ble_tracking_enabled
        and not effective_default_area
        and coordinator.esphome_device_id
    ):
        reg = dev_reg if dev_reg is not None else dr.async_get(hass)
        esp_entry = reg.async_get(coordinator.esphome_device_id)
        if esp_entry and esp_entry.area_id:
            effective_default_area = str(esp_entry.area_id).strip()

    config_data: dict[str, Any] = {
        CONF_DEVICE_SLUG: coordinator.device_slug,
        "kind": "ble_tag" if coordinator.is_ble_tag else "device",
        "is_roaming": coordinator.is_roaming_device,
        "display_shape": coordinator.display_shape,
        CONF_DEVICE_GROUP: (
            resolved_device_group
            if resolved_device_group is not None
            else coordinator.device_group
        ),
        CONF_DEVICE_REMOTE_GROUP: coordinator.prefs.device_remote_group,
        CONF_DEFAULT_SPEAKER: raw_def_spk,
        CONF_MA_PLAYER_ENTITY: str(coordinator.get_opt(CONF_MA_PLAYER_ENTITY, "") or ""),
        CONF_DEFAULT_AREA: effective_default_area,
        CONF_NATIVE_BLE_TRACKING: coordinator.presence.native_ble_tracking_enabled,
        CONF_BLE_BEACON_UUID: coordinator.presence.ble_beacon_uuid,
        CONF_BLE_TARGET_ADDRESS: coordinator.presence.ble_target_address,
        CONF_BLE_CATEGORY: coordinator.presence.configured_ble_category,
        "effective_ble_category": (
            resolved_ble_category
            if resolved_ble_category is not None
            else coordinator.presence.effective_ble_category
        ),
        CONF_BLE_REF_POWER: (
            round(coordinator.presence.ble_ref_power)
            if coordinator.presence.ble_ref_power is not None
            else None
        ),
        CONF_BLE_DEVICE_ATTENUATION: coordinator.presence.ble_device_attenuation,
        CONF_BLE_DEVICE_MAX_RADIUS_M: coordinator.presence.ble_device_max_radius_m,
        CONF_BLE_DEVICE_AWAY_TIMEOUT_S: coordinator.presence.ble_device_away_timeout_s,
        CONF_ASSIGNED_PERSON: coordinator.presence.assigned_person,
        CONF_BLE_AUTO_SWITCH: coordinator.presence.ble_auto_switch_enabled,
        CONF_SYNC_DEVICE_AREA: coordinator.presence.sync_device_area_enabled,
        CONF_AREA_FOLLOW_DWELL_S: coordinator.presence.area_follow_dwell_s,
        CONF_AREA_HANDOFF: coordinator.presence.area_handoff_enabled,
        CONF_DEVICE_CUSTOM_COLOR: coordinator.prefs.device_custom_color,
        CONF_DOCK_ITEMS: coordinator.prefs.dock_items,
        CONF_PINNED_ITEMS: coordinator.prefs.pinned_items,
        CONF_PINNED_PAGE_TITLES: coordinator.prefs.pinned_page_titles,
        CONF_AREA_CATEGORIES: coordinator.prefs.area_categories_csv,
        CONF_HOME_CATEGORIES: coordinator.prefs.home_categories_csv,
        CONF_BROADCAST_SPEAKER_ENTITIES: coordinator.prefs.configured_broadcast_speaker_entities,
        CONF_CAMERA_VISIBLE_ENTITIES: coordinator.prefs.configured_camera_visible_entities,
        CONF_CAMERA_CAROUSEL_ENTITIES: coordinator.prefs.configured_camera_carousel_entities,
        CONF_CAMERA_PINNED_ENTITY: coordinator.prefs.configured_camera_pinned_entity,
        CONF_TOOLS_ITEMS: coordinator.prefs.tools_items_csv,
        CONF_GAMES_ITEMS: coordinator.prefs.games_items_csv,
        CONF_ACTIVITY_CARD: coordinator.prefs.activity_card_enabled,
        CONF_ACTIVITY_SOURCES: coordinator.prefs.activity_sources_csv,
        CONF_WALLPAPER_MODE: coordinator.visuals.wallpaper_mode,
        CONF_WALLPAPER_SOURCE: coordinator.visuals.wallpaper_source,
        CONF_WALLPAPER_COLLECTION: coordinator.visuals.wallpaper_collection,
        CONF_WALLPAPER_FAVORITES: clean_wallpaper_favorites,
        CONF_WALLPAPER_CYCLE_MINUTES: coordinator.visuals.wallpaper_cycle_minutes,
        CONF_SCREENSAVER_PHOTO_MODE: coordinator.visuals.screensaver_photo_mode,
        CONF_SCREENSAVER_PHOTO_SOURCE: coordinator.visuals.configured_screensaver_photo_source,
        CONF_SCREENSAVER_PHOTO_COLLECTION: coordinator.visuals.screensaver_photo_collection,
        CONF_SCREENSAVER_PHOTO_IDS: clean_screensaver_photo_ids,
        CONF_SCREENSAVER_CYCLE_MINUTES: coordinator.visuals.screensaver_cycle_minutes,
        CONF_SCREENSAVER_SHUFFLE: coordinator.visuals.screensaver_shuffle,
        CONF_SCREENSAVER_CAMERA_ENTITY: coordinator.prefs.configured_screensaver_camera_entity,
        CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: coordinator.prefs.configured_screensaver_camera_grid_entities,
        CONF_SECURITY_PIN_POLICY: coordinator.prefs.configured_security_pin_policy,
        "has_security_pin": coordinator.prefs.has_security_pin,
        "has_device_security_pin": bool(coordinator.prefs.device_security_pin_hash),
        **{
            spec.key: resolve_device_pref_value(dev_pref_data, spec.key)
            for spec in DEVICE_PREF_SPECS
        },
    }
    if (
        not config_data.get("home_screen_enabled", True)
        and config_data.get("start_screen") == "Home"
    ):
        config_data["start_screen"] = "Time App"
    if (
        not coordinator.supports_hw_jpeg
        and config_data.get("camera_doorbell_popup") == "Live Video"
    ):
        config_data["camera_doorbell_popup"] = "Snapshot"
    return config_data


def build_device_live_payload(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    esphome_inspector: dict[str, Any],
    presence_grid: list[dict[str, Any]] | None,
    *,
    lookup: _DeviceEntityLookup | None = None,
) -> dict[str, Any]:
    """Build the `live` telemetry and status dictionary for the selected Device."""
    all_esp_items: list[dict[str, Any]] = [
        item
        for sec in esphome_inspector.get("sections", [])
        for item in (sec.get("items") or [])
    ]
    fw_st = (
        lookup.find_state(hass, "sensor", "_firmware_version")
        if lookup is not None
        else coordinator.device_state("sensor", "_firmware_version")
    )
    fw_version = (
        str(fw_st.state)
        if fw_st is not None and fw_st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, "")
        else str(esphome_inspector.get("device", {}).get("sw_version") or "")
    )
    update_items = [
        it
        for it in all_esp_items
        if it.get("domain") == "update" and it.get("entity_id")
    ]
    fw_update_entity = _select_primary_fw_update_entity(update_items)

    active_wp_id = coordinator.visuals.wallpaper_source
    active_ss_id = coordinator.visuals.screensaver_photo_source
    active_wp_thumb, active_ss_thumb = resolve_active_photo_thumb_urls(
        coordinator, active_wp_id, active_ss_id
    )
    active_ambient = (
        resolve_area_ambient_light(hass, coordinator.presence.active_area_id or None)
        if not coordinator.is_ble_tag
        else {
            "resolved_name": "",
            "lux_display": "",
            "ambient_pct": None,
            "unit": "lx",
        }
    )
    if coordinator.is_ble_tag:
        active_area_name, ble_area_attrs = coordinator.get_current_area_and_distance()
        active_area_id = str(ble_area_attrs.get("area_id") or "")
    else:
        active_area_name = coordinator.presence.active_area_name
        active_area_id = str(coordinator.presence.active_area_id or "")
    local_spk_id = coordinator.local_speaker
    local_ma_id = coordinator.local_ma_speaker
    has_ma = bool(hass.config_entries.async_entries("music_assistant"))
    resolved_ma_id = local_ma_id or ""
    ma_link_source = ""
    if local_spk_id and has_ma:
        res_ent, res_src = resolve_ma_counterpart_with_source(hass, local_spk_id)
        if res_ent:
            resolved_ma_id = res_ent
            ma_link_source = res_src
        elif resolved_ma_id:
            ma_link_source = "manual"
        else:
            ma_link_source = "unmatched"
    tracker = coordinator.presence.ble_tracker

    live: dict[str, Any] = {
        "active_wallpaper_id": active_wp_id,
        "active_wallpaper_thumb_url": active_wp_thumb,
        "active_screensaver_photo_thumb_url": active_ss_thumb,
        "active_area_id": active_area_id,
        "active_area_name": active_area_name,
        "active_area_lux_display": active_ambient["lux_display"],
        "active_area_illuminance_unit": active_ambient["unit"],
        "active_area_illuminance_name": active_ambient["resolved_name"],
        "active_area_ambient_pct": active_ambient["ambient_pct"],
        "local_speaker": local_spk_id,
        "ma_link_matched": bool(resolved_ma_id or not local_spk_id or not has_ma),
        "resolved_ma_player": resolved_ma_id,
        "ma_link_source": ma_link_source,
        "ble_closest_proxy": tracker.closest_scanner if tracker is not None else "",
        "ble_detected_ref_power": (
            round(float(getattr(tracker, "effective_ref_power_dbm", _DEFAULT_BLE_REF_POWER_DBM)))
            if tracker is not None
            else _DEFAULT_BLE_REF_POWER_DBM
        ),
        "ble_transmitter_status": (
            inspect_companion_ble_transmitter(hass, coordinator.presence.ble_target_address)
            if coordinator.is_ble_tag
            else None
        ),
        "device_sw_version": fw_version,
        "core_rev": str(coordinator.hardware_manifest.get("core_rev") or ""),
        "proto_rev": coordinator.firmware_protocol_rev,
        "proto_caps": coordinator.firmware_proto_caps,
        "firmware_outdated": bool(coordinator.firmware_outdated),
        "firmware_newer_than_integration": bool(
            coordinator.firmware_newer_than_integration
        ),
        "fw_update_entity": fw_update_entity,
        "fw_update_available": any(it.get("state") == "on" for it in update_items),
        "effective_security_pin_policy": coordinator.prefs.security_pin_policy,
        "is_ble_sleep_expected": bool(coordinator.is_ble_sleep_expected()),
    }
    if presence_grid is not None:
        live["area_presence_grid"] = presence_grid
    if not coordinator.is_ble_tag:
        live.update(
            {
                "screensaver_active": bool(coordinator.prefs.screensaver_active),
                "telemetry": coordinator.prefs.device_telemetry,
                "timer_running": bool(coordinator.prefs.timer_running),
                "timer_paused": bool(coordinator.prefs.timer_paused),
                "timer_remaining_sec": int(coordinator.prefs.current_timer_remaining_sec),
                "timer_ends_at": (
                    coordinator.prefs.timer_ends_at_utc if coordinator.prefs.timer_running else ""
                ),
                "stopwatch_running": bool(coordinator.prefs.stopwatch_running),
                "stopwatch_paused": bool(coordinator.prefs.stopwatch_paused),
                "stopwatch_elapsed_sec": int(coordinator.prefs.current_stopwatch_elapsed_sec),
                "stopwatch_started_at": (
                    coordinator.prefs.stopwatch_started_at_utc
                    if coordinator.prefs.stopwatch_running
                    else ""
                ),
                "alarm_ringing": bool(coordinator.prefs.alarm_ringing),
            }
        )
    return live


# ---------------------------------------------------------------------------
# Device Command Handlers (`save_device_config`, Actions, Photo Pools, Pinned, Reset)
# ---------------------------------------------------------------------------


def _strip_global_keys_from_device_cfg(merged: dict[str, Any]) -> None:
    """Remove write-only PIN and System-scoped keys from a Device config dict."""
    merged.pop(CONF_SECURITY_PIN, None)
    for gk in set(GLOBAL_CONFIG_KEYS) - {CONF_SECURITY_PIN_HASH}:
        merged.pop(gk, None)


def _normalize_device_beacon_uuid_update(
    coordinator: LatterCoordinator, updates: dict[str, Any]
) -> None:
    """Keep auto-derived or default BLE UUIDs unpinned so System UUID rotation stays automatic."""
    if CONF_BLE_BEACON_UUID not in updates or coordinator.is_ble_tag:
        return
    norm_submitted = normalize_uuid_hex(str(updates[CONF_BLE_BEACON_UUID] or ""))
    if norm_submitted in {
        normalize_uuid_hex(DEFAULT_BLE_BEACON_UUID),
        normalize_uuid_hex(coordinator.presence.derived_ble_beacon_uuid),
    }:
        updates[CONF_BLE_BEACON_UUID] = ""


def _resolve_device_group_transition(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    updates: dict[str, Any],
    merged_device: dict[str, Any],
) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate and resolve `(group_changed, new_grp_id, target_grp)` for `save_device_config`."""
    if CONF_DEVICE_GROUP not in updates:
        return False, coordinator.device_group, None
    new_grp_id = str(merged_device.get(CONF_DEVICE_GROUP) or "").strip()
    old_grp_id = coordinator.device_group
    target_grp: dict[str, Any] | None = None
    if new_grp_id in ("", DEFAULT_DEVICE_GROUP):
        new_grp_id = DEFAULT_DEVICE_GROUP
        merged_device[CONF_DEVICE_GROUP] = DEFAULT_DEVICE_GROUP
    else:
        groups = get_device_groups(hass)
        target_grp = next((g for g in groups if g.get("id") == new_grp_id), None)
        if target_grp is None:
            raise StudioCommandError(
                "not_found", f"Unknown Device Group '{new_grp_id}'"
            )
        merged_device[CONF_DEVICE_GROUP] = new_grp_id
    return bool(new_grp_id != old_grp_id), new_grp_id, target_grp


def _validate_ma_player_choice(
    hass: HomeAssistant, coordinator: LatterCoordinator, updates: dict[str, Any]
) -> None:
    """Reject non-speaker or hardware-conflicting Music Assistant entities as `ma_player_entity`."""
    ma_ent = str(updates.get(CONF_MA_PLAYER_ENTITY) or "").strip()
    if not ma_ent:
        return
    reg_ent = er.async_get(hass).async_get(ma_ent)
    if reg_ent is None:
        return
    if is_ma_non_speaker_entity(hass, reg_ent):
        raise StudioCommandError(
            "invalid_format",
            "Selected Music Assistant entity is not a speaker player",
        )
    if reg_ent.platform == "music_assistant" and coordinator.local_speaker:
        allowed = {e.entity_id for e in compatible_ma_player_entries(hass, coordinator)}
        if ma_ent not in allowed:
            raise StudioCommandError(
                "invalid_format",
                "Selected Music Assistant player belongs to a different speaker or Device",
            )


def _prepare_device_config_updates(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    raw_cfg: dict[str, Any],
    current: dict[str, Any],
    global_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Validate and normalize incoming `save_device_config` settings."""
    updates = clean_device_settings(
        raw_cfg,
        current=current,
        supports_hw_jpeg=coordinator.supports_hw_jpeg,
        strict_traits=True,
    )
    _validate_ma_player_choice(hass, coordinator, updates)
    validate_remote_group_choice(updates, global_cfg)
    validate_device_camera_lists(updates, global_cfg)
    _normalize_device_beacon_uuid_update(coordinator, updates)

    if (
        CONF_WALLPAPER_CYCLE_MINUTES in updates
        and updates[CONF_WALLPAPER_CYCLE_MINUTES] == 0
        and CONF_WALLPAPER_SOURCE not in updates
        and coordinator.visuals.current_wallpaper
    ):
        updates[CONF_WALLPAPER_SOURCE] = coordinator.visuals.current_wallpaper
    return updates


def _merge_group_baseline_for_device(
    coordinator: LatterCoordinator,
    current: dict[str, Any],
    target_grp: dict[str, Any],
    new_grp_id: str,
    explicit_other_updates: dict[str, Any],
    *,
    allow_sensitive: bool = True,
) -> tuple[dict[str, Any], bool]:
    """Merge `target_grp`'s active baseline with `explicit_other_updates` for one atomic save."""
    dev_cfg = target_grp.get("device_config") or {}
    baseline_raw: dict[str, Any] = {}
    for key in active_group_keys(target_grp):
        if (
            key not in dev_cfg
            or dev_cfg[key] is None
            or not coordinator_supports_group_key(coordinator, key)
            or (not allow_sensitive and key in SENSITIVE_PERIMETER_CONFIG_KEYS)
        ):
            continue
        baseline_raw[key] = dev_cfg[key]

    baseline_cleaned = (
        clean_device_settings(
            baseline_raw,
            current=current,
            supports_hw_jpeg=coordinator.supports_hw_jpeg,
        )
        if baseline_raw
        else {}
    )
    combined: dict[str, Any] = {
        **current,
        **baseline_cleaned,
        CONF_DEVICE_GROUP: new_grp_id,
        **explicit_other_updates,
    }
    _strip_global_keys_from_device_cfg(combined)
    wp_override = (
        CONF_WALLPAPER_SOURCE in baseline_cleaned
        or CONF_WALLPAPER_SOURCE in explicit_other_updates
    )
    return combined, wp_override


async def _cmd_save_device_config(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    raw_cfg = dict(body.get("config") or {})
    expected_rev = body.get("expected_config_rev")
    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        current = coordinator.device_data
        updates = _prepare_device_config_updates(
            hass, coordinator, raw_cfg, current, global_cfg
        )
        merged_device: dict[str, Any] = {**current, **updates}
        _strip_global_keys_from_device_cfg(merged_device)
        ma_link_changed = merged_device.get(CONF_MA_PLAYER_ENTITY, "") != current.get(
            CONF_MA_PLAYER_ENTITY, ""
        )
        cam_allow_changed = merged_device.get(
            CONF_CAMERA_VISIBLE_ENTITIES
        ) != current.get(CONF_CAMERA_VISIBLE_ENTITIES)
        group_changed, new_grp_id, target_grp = _resolve_device_group_transition(
            hass, coordinator, updates, merged_device
        )
        explicit_other_updates = {
            k: v for k, v in updates.items() if k != CONF_DEVICE_GROUP
        }
        did_save = False
        if group_changed and target_grp is not None and not coordinator.is_ble_tag:
            combined, wp_override = _merge_group_baseline_for_device(
                coordinator,
                current,
                target_grp,
                new_grp_id,
                explicit_other_updates,
                allow_sensitive=actor.can_modify_perimeter,
            )
            if combined != current or wp_override:
                if wp_override:
                    wp_val = str(combined.get(CONF_WALLPAPER_SOURCE) or "").strip()
                    coordinator.visuals.current_wallpaper = wp_val
                    coordinator.visuals.set_configured_wallpaper_source(wp_val)
                coordinator.update_device_config(
                    combined,
                    preserve_group=not bool(explicit_other_updates),
                )
                if ma_link_changed:
                    async_refresh_ma_link(hass, coordinator)
                await coordinator.async_apply_options()
                did_save = True
        elif merged_device != current or group_changed:
            coordinator.update_device_config(
                merged_device,
                preserve_group=bool(
                    CONF_DEVICE_GROUP in updates and new_grp_id == DEFAULT_DEVICE_GROUP
                ),
            )
            if ma_link_changed:
                async_refresh_ma_link(hass, coordinator)
            await coordinator.async_apply_options()
            did_save = True
        if did_save and cam_allow_changed and (dd := peek_domain_data(hass)) is not None:
            revoke_dev = getattr(dd.camera_hub, "revoke_device_streams", None)
            if callable(revoke_dev):
                revoke_dev(coordinator.subentry_id)
            site = dd.sites.get(coordinator.site_id)
            call_hub = getattr(site, "call_hub", None)
            end_dev = getattr(call_hub, "async_handle_device_disconnect", None)
            if callable(end_dev):
                await end_dev(coordinator.subentry_id)
    if not did_save:
        return
    await evaluate_bedtime_if_ready(hass)
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Saved Device settings for '{coordinator.device_slug}'",
    )


def _optional_level(body: dict[str, Any]) -> float | None:
    level = body.get("level")
    if level is None:
        return None
    if isinstance(level, bool):
        raise StudioCommandError("invalid_format", "level must be a number")
    try:
        fval = float(level)
    except (TypeError, ValueError) as err:
        raise StudioCommandError("invalid_format", f"Invalid level: {err}") from None
    if not math.isfinite(fval):
        raise StudioCommandError("invalid_format", "level must be a finite number")
    return fval


def _optional_option(body: dict[str, Any]) -> str | None:
    option = body.get("option")
    return str(option)[:_OPT_STR_MAX_LEN] if option is not None else None


async def _cmd_esphome_entity_action(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    allowed = {e.entity_id for e in device_entities(hass, coordinator.esphome_device_id)}
    (entity_id,) = allowed_entity_targets(
        [body.get("entity_id")], allowed, f"an entity of {coordinator.device_title}"
    )
    action = checked_entity_verb(body, DEVICE_ENTITY_VERBS)
    try:
        await async_execute_area_action(
            hass,
            entity_id=entity_id,
            action=action,
            level=_optional_level(body),
            option=_optional_option(body),
            blocking=True,
            raise_on_missing=True,
        )
    except ServiceValidationError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    except HomeAssistantError as err:
        raise StudioCommandError("command_failed", str(err)) from err


async def _cmd_device_action(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    action = str(body.get("action") or "").strip().lower()
    if action not in ALLOWED_DEVICE_ACTIONS:
        raise StudioCommandError(
            "invalid_format",
            f"Unsupported device action '{action}' (expected one of {', '.join(ALLOWED_DEVICE_ACTIONS)})",
        )
    try:
        await coordinator.async_send_device_command(action, raise_if_offline=True)
    except HomeAssistantError as err:
        raise StudioCommandError("command_failed", str(err)) from err
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Sent device action '{action}' to '{coordinator.device_slug}'",
    )


def _clean_custom_photo_ids(
    raw_photo_ids: Any, known_ids: set[str]
) -> list[str]:
    """Validate and deduplicate `photo_ids` for custom photo pool mode."""
    if not isinstance(raw_photo_ids, list):
        raise StudioCommandError("invalid_format", "photo_ids must be a list")
    cleaned_ids: list[str] = []
    for item in raw_photo_ids:
        pid = str(item or "").strip()
        if pid and pid not in cleaned_ids:
            if pid not in known_ids:
                raise StudioCommandError("not_allowed", f"Unknown photo '{pid}'")
            cleaned_ids.append(pid)
    if not cleaned_ids:
        raise StudioCommandError(
            "invalid_format", "Select at least one photo for custom mode"
        )
    if len(cleaned_ids) > MAX_PHOTO_POOL_IDS:
        raise StudioCommandError(
            "invalid_format",
            f"Custom photo pool cannot exceed {MAX_PHOTO_POOL_IDS} photos",
        )
    return cleaned_ids


def _validate_photo_pool_selection(
    hass: HomeAssistant, body: dict[str, Any], *, target: str, mode: str
) -> tuple[str, str, list[str]]:
    """Validate `source_id`, `collection_id`, or `photo_ids` for `set_device_photo_pool`."""
    known_ids = known_wallpaper_ids(hass, include_dynamic=(target == "wallpaper"))
    valid_collections = VIRTUAL_COLLECTION_IDS | known_collection_ids(hass)
    source_id = str(body.get("source_id") or "").strip()
    collection_id = str(body.get("collection_id") or "").strip()
    cleaned_ids: list[str] = []

    if mode == "single":
        if not source_id or source_id not in known_ids:
            raise StudioCommandError(
                "not_allowed", "Choose a valid photo from the Photo Library"
            )
    elif mode == "collection":
        if not collection_id or collection_id not in valid_collections:
            raise StudioCommandError(
                "not_found",
                f"Unknown photo collection '{collection_id or '(empty)'}'",
            )
    elif mode == "custom":
        cleaned_ids = _clean_custom_photo_ids(body.get("photo_ids"), known_ids)
    return source_id, collection_id, cleaned_ids


def _apply_wallpaper_pool_locked(
    coordinator: LatterCoordinator,
    merged: dict[str, Any],
    mode: str,
    selection: tuple[str, str, list[str]],
    cycle_minutes: Any,
) -> bool:
    """Mutate `merged` and coordinator runtime state for `target == 'wallpaper'`; return `did_change`."""
    prev_data = dict(merged)
    prev_mode = coordinator.visuals.wallpaper_mode
    prev_col = coordinator.visuals.wallpaper_collection
    prev_favs = coordinator.visuals.wallpaper_favorites
    prev_current = coordinator.visuals.current_wallpaper

    source_id, collection_id, cleaned_ids = selection
    merged[CONF_WALLPAPER_MODE] = mode
    next_current = prev_current
    reset_source = False
    if mode == "off":
        merged[CONF_WALLPAPER_SOURCE] = ""
        merged[CONF_WALLPAPER_COLLECTION] = ""
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        next_current = ""
        reset_source = True
    elif mode == "single":
        merged[CONF_WALLPAPER_SOURCE] = source_id
        merged[CONF_WALLPAPER_COLLECTION] = ""
        next_current = source_id
        reset_source = True
        if cycle_minutes is None:
            merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
    elif mode == "collection":
        merged[CONF_WALLPAPER_COLLECTION] = collection_id
        merged[CONF_WALLPAPER_SOURCE] = ""
        if prev_mode != "collection" or prev_col != collection_id:
            next_current = ""
            reset_source = True
    elif mode == "custom":
        merged[CONF_WALLPAPER_FAVORITES] = list(cleaned_ids)
        merged[CONF_WALLPAPER_COLLECTION] = ""
        merged[CONF_WALLPAPER_SOURCE] = ""
        if prev_mode != "custom" or prev_favs != list(cleaned_ids):
            next_current = ""
            reset_source = True
    if cycle_minutes is not None:
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = max(0, int(cycle_minutes))

    if merged == prev_data and next_current == prev_current:
        return False
    if reset_source:
        coordinator.visuals.current_wallpaper = next_current
        coordinator.visuals.set_configured_wallpaper_source(next_current)
    coordinator.update_device_config(merged, mark_applied=True)
    coordinator.visuals.bind_wallpaper_cycle_timer()
    return True


def _apply_screensaver_pool_locked(
    coordinator: LatterCoordinator,
    merged: dict[str, Any],
    mode: str,
    selection: tuple[str, str, list[str]],
    timing: tuple[Any, Any],
) -> bool:
    """Mutate `merged` and coordinator runtime state for `target == 'screensaver'`; return `did_change`."""
    prev_data = dict(merged)
    prev_mode = coordinator.visuals.screensaver_photo_mode
    prev_col = coordinator.visuals.screensaver_photo_collection
    prev_ids = coordinator.visuals.screensaver_photo_ids
    prev_current = coordinator.visuals.current_screensaver_photo

    source_id, collection_id, cleaned_ids = selection
    cycle_minutes, shuffle = timing
    merged[CONF_SCREENSAVER_PHOTO_MODE] = mode
    next_current = prev_current
    if mode == "off":
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
        next_current = ""
    elif mode == "single":
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = source_id
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
        next_current = source_id
    elif mode == "collection":
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = collection_id
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        if prev_mode != "collection" or prev_col != collection_id:
            next_current = ""
    elif mode == "custom":
        merged[CONF_SCREENSAVER_PHOTO_IDS] = list(cleaned_ids)
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        if prev_mode != "custom" or prev_ids != list(cleaned_ids):
            next_current = ""
    if cycle_minutes is not None:
        merged[CONF_SCREENSAVER_CYCLE_MINUTES] = max(0, int(cycle_minutes))
    if shuffle is not None:
        merged[CONF_SCREENSAVER_SHUFFLE] = bool(shuffle)

    if merged == prev_data and next_current == prev_current:
        return False
    coordinator.visuals.current_screensaver_photo = next_current
    coordinator.update_device_config(merged, mark_applied=True)
    coordinator.visuals.bind_screensaver_cycle_timer()
    return True


async def _cmd_set_device_photo_pool(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    if coordinator.is_ble_tag:
        raise StudioCommandError(
            "not_supported",
            f"{coordinator.device_title} is a BLE tag and does not support photo pools",
        )
    target = str(body.get("target") or "").strip().lower()
    if target not in ("wallpaper", "screensaver"):
        raise StudioCommandError(
            "invalid_format", "target must be 'wallpaper' or 'screensaver'"
        )
    mode = str(body.get("mode") or "").strip().lower()
    if mode not in ("off", "single", "collection", "custom"):
        raise StudioCommandError(
            "invalid_format", "mode must be one of off, single, collection, custom"
        )
    cycle_minutes = body.get("cycle_minutes")
    shuffle = body.get("shuffle")
    expected_rev = body.get("expected_config_rev")

    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        selection = _validate_photo_pool_selection(hass, body, target=target, mode=mode)
        merged = dict(coordinator.device_data)
        if target == "wallpaper":
            did_change = _apply_wallpaper_pool_locked(
                coordinator, merged, mode, selection, cycle_minutes
            )
        else:
            did_change = _apply_screensaver_pool_locked(
                coordinator, merged, mode, selection, (cycle_minutes, shuffle)
            )
        if did_change:
            coordinator.schedule_persist_runtime_state()
            coordinator.async_notify_listeners()


async def _cmd_copy_pinned_from_device(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    if coordinator.is_ble_tag:
        raise StudioCommandError(
            "not_supported",
            f"{coordinator.device_title} is a BLE tag and does not support pinned shortcuts",
        )
    source_subentry_id = str(body.get("source_subentry_id") or "").strip()
    if not source_subentry_id or source_subentry_id == coordinator.subentry_id:
        raise StudioCommandError(
            "invalid_target",
            "Choose a different Latter display to copy pinned shortcuts from",
        )
    source_coord = resolve_target_coordinator(hass, source_subentry_id)
    if source_coord is None or source_coord.is_ble_tag:
        raise StudioCommandError(
            "invalid_target",
            f"Source Device '{source_subentry_id}' is not a valid Latter display",
        )
    expected_rev = body.get("expected_config_rev")
    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        copied_items = normalize_pinned_items(
            source_coord.prefs.pinned_items, strict=False
        )
        copied_titles = normalize_pinned_page_titles(
            source_coord.prefs.pinned_page_titles, strict=False
        )
        current = coordinator.device_data
        merged: dict[str, Any] = {
            **current,
            CONF_PINNED_ITEMS: copied_items,
            CONF_PINNED_PAGE_TITLES: copied_titles,
        }
        _strip_global_keys_from_device_cfg(merged)
        if merged != current:
            coordinator.update_device_config(merged)
            await coordinator.async_apply_options()
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Copied Pinned layout ({len(copied_items)} tiles) from '{source_coord.device_slug}' to '{coordinator.device_slug}'",
    )


async def _cmd_reset_device(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    expected_rev = body.get("expected_config_rev")
    device_settings = bool(body.get("device_settings", True))
    latter_options = bool(body.get("latter_options", True))
    try:
        await async_reset_device(
            hass,
            coordinator,
            device_settings=device_settings,
            latter_options=latter_options,
            expected_rev=int(expected_rev) if expected_rev is not None else None,
        )
    except DeviceResetConflictError as err:
        raise StudioCommandError("conflict", str(err)) from err
    except ServiceValidationError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    except HomeAssistantError as err:
        raise StudioCommandError("command_failed", str(err)) from err
    parts = [
        p
        for p, on in (
            ("device settings", device_settings),
            ("Latter options", latter_options),
        )
        if on
    ]
    extra["reset_parts"] = parts
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Reset to defaults ({', '.join(parts)})",
    )


# ---------------------------------------------------------------------------
# System-Scoped Device Discovery, Adoption & Removal Handlers
# ---------------------------------------------------------------------------


async def _cmd_ignore_discovered_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "esphome_device_id is required")
    dev = get_bound_esphome_device(hass, esp_dev_id)
    if dev is None:
        raise StudioCommandError("not_found", f"Unknown ESPHome device '{esp_dev_id}'")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_ignored = live_cfg.get(CONF_IGNORED_DISCOVERED_DEVICES) or []
        ignored = [
            str(x).strip()
            for x in (raw_ignored if isinstance(raw_ignored, list) else [])
            if str(x or "").strip()
        ]
        if esp_dev_id not in ignored:
            ignored = [*ignored, esp_dev_id][:MAX_IGNORED_DISCOVERED]
            _, changed_keys = await async_save_global_config(
                hass, {CONF_IGNORED_DISCOVERED_DEVICES: ignored}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        log_studio_event(hass, "INFO", "studio", f"Ignored discovered device '{device_title(dev)}'")


async def _cmd_unignore_discovered_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "esphome_device_id is required")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_ignored = live_cfg.get(CONF_IGNORED_DISCOVERED_DEVICES) or []
        ignored = [
            str(x).strip()
            for x in (raw_ignored if isinstance(raw_ignored, list) else [])
            if str(x or "").strip() and str(x).strip() != esp_dev_id
        ]
        if ignored != raw_ignored:
            _, changed_keys = await async_save_global_config(
                hass, {CONF_IGNORED_DISCOVERED_DEVICES: ignored}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


async def _cmd_remove_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
    target_coord = find_by_subentry_id(
        iter_coordinators(hass), str(body.get("subentry_id") or "")
    )
    if target_coord is None:
        raise StudioCommandError(
            "not_found", "subentry_id of the Device to remove is missing or unknown"
        )
    removed_slug = target_coord.device_slug
    hass.config_entries.async_remove_subentry(target_coord.entry, target_coord.subentry_id)
    log_studio_event(hass, "INFO", "studio", f"Removed device '{removed_slug}' from Latter")
    extra["removed_subentry_id"] = target_coord.subentry_id


def _validate_add_latter_device_request(
    hass: HomeAssistant, system_entry: Any, body: dict[str, Any]
) -> tuple[dr.DeviceEntry, dict[str, Any]]:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "Choose a discovered Latter ESPHome Device")
    dev = get_bound_esphome_device(hass, esp_dev_id)
    if (
        dev is None
        or not is_esphome_device(hass, dev)
        or not is_latter_compatible_esphome_device(hass, dev)
    ):
        raise StudioCommandError(
            "not_latter_device", "Selected ESPHome device is not running Latter firmware"
        )
    if bound_elsewhere(system_entry, dev, device_unique_id(dev)):
        raise StudioCommandError(
            "already_configured", f"'{device_title(dev)}' is already managed in Latter"
        )
    raw_group = str(body.get("device_group") or "auto").strip() or "auto"
    if raw_group not in ("auto", DEFAULT_DEVICE_GROUP) and not any(
        g.get("id") == raw_group for g in get_device_groups_readonly(hass)
    ):
        raise StudioCommandError("not_found", f"Unknown Device Group '{raw_group}'")
    raw_person = str(body.get("assigned_person") or "").strip()
    assigned_person = (
        clean_entity_id(raw_person, ("person",), strict=False, label="assigned_person")
        if raw_person
        else ""
    )
    if raw_person and (
        not assigned_person
        or (
            hass.states.get(assigned_person) is None
            and er.async_get(hass).async_get(assigned_person) is None
        )
    ):
        raise StudioCommandError("not_found", f"Unknown person entity '{raw_person}'")
    init_data: dict[str, Any] = {CONF_ESPHOME_DEVICE_ID: dev.id, CONF_DEVICE_GROUP: raw_group}
    if assigned_person:
        init_data[CONF_ASSIGNED_PERSON] = assigned_person
    return dev, init_data


async def _cmd_add_latter_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
    system_entries = hass.config_entries.async_entries(DOMAIN)
    if not system_entries:
        raise StudioCommandError("not_found", "Latter System entry is not set up")
    dev, init_data = _validate_add_latter_device_request(hass, system_entries[0], body)
    flow_res = await hass.config_entries.subentries.async_init(
        (system_entries[0].entry_id, SUBENTRY_DEVICE),
        context={"source": "user"},
        data=init_data,
    )
    if isinstance(flow_res, Mapping) and flow_res.get("type") != "create_entry":
        reason = str(
            flow_res.get("reason")
            or next(iter((flow_res.get("errors") or {}).values()), "")
            or "invalid_format"
        )
        raise StudioCommandError(reason, f"Could not add '{device_title(dev)}' ({reason})")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        live_cfg = get_global_config(hass)
        raw_ignored = live_cfg.get(CONF_IGNORED_DISCOVERED_DEVICES) or []
        if isinstance(raw_ignored, list) and dev.id in raw_ignored:
            cleaned_ignored = [
                str(x).strip()
                for x in raw_ignored
                if str(x or "").strip() and str(x).strip() != dev.id
            ]
            _, changed_keys = await async_save_global_config(
                hass, {CONF_IGNORED_DISCOVERED_DEVICES: cleaned_ignored}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    adopted_coord = next(
        (c for c in iter_coordinators(hass) if c.esphome_device_id == dev.id), None
    )
    matched_sub = (
        adopted_coord.subentry_id
        if adopted_coord is not None
        else next(
            (
                sub.subentry_id
                for sub in system_entries[0].subentries.values()
                if sub.data.get(CONF_ESPHOME_DEVICE_ID) == dev.id
            ),
            "",
        )
    )
    if matched_sub:
        extra["adopted_subentry_id"] = matched_sub
    log_studio_event(hass, "INFO", "studio", f"Adopted Latter device '{device_title(dev)}'")


DEVICES_DEVICE_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "save_device_config": _schema({
        vol.Optional("config"): dict,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "device_action": _schema({vol.Required("action"): _str_cap(64)}),
    "esphome_entity_action": _schema({
        vol.Optional("entity_id"): vol.Any(_str_cap(128), None),
        vol.Optional("action"): _str_cap(64),
        vol.Optional("level"): vol.Any(_non_bool_number, str, None),
        vol.Optional("option"): vol.Any(_str_cap(128), None),
    }),
    "set_device_photo_pool": _schema({
        vol.Required("target"): _str_cap(32),
        vol.Required("mode"): _str_cap(32),
        vol.Optional("source_id"): vol.Any(_str_cap(128), None),
        vol.Optional("collection_id"): vol.Any(_str_cap(64), None),
        vol.Optional("photo_ids"): [_str_cap(128)],
        vol.Optional("cycle_minutes"): vol.Any(_non_bool_int, None),
        vol.Optional("shuffle"): vol.Any(bool, None),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "copy_pinned_from_device": _schema({
        vol.Optional("source_subentry_id"): vol.Any(_str_cap(128), None),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

DEVICES_DEVICE_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "save_device_config": _cmd_save_device_config,
    "device_action": _cmd_device_action,
    "esphome_entity_action": _cmd_esphome_entity_action,
    "set_device_photo_pool": _cmd_set_device_photo_pool,
    "copy_pinned_from_device": _cmd_copy_pinned_from_device,
}

DEVICES_SYSTEM_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "ignore_discovered_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "unignore_discovered_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "remove_device": _schema({
        vol.Optional("subentry_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "add_latter_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("device_group"): _str_cap(64),
        vol.Optional("assigned_person"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

DEVICES_SYSTEM_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "ignore_discovered_device": _cmd_ignore_discovered_device,
    "unignore_discovered_device": _cmd_unignore_discovered_device,
    "remove_device": _cmd_remove_device,
    "add_latter_device": _cmd_add_latter_device,
}

DEVICES_LIFECYCLE_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "reset_device": _schema({
        vol.Optional("device_settings", default=True): bool,
        vol.Optional("latter_options", default=True): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

DEVICES_LIFECYCLE_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "reset_device": _cmd_reset_device,
}

DEVICES_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    **DEVICES_DEVICE_COMMAND_SCHEMAS,
    **DEVICES_SYSTEM_COMMAND_SCHEMAS,
    **DEVICES_LIFECYCLE_COMMAND_SCHEMAS,
}

DEVICES_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    **DEVICES_DEVICE_COMMAND_HANDLERS,
    **DEVICES_SYSTEM_COMMAND_HANDLERS,
    **DEVICES_LIFECYCLE_COMMAND_HANDLERS,
}

__all__ = [
    "DEVICES_COMMAND_HANDLERS",
    "DEVICES_COMMAND_SCHEMAS",
    "DEVICES_DEVICE_COMMAND_HANDLERS",
    "DEVICES_DEVICE_COMMAND_SCHEMAS",
    "DEVICES_LIFECYCLE_COMMAND_HANDLERS",
    "DEVICES_LIFECYCLE_COMMAND_SCHEMAS",
    "DEVICES_SYSTEM_COMMAND_HANDLERS",
    "DEVICES_SYSTEM_COMMAND_SCHEMAS",
    "MAX_PHOTO_POOL_IDS",
    "_cmd_add_latter_device",
    "_cmd_copy_pinned_from_device",
    "_cmd_device_action",
    "_cmd_esphome_entity_action",
    "_cmd_ignore_discovered_device",
    "_cmd_remove_device",
    "_cmd_reset_device",
    "_cmd_save_device_config",
    "_cmd_set_device_photo_pool",
    "_cmd_unignore_discovered_device",
    "build_device_capabilities",
    "build_device_config_data",
    "build_device_live_payload",
    "build_device_prefs_payload",
    "build_discovered_latter_devices",
    "build_quick_actions_payload",
    "build_speaker_volume_payload",
    "build_system_device_item",
]
