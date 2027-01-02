"""Tests for BLE discovery, IRK/tag fingerprinting, UUIDv5/MAC isolation, walk-up scanner proximity, and presence engine internals."""

from __future__ import annotations

from datetime import UTC, datetime
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from homeassistant.components import bluetooth
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.setup import async_setup_component
import pytest

from custom_components.latter.const import (
    CONF_AREA_FUSION_CONFIG,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_CATEGORY,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SYSTEM_BLE_UUID,
    DEFAULT_BLE_BEACON_UUID,
    DOMAIN,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
    derive_device_beacon_minor,
    derive_device_beacon_uuid,
    derive_site_beacon_major,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.presence import ble_fabric as ble_fabric_mod
from custom_components.latter.presence.area_fusion import (
    discover_area_fusion_sensors,
    evaluate_area_sensor_fusion,
    get_tracked_fusion_entity_ids,
)
from custom_components.latter.presence.ble_discovery import (
    _consolidate_ibeacon_entities,
    _DiscoveryCtx,
    _index_live_ble_advertisements,
    _LiveBleIndex,
    describe_ble_target_model,
    get_discovered_ble_candidates,
    inspect_companion_ble_transmitter,
)
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.presence.ble_math import (
    SILENCE_GRACE_SECONDS,
    STALE_PROXY_SECONDS,
    AreaDecision,
    normalize_ble_area_signatures,
    normalize_ble_scanner_offsets,
    resolve_companion_tx_ref_power_dbm,
    safe_rssi_int,
)
from custom_components.latter.presence.ble_registry import (
    APPLE_COMPANY_ID,
    GOOGLE_COMPANY_ID,
    IBEACON_PREFIX,
    MATCHED_BLE_ADDRESS_TTL_SECONDS,
    MICROSOFT_COMPANY_ID,
    SAMSUNG_COMPANY_ID,
    _resolve_scanner_area_id_uncached,
    classify_ble_advertisement_kind,
    coerce_uint16,
    extract_adv_ref_power_dbm,
    extract_ibeacon_entity_identity,
    extract_uuid16,
    format_uuid_dashed,
    get_ble_signature_area_ids,
    has_configured_floors,
    mac_to_int,
    normalize_mfg_map,
    parse_ibeacon_identity,
    resolve_floor_info,
    resolve_scanner_area_id,
)
from custom_components.latter.presence.ble_tracker import (
    LatterNativeBleTracker,
    _clamp_float_param,
    discover_target_device_macs,
    score_signature_vector,
    update_scanner_kalman_state,
)
from custom_components.latter.studio.domains.devices import _cmd_save_device_config
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    ensure_area,
    ensure_bluetooth_manager,
    ensure_floor,
    inject_ble_adv,
    make_ibeacon_service_info,
    make_subentry_dict,
    mock_service,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_ble_proxies,
    seed_device_hello_manifest,
)


def _register_ibeacon_tracker_pair(
    hass: Any,
    *,
    entry_id: str,
    ident: str,
    name: str,
    slug_base: str,
    beacon_uuid: str,
    major: int,
    minor: int,
    rssi: int | None = None,
    source: str | None = None,
    with_distance: bool = True,
) -> None:
    """Register an HA `ibeacon` device with `device_tracker` (and optional `_estimated_distance` sensor)."""
    ib_dev = register_device(
        hass,
        config_entry_id=entry_id,
        entry_domain="ibeacon",
        identifiers={("ibeacon", ident)},
        name=name,
        manufacturer="Latter",
    )
    dt_eid = f"device_tracker.{slug_base}"
    register_entity(
        hass,
        dt_eid,
        platform="ibeacon",
        config_entry_id=entry_id,
        device_id=ib_dev.id,
        unique_id=f"{ident}_tracker",
        original_name=name,
    )
    dt_attrs: dict[str, Any] = {
        "friendly_name": name,
        "uuid": beacon_uuid,
        "major": major,
        "minor": minor,
    }
    if rssi is not None:
        dt_attrs["rssi"] = rssi
    if source is not None:
        dt_attrs["source"] = source
    hass.states.async_set(dt_eid, "home", dt_attrs)
    if with_distance:
        dist_eid = f"sensor.{slug_base}_estimated_distance"
        register_entity(
            hass,
            dist_eid,
            platform="ibeacon",
            config_entry_id=entry_id,
            device_id=ib_dev.id,
            unique_id=f"{ident}_distance",
            original_name=f"{name} Estimated Distance",
        )
        hass.states.async_set(
            dist_eid,
            "1.4",
            {
                "friendly_name": f"{name} Estimated Distance",
                "uuid": beacon_uuid,
                "major": major,
                "minor": minor,
            },
        )


async def test_walk_up_resolve_nearest_person_for_scanner_multi_scanner_area(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify `resolve_nearest_person_for_scanner(panel_bt_mac, enter_m=1.2, exit_m=1.6)` isolates per-panel proximity in a multi-scanner Area."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    # Two scanners share Living Room: stationary wall panel (Wi-Fi :00 / BT :02) and south BLE proxy (:22)
    panel_wifi_mac = "aa:bb:cc:00:10:00"
    panel_bt_mac = "AA:BB:CC:00:10:02"
    south_bt_mac = "AA:BB:CC:00:20:02"
    await seed_ble_proxies(
        hass,
        [
            ("lr_panel", panel_bt_mac.lower(), "Living Room Wall Panel", "living_room"),
            ("lr_south", south_bt_mac.lower(), "Living Room South Proxy", "living_room"),
        ],
    )
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    hass.states.async_set("person.blair", "home", {"friendly_name": "Blair"})

    panel_esp, _ = make_esphome_device(
        hass,
        slug="living_panel",
        mac=panel_wifi_mac,
        name="Living Panel",
        area_id="living_room",
        stationary=1,
    )
    alex_uuid = "11111111-2222-4333-8444-aaaaaaaaaaaa"
    member_b_uuid = "11111111-2222-4333-8444-bbbbbbbbbbbb"

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_walk_up_ble",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "living_panel",
                    CONF_ESPHOME_DEVICE_ID: panel_esp.id,
                    "mac": panel_wifi_mac,
                    CONF_BLE_BEACON_ENABLED: False,
                },
                subentry_id="sub_panel",
                subentry_type=SUBENTRY_DEVICE,
                title="Living Panel",
                unique_id=panel_wifi_mac,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "alex_phone",
                    CONF_BLE_TARGET_ADDRESS: f"{alex_uuid}-1-1",
                    CONF_BLE_CATEGORY: "phone",
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_alex",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Alex Phone",
                unique_id="tag_alex_phone",
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "blair_phone",
                    CONF_BLE_TARGET_ADDRESS: f"{member_b_uuid}-1-2",
                    CONF_BLE_CATEGORY: "phone",
                    CONF_ASSIGNED_PERSON: "person.blair",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_blair",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Blair Phone",
                unique_id="tag_blair_phone",
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    fabric = get_ble_fabric(hass)
    alex_trk = entry.runtime_data.coordinators["sub_alex"].presence.ble_tracker
    blair_trk = entry.runtime_data.coordinators["sub_blair"].presence.ble_tracker
    assert alex_trk is not None and blair_trk is not None

    assert fabric.resolve_nearest_person_for_scanner("") is None

    t0 = time.monotonic()
    # Blair is right next to South Proxy (-45 dBm ~0.23m) in the same Area, but far from Wall Panel (-75 dBm ~5.3m).
    # Alex walks up to Wall Panel (-57 dBm ~0.81m < 1.2m enter_m) while far from South Proxy (-72 dBm).
    for step in range(3):
        ts = t0 + step * 0.25
        blair_trk.ingest_proxy_observation(south_bt_mac, -45, ts, "Living Room South Proxy")
        blair_trk.ingest_proxy_observation(panel_bt_mac, -75, ts, "Living Room Wall Panel")
        alex_trk.ingest_proxy_observation(panel_bt_mac, -57, ts, "Living Room Wall Panel")
        alex_trk.ingest_proxy_observation(south_bt_mac, -72, ts, "Living Room South Proxy")

    assert alex_trk.current_area_id == "living_room"
    assert blair_trk.current_area_id == "living_room"

    eval_t1 = t0 + 0.6
    # Querying by panel BT MAC (:02) AND by panel Wi-Fi STA MAC (:00 -> +2 offset match) both pick Alex (< 1.2m), NOT Blair!
    res_bt = fabric.resolve_nearest_person_for_scanner(panel_bt_mac, enter_m=1.2, exit_m=1.6, now=eval_t1)
    res_wifi = fabric.resolve_nearest_person_for_scanner(panel_wifi_mac, enter_m=1.2, exit_m=1.6, now=eval_t1)
    assert res_bt is not None
    assert res_bt["person_id"] == "person.alex"
    assert res_bt["device_slug"] == "alex_phone"
    assert 0.5 <= res_bt["distance_m"] < 1.2
    assert res_wifi == res_bt

    # Conversely, South Proxy resolves Blair (< 1.2m), NOT Alex!
    res_south = fabric.resolve_nearest_person_for_scanner(south_bt_mac, enter_m=1.2, exit_m=1.6, now=eval_t1)
    assert res_south is not None and res_south["person_id"] == "person.blair"

    # Hysteresis band (1.2m <= dist < 1.6m): Alex steps back to -62 dBm (~1.37m @ n=2.2)
    t2 = t0 + 4.0
    for step in range(8):
        alex_trk.ingest_proxy_observation(panel_bt_mac, -62, t2 + step * 0.25, "Living Room Wall Panel")
    eval_t2 = t2 + 2.0
    dist_mid = alex_trk.filtered_distance_for_scanner(panel_bt_mac, eval_t2)
    assert dist_mid is not None and 1.2 <= dist_mid < 1.6

    # Cold walk-up without current_person_id rejects 1.37m (>= 1.2m enter_m), while sticky current_person_id holds (< 1.6m exit_m)
    assert (
        fabric.resolve_nearest_person_for_scanner(panel_bt_mac, enter_m=1.2, exit_m=1.6, now=eval_t2) is None
    )
    held = fabric.resolve_nearest_person_for_scanner(
        panel_bt_mac,
        enter_m=1.2,
        exit_m=1.6,
        current_person_id="person.alex",
        now=eval_t2,
    )
    assert held is not None and held["person_id"] == "person.alex"

    # Stepping beyond exit_m=1.6 (-67 dBm > 1.9m) or stale observation (> STALE_PROXY_SECONDS) drops lock cleanly
    t3 = eval_t2 + 4.0
    for step in range(8):
        alex_trk.ingest_proxy_observation(panel_bt_mac, -67, t3 + step * 0.25, "Living Room Wall Panel")
    eval_t3 = t3 + 2.0
    assert (
        fabric.resolve_nearest_person_for_scanner(
            panel_bt_mac,
            enter_m=1.2,
            exit_m=1.6,
            current_person_id="person.alex",
            now=eval_t3,
        )
        is None
    )
    assert alex_trk.filtered_distance_for_scanner(panel_bt_mac, eval_t3 + STALE_PROXY_SECONDS + 5.0) is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_companion_app_ble_transmitter_discovery_dedupe_and_major_minor_isolation(
    hass: Any,
) -> None:
    """Verify HA Companion App 1-click phone discovery, 6x iBeacon dedupe, ref_power seed, Major:Minor isolation, and 0 ms sync."""
    await prepare_latter_dependencies(hass)
    f1 = ensure_floor(hass, "Ground Level", floor_id="floor_1", level=1)
    ensure_area(hass, "Living Room", area_id="living_room", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room"),
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
        ],
    )

    phone_uuid = "008fd71e-a43a-4ab4-8e02-f969133f8380"
    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            phone_uuid,
            rssi=-53,
            source="AA:BB:CC:00:00:22",
            obs_time=t0,
            address="5C:11:22:33:A1:B2",
            major=100,
            minor=1,
            tx_power_1m=-56,
        ),
    )

    phone_dev = register_device(
        hass,
        config_entry_id="mobile_app_pixel9",
        entry_domain="mobile_app",
        identifiers={("mobile_app", "pixel_9_pro_alex")},
        name="Alex's Pixel 9",
        manufacturer="Latter",
        model="Pixel 9 Pro",
    )
    emitter_eid = "sensor.alexs_pixel_9_ble_transmitter"
    register_entity(
        hass,
        emitter_eid,
        platform="mobile_app",
        config_entry_id="mobile_app_pixel9",
        device_id=phone_dev.id,
        unique_id="pixel_9_pro_alex_ble_emitter",
        original_name="BLE Transmitter",
    )
    hass.states.async_set(
        emitter_eid,
        "Transmitting",
        {
            "friendly_name": "Alex's Pixel 9 BLE Transmitter",
            "id": f"{phone_uuid}-100-1",
            "Measured power": -56,
        },
    )

    for idx, rot_hex in enumerate(("A1B2", "C3D4", "E5F6"), start=1):
        _register_ibeacon_tracker_pair(
            hass,
            entry_id="entry_ibeacon",
            ident=f"{phone_uuid}_100_1_{rot_hex}",
            name=f"Beacon {rot_hex}",
            slug_base=f"beacon_{rot_hex.lower()}",
            beacon_uuid=phone_uuid,
            major=100,
            minor=1,
            rssi=-60 - idx,
            source="AA:BB:CC:00:00:22",
        )

    discovered = get_discovered_ble_candidates(hass, set(), set())
    assert len(discovered) == 1
    cand = discovered[0]
    assert cand["title"] == "Alex's Pixel 9"
    assert cand["target_address"] == emitter_eid
    assert "HA Companion App" in cand["kind"]
    assert phone_uuid in cand["kind"] and "100:1" in cand["kind"]
    assert cand["rssi"] == -53 and cand["area_name"] == "Kitchen"
    assert "scanner" not in cand

    tag_uuid = "e2c56db5-dffb-48d2-b060-d0f5a71096e1"
    for rot_hex, rssi_v in (("1A2B", -68), ("3C4D", -59)):
        _register_ibeacon_tracker_pair(
            hass,
            entry_id="entry_ibeacon",
            ident=f"{tag_uuid}_1_9_{rot_hex}",
            name=f"Blue Charm Keys {rot_hex}",
            slug_base=f"blue_charm_keys_{rot_hex.lower()}",
            beacon_uuid=tag_uuid,
            major=1,
            minor=9,
            rssi=rssi_v,
        )

    disc_with_tag = get_discovered_ble_candidates(hass, set(), {emitter_eid})
    assert len(disc_with_tag) == 1
    assert disc_with_tag[0]["title"] == "Blue Charm Keys"
    assert disc_with_tag[0]["target_address"].startswith("device_tracker.")
    assert "iBeacon Tag" in disc_with_tag[0]["kind"]

    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_comp",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "alexs_pixel_9",
                    CONF_BLE_TARGET_ADDRESS: emitter_eid,
                    CONF_ASSIGNED_PERSON: "person.alex",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_pixel9",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Alex's Pixel 9",
                unique_id=f"tag_{emitter_eid}",
            )
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    assert describe_ble_target_model(hass, emitter_eid) == "Pixel 9 Pro (HA Companion App)"
    coord = entry.runtime_data.coordinators["sub_pixel9"]
    studio_payload = build_studio_state_payload(hass, coord)
    sys_dev_row = next(d for d in studio_payload["system_devices"] if d["subentry_id"] == "sub_pixel9")
    assert sys_dev_row["model_label"] == "Pixel 9 Pro (HA Companion App)"

    tracker = coord.presence.ble_tracker
    assert tracker is not None
    assert tracker.detected_ref_power_dbm == -56.0
    assert tracker.effective_ref_power_dbm == -56.0
    assert tracker.current_area_id == "kitchen"

    # Foreign minor=2 sharing UUID in Living Room is rejected; matching minor=1 switches cleanly
    t1 = t0 + 6.0
    tracker._last_switch_monotonic = t0 - 20.0
    for step in range(4):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                phone_uuid,
                rssi=-38,
                source="AA:BB:CC:00:00:11",
                obs_time=t1 + step * 0.3,
                address="6E:AA:BB:CC:DD:02",
                major=100,
                minor=2,
            ),
        )
    await hass.async_block_till_done()
    assert tracker.current_area_id == "kitchen"

    for step in range(4):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                phone_uuid,
                rssi=-42,
                source="AA:BB:CC:00:00:11",
                obs_time=t1 + 2.0 + step * 0.3,
                address="7A:11:22:33:44:01",
                major=100,
                minor=1,
                tx_power_1m=-56,
            ),
        )
    assert tracker.current_area_id == "living_room"
    assert tracker.detected_ref_power_dbm == -56.0

    # `major=0, minor=0` updates in 0 ms via `state_changed`
    assert parse_ibeacon_identity(f"{phone_uuid}-0-0") == (
        phone_uuid.replace("-", ""),
        0,
        0,
    )
    hass.states.async_set(
        emitter_eid,
        "Transmitting",
        {
            "friendly_name": "Alex's Pixel 9 BLE Transmitter",
            "id": f"{phone_uuid}-0-0",
            "Measured power": -54,
        },
    )
    await hass.async_block_till_done()
    assert tracker._resolve_beacon_major_minor() == (0, 0)
    assert tracker.detected_ref_power_dbm == -54.0

    tracker._last_switch_monotonic = t0 - 30.0
    t2 = t1 + 10.0
    for idx_m, (bad_maj, bad_min) in enumerate(((100, 1), (0, 1))):
        for step in range(3):
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    phone_uuid,
                    rssi=-37,
                    source="AA:BB:CC:00:00:22",
                    obs_time=t2 + idx_m * 1.0 + step * 0.2,
                    address="7B:99:88:77:66:55",
                    major=bad_maj,
                    minor=bad_min,
                    tx_power_1m=-54,
                ),
            )
    assert tracker.current_area_id == "living_room"

    for step in range(4):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                phone_uuid,
                rssi=-40,
                source="AA:BB:CC:00:00:22",
                obs_time=t2 + 3.0 + step * 0.3,
                address="7C:55:44:33:22:11",
                major=0,
                minor=0,
                tx_power_1m=-54,
            ),
        )
    assert tracker.current_area_id == "kitchen"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_private_ble_device_irk_vendor_and_device_type_fingerprinting(
    hass: Any,
) -> None:
    """Verify Private BLE Device (IRK) live vendor/device-type classification and device_id deduplication."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    await seed_ble_proxies(hass, [("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room")])

    irk_cases = [
        (
            "sam_iphone",
            "Sam's iPhone",
            "51:AA:BB:CC:DD:01",
            {0x004C: bytes([0x10, 0x05, 0x0B, 0x1C, 0xAA])},
            {},
            (),
            -52,
            "Apple iPhone, Watch, or iPad (Private BLE)",
        ),
        (
            "alex_airpods",
            "Alex AirPods Pro",
            "52:AA:BB:CC:DD:02",
            {0x004C: bytes([0x07, 0x19, 0x01, 0x0E, 0x20])},
            {},
            (),
            -61,
            "Apple AirPods or Beats (Private BLE)",
        ),
        (
            "galaxy_watch",
            "Galaxy Watch",
            "53:AA:BB:CC:DD:03",
            {0x0075: bytes([0x42, 0x04, 0x01, 0x80])},
            {},
            (),
            -58,
            "Samsung Galaxy Phone or Watch (Private BLE)",
        ),
        (
            "guest_pixel",
            "Guest Pixel",
            "54:AA:BB:CC:DD:04",
            {0x00E0: bytes([0x01, 0x02, 0x03])},
            {},
            (),
            -64,
            "Android / Pixel Phone (Private BLE)",
        ),
        (
            "fastpair_phone",
            "FastPair Android",
            "55:AA:BB:CC:DD:05",
            {},
            {"0000fe2c-0000-1000-8000-00805f9b34fb": b"\x00\x11\x22"},
            ("0000fe2c-0000-1000-8000-00805f9b34fb",),
            -66,
            "Android / Pixel Phone (Private BLE)",
        ),
    ]

    for slug, title, rpa_mac, mfg_data, svc_data, svc_uuids, rssi_val, _expected in irk_cases:
        p_dev = register_device(
            hass,
            config_entry_id=f"pble_{slug}",
            entry_domain="private_ble_device",
            identifiers={("private_ble_device", f"irk_{slug}")},
            name=title,
            manufacturer="Latter",
        )
        dt_eid = f"device_tracker.{slug}"
        dist_eid = f"sensor.{slug}_estimated_distance"
        register_entity(
            hass,
            dt_eid,
            platform="private_ble_device",
            config_entry_id=f"pble_{slug}",
            device_id=p_dev.id,
            unique_id=f"irk_{slug}_tracker",
            original_name=title,
        )
        register_entity(
            hass,
            dist_eid,
            platform="private_ble_device",
            config_entry_id=f"pble_{slug}",
            device_id=p_dev.id,
            unique_id=f"irk_{slug}_estimated_distance",
            original_name=f"{title} Estimated Distance",
        )
        hass.states.async_set(dt_eid, "home", {"friendly_name": title, "current_address": rpa_mac})
        hass.states.async_set(dist_eid, "1.8", {"friendly_name": f"{title} Estimated Distance"})
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                "",
                rssi=rssi_val,
                source="AA:BB:CC:00:00:11",
                address=rpa_mac,
                service_data=svc_data,
                service_uuids=list(svc_uuids),
                extra_mfg=mfg_data,
            ),
        )

    candidates = get_discovered_ble_candidates(hass, set(), set())
    assert len(candidates) == len(irk_cases)
    by_target = {c["target_address"]: c for c in candidates}

    for slug, title, _rpa_mac, _mfg, _svc, _uuids, rssi_val, expected_kind in irk_cases:
        dt_eid = f"device_tracker.{slug}"
        row = by_target[dt_eid]
        assert row["title"] == title
        assert row["kind"] == expected_kind
        assert row["rssi"] == rssi_val
        assert row["area_name"] == "Living Room"
        assert describe_ble_target_model(hass, dt_eid) == expected_kind


async def test_local_ble_tag_fingerprinting_rolling_eid_exclusion_and_tile_ble_dedupe(
    hass: Any,
) -> None:
    """Verify Tile/iTag/Shelly/RuuviTag classification, FMDN/Find My rolling-EID exclusion, and `tile_ble` dedupe."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Kitchen", area_id="kitchen")
    await seed_ble_proxies(hass, [("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen")])

    tile_int_mac = "DC:11:22:33:E4:99"
    ambient_packets = [
        (
            "DC:11:22:33:E4:12",
            -55,
            "",
            {},
            {"0000feed-0000-1000-8000-00805f9b34fb": b"\x02\x00\xaa\xbb"},
            ["0000feed-0000-1000-8000-00805f9b34fb"],
        ),
        (
            tile_int_mac,
            -52,
            "",
            {},
            {"0000feed-0000-1000-8000-00805f9b34fb": b"\x02\x00\xaa\xbb"},
            ["0000feed-0000-1000-8000-00805f9b34fb"],
        ),
        (
            "FF:EE:DD:CC:BB:09",
            -62,
            "iTAG   ",
            {},
            {},
            ["0000ffe0-0000-1000-8000-00805f9b34fb"],
        ),
        (
            "38:39:8F:AA:BB:77",
            -58,
            "SBBT-002C",
            {0x0B9A: b"\x01\x00"},
            {"0000fcd2-0000-1000-8000-00805f9b34fb": b"\x40\x01\x64\x3a\x01"},
            [],
        ),
        (
            "CB:B8:33:4C:88:4F",
            -65,
            "",
            {0x0499: b"\x05\x12\xfc\x53\x94\xc3\x7c"},
            {},
            [],
        ),
        # Excluded Google FMDN rolling EID & separated Apple Find My / AirTag
        (
            "4A:91:00:E1:D2:40",
            -47,
            "",
            {},
            {"0000feaa-0000-1000-8000-00805f9b34fb": bytes([0x40]) + b"\xab" * 20},
            ["0000feaa-0000-1000-8000-00805f9b34fb"],
        ),
        (
            "7E:22:44:66:88:12",
            -45,
            "",
            {0x004C: bytes([0x12, 0x19, 0x10]) + b"\xcd" * 24},
            {},
            [],
        ),
    ]
    for addr, rssi_val, name_val, mfg_val, svc_val, uuids_val in ambient_packets:
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                "",
                rssi=rssi_val,
                source="AA:BB:CC:00:00:22",
                address=addr,
                local_name=name_val,
                service_data=svc_val,
                service_uuids=uuids_val,
                extra_mfg=mfg_val,
            ),
        )

    # Register native HA 2026.12 `tile_ble` device + `device_tracker` entity for `tile_int_mac`
    tile_dev = register_device(
        hass,
        config_entry_id="entry_tile_ble",
        entry_domain="tile_ble",
        identifiers={("tile_ble", tile_int_mac.lower())},
        connections={("bluetooth", tile_int_mac.lower())},
        name="Backpack Tile",
        manufacturer="Tile",
        model="Mate",
    )
    tile_eid = "device_tracker.backpack_tile"
    register_entity(
        hass,
        tile_eid,
        platform="tile_ble",
        config_entry_id="entry_tile_ble",
        device_id=tile_dev.id,
        unique_id=f"tile_ble_{tile_int_mac.lower()}",
        original_name="Backpack Tile",
    )
    hass.states.async_set(tile_eid, "home", {"friendly_name": "Backpack Tile", "source_type": "bluetooth_le"})

    candidates = get_discovered_ble_candidates(hass, set(), set())
    by_addr = {c["target_address"]: c for c in candidates}

    assert "4A:91:00:E1:D2:40" not in by_addr
    assert "7E:22:44:66:88:12" not in by_addr
    assert tile_int_mac not in by_addr
    assert len(candidates) == 5

    for target, exp_kind, exp_title in (
        ("DC:11:22:33:E4:12", "Tile Tracker", "Tile Tracker E4:12"),
        (tile_eid, "Tile Tracker", "Backpack Tile"),
        ("FF:EE:DD:CC:BB:09", "iTag Keychain Tag", "iTAG"),
        ("38:39:8F:AA:BB:77", "Shelly BLU Tag (BTHome v2)", "SBBT-002C"),
        ("CB:B8:33:4C:88:4F", "RuuviTag Beacon", "RuuviTag 88:4F"),
    ):
        row = by_addr[target]
        assert row["kind"] == exp_kind
        assert row["title"] == exp_title
        assert row["area_name"] == "Kitchen"
        assert describe_ble_target_model(hass, target) == exp_kind
    assert by_addr[tile_eid]["rssi"] == -52


async def test_derive_device_beacon_uuid_rotation_and_override_precedence(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify deterministic per-Device UUIDv5 derivation, rotation, fallbacks, and explicit override precedence."""
    sys_uuid_a = "11111111-2222-4333-8444-555555555555"
    sys_uuid_b = "99999999-8888-4777-8666-555555555555"

    d1 = derive_device_beacon_uuid(sys_uuid_a, "AA:BB:CC:DD:EE:01")
    assert d1 == derive_device_beacon_uuid(sys_uuid_a.lower(), "  aa:bb:cc:dd:ee:01 ")
    assert d1 == d1.upper() == sys_uuid_a.upper() and len(d1) == 36
    assert d1 == derive_device_beacon_uuid(sys_uuid_a, "AA:BB:CC:DD:EE:02")
    assert d1 != derive_device_beacon_uuid(sys_uuid_b, "AA:BB:CC:DD:EE:01")
    assert derive_site_beacon_major("primary") == 1
    assert derive_device_beacon_minor("AA:BB:CC:DD:EE:01") != derive_device_beacon_minor(
        "AA:BB:CC:DD:EE:02"
    )
    for raw_sys, seed, expected in (
        ("", "aa:bb:cc:dd:ee:01", DEFAULT_BLE_BEACON_UUID),
        (DEFAULT_BLE_BEACON_UUID, "aa:bb:cc:dd:ee:01", DEFAULT_BLE_BEACON_UUID),
        (DEFAULT_BLE_BEACON_UUID.lower().replace("-", ""), "aa:bb:cc:dd:ee:01", DEFAULT_BLE_BEACON_UUID),
        ("not-a-valid-uuid", "aa:bb:cc:dd:ee:01", DEFAULT_BLE_BEACON_UUID),
        (sys_uuid_a, "   ", sys_uuid_a.upper()),
    ):
        assert derive_device_beacon_uuid(raw_sys, seed) == expected

    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    esp_1, mac_1 = make_esphome_device(
        hass, slug="pocket_one", mac="aa:bb:cc:dd:ee:11", name="Pocket One", area_id="living_room"
    )
    esp_2, mac_2 = make_esphome_device(
        hass, slug="pocket_two", mac="aa:bb:cc:dd:ee:22", name="Pocket Two", area_id="living_room"
    )
    esp_3, mac_3 = make_esphome_device(
        hass, slug="pocket_custom", mac="aa:bb:cc:dd:ee:33", name="Pocket Custom", area_id="living_room"
    )
    explicit_override_uuid = "AAAAAAAA-BBBB-4CCC-8DDD-EEEEEEEEEEEE"

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_uuid_derivation",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "pocket_one",
                    CONF_ESPHOME_DEVICE_ID: esp_1.id,
                    "mac": mac_1,
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_p1",
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket One",
                unique_id=mac_1,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "pocket_two",
                    CONF_ESPHOME_DEVICE_ID: esp_2.id,
                    "mac": mac_2,
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_p2",
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket Two",
                unique_id=mac_2,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "pocket_custom",
                    CONF_ESPHOME_DEVICE_ID: esp_3.id,
                    "mac": mac_3,
                    CONF_BLE_BEACON_UUID: explicit_override_uuid.lower(),
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_p3",
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket Custom",
                unique_id=mac_3,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "keys_fob",
                    CONF_BLE_TARGET_ADDRESS: "11:22:33:44:55:66",
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_fob",
                subentry_type=SUBENTRY_BLE_TAG,
                title="Keys Fob",
                unique_id="tag_11:22:33:44:55:66",
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    c1 = entry.runtime_data.coordinators["sub_p1"]
    c2 = entry.runtime_data.coordinators["sub_p2"]
    c3 = entry.runtime_data.coordinators["sub_p3"]
    c_tag = entry.runtime_data.coordinators["sub_fob"]

    calls_p1 = mock_service(hass, "esphome", "pocket_one_latter_set_beacon_uuid")
    calls_p2 = mock_service(hass, "esphome", "pocket_two_latter_set_beacon_uuid")

    get_global_config(hass)[CONF_SYSTEM_BLE_UUID] = sys_uuid_a
    for c in (c1, c2, c3):
        await c.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})

    assert c1.presence.ble_beacon_uuid == derive_device_beacon_uuid(sys_uuid_a, mac_1)
    assert c2.presence.ble_beacon_uuid == derive_device_beacon_uuid(sys_uuid_a, mac_2)
    assert c1.presence.ble_beacon_uuid == c2.presence.ble_beacon_uuid == sys_uuid_a.upper()
    assert c1.presence.ble_beacon_major == c2.presence.ble_beacon_major == 1
    assert c1.presence.ble_beacon_minor != c2.presence.ble_beacon_minor
    assert c3.presence.ble_beacon_uuid == explicit_override_uuid
    assert c_tag.presence.ble_beacon_uuid == sys_uuid_a
    assert (
        c1.presence.ble_tracker is not None
        and c1.presence.ble_tracker.beacon_uuid == c1.presence.ble_beacon_uuid
    )
    assert (
        c2.presence.ble_tracker is not None
        and c2.presence.ble_tracker.beacon_uuid == c2.presence.ble_beacon_uuid
    )
    assert calls_p1[-1].data == {
        "uuid": c1.presence.ble_beacon_uuid,
        "major": 1,
        "minor": c1.presence.ble_beacon_minor,
    }
    assert calls_p2[-1].data == {
        "uuid": c2.presence.ble_beacon_uuid,
        "major": 1,
        "minor": c2.presence.ble_beacon_minor,
    }

    await c1.prefs.async_handle_device_hello(
        "77",
        {
            "v": 2,
            "contract": 1,
            "board": "waveshare_s3_175c",
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "touch": 1,
            "audio": 1,
            "mic": 1,
            "spk": 1,
            "imu": 1,
            "battery": 1,
            "stationary": 0,
            "wearable": 0,
            "beacon": {"uuid": sys_uuid_a, "major": 1, "minor": 1},
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
    )
    await hass.async_block_till_done()
    c1 = entry.runtime_data.coordinators["sub_p1"]
    c2 = entry.runtime_data.coordinators["sub_p2"]
    c3 = entry.runtime_data.coordinators["sub_p3"]
    assert c1.presence.ble_tracker is not None
    assert c1.presence.ble_tracker._target_uuid_hex == c1.presence.ble_beacon_uuid.replace("-", "").lower()

    default_trk = LatterNativeBleTracker(
        hass,
        beacon_uuid=DEFAULT_BLE_BEACON_UUID,
        device_slug="default_manifest_probe",
        on_area_detected=lambda _a, _s: None,
    )
    default_trk.update_manifest_beacon({"uuid": sys_uuid_a, "major": 1, "minor": 1})
    assert default_trk._target_uuid_hex == sys_uuid_a.replace("-", "").lower()
    assert default_trk.owns_bound_mac_int(None) is False

    c1.prefs.update_device_config(
        {**c1.device_data, CONF_BLE_BEACON_UUID: DEFAULT_BLE_BEACON_UUID.lower().replace("-", "")}
    )
    assert c1.presence.ble_beacon_uuid == derive_device_beacon_uuid(sys_uuid_a, mac_1)

    for auto_val in (
        c1.presence.ble_beacon_uuid.lower(),
        DEFAULT_BLE_BEACON_UUID.lower().replace("-", ""),
    ):
        await _cmd_save_device_config(
            hass,
            c1,
            {"config": {CONF_BLE_BEACON_UUID: auto_val}},
            get_global_config(hass),
            {},
        )
        assert c1.device_data.get(CONF_BLE_BEACON_UUID) == ""

    manual_uuid = "BBBBBBBB-CCCC-4DDD-8EEE-FFFFFFFFFFFF"
    await _cmd_save_device_config(
        hass, c1, {"config": {CONF_BLE_BEACON_UUID: manual_uuid}}, get_global_config(hass), {}
    )
    assert c1.presence.ble_beacon_uuid == manual_uuid
    await _cmd_save_device_config(
        hass, c1, {"config": {CONF_BLE_BEACON_UUID: ""}}, get_global_config(hass), {}
    )
    assert c1.presence.ble_beacon_uuid == derive_device_beacon_uuid(sys_uuid_a, mac_1)

    get_global_config(hass)[CONF_SYSTEM_BLE_UUID] = sys_uuid_b
    for c in (c1, c2, c3):
        await c.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})
    assert c1.presence.ble_beacon_uuid == derive_device_beacon_uuid(sys_uuid_b, mac_1)
    assert c2.presence.ble_beacon_uuid == derive_device_beacon_uuid(sys_uuid_b, mac_2)
    assert c1.presence.ble_tracker.beacon_uuid == c1.presence.ble_beacon_uuid
    assert c3.presence.ble_beacon_uuid == explicit_override_uuid

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_identical_s3_and_consecutive_4mac_batch_foreign_mac_exclusion(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify identical S3 trackers, consecutive Espressif 4-MAC blocks, and ambiguous bound MACs never cross-contaminate."""
    await prepare_latter_dependencies(hass)
    for area_name, area_id in (
        ("Living Room", "living_room"),
        ("Kitchen", "kitchen"),
        ("Bedroom", "bedroom"),
    ):
        ensure_area(hass, area_name, area_id=area_id)
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room"),
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
            ("bed_proxy", "aa:bb:cc:00:00:33", "Bedroom Proxy", "bedroom"),
        ],
    )

    shared_uuid = "12345678-1234-4678-8ABC-DEF012345678"
    esp_1, _ = make_esphome_device(
        hass, slug="pocket_alpha", mac="aa:bb:cc:dd:10:01", name="Pocket Alpha", area_id="living_room"
    )
    esp_2, _ = make_esphome_device(
        hass, slug="pocket_beta", mac="aa:bb:cc:dd:20:01", name="Pocket Beta", area_id="kitchen"
    )
    ble_mac_1, ble_mac_2 = "AA:BB:CC:DD:10:03", "AA:BB:CC:DD:20:03"

    tracker_1 = LatterNativeBleTracker(
        hass,
        beacon_uuid=shared_uuid,
        device_slug="pocket_alpha",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_1.id,
        manifest_beacon={"uuid": shared_uuid, "major": 1, "minor": 1},
    )
    tracker_2 = LatterNativeBleTracker(
        hass,
        beacon_uuid=shared_uuid,
        device_slug="pocket_beta",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_2.id,
        manifest_beacon={"uuid": shared_uuid, "major": 1, "minor": 1},
    )
    phone_uuid = "87654321-4321-4765-8CBA-098765432100"
    phone_tracker = LatterNativeBleTracker(
        hass,
        beacon_uuid=phone_uuid,
        device_slug="roaming_phone",
        on_area_detected=lambda _a, _s: None,
        target_address=f"{phone_uuid}-100-1",
    )
    hass.states.async_set(
        "device_tracker.sam_watch",
        "home",
        {"friendly_name": "Sam Watch", "current_address": "51:AA:BB:CC:DD:99"},
    )
    rpa_tracker = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="sam_watch",
        on_area_detected=lambda _a, _s: None,
        target_address="device_tracker.sam_watch",
    )

    fabric = get_ble_fabric(hass)
    for trk in (tracker_1, tracker_2, phone_tracker, rpa_tracker):
        trk.async_start()
    try:
        t0 = time.monotonic()
        for addr, src, rssi_v, dt_s in (
            (ble_mac_1, "AA:BB:CC:00:00:11", -48, 0.0),
            (ble_mac_2, "AA:BB:CC:00:00:22", -49, 0.1),
            ("51:AA:BB:CC:DD:99", "AA:BB:CC:00:00:33", -46, 0.15),
        ):
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    shared_uuid, rssi=rssi_v, source=src, obs_time=t0 + dt_s, address=addr
                ),
            )
        assert tracker_1.current_area_id == "living_room" and tracker_1.packets_seen == 1
        assert ble_mac_2 not in tracker_1.matched_ble_addresses
        assert tracker_2.current_area_id == "kitchen" and tracker_2.packets_seen == 1
        assert ble_mac_1 not in tracker_2.matched_ble_addresses
        assert rpa_tracker.current_area_id == "bedroom" and rpa_tracker.packets_seen == 1

        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                phone_uuid,
                rssi=-52,
                source="AA:BB:CC:00:00:33",
                obs_time=t0 + 0.2,
                address="6E:44:55:66:77:88",
                major=100,
                minor=1,
            ),
        )
        assert phone_tracker.current_area_id == "bedroom" and phone_tracker.packets_seen == 1

        tracker_2._last_switch_monotonic = t0 - 20.0
        for step in range(3):
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    shared_uuid,
                    rssi=-36,
                    source="AA:BB:CC:00:00:11",
                    obs_time=t0 + 1.0 + step * 0.3,
                    address=ble_mac_1,
                ),
            )
        assert tracker_1.packets_seen == 4
        assert tracker_2.packets_seen == 1 and tracker_2.current_area_id == "kitchen"

        tracker_2._scanner_states.clear()
        tracker_2._last_adv_ts_by_scanner.clear()
        tracker_2._matched_ble_addresses.clear()
        tracker_2.current_area_id = None
        tracker_2.packets_seen = 0
        fabric.seed_tracker_from_scanners_once(tracker_2)
        assert tracker_2.packets_seen == 1 and tracker_2.current_area_id == "kitchen"
        assert ble_mac_2 in tracker_2.matched_ble_addresses
        assert ble_mac_1 not in tracker_2.matched_ble_addresses
    finally:
        for trk in (tracker_1, tracker_2, phone_tracker, rpa_tracker):
            trk.async_stop()

    # Consecutive Espressif 4-MAC blocks (`:00` vs `:04`) + overlapping bound MAC disambiguation
    sys_uuid = "55555555-6666-4777-8888-999999999999"
    mac_a, ble_a = "aa:bb:cc:dd:ee:00", "AA:BB:CC:DD:EE:02"
    mac_b, ble_b = "aa:bb:cc:dd:ee:04", "AA:BB:CC:DD:EE:06"
    uuid_a, uuid_b = derive_device_beacon_uuid(sys_uuid, mac_a), derive_device_beacon_uuid(sys_uuid, mac_b)
    minor_a = derive_device_beacon_minor(mac_a)
    minor_b = derive_device_beacon_minor(mac_b, reserved_minors={minor_a})
    esp_a, _ = make_esphome_device(
        hass, slug="batch_pocket_a", mac=mac_a, name="Batch A", area_id="living_room"
    )
    esp_b, _ = make_esphome_device(hass, slug="batch_pocket_b", mac=mac_b, name="Batch B", area_id="kitchen")

    tracker_a = LatterNativeBleTracker(
        hass,
        beacon_uuid=uuid_a,
        device_slug="batch_pocket_a",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_a.id,
        manifest_beacon={"uuid": uuid_a, "major": 1, "minor": minor_a},
        expected_major=1,
        expected_minor=minor_a,
    )
    tracker_b = LatterNativeBleTracker(
        hass,
        beacon_uuid=uuid_b,
        device_slug="batch_pocket_b",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_b.id,
        manifest_beacon={"uuid": uuid_b, "major": 1, "minor": minor_b},
        expected_major=1,
        expected_minor=minor_b,
    )
    tracker_a.async_start()
    tracker_b.async_start()
    try:
        assert ble_a in tracker_a.target_macs_formatted and ble_a not in tracker_b.target_macs_formatted
        assert ble_b in tracker_b.target_macs_formatted and ble_b not in tracker_a.target_macs_formatted

        tb = time.monotonic()
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                uuid_a, rssi=-47, source="AA:BB:CC:00:00:11", obs_time=tb, address=ble_a, minor=minor_a
            ),
        )
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                uuid_b, rssi=-49, source="AA:BB:CC:00:00:22", obs_time=tb + 0.1, address=ble_b, minor=minor_b
            ),
        )
        assert tracker_a.current_area_id == "living_room" and tracker_b.current_area_id == "kitchen"

        ble_a_int = mac_to_int(ble_a)
        assert ble_a_int is not None
        tracker_b._target_mac_ints.add(ble_a_int)
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                uuid_a, rssi=-40, source="AA:BB:CC:00:00:11", obs_time=tb + 1.0, address=ble_a, minor=minor_a
            ),
        )
        assert tracker_a.packets_seen == 2 and tracker_b.packets_seen == 1
        assert ble_a not in tracker_b.matched_ble_addresses

        tracker_b._scanner_states.clear()
        tracker_b._last_adv_ts_by_scanner.clear()
        tracker_b._matched_ble_addresses.clear()
        tracker_b.current_area_id = None
        tracker_b.packets_seen = 0
        fabric.seed_tracker_from_scanners_once(tracker_b)
        assert tracker_b.packets_seen == 1 and tracker_b.current_area_id == "kitchen"
        assert tracker_b.matched_ble_addresses == [ble_b]
    finally:
        tracker_a.async_stop()
        tracker_b.async_stop()


async def test_identical_p4_c6_devices_isolated_by_derived_uuid_and_suppressed_from_discovery(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify two identical ESP32-P4+C6 devices isolate via derived UUIDs and are suppressed in Studio BLE discovery."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    ensure_area(hass, "Kitchen", area_id="kitchen")
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Room Proxy", "living_room"),
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
        ],
    )

    sys_uuid = "49BDD15E-2D6F-417C-B0C2-4E39EB0AF1DF"
    p4_mac_1, c6_mac_1 = "e8:f6:0a:e8:a4:01", "E8:3D:C1:D2:46:11"
    p4_mac_2, c6_mac_2 = "e8:f6:0a:e8:a4:02", "E8:3D:C1:D2:46:22"
    esp_1, _ = make_esphome_device(
        hass, slug="remote_one", mac=p4_mac_1, name="Remote One", area_id="living_room", stationary=0
    )
    esp_2, _ = make_esphome_device(
        hass, slug="remote_two", mac=p4_mac_2, name="Remote Two", area_id="kitchen", stationary=0
    )
    p4_manifest = {
        "v": 2,
        "contract": 1,
        "board": "waveshare_p4_35",
        "w": 320,
        "h": 480,
        "shape": "square",
        "display": 1,
        "touch": 1,
        "audio": 1,
        "mic": 1,
        "spk": 1,
        "imu": 0,
        "battery": 1,
        "stationary": 0,
        "wearable": 0,
        "ips": 1,
        "chip": "ESP32-P4",
        "psram_mb": 32,
        "beacon": {"major": 1, "minor": 4},
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
    }
    for sub_id in ("sub_r1", "sub_r2"):
        await seed_device_hello_manifest(hass, sub_id, p4_manifest)

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_p4_isolation",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "remote_one",
                    CONF_ESPHOME_DEVICE_ID: esp_1.id,
                    "mac": p4_mac_1,
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_r1",
                subentry_type=SUBENTRY_DEVICE,
                title="Remote One",
                unique_id=p4_mac_1,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "remote_two",
                    CONF_ESPHOME_DEVICE_ID: esp_2.id,
                    "mac": p4_mac_2,
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_r2",
                subentry_type=SUBENTRY_DEVICE,
                title="Remote Two",
                unique_id=p4_mac_2,
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    c1 = entry.runtime_data.coordinators["sub_r1"]
    c2 = entry.runtime_data.coordinators["sub_r2"]
    get_global_config(hass)[CONF_SYSTEM_BLE_UUID] = sys_uuid
    await c1.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})
    await c2.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})

    uuid_1, uuid_2 = c1.presence.ble_beacon_uuid, c2.presence.ble_beacon_uuid
    assert uuid_1 == derive_device_beacon_uuid(sys_uuid, p4_mac_1)
    assert uuid_2 == derive_device_beacon_uuid(sys_uuid, p4_mac_2)
    assert uuid_1 == uuid_2 == sys_uuid.upper()
    assert c1.presence.ble_beacon_minor != c2.presence.ble_beacon_minor

    t0 = time.monotonic()
    for u_val, maj_v, min_v, src, addr, name, dt_s in (
        (
            uuid_1,
            c1.presence.ble_beacon_major,
            c1.presence.ble_beacon_minor,
            "AA:BB:CC:00:00:11",
            c6_mac_1,
            "Latter C6 Beacon One",
            0.0,
        ),
        (
            uuid_2,
            c2.presence.ble_beacon_major,
            c2.presence.ble_beacon_minor,
            "AA:BB:CC:00:00:22",
            c6_mac_2,
            "Latter C6 Beacon Two",
            0.1,
        ),
    ):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                u_val,
                rssi=-48,
                source=src,
                obs_time=t0 + dt_s,
                address=addr,
                major=maj_v,
                minor=min_v,
                local_name=name,
            ),
        )
    assert c1.presence.ble_tracker is not None and c1.presence.ble_tracker.current_area_id == "living_room"
    assert c1.presence.ble_tracker.matched_ble_addresses == [c6_mac_1]
    assert c2.presence.ble_tracker is not None and c2.presence.ble_tracker.current_area_id == "kitchen"
    assert c2.presence.ble_tracker.matched_ble_addresses == [c6_mac_2]

    for idx, (m_uuid, tag_slug) in enumerate(
        (
            (uuid_1, "latter_c6_1"),
            (uuid_2, "latter_c6_2"),
            (DEFAULT_BLE_BEACON_UUID, "latter_default_new"),
            (sys_uuid, "latter_pre_upgrade_sys"),
        ),
        start=1,
    ):
        _register_ibeacon_tracker_pair(
            hass,
            entry_id="entry_ibeacon_p4",
            ident=f"{m_uuid.lower()}_1_4",
            name=f"Managed C6 {idx}",
            slug_base=tag_slug,
            beacon_uuid=m_uuid,
            major=1,
            minor=4,
            with_distance=False,
        )

    for u_val, src, addr, dt_s in (
        (DEFAULT_BLE_BEACON_UUID, "AA:BB:CC:00:00:11", "E8:3D:C1:D2:46:98", 0.15),
        (sys_uuid, "AA:BB:CC:00:00:22", "E8:3D:C1:D2:46:99", 0.18),
    ):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(u_val, rssi=-51, source=src, obs_time=t0 + dt_s, address=addr),
        )
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            "",
            rssi=-56,
            source="AA:BB:CC:00:00:22",
            obs_time=t0 + 0.2,
            address="DC:22:33:44:55:66",
            service_data={"0000feed-0000-1000-8000-00805f9b34fb": b"\x02\x00\xaa\xbb"},
            service_uuids=["0000feed-0000-1000-8000-00805f9b34fb"],
        ),
    )

    discovered_targets = {
        row["target_address"] for row in build_studio_state_payload(hass, c1)["discovered_ble_devices"]
    }
    for suppressed in (
        "device_tracker.latter_c6_1",
        "device_tracker.latter_c6_2",
        "device_tracker.latter_default_new",
        "device_tracker.latter_pre_upgrade_sys",
        c6_mac_1,
        c6_mac_2,
        "E8:3D:C1:D2:46:98",
        "E8:3D:C1:D2:46:99",
    ):
        assert suppressed not in discovered_targets
    assert "DC:22:33:44:55:66" in discovered_targets

    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_ble_math_edge_coercion_and_companion_tx_parsing() -> None:
    """Cover non-finite RSSI coercion, unparseable strings, and Companion TX fallback."""
    for bad_rssi in (
        None,
        True,
        float("nan"),
        float("inf"),
        float("-inf"),
        "nan",
        "inf",
        "-inf",
        "not-a-number",
        "",
    ):
        assert safe_rssi_int(bad_rssi) is None
    assert safe_rssi_int(-55.7) == -55
    assert safe_rssi_int("-62") == -62

    assert resolve_companion_tx_ref_power_dbm("bad_val", "ultraLow") == -81.0
    assert resolve_companion_tx_ref_power_dbm("bad_val", "unknown") is None
    assert resolve_companion_tx_ref_power_dbm(float("nan"), "low") == -75.0
    assert resolve_companion_tx_ref_power_dbm(-63, "ultraLow") == -63.0


async def test_area_fusion_edge_branches_and_confidence_modes(hass: Any) -> None:
    """Cover Area fusion exclusion, disabled sensors, occ_off penalty, closed-door boost, and any_or floor."""
    ensure_area(hass, "Kitchen", area_id="kitchen")
    ent_reg = er.async_get(hass)

    for eid, dc, st_val, disabled in (
        ("binary_sensor.kitchen_occ", "occupancy", "off", None),
        ("binary_sensor.kitchen_door", "door", "off", None),
        ("binary_sensor.kitchen_disabled_pir", "motion", "on", er.RegistryEntryDisabler.USER),
        ("binary_sensor.temp_cached_occ", "occupancy", "off", None),
    ):
        register_entity(
            hass,
            eid,
            platform="mqtt",
            config_entry_id="mqtt_kitchen",
            area_id="kitchen",
            original_device_class=dc,
            disabled_by=disabled,
        )
        hass.states.async_set(eid, st_val, {"device_class": dc})

    hass.states.async_set(
        "binary_sensor.unreg_latter_own",
        "on",
        {"fusion_mode": "weighted", "device_class": "occupancy"},
    )
    discover_area_fusion_sensors(hass, "kitchen")
    ent_reg.async_remove("binary_sensor.temp_cached_occ")
    hass.states.async_set(
        "binary_sensor.temp_cached_occ",
        "on",
        {"fusion_mode": "weighted", "device_class": "occupancy"},
    )

    sensors_list = [
        "sensor.not_binary_ignored",
        "binary_sensor.unreg_latter_own",
        "binary_sensor.kitchen_disabled_pir",
        "binary_sensor.kitchen_occ",
        "binary_sensor.kitchen_door",
    ]
    get_global_config(hass)[CONF_AREA_FUSION_CONFIG] = {
        "kitchen": {"mode": "weighted", "threshold_pct": 50, "sensors": sensors_list}
    }

    tracked = get_tracked_fusion_entity_ids(hass)
    assert {"binary_sensor.kitchen_occ", "binary_sensor.kitchen_door"} <= tracked
    assert tracked.isdisjoint(
        {"sensor.not_binary_ignored", "binary_sensor.unreg_latter_own", "binary_sensor.temp_cached_occ"}
    )

    occ_on, occ_off, motion_on, door_closed, available = discover_area_fusion_sensors(
        hass, "kitchen", sensors_list
    )
    assert (occ_on, occ_off, motion_on, door_closed) == (
        [],
        ["binary_sensor.kitchen_occ"],
        [],
        ["binary_sensor.kitchen_door"],
    )
    assert all(item["entity_id"] != "binary_sensor.kitchen_disabled_pir" for item in available)

    weighted_res = evaluate_area_sensor_fusion(hass, "kitchen", ble_present=True, best_rssi=-82)
    assert weighted_res["confidence_pct"] == 44 and weighted_res["is_occupied"] is False

    get_global_config(hass)[CONF_AREA_FUSION_CONFIG]["kitchen"]["mode"] = "any_or"
    any_or_res = evaluate_area_sensor_fusion(hass, "kitchen", ble_present=True, best_rssi=-82)
    assert any_or_res["is_occupied"] is True and any_or_res["confidence_pct"] == 75


async def test_ble_registry_parsing_classification_and_scanner_resolution(
    hass: Any,
) -> None:
    """Cover BLE registry parsing, vendor classification, floor fallbacks, and scanner-to-Area matching."""
    await ensure_bluetooth_manager(hass)
    for name, aid in (("Kitchen", "kitchen"), ("Garage", "garage"), ("Hallway", "hallway")):
        ensure_area(hass, name, area_id=aid)

    assert format_uuid_dashed("short") == "short"
    for bad_u16 in (None, True, "", [], 12.5, "abc", 70000):
        assert coerce_uint16(bad_u16) is None
    assert coerce_uint16(42.0) == 42
    assert mac_to_int("ZZ:ZZ:ZZ:ZZ:ZZ:ZZ") is None

    sample_uuid = "008fd71e-a43a-4ab4-8e02-f969133f8380"
    sample_hex = sample_uuid.replace("-", "")
    for non_ib in ("", "eddystone:001122", "bthome:001122"):
        assert parse_ibeacon_identity(non_ib) is None
    assert parse_ibeacon_identity(f"ibeacon:{sample_uuid}-10-20") == (sample_hex, 10, 20)

    for eid, uid in (
        ("device_tracker.ib_direct_uid", f"{sample_uuid}_10_20"),
        ("device_tracker.ib_prefix_uid", f"{sample_uuid}_10_20_A1B2"),
    ):
        ent = register_entity(hass, eid, platform="ibeacon", config_entry_id="entry_ib_reg", unique_id=uid)
        assert extract_ibeacon_entity_identity(hass, ent, None) == (sample_hex, 10, 20)

    assert (extract_uuid16("0xFEAA"), extract_uuid16("feed"), extract_uuid16("not-a-uuid")) == (
        "feaa",
        "feed",
        "",
    )
    assert normalize_mfg_map(
        {
            APPLE_COMPANY_ID: "not-bytes",  # type: ignore[dict-item]
            "bad_key": b"\x01\x02",  # type: ignore[dict-item]
            "0x0075": bytearray(b"\x03\x04"),  # type: ignore[dict-item]
        }
    ) == {SAMSUNG_COMPANY_ID: b"\x03\x04"}

    ed_uid_payload = bytes([0x00, 0xEC]) + bytes.fromhex("aabbccddeeff00112233112233445566")
    for name_v, mfg_v, svc_v, pble, expected_label in (
        ("", {MICROSOFT_COMPANY_ID: b"\x01\x02"}, {}, True, "Windows PC or Surface (Private BLE)"),
        ("", {}, {}, True, "Phone or Watch (Private BLE / IRK)"),
        ("", {}, {"0000feaa-0000-1000-8000-00805f9b34fb": ed_uid_payload}, False, "Eddystone-UID Beacon"),
        ("My Mac", {APPLE_COMPANY_ID: b"\x10"}, {}, False, "Named BLE device (Apple)"),
        ("My Galaxy", {SAMSUNG_COMPANY_ID: b"\x01"}, {}, False, "Named BLE device (Samsung)"),
        ("My Surface", {MICROSOFT_COMPANY_ID: b"\x01"}, {}, False, "Named BLE device (Windows PC)"),
        ("My Pixel", {GOOGLE_COMPANY_ID: b"\x01"}, {}, False, "Named BLE device (Google)"),
        ("Generic Sensor", {}, {}, False, "Named BLE device"),
    ):
        assert (
            classify_ble_advertisement_kind(name_v, mfg_v, svc_v, (), is_private_ble=pble) == expected_label
        )

    assert extract_adv_ref_power_dbm(MagicMock(tx_power=-62), {}, {}) == -62.0
    assert extract_adv_ref_power_dbm(MagicMock(tx_power=4), {}, {}) == -55.0
    assert extract_adv_ref_power_dbm(MagicMock(tx_power=99), {}, {}) is None
    assert extract_adv_ref_power_dbm(None, {}, {}) is None
    assert (
        extract_adv_ref_power_dbm(None, {}, {"0000feaa-0000-1000-8000-00805f9b34fb": ed_uid_payload}) == -61.0
    )

    assert resolve_floor_info(hass, "basement_west") == ("basement_west", "Basement West")
    empty_floor_reg = MagicMock(
        async_list_floors=MagicMock(return_value=[]),
        async_get_floor=MagicMock(return_value=None),
    )
    with patch("homeassistant.helpers.floor_registry.async_get", return_value=empty_floor_reg):
        assert has_configured_floors(hass) is False
        assert resolve_floor_info(hass, "upper_deck") == ("upper_deck", "Upper Deck")

    assert resolve_scanner_area_id(hass, "") is None
    assert _resolve_scanner_area_id_uncached(hass, "") is None

    get_global_config(hass)[CONF_BLE_AREA_SIGNATURES] = "invalid-non-dict"
    assert get_ble_signature_area_ids(hass) == set()
    get_global_config(hass)[CONF_BLE_AREA_SIGNATURES] = {}

    dev_ent_area = register_device(
        hass,
        config_entry_id="esp_ent_area",
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:00:00:40")},
        identifiers={("esphome", "aa:bb:cc:00:00:40")},
        name="Relay Node",
        area_id=None,
    )
    register_entity(
        hass,
        "sensor.relay_node_rssi",
        platform="esphome",
        config_entry_id="esp_ent_area",
        device_id=dev_ent_area.id,
        area_id="kitchen",
    )
    assert resolve_scanner_area_id(hass, "AA:BB:CC:00:00:40") == "kitchen"
    assert resolve_scanner_area_id(hass, "AA:BB:CC:00:00:42") == "kitchen"

    for ce_id, mac_v, dev_name in (
        ("esp_name_area", "aa:bb:cc:00:00:50", "Hallway Wall Proxy"),
        ("esp_unmapped_dev", "aa:bb:cc:00:00:60", "Mystery Box"),
    ):
        register_device(
            hass,
            config_entry_id=ce_id,
            connections={(dr.CONNECTION_NETWORK_MAC, mac_v)},
            identifiers={("esphome", mac_v)},
            name=dev_name,
            area_id=None,
        )
        assert resolve_scanner_area_id(hass, mac_v.upper()) is None

    register_device(
        hass,
        config_entry_id="esp_garage_name",
        identifiers={("esphome", "garage_sensor_id")},
        name="Garage Sensor",
        area_id="garage",
    )
    assert resolve_scanner_area_id(hass, "garage-sensor") == "garage"
    assert resolve_scanner_area_id(hass, "proxy-kitchen-north") is None

    alt_scanner = MagicMock(name="Kitchen Relay", details={"source": "AA:BB:CC:00:00:40"})
    with patch.object(bluetooth, "async_scanner_by_source", return_value=alt_scanner):
        assert resolve_scanner_area_id(hass, "relay_alias") == "kitchen"
    with patch.object(bluetooth, "async_scanner_by_source", side_effect=RuntimeError("bt down")):
        assert resolve_scanner_area_id(hass, "proxy-garage-east") is None


async def test_ble_discovery_eddystone_bthome_ibeacon_and_edge_paths(hass: Any) -> None:
    """Cover Eddystone-UID, multi-scanner backfill, BTHome/iBeacon/Private BLE target labels, and dedupe."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Kitchen", area_id="kitchen")
    ensure_area(hass, "Garage", area_id="garage")
    await seed_ble_proxies(
        hass,
        [
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
            ("gar_proxy", "aa:bb:cc:00:00:33", "Garage Proxy", "garage"),
        ],
    )

    t0 = time.monotonic()
    ed_ns_inst = "aabbccddeeff00112233112233445566"
    ed_payload = bytes([0x00, 0xEC]) + bytes.fromhex(ed_ns_inst)
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            "",
            rssi=-58,
            source="AA:BB:CC:00:00:22",
            obs_time=t0,
            address="EE:DD:00:11:22:33",
            service_data={"0000feaa-0000-1000-8000-00805f9b34fb": ed_payload},
        ),
    )

    for addr_pair, r_kit, name_kit, r_gar, name_gar in (
        ("DE:AD:BE:EF:00:01", -50, "", -70, "Backfill Alpha"),
        ("DE:AD:BE:EF:00:02", -70, "Backfill Beta", -50, ""),
    ):
        for src, rssi_v, lname in (
            ("AA:BB:CC:00:00:22", r_kit, name_kit),
            ("AA:BB:CC:00:00:33", r_gar, name_gar),
        ):
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    "", rssi=rssi_v, source=src, obs_time=t0, address=addr_pair, local_name=lname
                ),
            )

    live_ib_uuid = "22222222-3333-4444-5555-666666666666"
    for ib_u, rssi_v, addr_v, lname, svc_v, mfg_v, maj, min_v in (
        ("", -63, "AA:BB:CC:DD:EE:10", "AA-BB-CC-DD-EE-10", {}, {}, 1, 1),
        (
            "",
            -54,
            "38:39:8F:AA:BB:77",
            "SBBT-002C",
            {"0000fcd2-0000-1000-8000-00805f9b34fb": b"\x40\x01\x64\x3a\x01"},
            {0x0B9A: b"\x01\x00"},
            1,
            1,
        ),
        (live_ib_uuid, -57, "11:22:33:44:55:AA", "", {}, {}, 5, 6),
        ("", -61, "11:22:33:44:55:BB", "", {}, {APPLE_COMPANY_ID: b"\x10\x05\x01\x02"}, 1, 1),
    ):
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                ib_u,
                rssi=rssi_v,
                source="AA:BB:CC:00:00:22",
                obs_time=t0,
                address=addr_v,
                local_name=lname,
                service_data=svc_v,
                extra_mfg=mfg_v,
                major=maj,
                minor=min_v,
            ),
        )

    for raw_target, expected_model in (
        ("", "BLE beacon or tag"),
        ("bthome:abc", "BTHome v2 Tag"),
        ("eddystone:abc", "Eddystone-UID Beacon"),
        ("ibeacon:abc", "iBeacon Tag"),
        (ed_ns_inst.upper(), "Eddystone-UID Beacon"),
        (ed_ns_inst, "Eddystone-UID Beacon"),
        ("aabbccddeeff00112233", "Eddystone-UID Beacon"),
        (live_ib_uuid, "iBeacon Tag"),
        (f"{live_ib_uuid}-5-6", "iBeacon Tag"),
        ("not-a-valid-target", "BLE beacon or tag"),
        ("11:22:33:44:55:AA", "iBeacon Tag"),
        ("11:22:33:44:55:BB", "BLE beacon or tag"),
    ):
        assert describe_ble_target_model(hass, raw_target) == expected_model
    assert inspect_companion_ble_transmitter(hass, "sensor.missing_ble_transmitter") is None

    register_entity(
        hass,
        "sensor.orphan_bthome_signal_strength",
        platform="bthome",
        config_entry_id="bthome_orphan",
        unique_id="orphan_bthome_rssi",
    )
    hass.states.async_set(
        "sensor.orphan_bthome_signal_strength",
        "-68",
        {"friendly_name": "Orphan Bthome Signal Strength"},
    )
    assert describe_ble_target_model(hass, "sensor.orphan_bthome_signal_strength") == "BTHome v2 Tag"

    shelly_live_dev = register_device(
        hass,
        config_entry_id="bthome_shelly_live",
        entry_domain="bthome",
        connections={(dr.CONNECTION_BLUETOOTH, "38:39:8f:aa:bb:77")},
        identifiers={("bthome", "38:39:8f:aa:bb:77")},
        name="Shelly BLU Button",
        manufacturer="Shelly",
    )
    dr.async_get(hass).async_update_device(shelly_live_dev.id, name_by_user="Custom Shelly Tag")
    register_entity(
        hass,
        "binary_sensor.shelly_blu_button",
        platform="bthome",
        config_entry_id="bthome_shelly_live",
        device_id=shelly_live_dev.id,
        unique_id="shelly_blu_btn",
    )
    hass.states.async_set("binary_sensor.shelly_blu_button", "off", {})
    assert describe_ble_target_model(hass, "binary_sensor.shelly_blu_button") == "Shelly BLU Tag (BTHome v2)"

    shelly_off_dev = register_device(
        hass,
        config_entry_id="bthome_shelly_off",
        entry_domain="bthome",
        connections={("serial", "XYZ-99"), (dr.CONNECTION_BLUETOOTH, "38:39:8f:aa:bb:88")},
        identifiers={("bthome", "38:39:8f:aa:bb:88")},
        name="Shelly Offline",
        manufacturer="Shelly",
    )
    register_entity(
        hass,
        "binary_sensor.shelly_off_motion",
        platform="bthome",
        config_entry_id="bthome_shelly_off",
        device_id=shelly_off_dev.id,
        unique_id="shelly_off_motion",
    )
    assert describe_ble_target_model(hass, "binary_sensor.shelly_off_motion") == "Shelly BLU Tag (BTHome v2)"

    generic_bt_dev = register_device(
        hass,
        config_entry_id="bthome_gen_off",
        entry_domain="bthome",
        connections={(dr.CONNECTION_BLUETOOTH, "38:39:8f:aa:bb:99")},
        identifiers={("bthome", "38:39:8f:aa:bb:99")},
        name="Generic BTHome",
        manufacturer="VendorX",
    )
    register_entity(
        hass,
        "sensor.generic_bthome_battery",
        platform="bthome",
        config_entry_id="bthome_gen_off",
        device_id=generic_bt_dev.id,
        unique_id="generic_bthome_batt",
    )
    assert describe_ble_target_model(hass, "sensor.generic_bthome_battery") == "BTHome v2 Tag"

    for ignored_eid, plat, ce_id, uid in (
        ("switch.bthome_ignored_switch", "bthome", "bthome_gen_off", "bt_ignored_sw"),
        ("sensor.bthome_temperature", "bthome", "bthome_gen_off", "bt_ignored_temp"),
        ("sensor.pble_signal_ignored", "private_ble_device", "pble_misc", "pble_ignored_metric"),
    ):
        register_entity(hass, ignored_eid, platform=plat, config_entry_id=ce_id, unique_id=uid)

    register_entity(
        hass,
        "device_tracker.offline_pble",
        platform="private_ble_device",
        config_entry_id="pble_offline",
        unique_id="pble_offline_irk",
    )
    hass.states.async_set(
        "device_tracker.offline_pble",
        "not_home",
        {"friendly_name": "Offline Phone", "current_address": "59:AA:BB:CC:DD:01"},
    )
    assert describe_ble_target_model(hass, "device_tracker.offline_pble") == "Private BLE (phone or watch)"

    onb_pble_dev = register_device(
        hass,
        config_entry_id="pble_onb",
        entry_domain="private_ble_device",
        identifiers={("private_ble_device", "irk_onb")},
        name="Onboarded Watch",
    )
    for eid, uid in (
        ("device_tracker.onb_watch", "irk_onb_tracker"),
        ("sensor.onb_watch_estimated_distance", "irk_onb_dist"),
    ):
        register_entity(
            hass,
            eid,
            platform="private_ble_device",
            config_entry_id="pble_onb",
            device_id=onb_pble_dev.id,
            unique_id=uid,
        )
    hass.states.async_set("device_tracker.onb_watch", "home", {"current_address": "66:77:88:99:AA:BB"})

    register_entity(
        hass,
        "device_tracker.slug_skip_pble",
        platform="private_ble_device",
        config_entry_id="pble_slug_skip",
        unique_id="irk_slug_skip",
    )
    hass.states.async_set("device_tracker.slug_skip_pble", "home", {"friendly_name": "Already Tracked"})

    register_entity(
        hass,
        "device_tracker.generic_tracker",
        platform="esphome",
        config_entry_id="esp_gen_trk",
        unique_id="gen_trk_uid",
    )
    assert describe_ble_target_model(hass, "device_tracker.generic_tracker") == "Private BLE (phone or watch)"

    comp_uuid_a = "aaaaaaaa-1111-2222-3333-444444444444"
    comp_uuid_b = "bbbbbbbb-1111-2222-3333-444444444444"
    comp_uuid_c = "cccccccc-1111-2222-3333-444444444444"
    for eid, st_val, friendly, uid_attr in (
        (
            "sensor.sam_phone_ble_transmitter",
            "Transmitting",
            "Sam Phone BLE Transmitter",
            f"{comp_uuid_a}-1-1",
        ),
        ("sensor.pat_watch_ble_transmitter", "Transmitting", "Pat Watch", f"{comp_uuid_b}-1-2"),
        ("sensor.off_phone_ble_transmitter", "disabled", "Off Phone BLE Transmitter", f"{comp_uuid_c}-1-3"),
        (
            "sensor.skip_slug_ble_transmitter",
            "Transmitting",
            "Onb Comp BLE Transmitter",
            f"{comp_uuid_c}-2-4",
        ),
    ):
        register_entity(
            hass, eid, platform="mobile_app", config_entry_id="mobile_app_cov", unique_id=f"{eid}_ble_emitter"
        )
        hass.states.async_set(eid, st_val, {"friendly_name": friendly, "id": uid_attr})

    register_entity(
        hass,
        "device_tracker.mystery_ibeacon",
        platform="ibeacon",
        config_entry_id="entry_ib_cov",
        unique_id="no_uuid_here",
    )
    hass.states.async_set("device_tracker.mystery_ibeacon", "home", {"friendly_name": "Mystery Beacon"})
    assert describe_ble_target_model(hass, "device_tracker.mystery_ibeacon") == "iBeacon Tag"

    register_entity(
        hass,
        "device_tracker.live_ib_no_rssi",
        platform="ibeacon",
        config_entry_id="entry_ib_cov",
        unique_id=f"{live_ib_uuid}_5_6_ABCD",
    )
    hass.states.async_set("device_tracker.live_ib_no_rssi", "home", {"friendly_name": "Live Beacon"})

    candidates = get_discovered_ble_candidates(
        hass,
        onboarded_slugs={"onb_comp", "already_tracked"},
        onboarded_addresses={"", "   ", "device_tracker.onb_watch", "dddddddd-1111-2222-3333-444444444444"},
    )
    by_target = {c["target_address"]: c for c in candidates}

    assert by_target["sensor.sam_phone_ble_transmitter"]["title"] == "Sam Phone"
    assert by_target["sensor.pat_watch_ble_transmitter"]["title"] == "Pat Watch"
    for skipped in (
        "sensor.off_phone_ble_transmitter",
        "sensor.skip_slug_ble_transmitter",
        "device_tracker.onb_watch",
        "sensor.onb_watch_estimated_distance",
        "device_tracker.slug_skip_pble",
    ):
        assert skipped not in by_target

    assert by_target["binary_sensor.shelly_blu_button"]["title"] == "Custom Shelly Tag"
    assert by_target["binary_sensor.shelly_blu_button"]["kind"] == "Shelly BLU Tag (BTHome v2)"
    assert by_target["binary_sensor.shelly_blu_button"]["rssi"] == -54
    assert by_target["sensor.orphan_bthome_signal_strength"]["title"] == "Orphan Bthome"
    assert by_target["device_tracker.offline_pble"]["kind"] == "Phone or Watch (Private BLE / IRK)"
    assert by_target["device_tracker.mystery_ibeacon"]["kind"] == "iBeacon Tag"
    assert by_target["device_tracker.live_ib_no_rssi"]["rssi"] == -57
    assert by_target["device_tracker.live_ib_no_rssi"]["area_name"] == "Kitchen"
    assert ed_ns_inst.upper() in by_target
    assert by_target["DE:AD:BE:EF:00:01"]["title"] == "Backfill Alpha"
    assert by_target["DE:AD:BE:EF:00:02"]["title"] == "Backfill Beta"

    bad_scanner_1 = MagicMock(
        source="AA:BB:CC:00:00:22",
        discovered_devices_and_advertisement_data={"BAD:PAIR": ("only_one",), "": (MagicMock(), MagicMock())},
    )
    bad_scanner_1.name = "Kitchen Proxy"
    bad_scanner_2 = MagicMock(source="AA:BB:CC:00:00:22", discovered_devices_and_advertisement_data={})
    bad_scanner_2.name = "Kitchen Proxy Dup"
    with patch(
        "custom_components.latter.presence.ble_discovery.current_ble_scanners",
        return_value=[bad_scanner_1, bad_scanner_2],
    ):
        assert _index_live_ble_advertisements(hass).by_mac == {}

    ent_live_ib = er.async_get(hass).async_get("device_tracker.live_ib_no_rssi")
    assert ent_live_ib is not None
    ctx = _DiscoveryCtx(
        hass=hass,
        dev_reg=dr.async_get(hass),
        area_reg=ar.async_get(hass),
        live_index=_LiveBleIndex(),
        onboarded_slugs=set(),
        seen_targets={"device_tracker.live_ib_no_rssi"},
        onboarded_ibeacons=set(),
        onboarded_uuid_only=set(),
    )
    assert _consolidate_ibeacon_entities(ctx, [ent_live_ib]) == []


async def test_ble_fabric_ibeacon_events_matcher_fallbacks_and_away_tick(
    hass: Any, make_esphome_device: Any
) -> None:
    """Cover BleFabric matcher fallbacks, passive matching, away tick, Eddystone lifecycle, and malformed scanner seed."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Kitchen", area_id="kitchen")
    await seed_ble_proxies(hass, [("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen")])

    fabric = get_ble_fabric(hass)
    fabric.rebind_fusion_sensor_listener()
    fabric._async_check_away_timeouts(datetime.now(tz=UTC))

    orig_matcher = bluetooth.BluetoothCallbackMatcher
    seen_matcher_kwargs: list[dict[str, Any]] = []

    def _record_matcher(*args: Any, **kwargs: Any) -> Any:
        seen_matcher_kwargs.append(dict(kwargs))
        return orig_matcher(*args, **kwargs)

    with patch.object(bluetooth, "BluetoothCallbackMatcher", side_effect=_record_matcher):
        fabric._async_start_fabric()
        try:
            assert fabric._unsub_ble is not None
            assert any(
                kw.get("manufacturer_id") == APPLE_COMPANY_ID
                and kw.get("manufacturer_data_start") == [0x02, 0x15]
                and kw.get("connectable") is False
                for kw in seen_matcher_kwargs
            )
            orphan_sensor_unsub = MagicMock()
            fabric._unsub_sensor_events = orphan_sensor_unsub
        finally:
            fabric._async_stop_fabric()
        orphan_sensor_unsub.assert_called_once()
        assert fabric._unsub_sensor_events is None

    register_entity(
        hass,
        "binary_sensor.kitchen_pir",
        platform="mqtt",
        config_entry_id="mqtt_pir",
        area_id="kitchen",
        original_device_class="motion",
    )
    hass.states.async_set("binary_sensor.kitchen_pir", "on", {"device_class": "motion"})
    occ_calls: list[int] = []
    unsub_occ = fabric.register_occupancy_listener(lambda: occ_calls.append(1))
    occ_calls.clear()
    hass.states.async_set("binary_sensor.kitchen_pir", "on", {"device_class": "motion", "battery": 95})
    await hass.async_block_till_done()
    assert occ_calls == []

    esp_dev, esp_mac = make_esphome_device(
        hass, slug="fabric_unit", mac="aa:bb:cc:dd:ee:01", area_id="kitchen"
    )
    tracker = LatterNativeBleTracker(
        hass,
        beacon_uuid=DEFAULT_BLE_BEACON_UUID,
        device_slug="fabric_unit",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_dev.id,
        manifest_beacon={"uuid": DEFAULT_BLE_BEACON_UUID, "major": 1, "minor": 1},
        subentry_id="sub_rpa_unit",
    )
    eddy_tracker = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="eddy_tag",
        on_area_detected=lambda _a, _s: None,
        target_address="eddystone:00112233445566778899aabbccddeeff",
        subentry_id="sub_eddy_only",
    )
    tracker.async_start()
    try:
        assert fabric._unsub_ble is not None and fabric._unsub_eddystone is None
        assert tracker.wants_eddystone_matcher is False

        t_now = time.monotonic()
        for bad_u, bad_r, bad_addr, bad_maj in (
            (DEFAULT_BLE_BEACON_UUID, -105, esp_mac, 1),
            ("11111111-1111-1111-1111-111111111111", -55, "99:88:77:66:55:44", 1),
            (DEFAULT_BLE_BEACON_UUID, -55, "99:88:77:66:55:44", 99),
        ):
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    bad_u,
                    rssi=bad_r,
                    source="AA:BB:CC:00:00:22",
                    obs_time=t_now,
                    address=bad_addr,
                    major=bad_maj,
                ),
            )
        await hass.async_block_till_done()
        assert tracker.packets_seen == 0

        with patch.object(
            ble_fabric_mod, "_extract_adv_keys", wraps=ble_fabric_mod._extract_adv_keys
        ) as parse_spy:
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    "",
                    rssi=-55,
                    source="AA:BB:CC:00:00:22",
                    obs_time=t_now + 0.2,
                    address="66:77:88:99:AA:BB",
                    connectable=False,
                    extra_mfg={APPLE_COMPANY_ID: b"\x10\x05\x01\x02\x03\x04"},
                ),
            )
            assert parse_spy.call_count == 0

            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    DEFAULT_BLE_BEACON_UUID,
                    rssi=-55,
                    source="AA:BB:CC:00:00:22",
                    obs_time=t_now + 0.3,
                    address=esp_mac,
                    major=77,
                    minor=88,
                ),
            )
            await hass.async_block_till_done()
            assert parse_spy.call_count >= 1
            assert tracker.packets_seen == 1 and tracker.current_area_id == "kitchen"

        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                DEFAULT_BLE_BEACON_UUID,
                rssi=-52,
                source="AA:BB:CC:00:00:22",
                obs_time=t_now + 0.6,
                address="99:88:77:66:55:44",
                major=1,
                minor=1,
            ),
        )
        await hass.async_block_till_done()
        assert tracker.packets_seen == 2

        tracker._target_mac_ints.clear()
        tracker._last_mac_discovery_mono = -1000.0
        tracker.packets_seen = 0
        fabric._async_check_away_timeouts(datetime.now(tz=UTC))
        assert bool(tracker._target_mac_ints)

        empty_src_scanner = SimpleNamespace(
            source="",
            name="Empty",
            discovered_device_timestamps={},
            discovered_devices_and_advertisement_data={},
        )
        adv_no_rssi = SimpleNamespace(manufacturer_data={}, service_data={}, rssi=None, tx_power=None)
        edge_scanner = SimpleNamespace(
            source="AA:BB:CC:00:00:22",
            name="Kitchen Proxy",
            discovered_device_timestamps={},
            discovered_devices_and_advertisement_data={
                "BAD:PAIR": ("only_one",),
                "AA:BB:CC:DD:EE:01": (SimpleNamespace(rssi=-61), adv_no_rssi),
                "AA:BB:CC:DD:EE:03": (SimpleNamespace(rssi=-105), adv_no_rssi),
            },
        )
        before_pkts = tracker.packets_seen
        tracker._last_adv_ts_by_scanner.clear()
        with patch(
            "custom_components.latter.presence.ble_fabric.current_ble_scanners",
            return_value=[empty_src_scanner, edge_scanner],
        ):
            fabric.seed_tracker_from_scanners_once(tracker)
        assert tracker.packets_seen == before_pkts + 1

        # Conditional Eddystone matcher lifecycle + bound MAC retention on RPA TTL prune
        assert eddy_tracker.wants_eddystone_matcher is True
        eddy_tracker.async_start()
        try:
            assert fabric._unsub_eddystone is not None
        finally:
            eddy_tracker.async_stop()
        assert fabric._unsub_eddystone is None

        bound_mac = esp_mac.upper()
        stale_rpa = "55:44:33:22:11:00"
        tracker._matched_ble_addresses = {
            bound_mac: t_now - MATCHED_BLE_ADDRESS_TTL_SECONDS - 60.0,
            stale_rpa: t_now - MATCHED_BLE_ADDRESS_TTL_SECONDS - 120.0,
        }
        tracker._prune_expired_matched_ble_addresses(t_now)
        assert bound_mac in tracker._matched_ble_addresses
        assert stale_rpa not in tracker._matched_ble_addresses
    finally:
        tracker.async_stop()
        unsub_occ()


async def test_ble_tracker_pure_math_cleaning_and_signature_edge_cases(hass: Any) -> None:
    """Cover tracker helper guards: empty device MACs, ring trim, signature/param cleaners."""
    assert discover_target_device_macs(hass, "nonexistent_device_id") == set()

    states: dict[str, Any] = {}
    t0 = time.monotonic()
    for idx in range(36):
        st = update_scanner_kalman_state(
            states,
            "AA:BB:CC:00:00:11",
            -58,
            t0 + idx * 0.2,
            "Proxy 1",
            offset_db=0.0,
            ref_shift=0.0,
            attenuation=2.4,
            max_velocity_mps=3.5,
        )
    assert len(st.ring_buffer) == 32

    for bad_sig in (
        {"scanners": {}},
        {"scanners": {"AA:BB:CC:00:00:99": {"mean": -60.0, "std": 3.5}}},
        {"scanners": {"AA:BB:CC:00:00:11": "not-a-mapping"}},
    ):
        assert (
            score_signature_vector(
                "kitchen",
                bad_sig,
                fresh_norm={"AA:BB:CC:00:00:11": -60.0},
                fresh_ages={"AA:BB:CC:00:00:11": 0.5},
                resolve_scanner_area=lambda _s: "kitchen",
                is_cross_floor=lambda _a: False,
            )
            is None
        )

    sig_ok = {"scanners": {"AA:BB:CC:00:00:11": {"mean": -60.0, "std": 3.5}}}
    same_floor = score_signature_vector(
        "kitchen",
        sig_ok,
        fresh_norm={"AA:BB:CC:00:00:11": -60.0},
        fresh_ages={"AA:BB:CC:00:00:11": 0.5},
        resolve_scanner_area=lambda _s: "kitchen",
        is_cross_floor=lambda _a: False,
    )
    cross_floor = score_signature_vector(
        "kitchen",
        sig_ok,
        fresh_norm={"AA:BB:CC:00:00:11": -60.0},
        fresh_ages={"AA:BB:CC:00:00:11": 0.5},
        resolve_scanner_area=lambda _s: "kitchen",
        is_cross_floor=lambda _a: True,
    )
    assert same_floor is not None and cross_floor is not None
    assert same_floor[0] - cross_floor[0] == pytest.approx(6.0)

    assert normalize_ble_scanner_offsets({"aa:bb:cc:00:00:11": "bad", "aa:bb:cc:00:00:22": 4.0}) == {
        "AA:BB:CC:00:00:22": 4.0
    }
    cleaned_sigs = normalize_ble_area_signatures(
        {
            "empty_area": {"spots": [{"scanners": {}}]},
            "legacy_flat": {"scanners": {"AA:BB:CC:00:00:33": {"mean": -65.0, "std": 3.0, "n": 4}}},
            "kitchen": {
                "spots": [
                    {
                        "scanners": {
                            "": {"mean": -60.0},
                            "AA:BB:CC:00:00:11": "bad-stats",
                            "AA:BB:CC:00:00:22": {"mean": "not-a-float"},
                            "AA:BB:CC:00:00:33": {"mean": -65.0, "std": 3.0, "n": 4},
                        }
                    }
                ]
            },
        }
    )
    assert list(cleaned_sigs) == ["kitchen"]
    assert list(cleaned_sigs["kitchen"]["spots"][0]["scanners"]) == ["AA:BB:CC:00:00:33"]

    for raw_v, expected_v in ((True, 2.5), (None, 2.5), ("not-a-float", 2.5), (10.0, 5.0)):
        assert _clamp_float_param(raw_v, 1.0, 5.0, 2.5) == expected_v


async def test_ble_tracker_targets_matching_rpa_pruning_and_entity_fallbacks(
    hass: Any, make_esphome_device: Any
) -> None:
    """Cover target parsing, entity MAC fallbacks, RPA bounding/pruning, manifest beacon, and wake hooks."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Kitchen", area_id="kitchen")

    sample_uuid = "008fd71e-a43a-4ab4-8e02-f969133f8380"
    sample_hex = sample_uuid.replace("-", "")
    ed_ns = "aabbccddeeff00112233"

    trk_ib = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="tag_ib",
        on_area_detected=lambda _a, _s: None,
        target_address=f"{sample_uuid}-42-7",
    )
    assert (trk_ib._target_uuid_hex, trk_ib._explicit_major, trk_ib._explicit_minor) == (sample_hex, 42, 7)

    trk_ed_ns = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="tag_ed_ns",
        on_area_detected=lambda _a, _s: None,
        target_address=f"eddystone:{ed_ns}",
    )
    assert trk_ed_ns._target_eddystone_namespace_hex == ed_ns
    ed_svc = {
        "0000feaa-0000-1000-8000-00805f9b34fb": bytes([0x00, 0xEC]) + bytes.fromhex(f"{ed_ns}112233445566")
    }
    assert trk_ed_ns.matches_raw_adv("00:11:22:33:44:55", {}, ed_svc) is True

    trk_colon_uuid = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="tag_cu",
        on_area_detected=lambda _a, _s: None,
        target_address=f"eddystone:{sample_uuid}:dead",
    )
    assert trk_colon_uuid._target_uuid_hex == sample_hex

    trk_colon_ns = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="tag_cn",
        on_area_detected=lambda _a, _s: None,
        target_address=f"eddystone:{ed_ns}:dead",
    )
    assert trk_colon_ns._target_eddystone_namespace_hex == ed_ns

    register_entity(
        hass,
        "device_tracker.ib_stateless",
        platform="ibeacon",
        config_entry_id="ib_ent_cov",
        unique_id=f"{sample_uuid}_12_34_ABCD",
    )
    trk_ib_ent = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="ib_stateless",
        on_area_detected=lambda _a, _s: None,
        target_address="device_tracker.ib_stateless",
    )
    assert (trk_ib_ent._target_uuid_hex, trk_ib_ent._explicit_major, trk_ib_ent._explicit_minor) == (
        sample_hex,
        12,
        34,
    )

    bt_conn_dev = register_device(
        hass,
        config_entry_id="bt_conn_cov",
        entry_domain="bthome",
        connections={(dr.CONNECTION_BLUETOOTH, "38:39:8f:aa:bb:11")},
        identifiers={("bthome", "non_mac_id_1")},
        name="BT Conn Tag",
    )
    register_entity(
        hass,
        "binary_sensor.bt_conn_btn",
        platform="bthome",
        config_entry_id="bt_conn_cov",
        device_id=bt_conn_dev.id,
        unique_id="bt_conn_btn",
    )
    assert (
        LatterNativeBleTracker(
            hass,
            beacon_uuid="",
            device_slug="bt_conn",
            on_area_detected=lambda _a, _s: None,
            target_address="binary_sensor.bt_conn_btn",
        )._dynamic_target_mac_str
        == "38:39:8F:AA:BB:11"
    )

    bt_ident_dev = register_device(
        hass,
        config_entry_id="bt_ident_cov",
        entry_domain="bthome",
        identifiers={("bthome", "38:39:8f:aa:bb:22")},
        name="BT Ident Tag",
    )
    register_entity(
        hass,
        "binary_sensor.bt_ident_btn",
        platform="bthome",
        config_entry_id="bt_ident_cov",
        device_id=bt_ident_dev.id,
        unique_id="bt_ident_btn",
    )
    trk_bt_ident = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="bt_ident",
        on_area_detected=lambda _a, _s: None,
        target_address="binary_sensor.bt_ident_btn",
    )
    assert trk_bt_ident._dynamic_target_mac_str == "38:39:8F:AA:BB:22"

    bt_nomac_dev = register_device(
        hass,
        config_entry_id="bt_nomac_cov",
        entry_domain="bthome",
        identifiers={("bthome", "just_a_slug")},
        name="BT NoMac Tag",
    )
    bt_nomac_ent = register_entity(
        hass,
        "binary_sensor.bt_nomac_btn",
        platform="bthome",
        config_entry_id="bt_nomac_cov",
        device_id=bt_nomac_dev.id,
        unique_id="bt_nomac_btn",
    )
    assert trk_bt_ident._fallback_device_mac_for_entity(None) == ""
    assert trk_bt_ident._fallback_device_mac_for_entity(bt_nomac_ent) == ""
    with patch(
        "custom_components.latter.presence.ble_matching.dr.async_get",
        return_value=MagicMock(async_get=MagicMock(return_value=None)),
    ):
        assert trk_bt_ident._fallback_device_mac_for_entity(bt_nomac_ent) == ""

    hass.states.async_set("device_tracker.pble_rem", "home", {"current_address": "51:AA:BB:CC:DD:11"})
    trk_ent_rem = LatterNativeBleTracker(
        hass,
        beacon_uuid="",
        device_slug="pble_rem",
        on_area_detected=lambda _a, _s: None,
        target_address="device_tracker.pble_rem",
    )
    trk_ent_rem.async_start()
    try:
        trk_ent_rem.record_matched_ble_address("")
        trk_ent_rem.record_matched_ble_address("51:AA:BB:CC:DD:99")
        assert "51:AA:BB:CC:DD:99" not in trk_ent_rem._matched_ble_addresses

        trk_ent_rem._apply_dynamic_entity_mac("not-a-mac")
        trk_ent_rem._matched_ble_addresses["11:22:33:44:55:99"] = time.monotonic()
        trk_ent_rem._apply_dynamic_entity_mac("51:AA:BB:CC:DD:22")
        assert "11:22:33:44:55:99" not in trk_ent_rem._matched_ble_addresses
        assert trk_ent_rem._dynamic_target_mac_str == "51:AA:BB:CC:DD:22"

        hass.states.async_remove("device_tracker.pble_rem")
        await hass.async_block_till_done()
    finally:
        trk_ent_rem.async_stop()

    fabric = get_ble_fabric(hass)
    occ_hits: list[int] = []
    unsub_occ = fabric.register_occupancy_listener(lambda: occ_hits.append(1))
    trk_pool = LatterNativeBleTracker(
        hass, beacon_uuid="", device_slug="tag_pool", on_area_detected=lambda _a, _s: None
    )
    trk_pool.async_start()
    try:
        for i in range(66):
            trk_pool.record_matched_ble_address(f"AA:BB:CC:00:01:{i:02X}", seed_scanners=False)
        assert len(trk_pool._matched_ble_addresses) == 64
        assert trk_pool.matches_raw_adv(next(iter(trk_pool._matched_ble_addresses)), {}, {}) is True

        now_m = time.monotonic()
        dyn_mac, stat_mac, exp_mac = "51:AA:BB:CC:DD:01", "51:AA:BB:CC:DD:02", "51:AA:BB:CC:DD:03"
        stat_int = mac_to_int(stat_mac)
        assert stat_int is not None
        trk_pool._dynamic_target_mac_str = dyn_mac
        trk_pool._target_mac_ints.add(stat_int)
        old_ts = now_m - MATCHED_BLE_ADDRESS_TTL_SECONDS - 60.0
        trk_pool._matched_ble_addresses = {dyn_mac: old_ts, stat_mac: old_ts, exp_mac: old_ts}
        trk_pool.check_away_timeout(now_m)
        assert dyn_mac in trk_pool._matched_ble_addresses
        assert stat_mac in trk_pool._matched_ble_addresses
        assert exp_mac not in trk_pool._matched_ble_addresses

        trk_pool._target_uuid_hex = sample_hex
        trk_pool._explicit_major, trk_pool._explicit_minor = 42, None
        payload = (
            IBEACON_PREFIX + bytes.fromhex(sample_hex) + (42).to_bytes(2, "big") + (999).to_bytes(2, "big")
        )
        assert trk_pool._matches_ibeacon_payload(payload) is True

        trk_pool.configure_spatial_engine(ref_power_dbm="invalid-ref", re_evaluate=False)
        assert trk_pool._configured_ref_power_dbm is None
        trk_pool.configure_spatial_engine(
            area_signatures={
                "kitchen": {
                    "spots": [{"scanners": {"AA:BB:CC:00:00:22": {"mean": -60.0, "std": 3.5, "n": 3}}}]
                }
            },
            ref_power_dbm=-62.0,
        )
        assert "kitchen" in trk_pool._area_signatures
        assert trk_pool._configured_ref_power_dbm == -62.0

        for wake_fn in (
            trk_pool.note_ble_radio_active,
            trk_pool.reset_for_device_wake,
        ):
            occ_hits.clear()
            trk_pool.is_away = True
            trk_pool.last_packet_monotonic = time.monotonic()
            wake_fn()
            assert trk_pool.is_away is False and len(occ_hits) >= 1
    finally:
        trk_pool.async_stop()
        unsub_occ()

    esp_dev_a, _ = make_esphome_device(
        hass, slug="manifest_nested", mac="aa:bb:cc:dd:ee:21", area_id="kitchen"
    )
    trk_nested = LatterNativeBleTracker(
        hass,
        beacon_uuid=DEFAULT_BLE_BEACON_UUID,
        device_slug="manifest_nested",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_dev_a.id,
        manifest_beacon={"major": 2, "minor": 9},
    )
    assert trk_nested._resolve_beacon_major_minor() == (2, 9)
    trk_nested.update_manifest_beacon({"major": 2, "minor": 9, "ref_power": -63})
    assert trk_nested.detected_ref_power_dbm == -63.0

    esp_dev_b, _ = make_esphome_device(hass, slug="manifest_flat", mac="aa:bb:cc:dd:ee:31", area_id="kitchen")
    trk_flat = LatterNativeBleTracker(
        hass,
        beacon_uuid=DEFAULT_BLE_BEACON_UUID,
        device_slug="manifest_flat",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_dev_b.id,
        manifest_beacon={"major": 1, "minor": 7},
    )
    assert trk_flat._resolve_beacon_major_minor() == (1, 7)
    now_disc = time.monotonic()
    trk_flat._last_mac_discovery_mono = now_disc
    assert trk_flat.maybe_discover_bound_macs(now_disc + 5.0, 30.0) is False
    assert trk_flat.maybe_discover_bound_macs(now_disc + 40.0, 30.0) is True
    assert trk_flat.maybe_discover_bound_macs(now_disc + 80.0, 30.0) is False


async def test_ble_tracker_scoring_calibration_and_commit_edge_cases(
    hass: Any, make_esphome_device: Any
) -> None:
    """Cover advertisement guards, early MAC discovery, unmapped signatures, calibration names, and weak scores."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    for name, aid in (("Kitchen", "kitchen"), ("Garage", "garage"), ("Patio", "patio")):
        ensure_area(hass, name, area_id=aid)
    await seed_ble_proxies(hass, [("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen")])

    register_device(
        hass,
        config_entry_id="esp_basement_proxy",
        connections={(dr.CONNECTION_NETWORK_MAC, "bb:cc:dd:00:00:10")},
        identifiers={("esphome", "bb:cc:dd:00:00:10")},
        name="Basement Proxy",
        area_id=None,
    )

    esp_dev, _ = make_esphome_device(hass, slug="score_unit", mac="aa:bb:cc:dd:ee:41", area_id="kitchen")
    fabric = get_ble_fabric(hass)
    survey_events: list[Any] = []
    unsub_survey = fabric.register_survey_listener(lambda t: survey_events.append(t))

    tracker = LatterNativeBleTracker(
        hass,
        beacon_uuid=DEFAULT_BLE_BEACON_UUID,
        device_slug="score_unit",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_dev.id,
        manifest_beacon={"uuid": DEFAULT_BLE_BEACON_UUID, "major": 1, "minor": 1},
        max_radius_m=50.0,
    )
    tracker.async_start()
    try:
        now = time.monotonic()
        tracker.async_on_ble_advertisement(
            make_ibeacon_service_info(
                DEFAULT_BLE_BEACON_UUID,
                rssi=-105,
                source="AA:BB:CC:00:00:22",
                obs_time=now,
                address="AA:BB:CC:DD:EE:41",
            ),
            None,
        )
        tracker.ingest_proxy_observation("", -55, now)
        assert tracker.packets_seen == 0

        tracker._target_mac_ints.clear()
        tracker.configure_spatial_engine(
            area_signatures={
                "patio": {
                    "spots": [{"scanners": {"99:88:77:66:55:44": {"mean": -62.0, "std": 3.5, "n": 5}}}]
                },
                "garage": {
                    "spots": [{"scanners": {"77:77:77:77:77:77": {"mean": -60.0, "std": 3.5, "n": 5}}}]
                },
            }
        )
        tracker.ingest_proxy_observation("99:88:77:66:55:44", -62, now, "Patio Relay")
        assert bool(tracker._target_mac_ints)
        assert "99:88:77:66:55:44" in tracker._unmapped_rssi
        assert tracker.current_area_id == "patio" and tracker.match_method == "signature"

        tracker._unmapped_rssi["BB:CC:DD:00:00:12"] = (-68, now)
        by_src = {r["scanner_source"]: r for r in tracker.get_scanner_calibration_telemetry()}
        assert by_src["99:88:77:66:55:44"]["scanner_name"] == "Patio Relay"
        assert by_src["BB:CC:DD:00:00:12"]["scanner_name"] == "Basement Proxy"
        assert by_src["BB:CC:DD:00:00:12"]["raw_rssi"] == -68

        tracker._scanner_states["99:88:77:66:55:44"].last_obs_time = now - 30.0
        assert tracker.capture_area_signature() == {}
        tracker._evaluate_best_area(now)

        tracker._apply_winner_metrics("unknown_area", {})
        tracker.current_area_id = "kitchen"
        tracker.closest_scanner = ""
        tracker._commit_area_decision(
            now, "AA:BB:CC:00:00:22", AreaDecision("kitchen", -55.0, -55.0, False), {}
        )
        assert tracker.closest_scanner == "AA:BB:CC:00:00:22"

        tracker.closest_scanner = ""
        tracker._commit_area_decision(
            now, "AA:BB:CC:00:00:33", AreaDecision("garage", -50.0, -70.0, True), {}
        )
        assert tracker.current_area_id == "garage" and tracker.closest_scanner == "AA:BB:CC:00:00:33"

        tracker.configure_spatial_engine(area_signatures={})
        tracker._scanner_states.clear()
        tracker.current_area_id = None
        survey_events.clear()
        t_weak = time.monotonic()
        update_scanner_kalman_state(
            tracker._scanner_states,
            "AA:BB:CC:00:00:22",
            -86,
            t_weak - (SILENCE_GRACE_SECONDS + 4.0),
            "Kitchen Proxy",
            offset_db=0.0,
            ref_shift=0.0,
            attenuation=tracker._attenuation,
            max_velocity_mps=tracker._max_velocity_mps,
        )
        tracker._evaluate_best_area(t_weak)
        assert tracker.current_area_id is None
        assert survey_events and survey_events[-1] is tracker
    finally:
        tracker.async_stop()
        unsub_survey()
