"""Tests for Area curated entities, area actions, Home Hub strict shared entities, and wrapped PIN RPC."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.components.lock.const import LockEntityFeature
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.latter.areas.actions import async_execute_area_action
from custom_components.latter.areas.catalogs import (
    get_area_available_domains,
    get_area_entities,
    get_areas_summary,
    get_home_wide_entities,
)
from custom_components.latter.areas.curation import (
    COVER_CAP_POSITION,
    COVER_CAP_STOP,
    FAN_CAP_SPEED,
    LIGHT_CAP_BRIGHTNESS,
    LIGHT_CAP_COLOR,
    LIGHT_CAP_COLOR_TEMP,
    LIGHT_CAP_MODE_COLOR,
    compute_entity_caps,
    find_area_media_entities,
    get_entity_level,
    get_light_color_state,
)
from custom_components.latter.areas.registry import match_area_by_name_or_id
from custom_components.latter.areas.telemetry import (
    get_available_home_categories,
    get_home_alarms_summary,
    get_home_hub_summary,
)
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_BROADCAST_SPEAKERS,
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_DOCK_ITEMS,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
    SUBENTRY_DEVICE,
)
from custom_components.latter.groups.esphome_inspector import (
    get_esphome_device_entities,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.protocol_policy import hash_security_pin, wrap_pin_code
from custom_components.latter.remotes import build_remote_live_payload
from tests.helpers import (
    ensure_area,
    get_service_calls,
    make_subentry,
    mock_service,
    register_entity,
)


async def test_context_builder_curated_entities_and_area_actions(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise Area Context Protocol v1 building, curated filtering, whole-home summary, and all action verbs."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # Seed rich controllable & environmental entities in living_room
    seeded: list[tuple[str, str, str, dict[str, Any]]] = [
        ("light.lr_ceiling", "hue", "on", {"brightness": 128, "friendly_name": "Living Room Ceiling"}),
        ("cover.lr_shades", "lutron", "open", {"current_position": 80, "device_class": "shade"}),
        ("fan.lr_fan", "bond", "on", {"percentage": 50, "friendly_name": "Ceiling Fan"}),
        ("switch.lr_outlet", "matter", "off", {"friendly_name": "Lamp Outlet"}),
        ("scene.movie_time", "homeassistant", "scening", {"friendly_name": "Movie Time"}),
        ("script.goodnight", "script", "off", {"friendly_name": "Goodnight"}),
        (
            "climate.lr_hvac",
            "ecobee",
            "heat",
            {"temperature": 70, "current_temperature": 68.5, "current_humidity": 44},
        ),
        (
            "sensor.lr_temp",
            "esphome_env",
            "71.4",
            {"device_class": "temperature", "unit_of_measurement": "°F"},
        ),
        (
            "sensor.lr_hum",
            "esphome_env",
            "46",
            {"device_class": "humidity", "unit_of_measurement": "%"},
        ),
        (
            "media_player.lr_ma",
            "music_assistant",
            "playing",
            {"volume_level": 0.4, "mass_player_type": "player", "friendly_name": "LR Speaker"},
        ),
        ("remote.lr_tv", "androidtv_remote", "on", {"friendly_name": "Living TV"}),
    ]
    for eid, platform, st_val, attrs in seeded:
        register_entity(hass, eid, platform=platform, area_id="living_room")
        hass.states.async_set(eid, st_val, attrs)

    # Whole-home perimeter & utility entities
    hass.states.async_set(
        "alarm_control_panel.home_alarm",
        "disarmed",
        {"friendly_name": "Home Alarm", "code_arm_required": False},
    )
    hass.states.async_set(
        "lock.front_door",
        "locked",
        {"friendly_name": "Front Door", "supported_features": 0},
    )
    hass.states.async_set(
        "lock.side_latch",
        "locked",
        {"friendly_name": "Side Latch", "supported_features": LockEntityFeature.OPEN},
    )
    hass.states.async_set(
        "cover.main_garage",
        "closed",
        {"device_class": "garage", "friendly_name": "Main Garage"},
    )
    hass.states.async_set("vacuum.roborock", "docked", {"friendly_name": "Roborock"})
    hass.states.async_set("button.reboot_router", "unknown", {})
    hass.states.async_set("select.theme_mode", "dark", {"options": ["dark", "light"]})
    hass.states.async_set("number.amp_gain", "50", {"min": 0, "max": 100})
    hass.states.async_set("update.node_fw", "on", {})
    await hass.async_block_till_done()

    assert match_area_by_name_or_id(hass, "Living Room") == "living_room"
    assert match_area_by_name_or_id(hass, "living-room") == "living_room"
    assert match_area_by_name_or_id(hass, "away") is None

    # Exact non-substring matching: Area "Garden" ("garden") MUST NOT match query "den"
    ensure_area(hass, "Garden", area_id="garden")
    assert match_area_by_name_or_id(hass, "Garden") == "garden"
    assert match_area_by_name_or_id(hass, "den") is None

    areas_summary = get_areas_summary(
        hass, active_area_id="living_room", local_speaker=coord.local_speaker
    )
    assert areas_summary and areas_summary[0]["id"] == "living_room"
    assert areas_summary[0]["name"] == "Living Room"
    assert " on" not in areas_summary[0]["subtitle"]
    assert areas_summary[0]["icon"].startswith("mdi:")

    all_lr = get_area_entities(hass, "living_room", "all", coord.local_speaker)
    lr_ids = {item["id"] for item in all_lr}
    assert f"light.{coord.device_slug}_screen" not in lr_ids
    assert f"switch.{coord.device_slug}_screensaver" not in lr_ids
    assert f"switch.{coord.device_slug}_do_not_disturb" not in lr_ids
    avail = get_area_available_domains(hass, "living_room", coord.local_speaker, all_lr)
    assert avail == "scene,light,cover,fan,switch,climate,media"
    assert (
        get_area_available_domains(
            hass,
            "living_room",
            coord.local_speaker,
            all_lr,
            area_categories="media,light,pinned",
        )
        == "media,light"
    )
    assert (
        get_area_available_domains(
            hass,
            "living_room",
            coord.local_speaker,
            all_lr,
            area_categories="fan,scene",
        )
        == "fan,scene"
    )
    assert (
        get_area_available_domains(
            hass,
            "living_room",
            coord.local_speaker,
            [],
            area_categories="pinned,light",
        )
        == ""
    )

    # D-111 / D-101: Per-Area pinned entities expose 'pinned' first in exact configured order across mixed domains
    global_cfg_pin = get_global_config(hass)
    global_cfg_pin["area_pinned_entities"] = {
        "living_room": [
            "fan.lr_fan",
            "switch.lr_outlet",
            "light.lr_ceiling",
            "light.nonexistent",
        ]
    }
    try:
        assert (
            get_area_available_domains(
                hass,
                "living_room",
                coord.local_speaker,
                all_lr,
            )
            == "pinned,scene,light,cover,fan,switch,climate,media"
        )
        pinned_items = get_area_entities(
            hass, "living_room", "pinned", coord.local_speaker
        )
        assert [it["id"] for it in pinned_items] == [
            "fan.lr_fan",
            "switch.lr_outlet",
            "light.lr_ceiling",
        ]
    finally:
        global_cfg_pin.pop("area_pinned_entities", None)

    assert len(get_area_entities(hass, "living_room", "lights", coord.local_speaker)) == 1
    assert len(get_area_entities(hass, "living_room", "covers", coord.local_speaker)) == 1
    assert len(get_area_entities(hass, "living_room", "fans", coord.local_speaker)) == 1
    assert len(get_area_entities(hass, "living_room", "switches", coord.local_speaker)) == 1
    assert len(get_area_entities(hass, "living_room", "scenes", coord.local_speaker)) == 1
    assert len(get_area_entities(hass, "living_room", "light,fan", coord.local_speaker)) == 2

    media_pair = find_area_media_entities(hass, "living_room", coord.local_speaker)
    assert media_pair == {"speaker": "media_player.lr_ma", "remote": "remote.lr_tv"}

    assert get_home_wide_entities(hass) == []
    assert get_home_alarms_summary(hass) == []
    assert get_home_hub_summary(hass)["thermostats"] == []

    global_cfg = get_global_config(hass)
    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.home_alarm"]
    global_cfg[CONF_THERMOSTAT_ENTITIES] = ["climate.lr_hvac"]
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
    global_cfg[CONF_GARAGE_ENTITIES] = ["cover.main_garage"]
    global_cfg[CONF_VACUUM_ENTITIES] = ["vacuum.roborock"]

    home_wide = get_home_wide_entities(
        hass, configured_alarm_entities=["alarm_control_panel.home_alarm"]
    )
    assert home_wide and home_wide[0]["id"] == "alarm_control_panel.home_alarm"

    wh = get_home_hub_summary(
        hass,
        thermostat_entities=["climate.lr_hvac"],
        lock_entities=["lock.front_door"],
        garage_entities=["cover.main_garage"],
        vacuum_entities=["vacuum.roborock"],
    )
    assert wh["thermostats"][0]["entity_id"] == "climate.lr_hvac"
    assert wh["locks"][0]["entity_id"] == "lock.front_door"
    assert wh["garages"][0]["entity_id"] == "cover.main_garage"
    assert wh["vacuums"][0]["entity_id"] == "vacuum.roborock"
    alarms_sum = get_home_alarms_summary(hass, ["alarm_control_panel.home_alarm"])
    assert (
        get_available_home_categories(alarms_sum, wh)
        == "alarm,thermostat,entry,vacuum"
    )
    assert (
        get_available_home_categories(
            alarms_sum, wh, home_categories="vacuum,entry"
        )
        == "vacuum,entry"
    )
    assert (
        get_available_home_categories(
            [],
            {
                "thermostats": [],
                "locks": [{"entity_id": "lock.front_door"}],
                "garages": [],
                "vacuums": [],
            },
            home_categories="alarm,thermostat,entry,vacuum",
        )
        == "entry"
    )

    esp_grouped = get_esphome_device_entities(
        hass, coord.esphome_device_id, coord.device_slug
    )
    assert esp_grouped["device"]["node_name"] == coord.device_slug
    assert "device_id" not in esp_grouped["device"]

    rem_empty_state, rem_empty_attrs = build_remote_live_payload(coord)
    assert rem_empty_state is None and "payload" in rem_empty_attrs
    get_global_config(hass)["remotes_list"] = ["remote.lr_tv"]
    coord.invalidate_domains("remote_catalog", "remote_live")
    rem_state, rem_attrs = build_remote_live_payload(coord)
    assert rem_state == "Living TV" and "payload" in rem_attrs

    area_state, area_attrs = coord.domain_cache.get_area_telemetry_payload()
    assert area_state == "Living Room"
    assert json.loads(area_attrs["payload"])["v"] == 1

    # Mock target services and record calls across all action domains
    for svc_dom, svcs in {
        "light": ("turn_on", "turn_off", "toggle"),
        "cover": ("open_cover", "close_cover", "set_cover_position"),
        "fan": ("turn_on", "turn_off", "set_percentage"),
        "climate": ("set_hvac_mode", "set_temperature"),
        "scene": ("turn_on",),
        "script": ("turn_on",),
        "vacuum": ("start", "pause", "return_to_base"),
        "lock": ("lock", "unlock", "open"),
        "alarm_control_panel": ("alarm_arm_home", "alarm_disarm"),
        "button": ("press",),
        "select": ("select_option",),
        "number": ("set_value",),
        "update": ("install",),
        "media_player": ("volume_set", "volume_up", "volume_down", "media_play_pause"),
    }.items():
        for s_name in svcs:
            mock_service(hass, svc_dom, s_name)

    calls = get_service_calls(hass)
    calls.clear()

    await async_execute_area_action(hass, "light.lr_ceiling", "set_level", level=80)
    await async_execute_area_action(hass, "light.lr_ceiling", "set_level", level=0)
    await async_execute_area_action(hass, "light.lr_ceiling", "set_color", level=60, code="#3388FF")
    await async_execute_area_action(hass, "light.lr_ceiling", "set_kelvin", level=3200)
    await async_execute_area_action(hass, "light.lr_ceiling", "step_up")
    await async_execute_area_action(hass, "cover.lr_shades", "toggle")
    await async_execute_area_action(hass, "cover.lr_shades", "set_level", level=45)
    await async_execute_area_action(hass, "fan.lr_fan", "set_level", level=75)
    await async_execute_area_action(hass, "fan.lr_fan", "set_level", level=0)
    await async_execute_area_action(hass, "climate.lr_hvac", "cool")
    await async_execute_area_action(hass, "climate.lr_hvac", "step_up")
    await async_execute_area_action(hass, "scene.movie_time", "turn_on")
    await async_execute_area_action(hass, "script.goodnight", "turn_on")
    await async_execute_area_action(hass, "vacuum.roborock", "dock")
    await async_execute_area_action(hass, "button.reboot_router", "toggle")
    await async_execute_area_action(hass, "select.theme_mode", "select", option="light")
    await async_execute_area_action(hass, "number.amp_gain", "set_level", level=65)
    await async_execute_area_action(hass, "update.node_fw", "install")
    await async_execute_area_action(hass, "media_player.lr_ma", "step_up")
    await async_execute_area_action(hass, "lock.front_door", "unlock")
    await async_execute_area_action(hass, "lock.side_latch", "open")
    await async_execute_area_action(
        hass, "alarm_control_panel.home_alarm", "arm_home", code="1234"
    )

    with pytest.raises(ServiceValidationError) as exc_lock_toggle:
        await async_execute_area_action(hass, "lock.front_door", "toggle")
    assert exc_lock_toggle.value.translation_key == "explicit_action_required"

    with pytest.raises(ServiceValidationError) as exc_lock_open:
        await async_execute_area_action(hass, "lock.front_door", "open")
    assert exc_lock_open.value.translation_key == "not_supported"

    with pytest.raises(ServiceValidationError) as exc_alarm_toggle:
        await async_execute_area_action(hass, "alarm_control_panel.home_alarm", "toggle")
    assert exc_alarm_toggle.value.translation_key == "explicit_action_required"

    called_pairs = {(c.domain, c.service) for c in calls}
    assert ("light", "turn_on") in called_pairs
    assert ("cover", "close_cover") in called_pairs
    assert ("cover", "set_cover_position") in called_pairs
    assert ("fan", "set_percentage") in called_pairs
    assert ("climate", "set_hvac_mode") in called_pairs
    assert ("climate", "set_temperature") in called_pairs
    assert ("vacuum", "return_to_base") in called_pairs
    assert ("media_player", "volume_up") in called_pairs
    assert ("lock", "open") in called_pairs
    assert ("alarm_control_panel", "alarm_arm_home") in called_pairs

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_home_hub_strict_shared_entities_no_auto_discovery(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify unassigned Shared Entities never auto-discover HA entities or show Home Hub tabs."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, extra_device_data={CONF_DEFAULT_SPEAKER: ""}
    )

    # Seed every Home Hub domain + TTS + unrelated TV/speaker in Home Assistant states
    hass.states.async_set(
        "alarm_control_panel.unassigned_alarm",
        "armed_home",
        {"friendly_name": "Unassigned Alarm", "code_format": "number", "supported_features": 3},
    )
    hass.states.async_set(
        "climate.unassigned_hvac",
        "heat",
        {"friendly_name": "Unassigned HVAC", "temperature": 71, "hvac_modes": ["off", "heat"]},
    )
    hass.states.async_set(
        "lock.unassigned_lock",
        "locked",
        {"friendly_name": "Unassigned Lock"},
    )
    hass.states.async_set(
        "cover.unassigned_garage",
        "closed",
        {"device_class": "garage", "friendly_name": "Unassigned Garage"},
    )
    hass.states.async_set(
        "vacuum.unassigned_vac",
        "docked",
        {"friendly_name": "Unassigned Vacuum"},
    )
    hass.states.async_set(
        "camera.unassigned_cam",
        "idle",
        {"friendly_name": "Unassigned Camera"},
    )
    hass.states.async_set(
        "tts.piper",
        "unknown",
        {"friendly_name": "Piper TTS"},
    )
    hass.states.async_set(
        "media_player.living_room_tv",
        "idle",
        {"device_class": "tv", "friendly_name": "Living Room TV"},
    )
    await hass.async_block_till_done()

    # 1. With Shared Entities unassigned on a 1-device install (no default_speaker/doorbell_media_player):
    #    summaries and home_categories MUST all be empty ("") so ZERO Home Hub tabs appear!
    assert get_home_alarms_summary(hass, None) == []
    assert get_home_alarms_summary(hass) == []
    assert get_home_wide_entities(hass) == []

    hub_empty = get_home_hub_summary(hass)
    assert hub_empty["thermostats"] == []
    assert hub_empty["locks"] == []
    assert hub_empty["garages"] == []
    assert hub_empty["vacuums"] == []
    assert list(hub_empty["thermostats_meta"]) == []
    assert list(hub_empty["locks_meta"]) == []
    assert list(hub_empty["garages_meta"]) == []
    assert list(hub_empty["vacuums_meta"]) == []
    assert (
        get_available_home_categories(
            [], hub_empty, coordinator=coord, hass=hass
        )
        == ""
    )

    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    _st, empty_attrs = coord.domain_cache.get_home_hub_catalog_payload()
    _rc_st, rc_empty_attrs = coord.domain_cache.get_device_runtime_config_payload()
    assert rc_empty_attrs["home_categories"] == ""
    assert empty_attrs["alarms"] == []
    assert empty_attrs["thermostats"] == []
    assert empty_attrs["locks"] == []
    assert empty_attrs["garages"] == []
    assert empty_attrs["vacuums"] == []
    assert json.loads(rc_empty_attrs["payload"])["d"].get("home_categories", "") == ""

    # Unassigned home_hub.alarm must NOT command unconfigured HA entities
    dispatched: list[tuple[str, str, dict[str, Any]]] = []
    mock_service(
        hass,
        "vacuum",
        "return_to_base",
        lambda call: dispatched.append(("vacuum", "return_to_base", dict(call.data))),
    )
    await async_execute_area_action(hass, "home_hub.alarm", "disarm")
    assert dispatched == []

    # 2. Explicitly assigning each Shared Entity immediately enables only its corresponding category
    global_cfg = get_global_config(hass)

    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.unassigned_alarm"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"] == "alarm"

    global_cfg[CONF_CAMERA_ENTITIES] = ["camera.unassigned_cam"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "cameras_catalog")
    assert coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"] == "alarm"
    cam_attrs = coord.domain_cache.get_cameras_catalog_payload()[1]
    assert "/api/latter/camera_stream/" in cam_attrs["camera_stream_url"]
    assert cam_attrs["cameras_summary"][0]["id"] == "camera.unassigned_cam"

    global_cfg[CONF_THERMOSTAT_ENTITIES] = ["climate.unassigned_hvac"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,thermostat"
    )

    # Assigning lock/garage enables 'entry' ONLY (never 'intercom' by itself)
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.unassigned_lock"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,thermostat,entry"
    )
    global_cfg.pop(CONF_LOCK_ENTITIES)
    global_cfg[CONF_GARAGE_ENTITIES] = ["cover.unassigned_garage"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,thermostat,entry"
    )

    global_cfg[CONF_VACUUM_ENTITIES] = ["vacuum.unassigned_vac"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,thermostat,entry,vacuum"
    )
    await async_execute_area_action(hass, "vacuum.unassigned_vac", "dock")
    assert dispatched == [
        ("vacuum", "return_to_base", {"entity_id": "vacuum.unassigned_vac"})
    ]

    # Assigning Broadcast speakers enables 'intercom' on a single display; adding a 2nd display enables Device<->Device Call too
    global_cfg[CONF_BROADCAST_SPEAKERS] = ["media_player.living_room_tv"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,intercom,thermostat,entry,vacuum"
    )

    global_cfg.pop(CONF_BROADCAST_SPEAKERS)
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,thermostat,entry,vacuum"
    )

    esp_dev_2, mac_2 = make_esphome_device(
        hass,
        slug="kitchen_panel",
        mac="aa:bb:cc:dd:ee:09",
        name="Kitchen Panel",
        area_id="kitchen",
        stationary=1,
    )
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            {
                CONF_ESPHOME_DEVICE_ID: esp_dev_2.id,
                "mac": mac_2,
                CONF_DEVICE_SLUG: "kitchen_panel",
            },
            subentry_type=SUBENTRY_DEVICE,
            title="Kitchen Panel",
            unique_id=mac_2,
            subentry_id="sub_kitchen",
        ),
    )
    await hass.async_block_till_done()
    coord = entry.runtime_data.coordinators["sub_pocket"]
    coord.invalidate_domains("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,intercom,thermostat,entry,vacuum"
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wrapped_pin_enforced_on_area_and_shortcut_rpc(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `area_action` and `shortcut_action` enforce `wrap_pin_code` envelopes and anti-replay nonces."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    register_entity(hass, "lock.front_door", platform="zwave_js", area_id="living_room")
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})

    unlocked_calls: list[dict[str, Any]] = []
    mock_service(
        hass, "lock", "unlock", lambda call: unlocked_calls.append(dict(call.data))
    )

    pin_hash = hash_security_pin("2468")
    coord.update_device_config(
        {
            **coord.device_data,
            CONF_SECURITY_PIN_POLICY: "require_pin",
            CONF_SECURITY_PIN_HASH: pin_hash,
            CONF_DOCK_ITEMS: [
                {"kind": "entity", "target": "lock.front_door", "action": "unlock", "label": "Unlock"},
            ],
        }
    )
    await hass.async_block_till_done()
    assert coord.transport.refresh_pin_session_key() is True
    assert coord.transport.pin_key_id and coord.transport.pin_key_bytes

    # 1. Unwrapped plaintext PIN on `area_action` is rejected
    with pytest.raises(ServiceValidationError) as exc_plain:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": "lock.front_door", "action": "unlock", "code": "2468"},
        )
    assert exc_plain.value.translation_key == "security_pin_invalid"
    assert unlocked_calls == []

    # 2. Valid wrapped PIN (`nonce=1`) on `area_action` succeeds
    wrapped_area = wrap_pin_code(
        coord.transport.pin_key_id,
        coord.transport.pin_key_bytes,
        1,
        "lock.front_door",
        "unlock",
        "2468",
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {"entity_id": "lock.front_door", "action": "unlock", "code": wrapped_area},
    )
    assert len(unlocked_calls) == 1

    # 3. Replaying `nonce=1` is rejected
    with pytest.raises(ServiceValidationError) as exc_replay:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": "lock.front_door", "action": "unlock", "code": wrapped_area},
        )
    assert exc_replay.value.translation_key == "security_pin_invalid"
    assert len(unlocked_calls) == 1

    # 4. Fresh `nonce=2` wrapped PIN on `shortcut_action` succeeds
    wrapped_sc = wrap_pin_code(
        coord.transport.pin_key_id,
        coord.transport.pin_key_bytes,
        2,
        "lock.front_door",
        "unlock",
        "2468",
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "shortcut_action",
        {"entity_id": "lock.front_door", "action": "unlock", "code": wrapped_sc},
    )
    assert len(unlocked_calls) == 2

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_light_color_kelvin_export_and_kelvin_bounds_clamping(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Area light slots export #RRGGBB + kelvin across color modes and clamp set_kelvin."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    lights: list[tuple[str, str, dict[str, Any]]] = [
        (
            "light.rgb_bulb",
            "on",
            {
                "friendly_name": "RGB Bulb",
                "brightness": 191,
                "rgb_color": (51, 136, 255),
                "color_temp_kelvin": 2700,
                "min_color_temp_kelvin": 2200,
                "max_color_temp_kelvin": 5000,
            },
        ),
        (
            "light.hs_bulb",
            "on",
            {"friendly_name": "HS Bulb", "hs_color": (120.0, 100.0)},
        ),
        (
            "light.xy_bulb",
            "on",
            {"friendly_name": "XY Bulb", "xy_color": (0.68, 0.31)},
        ),
        (
            "light.ct_bulb",
            "on",
            {"friendly_name": "CT Bulb", "color_temp_kelvin": 3000},
        ),
        (
            "light.off_bulb",
            "off",
            {"friendly_name": "Off Bulb", "rgb_color": (255, 0, 0), "color_temp_kelvin": 4000},
        ),
    ]
    for eid, st_val, attrs in lights:
        register_entity(hass, eid, platform="hue", area_id="office")
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    by_id = {
        item["id"]: item
        for item in get_area_entities(hass, "office", "light", coord.local_speaker)
    }
    assert by_id["light.rgb_bulb"]["color_hex"] == "#3388FF"
    assert by_id["light.rgb_bulb"]["kelvin"] == 2700
    assert by_id["light.rgb_bulb"]["min_kelvin"] == 2200
    assert by_id["light.rgb_bulb"]["max_kelvin"] == 5000
    assert by_id["light.rgb_bulb"]["caps"] == (
        LIGHT_CAP_BRIGHTNESS
        | LIGHT_CAP_COLOR_TEMP
        | LIGHT_CAP_COLOR
        | LIGHT_CAP_MODE_COLOR
    )
    assert by_id["light.hs_bulb"]["color_hex"] == "#00FF00"
    assert "kelvin" not in by_id["light.hs_bulb"]
    assert by_id["light.xy_bulb"]["color_hex"].startswith("#")
    assert "color_hex" not in by_id["light.ct_bulb"]
    assert by_id["light.ct_bulb"]["kelvin"] == 3000
    assert by_id["light.ct_bulb"]["caps"] == (
        LIGHT_CAP_BRIGHTNESS | LIGHT_CAP_COLOR_TEMP
    )
    assert "color_hex" not in by_id["light.off_bulb"]
    assert "kelvin" not in by_id["light.off_bulb"]
    assert get_light_color_state(hass.states.get("light.off_bulb")) == ("", None)

    # Verify explicit capability tiers (on/off light, CT-mode Hue, positionless cover, speedless fan)
    register_entity(hass, "light.relay_only", platform="tplink", area_id="office")
    hass.states.async_set(
        "light.relay_only",
        "on",
        {"friendly_name": "Relay Only", "supported_color_modes": ["onoff"]},
    )
    register_entity(hass, "light.hue_white_mode", platform="hue", area_id="office")
    hass.states.async_set(
        "light.hue_white_mode",
        "on",
        {
            "friendly_name": "Hue White Mode",
            "supported_color_modes": ["color_temp", "xy"],
            "color_mode": "color_temp",
            "color_temp_kelvin": 3200,
            "rgb_color": (255, 220, 180),
            "min_color_temp_kelvin": 5000,
            "max_color_temp_kelvin": 2000,
        },
    )
    register_entity(hass, "cover.simple_blind", platform="somfy", area_id="office")
    hass.states.async_set(
        "cover.simple_blind",
        "open",
        {"friendly_name": "Simple Blind", "supported_features": 3},
    )
    register_entity(hass, "cover.pos_blind", platform="somfy", area_id="office")
    hass.states.async_set(
        "cover.pos_blind",
        "open",
        {"friendly_name": "Pos Blind", "supported_features": 15, "current_position": 40},
    )
    register_entity(hass, "fan.relay_fan", platform="tplink", area_id="office")
    hass.states.async_set(
        "fan.relay_fan",
        "on",
        {"friendly_name": "Relay Fan", "supported_features": 0},
    )
    register_entity(hass, "fan.speed_fan", platform="tplink", area_id="office")
    hass.states.async_set(
        "fan.speed_fan",
        "on",
        {"friendly_name": "Speed Fan", "supported_features": 1, "percentage": 50},
    )
    await hass.async_block_till_done()

    assert compute_entity_caps(hass.states.get("light.relay_only")) == (0, 0, 0)
    assert get_entity_level(hass.states.get("light.relay_only")) == -1
    assert compute_entity_caps(hass.states.get("light.hue_white_mode")) == (
        LIGHT_CAP_BRIGHTNESS | LIGHT_CAP_COLOR_TEMP | LIGHT_CAP_COLOR,
        2000,
        6500,
    )
    assert get_light_color_state(hass.states.get("light.hue_white_mode")) == ("", 3200)
    assert compute_entity_caps(hass.states.get("cover.simple_blind")) == (0, 0, 0)
    assert get_entity_level(hass.states.get("cover.simple_blind")) == -1
    assert compute_entity_caps(hass.states.get("cover.pos_blind")) == (
        COVER_CAP_POSITION | COVER_CAP_STOP,
        0,
        0,
    )
    assert get_entity_level(hass.states.get("cover.pos_blind")) == 40
    assert compute_entity_caps(hass.states.get("fan.relay_fan")) == (0, 0, 0)
    assert get_entity_level(hass.states.get("fan.relay_fan")) == -1
    assert compute_entity_caps(hass.states.get("fan.speed_fan")) == (
        FAN_CAP_SPEED,
        0,
        0,
    )
    assert get_entity_level(hass.states.get("fan.speed_fan")) == 50

    light_calls: list[dict[str, Any]] = []
    mock_service(hass, "light", "turn_on", lambda call: light_calls.append(dict(call.data)))
    await async_execute_area_action(hass, "light.rgb_bulb", "set_kelvin", level=2000)
    await async_execute_area_action(hass, "light.rgb_bulb", "set_kelvin", level=6200)
    await async_execute_area_action(hass, "light.ct_bulb", "set_kelvin", level=1500)
    assert [c["color_temp_kelvin"] for c in light_calls] == [2200, 5000, 2000]

    # D-113: Natural alphabetical ordering independent of On/Off state (no jumping on toggle)
    ensure_area(hass, "Den", area_id="den")
    den_entities = [
        ("light.den_wall_2", "on", {"friendly_name": "Den Wall 2", "brightness": 180}),
        ("light.den_wall_1", "off", {"friendly_name": "Den Wall 1"}),
        ("light.den_lamp_10", "off", {"friendly_name": "Den Lamp 10"}),
        ("light.den_lamp_2", "on", {"friendly_name": "Den Lamp 2", "brightness": 255}),
        ("light.den_lamp_1", "on", {"friendly_name": "Den Lamp 1", "brightness": 120}),
        ("switch.den_b", "on", {"friendly_name": "Den Media Amp"}),
        ("switch.den_a", "off", {"friendly_name": "Den Desk Charger"}),
    ]
    for eid, st_val, attrs in den_entities:
        register_entity(hass, eid, platform="tplink", area_id="den")
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    expected_lights = [
        "light.den_lamp_1",
        "light.den_lamp_2",
        "light.den_lamp_10",
        "light.den_wall_1",
        "light.den_wall_2",
    ]
    assert [
        it["id"] for it in get_area_entities(hass, "den", "light", coord.local_speaker)
    ] == expected_lights
    assert [
        it["id"] for it in get_area_entities(hass, "den", "switch", coord.local_speaker)
    ] == ["switch.den_a", "switch.den_b"]

    # Toggling lights & switches On <-> Off MUST NOT relocate them in the list
    hass.states.async_set("light.den_wall_1", "on", {"friendly_name": "Den Wall 1", "brightness": 255})
    hass.states.async_set("light.den_lamp_1", "off", {"friendly_name": "Den Lamp 1"})
    hass.states.async_set("switch.den_a", "on", {"friendly_name": "Den Desk Charger"})
    hass.states.async_set("switch.den_b", "off", {"friendly_name": "Den Media Amp"})
    await hass.async_block_till_done()
    assert [
        it["id"] for it in get_area_entities(hass, "den", "light", coord.local_speaker)
    ] == expected_lights
    assert [
        it["id"] for it in get_area_entities(hass, "den", "switch", coord.local_speaker)
    ] == ["switch.den_a", "switch.den_b"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True
