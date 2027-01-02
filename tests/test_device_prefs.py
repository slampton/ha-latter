"""Integration and unit tests for 3-Tier Device Preferences, Device Groups, Bedtime Mode, Tier 2/Config entities, and Shortcuts."""

from __future__ import annotations

from datetime import UTC, datetime
import json
import time
from types import SimpleNamespace
from typing import Any, ClassVar
import unittest
from unittest.mock import AsyncMock, MagicMock

from homeassistant.const import EntityCategory
from homeassistant.core import ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter import (
    const as latter_const,
    protocol_codec,
    protocol_policy,
    protocol_shortcuts,
    protocol_specs,
)
from custom_components.latter.backup import async_restore_backup_bundle, build_backup_bundle
from custom_components.latter.const import (
    CONF_AREA_HANDOFF,
    CONF_BLE_AUTO_SWITCH,
    CONF_DOORBELL_REPLY_PHRASES,
    CONF_SECURITY_PIN_HASH,
    CONF_SYNC_DEVICE_AREA,
    DEFAULT_DOORBELL_REPLY_PHRASES,
    DOMAIN,
)
from custom_components.latter.coordinator.device_sync import reconcile_capability_entities
from custom_components.latter.groups import device_groups as reset_policy
from custom_components.latter.groups.device_groups import (
    device_matches_group_baseline,
    get_device_groups,
    resolve_effective_device_group,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.protocol_policy import hash_security_pin, wrap_pin_code
from custom_components.latter.protocol_specs import (
    GROUP_DRIFT_EXEMPT_KEYS,
    normalize_screensaver_brightness,
)
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.studio import settings_cleaners as studio_scope
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_system_settings,
    system_settings_view,
)
from tests.conftest import LATTER_DIR
from tests.helpers import (
    find_entity_instance,
    get_service_calls,
    register_entity,
    set_esphome_available,
)
from tests.helpers.ha_setup import make_studio_ws, register_wifi_sensor

HA_PROTO_JSON = LATTER_DIR / "protocol_v1.json"
DomainPayloadPacker = protocol_codec.DomainPayloadPacker
_PAYLOADS_MOD = SimpleNamespace(
    **(vars(protocol_specs) | vars(protocol_codec) | vars(protocol_policy) | vars(protocol_shortcuts))
)

_TIER_A_ENTITIES: tuple[tuple[str, str], ...] = (
    ("select", "screensaver_mode"),
    ("select", "screensaver_style"),
    ("select", "auto_brightness_mode"),
    ("select", "accent_color"),
    ("select", "start_screen"),
    ("switch", "home_screen"),
    ("switch", "wake_screen_on_assist"),
    ("switch", "media_handoff"),
)

_TIER_B_ENTITIES: tuple[tuple[str, str], ...] = (
    ("select", "bedtime_display"),
    ("select", "music_auto_open"),
    ("select", "tap_to_wake"),
    ("select", "pickup_to_wake"),
    ("select", "clock_face"),
    ("switch", "ble_auto_switch"),
    ("switch", "voice_follows_me"),
    ("number", "bedtime_brightness"),
)


def _const_conf_values() -> set[str]:
    """Return every CONF_* string value defined on custom_components.latter.const."""
    return {v for k, v in vars(latter_const).items() if k.startswith("CONF_") and isinstance(v, str)}


async def test_device_hello_cases_a_b_and_c(hass: Any, setup_latter_hub: Any) -> None:
    """Verify Case A (initial adoption seed), Case B (wiped ESP32 replacement), and Case C (offline per-key merge)."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    register_wifi_sensor(hass, coord, "-48")
    manifest_raw = dict(coord.hardware_manifest)

    # Case A: Initial adoption (`coord.prefs.prefs_seq == 0`) seeds untouched keys while preserving `ble_beacon_enabled=True`
    assert coord.prefs.prefs_seq == 0
    await coord.prefs.async_handle_device_hello(
        boot_id="boot_a",
        manifest_raw=manifest_raw,
        prefs_seq=0,
        dirty_prefs={
            "alert_volume": 65,
            "ble_beacon_enabled": 0,
            "screensaver_style": "starfield",
        },
    )
    assert coord.prefs.prefs_seq >= 1
    assert coord.get_device_pref("alert_volume") == 65
    assert coord.get_device_pref("screensaver_style") == "starfield"
    assert coord.presence.native_ble_tracking_enabled is True

    seq_after_adopt = coord.prefs.prefs_seq
    await coord.prefs.async_update_device_prefs({"wake_word_mode": "always_on"})
    ha_seq = coord.prefs.prefs_seq
    assert ha_seq > seq_after_adopt
    assert coord.prefs.prefs_key_seq["wake_word_mode"] == ha_seq

    # Case C: Offline touchscreen edit at `base_seq = seq_after_adopt`
    await coord.prefs.async_handle_device_hello(
        boot_id="boot_a",
        manifest_raw=manifest_raw,
        prefs_seq=seq_after_adopt,
        dirty_prefs={"accent_color": "pink", "wake_word_mode": "disabled"},
    )
    assert coord.prefs.prefs_seq == max(ha_seq, seq_after_adopt) + 1
    assert coord.get_device_pref("accent_color") == "pink"
    assert coord.get_device_pref("wake_word_mode") == "always_on"

    # Case B: Replace Hardware / wiped ESP32 (`coord.prefs.prefs_seq > 0`, replacement boots with `prefs_seq=0`)
    seq_before_replace = coord.prefs.prefs_seq
    calls = get_service_calls(hass)
    calls.clear()
    await coord.prefs.async_handle_device_hello(
        boot_id="boot_replacement",
        manifest_raw=manifest_raw,
        prefs_seq=0,
        dirty_prefs={"accent_color": "green"},
    )
    await hass.async_block_till_done()
    assert coord.prefs.prefs_seq == seq_before_replace
    assert coord.get_device_pref("accent_color") == "pink"
    assert coord.get_device_pref("alert_volume") == 65
    pushed_domains = [
        c.data.get("domain")
        for c in calls
        if c.domain == "esphome" and c.service == f"{coord.device_slug}_latter_push_v1"
    ]
    assert "device_prefs" in pushed_domains
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_online_set_device_prefs_rpc_and_diagnostic_sensor(hass: Any, setup_latter_hub: Any) -> None:
    """Verify `set_device_prefs` bound RPC updates subentry, auto-switches `device_group` to `custom` on drift, and omits retired sensor."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    register_wifi_sensor(hass, coord, "-50")

    group_sel = find_entity_instance(hass, "select", f"select.{coord.device_slug}_device_group")
    await group_sel.async_select_option("Pocket Carry")
    assert coord.device_group == "pocket_carry"
    assert coord.get_device_pref("tap_to_wake") == "docked_only"
    assert coord.get_device_pref("pickup_to_wake") == "disabled"

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {"base_seq": coord.prefs.prefs_seq, "changes": {"clock_face": "hybrid_ring"}},
    )
    assert coord.get_device_pref("clock_face") == "hybrid_ring"
    assert coord.device_group == "pocket_carry"

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {
            "base_seq": coord.prefs.prefs_seq,
            "changes": {"tap_to_wake": "disabled", "alert_volume": 70},
        },
    )
    assert coord.get_device_pref("tap_to_wake") == "disabled"
    assert coord.get_device_pref("alert_volume") == 70
    assert coord.device_group == "custom"
    assert hass.states.get(f"sensor.{coord.device_slug}_device_prefs") is None
    assert coord.prefs.prefs_seq >= 2

    _seq, payload_attrs = coord.domain_cache.get_device_prefs_payload()
    assert payload_attrs["device_group"] == "custom"
    assert payload_attrs["alert_volume"] == 70
    assert json.loads(payload_attrs["payload"])["v"] == 1
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_studio_device_action_sleep_safe_device_groups_and_drift_exempt_keys(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Studio `device_action`, 100% sleep-safe Device Groups, and `GROUP_DRIFT_EXEMPT_KEYS` preservation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug
    wifi_eid = register_wifi_sensor(hass, coord, "-51")
    ws = make_studio_ws(hass, coord.subentry_id)

    calls = get_service_calls(hass)
    calls.clear()
    await ws.dev_cmd("device_action", {"action": "trigger_va"})
    assert any(
        c.domain == "esphome"
        and c.service == f"{slug}_latter_device_command"
        and c.data.get("command") == "trigger_va"
        for c in calls
    )

    # Put Device to sleep (`unavailable`) and verify Device Groups sync & detect drift via subentries
    hass.states.async_set(wifi_eid, "unavailable")
    set_esphome_available(hass, slug, False)

    await ws.dev_cmd("save_device_config", {"config": {"device_group": "handhelds"}})
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    await ws.sys_cmd(
        "update_group_baseline",
        {"group_id": "handhelds", "config": {"docked_screen_timeout": "2_min"}},
    )
    assert coord.get_device_pref("docked_screen_timeout") == "2_min"
    assert coord.get_device_pref("screensaver_timeout") == "1_min"
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    # GROUP_DRIFT_EXEMPT_KEYS & per-device brightness/volume/bedtime edits preserve group membership
    assert {"screensaver_brightness"} == set(GROUP_DRIFT_EXEMPT_KEYS)
    await coord.prefs.async_update_device_prefs(
        {
            "manual_brightness": 42,
            "day_brightness": 65,
            "night_brightness": 19,
            "bedtime_brightness": 10,
            "screensaver_brightness": 25,
            "alert_volume": 95,
            "bedtime_schedule": True,
        }
    )
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    # Enforced Power & Wake key (`tap_to_wake`) detaches to `custom`
    await coord.prefs.async_update_device_prefs({"tap_to_wake": "double_tap"})
    assert resolve_effective_device_group(hass, coord) == "custom"

    # Update group baseline from sleeping Device -> captures Power & Wake preferences cleanly
    await ws.sys_cmd(
        "update_group_baseline",
        {"group_id": "handhelds", "source_subentry_id": coord.subentry_id},
    )
    groups = get_device_groups(hass)
    assert [g["id"] for g in groups] == ["pocket_carry", "handhelds", "wearables", "wall_panels"]
    handhelds = next(g for g in groups if g["id"] == "handhelds")
    assert handhelds["device_config"]["tap_to_wake"] == "double_tap"
    assert "alert_volume" not in handhelds["device_config"]
    assert device_matches_group_baseline(hass, coord, groups, group_id="handhelds") is True

    group_sel = find_entity_instance(hass, "select", f"select.{slug}_device_group")
    await group_sel.async_select_option("Handhelds")
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    await ws.sys_cmd(
        "update_group_baseline",
        {"group_id": "handhelds", "include_display": True, "config": {"accent_color": "green"}},
    )
    assert coord.get_device_pref("accent_color") == "green"
    assert resolve_effective_device_group(hass, coord) == "handhelds"
    await coord.prefs.async_update_device_prefs({"accent_color": "steel_blue"})
    assert resolve_effective_device_group(hass, coord) == "custom"

    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "roaming",
            "config": {
                "weather_background": False,
                "activity_sources": "calendar,timers",
                "world_clocks": "London|Europe/London",
            },
        },
    )
    assert coord.get_device_pref("weather_background") is False
    assert coord.cfg.activity_sources_csv == "calendar,timers"
    assert coord.get_device_pref("world_clocks") == "London|Europe/London"

    await ws.sys_cmd(
        "update_group_baseline",
        {
            "group_id": "pocket_carry",
            "include_interface": True,
            "source_subentry_id": coord.subentry_id,
            "copy_keys": ["world_clocks"],
        },
    )
    pocket_grp = next(g for g in get_device_groups(hass) if g["id"] == "pocket_carry")
    assert pocket_grp["include_interface"] is True
    assert pocket_grp["device_config"]["world_clocks"] == "London|Europe/London"

    await group_sel.async_select_option("Pocket Carry")
    assert hass.states.get(f"select.{slug}_device_group").state == "Pocket Carry"
    await group_sel.async_select_option("Custom")
    assert hass.states.get(f"select.{slug}_device_group").state == "Custom"
    with pytest.raises(HomeAssistantError):
        await group_sel.async_select_option("Nonexistent Group")

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_bedtime_mode_switch_group_preservation_schedule_and_quiet_notifications(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify D-068: switch.<slug>_bedtime_mode preserves Device Group, schedule edges respect manual overrides, and non-critical alerts silence chimes/TTS."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    register_wifi_sensor(hass, coord, "-49")
    slug = coord.device_slug
    ws = make_studio_ws(hass, coord.subentry_id)

    group_sel = find_entity_instance(hass, "select", f"select.{slug}_device_group")
    await group_sel.async_select_option("Wall & Desk Panels")
    assert coord.device_group == "wall_panels"

    bt_sw = find_entity_instance(hass, "switch", f"switch.{slug}_bedtime_mode")
    assert bt_sw.is_on is False
    assert hass.states.get(f"switch.{slug}_bedtime_mode").state == "off"

    await bt_sw.async_turn_on()
    assert bt_sw.is_on is True
    assert coord.get_device_pref("bedtime_active") is True
    assert hass.states.get(f"switch.{slug}_bedtime_mode").state == "on"
    assert coord.device_group == "wall_panels"
    assert group_sel.current_option == "Wall & Desk Panels"

    register_entity(
        hass,
        f"media_player.{slug}_music",
        platform="esphome",
        device_id=coord.esphome_device_id,
        config_entry_id=f"esp_entry_{slug}",
        original_name="Music",
    )
    hass.states.async_set(f"media_player.{slug}_music", "idle", attributes={"supported_features": 0xFFFF})
    calls = get_service_calls(hass)
    calls.clear()
    await hass.services.async_call(
        "latter",
        "notify",
        {
            "target_device": slug,
            "title": "Package Delivered",
            "message": "Front porch",
            "priority": "normal",
            "chime": True,
            "announce": False,
        },
        blocking=True,
    )
    assert coord.intercom.alert_chime is False
    esp_notify_calls = [
        c for c in calls if c.domain == "esphome" and c.service == f"{slug}_latter_show_notification"
    ]
    assert esp_notify_calls and esp_notify_calls[-1].data["chime"] is False

    calls.clear()
    await hass.services.async_call(
        "latter",
        "notify",
        {
            "target_device": slug,
            "title": "Laundry Done",
            "message": "Washer cycle finished",
            "priority": "normal",
            "chime": False,
            "announce": True,
        },
        blocking=True,
    )
    assert [c for c in calls if c.domain in ("assist_satellite", "tts", "media_player")] == []

    calls.clear()
    await hass.services.async_call(
        "latter",
        "notify",
        {
            "target_device": slug,
            "title": "Smoke Alarm",
            "message": "Kitchen smoke detected",
            "priority": "critical",
            "chime": True,
            "announce": False,
        },
        blocking=True,
    )
    assert coord.intercom.alert_chime is True
    esp_crit_calls = [
        c for c in calls if c.domain == "esphome" and c.service == f"{slug}_latter_show_notification"
    ]
    assert esp_crit_calls and esp_crit_calls[-1].data["chime"] is True

    await ws.sys_cmd("apply_batch_device_setting", {"target": "all", "config": {"bedtime_active": False}})
    assert bt_sw.is_on is False
    assert coord.device_group == "wall_panels"

    local_tz = dt_util.DEFAULT_TIME_ZONE
    await sys_obj.async_evaluate_bedtime_schedules(now=datetime(2026, 11, 18, 21, 0, tzinfo=local_tz))
    await coord.prefs.async_update_device_prefs(
        {"bedtime_schedule": True, "bedtime_start_hour": 22, "bedtime_end_hour": 7}
    )
    await sys_obj.async_evaluate_bedtime_schedules(now=datetime(2026, 11, 18, 21, 30, tzinfo=local_tz))
    assert bt_sw.is_on is False

    await sys_obj.async_evaluate_bedtime_schedules(now=datetime(2026, 11, 18, 22, 0, tzinfo=local_tz))
    assert bt_sw.is_on is True

    await bt_sw.async_turn_off()
    assert bt_sw.is_on is False
    await sys_obj.async_evaluate_bedtime_schedules(now=datetime(2026, 11, 18, 23, 30, tzinfo=local_tz))
    assert bt_sw.is_on is False
    await sys_obj.async_evaluate_bedtime_schedules(now=datetime(2026, 11, 19, 2, 0, tzinfo=local_tz))
    assert bt_sw.is_on is False

    await bt_sw.async_turn_on()
    assert bt_sw.is_on is True
    await sys_obj.async_evaluate_bedtime_schedules(now=datetime(2026, 11, 19, 7, 0, tzinfo=local_tz))
    assert bt_sw.is_on is False
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_timer_action_rpc_and_cancel_timer_two_way_sync(hass: Any, setup_latter_hub: Any) -> None:
    """Verify `timer_action` RPC and Studio `cancel_timer` sync two-way with bound `timer_list`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {"action": "start", "slot": 0, "timer_id": "", "duration_sec": 300, "delta_sec": 0, "name": "Pasta"},
    )
    assert coord.prefs.slot_timer_ids == {}

    ent_reg = er.async_get(hass)
    tl_entry = ent_reg.async_get_or_create(
        "timer_list",
        "esphome",
        "aa:bb:cc:dd:ee:ff-timer_list",
        suggested_object_id=f"{slug}_timers",
        device_id=coord.esphome_device_id,
    )
    tl_entity = tl_entry.entity_id

    calls: list[tuple[str, dict[str, Any]]] = []
    raise_not_found = False

    async def _handle_create(call: ServiceCall) -> dict[str, Any]:
        calls.append(("create_timer", dict(call.data)))
        return {tl_entity: {"timer_id": "01J_TIMER_1"}}

    async def _handle_get(call: ServiceCall) -> dict[str, Any]:
        calls.append(("get_timers", dict(call.data)))
        return {
            tl_entity: {
                "timers": [
                    {"timer_id": "01J_TIMER_1", "status": "active"},
                    {"timer_id": "01J_TIMER_2", "status": "paused"},
                ]
            }
        }

    def _make_mutator(svc_name: str) -> Any:
        async def _handler(call: ServiceCall) -> None:
            calls.append((svc_name, dict(call.data)))
            if raise_not_found:
                raise ServiceValidationError(
                    translation_domain="timer_list",
                    translation_key="timer_not_found",
                    translation_placeholders={"timer_id": str(call.data.get("timer_id"))},
                )

        return _handler

    hass.services.async_register(
        "timer_list", "create_timer", _handle_create, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(
        "timer_list", "get_timers", _handle_get, supports_response=SupportsResponse.ONLY
    )
    for svc in ("pause_timer", "unpause_timer", "cancel_timer", "add_time", "subtract_time"):
        hass.services.async_register("timer_list", svc, _make_mutator(svc))

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {"action": "start", "slot": 0, "timer_id": "", "duration_sec": 300, "delta_sec": 0, "name": "Pasta"},
    )
    assert coord.prefs.slot_timer_ids[0] == "01J_TIMER_1"
    assert calls[-1] == ("create_timer", {"entity_id": tl_entity, "duration": 300, "name": "Pasta"})

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {"action": "pause", "slot": 0, "timer_id": "", "duration_sec": 300, "delta_sec": 0, "name": "Pasta"},
    )
    assert calls[-1] == ("pause_timer", {"entity_id": tl_entity, "timer_id": "01J_TIMER_1"})

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "resume",
            "slot": 0,
            "timer_id": "01J_TIMER_1",
            "duration_sec": 300,
            "delta_sec": 0,
            "name": "Pasta",
        },
    )
    assert calls[-1] == ("unpause_timer", {"entity_id": tl_entity, "timer_id": "01J_TIMER_1"})

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "add_time",
            "slot": 0,
            "timer_id": "01J_TIMER_1",
            "duration_sec": 360,
            "delta_sec": 60,
            "name": "Pasta",
        },
    )
    assert calls[-1] == ("add_time", {"entity_id": tl_entity, "timer_id": "01J_TIMER_1", "duration": 60})

    raise_not_found = True
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "pause",
            "slot": 0,
            "timer_id": "01J_TIMER_1",
            "duration_sec": 360,
            "delta_sec": 0,
            "name": "Pasta",
        },
    )
    assert 0 not in coord.prefs.slot_timer_ids
    raise_not_found = False

    coord.prefs.slot_timer_ids[0] = "01J_TIMER_1"
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "cancel",
            "slot": 0,
            "timer_id": "01J_TIMER_1",
            "duration_sec": 360,
            "delta_sec": 0,
            "name": "Pasta",
        },
    )
    assert 0 not in coord.prefs.slot_timer_ids
    assert calls[-1] == ("cancel_timer", {"entity_id": tl_entity, "timer_id": "01J_TIMER_1"})

    calls.clear()
    coord.prefs.slot_timer_ids[1] = "01J_TIMER_3"
    assert await coord.transport.async_send_device_command("cancel_timer") is True
    assert coord.prefs.slot_timer_ids == {}
    assert [c[1]["timer_id"] for c in calls if c[0] == "cancel_timer"] == [
        "01J_TIMER_1",
        "01J_TIMER_2",
        "01J_TIMER_3",
    ]
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_tier2_select_number_sleep_safe_and_buttons_online_vs_offline(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Tier 2 `select`/`number` persist while sleeping, while action `button`s require online Wi-Fi."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    slug = coord.device_slug
    wifi_eid = register_wifi_sensor(hass, coord, "unavailable")
    set_esphome_available(hass, slug, False)

    for tag_eid in (
        "select.keys_tag_device_group",
        "select.keys_tag_wake_word_mode",
        "number.keys_tag_alert_volume",
        "button.keys_tag_find_my_device",
        "light.keys_tag_screen",
        "switch.keys_tag_screensaver",
        "switch.keys_tag_do_not_disturb",
        f"select.{slug}_power_profile",
        f"button.{slug}_activate_screensaver",
    ):
        assert hass.states.get(tag_eid) is None

    group_sel = find_entity_instance(hass, "select", f"select.{slug}_device_group")
    ww_sel = find_entity_instance(hass, "select", f"select.{slug}_wake_word_mode")
    vol_num = find_entity_instance(hass, "number", f"number.{slug}_alert_volume")
    find_btn = find_entity_instance(hass, "button", f"button.{slug}_find_my_device")
    dismiss_btn = find_entity_instance(hass, "button", f"button.{slug}_dismiss_alert")
    screen_light = find_entity_instance(hass, "light", f"light.{slug}_screen")
    ss_sw = find_entity_instance(hass, "switch", f"switch.{slug}_screensaver")
    dnd_sw = find_entity_instance(hass, "switch", f"switch.{slug}_do_not_disturb")

    assert group_sel.options == ["Pocket Carry", "Handhelds", "Wearables", "Wall & Desk Panels", "Custom"]
    await group_sel.async_select_option("Wearables")
    assert hass.states.get(f"select.{slug}_device_group").state == "Wearables"
    assert coord.get_device_pref("battery_screen_timeout") == "15s"
    assert coord.get_device_pref("tap_to_wake") == "double_tap"

    await ww_sel.async_select_option("always_on")
    assert hass.states.get(f"select.{slug}_wake_word_mode").state == "always_on"
    assert hass.states.get(f"select.{slug}_device_group").state == "Custom"

    await vol_num.async_set_native_value(55)
    assert float(hass.states.get(f"number.{slug}_alert_volume").state) == 55.0
    assert coord.get_device_pref("alert_volume") == 55

    assert dnd_sw.available is True
    await dnd_sw.async_turn_on()
    assert coord.prefs.do_not_disturb is True
    assert hass.states.get(f"switch.{slug}_do_not_disturb").state == "on"
    await dnd_sw.async_turn_off()
    assert coord.prefs.do_not_disturb is False

    assert find_btn.available is False
    assert dismiss_btn.available is False
    assert screen_light.available is False
    assert ss_sw.available is False
    with pytest.raises(HomeAssistantError):
        await find_btn.async_press()

    hass.states.async_set(wifi_eid, "-49")
    set_esphome_available(hass, slug, True)
    coord.async_update_listeners()
    assert (find_btn.available, dismiss_btn.available, screen_light.available, ss_sw.available) == (
        True,
        True,
        True,
        True,
    )
    calls = get_service_calls(hass)
    calls.clear()

    await find_btn.async_press()
    await dismiss_btn.async_press()
    await ss_sw.async_turn_on()
    assert ss_sw.is_on is True
    await ss_sw.async_turn_off()
    assert ss_sw.is_on is False
    await screen_light.async_turn_on(brightness=128)
    assert screen_light.is_on is True
    await screen_light.async_turn_off()
    assert screen_light.is_on is False
    cmds = [
        c.data.get("command")
        for c in calls
        if c.domain == "esphome" and c.service == f"{slug}_latter_device_command"
    ]
    assert cmds == [
        "find_my",
        "dismiss_ringing",
        "activate_screensaver",
        "deactivate_screensaver",
        "set_screen_bri:50",
        "screen_off",
    ]
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_tools_games_prefs_timer_alarm_entities_and_stopwatch_live_actions(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `tools_items`/`games_items`, `timer_alarm_state` entities + cold-boot reset, stopwatch UTC anchor, and contextual actions."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    slug = coord.device_slug
    register_wifi_sensor(hass, coord, "-49")
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)
    ws = make_studio_ws(hass, coord.subentry_id)

    # 1) Initial idle Tier 2 timer/alarm entities, running anchor countdown, pause freeze, and cold-boot reset
    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "off"
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "off"
    idle_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert idle_timer is not None and idle_timer.state == "unknown"
    assert (idle_timer.attributes["state"], idle_timer.attributes["paused_remaining_s"]) == ("idle", 0)

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_alarm_state",
        {"timer_running": 1, "timer_paused": 0, "remaining_sec": 120, "ringing": 0},
    )
    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "on"
    running_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert running_timer is not None and dt_util.parse_datetime(running_timer.state) is not None
    assert (running_timer.attributes["state"], running_timer.attributes["paused_remaining_s"]) == (
        "running",
        0,
    )
    assert coord.prefs.timer_ends_at_dt is not None
    assert 118 <= coord.prefs.current_timer_remaining_sec <= 120

    coord.prefs.timer_anchor_mono = time.monotonic() - 35.0
    assert coord.prefs.current_timer_remaining_sec == 85

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_alarm_state",
        {"timer_running": 0, "timer_paused": 1, "remaining_sec": 85, "ringing": 1},
    )
    coord.prefs.timer_anchor_mono = time.monotonic() - 60.0
    coord.async_update_listeners()
    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "off"
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "on"
    paused_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert paused_timer is not None and paused_timer.state == "unknown"
    assert (paused_timer.attributes["state"], paused_timer.attributes["paused_remaining_s"]) == ("paused", 85)
    assert coord.prefs.timer_ends_at_dt is None
    assert coord.prefs.current_timer_remaining_sec == 85

    await coord.prefs.async_handle_device_hello("fresh_boot_99", dict(coord.hardware_manifest))
    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "off"
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "off"
    reset_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert reset_timer is not None and reset_timer.state == "unknown"
    assert (reset_timer.attributes["state"], reset_timer.attributes["paused_remaining_s"]) == ("idle", 0)
    assert coord.prefs.timer_ends_at_dt is None

    # 2) Save `tools_items` & `games_items` via Studio `save_device_config`, RPC, and custom Device Group
    seq_before = coord.prefs.prefs_seq
    st_after_save = await ws.dev_cmd(
        "save_device_config",
        {"config": {"tools_items": "dice,flashlight,coin_flip", "games_items": "blocks,bricks"}},
    )
    assert st_after_save["config"]["tools_items"] == "dice,flashlight,coin_flip"
    assert st_after_save["config"]["games_items"] == "blocks,bricks"
    sys_dev_by_id = {d["subentry_id"]: d for d in st_after_save["system_devices"]}
    assert sys_dev_by_id[coord.subentry_id]["has_imu"] is coord.has_imu
    assert sys_dev_by_id[ble_coord.subentry_id]["has_imu"] is False
    assert coord.prefs.prefs_seq > seq_before
    _eff_seq, prefs_payload = coord.domain_cache.get_device_prefs_payload()
    wire_d = json.loads(prefs_payload["payload"])["d"]
    assert wire_d["tools_items"] == "dice,flashlight,coin_flip"
    assert wire_d["games_items"] == "blocks,bricks"

    assert await ws.dev_cmd_err("save_device_config", {"config": {"tools_items": ""}}) == "invalid_format"

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {
            "base_seq": coord.prefs.prefs_seq,
            "changes": {"tools_items": "stopwatch,calculator", "games_items": "marbles,bricks"},
        },
    )
    assert coord.cfg.tools_items_csv == "stopwatch,calculator"
    assert coord.cfg.games_items_csv == "marbles,bricks"

    await ws.sys_cmd(
        "create_device_group",
        {
            "name": "Arcade Stations",
            "include_interface": True,
            "source_subentry_id": coord.subentry_id,
            "assign_source": True,
        },
    )
    assert coord.device_group == "arcade_stations"
    await ws.sys_cmd(
        "update_group_baseline",
        {
            "group_id": "arcade_stations",
            "config": {"tools_items": "flashlight,dice", "games_items": "archery,bricks,drop_four"},
        },
    )
    assert coord.cfg.tools_items_csv == "flashlight,dice"
    assert coord.cfg.games_items_csv == "archery,bricks,drop_four"
    assert coord.device_group == "arcade_stations"

    # 3) Stopwatch + Timer + Ringing live telemetry & UTC anchor timestamp
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "timer_alarm_state",
        {
            "timer_running": True,
            "timer_paused": False,
            "remaining_sec": 90,
            "ringing": True,
            "stopwatch_running": True,
            "stopwatch_paused": False,
            "stopwatch_elapsed_sec": 15,
        },
    )
    assert coord.prefs.timer_ends_at_dt is not None
    assert coord.prefs.timer_ends_at_utc != ""

    shifted_anchor = time.monotonic() - 22.2
    coord.prefs.timer_anchor_mono = shifted_anchor
    coord.prefs.stopwatch_anchor_mono = shifted_anchor
    dev_state = await ws.get_state()
    elapsed_window = int(time.monotonic() - shifted_anchor)
    live = dev_state["live"]
    assert (live["timer_running"], live["timer_paused"], live["alarm_ringing"]) == (True, False, True)
    assert 90 - elapsed_window - 1 <= live["timer_remaining_sec"] <= 90 - 22
    assert (live["stopwatch_running"], live["stopwatch_paused"]) == (True, False)
    assert 15 + 22 <= live["stopwatch_elapsed_sec"] <= 15 + elapsed_window
    assert [a["key"] for a in dev_state["quick_actions"]] == [
        "find_my",
        "trigger_va",
        "activate_screensaver",
        "restart",
    ]

    ble_live = (await ws.get_state(subentry_id=ble_coord.subentry_id))["live"]
    for display_live_key in (
        "timer_running",
        "timer_paused",
        "timer_remaining_sec",
        "stopwatch_running",
        "stopwatch_paused",
        "stopwatch_elapsed_sec",
        "alarm_ringing",
    ):
        assert display_live_key not in ble_live

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_alarm_state",
        {
            "timer_running": 0,
            "timer_paused": 1,
            "remaining_sec": 67,
            "ringing": 1,
            "stopwatch_running": 0,
            "stopwatch_paused": 1,
            "stopwatch_elapsed_sec": 37,
        },
    )
    assert coord.prefs.timer_ends_at_dt is None and coord.prefs.timer_ends_at_utc == ""
    paused_anchor = time.monotonic() - 100.0
    coord.prefs.timer_anchor_mono = paused_anchor
    coord.prefs.stopwatch_anchor_mono = paused_anchor
    assert (coord.prefs.current_stopwatch_elapsed_sec, coord.prefs.current_timer_remaining_sec) == (37, 67)

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_alarm_state",
        {
            "timer_running": 0,
            "timer_paused": 1,
            "remaining_sec": 67,
            "ringing": 1,
            "stopwatch_running": 1,
            "stopwatch_paused": 0,
            "stopwatch_elapsed_sec": 37,
        },
    )
    assert coord.prefs.stopwatch_started_at_utc != ""
    assert coord.prefs.timer_ends_at_utc == "" and coord.prefs.timer_ends_at_dt is None

    # 4) Contextual `device_action` commands: `dismiss_ringing`, `cancel_timer`, `reset_stopwatch`
    calls = get_service_calls(hass)
    calls.clear()
    res_dismiss = await ws.dev_cmd("device_action", {"action": "dismiss_ringing"})
    assert coord.prefs.alarm_ringing is False
    assert res_dismiss["live"]["alarm_ringing"] is False
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "off"

    res_cancel = await ws.dev_cmd("device_action", {"action": "cancel_timer"})
    assert (coord.prefs.timer_running, coord.prefs.timer_paused) == (False, False)
    assert coord.prefs.current_timer_remaining_sec == 0
    assert res_cancel["live"]["timer_remaining_sec"] == 0
    assert coord.prefs.timer_ends_at_dt is None

    res_reset = await ws.dev_cmd("device_action", {"action": "reset_stopwatch"})
    assert (coord.prefs.stopwatch_running, coord.prefs.stopwatch_paused) == (False, False)
    assert coord.prefs.current_stopwatch_elapsed_sec == 0
    assert res_reset["live"]["stopwatch_elapsed_sec"] == 0
    assert res_reset["live"]["stopwatch_started_at"] == ""
    assert coord.prefs.timer_ends_at_dt is None

    sent_cmds = [
        c.data.get("command")
        for c in calls
        if c.domain == "esphome" and c.service == f"{slug}_latter_device_command"
    ]
    assert sent_cmds == ["dismiss_ringing", "cancel_timer", "reset_stopwatch"]
    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_normalize_screensaver_brightness_and_doorbell_phrases_cleaners() -> None:
    """Verify screensaver_brightness clamping and doorbell_reply_phrases max-32 cleaning."""
    assert normalize_screensaver_brightness(0) == 0
    assert normalize_screensaver_brightness(-5) == 0
    assert normalize_screensaver_brightness(1) == 1
    assert normalize_screensaver_brightness(4) == 4
    assert normalize_screensaver_brightness(12) == 12
    assert normalize_screensaver_brightness(140) == 100

    with pytest.raises(SettingsScopeError, match="at most 32"):
        clean_system_settings(
            {
                CONF_DOORBELL_REPLY_PHRASES: [
                    "  Be right out! ",
                    "",
                    "Be right out!",
                    *(f"Phrase {i}" for i in range(1, 35)),
                ]
            }
        )

    cleaned = clean_system_settings(
        {
            CONF_DOORBELL_REPLY_PHRASES: [
                "  Be right out! ",
                "",
                "Be right out!",
                *(f"Phrase {i}" for i in range(1, 32)),
            ]
        }
    )
    phrases = cleaned[CONF_DOORBELL_REPLY_PHRASES]
    assert len(phrases) == 32
    assert (phrases[0], phrases[-1]) == ("Be right out!", "Phrase 31")
    assert (
        len(
            system_settings_view({CONF_DOORBELL_REPLY_PHRASES: [f"Phrase {i}" for i in range(1, 36)]})[
                "doorbell_reply_phrases"
            ]
        )
        == 32
    )
    assert system_settings_view({})["doorbell_reply_phrases"] == list(DEFAULT_DOORBELL_REPLY_PHRASES)


async def test_sixteen_config_entities_gating_options_and_pruning(hass: Any, setup_latter_hub: Any) -> None:
    """Verify all 16 EntityCategory.CONFIG entities, Tier A/B registry state, option filters, and capability pruning."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    slug = coord.device_slug
    ent_reg = er.async_get(hass)

    for domain, suffix in _TIER_A_ENTITIES:
        eid = f"{domain}.{slug}_{suffix}"
        reg_entry = ent_reg.async_get(eid)
        assert reg_entry is not None and reg_entry.disabled_by is None
        assert reg_entry.entity_category == EntityCategory.CONFIG
        st = hass.states.get(eid)
        assert st is not None and st.state not in ("unavailable", "unknown")

    for domain, suffix in _TIER_B_ENTITIES:
        eid = f"{domain}.{slug}_{suffix}"
        reg_entry = ent_reg.async_get(eid)
        assert reg_entry is not None
        assert reg_entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION
        assert reg_entry.entity_category == EntityCategory.CONFIG
        ent_reg.async_update_entity(eid, disabled_by=None)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reloaded_coord = next(iter(entry.runtime_data.coordinators.values()))

    for shape, dim in (("circle", 466), ("square", 480)):
        reloaded_coord.runtime.hello_manifest = {
            "w": dim,
            "h": dim,
            "shape": shape,
            "display": 1,
            "touch": 1,
            "imu": 1,
            "mic": 1,
            "spk": 1,
            "battery": 1,
            "stationary": 0,
            "beacon": {"tx_power": -59},
        }
        reloaded_coord.async_update_listeners()
        await hass.async_block_till_done()
        cf_state = hass.states.get(f"select.{slug}_clock_face")
        assert cf_state is not None and "chronograph" in cf_state.attributes["options"]

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": f"switch.{slug}_home_screen"}, blocking=True
    )
    assert reloaded_coord.get_device_pref("home_screen_enabled") is False
    ss_state = hass.states.get(f"select.{slug}_start_screen")
    assert ss_state is not None and "home" not in ss_state.attributes["options"]

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{slug}_screensaver_style", "option": "aurora"},
        blocking=True,
    )
    assert reloaded_coord.get_device_pref("screensaver_style") == "aurora"

    for bri_val in (1, 75, 25):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": f"number.{slug}_bedtime_brightness", "value": bri_val},
            blocking=True,
        )
        assert reloaded_coord.get_device_pref("bedtime_brightness") == bri_val

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": f"switch.{slug}_media_handoff"}, blocking=True
    )
    assert bool(reloaded_coord.get_opt(CONF_AREA_HANDOFF)) is True

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": f"switch.{slug}_ble_auto_switch"}, blocking=True
    )
    assert bool(reloaded_coord.get_opt(CONF_BLE_AUTO_SWITCH)) is False

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": f"switch.{slug}_voice_follows_me"}, blocking=True
    )
    assert bool(reloaded_coord.get_opt(CONF_SYNC_DEVICE_AREA)) is False

    reloaded_coord.runtime.hello_manifest = {
        "v": 1,
        "w": 720,
        "h": 720,
        "shape": "square",
        "imu": 0,
        "battery": 0,
        "stationary": 1,
    }
    reconcile_capability_entities(reloaded_coord)
    assert ent_reg.async_get(f"select.{slug}_pickup_to_wake") is None
    assert ent_reg.async_get(f"switch.{slug}_ble_auto_switch") is None
    assert ent_reg.async_get(f"switch.{slug}_voice_follows_me") is None
    assert ent_reg.async_get(f"switch.{slug}_wake_screen_on_assist") is not None
    assert ent_reg.async_get(f"select.{slug}_screensaver_mode") is not None
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_verify_settings_pin_dnd_allow_critical_and_doorbell_reply_phrases(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify verify_settings_pin RPC states, dnd_allow_critical suppression, and doorbell_reply_phrases wire/backup."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    ws = make_studio_ws(hass, coord.subentry_id)

    # 1) verify_settings_pin RPC: no_pin -> ok -> 4x denied -> locked
    sent_cmds: list[str] = []

    async def _capture_cmd(cmd: str, **_kwargs: Any) -> bool:
        sent_cmds.append(cmd)
        return True

    coord.transport.async_send_device_command = AsyncMock(side_effect=_capture_cmd)  # type: ignore[method-assign]
    await sys_obj.rpc_dispatcher.async_dispatch(coord, "verify_settings_pin", {"code": "1234"})
    assert sent_cmds[-1] == "settings_unlock:no_pin"

    pin_hash = hash_security_pin("2468")
    coord.prefs.update_device_config({**coord.device_data, CONF_SECURITY_PIN_HASH: pin_hash})
    assert coord.transport.refresh_pin_session_key() is True
    nonce = 0

    def _wrap(pin: str) -> str:
        nonlocal nonce
        nonce += 1
        return wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            nonce,
            "system.settings",
            "unlock",
            pin,
        )

    await sys_obj.rpc_dispatcher.async_dispatch(coord, "verify_settings_pin", {"code": _wrap("2468")})
    assert sent_cmds[-1] == "settings_unlock:ok"
    for _ in range(4):
        await sys_obj.rpc_dispatcher.async_dispatch(coord, "verify_settings_pin", {"code": _wrap("9999")})
        assert sent_cmds[-1] == "settings_unlock:denied"
    await sys_obj.rpc_dispatcher.async_dispatch(coord, "verify_settings_pin", {"code": _wrap("9999")})
    assert sent_cmds[-1] == "settings_unlock:locked"

    # 2) Save custom doorbell reply phrases -> cameras_catalog wire + backup export/restore
    custom_phrases = ["Coming right out!", "Leave on bench"]
    await ws.sys_cmd("save_system_config", {"config": {CONF_DOORBELL_REPLY_PHRASES: custom_phrases}})
    assert get_global_config(hass)[CONF_DOORBELL_REPLY_PHRASES] == custom_phrases

    coord.domain_cache.invalidate("cameras_catalog")
    _st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
    cam_d = json.loads(cam_attrs["frames"][0])["d"]
    assert "Coming right out!" in cam_d["doorbell_reply_phrases"]
    assert "Leave on bench" in cam_d["doorbell_reply_phrases"]

    bundle = build_backup_bundle(hass, "system", [coord])
    assert bundle["global_config"][CONF_DOORBELL_REPLY_PHRASES] == custom_phrases
    restored = await async_restore_backup_bundle(hass, bundle, [coord])
    assert restored["scope"] == "system"
    assert get_global_config(hass)[CONF_DOORBELL_REPLY_PHRASES] == custom_phrases

    # 3) dnd_allow_critical=False suppresses critical alerts during DND; True delivers them
    coord.intercom.async_dispatch_notification = MagicMock(return_value=True)  # type: ignore[method-assign]
    await coord.prefs.async_update_device_prefs({"do_not_disturb": True, "dnd_allow_critical": False})
    await hass.services.async_call(
        DOMAIN,
        "notify",
        {
            "target_device": coord.device_slug,
            "title": "Water Leak",
            "message": "Basement sensor wet",
            "priority": "critical",
        },
        blocking=True,
    )
    assert coord.intercom.async_dispatch_notification.call_count == 0

    await coord.prefs.async_update_device_prefs({"dnd_allow_critical": True})
    await hass.services.async_call(
        DOMAIN,
        "notify",
        {
            "target_device": coord.device_slug,
            "title": "Water Leak",
            "message": "Basement sensor wet",
            "priority": "critical",
        },
        blocking=True,
    )
    assert coord.intercom.async_dispatch_notification.call_count == 1
    assert await hass.config_entries.async_unload(entry.entry_id) is True


class TestResetPolicy(unittest.TestCase):
    """Reset to defaults: keep/reset decision and flag validation."""

    CURRENT: ClassVar[dict[str, Any]] = {
        "esphome_device_id": "dev123",
        "mac": "aa:bb:cc:dd:ee:ff",
        "device_slug": "desk_assistant",
        "ma_player_entity": "media_player.desk_assistant",
        "dock_items": [
            {"kind": "route", "target": "app:music", "action": "", "label": "", "icon": "", "confirm": False}
        ],
        "pinned_items": [
            {
                "kind": "entity",
                "target": "script.baby_help",
                "action": "turn_on",
                "label": "Baby Help",
                "icon": "mdi:baby-face-outline",
                "confirm": False,
            }
        ],
        "wallpaper_source": "photo:desk_beach_1234",
        "wallpaper_favorites": ["a", "b"],
        "theme_color_hex": "#FF0000",
        "default_area": "kitchen",
        "ble_beacon_enabled": True,
        "custom_colors": [{"name": "x", "hex": "#000000"}],
    }
    DEFAULTS: ClassVar[dict[str, Any]] = {
        "device_group": "wall_panels",
        "area_categories": "pinned,scene,light,cover,fan,switch,climate,media",
        "ble_beacon_enabled": False,
        "ble_auto_switch": False,
        "sync_device_area": False,
        "area_handoff": False,
        "default_area": "office",
        "dock_items": protocol_specs.default_dock_items(),
        "pinned_items": [],
        "default_speaker": "media_player.desk_assistant_music",
        "esphome_device_id": "must_not_win",
    }

    def test_device_and_ble_tag_reset_and_flag_validation(self) -> None:
        out = reset_policy.reset_subentry_data(self.CURRENT, self.DEFAULTS, reset_policy.DEVICE_IDENTITY_KEYS)
        for key in ("esphome_device_id", "mac", "device_slug", "ma_player_entity"):
            self.assertEqual(out[key], self.CURRENT[key], key)
        self.assertEqual(out["dock_items"], self.DEFAULTS["dock_items"])
        self.assertEqual(out["pinned_items"], [])
        self.assertEqual(out["default_area"], "office")
        self.assertFalse(out["ble_beacon_enabled"])
        for dropped in ("wallpaper_source", "wallpaper_favorites", "theme_color_hex", "custom_colors"):
            self.assertNotIn(dropped, out)

        current_ble = {
            "device_slug": "alexs_phone",
            "ble_target_address": "AA:BB:CC:DD:EE:FF",
            "assigned_person": "person.alex",
        }
        defaults_ble = {
            "device_slug": "x",
            "ble_target_address": "y",
            "assigned_person": "",
            "ble_beacon_enabled": True,
        }
        out_ble = reset_policy.reset_subentry_data(
            current_ble, defaults_ble, reset_policy.BLE_TAG_IDENTITY_KEYS
        )
        self.assertEqual(out_ble["device_slug"], "alexs_phone")
        self.assertEqual(out_ble["ble_target_address"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(out_ble["assigned_person"], "")
        self.assertTrue(out_ble["ble_beacon_enabled"])

        self.assertEqual(
            reset_policy.reset_subentry_data({"device_slug": "x"}, {}, reset_policy.DEVICE_IDENTITY_KEYS),
            {"device_slug": "x"},
        )

        err = reset_policy.reset_flags_error
        self.assertIsNone(err(True, True, is_ble_tag=False))
        self.assertIsNone(err(True, False, is_ble_tag=False))
        self.assertIsNone(err(False, True, is_ble_tag=False))
        self.assertIsNone(err(False, True, is_ble_tag=True))
        self.assertEqual(err(False, False, is_ble_tag=False), "reset_nothing_selected")
        self.assertEqual(err(False, False, is_ble_tag=True), "reset_nothing_selected")
        self.assertEqual(err(True, True, is_ble_tag=True), "reset_ble_tag_has_no_device_settings")

        conf_values = _const_conf_values() | {"mac"}
        keys = reset_policy.DEVICE_IDENTITY_KEYS + reset_policy.BLE_TAG_IDENTITY_KEYS
        self.assertFalse(set(keys) - conf_values, sorted(set(keys) - conf_values))
        self.assertEqual(
            set(reset_policy.DEVICE_IDENTITY_KEYS) & set(reset_policy.BLE_TAG_IDENTITY_KEYS),
            {"device_slug"},
        )


class TestDevicePrefsProtocol(unittest.TestCase):
    """Protocol v1 `device_prefs` packing, offline `dirty_prefs` parsing, and setting cleaners."""

    def test_pack_device_prefs_and_parse_dirty_prefs_records(self) -> None:
        schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        spec_fields = schema["domains"]["device_prefs"]["fields"]
        fields = _PAYLOADS_MOD.pack_device_prefs_fields(
            9,
            {
                "power_profile": "Handheld Roaming",
                "clock_face": "chronograph",
                "screensaver_clock_face": "split_flap",
                "clock_show_weather": False,
                "clock_show_alarm": True,
                "alert_volume": 75,
                "ble_beacon_enabled": True,
                "theme_color_hex": "#112233",
            },
        )
        self.assertEqual(len(fields), len(spec_fields))
        self.assertEqual(fields[0], 9)
        idx_by_name = {f["name"]: i for i, f in enumerate(spec_fields)}
        self.assertEqual(fields[idx_by_name["clock_face"]], "chronograph")
        self.assertEqual(fields[idx_by_name["screensaver_clock_face"]], "split_flap")
        self.assertIs(fields[idx_by_name["clock_show_weather"]], False)
        self.assertIs(fields[idx_by_name["clock_show_alarm"]], True)
        self.assertIs(fields[idx_by_name["ble_beacon_enabled"]], True)
        self.assertEqual(fields[idx_by_name["theme_color_hex"]], "#112233")
        self.assertEqual(fields[idx_by_name["alert_volume"]], 75)

        round_fields = _PAYLOADS_MOD.pack_device_prefs_fields(
            9,
            {"clock_face": "chronograph", "ble_beacon_enabled": True, "theme_color_hex": "#112233"},
        )
        self.assertEqual(round_fields[idx_by_name["clock_face"]], "chronograph")

        _rev, wire = DomainPayloadPacker().pack("device_prefs", *fields)
        wire_d = json.loads(wire)["d"]
        self.assertEqual(len(wire_d), len(spec_fields))
        self.assertIs(wire_d["ble_beacon_enabled"], True)
        self.assertEqual(wire_d["clock_face"], "chronograph")

        raw = {
            "alert_volume": 65,
            "ble_beacon_enabled": 0,
            "screensaver_mode": "always",
            "screensaver_photo_clock": 1,
            "weather_app_background": 0,
            "accent_color": "NotARealProfile",
            "clock_face": "hybrid_ring",
            "home_clock_tap_action": "clock_face",
            "local_clock_label": "  Harbor Studio  ",
            "show_utc_clock": 1,
            "do_not_disturb": 1,
            "world_clocks": "London|Europe/London;Kyoto|Asia/Tokyo",
            "alarms_summary": "06:47|1|1;08:30|0|2;09:15|1|3",
            "tools_items": "dice,flashlight,dice",
            "games_items": "blocks,bricks",
            "invalid_empty_tools": "",
        }
        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records(raw),
            {
                "alert_volume": 65,
                "ble_beacon_enabled": False,
                "screensaver_mode": "always",
                "screensaver_photo_clock": True,
                "weather_app_background": False,
                "clock_face": "hybrid_ring",
                "home_clock_tap_action": "clock_face",
                "local_clock_label": "Harbor Studio",
                "show_utc_clock": True,
                "do_not_disturb": True,
                "world_clocks": "London|Europe/London;Kyoto|Asia/Tokyo",
                "alarms_summary": "06:47|1|1;08:30|0|2;09:15|1|3",
                "tools_items": "dice,flashlight",
                "games_items": "blocks,bricks",
            },
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records({"tools_items": "", "games_items": "not_a_game"}),
            {},
        )

    def test_power_profile_retired_and_activity_sources_in_scope(self) -> None:
        for retired_key in (
            "power_profile",
            "show_speaker_shortcut",
            "show_library_shortcut",
            "docked_screensaver",
            "docked_idle_timeout",
            "hold_crown_power_off",
        ):
            self.assertNotIn(retired_key, protocol_specs.DEVICE_PREF_KEYS)
            self.assertNotIn(retired_key, studio_scope.DEVICE_SETTING_KEYS)
            with self.assertRaises(studio_scope.SettingsScopeError):
                studio_scope.clean_device_settings({retired_key: "1"})
        self.assertEqual(len(protocol_specs.DEVICE_PREF_SPECS), 92)
        self.assertEqual(
            protocol_specs.DEVICE_PREF_SPEC_MAP["home_clock_tap_action"].options,
            ("time_app", "clock_face", "none"),
        )
        self.assertEqual(
            protocol_specs.DEVICE_PREF_SPEC_MAP["home_date_tap_action"].options,
            ("day_view", "overview", "none"),
        )
        wt_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["home_weather_tap_action"]
        self.assertEqual(
            (wt_spec.domain, wt_spec.section, wt_spec.group_tier, wt_spec.default, wt_spec.options),
            (
                "select",
                "interface",
                "interface",
                "current_weather",
                ("current_weather", "forecast_5d", "none"),
            ),
        )
        batt_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["home_show_battery"]
        self.assertEqual(
            (
                batt_spec.domain,
                batt_spec.section,
                batt_spec.group_tier,
                batt_spec.default,
                batt_spec.capability,
            ),
            ("switch", "interface", "interface", True, "battery"),
        )
        for show_key in ("home_show_date", "home_show_time", "home_show_weather"):
            sp = protocol_specs.DEVICE_PREF_SPEC_MAP[show_key]
            self.assertEqual(
                (sp.domain, sp.section, sp.group_tier, sp.default, sp.capability),
                ("switch", "interface", "interface", True, "always"),
            )
        dnd_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["do_not_disturb"]
        self.assertEqual(
            (dnd_spec.domain, dnd_spec.section, dnd_spec.group_tier, dnd_spec.capability),
            ("switch", "power", None, "always"),
        )
        glass_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["glass_style"]
        self.assertEqual(
            (
                glass_spec.domain,
                glass_spec.section,
                glass_spec.group_tier,
                glass_spec.default,
                glass_spec.options,
            ),
            ("select", "display", "display", "auto", ("auto", "clear", "dark")),
        )
        mao_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["music_auto_open"]
        self.assertEqual(
            (mao_spec.domain, mao_spec.section, mao_spec.group_tier, mao_spec.default),
            ("select", "interface", "interface", "now_playing"),
        )
        raw_schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertTrue(all("esphome_section" not in s for s in raw_schema["device_pref_specs"]))
        self.assertEqual(protocol_specs.MAX_DOCK_ITEMS, 24)

        expected_cutoffs = {"okay_nabu": 230, "hey_jarvis": 251, "hey_mycroft": 254}
        for model_key, default_cutoff in expected_cutoffs.items():
            sens_spec = protocol_specs.DEVICE_PREF_SPEC_MAP[f"ww_sens_{model_key}"]
            self.assertEqual(sens_spec.default, "slightly_sensitive")
            self.assertEqual(
                sens_spec.options,
                ("slightly_sensitive", "moderately_sensitive", "very_sensitive", "custom"),
            )
            cutoff_spec = protocol_specs.DEVICE_PREF_SPEC_MAP[f"ww_cutoff_{model_key}"]
            self.assertEqual(
                (
                    cutoff_spec.domain,
                    cutoff_spec.section,
                    cutoff_spec.group_tier,
                    cutoff_spec.capability,
                    cutoff_spec.min_val,
                    cutoff_spec.max_val,
                    cutoff_spec.step,
                    cutoff_spec.default,
                ),
                ("number", "audio", None, "always", 77, 254, 1, default_cutoff),
            )

        ww_in = {
            "ww_sens_okay_nabu": "custom",
            "ww_cutoff_okay_nabu": 240,
            "ww_cutoff_hey_jarvis": 50,
            "ww_cutoff_hey_mycroft": 255,
        }
        cleaned = studio_scope.clean_device_settings(ww_in)
        expected_ww = {
            "ww_sens_okay_nabu": "custom",
            "ww_cutoff_okay_nabu": 240,
            "ww_cutoff_hey_jarvis": 77,
            "ww_cutoff_hey_mycroft": 254,
        }
        self.assertEqual(cleaned, expected_ww)
        self.assertEqual(_PAYLOADS_MOD.parse_dirty_prefs_records(ww_in), expected_ww)

        spec_fields = raw_schema["domains"]["device_prefs"]["fields"]
        idx_by_name = {f["name"]: i for i, f in enumerate(spec_fields)}
        packed = _PAYLOADS_MOD.pack_device_prefs_fields(
            12, {**cleaned, "ble_beacon_enabled": False, "theme_color_hex": "#3898FF"}
        )
        for k, v in expected_ww.items():
            self.assertEqual(packed[idx_by_name[k]], v)

        for key, default_val in (
            ("manual_brightness", 70),
            ("day_brightness", 80),
            ("night_brightness", 20),
            ("bedtime_brightness", 5),
        ):
            spec = protocol_specs.DEVICE_PREF_SPEC_MAP[key]
            self.assertEqual(
                (spec.domain, spec.default, spec.min_val, spec.max_val, spec.step, spec.unit),
                ("number", default_val, 1, 100, 1, "%"),
            )

        cleaned_bri = studio_scope.clean_device_settings(
            {"manual_brightness": 42, "day_brightness": 100, "night_brightness": 1, "bedtime_brightness": 12}
        )
        self.assertEqual(
            cleaned_bri,
            {"manual_brightness": 42, "day_brightness": 100, "night_brightness": 1, "bedtime_brightness": 12},
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records({"manual_brightness": 55, "bedtime_brightness": 8}),
            {"manual_brightness": 55, "bedtime_brightness": 8},
        )

        cleaned_misc = studio_scope.clean_device_settings(
            {
                "tap_to_wake": "double_tap",
                "wallpaper_source": "preset:aurora",
                "activity_sources": ["timers", "calendar"],
                "home_date_tap_action": "overview",
                "calendar_lookahead_days": "14",
                "calendar_week_start": "monday",
            }
        )
        self.assertEqual(
            cleaned_misc,
            {
                "tap_to_wake": "double_tap",
                "wallpaper_source": "preset:aurora",
                "activity_sources": "calendar,timers",
                "home_date_tap_action": "overview",
                "calendar_lookahead_days": "14",
                "calendar_week_start": "monday",
            },
        )

        srcs = _PAYLOADS_MOD.calendar_sources_records(
            [
                {
                    "entity_id": "calendar.family",
                    "label": "Family | Shared",
                    "color_idx": 0,
                    "can_create": True,
                    "can_delete": True,
                },
                {
                    "entity_id": "calendar.holidays",
                    "label": "Holidays",
                    "color_idx": 3,
                    "can_create": False,
                    "can_delete": False,
                },
            ]
        )
        self.assertEqual(
            srcs,
            [
                {"id": "calendar.family", "l": "Family | Shared", "ci": 0, "cc": 1, "cd": 1},
                {"id": "calendar.holidays", "l": "Holidays", "ci": 3, "cc": 0, "cd": 0},
            ],
        )
        self.assertEqual(
            _PAYLOADS_MOD.calendar_locations_records(["Home", "Downtown HQ", "home", "", "  Gym  "]),
            ["Home", "Downtown HQ", "Gym"],
        )

        win_events = [
            {
                "start_ymd": "2026-11-17",
                "end_ymd": "2026-11-17",
                "start_min": 540 + i,
                "end_min": 600 + i,
                "all_day": False,
                "cal_idx": i % 2,
                "uid": f"uid_{i}",
                "recurrence_id": "",
                "summary": f"Sync | #{i}",
                "location": "Lab",
                "description": "Notes",
            }
            for i in range(15)
        ]
        chunks = _PAYLOADS_MOD.pack_calendar_window_chunks(
            win_events, "2026-10-15", "2027-01-20", req_id=9, chunk_size=12
        )
        self.assertEqual((len(chunks), chunks[0]["chunk_index"], chunks[0]["chunk_count"]), (2, 0, 2))
        self.assertNotIn("map_url", chunks[0])
        self.assertIn("Sync | #0", chunks[0]["events"])
        self.assertEqual((chunks[1]["chunk_index"], len(json.loads(chunks[1]["events"]))), (1, 3))

    def test_categories_tools_games_and_single_app_start_screen_coercion(self) -> None:
        self.assertEqual(_PAYLOADS_MOD.parse_area_categories(None), [])
        self.assertEqual(
            _PAYLOADS_MOD.parse_area_categories(_PAYLOADS_MOD.DEFAULT_AREA_CATEGORIES),
            ["pinned", "scene", "light", "cover", "fan", "switch", "climate", "media"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_area_categories("media, light, bogus, media, pinned, all"),
            ["media", "light", "pinned"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.normalize_area_categories(" Media , light , media , PINNED "),
            "media,light,pinned",
        )
        for bad in ("", "   ", "bogus", "light,bogus"):
            with self.assertRaises(ValueError):
                _PAYLOADS_MOD.normalize_area_categories(bad)

        self.assertEqual(_PAYLOADS_MOD.parse_home_categories(None), [])
        self.assertEqual(
            _PAYLOADS_MOD.parse_home_categories(_PAYLOADS_MOD.DEFAULT_HOME_CATEGORIES),
            ["alarm", "intercom", "thermostat", "entry", "vacuum"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_home_categories("entry, alarm, bogus, entry"),
            ["entry", "alarm"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.normalize_home_categories(" Entry , alarm , entry "),
            "entry,alarm",
        )
        for bad in ("", "   ", "bogus", "entry,bogus"):
            with self.assertRaises(ValueError):
                _PAYLOADS_MOD.normalize_home_categories(bad)

        self.assertEqual(
            _PAYLOADS_MOD.normalize_tools_items(" Dice , flashlight , dice , COIN_FLIP "),
            "dice,flashlight,coin_flip",
        )
        with self.assertRaisesRegex(ValueError, "Keep at least one Tool enabled"):
            _PAYLOADS_MOD.normalize_tools_items("  ,  ")
        with self.assertRaisesRegex(ValueError, "Unknown Tool: calendar"):
            _PAYLOADS_MOD.normalize_tools_items("flashlight,calendar")

        self.assertEqual(
            _PAYLOADS_MOD.normalize_games_items(" blocks , archery , blocks , DROP_FOUR "),
            "blocks,archery,drop_four",
        )
        with self.assertRaisesRegex(ValueError, "Keep at least one Game enabled"):
            _PAYLOADS_MOD.normalize_games_items("")
        for bad_game, spec in (
            ("chomp", "chomp"),
            ("tetris", "blocks,tetris"),
            ("2048", "2048"),
            ("memory", "memory"),
        ):
            with self.assertRaisesRegex(ValueError, f"Unknown Game: {bad_game}"):
                _PAYLOADS_MOD.normalize_games_items(spec)

        cleaned_tg = studio_scope.clean_device_settings(
            {"tools_items": " dice , calculator ", "games_items": ["drop_four", "blocks"]}
        )
        self.assertEqual(cleaned_tg, {"tools_items": "dice,calculator", "games_items": "drop_four,blocks"})
        with self.assertRaisesRegex(studio_scope.SettingsScopeError, "Keep at least one Tool enabled"):
            studio_scope.clean_device_settings({"tools_items": ""})
        with self.assertRaisesRegex(studio_scope.SettingsScopeError, "Keep at least one Game enabled"):
            studio_scope.clean_device_settings({"games_items": ""})

        coerced = studio_scope.clean_device_settings({"home_screen_enabled": False})
        self.assertEqual((coerced["home_screen_enabled"], coerced["start_screen"]), (False, "time_app"))

        kept = studio_scope.clean_device_settings(
            {"home_screen_enabled": False, "start_screen": "area_controls", "return_to_home_timeout": "5_min"}
        )
        self.assertEqual((kept["start_screen"], kept["return_to_home_timeout"]), ("area_controls", "5_min"))

        schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        idx_by_name = {f["name"]: i for i, f in enumerate(schema["domains"]["device_prefs"]["fields"])}
        packed = _PAYLOADS_MOD.pack_device_prefs_fields(
            1,
            {
                "home_screen_enabled": False,
                "start_screen": "home",
                "return_to_home_timeout": "1_min",
                "ble_beacon_enabled": False,
                "theme_color_hex": "",
            },
        )
        self.assertIs(packed[idx_by_name["home_screen_enabled"]], False)
        self.assertEqual(packed[idx_by_name["start_screen"]], "time_app")
        self.assertEqual(packed[idx_by_name["return_to_home_timeout"]], "1_min")
        self.assertEqual(packed[idx_by_name["tools_items"]], _PAYLOADS_MOD.DEFAULT_TOOLS_ITEMS)
        self.assertEqual(packed[idx_by_name["games_items"]], _PAYLOADS_MOD.DEFAULT_GAMES_ITEMS)

    def test_time_app_world_clocks_alarms_tz_and_extended_prefs(self) -> None:
        self.assertEqual(
            protocol_specs.sanitize_clock_label("  San  Francisco | Bay ; Home  "),
            "San Francisco Bay Home",
        )
        self.assertEqual(
            protocol_specs.sanitize_clock_label("1234567890123456789012345678901é"),
            "1234567890123456789012345678901",
        )
        self.assertEqual(
            studio_scope.clean_device_settings({"local_clock_label": "  Harbor | Studio  "})[
                "local_clock_label"
            ],
            "Harbor Studio",
        )

        self.assertEqual(
            protocol_specs.normalize_world_clocks_spec(
                " Akron |America/New_York ; Kyoto|Asia/Tokyo ; akron|America/New_York ; "
                "Hanoi|Asia/Bangkok ; Bangkok|Asia/Bangkok ",
                strict=True,
            ),
            "Akron|America/New_York;Kyoto|Asia/Tokyo;Hanoi|Asia/Bangkok;Bangkok|Asia/Bangkok",
        )
        self.assertEqual(
            protocol_specs.normalize_world_clocks_spec(
                "Baker Island|Etc/GMT+12;Kiritimati|Pacific/Kiritimati",
                strict=True,
            ),
            "Baker Island|Etc/GMT+12;Kiritimati|Pacific/Kiritimati",
        )
        self.assertEqual(protocol_specs.normalize_world_clocks_spec("", strict=True), "")
        for bad_wc in (
            " |America/New_York",
            "|Europe/London",
            "UTC|UTC",
            "London|Etc/UTC",
            "London|Etc/GMT+0",
            "Europe/London",
            "City|Not/AZone",
            "London|Europe/London;Tokyo|Asia/Tokyo;Kolkata|Asia/Kolkata;Sydney|Australia/Sydney;NYC|America/New_York",
        ):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_world_clocks_spec(bad_wc, strict=True)
            with self.assertRaises(studio_scope.SettingsScopeError):
                studio_scope.clean_device_settings({"world_clocks": bad_wc})

        self.assertEqual(protocol_specs.normalize_alarms_summary("", strict=True), "")
        self.assertEqual(protocol_specs.normalize_alarms_summary("7:05|1|0", strict=True), "07:05|1|0")
        self.assertEqual(
            protocol_specs.normalize_alarms_summary("6:07|1|0;08:30|0|2;23:59|1|3", strict=True),
            "06:07|1|0;08:30|0|2;23:59|1|3",
        )
        six_alarms = ";".join(f"{7 + i:02d}:00|0|1" for i in range(6))
        self.assertEqual(protocol_specs.normalize_alarms_summary(six_alarms, strict=True), six_alarms)
        seven_alarms = ";".join(f"{7 + i:02d}:00|0|1" for i in range(7))
        for bad_alarms in (seven_alarms, "25:00|1|0;08:30|0|2", "07:60|1|0;08:30|0|2", "07:00|1|9;08:30|0|2"):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_alarms_summary(bad_alarms, strict=True)
            with self.assertRaises(studio_scope.SettingsScopeError):
                studio_scope.clean_device_settings({"alarms_summary": bad_alarms})

        local_summer, wc_summer = _PAYLOADS_MOD.build_time_zone_payloads(
            "America/Los_Angeles",
            "Westminster|Europe/London;Bengaluru|Asia/Kolkata;Hanoi|Asia/Bangkok;Bangkok|Asia/Bangkok;UTC|UTC",
            now_utc=datetime(2026, 7, 15, 18, 0, 0, tzinfo=UTC),
        )
        self.assertEqual(
            local_summer,
            {"z": "America/Los_Angeles", "c": "Los Angeles", "a": "PDT", "o": -420, "d": True},
        )
        self.assertEqual(
            wc_summer,
            [
                {"z": "Europe/London", "l": "Westminster", "a": "BST", "o": 60, "d": True},
                {"z": "Asia/Kolkata", "l": "Bengaluru", "a": "IST", "o": 330, "d": False},
                {"z": "Asia/Bangkok", "l": "Hanoi", "a": "ICT", "o": 420, "d": False},
                {"z": "Asia/Bangkok", "l": "Bangkok", "a": "ICT", "o": 420, "d": False},
            ],
        )

        local_winter, wc_winter = _PAYLOADS_MOD.build_time_zone_payloads(
            "America/Los_Angeles",
            "|Australia/Sydney",
            now_utc=datetime(2026, 1, 15, 18, 0, 0, tzinfo=UTC),
        )
        self.assertEqual(
            local_winter,
            {"z": "America/Los_Angeles", "c": "Los Angeles", "a": "PST", "o": -480, "d": False},
        )
        self.assertEqual(
            wc_winter,
            [{"z": "Australia/Sydney", "l": "Sydney", "a": "AEDT", "o": 660, "d": True}],
        )

        schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        idx_by_name = {f["name"]: i for i, f in enumerate(schema["domains"]["device_prefs"]["fields"])}
        empty_fields = _PAYLOADS_MOD.pack_device_prefs_fields(
            1,
            {
                "alarms_summary": "",
                "nav_bar_overflow": "more_menu",
                "screensaver_clock_face": "split_flap",
                "clock_show_weather": False,
                "clock_show_alarm": False,
                "ww_cutoff_okay_nabu": 195,
                "ble_beacon_enabled": False,
                "theme_color_hex": "#3898FF",
            },
        )
        self.assertEqual(empty_fields[idx_by_name["alarms_summary"]], "")
        self.assertEqual(empty_fields[idx_by_name["nav_bar_overflow"]], "more_menu")
        self.assertEqual(empty_fields[idx_by_name["screensaver_clock_face"]], "split_flap")
        self.assertIs(empty_fields[idx_by_name["clock_show_weather"]], False)
        self.assertIs(empty_fields[idx_by_name["clock_show_alarm"]], False)
        self.assertEqual(empty_fields[idx_by_name["ww_cutoff_okay_nabu"]], 195)

        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records(
                {
                    "alarms_summary": "",
                    "nav_bar_overflow": "more_menu",
                    "screensaver_clock_face": "hybrid_ring",
                    "clock_show_weather": 0,
                    "clock_show_alarm": 1,
                    "ww_cutoff_okay_nabu": 195,
                    "ww_cutoff_hey_mycroft": 220,
                }
            ),
            {
                "alarms_summary": "",
                "nav_bar_overflow": "more_menu",
                "screensaver_clock_face": "hybrid_ring",
                "clock_show_weather": False,
                "clock_show_alarm": True,
                "ww_cutoff_okay_nabu": 195,
                "ww_cutoff_hey_mycroft": 220,
            },
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records({"screensaver_clock_face": "Bogus Face"}),
            {},
        )
        six_mod = ";".join(f"{6 + i:02d}:15|1|{i % 4}" for i in range(6))
        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records({"alarms_summary": six_mod})["alarms_summary"],
            six_mod,
        )
        self.assertEqual(
            _PAYLOADS_MOD.doorbell_reply_phrase_records(["One moment; please!", "Leave | at \\ door"]),
            ["One moment; please!", "Leave | at \\ door"],
        )


class TestShortcutsProtocolAndPolicy(unittest.TestCase):
    """Universal Shortcut Engine: normalization, confirm defaults, explicit security verbs, live state, and multi-chunk packing."""

    def test_shortcut_item_normalization_live_state_and_confirm_defaults(self) -> None:
        spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertEqual(
            protocol_specs.SHORTCUT_BADGE_STYLE_TOKENS,
            tuple(item["token"] for item in spec["catalogs"]["shortcut_badge_styles"]),
        )
        self.assertEqual(
            protocol_specs.SHORTCUT_ACCENT_TOKENS,
            tuple(item["token"] for item in spec["catalogs"]["shortcut_accents"]),
        )
        for d_item in protocol_specs.default_dock_items():
            self.assertEqual((d_item["badge_style"], d_item["accent"]), ("", ""))

        dock_ent = protocol_specs.normalize_shortcut_item(
            {
                "kind": "entity",
                "target": "Script.Baby_Help",
                "action": "turn_on",
                "label": "  Baby | Help  ",
                "icon": "baby_face_outline",
                "badge_style": "inverted",
                "accent": "gold",
            },
            is_dock=True,
        )
        assert dock_ent is not None
        self.assertEqual(
            (dock_ent["target"], dock_ent["label"], dock_ent["icon"], dock_ent["confirm"]),
            ("script.baby_help", "Baby Help", "mdi:baby-face-outline", True),
        )
        self.assertEqual((dock_ent["badge_style"], dock_ent["accent"]), ("inverted", "gold"))

        pinned_ent = protocol_specs.normalize_shortcut_item(
            {
                "kind": "entity",
                "target": "light.nursery_lamp",
                "action": "toggle",
                "badge_style": "glass",
                "accent": "default",
            },
            is_dock=False,
        )
        assert pinned_ent is not None
        self.assertEqual(
            (pinned_ent["confirm"], pinned_ent["badge_style"], pinned_ent["accent"]), (False, "", "")
        )

        styled_route = protocol_specs.normalize_shortcut_item(
            {
                "kind": "route",
                "target": "weather:moon",
                "label": "Moon",
                "badge_style": "inverted",
                "accent": "primary",
            },
            is_dock=False,
        )
        assert styled_route is not None
        self.assertEqual((styled_route["badge_style"], styled_route["accent"]), ("inverted", "primary"))

        for bad_item in (
            {"kind": "route", "target": "weather:moon", "badge_style": "solid"},
            {"kind": "route", "target": "weather:moon", "accent": "purple"},
            {"kind": "entity", "target": "light.desk", "action": "toggle", "badge_style": "flat"},
            {"kind": "entity", "target": "light.desk", "action": "toggle", "accent": "teal"},
        ):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_shortcut_item(bad_item, is_dock=False, strict=True)
            lenient = protocol_specs.normalize_shortcut_item(bad_item, is_dock=False, strict=False)
            assert lenient is not None
            self.assertEqual((lenient["badge_style"], lenient["accent"]), ("", ""))

        for bad_settings in ("settings:root", "app:settings"):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_shortcut_item(
                    {"kind": "route", "target": bad_settings}, is_dock=True
                )
            self.assertIsNone(
                protocol_specs.normalize_shortcut_item(
                    {"kind": "route", "target": bad_settings}, is_dock=True, strict=False
                )
            )
        with self.assertRaises(ValueError):
            protocol_specs.normalize_shortcut_item({"kind": "route", "target": "app:pinned"}, is_dock=False)

        for bad_target in ("lock.front_door", "alarm_control_panel.home_alarm"):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_shortcut_item(
                    {"kind": "entity", "target": bad_target, "action": "toggle"},
                    is_dock=False,
                )

        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("light", "on"), 1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("light", "off"), 0)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("light", "unavailable"), 2)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("scene", "scening"), -1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("lock", "unlocked"), 1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("lock", "locked"), 0)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("cover", "open"), 1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("cover", "closed"), 0)
        self.assertEqual(
            _PAYLOADS_MOD.resolve_shortcut_entity_icon("cover", device_class="garage", state="open"),
            "mdi:garage-open",
        )
        self.assertEqual(
            _PAYLOADS_MOD.resolve_shortcut_entity_icon("switch", entity_icon="mdi:coffee-maker"),
            "mdi:coffee-maker",
        )

    def test_multi_chunk_shortcuts_packing_shares_single_revision(self) -> None:
        packer = DomainPayloadPacker(epoch=777)
        dock_recs = _PAYLOADS_MOD.shortcut_records(
            [
                {
                    "kind": "route",
                    "target": "app:pinned",
                    "action": "",
                    "label": "",
                    "icon": "",
                    "confirm": False,
                    "state": -1,
                },
                {
                    "kind": "entity",
                    "target": "scene.movie_night",
                    "action": "turn_on",
                    "label": "Movie",
                    "icon": "mdi:movie-open",
                    "confirm": True,
                    "state": -1,
                    "badge_style": "inverted",
                    "accent": "gold",
                },
            ],
            max_records=protocol_specs.MAX_DOCK_ITEMS,
        )
        pinned_items = [
            {
                "kind": "entity",
                "target": f"switch.zone_{idx}",
                "action": "toggle",
                "label": f"Zone {idx}",
                "icon": "mdi:toggle-switch",
                "confirm": False,
                "state": idx % 2,
                "badge_style": "inverted" if idx == 0 else "",
                "accent": "red" if idx == 0 else "",
                **({"page": 0, "col": 1, "row": 0, "col_span": 2, "row_span": 1} if idx == 1 else {}),
            }
            for idx in range(25)
        ]
        pinned_recs = _PAYLOADS_MOD.shortcut_records(
            pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS
        )
        title_recs = _PAYLOADS_MOD.pinned_page_title_records({"2": "Office", "0": "Favorites"})
        rev1, frames1 = packer.pack_shortcuts(dock_recs, pinned_recs, pinned_page_titles=title_recs)
        self.assertEqual((rev1, len(frames1)), (1, 2))

        env0 = json.loads(frames1[0])
        env1 = json.loads(frames1[1])
        self.assertEqual((env0["v"], env0["e"], env0["r"]), (1, 777, 1))
        self.assertEqual((env1["v"], env1["e"], env1["r"]), (1, 777, 1))
        self.assertEqual((env0["d"]["chunk_index"], env0["d"]["chunk_count"]), (0, 2))
        self.assertEqual((env1["d"]["chunk_index"], env1["d"]["chunk_count"]), (1, 2))
        dock_wire_rows = env0["d"]["dock_items"]
        self.assertEqual((dock_wire_rows[0]["k"], dock_wire_rows[0]["t"]), ("route", "app:pinned"))
        self.assertEqual(
            dock_wire_rows[1],
            {
                "k": "entity",
                "t": "scene.movie_night",
                "a": "turn_on",
                "l": "Movie",
                "i": "mdi:movie-open",
                "cf": 1,
                "bs": "inverted",
                "ac": "gold",
            },
        )
        self.assertEqual(env1["d"].get("dock_items", []), [])
        self.assertEqual((env0["d"]["pinned_total"], env1["d"]["pinned_total"]), (25, 25))
        pinned_wire_rows0 = env0["d"]["pinned_items"]
        self.assertEqual(len(pinned_wire_rows0), _PAYLOADS_MOD.SHORTCUTS_CHUNK_SIZE)
        self.assertEqual(
            (pinned_wire_rows0[0]["t"], pinned_wire_rows0[0]["bs"], pinned_wire_rows0[0]["ac"]),
            ("switch.zone_0", "inverted", "red"),
        )
        self.assertEqual(
            (
                pinned_wire_rows0[1]["p"],
                pinned_wire_rows0[1]["c"],
                pinned_wire_rows0[1]["r"],
                pinned_wire_rows0[1]["cs"],
            ),
            (0, 1, 0, 2),
        )
        self.assertEqual(len(env1["d"]["pinned_items"]), 25 - _PAYLOADS_MOD.SHORTCUTS_CHUNK_SIZE)
        self.assertEqual(env0["d"]["pinned_page_titles"], {"0": "Favorites", "2": "Office"})
        self.assertEqual(env1["d"].get("pinned_page_titles", {}), {})

        self.assertEqual(packer.pack_shortcuts(dock_recs, pinned_recs, pinned_page_titles=title_recs)[0], 1)
        pinned_items[0]["state"] = 1
        rev2, frames2 = packer.pack_shortcuts(
            dock_recs,
            _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS),
            pinned_page_titles=title_recs,
        )
        self.assertEqual(rev2, 2)
        self.assertTrue(all((json.loads(f)["e"], json.loads(f)["r"]) == (777, 2) for f in frames2))

        pinned_items[0]["accent"] = "green"
        rev3, frames3 = packer.pack_shortcuts(
            dock_recs,
            _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS),
            pinned_page_titles=title_recs,
        )
        self.assertEqual((rev3, json.loads(frames3[0])["d"]["pinned_items"][0]["ac"]), (3, "green"))

        rev4, frames4 = packer.pack_shortcuts(
            dock_recs,
            _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS),
            pinned_page_titles=_PAYLOADS_MOD.pinned_page_title_records({"0": "Media Wall"}),
        )
        self.assertEqual(rev4, 4)
        self.assertEqual(json.loads(frames4[0])["d"]["pinned_page_titles"], {"0": "Media Wall"})
        self.assertEqual(json.loads(frames4[1])["d"].get("pinned_page_titles", {}), {})
