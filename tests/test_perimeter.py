"""Tests for Home Hub rebuild, alarm caps, separate alarm vs Latter PINs, climate/cover controls, and categories."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
import pytest

from custom_components.latter import (
    binary_sensor as binary_sensor_mod,
    device_tracker as device_tracker_mod,
    sensor as sensor_mod,
)
from custom_components.latter.areas.curation import (
    compute_alarm_caps,
    compute_climate_caps,
    compute_vacuum_caps,
)
from custom_components.latter.areas.telemetry import (
    get_available_home_categories,
    get_home_alarms_summary,
    get_home_hub_summary,
)
from custom_components.latter.backup import async_restore_backup_bundle, build_backup_bundle
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_BROADCAST_SPEAKERS,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_GARAGE_ENTITIES,
    CONF_HOME_CATEGORIES,
    CONF_LOCK_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
    DOMAIN,
    MIN_PROTOCOL_REV,
    PRESENCE_UNRECORDED_ATTRS,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.protocol_codec import ALARMS_PANELS_MAX
from custom_components.latter.protocol_policy import (
    hash_security_pin,
    is_sensitive_perimeter_action,
    normalize_effective_area_action,
    wrap_pin_code,
)
from custom_components.latter.repairs import async_audit_coordinator_health, async_audit_system_health
from custom_components.latter.repairs_keys import missing_mapped_entity_issue_id
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.studio.settings_cleaners import SettingsScopeError, clean_system_settings
from tests.helpers import call_ws, get_service_calls, make_ws_connection, mock_service


async def test_home_hub_rebuild_alarm_caps_separate_pins_climate_cover_and_categories(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify alarm_caps bitmask, separate HA alarm vs Latter PINs, climate/cover/lock/vacuum dispatch, and 6-tab categories."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # 1. Seed Home Hub entities: alarm with code_format="number", code_arm_required=False, supported_features=3
    hass.states.async_set(
        "alarm_control_panel.home_alarm",
        "armed_away",
        {
            "friendly_name": "Home Security",
            "code_format": "number",
            "code_arm_required": False,
            "supported_features": 3,
        },
    )
    hass.states.async_set(
        "climate.main_thermostat",
        "heat",
        {
            "friendly_name": "Main Thermostat",
            "temperature": 70,
            "current_temperature": 68.5,
            "hvac_modes": ["off", "heat", "cool", "auto"],
        },
    )
    hass.states.async_set(
        "lock.front_door",
        "locked",
        {"friendly_name": "Front Door", "supported_features": 0},
    )
    hass.states.async_set(
        "cover.main_garage",
        "closed",
        {"device_class": "garage", "friendly_name": "Main Garage"},
    )
    hass.states.async_set(
        "vacuum.robo_vac",
        "docked",
        {"friendly_name": "Robo Vac"},
    )
    hass.states.async_set(
        "camera.front_porch",
        "idle",
        {"friendly_name": "Front Porch"},
    )
    hass.states.async_set(
        "tts.piper",
        "unknown",
        {"friendly_name": "Piper TTS"},
    )
    await hass.async_block_till_done()

    global_cfg = get_global_config(hass)
    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.home_alarm"]
    global_cfg[CONF_THERMOSTAT_ENTITIES] = ["climate.main_thermostat"]
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
    global_cfg[CONF_GARAGE_ENTITIES] = ["cover.main_garage"]
    global_cfg[CONF_VACUUM_ENTITIES] = ["vacuum.robo_vac"]
    global_cfg[CONF_BROADCAST_SPEAKERS] = ["media_player.kitchen_speaker"]
    global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_porch"]

    # Set Latter System Security PIN to "2580" and stationary require_pin policy
    global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("2580")
    coord.runtime.hello_manifest = {**coord.hardware_manifest, "stationary": 1}
    assert coord.prefs.security_pin_policy == "require_pin"

    # Verify alarm_caps bitmask = 1 (disarm code) | 4 (arm_home) | 8 (arm_away) = 13
    alarms_sum = get_home_alarms_summary(hass, ["alarm_control_panel.home_alarm"])
    assert alarms_sum[0]["alarm_caps"] == 13
    assert compute_alarm_caps(None) == 0

    # Verify code_format=="number" + code_arm_required=True -> 1 | 2 | 4 | 8 | 16 = 31, +arm_vacation (sf=39) -> 63
    hass.states.async_set(
        "alarm_control_panel.full_caps",
        "disarmed",
        {"code_format": "number", "code_arm_required": True, "supported_features": 7},
    )
    assert compute_alarm_caps(hass.states.get("alarm_control_panel.full_caps")) == 31
    hass.states.async_set(
        "alarm_control_panel.vacation_caps",
        "disarmed",
        {"code_format": "number", "code_arm_required": True, "supported_features": 39},
    )
    assert compute_alarm_caps(hass.states.get("alarm_control_panel.vacation_caps")) == 63
    # Non-numeric code_format=="text" must NOT advertise numeric PIN pad bits (0x01 | 0x02)
    hass.states.async_set(
        "alarm_control_panel.text_caps",
        "disarmed",
        {"code_format": "text", "code_arm_required": True, "supported_features": 7},
    )
    assert compute_alarm_caps(hass.states.get("alarm_control_panel.text_caps")) == 28
    hass.states.async_set(
        "alarm_control_panel.text_vacation_caps",
        "disarmed",
        {"code_format": "text", "code_arm_required": True, "supported_features": 39},
    )
    assert compute_alarm_caps(hass.states.get("alarm_control_panel.text_vacation_caps")) == 60
    hass.states.async_set(
        "alarm_control_panel.zero_sf",
        "disarmed",
        {"code_format": None, "supported_features": 0},
    )
    assert compute_alarm_caps(hass.states.get("alarm_control_panel.zero_sf")) == 12
    assert compute_climate_caps(None) == 0
    assert compute_vacuum_caps(None) == 0

    # Verify home_hub_catalog / home_hub_live / device_runtime_config & cameras_catalog wire frames
    coord.invalidate_domains(
        "device_runtime_config",
        "home_hub_catalog",
        "home_hub_live",
        "cameras_catalog",
        "intercom_call",
        "intercom_peers",
    )
    _hh_st, hh_cat_attrs = coord.domain_cache.get_home_hub_catalog_payload()
    _hhl_st, hh_live_attrs = coord.domain_cache.get_home_hub_live_payload()
    _rc_st, rc_attrs = coord.domain_cache.get_device_runtime_config_payload()
    assert hh_cat_attrs["alarms"][0]["alarm_caps"] == 13
    assert hh_cat_attrs["thermostats"][0]["caps"] == 79
    assert hh_cat_attrs["vacuums"][0]["caps"] == 11
    assert rc_attrs["home_categories"] == "alarm,intercom,thermostat,entry,vacuum"
    rc_d = json.loads(rc_attrs["payload"])["d"]
    assert rc_d["home_categories"] == "alarm,intercom,thermostat,entry,vacuum"
    hh_cat_d = json.loads(hh_cat_attrs["frames"][0])["d"]
    assert {"id": "alarm_control_panel.home_alarm", "n": "Home Security", "a": "", "c": 13} in hh_cat_d["alarms_meta"]
    assert {"id": "climate.main_thermostat", "n": "Main Thermostat", "a": "", "c": 79} in hh_cat_d["thermostats_meta"]
    assert {"id": "lock.front_door", "n": "Front Door", "a": ""} in hh_cat_d["locks_meta"]
    assert {"id": "cover.main_garage", "n": "Main Garage", "a": ""} in hh_cat_d["garages_meta"]
    assert {"id": "vacuum.robo_vac", "n": "Robo Vac", "a": "", "c": 11} in hh_cat_d["vacuums_meta"]
    hh_live_d = json.loads(hh_live_attrs["payload"])["d"]
    assert hh_live_d["alarms_state"] == ["armed_away"]
    assert {"s": "heat", "t": 70, "c": 68.5} in hh_live_d["thermostats_state"]
    assert hh_live_d["locks_state"] == ["locked"]
    assert hh_live_d["garages_state"] == ["closed"]
    assert hh_live_d["vacuums_state"] == ["docked"]

    _cam_st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
    cam_d = json.loads(cam_attrs["frames"][0])["d"]
    assert "/api/latter/camera_stream/" in cam_d["camera_stream_url"]

    # Custom category ordering is preserved
    hub_sum = get_home_hub_summary(
        hass,
        thermostat_entities=["climate.main_thermostat"],
        lock_entities=["lock.front_door"],
        garage_entities=["cover.main_garage"],
        vacuum_entities=["vacuum.robo_vac"],
    )
    assert (
        get_available_home_categories(
            alarms_sum,
            hub_sum,
            home_categories="vacuum,intercom,alarm,entry,thermostat",
            coordinator=coord,
            hass=hass,
        )
        == "vacuum,intercom,alarm,entry,thermostat"
    )
    assert coord.prefs.home_categories_csv == "alarm,intercom,thermostat,entry,vacuum"
    assert CONF_HOME_CATEGORIES == "home_categories"

    # Register service recorders
    svc_calls: list[tuple[str, str, dict[str, Any]]] = []
    for dom_name, svcs in {
        "alarm_control_panel": (
            "alarm_arm_home",
            "alarm_arm_away",
            "alarm_arm_night",
            "alarm_arm_vacation",
            "alarm_disarm",
        ),
        "climate": ("set_temperature", "set_hvac_mode"),
        "lock": ("lock", "unlock"),
        "cover": ("open_cover", "close_cover", "stop_cover"),
        "vacuum": (
            "start",
            "turn_on",
            "pause",
            "stop",
            "turn_off",
            "return_to_base",
            "clean_spot",
            "locate",
        ),
    }.items():
        for svc_name in svcs:
            hass.services.async_register(
                dom_name,
                svc_name,
                lambda call, d=dom_name, s=svc_name: svc_calls.append(
                    (d, s, dict(call.data))
                ),
            )

    # 2. Separate PINs on alarm_control_panel.home_alarm:
    # Arming requires ZERO PIN when code_arm_required=False and omits "code"
    assert coord.transport.refresh_pin_session_key() is True
    hub_nonce = 0
    alarm_eid = "alarm_control_panel.home_alarm"

    def _wrap_hub(ent: str, act: str, pin: str) -> str:
        nonlocal hub_nonce
        hub_nonce += 1
        return wrap_pin_code(
            coord.transport.pin_key_id, coord.transport.pin_key_bytes, hub_nonce, ent, act, pin
        )

    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {
            "entity_id": alarm_eid,
            "action": "arm_home",
        },
    )
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {"entity_id": alarm_eid, "action": "arm_away"},
    )
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {"entity_id": alarm_eid, "action": "arm_vacation"},
    )
    assert ("alarm_control_panel", "alarm_arm_home", {"entity_id": alarm_eid}) in svc_calls
    assert ("alarm_control_panel", "alarm_arm_away", {"entity_id": alarm_eid}) in svc_calls
    assert ("alarm_control_panel", "alarm_arm_vacation", {"entity_id": alarm_eid}) in svc_calls

    # Disarm with empty PIN when code_format="number" -> security_pin_required
    with pytest.raises(ServiceValidationError) as exc_empty_pin:
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": alarm_eid, "action": "disarm"},
        )
    assert exc_empty_pin.value.translation_key == "security_pin_required"

    # Disarm with non-4..12-digit / unwrapped PIN when code_format="number" -> security_pin_invalid
    with pytest.raises(ServiceValidationError) as exc_bad_fmt:
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": alarm_eid, "action": "disarm", "code": "12"},
        )
    assert exc_bad_fmt.value.translation_key == "security_pin_invalid"

    # Disarm with HA's SEPARATE alarm PIN ("9876", different from Latter's "2580"!) SUCCEEDS and forwards code!
    svc_calls.clear()
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {
            "entity_id": alarm_eid,
            "action": "disarm",
            "code": _wrap_hub(alarm_eid, "disarm", "9876"),
        },
    )
    assert svc_calls == [
        (
            "alarm_control_panel",
            "alarm_disarm",
            {"entity_id": alarm_eid, "code": "9876"},
        )
    ]

    # When HA alarm has NO code_format, disarm falls back to Latter's security_pin_hash ("2580")
    hass.states.async_set(
        alarm_eid,
        "armed_home",
        {"friendly_name": "Home Security", "code_format": None, "code_arm_required": False},
    )
    with pytest.raises(ServiceValidationError) as exc_wrong_latter_pin:
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": alarm_eid,
                "action": "disarm",
                "code": _wrap_hub(alarm_eid, "disarm", "9876"),
            },
        )
    assert exc_wrong_latter_pin.value.translation_key == "security_pin_invalid"

    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {
            "entity_id": alarm_eid,
            "action": "disarm",
            "code": _wrap_hub(alarm_eid, "disarm", "2580"),
        },
    )

    # Restore code_format="number" and verify security_pin_policy="block" rejects disarm
    hass.states.async_set(
        alarm_eid,
        "armed_away",
        {"friendly_name": "Home Security", "code_format": "number", "code_arm_required": False},
    )
    sub = entry.subentries["sub_pocket"]
    hass.config_entries.async_update_subentry(
        entry, sub, data={**sub.data, CONF_SECURITY_PIN_POLICY: "block"}
    )
    coord.subentry = entry.subentries["sub_pocket"]
    await coord.async_apply_options()

    with pytest.raises(ServiceValidationError) as exc_blocked_disarm:
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": alarm_eid,
                "action": "disarm",
                "code": _wrap_hub(alarm_eid, "disarm", "9876"),
            },
        )
    assert exc_blocked_disarm.value.translation_key == "security_action_blocked"

    # Switch back to require_pin for lock/garage tests
    hass.config_entries.async_update_subentry(
        entry, sub, data={**sub.data, CONF_SECURITY_PIN_POLICY: "require_pin"}
    )
    coord.subentry = entry.subentries["sub_pocket"]
    await coord.async_apply_options()

    # 3. Thermostat setpoint & HVAC mode adaptation
    svc_calls.clear()
    for clim_act, clim_extra in (
        ("set_temperature", {"level": 72.5}),
        ("hvac_heat", {}),
        ("hvac_cool", {}),
        ("hvac_heat_cool", {}),
        ("hvac_off", {}),
    ):
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": "climate.main_thermostat", "action": clim_act, **clim_extra},
        )
    # Reverse adaptation: hvac_modes has "heat_cool" (not "auto") -> adapts "hvac_auto" to "heat_cool"
    hass.states.async_set(
        "climate.main_thermostat",
        "heat_cool",
        {"hvac_modes": ["off", "heat", "cool", "heat_cool"]},
    )
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {"entity_id": "climate.main_thermostat", "action": "hvac_auto"},
    )
    assert (
        "climate",
        "set_temperature",
        {"entity_id": "climate.main_thermostat", "temperature": 72.5},
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "heat"},
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "cool"},
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "auto"},
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "off"},
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "heat_cool"},
    ) in svc_calls

    # 4. Lock, Garage (open_cover / close_cover / stop_cover idempotent), and Vacuum
    svc_calls.clear()
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {"entity_id": "lock.front_door", "action": "lock"},
    )
    with pytest.raises(ServiceValidationError) as exc_lock_pin:
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": "lock.front_door",
                "action": "unlock",
                "code": _wrap_hub("lock.front_door", "unlock", "9876"),
            },
        )
    assert exc_lock_pin.value.translation_key == "security_pin_invalid"
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {
            "entity_id": "lock.front_door",
            "action": "unlock",
            "code": _wrap_hub("lock.front_door", "unlock", "2580"),
        },
    )

    # Garage is currently "closed": close_cover MUST still call close_cover (never toggle open!)
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {"entity_id": "cover.main_garage", "action": "close_cover"},
    )
    await _sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {
            "entity_id": "cover.main_garage",
            "action": "open_cover",
            "code": _wrap_hub("cover.main_garage", "open_cover", "2580"),
        },
    )
    for g_ent, g_act in (
        ("cover.main_garage", "stop_cover"),
        ("vacuum.robo_vac", "start"),
        ("vacuum.robo_vac", "pause"),
        ("vacuum.robo_vac", "return_to_base"),
    ):
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": g_ent, "action": g_act},
        )

    assert ("lock", "lock", {"entity_id": "lock.front_door"}) in svc_calls
    assert ("lock", "unlock", {"entity_id": "lock.front_door"}) in svc_calls
    assert ("cover", "close_cover", {"entity_id": "cover.main_garage"}) in svc_calls
    assert ("cover", "open_cover", {"entity_id": "cover.main_garage"}) in svc_calls
    assert ("cover", "stop_cover", {"entity_id": "cover.main_garage"}) in svc_calls
    assert ("vacuum", "start", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "pause", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "return_to_base", {"entity_id": "vacuum.robo_vac"}) in svc_calls

    # 5. Dual-setpoint range + fan_only + dry + Celsius climate_caps & range setpoint shifting
    hass.states.async_set(
        "climate.main_thermostat",
        "heat_cool",
        {
            "friendly_name": "Main Thermostat",
            "hvac_modes": ["off", "heat", "cool", "heat_cool", "fan_only", "dry"],
            "supported_features": 2,
            "temperature": None,
            "target_temp_low": 20.0,
            "target_temp_high": 24.0,
            "current_temperature": 21.5,
            "temperature_unit": "°C",
        },
    )
    assert compute_climate_caps(hass.states.get("climate.main_thermostat")) == 0xFF
    range_sum = get_home_hub_summary(
        hass, thermostat_entities=["climate.main_thermostat"]
    )
    assert range_sum["thermostats"][0]["target_temp"] == 22
    assert range_sum["thermostats"][0]["caps"] == 0xFF

    # Odd spread midpoint (20.0 .. 23.0 -> 21.5)
    hass.states.async_set(
        "climate.main_thermostat",
        "heat_cool",
        {
            "friendly_name": "Main Thermostat",
            "hvac_modes": ["off", "heat", "cool", "heat_cool", "fan_only", "dry"],
            "supported_features": 2,
            "temperature": None,
            "target_temp_low": 20.0,
            "target_temp_high": 23.0,
            "current_temperature": 21.5,
            "temperature_unit": "°C",
        },
    )
    assert (
        get_home_hub_summary(hass, thermostat_entities=["climate.main_thermostat"])[
            "thermostats"
        ][0]["target_temp"]
        == 21.5
    )

    svc_calls.clear()
    hass.states.async_set(
        "climate.main_thermostat",
        "heat_cool",
        {
            "friendly_name": "Main Thermostat",
            "hvac_modes": ["off", "heat", "cool", "heat_cool", "fan_only", "dry"],
            "supported_features": 2,
            "temperature": None,
            "target_temp_low": 20.0,
            "target_temp_high": 24.0,
            "current_temperature": 21.5,
            "temperature_unit": "°C",
        },
    )
    for act_c, extra_c in (
        ("set_temperature", {"level": 23.0}),
        ("hvac_fan_only", {}),
        ("dry", {}),
    ):
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": "climate.main_thermostat",
                "action": act_c,
                **extra_c,
            },
        )
    assert (
        "climate",
        "set_temperature",
        {
            "entity_id": "climate.main_thermostat",
            "target_temp_low": 21.0,
            "target_temp_high": 25.0,
        },
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "fan_only"},
    ) in svc_calls
    assert (
        "climate",
        "set_hvac_mode",
        {"entity_id": "climate.main_thermostat", "hvac_mode": "dry"},
    ) in svc_calls

    # 6. Full VacuumEntityFeature bitmask (`vacuum_caps` = 0x3F) + all vacuum verbs + TURN_ON/TURN_OFF fallback
    hass.states.async_set(
        "vacuum.robo_vac",
        "docked",
        {
            "friendly_name": "Robo Vac",
            "supported_features": 8192 | 4 | 8 | 16 | 1024 | 512,
        },
    )
    assert compute_vacuum_caps(hass.states.get("vacuum.robo_vac")) == 0x3F
    svc_calls.clear()
    for vac_act in ("clean", "pause", "stop", "dock", "clean_spot", "spot", "locate"):
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": "vacuum.robo_vac",
                "action": vac_act,
            },
        )
    assert ("vacuum", "start", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "pause", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "stop", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "return_to_base", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "clean_spot", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "locate", {"entity_id": "vacuum.robo_vac"}) in svc_calls

    # Legacy TURN_ON (1) | TURN_OFF (2) vacuum without START (8192) or STOP (8)
    hass.states.async_set(
        "vacuum.robo_vac",
        "docked",
        {"friendly_name": "Legacy Vac", "supported_features": 1 | 2},
    )
    assert compute_vacuum_caps(hass.states.get("vacuum.robo_vac")) == 0x05
    svc_calls.clear()
    for vac_act in ("start", "stop"):
        await _sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": "vacuum.robo_vac",
                "action": vac_act,
            },
        )
    assert ("vacuum", "turn_on", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert ("vacuum", "turn_off", {"entity_id": "vacuum.robo_vac"}) in svc_calls
    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_perimeter_policy_and_recorder_unrecorded_attrs() -> None:
    """Verify cover step_up PIN gating and canonical PRESENCE_UNRECORDED_ATTRS."""
    assert normalize_effective_area_action("cover", "set_level", has_level=True) == "set_level"
    assert is_sensitive_perimeter_action("cover", "step_up", device_class="garage") is True
    assert is_sensitive_perimeter_action("cover", "set_level", device_class="garage", level=0.4) is False
    assert is_sensitive_perimeter_action("cover", "set_level", device_class="garage", level=0.6) is True

    # Presence entities must exclude volatile telemetry from SQLite recorder
    for attr in ("rssi", "raw_rssi", "distance_m", "last_seen", "closest_proxy"):
        assert attr in PRESENCE_UNRECORDED_ATTRS
    assert PRESENCE_UNRECORDED_ATTRS.issubset(
        sensor_mod.LatterCurrentAreaSensor._unrecorded_attributes
    )
    assert PRESENCE_UNRECORDED_ATTRS.issubset(
        binary_sensor_mod.LatterAreaOccupancyBinarySensor._unrecorded_attributes
    )
    assert PRESENCE_UNRECORDED_ATTRS.issubset(
        device_tracker_mod.LatterBleDeviceTracker._unrecorded_attributes
    )
    assert "area_id" in sensor_mod.LatterCurrentFloorSensor._unrecorded_attributes


async def test_multi_panel_alarms_studio_backup_repairs_and_per_panel_pin(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify multi-panel CONF_ALARM_ENTITIES (up to 8), validation, backup, repairs, and per-panel PIN enforcement."""
    assert ALARMS_PANELS_MAX == 8

    # Cleaner validates domain, deduplicates preserving order, and rejects > ALARMS_PANELS_MAX
    cleaned = clean_system_settings(
        {
            CONF_ALARM_ENTITIES: [
                "alarm_control_panel.main_house",
                "alarm_control_panel.guest_house",
                "alarm_control_panel.main_house",
            ]
        }
    )
    assert cleaned == {
        CONF_ALARM_ENTITIES: [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]
    }
    with pytest.raises(SettingsScopeError):
        clean_system_settings({CONF_ALARM_ENTITIES: ["lock.front_door"]})
    with pytest.raises(SettingsScopeError):
        clean_system_settings(
            {
                CONF_ALARM_ENTITIES: [
                    f"alarm_control_panel.zone_{i}"
                    for i in range(ALARMS_PANELS_MAX + 1)
                ]
            }
        )

    entry, sys_obj, coord = await setup_latter_hub(hass)
    try:
        hass.states.async_set(
            "alarm_control_panel.main_house",
            "armed_away",
            {
                "friendly_name": "Main House",
                "code_format": "number",
                "code_arm_required": False,
                "supported_features": 3,
            },
        )
        hass.states.async_set(
            "alarm_control_panel.guest_house",
            "armed_home",
            {
                "friendly_name": "Guest House",
                "code_format": None,
                "code_arm_required": False,
                "supported_features": 7,
            },
        )
        await hass.async_block_till_done()

        # Save via Studio WS save_system_config
        conn = make_ws_connection(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            studio_rev=STUDIO_REV,
            command="save_system_config",
            payload={
                "config": {
                    CONF_ALARM_ENTITIES: [
                        "alarm_control_panel.main_house",
                        "alarm_control_panel.guest_house",
                    ]
                }
            },
        )
        assert conn.errors == []
        assert get_global_config(hass)[CONF_ALARM_ENTITIES] == [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]

        # Catalog & Live frames pack both panels in lockstep order
        coord.invalidate_domains("home_hub_catalog", "home_hub_live")
        _, cat_attrs = coord.domain_cache.get_home_hub_catalog_payload()
        _, live_attrs = coord.domain_cache.get_home_hub_live_payload()
        cat_d = json.loads(cat_attrs["frames"][0])["d"]
        live_d = json.loads(live_attrs["payload"])["d"]
        assert len(cat_attrs["alarms"]) == 2
        assert {"id": "alarm_control_panel.main_house", "n": "Main House", "a": "", "c": 13} in cat_d["alarms_meta"]
        assert {"id": "alarm_control_panel.guest_house", "n": "Guest House", "a": "", "c": 28} in cat_d["alarms_meta"]
        assert live_d["catalog_rev"] == cat_attrs["rev"]
        assert live_d["alarms_state"] == ["armed_away", "armed_home"]

        # Per-panel PIN dispatch: panel 1 uses native HA numeric code; panel 2 uses Latter System PIN
        get_global_config(hass)[CONF_SECURITY_PIN_HASH] = hash_security_pin("2580")
        coord.runtime.hello_manifest = {**coord.hardware_manifest, "stationary": 1}
        assert coord.transport.refresh_pin_session_key() is True

        disarm_calls: list[dict[str, Any]] = []
        mock_service(
            hass,
            "alarm_control_panel",
            "alarm_disarm",
            lambda call: disarm_calls.append(dict(call.data)),
        )

        # Panel 2 (no native code_format) enforces Latter System PIN ("2580")
        bad_pin = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            1,
            "alarm_control_panel.guest_house",
            "disarm",
            "9999",
        )
        with pytest.raises(ServiceValidationError) as exc_bad:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                "area_action",
                {
                    "entity_id": "alarm_control_panel.guest_house",
                    "action": "disarm",
                    "code": bad_pin,
                },
            )
        assert exc_bad.value.translation_key == "security_pin_invalid"

        good_guest_pin = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            2,
            "alarm_control_panel.guest_house",
            "disarm",
            "2580",
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": "alarm_control_panel.guest_house",
                "action": "disarm",
                "code": good_guest_pin,
            },
        )
        assert disarm_calls == [
            {"entity_id": "alarm_control_panel.guest_house", "code": "2580"}
        ]

        # Primary panel (alarm_entities[0]) disarms with native numeric PIN; retired "home_hub.alarm" alias is blocked
        disarm_calls.clear()
        good_main_pin = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            3,
            "alarm_control_panel.main_house",
            "disarm",
            "4321",
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": "alarm_control_panel.main_house", "action": "disarm", "code": good_main_pin},
        )
        assert disarm_calls == [
            {"entity_id": "alarm_control_panel.main_house", "code": "4321"}
        ]
        with pytest.raises(ServiceValidationError) as exc_retired_alias:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                "area_action",
                {"entity_id": "home_hub.alarm", "action": "arm_home"},
            )
        assert exc_retired_alias.value.translation_key == "security_action_blocked"

        # Backup export/restore preserves alarm_entities
        bundle = build_backup_bundle(hass, "system", [coord])
        assert bundle["global_config"][CONF_ALARM_ENTITIES] == [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]
        get_global_config(hass)[CONF_ALARM_ENTITIES] = []
        await async_restore_backup_bundle(hass, bundle, [coord])
        assert get_global_config(hass)[CONF_ALARM_ENTITIES] == [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]

        # Repairs audit flags missing panel in System CONF_ALARM_ENTITIES and clears once removed
        get_global_config(hass)[CONF_ALARM_ENTITIES] = [
            "alarm_control_panel.main_house",
            "alarm_control_panel.deleted_panel",
        ]
        warnings = async_audit_system_health(hass)
        assert any(
            w.get("code") == "missing_entity"
            and "alarm_control_panel.deleted_panel" in str(w.get("message") or "")
            for w in warnings
        )
        iss_reg = ir.async_get(hass)
        missing_issue = iss_reg.async_get_issue(
            DOMAIN, missing_mapped_entity_issue_id("system")
        )
        assert missing_issue is not None
        assert "alarm_control_panel.deleted_panel" in str(
            (missing_issue.translation_placeholders or {}).get("missing_list") or ""
        )

        get_global_config(hass)[CONF_ALARM_ENTITIES] = [
            "alarm_control_panel.main_house"
        ]
        warnings_after = async_audit_system_health(hass)
        assert not any(
            "alarm_control_panel.deleted_panel" in str(w.get("message") or "")
            for w in warnings_after
        )
        assert (
            iss_reg.async_get_issue(
                DOMAIN, missing_mapped_entity_issue_id("system")
            )
            is None
        )
        assert async_audit_coordinator_health(hass, coord) == []
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_configured_unlock_entity_requires_pin_on_rpc(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Configured garage_entities & camera_configs[*].unlock_entity require perimeter PIN."""
    assert isinstance(STUDIO_REV, int) and STUDIO_REV >= 1
    assert MIN_PROTOCOL_REV <= SUPPORTED_PROTOCOL_REV
    assert (
        is_sensitive_perimeter_action(
            "switch",
            "turn_on",
            entity_id="switch.side_relay",
            is_configured_unlock_entity=True,
        )
        is True
    )
    assert (
        is_sensitive_perimeter_action(
            "cover",
            "open_cover",
            entity_id="cover.living_room_shades",
            is_configured_unlock_entity=False,
        )
        is False
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)
        global_cfg[CONF_SECURITY_PIN_HASH] = "sha256:1111111111111111:deadbeef"
        global_cfg[CONF_GARAGE_ENTITIES] = ["cover.north_bay_opener"]
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
        global_cfg[CONF_CAMERA_CONFIGS] = {
            "camera.front_door": {"unlock_entity": "switch.entry_strike_relay"}
        }
        coord.update_device_config(
            {**coord.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"}
        )
        from tests.helpers import register_entity

        register_entity(
            hass,
            "cover.living_room_shades",
            platform="test",
            area_id="living_room",
            original_name="Living Room Shades",
        )
        hass.states.async_set("switch.entry_strike_relay", "off")
        hass.states.async_set("cover.north_bay_opener", "closed")
        hass.states.async_set("cover.living_room_shades", "closed")

        calls = get_service_calls(hass)
        calls.clear()

        # Configured camera unlock relay blocked without PIN even though entity_id is switch.*
        with pytest.raises(ServiceValidationError):
            await async_dispatch_bound_rpc(
                hass,
                coord,
                "area_action",
                {"entity_id": "switch.entry_strike_relay", "action": "turn_on"},
            )
        assert [c for c in calls if c.domain == "switch"] == []

        # Configured garage cover blocked without PIN even without "garage" in entity_id
        with pytest.raises(ServiceValidationError):
            await async_dispatch_bound_rpc(
                hass,
                coord,
                "area_action",
                {"entity_id": "cover.north_bay_opener", "action": "open"},
            )
        assert [c for c in calls if c.domain == "cover"] == []

        # Unconfigured indoor shade remains unrestricted
        await async_dispatch_bound_rpc(
            hass,
            coord,
            "area_action",
            {"entity_id": "cover.living_room_shades", "action": "open"},
        )
        assert any(
            c.domain == "cover"
            and c.service == "open_cover"
            and c.data.get("entity_id") == "cover.living_room_shades"
            for c in calls
        )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
