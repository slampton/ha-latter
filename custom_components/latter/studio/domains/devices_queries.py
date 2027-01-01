"""Studio `devices` domain read-only query and payload builders."""

from __future__ import annotations

from typing import Any, Final

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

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
    CONF_BLE_BEACON_ENABLED,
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
    CONF_DEVICE_GROUP,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_DEVICE_SLUG,
    CONF_DOCK_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_MA_PLAYER_ENTITY,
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
    CONF_SECURITY_PIN_POLICY,
    CONF_SYNC_DEVICE_AREA,
    CONF_THEME_COLOR_HEX,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_DEVICE_GROUP,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import (
    BATCH_ALL_DEVICE_KEYS,
    coordinator_supports_group_key,
    coordinator_supports_pref,
    resolve_behavior_key_value,
)
from ...identity import (
    device_title,
    esphome_node_name,
    esphome_service,
    iter_unbound_latter_devices,
    peek_unbound_hello_manifest,
)
from ...media.linking import resolve_ma_counterpart_with_source
from ...presence.ble_discovery import inspect_companion_ble_transmitter
from ...protocol_specs import (
    DEVICE_PREF_SPECS,
    humanize_device_model_label,
    resolve_device_pref_value,
)
from ...system_hub import schedule_unbound_manifest_probes
from .common import _DeviceEntityLookup, is_coordinator_online_for_studio
from .photos import resolve_active_photo_thumb_urls
from .presence import (
    resolve_ble_tag_model_and_category,
    resolve_system_device_ble_hint_fields,
)

_DEFAULT_BLE_REF_POWER_DBM: Final = -59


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
        if spec.key == CONF_BLE_BEACON_ENABLED:
            val: bool | int | str = coordinator.presence.native_ble_tracking_enabled
        elif spec.key == CONF_THEME_COLOR_HEX:
            val = coordinator.cfg.device_custom_color
        else:
            val = resolve_device_pref_value(dev_data, spec.key)
        opts = list(spec.options)
        if (
            spec.key == "start_screen"
            and not resolve_device_pref_value(dev_data, "home_screen_enabled")
            and val == "home"
        ):
            val = "time_app"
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
        coordinator.transport.is_online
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

    c_away = coord.presence.is_device_away()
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
        return ("away", "Away") if coord.presence.is_device_away() else ("scanning", "Scanning")
    if not is_online:
        return (
            ("offline", "Sleeping")
            if coord.presence.is_ble_sleep_expected()
            else ("offline", "Offline")
        )
    if has_update:
        return "update", "Update available"
    return "online", "Online"


def _build_system_device_prefs_map(coord: LatterCoordinator) -> dict[str, Any]:
    """Return resolved preference & batchable option values for client-derived Batch Controls."""
    if coord.is_ble_tag:
        return {}
    dev_data = coord.device_data
    out: dict[str, Any] = {}
    for spec in DEVICE_PREF_SPECS:
        if not coordinator_supports_pref(coord, spec):
            continue
        if spec.key == CONF_BLE_BEACON_ENABLED:
            val: Any = coord.presence.native_ble_tracking_enabled
        elif spec.key == CONF_THEME_COLOR_HEX:
            val = coord.cfg.device_custom_color
        else:
            val = resolve_device_pref_value(dev_data, spec.key)
            if (
                spec.key == "start_screen"
                and not resolve_device_pref_value(dev_data, "home_screen_enabled")
                and val == "home"
            ):
                val = "time_app"
        out[spec.key] = val
    for bkey in BATCH_ALL_DEVICE_KEYS:
        if bkey in out or not coordinator_supports_group_key(coord, bkey):
            continue
        if bkey == CONF_WALLPAPER_SOURCE:
            out[bkey] = coord.visuals.wallpaper_source or str(
                resolve_behavior_key_value(dev_data, bkey) or ""
            )
        else:
            out[bkey] = resolve_behavior_key_value(dev_data, bkey)
    return out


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
    live_area_state, _ = coord.presence.get_current_area_and_distance()
    c_grp = device_group if device_group is not None else coord.device_group
    c_manifest = coord.hardware_manifest
    c_dev_id = coord.esphome_device_id
    c_has_native_svc = bool(
        esphome_service(hass, c_dev_id, "latter_push_v1")
        or c_manifest
    )
    tracker = coord.presence.ble_tracker
    build_survey = (
        survey_subentry_id is None
        or (bool(survey_subentry_id) and coord.subentry_id == survey_subentry_id)
        or (
            bool(current_subentry_id)
            and coord.subentry_id == current_subentry_id
            and (coord.is_ble_tag or coord.presence.native_ble_tracking_enabled)
        )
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
        "device_remote_group": coord.cfg.device_remote_group,
        "prefs": _build_system_device_prefs_map(coord),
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
        "pinned_count": 0 if coord.is_ble_tag else len(coord.cfg.pinned_items),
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
        CONF_DEVICE_REMOTE_GROUP: coordinator.cfg.device_remote_group,
        CONF_DEFAULT_SPEAKER: raw_def_spk,
        CONF_MA_PLAYER_ENTITY: str(coordinator.get_opt(CONF_MA_PLAYER_ENTITY, "") or ""),
        CONF_DEFAULT_AREA: effective_default_area,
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
        CONF_DOCK_ITEMS: coordinator.cfg.dock_items,
        CONF_PINNED_ITEMS: coordinator.cfg.pinned_items,
        CONF_PINNED_PAGE_TITLES: coordinator.cfg.pinned_page_titles,
        CONF_AREA_CATEGORIES: coordinator.cfg.area_categories_csv,
        CONF_HOME_CATEGORIES: coordinator.cfg.home_categories_csv,
        CONF_BROADCAST_SPEAKER_ENTITIES: coordinator.cfg.configured_broadcast_speaker_entities,
        CONF_CAMERA_VISIBLE_ENTITIES: coordinator.cfg.configured_camera_visible_entities,
        CONF_CAMERA_CAROUSEL_ENTITIES: coordinator.cfg.configured_camera_carousel_entities,
        CONF_CAMERA_PINNED_ENTITY: coordinator.cfg.configured_camera_pinned_entity,
        CONF_ACTIVITY_CARD: coordinator.cfg.activity_card_enabled,
        CONF_ACTIVITY_SOURCES: coordinator.cfg.activity_sources_csv,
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
        CONF_SCREENSAVER_CAMERA_ENTITY: coordinator.cfg.configured_screensaver_camera_entity,
        CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: coordinator.cfg.configured_screensaver_camera_grid_entities,
        CONF_SECURITY_PIN_POLICY: coordinator.cfg.configured_security_pin_policy,
        "has_security_pin": coordinator.cfg.has_security_pin,
        "has_device_security_pin": bool(coordinator.cfg.device_security_pin_hash),
        **{
            spec.key: resolve_device_pref_value(dev_pref_data, spec.key)
            for spec in DEVICE_PREF_SPECS
        },
        CONF_BLE_BEACON_ENABLED: coordinator.presence.native_ble_tracking_enabled,
        CONF_THEME_COLOR_HEX: coordinator.cfg.device_custom_color,
    }
    if (
        not config_data.get("home_screen_enabled", True)
        and config_data.get("start_screen") == "home"
    ):
        config_data["start_screen"] = "time_app"
    if (
        not coordinator.supports_hw_jpeg
        and config_data.get("camera_doorbell_popup") == "live_video"
    ):
        config_data["camera_doorbell_popup"] = "snapshot"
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
        active_area_name, ble_area_attrs = (
            coordinator.presence.get_current_area_and_distance()
        )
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
        "is_ble_sleep_expected": bool(
            coordinator.presence.is_ble_sleep_expected()
        ),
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
