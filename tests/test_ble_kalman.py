"""Tests for BLE Kalman velocity clamping, Rayleigh multipath gating, hysteresis, cross-floor scoring, and wake/sleep lifecycle."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from unittest.mock import patch

from homeassistant.setup import async_setup_component
import pytest

from custom_components.latter.areas.telemetry import build_area_telemetry_payload
from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_CATEGORY,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SYSTEM_BLE_UUID,
    DEFAULT_BLE_AWAY_TIMEOUT_S as AWAY_TIMEOUT_SECONDS,
    DEFAULT_BLE_BEACON_UUID,
    DOMAIN,
    STUDIO_REV,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
    derive_device_beacon_uuid,
)
from custom_components.latter.coordinator.runtime import (
    apply_stored_runtime,
    build_persisted_snapshot,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.presence.ble_discovery import (
    classify_ble_target_category,
    inspect_companion_ble_transmitter,
)
from custom_components.latter.presence.ble_fabric import (
    build_survey_delta_payload,
    get_ble_fabric,
)
from custom_components.latter.presence.ble_math import (
    CORROBORATION_BONUS_DB,
    CROSS_FLOOR_ATTENUATION_DB,
    RSSI_HYSTERESIS_DEADBAND_DBM,
    resolve_companion_tx_ref_power_dbm,
)
from custom_components.latter.presence.ble_registry import (
    APPLE_COMPANY_ID,
    SURVEY_RETENTION_SECONDS,
    WAKE_GAP_SECONDS,
    count_area_ble_proxies,
    get_all_scanners_diagnostic_map,
    get_area_signatures_summary,
    get_ble_proxy_area_ids,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    call_ws,
    ensure_area,
    ensure_floor,
    flush_debouncers,
    inject_ble_adv,
    make_ibeacon_service_info,
    make_subentry_dict,
    make_ws_connection,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_ble_proxies,
    seed_device_hello_manifest,
    set_esphome_available,
)


def _ingest_burst(
    tracker: Any,
    source: str,
    rssi: int,
    start_ts: float,
    count: int = 3,
    *,
    step_s: float = 0.3,
    name: str = "",
) -> None:
    """Feed `count` sequential proxy observations spaced by `step_s` seconds."""
    for step in range(count):
        tracker.ingest_proxy_observation(source, rssi, start_ts + step * step_s, name)


def _roaming_hello_manifest(
    *,
    board: str = "waveshare_s3_175c",
    w: int = 466,
    h: int = 466,
    shape: str = "circle",
    imu: int = 1,
    beacon: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a canonical roaming `device_hello` manifest payload."""
    manifest: dict[str, Any] = {
        "v": 2,
        "contract": 1,
        "board": board,
        "w": w,
        "h": h,
        "shape": shape,
        "display": 1,
        "touch": 1,
        "audio": 1,
        "mic": 1,
        "spk": 1,
        "imu": imu,
        "battery": 1,
        "stationary": 0,
        "wearable": 0,
        "beacon": beacon or {"uuid": DEFAULT_BLE_BEACON_UUID, "major": 1, "minor": 1},
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
    }
    if extra:
        manifest.update(extra)
    return manifest


@pytest.mark.parametrize(
    ("measured_power", "tx_tier", "expected_dbm"),
    [
        (-59, "ultraLow", -81.0),
        (None, "low", -75.0),
        (-59, "medium", -67.0),
        (-59, "high", -59.0),
        (-64, "ultraLow", -64.0),
    ],
)
def test_companion_tx_ref_power_compensation(
    measured_power: int | None, tx_tier: str, expected_dbm: float
) -> None:
    """Verify Companion App TX tier compensation preserves explicit custom calibrations."""
    assert resolve_companion_tx_ref_power_dbm(measured_power, tx_tier) == expected_dbm


async def test_rayleigh_multipath_spike_fast_override_gate_and_velocity_clamping(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 3-sample median, >=2 packet FAST_OVERRIDE_DB gate, and max_velocity_mps damp multipath & body fades."""
    await seed_ble_proxies(hass)
    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=0)
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    tracker.update_manifest_beacon({"uuid": tracker.beacon_uuid, "major": 1, "minor": 1})

    t0 = time.monotonic()
    _ingest_burst(tracker, "AA:BB:CC:00:00:11", -55, t0, count=3, step_s=0.4, name="Living Room Proxy")
    assert tracker.current_area_id == "living_room"

    # 1-packet deep body/channel fade (-88 dBm) damped by 3-sample median; 2nd fade clamped by velocity gate
    tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -88, t0 + 1.0, "Living Room Proxy")
    lr_state = tracker._scanner_states["AA:BB:CC:00:00:11"]
    assert lr_state.x_dbm > -57.0

    tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -88, t0 + 1.15, "Living Room Proxy")
    assert lr_state.x_dbm > -64.0

    # Single-packet multipath spike on cold bedroom scanner (-38 dBm, packet_count == 1) cannot trigger FAST_OVERRIDE_DB
    tracker.ingest_proxy_observation("AA:BB:CC:00:00:33", -38, t0 + 1.2, "Bedroom Proxy")
    assert tracker.current_area_id == "living_room"

    # Stationary baseline in kitchen (-76 dBm x 2) + single-packet channel-hop spike (-45 dBm) -> zero leakage
    _ingest_burst(tracker, "AA:BB:CC:00:00:22", -76, t0 + 1.5, count=2, step_s=0.3, name="Kitchen Proxy")
    tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -45, t0 + 2.1, "Kitchen Proxy")
    kit_state = tracker._scanner_states["AA:BB:CC:00:00:22"]
    assert abs(kit_state.x_dbm - (-76.0)) < 0.5
    assert tracker.current_area_id == "living_room"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_multi_scanner_same_area_aggregation_never_averages_down(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify two scanners in the same Area track separately, take max + corroboration bonus, and never average down."""
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room"),
            ("lr_south", "aa:bb:cc:00:00:19", "Living Room South", "living_room"),
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
            ("bed_proxy", "aa:bb:cc:00:00:33", "Bedroom Proxy", "bedroom"),
        ],
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=0)
    tracker = coord.presence.ble_tracker
    assert tracker is not None

    t0 = time.monotonic()
    tracker._last_switch_monotonic = t0 - 15.0
    for idx in range(6):
        base = t0 + idx * 0.4
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -50, base, "Living Room Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:19", -84, base + 0.15, "Living Room South")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:22", -60, base + 0.25, "Kitchen Proxy")

    assert tracker.current_area_id == "living_room"
    assert tracker.winning_rssi is not None and -52 <= tracker.winning_rssi <= -49
    assert abs(tracker._scanner_states["AA:BB:CC:00:00:11"].x_dbm - (-50.0)) < 1.5
    assert abs(tracker._scanner_states["AA:BB:CC:00:00:19"].x_dbm - (-84.0)) < 1.5

    # Corroboration bonus (+1.5 dB): South at -76 dBm (>= -82 dBm) gives -54 + 1.5 = -52.5 dBm vs Kitchen -48 (+4.5 < 5.0 dB)
    assert CORROBORATION_BONUS_DB == 1.5
    t1 = t0 + 20.0
    tracker._scanner_states.clear()
    for idx in range(3):
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -54, t1 + idx * 0.3, "Living Room Proxy")
        tracker.ingest_proxy_observation("AA:BB:CC:00:00:19", -76, t1 + idx * 0.3 + 0.1, "Living Room South")
    assert tracker.current_area_id == "living_room"
    tracker._last_switch_monotonic = t1 - 10.0
    _ingest_burst(tracker, "AA:BB:CC:00:00:22", -48, t1 + 1.2, count=3, step_s=0.3, name="Kitchen Proxy")
    assert tracker.current_area_id == "living_room"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_multi_scanner_vector_signature_trilateration_and_proxyless_area(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify multi-scanner signature capture & cross-device ref_power normalization in a proxy-less Area."""
    await seed_ble_proxies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    ensure_area(hass, "Guest Bath", area_id="guest_bath", floor_id=f1.floor_id)
    assert "guest_bath" not in get_ble_proxy_area_ids(hass)

    entry, sys_obj, coord = await setup_latter_hub(hass, with_ble_tag=True, stationary=0)
    tag_coord = sys_obj.coordinators["sub_tag"]
    assert coord.presence.ble_tracker is not None
    assert tag_coord.presence.ble_tracker is not None

    t0 = time.monotonic()
    for step in range(5):
        ts = t0 + step * 0.3
        coord.presence.ble_tracker.ingest_proxy_observation("AA:BB:CC:00:00:11", -68, ts, "Living Room Proxy")
        coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:22", -66, ts + 0.05, "Kitchen Proxy"
        )
        coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:33", -74, ts + 0.10, "Bedroom Proxy"
        )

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
    gb_row = next(s for s in get_area_signatures_summary(hass) if s["area_id"] == "guest_bath")
    assert gb_row["has_ble_proxy"] is False
    assert gb_row["has_signature"] is True
    assert gb_row["scanner_count"] == 3
    assert gb_row["sample_count"] >= 15

    # Louder tag (`ble_ref_power = -49`, +10 dB vs -59) at same spot normalizes to identical signature vector
    tag_coord.prefs.update_device_config({**tag_coord.device_data, "ble_ref_power": -49})
    await tag_coord.prefs.async_apply_options()
    assert tag_coord.presence.ble_tracker.effective_ref_power_dbm == -49.0

    t1 = time.monotonic() + 1.0
    for step in range(4):
        ts = t1 + step * 0.3
        tag_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:11", -58, ts, "Living Room Proxy"
        )
        tag_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:22", -56, ts + 0.05, "Kitchen Proxy"
        )
        tag_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:33", -64, ts + 0.10, "Bedroom Proxy"
        )

    assert tag_coord.presence.ble_tracker.current_area_id == "guest_bath"
    assert tag_coord.presence.ble_tracker.match_method == "signature"
    assert tag_coord.presence.active_area_id == "guest_bath"
    await flush_debouncers(hass)
    tag_area_st = hass.states.get("sensor.keys_tag_current_area")
    assert tag_area_st is not None
    assert tag_area_st.state == "Guest Bath"
    assert tag_area_st.attributes["match_method"] == "signature"

    # Walking right up to Living Room proxy (-36 dBm raw -> -46 dBm normalized) switches cleanly via distance model
    tag_coord.presence.ble_tracker._last_switch_monotonic = t1 - 20.0
    t2 = t1 + 5.0
    for step in range(4):
        ts = t2 + step * 0.3
        tag_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:11", -36, ts, "Living Room Proxy"
        )
        tag_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:22", -66, ts + 0.05, "Kitchen Proxy"
        )
        tag_coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:33", -74, ts + 0.10, "Bedroom Proxy"
        )

    assert tag_coord.presence.ble_tracker.current_area_id == "living_room"
    assert tag_coord.presence.ble_tracker.match_method == "distance"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_companion_app_ultralow_phone_nonconnectable_matcher_and_phone_category(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify connectable=False matcher, Companion App ultraLow (-81 dBm) compensation, and Phone category."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Garage", area_id="garage")
    ensure_area(hass, "Office", area_id="office")
    await seed_ble_proxies(
        hass,
        [
            ("garage_proxy", "a8:42:e3:21:af:e2", "garage-ep1", "garage"),
            ("office_proxy", "a8:42:e3:21:af:f9", "office-ep1", "office"),
        ],
    )

    phone_dev = register_device(
        hass,
        config_entry_id="mobile_app_pixel",
        entry_domain="mobile_app",
        identifiers={("mobile_app", "pixel_10_pro_xl")},
        name="Pixel 10 Pro XL",
        manufacturer="Latter",
        model="Pixel 10 Pro XL",
    )
    tx_entity = "sensor.pixel_10_pro_xl_ble_transmitter"
    register_entity(
        hass,
        tx_entity,
        platform="mobile_app",
        config_entry_id="mobile_app_pixel",
        device_id=phone_dev.id,
        unique_id="pixel_10_pro_xl_ble_emitter",
        original_name="BLE Transmitter",
    )
    phone_uuid = "1f8a61b7-424a-4df4-8527-14dd55ca0bb6"
    hass.states.async_set(
        tx_entity,
        "Transmitting",
        {
            "id": f"{phone_uuid}_100_40004",
            "Transmitting power": "ultraLow",
            "Advertise mode": "lowPower",
            "Measured power": -59,
        },
    )
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})

    for eid, uid, name, rpa_mac, apple_payload in (
        (
            "device_tracker.private_ble_iphone",
            "irk_iphone",
            "Alex iPhone",
            "51:AA:BB:CC:DD:01",
            b"\x10\x05\x01\x18\xaa\xbb\xcc",
        ),
        (
            "device_tracker.private_ble_airpods",
            "irk_airpods",
            "AirPods Pro",
            "52:AA:BB:CC:DD:02",
            b"\x07\x19\x01\x0e\x20\x75\xaa\xb0",
        ),
    ):
        register_entity(
            hass,
            eid,
            platform="private_ble_device",
            config_entry_id=f"pble_{uid}",
            unique_id=uid,
            original_name=name,
        )
        hass.states.async_set(eid, "home", {"current_address": rpa_mac})
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                "",
                rssi=-60,
                source="A8:42:E3:21:AF:E2",
                address=rpa_mac,
                extra_mfg={APPLE_COMPANY_ID: apple_payload},
            ),
        )

    for target, explicit_cat, expected_cat in (
        (tx_entity, "auto", "phone"),
        ("device_tracker.private_ble_iphone", "auto", "phone"),
        ("device_tracker.private_ble_airpods", "auto", "ble_tag"),
        ("DC:11:22:33:E4:12", "auto", "ble_tag"),
        ("DC:11:22:33:E4:12", "phone", "phone"),
    ):
        assert classify_ble_target_category(hass, target, explicit_cat) == expected_cat

    esp_dev, mac = make_esphome_device(
        hass, slug="desk_assistant", name="Desk Assistant", area_id="office", stationary=1
    )
    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="latter_hub_phone",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "desk_assistant",
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_BLE_BEACON_ENABLED: False,
                },
                subentry_id="sub_desk",
                subentry_type=SUBENTRY_DEVICE,
                title="Desk Assistant",
                unique_id=mac,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "pixel_10_pro_xl",
                    CONF_BLE_TARGET_ADDRESS: tx_entity,
                    CONF_BLE_CATEGORY: "auto",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_pixel_phone",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Pixel 10 Pro XL",
                unique_id="latter_ble_pixel_10_pro_xl",
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "keys_tile",
                    CONF_BLE_TARGET_ADDRESS: "DC:11:22:33:E4:12",
                    CONF_BLE_CATEGORY: "auto",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_tile_keys",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Keys Tile",
                unique_id="latter_ble_keys_tile",
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    assert get_ble_fabric(hass)._unsub_ble is not None

    phone_coord = entry.runtime_data.coordinators["sub_pixel_phone"]
    get_global_config(hass)[CONF_BLE_AREA_SIGNATURES] = {
        "garage": {
            "scanners": {
                "A8:42:E3:21:AF:E2": {"mean": -69.5, "std": 3.5, "n": 10},
                "A8:42:E3:21:AF:F9": {"mean": -72.0, "std": 3.5, "n": 10},
                "11:22:33:44:55:66": {"mean": -74.0, "std": 3.5, "n": 10},
            },
            "captured_at": "2026-11-17T20:00:00Z",
            "sample_count": 30,
        }
    }
    await phone_coord.prefs.async_on_global_config_updated({CONF_BLE_AREA_SIGNATURES})

    tracker = phone_coord.presence.ble_tracker
    assert tracker is not None
    assert tracker.effective_ref_power_dbm == -81.0

    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            phone_uuid,
            rssi=-91,
            source="A8:42:E3:21:AF:E2",
            obs_time=time.monotonic(),
            address="49:C9:FA:11:24:F1",
            major=100,
            minor=40004,
            tx_power_1m=-59,
            connectable=False,
        ),
    )
    assert tracker.effective_ref_power_dbm == -81.0
    assert tracker.packets_seen == 1
    assert tracker.current_area_id == "garage"
    assert tracker.winning_rssi == -69
    assert tracker.winning_raw_rssi == -91
    assert phone_coord.presence.get_current_area_and_distance()[0] == "Garage"

    state_payload = build_studio_state_payload(hass, phone_coord)
    by_sub = {d["subentry_id"]: d for d in state_payload["system_devices"]}
    pixel_entry = by_sub["sub_pixel_phone"]
    assert pixel_entry["ble_category"] == "phone"
    assert pixel_entry["device_group_name"] == "Phones"
    assert pixel_entry["area_label"] == "Garage (Roaming)"
    assert pixel_entry["status_label"] == "Online"
    assert pixel_entry["active_area_name"] == "Garage"

    tile_entry = by_sub["sub_tile_keys"]
    assert tile_entry["ble_category"] == "ble_tag"
    assert tile_entry["device_group_name"] == "BLE tags"
    assert tile_entry["area_label"] == "Roaming"
    assert tile_entry["status_label"] == "Scanning"

    assert state_payload["config"]["ble_category"] == "auto"
    assert state_payload["config"]["effective_ble_category"] == "phone"
    assert state_payload["live"]["ble_detected_ref_power"] == -81
    assert state_payload["live"]["ble_transmitter_status"] == {
        "state": "Transmitting",
        "tx_power": "ultraLow",
        "advertise_mode": "lowPower",
    }

    hass.states.async_set(
        tx_entity,
        "Bluetooth is turned off",
        {"Transmitting power": "ultraLow", "Advertise mode": "lowPower"},
    )
    await hass.async_block_till_done()
    tx_off = inspect_companion_ble_transmitter(hass, tx_entity)
    assert tx_off is not None and tx_off["state"] == "Bluetooth is turned off"

    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        99,
        "latter/device/command",
        subentry_id="sub_pixel_phone",
        command="save_device_config",
        payload={"config": {"ble_category": "ble_tag"}},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert phone_coord.presence.configured_ble_category == "ble_tag"
    assert phone_coord.presence.effective_ble_category == "ble_tag"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ble_passive_matcher_rssi_hysteresis_and_cross_floor_penalty(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify BluetoothCallbackMatcher(connectable=False), 3.0 dBm deadband, and 6.0 dB cross-floor attenuation."""
    assert RSSI_HYSTERESIS_DEADBAND_DBM == 3.0
    assert CROSS_FLOOR_ATTENUATION_DB == 6.0

    await seed_ble_proxies(hass)
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, with_ble_tag=True, extra_device_data={"area_follow_dwell_s": 5}
    )

    assert get_ble_proxy_area_ids(hass) == {"living_room", "kitchen", "bedroom"}
    assert count_area_ble_proxies(hass) == 3
    assert len(get_all_scanners_diagnostic_map(hass)) == 3

    fabric = get_ble_fabric(hass)
    assert fabric._unsub_ble is not None
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    tracker.update_manifest_beacon({"uuid": tracker.beacon_uuid, "major": 1, "minor": 1})

    occupancy_fires: list[int] = []
    survey_deltas: list[Any] = []
    other_survey_deltas: list[Any] = []
    unsub_occ = fabric.register_occupancy_listener(lambda: occupancy_fires.append(1))
    unsub_survey = fabric.register_survey_listener(
        lambda t: survey_deltas.append(t), subentry_id=coord.subentry_id
    )
    unsub_other_survey = fabric.register_survey_listener(
        lambda t: other_survey_deltas.append(t), subentry_id="unrelated_subentry"
    )

    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(tracker.beacon_uuid, rssi=-55, source="AA:BB:CC:00:00:11", obs_time=t0),
    )
    assert tracker.current_area_id == "living_room"
    assert tracker.winning_rssi == -55
    assert len(occupancy_fires) >= 1
    assert survey_deltas and survey_deltas[-1] is tracker
    assert other_survey_deltas == []
    built_delta = build_survey_delta_payload(survey_deltas[-1], subentry_id=coord.subentry_id)
    assert built_delta["subentry_id"] == coord.subentry_id
    assert built_delta["ble_packets_seen"] >= 1
    assert any(
        r.get("area_id") == "living_room" and r.get("is_winner") for r in built_delta["ble_survey_rows"]
    )

    # Sub-3.0 dBm RSSI jitter (-56, -54) in same Area -> zero occupancy callbacks, live survey deltas still emit
    occupancy_fires.clear()
    survey_deltas.clear()
    for jitter_rssi, dt_s in ((-56, 0.5), (-54, 1.0)):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                tracker.beacon_uuid,
                rssi=jitter_rssi,
                source="AA:BB:CC:00:00:11",
                obs_time=t0 + dt_s,
            ),
        )
    assert occupancy_fires == []
    assert len(survey_deltas) == 2

    # >= 3.0 dBm shift in same Area updates distance metrics without waking occupancy sensors
    distance_fires: list[int] = []
    unsub_dist = fabric.register_distance_listener(lambda: distance_fires.append(1))
    try:
        for step in range(4):
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    tracker.beacon_uuid,
                    rssi=-42,
                    source="AA:BB:CC:00:00:11",
                    obs_time=t0 + 1.5 + step * 0.3,
                ),
            )
    finally:
        unsub_dist()
    assert len(distance_fires) >= 1
    assert occupancy_fires == []

    # Cross-floor 6.0 dB penalty keeps floor_1 living_room (-45) ahead of floor_2 bedroom (-42)
    now_cf = time.monotonic()
    _ingest_burst(tracker, "AA:BB:CC:00:00:11", -45, now_cf, count=3, step_s=0.2, name="Living Room Proxy")
    _ingest_burst(tracker, "AA:BB:CC:00:00:33", -42, now_cf + 0.7, count=3, step_s=0.2, name="Bedroom Proxy")
    assert tracker.current_area_id == "living_room"

    # Strong same-floor signal in kitchen switches cleanly past hold cooldown
    tracker._last_switch_monotonic = time.monotonic() - 20.0
    _ingest_burst(
        tracker, "AA:BB:CC:00:00:22", -36, time.monotonic() + 2.0, count=4, step_s=0.2, name="Kitchen Proxy"
    )
    assert tracker.current_area_id == "kitchen"

    tracker.configure_spatial_engine(scanner_offsets={"aa:bb:cc:00:00:11": 8.0})
    cal_rows = tracker.get_scanner_calibration_telemetry()
    lr_cal = next(r for r in cal_rows if r["scanner_source"] == "AA:BB:CC:00:00:11")
    assert lr_cal["offset_db"] == 8.0
    assert any(
        r["area_id"] == "kitchen"
        and r["area_name"] == "Kitchen"
        and r["scanner_source"] == "AA:BB:CC:00:00:22"
        for r in cal_rows
    )

    unsub_occ()
    unsub_survey()
    unsub_other_survey()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_static_ibeacon_roaming_wake_sticky_hot_swap_and_ble_sleep_hold(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify static-payload BLE roaming via raw address callbacks, custom UUID preservation, sticky wake hot-swap, and BLE sleep hold."""
    await seed_ble_proxies(hass)
    custom_uuid = "12345678-1234-5678-9ABC-DEF012345678"
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        stationary=0,
        sync_device_area=True,
        extra_device_data={"area_follow_dwell_s": 0, "default_area": ""},
    )
    get_global_config(hass)[CONF_SYSTEM_BLE_UUID] = custom_uuid
    await coord.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})
    coord.presence.sync_ble_tracker()

    expected_dev_uuid = derive_device_beacon_uuid(custom_uuid, "aa:bb:cc:dd:ee:01")
    fabric = get_ble_fabric(hass)
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    assert tracker.beacon_uuid == expected_dev_uuid == custom_uuid.upper()

    # device_hello with compile-time DEFAULT_BLE_BEACON_UUID MUST NOT clobber derived per-device UUID
    await coord.prefs.async_handle_device_hello("42", _roaming_hello_manifest())
    assert tracker._target_uuid_hex == expected_dev_uuid.replace("-", "").lower()
    assert "AA:BB:CC:DD:EE:03" in fabric._adv_unsubs

    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            expected_dev_uuid,
            rssi=-58,
            source="AA:BB:CC:00:00:11",
            obs_time=t0,
            address="AA:BB:CC:DD:EE:03",
        ),
    )
    assert tracker.packets_seen == 1
    assert tracker.current_area_id == "living_room"
    assert coord.presence.active_area_id == "living_room"

    # Static payload roam to kitchen delivered via raw address callback
    tracker._last_switch_monotonic = t0 - 10.0
    for step in range(3):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                expected_dev_uuid,
                rssi=-44,
                source="AA:BB:CC:00:00:22",
                obs_time=t0 + 1.0 + step * 0.3,
                address="AA:BB:CC:DD:EE:03",
            ),
        )
    assert tracker.current_area_id == "kitchen"
    assert coord.presence.active_area_id == "kitchen"

    # Sticky Area across device wake + max_radius_m gate (>12m ignored) + single-packet hot-swap to bedroom (-78 dBm)
    tracker.last_packet_monotonic = t0 - 20.0
    tracker.reset_for_device_wake()
    assert tracker.current_area_id == "kitchen"
    area_state, area_attrs = build_area_telemetry_payload(coord)
    assert area_state == "Kitchen" and area_attrs["area_id"] == "kitchen"

    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            expected_dev_uuid,
            rssi=-86,
            source="AA:BB:CC:00:00:33",
            obs_time=time.monotonic() + WAKE_GAP_SECONDS + 0.5,
            address="AA:BB:CC:DD:EE:03",
        ),
    )
    assert tracker.current_area_id == "kitchen"

    tracker.last_packet_monotonic = t0 - 20.0
    tracker.reset_for_device_wake()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            expected_dev_uuid,
            rssi=-78,
            source="AA:BB:CC:00:00:33",
            obs_time=time.monotonic() + WAKE_GAP_SECONDS + 1.0,
            address="AA:BB:CC:DD:EE:03",
        ),
    )
    assert tracker.current_area_id == "bedroom"
    assert coord.presence.active_area_id == "bedroom"

    snap = build_persisted_snapshot(coord)
    assert snap["hello_manifest"]["stationary"] == 0
    coord.runtime.hello_manifest = {}
    apply_stored_runtime(coord, snap)
    assert coord.is_roaming_device is True

    # Intentional BLE sleep (`ble_active == False` on Wi-Fi) & battery hibernation hold Area past away timeout
    register_entity(
        hass,
        "sensor.pocket_assistant_wi_fi_signal",
        platform="esphome",
        config_entry_id="esp_entry_pocket_assistant",
        device_id=coord.esphome_device_id,
        original_name="Wi-Fi Signal",
    )
    hass.states.async_set("sensor.pocket_assistant_wi_fi_signal", "-58")
    coord.prefs.apply_device_telemetry({"link_json": {"state": "ok"}, "ble_active": False})

    t_hold = tracker.last_packet_monotonic + AWAY_TIMEOUT_SECONDS + 60.0
    tracker.check_away_timeout(t_hold)
    assert tracker.is_away is False and tracker.current_area_id == "bedroom"
    assert coord.presence.get_current_area_and_distance()[0] == "Bedroom"

    coord.prefs.apply_device_telemetry({"link_json": {"state": "hibernating"}})
    await hass.async_block_till_done()
    hass.states.async_set("sensor.pocket_assistant_wi_fi_signal", "unavailable")
    tracker.check_away_timeout(t_hold + 60.0)
    assert tracker.is_away is False
    assert coord.presence.get_current_area_and_distance()[0] == "Bedroom"

    # Active BLE unseen while on Wi-Fi marks tracker away & Area Unassigned (Home); Wi-Fi loss marks Away
    hass.states.async_set("sensor.pocket_assistant_wi_fi_signal", "-60")
    coord.prefs.apply_device_telemetry(
        {"link_json": {"state": "ok"}, "ble_active": True, "int_ram_free_kb": 120}
    )
    await hass.async_block_till_done()
    tracker.check_away_timeout(t_hold + 120.0)
    assert tracker.is_away is True
    assert coord.presence.is_device_away() is False
    assert coord.presence.get_current_area_and_distance()[0] == "Unassigned"

    set_esphome_available(hass, "pocket_assistant", False)
    assert coord.presence.is_device_away() is True
    assert coord.presence.get_current_area_and_distance()[0] == "Away"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_coprocessor_ble_mac_persists_across_sleep_and_ble_radio_wake_grace(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify ESP32-P4+C6 co-processor BLE MAC seeding (>180s stale scanner cache), sleep retention, and BLE wake grace."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Garage", area_id="garage")
    await seed_ble_proxies(hass, [("garage_proxy", "a8:42:e3:21:af:e2", "garage-ep1", "garage")])

    custom_uuid = "49BDD15E-2D6F-417C-B0C2-4E39EB0AF1DF"
    c6_ble_mac = "E8:3D:C1:D2:46:AA"
    p4_host_mac = "e8:f6:0a:e8:a4:a9"
    expected_dev_uuid = derive_device_beacon_uuid(custom_uuid, p4_host_mac)
    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            expected_dev_uuid,
            rssi=-53,
            source="A8:42:E3:21:AF:E2",
            obs_time=t0 - SURVEY_RETENTION_SECONDS - 120.0,
            address=c6_ble_mac,
            major=1,
            minor=4,
        ),
    )

    esp_dev, mac = make_esphome_device(
        hass,
        slug="remote_assistant",
        mac=p4_host_mac,
        name="Remote Assistant",
        area_id="garage",
        stationary=0,
    )
    p4_manifest = _roaming_hello_manifest(
        board="waveshare_p4_35",
        w=320,
        h=480,
        shape="square",
        imu=0,
        beacon={"major": 1, "minor": 4},
        extra={"ips": 1, "chip": "ESP32-P4", "psram_mb": 32},
    )
    await seed_device_hello_manifest(hass, "sub_remote_p4", p4_manifest)
    register_entity(
        hass,
        "sensor.remote_assistant_wi_fi_signal",
        platform="esphome",
        config_entry_id="esp_entry_remote_assistant",
        device_id=esp_dev.id,
        original_name="Wi-Fi Signal",
    )
    hass.states.async_set("sensor.remote_assistant_wi_fi_signal", "-62")

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="latter_hub_p4",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "remote_assistant",
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_BLE_BEACON_ENABLED: True,
                    "ble_auto_switch": True,
                    "sync_device_area": True,
                },
                subentry_id="sub_remote_p4",
                subentry_type=SUBENTRY_DEVICE,
                title="Remote Assistant",
                unique_id=mac,
            )
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    coord = entry.runtime_data.coordinators["sub_remote_p4"]
    get_global_config(hass)[CONF_SYSTEM_BLE_UUID] = custom_uuid
    await coord.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})
    assert coord.presence.ble_tracker is not None
    coord.presence.ble_tracker.async_stop()
    coord.presence.ble_tracker = None
    coord.presence.sync_ble_tracker()

    fabric = get_ble_fabric(hass)
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    assert c6_ble_mac in tracker.matched_ble_addresses
    assert tracker.packets_seen == 0
    assert c6_ble_mac in fabric._adv_unsubs
    assert build_persisted_snapshot(coord)["matched_ble_addresses"] == [c6_ble_mac]

    coord.prefs.apply_device_telemetry({"link": {"state": "ok"}, "ble_active": False})
    tracker.check_away_timeout(t0 + AWAY_TIMEOUT_SECONDS + 90.0)
    assert tracker.is_away is False
    assert c6_ble_mac in fabric._adv_unsubs

    tracker.is_away = True
    await coord.prefs.async_handle_device_hello(
        "2053920193",
        _roaming_hello_manifest(
            board="waveshare_p4_35",
            w=320,
            h=480,
            shape="square",
            imu=0,
            beacon={
                "uuid": "4C415454-4552-434F-5245-000000000220",
                "major": 1,
                "minor": 4,
            },
        ),
    )
    coord.prefs.apply_device_telemetry({"link": {"state": "ok"}, "ble_active": True})
    await hass.async_block_till_done()
    assert tracker.is_away is False and coord.presence.is_device_away() is False
    area_name, area_attrs = build_area_telemetry_payload(coord)
    assert area_name == "Garage" and area_attrs["area_id"] == "garage"

    tracker.check_away_timeout(time.monotonic() + 5.0)
    assert tracker.is_away is False and coord.presence.is_device_away() is False

    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            expected_dev_uuid,
            rssi=-53,
            source="A8:42:E3:21:AF:E2",
            obs_time=time.monotonic() + 1.0,
            address=c6_ble_mac,
            major=coord.presence.ble_beacon_major,
            minor=coord.presence.ble_beacon_minor,
        ),
    )
    assert tracker.packets_seen == 1
    assert tracker.current_area_id == "garage"
    assert tracker.winning_rssi == -53
    assert coord.presence.get_current_area_and_distance()[0] == "Garage"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wake_and_gap_multi_proxy_tcp_race_coalescing(hass: Any, setup_latter_hub: Any) -> None:
    """Verify post-wake 0.35s multi-proxy coalescing blocks 20ms TCP race jumps while allowing genuine moves."""
    await seed_ble_proxies(hass)
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        stationary=0,
        sync_device_area=True,
        extra_device_data={"area_follow_dwell_s": 0},
    )
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    tracker.update_manifest_beacon({"uuid": tracker.beacon_uuid, "major": 1, "minor": 1})

    area_changes: list[str] = []
    unsub_ev = hass.bus.async_listen(
        "latter_event",
        lambda ev: (
            area_changes.append(str(ev.data.get("area_id")))
            if ev.data.get("type") == "area_changed"
            else None
        ),
    )

    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(tracker.beacon_uuid, rssi=-52, source="AA:BB:CC:00:00:11", obs_time=t0),
    )
    await hass.async_block_till_done()
    assert tracker.current_area_id == "living_room"
    area_changes.clear()

    # 1) Wake TCP race: distant bedroom (-78 dBm) arrives 20ms before local living_room (-52 dBm)
    tracker.last_packet_monotonic = t0 - 20.0
    tracker.reset_for_device_wake()
    t_wake = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            tracker.beacon_uuid, rssi=-78, source="AA:BB:CC:00:00:33", obs_time=t_wake + 0.01
        ),
    )
    assert tracker.current_area_id == "living_room"
    assert tracker._unsub_wake_coalesce is not None
    assert area_changes == []

    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            tracker.beacon_uuid, rssi=-52, source="AA:BB:CC:00:00:11", obs_time=t_wake + 0.03
        ),
    )
    await hass.async_block_till_done()
    assert tracker._unsub_wake_coalesce is None
    assert tracker.current_area_id == "living_room"
    assert area_changes == []

    # 2) Genuine move on wake commits when ~0.35s settlement timer fires
    tracker.last_packet_monotonic = time.monotonic() - 25.0
    tracker.reset_for_device_wake()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            tracker.beacon_uuid,
            rssi=-64,
            source="AA:BB:CC:00:00:33",
            obs_time=time.monotonic() + 0.01,
        ),
    )
    assert tracker.current_area_id == "living_room"
    assert tracker._unsub_wake_coalesce is not None
    await asyncio.sleep(0.4)
    await hass.async_block_till_done()
    assert tracker._unsub_wake_coalesce is None
    assert tracker.current_area_id == "bedroom"
    assert coord.presence.active_area_id == "bedroom"
    assert area_changes == ["bedroom"]

    # 3) Genuine move on wake commits immediately on 2nd challenger packet
    area_changes.clear()
    tracker.last_packet_monotonic = time.monotonic() - 25.0
    tracker.reset_for_device_wake()
    t_wake3 = time.monotonic()
    for rssi_v, dt_s in ((-60, 0.01), (-59, 0.12)):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                tracker.beacon_uuid,
                rssi=rssi_v,
                source="AA:BB:CC:00:00:22",
                obs_time=t_wake3 + dt_s,
            ),
        )
    await hass.async_block_till_done()
    assert tracker._unsub_wake_coalesce is None
    assert tracker.current_area_id == "kitchen"
    assert coord.presence.active_area_id == "kitchen"
    assert area_changes == ["kitchen"]

    unsub_ev()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_apply_device_telemetry_ble_active_rising_edge_only(hass: Any, setup_latter_hub: Any) -> None:
    """Verify apply_device_telemetry notifies BLE wake only on non-True -> True rising edges."""
    await seed_ble_proxies(hass)
    entry, _sys_obj, coord = await setup_latter_hub(hass, extra_device_data={CONF_BLE_BEACON_ENABLED: True})
    tracker = coord.presence.ble_tracker
    assert tracker is not None
    assert coord.prefs.device_telemetry["ble_active"] is None

    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(tracker.beacon_uuid, rssi=-58, source="AA:BB:CC:00:00:11", obs_time=t0),
    )
    await hass.async_block_till_done()
    assert tracker.current_area_id == "living_room"

    with patch.object(tracker, "note_ble_radio_active", wraps=tracker.note_ble_radio_active) as note_spy:
        coord.prefs.apply_device_telemetry({"ble_active": True, "int_ram_free_kb": 140})
        assert coord.prefs.device_telemetry["ble_active"] is True
        assert note_spy.call_count == 1
        first_wake_mono = tracker._ble_wake_monotonic

        for ram_kb in (138, 136):
            coord.prefs.apply_device_telemetry({"ble_active": True, "int_ram_free_kb": ram_kb})
        assert note_spy.call_count == 1
        assert tracker._ble_wake_monotonic == first_wake_mono

        tracker.check_away_timeout(max(t0, first_wake_mono) + AWAY_TIMEOUT_SECONDS + 5.0)
        assert tracker.is_away is True

        for ram_kb in (135, 134):
            coord.prefs.apply_device_telemetry({"ble_active": False, "int_ram_free_kb": ram_kb})
        assert coord.prefs.device_telemetry["ble_active"] is False
        assert note_spy.call_count == 1

        coord.prefs.apply_device_telemetry({"ble_active": True, "int_ram_free_kb": 133})
        assert coord.prefs.device_telemetry["ble_active"] is True
        assert note_spy.call_count == 2
        assert tracker.is_away is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True
