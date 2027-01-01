"""Local-only signed camera snapshot and MJPEG single/grid stream HTTP views."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from http import HTTPStatus
import logging
from typing import Final

from aiohttp import web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView

from ..cameras.stream_hub import (
    async_shutdown_camera_stream_hub,
    get_camera_stream_hub,
)
from ..cameras.transcode import (
    MJPEG_CONTENT_TYPE,
    VALID_ROTATIONS,
    CameraFetchError,
    CameraIngestLimitError,
    CameraTranscodeError,
    align16,
    normalize_fit_mode,
    normalize_fps,
)
from ..const import (
    API_CAMERA_GRID_PATH,
    API_CAMERA_PROXY_PATH,
    API_CAMERA_STREAM_PATH,
    MAX_SCREENSAVER_CAMERA_GRID,
    normalize_device_slug,
)
from ..coordinator import LatterCoordinator, resolve_coordinator
from ..hub_registry import get_latter_system
from ..site_runtime import clear_site_http_caches
from .proxy_views import (
    is_private_or_loopback_client,
    parse_dimensions_and_shape,
    parse_render_params,
)
from .signing import camera_allowlist_hash

_LOGGER = logging.getLogger(__name__)

_MAX_GRID_CAMERAS = MAX_SCREENSAVER_CAMERA_GRID
_STREAM_WRITE_TIMEOUT_S: Final[float] = 10.0
_SYSTEM_PREVIEW_W = 320
_SYSTEM_PREVIEW_H = 180


@dataclass(slots=True)
class _SnapshotTarget:
    """Validated target parameters for `LatterCameraSnapshotView`."""

    cam_entity: str
    width: int
    height: int
    is_circle: bool


def _allowed_camera_entities_for_device(
    coord: LatterCoordinator, *, include_alert_camera: bool = True
) -> set[str]:
    """Return canonical camera allow-list for `coord` (optionally including unexpired alert camera)."""
    allowed = set(coord.prefs.visible_camera_entities)
    if include_alert_camera:
        alert_cam = getattr(
            coord.intercom,
            "active_alert_camera_entity",
            coord.intercom.alert_camera_entity,
        )
        if alert_cam:
            allowed.add(alert_cam)
    return allowed


async def async_shutdown_camera_feeds(hass: HomeAssistant | None = None) -> None:
    """Shut down shared camera video ingests and clear Site HTTP caches on integration unload."""
    if hass is not None:
        await async_shutdown_camera_stream_hub(hass)
        clear_site_http_caches(hass)


def _resolve_device_snapshot_target(
    coordinator: LatterCoordinator,
    request: web.Request,
    *,
    rotate_deg: int = 0,
    fit_mode: str = "contain",
) -> tuple[_SnapshotTarget | None, web.Response | None]:
    """Validate signature (binding rot & fit on single-camera tokens) and camera allow-list."""
    cam_entity = str(
        request.query.get("entity_id") or coordinator.prefs.camera_entity or ""
    ).strip()
    if not cam_entity or not cam_entity.startswith("camera."):
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="No camera entity specified"
        )
    width, height, is_circle, shape_str = parse_render_params(
        request,
        coordinator,
        default_circle=(coordinator.display_shape == "circle"),
    )
    visible_cams = coordinator.prefs.visible_camera_entities
    allowed_cams = _allowed_camera_entities_for_device(coordinator)
    allow_hash = camera_allowlist_hash(visible_cams)
    sig = request.query.get("sig")
    allow_sig_ok = bool(visible_cams) and (
        coordinator.transport.verify_resource(
            f"camera_allow:{allow_hash}|{width}|{height}|{shape_str}|{rotate_deg}|{fit_mode}",
            sig=sig,
        )
        or (
            rotate_deg in (0, 90)
            and fit_mode in ("contain", "fill")
            and coordinator.transport.verify_resource(
                f"camera_allow:{allow_hash}|{width}|{height}|{shape_str}",
                sig=sig,
            )
        )
    )
    single_sig_ok = coordinator.transport.verify_resource(
        f"camera:{cam_entity}|{width}|{height}|{shape_str}|{rotate_deg}|{fit_mode}",
        sig=sig,
    )
    if not (allow_sig_ok or single_sig_ok):
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN, text="Invalid signature"
        )
    if allow_sig_ok and cam_entity not in allowed_cams:
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN, text="Camera entity not in allow-list"
        )
    if not allow_sig_ok and cam_entity not in allowed_cams:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Camera entity not in allow-list"
        )
    return _SnapshotTarget(cam_entity, width, height, is_circle), None


def _resolve_system_snapshot_target(
    hass: HomeAssistant,
    request: web.Request,
    target_device: str,
    *,
    rotate_deg: int = 0,
    fit_mode: str = "contain",
) -> tuple[_SnapshotTarget | None, web.Response | None]:
    """Validate signature (binding rot & fit) and dimensions for a System-scoped snapshot preview."""
    if normalize_device_slug(target_device) != "system":
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Unknown target device"
        )
    sys_obj = get_latter_system(hass)
    if sys_obj is None or sys_obj.url_signer is None:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Latter System not initialized"
        )
    cam_entity = str(request.query.get("entity_id") or "").strip()
    if not cam_entity or not cam_entity.startswith("camera."):
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="No camera entity specified"
        )
    width, height, is_circle, shape_str = parse_dimensions_and_shape(
        request, _SYSTEM_PREVIEW_W, _SYSTEM_PREVIEW_H, default_circle=False
    )
    if not sys_obj.url_signer.verify_resource(
        f"camera:{cam_entity}|{width}|{height}|{shape_str}|{rotate_deg}|{fit_mode}",
        sig=request.query.get("sig"),
    ):
        return None, web.Response(status=HTTPStatus.FORBIDDEN, text="Invalid signature")
    if hass.states.get(cam_entity) is None:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Camera entity not found"
        )
    return _SnapshotTarget(cam_entity, width, height, is_circle), None


def _resolve_snapshot_target(
    hass: HomeAssistant,
    request: web.Request,
    target_device: str,
    *,
    rotate_deg: int = 0,
    fit_mode: str = "contain",
) -> tuple[_SnapshotTarget | None, web.Response | None]:
    """Validate signature and camera allow-list for `LatterCameraSnapshotView`."""
    coordinator = resolve_coordinator(hass, target_device)
    if coordinator is not None:
        return _resolve_device_snapshot_target(
            coordinator,
            request,
            rotate_deg=rotate_deg,
            fit_mode=fit_mode,
        )
    return _resolve_system_snapshot_target(
        hass,
        request,
        target_device,
        rotate_deg=rotate_deg,
        fit_mode=fit_mode,
    )


class LatterCameraSnapshotView(HomeAssistantView):
    """Fetches a live frame from an allow-listed `camera.*` entity and transcodes to Baseline JPEG."""

    requires_auth = False
    url = API_CAMERA_PROXY_PATH
    name = "api:latter:camera_proxy"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the camera snapshot transcoder view."""
        self.hass = hass

    async def get(self, request: web.Request, target_device: str) -> web.Response:
        """Handle GET /api/latter/camera/{target_device}?entity_id=camera.front_door&w=466&h=466&shape=circle&fit=contain"""
        if (
            normalize_device_slug(target_device) != "system"
            and not is_private_or_loopback_client(request)
        ):
            return web.Response(
                status=HTTPStatus.FORBIDDEN,
                text="Camera snapshots require local LAN client",
            )
        rot_str = (request.query.get("rot") or "0").strip()
        if rot_str not in VALID_ROTATIONS:
            return web.Response(
                status=HTTPStatus.BAD_REQUEST, text="Invalid rotation angle"
            )
        rotate_deg = int(rot_str)
        raw_fit = request.query.get("fit")
        fit_mode = normalize_fit_mode(raw_fit) if raw_fit is not None else "contain"

        target, err_resp = _resolve_snapshot_target(
            self.hass,
            request,
            target_device,
            rotate_deg=rotate_deg,
            fit_mode=fit_mode,
        )
        if err_resp is not None or target is None:
            return err_resp or web.Response(status=HTTPStatus.NOT_FOUND)

        try:
            jpeg_bytes, from_memory = await get_camera_stream_hub(
                self.hass
            ).async_get_snapshot(
                target.cam_entity,
                target.width,
                target.height,
                fit=fit_mode,
                rot=rotate_deg,
                circular_mask=(target.is_circle and fit_mode == "fill"),
            )
        except CameraFetchError as err:
            _LOGGER.debug(
                "Camera snapshot fetch failed for %s: %s", target.cam_entity, err
            )
            return web.Response(
                status=HTTPStatus.BAD_GATEWAY, text="Camera snapshot unavailable"
            )
        except CameraTranscodeError as err:
            _LOGGER.debug("Camera snapshot Pillow transcode failed: %s", err)
            return web.Response(
                status=HTTPStatus.UNPROCESSABLE_ENTITY,
                text="Camera image processing error",
            )

        return web.Response(
            body=jpeg_bytes,
            content_type="image/jpeg",
            headers={
                "Cache-Control": "private, no-store, max-age=0",
                "X-Latter-Cam-Cache": "HIT" if from_memory else "MISS",
            },
        )


def _clamp_video_query_dim(raw: str | None, max_dim: int) -> int:
    """Parse an integer query dimension, clamp to `[64, max_dim]`, and align down to 16px."""
    try:
        parsed = int(raw) if raw is not None and str(raw).strip() else max_dim
    except (TypeError, ValueError):
        parsed = max_dim
    return align16(min(max_dim, parsed), maximum=max_dim)


def _validate_video_stream_coord(
    hass: HomeAssistant, request: web.Request, target_device: str
) -> tuple[LatterCoordinator | None, web.Response | None]:
    """Validate LAN client, coordinator, HMAC `camera_stream:` signature, and video capability."""
    if not is_private_or_loopback_client(request):
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN,
            text="Camera streams require local LAN client",
        )
    coord = resolve_coordinator(hass, target_device)
    if coord is None:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Unknown target device"
        )
    allowed = coord.prefs.visible_camera_entities
    max_w, max_h = coord.video_max_dims
    max_fps = coord.video_max_fps
    allow_hash = camera_allowlist_hash(allowed)
    if not coord.transport.verify_resource(
        f"camera_stream:{allow_hash}|{max_w}|{max_h}|{max_fps}",
        sig=request.query.get("sig"),
    ):
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN, text="Invalid or missing signature"
        )
    if max_w <= 0 or max_h <= 0:
        return None, web.Response(
            status=HTTPStatus.BAD_REQUEST, text="Device does not support video"
        )
    return coord, None


async def _async_stream_mjpeg_iterator(
    request: web.Request,
    stream_iter: AsyncIterator[bytes],
    unavail_text: str,
    label: str,
) -> web.StreamResponse:
    """Pull the first MJPEG chunk before committing HTTP 200 headers, then stream until closed."""
    try:
        try:
            first_chunk = await anext(stream_iter)
        except StopAsyncIteration:
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=unavail_text)
        except CameraIngestLimitError:
            return web.Response(
                status=HTTPStatus.TOO_MANY_REQUESTS,
                text="Maximum concurrent camera streams reached",
            )
        except CameraFetchError as err:
            _LOGGER.debug("Camera stream start failed (%s): %s", label, err)
            return web.Response(status=HTTPStatus.BAD_GATEWAY, text=unavail_text)

        resp = web.StreamResponse(
            status=HTTPStatus.OK,
            headers={
                "Content-Type": MJPEG_CONTENT_TYPE,
                "Cache-Control": "no-store, no-cache, must-revalidate",
                "X-Accel-Buffering": "no",
            },
        )
        await resp.prepare(request)
        try:
            async with asyncio.timeout(_STREAM_WRITE_TIMEOUT_S):
                await resp.write(first_chunk)
            async for chunk in stream_iter:
                async with asyncio.timeout(_STREAM_WRITE_TIMEOUT_S):
                    await resp.write(chunk)
        except (asyncio.CancelledError, ConnectionResetError, TimeoutError):
            pass
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Camera stream closed (%s): %s", label, err)
        return resp
    finally:
        aclose = getattr(stream_iter, "aclose", None)
        if callable(aclose):
            await aclose()


class LatterCameraStreamView(HomeAssistantView):
    """Streams live 16px-aligned Baseline 4:2:0 MJPEG video for a single allow-listed camera."""

    requires_auth = False
    url = API_CAMERA_STREAM_PATH
    name = "api:latter:camera_stream"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the single-camera MJPEG stream view."""
        self.hass = hass

    async def get(
        self, request: web.Request, target_device: str
    ) -> web.StreamResponse:
        """Handle GET /api/latter/camera_stream/{target_device}?entity_id=...&w=...&h=...&fps=...&fit=contain&rot=0&sig=..."""
        coord, err_resp = _validate_video_stream_coord(self.hass, request, target_device)
        if err_resp is not None or coord is None:
            return err_resp or web.Response(status=HTTPStatus.NOT_FOUND)

        allowed = coord.prefs.visible_camera_entities
        allowed_set = _allowed_camera_entities_for_device(
            coord, include_alert_camera=False
        )
        cam_entity = (
            request.query.get("entity_id")
            or coord.intercom.active_carousel_camera
            or (allowed[0] if allowed else "")
        ).strip()
        if not cam_entity or not cam_entity.startswith("camera."):
            return web.Response(
                status=HTTPStatus.NOT_FOUND, text="No camera entity configured"
            )
        if cam_entity not in allowed_set:
            return web.Response(
                status=HTTPStatus.FORBIDDEN, text="Camera entity not in allow-list"
            )

        rot_str = (request.query.get("rot") or "0").strip()
        if rot_str not in VALID_ROTATIONS:
            return web.Response(
                status=HTTPStatus.BAD_REQUEST, text="Invalid rotation angle"
            )

        max_w, max_h = coord.video_max_dims
        max_fps = coord.video_max_fps
        req_w = _clamp_video_query_dim(request.query.get("w"), max_w)
        req_h = _clamp_video_query_dim(request.query.get("h"), max_h)
        req_fps = min(
            max_fps, normalize_fps(request.query.get("fps"), default=max_fps)
        )
        fit_mode = normalize_fit_mode(request.query.get("fit"))

        stream_iter = get_camera_stream_hub(self.hass).async_iter_mjpeg_chunks(
            cam_entity,
            req_w,
            req_h,
            fps=req_fps,
            fit=fit_mode,
            rot=int(rot_str),
            circular_mask=False,
            device_id=coord.subentry_id,
        )
        return await _async_stream_mjpeg_iterator(
            request, stream_iter, "Camera stream unavailable", cam_entity
        )


def _validate_video_grid_coord(
    hass: HomeAssistant, request: web.Request, target_device: str
) -> tuple[LatterCoordinator | None, web.Response | None]:
    """Validate LAN client, coordinator, `camera_grid:` HMAC signature, and 2x2 grid capability."""
    if not is_private_or_loopback_client(request):
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN,
            text="Camera streams require local LAN client",
        )
    coord = resolve_coordinator(hass, target_device)
    if coord is None:
        return None, web.Response(
            status=HTTPStatus.NOT_FOUND, text="Unknown target device"
        )
    allowed = coord.prefs.visible_camera_entities
    max_w, max_h = coord.video_max_dims
    max_fps = coord.video_max_fps
    grid_fps = min(max_fps, coord.video_grid_fps)
    allow_hash = camera_allowlist_hash(allowed)
    sig = request.query.get("sig")
    grid_sig_ok = coord.transport.verify_resource(
        f"camera_grid:{allow_hash}|{max_w}|{max_h}|{grid_fps}",
        sig=sig,
    )
    # Firmware currently derives `/camera_grid/<slug>` from `cameras_catalog.camera_stream_url`
    # until Wave 2 adds dedicated `camera_grid_url` to `cameras_catalog`.
    stream_fallback_ok = coord.transport.verify_resource(
        f"camera_stream:{allow_hash}|{max_w}|{max_h}|{max_fps}",
        sig=sig,
    )
    if not (grid_sig_ok or stream_fallback_ok):
        return None, web.Response(
            status=HTTPStatus.FORBIDDEN, text="Invalid or missing signature"
        )
    if max_w <= 0 or max_h <= 0 or grid_fps <= 0:
        return None, web.Response(
            status=HTTPStatus.BAD_REQUEST, text="Device does not support video grid"
        )
    return coord, None


def _parse_grid_requested_cameras(
    raw_csv: str, allowed: list[str]
) -> list[str]:
    """Parse unique requested grid camera IDs (defaulting to first 4 visible cameras)."""
    if not raw_csv:
        return list(allowed[:_MAX_GRID_CAMERAS])
    requested: list[str] = []
    for tok in raw_csv.split(","):
        cid = tok.strip()
        if cid and cid not in requested:
            requested.append(cid)
    return requested


class LatterCameraGridView(HomeAssistantView):
    """Streams a server-side 2x2 composited Baseline 4:2:0 MJPEG grid for up to 4 allow-listed cameras."""

    requires_auth = False
    url = API_CAMERA_GRID_PATH
    name = "api:latter:camera_grid"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the 2x2 camera grid MJPEG stream view."""
        self.hass = hass

    async def get(
        self, request: web.Request, target_device: str
    ) -> web.StreamResponse:
        """Handle GET /api/latter/camera_grid/{target_device}?cameras=cam1,cam2,...&w=...&h=...&fps=...&fit=contain&sig=..."""
        coord, err_resp = _validate_video_grid_coord(self.hass, request, target_device)
        if err_resp is not None or coord is None:
            return err_resp or web.Response(status=HTTPStatus.NOT_FOUND)

        allowed = coord.prefs.visible_camera_entities
        allowed_set = set(allowed)
        requested = _parse_grid_requested_cameras(
            str(request.query.get("cameras") or "").strip(), allowed
        )
        if not requested:
            return web.Response(
                status=HTTPStatus.NOT_FOUND, text="No cameras configured for grid"
            )
        if len(requested) > _MAX_GRID_CAMERAS:
            return web.Response(
                status=HTTPStatus.BAD_REQUEST,
                text="Maximum 4 cameras per grid request",
            )
        if any(
            not cid.startswith("camera.") or cid not in allowed_set
            for cid in requested
        ):
            return web.Response(
                status=HTTPStatus.FORBIDDEN,
                text="One or more camera entities not in allow-list",
            )

        max_w, max_h = coord.video_max_dims
        grid_fps = min(coord.video_max_fps, coord.video_grid_fps)
        req_w = _clamp_video_query_dim(request.query.get("w"), max_w)
        req_h = _clamp_video_query_dim(request.query.get("h"), max_h)
        req_fps = min(
            grid_fps, normalize_fps(request.query.get("fps"), default=grid_fps)
        )
        fit_mode = normalize_fit_mode(request.query.get("fit"))

        cam_configs = coord.prefs.camera_configs
        label_overrides = {
            cid: str(cfg.get("label") or "").strip()
            for cid, cfg in cam_configs.items()
            if isinstance(cfg, dict) and str(cfg.get("label") or "").strip()
        }
        single_frame = (
            str(request.query.get("single_frame") or "").strip().lower()
            in ("1", "true", "yes")
        )
        if single_frame:
            try:
                jpeg_bytes, any_warm = await get_camera_stream_hub(
                    self.hass
                ).async_get_grid_snapshot(
                    requested,
                    req_w,
                    req_h,
                    fit=fit_mode,
                    label_overrides=label_overrides or None,
                )
            except CameraFetchError as err:
                _LOGGER.debug("Camera grid snapshot failed: %s", err)
                return web.Response(
                    status=HTTPStatus.BAD_GATEWAY,
                    text="Camera grid snapshot unavailable",
                )
            except CameraTranscodeError as err:
                _LOGGER.debug("Camera grid snapshot transcode failed: %s", err)
                return web.Response(
                    status=HTTPStatus.UNPROCESSABLE_ENTITY,
                    text="Camera grid image processing error",
                )
            return web.Response(
                body=jpeg_bytes,
                content_type="image/jpeg",
                headers={
                    "Cache-Control": "private, no-store, max-age=0",
                    "X-Latter-Cam-Cache": "HIT" if any_warm else "MISS",
                },
            )
        stream_iter = get_camera_stream_hub(self.hass).async_iter_grid_mjpeg_chunks(
            requested,
            req_w,
            req_h,
            fps=req_fps,
            fit=fit_mode,
            label_overrides=label_overrides or None,
            device_id=coord.subentry_id,
        )
        return await _async_stream_mjpeg_iterator(
            request, stream_iter, "Camera grid stream unavailable", "grid"
        )
