"""Targeted real-HA 2026.11 coverage tests for hub sync, feeds, wallpapers, groups, identity, backup, and sensors."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from homeassistant.const import (
    EVENT_CORE_CONFIG_UPDATE,
    EVENT_HOMEASSISTANT_STARTED,
    EVENT_SERVICE_REGISTERED,
)
from homeassistant.core import CoreState, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from PIL import Image
import pytest

import custom_components.latter as latter_init
from custom_components.latter import (
    backup as backup_mod,
    binary_sensor as binary_sensor_mod,
    config_defaults,
    feeds as feeds_mod,
    hub_registry,
    hub_sync,
    identity as identity_mod,
    protocol_codec as protocol_codec_mod,
    sensor as sensor_mod,
)
from custom_components.latter.const import (
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_BLE_CATEGORY,
    CONF_BLE_REF_POWER,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CALENDAR_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_MA_PLAYER_ENTITY,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SITE_ID,
    CONF_SYSTEM_BLE_UUID,
    CONF_SYSTEM_CONFIG_REV,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    CONF_WEATHER_ENTITY,
    DEFAULT_BLE_CATEGORY,
    DEFAULT_DEVICE_GROUP,
    DEFAULT_SCREENSAVER_CYCLE_MINUTES,
    DOMAIN,
    GLOBAL_STORAGE_KEY,
    STORAGE_VERSION,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator import runtime as coordinator_runtime
from custom_components.latter.groups import device_groups
from custom_components.latter.protocol_specs import DEVICE_PREF_SPECS, DevicePrefSpec
from custom_components.latter.site_runtime import get_site_runtime
from custom_components.latter.studio.settings_cleaners import SettingsScopeError
from custom_components.latter.wallpapers import (
    media_import as wp_import,
    models as wp_models,
    pools as wp_pools,
    store as wp_store,
)
from tests.helpers.ble_and_ws import (
    ensure_bluetooth_manager,
    make_jpeg_bytes,
    save_test_photo_bytes,
)
from tests.helpers.ha_setup import (
    add_mock_entry,
    ensure_area,
    flush_debouncers,
    get_test_manifest,
    make_subentry_dict,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_device_hello_manifest,
)
from tests.helpers.service_mocks import mock_service


async def test_hub_sync_helpers_rotation_listeners_and_fallbacks(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover hub_sync helpers, HMAC rotation, sky/weather listeners, periodic timers, and error paths."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    # Pure helper edge cases (lines 62, 65-66, 96, 98)
    assert hub_sync._safe_hour(True, 22) == 22
    assert hub_sync._safe_hour(None, 22) == 22
    assert hub_sync._safe_hour("bad_hour", 7) == 7
    assert hub_sync._safe_hour(object(), 7) == 7
    assert hub_sync._safe_hour(25, 7) == 1
    assert hub_sync._is_hour_in_bedtime_window(5, 8, 8) is False
    assert hub_sync._is_hour_in_bedtime_window(10, 8, 12) is True
    assert hub_sync._is_hour_in_bedtime_window(14, 8, 12) is False

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    rt = hub_sync._get_feed_runtime(sys_obj)

    # Lazy UrlSigner creation inside _get_feed_runtime when both _url_signer and factory are None (line 129)
    orig_factory = sys_obj.hooks.url_signer_factory
    try:
        sys_obj.url_signer = None
        sys_obj.hooks.url_signer_factory = None
        hub_sync._get_feed_runtime(sys_obj)
        assert sys_obj.url_signer is not None
    finally:
        sys_obj.hooks.url_signer_factory = orig_factory

    # Rotate hub HMAC secret
    old_secret = sys_obj.hmac_secret
    await sys_obj.async_rotate_hmac_secret()
    assert sys_obj.hmac_secret != old_secret
    assert hub_registry.get_domain_data(hass).hmac_secret == sys_obj.hmac_secret
    assert sys_obj.config["hmac_secret_hex"] == sys_obj.hmac_secret.hex()

    # Seed bedtime trackers across display + BLE tag coordinators, then verify idempotent skip (lines 167-179)
    rt.bedtime_sched_trackers.clear()
    hub_sync._seed_bedtime_schedule_trackers(sys_obj, rt)
    assert coord.subentry_id in rt.bedtime_sched_trackers
    assert "sub_tag" not in rt.bedtime_sched_trackers
    seeded_snapshot = rt.bedtime_sched_trackers[coord.subentry_id]
    hub_sync._seed_bedtime_schedule_trackers(sys_obj, rt)
    assert rt.bedtime_sched_trackers[coord.subentry_id] == seeded_snapshot

    # Stale bedtime tracker pruning (line 363)
    rt.bedtime_sched_trackers["stale_removed_sub"] = (True, 22, 7, False)
    await hub_sync.async_evaluate_hub_bedtime_schedules(sys_obj)
    assert "stale_removed_sub" not in rt.bedtime_sched_trackers

    # Core config update event invalidates LAN URL caches (lines 189-192, 250)
    hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE, {})
    await hass.async_block_till_done()

    # Weather listener bind, state change trigger, and rebind/unsubscribe (lines 223-224, 230)
    sys_obj.config[CONF_WEATHER_ENTITY] = "weather.home"
    hub_sync.bind_hub_feed_listeners(sys_obj)
    assert rt.tracked_weather_entity == "weather.home"
    hass.states.async_set("weather.home", "cloudy", {"temperature": 66, "humidity": 55})
    await hass.async_block_till_done()
    assert sys_obj.weather_loaded is True

    # Sky state change with existing weather_snapshot: unchanged early return, then mutated fanout (lines 198-207)
    hub_sync._handle_sky_state_change(sys_obj)
    hass.states.async_set(
        "sun.sun",
        "below_horizon",
        {"elevation": -14.2, "azimuth": 265.0, "next_rising": "2026-11-24T14:00:00Z"},
    )
    await hass.async_block_till_done()
    assert sys_obj.weather_snapshot is not None
    assert sys_obj.weather_snapshot[1]["sun_state"] == "below_horizon"
    assert coord.domain_cache.weather_attributes["sun_state"] == "below_horizon"

    # Rebind to nonexistent weather entity -> unsubscribes previous listener (223-224),
    # then sky-only fallback when snap is None (383-401), then coalesce early return (379)
    sys_obj.config[CONF_WEATHER_ENTITY] = "weather.missing_station"
    hub_sync.bind_hub_feed_listeners(sys_obj)
    assert rt.tracked_weather_entity == "weather.missing_station"
    await hub_sync.async_refresh_hub_weather(sys_obj)
    assert sys_obj.weather_snapshot is not None
    assert sys_obj.weather_snapshot[1]["condition"] == ""
    assert coord.domain_cache.weather_attributes["weather_entity"] == ""
    await hub_sync.async_refresh_hub_weather(sys_obj, coalesce=True)

    # Calendar refresh error path restores calendar_last_fetch_mono and re-raises (lines 435-438)
    prev_cal_mono = 123.45
    rt.calendar_last_fetch_mono = prev_cal_mono

    async def _raise_cal(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("calendar fetch failure")

    with monkeypatch.context() as mp:
        mp.setattr(hub_sync, "async_fetch_raw_calendar_events", _raise_cal)
        with pytest.raises(RuntimeError, match="calendar fetch failure"):
            await hub_sync.async_refresh_hub_calendar(sys_obj, days=30, coalesce=False)
    assert rt.calendar_last_fetch_mono == prev_cal_mono

    # Empty updates short-circuit in async_save_global_config
    rev_before = hub_registry.get_system_config_rev(hass)
    same_cfg, changed_empty = await hub_sync.async_save_global_config(hass, {})
    assert same_cfg is sys_obj.config
    assert changed_empty == set()
    assert hub_registry.get_system_config_rev(hass) == rev_before

    # Cleanup cancels in-flight hub background task (line 304)
    pending_coro = asyncio.sleep(60)
    hub_sync._spawn_hub_task(sys_obj, pending_coro, "latter_test_cancel_task")
    assert rt.background_tasks
    spawned_tasks = list(rt.background_tasks)
    hub_sync.async_cleanup_hub_feeds(sys_obj)
    await asyncio.sleep(0)
    assert all(t.cancelled() or t.done() for t in spawned_tasks)

    # Rebind while capturing periodic timer callbacks and execute all 3 coroutines (lines 268, 278, 288)
    captured_timers: list[Any] = []
    real_track_interval = hub_sync.async_track_time_interval

    def _capture_interval(h: Any, action: Any, interval: timedelta) -> Any:
        captured_timers.append(action)
        return real_track_interval(h, action, interval)

    with monkeypatch.context() as mp:
        mp.setattr(hub_sync, "async_track_time_interval", _capture_interval)
        hub_sync.bind_hub_feed_listeners(sys_obj)
    assert len(captured_timers) == 1
    now_dt = dt_util.utcnow()
    for cb in captured_timers:
        await cb(now_dt)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_feeds_parsing_weather_calendar_and_coordinator_fallbacks(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover feeds.py parsing edge cases, weather forecasts, calendar dedup/caps, and standalone fallbacks."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    # parse_opt_float bad inputs & _resolve_hass_temp_unit None hass fallback
    assert protocol_codec_mod.parse_opt_float("not-a-float") is None
    assert protocol_codec_mod.parse_opt_float(object()) is None
    assert feeds_mod._resolve_hass_temp_unit(None, "unknown_unit") == ""

    # Moon phase sensor state path (lines 82-83)
    hass.states.async_set("sensor.moon_phase", "full_moon")
    sky = feeds_mod.read_sun_and_moon_fields(hass)
    assert sky["moon_phase"] == "full_moon"

    # Timed & all-day event end calculations (lines 165, 175, 180-183)
    now_local = dt_util.now()
    tz = now_local.tzinfo
    start_dt = datetime(2026, 11, 23, 14, 30, tzinfo=tz)
    end_d, end_min = feeds_mod._compute_timed_event_end(start_dt, date(2026, 11, 23), 870, "invalid-end")
    assert (end_d, end_min) == (date(2026, 11, 23), 930)

    next_midnight = datetime(2026, 11, 24, 0, 0, 0, tzinfo=tz).isoformat()
    end_d2, end_min2 = feeds_mod._compute_timed_event_end(start_dt, date(2026, 11, 23), 870, next_midnight)
    assert (end_d2, end_min2) == (date(2026, 11, 23), 1440)

    assert feeds_mod._compute_all_day_event_end(date(2026, 11, 23), "2026-11-25") == date(2026, 11, 24)
    assert feeds_mod._compute_all_day_event_end(
        date(2026, 11, 23), datetime(2026, 11, 26, 0, 0, 0, tzinfo=tz).isoformat()
    ) == date(2026, 11, 25)
    assert feeds_mod._compute_all_day_event_end(date(2026, 11, 23), "") == date(2026, 11, 23)

    # _parse_event_dict missing start (192), unparseable start (200), all-day event (197-198, 206-207)
    assert feeds_mod._parse_event_dict({"summary": "No Start"}, "calendar.home", now_local) is None
    assert feeds_mod._parse_event_dict({"start": "not-a-date"}, "calendar.home", now_local) is None
    parsed_all_day = feeds_mod._parse_event_dict(
        {"start": "2026-11-24", "end": "2026-11-26", "summary": "Site Holiday"},
        "calendar.home",
        now_local,
    )
    assert parsed_all_day is not None
    assert parsed_all_day["all_day"] is True
    assert parsed_all_day["start_min"] == -1
    assert parsed_all_day["end_min"] == -1
    assert parsed_all_day["end_ymd"] == "2026-11-25"

    # Empty calendar window with no calendars (line 511)
    assert await feeds_mod.async_fetch_calendar_window(
        hass, ["calendar.nonexistent"], date(2026, 11, 23), date(2026, 11, 25)
    ) == []

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # Missing weather entity -> None (line 413)
    assert await feeds_mod.async_fetch_weather_snapshot(hass, "weather.does_not_exist") is None

    # Live weather.get_forecasts returning datetime, date, invalid datetime, and non-dict rows (375-382, 429-433)
    mock_service(
        hass,
        "weather",
        "get_forecasts",
        lambda _call: {
            "weather.home": {
                "forecast": [
                    {
                        "datetime": "2026-11-23T12:00:00+00:00",
                        "condition": "sunny",
                        "temperature": 74.2,
                        "templow": 55.1,
                    },
                    {
                        "datetime": "2026-11-24",
                        "condition": "cloudy",
                        "temperature": 68,
                        "templow": 50,
                    },
                    {
                        "datetime": "bad-timestamp",
                        "condition": "rainy",
                        "temperature": 60,
                        "templow": 45,
                    },
                    "not-a-dict",
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    snap = await feeds_mod.async_fetch_weather_snapshot(hass, "weather.home")
    assert snap is not None
    fc_recs, w_fields = snap
    assert len(fc_recs) == 2
    assert w_fields["high"] == 74.2
    assert w_fields["low"] == 55.1

    # Calendar events with duplicate UIDs, duplicate no-UID summaries, and max_events break (297, 542, 545-548, 551-552)
    hass.states.async_set("calendar.site", "off", {"friendly_name": "Site Calendar"})
    t1 = (dt_util.utcnow() + timedelta(hours=2)).isoformat()
    t2 = (dt_util.utcnow() + timedelta(hours=4)).isoformat()
    t3 = (dt_util.utcnow() + timedelta(hours=6)).isoformat()
    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {
            "calendar.site": {
                "events": [
                    {"summary": "Standup", "start": t1, "uid": "uid-1"},
                    {"summary": "Standup", "start": t1, "uid": "uid-1"},
                    {"summary": "Lunch", "start": t2},
                    {"summary": "Lunch", "start": t2},
                    {"summary": "Wrap Up", "start": t3, "uid": "uid-3"},
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    capped_recs, capped_rows = await feeds_mod.async_fetch_raw_calendar_events(
        hass, ["calendar.site"], days=7, max_events=1
    )
    assert len(capped_recs) == 1
    assert len(capped_rows) == 1

    win_events = await feeds_mod.async_fetch_calendar_window(
        hass, ["calendar.site"], dt_util.now().date(), dt_util.now().date() + timedelta(days=2), max_events=2
    )
    assert len(win_events) == 2
    assert [e["summary"] for e in win_events] == ["Standup", "Lunch"]

    # Window prioritization (D-100): cap at 128, keep today/upcoming first, backfill most-recent past chronologically
    today_d = dt_util.now().date()
    many_events = [
        {
            "uid": f"past-{i}",
            "summary": f"Past {i}",
            "start": (today_d - timedelta(days=30 - (i // 3))).isoformat(),
            "end": (today_d - timedelta(days=29 - (i // 3))).isoformat(),
        }
        for i in range(80)
    ] + [
        {
            "uid": f"fut-{i}",
            "summary": f"Future {i}",
            "start": (today_d + timedelta(days=i // 3)).isoformat(),
            "end": (today_d + timedelta(days=(i // 3) + 1)).isoformat(),
        }
        for i in range(80)
    ]
    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {"calendar.site": {"events": many_events}},
        supports_response=SupportsResponse.ONLY,
    )
    prio_events = await feeds_mod.async_fetch_calendar_window(
        hass,
        ["calendar.site"],
        today_d - timedelta(days=35),
        today_d + timedelta(days=62),
    )
    assert len(prio_events) == 128
    future_uids = {e["uid"] for e in prio_events if e["uid"].startswith("fut-")}
    past_uids = {e["uid"] for e in prio_events if e["uid"].startswith("past-")}
    assert len(future_uids) == 80
    assert len(past_uids) == 48
    assert "past-79" in past_uids
    assert "past-0" not in past_uids
    assert [e["start_ymd"] for e in prio_events] == sorted(e["start_ymd"] for e in prio_events)

    # Restore 3-event mock for downstream coordinator tests
    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {
            "calendar.site": {
                "events": [
                    {"uid": "e1", "summary": "Standup", "start": (dt_util.now() + timedelta(hours=1)).isoformat(), "end": (dt_util.now() + timedelta(hours=2)).isoformat()},
                    {"uid": "e2", "summary": "Lunch", "start": (dt_util.now() + timedelta(hours=3)).isoformat(), "end": (dt_util.now() + timedelta(hours=4)).isoformat()},
                    {"uid": "e3", "summary": "Wrap", "start": (dt_util.now() + timedelta(hours=5)).isoformat(), "end": (dt_util.now() + timedelta(hours=6)).isoformat()},
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )

    # apply_coordinator_weather_snapshot early return when weather_ent set and snap is None (line 630)
    prev_attrs = dict(coord.domain_cache.weather_attributes)
    feeds_mod.apply_coordinator_weather_snapshot(coord, "weather.home", None)
    assert coord.domain_cache.weather_attributes == prev_attrs

    # Coordinator calendar/weather refresh when coordinator is not in sys_obj.coordinators (lines 491, 670)
    sys_obj.config[CONF_CALENDAR_ENTITIES] = ["calendar.site"]
    sys_obj.config[CONF_WEATHER_ENTITY] = "weather.home"
    popped = sys_obj.coordinators.pop(coord.subentry_id)
    try:
        await feeds_mod.async_refresh_coordinator_calendar(coord, days=30)
        assert len(coord.domain_cache.calendar_events) == 3
        await feeds_mod.async_refresh_coordinator_weather(coord)
        assert coord.domain_cache.weather_attributes["weather_entity"] == "weather.home"
    finally:
        sys_obj.coordinators[coord.subentry_id] = popped

    # Non-30-day calendar refresh bypasses hub feed (lines 493-498)
    await feeds_mod.async_refresh_coordinator_calendar(coord, days=7)
    assert len(coord.domain_cache.calendar_events) == 3

    # Weather refresh without system hub: empty weather_entity (672-675), then populated weather_entity (676-677)
    with monkeypatch.context() as mp:
        mp.setattr(feeds_mod, "get_latter_system", lambda _h: None)
        sys_obj.config[CONF_WEATHER_ENTITY] = ""
        await feeds_mod.async_refresh_coordinator_weather(coord)
        assert coord.domain_cache.weather_attributes["weather_entity"] == ""

        sys_obj.config[CONF_WEATHER_ENTITY] = "weather.home"
        await feeds_mod.async_refresh_coordinator_weather(coord)
        assert coord.domain_cache.weather_attributes["weather_entity"] == "weather.home"
        assert coord.domain_cache.weather_attributes["high"] == 74.2

    # 8-day weather providers slice cleanly to FORECAST_MAX_RECORDS (5) without spurious truncation warnings
    mock_service(
        hass,
        "weather",
        "get_forecasts",
        lambda _call: {
            "weather.home": {
                "forecast": [
                    {
                        "datetime": f"2026-11-{20 + idx:02d}T12:00:00+00:00",
                        "condition": "sunny",
                        "temperature": 70 + idx,
                        "templow": 50 + idx,
                    }
                    for idx in range(8)
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    site_trunc = get_site_runtime(hass).proto_truncations
    site_trunc.reset()
    snap_8d = await feeds_mod.async_fetch_weather_snapshot(hass, "weather.home")
    assert snap_8d is not None
    assert len(snap_8d[0]) == 5
    assert site_trunc.stats() == {}

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wallpapers_store_models_and_pools_edge_cases(
    hass: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover wallpapers models, store parsing/errors/restore, and pool resolver edge cases in isolation."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    runtime = wp_store.get_photo_library_runtime(hass)
    orig_snap = runtime.snapshot
    orig_root = runtime.loaded_root
    try:
        # wallpapers/models.py
        crop_defaults = wp_models.normalize_crop(None, True, "not-a-float")
        assert crop_defaults == wp_models.PhotoCrop(0.5, 0.5, 1.0)
        assert wp_models.normalize_crop(object(), 0.25, 1.0) == wp_models.PhotoCrop(0.5, 0.25, 1.0)
        with pytest.raises(ValueError, match="invalid dimensions"):
            wp_models.compute_crop_box(0, 100, 200, 200)
        exact_preset = wp_models.render_builtin_preset_image("preset:forest_mountains", 720, 720)
        assert exact_preset.size == (720, 720)

        # _parse_raw_collections edge cases (lines 99, 103-104, 108)
        raw_cols: list[Any] = [
            "not_a_mapping",
            {"id": "bad_id", "name": "Bad"},
            {"id": "col_aaaa", "name": "First"},
            {"id": "col_aaaa", "name": "Duplicate"},
            *[{"id": f"col_{i:04d}", "name": f"Col {i}"} for i in range(wp_models.MAX_COLLECTIONS + 5)],
        ]
        parsed_cols, valid_cids, col_changed = wp_store._parse_raw_collections(raw_cols)
        assert col_changed is True
        assert len(parsed_cols) == wp_models.MAX_COLLECTIONS
        assert "col_aaaa" in valid_cids

        # _parse_indexed_photo_entry (lines 132, 150-151, 154-159, 162) & _adopt_orphan_original (185-186)
        root = wp_models.get_wallpaper_root(hass)
        orig_dir = wp_store.originals_dir(root)
        orig_dir.mkdir(parents=True, exist_ok=True)
        valid_jpg = orig_dir / "good_1234.jpg"
        valid_jpg.write_bytes(make_jpeg_bytes(120, 90))
        corrupt_jpg = orig_dir / "bad_5678.jpg"
        corrupt_jpg.write_bytes(b"corrupt-jpeg-data")

        rec_invalid_pid, changed_pid = wp_store._parse_indexed_photo_entry("bad_id", {}, valid_jpg, set())
        assert (rec_invalid_pid, changed_pid) == (None, True)

        rec_good, changed_good = wp_store._parse_indexed_photo_entry(
            "photo:good_1234",
            {"width": "bad", "height": "bad", "source_kind": "unsupported_kind"},
            valid_jpg,
            set(),
        )
        assert rec_good is not None
        assert changed_good is True
        assert (rec_good.width, rec_good.height) == (120, 90)
        assert rec_good.source_kind == "upload"

        rec_corrupt, changed_corrupt = wp_store._parse_indexed_photo_entry(
            "photo:bad_5678",
            {"width": "bad", "height": "bad"},
            corrupt_jpg,
            set(),
        )
        assert rec_corrupt is not None
        assert changed_corrupt is True
        assert (rec_corrupt.width, rec_corrupt.height) == (
            wp_store._DEFAULT_FALLBACK_DIM,
            wp_store._DEFAULT_FALLBACK_DIM,
        )
        assert wp_store._adopt_orphan_original("photo:bad_5678", corrupt_jpg) is None

        # _parse_preset_collections (lines 212-213)
        pcols, pchanged = wp_store._parse_preset_collections(
            {"preset:unknown_id": ["col_aaaa"], "preset:forest_mountains": "not_a_list"},
            {"col_aaaa"},
        )
        assert pcols == {}
        assert pchanged is True

        # _load_photo_library_sync malformed index.json (275-276) & write OSError (281-282)
        (root / wp_models.INDEX_FILENAME).write_text("{malformed-json", encoding="utf-8")
        with monkeypatch.context() as mp:
            def _raise_oserror(*_a: Any, **_kw: Any) -> None:
                raise OSError("read-only fs")

            mp.setattr(wp_store, "_write_index_atomic", _raise_oserror)
            loaded = wp_store._load_photo_library_sync(runtime, root)
            assert "photo:good_1234" in loaded.photos
            assert "photo:bad_5678" not in loaded.photos

        # ensure_loaded_locked reloads when switching to a different root (line 291)
        alt_root = tmp_path / "alt_wallpapers"
        alt_root.mkdir(parents=True, exist_ok=True)
        with runtime.lock:
            alt_snap = wp_store.ensure_loaded_locked(runtime, alt_root)
        assert alt_snap.photos == {}
        # Switch back to hass root
        wp_store._load_photo_library_sync(runtime, root)
        corrupt_jpg.unlink(missing_ok=True)
        valid_jpg.unlink(missing_ok=True)
        (root / wp_models.INDEX_FILENAME).unlink(missing_ok=True)
        wp_store._load_photo_library_sync(runtime, root)

        # encode_original_jpeg_file 0x0 image error
        zero_dim_jpg = tmp_path / "zero_dim.jpg"
        zero_dim_jpg.write_bytes(make_jpeg_bytes(40, 40))
        with monkeypatch.context() as mp:
            mp.setattr(
                wp_store, "exif_transpose_if_needed", lambda _im: Image.new("RGB", (0, 0))
            )
            with pytest.raises(ValueError, match="Invalid image dimensions"):
                wp_store.encode_original_jpeg_file(zero_dim_jpg)

        # mint_unique_photo_id collision loop (lines 332-333)
        tokens = iter(["deadbeef", "cafebabe1234"])
        with monkeypatch.context() as mp:
            mp.setattr(wp_store.secrets, "token_hex", lambda _n: next(tokens))
            pid_minted, fname_minted = wp_store.mint_unique_photo_id(
                "scene", {"photo:scene_deadbeef": object()}
            )
        assert pid_minted == "photo:img_cafebabe1234"
        assert fname_minted == "img_cafebabe1234.jpg"

        # create_collection blank name (384), collision retry (396), rename blank name (413)
        with pytest.raises(ValueError, match="Collection name is required"):
            wp_store.create_collection(hass, "   ")
        col1 = wp_store.create_collection(hass, "Nature")
        existing_hex = col1["id"].removeprefix("col_")
        col_tokens = iter([existing_hex, "1234abcd", "99887766"])
        with monkeypatch.context() as mp:
            mp.setattr(wp_store.secrets, "token_hex", lambda _n: next(col_tokens, "fallback"))
            col2 = wp_store.create_collection(hass, "City")
        assert col2["id"] == "col_1234abcd"
        with pytest.raises(ValueError, match="Collection name is required"):
            wp_store.rename_collection(hass, col1["id"], "   ")

        # save_uploaded_photo_file validation errors
        with pytest.raises(ValueError, match="Empty photo upload"):
            save_test_photo_bytes(hass, "a.jpg", b"")
        with pytest.raises(ValueError, match="15 MB"):
            save_test_photo_bytes(
                hass, "huge.jpg", b"x" * (wp_models.MAX_WALLPAPER_UPLOAD_BYTES + 1)
            )
        with pytest.raises(ValueError, match="Unknown collection"):
            save_test_photo_bytes(
                hass, "ok.jpg", make_jpeg_bytes(80, 60), collection_id="col_missing"
            )

        # Upload a real photo and exercise metadata & bulk edge cases
        uploaded = save_test_photo_bytes(
            hass, "harbor.jpg", make_jpeg_bytes(160, 120), collection_id=col1["id"]
        )
        pid = uploaded["id"]

        with pytest.raises(ValueError, match="Unknown collection"):
            wp_store.update_photo_metadata(hass, pid, collections=["", "col_nope"])
        with pytest.raises(ValueError, match="Photo name cannot be empty"):
            wp_store.update_photo_metadata(hass, pid, name="   ")

        # Preset collection add then clear (line 527)
        wp_store.update_photo_metadata(hass, "preset:forest_mountains", collections=[col1["id"]])
        cleared = wp_store.update_photo_metadata(hass, "preset:forest_mountains", collections=[])
        assert cleared["collections"] == []

        # Bulk empty ids (645), unknown remove_collection (658), remove from photo (602-603) & preset (628)
        assert wp_store.bulk_update_photos(hass, []) == {"updated": 0, "deleted_ids": []}
        with pytest.raises(ValueError, match="Unknown collection"):
            wp_store.bulk_update_photos(hass, [pid], remove_collection="col_nope")
        wp_store.update_photo_metadata(hass, "preset:ocean_waves", collections=[col1["id"]])
        bulk_rem = wp_store.bulk_update_photos(
            hass, [pid, "preset:ocean_waves"], remove_collection=col1["id"]
        )
        assert bulk_rem["updated"] == 2
        assert "preset:ocean_waves" not in wp_store.get_photo_library_snapshot(hass).preset_collections

        # Restore metadata edge cases: unknown/bad entry (813), crop change LRU evict (832, 896),
        # non-list collections_in (870-871), non-mapping photo_metadata_in (848-852), non-mapping preset_collections_in (879)
        wp_store.update_photo_metadata(hass, pid, collections=[col1["id"]])
        wp_store.update_photo_metadata(hass, "preset:ocean_waves", collections=[col1["id"]])
        wp_store.restore_photo_library_metadata(
            hass,
            collections_in=None,
            photo_metadata_in={
                "photo:ghost_9999": {"name": "Ghost"},
                pid: {"name": "Harbor View", "crop": {"x": 0.2, "y": 0.8, "zoom": 2.0}},
            },
            preset_collections_in=None,
        )
        snap_after = wp_store.get_photo_library_snapshot(hass)
        assert snap_after.photos[pid].crop == wp_models.PhotoCrop(0.2, 0.8, 2.0)
        assert snap_after.preset_collections["preset:ocean_waves"] == (col1["id"],)

        # Now drop all collections with photo_metadata_in=None -> filters tags off existing photos (848-852) & presets (879)
        wp_store.restore_photo_library_metadata(
            hass,
            collections_in=[],
            photo_metadata_in=None,
            preset_collections_in=None,
        )
        snap_pruned = wp_store.get_photo_library_snapshot(hass)
        assert snap_pruned.photos[pid].collections == ()
        assert dict(snap_pruned.preset_collections) == {}

        # MAX_COLLECTIONS cap in create_collection (line 389)
        full_cols = tuple(
            wp_models.PhotoCollectionRecord(id=f"col_{i:04d}", name=f"Album {i}")
            for i in range(wp_models.MAX_COLLECTIONS)
        )
        with runtime.lock:
            wp_store.commit_snapshot_locked(
                runtime, root, wp_models.PhotoLibrarySnapshot(collections=full_cols)
            )
        with pytest.raises(ValueError, match=f"At most {wp_models.MAX_COLLECTIONS}"):
            wp_store.create_collection(hass, "One Too Many")

        # wallpapers/pools.py edge cases
        runtime.snapshot = wp_models.PhotoLibrarySnapshot(
            photo_order=("photo:missing_9999",)
        )
        catalog = wp_pools.browse_photo_library(hass, "pocket")["items"]
        assert all(item["id"] != "photo:missing_9999" for item in catalog)
        assert wp_pools.resolve_photo_pool("collection", "", "", [], include_dynamic=True, hass=hass) == []
        assert wp_pools.resolve_photo_pool("collection", "", "col_unknown", [], include_dynamic=True, hass=hass) == []
        assert wp_pools.resolve_photo_pool("bogus_mode", "", "", [], include_dynamic=True, hass=hass) == []
    finally:
        runtime.snapshot = orig_snap
        runtime.loaded_root = orig_root


async def test_wallpapers_media_import_edge_cases(
    hass: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover media_import path normalization, symlink/stat/read errors, dedup re-tagging, and commit fallbacks."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path / "cfg"))
    runtime = wp_store.get_photo_library_runtime(hass)
    orig_snap = runtime.snapshot
    orig_root = runtime.loaded_root
    try:
        wp_root = wp_models.get_wallpaper_root(hass)
        wp_store._load_photo_library_sync(runtime, wp_root)

        # _normalize_media_relpath (lines 43, 47)
        assert wp_import._normalize_media_relpath("/etc/passwd") is None
        assert wp_import._normalize_media_relpath("a\x00b.jpg") is None
        assert wp_import._normalize_media_relpath("album//./shot.jpg") == "album/shot.jpg"

        media_dir = tmp_path / "media_local"
        media_dir.mkdir(parents=True)
        valid_bytes = make_jpeg_bytes(100, 80, (40, 180, 90))
        (media_dir / "valid.jpg").write_bytes(valid_bytes)
        (media_dir / "empty.jpg").write_bytes(b"")
        (media_dir / "corrupt.jpg").write_bytes(b"not-a-jpeg")
        (media_dir / "stat_fail.jpg").write_bytes(valid_bytes)
        (media_dir / "read_fail.jpg").write_bytes(valid_bytes)

        # Nonexistent target in resolve_media_path (lines 70-71)
        media_dirs = {"local": str(media_dir)}
        assert wp_import.resolve_media_path(media_dirs, "local", "does_not_exist.jpg") is None

        # Nonexistent root in _discover_valid_media_roots & empty valid_dirs return (lines 83-84, 139)
        empty_res = wp_import.list_media_folder_sync({"missing": str(tmp_path / "no_such_dir")})
        assert empty_res["roots"] == []
        assert empty_res["images"] == []

        # list_media_folder_sync via os.scandir with stat OSError and symlink confinement branches
        sub_inside = media_dir / "nested_album"
        sub_inside.mkdir(parents=True, exist_ok=True)
        outside_file = tmp_path / "outside_escape.jpg"
        outside_file.write_bytes(valid_bytes)

        orig_scandir = wp_import.os.scandir
        orig_resolve = Path.resolve

        class _WrappedEntry:
            def __init__(self, inner: os.DirEntry[str], *, force_symlink: bool = False) -> None:
                self._inner = inner
                self.name = inner.name
                self.path = inner.path
                self._force_symlink = force_symlink

            def is_symlink(self) -> bool:
                return self._force_symlink or self._inner.is_symlink()

            def is_dir(self, *, follow_symlinks: bool = True) -> bool:
                return self._inner.is_dir(follow_symlinks=follow_symlinks)

            def is_file(self, *, follow_symlinks: bool = True) -> bool:
                return self._inner.is_file(follow_symlinks=follow_symlinks)

            def stat(self, *, follow_symlinks: bool = True) -> os.stat_result:
                if self.name == "stat_fail.jpg":
                    raise OSError("stat denied")
                return self._inner.stat(follow_symlinks=follow_symlinks)

        class _WrappedScandir:
            def __init__(self, path: os.PathLike[str] | str) -> None:
                self._cm = orig_scandir(path)

            def __enter__(self) -> list[_WrappedEntry]:
                raw_entries = list(self._cm.__enter__())
                return [
                    _WrappedEntry(
                        e,
                        force_symlink=(e.name in ("corrupt.jpg", "nested_album", "read_fail.jpg")),
                    )
                    for e in raw_entries
                ]

            def __exit__(self, *args: Any) -> None:
                self._cm.__exit__(*args)

        def _flaky_resolve(self: Path, strict: bool = False) -> Path:
            if strict and self.name == "corrupt.jpg":
                raise OSError("broken link simulated")
            if strict and self.name == "read_fail.jpg":
                return outside_file.resolve()
            return orig_resolve(self, strict=strict)

        with monkeypatch.context() as mp:
            mp.setattr(wp_import.os, "scandir", lambda p: _WrappedScandir(p))
            mp.setattr(Path, "resolve", _flaky_resolve)
            listed = wp_import.list_media_folder_sync(media_dirs, "local", "")
        listed_names = [im["name"] for im in listed["images"]]
        listed_folders = [f["name"] for f in listed["folders"]]
        assert "valid.jpg" in listed_names
        assert "stat_fail.jpg" not in listed_names
        assert "corrupt.jpg" not in listed_names
        assert "read_fail.jpg" not in listed_names
        assert "nested_album" in listed_folders

        # list_media_folder_sync pointing subpath to a file raises ValueError (line 158)
        with pytest.raises(ValueError, match="does not exist or is outside"):
            wp_import.list_media_folder_sync(media_dirs, "local", "valid.jpg")

        # _validate_media_import_source empty file & oversized file (line 190) & read_bytes OSError (192-193)
        val_empty, err_empty = wp_import._validate_media_import_source(media_dirs, "local", "empty.jpg")
        assert val_empty is None
        assert err_empty == "Empty file"

        with monkeypatch.context() as mp:
            mp.setattr(wp_import, "MAX_WALLPAPER_UPLOAD_BYTES", 10)
            val_big, err_big = wp_import._validate_media_import_source(media_dirs, "local", "valid.jpg")
        assert val_big is None
        assert err_big == "File exceeds 15 MB limit"

        orig_stat = Path.stat

        def _fail_stat(self: Path, *, follow_symlinks: bool = True) -> os.stat_result:
            if self.name == "read_fail.jpg":
                raise OSError("disk read failed")
            return orig_stat(self, follow_symlinks=follow_symlinks)

        with monkeypatch.context() as mp:
            mp.setattr(Path, "stat", _fail_stat)
            val_err, err_io = wp_import._validate_media_import_source(media_dirs, "local", "read_fail.jpg")
        assert val_err is None
        assert err_io == "disk read failed"

        # async_import_media_photos edge cases: unknown root, empty paths, all-failed prepare
        with pytest.raises(ValueError, match="Unknown media folder root"):
            await wp_import.async_import_media_photos(hass, media_dirs, "bogus", ["valid.jpg"])
        assert await wp_import.async_import_media_photos(hass, media_dirs, "local", []) == {
            "imported": 0,
            "skipped": 0,
            "tagged_duplicates": 0,
            "failed": [],
            "photos": [],
        }
        corrupt_res = await wp_import.async_import_media_photos(hass, media_dirs, "local", ["corrupt.jpg"])
        assert corrupt_res["imported"] == 0
        assert len(corrupt_res["failed"]) == 1
        assert corrupt_res["failed"][0]["error"].startswith("Invalid image:")

        # Import valid.jpg into col_a, then re-import with deduplicate=True into col_b -> appends col_b
        col_a = wp_store.create_collection(hass, "Season A")
        col_b = wp_store.create_collection(hass, "Season B")
        first_imp = await wp_import.async_import_media_photos(
            hass, media_dirs, "local", ["valid.jpg"], collection_id=col_a["id"], deduplicate=True
        )
        assert first_imp["imported"] == 1
        imported_pid = first_imp["photos"][0]["id"]

        second_imp = await wp_import.async_import_media_photos(
            hass, media_dirs, "local", ["valid.jpg"], collection_id=col_b["id"], deduplicate=True
        )
        assert second_imp["imported"] == 0
        assert second_imp["skipped"] == 1
        assert set(wp_store.get_photo_library_snapshot(hass).photos[imported_pid].collections) == {
            col_a["id"],
            col_b["id"],
        }

        # _commit_prepared_media_batch unknown collection cleans up staged files,
        # dedup skip cleans up unused staged file, and opt_staged=None late-encode + error
        orig_dir = wp_store.originals_dir(wp_root)
        staged_orphan = wp_import._stage_encoded_original(orig_dir, valid_bytes)
        assert staged_orphan.is_file()
        with pytest.raises(ValueError, match="Unknown collection"):
            wp_import._commit_prepared_media_batch(
                runtime,
                wp_root,
                "local",
                "col_nope",
                True,
                [("valid.jpg", "valid.jpg", media_dir / "valid.jpg", "sha_x", (staged_orphan, 100, 80))],
            )
        assert not staged_orphan.exists()

        # Unused staged file for an already-imported SHA is unlinked during dedup skip
        valid_sha = wp_store.get_photo_library_snapshot(hass).photos[imported_pid].content_sha256
        staged_dup = wp_import._stage_encoded_original(orig_dir, valid_bytes)
        imp_dup, skip_dup, tagged_dup, _, _ = wp_import._commit_prepared_media_batch(
            runtime,
            wp_root,
            "local",
            col_a["id"],
            True,
            [("valid.jpg", "valid.jpg", media_dir / "valid.jpg", valid_sha, (staged_dup, 100, 80))],
        )
        assert (imp_dup, skip_dup, tagged_dup) == (0, 1, 0)
        assert not staged_dup.exists()

        # _stage_encoded_original cleans up .tmp file on os.replace failure
        with monkeypatch.context() as mp:
            def _fail_replace(_src: Any, _dst: Any) -> None:
                raise OSError("rename failed")

            mp.setattr(wp_import.os, "replace", _fail_replace)
            with pytest.raises(OSError, match="rename failed"):
                wp_import._stage_encoded_original(orig_dir, valid_bytes)
        assert [p.name for p in orig_dir.iterdir() if p.name.startswith(".")] == []

        fresh_bytes = make_jpeg_bytes(90, 90, (200, 60, 120))
        fresh_path = media_dir / "late_decode.jpg"
        fresh_path.write_bytes(fresh_bytes)
        corrupt_path = media_dir / "corrupt.jpg"
        imp_cnt, skip_cnt, tagged_cnt, commit_fails, created = wp_import._commit_prepared_media_batch(
            runtime,
            wp_root,
            "local",
            col_a["id"],
            True,
            [
                ("late_decode.jpg", "late_decode.jpg", fresh_path, "sha_fresh_1", None),
                ("corrupt.jpg", "corrupt.jpg", corrupt_path, "sha_corrupt_1", None),
            ],
        )
        assert (imp_cnt, skip_cnt, tagged_cnt) == (1, 0, 0)
        assert len(created) == 1
        assert len(commit_fails) == 1
        assert commit_fails[0]["path"] == "corrupt.jpg"

        # Verify LatterDeviceRuntime.schedule_save uses 45s delay and deduplicates unchanged snapshots
        assert coordinator_runtime.RUNTIME_SAVE_DELAY_SECONDS == 45.0
        rt_store = coordinator_runtime.LatterDeviceRuntime(hass, "sub_delay_test")
        delay_calls: list[float] = []
        flush_calls: list[dict[str, Any]] = []

        def _spy_delay_save(_fn: Any, *, delay: float) -> None:
            delay_calls.append(delay)

        async def _spy_save(data: dict[str, Any]) -> None:
            flush_calls.append(dict(data))

        with monkeypatch.context() as mp:
            mp.setattr(rt_store.store, "async_delay_save", _spy_delay_save)
            mp.setattr(rt_store.store, "async_save", _spy_save)
            rt_store.schedule_save(lambda: {"k": 1})
            rt_store.schedule_save(lambda: {"k": 1})  # unchanged -> skipped
            rt_store.schedule_save(lambda: {"k": 2})
            await rt_store.async_flush({"k": 3})
        assert delay_calls == [45.0, 45.0]
        assert flush_calls == [{"k": 3}]
    finally:
        runtime.snapshot = orig_snap
        runtime.loaded_root = orig_root


async def test_device_groups_and_config_defaults_edge_cases(
    hass: Any, make_esphome_device: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover config_defaults and groups/device_groups hardware traits, matching, batch apply, and reset errors."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    # config_defaults.py missed lines (168-169, 216, 268, 285, 290)
    hw_bad_int = config_defaults.compute_hardware_defaults(
        {"w": 466, "h": 466, "stationary": "not_an_int", "battery": 1, "shape": "circle"}
    )
    assert hw_bad_int[CONF_DEVICE_GROUP] == "pocket_carry"

    hw_slots = config_defaults.compute_hardware_defaults({})
    assert hw_slots[CONF_DEVICE_GROUP] == "handhelds"

    merged_ma = config_defaults.merge_device_option_defaults(
        hw_slots, None, (), default_speaker="media_player.spk", ma_player_entity="media_player.ma_spk"
    )
    assert merged_ma[CONF_MA_PLAYER_ENTITY] == "media_player.ma_spk"

    assert (
        config_defaults.build_ble_tag_data(
            {"name": "ESPHome   Device", CONF_BLE_TARGET_ADDRESS: "AA:BB:CC:DD:EE:10"}
        )
        is None
    )
    ble_norm = config_defaults.build_ble_tag_data(
        {
            "name": "Key Fob",
            CONF_BLE_TARGET_ADDRESS: "AA:BB:CC:DD:EE:10",
            CONF_BLE_CATEGORY: "unsupported_cat",
        }
    )
    assert ble_norm is not None
    assert ble_norm[CONF_BLE_CATEGORY] == DEFAULT_BLE_CATEGORY

    # Pure helper edge cases in device_groups.py & protocol_codec.py
    assert protocol_codec_mod.parse_bool("yes") is True
    assert protocol_codec_mod.parse_bool("off") is False

    def _raising_norm(_raw: object) -> str:
        raise ValueError("bad csv")

    assert device_groups._safe_norm_csv("bad", _raising_norm, "fallback_csv") == "fallback_csv"
    assert device_groups.resolve_behavior_key_value(
        {CONF_BROADCAST_SPEAKER_ENTITIES: ["media_player.a", "light.b", "media_player.a", "media_player.c"]},
        CONF_BROADCAST_SPEAKER_ENTITIES,
    ) == ["media_player.a", "media_player.c"]
    assert device_groups.resolve_behavior_key_value(
        {CONF_WALLPAPER_CYCLE_MINUTES: "bad"}, CONF_WALLPAPER_CYCLE_MINUTES
    ) == 0
    assert device_groups.resolve_behavior_key_value(
        {CONF_SCREENSAVER_CYCLE_MINUTES: "bad"}, CONF_SCREENSAVER_CYCLE_MINUTES
    ) == DEFAULT_SCREENSAVER_CYCLE_MINUTES
    assert device_groups.resolve_behavior_key_value(
        {CONF_SCREENSAVER_SHUFFLE: "true"}, CONF_SCREENSAVER_SHUFFLE
    ) is True
    assert device_groups.resolve_behavior_key_value(
        {CONF_AREA_FOLLOW_DWELL_S: "bad"}, CONF_AREA_FOLLOW_DWELL_S
    ) == 10
    assert device_groups.resolve_behavior_key_value({"custom_extra": 99}, "custom_extra") == 99
    assert device_groups._same_control_val("on", True) is True
    assert device_groups._same_control_val("off", False) is True

    # Set up one real Latter hub with 4 real subentries: round pocket, square panel, headless node, BLE tag
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    esp_pocket, mac_pocket = make_esphome_device(
        hass, slug="pocket_dev", mac="aa:bb:cc:dd:ee:01", name="Pocket Dev", shape="circle"
    )
    esp_square, mac_square = make_esphome_device(
        hass, slug="square_panel", mac="aa:bb:cc:dd:ee:02", name="Square Panel", shape="square", stationary=1
    )

    entry = add_mock_entry(
        hass,
        entry_id="entry_groups_cov",
        domain=DOMAIN,
        title="Latter",
        unique_id=DOMAIN,
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_pocket.id,
                    "mac": mac_pocket,
                    CONF_DEVICE_SLUG: "pocket_dev",
                    CONF_DEFAULT_AREA: "living_room",
                    CONF_DEFAULT_SPEAKER: "media_player.pocket_dev_music",
                    CONF_WALLPAPER_MODE: "single",
                    CONF_WALLPAPER_SOURCE: "preset:forest_mountains",
                    CONF_DEVICE_CUSTOM_COLOR: "#112233",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket Dev",
                unique_id=f"{DOMAIN}_{mac_pocket}",
                subentry_id="sub_pocket",
            ),
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_square.id,
                    "mac": mac_square,
                    CONF_DEVICE_SLUG: "square_panel",
                    CONF_DEFAULT_AREA: "living_room",
                    CONF_DEFAULT_SPEAKER: "media_player.square_panel_music",
                    "clock_face": "Minimal Digital",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Square Panel",
                unique_id=f"{DOMAIN}_{mac_square}",
                subentry_id="sub_square",
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "keys_tag",
                    CONF_BLE_TARGET_ADDRESS: "11:22:33:44:55:66",
                },
                subentry_type=SUBENTRY_BLE_TAG,
                title="Keys Tag",
                unique_id="tag_keys",
                subentry_id="sub_tag",
            ),
        ],
    )
    await seed_device_hello_manifest(hass, "sub_pocket", get_test_manifest(hass, esp_pocket.id))
    await seed_device_hello_manifest(hass, "sub_square", get_test_manifest(hass, esp_square.id))
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await flush_debouncers(hass)

    sys_obj = entry.runtime_data
    pocket_coord = sys_obj.coordinators["sub_pocket"]
    square_coord = sys_obj.coordinators["sub_square"]
    tag_coord = sys_obj.coordinators["sub_tag"]

    # Capability checks: BLE tag returns False (217, 237), unknown capability returns True (220)
    assert device_groups.coordinator_supports_pref(tag_coord, DEVICE_PREF_SPECS[0]) is False
    assert device_groups.coordinator_supports_group_key(tag_coord, "alert_volume") is False
    future_spec = DevicePrefSpec(
        key="future_pref",
        label="Future",
        domain="switch",
        default=False,
        section="general",
        capability=cast(Any, "unmapped_cap"),
        group_tier="behavior",
    )
    assert device_groups.coordinator_supports_pref(pocket_coord, future_spec) is True

    # get_device_groups skips non-dict, empty/'custom' id, and retired builtin id (533, 536, 538)
    sys_obj.config[CONF_DEVICE_GROUPS] = [
        "corrupt_item",
        {"id": DEFAULT_DEVICE_GROUP, "name": "Custom"},
        {"id": "retired_builtin", "builtin": True, "name": "Retired"},
        {"id": "custom_alpha", "name": "Alpha", "device_config": {"alert_volume": 50}},
    ]
    groups_loaded = device_groups.get_device_groups(hass)
    group_ids = [g["id"] for g in groups_loaded]
    assert "retired_builtin" not in group_ids
    assert "custom_alpha" in group_ids

    # seed_group_baseline_from_coordinator captures wallpaper_source (671) & custom color (676)
    seeded_sq: dict[str, Any] = {
        "id": "sq_display_grp",
        "name": "Square Display",
        "include_display": True,
        "include_interface": True,
        "device_config": {},
    }
    device_groups.seed_group_baseline_from_coordinator(seeded_sq, square_coord)
    seeded_pk: dict[str, Any] = {
        "id": "pk_display_grp",
        "name": "Pocket Display",
        "include_display": True,
        "include_interface": False,
        "device_config": {},
    }
    device_groups.seed_group_baseline_from_coordinator(seeded_pk, pocket_coord)
    assert seeded_pk["device_config"][CONF_WALLPAPER_SOURCE] == "preset:forest_mountains"
    assert seeded_pk["device_config"][CONF_DEVICE_CUSTOM_COLOR] == "#112233"

    # D-090 lifted: Chronograph is preserved on square displays without clamping
    seeded_sq["device_config"]["clock_face"] = "Minimal Digital"
    assert (
        device_groups.device_matches_group_baseline(
            hass, square_coord, groups=[seeded_sq], group_id="sq_display_grp"
        )
        is True
    )
    assert device_groups.device_matches_group_baseline(hass, tag_coord) is False  # line 584
    assert device_groups.device_matches_group_baseline(hass, pocket_coord, group_id="custom") is False  # line 600
    assert device_groups.device_matches_group_baseline(hass, pocket_coord, group_id="missing_grp") is False  # line 605

    # _collect_coordinator_group_updates preserves Chronograph on square displays (D-090 lifted)
    sq_updates = device_groups._collect_coordinator_group_updates(
        square_coord,
        {**square_coord.device_data, "clock_face": "Hybrid Ring"},
        {"clock_face": "Chronograph"},
        ("clock_face",),
    )
    assert sq_updates["clock_face"] == "Chronograph"

    # _apply_wallpaper_override_and_timers invokes set_configured_wallpaper_source
    recorded_wp: list[str] = []
    plain_target = SimpleNamespace(
        visuals=SimpleNamespace(
            current_wallpaper="", set_configured_wallpaper_source=recorded_wp.append
        )
    )
    device_groups._apply_wallpaper_override_and_timers(
        plain_target, {CONF_WALLPAPER_SOURCE: "preset:ocean_waves"}, wp_override=True
    )
    assert recorded_wp == ["preset:ocean_waves"]

    # async_apply_group_baseline_to_coordinators skips BLE tag (771) and raises if cleaner drops all settings (734)
    apply_res = await device_groups.async_apply_group_baseline_to_coordinators(
        seeded_pk, [tag_coord, pocket_coord]
    )
    assert apply_res["updated_devices"] == 1

    with monkeypatch.context() as mp:
        mp.setattr(device_groups, "clean_device_settings", lambda *_a, **_kw: {})
        bad_grp = {**seeded_pk, "device_config": {**seeded_pk["device_config"], "tap_to_wake": "Single Tap"}}
        with pytest.raises(ValueError, match="no valid device settings"):
            await device_groups.async_apply_group_baseline_to_coordinators(bad_grp, [pocket_coord])

    # async_reset_device edge cases:
    # 1) BLE tag options-only reset (lines 898-901)
    await device_groups.async_reset_device(hass, tag_coord, device_settings=False, latter_options=True)
    assert tag_coord.device_slug == "keys_tag"

    # 2) Missing factory reset action raises ServiceValidationError (line 884)
    hass.services.async_remove("esphome", "pocket_dev_latter_factory_reset")
    with pytest.raises(ServiceValidationError):
        await device_groups.async_reset_device(hass, pocket_coord, device_settings=True, latter_options=False)

    # 3) Device-settings-only reset strips DEVICE_PREF_KEYS (lines 915-921)
    reset_calls = mock_service(hass, "esphome", "pocket_dev_latter_factory_reset")
    pocket_coord.update_device_config({**pocket_coord.device_data, "alert_volume": 75})
    assert "alert_volume" in pocket_coord.device_data
    await device_groups.async_reset_device(hass, pocket_coord, device_settings=True, latter_options=False)
    assert "alert_volume" not in pocket_coord.device_data
    assert len(reset_calls) == 1

    # 4) Factory reset service raising HomeAssistantError wraps translated error (lines 926-927)
    def _fail_reset(_call: Any) -> None:
        raise HomeAssistantError("device offline")

    mock_service(hass, "esphome", "pocket_dev_latter_factory_reset", _fail_reset)
    with pytest.raises(HomeAssistantError, match="didn't accept Reset to defaults"):
        await device_groups.async_reset_device(hass, pocket_coord, device_settings=True, latter_options=False)

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_hub_registry_and_identity_edge_cases(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover hub_registry AreaStateIndex/LatterSystemHub edge cases and identity manifest/device lookups."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    # Before domain data exists: async_stop_area_state_index early return (line 401)
    hub_registry.async_stop_area_state_index(hass)

    # Pure helpers in hub_registry (lines 90, 94-95, 130, 464-469)
    assert not hasattr(hub_registry, "iter_registry_entities")
    assert (
        hub_registry.is_irrelevant_registry_update(
            "unrelated_registry_event", {"action": "update", "changes": {"name": "X"}}
        )
        is False
    )

    # Pure helpers in identity (lines 126, 186, 220-221)
    assert identity_mod.manifest_flag({"w": True}, "w") is None
    assert identity_mod.manifest_flag({"w": [1]}, "w") is None
    assert identity_mod.manifest_is_round({"shape": "rect"}) is False
    assert identity_mod.manifest_is_round({"shape": "square"}) is False
    assert identity_mod.manifest_is_round({"shape": "circle"}) is True
    no_video_vc = identity_mod.manifest_video_caps({"video": None, "w": 466, "h": 466})
    assert (no_video_vc["max_w"], no_video_vc["max_h"]) == (0, 0)

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # AreaStateIndex edge cases (lines 158, 255, 287, 290, 354, 357)
    idx = hub_registry.get_area_state_index(hass)
    idx._dirty_registry = True
    idx.start()
    assert idx._dirty_registry is False
    affected = idx._affected_areas_for_metadata_event(ar.EVENT_AREA_REGISTRY_UPDATED, {}, {"living_room": set()})
    assert "living_room" in affected
    idx._on_state_changed(SimpleNamespace(data="not-a-mapping"))
    idx._on_state_changed(SimpleNamespace(data={"entity_id": "missing_dot"}))
    assert idx.entities_in_area("") == []
    _all_in_lr = idx.entities_in_area("living_room", domains=None)
    assert isinstance(_all_in_lr, list)

    # LatterSystemHub lazy getters/setters & config edge cases (lines 522, 529, 538, 543, 563-564, 796-797)
    sys_obj.url_signer = None
    assert sys_obj.url_signer is not None
    sys_obj.rpc_dispatcher = None
    assert sys_obj.rpc_dispatcher is not None

    sys_obj.config[CONF_CALENDAR_ENTITIES] = ["calendar.site", "  "]
    assert sys_obj.calendar_entities == ["calendar.site"]
    sys_obj.config[CONF_CALENDAR_ENTITIES] = "not-a-list"
    assert sys_obj.calendar_entities == []
    sys_obj.config[CONF_SYSTEM_CONFIG_REV] = "corrupt_rev"
    assert hub_registry.get_system_config_rev(hass) == 1

    # Unhooked fallback paths on LatterSystemHub
    orig_cleanup_hook = sys_obj.hooks.cleanup_feeds
    orig_cal_hook = sys_obj.hooks.refresh_calendar
    try:
        sys_obj.hooks.refresh_calendar = None
        cal_recs, cal_rows = await sys_obj.async_refresh_calendar_agenda()
        assert cal_recs == sys_obj.calendar_records
        assert cal_rows == sys_obj.calendar_raw_rows

        sys_obj.hooks.cleanup_feeds = None
        sys_obj.async_cleanup_feeds()
    finally:
        sys_obj.hooks.cleanup_feeds = orig_cleanup_hook
        sys_obj.hooks.refresh_calendar = orig_cal_hook

    # hub_registry & identity.py registry/discovery helpers
    ent_reg = er.async_get(hass)
    assert list(ent_reg.entities.values())

    esp_dev = dr.async_get(hass).async_get(coord.esphome_device_id)
    assert esp_dev is not None

    # Child Latter device following via_device_id back to ESPHome device (303-304)
    latter_child = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "child_via_test")},
        name="Pocket Child",
        via_device_id=esp_dev.id,
    )
    resolved_via = identity_mod.get_bound_esphome_device(hass, latter_child)
    assert resolved_via is not None and resolved_via.id == esp_dev.id

    # Non-ESPHome device returns empty node name (line 317)
    mqtt_dev = register_device(
        hass,
        config_entry_id="mqtt_entry_1",
        identifiers={("mqtt", "sensor_1")},
        name="MQTT Sensor",
        entry_domain="mqtt",
    )
    assert identity_mod.esphome_node_name(hass, mqtt_dev) == ""

    # Entity matching by original_name (357) and unique_id suffix (361)
    register_entity(
        hass,
        "sensor.custom_alias_entity",
        platform="esphome",
        config_entry_id="esp_entry_pocket_assistant",
        device_id=esp_dev.id,
        original_name="Special Display Metric",
        unique_id="esp_node/custom_metric_suffix",
    )
    assert (
        identity_mod.find_device_entity_by_suffix(
            hass,
            esp_dev.id,
            "sensor",
            ("_no_matching_suffix",),
            original_names=("Special Display Metric",),
        )
        == "sensor.custom_alias_entity"
    )
    assert (
        identity_mod.find_device_entity_by_suffix(
            hass,
            esp_dev.id,
            "sensor",
            ("_no_matching_suffix",),
            unique_id_suffixes=("/custom_metric_suffix",),
        )
        == "sensor.custom_alias_entity"
    )

    # Freeform model substring alone is no longer accepted without contract service, hello manifest, or latter.* project signature
    model_only_dev = register_device(
        hass,
        config_entry_id="esp_entry_model_only",
        identifiers={("esphome", "aa:bb:cc:dd:ff:99")},
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ff:99")},
        name="Model Only",
        model="Latter Prototype Display",
        entry_domain="esphome",
    )
    assert identity_mod.is_latter_compatible_esphome_device(hass, model_only_dev) is False

    # Explicit latter.* firmware project signature in sw_version IS accepted
    project_sig_dev = register_device(
        hass,
        config_entry_id="esp_entry_project_sig",
        identifiers={("esphome", "aa:bb:cc:dd:ff:98")},
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ff:98")},
        name="Project Signed Display",
        model="ESP32-S3",
        sw_version="2026.12.3 (latter.pocket-assistant-175c 0.9.0)",
        entry_domain="esphome",
    )
    assert identity_mod.is_latter_compatible_esphome_device(hass, project_sig_dev) is True

    # find_esphome_device_by_mac hit and miss (lines 393-399)
    found_by_mac = identity_mod.find_esphome_device_by_mac(hass, "aa:bb:cc:dd:ee:01")
    assert found_by_mac is not None and found_by_mac.id == esp_dev.id
    assert identity_mod.find_esphome_device_by_mac(hass, "ff:ee:dd:cc:bb:aa") is None

    # Missing or invalid hardware manifest normalizes to {}, and unbound hello cache miss returns {}
    assert identity_mod.normalize_hardware_manifest(None) == {}
    assert identity_mod.normalize_hardware_manifest({"bad": 1}) == {}
    assert identity_mod.peek_unbound_hello_manifest(hass, esp_dev.id) == {}

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_init_lifecycle_discovery_and_rollback_edge_cases(
    hass: Any, make_esphome_device: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover __init__.py store repair, discovery guards, not-running startup, rollback, and non-device subentries."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    # 1) _async_ensure_global_store loads existing dict, repairs invalid hex & UUID, and prunes unknown keys
    seed_store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, GLOBAL_STORAGE_KEY)
    await seed_store.async_save(
        {
            "hmac_secret_hex": "z" * 64,
            CONF_SYSTEM_BLE_UUID: "not-a-valid-uuid",
            CONF_WEATHER_ENTITY: "weather.home",
            "extra_legacy_key": "stale",
        }
    )
    domain_data = hub_registry.get_domain_data(hass)
    domain_data.global_store = None
    repaired_cfg = await latter_init._async_ensure_global_store(hass)
    assert repaired_cfg[CONF_WEATHER_ENTITY] == "weather.home"
    assert "extra_legacy_key" not in repaired_cfg
    assert len(domain_data.hmac_secret) == 32
    assert repaired_cfg[CONF_SYSTEM_BLE_UUID] != "not-a-valid-uuid"

    # 2) Discovery flow scan skips empty flow_id (227) and aborts crashed flow with step_id=None (229-230)
    aborted_ids: list[str] = []
    with monkeypatch.context() as mp:
        mp.setattr(
            hass.config_entries.flow,
            "async_progress_by_handler",
            lambda _domain: [
                {"flow_id": ""},
                {"flow_id": "flow_crashed", "step_id": None},
            ],
        )
        mp.setattr(hass.config_entries.flow, "async_abort", aborted_ids.append)
        latter_init._async_scan_all_esphome_devices_for_discovery(hass)
    assert aborted_ids == ["flow_crashed"]

    # 3) _async_check_esphome_device_for_discovery ignores ignored IDs (250) and non-ESPHome devices (252)
    esp_dev, mac = make_esphome_device(hass, slug="init_test_dev", mac="aa:bb:cc:dd:ee:41")
    mqtt_dev = register_device(
        hass,
        config_entry_id="mqtt_init_1",
        identifiers={("mqtt", "node_1")},
        name="Non-ESPHome Node",
        entry_domain="mqtt",
    )
    domain_data.global_config[CONF_IGNORED_DISCOVERED_DEVICES] = [esp_dev.id]
    latter_init._async_check_esphome_device_for_discovery(hass, esp_dev)
    latter_init._async_check_esphome_device_for_discovery(hass, mqtt_dev)
    domain_data.global_config.pop(CONF_IGNORED_DISCOVERED_DEVICES, None)

    # 4) async_setup while not_running registers EVENT_HOMEASSISTANT_STARTED (433-434),
    # firing it runs _on_ha_started (428-429); duplicate listener bind hits early return (300);
    # missing device update hits (324); stopping state blocks delayed scan (388);
    # leaving unsub_started_scan active lets teardown _on_ha_stop cancel it (412).
    orig_state = hass.state
    try:
        hass.state = CoreState.not_running
        assert await latter_init.async_setup(hass, {}) is True
        assert domain_data.unsub_started_scan is not None

        # Duplicate _register_domain_bus_listeners returns immediately (line 300)
        latter_init._register_domain_bus_listeners(hass, domain_data, lambda _d: None)

        # Fire EVENT_HOMEASSISTANT_STARTED (lines 428-429)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED, {})
        await hass.async_block_till_done()
        assert domain_data.unsub_started_scan is None

        # Fire device registry update for nonexistent device_id (line 324)
        hass.bus.async_fire(
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
            {"action": "update", "device_id": "nonexistent_device_id"},
        )
        await hass.async_block_till_done()

        # Fire esphome contract service registration while stopping -> early return in scheduler (line 388)
        hass.state = CoreState.stopping
        hass.bus.async_fire(
            EVENT_SERVICE_REGISTERED,
            {"domain": "esphome", "service": "init_test_dev_latter_ping"},
        )
        await hass.async_block_till_done()

        # Re-register unsub_started_scan so fixture teardown's EVENT_HOMEASSISTANT_STOP exercises line 412
        hass.state = CoreState.not_running
        assert await latter_init.async_setup(hass, {}) is True
        assert callable(domain_data.unsub_started_scan)
    finally:
        hass.state = orig_state

    # 5) async_setup_entry returns False when get_latter_system returns None (line 500)
    esp_dev2, mac2 = make_esphome_device(hass, slug="init_test_dev2", mac="aa:bb:cc:dd:ee:42")
    entry = add_mock_entry(
        hass,
        entry_id="entry_init_cov",
        domain=DOMAIN,
        title="Latter",
        unique_id=DOMAIN,
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_DEVICE_SLUG: "init_test_dev",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Init Dev 1",
                unique_id=f"{DOMAIN}_{mac}",
                subentry_id="sub_init_1",
            ),
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_dev2.id,
                    "mac": mac2,
                    CONF_DEVICE_SLUG: "init_test_dev2",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Init Dev 2",
                unique_id=f"{DOMAIN}_{mac2}",
                subentry_id="sub_init_2",
            ),
            make_subentry_dict(
                {"label": "Auxiliary"},
                subentry_type="aux_non_device",
                title="Aux Entry",
                unique_id="aux_1",
                subentry_id="sub_aux",
            ),
        ],
    )
    with monkeypatch.context() as mp:
        mp.setattr(latter_init, "get_latter_system", lambda _h: None)
        assert await latter_init.async_setup_entry(hass, entry) is False

    # 6) _async_init_entry_coordinators: fallback LatterRpcReceiver attach (461) & rollback on 2nd coord error (468-471, 480-485)
    sys_obj = hub_registry.get_latter_system(hass)
    assert sys_obj is not None
    real_coord_setup = latter_init.LatterCoordinator.async_setup
    setup_count = 0

    async def _fail_on_second_setup(self: Any) -> None:
        nonlocal setup_count
        setup_count += 1
        if setup_count == 2:
            raise RuntimeError("boom on second subentry")
        await real_coord_setup(self)

    with monkeypatch.context() as mp:
        mp.setattr(domain_data, "rpc_receiver_factory", None)
        mp.setattr(latter_init.LatterCoordinator, "async_setup", _fail_on_second_setup)
        with pytest.raises(RuntimeError, match="boom on second subentry"):
            await latter_init._async_init_entry_coordinators(
                hass, entry, sys_obj, domain_data.hmac_secret
            )
    assert sys_obj.coordinators == {}

    # 7) async_remove_config_entry_device skips non-device subentry types (line 648)
    orphan_dev = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "orphan_init_dev")},
        name="Orphan Dev",
    )
    assert await latter_init.async_remove_config_entry_device(hass, entry, orphan_dev) is True
    latter_init._cancel_delayed_discovery_scan(domain_data)


async def test_backup_sensor_and_binary_sensor_edge_cases(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover backup.py validation/restore paths and sensor.py + binary_sensor.py registry/entity edge cases."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    # Pre-backup before domain data exists returns cleanly (backup.py line 141)
    await backup_mod.async_pre_backup(hass)

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None

    # backup.py: _serialize_device_snapshot tools/games fallback (168, 170) & device backup validation (225)
    dev_snap = backup_mod._serialize_device_snapshot(hass, coord)
    assert dev_snap["device_config"]["tools_items"] == coord.prefs.tools_items_csv
    assert dev_snap["device_config"]["games_items"] == coord.prefs.games_items_csv

    with pytest.raises(ValueError, match="needs a target Device"):
        backup_mod.build_backup_bundle(hass, "device", [coord], target_coordinator=None)

    # _build_restored_device_config: SettingsScopeError -> ValueError (260-261),
    # None ref_power pop (265), favorites restore (267), site_id sanitization (273-275)
    with monkeypatch.context() as mp:
        def _raise_dev_scope(*_a: Any, **_kw: Any) -> Any:
            raise SettingsScopeError("invalid device scope")

        mp.setattr(backup_mod, "clean_device_settings", _raise_dev_scope)
        with pytest.raises(ValueError, match="invalid device scope"):
            backup_mod._build_restored_device_config(
                coord, {"alert_volume": 55}, preserve_slug=True
            )

    coord.update_device_config({**coord.device_data, CONF_BLE_REF_POWER: -62})
    restored_cfg = backup_mod._build_restored_device_config(
        coord,
        {
            CONF_BLE_REF_POWER: None,
            CONF_WALLPAPER_FAVORITES: ["preset:ocean_waves", "  ", "preset:mars_crater"],
            CONF_SITE_ID: "North Wing #1!",
        },
        preserve_slug=True,
    )
    assert CONF_BLE_REF_POWER not in restored_cfg
    assert restored_cfg[CONF_WALLPAPER_FAVORITES] == ["preset:ocean_waves", "preset:mars_crater"]
    assert restored_cfg[CONF_SITE_ID] == "north_wing_1"

    # _preclean_system_global_config: SettingsScopeError -> ValueError
    with monkeypatch.context() as mp:
        def _raise_sys_scope(*_a: Any, **_kw: Any) -> Any:
            raise SettingsScopeError("invalid system scope")

        mp.setattr(backup_mod, "clean_system_backup_settings", _raise_sys_scope)
        with pytest.raises(ValueError, match="invalid system scope"):
            backup_mod._preclean_system_global_config(
                {CONF_WEATHER_ENTITY: "weather.home"}
            )

    # async_restore_backup_bundle rejects malformed ignored_discovered_devices strictly (L-8)
    with pytest.raises(ValueError, match="ignored_discovered_devices"):
        await backup_mod.async_restore_backup_bundle(
            hass,
            {
                "schema": "latter.backup.v1",
                "scope": "system",
                "global_config": {
                    CONF_IGNORED_DISCOVERED_DEVICES: ["esp_ignored_1", "  ", 123],
                },
                "devices": {},
            },
            [coord],
        )

    # async_restore_backup_bundle system global_config keys & deduplicated ignored devices
    sys_res = await backup_mod.async_restore_backup_bundle(
        hass,
        {
            "schema": "latter.backup.v1",
            "scope": "system",
            "global_config": {
                CONF_WEATHER_ENTITY: "weather.home",
                CONF_IGNORED_DISCOVERED_DEVICES: ["esp_ignored_1", "esp_ignored_1"],
            },
            "devices": {},
        },
        [coord],
    )
    assert sys_res["scope"] == "system"
    assert sys_obj.config[CONF_WEATHER_ENTITY] == "weather.home"
    assert sys_obj.config[CONF_IGNORED_DISCOVERED_DEVICES] == ["esp_ignored_1"]

    # async_restore_backup_bundle device scope errors (377, 379)
    with pytest.raises(ValueError, match="missing 'device' payload"):
        await backup_mod.async_restore_backup_bundle(
            hass, {"schema": "latter.backup.v1", "scope": "device"}, [coord], target_coordinator=coord
        )
    with pytest.raises(ValueError, match="selected Device"):
        await backup_mod.async_restore_backup_bundle(
            hass,
            {"schema": "latter.backup.v1", "scope": "device", "device": dev_snap},
            [coord],
            target_coordinator=None,
        )

    # Fire area_registry_updated edge events hitting sensor.py (152, 156, 159) and binary_sensor.py (67, 70, 73)
    hass.bus.async_fire(ar.EVENT_AREA_REGISTRY_UPDATED, {"action": "create", "area_id": ""})
    hass.bus.async_fire(ar.EVENT_AREA_REGISTRY_UPDATED, {"action": "create", "area_id": "living_room"})
    hass.bus.async_fire(ar.EVENT_AREA_REGISTRY_UPDATED, {"action": "create", "area_id": "ghost_area_id"})
    await hass.async_block_till_done()

    # Initial area scan skips already-created and missing Area entries (sensor 130, 133; binary_sensor 130, 133)
    domain_data = hub_registry.get_domain_data(hass)
    tracking = sensor_mod._EntrySensorTracking(
        registered_persons=set(domain_data.registered_person_sensors),
        registered_subentry_floors=set(domain_data.registered_subentry_floors),
        registered_person_floors=set(domain_data.registered_person_floors),
        created_area_occupants=set(domain_data.created_area_occupants_ids),
    )
    with monkeypatch.context() as mp:
        mp.setattr(sensor_mod, "get_ble_proxy_area_ids", lambda _h: {"living_room", "ghost_area_id"})
        mp.setattr(sensor_mod, "get_ble_signature_area_ids", lambda _h: set())
        assert sensor_mod._create_initial_area_occupant_sensors(hass, tracking) == []

    added_bs: list[Any] = []
    with monkeypatch.context() as mp:
        mp.setattr(binary_sensor_mod, "get_ble_proxy_area_ids", lambda _h: {"living_room", "ghost_area_id"})
        mp.setattr(binary_sensor_mod, "get_ble_signature_area_ids", lambda _h: set())
        await binary_sensor_mod.async_setup_entry(
            hass,
            entry,
            lambda ents, **_kw: added_bs.extend(ents),
        )
    assert not any(isinstance(e, binary_sensor_mod.LatterAreaOccupancyBinarySensor) for e in added_bs)

    # Disabled-by-default distance sensors (sensor 415-417, 553-555, 560-561)
    dev_dist_sensor = sensor_mod.LatterBleDistanceSensor(coord)
    assert dev_dist_sensor.native_value is None
    with monkeypatch.context() as mp:
        mp.setattr(
            coord,
            "get_current_area_and_distance",
            lambda: ("Living Room", {"distance_m": 2.345, "area_id": "living_room"}),
        )
        assert dev_dist_sensor.native_value == 2.35
        assert dev_dist_sensor.extra_state_attributes["distance_m"] == 2.345

    person_dist_sensor = sensor_mod.LatterPersonBleDistanceSensor(hass, "person.alex")
    assert person_dist_sensor.native_value is None
    assert isinstance(person_dist_sensor.extra_state_attributes, dict)
    person_dist_sensor._cached_person = ("Living Room", {"distance_m": 1.678})
    assert person_dist_sensor.native_value == 1.68

    # Empty occupant names formatter (sensor line 570) & uncached _get_occ (sensor 626, binary_sensor 192)
    assert sensor_mod.format_bounded_occupant_names(["", "   "]) == ""
    uncached_occ_sensor = sensor_mod.LatterAreaOccupantsSensor(hass, "living_room", "Living Room")
    assert uncached_occ_sensor.native_value == "Empty"
    uncached_occ_bs = binary_sensor_mod.LatterAreaOccupancyBinarySensor(hass, "living_room", "Living Room")
    assert uncached_occ_bs.is_on is False

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_weather_forecast_subscription_and_calendar_state_listener(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify event-driven WeatherEntity.async_subscribe_forecast and calendar state listener."""
    from homeassistant.components.weather.const import (
        DATA_COMPONENT as WEATHER_DATA_COMPONENT,
    )

    from custom_components.latter.const import (
        CONF_CALENDAR_ENTITIES,
        CONF_CAMERA_ENTITIES,
        CONF_WEATHER_ENTITY,
    )
    from custom_components.latter.hub_sync import async_broadcast_global_config, async_save_global_config
    from custom_components.latter.studio.commands import async_execute_studio_command

    forecast_cbs: list[tuple[str, Any]] = []
    unsub_called = 0

    def _sub_forecast(fc_type: str, cb: Any) -> Any:
        forecast_cbs.append((fc_type, cb))

        def _unsub() -> None:
            nonlocal unsub_called
            unsub_called += 1

        return _unsub

    fake_weather_ent = SimpleNamespace(async_subscribe_forecast=_sub_forecast)
    hass.data[WEATHER_DATA_COMPONENT] = SimpleNamespace(
        get_entity=lambda eid: fake_weather_ent if eid == "weather.harbor" else None
    )
    hass.states.async_set(
        "weather.harbor",
        "sunny",
        {"temperature": 72, "supported_features": 4},
    )
    hass.states.async_set("calendar.family", "off", {"friendly_name": "Family"})
    hass.states.async_set("camera.porch", "idle", {"friendly_name": "Porch"})

    entry, sys_obj, coord = await setup_latter_hub(hass)
    _, changed = await async_save_global_config(
        hass,
        {
            CONF_WEATHER_ENTITY: "weather.harbor",
            CONF_CALENDAR_ENTITIES: ["calendar.family"],
            CONF_CAMERA_ENTITIES: ["camera.porch"],
        },
    )
    await async_broadcast_global_config(hass, changed)
    sys_obj.bind_feed_listeners()
    assert len(forecast_cbs) == 1
    assert forecast_cbs[0][0] == "twice_daily"
    forecast_cbs[0][1]([])
    hass.states.async_set("calendar.family", "on", {"friendly_name": "Family"})
    await hass.async_block_till_done()
    assert "/api/latter/camera_grid/" in coord.transport.build_camera_grid_url()
    await async_execute_studio_command(
        hass,
        "send_announcement",
        {
            "mode": "notify",
            "target_device": coord.device_slug,
            "title": "Porch",
            "message": "Front porch alert",
            "camera_entity": "camera.porch",
        },
        scope="system",
    )
    from custom_components.latter.studio.domains.common import StudioCommandError

    with pytest.raises(StudioCommandError) as exc_info:
        await async_execute_studio_command(
            hass,
            "send_announcement",
            {
                "mode": "notify",
                "target_device": coord.device_slug,
                "title": "Porch",
                "message": "Front porch alert",
                "camera_entity": "camera.other",
            },
            scope="system",
        )
    assert exc_info.value.code == "not_allowed"
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert unsub_called >= 1
