"""Tests for per-Area BLE/sensor occupancy fusion, Voice Follows Me, static Area sync, floor/person presence, and D-094 Area ambient light."""

from __future__ import annotations

from datetime import timedelta
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.const import STATE_IDLE, STATE_PLAYING, EntityCategory
from homeassistant.core import State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.recorder import get_instance
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.areas.registry import (
    all_illuminance_sensor_choices,
    apply_ambient_light_deadband,
    area_illuminance_sensor_choices,
    format_ambient_lux,
    get_tracked_illuminance_entity_ids,
    normalize_ambient_lux,
    resolve_active_area_entry,
    resolve_area_ambient_light,
    resolve_person_area_and_distance,
)
from custom_components.latter.const import (
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_HANDOFF,
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_CATEGORY,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SYNC_DEVICE_AREA,
    DEFAULT_AREA_BRIGHT_LUX,
    DEFAULT_AREA_DARK_LUX,
    DEFAULT_BLE_AWAY_TIMEOUT_S as AWAY_TIMEOUT_SECONDS,
    DOMAIN,
    SERVICE_DUMP_BLE_DIAGNOSTICS,
    STORAGE_KEY_PREFIX,
    STORAGE_VERSION,
    STUDIO_REV,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator.ble_presence import sync_ble_tracker
from custom_components.latter.device_tracker import LatterBleDeviceTracker
from custom_components.latter.groups.device_groups import coordinator_supports_pref
from custom_components.latter.hub_registry import (
    DOMAIN_DATA_KEY,
    LatterDomainData,
    get_area_state_index,
    get_global_config,
)
from custom_components.latter.presence.area_fusion import (
    area_fusion_sensor_choices,
    discover_area_fusion_sensors,
    evaluate_area_sensor_fusion,
    get_sensor_presence_area_ids,
)
from custom_components.latter.presence.ble_fabric import (
    LatterBleFabric,
    get_all_areas_presence_summary,
    get_ble_fabric,
)
from custom_components.latter.presence.ble_math import MAX_SIGNATURE_SPOTS
from custom_components.latter.presence.ble_registry import (
    get_area_signatures_summary,
    has_configured_floors,
)
from custom_components.latter.protocol_specs import DEVICE_PREF_SPEC_MAP
from custom_components.latter.sensor import (
    _PRESENCE_UNRECORDED_ATTRS,
    LatterBleDistanceSensor,
    LatterPersonBleDistanceSensor,
)
from custom_components.latter.studio.domains.presence import (
    compute_illuminance_calibration_from_stats,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_area_illuminance,
    clean_device_settings,
)
from tests.helpers import (
    add_mock_entry,
    call_ws,
    ensure_area,
    ensure_bluetooth_manager,
    ensure_floor,
    flush_debouncers,
    get_test_manifest,
    inject_ble_adv,
    make_ibeacon_service_info,
    make_subentry_dict,
    make_ws_connection,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_ble_proxies,
    set_esphome_available,
)


def _register_lux_sensor(
    hass: Any,
    entity_id: str,
    state_val: str,
    *,
    area_id: str | None = None,
    platform: str = "esphome",
    device_id: str | None = None,
    unit: str = "lx",
    device_class: str | None = "illuminance",
    friendly_name: str | None = None,
    state_class: str | None = None,
    entity_category: EntityCategory | None = None,
) -> Any:
    """Register an illuminance sensor entity and seed its live state."""
    reg = register_entity(hass, entity_id, platform=platform, device_id=device_id, area_id=area_id)
    if entity_category is not None:
        reg = er.async_get(hass).async_update_entity(reg.entity_id, entity_category=entity_category)
    attrs: dict[str, Any] = {"unit_of_measurement": unit}
    if device_class is not None:
        attrs["device_class"] = device_class
    if friendly_name is not None:
        attrs["friendly_name"] = friendly_name
    if state_class is not None:
        attrs["state_class"] = state_class
    hass.states.async_set(entity_id, state_val, attrs)
    return reg


async def test_sensor_fusion_modes_fail_closed_own_exclusion_and_voice_follows_me(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify weighted/boolean fusion modes, fail-closed `ble_and_sensor`, self-feedback exclusion, and Voice Follows Me."""
    await seed_ble_proxies(hass)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)

    for eid, plat, ce_id, area_id, dc, fname in (
        ("binary_sensor.kitchen_pir", "zwave_js", "zwave_entry", "kitchen", "motion", "Kitchen PIR"),
        (
            "binary_sensor.living_room_mmwave",
            "esphome",
            "esp_entry_pocket_assistant",
            "living_room",
            "occupancy",
            "Living mmWave",
        ),
    ):
        register_entity(
            hass,
            eid,
            platform=plat,
            config_entry_id=ce_id,
            area_id=area_id,
            original_device_class=dc,
        )
        hass.states.async_set(eid, "off", {"device_class": dc, "friendly_name": fname})
    hass.states.async_set("sensor.unrelated_power", "120", {})

    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        stationary=0,
        sync_device_area=True,
        extra_device_data={"area_follow_dwell_s": 0},
    )
    fabric = get_ble_fabric(hass)
    tracker = coord.presence.ble_tracker
    assert tracker is not None

    get_global_config(hass)[CONF_AREA_FUSION_CONFIG] = {
        "kitchen": {
            "mode": "weighted",
            "threshold_pct": 55,
            "sensors": ["binary_sensor.kitchen_pir"],
        }
    }
    fabric._invalidate_caches()
    occ_events: list[int] = []
    unsub = fabric.register_occupancy_listener(lambda: occ_events.append(1))
    fabric.rebind_fusion_sensor_listener()

    # Unrelated state_changed is ignored; tracked PIR fires occupancy listener
    occ_events.clear()
    hass.states.async_set("sensor.unrelated_power", "240", {})
    await hass.async_block_till_done()
    assert occ_events == []

    hass.states.async_set(
        "binary_sensor.kitchen_pir",
        "on",
        {"device_class": "motion", "friendly_name": "Kitchen PIR"},
    )
    await hass.async_block_till_done()
    assert len(occ_events) >= 1
    occ_w = fabric.get_area_occupancy("kitchen")
    assert occ_w["fusion_mode"] == "weighted" and occ_w["sensor_occupied"] is True

    for mode, expected_occ in (
        ("any_or", True),
        ("ble_only", False),
        ("ble_and_sensor", False),
        ("sensor_only", True),
    ):
        get_global_config(hass)[CONF_AREA_FUSION_CONFIG]["kitchen"]["mode"] = mode
        res = fabric.get_area_occupancy("kitchen")
        assert res["fusion_mode"] == mode and res["is_occupied"] is expected_occ

    # ble_and_sensor: occupied when BLE + physical sensor are active; fails closed on unavailable/unknown
    t_ble = time.monotonic()
    for step in range(3):
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -48, t_ble + step * 0.2, "Kitchen Proxy")
    assert tracker.current_area_id == "kitchen"
    get_global_config(hass)[CONF_AREA_FUSION_CONFIG]["kitchen"]["mode"] = "ble_and_sensor"
    assert fabric.get_area_occupancy("kitchen")["is_occupied"] is True
    assert (
        evaluate_area_sensor_fusion(hass, "kitchen", ble_present=True, best_rssi=-62)["unavailable_sensors"]
        == []
    )

    for bad_st in ("unavailable", "unknown"):
        hass.states.async_set(
            "binary_sensor.kitchen_pir",
            bad_st,
            {"device_class": "motion", "friendly_name": "Kitchen PIR"},
        )
        occ_closed = fabric.get_area_occupancy("kitchen")
        assert occ_closed["is_occupied"] is False and occ_closed["confidence_pct"] == 0
        assert "binary_sensor.kitchen_pir" in occ_closed["unavailable_sensors"]
        summary_map = {row["area_id"]: row for row in get_all_areas_presence_summary(hass)}
        assert summary_map["kitchen"]["is_occupied"] is False

    # Own occupancy entity (`binary_sensor.latter_system_<area>_occupancy`) never self-feeds back into fusion
    own_lr_eid = "binary_sensor.latter_system_living_room_occupancy"
    assert hass.states.get(own_lr_eid) is not None
    assert hass.states.get("binary_sensor.kitchen_ble_occupancy") is None
    ent_reg.async_update_entity(own_lr_eid, area_id="living_room")
    hass.states.async_set(
        own_lr_eid, "on", {"device_class": "occupancy", "friendly_name": "Living Room Occupancy"}
    )
    occ_on, occ_off, motion_on, _door, avail = discover_area_fusion_sensors(hass, "living_room", [own_lr_eid])
    assert own_lr_eid not in (*occ_on, *occ_off, *motion_on, *(a["entity_id"] for a in avail))

    tracker.current_area_id = "kitchen"
    tracker.is_away = False
    fabric.notify_occupancy_listeners()
    await hass.async_block_till_done()
    assert hass.states.get(own_lr_eid).state == "off"

    # Diagnostic BLE distance sensor is disabled by default and exposes canonical `distance_m`
    dist_entry = ent_reg.async_get("sensor.pocket_assistant_ble_distance")
    assert dist_entry is not None and dist_entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get("sensor.pocket_assistant_ble_distance") is None
    dist_attrs = LatterBleDistanceSensor(coord).extra_state_attributes
    assert "distance_m" in dist_attrs and "distance_ft" not in dist_attrs

    # Voice Follows Me: roaming device updates bound ESPHome device area_id and retains it on away timeout
    coord.presence.set_active_area("kitchen", sync_device_registry=True)
    await hass.async_block_till_done()
    esp_dev = dev_reg.async_get(coord.esphome_device_id)
    assert esp_dev is not None and esp_dev.area_id == "kitchen"

    tracker.check_away_timeout(time.monotonic() + AWAY_TIMEOUT_SECONDS + 30.0)
    assert tracker.is_away is True
    esp_dev = dev_reg.async_get(coord.esphome_device_id)
    assert esp_dev is not None and esp_dev.area_id == "kitchen"

    unsub()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_static_assigned_area_startup_healing_stationary_guard_and_two_way_sync(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify stationary Area mutation guard, D-032 startup healing, live HA Device Registry sync, and Studio two-way sync."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    for name, aid in (("Garage", "garage"), ("Living Area", "living_room"), ("Kitchen", "kitchen")):
        ensure_area(hass, name, area_id=aid, floor_id=f1.floor_id)

    esp_dev, mac = make_esphome_device(
        hass,
        slug="desk_assistant",
        mac="aa:bb:cc:dd:ee:99",
        name="Desk Assistant",
        area_id="living_room",
        stationary=1,
    )
    await Store(hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.sub_desk").async_save(
        {
            "active_area_id": "garage",
            "hello_manifest": get_test_manifest(hass, esp_dev.id),
        }
    )

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_hub",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_DEVICE_SLUG: "desk_assistant",
                    CONF_DEFAULT_AREA: "garage",
                    CONF_BLE_BEACON_ENABLED: False,
                    CONF_BLE_AUTO_SWITCH: False,
                    CONF_SYNC_DEVICE_AREA: True,
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Desk Assistant",
                unique_id=mac,
                subentry_id="sub_desk",
            )
        ],
        unique_id=DOMAIN,
    )
    dev_reg = dr.async_get(hass)
    child_latter_dev = register_device(
        hass,
        config_entry_id=entry.entry_id,
        config_subentry_id="sub_desk",
        entry_domain=DOMAIN,
        identifiers={(DOMAIN, dr.format_mac(mac))},
        via_device_id=esp_dev.id,
        name="Desk Assistant",
        manufacturer="Latter",
        area_id="garage",
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await flush_debouncers(hass)

    coord = entry.runtime_data.coordinators["sub_desk"]
    ent_reg = er.async_get(hass)
    desk_area_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_desk_current_area")
    assert desk_area_eid is not None

    # 1) Startup heals active_area_id, CONF_DEFAULT_AREA, child Latter device, and Current Area from esp_dev.area_id
    assert coord.presence.active_area_id == "living_room"
    assert coord.get_opt(CONF_DEFAULT_AREA) == "living_room"
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert child_now is not None and child_now.area_id == "living_room"
    active_entry = resolve_active_area_entry(coord)
    assert active_entry is not None and active_entry.id == "living_room"
    assert hass.states.get(desk_area_eid).state == "Living Area"
    assert coordinator_supports_pref(coord, DEVICE_PREF_SPEC_MAP["ble_beacon_mode"]) is False

    # Stationary device (`stationary == 1`) NEVER mutates bound ESPHome device area_id on runtime set_active_area
    coord.presence.set_active_area("kitchen", sync_device_registry=True)
    await hass.async_block_till_done()
    esp_stat = dev_reg.async_get(esp_dev.id)
    assert esp_stat is not None and esp_stat.area_id == "living_room"
    coord.presence.set_active_area("living_room", sync_device_registry=False)

    # 2) Live HA Device Registry reassignment on parent ESPHome Device & child Latter Device mirrors two-way
    dev_reg.async_update_device(esp_dev.id, area_id="kitchen")
    await flush_debouncers(hass)
    assert coord.presence.active_area_id == "kitchen"
    assert coord.get_opt(CONF_DEFAULT_AREA) == "kitchen"
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert child_now is not None and child_now.area_id == "kitchen"
    assert hass.states.get(desk_area_eid).state == "Kitchen"

    dev_reg.async_update_device(child_latter_dev.id, area_id="garage")
    await flush_debouncers(hass)
    esp_now = dev_reg.async_get(esp_dev.id)
    assert esp_now is not None and esp_now.area_id == "garage"
    assert coord.presence.active_area_id == "garage"
    assert coord.get_opt(CONF_DEFAULT_AREA) == "garage"

    dev_reg.async_update_device(esp_dev.id, name_by_user="Desk Assistant Pro")
    await flush_debouncers(hass)
    assert coord.presence.active_area_id == "garage"

    # 3) Two-way Studio Static Assigned Area update & clearing (Unassigned)
    cleaned_assign = clean_device_settings({"default_area": "living_room"}, coord.device_data)
    coord.prefs.update_device_config({**coord.device_data, **cleaned_assign})
    await coord.prefs.async_apply_options()
    await flush_debouncers(hass)
    esp_now = dev_reg.async_get(esp_dev.id)
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert esp_now is not None and esp_now.area_id == "living_room"
    assert child_now is not None and child_now.area_id == "living_room"
    assert coord.presence.active_area_id == "living_room"
    assert hass.states.get(desk_area_eid).state == "Living Area"

    studio_state = build_studio_state_payload(hass, coord)
    dev_row = next(d for d in studio_state["system_devices"] if d["subentry_id"] == "sub_desk")
    assert dev_row["has_assigned_area"] is True and dev_row["area_label"] == "Living Area"
    assert studio_state["config"]["default_area"] == "living_room"

    cleaned_clear = clean_device_settings({"default_area": ""}, coord.device_data)
    coord.prefs.update_device_config({**coord.device_data, **cleaned_clear})
    await coord.prefs.async_apply_options()
    await flush_debouncers(hass)
    assert dev_reg.async_get(esp_dev.id).area_id is None
    assert dev_reg.async_get(child_latter_dev.id).area_id is None
    assert coord.presence.active_area_id is None
    assert hass.states.get(desk_area_eid).state == "Unassigned"

    # 4) Switching Static -> BLE Roaming auto-enables ble_auto_switch; switching back pins current active Area
    cleaned_roam = clean_device_settings({"ble_beacon_enabled": True}, coord.device_data)
    assert cleaned_roam["ble_auto_switch"] is True
    coord.prefs.update_device_config({**coord.device_data, **cleaned_roam})
    await coord.prefs.async_apply_options()
    coord.presence.set_active_area("kitchen", sync_device_registry=False)

    cleaned_pin = clean_device_settings({"ble_beacon_enabled": False}, coord.device_data)
    coord.prefs.update_device_config({**coord.device_data, **cleaned_pin})
    await coord.prefs.async_apply_options()
    await hass.async_block_till_done()
    assert coord.get_opt(CONF_DEFAULT_AREA) == "kitchen"
    assert dev_reg.async_get(esp_dev.id).area_id == "kitchen"
    assert dev_reg.async_get(child_latter_dev.id).area_id == "kitchen"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_zero_ms_private_ble_rpa_rotation_connectable_and_eddystone_uid(
    hass: Any,
) -> None:
    """Verify 0 ms state_changed Private BLE RPA rotation, stale RPA eviction, connectable advs, and Eddystone-UID."""
    await prepare_latter_dependencies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    ensure_area(hass, "Living Room", area_id="living_room", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)
    await seed_ble_proxies(hass)
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})

    rpa_1, rpa_2 = "54:AA:11:22:33:01", "67:BB:44:55:66:02"
    hass.states.async_set(
        "device_tracker.phone_ble",
        "home",
        {"current_address": rpa_1, "friendly_name": "Alex iPhone BLE"},
    )
    eddystone_uid_hex = "00112233445566778899aabbccddeeff"

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_rpa",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "alex_phone",
                    CONF_BLE_TARGET_ADDRESS: "device_tracker.phone_ble",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_phone_ble",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Alex Phone",
                unique_id="tag_phone_ble",
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "luggage_eddy",
                    CONF_BLE_TARGET_ADDRESS: f"eddystone:{eddystone_uid_hex}",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_eddy_tag",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Luggage Eddystone",
                unique_id="tag_eddy",
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    fabric = get_ble_fabric(hass)
    phone_tracker = entry.runtime_data.coordinators["sub_phone_ble"].presence.ble_tracker
    eddy_tracker = entry.runtime_data.coordinators["sub_eddy_tag"].presence.ble_tracker
    assert phone_tracker is not None and eddy_tracker is not None
    assert rpa_1 in fabric._adv_unsubs and phone_tracker.matched_ble_addresses == [rpa_1]

    hass.states.async_set(
        "device_tracker.phone_ble",
        "home",
        {"current_address": rpa_2, "friendly_name": "Alex iPhone BLE"},
    )
    await hass.async_block_till_done()
    assert rpa_2 in fabric._adv_unsubs and rpa_1 not in fabric._adv_unsubs
    assert phone_tracker.matched_ble_addresses == [rpa_2]

    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            "",
            rssi=-54,
            source="AA:BB:CC:00:00:11",
            obs_time=t0,
            address=rpa_2,
            connectable=True,
            tx_power_1m=-10,
        ),
    )
    assert phone_tracker.current_area_id == "living_room"
    assert phone_tracker.detected_ref_power_dbm == -69.0

    eddy_payload = bytes([0x00, (-18) & 0xFF]) + bytes.fromhex(eddystone_uid_hex) + b"\x00\x00"
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            "",
            rssi=-57,
            source="AA:BB:CC:00:00:22",
            obs_time=t0 + 0.2,
            address="7C:DD:EE:FF:00:99",
            connectable=False,
            service_data={"0000feaa-0000-1000-8000-00805f9b34fb": eddy_payload},
            service_uuids=["0000feaa-0000-1000-8000-00805f9b34fb"],
        ),
    )
    assert eddy_tracker.current_area_id == "kitchen"
    assert eddy_tracker.detected_ref_power_dbm == -59.0

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert phone_tracker._unsub_target_entity is None
    assert fabric._adv_unsubs == {}


async def test_first_class_floor_entities_gated_on_configured_floors(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify current_floor entities omit bloat when zero Floors exist, auto-create dynamically, and track Floor + Away."""
    await prepare_latter_dependencies(hass)
    area_reg = ar.async_get(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    ensure_area(hass, "Bedroom", area_id="bedroom")
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room"),
            ("bed_proxy", "aa:bb:cc:00:00:33", "Bedroom Proxy", "bedroom"),
        ],
    )
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    assert has_configured_floors(hass) is False

    esp_dev, mac = make_esphome_device(
        hass,
        slug="pocket_assistant",
        mac="aa:bb:cc:dd:ee:01",
        name="Pocket Assistant",
        area_id="living_room",
        stationary=0,
    )
    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_floors",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_DEVICE_SLUG: "pocket_assistant",
                    CONF_DEFAULT_AREA: "living_room",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                    "ble_auto_switch": True,
                },
                subentry_id="sub_pocket",
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket Assistant",
                unique_id=mac,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "alex_watch",
                    CONF_BLE_TARGET_ADDRESS: "33:44:55:66:77:88",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_watch",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Alex Watch",
                unique_id="tag_watch",
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_pocket_current_area") is not None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_pocket_current_floor") is None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_watch_current_floor") is None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor") is None

    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    f2 = ensure_floor(hass, "Upper Level", floor_id="floor_2", level=2)
    area_reg.async_update("living_room", floor_id=f1.floor_id)
    area_reg.async_update("bedroom", floor_id=f2.floor_id)
    await hass.async_block_till_done()

    assert has_configured_floors(hass) is True
    pocket_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_pocket_current_floor")
    watch_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_watch_current_floor")
    person_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor")
    assert pocket_floor_eid and watch_floor_eid and person_floor_eid
    assert hass.states.get(pocket_floor_eid).state == "Ground Level"
    assert hass.states.get(pocket_floor_eid).attributes["floor_id"] == f1.floor_id
    assert hass.states.get(watch_floor_eid).state == "Unassigned"
    assert hass.states.get(person_floor_eid).state == "Ground Level"

    watch_coord = entry.runtime_data.coordinators["sub_watch"]
    assert watch_coord.presence.ble_tracker is not None
    t0 = time.monotonic()
    for step in range(3):
        watch_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:33", -54, t0 + step * 0.2, "Bedroom Proxy"
        )
    await flush_debouncers(hass)
    assert hass.states.get(watch_floor_eid).state == "Upper Level"
    assert hass.states.get(person_floor_eid).state == "Upper Level"
    watch_dt_eid = ent_reg.async_get_entity_id("device_tracker", DOMAIN, "sub_watch_ble_tracker")
    assert watch_dt_eid is not None
    watch_dt = hass.states.get(watch_dt_eid)
    assert watch_dt is not None and watch_dt.attributes["floor_id"] == f2.floor_id
    assert watch_dt.attributes["floor_name"] == "Upper Level"

    pocket_coord = entry.runtime_data.coordinators["sub_pocket"]
    pocket_coord.prefs.apply_device_telemetry({"link": {"state": "ok"}, "ble_active": True})
    assert pocket_coord.presence.ble_tracker is not None
    pocket_coord.presence.ble_tracker.check_away_timeout(t0 + AWAY_TIMEOUT_SECONDS + 30.0)
    watch_coord.presence.ble_tracker.check_away_timeout(t0 + AWAY_TIMEOUT_SECONDS + 30.0)
    await flush_debouncers(hass)

    assert hass.states.get(pocket_floor_eid).state == "Unassigned"
    assert hass.states.get(watch_floor_eid).state == "Away"
    set_esphome_available(hass, "pocket_assistant", False)
    pocket_coord.async_notify_listeners()
    await flush_debouncers(hass)
    assert hass.states.get(pocket_floor_eid).state == "Away"
    assert hass.states.get(person_floor_eid).state == "Away"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sensor_only_area_ha_entities_sensor_only_mode_and_opt_in_binary_sensors(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify D-094 HA entity parity for sensor-only Areas, sensor_only mode, and opt-in untyped binary_sensors."""
    await seed_ble_proxies(hass)
    ensure_area(hass, "Pantry", area_id="pantry")
    ent_reg = er.async_get(hass)

    register_entity(
        hass, "binary_sensor.pantry_pir", platform="zigbee", area_id="pantry", original_device_class="motion"
    )
    hass.states.async_set(
        "binary_sensor.pantry_pir", "off", {"device_class": "motion", "friendly_name": "Pantry PIR"}
    )
    register_entity(hass, "binary_sensor.pantry_pressure_mat", platform="esphome", area_id="pantry")
    hass.states.async_set("binary_sensor.pantry_pressure_mat", "on", {"friendly_name": "Pantry Pressure Mat"})
    diag_reg = register_entity(hass, "binary_sensor.pantry_diag", platform="esphome", area_id="pantry")
    ent_reg.async_update_entity(diag_reg.entity_id, entity_category=EntityCategory.DIAGNOSTIC)
    hass.states.async_set("binary_sensor.pantry_diag", "on", {})
    register_entity(
        hass,
        "binary_sensor.pantry_online",
        platform="esphome",
        area_id="pantry",
        original_device_class="connectivity",
    )
    hass.states.async_set("binary_sensor.pantry_online", "on", {"device_class": "connectivity"})

    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    assert "pantry" in get_sensor_presence_area_ids(hass)
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy").state == "off"
    assert hass.states.get("sensor.latter_system_pantry_occupants") is not None

    occ_on, _off, mot_on, _door, auto_avail = discover_area_fusion_sensors(hass, "pantry")
    assert occ_on == [] and mot_on == []
    assert [c["entity_id"] for c in auto_avail] == ["binary_sensor.pantry_pir"]

    by_id = {c["entity_id"]: c for c in area_fusion_sensor_choices(hass, "pantry")}
    assert "binary_sensor.pantry_pir" in by_id
    assert "binary_sensor.pantry_pressure_mat" in by_id
    assert "opt_in_only" not in by_id["binary_sensor.pantry_pressure_mat"]
    assert "binary_sensor.pantry_diag" not in by_id and "binary_sensor.pantry_online" not in by_id

    pantry_row = next(r for r in get_all_areas_presence_summary(hass) if r["area_id"] == "pantry")
    assert pantry_row["has_ble_proxy"] is False
    assert any(
        c["entity_id"] == "binary_sensor.pantry_pressure_mat" and "opt_in_only" not in c
        for c in pantry_row["fusion_sensor_choices"]
    )

    conn = make_ws_connection(hass)
    res = await call_ws(
        hass,
        conn,
        40,
        "latter/system/command",
        command="set_area_fusion",
        payload={
            "area_id": "pantry",
            "mode": "sensor_only",
            "sensors": ["binary_sensor.pantry_pressure_mat"],
        },
        studio_rev=STUDIO_REV,
    )
    assert res["success"] is True
    await hass.async_block_till_done()

    fabric = get_ble_fabric(hass)
    occ = fabric.get_area_occupancy("pantry")
    assert occ["fusion_mode"] == "sensor_only" and occ["is_occupied"] is True and occ["confidence_pct"] > 0
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy").state == "on"

    hass.states.async_set(
        "binary_sensor.pantry_pressure_mat", "off", {"friendly_name": "Pantry Pressure Mat"}
    )
    await hass.async_block_till_done()
    occ_off = fabric.get_area_occupancy("pantry")
    assert occ_off["is_occupied"] is False and occ_off["confidence_pct"] == 0
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy").state == "off"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_sync_ble_tracker_target_change_and_fabric_stop_cleanup() -> None:
    """Reconfiguring target clears matched addresses; `_async_stop_fabric` clears fusion_index and distance attrs stay unrecorded."""
    old_tracker = MagicMock(
        beacon_uuid="E2C56DB5-DFFB-48D2-B060-D0F5A71096E1",
        target_address="11:22:33:44:55:66",
    )
    cleared_calls: list[bool] = []
    created_kwargs: list[dict[str, Any]] = []

    class _FakeTracker:
        def __init__(self, **kwargs: Any) -> None:
            created_kwargs.append(kwargs)

        def async_start(self) -> None:
            pass

    coord = SimpleNamespace(
        hass=SimpleNamespace(),
        native_ble_tracking_enabled=True,
        ble_beacon_uuid="E2C56DB5-DFFB-48D2-B060-D0F5A71096E1",
        ble_target_address="AA:BB:CC:DD:EE:FF",
        hardware_manifest={},
        device_slug="keys_tag",
        ble_scanner_offsets={},
        ble_area_signatures={},
        ble_ref_power=None,
        ble_attenuation=2.4,
        ble_max_radius_m=18.0,
        ble_max_velocity_mps=4.0,
        ble_away_timeout_s=180,
        esphome_device_id=None,
        is_ble_sleep_expected=lambda: False,
        subentry_id="sub_tag",
    )
    with patch(
        "custom_components.latter.coordinator.ble_presence.LatterNativeBleTracker",
        side_effect=_FakeTracker,
    ):
        new_tracker = sync_ble_tracker(
            coord,  # type: ignore[arg-type]
            old_tracker,
            initial_matched_addresses=["11:22:33:44:55:66"],
            on_area_detected=lambda _a, _s: None,
            on_address_matched=lambda _addr: None,
            clear_matched_addresses=lambda: cleared_calls.append(True),
        )
    assert isinstance(new_tracker, _FakeTracker)
    old_tracker.async_stop.assert_called_once()
    assert cleared_calls == [True]
    assert created_kwargs[0]["initial_matched_addresses"] == []
    assert created_kwargs[0]["target_address"] == "AA:BB:CC:DD:EE:FF"

    domain_data = LatterDomainData()
    domain_data.fusion_index["living_room"] = ["binary_sensor.motion"]
    fabric = LatterBleFabric(SimpleNamespace(data={DOMAIN_DATA_KEY: domain_data}))  # type: ignore[arg-type]
    fabric._async_stop_fabric()
    assert domain_data.fusion_index == {}

    for ent in (
        LatterBleDistanceSensor(SimpleNamespace(subentry_id="sub_1")),  # type: ignore[arg-type]
        LatterPersonBleDistanceSensor(
            SimpleNamespace(states=SimpleNamespace(get=lambda _eid: None)), "person.alex"
        ),  # type: ignore[arg-type]
    ):
        assert ent.entity_category == EntityCategory.DIAGNOSTIC
        assert ent.entity_registry_enabled_default is False
        assert _PRESENCE_UNRECORDED_ATTRS.issubset(type(ent)._unrecorded_attributes)


async def test_ble_away_wifi_online_media_handoff_dwell_and_device_tracker_dedupe(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Wi-Fi-online BLE away Home/Unassigned state, BLE media handoff dwell, and LatterBleDeviceTracker dedupe/AreaStateIndex filtering."""
    ensure_area(hass, "Garage", area_id="garage")
    ensure_area(hass, "Kitchen", area_id="kitchen")
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        extra_device_data={
            CONF_AREA_HANDOFF: True,
            CONF_AREA_FOLLOW_DWELL_S: 6,
        },
    )
    # 1. Wi-Fi online + BLE away => Home, Area Unassigned
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.is_away = True
        coord.presence.ble_tracker.current_area_id = None
    assert coord.presence.is_device_away() is False
    area_name, attrs = coord.presence.get_current_area_and_distance()
    assert area_name == "Unassigned" and attrs["is_home"] is True
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.is_away = False

    # 2. BLE-driven media handoff dwells while playing on external speaker and cancels on return
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_w6")
    kitchen_dev = dr.async_get(hass).async_get_or_create(
        config_entry_id=ma_entry.entry_id,
        identifiers={("music_assistant", "kitchen_spk")},
        name="Kitchen Speaker",
    )
    dr.async_get(hass).async_update_device(kitchen_dev.id, area_id="kitchen")
    er.async_get(hass).async_get_or_create(
        "media_player",
        "music_assistant",
        "kitchen_spk",
        config_entry=ma_entry,
        device_id=kitchen_dev.id,
        suggested_object_id="kitchen_speaker",
    )
    hass.states.async_set("media_player.office_speaker", STATE_PLAYING)
    hass.states.async_set("media_player.kitchen_speaker", STATE_IDLE)
    await hass.async_block_till_done()
    coord.media.async_set_active_speaker("media_player.office_speaker", transfer_queue=False)

    coord.presence.set_active_area("kitchen", sync_device_registry=True, ble_driven=True)
    assert coord.media.active_speaker == "media_player.office_speaker"
    assert coord.presence._unsub_media_handoff_dwell is not None

    coord.presence.set_active_area("living_room", sync_device_registry=True, ble_driven=True)
    assert coord.media.active_speaker == "media_player.office_speaker"
    assert coord.presence._unsub_media_handoff_dwell is None

    # 3. LatterBleDeviceTracker disables force_update, skips duplicate writes, and AreaStateIndex ignores device_tracker.*
    coord.presence.set_active_area("garage", sync_device_registry=False)
    await hass.async_block_till_done()
    tracker_ent = LatterBleDeviceTracker(coord)
    tracker_ent.hass = hass
    assert not tracker_ent.force_update
    write_calls: list[int] = []
    with patch.object(tracker_ent, "async_write_ha_state", side_effect=lambda: write_calls.append(1)):
        for _ in range(3):
            tracker_ent._handle_coordinator_update()
        assert len(write_calls) == 1
        coord.presence.set_active_area("kitchen", sync_device_registry=False)
        tracker_ent._handle_coordinator_update()
        assert len(write_calls) == 2

    coord.presence.set_active_area("garage", sync_device_registry=False)
    ent_entry = er.async_get(hass).async_get("device_tracker.pocket_assistant")
    assert ent_entry is not None and ent_entry.device_id is not None
    dr.async_get(hass).async_update_device(ent_entry.device_id, area_id="garage")
    register_entity(
        hass, "light.garage_overhead", platform="test", area_id="garage", original_name="Garage Overhead"
    )
    idx = get_area_state_index(hass)
    idx.rebuild()
    await hass.async_block_till_done()
    assert idx.resolve_entity_area_id("device_tracker.pocket_assistant") == "garage"
    assert idx.resolve_entity_area_id("light.garage_overhead") == "garage"

    notify_calls: list[int] = []
    with patch.object(coord, "schedule_debounced_notify", side_effect=lambda: notify_calls.append(1)):
        hass.states.async_set("device_tracker.pocket_assistant", "home")
        hass.states.async_set("device_tracker.pocket_assistant", "not_home")
        await hass.async_block_till_done()
        assert notify_calls == []
        hass.states.async_set("light.garage_overhead", "on")
        await hass.async_block_till_done()
        assert len(notify_calls) >= 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_person_multi_device_carry_priority_and_area_deduplication(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify USB-docked handheld + carried phone never ping-pong Person Area or double-attribute Person occupancy."""
    await prepare_latter_dependencies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    for name, aid in (("Living Room", "living_room"), ("Kitchen", "kitchen"), ("Bedroom", "bedroom")):
        ensure_area(hass, name, area_id=aid, floor_id=f1.floor_id)
    await seed_ble_proxies(hass)
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})

    esp_dev, mac = make_esphome_device(
        hass, slug="pocket_assistant", name="Pocket Assistant", area_id="bedroom", stationary=0
    )
    register_entity(
        hass,
        "binary_sensor.pocket_assistant_usb_power_connected",
        platform="esphome",
        config_entry_id="esp_entry_pocket_assistant",
        device_id=esp_dev.id,
        original_name="USB Power Connected",
    )
    hass.states.async_set("binary_sensor.pocket_assistant_usb_power_connected", "on")

    phone_dev = register_device(
        hass,
        config_entry_id="mobile_app_phone",
        entry_domain="mobile_app",
        identifiers={("mobile_app", "alex_phone")},
        name="Alex Phone",
    )
    register_entity(
        hass,
        "sensor.alex_phone_ble_transmitter",
        platform="mobile_app",
        config_entry_id="mobile_app_phone",
        device_id=phone_dev.id,
        original_name="BLE Transmitter",
    )
    hass.states.async_set(
        "sensor.alex_phone_ble_transmitter",
        "Transmitting",
        {"id": "11111111-2222-3333-4444-555555555555-100-1"},
    )

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="latter_person_arb",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "pocket_assistant",
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_pocket",
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket Assistant",
                unique_id=mac,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "alex_phone",
                    CONF_BLE_TARGET_ADDRESS: "sensor.alex_phone_ble_transmitter",
                    CONF_BLE_CATEGORY: "phone",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_phone",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Alex Phone",
                unique_id="latter_ble_alex_phone",
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "alex_work_phone",
                    CONF_BLE_TARGET_ADDRESS: "DC:11:22:33:44:55",
                    CONF_BLE_CATEGORY: "phone",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_work_phone",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Alex Work Phone",
                unique_id="latter_ble_alex_work_phone",
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    coords = entry.runtime_data.coordinators
    pocket, phone, work_phone = coords["sub_pocket"], coords["sub_phone"], coords["sub_work_phone"]
    assert pocket.is_usb_docked is True and pocket.person_carry_rank == 1
    assert phone.person_carry_rank == 4 and work_phone.person_carry_rank == 4

    t0 = time.monotonic()
    assert phone.presence.ble_tracker and pocket.presence.ble_tracker and work_phone.presence.ble_tracker
    phone.presence.ble_tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -55, t0, "Kitchen Proxy")
    pocket.presence.ble_tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", -50, t0 + 0.4, "Bedroom Proxy")

    p_area, p_attrs = resolve_person_area_and_distance(hass, "person.alex")
    assert p_area == "Kitchen" and p_attrs["source_device"] == "alex_phone"

    fabric = get_ble_fabric(hass)
    bed_occ = fabric.get_area_occupancy("bedroom")
    kit_occ = fabric.get_area_occupancy("kitchen")
    assert (bed_occ["occupied_by"], bed_occ["persons"], bed_occ["occupant_names"]) == (
        ["pocket_assistant"],
        [],
        ["Pocket Assistant"],
    )
    assert (kit_occ["occupied_by"], kit_occ["persons"], kit_occ["occupant_names"]) == (
        ["alex_phone"],
        ["person.alex"],
        ["Alex"],
    )

    work_phone.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:11", -56, t0 + 2.0, "Living Room Proxy"
    )
    phone.presence.ble_tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -55, t0 + 2.5, "Kitchen Proxy")
    p_area2, p_attrs2 = resolve_person_area_and_distance(hass, "person.alex")
    assert p_area2 == "Living Room" and p_attrs2["source_device"] == "alex_work_phone"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_partial_calibration_signature_fairness_multi_spot_and_dynamic_area_entities(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify anchored signature fairness, multi-spot profiles (up to 6), and zero-reload Area occupancy creation."""
    await seed_ble_proxies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    ensure_area(hass, "Guest Bath", area_id="guest_bath", floor_id=f1.floor_id)

    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=0)
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    assert hass.states.get("binary_sensor.latter_system_guest_bath_occupancy") is None
    assert hass.states.get("sensor.latter_system_guest_bath_occupants") is None

    def _feed_vector(
        base_ts: float, r_lr: int, r_kit: int, r_bed: int, count: int = 4, step_s: float = 0.3
    ) -> None:
        for step in range(count):
            ts = base_ts + step * step_s
            tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", r_lr, ts, "Living Room Proxy")
            tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", r_kit, ts + 0.05, "Kitchen Proxy")
            tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", r_bed, ts + 0.10, "Bedroom Proxy")

    t0 = time.monotonic()
    _feed_vector(t0, -68, -66, -74)
    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        1,
        "latter/system/command",
        command="capture_ble_area_signature",
        payload={"area_id": "guest_bath", "survey_subentry_id": coord.subentry_id},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.latter_system_guest_bath_occupancy") is not None
    assert hass.states.get("sensor.latter_system_guest_bath_occupants") is not None

    tracker._last_switch_monotonic = t0 - 20.0
    t_kit = t0 + 5.0
    _feed_vector(t_kit, -79, -64, -85, count=10, step_s=0.4)
    assert tracker.current_area_id == "kitchen" and tracker.match_method == "distance"

    t_spot2 = t_kit + 18.0
    tracker._scanner_states.clear()
    _feed_vector(t_spot2, -74, -62, -70)
    await call_ws(
        hass,
        conn,
        2,
        "latter/system/command",
        command="capture_ble_area_signature",
        payload={"area_id": "guest_bath", "survey_subentry_id": coord.subentry_id},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    sig_row = next(s for s in get_area_signatures_summary(hass) if s["area_id"] == "guest_bath")
    assert sig_row["spot_count"] == 2 and sig_row["max_spots"] == MAX_SIGNATURE_SPOTS

    tracker._last_switch_monotonic = t_spot2 - 20.0
    tracker._scanner_states.clear()
    _feed_vector(t_spot2 + 18.0, -68, -66, -74)
    assert tracker.current_area_id == "guest_bath" and tracker.match_method == "signature"

    for msg_id in range(3, 10):
        await call_ws(
            hass,
            conn,
            msg_id,
            "latter/system/command",
            command="capture_ble_area_signature",
            payload={"area_id": "guest_bath", "survey_subentry_id": coord.subentry_id},
            studio_rev=STUDIO_REV,
        )
    assert (
        next(s for s in get_area_signatures_summary(hass) if s["area_id"] == "guest_bath")["spot_count"]
        == MAX_SIGNATURE_SPOTS
    )

    await call_ws(
        hass,
        conn,
        20,
        "latter/system/command",
        command="capture_ble_area_signature",
        payload={"area_id": "guest_bath", "survey_subentry_id": coord.subentry_id, "mode": "replace"},
        studio_rev=STUDIO_REV,
    )
    assert (
        next(s for s in get_area_signatures_summary(hass) if s["area_id"] == "guest_bath")["spot_count"] == 1
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_dump_ble_diagnostics_per_device_overrides_and_unrecorded_timestamps(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `latter.dump_ble_diagnostics`, per-Device BLE overrides, and D-087 unrecorded timestamps."""
    await seed_ble_proxies(hass)
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, stationary=0, extra_device_data={CONF_ASSIGNED_PERSON: "person.alex"}
    )
    tracker = coord.presence.ble_tracker
    assert tracker is not None

    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        1,
        "latter/device/command",
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={
            "config": {
                "ble_device_attenuation": 3.1,
                "ble_device_max_radius_m": 8.5,
                "ble_device_away_timeout_s": 420,
            }
        },
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.presence.ble_device_attenuation == 3.1 == coord.presence.ble_attenuation
    assert coord.presence.ble_device_max_radius_m == 8.5 == coord.presence.ble_max_radius_m
    assert coord.presence.ble_device_away_timeout_s == 420 == coord.presence.ble_away_timeout_s

    t0 = time.monotonic()
    for step in range(4):
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -57, t0 + step * 0.5, "Living Room Proxy")
    assert tracker.last_seen_iso != "" and tracker.area_last_seen_iso != ""
    assert {"last_seen", "area_last_seen"} <= _PRESENCE_UNRECORDED_ATTRS
    assert {"last_seen", "area_last_seen"} <= LatterBleDeviceTracker._unrecorded_attributes

    resp = await hass.services.async_call(
        DOMAIN, SERVICE_DUMP_BLE_DIAGNOSTICS, {}, blocking=True, return_response=True
    )
    assert isinstance(resp, dict) and resp["generated_at"] and len(resp["scanners"]) == 3
    dev_diag = resp["devices"][coord.device_slug]
    assert dev_diag["area_id"] == "living_room"
    assert (dev_diag["attenuation"], dev_diag["max_radius_m"], dev_diag["away_timeout_s"]) == (3.1, 8.5, 420)
    assert dev_diag["last_seen"] == tracker.last_seen_iso
    assert dev_diag["area_last_seen"] == tracker.area_last_seen_iso
    lr_scan = next(s for s in dev_diag["scanners"] if s["scanner_source"] == "AA:BB:CC:00:00:11")
    assert lr_scan["packet_count"] >= 4 and (lr_scan["packet_rate_hz"] or 0.0) > 0.0
    assert resp["persons"]["person.alex"]["area_id"] == "living_room"

    filtered = await hass.services.async_call(
        DOMAIN,
        SERVICE_DUMP_BLE_DIAGNOSTICS,
        {"target_device": coord.device_slug, "include_untracked_scanners": False},
        blocking=True,
        return_response=True,
    )
    assert list(filtered["devices"].keys()) == [coord.device_slug]

    await call_ws(
        hass,
        conn,
        2,
        "latter/device/command",
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={
            "config": {
                "ble_device_attenuation": None,
                "ble_device_max_radius_m": None,
                "ble_device_away_timeout_s": None,
            }
        },
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.presence.ble_device_attenuation is None
    assert (
        coord.presence.ble_attenuation,
        coord.presence.ble_max_radius_m,
        coord.presence.ble_away_timeout_s,
    ) == (
        2.2,
        12.0,
        180,
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Area-Aware Ambient Light Brightness (D-094)
# ---------------------------------------------------------------------------


def test_ambient_lux_curve_deadband_stats_calibration_and_cleaner() -> None:
    """Verify perceptual lux normalization, 4% deadband, direct-sun & sparse stats calibration, and cleaner bounds."""
    for lux, dark, bright, low_pct, high_pct in (
        (0.0, 0.0, 35.0, 0, 0),
        (5.6, 0.0, 35.0, 48, 60),
        (35.0, 0.0, 35.0, 100, 100),
        (98.6, 0.0, 35.0, 100, 100),
        (0.1, 0.2, 15.0, 0, 0),
        (3.8, 0.2, 15.0, 50, 62),
        (15.0, 0.2, 15.0, 100, 100),
        (5.0, 5.0, 250.0, 0, 0),
        (25.0, 5.0, 250.0, 50, 62),
        (250.0, 5.0, 250.0, 100, 100),
    ):
        assert low_pct <= normalize_ambient_lux(lux, dark, bright) <= high_pct

    for raw_lux, expected_str in (
        (0.0, "0"),
        (0.02, "0"),
        (5.63, "5.6"),
        (5.0, "5"),
        (42.4, "42"),
        (150000.0, "100000"),
    ):
        assert format_ambient_lux(raw_lux) == expected_str

    s0 = apply_ambient_light_deadband(("", None, ""), "living_room", 52, "52|5.6")
    assert s0 == ("living_room", 52, "52|5.6")
    assert apply_ambient_light_deadband(s0, "living_room", 55, "55|6.2") == s0
    s2 = apply_ambient_light_deadband(s0, "living_room", 56, "56|6.5")
    assert s2 == ("living_room", 56, "56|6.5")
    assert apply_ambient_light_deadband(("living_room", 2, "2|0.6"), "living_room", 0, "0|0") == (
        "living_room",
        0,
        "0|0",
    )
    s3 = apply_ambient_light_deadband(s2, "office", 56, "56|3.8")
    assert s3 == ("office", 56, "56|3.8")
    assert apply_ambient_light_deadband(s3, "office", None, "") == ("office", None, "")

    # 7-day hourly statistics calibration rejects sunbeam spikes and leverages max p75 in sparse windowless Areas
    sun_rows = [
        *[{"min": 0.9, "mean": 1.18}] * 3,
        {"min": 1.0, "mean": 1.2},
        {"min": 1.2, "mean": 3.4},
        {"min": 1.5, "mean": 5.5},
        {"min": 8.0, "mean": 19.0},
        {"min": 14.0, "mean": 22.0},
        {"min": 18.0, "mean": 28.0},
        {"min": 20.0, "mean": 35.0},
        {"min": 22.0, "mean": 41.0},
        {"min": 17.0, "mean": 1118.6},
    ]
    cal = compute_illuminance_calibration_from_stats(sun_rows)
    assert cal is not None and 0.8 <= cal[0] <= 1.2 and 30.0 <= cal[1] <= 60.0
    assert compute_illuminance_calibration_from_stats([]) is None

    sparse_rows = [
        *[{"min": 0.0, "mean": 0.0, "max": 0.0}] * 20,
        {"min": 0.0, "mean": 6.0, "max": 42.0},
        {"min": 0.0, "mean": 8.0, "max": 48.0},
        {"min": 0.0, "mean": 7.0, "max": 46.0},
        {"min": 0.0, "mean": 9.0, "max": 50.0},
    ]
    sparse_cal = compute_illuminance_calibration_from_stats(sparse_rows)
    assert sparse_cal is not None and sparse_cal[0] == 0.0 and sparse_cal[1] >= 45.0

    allowed = {"sensor.living_room_ep1_illuminance", "sensor.living_room_tablet_lux"}
    cleaned = clean_area_illuminance(
        {},
        {"entity_id": "sensor.living_room_ep1_illuminance", "dark_lux": 1.0, "bright_lux": 35.0},
        allowed,
    )
    assert cleaned == {
        "entity_id": "sensor.living_room_ep1_illuminance",
        "dark_lux": 1.0,
        "bright_lux": 35.0,
        "calibrated_entity_id": "sensor.living_room_ep1_illuminance",
        "sensor_bounds": {"sensor.living_room_ep1_illuminance": {"dark_lux": 1.0, "bright_lux": 35.0}},
    }
    for special in ("disabled", "auto", "average"):
        assert clean_area_illuminance(cleaned, {"entity_id": special}, allowed)["entity_id"] == special

    switched = clean_area_illuminance(cleaned, {"entity_id": "sensor.living_room_tablet_lux"}, allowed)
    assert (switched["dark_lux"], switched["bright_lux"], switched["calibrated_entity_id"]) == (
        DEFAULT_AREA_DARK_LUX,
        DEFAULT_AREA_BRIGHT_LUX,
        "",
    )
    restored = clean_area_illuminance(switched, {"entity_id": "sensor.living_room_ep1_illuminance"}, allowed)
    assert (restored["dark_lux"], restored["bright_lux"]) == (1.0, 35.0)

    for bad_update in (
        {"dark_lux": 20.0, "bright_lux": 10.0},
        {"dark_lux": 20.0, "bright_lux": 20.0},
        {"dark_lux": True, "bright_lux": 35.0},
        {"dark_lux": 1.0, "bright_lux": False},
        {"dark_lux": float("nan"), "bright_lux": 35.0},
        {"dark_lux": 1.0, "bright_lux": float("inf")},
        {"entity_id": "sensor.other_area_lux"},
    ):
        with pytest.raises(SettingsScopeError):
            clean_area_illuminance({}, bad_update, allowed)


async def test_area_ambient_light_wire_packing_d094_discovery_and_ws_stream(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Area illuminance wire packing, D-094 diagnostic/onboard/fc discovery, averaging, scale-safe failover, and WS push."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    for name, aid in (("Living Room", "living_room"), ("Office", "office"), ("Hallway", "hallway")):
        ensure_area(hass, name, area_id=aid)

    e1_id = "sensor.living_room_ep1_illuminance"
    _register_lux_sensor(
        hass, e1_id, "5.6", area_id="living_room", friendly_name="Living Room EP1 Illuminance"
    )
    _register_lux_sensor(
        hass,
        "sensor.a_tablet_illuminance",
        "unavailable",
        area_id="living_room",
        friendly_name="Tablet Illuminance",
    )
    _register_lux_sensor(
        hass, "sensor.living_room_latter_own_lux", "12.0", area_id="living_room", platform=DOMAIN
    )

    choices = area_illuminance_sensor_choices(hass, "living_room")
    assert len(choices) == 2 and all(c["entity_id"] != "sensor.living_room_latter_own_lux" for c in choices)
    amb = resolve_area_ambient_light(hass, "living_room")
    assert amb["resolved_entity"] == e1_id and amb["lux_display"] == "5.6" and amb["ambient_pct"] is not None

    coord.presence.set_active_area("living_room")
    coord.domain_cache.clear("area_telemetry")
    wire_d = json.loads(coord.domain_cache.get_area_telemetry_payload()[1]["payload"])["d"]
    assert wire_d["area_ambient_light"] == {"pct": amb["ambient_pct"], "lux": "5.6"}

    conn = make_ws_connection(hass)
    res1 = await call_ws(
        hass,
        conn,
        1,
        "latter/system/command",
        command="set_area_illuminance",
        payload={"area_id": "living_room", "entity_id": e1_id, "dark_lux": 0.0, "bright_lux": 35.0},
        studio_rev=STUDIO_REV,
    )
    assert res1["success"] is True
    assert json.loads(coord.domain_cache.get_area_telemetry_payload()[1]["payload"])["d"][
        "area_ambient_light"
    ] == {
        "pct": normalize_ambient_lux(5.6, 0.0, 35.0),
        "lux": "5.6",
    }

    res2 = await call_ws(
        hass,
        conn,
        2,
        "latter/system/command",
        command="set_area_illuminance",
        payload={"area_id": "living_room", "entity_id": "disabled"},
        studio_rev=STUDIO_REV,
    )
    assert res2["success"] is True
    assert (
        json.loads(coord.domain_cache.get_area_telemetry_payload()[1]["payload"])["d"].get(
            "area_ambient_light"
        )
        is None
    )

    # D-094: diagnostic `fc` sensor, onboard ESPHome lux, excluded `CONFIG` sensor, and outdoor shared sensor
    diag_fc = "sensor.office_diag_light"
    _register_lux_sensor(
        hass,
        diag_fc,
        "10.0",
        area_id="office",
        platform="zwave_js",
        unit="fc",
        device_class=None,
        state_class="measurement",
        friendly_name="Office Diagnostic FC",
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    onboard_lux = "sensor.pocket_assistant_ambient_light"
    _register_lux_sensor(
        hass,
        onboard_lux,
        "20.0",
        area_id="office",
        device_id=coord.esphome_device_id,
        friendly_name="Onboard Lux",
    )
    cfg_excluded = "sensor.office_config_lux"
    _register_lux_sensor(hass, cfg_excluded, "5.0", area_id="office", entity_category=EntityCategory.CONFIG)
    outdoor_lux = "sensor.outdoor_weather_lux"
    _register_lux_sensor(
        hass,
        outdoor_lux,
        "42.1",
        platform="template",
        state_class="measurement",
        friendly_name="Outdoor Lux",
    )

    office_choices = area_illuminance_sensor_choices(hass, "office")
    office_ids = [c["entity_id"] for c in office_choices]
    assert diag_fc in office_ids and onboard_lux in office_ids and cfg_excluded not in office_ids
    diag_item = next(c for c in office_choices if c["entity_id"] == diag_fc)
    assert (diag_item["unit"], diag_item["has_statistics"], diag_item["area_id"]) == ("fc", True, "office")

    all_choices = all_illuminance_sensor_choices(hass)
    assert {c["entity_id"] for c in all_choices} >= {diag_fc, onboard_lux, outdoor_lux}
    assert next(c for c in all_choices if c["entity_id"] == outdoor_lux)["area_id"] == ""
    assert resolve_area_ambient_light(hass, "office")["resolved_entity"] == diag_fc

    # Scale-safe failover when primary calibrated sensor goes unavailable
    get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["office"] = {
        "entity_id": "auto",
        "dark_lux": 5.0,
        "bright_lux": 250.0,
        "calibrated_entity_id": diag_fc,
        "sensor_bounds": {diag_fc: {"dark_lux": 5.0, "bright_lux": 250.0}},
    }
    hass.states.async_set(diag_fc, "unavailable", {"unit_of_measurement": "fc", "state_class": "measurement"})
    failover_res = resolve_area_ambient_light(hass, "office")
    assert failover_res["resolved_entity"] == onboard_lux and failover_res["is_calibrated"] is False
    assert failover_res["ambient_pct"] == normalize_ambient_lux(
        20.0, DEFAULT_AREA_DARK_LUX, DEFAULT_AREA_BRIGHT_LUX
    )

    # Multi-sensor "average" mode
    hass.states.async_set(diag_fc, "10.0", {"unit_of_measurement": "fc", "state_class": "measurement"})
    get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["office"] = {
        "entity_id": "average",
        "dark_lux": 0.0,
        "bright_lux": 20.0,
        "calibrated_entity_id": diag_fc,
        "sensor_bounds": {
            diag_fc: {"dark_lux": 0.0, "bright_lux": 20.0},
            onboard_lux: {"dark_lux": 0.0, "bright_lux": 100.0},
        },
    }
    avg_res = resolve_area_ambient_light(hass, "office")
    expected_avg = round(
        (normalize_ambient_lux(10.0, 0.0, 20.0) + normalize_ambient_lux(20.0, 0.0, 100.0)) / 2
    )
    assert avg_res["mode_average_active"] is True and avg_res["is_calibrated"] is True
    assert avg_res["resolved_name"] == "Average (2 sensors)" and avg_res["lux"] == 15.0
    assert avg_res["wire"] == {"pct": expected_avg, "lux": "15"}

    # Cross-Area shared sensor assignment + WS live lux streaming deadband
    coord.presence.set_active_area("hallway")
    res_cross = await call_ws(
        hass,
        conn,
        20,
        "latter/system/command",
        command="set_area_illuminance",
        payload={"area_id": "hallway", "entity_id": outdoor_lux},
        studio_rev=STUDIO_REV,
    )
    assert res_cross["success"] is True and outdoor_lux in get_tracked_illuminance_entity_ids(hass)
    studio_payload = build_studio_state_payload(hass, coord)
    assert studio_payload["live"]["active_area_id"] == "hallway"
    assert studio_payload["live"]["active_area_illuminance_name"] == "Outdoor Lux"

    sub_conn = make_ws_connection(hass)
    await call_ws(
        hass, sub_conn, 21, "latter/system/subscribe", subentry_id=coord.subentry_id, studio_rev=STUDIO_REV
    )
    initial_events = len(sub_conn.messages)
    hass.states.async_set(outdoor_lux, "42.3", {"device_class": "illuminance", "unit_of_measurement": "lx"})
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert len(sub_conn.messages) == initial_events

    hass.states.async_set(outdoor_lux, "85.0", {"device_class": "illuminance", "unit_of_measurement": "lx"})
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    assert len(sub_conn.messages) > initial_events
    assert sub_conn.messages[-1]["event"]["live"]["active_area_lux_display"] == "85"

    sub_conn.subscriptions[21]()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calibrate_area_illuminance_recorder_stats_and_history_fallback(
    recorder_mock: Any, hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise `calibrate_area_illuminance` against real SQLite recorder statistics AND 7-day history fallback."""
    _ = recorder_mock
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    ensure_area(hass, "Studio", area_id="studio")

    e1_id = "sensor.living_room_ep1_illuminance"
    _register_lux_sensor(
        hass, e1_id, "5.6", area_id="living_room", friendly_name="Living Room EP1 Illuminance"
    )

    base_hour = (dt_util.utcnow() - timedelta(hours=25)).replace(minute=0, second=0, microsecond=0)
    hourly_samples = [
        *[(0.9, 0.95, 1.1)] * 10,
        (2.0, 6.0, 10.0),
        (5.0, 12.0, 18.0),
        (10.0, 18.0, 24.0),
        (14.0, 22.0, 28.0),
        (18.0, 26.0, 32.0),
        (22.0, 30.0, 36.0),
        (25.0, 34.0, 40.0),
        (28.0, 38.0, 45.0),
        (30.0, 41.0, 48.0),
        (32.0, 44.0, 50.0),
        (34.0, 46.0, 54.0),
        (35.0, 48.0, 56.0),
        (20.0, 35.0, 42.0),
        (17.0, 950.0, 1100.0),
    ]
    async_import_statistics(
        hass,
        StatisticMetaData(
            has_mean=True,
            has_sum=False,
            mean_type=StatisticMeanType.ARITHMETIC,
            name="Living Room EP1 Illuminance",
            source="recorder",
            statistic_id=e1_id,
            unit_class=None,
            unit_of_measurement="lx",
        ),
        [
            StatisticData(start=base_hour + timedelta(hours=idx), min=mn, mean=mean, max=mx)
            for idx, (mn, mean, mx) in enumerate(hourly_samples)
        ],
    )
    await get_instance(hass).async_block_till_done()

    conn = make_ws_connection(hass)
    res_rec = await call_ws(
        hass,
        conn,
        10,
        "latter/system/command",
        command="calibrate_area_illuminance",
        payload={"area_id": "living_room"},
        studio_rev=STUDIO_REV,
    )
    assert res_rec["success"] is True
    saved_lr = get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["living_room"]
    assert 0.8 <= saved_lr["dark_lux"] <= 1.2 and 25.0 <= saved_lr["bright_lux"] <= 65.0
    assert saved_lr["calibrated_entity_id"] == e1_id and e1_id in saved_lr["sensor_bounds"]
    assert res_rec["result"]["calibrated"][0]["unit"] == "lx"

    # 7-day history fallback + multi-sensor average calibration
    s1, s2 = "sensor.studio_lux_a", "sensor.studio_lux_b"
    _register_lux_sensor(hass, s1, "10.0", area_id="studio", unit="lx")
    _register_lux_sensor(hass, s2, "12.0", area_id="studio", unit="fc")
    get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["studio"] = {"entity_id": "average"}
    base_dt = (dt_util.utcnow() - timedelta(hours=10)).replace(minute=15, second=0, microsecond=0)

    def _fake_history(
        _hass: Any, _start: Any, _end: Any, entity_ids: list[str] | None = None, *_a: Any, **_kw: Any
    ) -> dict[str, list[State]]:
        return {
            eid: [
                State(eid, str(val * (1.0 if eid == s1 else 2.0)), last_updated=base_dt + timedelta(hours=h))
                for h, val in enumerate((0.2, 0.2, 0.3, 5.0, 15.0, 30.0, 45.0, 50.0))
            ]
            for eid in (entity_ids or [])
        }

    monkeypatch.setattr(
        "homeassistant.components.recorder.statistics.statistics_during_period", lambda *_a, **_kw: {}
    )
    monkeypatch.setattr("homeassistant.components.recorder.history.get_significant_states", _fake_history)

    res_hist = await call_ws(
        hass,
        conn,
        30,
        "latter/system/command",
        command="calibrate_area_illuminance",
        payload={"area_id": "studio"},
        studio_rev=STUDIO_REV,
    )
    assert res_hist["success"] is True
    saved_st = get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["studio"]
    assert s1 in saved_st["sensor_bounds"] and s2 in saved_st["sensor_bounds"]
    assert saved_st["sensor_bounds"][s2]["bright_lux"] > saved_st["sensor_bounds"][s1]["bright_lux"]
    assert saved_st["calibrated_entity_id"] == s1

    assert await hass.config_entries.async_unload(entry.entry_id) is True
