"""Studio Device, Device Groups, Batch Controls, Pinned Copy, Home Hub, and Backup/Reset WS command tests."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr
import probatio as vol
import pytest

from custom_components.latter.config_defaults import DEFAULT_DEVICE_GROUPS
from custom_components.latter.const import (
    CONF_DEVICE_GROUPS,
    CONF_WEATHER_ENTITY,
    RPC_DEVICE_HELLO,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.groups.device_groups import (
    async_apply_group_baseline_to_coordinators,
    get_device_groups,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    get_latter_system,
    get_system_config_lock,
    get_system_config_rev,
)
from custom_components.latter.studio import settings_cleaners
from custom_components.latter.studio.bus import get_command_bus
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains import (
    DEVICE_COMMAND_SCHEMAS,
    common as common_domain,
    devices as devices_domain,
    groups as groups_domain,
)
from custom_components.latter.studio.domains.common import (
    StudioCommandError,
    evaluate_bedtime_if_ready,
)
from custom_components.latter.studio.domains.devices import (
    MAX_PHOTO_POOL_IDS,
    _cmd_device_action,
    _cmd_esphome_entity_action,
    _cmd_save_device_config,
    _cmd_set_device_photo_pool,
    _optional_level,
    _validate_photo_pool_selection,
)
from custom_components.latter.studio.domains.groups import (
    _apply_group_config_updates,
    _apply_group_scope_and_seed,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.wallpapers.models import VIRTUAL_COLLECTION_ALL
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    ensure_area,
    find_entity_instance,
    fire_latter_rpc,
    get_platform_entities,
    get_service_calls,
    register_device,
    register_entity,
    set_esphome_available,
)
from tests.helpers.ha_setup import add_device_subentry, make_studio_ws, register_wifi_sensor


async def test_device_and_group_pure_validators_and_schemas(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify pure device/group command validators, bedtime delegation, schemas, and wall_panels description."""
    wall_panels = next(g for g in DEFAULT_DEVICE_GROUPS if g["id"] == "wall_panels")
    assert (
        wall_panels["description"]
        == "Stationary plugged-in panels with screen sleep off, wake word always on, and no hibernate."
    )

    bedtime_mock = AsyncMock()
    with monkeypatch.context() as mp:
        mp.setattr(
            common_domain,
            "get_latter_system",
            lambda _h: SimpleNamespace(async_evaluate_bedtime_schedules=bedtime_mock),
        )
        await evaluate_bedtime_if_ready(hass)
    bedtime_mock.assert_awaited_once_with()

    for fn in (
        _cmd_save_device_config,
        _cmd_esphome_entity_action,
        _cmd_device_action,
        _cmd_set_device_photo_pool,
    ):
        with pytest.raises(StudioCommandError) as exc_none:
            await fn(hass, None, {}, {}, {})
        assert exc_none.value.code == "not_found"

    assert _optional_level({"level": None}) is None
    assert _optional_level({"level": "42.6"}) == pytest.approx(42.6)
    for bad_lvl in (True, "bad", float("nan"), float("inf")):
        with pytest.raises(StudioCommandError) as exc_lvl:
            _optional_level({"level": bad_lvl})
        assert exc_lvl.value.code == "invalid_format"

    with pytest.raises(StudioCommandError) as exc_pool_type:
        _validate_photo_pool_selection(
            hass,
            {"photo_ids": "not_a_list"},
            target="wallpaper",
            mode="custom",
        )
    assert exc_pool_type.value.code == "invalid_format"

    fake_ids = [f"photo:item_{i:03d}" for i in range(MAX_PHOTO_POOL_IDS + 1)]
    with monkeypatch.context() as mp:
        mp.setattr(
            devices_domain,
            "known_wallpaper_ids",
            lambda _hass=None, include_dynamic=True: set(fake_ids),
        )
        with pytest.raises(StudioCommandError) as exc_pool_max:
            _validate_photo_pool_selection(
                hass,
                {"photo_ids": fake_ids},
                target="wallpaper",
                mode="custom",
            )
    assert exc_pool_max.value.code == "invalid_format"

    assert DEVICE_COMMAND_SCHEMAS["esphome_entity_action"]({"level": 50})["level"] == 50
    for bad_num in (True, float("nan"), float("inf")):
        with pytest.raises(vol.Invalid):
            DEVICE_COMMAND_SCHEMAS["esphome_entity_action"]({"level": bad_num})
    with pytest.raises(vol.Invalid):
        DEVICE_COMMAND_SCHEMAS["save_device_config"]({"expected_config_rev": True})

    with monkeypatch.context() as mp:
        mp.setattr(groups_domain, "clean_device_settings", lambda *_a, **_kw: {})
        assert (
            _apply_group_config_updates(
                {"id": "g", "device_config": {}},
                {"tap_to_wake": "single_tap"},
                {},
            )
            is False
        )


async def test_discovered_devices_adoption_ignore_remove_and_manifest_preservation(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify unbound Latter discovery, ignore/unignore, adoption validation, remove_device, and manifest survival across reloads."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    for area_id, label in (
        ("garage", "Garage"),
        ("office", "Office"),
        ("bedroom", "Bedroom"),
    ):
        ensure_area(hass, label, area_id=area_id)

    unbound_dev, _ = make_esphome_device(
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
    ws = make_studio_ws(hass)
    st = await ws.get_state()
    discovered = st["discovered_latter_devices"]
    assert len(discovered) == 1
    assert discovered[0]["esphome_device_id"] == unbound_dev.id
    assert discovered[0]["node_name"] == "kitchen_panel"
    assert discovered[0]["title"] == "Kitchen Panel"
    assert discovered[0]["model_label"] == "Kitchen Panel Board"
    assert discovered[0]["area_name"] == "Kitchen"
    assert discovered[0]["default_group"] == ""
    assert any(c.domain == "esphome" and c.service == "kitchen_panel_latter_ping" for c in calls)

    # Unbound device answering latter_ping with device_hello notifies Studio and resolves wall_panels
    notified: list[int] = []
    get_domain_data(hass).studio_subscribers.append(lambda: notified.append(1))
    try:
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
        assert notified
    finally:
        get_domain_data(hass).studio_subscribers.pop()
    assert (await ws.get_state())["discovered_latter_devices"][0]["default_group"] == "wall_panels"

    # Ignore / unignore discovered device + validation errors
    st_ignored = await ws.sys_cmd("ignore_discovered_device", {"esphome_device_id": unbound_dev.id})
    assert st_ignored["discovered_latter_devices"] == []
    assert [d["esphome_device_id"] for d in st_ignored["ignored_latter_devices"]] == [unbound_dev.id]
    assert "ignored_discovered_devices" not in st_ignored["system_config"]

    st_unignored = await ws.sys_cmd(
        "unignore_discovered_device",
        {"esphome_device_id": unbound_dev.id},
    )
    assert [d["esphome_device_id"] for d in st_unignored["discovered_latter_devices"]] == [unbound_dev.id]
    assert st_unignored["ignored_latter_devices"] == []

    for cmd, bad_payload, expected_code in (
        (
            "ignore_discovered_device",
            {"esphome_device_id": ""},
            "invalid_format",
        ),
        (
            "ignore_discovered_device",
            {"esphome_device_id": "unknown_dev"},
            "not_found",
        ),
        (
            "unignore_discovered_device",
            {"esphome_device_id": ""},
            "invalid_format",
        ),
        ("add_latter_device", {}, "invalid_format"),
        (
            "add_latter_device",
            {"esphome_device_id": plain_dev.id},
            "not_latter_device",
        ),
        (
            "add_latter_device",
            {"esphome_device_id": coord.esphome_device_id},
            "already_configured",
        ),
        (
            "add_latter_device",
            {
                "esphome_device_id": unbound_dev.id,
                "device_group": "bogus_grp",
            },
            "not_found",
        ),
        (
            "add_latter_device",
            {
                "esphome_device_id": unbound_dev.id,
                "assigned_person": "person.nobody",
            },
            "not_found",
        ),
        ("remove_device", {"subentry_id": "missing_sub"}, "not_found"),
    ):
        assert await ws.sys_cmd_err(cmd, bad_payload) == expected_code

    # Flow abort reason propagation + ignored-list clearing on adoption
    await ws.sys_cmd("ignore_discovered_device", {"esphome_device_id": unbound_dev.id})
    with monkeypatch.context() as mp:
        mp.setattr(
            hass.config_entries.subentries,
            "async_init",
            AsyncMock(
                return_value={
                    "type": "abort",
                    "reason": "already_configured",
                }
            ),
        )
        assert (
            await ws.sys_cmd_err("add_latter_device", {"esphome_device_id": unbound_dev.id})
            == "already_configured"
        )

    recorded_inits: list[tuple[Any, Any, Any]] = []
    orig_init = hass.config_entries.subentries.async_init

    async def _spy_subentry_init(handler: Any, *, context: Any = None, data: Any = None) -> Any:
        recorded_inits.append((handler, context, data))
        return await orig_init(handler, context=context, data=data)

    with monkeypatch.context() as mp:
        mp.setattr(hass.config_entries.subentries, "async_init", _spy_subentry_init)
        adopt_res = await ws.sys_cmd(
            "add_latter_device",
            {
                "esphome_device_id": unbound_dev.id,
                "device_group": "auto",
                "assigned_person": "person.alex",
            },
        )
    assert len(recorded_inits) == 1
    assert recorded_inits[0][0] == (entry.entry_id, "device")
    assert unbound_dev.id not in get_global_config(hass)["ignored_discovered_devices"]
    await ws.sys_cmd(
        "remove_device",
        {"subentry_id": str(adopt_res["adopted_subentry_id"])},
    )

    # remove_device matching WS selected subentry_id deselects cleanly + subscriber prunes stale coordinator handles
    sub_ws = make_studio_ws(hass)
    sub_mid = await sub_ws.subscribe(resources=["system"])
    rm_res = await ws.sys_cmd(
        "remove_device",
        {"subentry_id": "sub_tag"},
        subentry_id="sub_tag",
    )
    assert "sub_tag" not in entry.subentries
    assert rm_res["subentry_id"] != "sub_tag"
    tmp_area = ensure_area(hass, "Temp Zone", area_id="temp_zone")
    ar.async_get(hass).async_delete(tmp_area.id)
    await hass.async_block_till_done()
    sub_ws.conn.subscriptions.pop(sub_mid)()

    # Removing multiple bound devices preserves manifests across sequential reloads and partial re-adoption
    specs = (
        (
            "garage_desk",
            "aa:bb:cc:33:00:01",
            "Garage Desk",
            "garage",
            {
                "stationary": 1,
                "wearable": 0,
                "shape": "square",
                "w": 720,
                "h": 720,
            },
            0,
            "wall_panels",
        ),
        (
            "office_desk",
            "aa:bb:cc:33:00:02",
            "Office Desk",
            "office",
            {
                "stationary": 1,
                "wearable": 0,
                "shape": "square",
                "w": 720,
                "h": 720,
            },
            0,
            "wall_panels",
        ),
        (
            "pocket_unit",
            "aa:bb:cc:33:00:03",
            "Pocket Unit",
            "bedroom",
            {
                "stationary": 0,
                "wearable": 0,
                "shape": "circle",
                "w": 466,
                "h": 466,
            },
            1,
            "pocket_carry",
        ),
        (
            "wrist_unit",
            "aa:bb:cc:33:00:04",
            "Wrist Unit",
            "bedroom",
            {
                "stationary": 0,
                "wearable": 1,
                "shape": "rect",
                "w": 410,
                "h": 502,
            },
            1,
            "wearables",
        ),
    )
    added_sub_ids: list[str] = []
    dev_by_slug: dict[str, str] = {}
    for idx, (slug, mac, title, area_id, hw_kw, batt, _want_grp) in enumerate(specs, start=1):
        dev, _ = make_esphome_device(hass, slug=slug, mac=mac, name=title, area_id=area_id, **hw_kw)
        dev_by_slug[slug] = dev.id
        fire_latter_rpc(
            hass,
            dev.id,
            f"b00{idx}0001",
            1,
            RPC_DEVICE_HELLO,
            {
                "boot_id": f"b00{idx}0001",
                "manifest": {
                    "v": 2,
                    "battery": batt,
                    "core_rev": TEST_CORE_REV,
                    "proto_rev": SUPPORTED_PROTOCOL_REV,
                    **hw_kw,
                },
            },
        )
        await hass.async_block_till_done()
        res_add = await ws.sys_cmd(
            "add_latter_device",
            {
                "esphome_device_id": dev.id,
                "device_group": "auto",
            },
        )
        sub_id = str(res_add["adopted_subentry_id"])
        added_sub_ids.append(sub_id)
        assert entry.runtime_data.coordinators[sub_id].hardware_manifest.get("w") == hw_kw["w"]

    for sub_id in added_sub_ids:
        await ws.sys_cmd("remove_device", {"subentry_id": sub_id})

    disc_map = {
        d["esphome_device_id"]: d["default_group"]
        for d in (await ws.get_state())["discovered_latter_devices"]
    }
    for slug, *_rest, want_grp in specs:
        assert disc_map[dev_by_slug[slug]] == want_grp

    await ws.sys_cmd(
        "add_latter_device",
        {
            "esphome_device_id": dev_by_slug["garage_desk"],
            "device_group": "auto",
        },
    )
    rem_map = {
        d["esphome_device_id"]: d["default_group"]
        for d in (await ws.get_state())["discovered_latter_devices"]
    }
    assert rem_map[dev_by_slug["office_desk"]] == "wall_panels"
    assert rem_map[dev_by_slug["pocket_unit"]] == "pocket_carry"
    assert rem_map[dev_by_slug["wrist_unit"]] == "wearables"
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_offline_restore_selects_device_actions_entity_actions_and_ws_errors(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify D-067 offline RestoreEntity handling, device/entity actions, single-write save, and WS error branches."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    slug = coord.device_slug
    ws = make_studio_ws(hass, coord.subentry_id)

    # 1) Unplugged ESPHome node with populated RestoreEntity select/update reports Offline (D-067)
    wifi_eid = register_wifi_sensor(hass, coord, "-46")
    for eid, name, init_st in (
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
        dev_online = next(
            d
            for d in build_studio_state_payload(hass, coord)["system_devices"]
            if d["subentry_id"] == coord.subentry_id
        )
        assert dev_online["is_online"] is True
        assert dev_online["status_code"] == "online"

        hass.states.async_set(wifi_eid, "unavailable")
        hass.states.async_set(f"sensor.{slug}_ip_address", "unavailable")
        set_esphome_available(hass, slug, False)
        await hass.async_block_till_done()
        assert listener_hits >= 1
        assert coord.transport.is_device_online() is False
        st_offline = build_studio_state_payload(hass, coord)
        dev_offline = next(d for d in st_offline["system_devices"] if d["subentry_id"] == coord.subentry_id)
        assert dev_offline["is_online"] is False
        assert dev_offline["status_code"] == "offline"
        assert dev_offline["status_label"] == "Offline"
        assert all(qa["state"] == "unavailable" for qa in st_offline["quick_actions"])
    finally:
        unsub()
        hass.states.async_set(wifi_eid, "-46")
        set_esphome_available(hass, slug, True)
        await hass.async_block_till_done()

    # 2) device_action verbs, retired verbs/commands, telemetry RPC, and Screen/Screensaver/DND/Dismiss entities
    for verb in (
        "deactivate_screensaver",
        "set_profiler_on",
        "set_profiler_off",
        "request_telemetry",
    ):
        await ws.dev_cmd("device_action", {"action": verb})
    assert await ws.dev_cmd_err("device_action", {"action": "log_memory_report"}) == "invalid_format"
    assert await ws.sys_cmd_err("system_entity_action") == "unknown_command"

    with monkeypatch.context() as mp:
        mp.setattr(
            coord.transport,
            "async_send_device_command",
            AsyncMock(side_effect=HomeAssistantError("Device offline")),
        )
        assert await ws.dev_cmd_err("device_action", {"action": "deactivate_screensaver"}) == "command_failed"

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
    st_telem = await ws.get_state(subentry_id=coord.subentry_id)
    assert st_telem["live"]["telemetry"]["int_ram_free_kb"] == 184
    assert st_telem["live"]["telemetry"]["psram_min_kb"] == 6420
    assert st_telem["live"]["telemetry"]["ble_active"] is True
    assert st_telem["live"]["telemetry"]["profiler_on"] is True
    assert not any(
        e.entity_id.endswith("_activate_screensaver") for e in get_platform_entities(hass, "button")
    )

    screen_light = find_entity_instance(hass, "light", f"light.{slug}_screen")
    ss_switch = find_entity_instance(hass, "switch", f"switch.{slug}_screensaver")
    dnd_switch = find_entity_instance(hass, "switch", f"switch.{slug}_do_not_disturb")
    dismiss_btn = find_entity_instance(hass, "button", f"button.{slug}_dismiss_alert")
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

    # 3) save_device_config: single-write group+explicit merge, slim response, activity_sources, wallpaper lock, & MA refresh
    orig_rev = coord.prefs.device_config_rev
    orig_update = coord.prefs.update_device_config
    orig_apply = coord.prefs.async_apply_options
    update_calls = 0
    apply_calls = 0

    def _spy_update(*a: Any, **kw: Any) -> None:
        nonlocal update_calls
        update_calls += 1
        orig_update(*a, **kw)

    async def _spy_apply(*a: Any, **kw: Any) -> None:
        nonlocal apply_calls
        apply_calls += 1
        await orig_apply(*a, **kw)

    with (
        patch.object(coord.prefs, "update_device_config", side_effect=_spy_update),
        patch.object(coord.prefs, "async_apply_options", side_effect=_spy_apply),
    ):
        slim_res = await ws.dev_cmd(
            "save_device_config",
            {
                "config": {
                    "device_group": "wall_panels",
                    "day_brightness": 72,
                },
                "expected_config_rev": orig_rev,
            },
        )
    assert update_calls == 1
    assert apply_calls == 1
    assert coord.device_data.get("day_brightness") == 72
    assert coord.device_data.get("wake_word_mode") == "always_on"
    assert slim_res["device_config_rev"] == orig_rev + 1
    assert "device_photo_previews" in slim_res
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
        assert omitted not in slim_res

    await ws.dev_cmd("save_device_config", {"config": {"device_group": ""}})
    assert coord.device_group == "custom"
    assert (
        await ws.dev_cmd_err(
            "save_device_config",
            {"config": {"device_group": "no_such_group"}},
        )
        == "not_found"
    )
    await ws.dev_cmd(
        "save_device_config",
        {
            "config": {
                "device_group": "handhelds",
                "alert_volume": 77,
            }
        },
    )
    assert coord.get_device_pref("alert_volume") == 77
    await ws.dev_cmd(
        "save_device_config",
        {"config": {"activity_sources": "timers,alarms"}},
    )
    assert coord.device_data["activity_sources"] == "alarms,timers"

    with monkeypatch.context() as mp:
        mp.setattr(
            settings_cleaners,
            "normalize_activity_sources",
            lambda _r: (_ for _ in ()).throw(ValueError("bad")),
        )
        assert (
            await ws.dev_cmd_err(
                "save_device_config",
                {"config": {"activity_sources": "timers"}},
            )
            == "invalid_format"
        )

    await ws.dev_cmd(
        "set_device_photo_pool",
        {
            "target": "wallpaper",
            "mode": "single",
            "source_id": "preset:ocean_waves",
            "cycle_minutes": 5,
        },
    )
    await ws.dev_cmd("save_device_config", {"config": {"wallpaper_cycle_minutes": 0}})
    assert coord.visuals.configured_wallpaper_source == "preset:ocean_waves"
    assert coord.visuals.wallpaper_cycle_minutes == 0

    ma_refreshes: list[str] = []
    orig_ma = devices_domain.async_refresh_ma_link
    with monkeypatch.context() as mp:
        mp.setattr(
            devices_domain,
            "async_refresh_ma_link",
            lambda h, c: ma_refreshes.append(c.subentry_id) or orig_ma(h, c),
        )
        await ws.dev_cmd(
            "save_device_config",
            {"config": {"ma_player_entity": "media_player.ma_main"}},
        )
    assert ma_refreshes == [coord.subentry_id]
    assert await ws.dev_cmd_err("save_device_config", {"expected_config_rev": True}) == "invalid_format"

    # 4) esphome_entity_action: allowlist, level slider volume_set dispatch, and error translation
    assert (
        await ws.dev_cmd_err(
            "esphome_entity_action",
            {
                "entity_id": "light.not_bound_here",
                "action": "toggle",
            },
        )
        == "not_allowed"
    )
    spk_eid = f"media_player.{slug}_music"
    await ws.dev_cmd(
        "esphome_entity_action",
        {
            "entity_id": spk_eid,
            "action": "set_level",
            "level": "55",
        },
    )

    vol_set_calls: list[dict[str, Any]] = []
    play_pause_calls: list[dict[str, Any]] = []
    hass.services.async_register(
        "media_player",
        "volume_set",
        lambda call: vol_set_calls.append(dict(call.data)),
    )
    hass.services.async_register(
        "media_player",
        "media_play_pause",
        lambda call: play_pause_calls.append(dict(call.data)),
    )
    await ws.dev_cmd("esphome_entity_action", {"entity_id": spk_eid, "level": 75})
    assert vol_set_calls == [
        {
            "entity_id": spk_eid,
            "volume_level": 0.75,
        }
    ]
    assert play_pause_calls == []

    for bad_level in ("not_a_num", "inf", True):
        assert (
            await ws.dev_cmd_err(
                "esphome_entity_action",
                {
                    "entity_id": spk_eid,
                    "action": "set_level",
                    "level": bad_level,
                },
            )
            == "invalid_format"
        )
    for exc, expected_code in (
        (ServiceValidationError("bad option"), "invalid_format"),
        (HomeAssistantError("service failed"), "command_failed"),
    ):
        with monkeypatch.context() as mp:
            mp.setattr(
                devices_domain,
                "async_execute_area_action",
                AsyncMock(side_effect=exc),
            )
            assert (
                await ws.dev_cmd_err(
                    "esphome_entity_action",
                    {"entity_id": spk_eid, "action": "toggle"},
                )
                == expected_code
            )

    # 5) set_device_photo_pool & WS command/backup/reset error paths
    assert (
        await ws.dev_cmd_err(
            "set_device_photo_pool",
            {"target": "wallpaper", "mode": "off"},
            subentry_id="sub_tag",
        )
        == "not_supported"
    )
    for bad_pool, expected_code in (
        ({"target": "invalid", "mode": "off"}, "invalid_format"),
        ({"target": "wallpaper", "mode": "invalid"}, "invalid_format"),
        (
            {
                "target": "wallpaper",
                "mode": "collection",
                "collection_id": "col_none",
            },
            "not_found",
        ),
        (
            {
                "target": "wallpaper",
                "mode": "custom",
                "photo_ids": ["photo:missing"],
            },
            "not_allowed",
        ),
        (
            {
                "target": "wallpaper",
                "mode": "custom",
                "photo_ids": [],
            },
            "invalid_format",
        ),
    ):
        assert await ws.dev_cmd_err("set_device_photo_pool", bad_pool) == expected_code

    for mode_payload, expected_mode, expected_src, expected_col in (
        (
            {
                "target": "screensaver",
                "mode": "single",
                "source_id": "preset:ocean_waves",
            },
            "single",
            "preset:ocean_waves",
            "",
        ),
        (
            {
                "target": "screensaver",
                "mode": "collection",
                "collection_id": VIRTUAL_COLLECTION_ALL,
            },
            "collection",
            "",
            VIRTUAL_COLLECTION_ALL,
        ),
        ({"target": "screensaver", "mode": "off"}, "off", "", ""),
    ):
        await ws.dev_cmd("set_device_photo_pool", mode_payload)
        assert coord.visuals.screensaver_photo_mode == expected_mode
        assert coord.visuals.current_screensaver_photo == expected_src
        if expected_col:
            assert coord.visuals.screensaver_photo_collection == expected_col

    for dev_cmd, dev_sub, payload, expected_code in (
        ("save_device_config", "missing_sub", {}, "not_found"),
        (
            "save_device_config",
            coord.subentry_id,
            {"config": {"bogus_unknown_key": 1}},
            "invalid_format",
        ),
        ("export_device_backup", "missing_sub", {}, "not_found"),
        (
            "import_device_backup",
            coord.subentry_id,
            {"bundle": {"scope": "system"}},
            "invalid_format",
        ),
        (
            "import_device_backup",
            "missing_sub",
            {"bundle": {"scope": "device"}},
            "not_found",
        ),
        ("reset_device", "missing_sub", {}, "not_found"),
        (
            "reset_device",
            coord.subentry_id,
            {
                "device_settings": False,
                "latter_options": False,
            },
            "invalid_format",
        ),
    ):
        assert await ws.dev_cmd_err(dev_cmd, payload, subentry_id=dev_sub) == expected_code

    for sys_cmd_name, payload, expected_code in (
        (
            "import_system_backup",
            {"bundle": {"scope": "device"}},
            "invalid_format",
        ),
        (
            "import_system_backup",
            {"bundle": {"scope": "system", "version": 999}},
            "invalid_format",
        ),
        ("save_device_config", {}, "wrong_scope"),
    ):
        assert await ws.sys_cmd_err(sys_cmd_name, payload) == expected_code

    with monkeypatch.context() as mp:
        mp.setitem(
            get_command_bus(hass)._handlers,
            "clear_internal_logs",
            AsyncMock(side_effect=RuntimeError("boom")),
        )
        assert await ws.sys_cmd_err("clear_internal_logs") == "command_failed"

    with monkeypatch.context() as mp:
        mp.setattr(
            devices_domain,
            "async_reset_device",
            AsyncMock(side_effect=HomeAssistantError("reset backend error")),
        )
        assert (
            await ws.dev_cmd_err(
                "reset_device",
                {
                    "device_settings": True,
                    "latter_options": True,
                },
            )
            == "command_failed"
        )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_device_groups_batch_settings_pinned_copy_and_backup_ws(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise Device Groups lifecycle, builtin reset lock release, concurrent batch & per-device patches, pinned copy, and backup WS."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    ws = make_studio_ws(hass, coord.subentry_id)

    secret_pin = "846291"
    await ws.sys_cmd("set_security_pin", {"pin": secret_pin})
    await ws.sys_cmd(
        "set_security_pin",
        {
            "subentry_id": coord.subentry_id,
            "pin": secret_pin,
        },
    )

    # 1) Group validation errors
    with pytest.raises(StudioCommandError) as exc_ck:
        _apply_group_scope_and_seed(
            {"id": "g", "device_config": {}},
            {
                "source_subentry_id": coord.subentry_id,
                "copy_keys": "not_a_list",
            },
            [coord],
        )
    assert exc_ck.value.code == "invalid_format"

    for cmd_name, bad_payload, expected_code in (
        ("create_device_group", {"name": ""}, "invalid_format"),
        ("create_device_group", {"name": "Online"}, "invalid_format"),
        (
            "create_device_group",
            {
                "name": "Alpha",
                "source_subentry_id": "missing_sub",
            },
            "not_found",
        ),
        (
            "create_device_group",
            {
                "name": "Alpha",
                "source_subentry_id": "sub_tag",
            },
            "not_found",
        ),
        ("delete_device_group", {"group_id": ""}, "invalid_format"),
        (
            "delete_device_group",
            {"group_id": "nonexistent_grp"},
            "not_found",
        ),
        ("delete_device_group", {"group_id": "handhelds"}, "not_allowed"),
        (
            "update_group_baseline",
            {
                "group_id": "missing_group",
                "config": {"alert_volume": 50},
            },
            "not_found",
        ),
        (
            "update_group_baseline",
            {
                "group_id": "handhelds",
                "source_subentry_id": "sub_tag",
            },
            "not_found",
        ),
        (
            "update_group_baseline",
            {
                "group_id": "handhelds",
                "source_subentry_id": coord.subentry_id,
                "copy_keys": ["not_a_real_key"],
            },
            "invalid_format",
        ),
        (
            "update_group_baseline",
            {
                "group_id": "handhelds",
                "config": {"unsupported_key": 1},
            },
            "invalid_format",
        ),
        (
            "update_group_baseline",
            {"group_id": "handhelds"},
            "invalid_format",
        ),
        (
            "apply_batch_device_setting",
            {
                "target": "group:does_not_exist",
                "config": {"day_brightness": 80},
            },
            "not_found",
        ),
        (
            "apply_batch_device_setting",
            {
                "source_subentry_id": "sub_tag",
                "copy_keys": ["alert_volume"],
            },
            "not_found",
        ),
        (
            "apply_batch_device_setting",
            {
                "source_subentry_id": coord.subentry_id,
                "copy_keys": [],
            },
            "invalid_format",
        ),
        (
            "apply_batch_device_setting",
            {
                "target": "all",
                "config": {"bogus_setting": 1},
            },
            "invalid_format",
        ),
        (
            "apply_batch_device_setting",
            {"per_device_patches": {"sub_missing": {"backlight": 50}}},
            "not_found",
        ),
        (
            "clear_ble_area_signature",
            {"area_id": "nonexistent_area"},
            "not_found",
        ),
    ):
        assert await ws.sys_cmd_err(cmd_name, bad_payload) == expected_code

    # 2) Group lifecycle: create -> duplicate reject -> assign -> update_group_baseline -> batch -> save custom -> delete
    await ws.sys_cmd(
        "create_device_group",
        {
            "name": "Guest Suites",
            "description": "Guest displays",
        },
    )
    assert await ws.sys_cmd_err("create_device_group", {"name": "Guest Suites"}) == "already_configured"
    assert (
        await ws.sys_cmd_err(
            "update_group_baseline",
            {
                "group_id": "guest_suites",
                "reset_to_default": True,
            },
        )
        == "not_allowed"
    )

    await ws.dev_cmd(
        "save_device_config",
        {"config": {"device_group": "guest_suites"}},
    )
    assert coord.device_group == "guest_suites"
    await ws.sys_cmd(
        "update_group_baseline",
        {
            "group_id": "guest_suites",
            "source_subentry_id": coord.subentry_id,
        },
    )
    await ws.sys_cmd(
        "update_group_baseline",
        {
            "group_id": "guest_suites",
            "source_subentry_id": coord.subentry_id,
            "copy_keys": ["tap_to_wake"],
        },
    )
    baseline_state = await ws.sys_cmd(
        "update_group_baseline",
        {
            "group_id": "guest_suites",
            "config": {
                "docked_screen_timeout": "2_min",
                "wake_word_mode": "always_on",
            },
        },
    )
    assert coord.get_device_pref("docked_screen_timeout") == "2_min"
    assert coord.get_device_pref("wake_word_mode") == "always_on"
    # screensaver_mode is Display-scoped (group_tier="display"), so toggling it per-Device
    # never detaches from a Power & Wake group (include_display=False).
    await ws.dev_cmd("save_device_config", {"config": {"screensaver_mode": "always"}})
    assert coord.get_device_pref("screensaver_mode") == "always"
    assert coord.device_group == "guest_suites"
    dev_prefs = next(d for d in baseline_state["system_devices"] if d["subentry_id"] == coord.subentry_id)[
        "prefs"
    ]
    for op_key in (
        "ble_beacon_enabled",
        "ble_auto_switch",
        "sync_device_area",
        "area_handoff",
        "alert_volume",
        "auto_brightness_mode",
        "bedtime_schedule",
        "tools_items",
        "games_items",
        "do_not_disturb",
    ):
        assert op_key in dev_prefs

    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "group:guest_suites",
            "config": {
                "area_categories": "light,scene,pinned",
                "tools_items": "flashlight,calculator,dice",
                "games_items": "blocks,bricks",
                "pinned_items": [
                    {
                        "kind": "route",
                        "target": "weather:moon",
                        "label": "Moon",
                        "badge_style": "inverted",
                        "accent": "gold",
                        "page": 0,
                        "col": 1,
                        "row": 0,
                        "col_span": 2,
                    }
                ],
                "pinned_page_titles": {"0": "Nightstand"},
                "alert_volume": 40,
                "area_handoff": True,
            },
        },
    )
    assert coord.cfg.tools_items_csv == "flashlight,calculator,dice"
    assert coord.cfg.games_items_csv == "blocks,bricks"
    assert coord.device_group == "guest_suites"
    assert coord.get_device_pref("alert_volume") == 40
    assert coord.get_opt("area_handoff") is True
    assert coord.cfg.pinned_items[0]["badge_style"] == "inverted"
    assert coord.cfg.pinned_items[0]["accent"] == "gold"
    assert coord.cfg.pinned_items[0]["col_span"] == 2
    assert coord.cfg.pinned_page_titles == {"0": "Nightstand"}

    # Enforced Power & Wake key detaches to custom; Save Custom Group captures shortcut styling without operational keys
    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "group:guest_suites",
            "config": {"tap_to_wake": "double_tap"},
        },
    )
    assert coord.device_group == "custom"

    saved_grp_state = await ws.sys_cmd(
        "create_device_group",
        {
            "name": "VIP Suites",
            "description": "Saved from custom",
            "source_subentry_id": coord.subentry_id,
            "include_interface": True,
            "assign_source": True,
        },
    )
    assert coord.device_group == "vip_suites"
    vip_grp = next(g for g in saved_grp_state["device_groups"] if g["id"] == "vip_suites")
    assert vip_grp["device_config"]["tap_to_wake"] == "double_tap"
    assert "alert_volume" not in vip_grp["device_config"]
    assert vip_grp["device_config"]["pinned_items"][0]["col_span"] == 2

    await ws.sys_cmd("delete_device_group", {"group_id": "vip_suites"})
    assert coord.device_group == "custom"
    await ws.sys_cmd("delete_device_group", {"group_id": "guest_suites"})

    # 3) System & Device Backup Export/Import + Reset via WS (never leaking secret PIN)
    sys_bundle = (await ws.sys_cmd("export_system_backup"))["bundle"]
    assert sys_bundle["scope"] == "system"
    assert secret_pin not in json.dumps(sys_bundle)
    assert {"photo_collections", "photo_metadata"} <= set(sys_bundle)
    await ws.sys_cmd("import_system_backup", {"bundle": sys_bundle})

    dev_bundle = (await ws.dev_cmd("export_device_backup"))["bundle"]
    assert dev_bundle["device"]["device_config"]["pinned_page_titles"] == {"0": "Nightstand"}
    await ws.dev_cmd("import_device_backup", {"bundle": dev_bundle})
    assert coord.cfg.pinned_items[0]["accent"] == "gold"

    # 4) Built-in group reset_to_default releases system_config_lock before awaiting coordinators;
    #    assigning to wall_panels (include_display=False) preserves screensaver_mode, and toggling
    #    screensaver_mode per-Device never detaches from wall_panels to custom.
    await ws.dev_cmd("save_device_config", {"config": {"device_group": "wall_panels"}})
    assert coord.get_device_pref("wake_word_mode") == "always_on"
    assert coord.get_device_pref("screensaver_mode") == "always"
    assert coord.get_device_pref("glass_style") == "auto"
    await ws.dev_cmd("save_device_config", {"config": {"screensaver_mode": "never"}})
    assert coord.get_device_pref("screensaver_mode") == "never"
    assert coord.device_group == "wall_panels"
    await ws.sys_cmd(
        "update_group_baseline",
        {
            "group_id": "wall_panels",
            "include_display": True,
            "config": {
                "wake_word_mode": "docked_only",
                "screensaver_mode": "always",
                "glass_style": "dark",
            },
        },
    )
    assert coord.get_device_pref("wake_word_mode") == "docked_only"
    assert coord.get_device_pref("screensaver_mode") == "always"
    assert coord.get_device_pref("glass_style") == "dark"

    lock_states: list[bool] = []

    async def _spy_apply_baseline(*a: Any, **kw: Any) -> Any:
        lock_states.append(get_system_config_lock(hass).locked())
        return await async_apply_group_baseline_to_coordinators(*a, **kw)

    with patch.object(
        groups_domain,
        "async_apply_group_baseline_to_coordinators",
        side_effect=_spy_apply_baseline,
    ):
        await ws.sys_cmd(
            "update_group_baseline",
            {
                "group_id": "wall_panels",
                "reset_to_default": True,
            },
        )
    assert lock_states == [False]
    assert coord.get_device_pref("wake_word_mode") == "always_on"
    assert coord.get_device_pref("screensaver_mode") == "always"
    assert coord.device_group == "wall_panels"

    # 5) Second stationary display: concurrent batch apply, source copy, target filters, wallpaper mode inference, per_device_patches, & copy_pinned_from_device
    sub_a_id = coord.subentry_id
    _esp_b, _ = await add_device_subentry(
        hass,
        entry,
        slug="desk_two",
        mac="aa:bb:cc:dd:ee:22",
        name="Desk Two",
        area_id="kitchen",
        stationary=1,
    )
    live_sys = get_latter_system(hass)
    assert live_sys is not None
    coord_a = live_sys.coordinators[sub_a_id]
    coord_b = live_sys.coordinators["sub_desk_two"]
    tag_coord = live_sys.coordinators["sub_tag"]

    both_started = asyncio.Event()
    in_flight = 0
    orig_apply1, orig_apply2 = coord_a.prefs.async_apply_options, coord_b.prefs.async_apply_options

    async def _barrier_apply(orig: Any) -> Any:
        nonlocal in_flight
        in_flight += 1
        if in_flight >= 2:
            both_started.set()
        await asyncio.wait_for(both_started.wait(), timeout=2.0)
        return await orig()

    with (
        patch.object(
            coord_a.prefs,
            "async_apply_options",
            new=lambda: _barrier_apply(orig_apply1),
        ),
        patch.object(
            coord_b.prefs,
            "async_apply_options",
            new=lambda: _barrier_apply(orig_apply2),
        ),
    ):
        await ws.sys_cmd(
            "apply_batch_device_setting",
            {
                "target": "all",
                "config": {"manual_brightness": 47},
            },
        )
    assert in_flight == 2
    assert coord_a.device_data.get("manual_brightness") == 47
    assert coord_b.device_data.get("manual_brightness") == 47

    # Source copy, target="online", roaming-only skip on stationary, and wallpaper/screensaver mode inference
    await ws.dev_cmd(
        "set_device_photo_pool",
        {
            "target": "wallpaper",
            "mode": "single",
            "source_id": "preset:ocean_waves",
        },
    )
    await ws.dev_cmd("save_device_config", {"config": {"alert_volume": 66}})
    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "stationary",
            "source_subentry_id": coord_a.subentry_id,
            "copy_keys": ["alert_volume", "wallpaper_source"],
        },
    )
    assert coord_b.get_device_pref("alert_volume") == 66
    assert coord_b.visuals.wallpaper_mode == "single"
    assert coord_b.visuals.current_wallpaper == "preset:ocean_waves"
    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "online",
            "config": {"alert_volume": 55},
        },
    )
    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "stationary",
            "config": {"sync_device_area": True},
        },
    )
    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "all",
            "config": {"wallpaper_source": ""},
        },
    )
    assert coord_a.visuals.wallpaper_mode == "off"
    await ws.sys_cmd(
        "apply_batch_device_setting",
        {
            "target": "all",
            "config": {
                "wallpaper_collection": VIRTUAL_COLLECTION_ALL,
                "screensaver_photo_collection": VIRTUAL_COLLECTION_ALL,
            },
        },
    )
    assert coord_a.visuals.wallpaper_mode == "collection"
    assert coord_a.visuals.screensaver_photo_mode == "collection"

    # per_device_patches with expected_device_revs conflict & success
    assert (
        await ws.sys_cmd_err(
            "apply_batch_device_setting",
            {
                "per_device_patches": {
                    coord_a.subentry_id: {"tools_items": "stopwatch"},
                    coord_b.subentry_id: {"tools_items": "stopwatch,calculator"},
                },
                "expected_device_revs": {coord_b.subentry_id: 99999},
            },
        )
        == "conflict"
    )
    assert coord_a.device_data.get("tools_items") != "stopwatch"

    await async_execute_studio_command(
        hass,
        "apply_batch_device_setting",
        {
            "target": "all",
            "config": {"alert_volume": 61},
            "per_device_patches": {
                coord_a.subentry_id: {"tools_items": "stopwatch"},
                coord_b.subentry_id: {"tools_items": "stopwatch,calculator"},
            },
            "expected_device_revs": {
                coord_a.subentry_id: coord_a.prefs.device_config_rev,
                coord_b.subentry_id: coord_b.prefs.device_config_rev,
            },
            "expected_config_rev": get_system_config_rev(hass),
        },
        scope="system",
    )
    assert coord_a.device_data["alert_volume"] == 61
    assert coord_b.device_data["alert_volume"] == 61
    assert coord_a.device_data["tools_items"] == "stopwatch"
    assert coord_b.device_data["tools_items"] == "stopwatch,calculator"

    # Custom #RRGGBB shortcut accents + copy_pinned_from_device validation & deep copy
    await ws.dev_cmd(
        "save_device_config",
        {
            "config": {
                "pinned_items": [
                    {
                        "kind": "route",
                        "target": "weather:moon",
                        "label": "Sky Blue",
                        "badge_style": "inverted",
                        "accent": "#38bdf8",
                        "page": 0,
                        "col": 0,
                        "row": 0,
                    },
                    {
                        "kind": "page",
                        "target": "1",
                        "label": "Next",
                        "accent": "#ff5500",
                        "page": 0,
                        "col": 1,
                        "row": 0,
                    },
                ],
                "pinned_page_titles": {"0": "Main", "1": "More"},
            }
        },
        subentry_id=coord_a.subentry_id,
    )
    assert coord_a.cfg.pinned_items[0]["accent"] == "#38BDF8"
    assert coord_a.cfg.pinned_items[1]["accent"] == "#FF5500"

    for target_sub, copy_payload, expected_err in (
        (coord_b.subentry_id, {"source_subentry_id": ""}, "invalid_target"),
        (
            coord_b.subentry_id,
            {"source_subentry_id": coord_b.subentry_id},
            "invalid_target",
        ),
        (
            coord_b.subentry_id,
            {"source_subentry_id": "unknown_sub"},
            "invalid_target",
        ),
        (
            coord_b.subentry_id,
            {"source_subentry_id": tag_coord.subentry_id},
            "invalid_target",
        ),
        (
            tag_coord.subentry_id,
            {"source_subentry_id": coord_a.subentry_id},
            "not_supported",
        ),
        (
            coord_b.subentry_id,
            {
                "source_subentry_id": coord_a.subentry_id,
                "expected_config_rev": coord_b.prefs.device_config_rev + 99,
            },
            "conflict",
        ),
    ):
        assert (
            await ws.dev_cmd_err(
                "copy_pinned_from_device",
                copy_payload,
                subentry_id=target_sub,
            )
            == expected_err
        )

    prev_dst_rev = coord_b.prefs.device_config_rev
    res_copy = await ws.dev_cmd(
        "copy_pinned_from_device",
        {
            "source_subentry_id": coord_a.subentry_id,
            "expected_config_rev": prev_dst_rev,
        },
        subentry_id=coord_b.subentry_id,
    )
    assert res_copy["device_config_rev"] == prev_dst_rev + 1
    assert coord_b.cfg.pinned_items == coord_a.cfg.pinned_items
    assert coord_b.cfg.pinned_items is not coord_a.cfg.pinned_items
    assert coord_b.cfg.pinned_page_titles == {"0": "Main", "1": "More"}

    await ws.dev_cmd(
        "reset_device",
        {
            "device_settings": True,
            "latter_options": True,
        },
        subentry_id=coord_a.subentry_id,
    )

    rev_before = get_system_config_rev(hass)
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_WEATHER_ENTITY: ""}},
        scope="system",
    )
    assert get_system_config_rev(hass) >= rev_before
    assert await hass.config_entries.async_unload(entry.entry_id) is True

    # 6) Reload normalization of stored custom group + builtin groups without legacy preset_version shims
    global_cfg = get_global_config(hass)
    global_cfg[CONF_DEVICE_GROUPS] = [
        {
            "id": "nightstands",
            "name": "Nightstands",
            "builtin": False,
            "include_interface": True,
            "device_config": {
                "wake_word_mode": "disabled",
                "dock_items": [
                    {
                        "kind": "route",
                        "target": "app:music",
                        "action": "",
                        "label": "",
                        "icon": "",
                        "confirm": False,
                    }
                ],
                "pinned_items": [
                    {
                        "kind": "route",
                        "target": "weather:moon",
                        "action": "",
                        "label": "Moon",
                        "icon": "",
                        "confirm": False,
                    }
                ],
            },
        }
    ]
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    assert "builtin_group_preset_version" not in global_cfg
    reloaded_groups = {g["id"]: g for g in get_device_groups(hass)}
    assert all("preset_version" not in grp for grp in reloaded_groups.values())
    assert reloaded_groups["handhelds"]["device_config"]["wake_word_mode"] == "docked_only"
    assert reloaded_groups["wearables"]["device_config"]["tap_to_wake"] == "double_tap"
    assert "day_brightness" not in reloaded_groups["handhelds"]["device_config"]
    assert reloaded_groups["nightstands"]["device_config"]["dock_items"][0]["badge_style"] == ""
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_multi_entity_home_hub_settings_and_strict_garage_cover_filtering(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify D-059 multi-entity Home Hub lists, domain validation, and strict garage-only cover catalog filtering."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    for eid, st_val, attrs in (
        (
            "cover.main_garage",
            "closed",
            {
                "device_class": "garage",
                "friendly_name": "Main Garage",
            },
        ),
        (
            "cover.workshop_bay_garage",
            "open",
            {"friendly_name": "Workshop Garage Door"},
        ),
        (
            "cover.living_blinds",
            "open",
            {
                "device_class": "blind",
                "friendly_name": "Living Blinds",
            },
        ),
        (
            "cover.bedroom_curtains",
            "closed",
            {
                "device_class": "curtain",
                "friendly_name": "Bedroom Curtains",
            },
        ),
        (
            "cover.driveway_gate",
            "closed",
            {
                "device_class": "gate",
                "friendly_name": "Driveway Gate",
            },
        ),
        (
            "cover.untyped_shades",
            "closed",
            {"friendly_name": "Office Shades"},
        ),
        (
            "climate.downstairs",
            "heat",
            {
                "friendly_name": "Downstairs",
                "temperature": 70,
            },
        ),
        (
            "climate.upstairs",
            "cool",
            {
                "friendly_name": "Upstairs",
                "temperature": 74,
            },
        ),
    ):
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    ws = make_studio_ws(hass)
    st = await ws.get_state()
    assert [item["id"] for item in st["catalog"]["garages"]] == [
        "cover.main_garage",
        "cover.workshop_bay_garage",
    ]
    clim_meta = {item["id"]: item for item in st["catalog"]["climates"]}
    assert "state_label" not in clim_meta["climate.downstairs"]
    assert "state_tone" not in clim_meta["climate.downstairs"]

    saved = await ws.sys_cmd(
        "save_system_config",
        {
            "config": {
                "thermostat_entities": ["climate.downstairs", "climate.upstairs"],
                "lock_entities": ["lock.front_door", "lock.back_door"],
                "garage_entities": ["cover.main_garage", "cover.workshop_bay_garage"],
                "vacuum_entities": ["vacuum.main_floor", "vacuum.upstairs"],
            }
        },
    )
    sc = saved["system_config"]
    assert (
        sc["thermostat_entities"]
        == coord.cfg.thermostat_entities
        == ["climate.downstairs", "climate.upstairs"]
    )
    assert sc["lock_entities"] == ["lock.front_door", "lock.back_door"]
    assert sc["garage_entities"] == ["cover.main_garage", "cover.workshop_bay_garage"]
    assert sc["vacuum_entities"] == ["vacuum.main_floor", "vacuum.upstairs"]

    assert (
        await ws.sys_cmd_err(
            "save_system_config",
            {"config": {"thermostat_entities": ["light.kitchen"]}},
        )
        == "invalid_format"
    )
    assert await hass.config_entries.async_unload(entry.entry_id) is True
