"""Tests for LatterCameraStreamHub RTSP/MJPEG/snapshot tiers, grid compositor, primer, and semaphore."""

from __future__ import annotations

import asyncio
import io
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.components import camera as ha_camera
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from PIL import Image
import pytest

from custom_components.latter.cameras import (
    grid_hub as grid_hub_mod,
    ingest_tiers as tiers_mod,
    transcode as transcode_mod,
)
from custom_components.latter.cameras.stream_hub import _MAX_CONCURRENT_GRID_PRODUCERS, LatterCameraStreamHub
from custom_components.latter.cameras.transcode import (
    MAX_CONCURRENT_VIDEO_INGESTS,
    CameraFetchError,
    CameraIngest,
    CameraIngestLimitError,
    CameraSubscriber,
    compose_grid_frame,
    compute_grid_cell_size,
    format_mjpeg_chunk,
)
from custom_components.latter.const import CONF_CAMERA_ENTITIES
from custom_components.latter.coordinator.intercom_state import IntercomSession
from custom_components.latter.http.camera_views import _allowed_camera_entities_for_device
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.intercom.call_hub import CallHub
from custom_components.latter.intercom.session import CallParticipant, CallSession
from custom_components.latter.media_cache import MediaBudgetManager
from tests.helpers import (
    FakeFfmpegStdout,
    FakeFfmpegSubproc,
    install_camera_mocks,
    jpeg_dimensions,
    make_baseline_420_jpeg,
    make_jpeg_bytes,
)


def _make_stalling_ffmpeg_proc(chunks: list[bytes], *, stall_after: bool = True) -> FakeFfmpegSubproc:
    return FakeFfmpegSubproc(chunks, stall_after=stall_after)


async def test_rtsp_tier_1_ingest_fanout_and_zero_copy(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two subscribers on one RTSP camera share 1 FFmpeg ingest; exact match is zero-copy, smaller downscales."""
    # Disable parallel snapshot primer via HomeAssistantError so frame #1 strictly exercises zero-copy RTSP pass-through
    install_camera_mocks(
        monkeypatch,
        images={"camera.front_door": HomeAssistantError("primer disabled")},
        streams={"camera.front_door": "rtsp://10.0.0.10/front"},
    )
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    frame_a = make_baseline_420_jpeg(464, 256)
    frame_b = make_baseline_420_jpeg(464, 256)
    spawned: list[_make_stalling_ffmpeg_proc] = []

    async def _fake_exec(*cmd: str, **_kwargs: Any) -> _make_stalling_ffmpeg_proc:
        _ = cmd
        proc = _make_stalling_ffmpeg_proc(
            [format_mjpeg_chunk(frame_a), format_mjpeg_chunk(frame_b)],
            stall_after=True,
        )
        spawned.append(proc)
        return proc

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    transcode_calls: list[tuple[int, int]] = []
    orig_transcode = tiers_mod.transcode_camera_frame

    def _spy_transcode(raw: bytes, max_w: int, max_h: int, **kwargs: Any) -> bytes:
        transcode_calls.append((max_w, max_h))
        return orig_transcode(raw, max_w, max_h, **kwargs)

    monkeypatch.setattr(tiers_mod, "transcode_camera_frame", _spy_transcode)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        gen_primary = hub.async_iter_stream_frames(
            "camera.front_door", 466, 466, fps=10, fit="contain"
        )
        gen_secondary = hub.async_iter_stream_frames(
            "camera.front_door", 240, 240, fps=5, fit="contain"
        )

        # Primary exact match gets zero-copy JPEG bytes
        p_frame = await anext(gen_primary)
        assert p_frame == frame_a
        assert len(spawned) == 1
        assert transcode_calls == []
        assert hub._ingests["camera.front_door"].source_tier == "rtsp"

        # Secondary smaller subscriber reuses the SAME single FFmpeg ingest and downscales via Pillow
        s_frame = await anext(gen_secondary)
        assert len(spawned) == 1
        assert transcode_calls == [(240, 240)]
        sw, sh = jpeg_dimensions(s_frame)
        assert sw <= 240 and sh <= 240 and sw % 16 == 0 and sh % 16 == 0

        await gen_primary.aclose()
        await gen_secondary.aclose()
        # Idle teardown stops FFmpeg cleanly after idle_timeout_s
        await asyncio.sleep(0.18)
        assert len(hub._ingests) == 0
        assert spawned[0].terminated is True
    finally:
        await hub.async_shutdown()


async def test_mjpeg_tier2_fallback_when_no_rtsp(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When `async_get_stream_source` returns None, hub cascades to Tier 2 `camera.async_get_mjpeg_stream`."""
    raw_frame = make_baseline_420_jpeg(320, 192)
    mjpeg_payload = format_mjpeg_chunk(raw_frame)

    async def _fake_mjpeg_stream(_hass: Any, _request: Any, entity_id: str) -> Any:
        assert entity_id == "camera.garage"
        return SimpleNamespace(body=mjpeg_payload)

    install_camera_mocks(monkeypatch, mjpeg_fn=_fake_mjpeg_stream)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        chunks_gen = hub.async_iter_mjpeg_chunks("camera.garage", 320, 240, fps=5)
        chunk = await anext(chunks_gen)
        assert chunk.startswith(b"--latterframe\r\n")
        assert f"Content-Length: {len(raw_frame)}\r\n\r\n".encode("ascii") in chunk
        assert hub._ingests["camera.garage"].source_tier == "mjpeg"
        await chunks_gen.aclose()
    finally:
        await hub.async_shutdown()


async def test_snapshot_tier3_fallback_when_no_rtsp_or_mjpeg(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When RTSP and MJPEG are unavailable, hub falls back to Tier 3 paced `camera.async_get_image`."""
    install_camera_mocks(
        monkeypatch, images={"camera.cloud_cam": make_jpeg_bytes(640, 360)}
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        gen = hub.async_iter_stream_frames(
            "camera.cloud_cam", 320, 240, fps=10, fit="contain"
        )
        frame = await anext(gen)
        assert frame.startswith(b"\xff\xd8")
        w, h = jpeg_dimensions(frame)
        assert w % 16 == 0 and h % 16 == 0 and w <= 320 and h <= 240
        assert hub._ingests["camera.cloud_cam"].source_tier == "snapshot"
        await gen.aclose()
    finally:
        await hub.async_shutdown()


async def test_grid_compositor_with_one_offline_camera(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2x2 Grid composites 3 live cameras + 1 offline camera into one 16px-aligned Baseline JPEG."""
    images, _ = install_camera_mocks(
        monkeypatch,
        images={
            "camera.front": make_jpeg_bytes(640, 360),
            "camera.back": make_jpeg_bytes(640, 480),
            "camera.driveway": make_jpeg_bytes(360, 640),
            "camera.broken": RuntimeError("Camera offline"),
        },
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

    hass.states.async_set("camera.front", "idle", {"friendly_name": "Front Door"})
    hass.states.async_set("camera.back", "idle", {"friendly_name": "Backyard"})
    hass.states.async_set("camera.driveway", "idle", {"friendly_name": "Driveway"})
    hass.states.async_set(
        "camera.broken", "unavailable", {"friendly_name": "Side Gate"}
    )

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        grid_gen = hub.async_iter_grid_mjpeg_chunks(
            ["camera.front", "camera.back", "camera.driveway", "camera.broken"],
            width=800,
            height=480,
            fps=5,
            fit="contain",
        )
        chunk = await anext(grid_gen)
        assert chunk.startswith(b"--latterframe\r\n")
        assert b"Content-Length: " in chunk
        jpeg_bytes = chunk.split(b"\r\n\r\n", 1)[1][:-2]
        assert jpeg_dimensions(jpeg_bytes) == (800, 480)
        await grid_gen.aclose()
    finally:
        await hub.async_shutdown()

    # Pure compose_grid_frame check with corrupt frame bytes falls back to clean offline tile
    front_bytes = images["camera.front"]
    back_bytes = images["camera.back"]
    assert isinstance(front_bytes, bytes) and isinstance(back_bytes, bytes)
    direct = compose_grid_frame(
        [front_bytes, b"NOT_AN_IMAGE", None, back_bytes],
        ["Front", "Corrupt", "Offline", "Back"],
        466,
        466,
        fit="contain",
    )
    assert jpeg_dimensions(direct) == (464, 464)


async def test_instant_snapshot_warm_hit_and_cold_miss(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`async_get_snapshot` returns warm ingest frame immediately without fetching; cold miss fetches & transcodes."""
    images, _ = install_camera_mocks(
        monkeypatch, images={"camera.patio": make_jpeg_bytes(640, 360)}
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

    fetch_count = 0
    orig_get_image = ha_camera.async_get_image

    async def _counting_get_image(h: Any, eid: str, **kw: Any) -> Any:
        nonlocal fetch_count
        fetch_count += 1
        return await orig_get_image(h, eid, **kw)

    monkeypatch.setattr(ha_camera, "async_get_image", _counting_get_image)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.2)
    try:
        # Cold miss fetches via camera.async_get_image with uncropped contain default
        cold_bytes, was_warm = await hub.async_get_snapshot("camera.patio", 466, 466)
        assert was_warm is False
        assert fetch_count == 1
        assert jpeg_dimensions(cold_bytes) == (464, 256)

        # Start a stream so the ingest is warm
        gen = hub.async_iter_stream_frames("camera.patio", 466, 466, fps=10)
        stream_frame = await anext(gen)
        count_after_start = fetch_count

        # Warm hit serves directly from memory without an extra camera.async_get_image call
        warm_bytes, was_warm2 = await hub.async_get_snapshot("camera.patio", 466, 466)
        assert was_warm2 is True
        assert warm_bytes == stream_frame
        assert fetch_count == count_after_start

        await gen.aclose()
    finally:
        await hub.async_shutdown()

    # Cold fetch error raises CameraFetchError
    images["camera.err"] = RuntimeError("timeout")
    with pytest.raises(CameraFetchError):
        await hub.async_get_snapshot("camera.err", 320, 240)


async def test_video_semaphore_cap_and_shutdown_cleanup(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dedicated video semaphore enforces max concurrent distinct ingests and releases cleanly on shutdown."""
    assert MAX_CONCURRENT_VIDEO_INGESTS == 6
    images, _ = install_camera_mocks(monkeypatch)
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=2, idle_timeout_s=0.1)
    gens: list[Any] = []
    try:
        for cid in ("camera.c1", "camera.c2"):
            images[cid] = make_jpeg_bytes(320, 240)
            g = hub.async_iter_stream_frames(cid, 320, 240, fps=5)
            await anext(g)
            gens.append(g)

        assert len(hub._ingests) == 2

        # A second subscriber on an existing camera succeeds without consuming another slot
        g_shared = hub.async_iter_stream_frames("camera.c1", 160, 128, fps=5)
        await anext(g_shared)
        gens.append(g_shared)
        assert len(hub._ingests) == 2

        # A 3rd distinct camera exceeds max_concurrent_ingests=2
        images["camera.c3"] = make_jpeg_bytes(320, 240)
        g_over = hub.async_iter_stream_frames("camera.c3", 320, 240, fps=5)
        with pytest.raises(CameraIngestLimitError):
            await anext(g_over)

        # Shutdown tears down all ingests and releases semaphore slots
        await hub.async_shutdown()
        assert len(hub._ingests) == 0
        for g in gens:
            await g.aclose()

        # Semaphore is free again after shutdown
        g_after = hub.async_iter_stream_frames("camera.c3", 320, 240, fps=5)
        assert (await anext(g_after)).startswith(b"\xff\xd8")
        await g_after.aclose()
    finally:
        await hub.async_shutdown()


async def test_cold_rtsp_snapshot_primer_and_lru_idle_eviction(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cold RTSP emits an instant parallel snapshot primer, and idle warm ingests evict LRU when full."""
    live_jpeg = make_baseline_420_jpeg(464, 256)
    snap_jpeg = make_baseline_420_jpeg(464, 256)
    install_camera_mocks(
        monkeypatch,
        images={"camera.slow_rtsp": snap_jpeg, "camera.cam_two": snap_jpeg},
        streams={
            "camera.slow_rtsp": "rtsp://10.0.0.99/slow",
            "camera.cam_two": "rtsp://10.0.0.99/two",
        },
    )
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    release_rtsp = asyncio.Event()

    class _DelayedStdout:
        def __init__(self) -> None:
            self._sent = False
            self._closed = False
            self._eof_gate = asyncio.Event()

        async def read(self, _n: int = 32768) -> bytes:
            if not self._sent and not self._closed:
                await release_rtsp.wait()
                if self._closed:
                    return b""
                self._sent = True
                return format_mjpeg_chunk(live_jpeg)
            if not self._closed:
                await self._eof_gate.wait()
            return b""

        def close(self) -> None:
            self._closed = True
            release_rtsp.set()
            self._eof_gate.set()

    class _DelayedProc:
        def __init__(self) -> None:
            self.stdout = _DelayedStdout()
            self.returncode: int | None = None

        def terminate(self) -> None:
            self.returncode = 0
            self.stdout.close()

        def kill(self) -> None:
            self.returncode = -9
            self.stdout.close()

        async def wait(self) -> int:
            return 0

    async def _fake_exec(*_cmd: str, **_kwargs: Any) -> _DelayedProc:
        return _DelayedProc()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    # Cap at 1 ingest with a long 10s idle timer to test LRU idle eviction
    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=1, idle_timeout_s=10.0)
    try:
        gen1 = hub.async_iter_stream_frames(
            "camera.slow_rtsp", 464, 256, fps=10, fit="contain"
        )
        # Primer delivers frame #0 immediately even while RTSP is still blocked waiting for IDR keyframe!
        primer_frame = await asyncio.wait_for(anext(gen1), timeout=1.0)
        assert primer_frame.startswith(b"\xff\xd8")
        # Now release RTSP live frame and confirm seamless live handover
        release_rtsp.set()
        live_frame = await asyncio.wait_for(anext(gen1), timeout=1.0)
        assert live_frame == live_jpeg
        await gen1.aclose()
        await asyncio.sleep(0.02)
        # Ingest #1 is warm and idle in its 10s window
        assert len(hub._ingests) == 1

        # Subscribing to camera #2 immediately evicts idle camera #1 instead of raising CameraIngestLimitError
        gen2 = hub.async_iter_stream_frames(
            "camera.cam_two", 464, 256, fps=10, fit="contain"
        )
        frame2 = await asyncio.wait_for(anext(gen2), timeout=1.0)
        assert frame2.startswith(b"\xff\xd8")
        assert "camera.slow_rtsp" not in hub._ingests
        assert "camera.cam_two" in hub._ingests
        await gen2.aclose()
    finally:
        await hub.async_shutdown()


async def test_offline_stream_fast_fail_grid_429_and_rtsp_fallback(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Offline camera fails fast with CameraFetchError, saturated grid raises CameraIngestLimitError, and dead RTSP falls back."""
    images, streams = install_camera_mocks(
        monkeypatch, images={"camera.dead": RuntimeError("camera down")}
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=1, idle_timeout_s=0.1)
    try:
        # 1) Offline camera raises CameraFetchError promptly (does not hang until timeout)
        gen_dead = hub.async_iter_stream_frames(
            "camera.dead", 320, 240, fps=5, wait_timeout_s=5.0
        )
        with pytest.raises(CameraFetchError):
            await asyncio.wait_for(anext(gen_dead), timeout=1.0)
        await gen_dead.aclose()
        await hub.async_shutdown()

        # 2) Saturated video semaphore raises CameraIngestLimitError when 0 grid slots can attach
        images["camera.live1"] = make_jpeg_bytes(320, 240)
        images["camera.live2"] = make_jpeg_bytes(320, 240)
        g_hold = hub.async_iter_stream_frames("camera.live1", 320, 240, fps=5)
        await anext(g_hold)
        g_grid = hub.async_iter_grid_frames(["camera.live2"], 320, 240, fps=5)
        with pytest.raises(CameraIngestLimitError):
            await anext(g_grid)
        await g_grid.aclose()
        await g_hold.aclose()
        await hub.async_shutdown()

        # 3) RTSP camera that stops producing frames falls back to Tier 3 Snapshot after retries
        streams["camera.flaky"] = "rtsp://10.0.0.99/flaky"
        images["camera.flaky"] = make_jpeg_bytes(320, 240)
        rtsp_calls = 0

        async def _flaky_exec(*_cmd: str, **_kw: Any) -> _make_stalling_ffmpeg_proc:
            nonlocal rtsp_calls
            rtsp_calls += 1
            if rtsp_calls == 1:
                return _make_stalling_ffmpeg_proc(
                    [format_mjpeg_chunk(make_baseline_420_jpeg(320, 240))],
                    stall_after=False,
                )
            return _make_stalling_ffmpeg_proc([], stall_after=False)

        monkeypatch.setattr(asyncio, "create_subprocess_exec", _flaky_exec)
        orig_sleep = asyncio.sleep

        async def _fast_sleep(delay: float) -> None:
            await orig_sleep(min(delay, 0.005))

        with monkeypatch.context() as mp:
            mp.setattr(asyncio, "sleep", _fast_sleep)
            g_flaky = hub.async_iter_stream_frames("camera.flaky", 320, 240, fps=10)
            await anext(g_flaky)
            # Wait briefly for dead RTSP retries to exhaust and fall back to Tier 3 snapshot
            for _ in range(30):
                ing = hub._ingests.get("camera.flaky")
                if ing is not None and ing.source_tier == "snapshot":
                    break
                await orig_sleep(0.01)
            assert hub._ingests["camera.flaky"].source_tier == "snapshot"
            await g_flaky.aclose()
    finally:
        await hub.async_shutdown()


async def test_grid_shared_producer_and_dirty_frame_skip(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Multiple clients share 1 grid compositor and unchanged tiles skip redundant Pillow encodes."""
    compose_calls = 0
    orig_compose = grid_hub_mod.compose_grid_frame

    def _spy_compose(*args: Any, **kwargs: Any) -> bytes:
        nonlocal compose_calls
        compose_calls += 1
        return orig_compose(*args, **kwargs)

    monkeypatch.setattr(grid_hub_mod, "compose_grid_frame", _spy_compose)

    frame_a1 = make_baseline_420_jpeg(384, 224)
    frame_a2 = make_baseline_420_jpeg(384, 224)
    frame_b1 = make_baseline_420_jpeg(384, 224)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=5.0)
    try:
        ing_a = CameraIngest(
            entity_id="camera.grid_a", stream_w=384, stream_h=224, stream_fps=15
        )
        ing_a.publish(frame_a1, (384, 224, "contain", 0))
        ing_b = CameraIngest(
            entity_id="camera.grid_b", stream_w=384, stream_h=224, stream_fps=15
        )
        ing_b.publish(frame_b1, (384, 224, "contain", 0))
        hub._ingests["camera.grid_a"] = ing_a
        hub._ingests["camera.grid_b"] = ing_b

        gen1 = hub.async_iter_grid_frames(
            ["camera.grid_a", "camera.grid_b"],
            800,
            480,
            fps=15,
            fit="contain",
            wait_timeout_s=0.05,
        )
        gen2 = hub.async_iter_grid_frames(
            ["camera.grid_a", "camera.grid_b"],
            800,
            480,
            fps=15,
            fit="contain",
            wait_timeout_s=0.05,
        )
        gen3 = hub.async_iter_grid_frames(
            ["camera.grid_a", "camera.grid_b"],
            800,
            480,
            fps=15,
            fit="contain",
            wait_timeout_s=0.05,
        )

        f1, f2, f3 = await asyncio.gather(anext(gen1), anext(gen2), anext(gen3))
        assert f1 == f2 == f3
        assert jpeg_dimensions(f1) == (800, 480)
        assert len(hub._grid_producers) == 1
        assert compose_calls == 1

        # Wait across multiple 15-FPS ticks with unchanged tile seqs -> dirty-frame skip keeps count at 1
        await asyncio.sleep(0.18)
        assert compose_calls == 1

        # Keepalive timeout still serves cached JPEG without re-running Pillow
        ka = await asyncio.wait_for(anext(gen1), timeout=0.5)
        assert ka == f1
        assert compose_calls == 1

        # Advancing one tile seq triggers exactly 1 new grid compose fanned out to all 3 subscribers
        ing_a.publish(frame_a2, (384, 224, "contain", 0))
        u1, u2, u3 = await asyncio.wait_for(
            asyncio.gather(anext(gen1), anext(gen2), anext(gen3)), timeout=1.0
        )
        assert u1 == u2 == u3
        assert compose_calls == 2

        await gen1.aclose()
        await gen2.aclose()
        assert len(hub._grid_producers) == 1
        await gen3.aclose()
        assert len(hub._grid_producers) == 0
    finally:
        await hub.async_shutdown()


async def test_native_snapshot_no_size_hints_and_restart_holdback(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`async_get_image` omits width/height, warm Grid->Single holds stale frames, and primer uses cached RTSP dims."""
    get_img_kwargs: list[dict[str, Any]] = []
    snap_4x3 = make_jpeg_bytes(640, 480)

    async def _spy_get_image(
        _hass: Any, _entity_id: str, *_args: Any, **kwargs: Any
    ) -> ha_camera.Image:
        get_img_kwargs.append(dict(kwargs))
        return ha_camera.Image("image/jpeg", snap_4x3)

    install_camera_mocks(
        monkeypatch,
        streams={"camera.porch": "rtsp://10.0.0.20/porch"},
    )
    monkeypatch.setattr(ha_camera, "async_get_image", _spy_get_image)
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    # 1) RTSP Tier 1: warm Grid (224x144) -> Single (464x464) holds back stale Grid frame until restarted FFmpeg emits
    grid_frame = make_baseline_420_jpeg(224, 128)
    full_frame = make_baseline_420_jpeg(464, 256)
    spawn_idx = 0

    async def _fake_exec(*cmd: str, **_kwargs: Any) -> _make_stalling_ffmpeg_proc:
        nonlocal spawn_idx
        _ = cmd
        spawn_idx += 1
        if spawn_idx == 1:
            return _make_stalling_ffmpeg_proc([format_mjpeg_chunk(grid_frame)], stall_after=True)
        return _make_stalling_ffmpeg_proc([format_mjpeg_chunk(full_frame)], stall_after=True)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        gen_grid = hub.async_iter_stream_frames("camera.porch", 224, 144, fps=5, fit="contain")
        gf = await asyncio.wait_for(anext(gen_grid), timeout=2.0)
        if jpeg_dimensions(gf) == (192, 144):
            gf = await asyncio.wait_for(anext(gen_grid), timeout=2.0)
        assert jpeg_dimensions(gf) == (224, 128)
        assert hub._rtsp_output_dims.get(("camera.porch", 224, 144, "contain", 0)) == (224, 128)

        # Single attaches while Grid ingest is warm at 224x144 -> must NOT emit 224x128 stale frame
        gen_single = hub.async_iter_stream_frames("camera.porch", 464, 464, fps=10, fit="contain")
        sf = await asyncio.wait_for(anext(gen_single), timeout=2.0)
        if jpeg_dimensions(sf) == (464, 352):
            sf = await asyncio.wait_for(anext(gen_single), timeout=2.0)
        assert jpeg_dimensions(sf) == (464, 256)
        assert hub._rtsp_output_dims.get(("camera.porch", 464, 464, "contain", 0)) == (464, 256)

        await gen_grid.aclose()
        await gen_single.aclose()
        await asyncio.sleep(0.18)
        assert len(hub._ingests) == 0

        # 2) Cold restart with slow RTSP: primer runs with cached exact_size=(464, 256) despite 4:3 snapshot
        async def _slow_exec(*_cmd: str, **_kwargs: Any) -> _make_stalling_ffmpeg_proc:
            return _make_stalling_ffmpeg_proc([], stall_after=True)

        monkeypatch.setattr(asyncio, "create_subprocess_exec", _slow_exec)
        gen_cold = hub.async_iter_stream_frames("camera.porch", 464, 464, fps=10, fit="contain")
        primer_frame = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        assert jpeg_dimensions(primer_frame) == (464, 256)
        await gen_cold.aclose()

        # 3) Tier 3 Snapshot camera: Grid -> Single upgrade clears restart_event without stalling
        monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)
        gen_t3_grid = hub.async_iter_stream_frames("camera.snap_only", 224, 144, fps=5, fit="contain")
        t3_gf = await asyncio.wait_for(anext(gen_t3_grid), timeout=2.0)
        assert jpeg_dimensions(t3_gf)[0] <= 224

        gen_t3_single = hub.async_iter_stream_frames("camera.snap_only", 464, 464, fps=5, fit="contain")
        t3_sf = await asyncio.wait_for(anext(gen_t3_single), timeout=2.0)
        assert jpeg_dimensions(t3_sf) == (464, 352)
        await gen_t3_grid.aclose()
        await gen_t3_single.aclose()

        # Verify async_get_image was never called with width or height kwargs
        assert len(get_img_kwargs) >= 2
        for kw in get_img_kwargs:
            assert "width" not in kw
            assert "height" not in kw
    finally:
        await hub.async_shutdown()


def _measure_grid_tile_bbox(
    grid_jpeg: bytes, out_w: int, out_h: int, quad_idx: int
) -> tuple[int, int] | None:
    """Return `(tile_w, tile_h)` of the bright green tile inside quadrant `quad_idx`, or `None` if offline."""
    cell_w, cell_h = compute_grid_cell_size(out_w, out_h)
    margin_x = max(0, (out_w - (cell_w * 2 + 2)) // 2)
    margin_y = max(0, (out_h - (cell_h * 2 + 2)) // 2)
    qx = margin_x + (quad_idx % 2) * (cell_w + 2)
    qy = margin_y + (quad_idx // 2) * (cell_h + 2)
    with Image.open(io.BytesIO(grid_jpeg)) as im:
        crop = im.convert("RGB").crop((qx, qy, qx + cell_w, qy + cell_h))
        r_ch, g_ch, _b_ch = crop.split()
        mask = Image.eval(
            Image.composite(
                g_ch,
                Image.new("L", crop.size, 0),
                r_ch.point(lambda p: 255 if p < 100 else 0),
            ),
            lambda p: 255 if p > 150 else 0,
        )
        bbox = mask.getbbox()
    if bbox is None:
        return None
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _make_bright_baseline_jpeg(width: int, height: int) -> bytes:
    return make_jpeg_bytes(width, height, (20, 240, 20))


async def test_grid_primer_warm_single_and_restart_holdback(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Desk Grid primer->RTSP, warm Single->Grid, and rotated/fill Single->Grid holdback all avoid tile resizes."""
    rtsp_gate = asyncio.Event()

    class _GatedStdout:
        def __init__(self, chunks: list[bytes], gate: asyncio.Event) -> None:
            self._chunks = list(chunks)
            self._gate = gate
            self._closed = False
            self._stall = asyncio.Event()

        def close(self) -> None:
            self._closed = True
            self._gate.set()
            self._stall.set()

        async def read(self, _n: int = 32768) -> bytes:
            await self._gate.wait()
            if self._closed:
                return b""
            if self._chunks:
                return self._chunks.pop(0)
            await self._stall.wait()
            return b""

    class _GatedProc:
        def __init__(self, chunks: list[bytes], gate: asyncio.Event) -> None:
            self.stdout = _GatedStdout(chunks, gate)
            self.returncode: int | None = None

        def terminate(self) -> None:
            self.returncode = 0
            self.stdout.close()

        def kill(self) -> None:
            self.returncode = -9
            self.stdout.close()

        async def wait(self) -> int:
            return self.returncode or 0

    install_camera_mocks(
        monkeypatch,
        images={
            "camera.driveway": _make_bright_baseline_jpeg(1280, 720),
            "camera.front_door": _make_bright_baseline_jpeg(960, 720),
            "camera.side_yard": _make_bright_baseline_jpeg(1280, 720),
        },
        streams={
            "camera.driveway": "rtsp://10.0.0.1/driveway",
            "camera.front_door": "rtsp://10.0.0.1/front_door",
            "camera.side_yard": "rtsp://10.0.0.1/side_yard",
        },
    )
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    rtsp_16x9_grid = _make_bright_baseline_jpeg(336, 192)
    rtsp_4x3_grid = _make_bright_baseline_jpeg(336, 256)
    rtsp_16x9_single = _make_bright_baseline_jpeg(720, 400)
    rtsp_4x3_single = _make_bright_baseline_jpeg(720, 544)
    rtsp_side_rot90 = _make_bright_baseline_jpeg(400, 720)
    rtsp_side_grid = _make_bright_baseline_jpeg(336, 192)
    side_spawns = 0

    async def _fake_exec(*cmd: str, **_kwargs: Any) -> Any:
        nonlocal side_spawns
        url = cmd[cmd.index("-i") + 1]
        if url.endswith("/driveway"):
            if "scale=336:256:" in cmd[cmd.index("-vf") + 1]:
                return _GatedProc([format_mjpeg_chunk(rtsp_16x9_grid)], rtsp_gate)
            return _make_stalling_ffmpeg_proc([format_mjpeg_chunk(rtsp_16x9_single)], stall_after=True)
        if url.endswith("/front_door"):
            if "scale=336:256:" in cmd[cmd.index("-vf") + 1]:
                return _GatedProc([format_mjpeg_chunk(rtsp_4x3_grid)], rtsp_gate)
            return _make_stalling_ffmpeg_proc([format_mjpeg_chunk(rtsp_4x3_single)], stall_after=True)
        side_spawns += 1
        if side_spawns == 1:
            return _make_stalling_ffmpeg_proc([format_mjpeg_chunk(rtsp_side_rot90)], stall_after=True)
        return _make_stalling_ffmpeg_proc([format_mjpeg_chunk(rtsp_side_grid)], stall_after=True)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=5.0)
    try:
        # 1) Cold Desk Grid (688x528 -> 336x256 cells): primer frames match RTSP frames with 0px jump
        gen_cold = hub.async_iter_grid_frames(
            ["camera.driveway", "camera.front_door"], 688, 528, fps=15, fit="contain"
        )
        primer_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        # Advance until both primer tiles are composited into the grid frame
        for _ in range(10):
            if (
                _measure_grid_tile_bbox(primer_grid, 688, 528, 0) is not None
                and _measure_grid_tile_bbox(primer_grid, 688, 528, 1) is not None
            ):
                break
            primer_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        assert hub._ingests["camera.driveway"].live_seq == 0
        assert hub._ingests["camera.front_door"].live_seq == 0
        assert _measure_grid_tile_bbox(primer_grid, 688, 528, 0) == (336, 192)
        assert _measure_grid_tile_bbox(primer_grid, 688, 528, 1) == (336, 256)

        rtsp_gate.set()
        rtsp_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        for _ in range(10):
            producer = next(iter(hub._grid_producers.values()))
            if producer.last_dirty_sig is not None and producer.last_dirty_sig[0] == (2, 2):
                break
            rtsp_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        assert hub._ingests["camera.driveway"].live_seq >= 1
        assert hub._ingests["camera.front_door"].live_seq >= 1
        assert _measure_grid_tile_bbox(rtsp_grid, 688, 528, 0) == (336, 192)
        assert _measure_grid_tile_bbox(rtsp_grid, 688, 528, 1) == (336, 256)
        await gen_cold.aclose()

        # 2) Warm Single/Carousel (720x400 / 720x544) -> Desk Grid keeps exact (336, 192) / (336, 256)
        await hub.async_shutdown()
        gen_s1 = hub.async_iter_stream_frames("camera.driveway", 720, 720, fps=12, fit="contain")
        gen_s2 = hub.async_iter_stream_frames("camera.front_door", 720, 720, fps=12, fit="contain")
        await asyncio.wait_for(anext(gen_s1), timeout=2.0)
        await asyncio.wait_for(anext(gen_s2), timeout=2.0)
        await gen_s1.aclose()
        await gen_s2.aclose()

        gen_warm_grid = hub.async_iter_grid_frames(
            ["camera.driveway", "camera.front_door"], 688, 528, fps=15, fit="contain"
        )
        warm_grid = await asyncio.wait_for(anext(gen_warm_grid), timeout=2.0)
        assert _measure_grid_tile_bbox(warm_grid, 688, 528, 0) == (336, 192)
        assert _measure_grid_tile_bbox(warm_grid, 688, 528, 1) == (336, 256)
        await gen_warm_grid.aclose()

        # 3) Warm Single with rot=90 -> Grid (rot=0) holds back sideways frame until restart completes
        gen_rot = hub.async_iter_stream_frames(
            "camera.side_yard", 720, 720, fps=10, fit="contain", rot=90
        )
        rot_frame = await asyncio.wait_for(anext(gen_rot), timeout=2.0)
        assert jpeg_dimensions(rot_frame) == (400, 720)
        await gen_rot.aclose()

        gen_rot_grid = hub.async_iter_grid_frames(
            ["camera.side_yard"], 688, 528, fps=15, fit="contain"
        )
        first_rot_grid = await asyncio.wait_for(anext(gen_rot_grid), timeout=2.0)
        assert _measure_grid_tile_bbox(first_rot_grid, 688, 528, 0) == (336, 192)
        assert side_spawns == 2
        await gen_rot_grid.aclose()
    finally:
        await hub.async_shutdown()


async def test_warm_grid_to_single_upgrade_instant_primer_and_nonblocking_reap(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Warm Grid->Single upgrade emits an instant upgraded primer without blocking on slow old-proc exit or IDR wait."""
    snap_16x9 = make_jpeg_bytes(1280, 720)
    grid_frame = make_baseline_420_jpeg(240, 240)
    single_live_frame = make_baseline_420_jpeg(720, 400)
    release_single_idr = asyncio.Event()
    slow_term_wait_done = asyncio.Event()
    stream_source_calls = 0

    install_camera_mocks(
        monkeypatch,
        images={"camera.front_door": snap_16x9},
        streams={"camera.front_door": "rtsp://10.0.0.15/front"},
    )
    orig_stream_source = ha_camera.async_get_stream_source

    async def _counting_stream_source(h: Any, eid: str) -> str | None:
        nonlocal stream_source_calls
        stream_source_calls += 1
        return await orig_stream_source(h, eid)

    monkeypatch.setattr(ha_camera, "async_get_stream_source", _counting_stream_source)
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    class _SlowTermProc:
        def __init__(self) -> None:
            self.stdout = FakeFfmpegStdout([format_mjpeg_chunk(grid_frame)], stall_after=True)
            self.returncode: int | None = None
            self.terminated = False
            self.killed = False

        def terminate(self) -> None:
            self.terminated = True
            self.stdout.close()

        def kill(self) -> None:
            self.killed = True
            self.returncode = -9
            self.stdout.close()

        async def wait(self) -> int:
            try:
                await asyncio.sleep(1.2)
            finally:
                self.returncode = 0
                slow_term_wait_done.set()
            return self.returncode

    class _GatedSingleStdout:
        def __init__(self) -> None:
            self._sent = False
            self._closed = False
            self._eof_gate = asyncio.Event()

        def close(self) -> None:
            self._closed = True
            release_single_idr.set()
            self._eof_gate.set()

        async def read(self, _n: int = 32768) -> bytes:
            if not self._sent and not self._closed:
                await release_single_idr.wait()
                if self._closed:
                    return b""
                self._sent = True
                return format_mjpeg_chunk(single_live_frame)
            if not self._closed:
                await self._eof_gate.wait()
            return b""

    class _GatedSingleProc:
        def __init__(self) -> None:
            self.stdout = _GatedSingleStdout()
            self.returncode: int | None = None

        def terminate(self) -> None:
            self.returncode = 0
            self.stdout.close()

        def kill(self) -> None:
            self.returncode = -9
            self.stdout.close()

        async def wait(self) -> int:
            return self.returncode or 0

    spawned: list[Any] = []

    async def _fake_exec(*_cmd: str, **_kwargs: Any) -> Any:
        proc: Any = _SlowTermProc() if not spawned else _GatedSingleProc()
        spawned.append(proc)
        return proc

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=5.0)
    try:
        gen_grid = hub.async_iter_stream_frames(
            "camera.front_door", 240, 240, fps=2, fit="fill"
        )
        gf = await asyncio.wait_for(anext(gen_grid), timeout=1.0)
        assert jpeg_dimensions(gf) == (240, 240)
        assert stream_source_calls == 1

        # Upgrade to Single (720x720 contain @ 12 fps) while old FFmpeg takes 1.2s to exit and new RTSP awaits IDR
        gen_single = hub.async_iter_stream_frames(
            "camera.front_door", 720, 720, fps=12, fit="contain"
        )
        primer_frame = await asyncio.wait_for(anext(gen_single), timeout=0.6)
        assert jpeg_dimensions(primer_frame) == (720, 400)
        assert spawned[0].terminated is True
        assert not slow_term_wait_done.is_set()
        assert stream_source_calls == 1

        # Releasing the upgraded RTSP IDR frame transitions seamlessly to live RTSP
        release_single_idr.set()
        live_frame = await asyncio.wait_for(anext(gen_single), timeout=1.0)
        assert live_frame == single_live_frame

        await gen_single.aclose()
        await gen_grid.aclose()
    finally:
        await hub.async_shutdown()
    assert slow_term_wait_done.is_set()


@pytest.mark.asyncio
async def test_alert_camera_ttl_and_stream_exclusion(
    hass: HomeAssistant,
) -> None:
    """Ephemeral alert camera expires on TTL/dismiss and never widens live MJPEG streams."""
    coord = SimpleNamespace(
        hass=hass,
        device_slug="desk_1",
        get_opt=lambda _k, d=None: d,
        transport=SimpleNamespace(
            build_camera_snapshot_url=lambda cam, cache_bust="": f"/snap/{cam}?v={cache_bust}"
        ),
        prefs=SimpleNamespace(visible_camera_entities=["camera.visible_front"]),
        schedule_persist_runtime_state=lambda: None,
        async_send_device_command=AsyncMock(return_value=True),
    )
    ic = IntercomSession(coord)  # type: ignore[arg-type]
    coord.intercom = ic

    ic.async_dispatch_notification(
        "Door", "Motion", duration=5, camera_entity="camera.unlisted_porch"
    )
    # Snapshot allows unexpired alert camera; live stream strictly excludes it
    assert "camera.unlisted_porch" in _allowed_camera_entities_for_device(
        coord, include_alert_camera=True  # type: ignore[arg-type]
    )
    assert "camera.unlisted_porch" not in _allowed_camera_entities_for_device(
        coord, include_alert_camera=False  # type: ignore[arg-type]
    )

    # Expiry revokes snapshot access immediately
    ic.alert_camera_expires_mono = time.monotonic() - 1.0
    assert "camera.unlisted_porch" not in _allowed_camera_entities_for_device(
        coord, include_alert_camera=True  # type: ignore[arg-type]
    )

    # Dismissing alert clears ephemeral camera grant
    ic.async_dispatch_notification(
        "Door", "Ring", duration=10, camera_entity="camera.unlisted_porch"
    )
    assert ic.active_alert_camera_entity == "camera.unlisted_porch"
    await ic.async_dismiss_alert()
    assert ic.active_alert_camera_entity == ""


@pytest.mark.asyncio
async def test_targeted_camera_revocation_preserves_device_intercom(
    hass: HomeAssistant,
) -> None:
    """Removing camera.side revokes only camera.side streams/doorbell calls, preserving Device calls."""
    cam_hub = LatterCameraStreamHub(hass, media_budget=MediaBudgetManager())
    assert cam_hub._max_concurrent_ingests == 6  # Matches disjoint MediaBudgetManager video cap

    ev_front = cam_hub._register_stream_handle("sub_1", ("camera.front",))
    ev_side = cam_hub._register_stream_handle("sub_1", ("camera.side",))
    revoked = cam_hub.revoke_device_streams("sub_1", removed_cameras={"camera.side"})
    assert revoked == 1
    assert ev_side.is_set()
    assert not ev_front.is_set()

    call_hub = CallHub(hass)
    dev_sess = CallSession(
        call_id="c_dev",
        kind="device",
        state="active",
        caller_subentry_id="sub_1",
        target_id="b",
        target_name="B",
        participants={
            "sub_1": CallParticipant("sub_1", "a", "A", duplex="full"),
            "sub_2": CallParticipant("sub_2", "b", "B", duplex="full"),
        },
    )
    door_sess = CallSession(
        call_id="c_door",
        kind="doorbell",
        state="active",
        caller_subentry_id="sub_1",
        target_id="camera.side",
        target_name="Side Door",
        camera_entity="camera.side",
        participants={"sub_1": CallParticipant("sub_1", "a", "A", duplex="full")},
    )
    call_hub._sessions["c_dev"] = dev_sess
    call_hub._sessions["c_door"] = door_sess

    ended = await call_hub.async_revoke_doorbell_calls_for_cameras(
        {"camera.side"}, subentry_id="sub_1"
    )
    assert ended == 1
    assert "c_door" not in call_hub._sessions
    assert "c_dev" in call_hub._sessions


async def test_grid_producer_cap_reservation_is_atomic(hass: Any) -> None:
    """Concurrent _subscribe_grid calls cannot exceed _MAX_CONCURRENT_GRID_PRODUCERS."""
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


@pytest.mark.asyncio
async def test_stream_hub_grid_cap_and_downscale(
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

    assert "camera_view" in DEVICE_PREF_SPEC_MAP["screensaver_style"].options
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_layout"].options == ("grid", "single")
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_layout"].default == "grid"
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_clock"].default is False
    assert "screensaver_camera_layout" in _DISPLAY_TIER_B_SELECTS
    assert CONF_SCREENSAVER_CAMERA_ENTITY in DEVICE_CONFIG_EXPORT_KEYS
    assert CONF_SCREENSAVER_CAMERA_GRID_ENTITIES in DEVICE_CONFIG_EXPORT_KEYS
    assert CONF_SCREENSAVER_CAMERA_ENTITY in GROUP_DISPLAY_DEVICE_KEYS
    assert CONF_SCREENSAVER_CAMERA_GRID_ENTITIES in GROUP_DISPLAY_DEVICE_KEYS

    disp_base = default_group_baseline_config(include_display=True)
    assert disp_base["screensaver_camera_layout"] == "grid"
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
            "screensaver_style": "camera_view",
            "screensaver_camera_layout": "single",
            "screensaver_camera_clock": True,
            CONF_SCREENSAVER_CAMERA_ENTITY: "camera.front",
            CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ["camera.front", "camera.back"],
        }
    )
    assert cleaned["screensaver_style"] == "camera_view"
    assert cleaned["screensaver_camera_layout"] == "single"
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
        assert coord.prefs.build_screensaver_cameras() == {
            "single": "camera.back",
            "grid": ["camera.garage", "camera.front"],
        }
        _cam_st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
        cam_d = json.loads(str(cam_attrs["frames"][0]))["d"]
        assert len(cam_d) == 8
        assert "/api/latter/camera_grid/" in cam_d["camera_grid_url"]
        assert cam_d["screensaver_cameras"] == {
            "single": "camera.back",
            "grid": ["camera.garage", "camera.front"],
        }
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
