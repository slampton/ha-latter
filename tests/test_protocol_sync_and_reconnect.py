"""Regression tests for Protocol v1 echo loops, coordinator/hub/BLE/Studio invariants."""

from __future__ import annotations

import asyncio
import base64
from collections import OrderedDict
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import Event, SupportsResponse
from homeassistant.helpers import device_registry as dr
import pytest

from custom_components.latter.const import (
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_THEME_COLOR_HEX,
    DEFAULT_BLE_BEACON_UUID,
    MIN_PROTOCOL_REV,
    PROTOCOL_CAP_BITS,
    RPC_DEVICE_HELLO,
    RPC_DISPLAY_STATE,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.coordinator.protocol_transport import (
    _MAX_PREFS_PATCH_KEYS,
    CoordinatorTransport,
)
from custom_components.latter.feeds import (
    apply_coordinator_calendar_snapshot,
    apply_coordinator_weather_snapshot,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    is_own_area_write_event,
    mark_studio_ble_dirty,
    peek_domain_data,
    register_studio_subscriber,
)
from custom_components.latter.mdi_pack import get_mdi_catalog, mdi_icon_hash
from custom_components.latter.media.lyrics import async_push_music_lyrics
from custom_components.latter.media.state_payload import build_active_media_payload
from custom_components.latter.presence.ble_fabric import (
    build_survey_delta_payload,
    get_all_areas_presence_summary,
    get_ble_fabric,
)
from custom_components.latter.presence.ble_tracker import (
    SURVEY_RETENTION_SECONDS,
    LatterNativeBleTracker,
)
from custom_components.latter.protocol_codec import DomainPayloadPacker
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from custom_components.latter.studio.domains.system import (
    _cmd_clear_internal_logs,
    build_studio_state_payload,
)
from tests.helpers import (
    TEST_CORE_REV,
    ensure_area,
    ensure_bluetooth_manager,
    fire_latter_rpc,
    flush_debouncers,
    get_service_calls,
    inject_ble_adv,
    make_ibeacon_service_info,
    mock_service,
    register_entity,
    seed_ble_proxies,
    set_esphome_available,
)


def _prefs_fields(coord: Any) -> tuple[int, dict[str, Any]]:
    rev, payload = coord.domain_cache.get_device_prefs_payload()
    return rev, json.loads(str(payload["payload"]))


async def test_protocol_v1_device_prefs_cumulative_ack_and_save_custom_color(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify cumulative (acked_boot_id, acked_client_seq) across hello, set_device_prefs, and save_custom_color."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert isinstance(STUDIO_REV, int) and STUDIO_REV >= 1
    assert MIN_PROTOCOL_REV <= SUPPORTED_PROTOCOL_REV

    manifest_dict = {
        "display": 1,
        "w": 466,
        "h": 466,
        "shape": "circle",
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
    }

    # 1. device_hello carries (boot_id, client_seq) -> encoded into device_prefs JSON
    # Even when transport_just_synced is recent, ack_echo must bypass dedup skip and republish.
    coord._transport_reconnect_sync_mono = time.monotonic()
    await coord.async_handle_device_hello(
        boot_id="12345",
        manifest_raw=manifest_dict,
        prefs_seq=0,
        dirty_prefs=None,
        client_seq=4,
    )
    await hass.async_block_till_done()
    _, env = _prefs_fields(coord)
    assert len(env["d"]) == 94
    assert env["d"]["acked_boot_id"] == 12345
    assert env["d"]["acked_client_seq"] == 4

    # Out-of-order lower client_seq for same boot_id must NOT regress acked_client_seq
    coord.prefs.record_pref_client_ack("12345", 2)
    _, env_oo = _prefs_fields(coord)
    assert env_oo["d"]["acked_client_seq"] == 4

    # New boot_id resets acked_client_seq cleanly
    coord.prefs.record_pref_client_ack("99999", 1)
    _, nb_env = _prefs_fields(coord)
    assert nb_env["d"]["acked_boot_id"] == 99999
    assert nb_env["d"]["acked_client_seq"] == 1

    # 2. set_device_prefs with empty, rejected, or no-op changes still bumps device_prefs proto rev & echoes ACK
    _, env_before = _prefs_fields(coord)
    proto_rev_before = int(env_before["r"])
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {"base_seq": coord.prefs.prefs_seq, "changes": {}, "boot_id": "99999", "client_seq": 2},
    )
    _, env_empty = _prefs_fields(coord)
    proto_rev_empty = int(env_empty["r"])
    assert proto_rev_empty > proto_rev_before
    assert env_empty["d"]["acked_client_seq"] == 2

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {
            "base_seq": coord.prefs.prefs_seq,
            "changes": {"unknown_bogus_key": "123"},
            "boot_id": "99999",
            "client_seq": 3,
        },
    )
    _, env_rej = _prefs_fields(coord)
    proto_rev_rej = int(env_rej["r"])
    assert proto_rev_rej > proto_rev_empty
    assert env_rej["d"]["acked_client_seq"] == 3

    # 3. save_custom_color updates both accent_color="custom" and custom hex atomically with ACK
    rev_pre_color, env_pre_color = _prefs_fields(coord)
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "save_custom_color",
        {"hex_color": "#11AAFF", "name": "Ocean", "boot_id": "99999", "client_seq": 4},
    )
    rev_color, c_env = _prefs_fields(coord)
    assert rev_color > rev_pre_color
    assert int(c_env["r"]) > int(env_pre_color["r"])
    assert coord.device_data.get(CONF_THEME_COLOR_HEX) == "#11AAFF"
    assert coord.device_data.get("accent_color") == "custom"
    assert c_env["d"]["acked_boot_id"] == 99999
    assert c_env["d"]["acked_client_seq"] == 4


async def test_protocol_v1_push_seq_slots_lyrics_and_single_calendar_push(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify monotonic push_seq & area_id on slots, superseding lyrics drops, and single calendar push."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    slug = coord.device_slug

    # 1. Slots push carries monotonic push_seq and area_id
    mock_service(hass, "esphome", f"{slug}_latter_set_slots")
    await async_push_browse_slots(
        hass=hass,
        coord=coord,
        mode="areas",
        page=1,
        page_size=4,
        items=[],
        is_area_slots=False,
        req_id=10,
        area_id="",
    )
    await async_push_browse_slots(
        hass=hass,
        coord=coord,
        mode="area_light",
        page=1,
        page_size=4,
        items=[],
        is_area_slots=True,
        req_id=11,
        area_id="kitchen",
    )
    slot_calls = [
        c
        for c in get_service_calls(hass)
        if c.domain == "esphome" and c.service == f"{slug}_latter_set_slots"
    ]
    assert len(slot_calls) == 2
    assert slot_calls[0].data["push_seq"] == 1
    assert slot_calls[0].data["area_id"] == ""
    assert slot_calls[1].data["push_seq"] == 2
    assert slot_calls[1].data["area_id"] == "kitchen"

    # 2. Music lyrics push carries monotonic push_seq and drops superseded multi-chunk pushes
    delivered_chunks: list[dict[str, Any]] = []
    release_first = asyncio.Event()

    async def _lyrics_handler(call: Any) -> None:
        delivered_chunks.append(dict(call.data))
        if call.data["push_seq"] == 1 and call.data["chunk_index"] == 0:
            await release_first.wait()

    hass.services.async_register("esphome", f"{slug}_latter_set_music_lyrics", _lyrics_handler)
    many_lines = [{"t_ms": i * 1000, "text": f"Line {i}"} for i in range(40)]
    task1 = asyncio.create_task(
        async_push_music_lyrics(
            hass, coord, req_id=1, track_key="track_a", synced=True, lines=many_lines
        )
    )
    await asyncio.sleep(0)
    task2 = asyncio.create_task(
        async_push_music_lyrics(
            hass,
            coord,
            req_id=2,
            track_key="track_b",
            synced=True,
            lines=[{"t_ms": 0, "text": "Fresh"}],
        )
    )
    await asyncio.sleep(0)
    release_first.set()
    ok1, ok2 = await asyncio.gather(task1, task2)
    assert ok1 is False
    assert ok2 is True
    assert [c["push_seq"] for c in delivered_chunks] == [1, 2]

    # 3. calendar_fetch pushes calendar window ONCE to requester (exclude_subentry_id avoids double push)
    mock_service(hass, "esphome", f"{slug}_latter_set_calendar_view")
    hass.states.async_set("calendar.main", "off", {"friendly_name": "Main"})

    async def _fake_get_events(_call: Any) -> dict[str, Any]:
        return {"calendar.main": {"events": []}}

    hass.services.async_register(
        "calendar",
        "get_events",
        _fake_get_events,
        supports_response=SupportsResponse.ONLY,
    )
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "calendar_fetch",
        {"req_id": 7, "start_date": "2026-12-01", "days": 7},
    )
    await hass.async_block_till_done()
    cal_calls = [
        c
        for c in get_service_calls(hass)
        if c.domain == "esphome" and c.service == f"{slug}_latter_set_calendar_view"
    ]
    assert len(cal_calls) == 1
    assert cal_calls[0].data["push_seq"] == 1
    assert cal_calls[0].data["req_id"] == 7


async def test_runtime_dirty_flush_close_and_first_boot_capability_reload(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify runtime is_dirty/close/flush_if_dirty and flush-before-reload on new capabilities."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # Clean runtime flush_if_dirty is a no-op; dirty state flushes and clears dirty flag
    coord.runtime._dirty = False
    save_spy = AsyncMock()
    with patch.object(coord.runtime.store, "async_save", save_spy):
        await coord.async_flush_runtime_state_if_dirty()
        save_spy.assert_not_awaited()
        coord.visuals.current_wallpaper = "preset:aurora"
        coord.schedule_persist_runtime_state()
        assert coord.runtime.is_dirty is True
        await coord.async_flush_runtime_state_if_dirty()
        save_spy.assert_awaited_once()
        assert coord.runtime.is_dirty is False

    # First-boot hello adding a previously False capability flushes runtime state BEFORE async_schedule_reload
    call_order: list[str] = []

    async def _flush_spy() -> None:
        call_order.append("flush")

    def _reload_spy(_entry_id: str) -> None:
        call_order.append("reload")

    with (
        patch(
            "custom_components.latter.coordinator.hello_prefs.capability_fingerprint",
            side_effect=[
                (False, False, False, False),
                (True, False, False, False),
            ],
        ),
        patch.object(coord, "async_flush_runtime_state", side_effect=_flush_spy),
        patch.object(hass.config_entries, "async_schedule_reload", side_effect=_reload_spy),
    ):
        await coord.async_handle_device_hello(
            boot_id="44444",
            manifest_raw={"display": 1, "core_rev": TEST_CORE_REV, "proto_rev": SUPPORTED_PROTOCOL_REV},
        )
    assert call_order == ["flush", "reload"]

    # Unload flushes dirty runtime and closes store read-only
    coord.runtime._dirty = True
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert coord.runtime._closed is True


async def test_area_reset_sticky_reconnect_optimistic_guard_media_zero_and_feeds(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify area page/filter/debounce reset, sticky area on reconnect, optimistic guards, media_position=0.0, and feeds."""
    _entry, sys_obj, coord = await setup_latter_hub(hass)
    ensure_area(hass, "Office", area_id="office")

    # 1. async_set_active_area resets last_area_page/filter and cancels pending debounce on change
    debounce_unsub = MagicMock()
    coord.presence.last_area_page = 3
    coord.presence.last_area_filter = "light"
    coord.presence.replace_area_debounce_unsub(debounce_unsub)
    coord.async_set_active_area("office", handoff_media=False, sync_device_registry=False)
    assert coord.presence.active_area_id == "office"
    assert coord.presence.last_area_page == 1
    assert coord.presence.last_area_filter == ""
    debounce_unsub.assert_called_once()

    # 2. Sticky area with ble_auto_switch=False survives reconnect and post-delay reconnect
    coord.update_device_config(
        {**coord.device_data, CONF_BLE_BEACON_ENABLED: True, CONF_BLE_AUTO_SWITCH: False},
        bump_prefs_seq=False,
        mark_applied=True,
    )
    fake_tracker = MagicMock()
    fake_tracker.current_area_id = "kitchen"
    fake_tracker.packets_seen = 1
    orig_tracker = coord.presence.ble_tracker
    coord.presence.ble_tracker = fake_tracker
    try:
        await coord.transport.async_handle_reconnect()
        await coord.transport.async_finish_reconnect_post_delay()
        assert coord.presence.active_area_id == "office"
    finally:
        coord.presence.ble_tracker = orig_tracker

    # 3. Optimistic screen/screensaver state must NOT mutate when device command returns False
    coord.prefs.display_power_state = 2
    with patch.object(coord, "async_send_device_command", AsyncMock(return_value=False)):
        await coord.prefs.async_set_screen_light(turn_on=False)
        assert coord.prefs.display_power_state == 2
        await coord.prefs.async_set_screensaver(True)
        assert coord.prefs.display_power_state == 2

    # 4. build_active_media_payload preserves media_position == 0.0 and clears expired transfer_hold_spinup_until
    hass.states.async_set(
        "media_player.office_speaker",
        "playing",
        {
            "media_title": "Track Zero",
            "media_position": 0.0,
            "media_duration": 180,
            "volume_level": 0.5,
        },
    )
    coord.media.active_speaker = "media_player.office_speaker"
    coord.media.transfer_hold_spinup_until = time.monotonic() - 5.0
    _rev, media_payload = build_active_media_payload(coord)
    assert coord.media.transfer_hold_spinup_until == 0.0
    assert json.loads(str(media_payload["payload"]))["d"]["position"] == 0

    # 5. seed_bedtime_schedule_trackers seeds existing schedule trackers & feeds call targeted invalidate_domains
    coord.update_device_config(
        {**coord.device_data, "bedtime_schedule": True},
        bump_prefs_seq=False,
        mark_applied=True,
    )
    sys_obj._bedtime_sched_trackers.clear()
    sys_obj.seed_bedtime_schedule_trackers()
    assert coord.subentry_id in sys_obj._bedtime_sched_trackers

    inv_spy = MagicMock()
    with patch.object(coord, "invalidate_domains", inv_spy):
        apply_coordinator_weather_snapshot(
            coord,
            "weather.home",
            (
                [],
                {
                    "condition": "sunny",
                    "temperature": 22,
                    "humidity": 50,
                    "wind_speed": 8,
                    "wind_bearing": 180,
                    "high": 25,
                    "low": 14,
                    "temp_unit": "C",
                },
            ),
        )
        apply_coordinator_calendar_snapshot(coord, [], [])
    assert inv_spy.call_args_list[0].args == ("weather_forecast",)
    assert inv_spy.call_args_list[1].args == ("calendar_agenda",)


async def test_ble_rpa_shortcircuit_away_unmapped_delta_fusion_none_and_pruned_keys(
    hass: Any, make_esphome_device: Any, setup_latter_hub: Any
) -> None:
    """Verify BLE stale/weak short-circuit, Away cleanup, unmapped survey delta, fusion None, own-write suppression, and pruned keys."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Kitchen", area_id="kitchen")
    await seed_ble_proxies(
        hass, [("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen")]
    )
    fabric = get_ble_fabric(hass)

    esp_dev, esp_mac = make_esphome_device(
        hass, slug="rpa_unit", mac="aa:bb:cc:dd:ee:44", area_id="kitchen"
    )
    tracker = LatterNativeBleTracker(
        hass,
        beacon_uuid=DEFAULT_BLE_BEACON_UUID,
        device_slug="rpa_unit",
        on_area_detected=lambda _a, _s: None,
        esphome_device_id=esp_dev.id,
        manifest_beacon={"uuid": DEFAULT_BLE_BEACON_UUID, "major": 7, "minor": 8},
    )
    tracker.async_start()
    try:
        # Weak RSSI must short-circuit BEFORE _matches_target_device / record_matched_ble_address
        with patch.object(tracker, "_matches_target_device") as match_spy:
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    DEFAULT_BLE_BEACON_UUID,
                    rssi=-105,
                    source="AA:BB:CC:00:00:22",
                    obs_time=time.monotonic(),
                    address="77:66:55:44:33:22",
                    major=7,
                    minor=8,
                ),
            )
            match_spy.assert_not_called()
        assert "77:66:55:44:33:22" not in tracker._matched_ble_addresses

        # Unmapped proxy emits survey delta without device_slug
        deltas: list[Any] = []
        unsub_delta = fabric.register_survey_listener(deltas.append)
        try:
            inject_ble_adv(
                hass,
                make_ibeacon_service_info(
                    DEFAULT_BLE_BEACON_UUID,
                    rssi=-55,
                    source="FF:EE:DD:CC:BB:AA",
                    obs_time=time.monotonic(),
                    address=esp_mac,
                    major=7,
                    minor=8,
                ),
            )
            assert len(deltas) >= 1
            delta_payload = build_survey_delta_payload(
                deltas[-1], subentry_id=coord.subentry_id
            )
            assert "device_slug" not in delta_payload
        finally:
            unsub_delta()

        # Calibration row omits pruned filtered_rssi
        cal = tracker.get_scanner_calibration_telemetry()
        assert all("filtered_rssi" not in row for row in cal)

        # Valid mapped packet -> then Away timeout clears closest_scanner & prunes stale scanner states
        t0 = time.monotonic()
        inject_ble_adv(
            hass,
            make_ibeacon_service_info(
                DEFAULT_BLE_BEACON_UUID,
                rssi=-50,
                source="AA:BB:CC:00:00:22",
                obs_time=t0,
                address=esp_mac,
                major=7,
                minor=8,
            ),
        )
        assert tracker.current_area_id == "kitchen"
        assert tracker.closest_scanner != ""
        t_away = t0 + (2.0 * SURVEY_RETENTION_SECONDS + 30.0)
        tracker.check_away_timeout(t_away)
        assert tracker.is_away is True
        assert tracker.closest_scanner == ""
        assert tracker._scanner_states == {}
        assert tracker._unmapped_rssi == {}

        # Presence summary omits the 6 pruned keys (D-094 exposes has_ble_proxy for BLE-less Area UX)
        summary = get_all_areas_presence_summary(hass)
        assert summary
        for row in summary:
            assert "has_ble_proxy" in row
            for pruned_key in (
                "ble_occupied",
                "sensor_occupied",
                "tracker_count",
                "occupied_by",
                "persons",
                "closest_device",
            ):
                assert pruned_key not in row
    finally:
        tracker.async_stop()

    # Fusion sensor listener notifies when entity is removed (new_state is None, old_state is not None)
    register_entity(
        hass,
        "binary_sensor.kitchen_pir_removed",
        platform="mqtt",
        config_entry_id="mqtt_pir2",
        area_id="kitchen",
        original_device_class="motion",
    )
    hass.states.async_set(
        "binary_sensor.kitchen_pir_removed", "on", {"device_class": "motion"}
    )
    occ_hits: list[int] = []
    unsub_occ = fabric.register_occupancy_listener(lambda: occ_hits.append(1))
    try:
        occ_hits.clear()
        hass.states.async_remove("binary_sensor.kitchen_pir_removed")
        await hass.async_block_till_done()
        assert len(occ_hits) >= 1
    finally:
        unsub_occ()

    # Own area write suppression via shared is_own_area_write_event (non-popping TTL)
    dev_reg = dr.async_get(hass)
    dev_reg.async_update_device(coord.esphome_device_id, area_id="kitchen")
    get_domain_data(hass).own_area_writes[coord.esphome_device_id] = (
        "kitchen",
        time.monotonic(),
    )
    ev = Event(
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        {
            "action": "update",
            "device_id": coord.esphome_device_id,
            "changes": {"area_id": "living_room"},
        },
    )
    assert is_own_area_write_event(hass, ev) is True
    assert is_own_area_write_event(hass, ev) is True


async def test_studio_ble_dirty_rev_notifications_offline_status_and_controls_signature(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Studio ble_dirty_rev, subscriber notifications, offline-before-update precedence, and controls_signature."""
    _entry, sys_obj, coord = await setup_latter_hub(hass)

    # 1. mark_studio_ble_dirty increments leaf-tier studio_ble_dirty_rev
    dd = peek_domain_data(hass)
    assert dd is not None
    rev0 = dd.studio_ble_dirty_rev
    mark_studio_ble_dirty(hass)
    assert dd.studio_ble_dirty_rev == rev0 + 1

    # 2. rotate_signing_key and clear_internal_logs notify Studio subscribers
    studio_notifs: list[int] = []
    unsub = register_studio_subscriber(hass, lambda: studio_notifs.append(1))
    try:
        await sys_obj.async_rotate_hmac_secret()
        assert len(studio_notifs) == 1
        await _cmd_clear_internal_logs(hass, None, {}, {}, {})
        assert len(studio_notifs) == 2
    finally:
        unsub()

    # 3. Offline device with has_update=True must report status_code == "offline", NOT "update"
    slug = coord.device_slug
    register_entity(
        hass,
        f"update.{slug}_firmware",
        platform="esphome",
        device_id=coord.esphome_device_id,
    )
    hass.states.async_set(f"update.{slug}_firmware", "on")
    with patch.object(coord, "is_transport_unavailable", return_value=True):
        payload = build_studio_state_payload(hass, coord, include_catalog=False)
    dev_row = next(
        d for d in payload["system_devices"] if d["subentry_id"] == coord.subentry_id
    )
    assert dev_row["is_online"] is False
    assert dev_row["status_code"] == "offline"
    assert payload["live"]["active_wallpaper_id"] == coord.visuals.wallpaper_source

    # 4. system_devices.prefs updates when wallpaper_source changes
    dev_a = next(
        d for d in build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == coord.subentry_id
    )
    coord.update_device_config(
        {**coord.device_data, "wallpaper_source": "preset:aurora"},
        bump_prefs_seq=False,
        mark_applied=True,
    )
    dev_b = next(
        d for d in build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == coord.subentry_id
    )
    assert dev_a["prefs"]["wallpaper_source"] != dev_b["prefs"]["wallpaper_source"]
    assert dev_b["prefs"]["wallpaper_source"] == "preset:aurora"


@pytest.mark.asyncio
async def test_dynamic_icon_lru_evicts_and_repushes() -> None:
    """CoordinatorTransport mirrors firmware 64-slot / 24 KB LRU and re-pushes evicted icons."""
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


async def test_incremental_device_prefs_patch_and_granular_domain_invalidation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify device_prefs_patch delta pushes, >12-key full fallback, and split domain isolation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    try:
        calls = get_service_calls(hass)

        # 1. Cold push establishes full device_prefs baseline
        coord.transport.clear_last_pushed_proto()
        calls.clear()
        await coord.transport.async_push_dirty_proto_domains()
        prefs_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(prefs_calls) == 1
        assert prefs_calls[0].data["domain"] == "device_prefs"
        rev_full_1 = int(json.loads(str(prefs_calls[0].data["payload"]))["r"])

        # 2. Unchanged push emits zero prefs frames
        calls.clear()
        await coord.transport.async_push_dirty_proto_domains()
        assert not [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]

        # 3. Updating 2 keys pushes compact `device_prefs_patch` with strictly higher shared rev
        calls.clear()
        await coord.async_update_device_prefs(
            {"day_brightness": 88, "do_not_disturb": True}
        )
        await flush_debouncers(hass)
        patch_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(patch_calls) == 1
        assert patch_calls[0].data["domain"] == "device_prefs_patch"
        patch_env = json.loads(str(patch_calls[0].data["payload"]))
        rev_patch = int(patch_env["r"])
        assert rev_patch > rev_full_1
        assert patch_env["d"]["changes"]["day_brightness"] == 88
        assert patch_env["d"]["changes"]["do_not_disturb"] is True

        # 4. Updating > _MAX_PREFS_PATCH_KEYS (13 keys) falls back to full `device_prefs`
        calls.clear()
        bulk_updates = {
            "day_brightness": 72,
            "night_brightness": 18,
            "manual_brightness": 65,
            "day_start_hour": 6,
            "night_start_hour": 21,
            "alert_volume": 75,
            "volume_step_size": 8,
            "do_not_disturb": False,
            "dnd_allow_critical": False,
            "home_show_date": False,
            "home_show_time": False,
            "home_show_weather": False,
            "home_show_battery": False,
        }
        assert len(bulk_updates) > _MAX_PREFS_PATCH_KEYS
        await coord.async_update_device_prefs(bulk_updates)
        await flush_debouncers(hass)
        bulk_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(bulk_calls) == 1
        assert bulk_calls[0].data["domain"] == "device_prefs"
        rev_full_2 = int(json.loads(str(bulk_calls[0].data["payload"]))["r"])
        assert rev_full_2 > rev_patch

        # 5. Packer unit check: patch shares monotonic rev with full snapshot
        packer = DomainPayloadPacker(epoch=77)
        r1, _ = packer.pack("device_prefs", *(["0"] * 94))
        r2, patch_wire = packer.pack_device_prefs_patch(2, 0, 0, {"day_brightness": 91})
        r3, _ = packer.pack("device_prefs", *(["0"] * 94))
        assert (r1, r2, r3) == (1, 2, 3)
        assert json.loads(patch_wire)["d"]["changes"] == {"day_brightness": 91}

        # 6. Granular domain invalidation: notifications & wallpaper updates do not dirty area_telemetry
        coord.domain_cache.get_area_telemetry_payload()
        coord.domain_cache.get_device_media_urls_payload()
        coord.domain_cache.get_device_runtime_config_payload()
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("device_media_urls") is not None
        assert coord.domain_cache.get_payload("device_runtime_config") is not None

        coord.invalidate_domains("device_media_urls")
        assert coord.domain_cache.get_payload("device_media_urls") is None
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("device_runtime_config") is not None

        coord.domain_cache.get_device_media_urls_payload()
        coord.intercom.async_dispatch_notification(
            title="Test", message="Isolated alert", priority="normal", duration=10
        )
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("device_media_urls") is not None
        assert coord.domain_cache.get_payload("device_runtime_config") is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_same_boot_delta_sync_vs_cold_boot(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-2] same-boot reconnect skips unchanged domains while re-provisioning PIN session key."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    calls = get_service_calls(hass)
    manifest_raw = dict(coord.hardware_manifest)

    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later",
        return_value=lambda: None,
    ):
        # Initial cold boot `b007aa01` pushes all domains and provisions PIN key
        calls.clear()
        await coord.async_handle_device_hello(
            boot_id="b007aa01",
            manifest_raw=manifest_raw,
            prefs_seq=coord.prefs.prefs_seq,
            dirty_prefs=None,
        )
        await flush_debouncers(hass)
        initial_domains = {
            c.data.get("domain")
            for c in calls
            if c.service.endswith("_latter_push_v1")
        }
        assert {"area_telemetry", "device_media_urls", "device_runtime_config", "active_media", "weather_forecast", "device_prefs"} <= initial_domains
        boot1_kid = coord.transport.pin_key_id
        assert len(boot1_kid) == 8

        # Transient Wi-Fi drop + reconnect with SAME `boot_id` -> retains _last_pushed_proto AND keeps derived PIN key without any set_pin_key RPC!
        set_esphome_available(hass, coord.device_slug, False)
        await hass.async_block_till_done()
        calls.clear()

        set_esphome_available(hass, coord.device_slug, True)
        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "b007aa01",
            2,
            RPC_DEVICE_HELLO,
            {
                "boot_id": "b007aa01",
                "manifest": manifest_raw,
                "prefs_seq": coord.prefs.prefs_seq,
            },
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        same_boot_pushes = [c for c in calls if c.service.endswith("_latter_push_v1")]
        same_boot_pin_keys = [
            c
            for c in calls
            if c.service.endswith("_latter_device_command")
            and str(c.data.get("command") or "").startswith("set_pin_key:")
        ]
        assert same_boot_pushes == []
        assert same_boot_pin_keys == []
        assert coord.transport.pin_key_id == boot1_kid

        # New `boot_id` (`b007aa02`) forces full snapshot push of all domains and derives a fresh HKDF key_id
        calls.clear()
        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "b007aa02",
            1,
            RPC_DEVICE_HELLO,
            {
                "boot_id": "b007aa02",
                "manifest": manifest_raw,
                "prefs_seq": coord.prefs.prefs_seq,
            },
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        reboot_domains = {
            c.data.get("domain")
            for c in calls
            if c.service.endswith("_latter_push_v1")
        }
        assert {"area_telemetry", "device_media_urls", "device_runtime_config", "active_media", "weather_forecast", "device_prefs"} <= reboot_domains
        assert coord.transport.pin_key_id != boot1_kid

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_battery_display_off_deferral_and_wake_flush(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-4] battery screen-off defers non-wake pushes and flushes on wake while device_prefs pushes immediately."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord.has_battery is True
    calls = get_service_calls(hass)

    # Report display off (`power_state == 2`)
    await async_dispatch_bound_rpc(
        hass,
        coord,
        RPC_DISPLAY_STATE,
        {"power_state": 2, "brightness_pct": 0},
    )
    assert coord.prefs.is_battery_display_off_deferral_active() is True
    calls.clear()

    # Non-wake weather/media push is deferred while screen is off
    coord.cached_weather_payload = None
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    pushed_while_off = [
        c.data.get("domain")
        for c in calls
        if c.service.endswith("_latter_push_v1")
    ]
    assert "device_prefs" in pushed_while_off
    assert "weather_forecast" not in pushed_while_off
    assert "active_media" not in pushed_while_off

    # Wake display (`power_state == 0`) flushes deferred domains cleanly
    calls.clear()
    await async_dispatch_bound_rpc(
        hass,
        coord,
        RPC_DISPLAY_STATE,
        {"power_state": 0, "brightness_pct": 70},
    )
    await hass.async_block_till_done()
    await flush_debouncers(hass)
    assert coord.prefs.is_battery_display_off_deferral_active() is False
    flushed_domains = {
        c.data.get("domain")
        for c in calls
        if c.service.endswith("_latter_push_v1")
    }
    assert {"weather_forecast", "active_media"} <= flushed_domains
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_zero_seq_dirty_merge_and_client_ack_guard(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [A-7] prefs_seq==0 dirty merge and [A-8] record_pref_client_ack rejects client_seq==0."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    coord.prefs.prefs_seq = 0
    coord.prefs.prefs_key_seq.clear()

    # [A-8] client_seq == 0 returns False and does not clobber ack state
    assert coord.prefs.record_pref_client_ack("1001", 0) is False
    assert coord.prefs.record_pref_client_ack("1001", 5) is True

    # [A-7] prefs_seq == 0 with non-empty dirty_prefs merges offline edit instead of dropping it
    manifest_raw = dict(coord.hardware_manifest)
    await coord.async_handle_device_hello(
        boot_id="boot_zero_seq",
        manifest_raw=manifest_raw,
        prefs_seq=0,
        dirty_prefs={"night_brightness": 42},
        client_seq=3,
    )
    assert coord.get_device_pref("night_brightness") == 42
    assert coord.prefs.prefs_seq >= 1
    assert await hass.config_entries.async_unload(entry.entry_id) is True
