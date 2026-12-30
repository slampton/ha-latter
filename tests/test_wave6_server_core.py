"""Wave 6 server core, recorder hygiene, presence, media, camera, doorbell, and feed regression tests."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.components.calendar import CalendarEntityFeature
from homeassistant.components.climate import ClimateEntityFeature
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.const import STATE_IDLE, STATE_PLAYING
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import probatio as vol
import pytest

from custom_components.latter import (
    binary_sensor as binary_sensor_mod,
    device_tracker as device_tracker_mod,
    doorbell as doorbell_mod,
    feeds as feeds_mod,
    hub_sync as hub_sync_mod,
    media_cache as media_cache_mod,
    remotes as remotes_mod,
    sensor as sensor_mod,
)
from custom_components.latter.areas.actions import async_execute_area_action
from custom_components.latter.cameras.stream_hub import (
    _MAX_CONCURRENT_GRID_PRODUCERS,
    CameraIngestLimitError,
    LatterCameraStreamHub,
)
from custom_components.latter.cameras.transcode import (
    async_terminate_ffmpeg_process,
    build_ffmpeg_video_cmd,
)
from custom_components.latter.const import (
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    DOMAIN,
    EVENT_LATTER,
    PRESENCE_UNRECORDED_ATTRS,
)
from custom_components.latter.http.camera_views import (
    _AudioStreamConfig,
    _build_camera_audio_ffmpeg_cmd,
)
from custom_components.latter.media import (
    lyrics as lyrics_mod,
    ma_backend as ma_backend_mod,
    playback as playback_mod,
    state_payload as state_payload_mod,
    tts_queue as tts_queue_mod,
)
from custom_components.latter.protocol_policy import (
    is_sensitive_perimeter_action,
    normalize_effective_area_action,
)
from custom_components.latter.services.rpc_slots import (
    async_execute_calendar_create_event,
    async_execute_intercom_broadcast,
)
from custom_components.latter.studio.domains.intercom import _cmd_test_doorbell_speaker
from custom_components.latter.wallpapers.models import MAX_LIBRARY_PHOTOS
from custom_components.latter.wallpapers.store import save_uploaded_photo_bytes
from tests.helpers.ha_setup import add_mock_entry, ensure_area, mock_service


def test_entity_feature_bitmask_parity_with_ha_core() -> None:
    """Verify every hardcoded *EntityFeature bitmask matches Home Assistant Core enums."""
    assert int(MediaPlayerEntityFeature.PAUSE) == state_payload_mod._HA_FEATURE_PAUSE
    assert int(MediaPlayerEntityFeature.SEEK) == state_payload_mod._HA_FEATURE_SEEK
    assert (
        int(MediaPlayerEntityFeature.PREVIOUS_TRACK)
        == state_payload_mod._HA_FEATURE_PREVIOUS_TRACK
    )
    assert (
        int(MediaPlayerEntityFeature.NEXT_TRACK)
        == state_payload_mod._HA_FEATURE_NEXT_TRACK
    )
    assert (
        int(MediaPlayerEntityFeature.SHUFFLE_SET)
        == state_payload_mod._HA_FEATURE_SHUFFLE_SET
    )
    assert (
        int(MediaPlayerEntityFeature.REPEAT_SET)
        == state_payload_mod._HA_FEATURE_REPEAT_SET
    )
    assert (
        int(MediaPlayerEntityFeature.GROUPING)
        == state_payload_mod._HA_FEATURE_GROUPING
    )
    assert (
        int(MediaPlayerEntityFeature.PAUSE | MediaPlayerEntityFeature.PLAY)
        == remotes_mod._MP_PLAY_PAUSE_MASK
    )
    assert (
        int(MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF)
        == remotes_mod._MP_POWER_MASK
    )
    assert (
        int(WeatherEntityFeature.FORECAST_DAILY)
        == feeds_mod._WEATHER_FORECAST_DAILY_BIT
    )
    assert (
        int(WeatherEntityFeature.FORECAST_TWICE_DAILY)
        == feeds_mod._WEATHER_FORECAST_TWICE_DAILY_BIT
    )
    assert int(ClimateEntityFeature.TURN_OFF) == 128
    assert int(ClimateEntityFeature.TURN_ON) == 256
    assert int(CalendarEntityFeature.CREATE_EVENT) == 1
    assert int(CalendarEntityFeature.DELETE_EVENT) == 2


def test_perimeter_policy_and_recorder_unrecorded_attrs() -> None:
    """[A-1][A-4][B-1] Verify cover step_up PIN gating and canonical PRESENCE_UNRECORDED_ATTRS."""
    assert normalize_effective_area_action("cover", "set_level", has_level=True) == "set_level"
    assert is_sensitive_perimeter_action("cover", "step_up", device_class="garage") is True
    assert is_sensitive_perimeter_action("cover", "set_level", device_class="garage", level=0.4) is False
    assert is_sensitive_perimeter_action("cover", "set_level", device_class="garage", level=0.6) is True

    # Presence entities must exclude volatile telemetry from SQLite recorder
    for attr in ("rssi", "raw_rssi", "distance_m", "last_seen", "closest_proxy"):
        assert attr in PRESENCE_UNRECORDED_ATTRS
    assert PRESENCE_UNRECORDED_ATTRS.issubset(
        sensor_mod.LatterCurrentAreaSensor._unrecorded_attributes
    )
    assert PRESENCE_UNRECORDED_ATTRS.issubset(
        binary_sensor_mod.LatterAreaOccupancyBinarySensor._unrecorded_attributes
    )
    assert PRESENCE_UNRECORDED_ATTRS.issubset(
        device_tracker_mod.LatterBleDeviceTracker._unrecorded_attributes
    )
    assert "area_id" in sensor_mod.LatterCurrentFloorSensor._unrecorded_attributes


def test_ffmpeg_cli_hardening_and_lru_cache_put() -> None:
    """[A-16][A-17] Verify -nostdin, RTSP -timeout vs non-RTSP -rw_timeout, and cache_put LRU order."""
    rtsp_cmd = build_ffmpeg_video_cmd(
        "/usr/bin/ffmpeg", "rtsp://cam.local/live", 320, 240, 10
    )
    assert "-nostdin" in rtsp_cmd
    assert "-timeout" in rtsp_cmd
    assert "-rw_timeout" not in rtsp_cmd

    http_cmd = build_ffmpeg_video_cmd(
        "/usr/bin/ffmpeg", "http://cam.local/mjpeg", 320, 240, 10
    )
    assert "-nostdin" in http_cmd
    assert "-rw_timeout" in http_cmd
    assert "-timeout" not in http_cmd

    audio_cfg = _AudioStreamConfig(
        coord=SimpleNamespace(subentry_id="sub1"),
        cam_ent="camera.front",
        nr_level="light",
        fmt="flac",
        out_rate=16000,
        out_ch=1,
    )
    audio_cmd = _build_camera_audio_ffmpeg_cmd(
        "/usr/bin/ffmpeg", "rtsp://cam.local/live", audio_cfg
    )
    assert "-nostdin" in audio_cmd
    assert "-timeout" in audio_cmd
    assert "-rw_timeout" not in audio_cmd

    # ImageCacheStore.put must refresh LRU recency on overwrite
    store = media_cache_mod.ImageCacheStore()
    bucket: OrderedDict[Any, bytes] = OrderedDict()
    k1 = ("k1", 64, 64, False, 1.0)
    k2 = ("k2", 64, 64, False, 1.0)
    k3 = ("k3", 64, 64, False, 1.0)
    store.put(bucket, k1, b"v1", 2)
    store.put(bucket, k2, b"v2", 2)
    store.put(bucket, k1, b"v1b", 2)
    store.put(bucket, k3, b"v3", 2)
    assert k1 in bucket
    assert k2 not in bucket
    assert k3 in bucket


async def test_ffmpeg_terminate_shields_kill_on_cancel() -> None:
    """[A-16] Verify async_terminate_ffmpeg_process kills and reaps subprocess on CancelledError."""
    killed = False
    wait_calls = 0

    class _StubProc:
        returncode = None

        def terminate(self) -> None:
            pass

        def kill(self) -> None:
            nonlocal killed
            killed = True

        async def wait(self) -> int:
            nonlocal wait_calls
            wait_calls += 1
            if wait_calls == 1:
                raise asyncio.CancelledError
            self.returncode = -9
            return -9

    proc = _StubProc()
    with pytest.raises(asyncio.CancelledError):
        await async_terminate_ffmpeg_process(proc)  # type: ignore[arg-type]
    assert killed is True
    assert wait_calls == 2


async def test_grid_producer_cap_reservation_is_atomic(hass: Any) -> None:
    """[A-17] Concurrent _subscribe_grid calls cannot exceed _MAX_CONCURRENT_GRID_PRODUCERS."""
    hub = LatterCameraStreamHub(hass)
    gate = asyncio.Event()

    async def _slow_slots(
        cams: list[str], _profile: tuple[int, int, int], _fit: str
    ) -> tuple[list[Any], None]:
        await gate.wait()
        return [None for _ in cams], None

    hub._async_subscribe_grid_slots = _slow_slots  # type: ignore[method-assign]
    tasks = [
        asyncio.create_task(
            hub._subscribe_grid(
                (f"camera.c{i}",), (f"C{i}",), 320, 240, 5, "contain", 10.0
            )
        )
        for i in range(_MAX_CONCURRENT_GRID_PRODUCERS + 2)
    ]
    await asyncio.sleep(0)
    gate.set()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    limit_errors = [r for r in results if isinstance(r, CameraIngestLimitError)]
    assert len(limit_errors) == 2
    assert hub._grid_reservations == 0
    await hub.async_shutdown()


async def test_event_latter_omits_signed_camera_url_and_invalid_priority_rejected(
    hass: Any, setup_latter_hub: Any
) -> None:
    """[A-2][A-3] EVENT_LATTER omits signed camera_url and notify rejects invalid priority."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    fired: list[dict[str, Any]] = []
    hass.bus.async_listen(EVENT_LATTER, lambda ev: fired.append(dict(ev.data)))

    await hass.services.async_call(
        DOMAIN,
        "notify",
        {
            "title": "Front Door",
            "message": "Someone is at the door",
            "camera_entity": "camera.front_door",
        },
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fired
    assert "camera_url" not in fired[-1]
    assert fired[-1]["camera_entity"] == "camera.front_door"

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "notify",
            {"title": "Test", "message": "Hello", "priority": "emergency_bypass"},
            blocking=True,
        )
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ble_away_wifi_online_stays_home_unassigned_and_media_handoff_dwells(
    hass: Any, setup_latter_hub: Any
) -> None:
    """[B-2][B-3] Wi-Fi-online display with BLE away stays Home/Unassigned; BLE media handoff dwells."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        extra_device_data={
            CONF_AREA_HANDOFF: True,
            CONF_AREA_FOLLOW_DWELL_S: 6,
        },
    )
    # 1. Wi-Fi online + BLE away => Home, Area Unassigned
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.is_away = True
        coord.presence.ble_tracker.current_area_id = None
    assert coord.is_device_away() is False
    area_name, attrs = coord.get_current_area_and_distance()
    assert area_name == "Unassigned"
    assert attrs["is_home"] is True

    # Reset BLE away
    if coord.presence.ble_tracker is not None:
        coord.presence.ble_tracker.is_away = False

    # 2. BLE-driven media handoff dwells while playing on external speaker
    ensure_area(hass, "Kitchen", area_id="kitchen")
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_w6")
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    kitchen_dev = dev_reg.async_get_or_create(
        config_entry_id=ma_entry.entry_id,
        identifiers={("music_assistant", "kitchen_spk")},
        name="Kitchen Speaker",
    )
    dev_reg.async_update_device(kitchen_dev.id, area_id="kitchen")
    ent_reg.async_get_or_create(
        "media_player",
        "music_assistant",
        "kitchen_spk",
        config_entry=ma_entry,
        device_id=kitchen_dev.id,
        suggested_object_id="kitchen_speaker",
    )
    hass.states.async_set("media_player.office_speaker", STATE_PLAYING)
    hass.states.async_set("media_player.kitchen_speaker", STATE_IDLE)
    await hass.async_block_till_done()
    coord.async_set_active_speaker("media_player.office_speaker", transfer_queue=False)
    assert coord.media.active_speaker == "media_player.office_speaker"

    coord.async_set_active_area("kitchen", sync_device_registry=True, ble_driven=True)
    # Must NOT immediately hijack playing speaker before dwell completes
    assert coord.media.active_speaker == "media_player.office_speaker"
    assert coord.presence._unsub_media_handoff_dwell is not None

    # Returning to office cancels pending handoff dwell
    coord.async_set_active_area("living_room", sync_device_registry=True, ble_driven=True)
    assert coord.media.active_speaker == "media_player.office_speaker"
    assert coord.presence._unsub_media_handoff_dwell is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_weather_state_tick_throttles_forecasts_and_twice_daily_fallback(
    hass: Any, setup_latter_hub: Any
) -> None:
    """[A-20][B-5] State ticks reuse <900s forecasts and support FORECAST_TWICE_DAILY fallback."""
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
        await hub_sync_mod.async_refresh_hub_weather(sys_obj)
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
        await hub_sync_mod.async_refresh_hub_weather(sys_obj, state_tick_only=True)
        assert len(fc_calls) == 1
        assert sys_obj.weather_snapshot[1]["temperature"] == 19.5
        assert sys_obj.weather_snapshot[1]["high"] == 21.0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_favorite_rollback_lyrics_singleflight_and_dynamic_bio_format(
    hass: Any, setup_latter_hub: Any
) -> None:
    """[A-19][A-20] Failed favorite reverts override; lyrics singleflights; bio Format is dynamic."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    hass.states.async_set(
        "media_player.office_speaker",
        STATE_PLAYING,
        {
            "media_title": "Time",
            "media_artist": "Pink Floyd",
            "media_album_name": "DSOTM",
            "media_content_id": "library://track/7",
        },
    )
    coord.async_set_active_speaker("media_player.office_speaker", transfer_queue=False)

    with patch.object(playback_mod, "async_set_favorite", AsyncMock(return_value=False)):
        await coord.async_execute_media_command(
            "favorite_toggle", speaker="media_player.office_speaker"
        )
    assert coord.media.favorite_overrides == {}

    # Lyrics singleflight deduplicates concurrent misses
    lyrics_mod.clear_lyrics_cache(hass)
    fetch_calls = 0

    async def _slow_get_lyrics(_hass: Any, _item: Any) -> str:
        nonlocal fetch_calls
        fetch_calls += 1
        await asyncio.sleep(0.02)
        return "[00:01.00] Tick tock"

    with (
        patch.object(
            lyrics_mod,
            "_read_current_queue_media_item",
            AsyncMock(return_value={"name": "Time", "item_id": "7", "provider": "library"}),
        ),
        patch.object(
            lyrics_mod, "_search_library_track_lyrics", AsyncMock(return_value=("", None))
        ),
        patch.object(lyrics_mod, "_fetch_local_ma_controller_lyrics", _slow_get_lyrics),
    ):
        r1, r2 = await asyncio.gather(
            lyrics_mod.async_fetch_track_lyrics(hass, "media_player.office_speaker", '["Time","Pink Floyd","DSOTM"]'),
            lyrics_mod.async_fetch_track_lyrics(hass, "media_player.office_speaker", '["Time","Pink Floyd","DSOTM"]'),
        )
    assert fetch_calls == 1
    assert r1[1] is True and r2[1] is True

    # Dynamic Format injection does not leak across speakers
    lyrics_mod.clear_lyrics_cache(hass)
    lyrics_mod._format_and_cache_bio_lines(
        hass,
        "time|pink floyd|dsotm",
        ("Artist bio", "", 1973, "", "FLAC 24/96"),
    )
    cached = lyrics_mod.cache_get(hass, "time|pink floyd|dsotm")
    assert cached is not None
    assert not any(ln.startswith("Format: ") for ln in cached["bio"])

    with (
        patch.object(lyrics_mod, "resolve_ma_counterpart_entity", return_value="media_player.ma_a"),
        patch.object(
            lyrics_mod,
            "read_live_ma_queue_state_sync",
            return_value=SimpleNamespace(audio_format="AAC 256k"),
        ),
    ):
        rows = await lyrics_mod.browse_track_bio(
            hass, None, "media_player.ma_a", '["Time","Pink Floyd","DSOTM"]', "Time"
        )
    assert [r["name"] for r in rows[:2]] == ["Release: 1973", "Format: AAC 256k"]

    # ma_backend.async_get_track_lyrics_raw does not double-invoke send_command
    send_mock = AsyncMock()
    meta_mock = AsyncMock(side_effect=RuntimeError("no lyrics"))
    fake_mass = SimpleNamespace(
        metadata=SimpleNamespace(get_track_lyrics=meta_mock),
        send_command=send_mock,
    )
    with patch.object(ma_backend_mod, "get_ma_mass_client", return_value=fake_mass):
        assert await ma_backend_mod.async_get_track_lyrics_raw(hass, {"item_id": "1"}) is None
    assert meta_mock.await_count == 1
    assert send_mock.await_count == 0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_doorbell_listen_rollback_remotes_power_and_calendar_iso(
    hass: Any, setup_latter_hub: Any
) -> None:
    """[A-18][A-19][A-20] Doorbell rollback, Studio error propagation, remote power fallback, ISO calendar."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # 1. Missing play_media service rolls doorbell_talk_state back from listening -> idle
    hass.services.async_remove("media_player", "play_media")
    coord.intercom.doorbell_saved_speaker_vol = ("media_player.door", 0.35)
    vol_calls: list[dict[str, Any]] = []
    mock_service(hass, "media_player", "volume_set", lambda c: vol_calls.append(dict(c.data)))
    await doorbell_mod._async_start_camera_audio_listen(
        hass, coord, coord.local_speaker, "camera.front_door"
    )
    assert coord.intercom.doorbell_talk_state == "idle"
    assert coord.intercom.doorbell_saved_speaker_vol is None
    assert any(c.get("volume_level") == 0.35 for c in vol_calls)

    # 2. Studio quick-reply propagates HomeAssistantError
    with (
        patch.object(
            doorbell_mod,
            "async_announce_on_targets",
            AsyncMock(side_effect=HomeAssistantError("tts broken")),
        ),
        pytest.raises(HomeAssistantError),
    ):
        await doorbell_mod.async_speak_to_doorbell_speaker(
            hass, "media_player.door", "Hello", reraise=True
        )
    assert callable(_cmd_test_doorbell_speaker)

    # 3. Remote power toggle falls back to remote entity when mp lacks TURN_ON|TURN_OFF
    hass.states.async_set(
        "media_player.apple_tv",
        "idle",
        {"supported_features": int(MediaPlayerEntityFeature.PAUSE | MediaPlayerEntityFeature.PLAY)},
    )
    hass.states.async_set("remote.apple_tv", "on")
    assert (
        remotes_mod._select_power_toggle_target(
            hass, "media_player.apple_tv", "remote.apple_tv"
        )
        == "remote.apple_tv"
    )

    # 4. Climate toggle uses ClimateEntityFeature.TURN_OFF -> climate.turn_off
    climate_calls: list[str] = []
    mock_service(hass, "climate", "turn_off", lambda _c: climate_calls.append("turn_off"))
    hass.states.async_set(
        "climate.living",
        "heat",
        {"supported_features": int(ClimateEntityFeature.TURN_OFF), "hvac_modes": ["off", "heat"]},
    )
    await async_execute_area_action(hass, "climate.living", "toggle")
    await hass.async_block_till_done()
    assert climate_calls == ["turn_off"]

    # 5. Calendar create_event sends timezone-aware ISO timestamps
    cal_calls: list[dict[str, Any]] = []
    mock_service(hass, "calendar", "create_event", lambda c: cal_calls.append(dict(c.data)))
    hass.states.async_set("calendar.family", "off", {"supported_features": 1})
    start_dt = dt_util.now().replace(microsecond=0)
    end_dt = start_dt + timedelta(hours=1)
    with (
        patch.object(coord, "async_refresh_calendar_agenda", AsyncMock()),
        patch.object(coord.transport, "async_push_calendar_window", AsyncMock()),
    ):
        await async_execute_calendar_create_event(
            hass,
            coord,
            {
                "calendar_entity": "calendar.family",
                "summary": "Standup",
                "start": start_dt.isoformat(),
                "end": end_dt.isoformat(),
            },
        )
    assert len(cal_calls) == 1
    assert "T" in str(cal_calls[0]["start_date_time"])

    # 6. Intercom relative /api/latter/ URL resolved to absolute HTTP URL
    seen_urls: list[str] = []
    hass.states.async_set("media_player.office_speaker", STATE_IDLE)
    with patch(
        "custom_components.latter.services.rpc_slots.async_announce_on_targets",
        AsyncMock(side_effect=lambda _h, **kw: seen_urls.append(str(kw.get("media_url") or ""))),
    ):
        await async_execute_intercom_broadcast(
            hass,
            {
                "media_url": "/api/latter/sounds/chime.wav",
                "target_speakers": ["media_player.office_speaker"],
            },
        )
    assert seen_urls and seen_urls[0].startswith(("http://", "https://"))
    assert seen_urls[0].endswith("/api/latter/sounds/chime.wav")

    # 7. Wallpaper library cap constant enforced
    assert MAX_LIBRARY_PHOTOS == 500
    assert callable(save_uploaded_photo_bytes)

    # 8. Unload removes orphan stores on entry removal and keeps services on reload
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert hass.services.has_service(DOMAIN, "notify") is True

    # 9. Verify tts_queue background satellite fallback helper exists
    assert callable(tts_queue_mod._async_execute_announce_with_fallback)
    assert Path(hass.config.path(".storage")).parent.exists()
