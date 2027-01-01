"""Regression tests for Fresh-Eyes Audit Wave 3 HA backend, security, protocol, and intercom fixes."""

from __future__ import annotations

import asyncio
import base64
from collections import OrderedDict
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from aiohttp.test_utils import make_mocked_request
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from multidict import CIMultiDict
import pytest

from custom_components.latter import (
    _async_prune_deleted_area_from_site_config,
)
from custom_components.latter.areas.sync import sync_esphome_device_area
from custom_components.latter.audit_log import get_audit_store
from custom_components.latter.cameras.stream_hub import (
    LatterCameraStreamHub,
)
from custom_components.latter.const import (
    CONF_AREA_FUSION_CONFIG,
    CONF_DEFAULT_AREA,
    CONF_GAMES_ITEMS,
    CONF_TOOLS_ITEMS,
    PROTOCOL_CAP_BITS,
)
from custom_components.latter.coordinator.hello_prefs import (
    _DEV_PREFS_DOMAIN_KEYS,
)
from custom_components.latter.coordinator.intercom_state import IntercomSession
from custom_components.latter.coordinator.protocol_transport import (
    CoordinatorTransport,
    resolve_shortcut_wire_items,
)
from custom_components.latter.coordinator.runtime import (
    apply_stored_runtime,
    build_persisted_snapshot,
)
from custom_components.latter.http.camera_views import (
    _allowed_camera_entities_for_device,
)
from custom_components.latter.http.proxy_views import (
    is_private_or_loopback_client,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_system_config_rev,
    is_own_area_write_event,
    reset_domain_runtime_caches,
)
from custom_components.latter.intercom.call_hub import (
    CallHub,
    _coord_area_info,
)
from custom_components.latter.intercom.session import (
    INTERCOM_FLAG_TALKING,
    INTERCOM_FRAME_PCM_BYTES,
    CallParticipant,
    CallSession,
    pack_audio_frame,
)
from custom_components.latter.mdi_pack import get_mdi_catalog, mdi_icon_hash
from custom_components.latter.media_cache import MediaBudgetManager
from custom_components.latter.presence.ble_math import (
    normalize_ble_scanner_offsets,
)
from custom_components.latter.protocol_codec import (
    DomainPayloadPacker,
    ProtoTruncationTracker,
    bind_proto_truncation_tracker,
    get_proto_truncation_stats,
)
from custom_components.latter.protocol_shortcuts import (
    SHORTCUT_VALUE_TEXT_MAX,
    shortcut_records,
)
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
from custom_components.latter.site_runtime import get_site_runtime
from custom_components.latter.studio.commands import _actor_from_ws_connection
from custom_components.latter.studio.domains.common import (
    is_coordinator_online_for_studio,
)
from custom_components.latter.studio.domains.devices_queries import (
    build_system_device_item,
)
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_system_settings,
)
from custom_components.latter.wallpapers.media_import import (
    _stage_late_item_outside_lock,
)
from custom_components.latter.wallpapers.models import (
    MAX_WALLPAPER_UPLOAD_BYTES,
)


def _mock_request(remote: str, headers: dict[str, str] | list[tuple[str, str]]) -> object:
    req = make_mocked_request("GET", "/api/latter/test", headers=CIMultiDict(headers))
    req = req.clone(remote=remote)
    return req


def test_h12_lan_guard_rejects_spoofed_proxy_hops() -> None:
    """H-12: All X-Forwarded-For hops and single-IP/Forwarded proxy headers must be private."""
    assert is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"X-Forwarded-For": "10.0.20.12, 192.168.1.1"})
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"X-Forwarded-For": "127.0.0.1, 203.0.113.5"})
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", [("X-Forwarded-For", "10.0.0.5"), ("X-Forwarded-For", "198.51.100.7")])
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"X-Real-IP": "198.51.100.9"})
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"CF-Connecting-IP": "203.0.113.42"})
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"True-Client-IP": "198.51.100.10"})
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"Forwarded": "for=127.0.0.1, for=203.0.113.8"})
    )
    assert not is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"Forwarded": "for=_obfuscated"})
    )
    assert is_private_or_loopback_client(
        _mock_request("127.0.0.1", {"Forwarded": 'for="[fd00::1]:443";proto=https'})
    )


@pytest.mark.asyncio
async def test_h13_audit_store_reload_no_duplication_and_non_primary_site(
    hass: HomeAssistant,
) -> None:
    """H-13: Unload + reload must not double entries and must re-hydrate non-primary sites."""
    for site_id in ("primary", "guest_house"):
        store = get_audit_store(hass, site_id)
        await store.async_load()
        store.record(action="test_op", message=f"evt-1-{site_id}")
        store.record(action="test_op", message=f"evt-2-{site_id}")
        await store.async_flush(close=True)
        assert not store.loaded
        assert store.entries() == []

    # Reload via site reset (mirrors real integration unload/setup)
    for site_id in ("primary", "guest_house"):
        get_site_runtime(hass, site_id).reset()
        reloaded = get_audit_store(hass, site_id)
        assert not reloaded.loaded
        await reloaded.async_load()
        assert reloaded.loaded
        rows = reloaded.entries()
        assert len(rows) == 2
        reloaded.record(action="test_op", message=f"evt-3-{site_id}")
        await reloaded.async_flush(close=False)
        assert len(reloaded.entries()) == 3


@pytest.mark.asyncio
async def test_h14_alert_camera_ttl_and_stream_exclusion(
    hass: HomeAssistant,
) -> None:
    """H-14: Ephemeral alert camera expires on TTL/dismiss and never widens live MJPEG streams."""
    coord = SimpleNamespace(
        hass=hass,
        device_slug="desk_1",
        get_opt=lambda _k, d=None: d,
        transport=SimpleNamespace(
            build_camera_snapshot_url=lambda cam, cache_bust="": f"/snap/{cam}?v={cache_bust}"
        ),
        prefs=SimpleNamespace(visible_camera_entities=["camera.visible_front"]),
        schedule_persist_runtime_state=lambda: None,
        async_send_device_command=AsyncMock(return_value=True),
    )
    ic = IntercomSession(coord)  # type: ignore[arg-type]
    coord.intercom = ic

    ic.async_dispatch_notification(
        "Door", "Motion", duration=5, camera_entity="camera.unlisted_porch"
    )
    # Snapshot allows unexpired alert camera; live stream strictly excludes it
    assert "camera.unlisted_porch" in _allowed_camera_entities_for_device(
        coord, include_alert_camera=True  # type: ignore[arg-type]
    )
    assert "camera.unlisted_porch" not in _allowed_camera_entities_for_device(
        coord, include_alert_camera=False  # type: ignore[arg-type]
    )

    # Expiry revokes snapshot access immediately
    ic.alert_camera_expires_mono = time.monotonic() - 1.0
    assert "camera.unlisted_porch" not in _allowed_camera_entities_for_device(
        coord, include_alert_camera=True  # type: ignore[arg-type]
    )

    # Dismissing alert clears ephemeral camera grant
    ic.async_dispatch_notification(
        "Door", "Ring", duration=10, camera_entity="camera.unlisted_porch"
    )
    assert ic.active_alert_camera_entity == "camera.unlisted_porch"
    await ic.async_dismiss_alert()
    assert ic.active_alert_camera_entity == ""


def test_h15_pin_nonce_persists_across_same_boot_reload(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H-15: Persisted (pin_key_id, pin_last_nonce) survives HA reload for same boot_id."""
    monkeypatch.setattr(
        "custom_components.latter.coordinator.protocol_transport.resolve_esphome_noise_psk",
        lambda _h, _d: b"\x11" * 32,
    )
    sched_calls = 0

    def _make_coord(boot_id: str) -> SimpleNamespace:
        nonlocal sched_calls

        def _sched() -> None:
            nonlocal sched_calls
            sched_calls += 1

        c = SimpleNamespace(
            hass=hass,
            subentry_id="sub_1",
            esphome_device_id="esp_1",
            is_ble_tag=False,
            is_cleaned_up=False,
            last_boot_id=boot_id,
            schedule_persist_runtime_state=_sched,
            intercom=SimpleNamespace(alert_id=0),
            media=SimpleNamespace(
                active_speaker="",
                last_speaker="",
                active_remote_slot=1,
                remote_session_active=False,
                remote_session_area_id="",
                last_media_uri="",
                last_media_type="music",
                last_media_title="",
                last_media_artist="",
                last_media_album="",
                last_media_duration=0.0,
                last_media_position=0.0,
                persisted_media_position=0.0,
                apply_active_speaker_change=lambda *_a, **_k: None,
                restore_remote_session_state=lambda *_a, **_k: None,
            ),
            prefs=SimpleNamespace(
                last_device_health=None,
                prefs_seq=1,
                prefs_key_seq={},
                device_config_rev=1,
                pin_lockout=SimpleNamespace(
                    export_state=lambda: {}, load_state=lambda _s: None
                ),
            ),
            presence=SimpleNamespace(
                active_area_id="", matched_ble_addresses=[]
            ),
            visuals=SimpleNamespace(
                current_wallpaper="", current_screensaver_photo=""
            ),
            runtime=SimpleNamespace(hello_manifest={}, last_boot_id=boot_id),
        )
        c.transport = CoordinatorTransport(c, b"\x22" * 32)  # type: ignore[arg-type]
        return c

    c1 = _make_coord("123456")
    assert c1.transport.refresh_pin_session_key()
    c1.transport.record_pin_nonce(42)
    assert sched_calls == 1
    snap = build_persisted_snapshot(c1)  # type: ignore[arg-type]
    assert snap["pin_key_id"] == c1.transport.pin_key_id
    assert snap["pin_last_nonce"] == 42

    # Same boot_id after HA reload restores pin_last_nonce == 42
    c2 = _make_coord("123456")
    apply_stored_runtime(c2, snap)  # type: ignore[arg-type]
    assert c2.transport.refresh_pin_session_key()
    assert c2.transport.pin_last_nonce == 42

    # New ESP32 boot_id resets pin_last_nonce to 0
    c3 = _make_coord("999999")
    apply_stored_runtime(c3, snap)  # type: ignore[arg-type]
    c3.last_boot_id = "999999"
    assert c3.transport.refresh_pin_session_key()
    assert c3.transport.pin_last_nonce == 0


@pytest.mark.asyncio
async def test_h11_dynamic_icon_lru_evicts_and_repushes() -> None:
    """H-11: CoordinatorTransport mirrors firmware 64-slot / 24 KB LRU and re-pushes evicted icons."""
    cat = get_mdi_catalog()
    cat.preload()
    hass = MagicMock()
    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))

    coord = SimpleNamespace(
        hass=hass,
        esphome_device_id="dev1",
        is_cleaned_up=False,
        is_ble_tag=False,
        supports_icon_cache=True,
        firmware_proto_caps=1 << PROTOCOL_CAP_BITS["icon_cache"],
    )
    transport = SimpleNamespace(
        _coord=coord,
        entered_hibernate=False,
        pushed_icon_hashes=OrderedDict(),
        packer=DomainPayloadPacker(epoch=11),
        is_transport_unavailable=lambda: False,
    )

    # Collect 70 distinct non-core icon hashes from catalog directly via known slugs
    # Push abacus first, then flood 66 synthetic entries into the LRU to force eviction
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    h_abacus = mdi_icon_hash("mdi:abacus")
    assert h_abacus in transport.pushed_icon_hashes
    first_calls = hass.services.async_call.await_count

    # Simulate 65 subsequent dynamic icons entering the 64-slot cache
    fake_icons = {
        f"{0x20000000 + i:08x}": base64.b64encode(b"x" * 16).decode("ascii")
        for i in range(65)
    }
    CoordinatorTransport._record_pushed_icon_map(transport, fake_icons)
    assert len(transport.pushed_icon_hashes) <= 64
    assert h_abacus not in transport.pushed_icon_hashes

    # Re-requesting mdi:abacus now re-pushes it instead of silently assuming firmware still has it
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert hass.services.async_call.await_count > first_calls
    assert h_abacus in transport.pushed_icon_hashes

    # Ephemeral browse icons stay tracked separately and clear persistent tracking on 64-slot combined overflow
    transport.pushed_icon_hashes.clear()
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:account-cowboy-hat"], svc="desk_latter_push_v1", ephemeral=True
    )
    h_cowboy = mdi_icon_hash("mdi:account-cowboy-hat")
    assert h_cowboy not in transport.pushed_icon_hashes
    assert h_cowboy in transport._ephemeral_icon_bytes
    overflow_eph = {
        f"{0x30000000 + i:08x}": base64.b64encode(b"y" * 16).decode("ascii")
        for i in range(65)
    }
    CoordinatorTransport._record_pushed_icon_map(transport, overflow_eph, ephemeral=True)
    assert len(transport.pushed_icon_hashes) == 0
    assert len(transport._ephemeral_icon_bytes) == 0


def test_h17_and_h19_backend_survey_and_site_scope(hass: HomeAssistant) -> None:
    """H-17 & H-19: Active BLE device gets survey rows on Overview; admin WS gets site_scope='*'."""
    conn = SimpleNamespace(user=SimpleNamespace(id="admin-1"))
    actor = _actor_from_ws_connection(conn, {"expected_config_rev": 3})  # type: ignore[arg-type]
    assert actor.site_scope == "*"
    assert actor.expected_rev == 3

    tracker = SimpleNamespace(
        get_scanner_calibration_telemetry=lambda: [{"scanner": "proxy_a", "rssi": -62}],
        winning_rssi=-62,
        winning_distance_m=1.4,
        packets_seen=12,
        current_area_id="office",
    )
    coord = SimpleNamespace(
        subentry_id="ble_sub_1",
        device_slug="keys_tag",
        device_title="Keys",
        is_ble_tag=True,
        esphome_device_id="",
        device_group="ble_tags",
        hardware_manifest={},
        has_battery=True,
        has_ble_beacon=False,
        is_round_display=False,
        has_imu=False,
        is_roaming_device=True,
        supports_hw_jpeg=False,
        is_online=True,
        is_device_away=lambda: False,
        is_transport_unavailable=lambda: False,
        is_ble_sleep_expected=lambda: False,
        device_state=lambda *_a: None,
        device_entity=lambda *_a: None,
        get_current_area_and_distance=lambda: ("Office", {"distance_m": 1.4}),
        presence=SimpleNamespace(
            active_area_id="office",
            active_area_name="Office",
            assigned_person="",
            ble_tracker=tracker,
            native_ble_tracking_enabled=False,
            has_assigned_area=False,
            configured_default_area="",
            ble_target_address="",
            configured_ble_category="ble_tag",
            cached_ble_model=None,
        ),
        prefs=SimpleNamespace(
            device_config_rev=1,
            device_remote_group="",
            pinned_items=[],
            device_telemetry={},
            last_device_health=None,
            has_security_pin=False,
        ),
        transport=SimpleNamespace(entered_hibernate=False),
        cfg=SimpleNamespace(device_remote_group=""),
        live_subentry_data=lambda: {},
        get_opt=lambda _k, d=None: d,
    )
    item = build_system_device_item(
        hass,
        coord,  # type: ignore[arg-type]
        current_subentry_id="ble_sub_1",
        group_name_map={},
        registries=(ar.async_get(hass), dr.async_get(hass), MagicMock(entities=SimpleNamespace(values=lambda: []))),
        is_online=True,
        survey_subentry_id="",
    )
    assert item["ble_survey_rows"] == [{"scanner": "proxy_a", "rssi": -62}]


def test_m10_byte_budget_chunking_and_truncation_telemetry(hass: HomeAssistant) -> None:
    """M-10: Chunked domains enforce max_payload_bytes, UTF-8 value_text bytes, and truncation counts."""
    tracker = ProtoTruncationTracker()
    packer = DomainPayloadPacker(epoch=5)
    with bind_proto_truncation_tracker(tracker):
        # 1) icon_pack with 20 x 1024-byte icons stays <= 16384 bytes per frame
        big_b64 = base64.b64encode(b"\xaa" * 1024).decode("ascii")
        icon_map = {f"{0x10000000 + i:08x}": big_b64 for i in range(20)}
        _, ic_frames = packer.pack_icon_pack(icon_map)
        ic_budget = PROTOCOL_V1_DATA["domains"]["icon_pack"]["max_payload_bytes"]
        assert len(ic_frames) >= 2
        assert all(len(f.encode("utf-8")) <= ic_budget for f in ic_frames)

        # 2) shortcuts with max dock + titles + large pinned stays <= 16384 bytes per frame
        dock = [
            {"k": "entity", "t": f"light.dock_room_{i}", "a": "toggle", "l": "X" * 24, "i": "mdi:lightbulb", "v": "100%"}
            for i in range(24)
        ]
        titles = {str(p): f"Page Title {p:02d} Long" for p in range(32)}
        pinned = [
            {"k": "entity", "t": f"sensor.long_entity_name_number_{i:03d}", "a": "toggle", "l": "L" * 24, "i": "mdi:thermometer", "v": "22.5 C", "p": i // 12, "c": i % 4, "r": (i // 4) % 3}
            for i in range(120)
        ]
        _, sc_frames = packer.pack_shortcuts(dock, pinned, titles)
        sc_budget = PROTOCOL_V1_DATA["domains"]["shortcuts"]["max_payload_bytes"]
        assert all(len(f.encode("utf-8")) <= sc_budget for f in sc_frames)

        # 3) UTF-8 byte cap on shortcut value_text
        recs = shortcut_records(
            [{"kind": "entity", "target": "sensor.t", "action": "toggle", "value_text": "🔥" * 12}]
        )
        assert len(recs[0]["v"].encode("utf-8")) <= SHORTCUT_VALUE_TEXT_MAX

        # 4) resolve_shortcut_wire_items records truncation on overflow
        resolve_shortcut_wire_items(
            hass,
            [{"kind": "route", "target": "app:music"} for _ in range(5)],
            max_len=3,
        )
        stats = get_proto_truncation_stats(tracker=tracker)
        assert stats.get("shortcuts.items", 0) >= 2


def test_m12_area_sync_preserves_own_writes_after_return(
    hass: HomeAssistant, make_esphome_device
) -> None:
    """M-12: sync_esphome_device_area keeps TTL own_writes after return for nested EventBus listeners."""
    area_reg = ar.async_get(hass)
    area = area_reg.async_create("Workshop")
    dev, _mac = make_esphome_device(
        hass, slug="workshop_desk", name="Workshop Desk", mac="aa:bb:cc:dd:ee:01"
    )
    res = sync_esphome_device_area(
        hass, dev.id, area.id, require_ble_proxy_area=False
    )
    assert res is not None
    evt = Event(
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        {"action": "update", "device_id": dev.id, "changes": {"area_id": None}},
    )
    assert is_own_area_write_event(hass, evt)


def test_m13_and_m17_intercom_uplink_validation_and_default_area(
    hass: HomeAssistant,
) -> None:
    """M-13 & M-17: Device-to-Device uplink validates header/TALKING/PTT; _coord_area_info reads default area."""
    hub = CallHub(hass)
    sess = CallSession(
        call_id="c_test1",
        kind="device",
        state="active",
        caller_subentry_id="sub_a",
        target_id="desk_b",
        target_name="Desk B",
    )
    part_a = CallParticipant(
        subentry_id="sub_a",
        device_slug="desk_a",
        device_name="Desk A",
        duplex="ptt",
        muted=False,
        talking=False,
        connected=True,
    )
    part_b = CallParticipant(
        subentry_id="sub_b",
        device_slug="desk_b",
        device_name="Desk B",
        duplex="full",
        muted=False,
        talking=True,
        connected=True,
    )
    sess.participants = {"sub_a": part_a, "sub_b": part_b}
    hub._sessions[sess.call_id] = sess

    pcm = b"\x01\x00" * (INTERCOM_FRAME_PCM_BYTES // 2)
    valid_talking = pack_audio_frame(pcm, seq=1, ts_ms=20, flags=INTERCOM_FLAG_TALKING)
    valid_silent = pack_audio_frame(pcm, seq=2, ts_ms=40, flags=0)

    # PTT not talking -> dropped
    hub.route_uplink_frame("c_test1", "sub_a", valid_talking)
    assert part_b.rx_queue.empty()

    # PTT talking + malformed frame -> dropped
    part_a.talking = True
    hub.route_uplink_frame("c_test1", "sub_a", b"not-a-valid-latter-frame")
    assert part_b.rx_queue.empty()

    # PTT talking + missing TALKING flag -> dropped
    hub.route_uplink_frame("c_test1", "sub_a", valid_silent)
    assert part_b.rx_queue.empty()

    # Valid talking frame -> forwarded
    hub.route_uplink_frame("c_test1", "sub_a", valid_talking)
    assert part_b.rx_queue.qsize() == 1

    # M-17: _coord_area_info resolves configured_default_area when active_area_id is empty
    area = ar.async_get(hass).async_create("Studio")
    coord = SimpleNamespace(
        presence=SimpleNamespace(active_area_id="", configured_default_area=area.id),
        get_opt=lambda k, d="": area.id if k == CONF_DEFAULT_AREA else d,
    )
    assert _coord_area_info(hass, coord) == (area.id, "Studio")


@pytest.mark.asyncio
async def test_m14_targeted_camera_revocation_preserves_device_intercom(
    hass: HomeAssistant,
) -> None:
    """M-14: Removing camera.side revokes only camera.side streams/doorbell calls, preserving Device calls."""
    cam_hub = LatterCameraStreamHub(hass, media_budget=MediaBudgetManager())
    assert cam_hub._max_concurrent_ingests == 6  # Matches disjoint MediaBudgetManager video cap

    ev_front = cam_hub._register_stream_handle("sub_1", ("camera.front",))
    ev_side = cam_hub._register_stream_handle("sub_1", ("camera.side",))
    revoked = cam_hub.revoke_device_streams("sub_1", removed_cameras={"camera.side"})
    assert revoked == 1
    assert ev_side.is_set()
    assert not ev_front.is_set()

    call_hub = CallHub(hass)
    dev_sess = CallSession(
        call_id="c_dev",
        kind="device",
        state="active",
        caller_subentry_id="sub_1",
        target_id="b",
        target_name="B",
        participants={
            "sub_1": CallParticipant("sub_1", "a", "A", duplex="full"),
            "sub_2": CallParticipant("sub_2", "b", "B", duplex="full"),
        },
    )
    door_sess = CallSession(
        call_id="c_door",
        kind="doorbell",
        state="active",
        caller_subentry_id="sub_1",
        target_id="camera.side",
        target_name="Side Door",
        camera_entity="camera.side",
        participants={"sub_1": CallParticipant("sub_1", "a", "A", duplex="full")},
    )
    call_hub._sessions["c_dev"] = dev_sess
    call_hub._sessions["c_door"] = door_sess

    ended = await call_hub.async_revoke_doorbell_calls_for_cameras(
        {"camera.side"}, subentry_id="sub_1"
    )
    assert ended == 1
    assert "c_door" not in call_hub._sessions
    assert "c_dev" in call_hub._sessions


@pytest.mark.asyncio
async def test_m15_and_m16_global_save_and_inflight_task_cancellation(
    hass: HomeAssistant,
) -> None:
    """M-15 & M-16: Area prune bumps system_config_rev; reset cancels in-flight async tasks."""
    dd = get_domain_data(hass)
    mock_store = SimpleNamespace(async_save=AsyncMock())
    dd.global_store = mock_store  # type: ignore[assignment]
    dd.global_config[CONF_AREA_FUSION_CONFIG] = {"deleted_area": {"enabled": True}}
    rev_before = get_system_config_rev(hass)

    await _async_prune_deleted_area_from_site_config(hass, "deleted_area")
    assert "deleted_area" not in dd.global_config[CONF_AREA_FUSION_CONFIG]
    assert get_system_config_rev(hass) == rev_before + 1
    mock_store.async_save.assert_awaited_once()

    # M-16: in-flight tasks cancelled on reset
    t_wp = asyncio.create_task(asyncio.sleep(60))
    t_lyr = asyncio.create_task(asyncio.sleep(60))
    t_cal = asyncio.create_task(asyncio.sleep(60))
    site = get_site_runtime(hass)
    site.inflight_wallpaper_transcodes["k"] = t_wp
    site.inflight_lyrics["k"] = t_lyr
    dd.inflight_calendar_windows[("cal", "2026-01-01", "2026-01-02")] = t_cal

    reset_domain_runtime_caches(hass)
    await asyncio.sleep(0)
    assert t_wp.cancelled()
    assert t_lyr.cancelled()
    assert t_cal.cancelled()
    assert not dd.inflight_calendar_windows


def test_l7_l8_l9_cleaners_hibernate_and_media_retry_cap(tmp_path) -> None:
    """L-7, L-8, L-9: tools/games pref mapping, strict cleaner validation, hibernate offline, retry cap."""
    assert CONF_TOOLS_ITEMS in _DEV_PREFS_DOMAIN_KEYS
    assert CONF_GAMES_ITEMS in _DEV_PREFS_DOMAIN_KEYS

    with pytest.raises(SettingsScopeError):
        clean_system_settings({"custom_colors": ["not-a-mapping"]})
    with pytest.raises(SettingsScopeError):
        clean_system_settings({"custom_colors": [{"hex": "not-hex"}]})
    with pytest.raises(SettingsScopeError):
        clean_system_settings({"ignored_discovered_devices": [123]})
    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_ble_scanner_offsets({"  ": 1.0}, strict=True)
    with pytest.raises(ValueError, match="at most 1"):
        normalize_ble_scanner_offsets({"AA": 1.0, "BB": 2.0}, max_entries=1, strict=True)

    hib_coord = SimpleNamespace(
        is_ble_tag=False,
        is_transport_unavailable=lambda: False,
        transport=SimpleNamespace(entered_hibernate=True),
    )
    assert is_coordinator_online_for_studio(MagicMock(), hib_coord) is False  # type: ignore[arg-type]

    # L-9: oversized retry media file rejected before read_bytes()
    big_file = tmp_path / "huge.jpg"
    with big_file.open("wb") as fh:
        fh.seek(MAX_WALLPAPER_UPLOAD_BYTES)
        fh.write(b"\x00")
    staged, err = _stage_late_item_outside_lock(
        tmp_path, ("huge.jpg", "huge.jpg", big_file, "abc", None)
    )
    assert staged is None
    assert err is not None and "15 MB" in err["error"]
