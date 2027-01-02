"""Signed wallpaper/screensaver proxy and admin multipart photo upload HTTP views."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import contextlib
from dataclasses import dataclass
from http import HTTPStatus
import io
import logging
import math
import os
from pathlib import Path
import tempfile
from typing import BinaryIO, TypedDict, Unpack

from aiohttp import BodyPartReader, MultipartReader, web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView
from PIL import Image, ImageEnhance, ImageOps

from ..audit_log import get_audit_store
from ..const import (
    API_WALLPAPER_PROXY_PATH,
    API_WALLPAPER_UPLOAD_PATH,
    DAY_NIGHT_SKY_PRESET_ID,
    DEFAULT_ART_SIZE,
    DEFAULT_SITE_ID,
    normalize_device_slug,
)
from ..coordinator import resolve_coordinator
from ..hub_registry import (
    get_latter_system,
    notify_studio_subscribers,
    peek_global_config,
)
from ..media_cache import (
    MAX_MULTIPART_PARTS,
    MAX_MULTIPART_TEXT_BYTES,
    MAX_THUMB_CACHE_ENTRIES,
    THUMB_CACHE_MAX_DIM,
    ImageCacheKey,
    ImageCacheStore,
    MediaBudgetManager,
    build_circular_mask_surfaces,
    exif_transpose_if_needed,
    flatten_image_to_rgb,
    validate_pil_image_dimensions,
)
from ..site_runtime import SiteRuntime, get_site_runtime
from ..studio.state_gates import (
    COMMAND_POLICIES,
    Authorizer,
    TargetNotAllowed,
    resolve_actor_from_ha_user,
)
from ..wallpapers.media_import import resolve_media_path
from ..wallpapers.models import (
    IMAGE_SUFFIXES,
    MAX_ORIGINAL_LONG_EDGE,
    MAX_WALLPAPER_UPLOAD_BYTES,
    crop_and_fit_image,
    get_wallpaper_root,
    parse_photo_source,
    read_photo_bytes,
    render_builtin_preset_image,
)
from ..wallpapers.pools import (
    build_single_wallpaper_catalog_item,
    list_photo_collections,
    rebind_collection_pool_coordinators,
)
from ..wallpapers.store import (
    get_photo_crop,
    save_uploaded_photo_file,
    wallpaper_snapshot_token,
)
from .proxy_views import (
    build_cached_jpeg_response,
    is_private_or_loopback_client,
    parse_dimensions_and_shape,
)

_LOGGER = logging.getLogger(__name__)

_MULTIPART_OVERHEAD_BYTES = 65536
_UPLOAD_CHUNK_BYTES = 65536
_PREVIEW_DEFAULT_DIM = 160
_PREVIEW_MIN_DIM = 32
_ORIG_MIN_EDGE = 64
_ORIG_MAX_EDGE = MAX_ORIGINAL_LONG_EDGE
_WALLPAPER_DARKEN_FACTOR = 0.78


@dataclass(slots=True)
class _InflightTranscode:
    """Ref-counted shared background transcode task avoiding cancellation contagion."""

    task: asyncio.Task[bytes]
    waiters: int = 0


def _consume_unretrieved_exception(task: asyncio.Task[bytes]) -> None:
    if not task.cancelled():
        task.exception()


def _get_wallpaper_transcode_site(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> SiteRuntime:
    return get_site_runtime(hass, site_id)


async def _async_coalesced_transcode(
    hass: HomeAssistant,
    cache_key: ImageCacheKey,
    produce: Callable[[], Awaitable[bytes]],
    *,
    site_id: str = DEFAULT_SITE_ID,
) -> bytes:
    """Coalesce duplicate concurrent transcodes on Site-scoped state with ref-counted cancellation."""
    loop = asyncio.get_running_loop()
    site = _get_wallpaper_transcode_site(hass, site_id)
    inflight = site.inflight_wallpaper_transcodes
    entry = inflight.get(cache_key)
    if entry is None or entry.task.done() or entry.task.get_loop() is not loop:

        async def _run_guarded() -> bytes:
            try:
                async with site.media_budget.acquire_async("image"):
                    return await produce()
            finally:
                if inflight.get(cache_key) is new_entry:
                    inflight.pop(cache_key, None)

        new_entry = _InflightTranscode(task=loop.create_task(_run_guarded()), waiters=0)
        new_entry.task.add_done_callback(_consume_unretrieved_exception)
        inflight[cache_key] = new_entry
        entry = new_entry

    entry.waiters += 1
    try:
        return await asyncio.shield(entry.task)
    finally:
        entry.waiters = max(0, entry.waiters - 1)
        if entry.waiters == 0 and not entry.task.done():
            entry.task.cancel()


class _PhotoTranscodeOpts(TypedDict, total=False):
    """Keyword options for `_transcode_photo_to_baseline_jpeg`."""

    circular_mask: bool
    darken: float
    crop_x: float
    crop_y: float
    crop_zoom: float
    original_aspect: bool
    budget: MediaBudgetManager | None
    image_cache: ImageCacheStore | None


class _PresetRenderOpts(TypedDict, total=False):
    """Keyword options for `_render_preset_to_baseline_jpeg`."""

    circular_mask: bool
    darken: float
    mode: str
    is_night: bool
    budget: MediaBudgetManager | None
    image_cache: ImageCacheStore | None


@dataclass(slots=True)
class _WallpaperTargetSpec:
    """Validated target parameters for `LatterWallpaperProxyView`."""

    wp_source: str
    width: int
    height: int
    is_circle: bool
    mode_raw: str
    site_id: str = DEFAULT_SITE_ID


@dataclass(slots=True)
class _ParsedUploadForm:
    """Parsed fields from a System Photo Library multipart photo upload request."""

    filename: str = "photo.jpg"
    temp_path: Path | None = None
    file_size: int = 0
    crop_x: float = 0.5
    crop_y: float = 0.5
    crop_zoom: float = 1.0
    photo_name: str | None = None
    collection_id: str | None = None
    site_id: str = DEFAULT_SITE_ID


def _apply_photo_jpeg_draft(
    img: Image.Image,
    width: int,
    height: int,
    crop_zoom: float,
    *,
    original_aspect: bool,
) -> None:
    """Request libjpeg DCT downscale (`2x` target) before RGB decode for JPEG inputs."""
    if img.format != "JPEG":
        return
    if original_aspect:
        max_edge = max(
            _ORIG_MIN_EDGE, min(_ORIG_MAX_EDGE, max(int(width), int(height)))
        )
        draft_dim = max_edge * 2
        img.draft("RGB", (draft_dim, draft_dim))
        return
    zoom_scale = max(1.0, float(crop_zoom))
    img.draft(
        "RGB",
        (
            round(int(width) * zoom_scale) * 2,
            round(int(height) * zoom_scale) * 2,
        ),
    )


def _transcode_photo_to_baseline_jpeg(
    raw_bytes: bytes,
    width: int,
    height: int,
    **opts: Unpack[_PhotoTranscodeOpts],
) -> bytes:
    """Decode a library photo, apply non-destructive crop (or preserve original aspect), and encode Baseline JPEG."""
    circular_mask = opts.get("circular_mask", False)
    darken = opts.get("darken", _WALLPAPER_DARKEN_FACTOR)
    crop_x = opts.get("crop_x", 0.5)
    crop_y = opts.get("crop_y", 0.5)
    crop_zoom = opts.get("crop_zoom", 1.0)
    original_aspect = opts.get("original_aspect", False)
    budget = opts.get("budget")
    image_cache = opts.get("image_cache")

    gate = budget.acquire_pillow_sync() if budget is not None else contextlib.nullcontext()
    with gate, Image.open(io.BytesIO(raw_bytes)) as img:
        validate_pil_image_dimensions(img)
        _apply_photo_jpeg_draft(
            img, width, height, crop_zoom, original_aspect=original_aspect
        )
        rgb = flatten_image_to_rgb(img)
        if original_aspect:
            max_edge = max(_ORIG_MIN_EDGE, min(_ORIG_MAX_EDGE, max(int(width), int(height))))
            w, h = rgb.size
            if max(w, h) > max_edge:
                scale = float(max_edge) / float(max(w, h))
                fitted = rgb.resize(
                    (max(1, round(w * scale)), max(1, round(h * scale))),
                    resample=Image.Resampling.LANCZOS,
                )
            else:
                fitted = rgb
        else:
            fitted = crop_and_fit_image(rgb, width, height, crop_x, crop_y, crop_zoom)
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
            quality=88 if original_aspect else 85,
            optimize=True,
            progressive=False,
            subsampling=2,
        )
        return out.getvalue()


def _transcode_media_preview_jpeg(
    file_path: Path,
    width: int,
    height: int,
    *,
    budget: MediaBudgetManager | None = None,
) -> bytes:
    """Read an HA `/media` image (`<= 15 MB`), EXIF-transpose, and encode a thumbnail Baseline JPEG."""
    gate = budget.acquire_pillow_sync() if budget is not None else contextlib.nullcontext()
    with gate:
        size = file_path.stat().st_size
        if size <= 0 or size > MAX_WALLPAPER_UPLOAD_BYTES:
            raise ValueError("Media file exceeds 15 MB preview cap")
        raw_bytes = file_path.read_bytes()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            validate_pil_image_dimensions(img)
            if img.format == "JPEG":
                draft_dim = max(int(width), int(height)) * 2
                img.draft("RGB", (draft_dim, draft_dim))
            rgb = flatten_image_to_rgb(exif_transpose_if_needed(img))
            fitted = ImageOps.fit(
                rgb,
                (width, height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            out = io.BytesIO()
            fitted.save(
                out,
                format="JPEG",
                quality=80,
                optimize=True,
                progressive=False,
                subsampling=2,
            )
            return out.getvalue()


def _resolve_media_preview_file_sync(
    media_dirs: Mapping[str, str] | None,
    media_root: str,
    media_path: str,
) -> tuple[Path, int]:
    """Resolve and validate a `/media` image file off the event loop, returning `(path, mtime_ns)`."""
    resolved = resolve_media_path(media_dirs, media_root, media_path)
    if (
        resolved is None
        or not resolved.is_file()
        or resolved.suffix.lower() not in IMAGE_SUFFIXES
    ):
        raise FileNotFoundError("Media file not found")
    return resolved, resolved.stat().st_mtime_ns


def _read_and_transcode_photo_sync(
    wp_root: Path,
    wp_source: str,
    width: int,
    height: int,
    **opts: Unpack[_PhotoTranscodeOpts],
) -> bytes:
    """Read a library original photo off the event loop and transcode inside the gated executor."""
    raw_bytes = read_photo_bytes(wp_root, wp_source)
    if not raw_bytes:
        raise FileNotFoundError("Wallpaper source unreadable")
    return _transcode_photo_to_baseline_jpeg(raw_bytes, width, height, **opts)


def _render_preset_to_baseline_jpeg(
    preset_id: str,
    width: int,
    height: int,
    **opts: Unpack[_PresetRenderOpts],
) -> bytes:
    """Render a bundled default wallpaper or Day & Night Sky directly to Baseline JPEG."""
    circular_mask = opts.get("circular_mask", False)
    darken = opts.get("darken", _WALLPAPER_DARKEN_FACTOR)
    mode = opts.get("mode", "wallpaper")
    is_night = opts.get("is_night", False)
    budget = opts.get("budget")
    image_cache = opts.get("image_cache")

    gate = budget.acquire_pillow_sync() if budget is not None else contextlib.nullcontext()
    with gate:
        fitted = render_builtin_preset_image(
            preset_id, width, height, mode=mode, is_night=is_night
        )
        eff_darken = (
            1.0
            if preset_id == DAY_NIGHT_SKY_PRESET_ID and mode != "screensaver"
            else darken
        )
        if eff_darken < 1.0:
            fitted = ImageEnhance.Brightness(fitted).enhance(eff_darken)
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


def _validate_media_preview_params(
    hass: HomeAssistant,
    request: web.Request,
    target_device: str,
    media_root: str,
    media_path: str,
) -> tuple[tuple[int, int] | None, web.Response | None]:
    """Validate scope and signature for `/media` import thumbnail requests."""
    if normalize_device_slug(target_device) != "system":
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN, text="Media previews require system scope"
        )
    sys_obj = get_latter_system(hass)
    if sys_obj is None or sys_obj.url_signer is None:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Latter System not initialized"
        )
    width, height, _is_circle, _shape_str = parse_dimensions_and_shape(
        request,
        _PREVIEW_DEFAULT_DIM,
        _PREVIEW_DEFAULT_DIM,
        min_dim=_PREVIEW_MIN_DIM,
        max_dim=THUMB_CACHE_MAX_DIM,
        default_circle=False,
    )
    if not sys_obj.url_signer.verify_resource(
        f"media_preview:{media_root}|{media_path}|{width}|{height}",
        sig=request.query.get("sig"),
    ):
        return None, web.Response(status=HTTPStatus.FORBIDDEN, text="Invalid signature")
    return (width, height), None


async def _async_serve_media_preview(
    hass: HomeAssistant,
    request: web.Request,
    target_device: str,
    media_root: str,
    media_path: str,
) -> web.Response:
    """Serve a signed 160x160 `/media` import thumbnail."""
    dims, err_resp = _validate_media_preview_params(
        hass, request, target_device, media_root, media_path
    )
    if err_resp is not None or dims is None:
        return err_resp or web.Response(status=HTTPStatus.FORBIDDEN)
    width, height = dims

    media_dirs = getattr(hass.config, "media_dirs", None)
    try:
        resolved_path, mtime_ns = await hass.async_add_executor_job(
            _resolve_media_preview_file_sync,
            media_dirs,
            media_root,
            media_path,
        )
    except FileNotFoundError:
        return web.Response(status=HTTPStatus.NOT_FOUND, text="Media file not found")
    except OSError:
        return web.Response(status=HTTPStatus.NOT_FOUND, text="Media file not found")

    m_key: ImageCacheKey = (
        f"media:{media_root}/{media_path}:{mtime_ns}",
        width,
        height,
        False,
        1.0,
    )
    site = get_site_runtime(hass)
    cached_m = site.image_cache.get(site.image_cache.thumbs, m_key)
    if cached_m is not None:
        return build_cached_jpeg_response(request, cached_m, hit=True)

    try:
        jpeg_bytes = await _async_coalesced_transcode(
            hass,
            m_key,
            lambda: hass.async_add_executor_job(
                lambda: _transcode_media_preview_jpeg(
                    resolved_path,
                    width,
                    height,
                    budget=site.media_budget,
                )
            ),
        )
    except FileNotFoundError:
        return web.Response(status=HTTPStatus.NOT_FOUND, text="Media file not found")
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Media preview transcode failed: %s", err)
        return web.Response(
            status=HTTPStatus.UNPROCESSABLE_ENTITY, text="Media preview error"
        )
    site.image_cache.put(
        site.image_cache.thumbs, m_key, jpeg_bytes, MAX_THUMB_CACHE_ENTRIES
    )
    return build_cached_jpeg_response(request, jpeg_bytes, hit=False)


def _resolve_wallpaper_target(
    hass: HomeAssistant,
    request: web.Request,
    target_device: str,
    mode_raw: str,
) -> tuple[_WallpaperTargetSpec | None, web.Response | None]:
    """Validate signature and dimensions for device or system wallpaper requests."""
    coordinator = resolve_coordinator(hass, target_device)
    if coordinator is not None:
        fallback_src = (
            coordinator.visuals.screensaver_photo_source
            if mode_raw == "screensaver"
            else coordinator.visuals.wallpaper_source
        )
        wp_source = str(request.query.get("src") or fallback_src).strip()
        if not wp_source:
            return None, web.Response(
                status=HTTPStatus.NOT_FOUND, text="No wallpaper configured"
            )
        def_w, def_h = coordinator.wallpaper_dimensions
        width, height, is_circle, shape_str = parse_dimensions_and_shape(
            request,
            def_w,
            def_h,
            default_circle=(coordinator.display_shape == "circle"),
        )
        verified = coordinator.transport.verify_resource(
            f"wallpaper:{wp_source}|{width}|{height}|{shape_str}|{mode_raw}",
            sig=request.query.get("sig"),
        )
        site_id = coordinator.site_id
    elif normalize_device_slug(target_device) == "system":
        sys_obj = get_latter_system(hass)
        if sys_obj is None or sys_obj.url_signer is None:
            return None, web.Response(
                status=HTTPStatus.NOT_FOUND, text="Latter System not initialized"
            )
        wp_source = str(request.query.get("src") or "").strip()
        if not wp_source:
            return None, web.Response(
                status=HTTPStatus.NOT_FOUND, text="No wallpaper specified"
            )
        width, height, is_circle, shape_str = parse_dimensions_and_shape(
            request, DEFAULT_ART_SIZE, DEFAULT_ART_SIZE, default_circle=False
        )
        verified = sys_obj.url_signer.verify_resource(
            f"wallpaper:{wp_source}|{width}|{height}|{shape_str}|{mode_raw}",
            sig=request.query.get("sig"),
        )
        site_id = DEFAULT_SITE_ID
    else:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Unknown target device"
        )

    if not verified:
        return None, web.Response(status=HTTPStatus.FORBIDDEN, text="Invalid signature")
    return (
        _WallpaperTargetSpec(wp_source, width, height, is_circle, mode_raw, site_id),
        None,
    )


async def _async_render_wallpaper_source(
    hass: HomeAssistant,
    spec: _WallpaperTargetSpec,
    cache_key: ImageCacheKey,
    darken_factor: float,
    *,
    is_night: bool,
) -> tuple[bytes | None, web.Response | None]:
    """Render a preset or transcode a photo library item into Baseline JPEG."""
    site = get_site_runtime(hass, spec.site_id)
    if spec.wp_source.startswith("preset:"):
        try:
            jpeg_bytes = await _async_coalesced_transcode(
                hass,
                cache_key,
                lambda: hass.async_add_executor_job(
                    lambda: _render_preset_to_baseline_jpeg(
                        spec.wp_source,
                        spec.width,
                        spec.height,
                        circular_mask=(spec.is_circle and spec.mode_raw != "original"),
                        darken=darken_factor,
                        mode=spec.mode_raw,
                        is_night=is_night,
                        budget=site.media_budget,
                        image_cache=site.image_cache,
                    )
                ),
                site_id=spec.site_id,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Wallpaper preset rendering failed: %s", err)
            return None, web.Response(
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
                text="Wallpaper processing error",
            )
        return jpeg_bytes, None

    if parse_photo_source(spec.wp_source) is not None:
        wp_root = get_wallpaper_root(hass)
        crop = get_photo_crop(hass, spec.wp_source, site_id=spec.site_id)
        try:
            jpeg_bytes = await _async_coalesced_transcode(
                hass,
                cache_key,
                lambda: hass.async_add_executor_job(
                    lambda: _read_and_transcode_photo_sync(
                        wp_root,
                        spec.wp_source,
                        spec.width,
                        spec.height,
                        circular_mask=(spec.is_circle and spec.mode_raw != "original"),
                        darken=darken_factor,
                        crop_x=crop.x,
                        crop_y=crop.y,
                        crop_zoom=crop.zoom,
                        original_aspect=(spec.mode_raw == "original"),
                        budget=site.media_budget,
                        image_cache=site.image_cache,
                    )
                ),
                site_id=spec.site_id,
            )
        except FileNotFoundError:
            return None, web.Response(
                status=HTTPStatus.NOT_FOUND, text="Wallpaper source unreadable"
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Wallpaper Pillow processing failed: %s", err)
            return None, web.Response(
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
                text="Wallpaper processing error",
            )
        return jpeg_bytes, None

    return None, web.Response(
        status=HTTPStatus.FORBIDDEN, text="Unsupported wallpaper source"
    )


class LatterWallpaperProxyView(HomeAssistantView):
    """Serves signed Baseline-JPEG wallpapers, Photo Frame screensavers, originals, and `/media` previews."""

    requires_auth = False
    url = API_WALLPAPER_PROXY_PATH
    name = "api:latter:wallpaper_proxy"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the wallpaper proxy view."""
        self.hass = hass

    async def get(self, request: web.Request, target_device: str) -> web.Response:
        """Handle GET /api/latter/wallpaper/{target_device}?w=...&h=...&mode=...&src=..."""
        if (
            normalize_device_slug(target_device) != "system"
            and not is_private_or_loopback_client(request)
        ):
            return web.Response(
                status=HTTPStatus.FORBIDDEN,
                text="Device wallpaper endpoints require local LAN client",
            )
        media_root = str(request.query.get("media_root") or "").strip()
        media_path = str(request.query.get("media_path") or "").strip()
        if media_root or media_path:
            return await _async_serve_media_preview(
                self.hass, request, target_device, media_root, media_path
            )

        mode_raw = str(request.query.get("mode") or "wallpaper").strip().lower()
        if mode_raw not in ("wallpaper", "screensaver", "original"):
            return web.Response(
                status=HTTPStatus.BAD_REQUEST, text="Invalid wallpaper mode"
            )

        spec, err_resp = _resolve_wallpaper_target(
            self.hass, request, target_device, mode_raw
        )
        if err_resp is not None or spec is None:
            return err_resp or web.Response(status=HTTPStatus.NOT_FOUND)

        darken_factor = _WALLPAPER_DARKEN_FACTOR if mode_raw == "wallpaper" else 1.0
        sun_state = self.hass.states.get("sun.sun")
        is_night = bool(sun_state is not None and sun_state.state == "below_horizon")
        cache_tag = f"wp:{spec.wp_source}"
        if mode_raw == "original":
            cache_tag = f"wp:{spec.wp_source}:orig"
        elif parse_photo_source(spec.wp_source) is not None:
            crop_hash = get_photo_crop(
                self.hass, spec.wp_source, site_id=spec.site_id
            ).crop_hash()
            cache_tag = f"wp:{spec.wp_source}:{crop_hash}"
        elif spec.wp_source == DAY_NIGHT_SKY_PRESET_ID and mode_raw == "screensaver":
            cache_tag = f"wp:{spec.wp_source}:{'night' if is_night else 'day'}"

        img_cache = get_site_runtime(self.hass, spec.site_id).image_cache
        cache_bucket, cache_limit = img_cache.cache_for_dims(spec.width, spec.height)
        cache_key = (cache_tag, spec.width, spec.height, spec.is_circle, darken_factor)
        cached_bytes = img_cache.get(cache_bucket, cache_key)
        if cached_bytes is not None:
            return build_cached_jpeg_response(request, cached_bytes, hit=True)

        jpeg_bytes, render_err = await _async_render_wallpaper_source(
            self.hass, spec, cache_key, darken_factor, is_night=is_night
        )
        if render_err is not None or jpeg_bytes is None:
            return render_err or web.Response(status=HTTPStatus.UNPROCESSABLE_ENTITY)

        img_cache.put(cache_bucket, cache_key, jpeg_bytes, cache_limit)
        return build_cached_jpeg_response(request, jpeg_bytes, hit=False)


def _parse_multipart_float(raw: str, default: float) -> float:
    try:
        val = float(raw)
        return val if math.isfinite(val) else default
    except (TypeError, ValueError):
        return default


async def _async_read_bounded_part_text(
    part: BodyPartReader, max_bytes: int = MAX_MULTIPART_TEXT_BYTES
) -> str:
    """Read a multipart text field up to `max_bytes`, rejecting oversize metadata fields."""
    buf = bytearray()
    while True:
        chunk = await part.read_chunk(min(1024, max_bytes + 1))
        if not chunk:
            break
        buf.extend(chunk)
        if len(buf) > max_bytes:
            raise ValueError("Multipart text field exceeds size limit")
    return buf.decode("utf-8", errors="replace").strip()


_MULTIPART_TEXT_FIELD_LIMITS: dict[str, int] = {
    "crop_x": 64,
    "crop_y": 64,
    "crop_zoom": 64,
    "name": 256,
    "collection_id": 128,
    "site_id": 64,
}


def _apply_multipart_text_value(
    form: _ParsedUploadForm, field_name: str, val: str
) -> None:
    """Assign a bounded text multipart field onto `_ParsedUploadForm`."""
    if field_name == "crop_x":
        form.crop_x = _parse_multipart_float(val, 0.5)
    elif field_name == "crop_y":
        form.crop_y = _parse_multipart_float(val, 0.5)
    elif field_name == "crop_zoom":
        form.crop_zoom = _parse_multipart_float(val, 1.0)
    elif field_name == "name":
        form.photo_name = val or None
    elif field_name == "collection_id":
        form.collection_id = val or None
    elif field_name == "site_id" and val:
        form.site_id = val.strip().lower()


def _open_upload_temp_file_sync() -> tuple[Path, BinaryIO]:
    """Create a private temporary file off the event loop for streaming upload chunks."""
    fd, raw_path = tempfile.mkstemp(prefix="latter_upload_", suffix=".tmp")
    try:
        fh = os.fdopen(fd, "wb")
    except Exception:
        with contextlib.suppress(OSError):
            os.close(fd)
        with contextlib.suppress(OSError):
            Path(raw_path).unlink(missing_ok=True)
        raise
    return Path(raw_path), fh


def _close_and_unlink_upload_temp_sync(
    tmp_fh: BinaryIO | None, tmp_path: Path | None
) -> None:
    """Close an open upload temp handle (if any) and unlink `tmp_path`."""
    if tmp_fh is not None:
        with contextlib.suppress(OSError):
            tmp_fh.close()
    if tmp_path is not None:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)


async def _async_stream_upload_file_part(
    hass: HomeAssistant, form: _ParsedUploadForm, part: BodyPartReader
) -> web.Response | None:
    """Stream multipart `file` chunks to a temp file enforcing `MAX_WALLPAPER_UPLOAD_BYTES`."""
    form.filename = str(getattr(part, "filename", None) or form.filename)
    opened_path, opened_fh = await hass.async_add_executor_job(_open_upload_temp_file_sync)
    tmp_path: Path | None = opened_path
    tmp_fh: BinaryIO | None = opened_fh
    total_bytes = 0
    try:
        while True:
            chunk = await part.read_chunk(_UPLOAD_CHUNK_BYTES)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > MAX_WALLPAPER_UPLOAD_BYTES:
                await hass.async_add_executor_job(
                    _close_and_unlink_upload_temp_sync, tmp_fh, tmp_path
                )
                tmp_fh = None
                tmp_path = None
                return web.json_response(
                    {"error": "Wallpaper upload exceeds 15 MB limit"},
                    status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                )
            await hass.async_add_executor_job(opened_fh.write, chunk)
        await hass.async_add_executor_job(opened_fh.close)
        tmp_fh = None
    except BaseException:
        await hass.async_add_executor_job(
            _close_and_unlink_upload_temp_sync, tmp_fh, tmp_path
        )
        raise
    form.temp_path = opened_path
    form.file_size = total_bytes
    return None


async def _async_apply_multipart_field(
    hass: HomeAssistant, form: _ParsedUploadForm, part: BodyPartReader
) -> web.Response | None:
    """Ingest a single multipart field into `form`, rejecting unknown fields or duplicate `file` parts."""
    field_name = str(getattr(part, "name", "") or "")
    max_text_len = _MULTIPART_TEXT_FIELD_LIMITS.get(field_name)
    if max_text_len is not None:
        val = await _async_read_bounded_part_text(part, max_text_len)
        _apply_multipart_text_value(form, field_name, val)
        return None
    if field_name == "file":
        if form.temp_path is not None:
            await part.release()
            return web.json_response(
                {"error": "Duplicate multipart 'file' field"},
                status=HTTPStatus.BAD_REQUEST,
            )
        return await _async_stream_upload_file_part(hass, form, part)
    await part.release()
    return web.json_response(
        {"error": f"Unknown multipart field '{field_name}'"},
        status=HTTPStatus.BAD_REQUEST,
    )


async def _async_parse_upload_multipart(
    hass: HomeAssistant,
    request: web.Request,
) -> tuple[_ParsedUploadForm | None, web.Response | None]:
    """Parse strictly validated System Photo Library multipart fields, streaming file bytes to disk."""
    form = _ParsedUploadForm()
    try:
        reader = await request.multipart()
    except Exception:  # noqa: BLE001
        return None, web.json_response(
            {"error": "Expected multipart/form-data request"},
            status=HTTPStatus.BAD_REQUEST,
        )

    parts_seen = 0
    try:
        while True:
            part = await reader.next()
            if part is None:
                break
            parts_seen += 1
            if parts_seen > MAX_MULTIPART_PARTS:
                return None, web.json_response(
                    {"error": "Too many multipart form fields"},
                    status=HTTPStatus.BAD_REQUEST,
                )
            if isinstance(part, MultipartReader):
                await part.release()
                return None, web.json_response(
                    {"error": "Nested multipart sections are not supported"},
                    status=HTTPStatus.BAD_REQUEST,
                )
            try:
                err_resp = await _async_apply_multipart_field(hass, form, part)
            except ValueError as err:
                return None, web.json_response(
                    {"error": str(err)}, status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                )
            if err_resp is not None:
                return None, err_resp

        if form.temp_path is None or form.file_size <= 0:
            return None, web.json_response(
                {"error": "Multipart 'file' field is missing or empty"},
                status=HTTPStatus.BAD_REQUEST,
            )
        result_form = form
        form = _ParsedUploadForm()
        return result_form, None
    finally:
        if form.temp_path is not None:
            await hass.async_add_executor_job(
                _close_and_unlink_upload_temp_sync, None, form.temp_path
            )


class LatterWallpaperUploadView(HomeAssistantView):
    """Admin-authenticated multipart photo upload endpoint (`POST /api/latter/wallpaper/upload`, `<= 15 MB`)."""

    requires_auth = True
    url = API_WALLPAPER_UPLOAD_PATH
    name = "api:latter:wallpaper_upload"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the multipart photo upload view."""
        self.hass = hass

    async def post(self, request: web.Request) -> web.Response:
        """Handle role-authorized multipart/form-data upload into the System Photo Library (`file` <= 15 MB)."""
        user = request.get("hass_user")
        actor = resolve_actor_from_ha_user(
            user, peek_global_config(self.hass), origin="studio"
        )
        policy = COMMAND_POLICIES["create_photo_collection"]
        authorizer = Authorizer()
        if actor is None:
            get_audit_store(self.hass).record(
                action="wallpaper_upload",
                category="security",
                level="WARNING",
                actor_user_id=str(getattr(user, "id", "") or "").strip() or None,
                actor_role="guest",
                actor_origin="studio",
                target="photos",
                outcome="denied",
                message="Unauthorized photo upload rejected",
            )
            return web.json_response(
                {"error": "Administrator privileges required"},
                status=HTTPStatus.FORBIDDEN,
            )
        try:
            authorizer.authorize_command(actor, policy)
        except TargetNotAllowed as err:
            get_audit_store(self.hass).record(
                action="wallpaper_upload",
                category="security",
                level="WARNING",
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                actor_origin=actor.origin,
                target="photos",
                outcome="denied",
                message=str(err),
            )
            return web.json_response(
                {"error": "Administrator privileges required"},
                status=HTTPStatus.FORBIDDEN,
            )
        if (
            request.content_length is not None
            and request.content_length
            > MAX_WALLPAPER_UPLOAD_BYTES + _MULTIPART_OVERHEAD_BYTES
        ):
            return web.json_response(
                {"error": "Wallpaper upload exceeds 15 MB limit"},
                status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )

        form, err_resp = await _async_parse_upload_multipart(self.hass, request)
        if err_resp is not None or form is None or form.temp_path is None:
            return err_resp or web.json_response(
                {"error": "Multipart 'file' field is missing or empty"},
                status=HTTPStatus.BAD_REQUEST,
            )

        temp_path = form.temp_path
        try:
            authorizer.authorize_command(
                actor, policy, target_site_id=form.site_id
            )
        except TargetNotAllowed as err:
            await self.hass.async_add_executor_job(
                _close_and_unlink_upload_temp_sync, None, temp_path
            )
            get_audit_store(self.hass, form.site_id).record(
                action="wallpaper_upload",
                category="security",
                level="WARNING",
                actor_user_id=actor.user_id,
                actor_role=actor.role,
                actor_origin=actor.origin,
                target="photos",
                outcome="denied",
                message=str(err),
            )
            return web.json_response(
                {"error": "Site scope does not permit photo uploads"},
                status=HTTPStatus.FORBIDDEN,
            )
        site = get_site_runtime(self.hass, form.site_id)
        try:
            async with site.media_budget.acquire_async("image"):
                saved_photo = await self.hass.async_add_executor_job(
                    lambda: save_uploaded_photo_file(
                        self.hass,
                        form.filename,
                        temp_path,
                        crop_x=form.crop_x,
                        crop_y=form.crop_y,
                        crop_zoom=form.crop_zoom,
                        name=form.photo_name,
                        collection_id=form.collection_id,
                    )
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Photo multipart upload failed: %s", err)
            return web.json_response(
                {"error": f"Invalid image upload: {err}"},
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
            )
        finally:
            await self.hass.async_add_executor_job(
                _close_and_unlink_upload_temp_sync, None, temp_path
            )

        source_id = str(saved_photo["id"])
        out_filename = str(saved_photo["filename"])
        sys_obj = get_latter_system(self.hass)
        sys_signer = (
            sys_obj.url_signer.sign_payload_resource
            if sys_obj is not None and sys_obj.url_signer is not None
            else None
        )
        photo_entry = (
            build_single_wallpaper_catalog_item(
                self.hass,
                "system",
                source_id,
                sign_resource=sys_signer,
                display_shape="square",
            )
            or saved_photo
        )
        photo_collections = list_photo_collections(self.hass)

        rebind_collection_pool_coordinators(self.hass)
        notify_studio_subscribers(self.hass)

        return web.json_response(
            {
                "ok": True,
                "id": source_id,
                "photo_id": source_id,
                "filename": out_filename,
                "photo": photo_entry,
                "photo_collections": photo_collections,
                "wallpaper_token": wallpaper_snapshot_token(self.hass),
            }
        )
