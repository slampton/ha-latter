"""Tests for camera JPEG geometry alignment, circular masking, MJPEG parsing, and FFmpeg flags."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
import io
import shutil
import subprocess
from typing import Any

from PIL import Image
import pytest

from custom_components.latter import media_cache as media_cache_mod
from custom_components.latter.cameras import transcode as cameras_mod
from custom_components.latter.cameras.transcode import (
    CAMERA_CAP_PINNED,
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
from custom_components.latter.intercom.doorbell_bridge import build_doorbell_rx_ffmpeg_cmd
from custom_components.latter.media_cache import transcode_to_baseline_jpeg
from tests.helpers import (
    jpeg_dimensions,
    make_baseline_420_jpeg,
    make_jpeg_bytes,
)


def test_align16_and_contain_aspect_preservation() -> None:
    """Output dimensions are always multiples of 16 (>= 64) and preserve native aspect ratios."""
    assert align16(466) == 464
    assert align16(270) == 256
    assert align16(12) == 64
    assert align16(2000) == 1280

    # 16:9 landscape into 466x466 round screen -> uncropped 464x256
    w16, h16 = compute_contain_size(1920, 1080, 466, 466)
    assert (w16, h16) == (464, 256)
    assert w16 % 16 == 0 and h16 % 16 == 0

    # 9:16 vertical doorbell into 800x480 panel -> nearest-16 uncropped 272x480
    wv, hv = compute_contain_size(1080, 1920, 800, 480)
    assert (wv, hv) == (272, 480)
    assert wv % 16 == 0 and hv % 16 == 0

    # 4:3 camera into 800x480 -> uncropped 640x480
    w43, h43 = compute_contain_size(640, 480, 800, 480)
    assert (w43, h43) == (640, 480)

    assert normalize_fit_mode(None) == "contain"
    assert normalize_fit_mode("contain") == "contain"
    assert normalize_fit_mode("FILL") == "fill"
    assert normalize_fps(99) == 15
    assert normalize_fps(0) == 1
    assert normalize_fps("bad", default=7) == 7
    assert normalize_rotation("90") == 90
    with pytest.raises(ValueError):
        normalize_rotation("45")


def test_transcode_contain_vs_fill_and_circular_mask(monkeypatch: pytest.MonkeyPatch) -> None:
    """Default `fit='contain'` preserves aspect ratio with zero crop; `fit='fill'` fills target & supports circular mask."""
    raw_16x9 = make_jpeg_bytes(640, 360)

    out_contain = transcode_camera_frame(raw_16x9, 466, 466, fit="contain", circular_mask=True)
    cw, ch = jpeg_dimensions(out_contain)
    assert (cw, ch) == (464, 256)

    # Confirm circular_mask is ONLY invoked for fit="fill", never for fit="contain"
    mask_calls: list[tuple[int, int]] = []
    orig_mask = cameras_mod.build_circular_mask_surfaces

    def _spy_mask(w: int, h: int, *, image_cache: Any = None) -> Any:
        mask_calls.append((w, h))
        return orig_mask(w, h, image_cache=image_cache)

    monkeypatch.setattr(cameras_mod, "build_circular_mask_surfaces", _spy_mask)

    transcode_camera_frame(raw_16x9, 466, 466, fit="contain", circular_mask=True)
    assert mask_calls == []

    out_fill = transcode_camera_frame(raw_16x9, 466, 466, fit="fill", circular_mask=True)
    assert jpeg_dimensions(out_fill) == (464, 464)
    assert mask_calls == [(464, 464)]

    # Rotation 90 swaps 640x360 -> 360x640 before fitting into 464x464 -> 256x464
    out_rot = transcode_camera_frame(raw_16x9, 466, 466, fit="contain", rot=90)
    assert jpeg_dimensions(out_rot) == (256, 464)


def test_mjpeg_parser_and_chunk_content_length() -> None:
    """Multipart MJPEG chunks include exact Content-Length and parse cleanly across arbitrary splits."""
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
    is_b420, w, h = inspect_jpeg_header(f1)
    assert (is_b420, w, h) == (True, 320, 192)
    progressive = f1.replace(b"\xff\xc0", b"\xff\xc2", 1)
    is_prog_b420, pw, ph = inspect_jpeg_header(progressive)
    assert (is_prog_b420, pw, ph) == (False, 320, 192)


def test_build_ffmpeg_video_cmd_flags() -> None:
    """FFmpeg video command enforces fps-first filtergraph, fast_bilinear, thread cap, and Baseline 4:2:0 MJPEG."""
    cmd = build_ffmpeg_video_cmd(
        "ffmpeg",
        "rtsp://192.168.1.50/stream1",
        466,
        466,
        15,
        fit="contain",
        rot=90,
    )
    assert "-rtsp_transport" in cmd and cmd[cmd.index("-rtsp_transport") + 1] == "tcp"
    assert "-fflags" in cmd and "+nobuffer+discardcorrupt" in cmd
    assert "-flags" in cmd and "low_delay" in cmd
    assert "-flags2" in cmd and "+fast" in cmd
    assert "-analyzeduration" in cmd and "250000" in cmd
    assert "-probesize" in cmd and "200000" in cmd
    assert "-an" in cmd
    assert "-r" not in cmd
    assert "-sws_flags" in cmd and cmd[cmd.index("-sws_flags") + 1] == "fast_bilinear"
    assert "-filter_threads" in cmd and cmd[cmd.index("-filter_threads") + 1] == "1"
    thread_vals = [cmd[i + 1] for i, tok in enumerate(cmd) if tok == "-threads"]
    assert thread_vals == ["1", "1"]
    assert "-pix_fmt" in cmd and cmd[cmd.index("-pix_fmt") + 1] == "yuvj420p"
    assert "-c:v" in cmd and cmd[cmd.index("-c:v") + 1] == "mjpeg"
    assert "-flush_packets" in cmd and cmd[cmd.index("-flush_packets") + 1] == "1"
    assert "-f" in cmd and cmd[cmd.index("-f") + 1] == "mpjpeg"
    assert cmd[-1] == "pipe:1"
    vf = cmd[cmd.index("-vf") + 1]
    assert vf.startswith("fps=15,transpose=1,")
    assert "scale=464:464:force_original_aspect_ratio=decrease:force_divisible_by=16" in vf

    cmd_fill = build_ffmpeg_video_cmd("ffmpeg", "http://cam/live", 480, 320, 8, fit="fill")
    assert "-rtsp_transport" not in cmd_fill
    vf_fill = cmd_fill[cmd_fill.index("-vf") + 1]
    assert vf_fill.startswith("fps=8,scale=480:320:")
    assert "crop=480:320" in vf_fill

    # Streams > 640px default to 2 threads, while explicit `threads=` overrides cleanly
    cmd_large = build_ffmpeg_video_cmd("ffmpeg", "rtsp://cam/hd", 1280, 800, 10)
    large_threads = [cmd_large[i + 1] for i, tok in enumerate(cmd_large) if tok == "-threads"]
    assert large_threads == ["2", "2"]

    cmd_override = build_ffmpeg_video_cmd("ffmpeg", "rtsp://cam/hd", 1280, 800, 10, threads=1)
    override_threads = [
        cmd_override[i + 1] for i, tok in enumerate(cmd_override) if tok == "-threads"
    ]
    assert override_threads == ["1", "1"]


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
    cameras_mod._load_tile_font.cache_clear()
    font_loads: list[Any] = []
    orig_load_default = cameras_mod.ImageFont.load_default

    def _spy_load_default(*args: Any, **kwargs: Any) -> Any:
        font_loads.append(kwargs.get("size"))
        return orig_load_default(*args, **kwargs)

    with monkeypatch.context() as mp:
        mp.setattr(cameras_mod.ImageFont, "load_default", _spy_load_default)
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
    orig_fit = cameras_mod.ImageOps.fit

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
        mp.setattr(cameras_mod.ImageOps, "fit", _spy_fit)

        out_fill = compose_grid_frame(
            [tile_fill, tile_crop, None, None], ["A", "B"], 800, 480, fit="fill"
        )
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
    from PIL import JpegImagePlugin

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

    # 4:3 snapshot transcoded with exact_size=(464, 256) matches 16:9 RTSP output without vertical jump
    snap_4x3 = make_jpeg_bytes(640, 480)
    framed_primer = transcode_camera_frame(
        snap_4x3, 464, 464, fit="contain", exact_size=(464, 256)
    )
    assert jpeg_dimensions(framed_primer) == (464, 256)

    # Large 1920x1080 JPEG preserves native pre-draft aspect ratio
    large_16x9 = make_jpeg_bytes(1920, 1080)
    out_hd = transcode_camera_frame(large_16x9, 768, 480, fit="contain")
    assert jpeg_dimensions(out_hd) == (768, 432)


def _measure_grid_quadrant_bbox(
    grid_jpeg: bytes, out_w: int, out_h: int, quad_idx: int
) -> tuple[int, int]:
    """Return `(tile_w, tile_h)` of the bright green tile pasted inside quadrant `quad_idx`."""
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
    assert bbox is not None
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _make_bright_jpeg(width: int, height: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (20, 240, 20)).save(
        buf, format="JPEG", quality=92, subsampling=2
    )
    return buf.getvalue()


def test_compute_contain_size_matches_ffmpeg_nearest16_geometries() -> None:
    """`compute_contain_size()` matches FFmpeg `force_divisible_by=16` half-up rounding across all 5 boards."""
    expected_cases = [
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
    ]
    for (sw, sh, mw, mh), expected in expected_cases:
        assert compute_contain_size(sw, sh, mw, mh) == expected


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg binary not on PATH")
def test_compute_contain_size_real_ffmpeg_parity() -> None:
    """Verify 0px error against real FFmpeg `scale=W:H:force_original_aspect_ratio=decrease:force_divisible_by=16`."""
    ffmpeg_bin = shutil.which("ffmpeg")
    assert ffmpeg_bin is not None
    probes = [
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
    ]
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


def test_grid_tile_height_invariance_across_single_primer_and_rtsp() -> None:
    """Warm Single/Carousel frames, cold Grid primers, and Grid RTSP frames land on identical tile rects."""
    board_cases: list[
        tuple[
            tuple[int, int],
            tuple[int, int],
            tuple[int, int],
            tuple[int, int],
            tuple[int, int] | None,
        ]
    ] = [
        # (grid_out, native_src, single_frame, grid_rtsp_frame, cached_exact_size_if_needed)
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
    ]
    for (out_w, out_h), (nw, nh), (sw, sh), (gw, gh), cached_exact in board_cases:
        ingest_w, ingest_h = compute_grid_ingest_size(out_w, out_h, "contain")
        primer_src = _make_bright_jpeg(nw, nh)
        primer_tile = transcode_camera_frame(primer_src, ingest_w, ingest_h, fit="contain")
        single_tile = _make_bright_jpeg(sw, sh)
        rtsp_tile = _make_bright_jpeg(gw, gh)

        grid_primer = compose_grid_frame(
            [primer_tile, None, None, None], ["Cam"], out_w, out_h, fit="contain"
        )
        grid_single = compose_grid_frame(
            [single_tile, None, None, None],
            ["Cam"],
            out_w,
            out_h,
            fit="contain",
            exact_sizes=[cached_exact] if cached_exact is not None else None,
        )
        grid_rtsp = compose_grid_frame(
            [rtsp_tile, None, None, None], ["Cam"], out_w, out_h, fit="contain"
        )

        bbox_primer = _measure_grid_quadrant_bbox(grid_primer, out_w, out_h, 0)
        bbox_single = _measure_grid_quadrant_bbox(grid_single, out_w, out_h, 0)
        bbox_rtsp = _measure_grid_quadrant_bbox(grid_rtsp, out_w, out_h, 0)
        assert bbox_primer == bbox_rtsp == (gw, gh)
        assert bbox_single == bbox_rtsp == (gw, gh)


def test_mjpeg_parser_recovers_from_truncated_boundary_frame() -> None:
    """Truncated frame missing EOI recovers cleanly at the next multipart boundary."""
    valid_f2 = make_baseline_420_jpeg(320, 192)
    truncated_stream = (
        b"--frame\r\nContent-Length: 0\r\n\r\n"
        b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        b"\xff\xd8\xff\xe0\x00\x04\x11\x22"
        b"\r\n--frame\r\nContent-Type: image/jpeg\r\n\r\n"
        + valid_f2
        + b"\r\n--frame--\r\n"
    )
    assert MjpegStreamParser().feed(truncated_stream) == [valid_f2]

    chunked_parser = MjpegStreamParser()
    extracted: list[bytes] = []
    for idx in range(0, len(truncated_stream), 13):
        extracted.extend(chunked_parser.feed(truncated_stream[idx : idx + 13]))
    assert extracted == [valid_f2]


def test_ffmpeg_cli_hardening_and_lru_cache_put() -> None:
    """Verify -nostdin, RTSP -timeout vs non-RTSP -rw_timeout, and cache_put LRU order."""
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

    audio_cmd = build_doorbell_rx_ffmpeg_cmd(
        "/usr/bin/ffmpeg", "rtsp://cam.local/live", "light"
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
    """Verify async_terminate_ffmpeg_process kills and reaps subprocess on CancelledError."""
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
        assert isinstance(left, tuple) and isinstance(right, tuple)
        assert sum(left) < 30
        assert right[1] > 180
