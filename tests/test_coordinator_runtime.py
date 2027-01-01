"""Comprehensive real-HA coverage tests for `coordinator` package collaborators and `LatterCoordinator`."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date, datetime, timedelta
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_CORE_CONFIG_UPDATE,
    STATE_PLAYING,
)
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter import _async_update_listener
from custom_components.latter.areas.telemetry import _AREA_CACHE_TTL_S
from custom_components.latter.backup import _async_apply_device_snapshot_to_coordinator
from custom_components.latter.cameras.stream_hub import (
    MAX_STREAM_SUBSCRIBERS_PER_DEVICE,
    MAX_TOTAL_STREAM_SUBSCRIBERS,
)
from custom_components.latter.const import (
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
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
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator import device_sync
from custom_components.latter.coordinator.area_follow import LatterAreaFollowController
from custom_components.latter.coordinator.core import (
    LatterCoordinator,
    _normalize_hmac_secret,
    match_coordinator_target,
)
from custom_components.latter.coordinator.device_sync import init_startup_speaker_and_area
from custom_components.latter.coordinator.hello_manifest import (
    _parse_nonneg_kb,
    apply_device_health_update,
    compute_changed_pref_keys,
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
from custom_components.latter.feeds import async_fetch_calendar_window
from custom_components.latter.groups.device_groups import async_reset_device, get_device_groups
from custom_components.latter.hub_registry import (
    async_save_global_config,
    get_area_state_index,
    get_global_config,
)
from custom_components.latter.identity import _esphome_entry_for_device
from custom_components.latter.media.state_payload import _CACHE_TTL_S as MEDIA_CACHE_TTL_S
from custom_components.latter.protocol_codec import parse_bool
from custom_components.latter.protocol_specs import STUDIO_LIMITS
from custom_components.latter.remotes import _PAYLOAD_CACHE_TTL_S as REMOTE_CACHE_TTL_S
from custom_components.latter.repairs_keys import (
    ISSUE_CRASHED,
    ISSUE_ROLLED_BACK,
    device_health_issue_id,
)
from custom_components.latter.select import LatterDeviceGroupSelect
from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher
from custom_components.latter.system_hub import async_broadcast_global_config
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    ensure_area,
    flush_debouncers,
    get_service_calls,
    make_subentry,
    mock_service,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_ble_proxies,
)


def _update_subentry_fields(
    hass: Any, entry: Any, coord: LatterCoordinator, updates: dict[str, Any]
) -> None:
    """Update raw subentry fields directly on HA ConfigEntries without triggering background reloads."""
    merged = {**coord.device_data, **updates}
    hass.config_entries.async_update_subentry(entry, coord.live_subentry(), data=merged)
    coord.prefs.applied_options_snapshot = coord.prefs.capture_options_snapshot()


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
        # 1) First BLE-driven move starts dwell timer (`DWELL`)
        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="kitchen",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert ctrl.pending_area_id == "kitchen"
        assert len(scheduled) == 1

        # 2) Repeat move for same pending Area returns early (`PENDING`) without rescheduling
        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="kitchen",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert len(scheduled) == 1
        assert ctrl.pending_area_id == "kitchen"

        # 3) Non-Area token (`away`) cancels dwell timer and returns early (`IGNORE`)
        ctrl.schedule_or_commit(
            esphome_device_id=esp_dev.id,
            target_area_id="away",
            ble_driven=True,
            dwell_s=5,
            is_allowed_cb=lambda: True,
        )
        assert ctrl.pending_area_id is None
        assert unsub_calls == [0]

        # 4) Schedule dwell to kitchen, advance due_at, and invoke `_commit_dwell_sync`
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
        assert updated_dev is not None
        assert updated_dev.area_id == "kitchen"
        assert ctrl.last_area_follow_write is not None
        assert ctrl.last_area_follow_write["to_area"] == "kitchen"
        assert ctrl.pending_area_id is None

        # 5) Dwell commit skipped cleanly when `is_allowed_cb` returns False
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
        runtime.store,
        "async_load",
        new_callable=AsyncMock,
        side_effect=OSError("disk unreadable"),
    ):
        loaded = await runtime.async_load()
    assert loaded == {}

    is_new_boot, parsed = runtime.apply_device_hello("boot_hex_01", {"invalid": 1})
    assert is_new_boot is True
    assert parsed is None
    assert runtime.hello_manifest == {}
    assert runtime.last_boot_id == "boot_hex_01"

    # Re-sending same boot ID reports is_new_boot=False
    is_new_again, parsed_again = runtime.apply_device_hello("boot_hex_01", None)
    assert is_new_again is False
    assert parsed_again is None


async def test_core_pure_helpers_and_option_fallbacks(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise pure helpers, listener/task fallbacks, manifest/CSV/BLE option error branches."""
    # Pure module-level helpers
    assert _normalize_hmac_secret(b"\x01\x02") == b"\x01\x02"
    assert _normalize_hmac_secret("deadbeef") == b"\xde\xad\xbe\xef"
    assert _normalize_hmac_secret("not-valid-hex!") == b"not-valid-hex!"
    assert parse_bool(True) is True
    assert parse_bool("yes") is True
    assert parse_bool("on") is True
    assert parse_bool("0") is False
    assert _parse_nonneg_kb("128.4") == 128
    assert _parse_nonneg_kb(-10) is None
    assert _parse_nonneg_kb("not_a_number") is None

    # `compute_changed_pref_keys` invalid CSV fallbacks for tools_items & games_items
    changed_invalid = compute_changed_pref_keys(
        {CONF_TOOLS_ITEMS: "invalid_tool", CONF_GAMES_ITEMS: "invalid_game"},
        {CONF_TOOLS_ITEMS: "also_invalid", CONF_GAMES_ITEMS: "still_invalid"},
    )
    assert CONF_TOOLS_ITEMS not in changed_invalid
    assert CONF_GAMES_ITEMS not in changed_invalid

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)

    # `_initial_brightness_pct` invalid float fallback
    with patch(
        "custom_components.latter.coordinator.hello_prefs.resolve_device_pref_value",
        return_value="not_a_number",
    ):
        assert coord.prefs._initial_brightness_pct() == 80

    # `create_background_task` uses `entry.async_create_background_task`
    bg_task = coord.create_background_task(asyncio.sleep(0), "cov_bg_task")
    await bg_task
    assert bg_task.done()

    # `replace_area_listener_unsubs` partial update & no-arg full clear
    unsub_log: list[str] = []
    coord.presence.replace_area_listener_unsubs(alarm=lambda: unsub_log.append("alarm"))
    coord.presence.replace_area_listener_unsubs()
    assert unsub_log == ["alarm"]

    # `replace_doorbell_ring_unsub` invokes previous callback on replacement
    ring_unsubs: list[str] = []
    coord.intercom.replace_doorbell_ring_unsub(lambda: ring_unsubs.append("first"))
    coord.intercom.replace_doorbell_ring_unsub(lambda: ring_unsubs.append("second"))
    coord.intercom.replace_doorbell_ring_unsub(None)
    assert ring_unsubs == ["first", "second"]

    # `url_signer`, `epoch`, `get_lan_base_url`
    assert coord.transport.url_signer is coord.transport.url_signer
    assert coord.transport.epoch == coord.transport.packer.epoch
    assert coord.transport.get_lan_base_url().startswith("http")

    # `device_mac` fallback via bound ESPHome device connections when `mac` omitted in subentry
    orig_mac = coord.device_data.get("mac")
    _update_subentry_fields(hass, entry, coord, {"mac": ""})
    assert coord.device_mac == dr.format_mac("aa:bb:cc:dd:ee:01")
    _update_subentry_fields(hass, entry, coord, {"mac": orig_mac})

    # Manifest-backed slot capacity & media dimension fallbacks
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

    # Invalid CSV option fallbacks
    _update_subentry_fields(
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
    assert coord.prefs.area_categories_csv == DEFAULT_AREA_CATEGORIES
    assert coord.prefs.home_categories_csv == DEFAULT_HOME_CATEGORIES
    assert coord.prefs.tools_items_csv == DEFAULT_TOOLS_ITEMS
    assert coord.prefs.games_items_csv == DEFAULT_GAMES_ITEMS
    assert coord.prefs.activity_sources_csv == DEFAULT_ACTIVITY_SOURCES
    assert coord.presence.ble_ref_power is None
    assert coord.presence.area_follow_dwell_s == DEFAULT_AREA_FOLLOW_DWELL_S

    # Global config malformed values & weather_entity getter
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

    assert coord.prefs.custom_colors == []
    assert coord.prefs.broadcast_phrases == []
    assert coord.prefs.remote_groups == []
    assert coord.prefs.weather_entity == "weather.home"
    assert coord.presence.ble_scanner_offsets == {}
    assert coord.presence.ble_area_signatures == {}
    assert coord.presence.ble_attenuation == DEFAULT_BLE_ATTENUATION
    assert coord.presence.ble_max_radius_m == DEFAULT_BLE_MAX_RADIUS_M
    assert coord.presence.ble_max_velocity_mps == DEFAULT_BLE_MAX_VELOCITY_MPS
    assert coord.presence.ble_away_timeout_s == DEFAULT_BLE_AWAY_TIMEOUT_S

    # `ble_scanner_offsets` blank key + invalid numeric value + valid offset
    gcfg[CONF_BLE_SCANNER_OFFSETS] = {
        "   ": 2.0,
        "AA:BB:CC:00:00:11": "not_a_float",
        "AA:BB:CC:00:00:22": 0.0,
        "AA:BB:CC:00:00:33": 4.5,
    }
    assert coord.presence.ble_scanner_offsets == {"AA:BB:CC:00:00:33": 4.5}

    gcfg[CONF_WEATHER_ENTITY] = ""
    assert coord.prefs.weather_entity is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wallpaper_and_screensaver_pools_timers_and_apply_options(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise wallpaper/screensaver pool fallbacks, rotation interval ticks, and `async_apply_options` pruning."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)

    # `wallpaper_mode` defaults to `"off"` when mode empty even if source is populated
    _update_subentry_fields(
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

    # `set_configured_wallpaper_source` records configured source
    coord.visuals.set_configured_wallpaper_source("preset:ocean_waves")
    assert coord.visuals.configured_wallpaper_source_applied == "preset:ocean_waves"

    # `wallpaper_source` fallback to `cfg_src` then `pool[0]`
    _update_subentry_fields(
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

    _update_subentry_fields(hass, entry, coord, {CONF_WALLPAPER_SOURCE: "preset:nonexistent"})
    assert coord.visuals.wallpaper_source == coord.visuals.resolve_wallpaper_rotation_pool()[0]

    # `ensure_active_wallpaper_for_rotation` clears stale wallpaper when pool is empty
    _update_subentry_fields(hass, entry, coord, {CONF_WALLPAPER_MODE: "off"})
    coord.visuals.current_wallpaper = "preset:ocean_waves"
    assert coord.visuals.ensure_active_wallpaper_for_rotation() is False
    assert coord.visuals.current_wallpaper == ""

    # Screensaver photo source, URL, BLE tag guard, and stale pruning
    assert ble_coord.visuals.ensure_active_screensaver_photo() is False
    _update_subentry_fields(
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

    _update_subentry_fields(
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

    # `bind_screensaver_cycle_timer` inactive pruning & `mins <= 0` early return
    _update_subentry_fields(
        hass,
        entry,
        coord,
        {"screensaver_style": "Clock", CONF_SCREENSAVER_PHOTO_MODE: "off"},
    )
    coord.visuals.current_screensaver_photo = "preset:orphan"
    coord.visuals.bind_screensaver_cycle_timer()
    assert coord.visuals.current_screensaver_photo == ""

    _update_subentry_fields(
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

    # Capture & invoke `_on_wallpaper_tick` and `_on_screensaver_tick` deterministically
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

    _update_subentry_fields(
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

    # Trigger `ValueError` branch in `_on_wallpaper_tick` when `cur` is absent from `tick_pool`
    with patch.object(
        coord.visuals,
        "resolve_wallpaper_rotation_pool",
        side_effect=[["preset:ocean_waves", "preset:mars_crater"], ["preset:wheat_field"]],
    ):
        coord.visuals.current_wallpaper = "preset:wheat_field"
        wp_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_wallpaper == "preset:ocean_waves"

    # Trigger `len(tick_pool) < 2` early return in `_on_wallpaper_tick`
    _update_subentry_fields(hass, entry, coord, {CONF_WALLPAPER_MODE: "off"})
    wp_ticks[0](dt_util.utcnow())

    # Screensaver tick: shuffle=True, shuffle=False, ValueError fallback, small pool, inactive
    _update_subentry_fields(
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
    # [B-4] Photo Frame rotation skips when display_power_state != 1 (not in screensaver)
    coord.prefs.display_power_state = 0
    before_idle = coord.visuals.current_screensaver_photo
    ss_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_screensaver_photo == before_idle

    coord.prefs.display_power_state = 1
    before_shuffle = coord.visuals.current_screensaver_photo
    ss_ticks[0](dt_util.utcnow())
    assert coord.visuals.current_screensaver_photo != before_shuffle

    _update_subentry_fields(hass, entry, coord, {CONF_SCREENSAVER_SHUFFLE: False})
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

    _update_subentry_fields(hass, entry, coord, {CONF_SCREENSAVER_PHOTO_MODE: "off"})
    ss_ticks[0](dt_util.utcnow())

    _update_subentry_fields(hass, entry, coord, {"screensaver_style": "Clock"})
    ss_ticks[0](dt_util.utcnow())

    # `async_apply_options` resets changed wallpaper source & stale screensaver photo
    _update_subentry_fields(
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
    await coord.async_apply_options()
    assert coord.visuals.current_wallpaper == "preset:sahara_dunes"
    assert coord.visuals.current_screensaver_photo in coord.visuals.resolve_screensaver_photo_pool()

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_area_ble_registry_sync_rename_and_reconnect_flows(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise BLE auto-switch gate, Area media handoff, rename/Area sync, health issues, and reconnect."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)

    # 1) `_async_on_native_ble_area_detected` when `ble_auto_switch_enabled=False`
    _update_subentry_fields(hass, entry, coord, {CONF_BLE_AUTO_SWITCH: False})
    prev_area = coord.presence.active_area_id
    coord.presence.on_native_ble_area_detected("kitchen", "AA:BB:CC:00:00:22")
    assert coord.presence.active_area_id == prev_area
    _update_subentry_fields(hass, entry, coord, {CONF_BLE_AUTO_SWITCH: True})

    # 2) `async_set_active_area` unknown Area early return & Media handoff with transfer_queue=True
    coord.async_set_active_area("nonexistent_area_999")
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
    hass.states.async_set(
        "media_player.kitchen_ma_speaker",
        "idle",
        {"friendly_name": "Kitchen MA Speaker"},
    )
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
    coord.async_set_active_area("kitchen", handoff_media=True, sync_device_registry=True)
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "kitchen"
    assert coord.media.active_speaker == "media_player.kitchen_ma_speaker"

    # 3) `sync_ha_device_name` missing device & blank name early returns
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

    # 4) `on_ha_entity_renamed` early return, MA/active_speaker migration, & audit error catch
    assert device_sync.on_ha_entity_renamed(ble_coord, "media_player.a", "media_player.b") is False
    assert device_sync.on_ha_entity_renamed(coord, "media_player.same", "media_player.same") is False

    from custom_components.latter.repairs import async_audit_coordinator_health

    _update_subentry_fields(
        hass, entry, coord, {CONF_MA_PLAYER_ENTITY: "media_player.ma_old"}
    )
    with patch(
        "custom_components.latter.coordinator.device_sync.async_audit_coordinator_health",
        wraps=async_audit_coordinator_health,
    ) as rename_audit_spy:
        migrated = device_sync.on_ha_entity_renamed(
            coord, "media_player.ma_old", "media_player.ma_new"
        )
    assert migrated is True
    assert rename_audit_spy.called
    assert coord.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.ma_new"

    # Separate Area speaker rename exercises `active_speaker` runtime migration (2539-2541)
    coord.media.active_speaker = "media_player.area_sonos_old"
    assert coord.media.active_speaker == "media_player.area_sonos_old"
    assert device_sync.on_ha_entity_renamed(
        coord, "media_player.area_sonos_old", "media_player.area_sonos_new"
    ) is True
    assert coord.media.active_speaker == "media_player.area_sonos_new"

    # 5) `on_ha_device_area_updated` BLE tag guard, unchanged guard, & no-lock dynamic fallback
    device_sync.on_ha_device_area_updated(ble_coord, "any_dev", "kitchen")
    coord._last_esp_area = "kitchen"
    device_sync.on_ha_device_area_updated(coord, str(coord.esphome_device_id), "kitchen")

    _update_subentry_fields(
        hass,
        entry,
        coord,
        {CONF_DEFAULT_AREA: "", CONF_BLE_BEACON_ENABLED: True},
    )
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.current_area_id = None
    coord._last_esp_area = "kitchen"
    device_sync.on_ha_device_area_updated(coord, str(coord.esphome_device_id), "bedroom")
    assert coord.presence.active_area_id == "bedroom"
    device_sync.on_ha_device_area_updated(coord, str(coord.esphome_device_id), "")
    assert coord.presence.active_area_id is None

    # 6) `is_transport_unavailable` fallback without `_rpc_receiver` (via `esphome_entry.runtime_data.available`)
    from tests.helpers import set_esphome_available

    orig_ble_recv = ble_coord.transport.rpc_receiver
    orig_dev_recv = coord.transport.rpc_receiver
    try:
        ble_coord.transport.rpc_receiver = None
        assert ble_coord.is_transport_unavailable() is False

        coord.transport.rpc_receiver = None
        set_esphome_available(hass, coord.device_slug, False)
        assert coord.is_transport_unavailable() is True
        set_esphome_available(hass, coord.device_slug, True)
        assert coord.is_transport_unavailable() is False
    finally:
        ble_coord.transport.rpc_receiver = orig_ble_recv
        coord.transport.rpc_receiver = orig_dev_recv

    # 7) `apply_device_health_update` creates crash/rollback issues then clears them on clean boot
    iss_reg = ir.async_get(hass)
    apply_device_health_update(
        coord,
        {
            "w": 466,
            "h": 466,
            "core_rev": TEST_CORE_REV,
            "reset": "panic",
            "crash": 1,
            "rollback": 1,
        },
        "boot_panic_1",
    )
    crash_id = device_health_issue_id(ISSUE_CRASHED, coord.subentry_id)
    rollback_id = device_health_issue_id(ISSUE_ROLLED_BACK, coord.subentry_id)
    assert iss_reg.async_get_issue(DOMAIN, crash_id) is not None
    assert iss_reg.async_get_issue(DOMAIN, rollback_id) is not None

    apply_device_health_update(
        coord,
        {
            "w": 466,
            "h": 466,
            "core_rev": TEST_CORE_REV,
            "reset": "power-on",
            "crash": 0,
            "rollback": 0,
        },
        "boot_clean_2",
    )
    assert iss_reg.async_get_issue(DOMAIN, crash_id) is None
    assert iss_reg.async_get_issue(DOMAIN, rollback_id) is None

    # 8) `_async_handle_reconnect` & `_async_finish_reconnect_post_delay`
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
    # Roaming wake burst holds previous Area until fresh post-delay BLE lock arrives ([A-10])
    assert coord.presence.active_area_id == "living_room"
    assert len(post_delay_cbs) == 1

    push_slots_spy = AsyncMock()
    coord.presence.on_area_changed_push_slots = push_slots_spy
    coord.presence.ble_tracker.current_area_id = "bedroom"
    coord.presence.ble_tracker._awaiting_fresh_wake_lock = False
    post_delay_cbs[0](dt_util.utcnow())
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "bedroom"
    assert push_slots_spy.await_count >= 1

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_telemetry_prefs_timer_commands_proto_transport_and_target_matching(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise PIN/display/telemetry/prefs/timer ticks, command failures, proto abort paths, setup/listeners, and target matching."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    ble_coord = next(c for c in sys_obj.coordinators.values() if c.is_ble_tag)
    slug = coord.device_slug
    manifest_raw = dict(coord.hardware_manifest)

    # 1) PIN session key guard for BLE tag + grid capability trait resolution & shortcuts cache invalidation
    assert ble_coord.transport.refresh_pin_session_key() is False
    assert (ble_coord.screen_width, ble_coord.screen_height, ble_coord.screen_corner_r) == (0, 0, 0)
    assert (ble_coord.grid_cols, ble_coord.grid_rows) == (2, 3)

    orig_manifest = coord.runtime.hello_manifest
    try:
        coord.runtime.hello_manifest = {"w": 1280, "h": 800, "shape": "square", "corner_r": 0, "grid_cols": 4, "grid_rows": 3}
        assert (coord.screen_width, coord.screen_height, coord.screen_corner_r, coord.grid_cols, coord.grid_rows) == (1280, 800, 0, 4, 3)
        coord.runtime.hello_manifest = {"w": 1024, "h": 600, "shape": "square"}
        assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == (4, 3, 0)
        coord.runtime.hello_manifest = {"w": 720, "h": 720, "shape": "square"}
        assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == (3, 3, 0)
        coord.runtime.hello_manifest = {"w": 466, "h": 466, "shape": "circle"}
        assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == (2, 3, 233)
        coord.runtime.hello_manifest = {"w": 410, "h": 502, "shape": "rect", "wearable": 1}
        assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == (2, 3, 0)
        coord.runtime.hello_manifest = {"w": 410, "h": 502, "shape": "rect", "wearable": 1, "corner_r": 116}
        assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == (2, 3, 116)
        coord.runtime.hello_manifest = {"w": 480, "h": 480, "shape": "square", "corner_r": 76}
        assert (coord.grid_cols, coord.grid_rows, coord.screen_corner_r) == (2, 3, 76)
        coord.runtime.hello_manifest = None
        assert (coord.screen_width, coord.screen_height, coord.screen_corner_r, coord.grid_cols, coord.grid_rows) == (0, 0, 0, 2, 3)
    finally:
        coord.runtime.hello_manifest = orig_manifest

    rev_before, _ = coord.domain_cache.get_shortcuts_payload()
    coord.update_device_config({**coord.device_data, "pinned_page_titles": {"0": "Deck"}})
    assert coord.prefs.pinned_page_titles == {"0": "Deck"}
    rev_after, frames_after = coord.domain_cache.get_shortcuts_payload()
    assert rev_after == rev_before + 1
    assert json.loads(frames_after[0])["d"]["pinned_page_titles"] == {"0": "Deck"}

    # 2) `apply_display_state` & `_resolve_next_display_power` edge inputs
    coord.prefs.display_power_state = 0
    coord.prefs.display_brightness_pct = 75
    coord.prefs.apply_display_state("not_numeric", "not_numeric")
    assert coord.prefs.display_power_state == 0
    assert coord.prefs.display_brightness_pct == 75
    coord.prefs.apply_display_state(1, 60)
    assert coord.prefs.display_power_state == 1
    assert coord.prefs.display_brightness_pct == 60
    coord.prefs.apply_display_state(None, 55)
    assert coord.prefs.display_power_state == 1
    assert coord.prefs.display_brightness_pct == 55
    coord.prefs.apply_display_state(0, 50)
    assert coord.prefs.display_power_state == 0

    # 3) `apply_device_telemetry` malformed link mapping & hibernate enter/exit transitions
    coord.prefs.apply_device_telemetry({"link_json": "not_a_mapping", "int_ram_free_kb": "bad"})
    assert coord.prefs.device_telemetry["link"] == {}
    assert coord.prefs.device_telemetry["int_ram_free_kb"] is None

    coord.prefs.apply_device_telemetry({"link_json": {"state": "hibernating"}})
    assert coord.transport.entered_hibernate is True
    coord.prefs.apply_device_telemetry({"link_json": {"state": "connected"}})
    assert coord.transport.entered_hibernate is False

    # 4) `_merge_hello_device_prefs` empty incoming_prefs with prefs_seq > 0 & `ble_beacon_enabled=0` flip
    coord.prefs.prefs_seq = 2
    coord.prefs.prefs_key_seq.clear()
    assert coord.prefs.merge_hello_device_prefs(5, {}) is False
    assert coord.prefs.prefs_seq == 5

    await coord.async_handle_device_hello(
        boot_id="boot_ble_flip",
        manifest_raw=manifest_raw,
        prefs_seq=6,
        dirty_prefs={"ble_beacon_enabled": 0},
    )
    assert coord.presence.native_ble_tracking_enabled is False
    assert coord.presence.ble_tracker is None

    # 5) `async_update_device_prefs` empty no-op, force_bump/min_next_seq, screensaver bind, BLE re-enable
    assert await coord.async_update_device_prefs({}, force_bump=False) == {}
    cur_vol = coord.get_device_pref("alert_volume")
    target_min_seq = coord.prefs.prefs_seq + 5
    await coord.async_update_device_prefs(
        {"alert_volume": cur_vol},
        min_next_seq=target_min_seq,
        force_bump=True,
    )
    assert coord.prefs.prefs_seq >= target_min_seq
    assert coord.prefs.prefs_key_seq["alert_volume"] == coord.prefs.prefs_seq

    await coord.async_update_device_prefs({"screensaver_style": "photo_frame"})
    assert coord.get_device_pref("screensaver_style") == "photo_frame"

    await coord.async_update_device_prefs({CONF_BLE_BEACON_ENABLED: True})
    assert coord.presence.native_ble_tracking_enabled is True
    assert coord.presence.ble_tracker is not None

    # `async_handle_set_device_prefs` empty changes early return
    seq_before_empty = coord.prefs.prefs_seq
    await coord.prefs.async_handle_set_device_prefs(seq_before_empty, None)
    assert coord.prefs.prefs_seq == seq_before_empty
    await hass.async_block_till_done()

    # 6) Timestamp-based timer anchor (`timer_ends_at_dt`) without any 1 Hz HA timer tick
    assert not hasattr(coord, "_unsub_timer_tick")
    coord.prefs.handle_timer_alarm_state(True, False, 10, False)
    assert isinstance(coord.prefs.timer_ends_at_dt, datetime)
    assert coord.prefs.timer_ends_at_dt.tzinfo is not None
    assert coord.prefs.timer_ends_at_utc != ""

    coord.prefs.timer_anchor_mono = time.monotonic() - 25.0
    assert coord.prefs.current_timer_remaining_sec == 0

    coord.prefs.handle_timer_alarm_state(False, True, 8, False)
    assert coord.prefs.timer_ends_at_dt is None
    assert coord.prefs.timer_ends_at_utc == ""
    assert coord.prefs.current_timer_remaining_sec == 8

    coord.prefs.handle_timer_alarm_state(False, False, 0, False)
    assert coord.prefs.timer_ends_at_dt is None
    assert coord.prefs.current_timer_remaining_sec == 0

    # 7) `async_set_screen_light(turn_on=True, brightness_pct=None)` sends `wake_screen`
    calls = get_service_calls(hass)
    calls.clear()
    await coord.prefs.async_set_screen_light(turn_on=True, brightness_pct=None)
    assert any(
        c.domain == "esphome"
        and c.service == f"{slug}_latter_device_command"
        and c.data.get("command") == "wake_screen"
        for c in calls
    )

    # 8) `async_send_device_command`: BLE tag, failing ESPHome service, and `restart` button fallback
    assert await ble_coord.async_send_device_command("find_my", raise_if_offline=False) is False
    with pytest.raises(HomeAssistantError):
        await ble_coord.async_send_device_command("find_my", raise_if_offline=True)

    def _raise_cmd(_call: Any) -> None:
        raise RuntimeError("esphome api error")

    mock_service(hass, "esphome", f"{slug}_latter_device_command", handler=_raise_cmd)
    assert await coord.async_send_device_command("find_my", raise_if_offline=False) is False
    with pytest.raises(HomeAssistantError) as err_info:
        await coord.async_send_device_command("find_my", raise_if_offline=True)
    assert err_info.value.translation_placeholders is not None
    assert err_info.value.translation_placeholders["command"] == "find_my"
    mock_service(hass, "esphome", f"{slug}_latter_device_command")

    rst_ent = f"button.{slug}_actions_restart_device"
    hass.states.async_set(rst_ent, "unknown")
    press_calls = mock_service(hass, "button", "press")
    with patch("custom_components.latter.coordinator.protocol_transport.esphome_service", return_value=None):
        assert await coord.async_send_device_command("restart") is True
    assert press_calls and press_calls[-1].data[ATTR_ENTITY_ID] == rst_ent

    # 9) `async_push_beacon_uuid` swallows service failure
    mock_service(hass, "esphome", f"{slug}_latter_set_beacon_uuid", handler=_raise_cmd)
    await coord.transport.async_push_beacon_uuid()
    mock_service(hass, "esphome", f"{slug}_latter_set_beacon_uuid")

    # 10) `async_push_dirty_proto_domains` & `async_push_chunked_domain_frames` disconnect abort paths
    from tests.helpers import set_esphome_available

    push_svc = f"{slug}_latter_push_v1"

    # Case A: ESPHome transport flips unavailable mid-domain loop
    def _disconnect_after_first(_call: Any) -> None:
        set_esphome_available(hass, slug, False)

    mock_service(hass, "esphome", push_svc, handler=_disconnect_after_first)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    # First domain (`device_prefs`) succeeded before transport flipped unavailable; loop aborted remaining domains
    assert list(coord.transport.last_pushed_proto.keys()) == ["device_prefs"]

    # Case B: service raises while ESPHome transport is unavailable
    def _disconnect_and_raise(_call: Any) -> None:
        set_esphome_available(hass, slug, False)
        raise RuntimeError("socket closed")

    mock_service(hass, "esphome", push_svc, handler=_disconnect_and_raise)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    assert coord.transport.last_pushed_proto == {}

    # Case C: chunked frames abort when ESPHome transport flips unavailable before 2nd frame
    mock_service(hass, "esphome", push_svc, handler=_disconnect_after_first)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    assert await async_push_chunked_domain_frames(coord, push_svc, "shortcuts", ("frame_1", "frame_2"), coord.transport.last_pushed_proto) is False
    assert coord.transport.last_pushed_proto == {}
    mock_service(hass, "esphome", push_svc, handler=_disconnect_and_raise)
    set_esphome_available(hass, slug, True)
    coord.transport.clear_last_pushed_proto()
    assert await async_push_chunked_domain_frames(coord, push_svc, "shortcuts", ("frame_1",), coord.transport.last_pushed_proto) is False
    assert coord.transport.last_pushed_proto == {}
    set_esphome_available(hass, slug, True)
    mock_service(hass, "esphome", push_svc)

    # 11) `get_shortcuts_payload()` cache hit
    coord._cached_shortcuts_payload = None
    first_sc = coord.domain_cache.get_shortcuts_payload()
    second_sc = coord.domain_cache.get_shortcuts_payload()
    assert second_sc is first_sc

    # 11b) `resolve_shortcut_wire_items` keeps automation trigger stateless (-1) and toggle stateful (1)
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
            {
                "kind": "entity",
                "target": "automation.bear",
                "action": "toggle",
                "icon": "mdi:teddy-bear",
            },
        ],
        max_len=8,
    )
    assert resolved_auto[0]["state"] == -1
    assert resolved_auto[1]["state"] == 1

    # 12) `apply_stored_runtime` restores area, wallpaper, & screensaver photo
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

    # 13) `_async_on_core_config_update` triggered via real HA core config event
    hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE)
    await hass.async_block_till_done()

    # 14) `init_startup_speaker_and_area` clears unproxied stale area when proxies exist
    await seed_ble_proxies(hass)
    ensure_area(hass, "Garage", area_id="garage")
    _update_subentry_fields(
        hass,
        entry,
        coord,
        {CONF_DEFAULT_AREA: "", CONF_BLE_BEACON_ENABLED: True},
    )
    coord.presence.active_area_id = "garage"
    init_startup_speaker_and_area(coord)
    assert coord.presence.active_area_id != "garage"

    # 15) `_async_sync_startup_feeds` fallback when `get_latter_system` returns None
    with (
        patch("custom_components.latter.coordinator.core.get_latter_system", return_value=None),
        patch.object(coord.domain_cache, "async_refresh_weather_forecast", new_callable=AsyncMock) as wx_mock,
        patch.object(coord.domain_cache, "async_refresh_calendar_agenda", new_callable=AsyncMock) as cal_mock,
    ):
        await coord._async_sync_startup_feeds()
    assert wx_mock.await_count == 1
    assert cal_mock.await_count == 1

    # 17) `on_ble_address_matched` blank & duplicate head address early returns
    coord.presence.on_ble_address_matched("   ")
    coord.presence.on_ble_address_matched("aa:bb:cc:11:22:33")
    before_list = list(coord.presence.matched_ble_addresses)
    coord.presence.on_ble_address_matched("AA:BB:CC:11:22:33")
    assert coord.presence.matched_ble_addresses == before_list

    # 19) `match_coordinator_target` empty target & child device `via_device_id` match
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

    # 20) `async_cleanup` cancels background tasks & ring listener, then `async_setup` recreates `_rpc_receiver` & catches audit error
    ring_unsub_called = False

    def _ring_unsub() -> None:
        nonlocal ring_unsub_called
        ring_unsub_called = True

    coord.intercom.replace_doorbell_ring_unsub(_ring_unsub)
    bg_task = coord.create_background_task(asyncio.sleep(60), "cov_intercom_bg")
    coord.async_cleanup()
    await hass.async_block_till_done()
    assert ring_unsub_called is True
    assert bg_task.cancelled()

    from custom_components.latter.repairs import async_audit_coordinator_health

    coord.transport.rpc_receiver = None
    with patch(
        "custom_components.latter.coordinator.core.async_audit_coordinator_health",
        wraps=async_audit_coordinator_health,
    ) as setup_audit_spy:
        await coord.async_setup()
    assert setup_audit_spy.called
    assert coord.transport.rpc_receiver is not None

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_coordinator_runtime_write_gating_options_race_and_caches(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify runtime snapshot write gating, options race fix, entity cache, hub_sync no-op, and device group cache."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    slug = coord.device_slug

    # 1) Runtime snapshot omits volatile `rev` and does not churn on live `last_media_position` ticks or `sun.sun` / weather refreshes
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

    # 2) `update_device_config` short-circuits identical writes without mutating subentry
    coord.update_device_config(dict(coord.device_data))
    await hass.async_block_till_done()
    with patch.object(
        hass.config_entries,
        "async_update_subentry",
        wraps=hass.config_entries.async_update_subentry,
    ) as sub_spy:
        coord.update_device_config(dict(coord.device_data))
        assert sub_spy.call_count == 0

    # 3) `async_update_device_prefs` refreshes `applied_options_snapshot` so `_async_update_listener`
    # does not trigger a redundant full `async_apply_options()` rebind on non-structural prefs.
    with patch.object(
        coord, "async_apply_options", wraps=coord.async_apply_options
    ) as apply_spy:
        await coord.async_update_device_prefs({"bedtime_active": True})
        await hass.async_block_till_done()
        assert coord.prefs.applied_options_snapshot == coord.prefs.capture_options_snapshot()
        assert apply_spy.call_count == 0

    # 4) Bound ESPHome entity map caches across repeated lookups and invalidates on registry_rev bump
    idx = get_area_state_index(hass)
    coord.invalidate_bound_entity_cache()
    with patch.object(
        er, "async_entries_for_device", wraps=er.async_entries_for_device
    ) as er_spy:
        _ = coord.device_entity("sensor", "system_rpc_outbox")
        _ = coord.device_state("sensor", "system_rpc_outbox")
        _ = coord.transport.is_device_online()
        assert er_spy.call_count == 1
        idx.rebuild()
        _ = coord.device_entity("sensor", "system_rpc_outbox")
        assert er_spy.call_count == 2

    # 5) `_esphome_entry_for_device` resolves bound ESPHome entry in O(1) without device-registry scans
    esp_dev = dr.async_get(hass).async_get(coord.esphome_device_id)
    assert esp_dev is not None
    with patch.object(
        dr, "async_entries_for_config_entry", wraps=dr.async_entries_for_config_entry
    ) as dr_spy:
        found_entry = _esphome_entry_for_device(hass, esp_dev)
        assert found_entry is not None
        assert found_entry.domain == "esphome"
        assert dr_spy.call_count == 0

    # 6) `async_save_global_config` returns empty changed_keys when values are unchanged
    _, changed_first = await async_save_global_config(
        hass, {CONF_BROADCAST_PHRASES: ["Dinner is ready"]}
    )
    if changed_first:
        await async_broadcast_global_config(hass, changed_first)
    with patch.object(
        coord.prefs, "async_on_global_config_updated", new_callable=AsyncMock
    ) as broadcast_spy:
        _, changed_repeat = await async_save_global_config(
            hass, {CONF_BROADCAST_PHRASES: ["Dinner is ready"]}
        )
        assert changed_repeat == set()
        assert broadcast_spy.await_count == 0

    # 7) `get_device_groups` caches normalized groups, isolates caller mutations, and tracks updates
    groups_a = get_device_groups(hass)
    assert groups_a
    first_id = groups_a[0]["id"]
    groups_a[0]["name"] = "Mutated In Caller"
    groups_b = get_device_groups(hass)
    assert groups_b[0]["id"] == first_id
    assert groups_b[0]["name"] != "Mutated In Caller"

    custom_group = {
        "id": "custom_bench",
        "name": "Custom Bench",
        "icon": "mdi:desktop-classic",
        "device_config": {},
    }
    _, changed_groups = await async_save_global_config(
        hass, {CONF_DEVICE_GROUPS: [*groups_b, custom_group]}
    )
    if changed_groups:
        await async_broadcast_global_config(hass, changed_groups)
    groups_c = get_device_groups(hass)
    assert any(g["id"] == "custom_bench" for g in groups_c)

    # 8) PC-10: `resolve_shortcut_wire_items` passes sensor EntityRegistry `display_precision`
    register_entity(
        hass,
        "sensor.precise_temp",
        platform="esphome",
        original_name="Precise Temp",
    )
    er.async_get(hass).async_update_entity_options(
        "sensor.precise_temp", "sensor", {"display_precision": 1}
    )
    hass.states.async_set(
        "sensor.precise_temp", "72.345", {"unit_of_measurement": "°F"}
    )
    sc_items = resolve_shortcut_wire_items(
        hass,
        [{"kind": "entity", "target": "sensor.precise_temp"}],
        max_len=4,
    )
    assert sc_items[0]["value_text"] == "72.3 °F"

    # 9) HS-04: `timer_sync` discards stale `create_timer` writeback if `last_boot_id` rotates mid-await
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
        coord,
        action="start",
        slot=0,
        timer_id="",
        duration_sec=60,
        delta_sec=0,
        name="Pasta",
    )
    assert coord.prefs.slot_timer_ids == {}

    # Confirm `slug` sensor identity stayed intact through all checks
    assert hass.states.get(f"sensor.{slug}_timer_ends") is not None
    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_diff_gated_global_and_device_config_sync(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Unrelated global/device edits skip BLE re-eval, listener/timer rebinds, and unrelated Protocol v1 domains."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    # 1) Unrelated global key (`ignored_discovered_devices`) skips BLE, listeners, timers, and domain invalidation
    with (
        patch.object(coord, "bind_all_listeners") as spy_bind,
        patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as spy_wp,
        patch.object(coord.visuals, "bind_screensaver_cycle_timer") as spy_ss,
        patch.object(coord, "invalidate_domains") as spy_inv,
    ):
        await coord.prefs.async_on_global_config_updated({"ignored_discovered_devices"})
    assert spy_bind.call_count == 0
    assert spy_wp.call_count == 0
    assert spy_ss.call_count == 0
    assert spy_inv.call_count == 0

    # 2) Device option edit (`home_show_date`) skips listeners/timers/BLE and invalidates ONLY DOMAIN_DEVICE_PREFS
    with (
        patch.object(coord, "bind_all_listeners") as spy_bind2,
        patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as spy_wp2,
        patch.object(coord.visuals, "bind_screensaver_cycle_timer") as spy_ss2,
        patch.object(coord, "invalidate_domains") as spy_inv2,
    ):
        coord.update_device_config(
            {**coord.device_data, "home_show_date": False}
        )
        await coord.async_apply_options()
    assert spy_bind2.call_count == 0
    assert spy_wp2.call_count == 0
    assert spy_ss2.call_count == 0
    assert spy_inv2.call_count == 1
    assert set(spy_inv2.call_args.args) == {"device_prefs"}


async def test_config_lock_and_no_double_apply(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify select Custom runs async_apply_options once and backup/reset/RPC serialize under config_lock."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # 1) Selecting "Custom" on LatterDeviceGroupSelect applies options exactly ONCE
        apply_count = 0
        orig_apply = coord.async_apply_options

        async def _counting_apply() -> None:
            nonlocal apply_count
            apply_count += 1
            await orig_apply()

        monkeypatch.setattr(coord, "async_apply_options", _counting_apply)
        coord.update_device_config(
            {**coord.device_data, CONF_DEVICE_GROUP: "handhelds"},
            preserve_group=True,
            mark_applied=True,
        )
        sel = LatterDeviceGroupSelect(coord)
        await sel.async_select_option("Custom")
        await hass.async_block_till_done()
        assert apply_count == 1
        assert coord.device_group == "custom"

        # 2) backup._async_apply_device_snapshot_to_coordinator reads device_data INSIDE config_lock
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
            # Mutate an unrelated key while holding config_lock; backup must NOT clobber it!
            coord.update_device_config(
                {**coord.device_data, CONF_WALLPAPER_SOURCE: "photo:concurrent_keep"},
                bump_prefs_seq=False,
                mark_applied=True,
            )
        await restore_task
        assert restore_started.is_set()
        assert coord.device_data.get(CONF_DEFAULT_SPEAKER) == "media_player.backup_spk"
        assert coord.device_data.get(CONF_WALLPAPER_SOURCE) == "photo:concurrent_keep"

        # 3) async_reset_device, async_update_device_prefs, _rpc_save_custom_color, and
        #    _async_update_listener all wait for config_lock before mutating/applying
        events: list[str] = []
        dispatcher = LatterRpcDispatcher(hass)
        async with coord.config_lock:
            t_color = asyncio.create_task(
                dispatcher._rpc_save_custom_color(
                    coord, {"hex_color": "#112233", "name": "Test"}
                )
            )
            t_prefs = asyncio.create_task(
                coord.async_update_device_prefs({"bedtime_active": True})
            )
            t_reset = asyncio.create_task(
                async_reset_device(hass, coord, latter_options=False, device_settings=True)
            )
            t_listener = asyncio.create_task(_async_update_listener(hass, entry))
            await asyncio.sleep(0)
            assert not t_color.done()
            assert not t_prefs.done()
            assert not t_reset.done()
            assert not t_listener.done()
            events.append("released_lock")
        await asyncio.gather(t_color, t_prefs, t_reset, t_listener)
        assert events == ["released_lock"]
    finally:
        await hass.config_entries.async_unload(entry.entry_id)

    # Post-unload guard: late notify/apply calls must not resurrect debouncer timers
    coord.schedule_debounced_notify()
    coord.schedule_persist_runtime_state()
    await coord.async_apply_options()
    assert coord._notify_debouncer._timer_task is None


async def test_selective_domain_caches_and_stream_limits(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 15s domain cache TTLs, selective domain invalidation, and contract-owned stream caps."""
    assert _AREA_CACHE_TTL_S == 15.0
    assert REMOTE_CACHE_TTL_S == 15.0
    assert MEDIA_CACHE_TTL_S == 15.0
    assert STUDIO_LIMITS["intercom_calls_max"] == 4
    assert MAX_TOTAL_STREAM_SUBSCRIBERS == STUDIO_LIMITS["camera_stream_subscribers_max"] == 32
    assert (
        MAX_STREAM_SUBSCRIBERS_PER_DEVICE
        == STUDIO_LIMITS["camera_stream_subscribers_per_device_max"]
        == 4
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # Warm split area, home_hub, media, and remote caches
        coord.domain_cache.get_area_telemetry_payload()
        coord.domain_cache.get_home_hub_catalog_payload()
        coord.domain_cache.get_home_hub_live_payload()
        coord.domain_cache.get_active_media_payload()
        coord.domain_cache.get_remote_catalog_payload()
        coord.domain_cache.get_remote_live_payload()

        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("home_hub_live") is not None
        assert coord.domain_cache.get_payload("active_media") is not None
        assert coord.domain_cache.get_payload("remote_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        # Media-only invalidation keeps area, home_hub, and remote caches warm!
        coord.invalidate_domains("active_media")
        assert coord.domain_cache.get_payload("active_media") is None
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("home_hub_live") is not None
        assert coord.domain_cache.get_payload("remote_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        # Shortcuts-only invalidation leaves area/home_hub/remote caches untouched
        coord.invalidate_domains("shortcuts")
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        # Area telemetry invalidation clears area cache without nuking remote cache
        coord.invalidate_domains("area_telemetry")
        assert coord.domain_cache.get_payload("area_telemetry") is None
        assert coord.domain_cache.get_payload("remote_live") is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calendar_window_coalescing_inflight_and_hub_fanout(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify identical calendar windows coalesce both in-flight and across multi-Device hub refresh."""
    entry, sys_obj, coord_a = await setup_latter_hub(hass)
    try:
        # Add a second Display Device sharing the exact same System calendar window
        dev_b, _ = make_esphome_device(
            hass,
            slug="kitchen_panel",
            mac="aa:bb:cc:dd:ee:02",
            name="Kitchen Panel",
            area_id="living_room",
            stationary=1,
            w=720,
            h=720,
            shape="square",
        )
        hass.config_entries.async_add_subentry(
            entry,
            make_subentry(
                subentry_id="sub_kitchen",
                subentry_type=SUBENTRY_DEVICE,
                title="Kitchen Panel",
                data={
                    CONF_DEVICE_SLUG: "kitchen_panel",
                    CONF_ESPHOME_DEVICE_ID: dev_b.id,
                },
            ),
        )
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        sys_obj = entry.runtime_data
        coord_a = sys_obj.coordinators["sub_pocket"]
        coord_b = sys_obj.coordinators["sub_kitchen"]
        coord_a.update_device_config(
            {**coord_a.device_data, "calendar_lookahead_days": "14"}
        )
        coord_b.update_device_config(
            {**coord_b.device_data, "calendar_lookahead_days": "14"}
        )

        get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.home"]
        hass.states.async_set("calendar.home", "off", {"friendly_name": "Home"})

        fetch_count = 0
        start_d = date(2026, 12, 28)
        end_d = start_d + timedelta(days=14)

        async def _fake_get_events(call: Any) -> dict[str, Any]:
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

        hass.services.async_register(
            "calendar",
            "get_events",
            _fake_get_events,
            supports_response="only",
        )

        # 1) Concurrent in-flight calls for the same window execute only ONE HA service call
        res_a, res_b = await asyncio.gather(
            async_fetch_calendar_window(hass, ["calendar.home"], start_d, end_d),
            async_fetch_calendar_window(hass, ["calendar.home"], start_d, end_d),
        )
        assert fetch_count == 1
        assert len(res_a) == 1 and len(res_b) == 1
        assert res_a[0]["summary"] == "Standup"

        # 2) Hub fan-out across 2 Devices sharing the same window also executes only ONE fetch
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

    hass.services.async_register(
        "weather", "get_forecasts", _mock_forecasts, supports_response="only"
    )
    sys_obj.set_global_config_for_test = None
    with patch.object(
        type(sys_obj), "weather_entity", new_callable=lambda: property(lambda _s: "weather.home")
    ):
        await sys_obj.async_refresh_weather_forecast()
        assert len(fc_calls) == 1
        assert fc_calls[0]["type"] == "twice_daily"
        assert sys_obj.weather_snapshot[1]["high"] == 21.0
        assert sys_obj.weather_snapshot[1]["low"] == 11.0

        # Live temperature tick reuses cached forecast without calling weather.get_forecasts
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
        assert sys_obj.weather_snapshot[1]["temperature"] == 19.5
        assert sys_obj.weather_snapshot[1]["high"] == 21.0

    assert await hass.config_entries.async_unload(entry.entry_id) is True
