"""Tests for Phase 1 BLE hardening: Person arbitration, signature fairness/multi-spot, dynamic Area entities, diagnostics, and overrides."""

from __future__ import annotations

import time
from typing import Any

from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.latter.areas.registry import resolve_person_area_and_distance
from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_BLE_CATEGORY,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_NATIVE_BLE_TRACKING,
    DOMAIN,
    SERVICE_DUMP_BLE_DIAGNOSTICS,
    STUDIO_REV,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
)
from custom_components.latter.device_tracker import LatterBleDeviceTracker
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.presence.ble_math import MAX_SIGNATURE_SPOTS
from custom_components.latter.presence.ble_registry import get_area_signatures_summary
from custom_components.latter.sensor import _PRESENCE_UNRECORDED_ATTRS
from tests.helpers import (
    add_mock_entry,
    call_ws,
    ensure_area,
    ensure_floor,
    make_subentry_dict,
    make_ws_connection,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_ble_proxies,
)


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
                    CONF_NATIVE_BLE_TRACKING: True,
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
                    CONF_NATIVE_BLE_TRACKING: True,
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
                    CONF_NATIVE_BLE_TRACKING: True,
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
