"""Regression and contract tests for the Latter v3.0.0 Pre-GA Architecture Overhaul."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import patch

from homeassistant.helpers import (
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter.config_defaults import compute_hardware_defaults
from custom_components.latter.const import (
    CONF_BLE_AUTO_SWITCH,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_GROUP,
    CONF_GLASS_STYLE,
    CONF_NATIVE_BLE_TRACKING,
    CONF_SYNC_DEVICE_AREA,
    DOMAIN,
    MIN_PROTOCOL_REV,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
    WALLPAPER_MAX_DIM,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.groups.device_groups import (
    GROUP_DISPLAY_DEVICE_KEYS,
    coordinator_supports_pref,
)
from custom_components.latter.protocol_codec import (
    DomainPayloadPacker,
    clean_proto_text,
    encode_proto_json,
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
from custom_components.latter.services.rpc_receiver import (
    MAX_RPC_BYTES,
    RECONNECT_DEFER_SECONDS,
    RpcDeduplicator,
)
from custom_components.latter.services.rpc_slots import is_coord_in_quiet_mode
from custom_components.latter.studio.commands import (
    StudioCommandError,
    async_execute_studio_command,
)
from custom_components.latter.studio.domains.system import (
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
    call_ws,
    find_entity_instance,
    fire_latter_rpc,
    flush_debouncers,
    get_service_calls,
    make_ws_connection,
    set_esphome_available,
)


def _encode_rpc_frame(boot_hex: str, seq: int, body: str) -> str:
    return f"{boot_hex}:{seq}|{body}"


def test_studio_contract_split_and_pref_ui_merge() -> None:
    """Verify `studio_contract.json` owns Studio metadata/UI while `protocol_v1.json` stays lean."""
    proto = json.loads((LATTER_DIR / "protocol_v1.json").read_text(encoding="utf-8"))
    contract = json.loads((LATTER_DIR / "studio_contract.json").read_text(encoding="utf-8"))

    assert isinstance(STUDIO_REV, int) and STUDIO_REV >= 1
    assert WALLPAPER_MAX_DIM == 1280
    assert contract["studio_contract"]["studio_rev"] == STUDIO_REV
    assert "studio_contract" not in proto
    assert "ha_services" not in proto
    assert "world_clock_zones" not in proto
    assert "world_clock_aliases" not in proto

    proto_keys = {spec["key"] for spec in proto["device_pref_specs"]}
    ui_keys = set(contract["device_pref_ui"])
    assert proto_keys == ui_keys
    assert len(DEVICE_PREF_SPECS) == 87
    for raw_spec in proto["device_pref_specs"]:
        for ui_only in ("label", "section", "group_tier", "unit"):
            assert ui_only not in raw_spec

    assert len(WORLD_CLOCK_ZONES) == len(contract["world_clock_zones"])
    assert len(WORLD_CLOCK_CATALOG) == len(contract["world_clock_zones"]) + len(
        contract["world_clock_aliases"]
    )
    assert GLASS_STYLE_OPTIONS == ("Auto", "Clear", "Dark")


def test_proto_compact_json_sanitization_and_shortcuts_packing() -> None:
    """Verify `clean_proto_text` strips control chars while preserving punctuation verbatim in JSON."""
    raw = 'A\\B|C;D"E\x1eF\x1fG\nH'
    cleaned = clean_proto_text(raw)
    assert cleaned == 'A\\B|C;D"E F G H'
    assert "\x1e" not in cleaned
    assert "\x1f" not in cleaned

    capped = clean_proto_text("a|b\\c;d", 4)
    assert capped == "a|b\\"

    items = [
        {"k": "entity", "t": "light.k1", "l": "Alpha | Beta; C\\D"},
        {"k": "entity", "t": "light.k2", "l": 'Second "Entry"'},
    ]
    encoded = encode_proto_json(items)
    assert json.loads(encoded) == items

    _rev, packed = DomainPayloadPacker(epoch=3).pack("shortcuts", 0, 1, items, 0, [], {})
    env = json.loads(packed)
    assert env["v"] == 1 and env["e"] == 3
    assert env["d"]["dock_items"] == items


def test_rpc_deduplicator_atomic_frames_boot_rollover_and_16k_limit() -> None:
    """Verify `MAX_RPC_BYTES == 16384`, atomic `<boot_id>:<seq>|<json>` decoding, and replay suppression."""
    assert MAX_RPC_BYTES == 16384

    dedup = RpcDeduplicator()
    payload = json.dumps({"s": "device_hello", "d": {"boot_id": "b1", "manifest": "{}"}})
    frame = _encode_rpc_frame("b1", 7, payload)
    assert dedup.feed(frame) == ("device_hello", {"boot_id": "b1", "manifest": "{}"})
    # Replay of exact same (boot_id, seq) is suppressed
    assert dedup.feed(frame) is None

    # Large atomic payload (> 255 B, <= 16384 B) decodes cleanly in one event without chunking
    big_payload = json.dumps({"s": "device_telemetry", "d": {"pad": "x" * 2048}})
    assert dedup.feed(_encode_rpc_frame("b2", 1, big_payload)) == (
        "device_telemetry",
        {"pad": "x" * 2048},
    )

    # Oversize frame (> MAX_RPC_BYTES) is rejected
    assert dedup.feed(_encode_rpc_frame("b2", 2, "{" + ("x" * MAX_RPC_BYTES))) is None


async def test_outdated_firmware_repair_non_blocking_and_auto_clearing(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `proto_rev` compatibility Repairs (outdated & newer-than-integration) auto-clear and stay non-blocking."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    iss_reg = ir.async_get(hass)
    issue_id = outdated_firmware_issue_id(coord.subentry_id)
    newer_issue_id = integration_update_recommended_issue_id(coord.subentry_id)

    # Starts up-to-date
    assert coord.core_rev == str(TEST_CORE_REV)
    assert coord.firmware_protocol_rev == SUPPORTED_PROTOCOL_REV
    assert coord.firmware_outdated is False
    assert coord.firmware_newer_than_integration is False
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is None
    assert iss_reg.async_get_issue(DOMAIN, newer_issue_id) is None

    # Legacy `sdk`-only manifest (no `core_rev` or `proto_rev`) is NOT read as `core_rev` (Zero-Legacy)
    coord.runtime.hello_manifest = {"v": 2, "w": 466, "h": 466, "sdk": 2026010101}
    assert coord.core_rev == ""
    assert coord.firmware_outdated is False

    # Outdated `proto_rev` via `device_hello` raises non-fixable warning Repair AND still syncs domains
    old_proto = MIN_PROTOCOL_REV - 1
    calls = get_service_calls(hass)
    calls.clear()
    await coord.async_handle_device_hello(
        boot_id="boot_old",
        manifest_raw=json.dumps(
            {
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
            }
        ),
    )
    await flush_debouncers(hass)

    assert coord.core_rev == str(TEST_CORE_REV - 1)
    assert coord.firmware_protocol_rev == old_proto
    assert coord.firmware_outdated is True
    issue = iss_reg.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.is_fixable is False
    assert issue.severity == ir.IssueSeverity.WARNING
    assert issue.translation_key == ISSUE_OUTDATED_FIRMWARE
    assert issue.translation_placeholders == {
        "device": coord.device_title,
        "proto_rev": str(old_proto),
        "min_proto_rev": str(MIN_PROTOCOL_REV),
    }

    # Best-effort domain sync STILL ran despite outdated firmware
    push_calls = [c for c in calls if c.service.endswith("_latter_push_v1")]
    assert len(push_calls) >= 1

    # Studio payload & diagnostics expose `min_protocol_rev`, `supported_protocol_rev`, `proto_rev`, `firmware_outdated`, and issue row
    sys_section = build_system_section(hass, coord.subentry_id)
    assert sys_section["system_info"]["min_protocol_rev"] == MIN_PROTOCOL_REV
    assert sys_section["system_info"]["supported_protocol_rev"] == SUPPORTED_PROTOCOL_REV
    assert "min_firmware_sdk_rev" not in sys_section["system_info"]
    assert any(
        iss["kind"] == ISSUE_OUTDATED_FIRMWARE
        and f"{old_proto} < {MIN_PROTOCOL_REV}" in iss["detail"]
        for iss in sys_section["issues"]
    )
    studio_payload = build_studio_state_payload(hass, coord)
    dev_live = studio_payload["live"]
    assert dev_live["core_rev"] == str(TEST_CORE_REV - 1)
    assert dev_live["proto_rev"] == old_proto
    assert dev_live["firmware_outdated"] is True
    assert "sdk_rev" not in dev_live
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["devices"][coord.subentry_id]["runtime"]["core_rev"] == str(TEST_CORE_REV - 1)
    assert diag["devices"][coord.subentry_id]["runtime"]["firmware_outdated"] is True

    # Firmware reporting newer `proto_rev > SUPPORTED_PROTOCOL_REV` clears outdated_firmware and raises integration_update_recommended
    future_proto = SUPPORTED_PROTOCOL_REV + 1
    await coord.async_handle_device_hello(
        boot_id="boot_future",
        manifest_raw=json.dumps(
            {
                "v": 2,
                "contract": 1,
                "w": 466,
                "h": 466,
                "shape": "circle",
                "display": 1,
                "core_rev": TEST_CORE_REV,
                "proto_rev": future_proto,
            }
        ),
    )
    assert coord.firmware_outdated is False
    assert coord.firmware_newer_than_integration is True
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is None
    newer_issue = iss_reg.async_get_issue(DOMAIN, newer_issue_id)
    assert newer_issue is not None
    assert newer_issue.translation_key == ISSUE_INTEGRATION_UPDATE_RECOMMENDED

    # Upgrade to matching SUPPORTED_PROTOCOL_REV auto-clears both Repairs
    await coord.async_handle_device_hello(
        boot_id="boot_upgraded",
        manifest_raw=json.dumps(
            {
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
            }
        ),
    )
    assert coord.firmware_outdated is False
    assert coord.firmware_newer_than_integration is False
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is None
    assert iss_reg.async_get_issue(DOMAIN, newer_issue_id) is None

    # Re-trigger outdated issue, then verify unload preserves it across config-entry reloads ([B-4])
    await coord.async_handle_device_hello(
        boot_id="boot_downgraded",
        manifest_raw=json.dumps(
            {"v": 2, "w": 466, "h": 466, "display": 1, "core_rev": TEST_CORE_REV, "proto_rev": old_proto}
        ),
    )
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert iss_reg.async_get_issue(DOMAIN, issue_id) is not None


async def test_reconnect_storm_deduplicated_across_rpc_receiver_and_device_hello(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify a single ESPHome reconnect derives PIN key locally (no set_pin_key RPC) and publishes each domain once."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    compact_manifest = json.dumps(
        {
            "v": 2,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "stationary": 0,
            "battery": 1,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
        separators=(",", ":"),
    )
    calls = get_service_calls(hass)

    # Case A: unavailable -> available (transport reconnect) followed immediately by cold-boot device_hello
    with patch("custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None):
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

    pin_key_calls = [
        c
        for c in calls
        if c.service.endswith("_latter_device_command")
        and str(c.data.get("command") or "").startswith("set_pin_key:")
    ]
    assert pin_key_calls == []
    assert len(coord.transport.pin_key_id) == 8
    pushed_domains = [
        str(c.data.get("domain"))
        for c in calls
        if c.service.endswith("_latter_push_v1")
    ]
    # Must NOT republish non-prefs display domains twice!
    for dom in (
        "active_media",
        "weather_forecast",
        "area_telemetry",
        "device_media_urls",
        "device_runtime_config",
        "calendar_agenda",
        "remote_catalog",
        "remote_live",
        "shortcuts",
    ):
        assert pushed_domains.count(dom) == 1, f"Domain {dom} pushed {pushed_domains.count(dom)} times"
    # Structural domains: device_prefs -> catalogs -> priority live domains (area_telemetry/device_media_urls/remote_live) -> shortcuts -> telemetry feeds.
    assert pushed_domains.index("remote_catalog") < pushed_domains.index("remote_live")
    assert pushed_domains.index("area_telemetry") < pushed_domains.index("remote_live")
    assert pushed_domains.index("remote_live") < pushed_domains.index("shortcuts")
    assert pushed_domains.index("shortcuts") < pushed_domains.index("weather_forecast")
    assert pushed_domains.index("shortcuts") < pushed_domains.index("calendar_agenda")
    assert pushed_domains.index("shortcuts") < pushed_domains.index("active_media")

    # Case B: second cold boot (`deadbeef02`) republishes all domains cleanly once
    with patch("custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None):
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

    pin_key_calls_b = [
        c
        for c in calls
        if c.service.endswith("_latter_device_command")
        and str(c.data.get("command") or "").startswith("set_pin_key:")
    ]
    assert pin_key_calls_b == []
    pushed_domains_b = [
        str(c.data.get("domain"))
        for c in calls
        if c.service.endswith("_latter_push_v1")
    ]
    for dom in (
        "active_media",
        "weather_forecast",
        "area_telemetry",
        "device_media_urls",
        "device_runtime_config",
        "calendar_agenda",
        "remote_catalog",
        "remote_live",
        "shortcuts",
    ):
        assert pushed_domains_b.count(dom) == 1, f"Domain {dom} pushed {pushed_domains_b.count(dom)} times"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_glass_style_end_to_end_pref_select_wire_and_studio(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `glass_style` works across config, select entity, wire index 72, cleaners, groups, and Studio WS."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug

    assert CONF_GLASS_STYLE == "glass_style"
    assert CONF_GLASS_STYLE in GROUP_DISPLAY_DEVICE_KEYS
    assert coord.get_device_pref("glass_style") == "Auto"

    # Settings cleaner accepts valid options and rejects invalid values
    assert clean_device_settings({"glass_style": "Clear"}) == {"glass_style": "Clear"}
    assert clean_device_settings({"glass_style": "Dark"}) == {"glass_style": "Dark"}
    with pytest.raises(SettingsScopeError):
        clean_device_settings({"glass_style": "Frosted"})

    # HA Select entity works and updates packed wire field 72 (body[69])
    glass_sel = find_entity_instance(hass, "select", f"select.{slug}_glass_style")
    assert glass_sel.current_option == "Auto"
    assert glass_sel.options == ["Auto", "Clear", "Dark"]
    await glass_sel.async_select_option("Dark")
    await hass.async_block_till_done()
    assert coord.get_device_pref("glass_style") == "Dark"
    assert hass.states.get(f"select.{slug}_glass_style").state == "Dark"

    packed_fields = pack_device_prefs_fields(
        max(1, coord.prefs.prefs_seq),
        coord.device_data,
        native_ble_tracking=coord.presence.native_ble_tracking_enabled,
        custom_color_hex=coord.prefs.device_custom_color,
        supports_hw_jpeg=coord.supports_hw_jpeg,
        do_not_disturb=coord.prefs.do_not_disturb,
    )
    assert len(packed_fields) == 94  # indices 3..96 inclusive
    assert packed_fields[31] == "Dark"  # wire index 34: glass_style
    assert packed_fields[38:42] == (True, True, True, True)  # wire 41..44: home_show_{date,time,weather,battery}
    assert packed_fields[44] == "Current Weather"  # wire 47: home_weather_tap_action
    _seq, prefs_payload = coord.domain_cache.get_device_prefs_payload()
    wire_d = json.loads(str(prefs_payload["payload"]))["d"]
    assert len(wire_d) == 94
    assert wire_d["glass_style"] == "Dark"
    assert (
        wire_d["home_show_date"],
        wire_d["home_show_time"],
        wire_d["home_show_weather"],
        wire_d["home_show_battery"],
    ) == (True, True, True, True)
    assert wire_d["home_weather_tap_action"] == "Current Weather"

    # Studio payload and WS save_device_config / apply_batch_control
    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        1,
        "latter/device/command",
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={"config": {"glass_style": "Clear"}},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.get_device_pref("glass_style") == "Clear"
    payload = build_studio_state_payload(hass, coord)
    assert payload["config"]["glass_style"] == "Clear"

    await call_ws(
        hass,
        conn,
        2,
        "latter/system/command",
        command="apply_batch_device_setting",
        payload={"target": "all", "config": {"glass_style": "Dark"}},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.get_device_pref("glass_style") == "Dark"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_hardware_capability_entity_pruning_and_manifest_v1(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Hardware Manifest v1 capability reconciliation prunes IMU/portable entities while keeping core display & audio entities."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug
    ent_reg = er.async_get(hass)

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
        assert ent_reg.async_get(eid) is not None, f"Expected core entity {eid}"

    # 1) Stationary non-IMU wall panel manifest (`imu=0, stationary=1, battery=0`) prunes portable/IMU entities
    await coord.async_handle_device_hello(
        boot_id="boot_wall_panel",
        manifest_raw=json.dumps(
            {
                "v": 1,
                "w": 720,
                "h": 720,
                "shape": "square",
                "imu": 0,
                "battery": 0,
                "stationary": 1,
                "core_rev": TEST_CORE_REV,
                "proto_rev": SUPPORTED_PROTOCOL_REV,
            }
        ),
    )
    assert coord.has_imu is False
    assert coord.is_roaming_device is False
    assert coord.display_shape == "square"
    assert ent_reg.async_get(f"select.{slug}_pickup_to_wake") is None
    assert ent_reg.async_get(f"switch.{slug}_voice_follows_me") is None
    assert ent_reg.async_get(f"switch.{slug}_ble_auto_switch") is None
    for eid in core_eids:
        assert ent_reg.async_get(eid) is not None

    # 2) Quiet mode (`do_not_disturb`) suppresses normal notifications
    assert coordinator_supports_pref(coord, DEVICE_PREF_SPEC_MAP["do_not_disturb"]) is True
    assert coordinator_supports_pref(coord, DEVICE_PREF_SPEC_MAP["home_show_battery"]) is False
    await coord.async_update_device_prefs({"do_not_disturb": True})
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


def test_compute_hardware_defaults_stationary_and_portable_edges() -> None:
    """Verify area-less stationary wall panels stay static while portable devices enable BLE tracking and VFM."""
    # 1) Stationary wall panel onboarded before HA Area assignment stays static in `wall_panels`
    panel_no_area = compute_hardware_defaults(
        {
            "w": 1024,
            "h": 600,
            "shape": "square",
            "stationary": 1,
            "battery": 0,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
        esp_area_id="",
    )
    assert panel_no_area[CONF_DEVICE_GROUP] == "wall_panels"
    assert panel_no_area[CONF_NATIVE_BLE_TRACKING] is False
    assert panel_no_area[CONF_BLE_AUTO_SWITCH] is False
    assert panel_no_area[CONF_SYNC_DEVICE_AREA] is False
    assert panel_no_area[CONF_DEFAULT_AREA] == ""

    # 2) Stationary wall panel with Area keeps default_area without enabling roaming/VFM
    panel_with_area = compute_hardware_defaults(
        {
            "w": 720,
            "h": 720,
            "shape": "square",
            "stationary": 1,
            "battery": 0,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
        esp_area_id="office",
    )
    assert panel_with_area[CONF_DEVICE_GROUP] == "wall_panels"
    assert panel_with_area[CONF_NATIVE_BLE_TRACKING] is False
    assert panel_with_area[CONF_BLE_AUTO_SWITCH] is False
    assert panel_with_area[CONF_SYNC_DEVICE_AREA] is False
    assert panel_with_area[CONF_DEFAULT_AREA] == "office"

    # 3) Roaming handheld (`stationary=0, battery=1`) with BLE beacon tracks & syncs Area
    portable_roaming = compute_hardware_defaults(
        {
            "w": 466,
            "h": 466,
            "shape": "circle",
            "stationary": 0,
            "battery": 1,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
        },
        esp_area_id="",
    )
    assert portable_roaming[CONF_DEVICE_GROUP] == "pocket_carry"
    assert portable_roaming[CONF_NATIVE_BLE_TRACKING] is True
    assert portable_roaming[CONF_BLE_AUTO_SWITCH] is True
    assert portable_roaming[CONF_SYNC_DEVICE_AREA] is True


async def test_reconnect_deferral_hello_fallback_and_unload_cleanup(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify deferred reconnect prevents stale pref overwrite before `device_hello`, falls back on silence, and cancels cleanly."""
    from pytest_homeassistant.common import async_fire_time_changed

    assert RECONNECT_DEFER_SECONDS == 0.5
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    receiver = coord.transport.rpc_receiver
    assert receiver is not None
    calls = get_service_calls(hass)

    # Seed baseline HA pref state (`night_brightness=35` at `prefs_seq=5`)
    await coord.async_update_device_prefs({"night_brightness": 35})
    coord.prefs.prefs_seq = 5
    coord.prefs.prefs_key_seq.clear()
    await flush_debouncers(hass)

    full_manifest = json.dumps(
        {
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
        },
        separators=(",", ":"),
    )

    # 1) Disconnect -> reconnect arms deferral timer without pushing stale `device_prefs`; atomic `device_hello` cancels timer & merges dirty_prefs
    with patch("custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None):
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
                "dirty_prefs": json.dumps({"night_brightness": 55}),
            },
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert receiver._unsub_reconnect_timer is None
        assert coord.get_device_pref("night_brightness") == 55
        assert coord.prefs.prefs_seq == 7

        # Advancing clock well past 0.5s must not fire any duplicate reconnect push
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        await flush_debouncers(hass)

    pushed_after_hello = [
        c for c in calls if c.service.endswith("_latter_push_v1")
    ]
    prefs_pushes = [c for c in pushed_after_hello if c.data.get("domain") == "device_prefs"]
    assert len(prefs_pushes) == 1
    prefs_env = json.loads(str(prefs_pushes[0].data.get("payload") or "{}"))
    assert prefs_env["d"]["prefs_seq"] == 7
    assert prefs_env["d"]["night_brightness"] == 55
    pin_pushes = [
        c
        for c in calls
        if c.service.endswith("_latter_device_command")
        and str(c.data.get("command") or "").startswith("set_pin_key:")
    ]
    assert pin_pushes == []

    # 2) Fallback republish when NO `device_hello` arrives after disconnect -> reconnect
    with patch("custom_components.latter.coordinator.protocol_transport.async_call_later", return_value=lambda: None):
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
        fallback_domains = {
            str(c.data.get("domain"))
            for c in calls
            if c.service.endswith("_latter_push_v1")
        }
        assert {
            "active_media",
            "weather_forecast",
            "area_telemetry",
            "device_media_urls",
            "device_runtime_config",
            "device_prefs",
        } <= fallback_domains

        # 2b) Cold-boot `device_hello` arriving shortly after fallback reconnect MUST still republish
        # (never dedup-skipped on `is_new_boot`), while same-boot clean `device_hello` skips unchanged domains.
        calls.clear()
        await coord.async_handle_device_hello(
            boot_id="cafe4402",
            manifest_raw=full_manifest,
            prefs_seq=7,
            dirty_prefs="",
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        reboot_domains = {
            str(c.data.get("domain"))
            for c in calls
            if c.service.endswith("_latter_push_v1")
        }
        assert {
            "active_media",
            "weather_forecast",
            "area_telemetry",
            "device_media_urls",
            "device_runtime_config",
            "device_prefs",
        } <= reboot_domains

        coord.transport.on_transport_reconnected()
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        calls.clear()
        await coord.async_handle_device_hello(
            boot_id="cafe4402",
            manifest_raw=full_manifest,
            prefs_seq=7,
            dirty_prefs="",
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        assert not [c for c in calls if c.service.endswith("_latter_push_v1")]

    # 3) Re-disconnecting cancels pending timer; unloading while timer is armed cancels cleanly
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


async def test_async_execute_studio_command_public_seam(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify transport-agnostic `async_execute_studio_command()` supports System & Device scopes and error contracts."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)

    # 1) System command (auto-inferred scope)
    res_sys = await async_execute_studio_command(hass, "clear_internal_logs", {})
    assert isinstance(res_sys, dict)

    # 2) Device command resolved via `subentry_id`
    await async_execute_studio_command(
        hass,
        "save_device_config",
        {"config": {"glass_style": "Clear"}},
        subentry_id=coord.subentry_id,
    )
    assert coord.get_device_pref("glass_style") == "Clear"

    # 3) Device command with explicit `coordinator` and `scope`
    await async_execute_studio_command(
        hass,
        "save_device_config",
        {"config": {"glass_style": "Dark"}},
        scope="device",
        coordinator=coord,
    )
    assert coord.get_device_pref("glass_style") == "Dark"

    # 4) Error contracts: unknown command, wrong explicit scope, missing device, invalid schema
    with pytest.raises(StudioCommandError) as exc_unk:
        await async_execute_studio_command(hass, "no_such_studio_cmd")
    assert exc_unk.value.code == "unknown_command"

    with pytest.raises(StudioCommandError) as exc_scope:
        await async_execute_studio_command(
            hass, "clear_internal_logs", scope="device", subentry_id=coord.subentry_id
        )
    assert exc_scope.value.code == "wrong_scope"

    with pytest.raises(StudioCommandError) as exc_missing:
        await async_execute_studio_command(
            hass, "save_device_config", {"config": {}}, subentry_id="missing_sub"
        )
    assert exc_missing.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_fmt:
        await async_execute_studio_command(
            hass,
            "save_device_config",
            {"config": "not_a_dict"},
            subentry_id=coord.subentry_id,
        )
    assert exc_fmt.value.code == "invalid_format"

    assert await hass.config_entries.async_unload(entry.entry_id) is True
