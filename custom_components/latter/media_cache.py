"""Site-scoped LRU image caches, unified `MediaBudgetManager`, and Baseline-JPEG transcoder."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable, Iterator
import contextlib
import io
import os
from pathlib import Path
import re
import secrets
import threading
from typing import Any, Final, Literal

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

MAX_ART_CACHE_ENTRIES: Final = 24
MAX_WALLPAPER_CACHE_ENTRIES: Final = 32
MAX_WALLPAPER_DISK_RENDERS: Final = 256
MAX_THUMB_CACHE_ENTRIES: Final = 128
THUMB_CACHE_MAX_DIM: Final = 240
MAX_UPSTREAM_IMAGE_BYTES: Final = 8 * 1024 * 1024
MAX_IMAGE_SIDE: Final = 8192
MAX_IMAGE_PIXELS: Final = 25_000_000
MAX_MULTIPART_PARTS: Final = 16
MAX_MULTIPART_TEXT_BYTES: Final = 1024

DEFAULT_MAX_VIDEO_SLOTS: Final = 6
DEFAULT_MAX_AUDIO_SLOTS: Final = 4
DEFAULT_MAX_GRID_SLOTS: Final = 2
DEFAULT_MAX_IMAGE_SLOTS: Final = 2
DEFAULT_MAX_PILLOW_THREADS: Final = 2

_MAX_MASK_CACHE_ENTRIES: Final = 16
_EXIF_ORIENTATION_TAG: Final = 0x0112
_PHOTO_SLUG_RE: Final = re.compile(r"^[a-z0-9_]{4,48}$")
_CROP_TAG_RE: Final = re.compile(r"^[a-z0-9]{0,16}$")
_DISK_RENDER_RE: Final = re.compile(
    r"^([a-z0-9_]{4,48})__([a-z0-9]{0,16})__(\d{2,4})x(\d{2,4})_([01])_(\d{4})\.jpg$"
)

type ImageCacheKey = tuple[str, int, int, bool, float]
type MediaBudgetKind = Literal["video", "audio", "grid", "image"]


class MediaBudgetManager:
    """Disjoint Pi 4 / HA Green concurrency budgets across video, audio, grid, and Pillow transcodes."""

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
        """Initialize disjoint per-resource semaphores so stream leases never starve transcodes."""
        self._caps: dict[MediaBudgetKind, int] = {
            "video": max(1, int(max_video)),
            "audio": max(1, int(max_audio)),
            "grid": max(1, int(max_grid)),
            "image": max(1, int(max_image)),
        }
        sum_caps = sum(self._caps.values())
        self._max_total_async = (
            max(max(self._caps.values()), int(max_total_async))
            if max_total_async is not None
            else sum_caps
        )
        self._max_pillow_threads = max(1, int(max_pillow_threads))
        self._kind_sems: dict[MediaBudgetKind, asyncio.Semaphore] = {
            k: asyncio.Semaphore(v) for k, v in self._caps.items()
        }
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
        """Return the aggregate async slot capacity across disjoint resource classes."""
        return self._max_total_async

    @property
    def max_pillow_threads(self) -> int:
        """Return the concurrent Pillow executor thread ceiling."""
        return self._max_pillow_threads

    def capacity_for(self, kind: MediaBudgetKind) -> int:
        """Return the configured per-class concurrency ceiling for `kind`."""
        return self._caps[kind]

    def is_exhausted(self, kind: MediaBudgetKind) -> bool:
        """Return True when `kind`'s dedicated resource semaphore is saturated."""
        return self._kind_sems[kind].locked()

    async def async_acquire(
        self, kind: MediaBudgetKind, *, timeout_s: float | None = None
    ) -> bool:
        """Acquire one disjoint slot for `kind` (returning False on timeout)."""
        kind_sem = self._kind_sems[kind]
        try:
            if timeout_s is None:
                await kind_sem.acquire()
            else:
                await asyncio.wait_for(kind_sem.acquire(), timeout=max(0.0, float(timeout_s)))
        except TimeoutError:
            return False

        self._active[kind] += 1
        return True

    def release(self, kind: MediaBudgetKind) -> None:
        """Release one previously acquired disjoint media slot of `kind`."""
        if self._active[kind] > 0:
            self._active[kind] -= 1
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


def _encode_disk_render_filename(key: ImageCacheKey) -> str | None:
    """Encode a full-size `wp:photo:...` cache key into a safe reversible filename."""
    tag, width, height, is_circle, darken = key
    if not tag.startswith("wp:photo:"):
        return None
    rest = tag[len("wp:photo:") :]
    slug, _sep, crop_tag = rest.partition(":")
    if not _PHOTO_SLUG_RE.match(slug) or not _CROP_TAG_RE.match(crop_tag):
        return None
    dk_milli = max(0, min(9999, round(float(darken) * 1000.0)))
    return (
        f"{slug}__{crop_tag}__{int(width)}x{int(height)}_"
        f"{1 if is_circle else 0}_{dk_milli:04d}.jpg"
    )


def _decode_disk_render_filename(filename: str) -> ImageCacheKey | None:
    """Decode a `<renders_dir>/<name>.jpg` filename back into its `ImageCacheKey`."""
    m = _DISK_RENDER_RE.match(filename)
    if m is None:
        return None
    slug, crop_tag, w_s, h_s, circ_s, dk_s = m.groups()
    tag = f"wp:photo:{slug}:{crop_tag}" if crop_tag else f"wp:photo:{slug}"
    return (tag, int(w_s), int(h_s), circ_s == "1", int(dk_s) / 1000.0)


def _run_off_event_loop(fn: Callable[[], None]) -> None:
    """Execute `fn` in the default executor if on an event loop, else synchronously."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        fn()
    else:
        loop.run_in_executor(None, fn)


def _prune_disk_renders_locked(renders_dir: Path, max_files: int) -> list[tuple[int, Path]]:
    """Sweep stale `.tmp` files, prune `.jpg` renders past `max_files`, and return `(mtime_ns, path)`."""
    if not renders_dir.is_dir():
        return []
    entries: list[tuple[int, Path]] = []
    for entry in renders_dir.iterdir():
        if not entry.is_file():
            continue
        if entry.name.startswith(".") and entry.name.endswith(".tmp"):
            with contextlib.suppress(OSError):
                entry.unlink(missing_ok=True)
            continue
        if entry.suffix.lower() == ".jpg":
            with contextlib.suppress(OSError):
                entries.append((entry.stat().st_mtime_ns, entry))
    entries.sort(key=lambda item: item[0])
    overflow = len(entries) - max(0, int(max_files))
    if overflow > 0:
        for _mtime, stale_path in entries[:overflow]:
            with contextlib.suppress(OSError):
                stale_path.unlink(missing_ok=True)
        entries = entries[overflow:]
    return entries


class ImageCacheStore:
    """Thread-safe, Site-scoped LRU caches splitting volatile album art from disk-backed wallpapers."""

    def __init__(self) -> None:
        """Initialize disjoint Site-scoped LRU image caches + optional wallpaper disk render dir."""
        self.lock = threading.Lock()
        self._disk_io_lock = threading.Lock()
        self._disk_renders_dir: Path | None = None
        self.artwork: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
        self.wallpapers: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
        self.thumbs: OrderedDict[ImageCacheKey, bytes] = OrderedDict()
        self.circular_masks: OrderedDict[tuple[int, int], tuple[Image.Image, Image.Image]] = (
            OrderedDict()
        )

    def bind_disk_renders_dir(
        self,
        renders_dir: Path,
        *,
        max_disk_files: int = MAX_WALLPAPER_DISK_RENDERS,
    ) -> None:
        """Bind `<wallpaper_root>/renders/`, prune stale renders, and pre-warm recent RAM entries (executor)."""
        with self._disk_io_lock:
            self._disk_renders_dir = renders_dir
            entries = _prune_disk_renders_locked(renders_dir, max_disk_files)
            warm_candidates = entries[-MAX_WALLPAPER_CACHE_ENTRIES:]
            warmed: list[tuple[ImageCacheKey, bytes]] = []
            for _mtime, path in warm_candidates:
                decoded_key = _decode_disk_render_filename(path.name)
                if decoded_key is None:
                    continue
                with contextlib.suppress(OSError):
                    data = path.read_bytes()
                    if data:
                        warmed.append((decoded_key, data))
        if warmed:
            with self.lock:
                for key, data in warmed:
                    self.wallpapers.setdefault(key, data)
                while len(self.wallpapers) > MAX_WALLPAPER_CACHE_ENTRIES:
                    self.wallpapers.popitem(last=False)

    def read_disk_render_sync(self, key: ImageCacheKey) -> bytes | None:
        """Read a persisted wallpaper render from `<wallpaper_root>/renders/` (executor)."""
        renders_dir = self._disk_renders_dir
        fname = _encode_disk_render_filename(key) if renders_dir is not None else None
        if renders_dir is None or fname is None:
            return None
        target = renders_dir / fname
        with self._disk_io_lock, contextlib.suppress(OSError):
            if target.is_file():
                data = target.read_bytes()
                if data:
                    with contextlib.suppress(OSError):
                        os.utime(target, None)
                    with self.lock:
                        self.wallpapers[key] = data
                        self.wallpapers.move_to_end(key)
                        while len(self.wallpapers) > MAX_WALLPAPER_CACHE_ENTRIES:
                            self.wallpapers.popitem(last=False)
                    return data
        return None

    def _persist_disk_render_sync(self, renders_dir: Path, fname: str, value: bytes) -> None:
        with self._disk_io_lock, contextlib.suppress(OSError):
            renders_dir.mkdir(parents=True, exist_ok=True)
            tmp_path = renders_dir / f".render_{secrets.token_hex(6)}.tmp"
            try:
                tmp_path.write_bytes(value)
                os.replace(tmp_path, renders_dir / fname)
            finally:
                tmp_path.unlink(missing_ok=True)
            _prune_disk_renders_locked(renders_dir, MAX_WALLPAPER_DISK_RENDERS)

    def _evict_disk_renders_sync(self, renders_dir: Path, source_id: str) -> None:
        if not source_id.startswith("photo:"):
            return
        slug = source_id[len("photo:") :]
        if not _PHOTO_SLUG_RE.match(slug):
            return
        prefix = f"{slug}__"
        with self._disk_io_lock, contextlib.suppress(OSError):
            if not renders_dir.is_dir():
                return
            for entry in renders_dir.iterdir():
                if entry.is_file() and entry.name.startswith(prefix):
                    with contextlib.suppress(OSError):
                        entry.unlink(missing_ok=True)

    def clear(self) -> None:
        """Clear all artwork, wallpaper, thumbnail, and circular-mask RAM caches under `self.lock`."""
        with self.lock:
            self.artwork.clear()
            self.wallpapers.clear()
            self.thumbs.clear()
            self.circular_masks.clear()

    def cache_for_dims(
        self, width: int, height: int
    ) -> tuple[OrderedDict[ImageCacheKey, bytes], int]:
        """Select the 128-entry thumbnail cache (`<= 240 px`) or 32-entry dedicated wallpaper cache."""
        if max(int(width), int(height)) <= THUMB_CACHE_MAX_DIM:
            return self.thumbs, MAX_THUMB_CACHE_ENTRIES
        return self.wallpapers, MAX_WALLPAPER_CACHE_ENTRIES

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
        """Thread-safely insert `value` in `bucket`, persisting full-size photo wallpapers asynchronously."""
        is_wallpapers_bucket = bucket is self.wallpapers
        renders_dir = self._disk_renders_dir
        with self.lock:
            bucket[key] = value
            bucket.move_to_end(key)
            while len(bucket) > limit:
                bucket.popitem(last=False)
        if is_wallpapers_bucket and renders_dir is not None:
            fname = _encode_disk_render_filename(key)
            if fname is not None:
                _run_off_event_loop(
                    lambda: self._persist_disk_render_sync(renders_dir, fname, value)
                )

    def evict_wallpaper(self, source_id: str) -> None:
        """Thread-safely evict all cached RAM and disk renders for a deleted or recropped photo."""
        prefix = f"wp:{source_id}"
        renders_dir = self._disk_renders_dir
        with self.lock:
            for cache in (self.wallpapers, self.artwork, self.thumbs):
                stale_keys = [
                    k for k in cache if k[0] == prefix or k[0].startswith(f"{prefix}:")
                ]
                for k in stale_keys:
                    cache.pop(k, None)
        if renders_dir is not None and source_id.startswith("photo:"):
            _run_off_event_loop(lambda: self._evict_disk_renders_sync(renders_dir, source_id))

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
