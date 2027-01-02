"""Regression and contract tests for Protocol v1 sync, Studio contract split, reconnect deferral, BLE, and delta patches."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import Event, SupportsResponse
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter.const import (
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_GLASS_STYLE,
    CONF_THEME_COLOR_HEX,
    DEFAULT_BLE_BEACON_UUID,
    DOMAIN,
    MIN_PROTOCOL_REV,
    RPC_DEVICE_HELLO,
    RPC_DISPLAY_STATE,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
    WALLPAPER_MAX_DIM,
)
from custom_components.latter.coordinator.protocol_transport import _MAX_PREFS_PATCH_KEYS
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.feeds import (
    apply_coordinator_calendar_snapshot,
    apply_coordinator_weather_snapshot,
)
from custom_components.latter.groups.device_groups import (
    GROUP_DISPLAY_DEVICE_KEYS,
    coordinator_supports_pref,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    is_own_area_write_event,
    mark_studio_ble_dirty,
    peek_domain_data,
    register_studio_subscriber,
)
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
from custom_components.latter.protocol_codec import (
    DomainPayloadPacker,
    pack_device_prefs_fields,
)
from custom_components.latter.protocol_specs import (
    DEVICE_PREF_SPEC_MAP,
    DEVICE_PREF_SPECS,
    GLASS_STYLE_OPTIONS,
    WORLD_CLOCK_CATALOG,
    WORLD_CLOCK_ZONES,
)
from custom_components.latter.repairs_keys import (
    ISSUE_INTEGRATION_UPDATE_RECOMMENDED,
    ISSUE_OUTDATED_FIRMWARE,
    integration_update_recommended_issue_id,
    outdated_firmware_issue_id,
)
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.services.rpc_receiver import RECONNECT_DEFER_SECONDS
from custom_components.latter.services.rpc_slots import (
    async_push_browse_slots,
    is_coord_in_quiet_mode,
)
from custom_components.latter.studio.commands import (
    StudioCommandError,
    async_execute_studio_command,
)
from custom_components.latter.studio.domains.system import (
    _cmd_clear_internal_logs,
    build_studio_state_payload,
    build_system_section,
)
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_device_settings,
)
from tests.helpers import (
    LATTER_DIR,
    TEST_CORE_REV,
    ensure_area,
    ensure_bluetooth_manager,
    find_entity_instance,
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
from tests.helpers.ha_setup import make_studio_ws


def _prefs_fields(coord: Any) -> tuple[int, dict[str, Any]]:
    rev, payload = coord.domain_cache.get_device_prefs_payload()
    return rev, json.loads(str(payload["payload"]))


def test_studio_contract_split_and_pref_ui_merge() -> None:
    """Verify `studio_contract.json` owns Studio metadata/UI while `protocol_v1.json` stays lean."""
    proto = json.loads((LATTER_DIR / "protocol_v1.json").read_text(encoding="utf-8"))
    contract = json.loads((LATTER_DIR / "studio_contract.json").read_text(encoding="utf-8"))

    assert isinstance(STUDIO_REV, int) and STUDIO_REV >= 1
    assert WALLPAPER_MAX_DIM == 1280
    assert contract["studio_contract"]["studio_rev"] == STUDIO_REV
    for excluded in ("studio_contract", "ha_services", "world_clock_zones", "world_clock_aliases"):
        assert excluded not in proto

    proto_keys = {spec["key"] for spec in proto["device_pref_specs"]}
    assert proto_keys == set(contract["device_pref_ui"])
    assert len(DEVICE_PREF_SPECS) == 91
    for raw_spec in proto["device_pref_specs"]:
        for ui_only in ("label", "section", "group_tier", "unit"):
            assert ui_only not in raw_spec

    assert "world_clock_aliases" not in contract
    assert "ha_services" not in contract
    assert len(WORLD_CLOCK_ZONES) == len(contract["world_clock_zones"])
    assert WORLD_CLOCK_CATALOG == WORLD_CLOCK_ZONES
    assert GLASS_STYLE_OPTIONS == ("auto", "clear", "dark")


async def test_outdated_firmware_repair_non_blocking_and_auto_clearing(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `proto_rev` compatibility Repairs (outdated & newer-than-integration) auto-clear and stay non-blocking."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    iss_reg = ir.async_get(hass)
    issue_id = outdated_firmware_issue_id(coord.subentry_id)
    newer_issue_id = integration_update_recommended_issue_id(coord.subentry_id)

    assert coord.core_rev == str(TEST_CORE_REV)
    assert coord.firmware_protocol_rev == SUPPORTED_PROTOCOL_REV
    assert (coord.firmware_outdated, coord.firmware_newer_than_integration) == (False, False)
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is None
    assert iss_reg.async_get_issue(DOMAIN, newer_issue_id) is None

    coord.runtime.hello_manifest = {"v": 2, "w": 466, "h": 466, "sdk": 2026010101}
    assert coord.core_rev == "" and coord.firmware_outdated is False

    old_proto = MIN_PROTOCOL_REV - 1
    calls = get_service_calls(hass)
    calls.clear()
    await coord.prefs.async_handle_device_hello(
        boot_id="boot_old",
        manifest_raw={
            "v": 2,
            "contract": 1,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "audio": 1,
            "mic": 1,
            "spk": 1,
            "core_rev": TEST_CORE_REV - 1,
            "proto_rev": old_proto,
        },
    )
    await flush_debouncers(hass)

    assert (coord.core_rev, coord.firmware_protocol_rev, coord.firmware_outdated) == (
        str(TEST_CORE_REV - 1),
        old_proto,
        True,
    )
    issue = iss_reg.async_get_issue(DOMAIN, issue_id)
    assert issue is not None and issue.is_fixable is False
    assert issue.severity == ir.IssueSeverity.WARNING
    assert issue.translation_key == ISSUE_OUTDATED_FIRMWARE
    assert issue.translation_placeholders == {
        "device": coord.device_title,
        "proto_rev": str(old_proto),
        "min_proto_rev": str(MIN_PROTOCOL_REV),
    }
    # OTA-Safe Quarantine suppresses Protocol v1 pushes while firmware_outdated is True
    assert coord.transport.is_ota_quarantined is True
    assert not any(c.service.endswith("_latter_push_v1") for c in calls)

    sys_section = build_system_section(hass, coord.subentry_id)
    assert sys_section["system_info"]["min_protocol_rev"] == MIN_PROTOCOL_REV
    assert sys_section["system_info"]["supported_protocol_rev"] == SUPPORTED_PROTOCOL_REV
    assert "min_firmware_sdk_rev" not in sys_section["system_info"]
    assert any(
        iss["kind"] == ISSUE_OUTDATED_FIRMWARE and f"{old_proto} < {MIN_PROTOCOL_REV}" in iss["detail"]
        for iss in sys_section["issues"]
    )
    dev_live = build_studio_state_payload(hass, coord)["live"]
    assert (dev_live["core_rev"], dev_live["proto_rev"], dev_live["firmware_outdated"]) == (
        str(TEST_CORE_REV - 1),
        old_proto,
        True,
    )
    assert "sdk_rev" not in dev_live
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["devices"][coord.subentry_id]["runtime"]["core_rev"] == str(TEST_CORE_REV - 1)
    assert diag["devices"][coord.subentry_id]["runtime"]["firmware_outdated"] is True

    future_proto = SUPPORTED_PROTOCOL_REV + 1
    await coord.prefs.async_handle_device_hello(
        boot_id="boot_future",
        manifest_raw={
            "v": 2,
            "contract": 1,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "core_rev": TEST_CORE_REV,
            "proto_rev": future_proto,
        },
    )
    assert (coord.firmware_outdated, coord.firmware_newer_than_integration) == (False, True)
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is None
    newer_issue = iss_reg.async_get_issue(DOMAIN, newer_issue_id)
    assert newer_issue is not None and newer_issue.translation_key == ISSUE_INTEGRATION_UPDATE_RECOMMENDED

    await coord.prefs.async_handle_device_hello(
        boot_id="boot_upgraded",
        manifest_raw={
            "v": 2,
            "contract": 1,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "audio": 1,
            "mic": 1,
            "spk": 1,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
    )
    await flush_debouncers(hass)
    assert coord.transport.is_ota_quarantined is False
    assert (coord.firmware_outdated, coord.firmware_newer_than_integration) == (False, False)
    assert any(c.service.endswith("_latter_push_v1") for c in calls)
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is None
    assert iss_reg.async_get_issue(DOMAIN, newer_issue_id) is None

    await coord.prefs.async_handle_device_hello(
        boot_id="boot_downgraded",
        manifest_raw={
            "v": 2,
            "w": 466,
            "h": 466,
            "display": 1,
            "core_rev": TEST_CORE_REV,
            "proto_rev": old_proto,
        },
    )
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is not None


async def test_reconnect_storm_deduplicated_across_rpc_receiver_and_device_hello(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify ESPHome reconnect derives PIN key locally (no set_pin_key RPC) and publishes each domain once."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    compact_manifest = {
        "v": 2,
        "w": 466,
        "h": 466,
        "shape": "circle",
        "display": 1,
        "stationary": 0,
        "battery": 1,
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
    }
    expected_once = (
        "active_media",
        "weather_forecast",
        "area_telemetry",
        "device_media_urls",
        "device_runtime_config",
        "calendar_agenda",
        "remote_catalog",
        "remote_live",
        "shortcuts",
    )
    calls = get_service_calls(hass)

    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None
    ):
        set_esphome_available(hass, coord.device_slug, False)
        await hass.async_block_till_done()
        calls.clear()

        set_esphome_available(hass, coord.device_slug, True)
        await hass.async_block_till_done()
        await flush_debouncers(hass)

        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "deadbeef01",
            1,
            "device_hello",
            {"boot_id": "deadbeef01", "manifest": compact_manifest, "prefs_seq": 0},
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)

    assert not [
        c
        for c in calls
        if c.service.endswith("_latter_device_command")
        and str(c.data.get("command") or "").startswith("set_pin_key:")
    ]
    assert len(coord.transport.pin_key_id) == 8
    pushed_domains = [str(c.data.get("domain")) for c in calls if c.service.endswith("_latter_push_v1")]
    for dom in expected_once:
        assert pushed_domains.count(dom) == 1, f"Domain {dom} pushed {pushed_domains.count(dom)} times"
    assert pushed_domains.index("remote_catalog") < pushed_domains.index("remote_live")
    assert pushed_domains.index("area_telemetry") < pushed_domains.index("remote_live")
    assert pushed_domains.index("remote_live") < pushed_domains.index("shortcuts")
    for feed_dom in ("weather_forecast", "calendar_agenda", "active_media"):
        assert pushed_domains.index("shortcuts") < pushed_domains.index(feed_dom)

    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None
    ):
        set_esphome_available(hass, coord.device_slug, False)
        await hass.async_block_till_done()
        calls.clear()

        set_esphome_available(hass, coord.device_slug, True)
        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "deadbeef02",
            1,
            "device_hello",
            {"boot_id": "deadbeef02", "manifest": compact_manifest, "prefs_seq": 0},
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)

    assert not [
        c
        for c in calls
        if c.service.endswith("_latter_device_command")
        and str(c.data.get("command") or "").startswith("set_pin_key:")
    ]
    pushed_domains_b = [str(c.data.get("domain")) for c in calls if c.service.endswith("_latter_push_v1")]
    for dom in expected_once:
        assert pushed_domains_b.count(dom) == 1
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_glass_style_capability_pruning_and_studio_command_public_seam(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `glass_style` end-to-end, Hardware Manifest v1 capability pruning, quiet mode, and `async_execute_studio_command`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug
    ent_reg = er.async_get(hass)
    ws = make_studio_ws(hass, coord.subentry_id)

    # 1) glass_style cleaners, select entity, packed wire fields, and Studio WS
    assert CONF_GLASS_STYLE == "glass_style" and CONF_GLASS_STYLE in GROUP_DISPLAY_DEVICE_KEYS
    assert coord.get_device_pref("glass_style") == "auto"
    assert clean_device_settings({"glass_style": "clear"}) == {"glass_style": "clear"}
    assert clean_device_settings({"glass_style": "dark"}) == {"glass_style": "dark"}
    with pytest.raises(SettingsScopeError):
        clean_device_settings({"glass_style": "Frosted"})

    glass_sel = find_entity_instance(hass, "select", f"select.{slug}_glass_style")
    assert (glass_sel.current_option, glass_sel.options) == ("auto", ["auto", "clear", "dark"])
    await glass_sel.async_select_option("dark")
    await hass.async_block_till_done()
    assert coord.get_device_pref("glass_style") == "dark"
    assert hass.states.get(f"select.{slug}_glass_style").state == "dark"

    packed_fields = pack_device_prefs_fields(
        max(1, coord.prefs.prefs_seq),
        {
            **coord.device_data,
            "ble_beacon_enabled": coord.presence.native_ble_tracking_enabled,
            "theme_color_hex": coord.cfg.device_custom_color,
        },
        supports_hw_jpeg=coord.supports_hw_jpeg,
        do_not_disturb=coord.prefs.do_not_disturb,
    )
    assert len(packed_fields) == 94
    assert packed_fields[31] == "dark"
    assert packed_fields[38:42] == (True, True, True, True)
    assert packed_fields[44] == "current_weather"
    _seq, prefs_payload = coord.domain_cache.get_device_prefs_payload()
    wire_d = json.loads(str(prefs_payload["payload"]))["d"]
    assert (len(wire_d), wire_d["glass_style"], wire_d["home_weather_tap_action"]) == (
        94,
        "dark",
        "current_weather",
    )
    assert (
        wire_d["home_show_date"],
        wire_d["home_show_time"],
        wire_d["home_show_weather"],
        wire_d["home_show_battery"],
    ) == (True, True, True, True)

    await ws.dev_cmd("save_device_config", {"config": {"glass_style": "clear"}})
    assert build_studio_state_payload(hass, coord)["config"]["glass_style"] == "clear"
    await ws.sys_cmd("apply_batch_device_setting", {"target": "all", "config": {"glass_style": "dark"}})
    assert coord.get_device_pref("glass_style") == "dark"

    # 2) async_execute_studio_command public seam & error contracts
    assert isinstance(await async_execute_studio_command(hass, "clear_internal_logs", {}), dict)
    await async_execute_studio_command(
        hass, "save_device_config", {"config": {"glass_style": "clear"}}, subentry_id=coord.subentry_id
    )
    assert coord.get_device_pref("glass_style") == "clear"
    await async_execute_studio_command(
        hass, "save_device_config", {"config": {"glass_style": "dark"}}, scope="device", coordinator=coord
    )
    assert coord.get_device_pref("glass_style") == "dark"

    for expected_code, args, kwargs in (
        ("unknown_command", ("no_such_studio_cmd",), {}),
        ("wrong_scope", ("clear_internal_logs",), {"scope": "device", "subentry_id": coord.subentry_id}),
        ("not_found", ("save_device_config", {"config": {}}), {"subentry_id": "missing_sub"}),
        (
            "invalid_format",
            ("save_device_config", {"config": "not_a_dict"}),
            {"subentry_id": coord.subentry_id},
        ),
    ):
        with pytest.raises(StudioCommandError) as exc_cmd:
            await async_execute_studio_command(hass, *args, **kwargs)
        assert exc_cmd.value.code == expected_code

    # 3) Hardware Manifest v1 capability reconciliation & DND quiet mode
    core_eids = (
        f"sensor.{slug}_timer_ends",
        f"binary_sensor.{slug}_timer_active",
        f"binary_sensor.{slug}_alarm_ringing",
        f"light.{slug}_screen",
        f"button.{slug}_dismiss_alert",
        f"button.{slug}_find_my_device",
        f"number.{slug}_alert_volume",
        f"select.{slug}_glass_style",
        f"select.{slug}_wake_word_mode",
        f"switch.{slug}_bedtime_mode",
        f"switch.{slug}_screensaver",
        f"switch.{slug}_do_not_disturb",
    )
    for eid in core_eids:
        assert ent_reg.async_get(eid) is not None

    await coord.prefs.async_handle_device_hello(
        boot_id="boot_wall_panel",
        manifest_raw={
            "v": 1,
            "w": 720,
            "h": 720,
            "shape": "square",
            "imu": 0,
            "battery": 0,
            "stationary": 1,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
    )
    assert (coord.has_imu, coord.is_roaming_device, coord.display_shape) == (False, False, "square")
    for pruned_eid in (
        f"select.{slug}_pickup_to_wake",
        f"switch.{slug}_voice_follows_me",
        f"switch.{slug}_ble_auto_switch",
    ):
        assert ent_reg.async_get(pruned_eid) is None
    for eid in core_eids:
        assert ent_reg.async_get(eid) is not None

    assert coordinator_supports_pref(coord, DEVICE_PREF_SPEC_MAP["do_not_disturb"]) is True
    assert coordinator_supports_pref(coord, DEVICE_PREF_SPEC_MAP["home_show_battery"]) is False
    await coord.prefs.async_update_device_prefs({"do_not_disturb": True})
    assert is_coord_in_quiet_mode(coord) is True
    calls = get_service_calls(hass)
    calls.clear()
    await hass.services.async_call(
        DOMAIN,
        "notify",
        {"target_device": slug, "title": "Quiet Check", "message": "Suppressed", "priority": "normal"},
        blocking=True,
    )
    assert not any(c.service.endswith("_latter_show_notification") for c in calls)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_reconnect_deferral_hello_fallback_and_unload_cleanup(hass: Any, setup_latter_hub: Any) -> None:
    """Verify 0.5s deferred reconnect prevents stale pref overwrite, falls back on silence, and cancels cleanly."""
    from pytest_homeassistant.common import async_fire_time_changed

    assert RECONNECT_DEFER_SECONDS == 0.5
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    receiver = coord.transport.rpc_receiver
    assert receiver is not None
    calls = get_service_calls(hass)

    await coord.prefs.async_update_device_prefs({"night_brightness": 35})
    coord.prefs.prefs_seq = 5
    coord.prefs.prefs_key_seq.clear()
    await flush_debouncers(hass)

    full_manifest = {
        "v": 2,
        "contract": 1,
        "w": 1024,
        "h": 600,
        "shape": "square",
        "display": 1,
        "stationary": 0,
        "battery": 1,
        "audio": 1,
        "mic": 1,
        "spk": 1,
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
        "video": {"hw_jpeg": 1, "max_w": 768, "max_h": 592, "max_fps": 10, "grid_fps": 5},
    }

    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None
    ):
        set_esphome_available(hass, coord.device_slug, False)
        await hass.async_block_till_done()
        calls.clear()

        set_esphome_available(hass, coord.device_slug, True)
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert receiver._unsub_reconnect_timer is not None
        assert not [c for c in calls if c.service.endswith("_latter_push_v1")]

        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "cafe4401",
            1,
            "device_hello",
            {
                "boot_id": "cafe4401",
                "manifest": full_manifest,
                "prefs_seq": 6,
                "dirty_prefs": {"night_brightness": 55},
            },
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert receiver._unsub_reconnect_timer is None
        assert (coord.get_device_pref("night_brightness"), coord.prefs.prefs_seq) == (55, 7)

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        await flush_debouncers(hass)

    prefs_pushes = [
        c for c in calls if c.service.endswith("_latter_push_v1") and c.data.get("domain") == "device_prefs"
    ]
    assert len(prefs_pushes) == 1
    prefs_env = json.loads(str(prefs_pushes[0].data.get("payload") or "{}"))
    assert (prefs_env["d"]["prefs_seq"], prefs_env["d"]["night_brightness"]) == (7, 55)
    assert not [
        c
        for c in calls
        if c.service.endswith("_latter_device_command")
        and str(c.data.get("command") or "").startswith("set_pin_key:")
    ]

    expected_core_domains = {
        "active_media",
        "weather_forecast",
        "area_telemetry",
        "device_media_urls",
        "device_runtime_config",
        "device_prefs",
    }
    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None
    ):
        set_esphome_available(hass, coord.device_slug, False)
        await hass.async_block_till_done()
        calls.clear()

        set_esphome_available(hass, coord.device_slug, True)
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert receiver._unsub_reconnect_timer is not None
        assert not [c for c in calls if c.service.endswith("_latter_push_v1")]

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert receiver._unsub_reconnect_timer is None
        fallback_domains = {str(c.data.get("domain")) for c in calls if c.service.endswith("_latter_push_v1")}
        assert expected_core_domains <= fallback_domains

        calls.clear()
        await coord.prefs.async_handle_device_hello(
            boot_id="cafe4402", manifest_raw=full_manifest, prefs_seq=7, dirty_prefs=None
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        reboot_domains = {str(c.data.get("domain")) for c in calls if c.service.endswith("_latter_push_v1")}
        assert expected_core_domains <= reboot_domains

        coord.transport.on_transport_reconnected()
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        calls.clear()
        await coord.prefs.async_handle_device_hello(
            boot_id="cafe4402", manifest_raw=full_manifest, prefs_seq=7, dirty_prefs=None
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert not [c for c in calls if c.service.endswith("_latter_push_v1")]

    set_esphome_available(hass, coord.device_slug, False)
    await hass.async_block_till_done()
    set_esphome_available(hass, coord.device_slug, True)
    await hass.async_block_till_done()
    assert receiver._unsub_reconnect_timer is not None
    set_esphome_available(hass, coord.device_slug, False)
    await hass.async_block_till_done()
    assert receiver._unsub_reconnect_timer is None

    set_esphome_available(hass, coord.device_slug, True)
    await hass.async_block_till_done()
    assert receiver._unsub_reconnect_timer is not None
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert receiver._unsub_reconnect_timer is None


async def test_protocol_v1_device_prefs_cumulative_ack_zero_seq_dirty_and_save_custom_color(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [A-7] prefs_seq==0 dirty merge, [A-8] client_seq==0 guard, cumulative (acked_boot_id, acked_client_seq), and save_custom_color."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert isinstance(STUDIO_REV, int) and STUDIO_REV >= 1
    assert MIN_PROTOCOL_REV <= SUPPORTED_PROTOCOL_REV

    # [A-8] client_seq == 0 returns False; [A-7] prefs_seq == 0 merges non-empty dirty_prefs
    coord.prefs.prefs_seq = 0
    coord.prefs.prefs_key_seq.clear()
    assert coord.prefs.record_pref_client_ack("1001", 0) is False
    assert coord.prefs.record_pref_client_ack("1001", 5) is True

    manifest_dict = {
        "display": 1,
        "w": 466,
        "h": 466,
        "shape": "circle",
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
    }
    coord._transport_reconnect_sync_mono = time.monotonic()
    await coord.prefs.async_handle_device_hello(
        boot_id="12345",
        manifest_raw=manifest_dict,
        prefs_seq=0,
        dirty_prefs={"night_brightness": 42},
        client_seq=4,
    )
    await hass.async_block_till_done()
    assert coord.get_device_pref("night_brightness") == 42
    assert coord.prefs.prefs_seq >= 1
    _, env = _prefs_fields(coord)
    assert len(env["d"]) == 94
    assert (env["d"]["acked_boot_id"], env["d"]["acked_client_seq"]) == (12345, 4)

    coord.prefs.record_pref_client_ack("12345", 2)
    assert _prefs_fields(coord)[1]["d"]["acked_client_seq"] == 4

    coord.prefs.record_pref_client_ack("99999", 1)
    _, nb_env = _prefs_fields(coord)
    assert (nb_env["d"]["acked_boot_id"], nb_env["d"]["acked_client_seq"]) == (99999, 1)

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
    assert int(env_rej["r"]) > proto_rev_empty
    assert env_rej["d"]["acked_client_seq"] == 3

    rev_pre_color, env_pre_color = _prefs_fields(coord)
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "save_custom_color",
        {"hex_color": "#11AAFF", "name": "Ocean", "boot_id": "99999", "client_seq": 4},
    )
    rev_color, c_env = _prefs_fields(coord)
    assert rev_color > rev_pre_color and int(c_env["r"]) > int(env_pre_color["r"])
    assert coord.device_data.get(CONF_THEME_COLOR_HEX) == "#11AAFF"
    assert coord.device_data.get("accent_color") == "custom"
    assert (c_env["d"]["acked_boot_id"], c_env["d"]["acked_client_seq"]) == (99999, 4)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_protocol_v1_push_seq_slots_lyrics_and_single_calendar_push(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify monotonic push_seq & area_id on slots, superseding lyrics drops, and single calendar push."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    slug = coord.device_slug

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
    assert (slot_calls[0].data["push_seq"], slot_calls[0].data["area_id"]) == (1, "")
    assert (slot_calls[1].data["push_seq"], slot_calls[1].data["area_id"]) == (2, "kitchen")

    delivered_chunks: list[dict[str, Any]] = []
    release_first = asyncio.Event()

    async def _lyrics_handler(call: Any) -> None:
        delivered_chunks.append(dict(call.data))
        if call.data["push_seq"] == 1 and call.data["chunk_index"] == 0:
            await release_first.wait()

    hass.services.async_register("esphome", f"{slug}_latter_set_music_lyrics", _lyrics_handler)
    many_lines = [{"t_ms": i * 1000, "text": f"Line {i}"} for i in range(40)]
    task1 = asyncio.create_task(
        async_push_music_lyrics(hass, coord, req_id=1, track_key="track_a", synced=True, lines=many_lines)
    )
    await asyncio.sleep(0)
    task2 = asyncio.create_task(
        async_push_music_lyrics(
            hass, coord, req_id=2, track_key="track_b", synced=True, lines=[{"t_ms": 0, "text": "Fresh"}]
        )
    )
    await asyncio.sleep(0)
    release_first.set()
    assert await asyncio.gather(task1, task2) == [False, True]
    assert [c["push_seq"] for c in delivered_chunks] == [1, 2]

    mock_service(hass, "esphome", f"{slug}_latter_set_calendar_view")
    hass.states.async_set("calendar.main", "off", {"friendly_name": "Main"})

    async def _fake_get_events(_call: Any) -> dict[str, Any]:
        return {"calendar.main": {"events": []}}

    hass.services.async_register(
        "calendar", "get_events", _fake_get_events, supports_response=SupportsResponse.ONLY
    )
    await async_dispatch_bound_rpc(
        hass, coord, "calendar_fetch", {"req_id": 7, "start_date": "2026-12-01", "days": 7}
    )
    await hass.async_block_till_done()
    cal_calls = [
        c
        for c in get_service_calls(hass)
        if c.domain == "esphome" and c.service == f"{slug}_latter_set_calendar_view"
    ]
    assert len(cal_calls) == 1
    assert (cal_calls[0].data["push_seq"], cal_calls[0].data["req_id"]) == (1, 7)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_runtime_dirty_flush_close_and_first_boot_capability_reload(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify runtime is_dirty/close/flush_if_dirty and flush-before-reload on new capabilities."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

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

    call_order: list[str] = []

    async def _flush_spy() -> None:
        call_order.append("flush")

    def _reload_spy(_entry_id: str) -> None:
        call_order.append("reload")

    with (
        patch(
            "custom_components.latter.coordinator.hello_prefs.capability_fingerprint",
            side_effect=[(False, False, False, False), (True, False, False, False)],
        ),
        patch.object(coord, "async_flush_runtime_state", side_effect=_flush_spy),
        patch.object(hass.config_entries, "async_schedule_reload", side_effect=_reload_spy),
    ):
        await coord.prefs.async_handle_device_hello(
            boot_id="44444",
            manifest_raw={"display": 1, "core_rev": TEST_CORE_REV, "proto_rev": SUPPORTED_PROTOCOL_REV},
        )
    assert call_order == ["flush", "reload"]

    coord.runtime._dirty = True
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert coord.runtime._closed is True


async def test_area_reset_sticky_reconnect_optimistic_guard_media_zero_and_feeds(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify area page/filter/debounce reset, sticky area on reconnect, optimistic guards, media_position=0.0, and feeds."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    ensure_area(hass, "Office", area_id="office")

    debounce_unsub = MagicMock()
    coord.presence.last_area_page = 3
    coord.presence.last_area_filter = "light"
    coord.presence.replace_area_debounce_unsub(debounce_unsub)
    coord.presence.set_active_area("office", handoff_media=False, sync_device_registry=False)
    assert (
        coord.presence.active_area_id,
        coord.presence.last_area_page,
        coord.presence.last_area_filter,
    ) == (
        "office",
        1,
        "",
    )
    debounce_unsub.assert_called_once()

    coord.prefs.update_device_config(
        {**coord.device_data, CONF_BLE_BEACON_ENABLED: True, CONF_BLE_AUTO_SWITCH: False},
        bump_prefs_seq=False,
        mark_applied=True,
    )
    fake_tracker = MagicMock(current_area_id="kitchen", packets_seen=1)
    orig_tracker = coord.presence.ble_tracker
    coord.presence.ble_tracker = fake_tracker
    try:
        await coord.transport.async_handle_reconnect()
        await coord.transport.async_finish_reconnect_post_delay()
        assert coord.presence.active_area_id == "office"
    finally:
        coord.presence.ble_tracker = orig_tracker

    coord.prefs.display_power_state = 2
    with patch.object(coord.transport, "async_send_device_command", AsyncMock(return_value=False)):
        await coord.prefs.async_set_screen_light(turn_on=False)
        assert coord.prefs.display_power_state == 2
        await coord.prefs.async_set_screensaver(True)
        assert coord.prefs.display_power_state == 2

    hass.states.async_set(
        "media_player.office_speaker",
        "playing",
        {"media_title": "Track Zero", "media_position": 0.0, "media_duration": 180, "volume_level": 0.5},
    )
    coord.media.active_speaker = "media_player.office_speaker"
    coord.media.transfer_hold_spinup_until = time.monotonic() - 5.0
    _rev, media_payload = build_active_media_payload(coord)
    assert coord.media.transfer_hold_spinup_until == 0.0
    assert json.loads(str(media_payload["payload"]))["d"]["position"] == 0

    coord.prefs.update_device_config(
        {**coord.device_data, "bedtime_schedule": True}, bump_prefs_seq=False, mark_applied=True
    )
    sys_obj._bedtime_sched_trackers.clear()
    sys_obj.seed_bedtime_schedule_trackers()
    assert coord.subentry_id in sys_obj._bedtime_sched_trackers

    inv_spy = MagicMock()
    with patch.object(coord.domain_cache, "invalidate", inv_spy):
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
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ble_rpa_shortcircuit_away_unmapped_delta_fusion_none_and_pruned_keys(
    hass: Any, make_esphome_device: Any, setup_latter_hub: Any
) -> None:
    """Verify BLE weak short-circuit, Away cleanup, unmapped survey delta, fusion None, own-write suppression, and pruned keys."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Kitchen", area_id="kitchen")
    await seed_ble_proxies(hass, [("kit_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen")])
    fabric = get_ble_fabric(hass)

    esp_dev, esp_mac = make_esphome_device(hass, slug="rpa_unit", mac="aa:bb:cc:dd:ee:44", area_id="kitchen")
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
            assert "device_slug" not in build_survey_delta_payload(deltas[-1], subentry_id=coord.subentry_id)
        finally:
            unsub_delta()

        assert all("filtered_rssi" not in row for row in tracker.get_scanner_calibration_telemetry())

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
        assert tracker.current_area_id == "kitchen" and tracker.closest_scanner != ""
        tracker.check_away_timeout(t0 + (2.0 * SURVEY_RETENTION_SECONDS + 30.0))
        assert (tracker.is_away, tracker.closest_scanner) == (True, "")
        assert tracker._scanner_states == {} and tracker._unmapped_rssi == {}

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

    register_entity(
        hass,
        "binary_sensor.kitchen_pir_removed",
        platform="mqtt",
        config_entry_id="mqtt_pir2",
        area_id="kitchen",
        original_device_class="motion",
    )
    hass.states.async_set("binary_sensor.kitchen_pir_removed", "on", {"device_class": "motion"})
    occ_hits: list[int] = []
    unsub_occ = fabric.register_occupancy_listener(lambda: occ_hits.append(1))
    try:
        occ_hits.clear()
        hass.states.async_remove("binary_sensor.kitchen_pir_removed")
        await hass.async_block_till_done()
        assert len(occ_hits) >= 1
    finally:
        unsub_occ()

    dev_reg = dr.async_get(hass)
    dev_reg.async_update_device(coord.esphome_device_id, area_id="kitchen")
    get_domain_data(hass).own_area_writes[coord.esphome_device_id] = ("kitchen", time.monotonic())
    ev = Event(
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        {"action": "update", "device_id": coord.esphome_device_id, "changes": {"area_id": "living_room"}},
    )
    assert is_own_area_write_event(hass, ev) is True
    assert is_own_area_write_event(hass, ev) is True
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_studio_ble_dirty_rev_notifications_offline_status_and_controls_signature(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Studio ble_dirty_rev, subscriber notifications, offline-before-update precedence, and wallpaper_source prefs."""
    entry, sys_obj, coord = await setup_latter_hub(hass)

    dd = peek_domain_data(hass)
    assert dd is not None
    rev0 = dd.studio_ble_dirty_rev
    mark_studio_ble_dirty(hass)
    assert dd.studio_ble_dirty_rev == rev0 + 1

    studio_notifs: list[int] = []
    unsub = register_studio_subscriber(hass, lambda: studio_notifs.append(1))
    try:
        await sys_obj.async_rotate_hmac_secret()
        assert len(studio_notifs) == 1
        await _cmd_clear_internal_logs(hass, None, {}, {}, {})
        assert len(studio_notifs) == 2
    finally:
        unsub()

    slug = coord.device_slug
    register_entity(hass, f"update.{slug}_firmware", platform="esphome", device_id=coord.esphome_device_id)
    hass.states.async_set(f"update.{slug}_firmware", "on")
    with patch.object(coord.transport, "is_transport_unavailable", return_value=True):
        payload = build_studio_state_payload(hass, coord, include_catalog=False)
    dev_row = next(d for d in payload["system_devices"] if d["subentry_id"] == coord.subentry_id)
    assert (dev_row["is_online"], dev_row["status_code"]) == (False, "offline")
    assert payload["live"]["active_wallpaper_id"] == coord.visuals.wallpaper_source

    dev_a = next(
        d
        for d in build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == coord.subentry_id
    )
    coord.prefs.update_device_config(
        {**coord.device_data, "wallpaper_source": "preset:aurora"}, bump_prefs_seq=False, mark_applied=True
    )
    dev_b = next(
        d
        for d in build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == coord.subentry_id
    )
    assert dev_a["prefs"]["wallpaper_source"] != dev_b["prefs"]["wallpaper_source"]
    assert dev_b["prefs"]["wallpaper_source"] == "preset:aurora"
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_incremental_device_prefs_patch_and_granular_domain_invalidation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify device_prefs_patch delta pushes, >12-key full fallback, and split domain isolation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    try:
        calls = get_service_calls(hass)

        coord.transport.clear_last_pushed_proto()
        calls.clear()
        await coord.transport.async_push_dirty_proto_domains()
        prefs_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(prefs_calls) == 1 and prefs_calls[0].data["domain"] == "device_prefs"
        rev_full_1 = int(json.loads(str(prefs_calls[0].data["payload"]))["r"])

        calls.clear()
        await coord.transport.async_push_dirty_proto_domains()
        assert not [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]

        calls.clear()
        await coord.prefs.async_update_device_prefs({"day_brightness": 88, "do_not_disturb": True})
        await flush_debouncers(hass)
        patch_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(patch_calls) == 1 and patch_calls[0].data["domain"] == "device_prefs_patch"
        patch_env = json.loads(str(patch_calls[0].data["payload"]))
        rev_patch = int(patch_env["r"])
        assert rev_patch > rev_full_1
        assert (patch_env["d"]["changes"]["day_brightness"], patch_env["d"]["changes"]["do_not_disturb"]) == (
            88,
            True,
        )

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
        await coord.prefs.async_update_device_prefs(bulk_updates)
        await flush_debouncers(hass)
        bulk_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(bulk_calls) == 1 and bulk_calls[0].data["domain"] == "device_prefs"
        assert int(json.loads(str(bulk_calls[0].data["payload"]))["r"]) > rev_patch

        packer = DomainPayloadPacker(epoch=77)
        r1, _ = packer.pack("device_prefs", *(["0"] * 94))
        r2, patch_wire = packer.pack_device_prefs_patch(2, 0, 0, {"day_brightness": 91})
        r3, _ = packer.pack("device_prefs", *(["0"] * 94))
        assert (r1, r2, r3) == (1, 2, 3)
        assert json.loads(patch_wire)["d"]["changes"] == {"day_brightness": 91}

        coord.domain_cache.get_area_telemetry_payload()
        coord.domain_cache.get_device_media_urls_payload()
        coord.domain_cache.get_device_runtime_config_payload()
        coord.domain_cache.invalidate("device_media_urls")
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


async def test_same_boot_delta_sync_vs_cold_boot_and_battery_display_off_deferral(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-2] same-boot reconnect skips unchanged domains + [B-4] battery screen-off deferral & wake flush."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord.has_battery is True
    calls = get_service_calls(hass)
    manifest_raw = dict(coord.hardware_manifest)
    expected_domains = {
        "area_telemetry",
        "device_media_urls",
        "device_runtime_config",
        "active_media",
        "weather_forecast",
        "device_prefs",
    }

    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None
    ):
        calls.clear()
        await coord.prefs.async_handle_device_hello(
            boot_id="b007aa01", manifest_raw=manifest_raw, prefs_seq=coord.prefs.prefs_seq, dirty_prefs=None
        )
        await flush_debouncers(hass)
        initial_domains = {c.data.get("domain") for c in calls if c.service.endswith("_latter_push_v1")}
        assert expected_domains <= initial_domains
        boot1_kid = coord.transport.pin_key_id
        assert len(boot1_kid) == 8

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
            {"boot_id": "b007aa01", "manifest": manifest_raw, "prefs_seq": coord.prefs.prefs_seq},
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert [c for c in calls if c.service.endswith("_latter_push_v1")] == []
        assert [
            c
            for c in calls
            if c.service.endswith("_latter_device_command")
            and str(c.data.get("command") or "").startswith("set_pin_key:")
        ] == []
        assert coord.transport.pin_key_id == boot1_kid

        calls.clear()
        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "b007aa02",
            1,
            RPC_DEVICE_HELLO,
            {"boot_id": "b007aa02", "manifest": manifest_raw, "prefs_seq": coord.prefs.prefs_seq},
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        reboot_domains = {c.data.get("domain") for c in calls if c.service.endswith("_latter_push_v1")}
        assert expected_domains <= reboot_domains
        assert coord.transport.pin_key_id != boot1_kid

    # [B-4] Battery screen-off defers non-wake pushes while device_prefs pushes immediately; wake flushes
    await async_dispatch_bound_rpc(hass, coord, RPC_DISPLAY_STATE, {"power_state": 2, "brightness_pct": 0})
    assert coord.prefs.is_battery_display_off_deferral_active() is True
    calls.clear()

    coord.cached_weather_payload = None
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    pushed_while_off = [c.data.get("domain") for c in calls if c.service.endswith("_latter_push_v1")]
    assert "device_prefs" in pushed_while_off
    assert "weather_forecast" not in pushed_while_off
    assert "active_media" not in pushed_while_off

    calls.clear()
    await async_dispatch_bound_rpc(hass, coord, RPC_DISPLAY_STATE, {"power_state": 0, "brightness_pct": 70})
    await hass.async_block_till_done()
    await flush_debouncers(hass)
    assert coord.prefs.is_battery_display_off_deferral_active() is False
    flushed_domains = {c.data.get("domain") for c in calls if c.service.endswith("_latter_push_v1")}
    assert {"weather_forecast", "active_media"} <= flushed_domains
    assert await hass.config_entries.async_unload(entry.entry_id) is True
