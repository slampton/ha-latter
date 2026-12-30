"""Camera pipeline, doorbell lifecycle, photo store, /media import, and backup/restore tests."""

from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qs, urlsplit

from aiohttp import web
from homeassistant.components import camera as ha_camera, ffmpeg as ha_ffmpeg
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from PIL import Image
import pytest

from custom_components.latter.backup import (
    DEVICE_CONFIG_EXPORT_KEYS,
    async_restore_backup_bundle,
    build_backup_bundle,
)
from custom_components.latter.cameras.audio_streams import (
    async_shutdown_doorbell_streams,
    get_camera_audio_manager,
)
from custom_components.latter.cameras.stream_hub import (
    _MAX_CONCURRENT_GRID_PRODUCERS,
    LatterCameraStreamHub,
    get_camera_stream_hub,
)
from custom_components.latter.cameras.transcode import (
    CameraIngest,
    CameraIngestLimitError,
    CameraSubscriber,
    transcode_camera_frame,
)
from custom_components.latter.const import (
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_DEVICE_GROUPS,
    CONF_GARAGE_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_SITE_ID,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    MIN_PROTOCOL_REV,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.doorbell import (
    async_reset_doorbell_session,
    async_speak_to_doorbell_speaker,
    bind_coordinator_doorbell_listener,
)
from custom_components.latter.http import wallpaper_views
from custom_components.latter.http.camera_views import (
    LatterCameraAudioStreamView,
    LatterCameraGridView,
    LatterCameraSnapshotView,
)
from custom_components.latter.http.proxy_views import LatterArtworkTranscoderView
from custom_components.latter.http.wallpaper_views import LatterWallpaperProxyView
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    is_media_position_only_tick,
)
from custom_components.latter.media_cache import (
    exif_transpose_if_needed,
    flatten_image_to_rgb,
)
from custom_components.latter.protocol_policy import is_sensitive_perimeter_action
from custom_components.latter.services import rpc_dispatcher
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.site_runtime import clear_site_http_caches
from custom_components.latter.studio.settings_cleaners import (
    BACKUP_EXTRA_SYSTEM_KEYS,
    clean_system_settings,
)
from custom_components.latter.wallpapers.media_import import import_media_photos_sync
from custom_components.latter.wallpapers.models import get_wallpaper_root
from custom_components.latter.wallpapers.store import (
    async_refresh_wallpaper_cache,
    create_collection,
    delete_photo,
    get_photo_library_snapshot,
    originals_dir,
    save_uploaded_photo_bytes,
    update_photo_metadata,
)
from tests.helpers import (
    RealWsCapture,
    call_ws,
    get_service_calls,
    install_camera_mocks,
    make_jpeg_bytes,
    register_device,
    register_entity,
)


def _make_get_request(
    url: str,
    *,
    remote: str = "127.0.0.1",
    headers: dict[str, str] | None = None,
) -> Any:
    parsed = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parsed.query, keep_blank_values=True).items()}
    return SimpleNamespace(
        query=query,
        path=parsed.path,
        remote=remote,
        headers=dict(headers or {}),
        transport=None,
    )


def _make_png_bytes(
    width: int,
    height: int,
    *,
    mode: str = "RGBA",
    color: tuple[int, ...] = (20, 180, 220, 128),
) -> bytes:
    buf = io.BytesIO()
    Image.new(mode, (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


class _FakeSubproc:
    """Minimal asyncio.subprocess.Process double for audio/video lifecycle tests."""

    def __init__(self, chunks: list[bytes] | None = None) -> None:
        self.returncode: int | None = None
        self.terminated = False
        self.killed = False
        self._chunks = list(chunks or [])
        self.stdout = self

    async def read(self, _n: int = 8192) -> bytes:
        if self._chunks:
            return self._chunks.pop(0)
        self.returncode = 0
        return b""

    def terminate(self) -> None:
        self.terminated = True
        self.returncode = 0

    def kill(self) -> None:
        self.killed = True
        self.returncode = -9

    async def wait(self) -> int:
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


@pytest.mark.asyncio
async def test_p0_1_configured_unlock_entity_requires_pin_on_rpc(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Configured garage_entities & camera_configs[*].unlock_entity require perimeter PIN."""
    assert STUDIO_REV == 90
    assert MIN_PROTOCOL_REV <= SUPPORTED_PROTOCOL_REV
    assert (
        is_sensitive_perimeter_action(
            "switch",
            "turn_on",
            entity_id="switch.side_relay",
            is_configured_unlock_entity=True,
        )
        is True
    )
    assert (
        is_sensitive_perimeter_action(
            "cover",
            "open_cover",
            entity_id="cover.living_room_shades",
            is_configured_unlock_entity=False,
        )
        is False
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)
        global_cfg[CONF_SECURITY_PIN_HASH] = "sha256:1111111111111111:deadbeef"
        global_cfg[CONF_GARAGE_ENTITIES] = ["cover.north_bay_opener"]
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
        global_cfg[CONF_CAMERA_CONFIGS] = {
            "camera.front_door": {"unlock_entity": "switch.entry_strike_relay"}
        }
        coord.update_device_config(
            {**coord.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"}
        )
        hass.states.async_set("switch.entry_strike_relay", "off")
        hass.states.async_set("cover.north_bay_opener", "closed")
        hass.states.async_set("cover.living_room_shades", "closed")

        calls = get_service_calls(hass)
        calls.clear()

        # Configured camera unlock relay blocked without PIN even though entity_id is switch.*
        with pytest.raises(ServiceValidationError):
            await async_dispatch_bound_rpc(
                hass,
                coord,
                "area_action",
                {"entity_id": "switch.entry_strike_relay", "action": "turn_on"},
            )
        assert [c for c in calls if c.domain == "switch"] == []

        # Configured garage cover blocked without PIN even without "garage" in entity_id
        with pytest.raises(ServiceValidationError):
            await async_dispatch_bound_rpc(
                hass,
                coord,
                "area_action",
                {"entity_id": "cover.north_bay_opener", "action": "open"},
            )
        assert [c for c in calls if c.domain == "cover"] == []

        # Unconfigured indoor shade remains unrestricted
        await async_dispatch_bound_rpc(
            hass,
            coord,
            "area_action",
            {"entity_id": "cover.living_room_shades", "action": "open"},
        )
        assert any(
            c.domain == "cover"
            and c.service == "open_cover"
            and c.data.get("entity_id") == "cover.living_room_shades"
            for c in calls
        )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_p0_2_p0_4_p1_1_p1_2_stream_hub_grid_cap_and_downscale(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Grid slot rollback, 4-grid producer cap + lock eviction, and downscale restart."""
    install_camera_mocks(
        monkeypatch,
        images={
            "camera.c1": make_jpeg_bytes(320, 240),
            "camera.c2": make_jpeg_bytes(320, 240),
        },
        streams={},
    )
    async def _no_mjpeg(*_a: Any, **_kw: Any) -> None:
        return None

    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", _no_mjpeg)

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=4, idle_timeout_s=5.0)
    try:
        # Rollback already-subscribed slots when a later slot raises BaseException
        subscribed_calls = 0
        orig_sub = hub._subscribe

        async def _fail_second_slot(
            *args: Any, **kwargs: Any
        ) -> tuple[CameraIngest, CameraSubscriber]:
            nonlocal subscribed_calls
            subscribed_calls += 1
            if subscribed_calls == 2:
                raise asyncio.CancelledError("slot 2 cancelled")
            return await orig_sub(*args, **kwargs)

        with monkeypatch.context() as mp:
            mp.setattr(hub, "_subscribe", _fail_second_slot)
            with pytest.raises(asyncio.CancelledError):
                await hub._async_subscribe_grid_slots(
                    ["camera.c1", "camera.c2"], (240, 144, 5), "contain"
                )
        ing_c1 = hub._ingests.get("camera.c1")
        assert ing_c1 is None or len(ing_c1.subscribers) == 0

        # Downscale restart when a larger subscriber leaves and only a smaller remains
        ing_s, sub_large = await hub._subscribe("camera.c1", 640, 360, 10, fit="contain")
        _, sub_small = await hub._subscribe("camera.c1", 320, 192, 5, fit="contain")
        ing_s.restart_event.clear()
        hub._unsubscribe(ing_s, sub_large)
        assert ing_s.restart_event.is_set() is True
        hub._unsubscribe(ing_s, sub_small)
        await hub._async_stop_ingest(ing_s)

        # Grid producer cap = 4 + _grid_locks eviction
        assert _MAX_CONCURRENT_GRID_PRODUCERS == 4
        try:
            for idx in range(_MAX_CONCURRENT_GRID_PRODUCERS):
                fake_key = (f"camera.g{idx}",), 480, 288, 5, 0, ()
                hub._grid_producers[fake_key] = SimpleNamespace(
                    key=fake_key, subscribers=set(), idle_task=None, task=None, closed=False
                )  # type: ignore[assignment]
            with pytest.raises(CameraIngestLimitError):
                gen = hub.async_iter_grid_frames(["camera.c1"], 480, 288, fps=5)
                await gen.__anext__()
        finally:
            hub._grid_producers.clear()
        assert len(hub._grid_locks) == 0

        # F10: single-frame grid snapshot helper produces valid baseline JPEG
        snap, _ = await hub.async_get_grid_snapshot(
            ["camera.c1", "camera.c2"], 480, 288, label_overrides={"camera.c1": "Porch"}
        )
        with Image.open(io.BytesIO(snap)) as grid_im:
            assert grid_im.size == (480, 288)
            assert grid_im.info.get("progressive", 0) == 0
    finally:
        await hub.async_shutdown()


@pytest.mark.asyncio
async def test_p0_3_p1_4_p1_5_p1_8_p1_9_p1_10_p1_11_f10_cameras_and_doorbell(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover HA STOP shutdown, doorbell reset/resume_listen/stateless test/bedtime chime, LAN/auth checks, and F10 grid snapshot."""
    install_camera_mocks(
        monkeypatch,
        images={
            "camera.front_door": make_jpeg_bytes(320, 240),
            "camera.secret_cam": make_jpeg_bytes(320, 240),
        },
        streams={"camera.front_door": "rtsp://10.0.0.10/front"},
    )
    async def _no_mjpeg(*_a: Any, **_kw: Any) -> None:
        return None

    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", _no_mjpeg)

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
        hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})
        hass.states.async_set("camera.secret_cam", "idle", {"friendly_name": "Secret"})

        # Non-LAN remote rejected on LatterArtworkTranscoderView and device LatterCameraSnapshotView
        art_view = LatterArtworkTranscoderView(hass)
        r_art_wan = await art_view.get(
            _make_get_request(
                f"/api/latter/art/{coord.device_slug}?entity_id=media_player.x&sig=abc",
                remote="8.8.8.8",
            ),
            coord.device_slug,
        )
        assert r_art_wan.status == 403

        snap_view = LatterCameraSnapshotView(hass)
        valid_sig_front = coord.transport.sign_payload_resource("camera:camera.front_door|320|240|contain|0")
        r_snap_wan = await snap_view.get(
            _make_get_request(
                f"/api/latter/camera/{coord.device_slug}?entity_id=camera.front_door&w=320&h=240&sig={valid_sig_front}",
                remote="8.8.8.8",
            ),
            coord.device_slug,
        )
        assert r_snap_wan.status == 403

        # Device snapshot enforces _allowed_camera_entities_for_device even with a valid signature
        valid_sig_secret = coord.transport.sign_payload_resource("camera:camera.secret_cam|320|240|contain|0")
        r_snap_unauth = await snap_view.get(
            _make_get_request(
                f"/api/latter/camera/{coord.device_slug}?entity_id=camera.secret_cam&w=320&h=240&sig={valid_sig_secret}",
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_snap_unauth.status == 403

        # F10: LatterCameraGridView ?single_frame=1 returns a single image/jpeg baseline 2x2 frame
        grid_view = LatterCameraGridView(hass)
        stream_sig = parse_qs(urlsplit(coord.transport.build_camera_stream_url()).query)["sig"][0]
        r_grid_snap = await grid_view.get(
            _make_get_request(
                f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.front_door&w=480&h=288&single_frame=1&sig={stream_sig}",
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_grid_snap.status == 200
        assert r_grid_snap.content_type == "image/jpeg"
        with Image.open(io.BytesIO(r_grid_snap.body)) as grid_im:
            assert grid_im.size == (464, 288)
            assert grid_im.info.get("progressive", 0) == 0

        # CameraAudioStreamManager on_ended resets doorbell_talk_state on natural audio finish
        coord.intercom.doorbell_talk_state = "listening"
        audio_view = LatterCameraAudioStreamView(hass)
        audio_sig = coord.transport.sign_on_demand_resource("camera_audio:camera.front_door|off|flac")
        audio_url = (
            f"/api/latter/camera_audio/{coord.device_slug}"
            f"?entity_id=camera.front_door&nr=off&fmt=flac&sig={audio_sig}"
        )
        with monkeypatch.context() as mp:
            mp.setattr(
                ha_ffmpeg,
                "get_ffmpeg_manager",
                lambda _h: SimpleNamespace(binary="/usr/bin/ffmpeg"),
            )

            async def _spawn_done(*_cmd: str, **_kw: Any) -> _FakeSubproc:
                return _FakeSubproc([b"fLaC"])

            async def _noop_prepare(_self: Any, _req: Any) -> None:
                return None

            async def _noop_write(_self: Any, _data: bytes) -> None:
                return None

            mp.setattr(asyncio, "create_subprocess_exec", _spawn_done)
            mp.setattr(web.StreamResponse, "prepare", _noop_prepare)
            mp.setattr(web.StreamResponse, "write", _noop_write)
            r_aud = await audio_view.get(_make_get_request(audio_url), coord.device_slug)
        assert r_aud.status == 200
        assert coord.intercom.doorbell_talk_state == "idle"

        # reset_doorbell_session stops active audio proc; intercom allowlist + resume_listen
        audio_mgr = get_camera_audio_manager(hass)
        fake_proc = _FakeSubproc()
        await audio_mgr.async_register_process(coord.subentry_id, fake_proc)  # type: ignore[arg-type]
        coord.intercom.doorbell_talk_state = "listening"
        coord.intercom.doorbell_reply_resume_listen = True
        await async_reset_doorbell_session(hass, coord)
        assert fake_proc.terminated is True
        assert coord.intercom.doorbell_talk_state == "idle"
        assert coord.intercom.doorbell_reply_resume_listen is False

        intercom_calls: list[dict[str, Any]] = []

        async def _spy_intercom(*_a: Any, **kw: Any) -> dict[str, Any]:
            intercom_calls.append(dict(kw))
            return {}

        with monkeypatch.context() as mp:
            mp.setattr(rpc_dispatcher, "async_execute_doorbell_intercom", _spy_intercom)
            with pytest.raises(ServiceValidationError):
                await async_dispatch_bound_rpc(
                    hass,
                    coord,
                    "doorbell_intercom",
                    {"action": "rm_rf", "camera_entity": "camera.front_door"},
                )
            assert intercom_calls == []

            await async_dispatch_bound_rpc(
                hass,
                coord,
                "doorbell_intercom",
                {
                    "action": "talk_message",
                    "camera_entity": "camera.front_door",
                    "message": "One moment",
                    "resume_listen": True,
                },
            )
            assert len(intercom_calls) == 1
            assert intercom_calls[0]["resume_listen"] is True

        # Stateless async_speak_to_doorbell_speaker boosts quiet door speaker + sends TTS without mutating intercom state
        coord.intercom.doorbell_talk_state = "idle"
        calls = get_service_calls(hass)
        calls.clear()
        hass.states.async_set("tts.piper", "idle")
        hass.states.async_set("media_player.front_door_speaker", "idle", {"volume_level": 0.1})
        prev_vol = await async_speak_to_doorbell_speaker(
            hass, "media_player.front_door_speaker", "Hello there", tts_lead_in=True
        )
        assert prev_vol == pytest.approx(0.1)
        assert coord.intercom.doorbell_talk_state == "idle"
        assert any(
            c.domain == "media_player" and c.service == "volume_set" for c in calls
        )
        assert any(c.domain == "tts" and c.service == "speak" for c in calls)

        # Bedtime breakthrough chime_flag depends on do_not_disturb, not bedtime_active
        db_dev = register_device(
            hass,
            config_entry_id=entry.entry_id,
            name="Side Doorbell",
            identifiers={("demo", "side_db_w6")},
        )
        register_entity(
            hass,
            "camera.side_door",
            platform="demo",
            unique_id="side_door_cam_w6",
            device_id=db_dev.id,
        )
        register_entity(
            hass,
            "binary_sensor.side_door_doorbell",
            platform="demo",
            unique_id="side_door_ring_w6",
            device_id=db_dev.id,
        )
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door", "camera.side_door"]
        hass.states.async_set("camera.side_door", "idle", {"friendly_name": "Side Door"})
        hass.states.async_set("binary_sensor.side_door_doorbell", "off")
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_CAMERA_VISIBLE_ENTITIES: ["camera.front_door", "camera.side_door"],
                "bedtime_active": True,
                "do_not_disturb": False,
            }
        )
        bind_coordinator_doorbell_listener(coord)

        dispatched: list[dict[str, Any]] = []
        orig_dispatch = coord.async_dispatch_notification

        def _spy_dispatch(**kw: Any) -> Any:
            dispatched.append(kw)
            return orig_dispatch(**kw)

        with monkeypatch.context() as mp:
            mp.setattr(coord, "async_dispatch_notification", _spy_dispatch)
            hass.states.async_set("binary_sensor.side_door_doorbell", "on")
            await hass.async_block_till_done()
        assert len(dispatched) == 1
        assert dispatched[0]["chime"] is True

        # EVENT_HOMEASSISTANT_STOP shuts down both video stream hub and audio manager
        hub_instance = get_camera_stream_hub(hass)
        stop_proc = _FakeSubproc()
        await get_camera_audio_manager(hass).async_register_process(coord.subentry_id, stop_proc)  # type: ignore[arg-type]
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
        await hass.async_block_till_done()
        assert stop_proc.terminated is True
        assert get_domain_data(hass).camera_hub is None
        assert hub_instance is not None
    finally:
        await async_shutdown_doorbell_streams(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_p1_3_l1_wallpapers_singleflight_crop_cache_and_media_import(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover photo singleflight, crop cache bust, tmp sweep, 0-dim repair, media import, and pool fallbacks."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    created_ids: list[str] = []
    try:
        # Leftover dot-prefixed .tmp and .staged_*.jpg files are swept on cold load
        wp_root = get_wallpaper_root(hass)
        orig_dir = originals_dir(wp_root)
        orig_dir.mkdir(parents=True, exist_ok=True)
        stray_tmp = wp_root / ".photo_orphan.jpg.tmp"
        stray_staged = orig_dir / ".staged_leftover.jpg"
        stray_tmp.write_bytes(b"partial")
        stray_staged.write_bytes(b"partial")
        await async_refresh_wallpaper_cache(hass)
        assert not stray_tmp.exists()
        assert not stray_staged.exists()

        # Upload an RGBA PNG (alpha flattening) and verify crop cache bust + singleflight
        png_rgba = _make_png_bytes(400, 300, mode="RGBA", color=(20, 180, 220, 128))
        rec = save_uploaded_photo_bytes(hass, "sky.png", png_rgba, name="Sky")
        pid = rec["id"]
        created_ids.append(pid)

        wp_view = LatterWallpaperProxyView(hass)
        clear_site_http_caches(hass)
        transcode_calls = 0
        orig_transcode = wallpaper_views._transcode_photo_to_baseline_jpeg

        def _slow_transcode(*args: Any, **kwargs: Any) -> bytes:
            nonlocal transcode_calls
            transcode_calls += 1
            return orig_transcode(*args, **kwargs)

        sig = coord.transport.sign_payload_resource(f"wallpaper:{pid}|240|240|square|wallpaper")
        req_url = f"/api/latter/wallpaper/{coord.device_slug}?src={pid}&w=240&h=240&shape=square&mode=wallpaper&sig={sig}"
        with monkeypatch.context() as mp:
            mp.setattr(wallpaper_views, "_transcode_photo_to_baseline_jpeg", _slow_transcode)
            r1, r2 = await asyncio.gather(
                wp_view.get(_make_get_request(req_url), coord.device_slug),
                wp_view.get(_make_get_request(req_url), coord.device_slug),
            )
            assert r1.status == 200 and r2.status == 200
            assert transcode_calls == 1

        # Editing crop immediately busts the cached JPEG (X-Latter-Cache == MISS)
        update_photo_metadata(hass, pid, crop={"x": 0.2, "y": 0.8, "zoom": 2.0})
        r_after_crop = await wp_view.get(_make_get_request(req_url), coord.device_slug)
        assert r_after_crop.status == 200
        assert r_after_crop.headers["X-Latter-Cache"] == "MISS"

        # 0-dimension metadata entry in index.json is repaired from the real JPEG on disk
        idx_path = wp_root / "index.json"
        idx_raw = json.loads(idx_path.read_text(encoding="utf-8"))
        idx_raw["photos"][pid]["width"] = 0
        idx_raw["photos"][pid]["height"] = 0
        idx_path.write_text(json.dumps(idx_raw), encoding="utf-8")
        await async_refresh_wallpaper_cache(hass)
        repaired = get_photo_library_snapshot(hass).photos.get(pid)
        assert repaired is not None
        assert repaired.width == 400 and repaired.height == 300

        # /media import pre-validates paths before creating collection & reports tagged_duplicates
        media_dir = Path(hass.config.config_dir) / "media_w6"
        media_dir.mkdir(parents=True, exist_ok=True)
        (media_dir / "lake.jpg").write_bytes(make_jpeg_bytes(320, 240))
        hass.config.media_dirs = {"local": str(media_dir)}

        conn = RealWsCapture(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="import_media_photos",
            payload={
                "root": "local",
                "paths": ["../escape.jpg"],
                "new_collection_name": "Should Not Exist",
            },
            studio_rev=STUDIO_REV,
        )
        assert conn.errors and conn.errors[-1][1] == "invalid_format"
        assert all(
            c.name != "Should Not Exist" for c in get_photo_library_snapshot(hass).collections
        )

        col_a = create_collection(hass, "Trips")
        col_b = create_collection(hass, "Favorites")
        res_imp1 = import_media_photos_sync(
            hass, hass.config.media_dirs, "local", ["lake.jpg"], collection_id=col_a["id"]
        )
        assert res_imp1["imported"] == 1
        lake_id = res_imp1["photos"][0]["id"]
        created_ids.append(lake_id)

        # Re-importing the same /media file into col_b tags it and returns tagged_duplicates
        res_imp2 = import_media_photos_sync(
            hass, hass.config.media_dirs, "local", ["lake.jpg"], collection_id=col_b["id"]
        )
        assert res_imp2["imported"] == 0
        assert res_imp2["skipped"] == 1
        assert res_imp2["tagged_duplicates"] == 1
        lake_rec = get_photo_library_snapshot(hass).photos.get(lake_id)
        assert lake_rec is not None and col_b["id"] in lake_rec.collections

        # Deleting a photo resets wallpaper_cycle_minutes=0 when single-photo device falls back,
        # and prunes orphaned device_groups baseline references
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_WALLPAPER_MODE: "single",
                CONF_WALLPAPER_SOURCE: pid,
                CONF_WALLPAPER_CYCLE_MINUTES: 15,
            }
        )
        global_cfg = get_global_config(hass)
        global_cfg[CONF_DEVICE_GROUPS] = [
            {
                "id": "bedside",
                "name": "Bedside",
                "device_config": {
                    CONF_WALLPAPER_MODE: "single",
                    CONF_WALLPAPER_SOURCE: pid,
                    CONF_WALLPAPER_CYCLE_MINUTES: 30,
                },
            }
        ]
        get_domain_data(hass).device_groups_cache = None
        conn_del = RealWsCapture(hass)
        await call_ws(
            hass,
            conn_del,
            2,
            "latter/system/command",
            command="delete_photo",
            payload={"photo_id": pid},
            studio_rev=STUDIO_REV,
        )
        assert not conn_del.errors
        assert coord.device_data[CONF_WALLPAPER_MODE] == "off"
        assert coord.device_data[CONF_WALLPAPER_SOURCE] == ""
        assert coord.device_data[CONF_WALLPAPER_CYCLE_MINUTES] == 0
        grp_cfg = next(
            g["device_config"]
            for g in get_global_config(hass)[CONF_DEVICE_GROUPS]
            if g["id"] == "bedside"
        )
        assert grp_cfg[CONF_WALLPAPER_MODE] == "off"
        assert grp_cfg[CONF_WALLPAPER_SOURCE] == ""
        assert grp_cfg[CONF_WALLPAPER_CYCLE_MINUTES] == 0
    finally:
        for pid in created_ids:
            delete_photo(hass, pid)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_l3_backup_full_roundtrip_pruning_and_atomic_rejection(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Full backup export/restore preserves extra System + BLE Device keys, prunes orphans, and stays atomic."""
    assert {
        CONF_BLE_DEVICE_ATTENUATION,
        CONF_BLE_DEVICE_MAX_RADIUS_M,
        CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    }.issubset(set(DEVICE_CONFIG_EXPORT_KEYS))
    assert CONF_BLE_SCANNER_OFFSETS in BACKUP_EXTRA_SYSTEM_KEYS
    assert CONF_DEVICE_GROUPS in BACKUP_EXTRA_SYSTEM_KEYS

    # clean_system_settings prunes orphaned camera_configs keys not in camera_entities
    cleaned = clean_system_settings(
        {
            CONF_CAMERA_ENTITIES: ["camera.front"],
            CONF_CAMERA_CONFIGS: {
                "camera.front": {"label": "Front"},
                "camera.orphan": {"label": "Gone"},
            },
        }
    )
    assert list(cleaned[CONF_CAMERA_CONFIGS].keys()) == ["camera.front"]  # type: ignore[union-attr]

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    created_ids: list[str] = []
    try:
        area_reg = ar.async_get(hass)
        valid_area = area_reg.async_create("Studio Office")

        # Seed rich System + Device + Photo Library state
        global_cfg = get_global_config(hass)
        global_cfg[CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": -3.5}
        global_cfg[CONF_BLE_AREA_SIGNATURES] = {
            valid_area.id: {
                "spots": [
                    {
                        "label": "Desk",
                        "scanners": {"AA:BB:CC:DD:EE:01": {"mean": -58.0, "std": 2.5}},
                        "sample_count": 12,
                    }
                ],
                "captured_at": "2026-12-01T00:00:00Z",
                "sample_count": 12,
            }
        }
        global_cfg[CONF_AREA_ILLUMINANCE_CONFIG] = {
            valid_area.id: {
                "entity_id": "sensor.office_lux",
                "dark_lux": 5.0,
                "bright_lux": 250.0,
            }
        }
        global_cfg[CONF_DEVICE_GROUPS] = [{"id": "desks", "name": "Desks", "device_config": {}}]
        global_cfg[CONF_SECURITY_PIN_HASH] = "pbkdf2_sha256$600000$abcd$ef01"

        coord.update_device_config(
            {
                **coord.device_data,
                CONF_SITE_ID: "primary_site",
                CONF_BLE_DEVICE_ATTENUATION: 3.2,
                CONF_BLE_DEVICE_MAX_RADIUS_M: 9.5,
                CONF_BLE_DEVICE_AWAY_TIMEOUT_S: 180,
            }
        )
        coord.presence.active_area_id = valid_area.id

        col_keep = create_collection(hass, "KeepMe")
        col_drop = create_collection(hass, "DropMe")
        p1 = save_uploaded_photo_bytes(
            hass, "p1.jpg", make_jpeg_bytes(200, 150), name="P1", collection_id=col_keep["id"]
        )
        p2 = save_uploaded_photo_bytes(
            hass, "p2.jpg", make_jpeg_bytes(200, 150), name="P2", collection_id=col_drop["id"]
        )
        created_ids.extend([p1["id"], p2["id"]])

        bundle = build_backup_bundle(hass, "system", [coord])
        assert CONF_SECURITY_PIN_HASH not in bundle.get("global_config", {})
        assert "hmac_secret_hex" not in bundle.get("global_config", {})
        assert bundle["global_config"][CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}
        bkey = next(iter(bundle["devices"].keys()))
        dev_snap = bundle["devices"][bkey]
        assert dev_snap["device_slug"] == coord.device_slug
        assert dev_snap["unique_id"] == (coord.live_subentry().unique_id or "")
        assert dev_snap["device_config"][CONF_SITE_ID] == "primary_site"
        assert dev_snap["device_config"][CONF_BLE_DEVICE_ATTENUATION] == 3.2
        assert dev_snap["device_config"][CONF_BLE_DEVICE_MAX_RADIUS_M] == 9.5
        assert dev_snap["device_config"][CONF_BLE_DEVICE_AWAY_TIMEOUT_S] == 180

        # Atomic phase-1 rejection: invalid device setting rejects whole bundle with ZERO mutation
        bad_bundle = json.loads(json.dumps(bundle))
        bad_bundle["global_config"][CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": 9.0}
        bad_bundle["devices"][bkey]["device_config"]["wallpaper_mode"] = "bogus_mode"
        with pytest.raises(ValueError):
            await async_restore_backup_bundle(hass, bad_bundle, [coord])
        assert get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}

        # Backup prune + active_area_id validation: omit p2 from photo_metadata & remove col_drop;
        # restore must prune col_drop from p2 and ignore non-existent active_area_id / bool slot
        restore_bundle = json.loads(json.dumps(bundle))
        restore_bundle["photo_collections"] = [
            c for c in restore_bundle["photo_collections"] if c["id"] == col_keep["id"]
        ]
        restore_bundle["photo_metadata"].pop(p2["id"], None)
        restore_bundle["devices"][bkey]["active_area_id"] = "nonexistent_area_999"
        restore_bundle["devices"][bkey]["active_remote_slot"] = True
        restore_bundle["global_config"][CONF_SECURITY_PIN_HASH] = "pbkdf2_sha256$600000$rogue$deadbeef"

        # Mutate live state before restore to prove restore puts it back
        get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": 1.0}
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_SITE_ID: "temporary",
                CONF_BLE_DEVICE_ATTENUATION: 1.8,
            }
        )

        summary = await async_restore_backup_bundle(hass, restore_bundle, [coord])
        assert summary["scope"] == "system"
        assert summary["per_device_outcomes"][0]["status"] == "restored"
        assert get_global_config(hass)[CONF_SECURITY_PIN_HASH] == "pbkdf2_sha256$600000$abcd$ef01"
        assert get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}
        assert coord.device_data[CONF_SITE_ID] == "primary_site"
        assert coord.device_data[CONF_BLE_DEVICE_ATTENUATION] == 3.2
        assert coord.presence.active_area_id == valid_area.id
        p2_after = get_photo_library_snapshot(hass).photos.get(p2["id"])
        assert p2_after is not None and col_drop["id"] not in p2_after.collections

        # Verify device-scoped backup preserves CONF_WALLPAPER_COLLECTION
        coord.update_device_config(
            {**coord.device_data, CONF_WALLPAPER_COLLECTION: col_keep["id"]}
        )
        dev_bundle = build_backup_bundle(hass, "device", [coord], target_coordinator=coord)
        assert dev_bundle["device"]["device_config"][CONF_WALLPAPER_COLLECTION] == col_keep["id"]
    finally:
        for pid in created_ids:
            delete_photo(hass, pid)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_l1_alpha_flattening_in_camera_transcode() -> None:
    """RGBA PNG camera frames composite transparently onto black cleanly in transcode_camera_frame."""
    rgba = Image.new("RGBA", (64, 64), (250, 20, 20, 0))
    rgba.paste(Image.new("RGBA", (32, 64), (20, 220, 20, 255)), (32, 0))
    buf = io.BytesIO()
    rgba.save(buf, format="PNG")
    out = transcode_camera_frame(buf.getvalue(), 64, 64, fit="fill")
    with Image.open(io.BytesIO(out)) as im:
        left = im.getpixel((8, 32))
        right = im.getpixel((48, 32))
        assert isinstance(left, tuple) and isinstance(right, tuple)
        assert sum(left) < 30
        assert right[1] > 180


def test_zero_sacrifice_media_cache_and_registry_optimizations() -> None:
    """Cover single-buffer alpha flatten, zero-copy EXIF skip, and zero-alloc media tick checks."""
    # 1. flatten_image_to_rgb: RGB identity, RGBA, LA, and palette-transparency PNG
    rgb_src = Image.new("RGB", (8, 8), (10, 20, 30))
    assert flatten_image_to_rgb(rgb_src) is rgb_src

    rgba = Image.new("RGBA", (3, 1), (0, 0, 0, 0))
    rgba.putpixel((0, 0), (255, 0, 0, 0))
    rgba.putpixel((1, 0), (200, 100, 0, 128))
    rgba.putpixel((2, 0), (10, 220, 30, 255))
    flat_rgba = flatten_image_to_rgb(rgba)
    assert flat_rgba.mode == "RGB"
    assert flat_rgba.getpixel((0, 0)) == (0, 0, 0)
    mid_px = flat_rgba.getpixel((1, 0))
    assert isinstance(mid_px, tuple)
    assert 98 <= mid_px[0] <= 102 and 48 <= mid_px[1] <= 52 and mid_px[2] == 0
    assert flat_rgba.getpixel((2, 0)) == (10, 220, 30)

    la = Image.new("LA", (2, 1), (200, 0))
    la.putpixel((1, 0), (200, 255))
    flat_la = flatten_image_to_rgb(la)
    assert flat_la.getpixel((0, 0)) == (0, 0, 0)
    assert flat_la.getpixel((1, 0)) == (200, 200, 200)

    pal = Image.new("P", (2, 1))
    pal.putpalette([255, 0, 0, 0, 200, 0] + [0] * (768 - 6))
    pal.putpixel((0, 0), 0)
    pal.putpixel((1, 0), 1)
    pal.info["transparency"] = 0
    flat_pal = flatten_image_to_rgb(pal)
    assert flat_pal.getpixel((0, 0)) == (0, 0, 0)
    assert flat_pal.getpixel((1, 0)) == (0, 200, 0)

    # 2. exif_transpose_if_needed: zero-copy when orientation absent/1 or getexif errors, rotates on 6
    plain = Image.new("RGB", (12, 6), (255, 0, 0))
    assert exif_transpose_if_needed(plain) is plain

    exif_rot6 = plain.getexif()
    exif_rot6[0x0112] = 6
    buf = io.BytesIO()
    plain.save(buf, format="JPEG", exif=exif_rot6.tobytes())
    with Image.open(io.BytesIO(buf.getvalue())) as rot_src:
        rotated = exif_transpose_if_needed(rot_src)
        assert rotated.size == (6, 12)

    class _BadExifImg:
        def getexif(self) -> Any:
            raise RuntimeError("corrupt exif")

    bad_img = _BadExifImg()
    assert exif_transpose_if_needed(bad_img) is bad_img  # type: ignore[arg-type]

    # 3. is_media_position_only_tick: zero-alloc in-place attribute comparison
    s1 = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track", "media_position": 10.0, "volume_level": 0.5},
    )
    s2_tick = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={
            "media_title": "Track",
            "media_position": 15.0,
            "media_position_updated_at": "2026-12-01T00:00:05Z",
            "volume_level": 0.5,
        },
    )
    s3_vol = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track", "media_position": 15.0, "volume_level": 0.6},
    )
    s4_added = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track", "volume_level": 0.5, "media_artist": "New"},
    )
    s5_removed = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track"},
    )
    assert is_media_position_only_tick(s1, s2_tick) is True  # type: ignore[arg-type]
    assert is_media_position_only_tick(s1, s3_vol) is False  # type: ignore[arg-type]
    assert is_media_position_only_tick(s1, s4_added) is False  # type: ignore[arg-type]
    assert is_media_position_only_tick(s1, s5_removed) is False  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_etag_and_if_none_match_on_artwork_and_wallpaper_views(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Artwork and wallpaper views emit strong ETag headers and return 304 Not Modified on If-None-Match."""
    clear_site_http_caches(hass)
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # Wallpaper preset view
        wp_view = LatterWallpaperProxyView(hass)
        wp_src = "preset:forest_mountains"
        wp_sig = coord.transport.sign_payload_resource(f"wallpaper:{wp_src}|120|120|square|wallpaper")
        wp_url = (
            f"/api/latter/wallpaper/{coord.device_slug}"
            f"?src={wp_src}&w=120&h=120&shape=square&mode=wallpaper&sig={wp_sig}"
        )
        r_wp_miss = await wp_view.get(_make_get_request(wp_url), coord.device_slug)
        assert r_wp_miss.status == 200
        assert r_wp_miss.headers.get("X-Latter-Cache") == "MISS"
        wp_etag = r_wp_miss.headers.get("ETag")
        assert wp_etag is not None and wp_etag.startswith('"') and wp_etag.endswith('"')
        assert r_wp_miss.body

        r_wp_304 = await wp_view.get(
            _make_get_request(wp_url, headers={"If-None-Match": wp_etag}),
            coord.device_slug,
        )
        assert r_wp_304.status == 304
        assert r_wp_304.headers.get("ETag") == wp_etag
        assert r_wp_304.headers.get("X-Latter-Cache") == "HIT"
        assert not r_wp_304.body

        r_wp_weak = await wp_view.get(
            _make_get_request(wp_url, headers={"if-none-match": f"W/{wp_etag}"}),
            coord.device_slug,
        )
        assert r_wp_weak.status == 304

        r_wp_star = await wp_view.get(
            _make_get_request(wp_url, headers={"If-None-Match": "*"}),
            coord.device_slug,
        )
        assert r_wp_star.status == 304

        r_wp_mismatch = await wp_view.get(
            _make_get_request(wp_url, headers={"If-None-Match": '"0000000000000000"'}),
            coord.device_slug,
        )
        assert r_wp_mismatch.status == 200
        assert r_wp_mismatch.headers.get("X-Latter-Cache") == "HIT"
        assert r_wp_mismatch.body == r_wp_miss.body

        # Artwork proxy view via media_player entity
        spk = "media_player.etag_speaker"
        coord.media.active_speaker = spk
        hass.states.async_set(
            spk,
            "playing",
            {"media_title": "ETag Song", "entity_picture": "/api/media_player_proxy/etag"},
        )
        art_jpg = make_jpeg_bytes(96, 96, color=(40, 120, 200))

        class _FakeEnt:
            async def async_get_media_image(self) -> tuple[bytes, str]:
                return art_jpg, "image/jpeg"

        hass.data["media_player"] = SimpleNamespace(
            get_entity=lambda eid: _FakeEnt() if eid == spk else None
        )
        art_view = LatterArtworkTranscoderView(hass)
        art_sig = coord.transport.sign_payload_resource("artwork|96|96|square")
        art_url = f"/api/latter/artwork/{coord.device_slug}?w=96&h=96&shape=square&sig={art_sig}"

        r_art_miss = await art_view.get(_make_get_request(art_url), coord.device_slug)
        assert r_art_miss.status == 200
        assert r_art_miss.headers.get("X-Latter-Cache") == "MISS"
        art_etag = r_art_miss.headers.get("ETag")
        assert art_etag is not None and art_etag.startswith('"')

        r_art_304 = await art_view.get(
            _make_get_request(art_url, headers={"If-None-Match": art_etag}),
            coord.device_slug,
        )
        assert r_art_304.status == 304
        assert r_art_304.headers.get("ETag") == art_etag
        assert r_art_304.headers.get("X-Latter-Cache") == "HIT"
    finally:
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_camera_view_screensaver_contract_and_wire_encoding(
    hass: Any, setup_latter_hub: Any
) -> None:
    """D-104/D-119: Camera View screensaver prefs, area_context field 44, validation, groups & backup."""
    from custom_components.latter.backup import DEVICE_CONFIG_EXPORT_KEYS
    from custom_components.latter.const import (
        CONF_SCREENSAVER_CAMERA_ENTITY,
        CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    )
    from custom_components.latter.groups.device_groups import (
        GROUP_DISPLAY_DEVICE_KEYS,
        default_group_baseline_config,
        resolve_behavior_key_value,
    )
    from custom_components.latter.protocol_specs import DEVICE_PREF_SPEC_MAP
    from custom_components.latter.select import _DISPLAY_TIER_B_SELECTS
    from custom_components.latter.studio.domains.common import (
        StudioCommandError,
        validate_device_camera_lists,
    )
    from custom_components.latter.studio.settings_cleaners import (
        SettingsScopeError,
        clean_device_settings,
    )

    assert "Camera View" in DEVICE_PREF_SPEC_MAP["screensaver_style"].options
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_layout"].options == ("Grid", "Single")
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_layout"].default == "Grid"
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_clock"].default is False
    assert "screensaver_camera_layout" in _DISPLAY_TIER_B_SELECTS
    assert CONF_SCREENSAVER_CAMERA_ENTITY in DEVICE_CONFIG_EXPORT_KEYS
    assert CONF_SCREENSAVER_CAMERA_GRID_ENTITIES in DEVICE_CONFIG_EXPORT_KEYS
    assert CONF_SCREENSAVER_CAMERA_ENTITY in GROUP_DISPLAY_DEVICE_KEYS
    assert CONF_SCREENSAVER_CAMERA_GRID_ENTITIES in GROUP_DISPLAY_DEVICE_KEYS

    disp_base = default_group_baseline_config(include_display=True)
    assert disp_base["screensaver_camera_layout"] == "Grid"
    assert disp_base["screensaver_camera_clock"] is False
    assert disp_base[CONF_SCREENSAVER_CAMERA_ENTITY] == ""
    assert disp_base[CONF_SCREENSAVER_CAMERA_GRID_ENTITIES] == []
    assert (
        resolve_behavior_key_value(
            {CONF_SCREENSAVER_CAMERA_ENTITY: "camera.front"},
            CONF_SCREENSAVER_CAMERA_ENTITY,
        )
        == "camera.front"
    )
    assert resolve_behavior_key_value(
        {
            CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: [
                "camera.a",
                "camera.b",
                "camera.c",
                "camera.d",
                "camera.e",
            ]
        },
        CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    ) == ["camera.a", "camera.b", "camera.c", "camera.d"]

    cleaned = clean_device_settings(
        {
            "screensaver_style": "Camera View",
            "screensaver_camera_layout": "Single",
            "screensaver_camera_clock": True,
            CONF_SCREENSAVER_CAMERA_ENTITY: "camera.front",
            CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ["camera.front", "camera.back"],
        }
    )
    assert cleaned["screensaver_style"] == "Camera View"
    assert cleaned["screensaver_camera_layout"] == "Single"
    assert cleaned["screensaver_camera_clock"] is True
    assert cleaned[CONF_SCREENSAVER_CAMERA_ENTITY] == "camera.front"
    assert cleaned[CONF_SCREENSAVER_CAMERA_GRID_ENTITIES] == ["camera.front", "camera.back"]

    with pytest.raises(SettingsScopeError):
        clean_device_settings({CONF_SCREENSAVER_CAMERA_ENTITY: "light.kitchen"})

    global_cfg = {CONF_CAMERA_ENTITIES: ["camera.front", "camera.back"]}
    validate_device_camera_lists(
        {
            CONF_SCREENSAVER_CAMERA_ENTITY: "camera.front",
            CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ["camera.back", "camera.front"],
        },
        global_cfg,
    )
    with pytest.raises(StudioCommandError):
        validate_device_camera_lists(
            {CONF_SCREENSAVER_CAMERA_ENTITY: "camera.unknown"},
            global_cfg,
        )
    with pytest.raises(StudioCommandError):
        validate_device_camera_lists(
            {CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ["camera.unknown"]},
            global_cfg,
        )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        sys_cfg = get_global_config(hass)
        sys_cfg[CONF_CAMERA_ENTITIES] = ["camera.front", "camera.back", "camera.garage"]
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_SCREENSAVER_CAMERA_ENTITY: "camera.back",
                CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ["camera.garage", "camera.front"],
            }
        )
        assert coord.prefs.build_screensaver_cameras_wire() == "camera.back|camera.garage,camera.front"
        _cam_st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
        cam_d = json.loads(str(cam_attrs["frames"][0]))["d"]
        assert len(cam_d) == 7
        assert cam_d["screensaver_cameras"] == "camera.back|camera.garage,camera.front"
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
