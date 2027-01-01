"""Tests for camera JPEG geometry/transcoding, MJPEG parsing, FFmpeg flags, and LatterCameraStreamHub."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
import io
import json
import shutil
import subprocess
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.components import camera as ha_camera
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from PIL import Image, JpegImagePlugin
import pytest

from custom_components.latter import media_cache as media_cache_mod
from custom_components.latter.backup import DEVICE_CONFIG_EXPORT_KEYS
from custom_components.latter.cameras import (
    grid_hub as grid_hub_mod,
    ingest_tiers as tiers_mod,
    transcode as transcode_mod,
)
from custom_components.latter.cameras.stream_hub import (
    _MAX_CONCURRENT_GRID_PRODUCERS,
    LatterCameraStreamHub,
)
from custom_components.latter.cameras.transcode import (
    CAMERA_CAP_PINNED,
    MAX_CONCURRENT_VIDEO_INGESTS,
    CameraFetchError,
    CameraIngest,
    CameraIngestLimitError,
    CameraSubscriber,
    MjpegStreamParser,
    align16,
    async_terminate_ffmpeg_process,
    build_ffmpeg_video_cmd,
    compose_grid_frame,
    compute_contain_size,
    compute_grid_cell_size,
    compute_grid_ingest_size,
    format_mjpeg_chunk,
    inspect_jpeg_header,
    normalize_fit_mode,
    normalize_fps,
    normalize_rotation,
    transcode_camera_frame,
)
from custom_components.latter.const import (
    CONF_CAMERA_ENTITIES,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
)
from custom_components.latter.coordinator.intercom_state import IntercomSession
from custom_components.latter.groups.device_groups import (
    GROUP_DISPLAY_DEVICE_KEYS,
    default_group_baseline_config,
    resolve_behavior_key_value,
)
from custom_components.latter.http.camera_views import (
    _allowed_camera_entities_for_device,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.intercom.call_hub import CallHub
from custom_components.latter.intercom.doorbell_bridge import (
    build_doorbell_rx_ffmpeg_cmd,
)
from custom_components.latter.intercom.session import CallParticipant, CallSession
from custom_components.latter.media_cache import (
    MediaBudgetManager,
    transcode_to_baseline_jpeg,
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
from tests.helpers import install_camera_mocks, make_jpeg_bytes
from tests.helpers.http_and_media import (
    FakeFfmpegSubproc,
    jpeg_dimensions,
    make_baseline_420_jpeg,
    measure_grid_tile_bbox,
    no_mjpeg_stream,
)

_BRIGHT_GREEN = (20, 240, 20)


# ---------------------------------------------------------------------------
# Camera JPEG geometry, circular masking, MJPEG framing, and FFmpeg CLI flags
# ---------------------------------------------------------------------------


def test_align16_and_contain_aspect_preservation() -> None:
    """Output dimensions are always multiples of 16 (>= 64) and preserve native aspect ratios."""
    for raw_dim, expected in ((466, 464), (270, 256), (12, 64), (2000, 1280)):
        assert align16(raw_dim) == expected

    for (sw, sh, mw, mh), (ew, eh) in (
        ((1920, 1080, 466, 466), (464, 256)),
        ((1080, 1920, 800, 480), (272, 480)),
        ((640, 480, 800, 480), (640, 480)),
    ):
        out_w, out_h = compute_contain_size(sw, sh, mw, mh)
        assert (out_w, out_h) == (ew, eh)
        assert out_w % 16 == 0
        assert out_h % 16 == 0

    assert normalize_fit_mode(None) == "contain"
    assert normalize_fit_mode("contain") == "contain"
    assert normalize_fit_mode("FILL") == "fill"
    assert normalize_fps(99) == 15
    assert normalize_fps(0) == 1
    assert normalize_fps("bad", default=7) == 7
    assert normalize_rotation("90") == 90
    with pytest.raises(ValueError):
        normalize_rotation("45")


def test_transcode_contain_vs_fill_and_circular_mask(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Default `fit='contain'` preserves aspect ratio with zero crop; `fit='fill'` fills target & supports circular mask."""
    raw_16x9 = make_jpeg_bytes(640, 360)
    out_contain = transcode_camera_frame(raw_16x9, 466, 466, fit="contain", circular_mask=True)
    assert jpeg_dimensions(out_contain) == (464, 256)

    # Confirm circular_mask is ONLY invoked for fit="fill", never for fit="contain"
    mask_calls: list[tuple[int, int]] = []
    orig_mask = transcode_mod.build_circular_mask_surfaces

    def _spy_mask(w: int, h: int, *, image_cache: Any = None) -> Any:
        mask_calls.append((w, h))
        return orig_mask(w, h, image_cache=image_cache)

    monkeypatch.setattr(transcode_mod, "build_circular_mask_surfaces", _spy_mask)

    transcode_camera_frame(raw_16x9, 466, 466, fit="contain", circular_mask=True)
    assert mask_calls == []

    out_fill = transcode_camera_frame(raw_16x9, 466, 466, fit="fill", circular_mask=True)
    assert jpeg_dimensions(out_fill) == (464, 464)
    assert mask_calls == [(464, 464)]

    # Rotation 90 swaps 640x360 -> 360x640 before fitting into 464x464 -> 256x464
    out_rot = transcode_camera_frame(raw_16x9, 466, 466, fit="contain", rot=90)
    assert jpeg_dimensions(out_rot) == (256, 464)


def test_mjpeg_parser_and_chunk_content_length() -> None:
    """Multipart MJPEG chunks include exact Content-Length, parse across splits, and recover from truncation."""
    f1 = make_baseline_420_jpeg(320, 192)
    f2 = make_baseline_420_jpeg(480, 272)

    chunk1 = format_mjpeg_chunk(f1)
    assert b"--latterframe\r\n" in chunk1
    assert f"Content-Length: {len(f1)}\r\n\r\n".encode("ascii") in chunk1

    combined = chunk1 + format_mjpeg_chunk(f2)
    parser = MjpegStreamParser()
    extracted: list[bytes] = []
    for i in range(0, len(combined), 17):
        extracted.extend(parser.feed(combined[i : i + 17]))
    assert extracted == [f1, f2]

    # Boundary-only stream without Content-Length (SOI..EOI fallback)
    no_cl = b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + f1 + b"\r\n--frame\r\n"
    assert MjpegStreamParser().feed(no_cl) == [f1]

    # Header inspection distinguishes Baseline 4:2:0 SOF0 from progressive SOF2
    assert inspect_jpeg_header(f1) == (True, 320, 192)
    progressive = f1.replace(b"\xff\xc0", b"\xff\xc2", 1)
    assert inspect_jpeg_header(progressive) == (False, 320, 192)


def test_mjpeg_parser_recovers_from_truncated_boundary_frame() -> None:
    """Truncated frame missing EOI recovers cleanly at the next multipart boundary."""
    valid_f2 = make_baseline_420_jpeg(320, 192)
    truncated_stream = (
        b"--frame\r\nContent-Length: 0\r\n\r\n"
        b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        b"\xff\xd8\xff\xe0\x00\x04\x11\x22"
        b"\r\n--frame\r\nContent-Type: image/jpeg\r\n\r\n" + valid_f2 + b"\r\n--frame--\r\n"
    )
    assert MjpegStreamParser().feed(truncated_stream) == [valid_f2]
    chunked_parser = MjpegStreamParser()
    recovered: list[bytes] = []
    for idx in range(0, len(truncated_stream), 13):
        recovered.extend(chunked_parser.feed(truncated_stream[idx : idx + 13]))
    assert recovered == [valid_f2]


def test_build_ffmpeg_video_cmd_flags_and_lru_cache_put() -> None:
    """FFmpeg video/audio commands enforce low-delay flags, timeouts, thread caps, and ImageCacheStore LRU order."""
    cmd = build_ffmpeg_video_cmd(
        "ffmpeg",
        "rtsp://192.168.1.50/stream1",
        466,
        466,
        15,
        fit="contain",
        rot=90,
    )
    for flag, expected_val in (
        ("-rtsp_transport", "tcp"),
        ("-sws_flags", "fast_bilinear"),
        ("-filter_threads", "1"),
        ("-pix_fmt", "yuvj420p"),
        ("-c:v", "mjpeg"),
        ("-flush_packets", "1"),
        ("-f", "mpjpeg"),
    ):
        assert flag in cmd
        assert cmd[cmd.index(flag) + 1] == expected_val
    assert "-nostdin" in cmd
    assert "-timeout" in cmd
    assert "-rw_timeout" not in cmd
    assert "-fflags" in cmd
    assert "+nobuffer+discardcorrupt" in cmd
    assert "-flags" in cmd
    assert "low_delay" in cmd
    assert "-flags2" in cmd
    assert "+fast" in cmd
    assert "-analyzeduration" in cmd
    assert "250000" in cmd
    assert "-probesize" in cmd
    assert "200000" in cmd
    assert "-an" in cmd
    assert "-r" not in cmd
    assert cmd[-1] == "pipe:1"
    assert [cmd[i + 1] for i, tok in enumerate(cmd) if tok == "-threads"] == ["1", "1"]
    vf = cmd[cmd.index("-vf") + 1]
    assert vf.startswith("fps=15,transpose=1,")
    assert "scale=464:464:force_original_aspect_ratio=decrease:force_divisible_by=16" in vf

    cmd_fill = build_ffmpeg_video_cmd("ffmpeg", "http://cam/live", 480, 320, 8, fit="fill")
    assert "-rtsp_transport" not in cmd_fill
    assert "-nostdin" in cmd_fill
    assert "-rw_timeout" in cmd_fill
    assert "-timeout" not in cmd_fill
    vf_fill = cmd_fill[cmd_fill.index("-vf") + 1]
    assert vf_fill.startswith("fps=8,scale=480:320:")
    assert "crop=480:320" in vf_fill

    # Streams > 640px default to 2 threads, while explicit `threads=` overrides cleanly
    cmd_large = build_ffmpeg_video_cmd("ffmpeg", "rtsp://cam/hd", 1280, 800, 10)
    assert [cmd_large[i + 1] for i, tok in enumerate(cmd_large) if tok == "-threads"] == ["2", "2"]
    cmd_override = build_ffmpeg_video_cmd("ffmpeg", "rtsp://cam/hd", 1280, 800, 10, threads=1)
    assert [cmd_override[i + 1] for i, tok in enumerate(cmd_override) if tok == "-threads"] == ["1", "1"]

    audio_cmd = build_doorbell_rx_ffmpeg_cmd("/usr/bin/ffmpeg", "rtsp://cam.local/live", "light")
    assert "-nostdin" in audio_cmd
    assert "-timeout" in audio_cmd
    assert "-rw_timeout" not in audio_cmd

    # ImageCacheStore.put refreshes LRU recency on overwrite
    store = media_cache_mod.ImageCacheStore()
    bucket: OrderedDict[Any, bytes] = OrderedDict()
    k1, k2, k3 = (
        ("k1", 64, 64, False, 1.0),
        ("k2", 64, 64, False, 1.0),
        ("k3", 64, 64, False, 1.0),
    )
    store.put(bucket, k1, b"v1", 2)
    store.put(bucket, k2, b"v2", 2)
    store.put(bucket, k1, b"v1b", 2)
    store.put(bucket, k3, b"v3", 2)
    assert k1 in bucket
    assert k2 not in bucket
    assert k3 in bucket


def test_grid_font_caching_aligned_tiles_and_media_cache_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """2x2 grid caches default fonts, avoids resizing aligned tiles, and media_cache drafts JPEGs."""
    assert compute_grid_cell_size(800, 480) == (399, 239)
    assert compute_grid_cell_size(464, 464) == (231, 231)
    assert compute_grid_cell_size(64, 64) == (31, 31)
    assert compute_grid_ingest_size(800, 480, "fill") == (400, 240)
    assert compute_grid_ingest_size(464, 464, "fill") == (240, 240)
    assert compute_grid_ingest_size(64, 64, "fill") == (32, 32)
    assert compute_grid_ingest_size(800, 480, "contain") == (384, 224)

    # 1) Offline tile font lookup is cached at module level across repeated frames
    transcode_mod._load_tile_font.cache_clear()
    font_loads: list[Any] = []
    orig_load_default = transcode_mod.ImageFont.load_default

    def _spy_load_default(*args: Any, **kwargs: Any) -> Any:
        font_loads.append(kwargs.get("size"))
        return orig_load_default(*args, **kwargs)

    with monkeypatch.context() as mp:
        mp.setattr(transcode_mod.ImageFont, "load_default", _spy_load_default)
        for _ in range(3):
            compose_grid_frame([None, None, None, None], ["A", "B", "C", "D"], 800, 480)
    assert len(font_loads) <= 2

    # 2) Pre-aligned 16px tiles (fill exact, contain <=16px delta, fill <=16px crop) avoid resize/fit
    tile_fill = make_jpeg_bytes(399, 239)
    tile_crop = make_jpeg_bytes(400, 240)
    tile_contain = make_jpeg_bytes(384, 224)

    resize_calls = 0
    fit_calls = 0
    orig_resize = Image.Image.resize
    orig_fit = transcode_mod.ImageOps.fit

    def _spy_resize(self: Image.Image, *args: Any, **kwargs: Any) -> Image.Image:
        nonlocal resize_calls
        resize_calls += 1
        return orig_resize(self, *args, **kwargs)

    def _spy_fit(*args: Any, **kwargs: Any) -> Image.Image:
        nonlocal fit_calls
        fit_calls += 1
        return orig_fit(*args, **kwargs)

    with monkeypatch.context() as mp:
        mp.setattr(Image.Image, "resize", _spy_resize)
        mp.setattr(transcode_mod.ImageOps, "fit", _spy_fit)

        out_fill = compose_grid_frame([tile_fill, tile_crop, None, None], ["A", "B"], 800, 480, fit="fill")
        assert jpeg_dimensions(out_fill) == (800, 480)

        out_contain = compose_grid_frame(
            [tile_contain, tile_fill, None, None], ["A", "B"], 800, 480, fit="contain"
        )
        assert jpeg_dimensions(out_contain) == (800, 480)

    assert resize_calls == 0
    assert fit_calls == 0

    # 3) media_cache.transcode_to_baseline_jpeg calls img.draft('RGB', (max*2, max*2)) for JPEGs
    large_jpeg = make_jpeg_bytes(1600, 900)
    draft_calls: list[tuple[Any, Any]] = []
    orig_draft = JpegImagePlugin.JpegImageFile.draft

    def _spy_draft(self: Any, mode: Any, size: Any) -> Any:
        draft_calls.append((mode, size))
        return orig_draft(self, mode, size)

    with monkeypatch.context() as mp:
        mp.setattr(JpegImagePlugin.JpegImageFile, "draft", _spy_draft)
        out_art = transcode_to_baseline_jpeg(large_jpeg, 200, 120)
    assert jpeg_dimensions(out_art) == (200, 120)
    assert draft_calls == [("RGB", (400, 400))]


def test_pinned_cap_exact_contain_and_exact_size_primer() -> None:
    """CAMERA_CAP_PINNED is 64, integer contain matches FFmpeg, and exact_size frames mismatched snapshots."""
    assert CAMERA_CAP_PINNED == 64
    assert compute_contain_size(1920, 1080, 768, 480) == (768, 432)
    assert compute_contain_size(1920, 1080, 480, 288) == (480, 272)

    snap_4x3 = make_jpeg_bytes(640, 480)
    framed_primer = transcode_camera_frame(snap_4x3, 464, 464, fit="contain", exact_size=(464, 256))
    assert jpeg_dimensions(framed_primer) == (464, 256)

    large_16x9 = make_jpeg_bytes(1920, 1080)
    assert jpeg_dimensions(transcode_camera_frame(large_16x9, 768, 480, fit="contain")) == (768, 432)


def test_alpha_flattening_in_camera_transcode() -> None:
    """RGBA PNG camera frames composite transparently onto black cleanly in transcode_camera_frame."""
    rgba = Image.new("RGBA", (64, 64), (250, 20, 20, 0))
    rgba.paste(Image.new("RGBA", (32, 64), (20, 220, 20, 255)), (32, 0))
    buf = io.BytesIO()
    rgba.save(buf, format="PNG")
    out = transcode_camera_frame(buf.getvalue(), 64, 64, fit="fill")
    with Image.open(io.BytesIO(out)) as im:
        left = im.getpixel((8, 32))
        right = im.getpixel((48, 32))
        assert isinstance(left, tuple)
        assert isinstance(right, tuple)
        assert sum(left) < 30
        assert right[1] > 180


@pytest.mark.parametrize(
    ("dims", "expected"),
    [
        # Desk 720x720 Grid (336x256) & Single (720x720)
        ((1280, 720, 336, 256), (336, 192)),
        ((3840, 2160, 336, 256), (336, 192)),
        ((960, 720, 336, 256), (336, 256)),
        ((1600, 1200, 336, 256), (336, 256)),
        ((1280, 720, 720, 720), (720, 400)),
        ((960, 720, 720, 720), (720, 544)),
        # Mobile 480x480 Grid (208x160) & Single (480x480)
        ((1280, 720, 208, 160), (208, 112)),
        ((960, 720, 208, 160), (208, 160)),
        ((1280, 720, 480, 480), (480, 272)),
        ((960, 720, 480, 480), (480, 368)),
        # Pocket 466x466R Grid (144x144) & Single (384x224)
        ((1280, 720, 144, 144), (144, 80)),
        ((960, 720, 144, 144), (144, 112)),
        ((1280, 720, 384, 224), (384, 224)),
        ((960, 720, 384, 224), (304, 224)),
        # Wrist 410x502 Grid (176x176) & Single (400x480)
        ((1280, 720, 176, 176), (176, 96)),
        ((960, 720, 176, 176), (176, 128)),
        ((1280, 720, 400, 480), (400, 224)),
        ((960, 720, 400, 480), (400, 304)),
        # Remote 320x480 Grid (128x160) & Single (320x480)
        ((1280, 720, 128, 160), (128, 80)),
        ((960, 720, 128, 160), (128, 96)),
        ((1280, 720, 320, 480), (320, 176)),
        ((960, 720, 320, 480), (320, 240)),
        # Exact midpoint half-up boundaries (167.9->160, 168.0->176, 183.9->176, 184.0->192)
        ((3360, 1679, 336, 256), (336, 160)),
        ((3360, 1680, 336, 256), (336, 176)),
        ((3360, 1839, 336, 256), (336, 176)),
        ((3360, 1840, 336, 256), (336, 192)),
        # Ultrawide dependent dimension < 64px (>= 16px)
        ((2560, 800, 128, 160), (128, 48)),
        ((2560, 400, 128, 160), (128, 16)),
        ((400, 2560, 128, 160), (32, 160)),
    ],
)
def test_compute_contain_size_matches_ffmpeg_nearest16_geometries(
    dims: tuple[int, int, int, int], expected: tuple[int, int]
) -> None:
    """`compute_contain_size()` matches FFmpeg `force_divisible_by=16` half-up rounding across all 5 boards."""
    assert compute_contain_size(*dims) == expected


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg binary not on PATH")
def test_compute_contain_size_real_ffmpeg_parity() -> None:
    """Verify 0px error against real FFmpeg `scale=W:H:force_original_aspect_ratio=decrease:force_divisible_by=16`."""
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None
    probes = (
        (1280, 720, 336, 256),
        (960, 720, 336, 256),
        (1280, 720, 720, 720),
        (960, 720, 720, 720),
        (1280, 720, 208, 160),
        (960, 720, 208, 160),
        (1280, 720, 480, 480),
        (960, 720, 480, 480),
        (1280, 720, 144, 144),
        (960, 720, 144, 144),
        (1280, 720, 384, 224),
        (960, 720, 384, 224),
        (1280, 720, 176, 176),
        (960, 720, 176, 176),
        (1280, 720, 400, 480),
        (960, 720, 400, 480),
        (1280, 720, 128, 160),
        (960, 720, 128, 160),
        (1280, 720, 320, 480),
        (960, 720, 320, 480),
        (2560, 800, 128, 160),
    )
    for sw, sh, mw, mh in probes:
        raw = subprocess.check_output(  # noqa: S603
            [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"color=c=black:s={sw}x{sh}:d=0.1",
                "-frames:v",
                "1",
                "-vf",
                f"scale={mw}:{mh}:force_original_aspect_ratio=decrease:force_divisible_by=16",
                "-pix_fmt",
                "yuvj420p",
                "-c:v",
                "mjpeg",
                "-f",
                "image2pipe",
                "pipe:1",
            ]
        )
        assert jpeg_dimensions(raw) == compute_contain_size(sw, sh, mw, mh)


@pytest.mark.parametrize(
    ("grid_out", "native_src", "single_frame", "grid_rtsp_frame", "cached_exact"),
    [
        ((688, 528), (1280, 720), (720, 400), (336, 192), None),
        ((688, 528), (960, 720), (720, 544), (336, 256), None),
        ((448, 352), (1280, 720), (480, 272), (208, 112), None),
        ((448, 352), (960, 720), (480, 368), (208, 160), None),
        ((304, 304), (1280, 720), (384, 224), (144, 80), None),
        ((304, 304), (960, 720), (304, 224), (144, 112), None),
        ((384, 384), (1280, 720), (400, 224), (176, 96), None),
        ((384, 384), (960, 720), (400, 304), (176, 128), None),
        ((288, 352), (1280, 720), (320, 176), (128, 80), (128, 80)),
        ((288, 352), (960, 720), (320, 240), (128, 96), None),
    ],
)
def test_grid_tile_height_invariance_across_single_primer_and_rtsp(
    grid_out: tuple[int, int],
    native_src: tuple[int, int],
    single_frame: tuple[int, int],
    grid_rtsp_frame: tuple[int, int],
    cached_exact: tuple[int, int] | None,
) -> None:
    """Warm Single/Carousel frames, cold Grid primers, and Grid RTSP frames land on identical tile rects."""
    out_w, out_h = grid_out
    gw, gh = grid_rtsp_frame
    ingest_w, ingest_h = compute_grid_ingest_size(out_w, out_h, "contain")
    primer_tile = transcode_camera_frame(
        make_jpeg_bytes(*native_src, _BRIGHT_GREEN), ingest_w, ingest_h, fit="contain"
    )
    single_tile = make_jpeg_bytes(*single_frame, _BRIGHT_GREEN)
    rtsp_tile = make_jpeg_bytes(gw, gh, _BRIGHT_GREEN)

    grid_primer = compose_grid_frame([primer_tile, None, None, None], ["Cam"], out_w, out_h, fit="contain")
    grid_single = compose_grid_frame(
        [single_tile, None, None, None],
        ["Cam"],
        out_w,
        out_h,
        fit="contain",
        exact_sizes=[cached_exact] if cached_exact is not None else None,
    )
    grid_rtsp = compose_grid_frame([rtsp_tile, None, None, None], ["Cam"], out_w, out_h, fit="contain")

    assert measure_grid_tile_bbox(grid_primer, out_w, out_h, 0) == (gw, gh)
    assert measure_grid_tile_bbox(grid_single, out_w, out_h, 0) == (gw, gh)
    assert measure_grid_tile_bbox(grid_rtsp, out_w, out_h, 0) == (gw, gh)


async def test_ffmpeg_terminate_shields_kill_on_cancel() -> None:
    """Verify async_terminate_ffmpeg_process kills and reaps subprocess on CancelledError."""
    proc = FakeFfmpegSubproc(cancel_first_wait=True)
    with pytest.raises(asyncio.CancelledError):
        await async_terminate_ffmpeg_process(proc)  # type: ignore[arg-type]
    assert proc.killed is True
    assert proc.wait_calls == 2


# ---------------------------------------------------------------------------
# LatterCameraStreamHub RTSP/MJPEG/Snapshot tiers, Grid compositor & primers
# ---------------------------------------------------------------------------


async def test_rtsp_tier_1_ingest_fanout_and_zero_copy(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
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
    spawned: list[FakeFfmpegSubproc] = []

    async def _fake_exec(*_cmd: str, **_kwargs: Any) -> FakeFfmpegSubproc:
        proc = FakeFfmpegSubproc(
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
        gen_primary = hub.async_iter_stream_frames("camera.front_door", 466, 466, fps=10, fit="contain")
        gen_secondary = hub.async_iter_stream_frames("camera.front_door", 240, 240, fps=5, fit="contain")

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
        assert sw <= 240
        assert sh <= 240
        assert sw % 16 == 0
        assert sh % 16 == 0

        await gen_primary.aclose()
        await gen_secondary.aclose()
        # Idle teardown stops FFmpeg cleanly after idle_timeout_s
        await asyncio.sleep(0.18)
        assert len(hub._ingests) == 0
        assert spawned[0].terminated is True
    finally:
        await hub.async_shutdown()


async def test_mjpeg_tier2_fallback_when_no_rtsp(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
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
        monkeypatch,
        images={"camera.cloud_cam": make_jpeg_bytes(640, 360)},
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        gen = hub.async_iter_stream_frames("camera.cloud_cam", 320, 240, fps=10, fit="contain")
        frame = await anext(gen)
        assert frame.startswith(b"\xff\xd8")
        w, h = jpeg_dimensions(frame)
        assert w % 16 == 0
        assert h % 16 == 0
        assert w <= 320
        assert h <= 240
        assert hub._ingests["camera.cloud_cam"].source_tier == "snapshot"
        await gen.aclose()
    finally:
        await hub.async_shutdown()


async def test_grid_compositor_with_one_offline_camera(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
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

    for eid, state, name in (
        ("camera.front", "idle", "Front Door"),
        ("camera.back", "idle", "Backyard"),
        ("camera.driveway", "idle", "Driveway"),
        ("camera.broken", "unavailable", "Side Gate"),
    ):
        hass.states.async_set(eid, state, {"friendly_name": name})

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

    front_bytes = images["camera.front"]
    back_bytes = images["camera.back"]
    assert isinstance(front_bytes, bytes)
    assert isinstance(back_bytes, bytes)
    direct = compose_grid_frame(
        [front_bytes, b"NOT_AN_IMAGE", None, back_bytes],
        ["Front", "Corrupt", "Offline", "Back"],
        466,
        466,
        fit="contain",
    )
    assert jpeg_dimensions(direct) == (464, 464)


async def test_instant_snapshot_warm_hit_and_cold_miss(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """`async_get_snapshot` returns warm ingest frame immediately without fetching; cold miss fetches & transcodes."""
    images, _ = install_camera_mocks(monkeypatch, images={"camera.patio": make_jpeg_bytes(640, 360)})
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
        cold_bytes, was_warm = await hub.async_get_snapshot("camera.patio", 466, 466)
        assert was_warm is False
        assert fetch_count == 1
        assert jpeg_dimensions(cold_bytes) == (464, 256)

        gen = hub.async_iter_stream_frames("camera.patio", 466, 466, fps=10)
        stream_frame = await anext(gen)
        count_after_start = fetch_count

        warm_bytes, was_warm2 = await hub.async_get_snapshot("camera.patio", 466, 466)
        assert was_warm2 is True
        assert warm_bytes == stream_frame
        assert fetch_count == count_after_start
        await gen.aclose()
    finally:
        await hub.async_shutdown()

    images["camera.err"] = RuntimeError("timeout")
    with pytest.raises(CameraFetchError):
        await hub.async_get_snapshot("camera.err", 320, 240)


async def test_video_semaphore_cap_and_shutdown_cleanup(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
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

        g_shared = hub.async_iter_stream_frames("camera.c1", 160, 128, fps=5)
        await anext(g_shared)
        gens.append(g_shared)
        assert len(hub._ingests) == 2

        images["camera.c3"] = make_jpeg_bytes(320, 240)
        g_over = hub.async_iter_stream_frames("camera.c3", 320, 240, fps=5)
        with pytest.raises(CameraIngestLimitError):
            await anext(g_over)

        await hub.async_shutdown()
        assert len(hub._ingests) == 0
        for g in gens:
            await g.aclose()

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

    async def _fake_exec(*_cmd: str, **_kwargs: Any) -> FakeFfmpegSubproc:
        return FakeFfmpegSubproc(
            [format_mjpeg_chunk(live_jpeg)],
            stall_after=True,
            read_gate=release_rtsp,
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=1, idle_timeout_s=10.0)
    try:
        gen1 = hub.async_iter_stream_frames("camera.slow_rtsp", 464, 256, fps=10, fit="contain")
        primer_frame = await asyncio.wait_for(anext(gen1), timeout=1.0)
        assert primer_frame.startswith(b"\xff\xd8")

        release_rtsp.set()
        live_frame = await asyncio.wait_for(anext(gen1), timeout=1.0)
        assert live_frame == live_jpeg
        await gen1.aclose()
        await asyncio.sleep(0.02)
        assert len(hub._ingests) == 1

        # Subscribing to camera #2 immediately evicts idle camera #1 instead of raising CameraIngestLimitError
        gen2 = hub.async_iter_stream_frames("camera.cam_two", 464, 256, fps=10, fit="contain")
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
    images, streams = install_camera_mocks(monkeypatch, images={"camera.dead": RuntimeError("camera down")})
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=1, idle_timeout_s=0.1)
    try:
        gen_dead = hub.async_iter_stream_frames("camera.dead", 320, 240, fps=5, wait_timeout_s=5.0)
        with pytest.raises(CameraFetchError):
            await asyncio.wait_for(anext(gen_dead), timeout=1.0)
        await gen_dead.aclose()
        await hub.async_shutdown()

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

        streams["camera.flaky"] = "rtsp://10.0.0.99/flaky"
        images["camera.flaky"] = make_jpeg_bytes(320, 240)
        rtsp_calls = 0

        async def _flaky_exec(*_cmd: str, **_kw: Any) -> FakeFfmpegSubproc:
            nonlocal rtsp_calls
            rtsp_calls += 1
            if rtsp_calls == 1:
                return FakeFfmpegSubproc(
                    [format_mjpeg_chunk(make_baseline_420_jpeg(320, 240))],
                    stall_after=False,
                )
            return FakeFfmpegSubproc([], stall_after=False)

        monkeypatch.setattr(asyncio, "create_subprocess_exec", _flaky_exec)
        orig_sleep = asyncio.sleep

        async def _fast_sleep(delay: float) -> None:
            await orig_sleep(min(delay, 0.005))

        with monkeypatch.context() as mp:
            mp.setattr(asyncio, "sleep", _fast_sleep)
            g_flaky = hub.async_iter_stream_frames("camera.flaky", 320, 240, fps=10)
            await anext(g_flaky)
            for _ in range(30):
                ing = hub._ingests.get("camera.flaky")
                if ing is not None and ing.source_tier == "snapshot":
                    break
                await orig_sleep(0.01)
            assert hub._ingests["camera.flaky"].source_tier == "snapshot"
            await g_flaky.aclose()
    finally:
        await hub.async_shutdown()


async def test_grid_shared_producer_and_dirty_frame_skip(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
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
        for eid, frame in (("camera.grid_a", frame_a1), ("camera.grid_b", frame_b1)):
            ing = CameraIngest(entity_id=eid, stream_w=384, stream_h=224, stream_fps=15)
            ing.publish(frame, (384, 224, "contain", 0))
            hub._ingests[eid] = ing

        gens = [
            hub.async_iter_grid_frames(
                ["camera.grid_a", "camera.grid_b"],
                800,
                480,
                fps=15,
                fit="contain",
                wait_timeout_s=0.05,
            )
            for _ in range(3)
        ]

        f1, f2, f3 = await asyncio.gather(*(anext(g) for g in gens))
        assert f1 == f2 == f3
        assert jpeg_dimensions(f1) == (800, 480)
        assert len(hub._grid_producers) == 1
        assert compose_calls == 1

        await asyncio.sleep(0.18)
        assert compose_calls == 1

        ka = await asyncio.wait_for(anext(gens[0]), timeout=0.5)
        assert ka == f1
        assert compose_calls == 1

        hub._ingests["camera.grid_a"].publish(frame_a2, (384, 224, "contain", 0))
        u1, u2, u3 = await asyncio.wait_for(asyncio.gather(*(anext(g) for g in gens)), timeout=1.0)
        assert u1 == u2 == u3
        assert compose_calls == 2

        await gens[0].aclose()
        await gens[1].aclose()
        assert len(hub._grid_producers) == 1
        await gens[2].aclose()
        assert len(hub._grid_producers) == 0
    finally:
        await hub.async_shutdown()


async def test_native_snapshot_no_size_hints_and_restart_holdback(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`async_get_image` omits width/height, warm Grid->Single holds stale frames, and primer uses cached RTSP dims."""
    get_img_kwargs: list[dict[str, Any]] = []
    snap_4x3 = make_jpeg_bytes(640, 480)

    async def _spy_get_image(_hass: Any, _entity_id: str, *_args: Any, **kwargs: Any) -> ha_camera.Image:
        get_img_kwargs.append(dict(kwargs))
        return ha_camera.Image("image/jpeg", snap_4x3)

    install_camera_mocks(monkeypatch, streams={"camera.porch": "rtsp://10.0.0.20/porch"})
    monkeypatch.setattr(ha_camera, "async_get_image", _spy_get_image)
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    grid_frame = make_baseline_420_jpeg(224, 128)
    full_frame = make_baseline_420_jpeg(464, 256)
    spawn_idx = 0

    async def _fake_exec(*_cmd: str, **_kwargs: Any) -> FakeFfmpegSubproc:
        nonlocal spawn_idx
        spawn_idx += 1
        chunk = grid_frame if spawn_idx == 1 else full_frame
        return FakeFfmpegSubproc([format_mjpeg_chunk(chunk)], stall_after=True)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=0.1)
    try:
        gen_grid = hub.async_iter_stream_frames("camera.porch", 224, 144, fps=5, fit="contain")
        gf = await asyncio.wait_for(anext(gen_grid), timeout=2.0)
        if jpeg_dimensions(gf) == (192, 144):
            gf = await asyncio.wait_for(anext(gen_grid), timeout=2.0)
        assert jpeg_dimensions(gf) == (224, 128)
        assert hub._rtsp_output_dims.get(("camera.porch", 224, 144, "contain", 0)) == (
            224,
            128,
        )

        gen_single = hub.async_iter_stream_frames("camera.porch", 464, 464, fps=10, fit="contain")
        sf = await asyncio.wait_for(anext(gen_single), timeout=2.0)
        if jpeg_dimensions(sf) == (464, 352):
            sf = await asyncio.wait_for(anext(gen_single), timeout=2.0)
        assert jpeg_dimensions(sf) == (464, 256)
        assert hub._rtsp_output_dims.get(("camera.porch", 464, 464, "contain", 0)) == (
            464,
            256,
        )

        await gen_grid.aclose()
        await gen_single.aclose()
        await asyncio.sleep(0.18)
        assert len(hub._ingests) == 0

        async def _slow_exec(*_cmd: str, **_kwargs: Any) -> FakeFfmpegSubproc:
            return FakeFfmpegSubproc([], stall_after=True)

        monkeypatch.setattr(asyncio, "create_subprocess_exec", _slow_exec)
        gen_cold = hub.async_iter_stream_frames("camera.porch", 464, 464, fps=10, fit="contain")
        primer_frame = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        assert jpeg_dimensions(primer_frame) == (464, 256)
        await gen_cold.aclose()

        monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)
        gen_t3_grid = hub.async_iter_stream_frames("camera.snap_only", 224, 144, fps=5, fit="contain")
        t3_gf = await asyncio.wait_for(anext(gen_t3_grid), timeout=2.0)
        assert jpeg_dimensions(t3_gf)[0] <= 224

        gen_t3_single = hub.async_iter_stream_frames("camera.snap_only", 464, 464, fps=5, fit="contain")
        t3_sf = await asyncio.wait_for(anext(gen_t3_single), timeout=2.0)
        assert jpeg_dimensions(t3_sf) == (464, 352)
        await gen_t3_grid.aclose()
        await gen_t3_single.aclose()

        assert len(get_img_kwargs) >= 2
        for kw in get_img_kwargs:
            assert "width" not in kw
            assert "height" not in kw
    finally:
        await hub.async_shutdown()


async def test_grid_primer_warm_single_and_restart_holdback(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Desk Grid primer->RTSP, warm Single->Grid, and rotated/fill Single->Grid holdback all avoid tile resizes."""
    rtsp_gate = asyncio.Event()
    install_camera_mocks(
        monkeypatch,
        images={
            "camera.driveway": make_jpeg_bytes(1280, 720, _BRIGHT_GREEN),
            "camera.front_door": make_jpeg_bytes(960, 720, _BRIGHT_GREEN),
            "camera.side_yard": make_jpeg_bytes(1280, 720, _BRIGHT_GREEN),
        },
        streams={
            "camera.driveway": "rtsp://10.0.0.1/driveway",
            "camera.front_door": "rtsp://10.0.0.1/front_door",
            "camera.side_yard": "rtsp://10.0.0.1/side_yard",
        },
    )
    monkeypatch.setattr(transcode_mod.shutil, "which", lambda _cmd: "/usr/bin/ffmpeg")

    rtsp_16x9_grid = make_jpeg_bytes(336, 192, _BRIGHT_GREEN)
    rtsp_4x3_grid = make_jpeg_bytes(336, 256, _BRIGHT_GREEN)
    rtsp_16x9_single = make_jpeg_bytes(720, 400, _BRIGHT_GREEN)
    rtsp_4x3_single = make_jpeg_bytes(720, 544, _BRIGHT_GREEN)
    rtsp_side_rot90 = make_jpeg_bytes(400, 720, _BRIGHT_GREEN)
    rtsp_side_grid = make_jpeg_bytes(336, 192, _BRIGHT_GREEN)
    side_spawns = 0

    async def _fake_exec(*cmd: str, **_kwargs: Any) -> FakeFfmpegSubproc:
        nonlocal side_spawns
        url = cmd[cmd.index("-i") + 1]
        is_grid_scale = "scale=336:256:" in cmd[cmd.index("-vf") + 1]
        if url.endswith("/driveway"):
            if is_grid_scale:
                return FakeFfmpegSubproc(
                    [format_mjpeg_chunk(rtsp_16x9_grid)],
                    stall_after=True,
                    read_gate=rtsp_gate,
                )
            return FakeFfmpegSubproc([format_mjpeg_chunk(rtsp_16x9_single)], stall_after=True)
        if url.endswith("/front_door"):
            if is_grid_scale:
                return FakeFfmpegSubproc(
                    [format_mjpeg_chunk(rtsp_4x3_grid)],
                    stall_after=True,
                    read_gate=rtsp_gate,
                )
            return FakeFfmpegSubproc([format_mjpeg_chunk(rtsp_4x3_single)], stall_after=True)
        side_spawns += 1
        side_frame = rtsp_side_rot90 if side_spawns == 1 else rtsp_side_grid
        return FakeFfmpegSubproc([format_mjpeg_chunk(side_frame)], stall_after=True)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=5.0)
    try:
        gen_cold = hub.async_iter_grid_frames(
            ["camera.driveway", "camera.front_door"], 688, 528, fps=15, fit="contain"
        )
        primer_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        for _ in range(10):
            if (
                measure_grid_tile_bbox(primer_grid, 688, 528, 0) is not None
                and measure_grid_tile_bbox(primer_grid, 688, 528, 1) is not None
            ):
                break
            primer_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        assert hub._ingests["camera.driveway"].live_seq == 0
        assert hub._ingests["camera.front_door"].live_seq == 0
        assert measure_grid_tile_bbox(primer_grid, 688, 528, 0) == (336, 192)
        assert measure_grid_tile_bbox(primer_grid, 688, 528, 1) == (336, 256)

        rtsp_gate.set()
        rtsp_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        for _ in range(10):
            producer = next(iter(hub._grid_producers.values()))
            if producer.last_dirty_sig is not None and producer.last_dirty_sig[0] == (
                2,
                2,
            ):
                break
            rtsp_grid = await asyncio.wait_for(anext(gen_cold), timeout=2.0)
        assert hub._ingests["camera.driveway"].live_seq >= 1
        assert hub._ingests["camera.front_door"].live_seq >= 1
        assert measure_grid_tile_bbox(rtsp_grid, 688, 528, 0) == (336, 192)
        assert measure_grid_tile_bbox(rtsp_grid, 688, 528, 1) == (336, 256)
        await gen_cold.aclose()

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
        assert measure_grid_tile_bbox(warm_grid, 688, 528, 0) == (336, 192)
        assert measure_grid_tile_bbox(warm_grid, 688, 528, 1) == (336, 256)
        await gen_warm_grid.aclose()

        gen_rot = hub.async_iter_stream_frames("camera.side_yard", 720, 720, fps=10, fit="contain", rot=90)
        rot_frame = await asyncio.wait_for(anext(gen_rot), timeout=2.0)
        assert jpeg_dimensions(rot_frame) == (400, 720)
        await gen_rot.aclose()

        gen_rot_grid = hub.async_iter_grid_frames(["camera.side_yard"], 688, 528, fps=15, fit="contain")
        first_rot_grid = await asyncio.wait_for(anext(gen_rot_grid), timeout=2.0)
        assert measure_grid_tile_bbox(first_rot_grid, 688, 528, 0) == (336, 192)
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

    spawned: list[FakeFfmpegSubproc] = []

    async def _fake_exec(*_cmd: str, **_kwargs: Any) -> FakeFfmpegSubproc:
        if not spawned:
            proc = FakeFfmpegSubproc(
                [format_mjpeg_chunk(grid_frame)],
                stall_after=True,
                wait_delay_s=1.2,
                on_wait_done=slow_term_wait_done,
            )
        else:
            proc = FakeFfmpegSubproc(
                [format_mjpeg_chunk(single_live_frame)],
                stall_after=True,
                read_gate=release_single_idr,
            )
        spawned.append(proc)
        return proc

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)

    hub = LatterCameraStreamHub(hass, idle_timeout_s=5.0)
    try:
        gen_grid = hub.async_iter_stream_frames("camera.front_door", 240, 240, fps=2, fit="fill")
        gf = await asyncio.wait_for(anext(gen_grid), timeout=1.0)
        assert jpeg_dimensions(gf) == (240, 240)
        assert stream_source_calls == 1

        gen_single = hub.async_iter_stream_frames("camera.front_door", 720, 720, fps=12, fit="contain")
        primer_frame = await asyncio.wait_for(anext(gen_single), timeout=0.6)
        assert jpeg_dimensions(primer_frame) == (720, 400)
        assert spawned[0].terminated is True
        assert not slow_term_wait_done.is_set()
        assert stream_source_calls == 1

        release_single_idr.set()
        live_frame = await asyncio.wait_for(anext(gen_single), timeout=1.0)
        assert live_frame == single_live_frame

        await gen_single.aclose()
        await gen_grid.aclose()
    finally:
        await hub.async_shutdown()
    assert slow_term_wait_done.is_set()


async def test_alert_camera_ttl_and_stream_exclusion(
    hass: HomeAssistant,
) -> None:
    """Ephemeral alert camera expires on TTL/dismiss and never widens live MJPEG streams."""
    coord = SimpleNamespace(
        hass=hass,
        device_slug="desk_1",
        get_opt=lambda _k, d=None: d,
        transport=SimpleNamespace(
            build_camera_snapshot_url=lambda cam, cache_bust="": f"/snap/{cam}?v={cache_bust}",
            async_send_device_command=AsyncMock(return_value=True),
        ),
        cfg=SimpleNamespace(visible_camera_entities=["camera.visible_front"]),
        schedule_persist_runtime_state=lambda: None,
    )
    ic = IntercomSession(coord)  # type: ignore[arg-type]
    coord.intercom = ic

    ic.async_dispatch_notification("Door", "Motion", duration=5, camera_entity="camera.unlisted_porch")
    assert "camera.unlisted_porch" in _allowed_camera_entities_for_device(
        coord,
        include_alert_camera=True,  # type: ignore[arg-type]
    )
    assert "camera.unlisted_porch" not in _allowed_camera_entities_for_device(
        coord,
        include_alert_camera=False,  # type: ignore[arg-type]
    )

    ic.alert_camera_expires_mono = time.monotonic() - 1.0
    assert "camera.unlisted_porch" not in _allowed_camera_entities_for_device(
        coord,
        include_alert_camera=True,  # type: ignore[arg-type]
    )

    ic.async_dispatch_notification("Door", "Ring", duration=10, camera_entity="camera.unlisted_porch")
    assert ic.active_alert_camera_entity == "camera.unlisted_porch"
    await ic.async_dismiss_alert()
    assert ic.active_alert_camera_entity == ""


async def test_targeted_camera_revocation_preserves_device_intercom(
    hass: HomeAssistant,
) -> None:
    """Removing camera.side revokes only camera.side streams/doorbell calls, preserving Device calls."""
    cam_hub = LatterCameraStreamHub(hass, media_budget=MediaBudgetManager())
    assert cam_hub._max_concurrent_ingests == 6
    ev_front = cam_hub._register_stream_handle("sub_1", ("camera.front",))
    ev_side = cam_hub._register_stream_handle("sub_1", ("camera.side",))
    assert cam_hub.revoke_device_streams("sub_1", removed_cameras={"camera.side"}) == 1
    assert ev_side.is_set()
    assert not ev_front.is_set()

    call_hub = CallHub(hass)
    call_hub._sessions["c_dev"] = CallSession(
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
    call_hub._sessions["c_door"] = CallSession(
        call_id="c_door",
        kind="doorbell",
        state="active",
        caller_subentry_id="sub_1",
        target_id="camera.side",
        target_name="Side Door",
        camera_entity="camera.side",
        participants={"sub_1": CallParticipant("sub_1", "a", "A", duplex="full")},
    )
    assert await call_hub.async_revoke_doorbell_calls_for_cameras({"camera.side"}, subentry_id="sub_1") == 1
    assert "c_door" not in call_hub._sessions
    assert "c_dev" in call_hub._sessions


async def test_grid_producer_cap_reservation_is_atomic(hass: Any) -> None:
    """Concurrent _subscribe_grid calls cannot exceed _MAX_CONCURRENT_GRID_PRODUCERS."""
    hub_atomic = LatterCameraStreamHub(hass)
    gate = asyncio.Event()

    async def _slow_slots(
        cams: list[str], _profile: tuple[int, int, int], _fit: str
    ) -> tuple[list[Any], None]:
        await gate.wait()
        return [None for _ in cams], None

    hub_atomic._async_subscribe_grid_slots = _slow_slots  # type: ignore[method-assign]
    tasks = [
        asyncio.create_task(
            hub_atomic._subscribe_grid((f"camera.c{i}",), (f"C{i}",), 320, 240, 5, "contain", 10.0)
        )
        for i in range(_MAX_CONCURRENT_GRID_PRODUCERS + 2)
    ]
    await asyncio.sleep(0)
    gate.set()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    assert len([r for r in results if isinstance(r, CameraIngestLimitError)]) == 2
    assert hub_atomic._grid_reservations == 0
    await hub_atomic.async_shutdown()


async def test_stream_hub_grid_cap_and_downscale(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Grid slot rollback, 4-grid producer cap + lock eviction, and downscale restart."""
    install_camera_mocks(
        monkeypatch,
        images={
            "camera.c1": make_jpeg_bytes(320, 240),
            "camera.c2": make_jpeg_bytes(320, 240),
        },
        streams={},
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", no_mjpeg_stream)

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=4, idle_timeout_s=5.0)
    try:
        subscribed_calls = 0
        orig_sub = hub._subscribe

        async def _fail_second_slot(*args: Any, **kwargs: Any) -> tuple[CameraIngest, CameraSubscriber]:
            nonlocal subscribed_calls
            subscribed_calls += 1
            if subscribed_calls == 2:
                raise asyncio.CancelledError("slot 2 cancelled")
            return await orig_sub(*args, **kwargs)

        with monkeypatch.context() as mp:
            mp.setattr(hub, "_subscribe", _fail_second_slot)
            with pytest.raises(asyncio.CancelledError):
                await hub._async_subscribe_grid_slots(["camera.c1", "camera.c2"], (240, 144, 5), "contain")
        ing_c1 = hub._ingests.get("camera.c1")
        assert ing_c1 is None or len(ing_c1.subscribers) == 0

        ing_s, sub_large = await hub._subscribe("camera.c1", 640, 360, 10, fit="contain")
        _, sub_small = await hub._subscribe("camera.c1", 320, 192, 5, fit="contain")
        ing_s.restart_event.clear()
        hub._unsubscribe(ing_s, sub_large)
        assert ing_s.restart_event.is_set() is True
        hub._unsubscribe(ing_s, sub_small)
        await hub._async_stop_ingest(ing_s)

        assert _MAX_CONCURRENT_GRID_PRODUCERS == 4
        try:
            for idx in range(_MAX_CONCURRENT_GRID_PRODUCERS):
                fake_key = (f"camera.g{idx}",), 480, 288, 5, 0, ()
                hub._grid_producers[fake_key] = SimpleNamespace(
                    key=fake_key,
                    subscribers=set(),
                    idle_task=None,
                    task=None,
                    closed=False,
                )  # type: ignore[assignment]
            with pytest.raises(CameraIngestLimitError):
                gen = hub.async_iter_grid_frames(["camera.c1"], 480, 288, fps=5)
                await gen.__anext__()
        finally:
            hub._grid_producers.clear()
        assert len(hub._grid_locks) == 0

        snap, _ = await hub.async_get_grid_snapshot(
            ["camera.c1", "camera.c2"], 480, 288, label_overrides={"camera.c1": "Porch"}
        )
        with Image.open(io.BytesIO(snap)) as grid_im:
            assert grid_im.size == (480, 288)
            assert grid_im.info.get("progressive", 0) == 0
    finally:
        await hub.async_shutdown()


async def test_camera_view_screensaver_contract_and_wire_encoding(hass: Any, setup_latter_hub: Any) -> None:
    """D-104/D-119: Camera View screensaver prefs, cameras_catalog wire fields, validation, groups & backup."""
    assert "camera_view" in DEVICE_PREF_SPEC_MAP["screensaver_style"].options
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_layout"].options == (
        "grid",
        "single",
    )
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_layout"].default == "grid"
    assert DEVICE_PREF_SPEC_MAP["screensaver_camera_clock"].default is False
    assert "screensaver_camera_layout" in _DISPLAY_TIER_B_SELECTS
    for key in (CONF_SCREENSAVER_CAMERA_ENTITY, CONF_SCREENSAVER_CAMERA_GRID_ENTITIES):
        assert key in DEVICE_CONFIG_EXPORT_KEYS
        assert key in GROUP_DISPLAY_DEVICE_KEYS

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
    assert cleaned[CONF_SCREENSAVER_CAMERA_GRID_ENTITIES] == [
        "camera.front",
        "camera.back",
    ]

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
    for invalid_cfg in (
        {CONF_SCREENSAVER_CAMERA_ENTITY: "camera.unknown"},
        {CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ["camera.unknown"]},
    ):
        with pytest.raises(StudioCommandError):
            validate_device_camera_lists(invalid_cfg, global_cfg)

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
            "camera.front",
            "camera.back",
            "camera.garage",
        ]
        coord.prefs.update_device_config(
            {
                **coord.device_data,
                CONF_SCREENSAVER_CAMERA_ENTITY: "camera.back",
                CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: [
                    "camera.garage",
                    "camera.front",
                ],
            }
        )
        assert coord.cfg.screensaver_cameras == {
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
