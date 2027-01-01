"""16px-aligned Baseline 4:2:0 JPEG transcoder, 2x2 grid compositor, FFmpeg builder, and MJPEG parser."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
import contextlib
from dataclasses import dataclass, field
from functools import lru_cache
import io
import logging
import shutil
import time
from typing import Any, Final

from PIL import Image, ImageDraw, ImageFont, ImageOps

from ..hub_registry import get_domain_data
from ..media_cache import (
    ImageCacheStore,
    MediaBudgetManager,
    build_circular_mask_surfaces,
    flatten_image_to_rgb,
    validate_pil_image_dimensions,
)

_LOGGER = logging.getLogger(__name__)

MAX_CONCURRENT_VIDEO_INGESTS: Final[int] = 6
VIDEO_INGEST_IDLE_SECONDS: Final[float] = 15.0
SNAPSHOT_PRIMER_TIMEOUT_SECONDS: Final[float] = 3.0
MIN_ALIGNED_DIM: Final[int] = 64
MAX_VIDEO_DIM: Final[int] = 1280
MIN_VIDEO_FPS: Final[int] = 1
MAX_VIDEO_FPS: Final[int] = 15

MJPEG_BOUNDARY: Final[str] = "latterframe"
MJPEG_CONTENT_TYPE: Final[str] = f"multipart/x-mixed-replace; boundary={MJPEG_BOUNDARY}"
MAX_SINGLE_FRAME_BYTES: Final[int] = 4 * 1024 * 1024
FFMPEG_READ_CHUNK_BYTES: Final[int] = 32768
FFMPEG_READ_TIMEOUT_SECONDS: Final[float] = 12.0
STREAM_WAIT_TIMEOUT_SECONDS: Final[float] = 10.0
SNAPSHOT_CACHE_MAX_AGE_SECONDS: Final[float] = 2.0
GRID_STALE_FRAME_SECONDS: Final[float] = 5.0
MAX_RTSP_EMPTY_RETRIES: Final[int] = 2
MJPEG_QUEUE_MAXSIZE: Final[int] = 32

GRID_GUTTER_PX: Final[int] = 2
GRID_BG_RGB: Final[tuple[int, int, int]] = (0, 0, 0)
GRID_OFFLINE_TILE_RGB: Final[tuple[int, int, int]] = (28, 33, 44)
GRID_OFFLINE_BORDER_RGB: Final[tuple[int, int, int]] = (52, 60, 76)
GRID_OFFLINE_TEXT_RGB: Final[tuple[int, int, int]] = (180, 190, 206)

CAMERA_CAP_HAS_AUDIO: Final[int] = 1
CAMERA_CAP_HAS_TALKBACK: Final[int] = 2
CAMERA_CAP_IS_DOORBELL: Final[int] = 4
CAMERA_CAP_IN_CAROUSEL: Final[int] = 8
CAMERA_CAP_SHOW_REPLY: Final[int] = 16
CAMERA_CAP_SHOW_UNLOCK: Final[int] = 32
CAMERA_CAP_PINNED: Final[int] = 64

FFMPEG_PROTOCOL_WHITELIST: Final[str] = (
    "crypto,http,https,tcp,tls,rtp,rtsp,udp"
)
_ALLOWED_STREAM_SCHEMES: Final[tuple[str, ...]] = (
    "rtsp://",
    "rtsps://",
    "http://",
    "https://",
)
VALID_ROTATIONS: Final[frozenset[str]] = frozenset({"0", "90", "180", "270"})
_DEFAULT_PROC_TERM_TIMEOUT_S: Final[float] = 1.5
_DEFAULT_PROC_KILL_WAIT_S: Final[float] = 1.0

_MACROBLOCK_ALIGN: Final[int] = 16
_ROT_90: Final[int] = 90
_ROT_180: Final[int] = 180
_ROT_270: Final[int] = 270
_MIN_JPEG_HEADER_LEN: Final[int] = 16
_JPEG_MARKER_PREFIX: Final[int] = 0xFF
_JPEG_SOI: Final[int] = 0xD8
_JPEG_EOI: Final[int] = 0xD9
_JPEG_RST0: Final[int] = 0xD0
_JPEG_RST7: Final[int] = 0xD7
_JPEG_SOS: Final[int] = 0xDA
_JPEG_SOF0: Final[int] = 0xC0
_JPEG_SOF_MARKERS: Final[tuple[int, ...]] = (0xC0, 0xC1, 0xC2)
_MIN_SOF_SEG_LEN: Final[int] = 8
_YUV420_SOF_SEG_LEN: Final[int] = 17
_YCBCR_COMPONENTS: Final[int] = 3
_SAMP_420_LUMA: Final[int] = 0x22
_SAMP_420_CHROMA: Final[int] = 0x11
_LARGE_FRAME_PIXELS: Final[int] = 300_000
_MIN_JPEG_QUALITY: Final[int] = 40
_MAX_JPEG_QUALITY: Final[int] = 95
_SUBSAMPLING_420: Final[int] = 2
_GRID_QUADRANTS: Final[int] = 4
_MAX_IDLE_BUFFER_BYTES: Final[int] = 4096
_TAIL_KEEP_BYTES: Final[int] = 64
_HEADER_DELIM_LEN: Final[int] = 4
_EOI_MARKER_LEN: Final[int] = 2
_MIN_SEG_LEN: Final[int] = 2
_MIN_SCAN_TAIL: Final[int] = 4
_SMALL_STREAM_MAX_EDGE: Final[int] = 640
_MAX_FFMPEG_THREADS: Final[int] = 4
_TILE_FONT_CACHE_MAXSIZE: Final[int] = 16


class CameraFetchError(Exception):
    """The camera entity did not return a frame or stream."""


class CameraTranscodeError(Exception):
    """Pillow could not decode or encode the camera frame."""


class CameraIngestLimitError(Exception):
    """Maximum concurrent live video ingests reached."""


def align16(
    value: int,
    *,
    minimum: int = MIN_ALIGNED_DIM,
    maximum: int = MAX_VIDEO_DIM,
) -> int:
    """Clamp `value` into `[minimum, maximum]` and round down to a multiple of 16."""
    lo = max(_MACROBLOCK_ALIGN, (int(minimum) // _MACROBLOCK_ALIGN) * _MACROBLOCK_ALIGN)
    hi = max(lo, (int(maximum) // _MACROBLOCK_ALIGN) * _MACROBLOCK_ALIGN)
    clamped = max(lo, min(hi, int(value)))
    return max(lo, (clamped // _MACROBLOCK_ALIGN) * _MACROBLOCK_ALIGN)


def normalize_fit_mode(fit: str | None) -> str:
    """Normalize framing mode to canonical `'contain'` (default, uncropped) or `'fill'`."""
    return "fill" if str(fit or "").strip().lower() == "fill" else "contain"


def is_allowed_stream_url(stream_url: str | None) -> bool:
    """Return True only when `stream_url` uses an explicit `rtsp(s)://` or `http(s)://` scheme."""
    if not stream_url:
        return False
    clean = stream_url.strip()
    if not clean or clean.startswith("-"):
        return False
    return clean.lower().startswith(_ALLOWED_STREAM_SCHEMES)


async def async_resolve_ffmpeg_binary(hass: Any) -> str | None:
    """Resolve the FFmpeg binary via HA ffmpeg manager or per-hass cached off-loop `shutil.which`."""
    try:
        from homeassistant.components.ffmpeg import get_ffmpeg_manager

        if binary := get_ffmpeg_manager(hass).binary:
            return str(binary)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("FFmpeg manager lookup fell back to PATH: %s", err)
    domain_data = get_domain_data(hass)
    if not domain_data.ffmpeg_bin_checked:
        domain_data.cached_ffmpeg_bin = await hass.async_add_executor_job(
            shutil.which, "ffmpeg"
        )
        domain_data.ffmpeg_bin_checked = True
    return domain_data.cached_ffmpeg_bin


async def async_terminate_ffmpeg_process(
    proc: asyncio.subprocess.Process | None,
    timeout_s: float = _DEFAULT_PROC_TERM_TIMEOUT_S,
    *,
    kill_wait_s: float = _DEFAULT_PROC_KILL_WAIT_S,
    already_terminated: bool = False,
) -> None:
    """Gracefully terminate an FFmpeg subprocess, escalating to `kill()` on timeout or cancellation."""
    if proc is None or proc.returncode is not None:
        return
    try:
        if not already_terminated:
            proc.terminate()
        await asyncio.wait_for(proc.wait(), timeout=timeout_s)
    except TimeoutError:
        with contextlib.suppress(ProcessLookupError, OSError):
            proc.kill()
        with contextlib.suppress(TimeoutError, ProcessLookupError, OSError):
            await asyncio.wait_for(proc.wait(), timeout=kill_wait_s)
    except asyncio.CancelledError:
        with contextlib.suppress(ProcessLookupError, OSError):
            proc.kill()
        with contextlib.suppress(BaseException):
            await asyncio.shield(asyncio.wait_for(proc.wait(), timeout=kill_wait_s))
        raise
    except (ProcessLookupError, OSError):
        return


def normalize_rotation(rot: int | str | None) -> int:
    """Normalize clockwise rotation angle to `0`, `90`, `180`, or `270`."""
    raw = str(rot if rot is not None else "0").strip()
    if raw not in VALID_ROTATIONS:
        raise ValueError(f"Invalid rotation angle: {rot!r}")
    return int(raw)


def normalize_fps(fps: int | float | str | None, *, default: int = 10) -> int:
    """Clamp target FPS into `[MIN_VIDEO_FPS, MAX_VIDEO_FPS]`."""
    try:
        val = round(float(fps)) if fps is not None else int(default)
    except (TypeError, ValueError):
        val = int(default)
    return max(MIN_VIDEO_FPS, min(MAX_VIDEO_FPS, val))


def compute_contain_size(
    src_w: int,
    src_h: int,
    max_w: int,
    max_h: int,
    *,
    min_bound: int = MIN_ALIGNED_DIM,
) -> tuple[int, int]:
    """Compute 16px-aligned output dimensions matching FFmpeg `force_original_aspect_ratio=decrease:force_divisible_by=16`."""
    bound_w = align16(max_w, minimum=min_bound)
    bound_h = align16(max_h, minimum=min_bound)
    if src_w <= 0 or src_h <= 0:
        return bound_w, bound_h
    half_align = _MACROBLOCK_ALIGN // 2
    if bound_w * src_h <= bound_h * src_w:
        out_w = bound_w
        rounded_h = (
            (bound_w * src_h + half_align * src_w)
            // (_MACROBLOCK_ALIGN * src_w)
        ) * _MACROBLOCK_ALIGN
        out_h = max(_MACROBLOCK_ALIGN, min(bound_h, rounded_h))
    else:
        out_h = bound_h
        rounded_w = (
            (bound_h * src_w + half_align * src_h)
            // (_MACROBLOCK_ALIGN * src_h)
        ) * _MACROBLOCK_ALIGN
        out_w = max(_MACROBLOCK_ALIGN, min(bound_w, rounded_w))
    return out_w, out_h


def format_mjpeg_chunk(
    jpeg_bytes: bytes,
    boundary: str = MJPEG_BOUNDARY,
) -> bytes:
    """Wrap one JPEG frame in a multipart MJPEG chunk with an exact `Content-Length` header."""
    header = (
        f"--{boundary}\r\n"
        f"Content-Type: image/jpeg\r\n"
        f"Content-Length: {len(jpeg_bytes)}\r\n\r\n"
    ).encode("ascii")
    return header + jpeg_bytes + b"\r\n"


def _parse_sof_segment(raw: bytes, idx: int, marker: int, seg_len: int) -> tuple[bool, int, int]:
    height = int.from_bytes(raw[idx + 3 : idx + 5], "big")
    width = int.from_bytes(raw[idx + 5 : idx + 7], "big")
    num_comp = raw[idx + 7]
    is_baseline_420 = False
    if (
        marker == _JPEG_SOF0
        and num_comp == _YCBCR_COMPONENTS
        and seg_len >= _YUV420_SOF_SEG_LEN
    ):
        y_samp = raw[idx + 9]
        cb_samp = raw[idx + 12]
        cr_samp = raw[idx + 15]
        is_baseline_420 = (
            y_samp == _SAMP_420_LUMA
            and cb_samp == _SAMP_420_CHROMA
            and cr_samp == _SAMP_420_CHROMA
        )
    return is_baseline_420, width, height


def inspect_jpeg_header(raw: bytes) -> tuple[bool, int, int]:
    """Return `(is_baseline_420, width, height)` by scanning JPEG SOF markers without Pillow."""
    if len(raw) < _MIN_JPEG_HEADER_LEN or not raw.startswith(b"\xff\xd8"):
        return False, 0, 0
    idx = 2
    n = len(raw)
    while idx + _MIN_SCAN_TAIL < n:
        if raw[idx] != _JPEG_MARKER_PREFIX:
            idx += 1
            continue
        while idx < n and raw[idx] == _JPEG_MARKER_PREFIX:
            idx += 1
        if idx >= n:
            break
        marker = raw[idx]
        idx += 1
        if marker in (_JPEG_SOI, _JPEG_EOI) or _JPEG_RST0 <= marker <= _JPEG_RST7:
            continue
        if marker == _JPEG_SOS or idx + _MIN_SEG_LEN > n:
            break
        seg_len = int.from_bytes(raw[idx : idx + 2], "big")
        if seg_len < _MIN_SEG_LEN or idx + seg_len > n:
            break
        if marker in _JPEG_SOF_MARKERS and seg_len >= _MIN_SOF_SEG_LEN:
            return _parse_sof_segment(raw, idx, marker, seg_len)
        idx += seg_len
    return False, 0, 0


def _apply_rotation(img: Image.Image, rot: int) -> Image.Image:
    if rot == _ROT_90:
        return img.transpose(Image.Transpose.ROTATE_270)
    if rot == _ROT_180:
        return img.transpose(Image.Transpose.ROTATE_180)
    if rot == _ROT_270:
        return img.transpose(Image.Transpose.ROTATE_90)
    return img


def _frame_contain_image(
    img_rgb: Image.Image,
    eff_dims: tuple[int, int],
    target_dims: tuple[int, int],
    exact_size: tuple[int, int] | None,
    resample: Image.Resampling,
) -> Image.Image:
    eff_w, eff_h = eff_dims
    target_w, target_h = target_dims
    out_w, out_h = compute_contain_size(eff_w, eff_h, target_w, target_h)
    if exact_size is not None:
        exact_w = align16(exact_size[0], minimum=_MACROBLOCK_ALIGN, maximum=target_w)
        exact_h = align16(exact_size[1], minimum=_MACROBLOCK_ALIGN, maximum=target_h)
        if (exact_w, exact_h) != (out_w, out_h):
            return ImageOps.fit(
                img_rgb,
                (exact_w, exact_h),
                method=resample,
                centering=(0.5, 0.5),
            )
    if img_rgb.width == out_w and img_rgb.height == out_h:
        return img_rgb
    return img_rgb.resize((out_w, out_h), resample=resample)


type CameraRoi = tuple[float, float, float, float]
DEFAULT_CAMERA_ROI: Final[CameraRoi] = (0.0, 0.0, 1.0, 1.0)
_MIN_ROI_SPAN: Final[float] = 0.25  # Up to 4x lossless server-side zoom
_MAX_ROI_INGEST_W: Final[int] = 1920
_MAX_ROI_INGEST_H: Final[int] = 1088


def normalize_roi(
    roi: tuple[float, float, float, float] | None = None,
) -> CameraRoi:
    """Normalize `(zx, zy, zw, zh)` into valid `[0.0..1.0]` normalized crop bounds (`<= 4x` zoom)."""
    if roi is None or len(roi) != 4:
        return DEFAULT_CAMERA_ROI
    try:
        raw_x, raw_y, raw_w, raw_h = (
            float(roi[0]),
            float(roi[1]),
            float(roi[2]),
            float(roi[3]),
        )
    except (TypeError, ValueError):
        return DEFAULT_CAMERA_ROI
    import math

    if not all(math.isfinite(v) for v in (raw_x, raw_y, raw_w, raw_h)):
        return DEFAULT_CAMERA_ROI
    zw = round(max(_MIN_ROI_SPAN, min(1.0, raw_w)), 4)
    zh = round(max(_MIN_ROI_SPAN, min(1.0, raw_h)), 4)
    zx = round(max(0.0, min(1.0 - zw, raw_x)), 4)
    zy = round(max(0.0, min(1.0 - zh, raw_y)), 4)
    if zw >= 0.9999 and zh >= 0.9999:
        return DEFAULT_CAMERA_ROI
    return (zx, zy, zw, zh)


def quantize_zoom_tier(roi: CameraRoi) -> int:
    """Quantize an ROI crop into discrete FFmpeg decode tiers (`1`, `2`, or `4`) so pan never restarts RTSP."""
    _zx, _zy, zw, zh = normalize_roi(roi)
    min_span = min(zw, zh)
    if min_span >= 0.75:
        return 1
    if min_span >= 0.375:
        return 2
    return 4


def _crop_rgb_to_roi(img_rgb: Image.Image, roi: CameraRoi) -> Image.Image:
    """Crop `img_rgb` in normalized `(zx, zy, zw, zh)` source coordinates."""
    zx, zy, zw, zh = roi
    if (zx, zy, zw, zh) == DEFAULT_CAMERA_ROI:
        return img_rgb
    src_w, src_h = img_rgb.size
    crop_w = max(16, min(src_w, round(src_w * zw)))
    crop_h = max(16, min(src_h, round(src_h * zh)))
    left = max(0, min(src_w - crop_w, round(src_w * zx)))
    top = max(0, min(src_h - crop_h, round(src_h * zy)))
    return img_rgb.crop((left, top, left + crop_w, top + crop_h))


def transcode_camera_frame(
    raw_bytes: bytes,
    max_w: int,
    max_h: int,
    *,
    fit: str = "contain",
    rot: int = 0,
    circular_mask: bool = False,
    fast_live: bool = True,
    quality: int | None = None,
    exact_size: tuple[int, int] | None = None,
    roi: CameraRoi = DEFAULT_CAMERA_ROI,
    budget: MediaBudgetManager | None = None,
    image_cache: ImageCacheStore | None = None,
) -> bytes:
    """Decode `raw_bytes`, apply optional lossless ROI crop, frame to 16px-aligned dims, and encode Baseline 4:2:0 JPEG."""
    target_w = align16(max_w)
    target_h = align16(max_h)
    fit_mode = normalize_fit_mode(fit)
    rot_deg = normalize_rotation(rot)
    norm_roi = normalize_roi(roi)
    _zx, _zy, zw, zh = norm_roi
    has_roi = norm_roi != DEFAULT_CAMERA_ROI

    gate = budget.acquire_pillow_sync() if budget is not None else contextlib.nullcontext()
    with gate, Image.open(io.BytesIO(raw_bytes)) as img:
        validate_pil_image_dimensions(img)
        orig_w, orig_h = img.size
        eff_dims = (orig_h, orig_w) if rot_deg in (_ROT_90, _ROT_270) else (orig_w, orig_h)
        draft_fn = getattr(img, "draft", None)
        if callable(draft_fn):
            draft_w = max(target_w, round(target_w / zw))
            draft_h = max(target_h, round(target_h / zh))
            if rot_deg in (_ROT_90, _ROT_270):
                draft_w, draft_h = draft_h, draft_w
            draft_fn("RGB", (draft_w, draft_h))
        img_rgb = flatten_image_to_rgb(img)
        if rot_deg:
            img_rgb = _apply_rotation(img_rgb, rot_deg)
        if has_roi:
            img_rgb = _crop_rgb_to_roi(img_rgb, norm_roi)
            eff_dims = (img_rgb.width, img_rgb.height)

        resample = (
            Image.Resampling.BILINEAR if fast_live else Image.Resampling.LANCZOS
        )
        if fit_mode == "fill":
            framed = ImageOps.fit(
                img_rgb,
                (target_w, target_h),
                method=resample,
                centering=(0.5, 0.5),
            )
            if circular_mask:
                mask, black_bg = build_circular_mask_surfaces(
                    target_w, target_h, image_cache=image_cache
                )
                framed = Image.composite(framed, black_bg, mask)
        else:
            framed = _frame_contain_image(
                img_rgb,
                eff_dims,
                (target_w, target_h),
                None if has_roi else exact_size,
                resample,
            )

        out = io.BytesIO()
        if quality is None:
            pixels = framed.width * framed.height
            jpeg_q = (72 if pixels > _LARGE_FRAME_PIXELS else 80) if fast_live else 85
        else:
            jpeg_q = max(_MIN_JPEG_QUALITY, min(_MAX_JPEG_QUALITY, int(quality)))
        framed.save(
            out,
            format="JPEG",
            quality=jpeg_q,
            optimize=not fast_live,
            progressive=False,
            subsampling=_SUBSAMPLING_420,
        )
        return out.getvalue()


def compute_grid_cell_size(out_w: int, out_h: int) -> tuple[int, int]:
    """Return exact edge-to-edge quadrant `(cell_w, cell_h)` with zero outer margin."""
    return (
        max(1, (int(out_w) - GRID_GUTTER_PX) // 2),
        max(1, (int(out_h) - GRID_GUTTER_PX) // 2),
    )


def compute_grid_ingest_size(
    out_w: int, out_h: int, fit: str = "fill"
) -> tuple[int, int]:
    """Return 16px-aligned upstream `(ingest_w, ingest_h)` keeping Pillow's zero-resize fast path."""
    cell_w, cell_h = compute_grid_cell_size(out_w, out_h)
    if normalize_fit_mode(fit) == "fill":
        return (
            align16(cell_w + _MACROBLOCK_ALIGN - 1, minimum=_MACROBLOCK_ALIGN),
            align16(cell_h + _MACROBLOCK_ALIGN - 1, minimum=_MACROBLOCK_ALIGN),
        )
    return (
        align16(cell_w, minimum=_MACROBLOCK_ALIGN),
        align16(cell_h, minimum=_MACROBLOCK_ALIGN),
    )


@lru_cache(maxsize=_TILE_FONT_CACHE_MAXSIZE)
def _load_tile_font(size_px: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    try:
        return ImageFont.load_default(size=size_px)
    except TypeError:
        return ImageFont.load_default()


def _draw_centered_line(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
) -> None:
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = max(1, int(bbox[2] - bbox[0]))
        th = max(1, int(bbox[3] - bbox[1]))
        draw.text(
            (cx - tw // 2 - int(bbox[0]), cy - th // 2 - int(bbox[1])),
            text,
            fill=GRID_OFFLINE_TEXT_RGB,
            font=font,
        )
    except (AttributeError, OSError, TypeError, ValueError):
        draw.text(
            (max(0, cx - len(text) * 4), max(0, cy - 6)),
            text,
            fill=GRID_OFFLINE_TEXT_RGB,
        )


def _draw_offline_tile(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    label: str,
) -> None:
    """Draw a readable centered placeholder tile (`>= 13 px` scaled font) for an offline quadrant."""
    x0, y0, cell_w, cell_h = rect
    draw.rectangle(
        (x0, y0, x0 + cell_w - 1, y0 + cell_h - 1),
        fill=GRID_OFFLINE_TILE_RGB,
        outline=GRID_OFFLINE_BORDER_RGB,
        width=1,
    )
    cx = x0 + cell_w // 2
    cy = y0 + cell_h // 2
    title_size = max(13, min(20, cell_h // 9))
    sub_size = max(12, title_size - 2)
    title_font = _load_tile_font(title_size)
    sub_font = _load_tile_font(sub_size)
    clean_label = (label or "").strip()[:22]
    gap = max(8, title_size // 2 + 4)
    if clean_label:
        _draw_centered_line(draw, cx, cy - gap, clean_label, title_font)
        _draw_centered_line(draw, cx, cy + gap, "Offline", sub_font)
    else:
        _draw_centered_line(draw, cx, cy, "Offline", title_font)


def _fit_grid_tile_contain(
    img_rgb: Image.Image,
    orig_dims: tuple[int, int],
    cell_dims: tuple[int, int],
    exact_size: tuple[int, int] | None,
) -> tuple[Image.Image, int, int]:
    """Fit a contain-mode tile into `(cell_w, cell_h)` consistently across primers, warm Single, and Grid RTSP."""
    cell_w, cell_h = cell_dims
    src_w = max(1, img_rgb.width)
    src_h = max(1, img_rgb.height)
    if exact_size is not None:
        tw = align16(exact_size[0], minimum=_MACROBLOCK_ALIGN, maximum=cell_w)
        th = align16(exact_size[1], minimum=_MACROBLOCK_ALIGN, maximum=cell_h)
        if src_w == tw and src_h == th:
            return img_rgb, (cell_w - tw) // 2, (cell_h - th) // 2
        tile = ImageOps.fit(
            img_rgb,
            (tw, th),
            method=Image.Resampling.BILINEAR,
            centering=(0.5, 0.5),
        )
        return tile, (cell_w - tw) // 2, (cell_h - th) // 2

    if (
        src_w <= cell_w
        and src_h <= cell_h
        and (
            (cell_w - src_w) <= _MACROBLOCK_ALIGN
            or (cell_h - src_h) <= _MACROBLOCK_ALIGN
        )
    ):
        return img_rgb, (cell_w - src_w) // 2, (cell_h - src_h) // 2

    orig_w, orig_h = orig_dims
    tw, th = compute_contain_size(
        orig_w, orig_h, cell_w, cell_h, min_bound=_MACROBLOCK_ALIGN
    )
    tile = (
        img_rgb
        if (src_w == tw and src_h == th)
        else ImageOps.fit(
            img_rgb,
            (tw, th),
            method=Image.Resampling.BILINEAR,
            centering=(0.5, 0.5),
        )
    )
    return tile, (cell_w - tw) // 2, (cell_h - th) // 2


def _fit_grid_tile_image(
    img_rgb: Image.Image,
    cell_w: int,
    cell_h: int,
    fit_mode: str,
    *,
    orig_dims: tuple[int, int] | None = None,
    exact_size: tuple[int, int] | None = None,
) -> tuple[Image.Image, int, int]:
    """Fit a decoded tile into `(cell_w, cell_h)` without resizing when dimensions already align."""
    if fit_mode != "fill":
        return _fit_grid_tile_contain(
            img_rgb, orig_dims or img_rgb.size, (cell_w, cell_h), exact_size
        )

    src_w = max(1, img_rgb.width)
    src_h = max(1, img_rgb.height)
    if src_w == cell_w and src_h == cell_h:
        return img_rgb, 0, 0
    if (
        src_w >= cell_w
        and src_h >= cell_h
        and (src_w - cell_w) <= _MACROBLOCK_ALIGN
        and (src_h - cell_h) <= _MACROBLOCK_ALIGN
    ):
        left = (src_w - cell_w) // 2
        top = (src_h - cell_h) // 2
        return img_rgb.crop((left, top, left + cell_w, top + cell_h)), 0, 0
    tile = ImageOps.fit(
        img_rgb,
        (cell_w, cell_h),
        method=Image.Resampling.BILINEAR,
        centering=(0.5, 0.5),
    )
    return tile, 0, 0


def _paste_grid_quadrant(
    canvas: Image.Image,
    draw: ImageDraw.ImageDraw,
    slot: tuple[bytes | None, str, bool, tuple[int, int] | None],
    rect: tuple[int, int, int, int],
    fit_mode: str,
) -> None:
    raw, label, has_label_slot, exact_size = slot
    qx, qy, cell_w, cell_h = rect
    if not raw:
        if has_label_slot:
            _draw_offline_tile(draw, rect, label)
        return
    try:
        with Image.open(io.BytesIO(raw)) as img:
            validate_pil_image_dimensions(img)
            orig_dims = img.size
            draft_fn = getattr(img, "draft", None)
            if callable(draft_fn):
                draft_fn("RGB", (cell_w, cell_h))
            img_rgb = flatten_image_to_rgb(img)
            tile, dx, dy = _fit_grid_tile_image(
                img_rgb,
                cell_w,
                cell_h,
                fit_mode,
                orig_dims=orig_dims,
                exact_size=exact_size,
            )
            canvas.paste(tile, (qx + dx, qy + dy))
    except Exception:  # noqa: BLE001
        _draw_offline_tile(draw, rect, label)


def compose_grid_frame(
    frames: list[bytes | None],
    labels: list[str],
    width: int,
    height: int,
    *,
    fit: str = "contain",
    quality: int = 72,
    exact_sizes: Sequence[tuple[int, int] | None] | None = None,
    budget: MediaBudgetManager | None = None,
) -> bytes:
    """Composite up to 4 camera frames into one 16px-aligned 2x2 Baseline 4:2:0 JPEG."""
    out_w = align16(width)
    out_h = align16(height)
    fit_mode = normalize_fit_mode(fit)

    canvas = Image.new("RGB", (out_w, out_h), GRID_BG_RGB)
    draw = ImageDraw.Draw(canvas)

    cell_w, cell_h = compute_grid_cell_size(out_w, out_h)
    margin_x = max(0, (out_w - (cell_w * 2 + GRID_GUTTER_PX)) // 2)
    margin_y = max(0, (out_h - (cell_h * 2 + GRID_GUTTER_PX)) // 2)
    offsets = (
        (margin_x, margin_y),
        (margin_x + cell_w + GRID_GUTTER_PX, margin_y),
        (margin_x, margin_y + cell_h + GRID_GUTTER_PX),
        (margin_x + cell_w + GRID_GUTTER_PX, margin_y + cell_h + GRID_GUTTER_PX),
    )

    out = io.BytesIO()
    gate = budget.acquire_pillow_sync() if budget is not None else contextlib.nullcontext()
    with gate:
        for idx in range(_GRID_QUADRANTS):
            qx, qy = offsets[idx]
            raw = frames[idx] if idx < len(frames) else None
            has_label_slot = idx < len(labels)
            label = labels[idx] if has_label_slot else ""
            exact_size = (
                exact_sizes[idx]
                if (exact_sizes is not None and idx < len(exact_sizes))
                else None
            )
            _paste_grid_quadrant(
                canvas,
                draw,
                (raw, label, has_label_slot, exact_size),
                (qx, qy, cell_w, cell_h),
                fit_mode,
            )

        canvas.save(
            out,
            format="JPEG",
            quality=max(_MIN_JPEG_QUALITY, min(_MAX_JPEG_QUALITY, int(quality))),
            optimize=False,
            progressive=False,
            subsampling=_SUBSAMPLING_420,
        )
    return out.getvalue()


def _build_video_filtergraph(
    target_w: int,
    target_h: int,
    target_fps: int,
    fit_mode: str,
    rot_deg: int,
) -> str:
    """Build FFmpeg video filtergraph dropping FPS before transpose/scale."""
    vf_parts: list[str] = [f"fps={target_fps}"]
    if rot_deg == _ROT_90:
        vf_parts.append("transpose=1")
    elif rot_deg == _ROT_180:
        vf_parts.append("hflip,vflip")
    elif rot_deg == _ROT_270:
        vf_parts.append("transpose=2")
    if fit_mode == "fill":
        vf_parts.append(
            f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
            f"crop={target_w}:{target_h}"
        )
    else:
        vf_parts.append(
            f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease:"
            "force_divisible_by=16"
        )
    return ",".join(vf_parts)


def build_ffmpeg_video_cmd(
    ffmpeg_bin: str,
    stream_url: str,
    width: int,
    height: int,
    fps: int,
    *,
    fit: str = "contain",
    rot: int = 0,
    threads: int | None = None,
) -> list[str]:
    """Build low-latency FFmpeg command producing 16px-aligned Baseline 4:2:0 MJPEG on stdout."""
    target_w = align16(width)
    target_h = align16(height)
    target_fps = normalize_fps(fps)
    fit_mode = normalize_fit_mode(fit)
    rot_deg = normalize_rotation(rot)

    clean_url = (stream_url or "").strip()
    if not is_allowed_stream_url(clean_url):
        raise ValueError(f"Unsupported camera stream URL scheme: {clean_url[:16]!r}")

    eff_threads = (
        max(1, min(_MAX_FFMPEG_THREADS, int(threads)))
        if threads is not None
        else (1 if max(target_w, target_h) <= _SMALL_STREAM_MAX_EDGE else 2)
    )
    vf_chain = _build_video_filtergraph(target_w, target_h, target_fps, fit_mode, rot_deg)
    q_val = 6 if (target_w * target_h > _LARGE_FRAME_PIXELS) else 5
    cmd = [
        ffmpeg_bin,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        FFMPEG_PROTOCOL_WHITELIST,
    ]
    if clean_url.lower().startswith(("rtsp://", "rtsps://")):
        cmd.extend(["-rtsp_transport", "tcp", "-timeout", "5000000"])
    else:
        cmd.extend(["-rw_timeout", "5000000"])
    cmd.extend(
        [
            "-fflags",
            "+nobuffer+discardcorrupt",
            "-flags",
            "low_delay",
            "-flags2",
            "+fast",
            "-analyzeduration",
            "250000",
            "-probesize",
            "200000",
            "-threads",
            str(eff_threads),
            "-i",
            clean_url,
            "-an",
            "-sn",
            "-dn",
            "-threads",
            str(eff_threads),
            "-filter_threads",
            "1",
            "-vf",
            vf_chain,
            "-sws_flags",
            "fast_bilinear",
            "-pix_fmt",
            "yuvj420p",
            "-c:v",
            "mjpeg",
            "-q:v",
            str(q_val),
            "-flush_packets",
            "1",
            "-f",
            "mpjpeg",
            "pipe:1",
        ]
    )
    return cmd


def _parse_content_length(header_bytes: bytes) -> int | None:
    for raw_line in header_bytes.split(b"\r\n"):
        if b":" not in raw_line:
            continue
        key, val = raw_line.split(b":", 1)
        if key.strip().lower() == b"content-length":
            val_str = val.strip().decode("ascii", errors="ignore")
            if val_str.isdigit():
                return int(val_str)
    return None


class MjpegStreamParser:
    """Incremental parser extracting JPEG frames from `multipart/x-mixed-replace` or SOI/EOI streams."""

    def __init__(self, max_frame_bytes: int = MAX_SINGLE_FRAME_BYTES) -> None:
        """Initialize an empty MJPEG parser buffer."""
        self._buf = bytearray()
        self._max_frame_bytes = max_frame_bytes

    def feed(self, chunk: bytes) -> list[bytes]:
        """Consume `chunk` and return all complete JPEG frames extracted so far."""
        if not chunk:
            return []
        self._buf.extend(chunk)
        frames: list[bytes] = []

        while True:
            header_end = self._buf.find(b"\r\n\r\n")
            soi = self._buf.find(b"\xff\xd8")

            if header_end != -1 and (soi == -1 or header_end < soi):
                header_bytes = bytes(self._buf[:header_end])
                content_len = _parse_content_length(header_bytes)
                body_start = header_end + _HEADER_DELIM_LEN
                if content_len is not None and 0 < content_len <= self._max_frame_bytes:
                    if len(self._buf) < body_start + content_len:
                        break
                    frame = bytes(self._buf[body_start : body_start + content_len])
                    del self._buf[: body_start + content_len]
                    if frame.startswith(b"\xff\xd8"):
                        frames.append(frame)
                    continue
                del self._buf[:body_start]
                continue

            if soi == -1:
                if len(self._buf) > _MAX_IDLE_BUFFER_BYTES:
                    del self._buf[:-_TAIL_KEEP_BYTES]
                break

            if soi > 0:
                del self._buf[:soi]

            eoi = self._buf.find(b"\xff\xd9", _EOI_MARKER_LEN)
            search_limit = eoi if eoi != -1 else len(self._buf)
            b_pos = self._buf.find(b"\r\n--", _EOI_MARKER_LEN, search_limit)
            if b_pos != -1:
                h_end = self._buf.find(b"\r\n\r\n", b_pos + 4, search_limit)
                if h_end != -1:
                    line_start = self._buf.rfind(b"\r\n--", _EOI_MARKER_LEN, h_end)
                    hdr_slice = self._buf[line_start:h_end].lower()
                    if b"content-type:" in hdr_slice or b"content-length:" in hdr_slice:
                        del self._buf[: line_start + 2]
                        continue
            if eoi == -1:
                if len(self._buf) > self._max_frame_bytes:
                    self._buf.clear()
                break
            frame = bytes(self._buf[: eoi + _EOI_MARKER_LEN])
            del self._buf[: eoi + _EOI_MARKER_LEN]
            frames.append(frame)

        return frames


class LoopbackMjpegTransport:
    """Minimal transport capture adapter for HA's `camera.async_get_mjpeg_stream` push model."""

    def __init__(self, queue: asyncio.Queue[bytes | None]) -> None:
        """Initialize loopback queue writer."""
        self._queue = queue
        self._closing = False

    def write(self, data: bytes) -> None:
        """Push non-empty MJPEG bytes into the bounded queue, dropping oldest on overflow."""
        if not self._closing and data:
            payload = bytes(data)
            if self._queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    self._queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                self._queue.put_nowait(payload)

    def is_closing(self) -> bool:
        """Return True once the loopback stream has closed."""
        return self._closing

    def close(self) -> None:
        """Mark transport closed and enqueue EOF sentinel."""
        if not self._closing:
            self._closing = True
            if self._queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    self._queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                self._queue.put_nowait(None)


class LoopbackMjpegRequest:
    """Minimal request stub accepted by Home Assistant camera MJPEG handlers."""

    def __init__(self, transport: LoopbackMjpegTransport) -> None:
        """Bind loopback transport to HTTP GET request fields."""
        self.transport = transport
        self.headers: dict[str, str] = {}
        self.query: dict[str, str] = {}
        self.method = "GET"
        self.version = (1, 1)


@dataclass(eq=False)
class CameraSubscriber:
    """One active video consumer attached to a shared `CameraIngest`."""

    width: int
    height: int
    fps: int
    fit: str
    rot: int
    circular_mask: bool
    roi: CameraRoi = DEFAULT_CAMERA_ROI

    @property
    def zoom_tier(self) -> int:
        """Return discrete upstream decode tier (`1`, `2`, or `4`) demanded by `self.roi`."""
        return quantize_zoom_tier(self.roi)

    @property
    def ingest_dims(self) -> tuple[int, int]:
        """Return 16px-aligned upstream ingest `(width, height)` for this subscriber's zoom tier."""
        tier = self.zoom_tier
        if tier <= 1:
            return (self.width, self.height)
        return (
            align16(min(_MAX_ROI_INGEST_W, self.width * tier), maximum=_MAX_ROI_INGEST_W),
            align16(min(_MAX_ROI_INGEST_H, self.height * tier), maximum=_MAX_ROI_INGEST_H),
        )


@dataclass
class CameraIngest:
    """Single upstream camera ingest (RTSP FFmpeg -> Native MJPEG -> Snapshot) fanning out to N subscribers."""

    entity_id: str
    subscribers: set[CameraSubscriber] = field(default_factory=set)
    stream_w: int = 480
    stream_h: int = 320
    stream_fps: int = 10
    stream_fit: str = "contain"
    stream_rot: int = 0
    stream_is_baseline_420: bool = True
    source_tier: str = ""
    active_profile: tuple[int, int, int, str, int] | None = None
    cached_stream_url: str | None = None
    cached_stream_url_ts: float = 0.0
    latest_frame: bytes | None = None
    latest_frame_ts: float = 0.0
    latest_seq: int = 0
    live_seq: int = 0
    latest_error: Exception | None = None
    next_frame_event: asyncio.Event = field(default_factory=asyncio.Event)
    restart_event: asyncio.Event = field(default_factory=asyncio.Event)
    _task: asyncio.Task[Any] | None = None
    idle_task: asyncio.Task[None] | None = None
    prime_tasks: set[asyncio.Task[None]] = field(default_factory=set)
    idle_since: float = 0.0
    proc: asyncio.subprocess.Process | None = None
    sem_acquired: bool = False
    closed: bool = False

    def publish(
        self,
        frame: bytes,
        profile: tuple[int, int, str, int],
        *,
        is_baseline_420: bool = True,
        is_primer: bool = False,
    ) -> None:
        """Store `frame` as the latest warm frame and wake every waiting subscriber."""
        width, height, fit, rot = profile
        self.latest_frame = frame
        self.latest_frame_ts = time.monotonic()
        self.latest_seq += 1
        if not is_primer:
            self.live_seq += 1
        self.latest_error = None
        self.stream_w, self.stream_h, self.stream_fit, self.stream_rot = width, height, fit, rot
        self.stream_is_baseline_420 = is_baseline_420
        prev = self.next_frame_event
        self.next_frame_event = asyncio.Event()
        prev.set()

    def publish_error(self, err: Exception) -> None:
        """Record an ingest error and wake waiters so callers can react promptly."""
        self.latest_error = err
        prev = self.next_frame_event
        self.next_frame_event = asyncio.Event()
        prev.set()

    def desired_profile(self) -> tuple[int, int, int, str, int]:
        """Compute highest active subscriber quantized `(w, h, fps, fit, rot)` for the shared ingest."""
        if not self.subscribers:
            return self.stream_w, self.stream_h, self.stream_fps, self.stream_fit, self.stream_rot
        max_w = max(s.ingest_dims[0] for s in self.subscribers)
        max_h = max(s.ingest_dims[1] for s in self.subscribers)
        max_fps = max(s.fps for s in self.subscribers)
        any_zoomed = any(s.roi != DEFAULT_CAMERA_ROI for s in self.subscribers)
        fits = {s.fit for s in self.subscribers}
        rots = {s.rot for s in self.subscribers}
        return (
            max_w,
            max_h,
            max_fps,
            "contain" if any_zoomed else (next(iter(fits)) if len(fits) == 1 else "contain"),
            next(iter(rots)) if len(rots) == 1 else 0,
        )
