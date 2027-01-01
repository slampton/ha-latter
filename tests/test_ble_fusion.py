"""Tests for sensor fusion modes, Voice Follows Me invariant, static assigned Area two-way sync, RPA rotation, and floor entities."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant.const import STATE_IDLE, STATE_PLAYING, EntityCategory
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component

from custom_components.latter.areas.registry import (
    resolve_active_area_entry,
    resolve_person_area_and_distance,
)
from custom_components.latter.const import (
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_HANDOFF,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_CATEGORY,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SYNC_DEVICE_AREA,
    DEFAULT_BLE_AWAY_TIMEOUT_S as AWAY_TIMEOUT_SECONDS,
    DOMAIN,
    SERVICE_DUMP_BLE_DIAGNOSTICS,
    STORAGE_KEY_PREFIX,
    STORAGE_VERSION,
    STUDIO_REV,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
)
from custom_components.latter.device_tracker import LatterBleDeviceTracker
from custom_components.latter.groups.device_groups import coordinator_supports_pref
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.presence.area_fusion import (
    area_fusion_sensor_choices,
    discover_area_fusion_sensors,
    evaluate_area_sensor_fusion,
    get_sensor_presence_area_ids,
)
from custom_components.latter.presence.ble_fabric import (
    get_all_areas_presence_summary,
    get_ble_fabric,
)
from custom_components.latter.presence.ble_math import MAX_SIGNATURE_SPOTS
from custom_components.latter.presence.ble_registry import (
    get_area_signatures_summary,
    has_configured_floors,
)
from custom_components.latter.protocol_specs import DEVICE_PREF_SPEC_MAP
from custom_components.latter.sensor import _PRESENCE_UNRECORDED_ATTRS
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.studio.settings_cleaners import clean_device_settings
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
)


async def test_sensor_fusion_modes_and_voice_follows_me_invariant(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify honest 'weighted' / boolean fusion modes, targeted sensor listeners, and Voice Follows Me roaming sync."""
    await seed_ble_proxies(hass)
    ent_reg = er.async_get(hass)
    register_entity(
        hass,
        "binary_sensor.kitchen_pir",
        platform="zwave_js",
        config_entry_id="zwave_entry",
        area_id="kitchen",
        original_device_class="motion",
    )
    hass.states.async_set(
        "binary_sensor.kitchen_pir",
        "off",
        {"device_class": "motion", "friendly_name": "Kitchen PIR"},
    )
    hass.states.async_set("sensor.unrelated_power", "120", {})

    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        stationary=0,
        sync_device_area=True,
        extra_device_data={"area_follow_dwell_s": 0},
    )
    fabric = get_ble_fabric(hass)
    dev_reg = dr.async_get(hass)

    # Configure weighted fusion on kitchen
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

    # Unrelated sensor state change MUST NOT trigger fusion listener
    occ_events.clear()
    hass.states.async_set("sensor.unrelated_power", "240", {})
    await hass.async_block_till_done()
    assert occ_events == []

    # Tracked PIR sensor turning on triggers fusion listener & raises weighted confidence
    hass.states.async_set(
        "binary_sensor.kitchen_pir",
        "on",
        {"device_class": "motion", "friendly_name": "Kitchen PIR"},
    )
    await hass.async_block_till_done()
    assert len(occ_events) >= 1
    occ_w = fabric.get_area_occupancy("kitchen")
    assert occ_w["fusion_mode"] == "weighted"
    assert occ_w["sensor_occupied"] is True

    # Test any_or, ble_only, ble_and_sensor, sensor_only modes
    for mode, expected_occ in (
        ("any_or", True),
        ("ble_only", False),
        ("ble_and_sensor", False),
        ("sensor_only", True),
    ):
        get_global_config(hass)[CONF_AREA_FUSION_CONFIG]["kitchen"]["mode"] = mode
        res = fabric.get_area_occupancy("kitchen")
        assert res["fusion_mode"] == mode
        assert res["is_occupied"] is expected_occ

    # ble_and_sensor fails closed when physical sensor is unavailable or unknown, even with BLE present
    assert coord.presence.ble_tracker is not None
    t_ble = time.monotonic()
    for step in range(3):
        coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:22", -48, t_ble + step * 0.2, "Kitchen Proxy"
        )
    assert coord.presence.ble_tracker.current_area_id == "kitchen"
    assert fabric.get_area_occupancy("kitchen")["is_occupied"] is True
    for bad_st in ("unavailable", "unknown"):
        hass.states.async_set(
            "binary_sensor.kitchen_pir",
            bad_st,
            {"device_class": "motion", "friendly_name": "Kitchen PIR"},
        )
        occ_closed = fabric.get_area_occupancy("kitchen")
        assert occ_closed["is_occupied"] is False
        assert occ_closed["confidence_pct"] == 0
        assert "binary_sensor.kitchen_pir" in occ_closed["unavailable_sensors"]

    # Area occupancy entity uses HA native `binary_sensor.latter_system_<area>_occupancy` and never self-feeds back into fusion
    kitchen_occ_eid = "binary_sensor.latter_system_kitchen_occupancy"
    assert hass.states.get(kitchen_occ_eid) is not None
    assert hass.states.get("binary_sensor.kitchen_ble_occupancy") is None
    if ent_reg.async_get(kitchen_occ_eid) is not None:
        ent_reg.async_update_entity(kitchen_occ_eid, area_id="kitchen")
    else:
        register_entity(
            hass,
            kitchen_occ_eid,
            platform=DOMAIN,
            config_entry=entry,
            area_id="kitchen",
            unique_id="latter_area_occupancy_kitchen",
            original_device_class="occupancy",
        )
    hass.states.async_set(
        kitchen_occ_eid,
        "on",
        {"device_class": "occupancy"},
    )
    get_global_config(hass)[CONF_AREA_FUSION_CONFIG]["kitchen"] = {
        "mode": "any_or",
        "threshold_pct": 50,
        "sensors": [kitchen_occ_eid],
    }
    fabric._invalidate_caches()
    coord.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:11", -35, t_ble + 20.0, "Living Room Proxy"
    )
    coord.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:11", -35, t_ble + 20.3, "Living Room Proxy"
    )
    coord.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:11", -35, t_ble + 20.6, "Living Room Proxy"
    )
    assert coord.presence.ble_tracker.current_area_id == "living_room"
    assert fabric.get_area_occupancy("kitchen")["sensor_occupied"] is False

    # BLE distance sensor is disabled by default (Gold `entity-disabled-by-default`) and uses canonical meters (`m`, `distance_m`)
    dist_entry = ent_reg.async_get("sensor.pocket_assistant_ble_distance")
    assert dist_entry is not None
    assert dist_entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get("sensor.pocket_assistant_ble_distance") is None
    from custom_components.latter.sensor import LatterBleDistanceSensor

    dist_sensor = LatterBleDistanceSensor(coord)
    dist_attrs = dist_sensor.extra_state_attributes
    assert "distance_m" in dist_attrs
    assert "distance_ft" not in dist_attrs

    summary_rows = get_all_areas_presence_summary(hass)
    assert any(r["area_id"] == "kitchen" for r in summary_rows)

    # Voice Follows Me: Roaming device (stationary == 0) updates its own bound ESPHome device area_id on explicit pick
    coord.async_set_active_area("kitchen", sync_device_registry=True)
    await hass.async_block_till_done()
    esp_dev = dev_reg.async_get(coord.esphome_device_id)
    assert esp_dev is not None
    assert esp_dev.area_id == "kitchen"

    # Away timeout MUST NOT clear ESPHome device area_id
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    tracker.check_away_timeout(time.monotonic() + AWAY_TIMEOUT_SECONDS + 30.0)
    assert tracker.is_away is True
    esp_dev = dev_reg.async_get(coord.esphome_device_id)
    assert esp_dev is not None and esp_dev.area_id == "kitchen"

    unsub()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_stationary_device_never_mutates_esphome_device_area(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify stationary devices (stationary == 1) never mutate their bound ESPHome device area_id."""
    await seed_ble_proxies(hass)
    entry_s, _sys_s, coord_s = await setup_latter_hub(
        hass,
        stationary=1,
        sync_device_area=True,
    )
    dev_reg = dr.async_get(hass)
    esp_stat = dev_reg.async_get(coord_s.esphome_device_id)
    assert esp_stat is not None and esp_stat.area_id == "living_room"
    coord_s.async_set_active_area("kitchen", sync_device_registry=True)
    await hass.async_block_till_done()
    esp_stat = dev_reg.async_get(coord_s.esphome_device_id)
    assert esp_stat is not None and esp_stat.area_id == "living_room"
    assert await hass.config_entries.async_unload(entry_s.entry_id) is True


async def test_static_assigned_area_startup_healing_live_reassignment_and_two_way_sync(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify D-032 static Area startup healing, live HA Device Registry reassignment, and Studio two-way sync."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    ensure_area(hass, "Garage", area_id="garage", floor_id=f1.floor_id)
    ensure_area(hass, "Living Area", area_id="living_room", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)

    # ESPHome Device was reassigned in HA from Garage -> Living Area while Latter still held Garage in subentry & runtime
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
                    CONF_SYNC_DEVICE_AREA: False,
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

    # 1) Startup heals active_area_id, CONF_DEFAULT_AREA, child Latter device, and Current Area from esp_dev.area_id
    ent_reg = er.async_get(hass)
    desk_area_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_desk_current_area")
    assert desk_area_eid is not None
    assert coord.presence.active_area_id == "living_room"
    assert coord.get_opt(CONF_DEFAULT_AREA) == "living_room"
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert child_now is not None and child_now.area_id == "living_room"
    active_entry = resolve_active_area_entry(coord)
    assert active_entry is not None and active_entry.id == "living_room"
    assert hass.states.get(desk_area_eid).state == "Living Area"

    # Non-battery panel hides battery-only ble_beacon_mode preference
    assert (
        coordinator_supports_pref(coord, DEVICE_PREF_SPEC_MAP["ble_beacon_mode"])
        is False
    )

    # 2) Live HA Device Registry reassignment on ESPHome Device updates active Area + child Latter device immediately
    dev_reg.async_update_device(esp_dev.id, area_id="kitchen")
    await flush_debouncers(hass)
    assert coord.presence.active_area_id == "kitchen"
    assert coord.get_opt(CONF_DEFAULT_AREA) == "kitchen"
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert child_now is not None and child_now.area_id == "kitchen"
    assert hass.states.get(desk_area_eid).state == "Kitchen"

    # Reassigning child Latter Device in HA mirrors back to parent ESPHome Device and active Area
    dev_reg.async_update_device(child_latter_dev.id, area_id="garage")
    await flush_debouncers(hass)
    esp_now = dev_reg.async_get(esp_dev.id)
    assert esp_now is not None and esp_now.area_id == "garage"
    assert coord.presence.active_area_id == "garage"
    assert coord.get_opt(CONF_DEFAULT_AREA) == "garage"

    # Unrelated Device Registry update (e.g., rename without area_id change) leaves active Area intact
    dev_reg.async_update_device(esp_dev.id, name_by_user="Desk Assistant Pro")
    await flush_debouncers(hass)
    assert coord.presence.active_area_id == "garage"

    # 3) Two-way Studio Static Assigned Area update & clearing (Unassigned)
    cleaned_assign = clean_device_settings(
        {"default_area": "living_room"}, coord.device_data
    )
    coord.update_device_config({**coord.device_data, **cleaned_assign})
    await coord.async_apply_options()
    await flush_debouncers(hass)
    esp_now = dev_reg.async_get(esp_dev.id)
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert esp_now is not None and esp_now.area_id == "living_room"
    assert child_now is not None and child_now.area_id == "living_room"
    assert coord.presence.active_area_id == "living_room"
    assert hass.states.get(desk_area_eid).state == "Living Area"

    studio_state = build_studio_state_payload(hass, coord)
    dev_row = next(
        d for d in studio_state["system_devices"] if d["subentry_id"] == "sub_desk"
    )
    assert dev_row["has_assigned_area"] is True
    assert dev_row["area_label"] == "Living Area"
    assert studio_state["config"]["default_area"] == "living_room"

    cleaned_clear = clean_device_settings({"default_area": ""}, coord.device_data)
    coord.update_device_config({**coord.device_data, **cleaned_clear})
    await coord.async_apply_options()
    await flush_debouncers(hass)
    esp_now = dev_reg.async_get(esp_dev.id)
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert esp_now is not None and esp_now.area_id is None
    assert child_now is not None and child_now.area_id is None
    assert coord.presence.active_area_id is None
    assert hass.states.get(desk_area_eid).state == "Unassigned"

    # 4) Switching Static -> BLE Roaming auto-enables ble_auto_switch; switching back pins current active Area
    cleaned_roam = clean_device_settings(
        {"ble_beacon_enabled": True}, coord.device_data
    )
    assert cleaned_roam["ble_auto_switch"] is True
    coord.update_device_config({**coord.device_data, **cleaned_roam})
    await coord.async_apply_options()
    coord.async_set_active_area("kitchen", sync_device_registry=False)
    assert coord.presence.active_area_id == "kitchen"

    cleaned_pin = clean_device_settings(
        {"ble_beacon_enabled": False}, coord.device_data
    )
    coord.update_device_config({**coord.device_data, **cleaned_pin})
    await coord.async_apply_options()
    await hass.async_block_till_done()
    esp_now = dev_reg.async_get(esp_dev.id)
    child_now = dev_reg.async_get(child_latter_dev.id)
    assert coord.get_opt(CONF_DEFAULT_AREA) == "kitchen"
    assert esp_now is not None and esp_now.area_id == "kitchen"
    assert child_now is not None and child_now.area_id == "kitchen"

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

    # Seed `private_ble_device` entity with initial RPA
    rpa_1 = "54:AA:11:22:33:01"
    rpa_2 = "67:BB:44:55:66:02"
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

    # 1) Initial RPA subscribed in O(1)
    assert rpa_1 in fabric._adv_unsubs
    assert phone_tracker.matched_ble_addresses == [rpa_1]

    # 2) Rotate RPA via state_changed -> updates in 0 ms and evicts stale rpa_1 from _adv_unsubs!
    hass.states.async_set(
        "device_tracker.phone_ble",
        "home",
        {"current_address": rpa_2, "friendly_name": "Alex iPhone BLE"},
    )
    await hass.async_block_till_done()
    assert rpa_2 in fabric._adv_unsubs
    assert rpa_1 not in fabric._adv_unsubs
    assert phone_tracker.matched_ble_addresses == [rpa_2]

    # 3) Connectable BLE advertisement (`connectable=True`, empty mfg_data) on rpa_2 matches passively!
    t0 = time.monotonic()
    conn_adv = make_ibeacon_service_info(
        "",
        rssi=-54,
        source="AA:BB:CC:00:00:11",
        obs_time=t0,
        address=rpa_2,
        connectable=True,
        tx_power_1m=-10,
    )
    inject_ble_adv(hass, conn_adv)
    assert phone_tracker.current_area_id == "living_room"
    # tx_power = -10 dBm -> 1m ref power = -10 - 59 = -69.0 dBm
    assert phone_tracker.detected_ref_power_dbm == -69.0

    # 4) Eddystone-UID (`0000feaa-0000-1000-8000-00805f9b34fb`) frame matching & 0m->1m ref power (-18 - 41 = -59 dBm)
    eddy_payload = bytes([0x00, (-18) & 0xFF]) + bytes.fromhex(eddystone_uid_hex) + b"\x00\x00"
    eddy_adv = make_ibeacon_service_info(
        "",
        rssi=-57,
        source="AA:BB:CC:00:00:22",
        obs_time=t0 + 0.2,
        address="7C:DD:EE:FF:00:99",
        connectable=False,
        service_data={"0000feaa-0000-1000-8000-00805f9b34fb": eddy_payload},
        service_uuids=["0000feaa-0000-1000-8000-00805f9b34fb"],
    )
    inject_ble_adv(hass, eddy_adv)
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

    # 1) Create Areas WITHOUT any floor_id and keep FloorRegistry empty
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

    # Zero Floors -> zero `current_floor` entity bloat!
    ent_reg = er.async_get(hass)
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_pocket_current_area") is not None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_pocket_current_floor") is None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_watch_current_floor") is None
    assert (
        ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor")
        is None
    )

    # 2) Dynamically create Floors in FloorRegistry & map Areas -> floor sensors auto-create live!
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    f2 = ensure_floor(hass, "Upper Level", floor_id="floor_2", level=2)
    area_reg.async_update("living_room", floor_id=f1.floor_id)
    area_reg.async_update("bedroom", floor_id=f2.floor_id)
    await hass.async_block_till_done()

    assert has_configured_floors(hass) is True
    pocket_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_pocket_current_floor")
    watch_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, "sub_watch_current_floor")
    person_floor_eid = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor"
    )
    assert pocket_floor_eid is not None
    assert watch_floor_eid is not None
    assert person_floor_eid is not None
    pocket_floor = hass.states.get(pocket_floor_eid)
    watch_floor = hass.states.get(watch_floor_eid)
    person_floor = hass.states.get(person_floor_eid)
    assert pocket_floor is not None and pocket_floor.state == "Ground Level"
    assert pocket_floor.attributes["floor_id"] == f1.floor_id
    assert watch_floor is not None and watch_floor.state == "Unassigned"
    assert person_floor is not None and person_floor.state == "Ground Level"

    # 3) Move watch to Upstairs `bedroom` via BLE -> watch & person floor sensors update to `Upper Level`!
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
    assert watch_dt is not None
    assert watch_dt.attributes["floor_id"] == f2.floor_id
    assert watch_dt.attributes["floor_name"] == "Upper Level"

    # 4) BLE away while Wi-Fi online -> display stays Home/Unassigned; BLE tag & radio-offline display report Away
    pocket_coord = entry.runtime_data.coordinators["sub_pocket"]
    pocket_coord.prefs.apply_device_telemetry({"link": {"state": "ok"}, "ble_active": True})
    assert pocket_coord.presence.ble_tracker is not None
    pocket_coord.presence.ble_tracker.check_away_timeout(t0 + AWAY_TIMEOUT_SECONDS + 30.0)
    watch_coord.presence.ble_tracker.check_away_timeout(t0 + AWAY_TIMEOUT_SECONDS + 30.0)
    await flush_debouncers(hass)

    from tests.helpers import set_esphome_available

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
    from tests.helpers.ble_and_ws import call_ws, make_ws_connection

    await seed_ble_proxies(hass)
    ensure_area(hass, "Pantry", area_id="pantry")
    ent_reg = er.async_get(hass)

    # Pantry has NO BLE proxy and NO BLE signature — only a physical motion sensor + an untyped opt-in binary_sensor
    register_entity(
        hass,
        "binary_sensor.pantry_pir",
        platform="zigbee",
        area_id="pantry",
        original_device_class="motion",
    )
    hass.states.async_set(
        "binary_sensor.pantry_pir",
        "off",
        {"device_class": "motion", "friendly_name": "Pantry PIR"},
    )
    register_entity(
        hass,
        "binary_sensor.pantry_pressure_mat",
        platform="esphome",
        area_id="pantry",
    )
    hass.states.async_set(
        "binary_sensor.pantry_pressure_mat",
        "on",
        {"friendly_name": "Pantry Pressure Mat"},
    )
    # Diagnostic untyped binary_sensor and connectivity sensor must NOT appear in opt-in choices
    diag_reg = register_entity(
        hass, "binary_sensor.pantry_diag", platform="esphome", area_id="pantry"
    )
    ent_reg.async_update_entity(
        diag_reg.entity_id, entity_category=EntityCategory.DIAGNOSTIC
    )
    hass.states.async_set("binary_sensor.pantry_diag", "on", {})
    register_entity(
        hass,
        "binary_sensor.pantry_online",
        platform="esphome",
        area_id="pantry",
        original_device_class="connectivity",
    )
    hass.states.async_set(
        "binary_sensor.pantry_online", "on", {"device_class": "connectivity"}
    )

    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    assert "pantry" in get_sensor_presence_area_ids(hass)

    # 1) HA entities exist immediately for sensor-only Pantry (no BLE proxy required)
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy") is not None
    assert hass.states.get("sensor.latter_system_pantry_occupants") is not None
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy").state == "off"

    # 2) Untyped binary_sensor is NOT auto-counted, but appears in fusion choices
    occ_on, _off, mot_on, _door, auto_avail = discover_area_fusion_sensors(
        hass, "pantry"
    )
    assert occ_on == [] and mot_on == []
    assert [c["entity_id"] for c in auto_avail] == ["binary_sensor.pantry_pir"]

    choices = area_fusion_sensor_choices(hass, "pantry")
    by_id = {c["entity_id"]: c for c in choices}
    assert "binary_sensor.pantry_pir" in by_id
    assert "binary_sensor.pantry_pressure_mat" in by_id
    assert "opt_in_only" not in by_id["binary_sensor.pantry_pressure_mat"]
    assert "binary_sensor.pantry_diag" not in by_id
    assert "binary_sensor.pantry_online" not in by_id

    rows = get_all_areas_presence_summary(hass)
    pantry_row = next(r for r in rows if r["area_id"] == "pantry")
    assert pantry_row["has_ble_proxy"] is False
    assert any(
        c["entity_id"] == "binary_sensor.pantry_pressure_mat"
        and "opt_in_only" not in c
        for c in pantry_row["fusion_sensor_choices"]
    )

    # 3) Explicitly opt into the untyped pressure mat in sensor_only mode via Studio WS command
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
    assert occ["fusion_mode"] == "sensor_only"
    assert occ["is_occupied"] is True
    assert occ["confidence_pct"] > 0
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy").state == "on"

    # Turning off the opt-in sensor clears occupancy in sensor_only mode
    hass.states.async_set(
        "binary_sensor.pantry_pressure_mat",
        "off",
        {"friendly_name": "Pantry Pressure Mat"},
    )
    await hass.async_block_till_done()
    occ_off = fabric.get_area_occupancy("pantry")
    assert occ_off["is_occupied"] is False
    assert occ_off["confidence_pct"] == 0
    assert hass.states.get("binary_sensor.latter_system_pantry_occupancy").state == "off"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_sync_ble_tracker_target_change_clears_matched_addresses() -> None:
    """Reconfiguring a BLE target address or UUID clears old matched addresses so ghost MACs cannot match."""
    from custom_components.latter.coordinator.ble_presence import sync_ble_tracker

    old_tracker = MagicMock()
    old_tracker.beacon_uuid = "E2C56DB5-DFFB-48D2-B060-D0F5A71096E1"
    old_tracker.target_address = "11:22:33:44:55:66"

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
    assert len(created_kwargs) == 1
    assert created_kwargs[0]["initial_matched_addresses"] == []
    assert created_kwargs[0]["target_address"] == "AA:BB:CC:DD:EE:FF"


def test_ble_fabric_stop_invalidates_fusion_index_and_distance_unrecorded_attrs() -> None:
    """`_async_stop_fabric` clears `fusion_index` and diagnostic BLE distance sensors exclude churn attrs."""
    from homeassistant.const import EntityCategory

    from custom_components.latter.hub_registry import DOMAIN_DATA_KEY, LatterDomainData
    from custom_components.latter.presence.ble_fabric import LatterBleFabric
    from custom_components.latter.sensor import (
        _PRESENCE_UNRECORDED_ATTRS,
        LatterBleDistanceSensor,
        LatterPersonBleDistanceSensor,
    )

    domain_data = LatterDomainData()
    domain_data.fusion_index["living_room"] = ["binary_sensor.motion"]
    fake_hass = SimpleNamespace(data={DOMAIN_DATA_KEY: domain_data})
    fabric = LatterBleFabric(fake_hass)  # type: ignore[arg-type]
    fabric._async_stop_fabric()
    assert domain_data.fusion_index == {}

    fake_dev_coord = SimpleNamespace(subentry_id="sub_1")
    fake_person_hass = SimpleNamespace(states=SimpleNamespace(get=lambda _eid: None))
    instances = (
        LatterBleDistanceSensor(fake_dev_coord),  # type: ignore[arg-type]
        LatterPersonBleDistanceSensor(fake_person_hass, "person.alex"),  # type: ignore[arg-type]
    )
    for ent in instances:
        assert ent.entity_category == EntityCategory.DIAGNOSTIC
        assert ent.entity_registry_enabled_default is False
        assert _PRESENCE_UNRECORDED_ATTRS.issubset(type(ent)._unrecorded_attributes)


async def test_own_occupancy_exclusion_and_ble_and_sensor_fail_closed(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify self-feedback rejection on binary_sensor.<area>_occupancy and fail-closed ble_and_sensor."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ent_reg = er.async_get(hass)
    fabric = get_ble_fabric(hass)

    # 1. Self-feedback exclusion: binary_sensor.latter_system_living_room_occupancy exists and is NEVER discovered or accepted as physical input
    own_occ_eid = "binary_sensor.latter_system_living_room_occupancy"
    assert hass.states.get(own_occ_eid) is not None
    assert ent_reg.async_get(own_occ_eid) is not None
    ent_reg.async_update_entity(own_occ_eid, area_id="living_room")

    # Even if forced "on" in state machine and explicitly listed in fusion config, own sensor is ignored
    hass.states.async_set(
        own_occ_eid,
        "on",
        {"device_class": "occupancy", "friendly_name": "Living Room Occupancy"},
    )
    occ_on, occ_off, motion_on, _door, avail = discover_area_fusion_sensors(
        hass, "living_room", [own_occ_eid]
    )
    assert own_occ_eid not in occ_on
    assert own_occ_eid not in occ_off
    assert own_occ_eid not in motion_on
    assert own_occ_eid not in avail

    # When BLE leaves living_room -> kitchen, living_room clears cleanly with zero self-latch!
    assert coord.presence.ble_tracker is not None
    coord.presence.ble_tracker.current_area_id = "kitchen"
    coord.presence.ble_tracker.is_away = False
    fabric.notify_occupancy_listeners()
    await hass.async_block_till_done()
    assert hass.states.get(own_occ_eid).state == "off"

    # 2. Fail-closed fusion: ble_and_sensor fails closed when configured physical sensor is unavailable or unknown
    mmwave_eid = "binary_sensor.living_room_mmwave"
    register_entity(
        hass,
        mmwave_eid,
        platform="esphome",
        config_entry_id="esp_entry_pocket_assistant",
        area_id="living_room",
        original_device_class="occupancy",
    )
    get_global_config(hass)[CONF_AREA_FUSION_CONFIG] = {
        "living_room": {
            "mode": "ble_and_sensor",
            "sensors": [mmwave_eid],
            "threshold_pct": 50,
        }
    }
    coord.presence.ble_tracker.current_area_id = "living_room"
    coord.presence.ble_tracker.is_away = False

    # Physical sensor ON + BLE present -> occupied
    hass.states.async_set(
        mmwave_eid,
        "on",
        {"device_class": "occupancy", "friendly_name": "Living mmWave"},
    )
    fabric.notify_occupancy_listeners()
    res_on = evaluate_area_sensor_fusion(
        hass, "living_room", ble_present=True, best_rssi=-62
    )
    assert res_on["is_occupied"] is True
    assert res_on["confidence_pct"] > 0
    assert res_on["unavailable_sensors"] == []

    # Physical sensor UNAVAILABLE or UNKNOWN -> MUST fail closed (is_occupied=False, confidence_pct=0)!
    for degraded_state in ("unavailable", "unknown"):
        hass.states.async_set(
            mmwave_eid,
            degraded_state,
            {"device_class": "occupancy", "friendly_name": "Living mmWave"},
        )
        fabric.notify_occupancy_listeners()
        await hass.async_block_till_done()
        res_deg = evaluate_area_sensor_fusion(
            hass, "living_room", ble_present=True, best_rssi=-62
        )
        assert res_deg["is_occupied"] is False
        assert res_deg["confidence_pct"] == 0
        assert mmwave_eid in res_deg["unavailable_sensors"]
        summary_map = {
            row["area_id"]: row for row in get_all_areas_presence_summary(hass)
        }
        assert summary_map["living_room"]["is_occupied"] is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ble_away_wifi_online_stays_home_unassigned_and_media_handoff_dwells(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Wi-Fi-online display with BLE away stays Home/Unassigned; BLE media handoff dwells."""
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
    assert coord.is_device_away() is False
    area_name, attrs = coord.get_current_area_and_distance()
    assert area_name == "Unassigned"
    assert attrs["is_home"] is True

    # Reset BLE away
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.is_away = False

    # 2. BLE-driven media handoff dwells while playing on external speaker
    ensure_area(hass, "Kitchen", area_id="kitchen")
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_w6")
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    kitchen_dev = dev_reg.async_get_or_create(
        config_entry_id=ma_entry.entry_id,
        identifiers={("music_assistant", "kitchen_spk")},
        name="Kitchen Speaker",
    )
    dev_reg.async_update_device(kitchen_dev.id, area_id="kitchen")
    ent_reg.async_get_or_create(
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
    coord.media.async_set_active_speaker(
        "media_player.office_speaker", transfer_queue=False
    )
    assert coord.media.active_speaker == "media_player.office_speaker"

    coord.async_set_active_area("kitchen", sync_device_registry=True, ble_driven=True)
    # Must NOT immediately hijack playing speaker before dwell completes
    assert coord.media.active_speaker == "media_player.office_speaker"
    assert coord.presence._unsub_media_handoff_dwell is not None

    # Returning to office cancels pending handoff dwell
    coord.async_set_active_area("living_room", sync_device_registry=True, ble_driven=True)
    assert coord.media.active_speaker == "media_player.office_speaker"
    assert coord.presence._unsub_media_handoff_dwell is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_person_multi_device_carry_priority_and_area_deduplication(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify USB-docked handheld + carried phone never ping-pong Person Area or double-attribute Person occupancy."""
    await prepare_latter_dependencies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    ensure_area(hass, "Living Room", area_id="living_room", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)
    ensure_area(hass, "Bedroom", area_id="bedroom", floor_id=f1.floor_id)
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room"),
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
            ("bed_proxy", "aa:bb:cc:00:00:33", "Bedroom Proxy", "bedroom"),
        ],
    )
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
    pocket = coords["sub_pocket"]
    phone = coords["sub_phone"]
    work_phone = coords["sub_work_phone"]
    assert pocket.is_usb_docked is True
    assert pocket.person_carry_rank == 1
    assert phone.person_carry_rank == 4
    assert work_phone.person_carry_rank == 4

    t0 = time.monotonic()
    # Phone is in Kitchen; USB-docked Pocket Assistant advertises AFTER Phone from Bedroom
    assert phone.presence.ble_tracker is not None and pocket.presence.ble_tracker is not None
    phone.presence.ble_tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -55, t0, "Kitchen Proxy")
    pocket.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:33", -50, t0 + 0.4, "Bedroom Proxy"
    )

    p_area, p_attrs = resolve_person_area_and_distance(hass, "person.alex")
    assert p_area == "Kitchen"
    assert p_attrs["source_device"] == "alex_phone"

    # Bedroom still tracks the physical Pocket Assistant, but does NOT ghost-report Alex as a person there!
    fabric = get_ble_fabric(hass)
    bed_occ = fabric.get_area_occupancy("bedroom")
    kit_occ = fabric.get_area_occupancy("kitchen")
    assert bed_occ["occupied_by"] == ["pocket_assistant"]
    assert bed_occ["persons"] == []
    assert bed_occ["occupant_names"] == ["Pocket Assistant"]
    assert kit_occ["occupied_by"] == ["alex_phone"]
    assert kit_occ["persons"] == ["person.alex"]
    assert kit_occ["occupant_names"] == ["Alex"]

    # Equal-rank phones: Work Phone switches into Living Room AFTER Phone settled in Kitchen.
    # Even when Phone continues emitting 1 Hz packets in Kitchen, Person stays locked to Living Room (no ping-pong)!
    assert work_phone.presence.ble_tracker is not None
    work_phone.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:11", -56, t0 + 2.0, "Living Room Proxy"
    )
    phone.presence.ble_tracker.ingest_proxy_observation(
        "AA:BB:CC:00:00:22", -55, t0 + 2.5, "Kitchen Proxy"
    )
    p_area2, p_attrs2 = resolve_person_area_and_distance(hass, "person.alex")
    assert p_area2 == "Living Room"
    assert p_attrs2["source_device"] == "alex_work_phone"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_partial_calibration_signature_fairness_multi_spot_and_dynamic_area_entities(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify anchored signature fairness, multi-spot profiles (up to 6), and zero-reload Area occupancy creation."""
    await seed_ble_proxies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    # Guest Bath exists in HA Area Registry at startup with NO proxy and NO signature
    ensure_area(hass, "Guest Bath", area_id="guest_bath", floor_id=f1.floor_id)

    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=0)
    tracker = coord.presence.ble_tracker
    assert tracker is not None

    # Before signature capture, Guest Bath has no dynamic Area occupancy/occupants entities
    assert hass.states.get("binary_sensor.latter_system_guest_bath_occupancy") is None
    assert hass.states.get("sensor.latter_system_guest_bath_occupants") is None

    # Stand in Guest Bath (`-68 LR, -66 Kit, -74 Bed`) and capture Spot 1 via Studio WS
    t0 = time.monotonic()
    for step in range(4):
        ts = t0 + step * 0.3
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -68, ts, "Living Room Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -66, ts + 0.05, "Kitchen Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", -74, ts + 0.10, "Bedroom Proxy")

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

    # Dynamic Area occupancy & occupants entities are created immediately without reload!
    assert hass.states.get("binary_sensor.latter_system_guest_bath_occupancy") is not None
    assert hass.states.get("sensor.latter_system_guest_bath_occupants") is not None

    # Partial calibration fairness: walking into uncalibrated Kitchen (`-64 dBm` from Kitchen proxy,
    # weak LR/Bed) over ~4 s MUST resolve to Kitchen (distance), NOT get stolen by Guest Bath's signature!
    tracker._last_switch_monotonic = t0 - 20.0
    t_kit = t0 + 5.0
    for step in range(10):
        ts = t_kit + step * 0.4
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -79, ts, "Living Room Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -64, ts + 0.05, "Kitchen Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", -85, ts + 0.10, "Bedroom Proxy")
    assert tracker.current_area_id == "kitchen"
    assert tracker.match_method == "distance"

    # Multi-spot capture: capture Spot 2 (turned 180 deg in Guest Bath -> LR `-74`, Kit `-62`, Bed `-70`)
    t_spot2 = t_kit + 18.0
    tracker._scanner_states.clear()
    for step in range(4):
        ts = t_spot2 + step * 0.3
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -74, ts, "Living Room Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -62, ts + 0.05, "Kitchen Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", -70, ts + 0.10, "Bedroom Proxy")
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
    assert sig_row["spot_count"] == 2
    assert sig_row["max_spots"] == MAX_SIGNATURE_SPOTS

    # Both Spot 1 and Spot 2 match Guest Bath via signature!
    tracker._last_switch_monotonic = t_spot2 - 20.0
    t_match1 = t_spot2 + 18.0
    tracker._scanner_states.clear()
    for step in range(4):
        ts = t_match1 + step * 0.3
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -68, ts, "Living Room Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -66, ts + 0.05, "Kitchen Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", -74, ts + 0.10, "Bedroom Proxy")
    assert tracker.current_area_id == "guest_bath"
    assert tracker.match_method == "signature"

    # Cap at MAX_SIGNATURE_SPOTS (6) and support explicit `mode="replace"`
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
    sig_capped = next(s for s in get_area_signatures_summary(hass) if s["area_id"] == "guest_bath")
    assert sig_capped["spot_count"] == MAX_SIGNATURE_SPOTS

    await call_ws(
        hass,
        conn,
        20,
        "latter/system/command",
        command="capture_ble_area_signature",
        payload={
            "area_id": "guest_bath",
            "survey_subentry_id": coord.subentry_id,
            "mode": "replace",
        },
        studio_rev=STUDIO_REV,
    )
    sig_replaced = next(
        s for s in get_area_signatures_summary(hass) if s["area_id"] == "guest_bath"
    )
    assert sig_replaced["spot_count"] == 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_dump_ble_diagnostics_per_device_overrides_and_unrecorded_timestamps(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `latter.dump_ble_diagnostics`, per-Device BLE overrides, and D-087 unrecorded timestamps."""
    await seed_ble_proxies(hass)
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        stationary=0,
        extra_device_data={CONF_ASSIGNED_PERSON: "person.alex"},
    )
    tracker = coord.presence.ble_tracker
    assert tracker is not None

    # Save per-device BLE overrides via Studio WS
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
    assert coord.presence.ble_device_attenuation == 3.1
    assert coord.presence.ble_attenuation == 3.1
    assert coord.presence.ble_device_max_radius_m == 8.5
    assert coord.presence.ble_max_radius_m == 8.5
    assert coord.presence.ble_device_away_timeout_s == 420
    assert coord.presence.ble_away_timeout_s == 420

    # Feed live observations so packet_rate_hz, last_seen, and area_last_seen populate
    t0 = time.monotonic()
    for step in range(4):
        tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:11", -57, t0 + step * 0.5, "Living Room Proxy"
        )
    assert tracker.last_seen_iso != ""
    assert tracker.area_last_seen_iso != ""

    # D-087 Pi safety: `last_seen` & `area_last_seen` must be unrecorded attributes
    assert "last_seen" in _PRESENCE_UNRECORDED_ATTRS
    assert "area_last_seen" in _PRESENCE_UNRECORDED_ATTRS
    assert "last_seen" in LatterBleDeviceTracker._unrecorded_attributes
    assert "area_last_seen" in LatterBleDeviceTracker._unrecorded_attributes

    # Call `latter.dump_ble_diagnostics` unfiltered
    resp = await hass.services.async_call(
        DOMAIN,
        SERVICE_DUMP_BLE_DIAGNOSTICS,
        {},
        blocking=True,
        return_response=True,
    )
    assert isinstance(resp, dict)
    assert resp["generated_at"]
    assert len(resp["scanners"]) == 3
    dev_diag = resp["devices"][coord.device_slug]
    assert dev_diag["area_id"] == "living_room"
    assert dev_diag["attenuation"] == 3.1
    assert dev_diag["max_radius_m"] == 8.5
    assert dev_diag["away_timeout_s"] == 420
    assert dev_diag["last_seen"] == tracker.last_seen_iso
    assert dev_diag["area_last_seen"] == tracker.area_last_seen_iso
    lr_scan = next(s for s in dev_diag["scanners"] if s["scanner_source"] == "AA:BB:CC:00:00:11")
    assert lr_scan["packet_count"] >= 4
    assert lr_scan["packet_rate_hz"] is not None and lr_scan["packet_rate_hz"] > 0.0
    assert resp["persons"]["person.alex"]["area_id"] == "living_room"

    # Filtered call targeting specific slug
    filtered = await hass.services.async_call(
        DOMAIN,
        SERVICE_DUMP_BLE_DIAGNOSTICS,
        {"target_device": coord.device_slug, "include_untracked_scanners": False},
        blocking=True,
        return_response=True,
    )
    assert list(filtered["devices"].keys()) == [coord.device_slug]

    # Clearing overrides (`None`) returns cleanly to System defaults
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
    assert coord.presence.ble_attenuation == 2.2
    assert coord.presence.ble_max_radius_m == 12.0
    assert coord.presence.ble_away_timeout_s == 180

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_device_tracker_no_force_update_and_area_index_ignores_non_control_domains(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify LatterBleDeviceTracker disables force_update, dedupes no-op updates, and AreaStateIndex ignores device_tracker."""
    from unittest.mock import patch

    from custom_components.latter.hub_registry import get_area_state_index

    ensure_area(hass, "Garage", area_id="garage")
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        with_device=True,
        extra_device_data={"default_area": "garage"},
    )
    coord.async_set_active_area("garage", sync_device_registry=False)
    await hass.async_block_till_done()

    # 1) LatterBleDeviceTracker keeps TrackerEntity.force_update -> False and skips identical writes
    tracker_ent = LatterBleDeviceTracker(coord)
    tracker_ent.hass = hass
    assert not tracker_ent.force_update
    write_calls: list[int] = []
    with patch.object(tracker_ent, "async_write_ha_state", side_effect=lambda: write_calls.append(1)):
        tracker_ent._handle_coordinator_update()
        tracker_ent._handle_coordinator_update()
        tracker_ent._handle_coordinator_update()
        assert len(write_calls) == 1

        ensure_area(hass, "Kitchen", area_id="kitchen")
        coord.async_set_active_area("kitchen", sync_device_registry=False)
        tracker_ent._handle_coordinator_update()
        assert len(write_calls) == 2

    # 2) AreaStateIndex ignores device_tracker.* changes in active Area (preventing 5 Hz feedback loops),
    #    while still scheduling pushes for AREA_CONTROL_DOMAINS (e.g. light.*).
    coord.async_set_active_area("garage", sync_device_registry=False)
    ent_entry = er.async_get(hass).async_get("device_tracker.pocket_assistant")
    assert ent_entry is not None and ent_entry.device_id is not None
    dr.async_get(hass).async_update_device(ent_entry.device_id, area_id="garage")
    register_entity(
        hass,
        "light.garage_overhead",
        platform="test",
        area_id="garage",
        original_name="Garage Overhead",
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
