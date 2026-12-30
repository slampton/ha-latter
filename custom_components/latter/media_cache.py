"""Site-scoped LRU image caches, unified `MediaBudgetManager`, and Baseline-JPEG transcoder."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterator
import contextlib
import io
import threading
import time
from typing import Any, Final, Literal

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

MAX_ART_CACHE_ENTRIES: Final = 24
MAX_THUMB_CACHE_ENTRIES: Final = 128
THUMB_CACHE_MAX_DIM: Final = 240
MAX_UPSTREAM_IMAGE_BYTES: Final = 8 * 1024 * 1024
MAX_IMAGE_SIDE: Final = 8192
MAX_IMAGE_PIXELS: Final = 25_000_000
MAX_MULTIPART_PARTS: Final = 16
MAX_MULTIPART_TEXT_BYTES: Final = 1024

DEFAULT_MAX_VIDEO_SLOTS: Final = 4
DEFAULT_MAX_AUDIO_SLOTS: Final = 4
DEFAULT_MAX_GRID_SLOTS: Final = 2
DEFAULT_MAX_IMAGE_SLOTS: Final = 2
DEFAULT_MAX_TOTAL_ASYNC_SLOTS: Final = 6
DEFAULT_MAX_PILLOW_THREADS: Final = 2

_MAX_MASK_CACHE_ENTRIES: Final = 16
_EXIF_ORIENTATION_TAG: Final = 0x0112

type ImageCacheKey = tuple[str, int, int, bool, float]
type MediaBudgetKind = Literal["video", "audio", "grid", "image"]


class MediaBudgetManager:
    """Unified Pi 4 / HA Green concurrency budget across video, audio, grid, and Pillow transcodes."""

    def __init__(
        self,
        *,
        max_video: int = DEFAULT_MAX_VIDEO_SLOTS,
        max_audio: int = DEFAULT_MAX_AUDIO_SLOTS,
        max_grid: int = DEFAULT_MAX_GRID_SLOTS,
        max_image: int = DEFAULT_MAX_IMAGE_SLOTS,
        max_total_async: int | None = None,
        max_pillow_threads: int = DEFAULT_MAX_PILLOW_THREADS,
    ) -> None:
        """Initialize per-class and global concurrency budgets."""
        self._caps: dict[MediaBudgetKind, int] = {
            "video": max(1, int(max_video)),
            "audio": max(1, int(max_audio)),
            "grid": max(1, int(max_grid)),
            "image": max(1, int(max_image)),
        }
        ceiling_floor = max(self._caps.values())
        self._max_total_async = max(
            ceiling_floor,
            int(max_total_async) if max_total_async is not None else DEFAULT_MAX_TOTAL_ASYNC_SLOTS,
        )
        self._max_pillow_threads = max(1, int(max_pillow_threads))
        self._kind_sems: dict[MediaBudgetKind, asyncio.Semaphore] = {
            k: asyncio.Semaphore(v) for k, v in self._caps.items()
        }
        self._global_sem = asyncio.Semaphore(self._max_total_async)
        self._pillow_sem = threading.BoundedSemaphore(self._max_pillow_threads)
        self._active: dict[MediaBudgetKind, int] = {
            "video": 0,
            "audio": 0,
            "grid": 0,
            "image": 0,
        }
        self._pillow_active = 0
        self._pillow_lock = threading.Lock()

    @property
    def max_total_async(self) -> int:
        """Return the global concurrent async transcode ceiling."""
        return self._max_total_async

    @property
    def max_pillow_threads(self) -> int:
        """Return the global concurrent Pillow executor thread ceiling."""
        return self._max_pillow_threads

    def capacity_for(self, kind: MediaBudgetKind) -> int:
        """Return the configured per-class concurrency ceiling for `kind`."""
        return self._caps[kind]

    def is_exhausted(self, kind: MediaBudgetKind) -> bool:
        """Return True when either `kind`'s per-class cap or the global async ceiling is full."""
        return self._kind_sems[kind].locked() or self._global_sem.locked()

    async def async_acquire(
        self, kind: MediaBudgetKind, *, timeout_s: float | None = None
    ) -> bool:
        """Acquire one per-kind and one global async media slot (returning False on timeout)."""
        kind_sem = self._kind_sems[kind]
        deadline = (time.monotonic() + float(timeout_s)) if timeout_s is not None else None
        try:
            if deadline is None:
                await kind_sem.acquire()
            else:
                await asyncio.wait_for(
                    kind_sem.acquire(), timeout=max(0.0, deadline - time.monotonic())
                )
        except TimeoutError:
            return False

        try:
            if deadline is None:
                await self._global_sem.acquire()
            else:
                remaining = max(0.0, deadline - time.monotonic())
                await asyncio.wait_for(self._global_sem.acquire(), timeout=remaining)
        except TimeoutError:
            kind_sem.release()
            return False
        except BaseException:
            kind_sem.release()
            raise

        self._active[kind] += 1
        return True

    def release(self, kind: MediaBudgetKind) -> None:
        """Release one previously acquired per-kind + global async media slot."""
        if self._active[kind] > 0:
            self._active[kind] -= 1
        self._global_sem.release()
        self._kind_sems[kind].release()

    @contextlib.asynccontextmanager
    async def acquire_async(
        self, kind: MediaBudgetKind, *, timeout_s: float | None = None
    ) -> AsyncIterator[None]:
        """Async context manager guarding one media slot of `kind` under the shared Site budget."""
        acquired = await self.async_acquire(kind, timeout_s=timeout_s)
        if not acquired:
            raise TimeoutError(f"Media budget exhausted for {kind}")
        try:
            yield
        finally:
            self.release(kind)

    @contextlib.contextmanager
    def acquire_pillow_sync(self) -> Iterator[None]:
        """Synchronous context manager guarding concurrent Pillow CPU/memory work in executor threads."""
        self._pillow_sem.acquire()
        with self._pillow_lock:
            self._pillow_active += 1
        try:
            yield
        finally:
            with self._pillow_lock:
                self._pillow_active = max(0, self._pillow_active - 1)
            self._pillow_sem.release()

    def snapshot(self) -> dict[str, Any]:
        """Return a Diagnostics-friendly summary of active slots and configured ceilings."""
        with self._pillow_lock:
            pillow_active = self._pillow_active
        return {
            "active": dict(self._active),
            "caps": dict(self._caps),
            "total_async_active": sum(self._active.values()),
            "total_async_cap": self._max_total_async,
            "pillow_threads_active": pillow_active,
            "pillow_threads_cap": self._max_pillow_threads,
        }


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


class ImageCacheStore:
    """Thread-safe, Site-scoped LRU caches for artwork, thumbnails, and circular masks."""

    def __init__(self) -> None:
        """Initialize empty Site-scoped LRU image caches."""
        self.lock = threading.Lock()
        self.artwork: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
        self.thumbs: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
        self.circular_masks: OrderedDict[tuple[int, int], tuple[Image.Image, Image.Image]] = (
            OrderedDict()
        )

    def clear(self) -> None:
        """Clear all artwork, thumbnail, and circular-mask caches under `self.lock`."""
        with self.lock:
            self.artwork.clear()
            self.thumbs.clear()
            self.circular_masks.clear()

    def cache_for_dims(
        self, width: int, height: int
    ) -> tuple[OrderedDict[ImageCacheKey, bytes], int]:
        """Select the 128-entry thumbnail cache (`<= 240 px`) or 24-entry full-size art cache."""
        if max(int(width), int(height)) <= THUMB_CACHE_MAX_DIM:
            return self.thumbs, MAX_THUMB_CACHE_ENTRIES
        return self.artwork, MAX_ART_CACHE_ENTRIES

    def get(
        self,
        bucket: OrderedDict[ImageCacheKey, bytes],
        key: ImageCacheKey,
    ) -> bytes | None:
        """Thread-safely look up and touch `key` in `bucket`."""
        with self.lock:
            val = bucket.get(key)
            if val is not None:
                bucket.move_to_end(key)
            return val

    def put(
        self,
        bucket: OrderedDict[ImageCacheKey, bytes],
        key: ImageCacheKey,
        value: bytes,
        limit: int,
    ) -> None:
        """Thread-safely insert `value` under `key` in `bucket`, evicting oldest items past `limit`."""
        with self.lock:
            bucket[key] = value
            bucket.move_to_end(key)
            while len(bucket) > limit:
                bucket.popitem(last=False)

    def evict_wallpaper(self, source_id: str) -> None:
        """Thread-safely evict all cached full-size and thumbnail entries for a deleted or recropped photo."""
        prefix = f"wp:{source_id}"
        with self.lock:
            for cache in (self.artwork, self.thumbs):
                stale_keys = [
                    k for k in cache if k[0] == prefix or k[0].startswith(f"{prefix}:")
                ]
                for k in stale_keys:
                    cache.pop(k, None)

    def get_circular_mask_surfaces(
        self, width: int, height: int
    ) -> tuple[Image.Image, Image.Image]:
        """Return thread-safe cached `(mask_L, black_bg_RGB)` PIL surfaces for `(width, height)`."""
        key = (width, height)
        with self.lock:
            cached = self.circular_masks.get(key)
            if cached is not None:
                self.circular_masks.move_to_end(key)
                return cached
        mask = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, width - 1, height - 1), fill=255)
        black_bg = Image.new("RGB", (width, height), (0, 0, 0))
        with self.lock:
            self.circular_masks[key] = (mask, black_bg)
            self.circular_masks.move_to_end(key)
            while len(self.circular_masks) > _MAX_MASK_CACHE_ENTRIES:
                self.circular_masks.popitem(last=False)
        return mask, black_bg


def build_circular_mask_surfaces(
    width: int, height: int, *, image_cache: ImageCacheStore | None = None
) -> tuple[Image.Image, Image.Image]:
    """Return `(mask_L, black_bg_RGB)` from `image_cache` if supplied, else construct fresh surfaces."""
    if image_cache is not None:
        return image_cache.get_circular_mask_surfaces(width, height)
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, width - 1, height - 1), fill=255)
    black_bg = Image.new("RGB", (width, height), (0, 0, 0))
    return mask, black_bg


def transcode_to_baseline_jpeg(
    raw_bytes: bytes,
    width: int,
    height: int,
    circular_mask: bool = False,
    darken: float = 1.0,
    *,
    budget: MediaBudgetManager | None = None,
    image_cache: ImageCacheStore | None = None,
) -> bytes:
    """Decode any image format, resize to `(width, height)`, and encode non-progressive Baseline JPEG."""
    gate = budget.acquire_pillow_sync() if budget is not None else contextlib.nullcontext()
    with gate, Image.open(io.BytesIO(raw_bytes)) as img:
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
            mask, black_bg = build_circular_mask_surfaces(
                width, height, image_cache=image_cache
            )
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
