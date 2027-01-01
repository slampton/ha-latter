"""Integration tests for setup, unload, device removal guards, platforms, repairs, and backup hooks."""

from __future__ import annotations

import asyncio
from typing import Any
import unittest

from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY
from homeassistant.const import EntityCategory
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.entity import _entity_class_requires_readd
from homeassistant.setup import async_setup_component
import pytest

from custom_components.latter import (
    PING_ACTION,
    async_ping_bound_devices,
    async_remove_config_entry_device,
    async_setup,
)
from custom_components.latter.audit_log import get_audit_store
from custom_components.latter.backup import async_post_backup, async_pre_backup
from custom_components.latter.binary_sensor import LatterAreaOccupancyBinarySensor
from custom_components.latter.cameras.stream_hub import _CameraIngest, get_camera_stream_hub
from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SITE_ID,
    DOMAIN,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator import DeviceConfigSnapshot
from custom_components.latter.coordinator.hello_manifest import (
    apply_device_health_update,
    sync_outdated_firmware_issue,
)
from custom_components.latter.device_tracker import LatterBleDeviceTracker
from custom_components.latter.hub_registry import (
    get_domain_data,
    notify_studio_subscribers,
    prune_own_area_writes,
    register_studio_subscriber,
)
from custom_components.latter.media.state_payload import build_active_media_payload
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
from custom_components.latter.repairs import (
    LinkMaPlayerRepairFlow,
    async_audit_coordinator_health,
    async_create_fix_flow,
)
from custom_components.latter.repairs_keys import (
    ISSUE_CRASHED,
    device_health_issue_id,
    missing_mapped_entity_issue_id,
    outdated_firmware_issue_id,
)
from custom_components.latter.sensor import (
    LatterAreaOccupantsSensor,
    LatterCurrentAreaSensor,
    LatterPersonCurrentAreaSensor,
    LatterPersonCurrentFloorSensor,
    format_bounded_occupant_names,
)
from custom_components.latter.studio.bus import (
    LocalSiteBackend,
    get_command_bus,
    get_query_bus,
    get_site_backend,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.system_hub import LatterSystemHub
from tests.helpers import TEST_CORE_REV
from tests.helpers.ha_setup import (
    add_mock_entry,
    ensure_area,
    ensure_floor,
    flush_debouncers,
    get_extra_js_urls,
    get_platform_entities,
    get_registered_panels,
    get_static_paths,
    make_subentry_dict,
    prepare_latter_dependencies,
    register_entity,
)


def _panel_attr(panel: Any, attr: str) -> Any:
    if isinstance(panel, dict):
        return panel.get(attr)
    return getattr(panel, attr, None)


async def test_setup_platforms_occupants_cap_and_clean_unload(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise full hub + device + ble_tag setup, dynamic Area entities, <255-char cap, and teardown."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    assert "sub_tag" in sys_obj.coordinators
    assert get_domain_data(hass).registered_panel_url is not None
    panels = get_registered_panels(hass)
    assert "latter" in panels
    assert _panel_attr(panels["latter"], "config_panel_domain") == DOMAIN
    static_paths = get_static_paths(hass)
    assert static_paths
    assert all(sp.cache_headers is True for sp in static_paths)
    assert len(get_extra_js_urls(hass)) == 1

    # Verify all entity platforms populated states and enforce _attr_has_entity_name = True
    dev_info = coord.get_device_info()
    assert dev_info.manufacturer == "Latter"
    assert dev_info.via_device_id == coord.esphome_device_id
    for p_name in (
        "sensor",
        "binary_sensor",
        "device_tracker",
        "select",
        "number",
        "button",
        "switch",
        "light",
    ):
        entities = get_platform_entities(hass, p_name)
        assert entities, f"Expected entities for {p_name}"
        for ent in entities:
            assert ent.has_entity_name is True
            assert ent.translation_key
            assert _entity_class_requires_readd(type(ent)) is False
            ent.async_entity_id_changed(ent.entity_id or f"{p_name}.old_entity")
            _ = ent.device_info
            ent.async_write_ha_state()

    # BLE distance sensors are disabled by default & diagnostic; screen light and config controls use CONFIG
    ent_reg = er.async_get(hass)
    ble_dist_entry = ent_reg.async_get("sensor.pocket_assistant_ble_distance")
    assert ble_dist_entry is not None
    assert ble_dist_entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION
    assert ble_dist_entry.entity_category == EntityCategory.DIAGNOSTIC
    for cfg_eid in (
        "light.pocket_assistant_screen",
        "switch.pocket_assistant_bedtime_mode",
        "switch.pocket_assistant_do_not_disturb",
        "switch.pocket_assistant_screensaver",
        "select.pocket_assistant_device_group",
        "select.pocket_assistant_glass_style",
        "select.pocket_assistant_wake_word_mode",
        "number.pocket_assistant_alert_volume",
        "button.pocket_assistant_find_my_device",
    ):
        cfg_ent = ent_reg.async_get(cfg_eid)
        assert cfg_ent is not None, f"Missing expected entity {cfg_eid}"
        assert cfg_ent.entity_category == EntityCategory.CONFIG, cfg_eid
    dismiss_ent = ent_reg.async_get("button.pocket_assistant_dismiss_alert")
    assert dismiss_ent is not None
    assert dismiss_ent.entity_category is None

    # Dynamic Area Registry create / update / remove syncs both sensor & binary_sensor
    area_reg = ar.async_get(hass)
    ensure_floor(hass, "Floor 1", floor_id="floor_1")
    ensure_area(hass, "Office", area_id="office", floor_id="floor_1")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.latter_system_office_occupants") is not None or any(
        e.entity_id == "sensor.latter_system_office_occupants"
        for e in get_platform_entities(hass, "sensor")
    )
    assert hass.states.get("binary_sensor.latter_system_office_occupancy") is not None or any(
        e.entity_id == "binary_sensor.latter_system_office_occupancy"
        for e in get_platform_entities(hass, "binary_sensor")
    )
    area_reg.async_update("office", name="Home Office")
    area_reg.async_delete("office")
    await hass.async_block_till_done()
    assert ent_reg.async_get("sensor.latter_system_office_occupants") is None
    assert ent_reg.async_get("binary_sensor.latter_system_office_occupancy") is None

    # Verify <255-char native_value cap on LatterAreaOccupantsSensor while full list stays in occupant_names
    long_names = [f"Occupant Person With Very Long Display Name {idx:02d}" for idx in range(30)]
    bounded = format_bounded_occupant_names(long_names)
    assert len(bounded) < 255
    assert "(+" in bounded
    single_huge = format_bounded_occupant_names(["X" * 400])
    assert len(single_huge) < 255

    occ_sensor = LatterAreaOccupantsSensor(hass, "living_room", "Living Room")
    occ_sensor._cached_occ = {
        "is_occupied": True,
        "occupant_names": long_names,
        "persons": ["person.alex"],
        "occupied_by": ["pocket_assistant"],
    }
    assert len(occ_sensor.native_value) < 255
    assert occ_sensor.extra_state_attributes["occupant_names"] == long_names
    assert occ_sensor.translation_key == "area_occupants"

    # Backup hooks flush cleanly
    await async_pre_backup(hass)
    await async_post_backup(hass)

    # Seed a live camera ingest background task and verify unload cancels it cleanly
    cam_hub = get_camera_stream_hub(hass)
    dummy_task = hass.async_create_task(asyncio.sleep(60), name="live_cam_dummy")
    cam_hub._ingests["camera.front_door"] = _CameraIngest(
        entity_id="camera.front_door", _task=dummy_task
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    await hass.async_block_till_done()
    assert dummy_task.cancelled() or dummy_task.done()
    domain_data = get_domain_data(hass)
    assert domain_data.registered_panel_url is None
    assert domain_data.system_hub is None
    assert domain_data.own_area_writes == {}
    assert domain_data.bound_esphome_ids_cache is None
    assert "latter" not in get_registered_panels(hass)
    # Keep latter-icons.js registered across config-entry reloads; remove only when the entry is deleted.
    assert len(get_extra_js_urls(hass)) == 1

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert len(get_extra_js_urls(hass)) == 0


async def test_device_removal_guards_and_update_listener(
    hass: Any, setup_latter_hub: Any, monkeypatch: Any
) -> None:
    """Verify active subentries & System service device cannot be removed, while orphans can."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    dev_reg = dr.async_get(hass)

    reloaded_entries: list[str] = []
    orig_schedule_reload = hass.config_entries.async_schedule_reload

    def _spy_reload(entry_id: str) -> None:
        reloaded_entries.append(entry_id)
        orig_schedule_reload(entry_id)

    monkeypatch.setattr(hass.config_entries, "async_schedule_reload", _spy_reload)

    sys_dev = next(
        (
            d
            for d in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
            if (DOMAIN, "system") in d.identifiers
        ),
        None,
    )
    assert sys_dev is not None
    assert await async_remove_config_entry_device(hass, entry, sys_dev) is False

    active_idents = coord.get_device_info().identifiers
    assert isinstance(active_idents, set)
    active_latter_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=active_idents,
        name="Pocket Assistant",
    )
    assert await async_remove_config_entry_device(hass, entry, active_latter_dev) is False

    orphan_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "ff:ff:ff:ff:ff:99")},
        name="Retired Display",
    )
    assert await async_remove_config_entry_device(hass, entry, orphan_dev) is True

    # In-place option update via _async_update_listener
    ensure_area(hass, "Kitchen", area_id="kitchen")
    sub = entry.subentries["sub_pocket"]
    new_data = dict(sub.data)
    new_data[CONF_DEFAULT_AREA] = "kitchen"
    hass.config_entries.async_update_subentry(entry, sub, data=new_data)
    hass.config_entries.async_update_entry(entry, options={"updated": True})
    await hass.async_block_till_done()
    assert coord.get_opt(CONF_DEFAULT_AREA) == "kitchen"

    # Structural change (slug change) schedules reload
    structural = dict(new_data)
    structural[CONF_DEVICE_SLUG] = "renamed_pocket"
    hass.config_entries.async_update_subentry(entry, entry.subentries["sub_pocket"], data=structural)
    await hass.async_block_till_done()
    assert entry.entry_id in reloaded_entries

    # Removing a subentry detaches incrementally without reloading the System hub and deletes its Repair issues
    reloaded_entries.clear()
    hass.config_entries.async_remove_subentry(entry, "sub_pocket")
    await hass.async_block_till_done()
    assert entry.entry_id not in reloaded_entries
    assert "sub_pocket" not in entry.runtime_data.coordinators
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_repairs_audit_and_fix_flow(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise health repair audits and LinkMaPlayerRepairFlow / ConfirmRepairFlow."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        extra_device_data={"default_speaker": "media_player.missing_ghost_speaker"},
    )
    warnings = async_audit_coordinator_health(hass, coord)
    assert any(w["code"] == "missing_entity" for w in warnings)

    # Register a Music Assistant player entity and run LinkMaPlayerRepairFlow
    ma_entry = add_mock_entry(
        hass, entry_id="ma_entry_1", domain="music_assistant", title="Music Assistant"
    )
    register_entity(
        hass,
        "media_player.ma_pocket",
        platform="music_assistant",
        config_entry=ma_entry,
        original_name="MA Pocket",
    )
    hass.states.async_set("media_player.ma_pocket", "idle", {"friendly_name": "MA Pocket"})

    flow = await async_create_fix_flow(hass, "link_ma_player_sub_pocket", None)
    assert isinstance(flow, LinkMaPlayerRepairFlow)
    flow.hass = hass
    form_res = await flow.async_step_init()
    assert form_res["type"] == "form"

    bad_res = await flow.async_step_pick({"ma_player_entity": "media_player.not_ma"})
    assert bad_res["errors"]["ma_player_entity"] == "invalid_ma_player"

    ok_res = await flow.async_step_pick({"ma_player_entity": "media_player.ma_pocket"})
    assert ok_res["type"] == "create_entry"

    # Generic confirm repair flow
    confirm = await async_create_fix_flow(hass, "ble_no_proxies", None)
    confirm.hass = hass
    confirm.handler = DOMAIN
    confirm.context = {"issue_id": "ble_no_proxies"}
    assert (await confirm.async_step_init())["type"] == "form"
    assert (await confirm.async_step_confirm({}))["type"] == "create_entry"
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_discovery_scan_when_unconfigured(
    hass: Any, make_esphome_device: Any
) -> None:
    """Verify async_setup proposes discovery flow for unconfigured Latter ESPHome devices and aborts stale flows."""
    await prepare_latter_dependencies(hass)

    # Create a temporary ESPHome device to start a real discovery flow, then remove the device so it becomes stale
    stale_dev, _ = make_esphome_device(
        hass, slug="retired_panel", mac="ff:ff:ff:00:00:00", name="Retired Panel", stationary=1
    )
    stale_flow = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={CONF_ESPHOME_DEVICE_ID: stale_dev.id},
    )
    stale_flow_id = stale_flow["flow_id"]
    dr.async_get(hass).async_remove_device(stale_dev.id)

    _dev, mac = make_esphome_device(
        hass, slug="desk_panel", mac="aa:bb:cc:11:22:33", name="Desk Panel", stationary=1
    )
    assert await async_setup(hass, {}) is True
    await hass.async_block_till_done()

    in_progress = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    active_ids = {f["flow_id"] for f in in_progress}
    assert stale_flow_id not in active_ids
    expected_uid = f"latter_{dr.format_mac(mac)}"
    assert any(f.get("context", {}).get("unique_id") == expected_uid for f in in_progress)


async def test_esphome_device_and_entity_rename_sync_and_heal(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Renaming a bound ESPHome device & its entities syncs title, subentry, child device, speaker & Studio payload."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord.device_title == "Pocket Assistant"
    assert coord.get_opt(CONF_DEFAULT_SPEAKER) == "media_player.pocket_assistant_music"

    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    esp_dev_id = coord.esphome_device_id
    assert esp_dev_id is not None
    dev_info = coord.get_device_info()
    assert isinstance(dev_info.identifiers, set)
    assert isinstance(dev_info.name, str)
    latter_dev_before = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=dev_info.identifiers,
        name=dev_info.name,
        via_device_id=esp_dev_id,
    )
    assert latter_dev_before.name == "Pocket Assistant"

    # 1. Rename the bound ESPHome device and its music / outbox entities live
    esp_ce = next(
        ce
        for ce in hass.config_entries.async_entries("esphome")
        if any(d.id == esp_dev_id for d in dr.async_entries_for_config_entry(dev_reg, ce.entry_id))
    )
    hass.config_entries.async_update_entry(
        esp_ce, data={**esp_ce.data, "device_name": "living-room-assistant"}
    )
    dev_reg.async_update_device(esp_dev_id, name="Living Room Assistant")

    hass.states.async_remove("media_player.pocket_assistant_music")
    ent_reg.async_update_entity(
        "media_player.pocket_assistant_music",
        new_entity_id="media_player.living_room_assistant_music",
    )
    hass.states.async_set(
        "media_player.living_room_assistant_music",
        "idle",
        {"friendly_name": "Living Room Assistant Music", "volume_level": 0.5},
    )
    await flush_debouncers(hass)

    # Subentry title, child Latter Device name, coordinator.device_title, Studio payload & Media speaker_name all match
    assert coord.device_title == "Living Room Assistant"
    assert entry.subentries[coord.subentry_id].title == "Living Room Assistant"
    from custom_components.latter.coordinator.device_sync import find_latter_device_entry

    latter_dev = find_latter_device_entry(coord)
    assert latter_dev is not None and latter_dev.name == "Living Room Assistant"

    payload = build_studio_state_payload(hass, coord)
    assert payload["title"] == "Living Room Assistant"
    assert payload["system_devices"][0]["title"] == "Living Room Assistant"
    assert payload["esphome"]["device"]["node_name"] == "living_room_assistant"

    # Default speaker, active_speaker, last_speaker & bound RPC receiver all stayed intact across rename
    assert coord.get_opt(CONF_DEFAULT_SPEAKER) == "media_player.living_room_assistant_music"
    assert coord.media.active_speaker == "media_player.living_room_assistant_music"
    assert (
        get_domain_data(hass).rpc_receivers_by_esphome_id.get(esp_dev_id)
        is coord.transport.rpc_receiver
    )
    _m_state, m_attrs = build_active_media_payload(coord)
    assert m_attrs["speaker_name"] == "Living Room Assistant"
    assert not any(
        w["code"] == "missing_entity" for w in async_audit_coordinator_health(hass, coord)
    )
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_startup_heals_preexisting_stale_renamed_local_speaker(
    hass: Any, make_esphome_device: Any
) -> None:
    """When a device was renamed before reload, startup heals stale built-in default/active/last speaker refs."""
    await prepare_latter_dependencies(hass)
    dev, mac = make_esphome_device(
        hass, slug="living_room_assistant", mac="aa:bb:cc:dd:ee:11", stationary=1
    )
    dev_reg = dr.async_get(hass)
    dev_reg.async_update_device(dev.id, name="Living Room Assistant")

    sub_dict = make_subentry_dict(
        {
            CONF_DEVICE_SLUG: "garage_assistant",
            CONF_ESPHOME_DEVICE_ID: dev.id,
            "mac": mac,
            CONF_DEFAULT_SPEAKER: "media_player.garage_assistant_music",
        },
        subentry_type=SUBENTRY_DEVICE,
        title="Garage Assistant",
        unique_id=f"latter_{mac}",
        subentry_id="sub_renamed_lr",
    )
    entry = add_mock_entry(
        hass,
        entry_id="entry_renamed_lr",
        domain=DOMAIN,
        title="Latter",
        subentries_data=[sub_dict],
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()

    coord = entry.runtime_data.coordinators["sub_renamed_lr"]
    assert coord.device_title == "Living Room Assistant"
    assert entry.subentries["sub_renamed_lr"].title == "Living Room Assistant"
    assert coord.get_opt(CONF_DEFAULT_SPEAKER) == "media_player.living_room_assistant_music"
    assert coord.media.active_speaker == "media_player.living_room_assistant_music"
    assert coord.media.last_speaker == "media_player.living_room_assistant_music"
    assert not any(
        w["code"] == "missing_entity" for w in async_audit_coordinator_health(hass, coord)
    )
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sidebar_icon_module_registered_early_and_persists_across_reload(
    hass: Any,
) -> None:
    """`latter-icons.js` registers at the start of `async_setup`, survives entry reload without churn, and unregisters on removal."""
    await prepare_latter_dependencies(hass)
    assert await async_setup_component(hass, DOMAIN, {}) is True
    extra_urls = get_extra_js_urls(hass)
    assert len(extra_urls) == 1
    icon_url = next(iter(extra_urls))
    assert "latter-icons.js?v=" in icon_url
    assert len(get_static_paths(hass)) == 1

    entry = add_mock_entry(
        hass, entry_id="entry_icon_reload", domain=DOMAIN, title="Latter", data={}, unique_id=DOMAIN
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    assert get_extra_js_urls(hass) == {icon_url}
    assert _panel_attr(get_registered_panels(hass)["latter"], "sidebar_icon") == "latter:logo"

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    await hass.async_block_till_done()
    assert "latter" not in get_registered_panels(hass)
    assert get_extra_js_urls(hass) == {icon_url}

    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    assert get_extra_js_urls(hass) == {icon_url}
    assert _panel_attr(get_registered_panels(hass)["latter"], "sidebar_icon") == "latter:logo"

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert len(get_extra_js_urls(hass)) == 0


async def test_recorder_unrecorded_attributes_person_cleanup_studio_subs_and_own_writes(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Recorder attribute exclusions, Person floor attributes & orphan cleanup, Studio hooks, and own_area_writes pruning."""
    expected_unrecorded = frozenset(
        {
            "distance_m",
            "rssi",
            "raw_rssi",
            "winning_rssi",
            "closest_distance_m",
            "confidence_pct",
            "ref_power_dbm",
        }
    )
    for cls in (
        LatterCurrentAreaSensor,
        LatterPersonCurrentAreaSensor,
        LatterPersonCurrentFloorSensor,
        LatterAreaOccupantsSensor,
        LatterAreaOccupancyBinarySensor,
        LatterBleDeviceTracker,
    ):
        assert expected_unrecorded.issubset(cls._unrecorded_attributes), cls.__name__

    # Verify Studio subscriber registry hook & own_area_writes TTL pruning
    hits: list[int] = []
    unsub_studio = register_studio_subscriber(hass, lambda: hits.append(1))
    notify_studio_subscribers(hass)
    assert hits == [1]
    unsub_studio()
    notify_studio_subscribers(hass)
    assert hits == [1]

    own_writes = {"dev_old": ("living_room", 100.0), "dev_fresh": ("kitchen", 125.0)}
    prune_own_area_writes(own_writes, now_mono=140.0, max_age_s=30.0)
    assert "dev_old" not in own_writes
    assert "dev_fresh" in own_writes

    # Verify LatterPersonCurrentFloorSensor omits `distance_m` and orphaned Person sensors detach/remove on reassignment
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    hass.states.async_set("person.sam", "home", {"friendly_name": "Sam"})
    ensure_floor(hass, "Ground Level", floor_id="floor_1")
    ensure_area(hass, "Living Room", area_id="living_room", floor_id="floor_1")
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        with_device=True,
        extra_device_data={CONF_ASSIGNED_PERSON: "person.alex"},
    )
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    alex_area_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_area")
    alex_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor")
    assert alex_area_eid is not None
    assert alex_floor_eid is not None
    alex_floor_state = hass.states.get(alex_floor_eid)
    assert alex_floor_state is not None
    assert "distance_m" not in alex_floor_state.attributes

    # Reassign coordinator from person.alex -> person.sam: orphaned Alex sensors are removed and Sam sensors created
    coord.update_device_config({**coord.device_data, CONF_ASSIGNED_PERSON: "person.sam"})
    coord.async_notify_listeners()
    await flush_debouncers(hass)
    await hass.async_block_till_done()

    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_area") is None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor") is None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_sam_current_area") is not None
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_sam_current_floor") is not None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_global_store_prunes_unrecognized_keys(hass: Any) -> None:
    """Verify `.storage/latter.site` drops unrecognized keys on load and saves clean."""
    from homeassistant.helpers.storage import Store

    from custom_components.latter import _async_ensure_global_store
    from custom_components.latter.const import (
        CONF_WEATHER_ENTITY,
        GLOBAL_STORAGE_KEY,
        STORAGE_VERSION,
    )
    from custom_components.latter.hub_registry import get_domain_data

    store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, GLOBAL_STORAGE_KEY)
    await store.async_save(
        {
            CONF_WEATHER_ENTITY: "weather.home",
            "sip_server": "10.0.0.1",
            "vpn_enabled": True,
            "custom_palettes": [],
            "vol_speaker_main": 50,
            "doorbell_anc_mode": "strong",
            "thermostat_entity": "climate.old",
        }
    )
    domain_data = get_domain_data(hass)
    domain_data.global_store = None
    domain_data.global_config.clear()

    loaded = await _async_ensure_global_store(hass)
    assert loaded[CONF_WEATHER_ENTITY] == "weather.home"
    assert "hmac_secret_hex" in loaded
    for dead_key in (
        "sip_server",
        "vpn_enabled",
        "custom_palettes",
        "vol_speaker_main",
        "doorbell_anc_mode",
        "thermostat_entity",
    ):
        assert dead_key not in loaded

    persisted = await store.async_load()
    assert isinstance(persisted, dict)
    assert "sip_server" not in persisted
    assert persisted[CONF_WEATHER_ENTITY] == "weather.home"


async def test_system_hub_snapshot_plain_lock_and_serialized_mutations(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify system_hub orchestration, DeviceConfigSnapshot, plain asyncio.Lock, no double-apply, and serialized mutations."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 1) Orchestration-tier LatterSystemHub + Studio buses + LocalSiteBackend without double-DI hooks
    assert isinstance(sys_obj, LatterSystemHub)
    assert not hasattr(sys_obj, "hooks")
    dd = get_domain_data(hass)
    assert not hasattr(dd, "app_container")
    assert not hasattr(dd, "hub_hooks")
    assert not hasattr(dd, "rpc_receiver_factory")
    cmd_bus = get_command_bus(hass)
    qry_bus = get_query_bus(hass)
    site_backend = get_site_backend(hass)
    assert dd.command_bus is cmd_bus
    assert dd.query_bus is qry_bus
    assert isinstance(site_backend, LocalSiteBackend)
    assert site_backend.site_id == "primary"

    # 1b) coord.cfg returns immutable pre-cleaned DeviceConfigSnapshot with O(1) cache identity
    snap1 = coord.cfg
    snap2 = coord.cfg
    assert isinstance(snap1, DeviceConfigSnapshot)
    assert snap1 is snap2
    assert coord.prefs.tools_items_csv == snap1.tools_items_csv

    # 2) coordinator.config_lock is a plain stdlib asyncio.Lock (non-reentrant)
    assert type(coord.config_lock) is asyncio.Lock
    async with coord.config_lock:
        assert coord.config_lock.locked() is True
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(coord.config_lock.acquire(), timeout=0.02)

    # 3) update_device_config(..., mark_applied=True) suppresses redundant update-listener apply
    apply_calls = 0
    orig_apply = coord.async_apply_options

    async def _counting_apply() -> None:
        nonlocal apply_calls
        apply_calls += 1
        await orig_apply()

    coord.async_apply_options = _counting_apply  # type: ignore[method-assign]
    async with coord.config_lock:
        coord.update_device_config(
            {**coord.device_data, "manual_brightness": 61}, mark_applied=True
        )
    await hass.async_block_till_done()
    assert apply_calls == 0
    assert coord.cfg is not snap1

    # 4) Concurrent async_mutate_device_config calls serialize under config_lock without lost writes
    await asyncio.gather(
        coord.prefs.async_mutate_device_config(
            lambda cur: {**cur, "manual_brightness": 62}, apply_options=False
        ),
        coord.prefs.async_mutate_device_config(
            lambda cur: {**cur, "alert_volume": 44}, apply_options=False
        ),
    )
    assert coord.device_data["manual_brightness"] == 62
    assert coord.device_data["alert_volume"] == 44

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_locale_domain_data_rollback_deepcopy_and_multisite_uninstall(
    hass: Any,
    setup_latter_hub: Any,
) -> None:
    """Verify zero module locale globals, deep-copy rollback snapshots, and multi-site audit uninstall cleanup."""
    from pathlib import Path

    from homeassistant.helpers.storage import Store

    from custom_components.latter import async_remove_entry
    from custom_components.latter.audit_log import (
        AUDIT_STORAGE_VERSION,
        audit_storage_key_for_site,
    )
    from custom_components.latter.hub_registry import reset_domain_runtime_caches
    from custom_components.latter.studio.domains import common as common_mod

    # 1) No module-level mutable locale globals remain on studio/domains/common.py
    for removed_attr in (
        "_LOCALE_OVERLAYS_CACHE",
        "_LOCALES_LOADED",
        "_LOCALES_PRELOAD_SCHEDULED",
        "_LOCALES_PRELOAD_TASKS",
    ):
        assert not hasattr(common_mod, removed_attr)

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 2) Pending locale preload tasks & cache on LatterDomainData are cleaned up by reset_domain_runtime_caches
    dd = get_domain_data(hass)
    dd.studio_locale_overlays["fr"] = {"hello": "Bonjour"}
    dd.studio_locales_loaded = True
    dd.studio_locales_preload_scheduled = True
    blocker = asyncio.Event()
    pending_task: asyncio.Task[None] = asyncio.create_task(blocker.wait())
    dd.studio_locales_preload_tasks.add(pending_task)
    reset_domain_runtime_caches(hass)
    assert dd.studio_locale_overlays == {}
    assert dd.studio_locales_loaded is False
    assert dd.studio_locales_preload_scheduled is False
    assert not dd.studio_locales_preload_tasks
    with pytest.raises(asyncio.CancelledError):
        await pending_task

    # 3) CoordinatorPrefs.capture_rollback_snapshot deep-copies nested mutable lists/dicts
    coord.update_device_config(
        {
            **coord.device_data,
            CONF_SITE_ID: "guest_house",
            "dock_items": ["home", "music"],
        },
        mark_applied=True,
    )
    coord.prefs.applied_options_snapshot["nested_meta"] = {"items": ["orig"]}
    snap = coord.prefs.capture_rollback_snapshot()

    coord.device_data["dock_items"].append("corrupted")
    coord.prefs.applied_options_snapshot["nested_meta"]["items"].append("corrupted")
    assert snap["device_data"]["dock_items"] == ["home", "music"]
    assert snap["applied_options_snapshot"]["nested_meta"]["items"] == ["orig"]

    async with coord.config_lock:
        await coord.prefs.async_restore_rollback_snapshot_locked(snap)
    assert coord.device_data["dock_items"] == ["home", "music"]
    assert coord.prefs.applied_options_snapshot["nested_meta"]["items"] == ["orig"]

    # 4) async_remove_entry removes ALL site-scoped audit log files (default, subentry site_id, active SiteRuntime, and disk orphan)
    for site_id in ("primary", "guest_house", "cabin"):
        st = get_audit_store(hass, site_id)
        st.record(action=f"evt_{site_id}", message=f"persisted {site_id}")
        await st.async_flush(close=False)

    stores_by_site = {
        site_id: Store[dict[str, Any]](
            hass, AUDIT_STORAGE_VERSION, audit_storage_key_for_site(site_id)
        )
        for site_id in ("primary", "guest_house", "cabin")
    }
    for site_id, st_probe in stores_by_site.items():
        loaded = await st_probe.async_load()
        assert isinstance(loaded, dict) and loaded.get("entries"), (
            f"Expected persisted audit store for {site_id}"
        )

    get_domain_data(hass).sites.pop("guest_house", None)
    orphan_site = "retired_annex"
    orphan_key = audit_storage_key_for_site(orphan_site)
    orphan_store = Store[dict[str, Any]](hass, AUDIT_STORAGE_VERSION, orphan_key)
    await orphan_store.async_save(
        {"version": 1, "site_id": orphan_site, "entries": [{"action": "old"}]}
    )
    storage_dir = Path(hass.config.path(".storage"))
    orphan_file = storage_dir / orphan_key

    def _seed_orphan() -> None:
        storage_dir.mkdir(parents=True, exist_ok=True)
        orphan_file.write_text("{}", encoding="utf-8")

    await hass.async_add_executor_job(_seed_orphan)
    try:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
        await hass.config_entries.async_remove(entry.entry_id)
        await async_remove_entry(hass, entry)

        for site_id, st_probe in stores_by_site.items():
            assert await st_probe.async_load() is None, (
                f"Audit store for {site_id} was not removed on uninstall"
            )
        assert await orphan_store.async_load() is None
        assert get_domain_data(hass).sites == {}
    finally:
        await hass.async_add_executor_job(
            lambda: orphan_file.unlink(missing_ok=True)
        )


async def test_repair_issues_record_config_entry_id(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Repair issues created via `repairs.py` and `hello_prefs.py` bind `config_entry_id == entry.entry_id`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    issue_reg = ir.async_get(hass)

    # 1. repairs.py: missing_mapped_entity
    coord.update_device_config(
        {**coord.device_data, CONF_DEFAULT_SPEAKER: "media_player.nonexistent_ghost"},
        bump_prefs_seq=False,
        mark_applied=True,
    )
    async_audit_coordinator_health(hass, coord)
    missing_issue = issue_reg.async_get_issue(
        DOMAIN, missing_mapped_entity_issue_id(coord.subentry_id)
    )
    assert missing_issue is not None
    assert missing_issue.config_entry_id == entry.entry_id

    # 2. hello_prefs.py: device_crashed
    apply_device_health_update(
        coord,
        {"core_rev": TEST_CORE_REV, "reset": "panic", "crash": 1},
        "boot_wave8_crash",
    )
    crash_issue = issue_reg.async_get_issue(
        DOMAIN, device_health_issue_id(ISSUE_CRASHED, coord.subentry_id)
    )
    assert crash_issue is not None
    assert crash_issue.config_entry_id == entry.entry_id

    # 3. hello_prefs.py: outdated_firmware (proto_rev < MIN_PROTOCOL_REV)
    coord.runtime.hello_manifest = {"core_rev": TEST_CORE_REV, "proto_rev": 0}
    sync_outdated_firmware_issue(coord)
    outdated_issue = issue_reg.async_get_issue(
        DOMAIN, outdated_firmware_issue_id(coord.subentry_id)
    )
    assert outdated_issue is not None
    assert outdated_issue.config_entry_id == entry.entry_id

    assert await hass.config_entries.async_unload(entry.entry_id) is True


class TestPingBoundDevices(unittest.TestCase):
    """After setup, every bound Device with a registered latter_ping action is pinged once."""

    def _run(self, device_ids, registered, failing=()):
        calls: list[str] = []
        errors: list[str] = []

        def resolve(dev_id: str, action: str) -> str | None:
            self.assertEqual(action, "latter_ping")
            node = registered.get(dev_id)
            return f"{node}_{action}" if node else None

        async def call(service: str) -> None:
            calls.append(service)
            if service in failing:
                raise RuntimeError("device dropped")

        pinged = asyncio.run(
            async_ping_bound_devices(
                device_ids, resolve, call, lambda service, err: errors.append(service)
            )
        )
        return pinged, calls, errors

    def test_pings_each_online_device(self) -> None:
        pinged, calls, errors = self._run(
            ["dev_a", "dev_b"], {"dev_a": "pocket", "dev_b": "desk"}
        )
        self.assertEqual(pinged, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual(calls, pinged)
        self.assertEqual(errors, [])

    def test_skips_offline_unbound_and_duplicate_devices(self) -> None:
        pinged, calls, _ = self._run(
            ["dev_a", None, "", "dev_offline", "dev_a"], {"dev_a": "pocket"}
        )
        self.assertEqual(pinged, ["pocket_latter_ping"])
        self.assertEqual(calls, ["pocket_latter_ping"])

    def test_one_failure_does_not_stop_the_rest(self) -> None:
        pinged, calls, errors = self._run(
            ["dev_a", "dev_b"],
            {"dev_a": "pocket", "dev_b": "desk"},
            failing={"pocket_latter_ping"},
        )
        self.assertEqual(calls, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual(pinged, ["desk_latter_ping"])
        self.assertEqual(errors, ["pocket_latter_ping"])

    def test_no_devices(self) -> None:
        pinged, calls, errors = self._run([], {})
        self.assertEqual((pinged, calls, errors), ([], [], []))

    def test_action_matches_protocol_contract(self) -> None:
        """`PING_ACTION` matches the canonical Protocol v1 `latter_ping` device action."""
        self.assertEqual(PING_ACTION, "latter_ping")
        self.assertIn(PING_ACTION, PROTOCOL_V1_DATA["device_actions"])
