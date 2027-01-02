"""End-to-end tests for Architectural Audit Challenges 1, 2, 4, and 6a in `ha-latter`."""

from __future__ import annotations

import logging
import time
from types import SimpleNamespace
from typing import Any

from homeassistant.components import panel_custom
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest

from custom_components.latter.audit_log import get_audit_store
from custom_components.latter.const import (
    CONF_BLE_BEACON_ENABLED,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_LAN_MEDIA_BASE_URL,
    CONF_STUDIO_ROLE_BINDINGS,
    CONF_SYSTEM_BLE_UUID,
    DEFAULT_BLE_BEACON_UUID,
    DOMAIN,
    MIN_PROTOCOL_REV,
    SERVICE_NOTIFY,
    STUDIO_REV,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
    derive_device_beacon_minor,
    derive_device_beacon_uuid,
    derive_site_beacon_major,
)
from custom_components.latter.groups.device_groups import async_reset_device
from custom_components.latter.http import signing as signing_mod
from custom_components.latter.http.signing import UrlSigner
from custom_components.latter.http.wallpaper_views import LatterWallpaperUploadView
from custom_components.latter.hub_registry import (
    async_save_global_config,
    get_domain_data,
    get_global_config,
)
from custom_components.latter.media.lyrics import async_push_music_lyrics
from custom_components.latter.repairs_keys import outdated_firmware_issue_id
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from custom_components.latter.studio.panel import async_register_studio_panel
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_lan_media_base_url,
    clean_system_settings,
)
from tests.helpers import (
    TEST_CORE_REV,
    MultipartPartMock,
    MultipartRequestMock,
    add_mock_entry,
    call_ws,
    ensure_area,
    flush_debouncers,
    inject_ble_adv,
    make_ibeacon_service_info,
    make_jpeg_bytes,
    make_subentry_dict,
    make_ws_connection,
    mock_service,
    prepare_latter_dependencies,
    register_entity,
    seed_ble_proxies,
    seed_device_hello_manifest,
)
from tests.helpers.ha_setup import add_device_subentry, update_subentry_fields

# ---------------------------------------------------------------------------
# Challenge 1 — Shared Site BLE UUID + Deterministic Hub-Assigned Major/Minor
# ---------------------------------------------------------------------------


def test_site_major_and_collision_free_device_minor_derivation() -> None:
    """Verify Site major (`1` for primary, `2..65534` secondary) and collision-free minor (`100..65534`)."""
    assert derive_site_beacon_major("") == 1
    assert derive_site_beacon_major("PRIMARY") == 1
    west_major = derive_site_beacon_major("west_campus")
    east_major = derive_site_beacon_major("east_campus")
    assert 2 <= west_major <= 65534
    assert 2 <= east_major <= 65534
    assert west_major != east_major
    assert derive_site_beacon_major("  WEST_CAMPUS ") == west_major

    m_seed = derive_device_beacon_minor("AA:BB:CC:DD:EE:01")
    assert 100 <= m_seed <= 65534
    assert derive_device_beacon_minor("aa:bb:cc:dd:ee:01") == m_seed

    # Forced hash collision probing guarantees deterministic collision-free u16 assignment
    collided_1 = derive_device_beacon_minor("AA:BB:CC:DD:EE:01", reserved_minors={m_seed})
    collided_2 = derive_device_beacon_minor(
        "AA:BB:CC:DD:EE:01", reserved_minors={m_seed, collided_1}
    )
    assert 100 <= collided_1 <= 65534 and collided_1 != m_seed
    assert 100 <= collided_2 <= 65534 and collided_2 not in {m_seed, collided_1}


async def test_shared_site_ble_uuid_major_minor_sync_and_presync_fallback(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify sibling displays share one Site BLE UUID, distinct minors, pre-sync fallback, and skip-when-synced."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    ensure_area(hass, "Kitchen", area_id="kitchen")
    await seed_ble_proxies(
        hass,
        [
            ("lr_proxy", "aa:bb:cc:00:00:11", "Living Proxy", "living_room"),
            ("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
        ],
    )

    p4_mac_1, c6_mac_1 = "e8:f6:0a:e8:a4:11", "E8:3D:C1:D2:46:A1"
    p4_mac_2, c6_mac_2 = "e8:f6:0a:e8:a4:22", "E8:3D:C1:D2:46:A2"
    esp_1, _ = make_esphome_device(
        hass, slug="panel_one", mac=p4_mac_1, name="Panel One", area_id="living_room", stationary=0
    )
    esp_2, _ = make_esphome_device(
        hass, slug="panel_two", mac=p4_mac_2, name="Panel Two", area_id="kitchen", stationary=0
    )

    def _p4_hello(uuid_str: str, major_val: int, minor_val: int) -> dict[str, Any]:
        return {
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
            "beacon": {"uuid": uuid_str, "major": major_val, "minor": minor_val},
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        }

    await seed_device_hello_manifest(
        hass, "sub_panel_1", _p4_hello(DEFAULT_BLE_BEACON_UUID, 1, 7)
    )
    await seed_device_hello_manifest(
        hass, "sub_panel_2", _p4_hello(DEFAULT_BLE_BEACON_UUID, 1, 8)
    )

    assert await async_setup_component(hass, DOMAIN, {}) is True
    entry = add_mock_entry(
        hass,
        entry_id="entry_challenge1_ble",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "panel_one",
                    CONF_ESPHOME_DEVICE_ID: esp_1.id,
                    "mac": p4_mac_1,
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_panel_1",
                subentry_type=SUBENTRY_DEVICE,
                title="Panel One",
                unique_id=p4_mac_1,
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "panel_two",
                    CONF_ESPHOME_DEVICE_ID: esp_2.id,
                    "mac": p4_mac_2,
                    CONF_BLE_BEACON_ENABLED: True,
                },
                subentry_id="sub_panel_2",
                subentry_type=SUBENTRY_DEVICE,
                title="Panel Two",
                unique_id=p4_mac_2,
            ),
        ],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    c1 = entry.runtime_data.coordinators["sub_panel_1"]
    c2 = entry.runtime_data.coordinators["sub_panel_2"]

    site_uuid = "22222222-3333-4444-8555-666666666666"
    calls_1 = mock_service(hass, "esphome", "panel_one_latter_set_beacon_uuid")
    calls_2 = mock_service(hass, "esphome", "panel_two_latter_set_beacon_uuid")

    get_global_config(hass)[CONF_SYSTEM_BLE_UUID] = site_uuid
    await c1.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})
    await c2.prefs.async_on_global_config_updated({CONF_SYSTEM_BLE_UUID})

    # Both displays share the exact Site UUID for single-UUID stationary display passive scanning
    assert c1.presence.ble_beacon_uuid == site_uuid.upper()
    assert c2.presence.ble_beacon_uuid == site_uuid.upper()
    assert derive_device_beacon_uuid(site_uuid, p4_mac_1) == site_uuid.upper()
    assert c1.presence.ble_beacon_major == 1
    assert c2.presence.ble_beacon_major == 1
    assert 100 <= c1.presence.ble_beacon_minor <= 65534
    assert 100 <= c2.presence.ble_beacon_minor <= 65534
    assert c1.presence.ble_beacon_minor != c2.presence.ble_beacon_minor

    assert calls_1[-1].data == {
        "uuid": site_uuid.upper(),
        "major": 1,
        "minor": c1.presence.ble_beacon_minor,
    }
    assert calls_2[-1].data == {
        "uuid": site_uuid.upper(),
        "major": 1,
        "minor": c2.presence.ble_beacon_minor,
    }

    # Pre-sync cold-boot packet using hardware manifest `(DEFAULT_BLE_BEACON_UUID, 1, 7)` still matches c1!
    t0 = time.monotonic()
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            DEFAULT_BLE_BEACON_UUID,
            rssi=-49,
            source="AA:BB:CC:00:00:11",
            obs_time=t0,
            address=c6_mac_1,
            major=1,
            minor=7,
        ),
    )
    assert c1.presence.ble_tracker is not None
    assert c1.presence.ble_tracker.current_area_id == "living_room"
    assert c2.presence.ble_tracker is not None
    assert c2.presence.ble_tracker.packets_seen == 0

    # Post-sync packet using `(site_uuid, 1, c2.ble_beacon_minor)` matches ONLY c2!
    inject_ble_adv(
        hass,
        make_ibeacon_service_info(
            site_uuid,
            rssi=-46,
            source="AA:BB:CC:00:00:22",
            obs_time=t0 + 0.2,
            address=c6_mac_2,
            major=1,
            minor=c2.presence.ble_beacon_minor,
        ),
    )
    assert c2.presence.ble_tracker.current_area_id == "kitchen"
    assert c1.presence.ble_tracker.packets_seen == 1

    # When `device_hello` reports already-synced `(uuid, major, minor)`, redundant push is skipped!
    calls_1.clear()
    await c1.prefs.async_handle_device_hello(
        "9001",
        _p4_hello(site_uuid.upper(), 1, c1.presence.ble_beacon_minor),
    )
    await hass.async_block_till_done()
    assert calls_1 == []

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Challenge 2 — Per-Device Subnet/VLAN Source IP Matching + lan_media_base_url
# ---------------------------------------------------------------------------


async def test_per_device_vlan_cidr_matching_and_lan_media_base_url_override(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify multi-VLAN CIDR source IP matching, lan_media_base_url override, and coordinator URL threading."""
    assert clean_lan_media_base_url("  http://192.168.50.10:8123/  ", strict=True) == (
        "http://192.168.50.10:8123"
    )
    assert clean_lan_media_base_url("http://192.168.50.10:80", strict=True) == (
        "http://192.168.50.10"
    )
    for bad_url in (
        "ftp://192.168.1.10:8123",
        "http://user:pass@192.168.1.10:8123",
        "http://192.168.1.10:8123/api/latter",
        "http://192.168.1.10:8123?foo=1",
        "http://192.168.1.10:8123#frag",
        "http://" + ("a" * 300),
    ):
        with pytest.raises(SettingsScopeError):
            clean_lan_media_base_url(bad_url, strict=True)
        assert clean_lan_media_base_url(bad_url, strict=False) == ""

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})
    await async_save_global_config(hass, {"camera_entities": ["camera.front_door"]})
    await coord.prefs.async_on_global_config_updated({"camera_entities"})

    fake_adapters = [
        {
            "name": "eth0",
            "enabled": True,
            "default": True,
            "ipv4": [{"address": "192.168.1.10", "network_prefix": 24}],
        },
        {
            "name": "eth0.20",
            "enabled": True,
            "default": False,
            "ipv4": [
                {"address": "192.168.20.10", "network_prefix": 24},
                {"address": "192.168.20.17", "network_prefix": 28},
            ],
        },
    ]

    async def _fake_get_adapters(_hass: Any) -> list[dict[str, Any]]:
        return fake_adapters

    async def _fake_get_source_ip(_hass: Any) -> str:
        return "192.168.1.10"

    monkeypatch.setattr(signing_mod.ha_network, "async_get_adapters", _fake_get_adapters)
    monkeypatch.setattr(signing_mod.ha_network, "async_get_source_ip", _fake_get_source_ip)
    hass.http.server_port = 8123

    signer: UrlSigner = coord.transport.url_signer
    signer.invalidate_lan_base_url()
    await signer.async_prime_lan_base_url()
    assert len(get_domain_data(hass).lan_ipv4_interfaces) == 3

    # Default management NIC vs IoT VLAN 20 vs narrower /28 subnet match
    assert signer.get_lan_base_url(device_ip="192.168.1.55") == "http://192.168.1.10:8123"
    assert signer.get_lan_base_url(device_ip="192.168.20.200") == "http://192.168.20.10:8123"
    assert signer.get_lan_base_url(device_ip="192.168.20.20") == "http://192.168.20.17:8123"

    # Coordinator threads observed IoT VLAN IP from device_telemetry / IP sensor into all URL builders
    ip_eid = f"sensor.{coord.device_slug}_ip_address"
    register_entity(
        hass,
        ip_eid,
        platform="esphome",
        config_entry_id=f"esp_entry_{coord.device_slug}",
        device_id=coord.esphome_device_id,
        original_name="IP Address",
    )
    hass.states.async_set(ip_eid, "192.168.20.150")
    assert coord.transport.resolve_device_ip() == "192.168.20.150"

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            "wallpaper_mode": "single",
            "wallpaper_source": "preset:forest_mountains",
            "screensaver_mode": "always",
            "screensaver_style": "photo_frame",
            "screensaver_photo_mode": "single",
            "screensaver_photo_source": "preset:forest_mountains",
            "va_visual_profile": "jazzy",
        },
    )
    for built_url in (
        coord.transport.build_proxy_art_url("track_1"),
        coord.transport.build_camera_snapshot_url("camera.front_door"),
        coord.transport.build_camera_allowlist_snapshot_url("camera.front_door"),
        coord.transport.build_camera_stream_url(),
        coord.transport.build_camera_grid_url(),
        coord.transport.build_intercom_doorbell_tx_url("call_123"),
        coord.visuals.build_wallpaper_url(),
        coord.visuals.build_screensaver_photo_url(),
        coord.visuals.build_va_asset_url(),
    ):
        assert built_url.startswith("http://192.168.20.10:8123/api/latter/")
    assert coord.transport.build_intercom_ws_url("call_123").startswith(
        "ws://192.168.20.10:8123/api/latter/intercom/ws/"
    )

    # Explicit Site `lan_media_base_url` override wins immediately over adapter CIDR matching
    await async_save_global_config(
        hass, {CONF_LAN_MEDIA_BASE_URL: "http://10.88.0.5:8123"}
    )
    await coord.prefs.async_on_global_config_updated({CONF_LAN_MEDIA_BASE_URL})
    assert coord.transport.build_proxy_art_url("track_2").startswith(
        "http://10.88.0.5:8123/api/latter/artwork/"
    )
    assert coord.transport.build_intercom_ws_url("call_123").startswith(
        "ws://10.88.0.5:8123/api/latter/intercom/ws/"
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Challenge 4 — OTA-Safe Quarantine Mode on Outdated Firmware
# ---------------------------------------------------------------------------


async def test_ota_safe_quarantine_suppression_rate_limited_log_and_auto_recovery(
    hass: Any, setup_latter_hub: Any, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify OTA-Safe Quarantine suppresses Protocol v1 pushes on outdated firmware and auto-recovers on upgrade."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    slug = coord.device_slug

    push_calls = mock_service(hass, "esphome", f"{slug}_latter_push_v1")
    slots_calls = mock_service(hass, "esphome", f"{slug}_latter_set_slots")
    lyrics_calls = mock_service(hass, "esphome", f"{slug}_latter_set_music_lyrics")
    cal_calls = mock_service(hass, "esphome", f"{slug}_latter_set_calendar_view")
    notify_calls = mock_service(hass, "esphome", f"{slug}_latter_show_notification")
    reset_calls = mock_service(hass, "esphome", f"{slug}_latter_factory_reset")

    outdated_manifest = {
        **dict(coord.hardware_manifest),
        "proto_rev": max(0, MIN_PROTOCOL_REV - 1),
    }
    caplog.set_level(logging.WARNING)
    caplog.clear()

    await coord.prefs.async_handle_device_hello("501", outdated_manifest)
    await hass.async_block_till_done()
    assert coord.firmware_outdated is True
    assert coord.transport.is_ota_quarantined is True
    assert (
        ir.async_get(hass).async_get_issue(
            DOMAIN, outdated_firmware_issue_id(coord.subentry_id)
        )
        is not None
    )

    push_calls.clear()
    slots_calls.clear()
    lyrics_calls.clear()
    cal_calls.clear()
    notify_calls.clear()

    # Repeated pushes across all 5 quarantined actions are suppressed without spamming warnings
    await coord.transport.async_push_dirty_proto_domains(force_domains={"device_prefs"})
    await async_push_browse_slots(
        hass,
        coord,
        "light",
        items=[{"name": "Lamp", "id": "light.lamp", "active": True}],
        is_area_slots=True,
    )
    assert (
        await async_push_music_lyrics(
            hass,
            coord,
            req_id=1,
            track_key='["Song","Artist"]',
            synced=False,
            lines=[{"t_ms": -1, "text": "Hello"}],
        )
        is False
    )
    await coord.transport.async_push_calendar_window(prefetched_events=[])
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {
            "target_device": slug,
            "title": "Test Alert",
            "message": "Quarantined display",
        },
        blocking=True,
    )

    assert push_calls == []
    assert slots_calls == []
    assert lyrics_calls == []
    assert cal_calls == []
    assert notify_calls == []

    quarantine_warnings = [
        rec for rec in caplog.records if "OTA-Safe Quarantine active" in rec.message
    ]
    assert len(quarantine_warnings) == 1

    # Factory reset remains active during OTA-Safe Quarantine
    await async_reset_device(
        hass, coord, device_settings=True, latter_options=False
    )
    assert len(reset_calls) == 1

    # Firmware OTA completes and reconnects with `proto_rev >= MIN_PROTOCOL_REV`: quarantine clears & pushes full snapshot!
    upgraded_manifest = {
        **dict(coord.hardware_manifest),
        "proto_rev": SUPPORTED_PROTOCOL_REV,
    }
    await coord.prefs.async_handle_device_hello("502", upgraded_manifest)
    await hass.async_block_till_done()
    await flush_debouncers(hass)

    assert coord.firmware_outdated is False
    assert coord.transport.is_ota_quarantined is False
    assert (
        ir.async_get(hass).async_get_issue(
            DOMAIN, outdated_firmware_issue_id(coord.subentry_id)
        )
        is None
    )
    pushed_domains = {call.data["domain"] for call in push_calls}
    assert {"device_prefs", "area_telemetry", "device_runtime_config"} <= pushed_domains

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Challenge 6a — Persisted 4-Tier Studio RBAC Store & Non-Admin Scoped Panel
# ---------------------------------------------------------------------------


async def test_studio_role_bindings_cleaners_panel_and_live_4tier_ws_rbac(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify non-admin panel_custom, studio_role_bindings cleaner, and live 4-tier WS + upload RBAC."""
    # Strict cleaner checks: valid normalization, duplicate rejection, unknown role, and max cap
    cleaned = clean_system_settings(
        {
            CONF_STUDIO_ROLE_BINDINGS: [
                {
                    "user_id": "  user_member_1 ",
                    "role": "MEMBER",
                    "site_scope": "PRIMARY",
                    "area_scope": ["kitchen", "kitchen", "  harbor  "],
                },
                {
                    "user_id": "user_guest_2",
                    "role": "guest",
                    "site_scope": "*",
                    "area_scope": [],
                },
            ]
        }
    )
    assert cleaned[CONF_STUDIO_ROLE_BINDINGS] == [
        {
            "user_id": "user_member_1",
            "role": "member",
            "site_scope": "primary",
            "area_scope": ["kitchen", "harbor"],
        },
        {
            "user_id": "user_guest_2",
            "role": "guest",
            "site_scope": "*",
            "area_scope": [],
        },
    ]
    for invalid_bindings in (
        [{"user_id": "u1", "role": "admin", "site_scope": "*", "area_scope": []}],
        [
            {"user_id": "u1", "role": "guest", "site_scope": "*", "area_scope": []},
            {"user_id": "u1", "role": "member", "site_scope": "*", "area_scope": []},
        ],
        [
            {"user_id": f"u_{idx}", "role": "guest", "site_scope": "*", "area_scope": []}
            for idx in range(65)
        ],
    ):
        with pytest.raises(SettingsScopeError):
            clean_system_settings({CONF_STUDIO_ROLE_BINDINGS: invalid_bindings})

    ensure_area(hass, "Living Room", area_id="living_room")
    ensure_area(hass, "Kitchen", area_id="kitchen")
    entry, _sys_obj, living_coord = await setup_latter_hub(hass, with_device=True)
    assert living_coord is not None
    _esp_kit, kitchen_coord = await add_device_subentry(
        hass,
        entry,
        slug="kitchen_display",
        mac="aa:bb:cc:dd:ee:44",
        area_id="kitchen",
    )
    hass.states.async_set("camera.courtyard", "idle", {"friendly_name": "Courtyard"})
    hass.states.async_set("calendar.private_family", "off", {"friendly_name": "Family"})

    # Verify panel_custom registers with require_admin=False
    panel_kwargs: list[dict[str, Any]] = []
    orig_reg_panel = panel_custom.async_register_panel

    async def _spy_panel(*args: Any, **kwargs: Any) -> Any:
        panel_kwargs.append(dict(kwargs))
        return await orig_reg_panel(*args, **kwargs)

    get_domain_data(hass).registered_panel_url = None
    with monkeypatch.context() as mp:
        mp.setattr(panel_custom, "async_register_panel", _spy_panel)
        await async_register_studio_panel(hass)
    assert panel_kwargs and panel_kwargs[-1]["require_admin"] is False

    # Seed mock HA auth user directory for Admin UI discovery
    fake_users = [
        SimpleNamespace(
            id="user_admin_root", name="Root Admin", is_admin=True, is_active=True, system_generated=False
        ),
        SimpleNamespace(
            id="user_member_kit", name="Kitchen Operator", is_admin=False, is_active=True, system_generated=False
        ),
        SimpleNamespace(
            id="user_guest_ro", name="Lobby Guest", is_admin=False, is_active=True, system_generated=False
        ),
        SimpleNamespace(
            id="user_msp_ops", name="MSP Tech", is_admin=False, is_active=True, system_generated=False
        ),
    ]

    async def _fake_get_users() -> list[Any]:
        return fake_users

    monkeypatch.setattr(hass.auth, "async_get_users", _fake_get_users, raising=False)

    def _ws_for_user(uid: str, *, is_admin: bool = False) -> Any:
        conn = make_ws_connection(hass, is_admin=is_admin)
        conn.conn.user.id = uid
        return conn

    # 1) Unbound non-admin is rejected fail-closed with `unauthorized` + SecurityAuditStore entry
    unbound_conn = _ws_for_user("user_unbound_stranger", is_admin=False)
    await call_ws(
        hass,
        unbound_conn,
        1,
        "latter/system/get_state",
        studio_rev=STUDIO_REV,
    )
    assert unbound_conn.errors[-1][1] == "unauthorized"
    audit_entries = get_audit_store(hass).entries()
    assert any(
        e["category"] == "security"
        and e["actor_user_id"] == "user_unbound_stranger"
        and e["outcome"] == "denied"
        for e in audit_entries
    )

    # 2) Admin sees `catalog.ha_users` and configures 3 role bindings + cameras/calendars
    admin_conn = _ws_for_user("user_admin_root", is_admin=True)
    await call_ws(
        hass,
        admin_conn,
        2,
        "latter/system/get_state",
        studio_rev=STUDIO_REV,
    )
    admin_initial = admin_conn.sent[-1]["result"]
    assert [u["id"] for u in admin_initial["catalog"]["ha_users"]] == [
        "user_member_kit",
        "user_guest_ro",
        "user_msp_ops",
    ]

    await call_ws(
        hass,
        admin_conn,
        3,
        "latter/system/command",
        command="save_system_config",
        studio_rev=STUDIO_REV,
        payload={
            "config": {
                "camera_entities": ["camera.courtyard"],
                "camera_configs": {"camera.courtyard": {"label": "Secret Courtyard"}},
                "calendar_entities": ["calendar.private_family"],
                CONF_LAN_MEDIA_BASE_URL: "http://192.168.99.10:8123",
                CONF_STUDIO_ROLE_BINDINGS: [
                    {
                        "user_id": "user_member_kit",
                        "role": "member",
                        "site_scope": "primary",
                        "area_scope": ["kitchen"],
                    },
                    {
                        "user_id": "user_guest_ro",
                        "role": "guest",
                        "site_scope": "primary",
                        "area_scope": [],
                    },
                    {
                        "user_id": "user_msp_ops",
                        "role": "msp_admin",
                        "site_scope": "primary",
                        "area_scope": [],
                    },
                ],
            }
        },
    )
    assert admin_conn.errors == []

    # 3) Area-scoped `member` (`area_scope=["kitchen"]`): sees ONLY Kitchen Device, can operate Kitchen, denied Living Room & System saves
    member_conn = _ws_for_user("user_member_kit", is_admin=False)
    await call_ws(
        hass,
        member_conn,
        10,
        "latter/system/get_state",
        studio_rev=STUDIO_REV,
    )
    assert member_conn.errors == []
    member_state = member_conn.sent[-1]["result"]
    assert member_state["session"]["role"] == "member"
    assert [d["subentry_id"] for d in member_state["system_devices"]] == [
        kitchen_coord.subentry_id
    ]
    assert member_state["system_config"][CONF_STUDIO_ROLE_BINDINGS] == []
    assert member_state["catalog"]["ha_users"] == []

    mock_service(hass, "esphome", f"{kitchen_coord.device_slug}_latter_device_command")
    await call_ws(
        hass,
        member_conn,
        11,
        "latter/device/command",
        command="device_action",
        subentry_id=kitchen_coord.subentry_id,
        payload={"action": "find_my"},
        studio_rev=STUDIO_REV,
    )
    assert member_conn.errors == []

    # Member denied operating out-of-scope Living Room Device & denied `save_system_config`
    await call_ws(
        hass,
        member_conn,
        12,
        "latter/device/command",
        command="device_action",
        subentry_id=living_coord.subentry_id,
        payload={"action": "find_my"},
        studio_rev=STUDIO_REV,
    )
    assert member_conn.errors[-1][1] == "not_allowed"
    member_conn.errors.clear()

    await call_ws(
        hass,
        member_conn,
        13,
        "latter/system/command",
        command="save_system_config",
        payload={"config": {"ble_away_timeout_s": 120}},
        studio_rev=STUDIO_REV,
    )
    assert member_conn.errors[-1][1] == "not_allowed"

    # 4) Bound `guest` (read-only): can read/subscribe, denied `device_action`
    guest_conn = _ws_for_user("user_guest_ro", is_admin=False)
    await call_ws(
        hass,
        guest_conn,
        20,
        "latter/system/subscribe",
        studio_rev=STUDIO_REV,
    )
    assert guest_conn.errors == []
    guest_evt = guest_conn.messages[-1]["event"]
    assert guest_evt["session"]["role"] == "guest"

    await call_ws(
        hass,
        guest_conn,
        21,
        "latter/device/command",
        command="device_action",
        subentry_id=kitchen_coord.subentry_id,
        payload={"action": "find_my"},
        studio_rev=STUDIO_REV,
    )
    assert guest_conn.errors[-1][1] == "not_allowed"

    # 5) Bound `msp_admin`: Privacy Shield redacts camera_configs & calendar_entities, cannot escalate `studio_role_bindings`
    msp_conn = _ws_for_user("user_msp_ops", is_admin=False)
    await call_ws(
        hass,
        msp_conn,
        30,
        "latter/system/get_state",
        studio_rev=STUDIO_REV,
    )
    assert msp_conn.errors == []
    msp_state = msp_conn.sent[-1]["result"]
    assert msp_state["session"]["role"] == "msp_admin"
    assert msp_state["system_config"]["camera_configs"] == {}
    assert msp_state["system_config"]["calendar_entities"] == []
    assert msp_state["system_config"][CONF_STUDIO_ROLE_BINDINGS] == []

    await call_ws(
        hass,
        msp_conn,
        31,
        "latter/system/command",
        command="save_system_config",
        payload={"config": {CONF_LAN_MEDIA_BASE_URL: "http://10.0.0.5:8123"}},
        studio_rev=STUDIO_REV,
    )
    assert msp_conn.errors[-1][1] == "not_allowed"
    msp_conn.errors.clear()

    # 5b) msp_admin backup export strips admin-only keys, round-trip restore preserves them, and tampered restore is rejected
    await call_ws(
        hass,
        msp_conn,
        32,
        "latter/system/command",
        command="export_system_backup",
        payload={"name": "MSP Safe Export"},
        studio_rev=STUDIO_REV,
    )
    assert msp_conn.errors == []
    msp_bundle = dict(msp_conn.sent[-1]["result"]["bundle"])
    assert CONF_STUDIO_ROLE_BINDINGS not in msp_bundle["global_config"]
    assert CONF_LAN_MEDIA_BASE_URL not in msp_bundle["global_config"]

    await call_ws(
        hass,
        msp_conn,
        33,
        "latter/system/command",
        command="import_system_backup",
        payload={"bundle": msp_bundle},
        studio_rev=STUDIO_REV,
    )
    assert msp_conn.errors == []
    assert len(get_global_config(hass)[CONF_STUDIO_ROLE_BINDINGS]) == 3
    assert (
        get_global_config(hass)[CONF_LAN_MEDIA_BASE_URL]
        == "http://192.168.99.10:8123"
    )

    for idx_offset, injected_cfg in enumerate(
        (
            {
                CONF_STUDIO_ROLE_BINDINGS: [
                    {
                        "user_id": "user_unbound_stranger",
                        "role": "msp_admin",
                        "site_scope": "*",
                        "area_scope": [],
                    }
                ]
            },
            {CONF_LAN_MEDIA_BASE_URL: "http://10.99.0.1:8123"},
        ),
        start=34,
    ):
        tampered_bundle = {
            **msp_bundle,
            "global_config": {**msp_bundle["global_config"], **injected_cfg},
        }
        await call_ws(
            hass,
            msp_conn,
            idx_offset,
            "latter/system/command",
            command="import_system_backup",
            payload={"bundle": tampered_bundle},
            studio_rev=STUDIO_REV,
        )
        assert msp_conn.errors[-1][1] == "not_allowed"
        msp_conn.errors.clear()
    assert len(get_global_config(hass)[CONF_STUDIO_ROLE_BINDINGS]) == 3
    assert (
        get_global_config(hass)[CONF_LAN_MEDIA_BASE_URL]
        == "http://192.168.99.10:8123"
    )

    # 6) LatterWallpaperUploadView enforces Authorizer across unbound, member (403), and msp_admin (200)
    upload_view = LatterWallpaperUploadView(hass)
    jpeg_raw = make_jpeg_bytes(64, 64)

    def _make_upload_req(uid: str, *, is_admin: bool = False) -> Any:
        req = MultipartRequestMock(
            is_admin=is_admin,
            parts=[MultipartPartMock("file", file_bytes=jpeg_raw, filename="rbac.jpg")],
        )
        req._user = SimpleNamespace(id=uid, is_admin=is_admin)
        return req

    resp_unbound = await upload_view.post(_make_upload_req("user_unbound_stranger"))
    assert resp_unbound.status == 403
    resp_member = await upload_view.post(_make_upload_req("user_member_kit"))
    assert resp_member.status == 403
    resp_msp = await upload_view.post(_make_upload_req("user_msp_ops"))
    assert resp_msp.status == 200

    guest_conn.subscriptions.pop(20)()
    assert await hass.config_entries.async_unload(entry.entry_id) is True
