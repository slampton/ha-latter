"""Integration tests for the 3-Tier Device Preferences architecture (`D-031`), two-way sync, sleep-safe Device Groups, Bedtime Mode, and Tier 2 entities."""

from __future__ import annotations

from datetime import datetime
import json
import time
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter.const import STUDIO_REV
from custom_components.latter.groups.device_groups import (
    device_matches_group_baseline,
    get_device_groups,
    resolve_effective_device_group,
)
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from tests.helpers import (
    call_ws,
    find_entity_instance,
    get_service_calls,
    make_ws_connection,
    register_entity,
)


def _register_wifi_sensor(hass: Any, coord: Any, state: str = "-52") -> str:
    eid = f"sensor.{coord.device_slug}_wi_fi_signal"
    register_entity(
        hass,
        eid,
        platform="esphome",
        device_id=coord.esphome_device_id,
        config_entry_id=f"esp_entry_{coord.device_slug}",
        original_name="Wi-Fi Signal",
    )
    hass.states.async_set(eid, state)
    return eid


async def test_device_hello_cases_a_b_and_c(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Case A (initial adoption seed), Case B (wiped ESP32 replacement), and Case C (offline per-key merge)."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    _register_wifi_sensor(hass, coord, "-48")
    manifest_raw = json.dumps(coord.hardware_manifest)

    # Case A: Initial adoption (`coord.prefs.prefs_seq == 0`) seeds untouched keys while preserving onboarding `native_ble_tracking=True`
    assert coord.prefs.prefs_seq == 0
    await coord.async_handle_device_hello(
        boot_id="boot_a",
        manifest_raw=manifest_raw,
        prefs_seq=0,
        dirty_prefs=json.dumps(
            {
                "alert_volume": 65,
                "ble_beacon_enabled": 0,
                "screensaver_style": "Starfield",
            }
        ),
    )
    assert coord.prefs.prefs_seq >= 1
    assert coord.get_device_pref("alert_volume") == 65
    assert coord.get_device_pref("screensaver_style") == "Starfield"
    # Pre-configured onboarding key (`native_ble_tracking=True`) is preserved over uncommissioned `ble_beacon_enabled=0`
    assert coord.presence.native_ble_tracking_enabled is True

    # Edit `wake_word_mode` in HA while device is at `seq_after_adopt`
    seq_after_adopt = coord.prefs.prefs_seq
    await coord.async_update_device_prefs({"wake_word_mode": "Always On"})
    ha_seq = coord.prefs.prefs_seq
    assert ha_seq > seq_after_adopt
    assert coord.prefs.prefs_key_seq["wake_word_mode"] == ha_seq

    # Case C: Offline touchscreen edit at `base_seq = seq_after_adopt`:
    # - `accent_color` was NOT edited in HA after `seq_after_adopt` (`prefs_key_seq <= dev_seq`) -> touchscreen wins!
    # - `wake_word_mode` WAS edited in HA after `seq_after_adopt` (`prefs_key_seq > dev_seq`) -> HA sleep-safe edit wins!
    await coord.async_handle_device_hello(
        boot_id="boot_a",
        manifest_raw=manifest_raw,
        prefs_seq=seq_after_adopt,
        dirty_prefs=json.dumps(
            {"accent_color": "Pink", "wake_word_mode": "Disabled"}
        ),
    )
    assert coord.prefs.prefs_seq == max(ha_seq, seq_after_adopt) + 1
    assert coord.get_device_pref("accent_color") == "Pink"
    assert coord.get_device_pref("wake_word_mode") == "Always On"

    # Case B: Replace Hardware / wiped ESP32 (`coord.prefs.prefs_seq > 0`, replacement board boots with `prefs_seq=0`)
    seq_before_replace = coord.prefs.prefs_seq
    calls = get_service_calls(hass)
    calls.clear()
    await coord.async_handle_device_hello(
        boot_id="boot_replacement",
        manifest_raw=manifest_raw,
        prefs_seq=0,
        dirty_prefs=json.dumps({"accent_color": "Green"}),
    )
    await hass.async_block_till_done()
    assert coord.prefs.prefs_seq == seq_before_replace
    assert coord.get_device_pref("accent_color") == "Pink"
    assert coord.get_device_pref("alert_volume") == 65
    pushed_domains = [
        c.data.get("domain")
        for c in calls
        if c.domain == "esphome" and c.service == f"{coord.device_slug}_latter_push_v1"
    ]
    assert "device_prefs" in pushed_domains

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_online_set_device_prefs_rpc_and_diagnostic_sensor(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `set_device_prefs` bound RPC updates subentry, auto-switches `device_group` to `custom` on behavior drift, and omits retired diagnostic sensor."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    _register_wifi_sensor(hass, coord, "-50")

    # Join Pocket Carry group baseline first
    group_sel = find_entity_instance(
        hass, "select", f"select.{coord.device_slug}_device_group"
    )
    await group_sel.async_select_option("Pocket Carry")
    assert coord.device_group == "pocket_carry"
    assert coord.get_device_pref("tap_to_wake") == "Docked Only"
    assert coord.get_device_pref("pickup_to_wake") == "Disabled"

    # Changing a personal Display preference (`clock_face`) preserves `pocket_carry`!
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {
            "base_seq": coord.prefs.prefs_seq,
            "changes": json.dumps({"clock_face": "Hybrid Ring"}),
        },
    )
    assert coord.get_device_pref("clock_face") == "Hybrid Ring"
    assert coord.device_group == "pocket_carry"

    # Diverging an operational key (`tap_to_wake` or `alert_volume`) flips `device_group` to `custom`
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {
            "base_seq": coord.prefs.prefs_seq,
            "changes": json.dumps({"tap_to_wake": "Disabled", "alert_volume": 70}),
        },
    )
    assert coord.get_device_pref("tap_to_wake") == "Disabled"
    assert coord.get_device_pref("alert_volume") == 70
    assert coord.device_group == "custom"

    # Removed diagnostic `sensor.<slug>_device_prefs` stays absent (replaced by Studio `live`)
    assert hass.states.get(f"sensor.{coord.device_slug}_device_prefs") is None
    assert coord.prefs.prefs_seq >= 2

    _seq, payload_attrs = coord.domain_cache.get_device_prefs_payload()
    assert payload_attrs["device_group"] == "custom"
    assert payload_attrs["alert_volume"] == 70
    assert json.loads(payload_attrs["payload"])["v"] == 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_studio_device_action_and_sleep_safe_device_groups(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Studio `device_action` WS command and 100% sleep-safe Device Groups (`sync`, `seed`, `update_group_baseline`)."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug
    wifi_eid = _register_wifi_sensor(hass, coord, "-51")

    conn = make_ws_connection(hass)
    calls = get_service_calls(hass)
    calls.clear()
    await call_ws(
        hass,
        conn,
        1,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="device_action",
        payload={"action": "trigger_va"},
    )
    assert conn.errors == []
    assert any(
        c.domain == "esphome"
        and c.service == f"{slug}_latter_device_command"
        and c.data.get("command") == "trigger_va"
        for c in calls
    )

    # Put Device to sleep (`unavailable`) and verify Device Groups still sync & detect drift via subentries!
    from tests.helpers import set_esphome_available

    hass.states.async_set(wifi_eid, "unavailable")
    set_esphome_available(hass, slug, False)

    await call_ws(
        hass,
        conn,
        2,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={"config": {"device_group": "handhelds"}},
    )
    assert conn.errors == []
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    # Update a group preference while Device is offline -> pushes into subentry immediately
    await call_ws(
        hass,
        conn,
        3,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="update_group_baseline",
        payload={"group_id": "handhelds", "config": {"docked_idle_timeout": "2 min"}},
    )
    assert conn.errors == []
    assert coord.get_device_pref("docked_idle_timeout") == "2 min"
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    # Per-device non-group preferences (`alert_volume`, `day_brightness`, `bedtime_schedule`) keep the Device in
    # `handhelds`; enforced Power & Wake key (`tap_to_wake`) detaches to `custom`
    await coord.async_update_device_prefs(
        {"alert_volume": 95, "day_brightness": 65, "bedtime_schedule": True}
    )
    assert resolve_effective_device_group(hass, coord) == "handhelds"
    await coord.async_update_device_prefs({"tap_to_wake": "Double Tap"})
    assert resolve_effective_device_group(hass, coord) == "custom"

    # Update group baseline from sleeping Device -> captures Power & Wake preferences cleanly
    await call_ws(
        hass,
        conn,
        4,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="update_group_baseline",
        payload={"group_id": "handhelds", "source_subentry_id": coord.subentry_id},
    )
    assert conn.errors == []
    groups = get_device_groups(hass)
    assert [g["id"] for g in groups] == [
        "pocket_carry",
        "handhelds",
        "wearables",
        "wall_panels",
    ]
    handhelds = next(g for g in groups if g["id"] == "handhelds")
    assert handhelds["device_config"]["tap_to_wake"] == "Double Tap"
    assert "alert_volume" not in handhelds["device_config"]
    assert device_matches_group_baseline(hass, coord, groups, group_id="handhelds") is True

    # Re-assign `coord` back to `handhelds`, then opt `handhelds` into `include_display: True`
    group_sel = find_entity_instance(hass, "select", f"select.{slug}_device_group")
    await group_sel.async_select_option("Handhelds")
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    await call_ws(
        hass,
        conn,
        5,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="update_group_baseline",
        payload={
            "group_id": "handhelds",
            "include_display": True,
            "config": {"accent_color": "Green"},
        },
    )
    assert conn.errors == []
    assert coord.get_device_pref("accent_color") == "Green"
    assert resolve_effective_device_group(hass, coord) == "handhelds"
    await coord.async_update_device_prefs({"accent_color": "Steel Blue"})
    assert resolve_effective_device_group(hass, coord) == "custom"

    # Batch Controls target `roaming` pushes settings across roaming Devices without altering group baselines
    await call_ws(
        hass,
        conn,
        6,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="apply_batch_device_setting",
        payload={
            "target": "roaming",
            "config": {
                "weather_background": False,
                "activity_sources": "calendar,timers",
                "world_clocks": "London|Europe/London",
            },
        },
    )
    assert conn.errors == []
    assert coord.get_device_pref("weather_background") is False
    assert coord.prefs.activity_sources_csv == "calendar,timers"
    assert coord.get_device_pref("world_clocks") == "London|Europe/London"

    # Opt `pocket_carry` into `include_interface: True` and copy `world_clocks` via `copy_keys`
    await call_ws(
        hass,
        conn,
        7,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="update_group_baseline",
        payload={
            "group_id": "pocket_carry",
            "include_interface": True,
            "source_subentry_id": coord.subentry_id,
            "copy_keys": ["world_clocks"],
        },
    )
    assert conn.errors == []
    pocket_grp = next(g for g in get_device_groups(hass) if g["id"] == "pocket_carry")
    assert pocket_grp["include_interface"] is True
    assert pocket_grp["device_config"]["world_clocks"] == "London|Europe/London"

    # Explicit switch to Custom and invalid option validation on `select.<slug>_device_group`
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
    """Verify D-068: switch.<slug>_bedtime_mode toggles without detaching from Device Group, schedule edges respect manual overrides, and non-critical alerts silence chimes/TTS."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    _register_wifi_sensor(hass, coord, "-49")
    slug = coord.device_slug

    # Assign to Wall & Desk Panels group
    group_sel = find_entity_instance(hass, "select", f"select.{slug}_device_group")
    await group_sel.async_select_option("Wall & Desk Panels")
    assert coord.device_group == "wall_panels"

    # 1) Sleep-safe switch.<slug>_bedtime_mode toggles On and Off without detaching from Wall & Desk Panels
    bt_sw = find_entity_instance(hass, "switch", f"switch.{slug}_bedtime_mode")
    assert bt_sw.is_on is False
    assert hass.states.get(f"switch.{slug}_bedtime_mode").state == "off"

    await bt_sw.async_turn_on()
    assert bt_sw.is_on is True
    assert coord.get_device_pref("bedtime_active") is True
    assert hass.states.get(f"switch.{slug}_bedtime_mode").state == "on"
    assert coord.device_group == "wall_panels"
    assert group_sel.current_option == "Wall & Desk Panels"

    # 2) Non-critical notification suppresses chime & TTS announcement in Bedtime Mode; critical breaks through!
    register_entity(
        hass,
        f"media_player.{slug}_music",
        platform="esphome",
        device_id=coord.esphome_device_id,
        config_entry_id=f"esp_entry_{slug}",
        original_name="Music",
    )
    hass.states.async_set(
        f"media_player.{slug}_music",
        "idle",
        attributes={"supported_features": 0xFFFF},
    )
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
        c
        for c in calls
        if c.domain == "esphome" and c.service == f"{slug}_latter_show_notification"
    ]
    assert esp_notify_calls and esp_notify_calls[-1].data["chime"] is False

    # Non-critical announce=True also suppresses TTS playback in Bedtime Mode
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
    announce_calls = [
        c
        for c in calls
        if c.domain in ("assist_satellite", "tts", "media_player")
    ]
    assert announce_calls == []

    # Critical notification breaks through with chime=True!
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
        c
        for c in calls
        if c.domain == "esphome" and c.service == f"{slug}_latter_show_notification"
    ]
    assert esp_crit_calls and esp_crit_calls[-1].data["chime"] is True

    # 3) Batch controls `bedtime_active=False` works without detaching from Wall & Desk Panels
    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        1,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="apply_batch_device_setting",
        payload={"target": "all", "config": {"bedtime_active": False}},
    )
    assert conn.errors == []
    assert bt_sw.is_on is False
    assert coord.device_group == "wall_panels"

    # 4) Edge-triggered schedule sync (`22:00` -> `07:00`) holds manual overrides until next boundary
    local_tz = dt_util.DEFAULT_TIME_ZONE
    await sys_obj.async_evaluate_bedtime_schedules(
        now=datetime(2026, 11, 18, 21, 0, tzinfo=local_tz)
    )
    await coord.async_update_device_prefs(
        {
            "bedtime_schedule": True,
            "bedtime_start_hour": 22,
            "bedtime_end_hour": 7,
        }
    )
    # Daytime at 21:00 -> stays off
    await sys_obj.async_evaluate_bedtime_schedules(
        now=datetime(2026, 11, 18, 21, 30, tzinfo=local_tz)
    )
    assert bt_sw.is_on is False

    # Cross 22:00 start boundary -> turns ON!
    await sys_obj.async_evaluate_bedtime_schedules(
        now=datetime(2026, 11, 18, 22, 0, tzinfo=local_tz)
    )
    assert bt_sw.is_on is True

    # User manually turns Bedtime Mode OFF at 23:00 -> stays OFF at 23:30 and 02:00!
    await bt_sw.async_turn_off()
    assert bt_sw.is_on is False
    await sys_obj.async_evaluate_bedtime_schedules(
        now=datetime(2026, 11, 18, 23, 30, tzinfo=local_tz)
    )
    assert bt_sw.is_on is False
    await sys_obj.async_evaluate_bedtime_schedules(
        now=datetime(2026, 11, 19, 2, 0, tzinfo=local_tz)
    )
    assert bt_sw.is_on is False

    # Re-enable at 03:00 -> crossing 07:00 end boundary turns OFF automatically!
    await bt_sw.async_turn_on()
    assert bt_sw.is_on is True
    await sys_obj.async_evaluate_bedtime_schedules(
        now=datetime(2026, 11, 19, 7, 0, tzinfo=local_tz)
    )
    assert bt_sw.is_on is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_timer_alarm_state_event_driven_and_boot_reset(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `timer_alarm_state` RPC drives Tier 2 timer/alarm entities without polling and resets on cold boot."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug

    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "off"
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "off"
    idle_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert idle_timer is not None
    assert idle_timer.state == "unknown"
    assert idle_timer.attributes["state"] == "idle"
    assert idle_timer.attributes["paused_remaining_s"] == 0

    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_alarm_state",
        {"timer_running": 1, "timer_paused": 0, "remaining_sec": 120, "ringing": 0},
    )
    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "on"
    running_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert running_timer is not None
    ends_dt = dt_util.parse_datetime(running_timer.state)
    assert ends_dt is not None
    assert running_timer.attributes["state"] == "running"
    assert running_timer.attributes["paused_remaining_s"] == 0
    assert coord.prefs.timer_ends_at_dt is not None
    assert 118 <= coord.prefs.current_timer_remaining_sec <= 120

    # Simulate 35s elapsed via per-instance anchor -> computed locally with zero Wi-Fi polling or 1 Hz HA tick
    coord.prefs.timer_anchor_mono = time.monotonic() - 35.0
    assert coord.prefs.current_timer_remaining_sec == 85

    # Pause freezes countdown, clears timestamp (`unknown`), and ringing sets alarm_ringing on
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
    assert paused_timer is not None
    assert paused_timer.state == "unknown"
    assert paused_timer.attributes["state"] == "paused"
    assert paused_timer.attributes["paused_remaining_s"] == 85
    assert coord.prefs.timer_ends_at_dt is None
    assert coord.prefs.current_timer_remaining_sec == 85

    # Reboot (`is_new_boot`) clears stale timer and ringing state
    manifest_raw = json.dumps(coord.hardware_manifest)
    await coord.async_handle_device_hello("fresh_boot_99", manifest_raw)
    assert hass.states.get(f"binary_sensor.{slug}_timer_active").state == "off"
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "off"
    reset_timer = hass.states.get(f"sensor.{slug}_timer_ends")
    assert reset_timer is not None
    assert reset_timer.state == "unknown"
    assert reset_timer.attributes["state"] == "idle"
    assert reset_timer.attributes["paused_remaining_s"] == 0
    assert coord.prefs.timer_ends_at_dt is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_timer_action_rpc_and_cancel_timer_two_way_sync(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `timer_action` RPC and Studio `cancel_timer` sync two-way with bound `timer_list`."""
    from homeassistant.core import ServiceCall, SupportsResponse
    from homeassistant.exceptions import ServiceValidationError
    from homeassistant.helpers import entity_registry as er

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug

    # 1. Clean no-op when no bound `timer_list` entity exists
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "start",
            "slot": 0,
            "timer_id": "",
            "duration_sec": 300,
            "delta_sec": 0,
            "name": "Pasta",
        },
    )
    assert coord.prefs.slot_timer_ids == {}

    # 2. Register bound `timer_list.<slug>_timers` entity and mock HA 2026.12 `timer_list.*` services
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
        "timer_list",
        "create_timer",
        _handle_create,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        "timer_list",
        "get_timers",
        _handle_get,
        supports_response=SupportsResponse.ONLY,
    )
    for svc in ("pause_timer", "unpause_timer", "cancel_timer", "add_time", "subtract_time"):
        hass.services.async_register("timer_list", svc, _make_mutator(svc))

    # Start -> creates timer and records slot -> timer_id mapping
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "start",
            "slot": 0,
            "timer_id": "",
            "duration_sec": 300,
            "delta_sec": 0,
            "name": "Pasta",
        },
    )
    assert coord.prefs.slot_timer_ids[0] == "01J_TIMER_1"
    assert calls[-1] == (
        "create_timer",
        {"entity_id": tl_entity, "duration": 300, "name": "Pasta"},
    )

    # Rapid pause with empty timer_id falls back to slot_timer_ids[0]
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "timer_action",
        {
            "action": "pause",
            "slot": 0,
            "timer_id": "",
            "duration_sec": 300,
            "delta_sec": 0,
            "name": "Pasta",
        },
    )
    assert calls[-1] == (
        "pause_timer",
        {"entity_id": tl_entity, "timer_id": "01J_TIMER_1"},
    )

    # Resume and +1m with explicit timer_id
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
    assert calls[-1] == (
        "unpause_timer",
        {"entity_id": tl_entity, "timer_id": "01J_TIMER_1"},
    )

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
    assert calls[-1] == (
        "add_time",
        {"entity_id": tl_entity, "timer_id": "01J_TIMER_1", "duration": 60},
    )

    # Missing timer after HA restart is caught cleanly and evicts stale slot mapping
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

    # Explicit cancel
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
    assert calls[-1] == (
        "cancel_timer",
        {"entity_id": tl_entity, "timer_id": "01J_TIMER_1"},
    )

    # Studio `cancel_timer` device command cancels all active/paused timers in HA `timer_list`
    calls.clear()
    coord.prefs.slot_timer_ids[1] = "01J_TIMER_3"
    assert await coord.async_send_device_command("cancel_timer") is True
    assert coord.prefs.slot_timer_ids == {}
    cancelled_ids = [
        c[1]["timer_id"] for c in calls if c[0] == "cancel_timer"
    ]
    assert cancelled_ids == ["01J_TIMER_1", "01J_TIMER_2", "01J_TIMER_3"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_tier2_select_number_sleep_safe_and_buttons_online_vs_offline(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Tier 2 `select`/`number` persist while Device is sleeping, while action `button`s require online Wi-Fi."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, with_ble_tag=True
    )
    slug = coord.device_slug
    from tests.helpers import set_esphome_available

    wifi_eid = _register_wifi_sensor(hass, coord, "unavailable")
    set_esphome_available(hass, slug, False)

    # BLE tags do not create Tier 2 display/audio controls
    assert hass.states.get("select.keys_tag_device_group") is None
    assert hass.states.get("select.keys_tag_wake_word_mode") is None
    assert hass.states.get("number.keys_tag_alert_volume") is None
    assert hass.states.get("button.keys_tag_find_my_device") is None
    assert hass.states.get("light.keys_tag_screen") is None
    assert hass.states.get("switch.keys_tag_screensaver") is None
    assert hass.states.get("switch.keys_tag_do_not_disturb") is None

    # Sleep-safe select, number & DND switch succeed while ESPHome Wi-Fi is `unavailable`
    assert hass.states.get(f"select.{slug}_power_profile") is None
    assert hass.states.get(f"button.{slug}_activate_screensaver") is None
    group_sel = find_entity_instance(hass, "select", f"select.{slug}_device_group")
    ww_sel = find_entity_instance(hass, "select", f"select.{slug}_wake_word_mode")
    vol_num = find_entity_instance(hass, "number", f"number.{slug}_alert_volume")
    find_btn = find_entity_instance(hass, "button", f"button.{slug}_find_my_device")
    dismiss_btn = find_entity_instance(hass, "button", f"button.{slug}_dismiss_alert")
    screen_light = find_entity_instance(hass, "light", f"light.{slug}_screen")
    ss_sw = find_entity_instance(hass, "switch", f"switch.{slug}_screensaver")
    dnd_sw = find_entity_instance(hass, "switch", f"switch.{slug}_do_not_disturb")

    assert group_sel.options == [
        "Pocket Carry",
        "Handhelds",
        "Wearables",
        "Wall & Desk Panels",
        "Custom",
    ]
    await group_sel.async_select_option("Wearables")
    assert hass.states.get(f"select.{slug}_device_group").state == "Wearables"
    assert coord.get_device_pref("battery_screen_timeout") == "15s"
    assert coord.get_device_pref("tap_to_wake") == "Double Tap"

    await ww_sel.async_select_option("Always On")
    assert hass.states.get(f"select.{slug}_wake_word_mode").state == "Always On"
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

    # Radio-dependent controls report unavailable while sleeping; Find My raises HomeAssistantError
    assert find_btn.available is False
    assert dismiss_btn.available is False
    assert screen_light.available is False
    assert ss_sw.available is False
    with pytest.raises(HomeAssistantError):
        await find_btn.async_press()

    # Bring Device online -> buttons, screen light, and screensaver switch dispatch `esphome.<slug>_latter_device_command`
    hass.states.async_set(wifi_eid, "-49")
    set_esphome_available(hass, slug, True)
    coord.async_update_listeners()
    assert find_btn.available is True
    assert dismiss_btn.available is True
    assert screen_light.available is True
    assert ss_sw.available is True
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


async def test_tools_games_prefs_and_stopwatch_live_device_actions(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `tools_items`/`games_items` two-way sync + group baseline, stopwatch 1 Hz ticking + `live` payload, and `dismiss_ringing`/`cancel_timer`/`reset_stopwatch` commands."""
    entry, sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, with_ble_tag=True
    )
    slug = coord.device_slug
    _register_wifi_sensor(hass, coord, "-49")
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)
    conn = make_ws_connection(hass)

    # 1) Save `tools_items` & `games_items` via Studio `save_device_config` -> bumps prefs_seq & packs proto indices 52..53
    seq_before = coord.prefs.prefs_seq
    await call_ws(
        hass,
        conn,
        1,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={
            "config": {
                "tools_items": "dice,flashlight,coin_flip",
                "games_items": "blocks,bricks",
            }
        },
    )
    assert conn.errors == []
    st_after_save = conn.results[-1][1]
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

    # Reject empty tools_items or games_items
    await call_ws(
        hass,
        conn,
        2,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={"config": {"tools_items": ""}},
    )
    assert conn.errors[-1][1] == "invalid_format"
    conn.errors.clear()

    # On-device `set_device_prefs` RPC updates `tools_items` and `games_items`
    await async_dispatch_bound_rpc(
        hass,
        coord,
        "set_device_prefs",
        {
            "base_seq": coord.prefs.prefs_seq,
            "changes": json.dumps(
                {
                    "tools_items": "stopwatch,calculator",
                    "games_items": "marbles,bricks",
                }
            ),
        },
    )
    assert coord.prefs.tools_items_csv == "stopwatch,calculator"
    assert coord.prefs.games_items_csv == "marbles,bricks"

    # Device Group with `include_interface: True` enforces `tools_items` & `games_items`
    await call_ws(
        hass,
        conn,
        3,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="create_device_group",
        payload={
            "name": "Arcade Stations",
            "include_interface": True,
            "source_subentry_id": coord.subentry_id,
            "assign_source": True,
        },
    )
    assert conn.errors == []
    assert coord.device_group == "arcade_stations"
    await call_ws(
        hass,
        conn,
        4,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="update_group_baseline",
        payload={
            "group_id": "arcade_stations",
            "config": {
                "tools_items": "flashlight,dice",
                "games_items": "archery,bricks,drop_four",
            },
        },
    )
    assert conn.errors == []
    assert coord.prefs.tools_items_csv == "flashlight,dice"
    assert coord.prefs.games_items_csv == "archery,bricks,drop_four"
    assert coord.device_group == "arcade_stations"

    # 2) Stopwatch + Timer + Ringing live telemetry & UTC anchor timestamp (zero 1 Hz HA timer tick!)
    assert not hasattr(coord, "_unsub_timer_tick")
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
    await call_ws(
        hass,
        conn,
        5,
        "latter/system/get_state",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
    )
    elapsed_window = int(time.monotonic() - shifted_anchor)
    dev_state = conn.results[-1][1]
    live = dev_state["live"]
    assert live["timer_running"] is True
    assert live["timer_paused"] is False
    assert 90 - elapsed_window - 1 <= live["timer_remaining_sec"] <= 90 - 22
    assert live["stopwatch_running"] is True
    assert live["stopwatch_paused"] is False
    assert 15 + 22 <= live["stopwatch_elapsed_sec"] <= 15 + elapsed_window
    assert live["alarm_ringing"] is True
    # Quick Actions grid stays strictly at the 4 core actions
    assert [a["key"] for a in dev_state["quick_actions"]] == [
        "find_my",
        "trigger_va",
        "activate_screensaver",
        "restart",
    ]

    # BLE tag payload omits display timer/stopwatch/ringing live keys
    await call_ws(
        hass,
        conn,
        6,
        "latter/system/get_state",
        studio_rev=STUDIO_REV,
        subentry_id=ble_coord.subentry_id,
    )
    ble_live = conn.results[-1][1]["live"]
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

    # Pause stopwatch while timer stops -> timestamp clears and paused elapsed stays frozen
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
    assert coord.prefs.timer_ends_at_dt is None
    assert coord.prefs.timer_ends_at_utc == ""
    paused_anchor = time.monotonic() - 100.0
    coord.prefs.timer_anchor_mono = paused_anchor
    coord.prefs.stopwatch_anchor_mono = paused_anchor
    assert coord.prefs.current_stopwatch_elapsed_sec == 37
    assert coord.prefs.current_timer_remaining_sec == 67

    # Stopwatch running alone uses `stopwatch_started_at` UTC ISO anchor for local Studio ticking without a 1 Hz HA timer tick (`D-065`)!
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
    assert coord.prefs.timer_ends_at_utc == ""
    assert coord.prefs.timer_ends_at_dt is None

    # 3) Contextual `device_action` commands: `dismiss_ringing`, `cancel_timer`, `reset_stopwatch`
    calls = get_service_calls(hass)
    calls.clear()
    await call_ws(
        hass,
        conn,
        7,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="device_action",
        payload={"action": "dismiss_ringing"},
    )
    assert conn.errors == []
    assert coord.prefs.alarm_ringing is False
    assert conn.results[-1][1]["live"]["alarm_ringing"] is False
    assert hass.states.get(f"binary_sensor.{slug}_alarm_ringing").state == "off"

    await call_ws(
        hass,
        conn,
        8,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="device_action",
        payload={"action": "cancel_timer"},
    )
    assert conn.errors == []
    assert coord.prefs.timer_running is False
    assert coord.prefs.timer_paused is False
    assert coord.prefs.current_timer_remaining_sec == 0
    assert conn.results[-1][1]["live"]["timer_remaining_sec"] == 0
    assert coord.prefs.timer_ends_at_dt is None

    await call_ws(
        hass,
        conn,
        9,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="device_action",
        payload={"action": "reset_stopwatch"},
    )
    assert conn.errors == []
    assert coord.prefs.stopwatch_running is False
    assert coord.prefs.stopwatch_paused is False
    assert coord.prefs.current_stopwatch_elapsed_sec == 0
    assert conn.results[-1][1]["live"]["stopwatch_elapsed_sec"] == 0
    assert conn.results[-1][1]["live"]["stopwatch_started_at"] == ""
    assert coord.prefs.timer_ends_at_dt is None

    sent_cmds = [
        c.data.get("command")
        for c in calls
        if c.domain == "esphome" and c.service == f"{slug}_latter_device_command"
    ]
    assert sent_cmds == ["dismiss_ringing", "cancel_timer", "reset_stopwatch"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True
