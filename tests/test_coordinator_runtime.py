"""Integration and runtime tests for setup/unload, platforms, repairs, rename healing, LatterSystemHub, and coordinator collaborators."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import time
from types import SimpleNamespace
from typing import Any
import unittest
from unittest.mock import AsyncMock, patch

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY
from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_CORE_CONFIG_UPDATE,
    STATE_PLAYING,
    EntityCategory,
)
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.entity import _entity_class_requires_readd
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter import (
    PING_ACTION,
    _async_ensure_global_store,
    _async_update_listener,
    async_ping_bound_devices,
    async_remove_config_entry_device,
    async_remove_entry,
    async_setup,
)
from custom_components.latter.areas.telemetry import _AREA_CACHE_TTL_S
from custom_components.latter.audit_log import (
    AUDIT_STORAGE_VERSION,
    audit_storage_key_for_site,
    get_audit_store,
)
from custom_components.latter.backup import (
    _async_apply_device_snapshot_to_coordinator,
    async_post_backup,
    async_pre_backup,
)
from custom_components.latter.binary_sensor import LatterAreaOccupancyBinarySensor
from custom_components.latter.cameras.stream_hub import (
    MAX_STREAM_SUBSCRIBERS_PER_DEVICE,
    MAX_TOTAL_STREAM_SUBSCRIBERS,
    _CameraIngest,
    get_camera_stream_hub,
)
from custom_components.latter.const import (
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_ATTENUATION,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_AWAY_TIMEOUT_S,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_MAX_RADIUS_M,
    CONF_BLE_MAX_VELOCITY_MPS,
    CONF_BLE_REF_POWER,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_BROADCAST_PHRASES,
    CONF_CALENDAR_ENTITIES,
    CONF_CUSTOM_COLORS,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GAMES_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_MA_PLAYER_ENTITY,
    CONF_REMOTE_GROUPS,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SITE_ID,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    CONF_WEATHER_ENTITY,
    DEFAULT_ACTIVITY_SOURCES,
    DEFAULT_AREA_CATEGORIES,
    DEFAULT_AREA_FOLLOW_DWELL_S,
    DEFAULT_ART_SIZE,
    DEFAULT_BLE_ATTENUATION,
    DEFAULT_BLE_AWAY_TIMEOUT_S,
    DEFAULT_BLE_MAX_RADIUS_M,
    DEFAULT_BLE_MAX_VELOCITY_MPS,
    DEFAULT_CARD_SLOT_COUNT,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES,
    DEFAULT_LIST_SLOT_COUNT,
    DEFAULT_SCREENSAVER_CYCLE_MINUTES,
    DEFAULT_TOOLS_ITEMS,
    DOMAIN,
    GLOBAL_STORAGE_KEY,
    STORAGE_VERSION,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator import DeviceConfigSnapshot, device_sync
from custom_components.latter.coordinator.area_follow import LatterAreaFollowController
from custom_components.latter.coordinator.core import (
    _normalize_hmac_secret,
    match_coordinator_target,
)
from custom_components.latter.coordinator.device_sync import (
    find_latter_device_entry,
    init_startup_speaker_and_area,
)
from custom_components.latter.coordinator.hello_manifest import (
    _parse_nonneg_kb,
    apply_device_health_update,
    compute_changed_pref_keys,
    sync_outdated_firmware_issue,
)
from custom_components.latter.coordinator.protocol_transport import (
    async_push_chunked_domain_frames,
    resolve_shortcut_wire_items,
)
from custom_components.latter.coordinator.runtime import (
    LatterDeviceRuntime,
    apply_stored_runtime,
    build_persisted_snapshot,
)
from custom_components.latter.coordinator.timer_sync import async_execute_timer_action
from custom_components.latter.device_tracker import LatterBleDeviceTracker
from custom_components.latter.feeds import async_fetch_calendar_window
from custom_components.latter.groups.device_groups import (
    async_reset_device,
    get_device_groups,
)
from custom_components.latter.hub_registry import (
    async_save_global_config,
    get_area_state_index,
    get_domain_data,
    get_global_config,
    notify_studio_subscribers,
    prune_own_area_writes,
    register_studio_subscriber,
    reset_domain_runtime_caches,
)
from custom_components.latter.identity import _esphome_entry_for_device
from custom_components.latter.media.state_payload import (
    _CACHE_TTL_S as MEDIA_CACHE_TTL_S,
    build_active_media_payload,
)
from custom_components.latter.protocol_codec import parse_bool
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA, STUDIO_LIMITS
from custom_components.latter.remotes import _PAYLOAD_CACHE_TTL_S as REMOTE_CACHE_TTL_S
from custom_components.latter.repairs import (
    LinkMaPlayerRepairFlow,
    async_audit_coordinator_health,
    async_create_fix_flow,
)
from custom_components.latter.repairs_keys import (
    ISSUE_CRASHED,
    ISSUE_ROLLED_BACK,
    device_health_issue_id,
    missing_mapped_entity_issue_id,
    outdated_firmware_issue_id,
)
from custom_components.latter.select import LatterDeviceGroupSelect
from custom_components.latter.sensor import (
    LatterAreaOccupantsSensor,
    LatterCurrentAreaSensor,
    LatterPersonCurrentAreaSensor,
    LatterPersonCurrentFloorSensor,
    format_bounded_occupant_names,
)
from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher
from custom_components.latter.studio.bus import (
    LocalSiteBackend,
    get_command_bus,
    get_query_bus,
    get_site_backend,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.system_hub import (
    LatterSystemHub,
    async_broadcast_global_config,
)
from tests.helpers import (
    TEST_CORE_REV,
    get_service_calls,
    mock_service,
    seed_ble_proxies,
    set_esphome_available,
)
from tests.helpers.ha_setup import (
    add_device_subentry,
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
    register_device,
    register_entity,
    update_subentry_fields,
)


def _panel_attr(panel: Any, attr: str) -> Any:
    if isinstance(panel, dict):
        return panel.get(attr)
    return getattr(panel, attr, None)


async def test_setup_platforms_occupants_cap_and_clean_unload(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise full hub + device + ble_tag setup, dynamic Area entities, <255-char cap, camera ingest cancel, and teardown."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    assert "sub_tag" in sys_obj.coordinators
    assert get_domain_data(hass).registered_panel_url is not None
    panels = get_registered_panels(hass)
    assert "latter" in panels
    assert _panel_attr(panels["latter"], "config_panel_domain") == DOMAIN
    static_paths = get_static_paths(hass)
    assert static_paths and all(sp.cache_headers is True for sp in static_paths)
    assert len(get_extra_js_urls(hass)) == 1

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
        assert cfg_ent is not None and cfg_ent.entity_category == EntityCategory.CONFIG
    dismiss_ent = ent_reg.async_get("button.pocket_assistant_dismiss_alert")
    assert dismiss_ent is not None and dismiss_ent.entity_category is None

    area_reg = ar.async_get(hass)
    ensure_floor(hass, "Floor 1", floor_id="floor_1")
    ensure_area(hass, "Office", area_id="office", floor_id="floor_1")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.latter_system_office_occupants") is not None or any(
        e.entity_id == "sensor.latter_system_office_occupants" for e in get_platform_entities(hass, "sensor")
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

    long_names = [f"Occupant Person With Very Long Display Name {idx:02d}" for idx in range(30)]
    bounded = format_bounded_occupant_names(long_names)
    assert len(bounded) < 255 and "(+" in bounded
    assert len(format_bounded_occupant_names(["X" * 400])) < 255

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

    await async_pre_backup(hass)
    await async_post_backup(hass)

    cam_hub = get_camera_stream_hub(hass)
    dummy_task = hass.async_create_task(asyncio.sleep(60), name="live_cam_dummy")
    cam_hub._ingests["camera.front_door"] = _CameraIngest(entity_id="camera.front_door", _task=dummy_task)

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    await hass.async_block_till_done()
    assert dummy_task.cancelled() or dummy_task.done()
    domain_data = get_domain_data(hass)
    assert domain_data.registered_panel_url is None
    assert domain_data.system_hub is None
    assert domain_data.own_area_writes == {}
    assert domain_data.bound_esphome_ids_cache is None
    assert "latter" not in get_registered_panels(hass)
    assert len(get_extra_js_urls(hass)) == 1

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert len(get_extra_js_urls(hass)) == 0


async def test_device_removal_guards_and_update_listener(
    hass: Any, setup_latter_hub: Any, monkeypatch: Any
) -> None:
    """Verify active subentries & System service device cannot be removed, while orphans can, plus subentry attach/detach."""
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

    ensure_area(hass, "Kitchen", area_id="kitchen")
    sub = entry.subentries["sub_pocket"]
    new_data = {**sub.data, CONF_DEFAULT_AREA: "kitchen"}
    hass.config_entries.async_update_subentry(entry, sub, data=new_data)
    hass.config_entries.async_update_entry(entry, options={"updated": True})
    await hass.async_block_till_done()
    assert coord.get_opt(CONF_DEFAULT_AREA) == "kitchen"

    structural = {**new_data, CONF_DEVICE_SLUG: "renamed_pocket"}
    hass.config_entries.async_update_subentry(entry, entry.subentries["sub_pocket"], data=structural)
    await hass.async_block_till_done()
    assert entry.entry_id in reloaded_entries

    reloaded_entries.clear()
    hass.config_entries.async_remove_subentry(entry, "sub_pocket")
    await hass.async_block_till_done()
    assert entry.entry_id not in reloaded_entries
    assert "sub_pocket" not in entry.runtime_data.coordinators
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_repairs_audit_fix_flow_and_issue_config_entry_binding(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise health repair audits, config_entry_id binding, and LinkMaPlayerRepairFlow / ConfirmRepairFlow."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, extra_device_data={"default_speaker": "media_player.missing_ghost_speaker"}
    )
    issue_reg = ir.async_get(hass)
    warnings = async_audit_coordinator_health(hass, coord)
    assert any(w["code"] == "missing_entity" for w in warnings)

    missing_issue = issue_reg.async_get_issue(DOMAIN, missing_mapped_entity_issue_id(coord.subentry_id))
    assert missing_issue is not None and missing_issue.config_entry_id == entry.entry_id

    apply_device_health_update(
        coord, {"core_rev": TEST_CORE_REV, "reset": "panic", "crash": 1}, "boot_wave8_crash"
    )
    crash_issue = issue_reg.async_get_issue(DOMAIN, device_health_issue_id(ISSUE_CRASHED, coord.subentry_id))
    assert crash_issue is not None and crash_issue.config_entry_id == entry.entry_id

    coord.runtime.hello_manifest = {"core_rev": TEST_CORE_REV, "proto_rev": 0}
    sync_outdated_firmware_issue(coord)
    outdated_issue = issue_reg.async_get_issue(DOMAIN, outdated_firmware_issue_id(coord.subentry_id))
    assert outdated_issue is not None and outdated_issue.config_entry_id == entry.entry_id

    ma_entry = add_mock_entry(hass, entry_id="ma_entry_1", domain="music_assistant", title="Music Assistant")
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
    assert (await flow.async_step_init())["type"] == "form"
    bad_res = await flow.async_step_pick({"ma_player_entity": "media_player.not_ma"})
    assert bad_res["errors"]["ma_player_entity"] == "invalid_ma_player"
    assert (await flow.async_step_pick({"ma_player_entity": "media_player.ma_pocket"}))[
        "type"
    ] == "create_entry"

    confirm = await async_create_fix_flow(hass, "ble_no_proxies", None)
    confirm.hass = hass
    confirm.handler = DOMAIN
    confirm.context = {"issue_id": "ble_no_proxies"}
    assert (await confirm.async_step_init())["type"] == "form"
    assert (await confirm.async_step_confirm({}))["type"] == "create_entry"
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_discovery_scan_when_unconfigured(hass: Any, make_esphome_device: Any) -> None:
    """Verify async_setup proposes discovery flow for unconfigured Latter ESPHome devices and aborts stale flows."""
    await prepare_latter_dependencies(hass)
    stale_dev, _ = make_esphome_device(
        hass, slug="retired_panel", mac="ff:ff:ff:00:00:00", name="Retired Panel", stationary=1
    )
    stale_flow = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={CONF_ESPHOME_DEVICE_ID: stale_dev.id},
    )
    dr.async_get(hass).async_remove_device(stale_dev.id)

    _dev, mac = make_esphome_device(
        hass, slug="desk_panel", mac="aa:bb:cc:11:22:33", name="Desk Panel", stationary=1
    )
    assert await async_setup(hass, {}) is True
    await hass.async_block_till_done()

    in_progress = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert stale_flow["flow_id"] not in {f["flow_id"] for f in in_progress}
    expected_uid = f"latter_{dr.format_mac(mac)}"
    assert any(f.get("context", {}).get("unique_id") == expected_uid for f in in_progress)


async def test_esphome_device_and_entity_rename_sync_and_heal(hass: Any, setup_latter_hub: Any) -> None:
    """Renaming a bound ESPHome device & its entities syncs title, subentry, child device, speaker & Studio payload."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord.device_title == "Pocket Assistant"
    assert coord.get_opt(CONF_DEFAULT_SPEAKER) == "media_player.pocket_assistant_music"

    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    esp_dev_id = coord.esphome_device_id
    assert esp_dev_id is not None
    dev_info = coord.get_device_info()
    assert isinstance(dev_info.identifiers, set) and isinstance(dev_info.name, str)
    latter_dev_before = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=dev_info.identifiers,
        name=dev_info.name,
        via_device_id=esp_dev_id,
    )
    assert latter_dev_before.name == "Pocket Assistant"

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

    assert coord.device_title == "Living Room Assistant"
    assert entry.subentries[coord.subentry_id].title == "Living Room Assistant"
    latter_dev = find_latter_device_entry(coord)
    assert latter_dev is not None and latter_dev.name == "Living Room Assistant"

    payload = build_studio_state_payload(hass, coord)
    assert payload["title"] == "Living Room Assistant"
    assert payload["system_devices"][0]["title"] == "Living Room Assistant"
    assert payload["esphome"]["device"]["node_name"] == "living_room_assistant"

    assert coord.get_opt(CONF_DEFAULT_SPEAKER) == "media_player.living_room_assistant_music"
    assert coord.media.active_speaker == "media_player.living_room_assistant_music"
    assert get_domain_data(hass).rpc_receivers_by_esphome_id.get(esp_dev_id) is coord.transport.rpc_receiver
    _m_state, m_attrs = build_active_media_payload(coord)
    assert m_attrs["speaker_name"] == "Living Room Assistant"
    assert not any(w["code"] == "missing_entity" for w in async_audit_coordinator_health(hass, coord))
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_startup_heals_preexisting_stale_renamed_local_speaker(
    hass: Any, make_esphome_device: Any
) -> None:
    """When a device was renamed before reload, startup heals stale built-in default/active/last speaker refs."""
    await prepare_latter_dependencies(hass)
    dev, mac = make_esphome_device(hass, slug="living_room_assistant", mac="aa:bb:cc:dd:ee:11", stationary=1)
    dr.async_get(hass).async_update_device(dev.id, name="Living Room Assistant")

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
    assert not any(w["code"] == "missing_entity" for w in async_audit_coordinator_health(hass, coord))
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sidebar_icon_module_registered_early_and_persists_across_reload(
    hass: Any,
) -> None:
    """`latter-icons.js` registers at `async_setup`, survives entry reload without churn, and unregisters on removal."""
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

    hits: list[int] = []
    unsub_studio = register_studio_subscriber(hass, lambda: hits.append(1))
    notify_studio_subscribers(hass)
    assert hits == [1]
    unsub_studio()
    notify_studio_subscribers(hass)
    assert hits == [1]

    own_writes = {"dev_old": ("living_room", 100.0), "dev_fresh": ("kitchen", 125.0)}
    prune_own_area_writes(own_writes, now_mono=140.0, max_age_s=30.0)
    assert "dev_old" not in own_writes and "dev_fresh" in own_writes

    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    hass.states.async_set("person.sam", "home", {"friendly_name": "Sam"})
    ensure_floor(hass, "Ground Level", floor_id="floor_1")
    ensure_area(hass, "Living Room", area_id="living_room", floor_id="floor_1")
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, extra_device_data={CONF_ASSIGNED_PERSON: "person.alex"}
    )
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    alex_area_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_area")
    alex_floor_eid = ent_reg.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_person_alex_current_floor")
    assert alex_area_eid is not None and alex_floor_eid is not None
    alex_floor_state = hass.states.get(alex_floor_eid)
    assert alex_floor_state is not None and "distance_m" not in alex_floor_state.attributes

    coord.prefs.update_device_config({**coord.device_data, CONF_ASSIGNED_PERSON: "person.sam"})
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
    assert "sip_server" not in persisted and persisted[CONF_WEATHER_ENTITY] == "weather.home"


async def test_system_hub_snapshot_config_lock_and_no_double_apply(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify LatterSystemHub, DeviceConfigSnapshot, plain asyncio.Lock, no double-apply, and serialized mutations."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    try:
        assert isinstance(sys_obj, LatterSystemHub)
        dd = get_domain_data(hass)
        assert dd.command_bus is get_command_bus(hass)
        assert dd.query_bus is get_query_bus(hass)
        site_backend = get_site_backend(hass)
        assert isinstance(site_backend, LocalSiteBackend) and site_backend.site_id == "primary"

        snap1 = coord.cfg
        assert isinstance(snap1, DeviceConfigSnapshot) and coord.cfg is snap1
        assert coord.cfg.tools_items_csv == snap1.tools_items_csv

        assert type(coord.config_lock) is asyncio.Lock
        async with coord.config_lock:
            assert coord.config_lock.locked() is True
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(coord.config_lock.acquire(), timeout=0.02)

        apply_count = 0
        orig_apply = coord.prefs.async_apply_options

        async def _counting_apply() -> None:
            nonlocal apply_count
            apply_count += 1
            await orig_apply()

        monkeypatch.setattr(coord.prefs, "async_apply_options", _counting_apply)
        async with coord.config_lock:
            coord.prefs.update_device_config(
                {**coord.device_data, "manual_brightness": 61, CONF_DEVICE_GROUP: "handhelds"},
                preserve_group=True,
                mark_applied=True,
            )
        await hass.async_block_till_done()
        assert apply_count == 0 and coord.cfg is not snap1

        sel = LatterDeviceGroupSelect(coord)
        await sel.async_select_option("Custom")
        await hass.async_block_till_done()
        assert apply_count == 1 and coord.device_group == "custom"

        await asyncio.gather(
            coord.prefs.async_mutate_device_config(
                lambda cur: {**cur, "manual_brightness": 62}, apply_options=False
            ),
            coord.prefs.async_mutate_device_config(
                lambda cur: {**cur, "alert_volume": 44}, apply_options=False
            ),
        )
        assert (coord.device_data["manual_brightness"], coord.device_data["alert_volume"]) == (62, 44)

        restore_started = asyncio.Event()
        async with coord.config_lock:
            restore_task = asyncio.create_task(
                _async_apply_device_snapshot_to_coordinator(
                    hass,
                    coord,
                    {"device_config": {CONF_DEFAULT_SPEAKER: "media_player.backup_spk"}},
                )
            )
            await asyncio.sleep(0)
            restore_started.set()
            coord.prefs.update_device_config(
                {**coord.device_data, CONF_WALLPAPER_SOURCE: "photo:concurrent_keep"},
                bump_prefs_seq=False,
                mark_applied=True,
            )
        await restore_task
        assert restore_started.is_set()
        assert coord.device_data.get(CONF_DEFAULT_SPEAKER) == "media_player.backup_spk"
        assert coord.device_data.get(CONF_WALLPAPER_SOURCE) == "photo:concurrent_keep"

        events: list[str] = []
        dispatcher = LatterRpcDispatcher(hass)
        async with coord.config_lock:
            t_color = asyncio.create_task(
                dispatcher._rpc_save_custom_color(coord, {"hex_color": "#112233", "name": "Test"})
            )
            t_prefs = asyncio.create_task(coord.prefs.async_update_device_prefs({"bedtime_active": True}))
            t_reset = asyncio.create_task(
                async_reset_device(hass, coord, latter_options=False, device_settings=True)
            )
            t_listener = asyncio.create_task(_async_update_listener(hass, entry))
            await asyncio.sleep(0)
            assert not any(t.done() for t in (t_color, t_prefs, t_reset, t_listener))
            events.append("released_lock")
        await asyncio.gather(t_color, t_prefs, t_reset, t_listener)
        assert events == ["released_lock"]
    finally:
        await hass.config_entries.async_unload(entry.entry_id)

    coord.schedule_debounced_notify()
    coord.schedule_persist_runtime_state()
    await coord.prefs.async_apply_options()
    assert coord._notify_debouncer._timer_task is None


async def test_locale_domain_data_rollback_deepcopy_and_multisite_uninstall(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify domain_data locale reset, deep-copy rollback snapshots, and multi-site audit uninstall cleanup."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    dd = get_domain_data(hass)
    dd.studio_locale_overlays["fr"] = {"hello": "Bonjour"}
    dd.studio_locales_loaded = True
    dd.studio_locales_preload_scheduled = True
    blocker = asyncio.Event()
    pending_task: asyncio.Task[None] = asyncio.create_task(blocker.wait())
    dd.studio_locales_preload_tasks.add(pending_task)
    reset_domain_runtime_caches(hass)
    assert dd.studio_locale_overlays == {}
    assert (dd.studio_locales_loaded, dd.studio_locales_preload_scheduled) == (False, False)
    assert not dd.studio_locales_preload_tasks
    with pytest.raises(asyncio.CancelledError):
        await pending_task

    coord.prefs.update_device_config(
        {**coord.device_data, CONF_SITE_ID: "guest_house", "dock_items": ["home", "music"]},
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

    for site_id in ("primary", "guest_house", "cabin"):
        st = get_audit_store(hass, site_id)
        st.record(action=f"evt_{site_id}", message=f"persisted {site_id}")
        await st.async_flush(close=False)

    stores_by_site = {
        site_id: Store[dict[str, Any]](hass, AUDIT_STORAGE_VERSION, audit_storage_key_for_site(site_id))
        for site_id in ("primary", "guest_house", "cabin")
    }
    for st_probe in stores_by_site.values():
        loaded = await st_probe.async_load()
        assert isinstance(loaded, dict) and loaded.get("entries")

    get_domain_data(hass).sites.pop("guest_house", None)
    orphan_site = "retired_annex"
    orphan_key = audit_storage_key_for_site(orphan_site)
    orphan_store = Store[dict[str, Any]](hass, AUDIT_STORAGE_VERSION, orphan_key)
    await orphan_store.async_save({"version": 1, "site_id": orphan_site, "entries": [{"action": "old"}]})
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

        for st_probe in stores_by_site.values():
            assert await st_probe.async_load() is None
        assert await orphan_store.async_load() is None
        assert get_domain_data(hass).sites == {}
    finally:
        await hass.async_add_executor_job(lambda: orphan_file.unlink(missing_ok=True))


class TestPingBoundDevices(unittest.TestCase):
    """After setup, every bound Device with a registered latter_ping action is pinged once."""

    def _run(self, device_ids: Any, registered: dict[str, str], failing: Any = ()) -> Any:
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
            async_ping_bound_devices(device_ids, resolve, call, lambda service, err: errors.append(service))
        )
        return pinged, calls, errors

    def test_pings_each_online_device(self) -> None:
        pinged, calls, errors = self._run(["dev_a", "dev_b"], {"dev_a": "pocket", "dev_b": "desk"})
        self.assertEqual(pinged, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual((calls, errors), (pinged, []))

    def test_skips_offline_unbound_and_duplicate_devices(self) -> None:
        pinged, calls, _ = self._run(["dev_a", None, "", "dev_offline", "dev_a"], {"dev_a": "pocket"})
        self.assertEqual((pinged, calls), (["pocket_latter_ping"], ["pocket_latter_ping"]))

    def test_one_failure_does_not_stop_the_rest_and_empty_devices(self) -> None:
        pinged, calls, errors = self._run(
            ["dev_a", "dev_b"],
            {"dev_a": "pocket", "dev_b": "desk"},
            failing={"pocket_latter_ping"},
        )
        self.assertEqual(calls, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual((pinged, errors), (["desk_latter_ping"], ["pocket_latter_ping"]))
        self.assertEqual(self._run([], {}), ([], [], []))

    def test_action_matches_protocol_contract(self) -> None:
        self.assertEqual(PING_ACTION, "latter_ping")
        self.assertIn(PING_ACTION, PROTOCOL_V1_DATA["device_actions"])


async def test_area_follow_controller_dwell_pending_ignore_and_commit(
    hass: Any, make_esphome_device: Any
) -> None:
    """Exercise `LatterAreaFollowController` pending, ignore, dwell commit, and guard branches."""
    await prepare_latter_dependencies(hass)
    ensure_area(hass, "Living Area", area_id="living_room")
    ensure_area(hass, "Kitchen", area_id="kitchen")
    esp_dev, _mac = make_esphome_device(hass, area_id="living_room")

    ctrl = LatterAreaFollowController(hass)
    assert ctrl.pending_area_id is None

    scheduled: list[tuple[float, Callable[[datetime], None]]] = []
    unsub_calls: list[int] = []

    def _capture_call_later(
        _hass: Any, delay: float, action: Callable[[datetime], None]
    ) -> Callable[[], None]:
        idx = len(scheduled)
        scheduled.append((delay, action))
        return lambda: unsub_calls.append(idx)

    with patch(
        "custom_components.latter.coordinator.area_follow.async_call_later",
        side_effect=_capture_call_later,
    ):
        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="kitchen",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert (ctrl.pending_area_id, len(scheduled)) == ("kitchen", 1)

        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="kitchen",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert (ctrl.pending_area_id, len(scheduled)) == ("kitchen", 1)

        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="away",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert ctrl.pending_area_id is None and unsub_calls == [0]

        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="kitchen",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert len(scheduled) == 2
        ctrl._dwell.due_at = time.monotonic() - 1.0
        scheduled[-1][1](dt_util.utcnow())

        updated_dev = dr.async_get(hass).async_get(esp_dev.id)
        assert updated_dev is not None and updated_dev.area_id == "kitchen"
        assert ctrl.last_area_follow_write is not None
        assert ctrl.last_area_follow_write["to_area"] == "kitchen"
        assert ctrl.pending_area_id is None

        prev_write = ctrl.last_area_follow_write
        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="living_room",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: False,
        )
        assert ctrl.last_area_follow_write is prev_write


async def test_device_runtime_load_error_and_malformed_hello_manifest(hass: Any) -> None:
    """Exercise `LatterDeviceRuntime.async_load` failure fallback and invalid JSON hello manifest."""
    runtime = LatterDeviceRuntime(hass, "sub_cov_runtime")
    with patch.object(
        runtime.store, "async_load", new_callable=AsyncMock, side_effect=OSError("disk unreadable")
    ):
        assert await runtime.async_load() == {}

    is_new_boot, parsed = runtime.apply_device_hello("boot_hex_01", {"invalid": 1})
    assert (is_new_boot, parsed, runtime.hello_manifest, runtime.last_boot_id) == (
        True,
        None,
        {},
        "boot_hex_01",
    )
    assert runtime.apply_device_hello("boot_hex_01", None) == (False, None)


async def test_core_pure_helpers_and_option_fallbacks(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise pure helpers, listener/task fallbacks, manifest/CSV/BLE option error branches."""
    assert _normalize_hmac_secret(b"\x01\x02") == b"\x01\x02"
    assert _normalize_hmac_secret("deadbeef") == b"\xde\xad\xbe\xef"
    assert _normalize_hmac_secret("not-valid-hex!") == b"not-valid-hex!"
    assert (parse_bool(True), parse_bool("yes"), parse_bool("on"), parse_bool("0")) == (
        True,
        True,
        True,
        False,
    )
    assert (_parse_nonneg_kb("128.4"), _parse_nonneg_kb(-10), _parse_nonneg_kb("not_a_number")) == (
        128,
        None,
        None,
    )

    changed_invalid = compute_changed_pref_keys(
        {CONF_TOOLS_ITEMS: "invalid_tool", CONF_GAMES_ITEMS: "invalid_game"},
        {CONF_TOOLS_ITEMS: "also_invalid", CONF_GAMES_ITEMS: "still_invalid"},
    )
    assert CONF_TOOLS_ITEMS not in changed_invalid and CONF_GAMES_ITEMS not in changed_invalid

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)

    with patch(
        "custom_components.latter.coordinator.hello_prefs.resolve_device_pref_value",
        return_value="not_a_number",
    ):
        assert coord.prefs._initial_brightness_pct() == 80

    bg_task = coord.create_background_task(asyncio.sleep(0), "cov_bg_task")
    await bg_task
    assert bg_task.done()

    unsub_log: list[str] = []
    coord.presence.replace_area_listener_unsubs(alarm=lambda: unsub_log.append("alarm"))
    coord.presence.replace_area_listener_unsubs()
    assert unsub_log == ["alarm"]

    ring_unsubs: list[str] = []
    coord.intercom.replace_doorbell_ring_unsub(lambda: ring_unsubs.append("first"))
    coord.intercom.replace_doorbell_ring_unsub(lambda: ring_unsubs.append("second"))
    coord.intercom.replace_doorbell_ring_unsub(None)
    assert ring_unsubs == ["first", "second"]

    assert coord.transport.url_signer is coord.transport.url_signer
    assert coord.transport.epoch == coord.transport.packer.epoch
    assert coord.transport.get_lan_base_url().startswith("http")

    orig_mac = coord.device_data.get("mac")
    update_subentry_fields(hass, entry, coord, {"mac": ""})
    assert coord.device_mac == dr.format_mac("aa:bb:cc:dd:ee:01")
    update_subentry_fields(hass, entry, coord, {"mac": orig_mac})

    orig_hello = dict(coord.runtime.hello_manifest)
    coord.runtime.hello_manifest = {
        "w": 466,
        "h": 466,
        "slot_count": "bad_int",
        "card_slot_count": "bad_int",
    }
    assert coord.list_slot_capacity == DEFAULT_LIST_SLOT_COUNT
    assert coord.card_slot_capacity == DEFAULT_CARD_SLOT_COUNT
    coord.runtime.hello_manifest = {"w": "bad_w", "h": "bad_h"}
    assert coord.art_dimensions == (DEFAULT_ART_SIZE, DEFAULT_ART_SIZE)
    coord.runtime.hello_manifest = {"w": 32, "h": 32}
    assert coord.wallpaper_dimensions == (DEFAULT_ART_SIZE, DEFAULT_ART_SIZE)
    coord.runtime.hello_manifest = orig_hello

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            CONF_AREA_CATEGORIES: "bogus_cat",
            CONF_HOME_CATEGORIES: "bogus_home",
            CONF_TOOLS_ITEMS: "bogus_tool",
            CONF_GAMES_ITEMS: "bogus_game",
            CONF_ACTIVITY_SOURCES: "bogus_activity",
            CONF_BLE_REF_POWER: "bad_ref",
            CONF_AREA_FOLLOW_DWELL_S: "bad_dwell",
        },
    )
    assert coord.cfg.area_categories_csv == DEFAULT_AREA_CATEGORIES
    assert coord.cfg.home_categories_csv == DEFAULT_HOME_CATEGORIES
    assert coord.cfg.tools_items_csv == DEFAULT_TOOLS_ITEMS
    assert coord.cfg.games_items_csv == DEFAULT_GAMES_ITEMS
    assert coord.cfg.activity_sources_csv == DEFAULT_ACTIVITY_SOURCES
    assert coord.presence.ble_ref_power is None
    assert coord.presence.area_follow_dwell_s == DEFAULT_AREA_FOLLOW_DWELL_S

    gcfg = get_global_config(hass)
    gcfg[CONF_CUSTOM_COLORS] = "not_a_list"
    gcfg[CONF_BROADCAST_PHRASES] = "not_a_list"
    gcfg[CONF_REMOTE_GROUPS] = "not_a_list"
    gcfg[CONF_WEATHER_ENTITY] = "weather.home"
    gcfg[CONF_BLE_SCANNER_OFFSETS] = "not_a_dict"
    gcfg[CONF_BLE_AREA_SIGNATURES] = "not_a_dict"
    gcfg[CONF_BLE_ATTENUATION] = "bad"
    gcfg[CONF_BLE_MAX_RADIUS_M] = "bad"
    gcfg[CONF_BLE_MAX_VELOCITY_MPS] = "bad"
    gcfg[CONF_BLE_AWAY_TIMEOUT_S] = "bad"

    assert (coord.cfg.custom_colors, coord.cfg.broadcast_phrases, coord.cfg.remote_groups) == (
        [],
        [],
        [],
    )
    assert coord.cfg.weather_entity == "weather.home"
    assert (coord.presence.ble_scanner_offsets, coord.presence.ble_area_signatures) == ({}, {})
    assert coord.presence.ble_attenuation == DEFAULT_BLE_ATTENUATION
    assert coord.presence.ble_max_radius_m == DEFAULT_BLE_MAX_RADIUS_M
    assert coord.presence.ble_max_velocity_mps == DEFAULT_BLE_MAX_VELOCITY_MPS
    assert coord.presence.ble_away_timeout_s == DEFAULT_BLE_AWAY_TIMEOUT_S

    gcfg[CONF_BLE_SCANNER_OFFSETS] = {
        "   ": 2.0,
        "AA:BB:CC:00:00:11": "not_a_float",
        "AA:BB:CC:00:00:22": 0.0,
        "AA:BB:CC:00:00:33": 4.5,
    }
    assert coord.presence.ble_scanner_offsets == {"AA:BB:CC:00:00:33": 4.5}
    gcfg[CONF_WEATHER_ENTITY] = ""
    assert coord.cfg.weather_entity is None
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wallpaper_and_screensaver_pools_timers_and_apply_options(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise wallpaper/screensaver pool fallbacks, rotation interval ticks, and `async_apply_options` pruning."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            CONF_WALLPAPER_MODE: "",
            CONF_WALLPAPER_SOURCE: "preset:forest_mountains",
            CONF_WALLPAPER_CYCLE_MINUTES: "bad_mins",
            CONF_SCREENSAVER_CYCLE_MINUTES: "bad_mins",
        },
    )
    assert coord.visuals.wallpaper_mode == "off"
    assert coord.visuals.wallpaper_cycle_minutes == 0
    assert coord.visuals.screensaver_cycle_minutes == DEFAULT_SCREENSAVER_CYCLE_MINUTES

    coord.visuals.set_configured_wallpaper_source("preset:ocean_waves")
    assert coord.visuals.configured_wallpaper_source_applied == "preset:ocean_waves"

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            CONF_WALLPAPER_MODE: "collection",
            CONF_WALLPAPER_COLLECTION: "__defaults__",
            CONF_WALLPAPER_SOURCE: "preset:ocean_waves",
        },
    )
    coord.visuals.current_wallpaper = "preset:stale_missing"
    assert coord.visuals.wallpaper_source == "preset:ocean_waves"

    update_subentry_fields(hass, entry, coord, {CONF_WALLPAPER_SOURCE: "preset:nonexistent"})
    assert coord.visuals.wallpaper_source == coord.visuals.resolve_wallpaper_rotation_pool()[0]

    update_subentry_fields(hass, entry, coord, {CONF_WALLPAPER_MODE: "off"})
    coord.visuals.current_wallpaper = "preset:ocean_waves"
    assert coord.visuals.ensure_active_wallpaper_for_rotation() is False
    assert coord.visuals.current_wallpaper == ""

    assert ble_coord.visuals.ensure_active_screensaver_photo() is False
    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            "screensaver_style": "photo_frame",
            "screensaver_mode": "On Dock",
            CONF_SCREENSAVER_PHOTO_MODE: "off",
        },
    )
    assert coord.visuals.screensaver_photo_frame_active is True
    assert coord.visuals.build_screensaver_photo_url() == ""
    coord.visuals.current_screensaver_photo = "preset:stale_photo"
    assert coord.visuals.ensure_active_screensaver_photo() is False
    assert coord.visuals.current_screensaver_photo == ""

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            CONF_SCREENSAVER_PHOTO_MODE: "collection",
            CONF_SCREENSAVER_PHOTO_COLLECTION: "__defaults__",
            CONF_SCREENSAVER_PHOTO_SOURCE: "preset:mars_crater",
        },
    )
    coord.visuals.current_screensaver_photo = ""
    assert coord.visuals.screensaver_photo_source == "preset:mars_crater"
    assert coord.visuals.ensure_active_screensaver_photo() is True
    assert coord.visuals.current_screensaver_photo == "preset:mars_crater"

    update_subentry_fields(
        hass, entry, coord, {"screensaver_style": "Clock", CONF_SCREENSAVER_PHOTO_MODE: "off"}
    )
    coord.visuals.current_screensaver_photo = "preset:orphan"
    coord.visuals.bind_screensaver_cycle_timer()
    assert coord.visuals.current_screensaver_photo == ""

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            "screensaver_style": "photo_frame",
            CONF_SCREENSAVER_PHOTO_MODE: "collection",
            CONF_SCREENSAVER_PHOTO_COLLECTION: "__defaults__",
            CONF_SCREENSAVER_CYCLE_MINUTES: 0,
        },
    )
    coord.visuals.bind_screensaver_cycle_timer()
    assert coord.visuals._unsub_screensaver_timer is None

    wp_ticks: list[Callable[[datetime], None]] = []
    ss_ticks: list[Callable[[datetime], None]] = []

    def _capture_wp_interval(
        _hass: Any, action: Callable[[datetime], None], _delta: Any
    ) -> Callable[[], None]:
        wp_ticks.append(action)
        return lambda: None

    def _capture_ss_interval(
        _hass: Any, action: Callable[[datetime], None], _delta: Any
    ) -> Callable[[], None]:
        ss_ticks.append(action)
        return lambda: None

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            CONF_WALLPAPER_MODE: "collection",
            CONF_WALLPAPER_COLLECTION: "__defaults__",
            CONF_WALLPAPER_CYCLE_MINUTES: 5,
        },
    )
    with patch(
        "custom_components.latter.coordinator.visuals.async_track_time_interval",
        side_effect=_capture_wp_interval,
    ):
        coord.visuals.bind_wallpaper_cycle_timer()
    assert len(wp_ticks) == 1
    first_wp = coord.visuals.current_wallpaper
    wp_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_wallpaper != first_wp

    with patch.object(
        coord.visuals,
        "resolve_wallpaper_rotation_pool",
        side_effect=[["preset:ocean_waves", "preset:mars_crater"], ["preset:wheat_field"]],
    ):
        coord.visuals.current_wallpaper = "preset:wheat_field"
        wp_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_wallpaper == "preset:ocean_waves"

    update_subentry_fields(hass, entry, coord, {CONF_WALLPAPER_MODE: "off"})
    wp_ticks[0](dt_util.utcnow())

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            "screensaver_style": "photo_frame",
            CONF_SCREENSAVER_PHOTO_MODE: "collection",
            CONF_SCREENSAVER_PHOTO_COLLECTION: "__defaults__",
            CONF_SCREENSAVER_CYCLE_MINUTES: 5,
            CONF_SCREENSAVER_SHUFFLE: True,
        },
    )
    with patch(
        "custom_components.latter.coordinator.visuals.async_track_time_interval",
        side_effect=_capture_ss_interval,
    ):
        coord.visuals.bind_screensaver_cycle_timer()
    assert len(ss_ticks) == 1

    coord.prefs.display_power_state = 0
    before_idle = coord.visuals.current_screensaver_photo
    ss_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_screensaver_photo == before_idle

    coord.prefs.display_power_state = 1
    before_shuffle = coord.visuals.current_screensaver_photo
    ss_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_screensaver_photo != before_shuffle

    update_subentry_fields(hass, entry, coord, {CONF_SCREENSAVER_SHUFFLE: False})
    before_seq = coord.visuals.current_screensaver_photo
    ss_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_screensaver_photo != before_seq

    with patch.object(
        coord.visuals,
        "resolve_screensaver_photo_pool",
        side_effect=[["preset:ocean_waves", "preset:mars_crater"], ["preset:wheat_field"]],
    ):
        coord.visuals.current_screensaver_photo = "preset:wheat_field"
        ss_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_screensaver_photo == "preset:ocean_waves"

    update_subentry_fields(hass, entry, coord, {CONF_SCREENSAVER_PHOTO_MODE: "off"})
    ss_ticks[0](dt_util.utcnow())
    update_subentry_fields(hass, entry, coord, {"screensaver_style": "Clock"})
    ss_ticks[0](dt_util.utcnow())

    update_subentry_fields(
        hass,
        entry,
        coord,
        {
            CONF_WALLPAPER_MODE: "collection",
            CONF_WALLPAPER_COLLECTION: "__defaults__",
            CONF_WALLPAPER_SOURCE: "preset:sahara_dunes",
            CONF_SCREENSAVER_PHOTO_MODE: "collection",
            CONF_SCREENSAVER_PHOTO_COLLECTION: "__defaults__",
        },
    )
    coord.visuals.configured_wallpaper_source_applied = "preset:forest_mountains"
    coord.visuals.current_screensaver_photo = "preset:deleted_photo"
    await coord.prefs.async_apply_options()
    assert coord.visuals.current_wallpaper == "preset:sahara_dunes"
    assert coord.visuals.current_screensaver_photo in coord.visuals.resolve_screensaver_photo_pool()

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_area_ble_registry_sync_rename_and_reconnect_flows(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise BLE auto-switch gate, Area media handoff, rename/Area sync, health issues, and reconnect BLE lock."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)

    update_subentry_fields(hass, entry, coord, {CONF_BLE_AUTO_SWITCH: False})
    prev_area = coord.presence.active_area_id
    coord.presence.on_native_ble_area_detected("kitchen", "AA:BB:CC:00:00:22")
    assert coord.presence.active_area_id == prev_area
    update_subentry_fields(hass, entry, coord, {CONF_BLE_AUTO_SWITCH: True})

    coord.presence.set_active_area("nonexistent_area_999")
    assert coord.presence.active_area_id == prev_area

    ma_entry = add_mock_entry(
        hass, entry_id="ma_handoff_entry", domain="music_assistant", title="Music Assistant"
    )
    mock_service(hass, "music_assistant", "transfer_queue")
    register_entity(
        hass,
        "media_player.kitchen_ma_speaker",
        platform="music_assistant",
        config_entry=ma_entry,
        area_id="kitchen",
        original_name="Kitchen MA Speaker",
    )
    hass.states.async_set("media_player.kitchen_ma_speaker", "idle", {"friendly_name": "Kitchen MA Speaker"})
    register_entity(
        hass,
        "media_player.remote_playing_spk",
        platform="music_assistant",
        config_entry=ma_entry,
        area_id="living_room",
        original_name="Remote Playing Speaker",
    )
    hass.states.async_set(
        "media_player.remote_playing_spk",
        STATE_PLAYING,
        {
            "friendly_name": "Remote Playing Speaker",
            "media_title": "Track One",
            "media_artist": "Artist",
            "media_content_id": "library://track/1",
            "media_content_type": "music",
        },
    )
    await hass.async_block_till_done()
    coord.media.active_speaker = "media_player.remote_playing_spk"
    coord.presence.set_active_area("kitchen", handoff_media=True, sync_device_registry=True)
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "kitchen"
    assert coord.media.active_speaker == "media_player.kitchen_ma_speaker"

    with patch(
        "custom_components.latter.coordinator.device_sync.get_bound_esphome_device",
        return_value=None,
    ):
        assert device_sync.sync_ha_device_name(coord) is False
    with patch(
        "custom_components.latter.coordinator.device_sync.get_bound_esphome_device",
        return_value=SimpleNamespace(name_by_user=None, name="   "),
    ):
        assert device_sync.sync_ha_device_name(coord) is False

    assert device_sync.on_ha_entity_renamed(ble_coord, "media_player.a", "media_player.b") is False
    assert device_sync.on_ha_entity_renamed(coord, "media_player.same", "media_player.same") is False

    update_subentry_fields(hass, entry, coord, {CONF_MA_PLAYER_ENTITY: "media_player.ma_old"})
    with patch(
        "custom_components.latter.coordinator.device_sync.async_audit_coordinator_health",
        wraps=async_audit_coordinator_health,
    ) as rename_audit_spy:
        assert device_sync.on_ha_entity_renamed(coord, "media_player.ma_old", "media_player.ma_new")
    assert rename_audit_spy.called and coord.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.ma_new"

    coord.media.active_speaker = "media_player.area_sonos_old"
    assert device_sync.on_ha_entity_renamed(
        coord, "media_player.area_sonos_old", "media_player.area_sonos_new"
    )
    assert coord.media.active_speaker == "media_player.area_sonos_new"

    device_sync.on_ha_device_area_updated(ble_coord, "any_dev", "kitchen")
    coord._last_esp_area = "kitchen"
    device_sync.on_ha_device_area_updated(coord, str(coord.esphome_device_id), "kitchen")

    update_subentry_fields(hass, entry, coord, {CONF_DEFAULT_AREA: "", CONF_BLE_BEACON_ENABLED: True})
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.current_area_id = None
    coord._last_esp_area = "kitchen"
    device_sync.on_ha_device_area_updated(coord, str(coord.esphome_device_id), "bedroom")
    assert coord.presence.active_area_id == "bedroom"
    device_sync.on_ha_device_area_updated(coord, str(coord.esphome_device_id), "")
    assert coord.presence.active_area_id is None

    orig_ble_recv = ble_coord.transport.rpc_receiver
    orig_dev_recv = coord.transport.rpc_receiver
    try:
        ble_coord.transport.rpc_receiver = None
        assert ble_coord.transport.is_transport_unavailable() is False
        coord.transport.rpc_receiver = None
        set_esphome_available(hass, coord.device_slug, False)
        assert coord.transport.is_transport_unavailable() is True
        set_esphome_available(hass, coord.device_slug, True)
        assert coord.transport.is_transport_unavailable() is False
    finally:
        ble_coord.transport.rpc_receiver = orig_ble_recv
        coord.transport.rpc_receiver = orig_dev_recv

    iss_reg = ir.async_get(hass)
    apply_device_health_update(
        coord,
        {"w": 466, "h": 466, "core_rev": TEST_CORE_REV, "reset": "panic", "crash": 1, "rollback": 1},
        "boot_panic_1",
    )
    crash_id = device_health_issue_id(ISSUE_CRASHED, coord.subentry_id)
    rollback_id = device_health_issue_id(ISSUE_ROLLED_BACK, coord.subentry_id)
    assert iss_reg.async_get_issue(DOMAIN, crash_id) is not None
    assert iss_reg.async_get_issue(DOMAIN, rollback_id) is not None

    apply_device_health_update(
        coord,
        {"w": 466, "h": 466, "core_rev": TEST_CORE_REV, "reset": "power-on", "crash": 0, "rollback": 0},
        "boot_clean_2",
    )
    assert iss_reg.async_get_issue(DOMAIN, crash_id) is None
    assert iss_reg.async_get_issue(DOMAIN, rollback_id) is None

    post_delay_cbs: list[Callable[[datetime], None]] = []

    def _capture_reconnect_later(
        _hass: Any, _delay: float, action: Callable[[datetime], None]
    ) -> Callable[[], None]:
        post_delay_cbs.append(action)
        return lambda: None

    coord.presence.active_area_id = "living_room"
    assert coord.presence.ble_tracker is not None
    coord.presence.ble_tracker.current_area_id = "kitchen"
    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later",
        side_effect=_capture_reconnect_later,
    ):
        await coord.transport.async_handle_reconnect()
    assert (coord.presence.active_area_id, len(post_delay_cbs)) == ("living_room", 1)

    push_slots_spy = AsyncMock()
    coord.presence.on_area_changed_push_slots = push_slots_spy
    coord.presence.ble_tracker.current_area_id = "bedroom"
    coord.presence.ble_tracker._awaiting_fresh_wake_lock = False
    post_delay_cbs[0](dt_util.utcnow())
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "bedroom" and push_slots_spy.await_count >= 1

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_telemetry_prefs_timer_commands_proto_transport_and_target_matching(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise PIN/display/telemetry/prefs/timer anchors, command failures, proto disconnect aborts, and target matching."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)
    slug = coord.device_slug
    manifest_raw = dict(coord.hardware_manifest)

    assert ble_coord.transport.refresh_pin_session_key() is False
    assert (ble_coord.screen_width, ble_coord.screen_height, ble_coord.screen_corner_r) == (0, 0, 0)
    assert (ble_coord.grid_cols, ble_coord.grid_rows) == (2, 3)

    orig_manifest = coord.runtime.hello_manifest
    try:
        for mf, expected_geom in (
            (
                {"w": 1280, "h": 800, "shape": "square", "corner_r": 0, "grid_cols": 4, "grid_rows": 3},
                (4, 3, 0),
            ),
            ({"w": 1024, "h": 600, "shape": "square"}, (4, 3, 0)),
            ({"w": 720, "h": 720, "shape": "square"}, (3, 3, 0)),
            ({"w": 466, "h": 466, "shape": "circle"}, (2, 3, 233)),
            ({"w": 410, "h": 502, "shape": "rect", "wearable": 1}, (2, 3, 0)),
            ({"w": 410, "h": 502, "shape": "rect", "wearable": 1, "corner_r": 116}, (2, 3, 116)),
            ({"w": 480, "h": 480, "shape": "square", "corner_r": 76}, (2, 3, 76)),
            (None, (2, 3, 0)),
        ):
            coord.runtime.hello_manifest = mf
            assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == expected_geom
        assert (coord.screen_width, coord.screen_height) == (0, 0)
    finally:
        coord.runtime.hello_manifest = orig_manifest

    rev_before, _ = coord.domain_cache.get_shortcuts_payload()
    coord.prefs.update_device_config({**coord.device_data, "pinned_page_titles": {"0": "Deck"}})
    assert coord.cfg.pinned_page_titles == {"0": "Deck"}
    rev_after, frames_after = coord.domain_cache.get_shortcuts_payload()
    assert rev_after == rev_before + 1
    assert json.loads(frames_after[0])["d"]["pinned_page_titles"] == {"0": "Deck"}

    coord.prefs.display_power_state = 0
    coord.prefs.display_brightness_pct = 75
    coord.prefs.apply_display_state("not_numeric", "not_numeric")
    assert (coord.prefs.display_power_state, coord.prefs.display_brightness_pct) == (0, 75)
    coord.prefs.apply_display_state(1, 60)
    assert (coord.prefs.display_power_state, coord.prefs.display_brightness_pct) == (1, 60)
    coord.prefs.apply_display_state(None, 55)
    assert (coord.prefs.display_power_state, coord.prefs.display_brightness_pct) == (1, 55)
    coord.prefs.apply_display_state(0, 50)
    assert coord.prefs.display_power_state == 0

    coord.prefs.apply_device_telemetry({"link_json": "not_a_mapping", "int_ram_free_kb": "bad"})
    assert coord.prefs.device_telemetry["link"] == {}
    assert coord.prefs.device_telemetry["int_ram_free_kb"] is None
    coord.prefs.apply_device_telemetry({"link_json": {"state": "hibernating"}})
    assert coord.transport.entered_hibernate is True
    coord.prefs.apply_device_telemetry({"link_json": {"state": "connected"}})
    assert coord.transport.entered_hibernate is False

    coord.prefs.prefs_seq = 2
    coord.prefs.prefs_key_seq.clear()
    assert coord.prefs.merge_hello_device_prefs(5, {}) is False and coord.prefs.prefs_seq == 5

    await coord.prefs.async_handle_device_hello(
        boot_id="boot_ble_flip",
        manifest_raw=manifest_raw,
        prefs_seq=6,
        dirty_prefs={"ble_beacon_enabled": 0},
    )
    assert coord.presence.native_ble_tracking_enabled is False and coord.presence.ble_tracker is None

    assert await coord.prefs.async_update_device_prefs({}, force_bump=False) == {}
    cur_vol = coord.get_device_pref("alert_volume")
    target_min_seq = coord.prefs.prefs_seq + 5
    await coord.prefs.async_update_device_prefs(
        {"alert_volume": cur_vol}, min_next_seq=target_min_seq, force_bump=True
    )
    assert coord.prefs.prefs_seq >= target_min_seq
    assert coord.prefs.prefs_key_seq["alert_volume"] == coord.prefs.prefs_seq

    await coord.prefs.async_update_device_prefs({"screensaver_style": "photo_frame"})
    assert coord.get_device_pref("screensaver_style") == "photo_frame"
    await coord.prefs.async_update_device_prefs({CONF_BLE_BEACON_ENABLED: True})
    assert coord.presence.native_ble_tracking_enabled is True and coord.presence.ble_tracker is not None

    seq_before_empty = coord.prefs.prefs_seq
    await coord.prefs.async_handle_set_device_prefs(seq_before_empty, None)
    assert coord.prefs.prefs_seq == seq_before_empty
    await hass.async_block_till_done()

    coord.prefs.handle_timer_alarm_state(True, False, 10, False)
    assert isinstance(coord.prefs.timer_ends_at_dt, datetime)
    assert coord.prefs.timer_ends_at_dt.tzinfo is not None and coord.prefs.timer_ends_at_utc != ""
    coord.prefs.timer_anchor_mono = time.monotonic() - 25.0
    assert coord.prefs.current_timer_remaining_sec == 0

    coord.prefs.handle_timer_alarm_state(False, True, 8, False)
    assert coord.prefs.timer_ends_at_dt is None and coord.prefs.timer_ends_at_utc == ""
    assert coord.prefs.current_timer_remaining_sec == 8

    coord.prefs.handle_timer_alarm_state(False, False, 0, False)
    assert coord.prefs.timer_ends_at_dt is None and coord.prefs.current_timer_remaining_sec == 0

    calls = get_service_calls(hass)
    calls.clear()
    await coord.prefs.async_set_screen_light(turn_on=True, brightness_pct=None)
    assert any(
        c.domain == "esphome"
        and c.service == f"{slug}_latter_device_command"
        and c.data.get("command") == "wake_screen"
        for c in calls
    )

    assert await ble_coord.transport.async_send_device_command("find_my", raise_if_offline=False) is False
    with pytest.raises(HomeAssistantError):
        await ble_coord.transport.async_send_device_command("find_my", raise_if_offline=True)

    def _raise_cmd(_call: Any) -> None:
        raise RuntimeError("esphome api error")

    mock_service(hass, "esphome", f"{slug}_latter_device_command", handler=_raise_cmd)
    assert await coord.transport.async_send_device_command("find_my", raise_if_offline=False) is False
    with pytest.raises(HomeAssistantError) as err_info:
        await coord.transport.async_send_device_command("find_my", raise_if_offline=True)
    assert err_info.value.translation_placeholders is not None
    assert err_info.value.translation_placeholders["command"] == "find_my"
    mock_service(hass, "esphome", f"{slug}_latter_device_command")

    rst_ent = f"button.{slug}_actions_restart_device"
    hass.states.async_set(rst_ent, "unknown")
    press_calls = mock_service(hass, "button", "press")
    with patch("custom_components.latter.coordinator.protocol_transport.esphome_service", return_value=None):
        assert await coord.transport.async_send_device_command("restart") is True
    assert press_calls and press_calls[-1].data[ATTR_ENTITY_ID] == rst_ent

    mock_service(hass, "esphome", f"{slug}_latter_set_beacon_uuid", handler=_raise_cmd)
    await coord.transport.async_push_beacon_uuid()
    mock_service(hass, "esphome", f"{slug}_latter_set_beacon_uuid")

    push_svc = f"{slug}_latter_push_v1"

    def _disconnect_after_first(_call: Any) -> None:
        set_esphome_available(hass, slug, False)

    def _disconnect_and_raise(_call: Any) -> None:
        set_esphome_available(hass, slug, False)
        raise RuntimeError("socket closed")

    mock_service(hass, "esphome", push_svc, handler=_disconnect_after_first)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    assert list(coord.transport.last_pushed_proto.keys()) == ["device_prefs"]

    mock_service(hass, "esphome", push_svc, handler=_disconnect_and_raise)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    assert coord.transport.last_pushed_proto == {}

    mock_service(hass, "esphome", push_svc, handler=_disconnect_after_first)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    assert (
        await async_push_chunked_domain_frames(
            coord, push_svc, "shortcuts", ("frame_1", "frame_2"), coord.transport.last_pushed_proto
        )
        is False
    )
    assert coord.transport.last_pushed_proto == {}
    mock_service(hass, "esphome", push_svc, handler=_disconnect_and_raise)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    assert (
        await async_push_chunked_domain_frames(
            coord, push_svc, "shortcuts", ("frame_1",), coord.transport.last_pushed_proto
        )
        is False
    )
    assert coord.transport.last_pushed_proto == {}
    set_esphome_available(hass, slug, True)
    mock_service(hass, "esphome", push_svc)

    coord._cached_shortcuts_payload = None
    first_sc = coord.domain_cache.get_shortcuts_payload()
    assert coord.domain_cache.get_shortcuts_payload() is first_sc

    hass.states.async_set("automation.bear", "on", {"friendly_name": "Bear"})
    resolved_auto = resolve_shortcut_wire_items(
        hass,
        [
            {
                "kind": "entity",
                "target": "automation.bear",
                "action": "trigger",
                "icon": "mdi:teddy-bear",
                "confirm": True,
            },
            {"kind": "entity", "target": "automation.bear", "action": "toggle", "icon": "mdi:teddy-bear"},
        ],
        max_len=8,
    )
    assert (resolved_auto[0]["state"], resolved_auto[1]["state"]) == (-1, 1)

    coord.presence.active_area_id = None
    apply_stored_runtime(
        coord,
        {
            "active_area_id": "kitchen",
            "current_wallpaper": "preset:ocean_waves",
            "current_screensaver_photo": "preset:mars_crater",
        },
    )
    assert coord.presence.active_area_id == "kitchen"
    assert coord.visuals.current_wallpaper == "preset:ocean_waves"
    assert coord.visuals.current_screensaver_photo == "preset:mars_crater"

    hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE)
    await hass.async_block_till_done()

    await seed_ble_proxies(hass)
    ensure_area(hass, "Garage", area_id="garage")
    update_subentry_fields(hass, entry, coord, {CONF_DEFAULT_AREA: "", CONF_BLE_BEACON_ENABLED: True})
    coord.presence.active_area_id = "garage"
    init_startup_speaker_and_area(coord)
    assert coord.presence.active_area_id != "garage"

    with (
        patch("custom_components.latter.coordinator.core.get_latter_system", return_value=None),
        patch.object(coord.domain_cache, "async_refresh_weather_forecast", new_callable=AsyncMock) as wx_mock,
        patch.object(coord.domain_cache, "async_refresh_calendar_agenda", new_callable=AsyncMock) as cal_mock,
    ):
        await coord._async_sync_startup_feeds()
    assert (wx_mock.await_count, cal_mock.await_count) == (1, 1)

    coord.presence.on_ble_address_matched("   ")
    coord.presence.on_ble_address_matched("aa:bb:cc:11:22:33")
    before_list = list(coord.presence.matched_ble_addresses)
    coord.presence.on_ble_address_matched("AA:BB:CC:11:22:33")
    assert coord.presence.matched_ble_addresses == before_list

    assert match_coordinator_target(hass, [coord], None) is coord
    assert match_coordinator_target(hass, [coord, ble_coord], "") is None
    via_child = register_device(
        hass,
        config_entry_id=entry.entry_id,
        identifiers={("other_domain", "child_via_esp")},
        name="Child Via ESP",
        via_device_id=coord.esphome_device_id,
        entry_domain=DOMAIN,
    )
    assert match_coordinator_target(hass, [coord], via_child.id) is coord

    ring_unsub_called = False

    def _ring_unsub() -> None:
        nonlocal ring_unsub_called
        ring_unsub_called = True

    coord.intercom.replace_doorbell_ring_unsub(_ring_unsub)
    bg_task = coord.create_background_task(asyncio.sleep(60), "cov_intercom_bg")
    coord.async_cleanup()
    await hass.async_block_till_done()
    assert ring_unsub_called is True and bg_task.cancelled()

    coord.transport.rpc_receiver = None
    with patch(
        "custom_components.latter.coordinator.core.async_audit_coordinator_health",
        wraps=async_audit_coordinator_health,
    ) as setup_audit_spy:
        await coord.async_setup()
    assert setup_audit_spy.called and coord.transport.rpc_receiver is not None

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_coordinator_runtime_write_gating_options_race_and_caches(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify runtime snapshot write gating, options race fix, entity cache, hub_sync no-op, and device group cache."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug

    snap_initial = build_persisted_snapshot(coord)
    assert "rev" not in snap_initial
    coord.runtime.seed_snapshot(snap_initial)
    with patch.object(coord.runtime.store, "async_delay_save") as delay_save_spy:
        coord.media.last_media_position = 42.0
        coord.domain_cache.apply_weather_snapshot(None, None)
        coord.async_notify_listeners()
        assert build_persisted_snapshot(coord)["last_media_position"] == snap_initial["last_media_position"]
        assert delay_save_spy.call_count == 0

        coord.media.sync_persisted_media_position()
        assert build_persisted_snapshot(coord)["last_media_position"] == 42.0
        coord.schedule_persist_runtime_state()
        assert delay_save_spy.call_count == 1

    coord.prefs.update_device_config(dict(coord.device_data))
    await hass.async_block_till_done()
    with patch.object(
        hass.config_entries, "async_update_subentry", wraps=hass.config_entries.async_update_subentry
    ) as sub_spy:
        coord.prefs.update_device_config(dict(coord.device_data))
        assert sub_spy.call_count == 0

    with patch.object(coord.prefs, "async_apply_options", wraps=coord.prefs.async_apply_options) as apply_spy:
        await coord.prefs.async_update_device_prefs({"bedtime_active": True})
        await hass.async_block_till_done()
        assert coord.prefs.applied_options_snapshot == coord.prefs.capture_options_snapshot()
        assert apply_spy.call_count == 0

    idx = get_area_state_index(hass)
    coord.invalidate_bound_entity_cache()
    with patch.object(er, "async_entries_for_device", wraps=er.async_entries_for_device) as er_spy:
        _ = coord.device_entity("sensor", "system_rpc_outbox")
        _ = coord.device_state("sensor", "system_rpc_outbox")
        _ = coord.transport.is_device_online()
        assert er_spy.call_count == 1
        idx.rebuild()
        _ = coord.device_entity("sensor", "system_rpc_outbox")
        assert er_spy.call_count == 2

    esp_dev = dr.async_get(hass).async_get(coord.esphome_device_id)
    assert esp_dev is not None
    with patch.object(
        dr, "async_entries_for_config_entry", wraps=dr.async_entries_for_config_entry
    ) as dr_spy:
        found_entry = _esphome_entry_for_device(hass, esp_dev)
        assert found_entry is not None and found_entry.domain == "esphome"
        assert dr_spy.call_count == 0

    _, changed_first = await async_save_global_config(hass, {CONF_BROADCAST_PHRASES: ["Dinner is ready"]})
    if changed_first:
        await async_broadcast_global_config(hass, changed_first)
    with patch.object(coord.prefs, "async_on_global_config_updated", new_callable=AsyncMock) as broadcast_spy:
        _, changed_repeat = await async_save_global_config(
            hass, {CONF_BROADCAST_PHRASES: ["Dinner is ready"]}
        )
        assert changed_repeat == set() and broadcast_spy.await_count == 0

    groups_a = get_device_groups(hass)
    assert groups_a
    first_id = groups_a[0]["id"]
    groups_a[0]["name"] = "Mutated In Caller"
    groups_b = get_device_groups(hass)
    assert groups_b[0]["id"] == first_id and groups_b[0]["name"] != "Mutated In Caller"

    custom_group = {
        "id": "custom_bench",
        "name": "Custom Bench",
        "icon": "mdi:desktop-classic",
        "device_config": {},
    }
    _, changed_groups = await async_save_global_config(hass, {CONF_DEVICE_GROUPS: [*groups_b, custom_group]})
    if changed_groups:
        await async_broadcast_global_config(hass, changed_groups)
    assert any(g["id"] == "custom_bench" for g in get_device_groups(hass))

    register_entity(hass, "sensor.precise_temp", platform="esphome", original_name="Precise Temp")
    er.async_get(hass).async_update_entity_options("sensor.precise_temp", "sensor", {"display_precision": 1})
    hass.states.async_set("sensor.precise_temp", "72.345", {"unit_of_measurement": "°F"})
    sc_items = resolve_shortcut_wire_items(
        hass, [{"kind": "entity", "target": "sensor.precise_temp"}], max_len=4
    )
    assert sc_items[0]["value_text"] == "72.3 °F"

    tl_eid = f"timer_list.{slug}_timers"
    register_entity(
        hass,
        tl_eid,
        platform="esphome",
        config_entry_id=f"esp_entry_{slug}",
        device_id=coord.esphome_device_id,
        unique_id=f"{slug}-timer_list",
    )
    coord.runtime.last_boot_id = "boot_a"
    coord.prefs.slot_timer_ids.clear()

    def _create_timer_rotated(_call: Any) -> dict[str, Any]:
        coord.runtime.last_boot_id = "boot_b"
        return {tl_eid: {"timer_id": "stale_t1"}}

    mock_service(
        hass,
        "timer_list",
        "create_timer",
        _create_timer_rotated,
        supports_response=SupportsResponse.OPTIONAL,
    )
    await async_execute_timer_action(
        coord, action="start", slot=0, timer_id="", duration_sec=60, delta_sec=0, name="Pasta"
    )
    assert coord.prefs.slot_timer_ids == {}
    assert hass.states.get(f"sensor.{slug}_timer_ends") is not None
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_selective_domain_caches_diff_gated_sync_and_stream_limits(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 15s domain cache TTLs, diff-gated global/device sync, selective domain invalidation, and stream caps."""
    assert (_AREA_CACHE_TTL_S, REMOTE_CACHE_TTL_S, MEDIA_CACHE_TTL_S) == (15.0, 15.0, 15.0)
    assert STUDIO_LIMITS["intercom_calls_max"] == 4
    assert MAX_TOTAL_STREAM_SUBSCRIBERS == STUDIO_LIMITS["camera_stream_subscribers_max"] == 32
    assert MAX_STREAM_SUBSCRIBERS_PER_DEVICE == STUDIO_LIMITS["camera_stream_subscribers_per_device_max"] == 4

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        with (
            patch.object(coord, "bind_all_listeners") as spy_bind,
            patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as spy_wp,
            patch.object(coord.visuals, "bind_screensaver_cycle_timer") as spy_ss,
            patch.object(coord.domain_cache, "invalidate") as spy_inv,
        ):
            await coord.prefs.async_on_global_config_updated({"ignored_discovered_devices"})
        assert (spy_bind.call_count, spy_wp.call_count, spy_ss.call_count, spy_inv.call_count) == (
            0,
            0,
            0,
            0,
        )

        with (
            patch.object(coord, "bind_all_listeners") as spy_bind2,
            patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as spy_wp2,
            patch.object(coord.visuals, "bind_screensaver_cycle_timer") as spy_ss2,
            patch.object(coord.domain_cache, "invalidate") as spy_inv2,
        ):
            coord.prefs.update_device_config({**coord.device_data, "home_show_date": False})
            await coord.prefs.async_apply_options()
        assert (spy_bind2.call_count, spy_wp2.call_count, spy_ss2.call_count, spy_inv2.call_count) == (
            0,
            0,
            0,
            1,
        )
        assert set(spy_inv2.call_args.args) == {"device_prefs"}

        coord.domain_cache.get_area_telemetry_payload()
        coord.domain_cache.get_home_hub_catalog_payload()
        coord.domain_cache.get_home_hub_live_payload()
        coord.domain_cache.get_active_media_payload()
        coord.domain_cache.get_remote_catalog_payload()
        coord.domain_cache.get_remote_live_payload()

        for dom in (
            "area_telemetry",
            "home_hub_catalog",
            "home_hub_live",
            "active_media",
            "remote_catalog",
            "remote_live",
        ):
            assert coord.domain_cache.get_payload(dom) is not None

        coord.domain_cache.invalidate("active_media")
        assert coord.domain_cache.get_payload("active_media") is None
        for dom in (
            "area_telemetry",
            "home_hub_catalog",
            "home_hub_live",
            "remote_catalog",
            "remote_live",
        ):
            assert coord.domain_cache.get_payload(dom) is not None

        coord.domain_cache.invalidate("shortcuts")
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        coord.domain_cache.invalidate("area_telemetry")
        assert coord.domain_cache.get_payload("area_telemetry") is None
        assert coord.domain_cache.get_payload("remote_live") is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calendar_window_coalescing_inflight_and_hub_fanout(hass: Any, setup_latter_hub: Any) -> None:
    """Verify identical calendar windows coalesce both in-flight and across multi-Device hub refresh."""
    entry, sys_obj, coord_a = await setup_latter_hub(hass)
    try:
        _, coord_b = await add_device_subentry(
            hass,
            entry,
            slug="kitchen_panel",
            mac="aa:bb:cc:dd:ee:02",
            name="Kitchen Panel",
            area_id="living_room",
            stationary=1,
            w=720,
            h=720,
            shape="square",
            subentry_id="sub_kitchen",
        )
        coord_a.prefs.update_device_config({**coord_a.device_data, "calendar_lookahead_days": "14"})
        coord_b.prefs.update_device_config({**coord_b.device_data, "calendar_lookahead_days": "14"})

        get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.home"]
        hass.states.async_set("calendar.home", "off", {"friendly_name": "Home"})

        fetch_count = 0
        start_d = date(2026, 12, 28)
        end_d = start_d + timedelta(days=14)

        async def _fake_get_events(_call: Any) -> dict[str, Any]:
            nonlocal fetch_count
            fetch_count += 1
            await asyncio.sleep(0)
            return {
                "calendar.home": {
                    "events": [
                        {
                            "uid": "evt_1",
                            "summary": "Standup",
                            "start": f"{start_d.isoformat()}T09:00:00-08:00",
                            "end": f"{start_d.isoformat()}T09:30:00-08:00",
                        }
                    ]
                }
            }

        hass.services.async_register("calendar", "get_events", _fake_get_events, supports_response="only")

        res_a, res_b = await asyncio.gather(
            async_fetch_calendar_window(hass, ["calendar.home"], start_d, end_d),
            async_fetch_calendar_window(hass, ["calendar.home"], start_d, end_d),
        )
        assert fetch_count == 1
        assert len(res_a) == 1 and len(res_b) == 1 and res_a[0]["summary"] == "Standup"

        fetch_count = 0
        await sys_obj.async_refresh_calendar_agenda()
        await flush_debouncers(hass)
        assert fetch_count == 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_weather_state_tick_throttles_forecasts_and_twice_daily_fallback(
    hass: Any, setup_latter_hub: Any
) -> None:
    """State ticks reuse <900s forecasts and support FORECAST_TWICE_DAILY fallback."""
    entry, sys_obj, _coord = await setup_latter_hub(hass)
    hass.states.async_set(
        "weather.home",
        "cloudy",
        {
            "temperature": 18.0,
            "supported_features": int(WeatherEntityFeature.FORECAST_TWICE_DAILY),
        },
    )
    fc_calls: list[dict[str, Any]] = []

    def _mock_forecasts(call: Any) -> dict[str, Any]:
        fc_calls.append(dict(call.data))
        return {
            "weather.home": {
                "forecast": [
                    {
                        "datetime": "2026-12-20T12:00:00+00:00",
                        "is_daytime": True,
                        "condition": "sunny",
                        "temperature": 21.0,
                    },
                    {
                        "datetime": "2026-12-20T22:00:00+00:00",
                        "is_daytime": False,
                        "condition": "clear-night",
                        "temperature": 11.0,
                    },
                ]
            }
        }

    hass.services.async_register("weather", "get_forecasts", _mock_forecasts, supports_response="only")
    sys_obj.set_global_config_for_test = None
    with patch.object(
        type(sys_obj), "weather_entity", new_callable=lambda: property(lambda _s: "weather.home")
    ):
        await sys_obj.async_refresh_weather_forecast()
        assert len(fc_calls) == 1 and fc_calls[0]["type"] == "twice_daily"
        assert (sys_obj.weather_snapshot[1]["high"], sys_obj.weather_snapshot[1]["low"]) == (
            21.0,
            11.0,
        )

        hass.states.async_set(
            "weather.home",
            "sunny",
            {
                "temperature": 19.5,
                "supported_features": int(WeatherEntityFeature.FORECAST_TWICE_DAILY),
            },
        )
        await sys_obj.async_refresh_weather_forecast(state_tick_only=True)
        assert len(fc_calls) == 1
        assert (sys_obj.weather_snapshot[1]["temperature"], sys_obj.weather_snapshot[1]["high"]) == (
            19.5,
            21.0,
        )
    assert await hass.config_entries.async_unload(entry.entry_id) is True
