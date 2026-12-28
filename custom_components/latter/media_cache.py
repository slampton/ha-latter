"""Thread-safe LRU image caches, circular-mask surfaces, and Baseline-JPEG transcoder."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
import io
import threading
from typing import Any, Final
from weakref import WeakKeyDictionary

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

MAX_ART_CACHE_ENTRIES: Final = 24
MAX_THUMB_CACHE_ENTRIES: Final = 128
THUMB_CACHE_MAX_DIM: Final = 240
MAX_UPSTREAM_IMAGE_BYTES: Final = 8 * 1024 * 1024
MAX_IMAGE_SIDE: Final = 8192
MAX_IMAGE_PIXELS: Final = 25_000_000
MAX_MULTIPART_PARTS: Final = 16
MAX_MULTIPART_TEXT_BYTES: Final = 1024

_MAX_MASK_CACHE_ENTRIES: Final = 16
_EXIF_ORIENTATION_TAG: Final = 0x0112

type ImageCacheKey = tuple[str, int, int, bool, float]

_IMAGE_CACHE_LOCK: Final = threading.Lock()
TRANSCODE_SEMAPHORE: Final = threading.BoundedSemaphore(2)
WALLPAPER_TRANSCODE_SEMAPHORE: Final = threading.BoundedSemaphore(2)
_ASYNC_TRANSCODE_SEMS: WeakKeyDictionary[
    asyncio.AbstractEventLoop, asyncio.Semaphore
] = WeakKeyDictionary()


def get_async_transcode_semaphore() -> asyncio.Semaphore:
    """Return the per-event-loop `asyncio.Semaphore(2)` shared by live camera & artwork transcodes."""
    loop = asyncio.get_running_loop()
    sem = _ASYNC_TRANSCODE_SEMS.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(2)
        _ASYNC_TRANSCODE_SEMS[loop] = sem
    return sem


async def async_transcode_to_baseline_jpeg(
    hass: Any,
    raw_bytes: bytes,
    width: int,
    height: int,
    circular_mask: bool = False,
    darken: float = 1.0,
) -> bytes:
    """Acquire the loop-level transcode semaphore before dispatching Pillow work to the executor."""
    async with get_async_transcode_semaphore():
        out: bytes = await hass.async_add_executor_job(
            transcode_to_baseline_jpeg,
            raw_bytes,
            width,
            height,
            circular_mask,
            darken,
        )
        return out

ARTWORK_LRU_CACHE: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
THUMB_LRU_CACHE: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
_CIRCULAR_MASK_CACHE: OrderedDict[tuple[int, int], tuple[Image.Image, Image.Image]] = (
    OrderedDict()
)


def exif_transpose_if_needed(img: Image.Image) -> Image.Image:
    """Apply EXIF orientation transpose only when orientation tag is present and != 1."""
    try:
        orientation = img.getexif().get(_EXIF_ORIENTATION_TAG, 1)
    except Exception:  # noqa: BLE001
        orientation = 1
    if orientation in (None, 1):
        return img
    return ImageOps.exif_transpose(img)


def flatten_image_to_rgb(img: Image.Image) -> Image.Image:
    """Convert any PIL image (including RGBA/LA/PA/palette transparency) to RGB over black."""
    if img.mode == "RGB":
        return img
    has_alpha = (
        img.mode in ("RGBA", "LA", "PA")
        or (img.mode == "P" and "transparency" in img.info)
        or (img.mode == "RGBa")
    )
    if has_alpha:
        rgba = img if img.mode == "RGBA" else img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (0, 0, 0))
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return img.convert("RGB")


def validate_pil_image_dimensions(img: Image.Image) -> None:
    """Reject oversize or decompression-bomb images (`> 8192 px` side or `> 25 MP`) before decode."""
    w, h = img.size
    if (
        w <= 0
        or h <= 0
        or w > MAX_IMAGE_SIDE
        or h > MAX_IMAGE_SIDE
        or (w * h) > MAX_IMAGE_PIXELS
    ):
        raise ValueError(
            f"Image dimensions {w}x{h} exceed safety ceiling ({MAX_IMAGE_SIDE}px / {MAX_IMAGE_PIXELS} pixels)"
        )


def clear_http_caches() -> None:
    """Clear in-memory LRU caches for artwork, thumbnails, and circular masks under `_IMAGE_CACHE_LOCK`."""
    with _IMAGE_CACHE_LOCK:
        ARTWORK_LRU_CACHE.clear()
        THUMB_LRU_CACHE.clear()
        _CIRCULAR_MASK_CACHE.clear()


def get_circular_mask_surfaces(
    width: int, height: int
) -> tuple[Image.Image, Image.Image]:
    """Return thread-safe cached `(mask_L, black_bg_RGB)` PIL surfaces for `(width, height)`."""
    key = (width, height)
    with _IMAGE_CACHE_LOCK:
        cached = _CIRCULAR_MASK_CACHE.get(key)
        if cached is not None:
            _CIRCULAR_MASK_CACHE.move_to_end(key)
            return cached
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, width - 1, height - 1), fill=255)
    black_bg = Image.new("RGB", (width, height), (0, 0, 0))
    with _IMAGE_CACHE_LOCK:
        _CIRCULAR_MASK_CACHE[key] = (mask, black_bg)
        _CIRCULAR_MASK_CACHE.move_to_end(key)
        while len(_CIRCULAR_MASK_CACHE) > _MAX_MASK_CACHE_ENTRIES:
            _CIRCULAR_MASK_CACHE.popitem(last=False)
    return mask, black_bg


def transcode_to_baseline_jpeg(
    raw_bytes: bytes,
    width: int,
    height: int,
    circular_mask: bool = False,
    darken: float = 1.0,
) -> bytes:
    """Decode any image format, resize to `(width, height)`, and encode non-progressive Baseline JPEG."""
    with TRANSCODE_SEMAPHORE, Image.open(io.BytesIO(raw_bytes)) as img:
        validate_pil_image_dimensions(img)
        if img.format == "JPEG":
            draft_dim = max(int(width), int(height)) * 2
            img.draft("RGB", (draft_dim, draft_dim))
        img_rgb = flatten_image_to_rgb(img)
        fitted = ImageOps.fit(
            img_rgb,
            (width, height),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )
        if darken < 1.0:
            fitted = ImageEnhance.Brightness(fitted).enhance(darken)
        if circular_mask:
            mask, black_bg = get_circular_mask_surfaces(width, height)
            fitted = Image.composite(fitted, black_bg, mask)

        out = io.BytesIO()
        fitted.save(
            out,
            format="JPEG",
            quality=85,
            optimize=True,
            progressive=False,
            subsampling=2,
        )
        return out.getvalue()


def cache_for_dims(
    width: int, height: int
) -> tuple[OrderedDict[ImageCacheKey, bytes], int]:
    """Select the 128-entry thumbnail cache (`<= 240 px`) or 24-entry full-size art cache."""
    if max(int(width), int(height)) <= THUMB_CACHE_MAX_DIM:
        return THUMB_LRU_CACHE, MAX_THUMB_CACHE_ENTRIES
    return ARTWORK_LRU_CACHE, MAX_ART_CACHE_ENTRIES


def cache_get(
    bucket: OrderedDict[ImageCacheKey, bytes],
    key: ImageCacheKey,
) -> bytes | None:
    """Thread-safely look up and touch `key` in `bucket`."""
    with _IMAGE_CACHE_LOCK:
        val = bucket.get(key)
        if val is not None:
            bucket.move_to_end(key)
        return val


def cache_put(
    bucket: OrderedDict[ImageCacheKey, bytes],
    key: ImageCacheKey,
    value: bytes,
    limit: int,
) -> None:
    """Thread-safely insert `value` under `key` in `bucket`, evicting oldest items past `limit`."""
    with _IMAGE_CACHE_LOCK:
        bucket[key] = value
        bucket.move_to_end(key)
        while len(bucket) > limit:
            bucket.popitem(last=False)


def evict_wallpaper_lru_cache(source_id: str) -> None:
    """Thread-safely evict all cached full-size and thumbnail entries for a deleted or recropped photo."""
    prefix = f"wp:{source_id}"
    with _IMAGE_CACHE_LOCK:
        for cache in (ARTWORK_LRU_CACHE, THUMB_LRU_CACHE):
            stale_keys = [
                k for k in cache if k[0] == prefix or k[0].startswith(f"{prefix}:")
            ]
            for k in stale_keys:
                cache.pop(k, None)
