"""Tests for Studio rev-mismatch guards, discovered devices, offline ESPHome restore selects, and device actions."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers import device_registry as dr
import pytest

from custom_components.latter.const import (
    RPC_DEVICE_HELLO,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.hub_registry import get_domain_data
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    call_ws,
    ensure_area,
    find_entity_instance,
    fire_latter_rpc,
    get_platform_entities,
    get_service_calls,
    make_ws_connection,
    register_device,
    register_entity,
)


async def test_studio_rev_mismatch_on_all_read_and_mutation_endpoints(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify mandatory studio_rev schema validation, non-admin rejection, and studio_rev_mismatch on all 9 WS endpoints."""
    assert isinstance(STUDIO_REV, int) and STUDIO_REV >= 1
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    # Non-admin user is rejected on Studio WS endpoints
    member_conn = make_ws_connection(hass, is_admin=False)
    await call_ws(
        hass, member_conn, 900, "latter/system/get_state", studio_rev=STUDIO_REV
    )
    assert member_conn.results == []
    assert member_conn.errors[-1][:2] == (900, "unauthorized")

    conn = make_ws_connection(hass)
    endpoints = [
        ("latter/system/get_state", {"studio_rev": 999}),
        ("latter/system/subscribe", {"studio_rev": 999}),
        ("latter/system/command", {"command": "clear_internal_logs", "studio_rev": 999}),
        (
            "latter/device/command",
            {
                "command": "save_device_config",
                "subentry_id": coord.subentry_id,
                "studio_rev": 999,
            },
        ),
        ("latter/system/export", {"studio_rev": 999}),
        ("latter/device/export", {"subentry_id": coord.subentry_id, "studio_rev": 999}),
        ("latter/system/import", {"bundle": {"scope": "system"}, "studio_rev": 999}),
        (
            "latter/device/import",
            {
                "subentry_id": coord.subentry_id,
                "bundle": {"scope": "device"},
                "studio_rev": 999,
            },
        ),
        ("latter/device/reset", {"subentry_id": coord.subentry_id, "studio_rev": 999}),
    ]
    msg_id = 0
    for ws_type, extra in endpoints:
        # Missing mandatory `studio_rev` must be rejected by WS schema as `invalid_format`
        without_rev = {k: v for k, v in extra.items() if k != "studio_rev"}
        msg_id += 1
        await call_ws(hass, conn, msg_id, ws_type, **without_rev)
        assert conn.errors[-1][:2] == (msg_id, "invalid_format")
        conn.errors.pop()
        msg_id += 1
        await call_ws(hass, conn, msg_id, ws_type, **extra)

    assert conn.results == []
    assert len(conn.errors) == len(endpoints)
    assert all(code == "studio_rev_mismatch" for _id, code, _msg in conn.errors)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_discovered_latter_devices_and_add_latter_device_command(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify unbound ESPHome Latter discovery in Studio payload and one-click `add_latter_device` validation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    # 1) Seed an unbound Latter ESPHome display + a non-Latter ESPHome plug
    unbound_dev, _mac = make_esphome_device(
        hass,
        slug="kitchen_panel",
        mac="aa:bb:cc:dd:ee:09",
        name="Kitchen Panel",
        area_id="kitchen",
        stationary=1,
        w=480,
        h=480,
        shape="square",
    )
    plain_esp_entry = add_mock_entry(
        hass,
        entry_id="esp_entry_plain_plug",
        domain="esphome",
        title="Plain Plug",
        data={"device_name": "plain_plug"},
        version=1,
    )
    plain_dev = register_device(
        hass,
        config_entry_id=plain_esp_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:99")},
        identifiers={("esphome", "aa:bb:cc:dd:ee:99")},
        name="Plain Plug",
        manufacturer="Latter",
        model="smart-plug",
    )

    calls = get_service_calls(hass)
    calls.clear()
    conn = make_ws_connection(hass)
    await call_ws(hass, conn, 1, "latter/system/get_state", studio_rev=STUDIO_REV)
    await hass.async_block_till_done()
    st = conn.results[-1][1]
    discovered = st["discovered_latter_devices"]
    assert len(discovered) == 1
    assert discovered[0]["esphome_device_id"] == unbound_dev.id
    assert discovered[0]["node_name"] == "kitchen_panel"
    assert discovered[0]["title"] == "Kitchen Panel"
    assert discovered[0]["model_label"] == "Kitchen Panel Board"
    assert "kitchen_panel-board" not in discovered[0]["model_label"]
    assert discovered[0]["area_name"] == "Kitchen"
    # Before a hardware manifest arrives, Studio must report pending auto-detect ("") rather than fabricating "handhelds"
    assert discovered[0]["default_group"] == ""
    assert any(
        call.domain == "esphome" and call.service == "kitchen_panel_latter_ping"
        for call in calls
    )

    # Once the unbound device answers `latter_ping` with `device_hello`, Studio notifies subscribers and resolves the true group
    notified: list[int] = []

    def _on_studio_notify() -> None:
        notified.append(1)

    get_domain_data(hass).studio_subscribers.append(_on_studio_notify)
    fire_latter_rpc(
        hass,
        unbound_dev.id,
        "a1b2c3d4",
        1,
        RPC_DEVICE_HELLO,
        {
            "boot_id": "a1b2c3d4",
            "manifest": {
                "v": 2,
                "w": 480,
                "h": 480,
                "shape": "square",
                "stationary": 1,
                "battery": 0,
                "wearable": 0,
                "core_rev": TEST_CORE_REV,
                "proto_rev": SUPPORTED_PROTOCOL_REV,
            },
        },
    )
    await hass.async_block_till_done()
    assert len(notified) >= 1
    get_domain_data(hass).studio_subscribers.remove(_on_studio_notify)
    await call_ws(hass, conn, 2, "latter/system/get_state", studio_rev=STUDIO_REV)
    assert conn.results[-1][1]["discovered_latter_devices"][0]["default_group"] == "wall_panels"

    # Ignore / unignore discovered ESPHome Latter device (`D-066`)
    await call_ws(
        hass,
        conn,
        3,
        "latter/system/command",
        command="ignore_discovered_device",
        payload={"esphome_device_id": unbound_dev.id},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    st_ignored = conn.results[-1][1]
    assert st_ignored["discovered_latter_devices"] == []
    assert [d["esphome_device_id"] for d in st_ignored["ignored_latter_devices"]] == [
        unbound_dev.id
    ]
    assert "ignored_discovered_devices" not in st_ignored["system_config"]

    await call_ws(
        hass,
        conn,
        4,
        "latter/system/command",
        command="unignore_discovered_device",
        payload={"esphome_device_id": unbound_dev.id},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    st_unignored = conn.results[-1][1]
    assert [
        d["esphome_device_id"] for d in st_unignored["discovered_latter_devices"]
    ] == [unbound_dev.id]
    assert st_unignored["ignored_latter_devices"] == []

    # 2) Validation checks: missing id, non-Latter ESPHome device, already-managed device, unknown group, unknown person
    bad_cases = [
        ({}, "invalid_format"),
        ({"esphome_device_id": plain_dev.id}, "not_latter_device"),
        ({"esphome_device_id": coord.esphome_device_id}, "already_configured"),
        (
            {"esphome_device_id": unbound_dev.id, "device_group": "bogus_grp"},
            "not_found",
        ),
        (
            {"esphome_device_id": unbound_dev.id, "assigned_person": "person.nobody"},
            "not_found",
        ),
    ]
    for idx, (bad_payload, expected_code) in enumerate(bad_cases, start=10):
        await call_ws(
            hass,
            conn,
            idx,
            "latter/system/command",
            command="add_latter_device",
            payload=bad_payload,
            studio_rev=STUDIO_REV,
        )
        assert conn.errors[-1][1] == expected_code
        conn.errors.clear()

    # 3) Valid one-click Studio adoption dispatches subentries.async_init for SUBENTRY_DEVICE
    recorded_inits: list[tuple[Any, Any, Any]] = []
    orig_init = hass.config_entries.subentries.async_init

    async def _spy_subentry_init(
        handler: Any, *, context: Any = None, data: Any = None
    ) -> Any:
        recorded_inits.append((handler, context, data))
        return await orig_init(handler, context=context, data=data)

    monkeypatch.setattr(hass.config_entries.subentries, "async_init", _spy_subentry_init)
    await call_ws(
        hass,
        conn,
        30,
        "latter/system/command",
        command="add_latter_device",
        payload={
            "esphome_device_id": unbound_dev.id,
            "device_group": "auto",
            "assigned_person": "person.alex",
        },
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert len(recorded_inits) == 1
    assert recorded_inits[0][0] == (entry.entry_id, "device")
    assert recorded_inits[0][2] == {
        "esphome_device_id": unbound_dev.id,
        "device_group": "auto",
        "assigned_person": "person.alex",
    }

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_removing_multiple_devices_preserves_manifests_across_reloads(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Removing bound devices preserves their hardware manifests across entry reloads and sequential re-adoption."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    ensure_area(hass, "Garage", area_id="garage")
    ensure_area(hass, "Office", area_id="office")
    ensure_area(hass, "Bedroom", area_id="bedroom")

    specs = (
        ("garage_desk", "aa:bb:cc:33:00:01", "Garage Desk", "garage", {"stationary": 1, "wearable": 0, "shape": "square", "w": 720, "h": 720}, 0, "wall_panels"),
        ("office_desk", "aa:bb:cc:33:00:02", "Office Desk", "office", {"stationary": 1, "wearable": 0, "shape": "square", "w": 720, "h": 720}, 0, "wall_panels"),
        ("pocket_unit", "aa:bb:cc:33:00:03", "Pocket Unit", "bedroom", {"stationary": 0, "wearable": 0, "shape": "circle", "w": 466, "h": 466}, 1, "pocket_carry"),
        ("wrist_unit", "aa:bb:cc:33:00:04", "Wrist Unit", "bedroom", {"stationary": 0, "wearable": 1, "shape": "rect", "w": 410, "h": 502}, 1, "wearables"),
    )
    conn = make_ws_connection(hass)
    added_sub_ids: list[str] = []
    dev_by_slug: dict[str, str] = {}

    for idx, (slug, mac, title, area_id, hw_kw, batt, _want_grp) in enumerate(specs, start=1):
        dev, _ = make_esphome_device(
            hass,
            slug=slug,
            mac=mac,
            name=title,
            area_id=area_id,
            **hw_kw,
        )
        dev_by_slug[slug] = dev.id
        manifest = {
            "v": 2,
            "battery": batt,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
            **hw_kw,
        }
        fire_latter_rpc(
            hass,
            dev.id,
            f"b00{idx}0001",
            1,
            RPC_DEVICE_HELLO,
            {"boot_id": f"b00{idx}0001", "manifest": manifest},
        )
        await hass.async_block_till_done()
        await call_ws(
            hass,
            conn,
            10 + idx,
            "latter/system/command",
            command="add_latter_device",
            payload={"esphome_device_id": dev.id, "device_group": "auto"},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        await hass.async_block_till_done()
        sub_id = str(conn.results[-1][1]["adopted_subentry_id"])
        added_sub_ids.append(sub_id)
        # Newly bound coordinator must immediately inherit the unbound hello manifest without waiting for a second hello
        c = entry.runtime_data.coordinators[sub_id]
        assert c.hardware_manifest.get("w") == hw_kw["w"]

    # Remove all 4 devices one by one (each removal reloads the Latter config entry)
    for idx, sub_id in enumerate(added_sub_ids, start=1):
        await call_ws(
            hass,
            conn,
            40 + idx,
            "latter/system/command",
            command="remove_device",
            payload={"subentry_id": sub_id},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        await hass.async_block_till_done()

    # All 4 removed devices must retain their exact auto-detected hardware groups (not "handhelds")
    await call_ws(hass, conn, 60, "latter/system/get_state", studio_rev=STUDIO_REV)
    disc_map = {
        d["esphome_device_id"]: d["default_group"]
        for d in conn.results[-1][1]["discovered_latter_devices"]
    }
    for slug, _mac, _title, _area, _hw_kw, _batt, want_grp in specs:
        assert disc_map[dev_by_slug[slug]] == want_grp

    # Adopting one device reloads the entry but must NOT wipe manifests for the remaining 3
    await call_ws(
        hass,
        conn,
        61,
        "latter/system/command",
        command="add_latter_device",
        payload={"esphome_device_id": dev_by_slug["garage_desk"], "device_group": "auto"},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    await hass.async_block_till_done()
    await call_ws(hass, conn, 62, "latter/system/get_state", studio_rev=STUDIO_REV)
    rem_map = {
        d["esphome_device_id"]: d["default_group"]
        for d in conn.results[-1][1]["discovered_latter_devices"]
    }
    assert rem_map[dev_by_slug["office_desk"]] == "wall_panels"
    assert rem_map[dev_by_slug["pocket_unit"]] == "pocket_carry"
    assert rem_map[dev_by_slug["wrist_unit"]] == "wearables"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_unplugged_esphome_device_with_restore_selects_is_offline_and_notifies_listeners(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Unplugged ESPHome nodes with active RestoreEntity `select.*` / `update.*` must report Offline (`D-067`)."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    slug = coord.device_slug

    # Register realistic ESPHome Wi-Fi, IP, Assist RestoreEntity select, and HTTP firmware update entities
    for eid, name, init_st in (
        (f"sensor.{slug}_wi_fi_signal", "Wi-Fi Signal", "-54"),
        (f"sensor.{slug}_ip_address", "IP Address", "192.168.1.42"),
        (f"select.{slug}_assistant", "Assistant", "Home Assistant"),
        (f"update.{slug}_project_firmware", "Firmware", "off"),
    ):
        register_entity(
            hass,
            eid,
            platform="esphome",
            config_entry_id=f"esp_entry_{slug}",
            device_id=coord.esphome_device_id,
            original_name=name,
        )
        hass.states.async_set(eid, init_st)

    listener_hits = 0

    def _on_coord_update() -> None:
        nonlocal listener_hits
        listener_hits += 1

    unsub = coord.async_add_listener(_on_coord_update)
    try:
        st_online = build_studio_state_payload(hass, coord)
        dev_online = next(
            d
            for d in st_online["system_devices"]
            if d["subentry_id"] == coord.subentry_id
        )
        assert dev_online["is_online"] is True
        assert dev_online["status_code"] == "online"

        # Simulate unplugging: ESPHome transport, Wi-Fi, and IP go `unavailable`, while `select.*_assistant`
        # and `update.*_project_firmware` remain populated!
        from tests.helpers import set_esphome_available

        hass.states.async_set(f"sensor.{slug}_wi_fi_signal", "unavailable")
        hass.states.async_set(f"sensor.{slug}_ip_address", "unavailable")
        set_esphome_available(hass, slug, False)
        await hass.async_block_till_done()

        assert listener_hits >= 1
        assert coord.is_device_online() is False
        st_offline = build_studio_state_payload(hass, coord)
        dev_offline = next(
            d
            for d in st_offline["system_devices"]
            if d["subentry_id"] == coord.subentry_id
        )
        assert dev_offline["is_online"] is False
        assert dev_offline["status_code"] == "offline"
        assert dev_offline["status_label"] == "Offline"
        assert all(qa["state"] == "unavailable" for qa in st_offline["quick_actions"])
    finally:
        unsub()

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_device_actions_telemetry_and_dnd_entities(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `device_action` verbs, `device_telemetry` -> Studio `live.telemetry`, and Screen/Screensaver/DND/Dismiss entities."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    wifi_eid = f"sensor.{coord.device_slug}_wi_fi_signal"
    register_entity(
        hass,
        wifi_eid,
        platform="esphome",
        config_entry_id=f"esp_entry_{coord.device_slug}",
        device_id=coord.esphome_device_id,
    )
    hass.states.async_set(wifi_eid, "-46")
    assert coord.radio_connected is True

    conn = make_ws_connection(hass)
    msg_id = 0

    for verb in (
        "deactivate_screensaver",
        "set_profiler_on",
        "set_profiler_off",
        "request_telemetry",
    ):
        msg_id += 1
        await call_ws(
            hass,
            conn,
            msg_id,
            "latter/device/command",
            command="device_action",
            subentry_id=coord.subentry_id,
            payload={"action": verb},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors, f"{verb} failed: {conn.errors}"

    # Retired `log_memory_report` and `system_entity_action` must fail cleanly
    msg_id += 1
    await call_ws(
        hass,
        conn,
        msg_id,
        "latter/device/command",
        command="device_action",
        subentry_id=coord.subentry_id,
        payload={"action": "log_memory_report"},
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][1] == "invalid_format"
    conn.errors.clear()

    msg_id += 1
    await call_ws(
        hass,
        conn,
        msg_id,
        "latter/system/command",
        command="system_entity_action",
        payload={},
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][1] == "unknown_command"
    conn.errors.clear()

    # Dispatch `device_telemetry` RPC and verify Studio `live.telemetry`
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "device_telemetry",
        {
            "link_json": {"state": "active", "tx": 12},
            "int_ram_free_kb": 184,
            "int_ram_min_kb": 140,
            "int_ram_largest_kb": 112,
            "psram_min_kb": 6420,
            "ble_active": True,
            "profiler_on": True,
        },
    )
    msg_id += 1
    await call_ws(
        hass,
        conn,
        msg_id,
        "latter/system/get_state",
        subentry_id=coord.subentry_id,
        studio_rev=STUDIO_REV,
    )
    st_telem = conn.results[-1][1]
    assert st_telem["live"]["telemetry"]["int_ram_free_kb"] == 184
    assert st_telem["live"]["telemetry"]["psram_min_kb"] == 6420
    assert st_telem["live"]["telemetry"]["ble_active"] is True
    assert st_telem["live"]["telemetry"]["profiler_on"] is True
    assert st_telem["config"]["do_not_disturb"] is False

    # Exercise `light.<slug>_screen`, `switch.<slug>_screensaver`, `switch.<slug>_do_not_disturb`, `button.<slug>_dismiss_alert`
    screen_light = find_entity_instance(
        hass, "light", f"light.{coord.device_slug}_screen"
    )
    ss_switch = find_entity_instance(
        hass, "switch", f"switch.{coord.device_slug}_screensaver"
    )
    dnd_switch = find_entity_instance(
        hass, "switch", f"switch.{coord.device_slug}_do_not_disturb"
    )
    dismiss_btn = find_entity_instance(
        hass, "button", f"button.{coord.device_slug}_dismiss_alert"
    )
    assert not any(
        e.entity_id.endswith("_activate_screensaver")
        for e in get_platform_entities(hass, "button")
    )

    await screen_light.async_turn_on(brightness=128)
    assert coord.prefs.display_power_state == 0
    await ss_switch.async_turn_on()
    assert coord.prefs.screensaver_active is True
    await screen_light.async_turn_off()
    assert coord.prefs.display_power_state == 2
    await dnd_switch.async_turn_on()
    assert coord.prefs.do_not_disturb is True
    coord.prefs.alarm_ringing = True
    await dismiss_btn.async_press()
    assert coord.prefs.alarm_ringing is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_save_device_config_group_change_plus_explicit_writes_once(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify switching `device_group` + explicit settings merges into ONE config write & ONE apply pass, with a slim command response."""
    from unittest.mock import patch

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    conn = make_ws_connection(hass)
    orig_rev = coord.prefs.device_config_rev

    orig_update = coord.update_device_config
    orig_apply = coord.async_apply_options
    update_calls = 0
    apply_calls = 0

    def _spy_update(*args: Any, **kwargs: Any) -> None:
        nonlocal update_calls
        update_calls += 1
        orig_update(*args, **kwargs)

    async def _spy_apply(*args: Any, **kwargs: Any) -> None:
        nonlocal apply_calls
        apply_calls += 1
        await orig_apply(*args, **kwargs)

    with (
        patch.object(coord, "update_device_config", side_effect=_spy_update),
        patch.object(coord, "async_apply_options", side_effect=_spy_apply),
    ):
        res = await call_ws(
            hass,
            conn,
            70,
            "latter/device/command",
            command="save_device_config",
            subentry_id=coord.subentry_id,
            payload={
                "config": {
                    "device_group": "wall_panels",
                    "day_brightness": 72,
                },
                "expected_config_rev": orig_rev,
            },
            studio_rev=STUDIO_REV,
        )

    assert not conn.errors
    assert res is not None and res["success"] is True
    assert update_calls == 1
    assert apply_calls == 1
    assert coord.prefs.device_config_rev == orig_rev + 1
    assert coord.device_data.get("day_brightness") == 72
    # Wall & Desk Panels baseline merged alongside explicit override
    assert coord.device_data.get("wake_word_mode") == "always_on"

    # Slim response omits unmutated heavy sections while preserving D-064 revisions & mutated sections
    payload = res["result"]
    assert payload["device_config_rev"] == orig_rev + 1
    assert "system_config_rev" in payload
    assert "system_controls" in payload
    assert "device_photo_previews" in payload
    for omitted in (
        "discovered_ble_devices",
        "system_wallpapers",
        "wallpapers",
        "photo_collections",
        "ble_area_signatures",
        "discovered_latter_devices",
        "ignored_latter_devices",
        "locale_strings",
    ):
        assert omitted not in payload

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_studio_command_validation_normalization_and_memo_invalidation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Studio commands raise on invalid targets and increment system_config_rev without legacy memo layers."""
    import pytest

    from custom_components.latter.const import CONF_WEATHER_ENTITY
    from custom_components.latter.hub_registry import get_system_config_rev
    from custom_components.latter.studio import commands as studio_commands
    from custom_components.latter.studio.commands import async_execute_studio_command
    from custom_components.latter.studio.domains.common import StudioCommandError

    _entry, _sys_obj, coord = await setup_latter_hub(hass)

    with pytest.raises(StudioCommandError) as exc_empty_grp:
        await async_execute_studio_command(
            hass, "delete_device_group", {"group_id": ""}, scope="system"
        )
    assert exc_empty_grp.value.code == "invalid_format"

    with pytest.raises(StudioCommandError) as exc_bad_grp:
        await async_execute_studio_command(
            hass, "delete_device_group", {"group_id": "nonexistent_grp"}, scope="system"
        )
    assert exc_bad_grp.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_bad_tgt:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {"target": "group:does_not_exist", "config": {"day_brightness": 80}},
            scope="system",
        )
    assert exc_bad_tgt.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_bad_area:
        await async_execute_studio_command(
            hass,
            "clear_ble_area_signature",
            {"area_id": "nonexistent_area"},
            scope="system",
        )
    assert exc_bad_area.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_scope:
        await async_execute_studio_command(
            hass,
            "save_device_config",
            {"config": {"bogus_unknown_key": 1}},
            scope="device",
            coordinator=coord,
        )
    assert exc_scope.value.code == "invalid_format"

    with pytest.raises(StudioCommandError) as exc_target:
        await async_execute_studio_command(
            hass,
            "esphome_entity_action",
            {"entity_id": "switch.not_bound_to_device", "action": "turn_on"},
            scope="device",
            coordinator=coord,
        )
    assert exc_target.value.code == "not_allowed"

    # Legacy 4-layer _SharedSystemMemo retired in Phase 6.2; QueryBus is authoritative
    assert not hasattr(studio_commands, "_get_shared_memo")
    rev_before = get_system_config_rev(hass)
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_WEATHER_ENTITY: ""}},
        scope="system",
    )
    assert get_system_config_rev(hass) >= rev_before
