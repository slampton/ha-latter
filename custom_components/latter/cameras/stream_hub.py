"""Shared 1-ingest-per-camera live MJPEG fan-out hub, 2x2 grid stream, and warm snapshots."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Mapping
import contextlib
from dataclasses import dataclass, field
from functools import partial
import logging
import time
from typing import TYPE_CHECKING, Any, Final, cast

from homeassistant.core import HomeAssistant

if TYPE_CHECKING:
    from aiohttp import web

from ..const import DEFAULT_SITE_ID
from ..hub_registry import (
    get_domain_data,
    peek_domain_data,
    resolve_entity_display_name,
)
from ..media_cache import ImageCacheStore, MediaBudgetManager
from ..protocol_specs import STUDIO_LIMITS
from ..site_runtime import get_site_runtime
from .transcode import (
    FFMPEG_READ_CHUNK_BYTES,
    FFMPEG_READ_TIMEOUT_SECONDS,
    GRID_STALE_FRAME_SECONDS,
    MAX_CONCURRENT_VIDEO_INGESTS,
    MAX_RTSP_EMPTY_RETRIES,
    MIN_ALIGNED_DIM,
    MIN_VIDEO_FPS,
    MJPEG_QUEUE_MAXSIZE,
    SNAPSHOT_CACHE_MAX_AGE_SECONDS,
    SNAPSHOT_PRIMER_TIMEOUT_SECONDS,
    STREAM_WAIT_TIMEOUT_SECONDS,
    VIDEO_INGEST_IDLE_SECONDS,
    CameraFetchError,
    CameraIngest as _CameraIngest,
    CameraIngestLimitError,
    CameraSubscriber as _CameraSubscriber,
    CameraTranscodeError,
    LoopbackMjpegRequest,
    LoopbackMjpegTransport,
    MjpegStreamParser,
    align16,
    async_resolve_ffmpeg_binary,
    async_terminate_ffmpeg_process,
    build_ffmpeg_video_cmd,
    compose_grid_frame,
    compute_grid_ingest_size,
    format_mjpeg_chunk,
    inspect_jpeg_header,
    normalize_fit_mode,
    normalize_fps,
    normalize_rotation,
    transcode_camera_frame,
)

_LOGGER = logging.getLogger(__name__)
_MACROBLOCK_ALIGN: Final[int] = 16
_FULL_CIRCLE_DEG: Final[int] = 360
_MAX_GRID_SLOTS: Final[int] = 4
_MAX_CONCURRENT_GRID_PRODUCERS: Final[int] = 4
_MAX_CONCURRENT_GRID_COMPOSES: Final[int] = 2
MAX_STREAM_SUBSCRIBERS_PER_DEVICE: Final[int] = int(
    STUDIO_LIMITS["camera_stream_subscribers_per_device_max"]
)
MAX_TOTAL_STREAM_SUBSCRIBERS: Final[int] = int(
    STUDIO_LIMITS["camera_stream_subscribers_max"]
)
_SEMAPHORE_ACQUIRE_TIMEOUT_S: Final[float] = 0.25
_PROC_TERM_TIMEOUT_S: Final[float] = 1.5
_PROC_KILL_WAIT_S: Final[float] = 1.0
_SNAPSHOT_TIMEOUT_S: Final[int] = 8
_MIN_SLEEP_THRESHOLD_S: Final[float] = 0.005
_TIER_RETRY_BACKOFF_S: Final[float] = 0.5
_GRID_FIRST_FRAME_CAP_S: Final[float] = 1.5
_MAX_CACHED_RTSP_DIMS: Final[int] = 128
_STREAM_SOURCE_CACHE_TTL_S: Final[float] = 30.0
_PRIMER_UNCACHED_GRACE_S: Final[float] = 0.04

type _GridProducerKey = tuple[tuple[str, ...], int, int, int, str, tuple[str, ...]]
type _GridDirtySig = tuple[tuple[int, ...], tuple[bool, ...]]


@dataclass
class _GridProducer:
    """Shared 2x2 grid compositor fanning out one Pillow encode to N subscribers."""

    key: _GridProducerKey
    cams: tuple[str, ...]
    labels: tuple[str, ...]
    out_w: int
    out_h: int
    fps: int
    fit_mode: str
    stale_after_s: float
    subscribers: set[object] = field(default_factory=set)
    attached: list[tuple[_CameraIngest, _CameraSubscriber] | None] = field(
        default_factory=list
    )
    latest_frame: bytes | None = None
    latest_seq: int = 0
    latest_error: Exception | None = None
    last_dirty_sig: _GridDirtySig | None = None
    next_frame_event: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task[None] | None = None
    closed: bool = False

    def publish(self, frame: bytes, dirty_sig: _GridDirtySig) -> None:
        """Store latest composited grid JPEG and wake all grid subscribers."""
        self.latest_frame = frame
        self.latest_seq += 1
        self.last_dirty_sig = dirty_sig
        self.latest_error = None
        prev = self.next_frame_event
        self.next_frame_event = asyncio.Event()
        prev.set()

    def publish_error(self, err: Exception) -> None:
        """Record a grid compositor error and wake all waiting subscribers."""
        self.latest_error = err
        prev = self.next_frame_event
        self.next_frame_event = asyncio.Event()
        prev.set()


class LatterCameraStreamHub:
    """Shared camera video hub owning 1-ingest-per-camera fan-out, 2x2 grid compositing, and warm snapshots."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        max_concurrent_ingests: int = MAX_CONCURRENT_VIDEO_INGESTS,
        idle_timeout_s: float = VIDEO_INGEST_IDLE_SECONDS,
        media_budget: MediaBudgetManager | None = None,
        image_cache: ImageCacheStore | None = None,
    ) -> None:
        """Initialize the shared video hub backed by the Site's unified `MediaBudgetManager`."""
        self.hass = hass
        self._idle_timeout_s = max(0.05, float(idle_timeout_s))
        self._media_budget = (
            media_budget
            if media_budget is not None
            else MediaBudgetManager(
                max_video=max(1, int(max_concurrent_ingests)),
                max_grid=_MAX_CONCURRENT_GRID_COMPOSES,
            )
        )
        self._max_concurrent_ingests = self._media_budget.capacity_for("video")
        self._image_cache = image_cache
        self._ingests: dict[str, _CameraIngest] = {}
        self._subscribe_locks: dict[str, asyncio.Lock] = {}
        self._grid_producers: dict[_GridProducerKey, _GridProducer] = {}
        self._grid_reservations: int = 0
        self._grid_locks: dict[_GridProducerKey, asyncio.Lock] = {}
        self._rtsp_output_dims: dict[tuple[str, int, int, str, int], tuple[int, int]] = {}
        self._device_stream_handles: dict[str, list[tuple[asyncio.Event, frozenset[str]]]] = {}
        self._all_stream_handles: set[asyncio.Event] = set()
        self._reap_tasks: set[asyncio.Task[None]] = set()
        self._reap_procs_by_cam: dict[str, tuple[asyncio.subprocess.Process, asyncio.Task[None]]] = {}

    def _register_stream_handle(
        self, device_id: str, cameras: tuple[str, ...] | list[str] | set[str] = ()
    ) -> asyncio.Event:
        """Register an active stream handle enforcing per-device (evict oldest) and global caps."""
        cam_set = frozenset(str(c).strip() for c in cameras if str(c).strip())
        if device_id:
            bucket = self._device_stream_handles.setdefault(device_id, [])
            while len(bucket) >= MAX_STREAM_SUBSCRIBERS_PER_DEVICE:
                oldest, _oldest_cams = bucket.pop(0)
                self._all_stream_handles.discard(oldest)
                oldest.set()
        if len(self._all_stream_handles) >= MAX_TOTAL_STREAM_SUBSCRIBERS:
            raise CameraIngestLimitError(
                f"Maximum concurrent camera stream subscribers ({MAX_TOTAL_STREAM_SUBSCRIBERS}) reached"
            )
        revoke_ev = asyncio.Event()
        self._all_stream_handles.add(revoke_ev)
        if device_id:
            self._device_stream_handles.setdefault(device_id, []).append(
                (revoke_ev, cam_set)
            )
        return revoke_ev

    def _unregister_stream_handle(self, device_id: str, revoke_ev: asyncio.Event) -> None:
        self._all_stream_handles.discard(revoke_ev)
        if device_id and (bucket := self._device_stream_handles.get(device_id)) is not None:
            for idx, (ev, _cams) in enumerate(bucket):
                if ev is revoke_ev:
                    bucket.pop(idx)
                    break
            if not bucket:
                self._device_stream_handles.pop(device_id, None)

    def revoke_device_streams(
        self, device_id: str, *, removed_cameras: set[str] | frozenset[str] | None = None
    ) -> int:
        """Signal active video/grid stream subscribers for `device_id` (optionally scoped to `removed_cameras`)."""
        if not device_id:
            return 0
        if removed_cameras is None:
            handles = self._device_stream_handles.pop(device_id, [])
            for ev, _cams in handles:
                self._all_stream_handles.discard(ev)
                ev.set()
            return len(handles)
        if not removed_cameras:
            return 0
        bucket = self._device_stream_handles.get(device_id)
        if not bucket:
            return 0
        kept: list[tuple[asyncio.Event, frozenset[str]]] = []
        revoked = 0
        for ev, cams in bucket:
            if not cams or bool(cams & removed_cameras):
                self._all_stream_handles.discard(ev)
                ev.set()
                revoked += 1
            else:
                kept.append((ev, cams))
        if kept:
            self._device_stream_handles[device_id] = kept
        else:
            self._device_stream_handles.pop(device_id, None)
        return revoked

    async def async_revoke_all_streams(self) -> int:
        """Immediately revoke all active camera video/grid subscribers across all Devices."""
        handles = list(self._all_stream_handles)
        self._all_stream_handles.clear()
        self._device_stream_handles.clear()
        for ev in handles:
            ev.set()
        return len(handles)

    async def _async_transcode_bounded(self, fn: Any) -> bytes:
        async with self._media_budget.acquire_async("image"):
            out: bytes = await self.hass.async_add_executor_job(fn)
            return out

    async def _async_resolve_ffmpeg_binary(self) -> str | None:
        return await async_resolve_ffmpeg_binary(self.hass)

    async def _async_get_stream_source(self, entity_id: str) -> str | None:
        try:
            from homeassistant.components import camera as ha_camera

            url = await ha_camera.async_get_stream_source(self.hass, entity_id)
            return (str(url).strip() or None) if url else None
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("camera.async_get_stream_source(%s) failed: %s", entity_id, err)
            return None

    async def _async_terminate_proc(self, proc: asyncio.subprocess.Process | None) -> None:
        await async_terminate_ffmpeg_process(
            proc, _PROC_TERM_TIMEOUT_S, kill_wait_s=_PROC_KILL_WAIT_S
        )

    def _spawn_proc_reaper(self, entity_id: str, proc: asyncio.subprocess.Process | None) -> None:
        if proc is None or proc.returncode is not None:
            return
        if (prev := self._reap_procs_by_cam.get(entity_id)) is not None:
            prev_proc, prev_task = prev
            if not prev_task.done() and prev_proc.returncode is None:
                with contextlib.suppress(ProcessLookupError, OSError):
                    prev_proc.kill()
        with contextlib.suppress(ProcessLookupError, OSError):
            proc.terminate()
        if proc.returncode is not None:
            return
        task = self.hass.async_create_background_task(
            async_terminate_ffmpeg_process(
                proc,
                _PROC_TERM_TIMEOUT_S,
                kill_wait_s=_PROC_KILL_WAIT_S,
                already_terminated=True,
            ),
            name="latter_camera_proc_reap",
        )
        self._reap_tasks.add(task)
        self._reap_procs_by_cam[entity_id] = (proc, task)

        def _cleanup_reap(done_task: asyncio.Task[None]) -> None:
            self._reap_tasks.discard(done_task)
            cur = self._reap_procs_by_cam.get(entity_id)
            if cur is not None and cur[1] is done_task:
                self._reap_procs_by_cam.pop(entity_id, None)

        task.add_done_callback(_cleanup_reap)

    async def _async_resolve_ingest_stream_source(self, ingest: _CameraIngest) -> str | None:
        if (
            ingest.cached_stream_url
            and (time.monotonic() - ingest.cached_stream_url_ts) <= _STREAM_SOURCE_CACHE_TTL_S
        ):
            return ingest.cached_stream_url
        url = await self._async_get_stream_source(ingest.entity_id)
        if url:
            ingest.cached_stream_url = url
            ingest.cached_stream_url_ts = time.monotonic()
        return url

    async def _async_evict_oldest_idle_ingest_if_locked(
        self, *, exclude_entity_id: str = ""
    ) -> None:
        attempted: set[int] = set()
        while self._media_budget.is_exhausted("video"):
            idle_candidates = [
                ing
                for ing in list(self._ingests.values())
                if not ing.closed
                and not ing.subscribers
                and ing.entity_id != exclude_entity_id
                and id(ing) not in attempted
            ]
            if not idle_candidates:
                return
            victim = min(idle_candidates, key=lambda ing: ing.idle_since)
            attempted.add(id(victim))
            victim_lock = self._subscribe_locks.setdefault(
                victim.entity_id, asyncio.Lock()
            )
            async with victim_lock:
                if not victim.closed and not victim.subscribers:
                    await self._async_stop_ingest(victim)
            if not victim_lock.locked() and victim.entity_id not in self._ingests:
                self._subscribe_locks.pop(victim.entity_id, None)

    async def _subscribe(
        self, entity_id: str, width: int, height: int, fps: int,
        *, fit: str = "contain", rot: int = 0, circular_mask: bool = False,
    ) -> tuple[_CameraIngest, _CameraSubscriber]:
        """Attach a subscriber to the shared `_CameraIngest` for `entity_id`, serialized per camera."""
        cam_lock = self._subscribe_locks.setdefault(entity_id, asyncio.Lock())
        async with cam_lock:
            norm_fit = normalize_fit_mode(fit)
            sub = _CameraSubscriber(
                align16(width), align16(height), normalize_fps(fps),
                norm_fit, normalize_rotation(rot), bool(circular_mask and norm_fit == "fill"),
            )
            ingest = self._ingests.get(entity_id)
            if ingest is None or ingest.closed:
                await self._async_evict_oldest_idle_ingest_if_locked(
                    exclude_entity_id=entity_id
                )
                acquired = await self._media_budget.async_acquire(
                    "video", timeout_s=_SEMAPHORE_ACQUIRE_TIMEOUT_S
                )
                if not acquired:
                    raise CameraIngestLimitError(
                        f"Maximum concurrent video ingests ({self._max_concurrent_ingests}) reached"
                    )
                ingest = _CameraIngest(
                    entity_id=entity_id, stream_w=sub.width, stream_h=sub.height,
                    stream_fps=sub.fps, stream_fit=sub.fit, stream_rot=sub.rot, sem_acquired=True,
                )
                ingest.subscribers.add(sub)
                self._ingests[entity_id] = ingest
                ingest._task = self.hass.async_create_background_task(
                    self._async_run_ingest(ingest), name=f"latter_camera_ingest_{entity_id}"
                )
                return ingest, sub

            if ingest.idle_task is not None and not ingest.idle_task.done():
                ingest.idle_task.cancel()
                ingest.idle_task = None
            ingest.idle_since = 0.0
            prev_profile = ingest.desired_profile()
            ingest.subscribers.add(sub)
            new_profile = ingest.desired_profile()
            baseline = ingest.active_profile or prev_profile
            if self._profile_needs_upgrade(prev_profile, new_profile) or self._profile_needs_upgrade(
                baseline, new_profile
            ):
                ingest.restart_event.set()
            return ingest, sub

    def _unsubscribe(self, ingest: _CameraIngest, sub: _CameraSubscriber) -> None:
        prev_profile = ingest.desired_profile() if ingest.subscribers else None
        ingest.subscribers.discard(sub)
        if ingest.closed:
            return
        if not ingest.subscribers:
            if ingest.idle_task is None or ingest.idle_task.done():
                ingest.idle_since = time.monotonic()
                ingest.idle_task = self.hass.async_create_background_task(
                    self._async_idle_teardown(ingest), name=f"latter_camera_idle_{ingest.entity_id}"
                )
            return
        new_profile = ingest.desired_profile()
        if prev_profile is not None and new_profile != prev_profile:
            prev_w, prev_h, prev_fps, _prev_fit, _prev_rot = prev_profile
            new_w, new_h, new_fps, _new_fit, _new_rot = new_profile
            if new_w < prev_w or new_h < prev_h or new_fps < prev_fps:
                ingest.restart_event.set()

    async def _async_idle_teardown(self, ingest: _CameraIngest) -> None:
        try:
            await asyncio.sleep(self._idle_timeout_s)
        except asyncio.CancelledError:
            return
        cam_lock = self._subscribe_locks.setdefault(ingest.entity_id, asyncio.Lock())
        async with cam_lock:
            if not ingest.subscribers and not ingest.closed:
                await self._async_stop_ingest(ingest)
        if not cam_lock.locked() and ingest.entity_id not in self._ingests:
            self._subscribe_locks.pop(ingest.entity_id, None)

    @staticmethod
    def _cancel_ingest_primes(ingest: _CameraIngest) -> list[asyncio.Task[None]]:
        cur = asyncio.current_task()
        to_await: list[asyncio.Task[None]] = []
        for pt in list(ingest.prime_tasks):
            if pt is cur:
                continue
            if not pt.done():
                pt.cancel()
            to_await.append(pt)
        ingest.prime_tasks.clear()
        return to_await

    async def _async_stop_ingest(self, ingest: _CameraIngest) -> None:
        ingest.closed = True
        if self._ingests.get(ingest.entity_id) is ingest:
            self._ingests.pop(ingest.entity_id, None)

        aux_to_await = self._cancel_ingest_primes(ingest)
        if (
            ingest.idle_task is not None
            and not ingest.idle_task.done()
            and ingest.idle_task is not asyncio.current_task()
        ):
            ingest.idle_task.cancel()
            aux_to_await.append(ingest.idle_task)
        ingest.idle_task = None
        for aux_task in aux_to_await:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await aux_task

        proc, ingest.proc = ingest.proc, None
        await self._async_terminate_proc(proc)

        task, ingest._task = ingest._task, None
        if task is not None and not task.done() and task is not asyncio.current_task():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

        if ingest.sem_acquired:
            ingest.sem_acquired = False
            self._media_budget.release("video")

        prev = ingest.next_frame_event
        ingest.next_frame_event = asyncio.Event()
        prev.set()

    async def async_shutdown(self) -> None:
        """Cancel and terminate all active grid producers and camera ingests cleanly on unload."""
        await self.async_revoke_all_streams()
        grid_producers = list(self._grid_producers.values())
        self._grid_producers.clear()
        for producer in grid_producers:
            await self._async_stop_grid_producer(producer)
        self._grid_locks.clear()

        ingests = list(self._ingests.values())
        self._ingests.clear()
        for ingest in ingests:
            await self._async_stop_ingest(ingest)
        self._subscribe_locks.clear()
        if reap_tasks := list(self._reap_tasks):
            self._reap_tasks.clear()
            await asyncio.gather(*reap_tasks, return_exceptions=True)

    def _record_rtsp_output_dims(
        self, entity_id: str, frame_profile: tuple[int, int, str, int], frame: bytes
    ) -> None:
        _is_b420, fw, fh = inspect_jpeg_header(frame)
        if fw < _MACROBLOCK_ALIGN or fh < _MACROBLOCK_ALIGN:
            return
        key = (entity_id, *frame_profile)
        if key not in self._rtsp_output_dims and len(self._rtsp_output_dims) >= _MAX_CACHED_RTSP_DIMS:
            self._rtsp_output_dims.pop(next(iter(self._rtsp_output_dims)), None)
        self._rtsp_output_dims[key] = (fw, fh)

    @staticmethod
    def _ingest_has_frame_for_profile(
        ingest: _CameraIngest, frame_profile: tuple[int, int, str, int]
    ) -> bool:
        """Return True when `ingest.latest_frame` already satisfies `frame_profile`."""
        if ingest.latest_frame is None:
            return False
        target_w, target_h, target_fit, target_rot = frame_profile
        if ingest.stream_w < target_w or ingest.stream_h < target_h:
            return False
        if target_fit == "contain" and ingest.stream_fit == "fill":
            return False
        return ingest.stream_rot in (target_rot, 0)

    @staticmethod
    def _profile_needs_upgrade(
        cur: tuple[int, int, int, str, int],
        target: tuple[int, int, int, str, int],
    ) -> bool:
        """Return True when `target` requires restarting an ingest running at `cur`."""
        cur_w, cur_h, cur_fps, cur_fit, cur_rot = cur
        new_w, new_h, new_fps, new_fit, new_rot = target
        return (
            new_w > cur_w
            or new_h > cur_h
            or new_fps > cur_fps
            or (new_fit == "contain" and cur_fit == "fill")
            or cur_rot not in (new_rot, 0)
        )

    @staticmethod
    def _ingest_frame_satisfies_subscriber(
        ingest: _CameraIngest, sub: _CameraSubscriber
    ) -> bool:
        """Return True when `ingest`'s current frame meets `sub`'s requested dims/framing/rotation."""
        if ingest.restart_event.is_set():
            return False
        if ingest.stream_w < sub.width or ingest.stream_h < sub.height:
            return False
        if sub.fit == "contain" and ingest.stream_fit == "fill":
            return False
        return ingest.stream_rot in (sub.rot, 0)

    async def _async_prime_snapshot(
        self,
        ingest: _CameraIngest,
        profile: tuple[int, int, str, int],
        live_seq_at_start: int | None = None,
    ) -> None:
        width, height, fit, rot = profile
        expected_live_seq = ingest.live_seq if live_seq_at_start is None else live_seq_at_start

        def _still_needed() -> bool:
            return (
                not ingest.closed
                and not ingest.restart_event.is_set()
                and ingest.live_seq == expected_live_seq
                and not self._ingest_has_frame_for_profile(ingest, profile)
            )

        try:
            from homeassistant.components import camera as ha_camera

            image_obj = await ha_camera.async_get_image(
                self.hass, ingest.entity_id, timeout=int(SNAPSHOT_PRIMER_TIMEOUT_SECONDS)
            )
            if not _still_needed() or not getattr(image_obj, "content", None):
                return
            cached_dims = self._rtsp_output_dims.get((ingest.entity_id, width, height, fit, rot))
            encoded = await self._async_transcode_bounded(
                partial(
                    transcode_camera_frame,
                    image_obj.content,
                    width,
                    height,
                    fit=fit,
                    rot=rot,
                    circular_mask=False,
                    fast_live=True,
                    exact_size=cached_dims,
                    budget=self._media_budget,
                    image_cache=self._image_cache,
                )
            )
            if cached_dims is None and ingest.latest_seq > 0 and _still_needed():
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(
                        ingest.next_frame_event.wait(),
                        timeout=_PRIMER_UNCACHED_GRACE_S,
                    )
            if _still_needed():
                ingest.publish(encoded, profile, is_baseline_420=True, is_primer=True)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Snapshot primer skipped for %s: %s", ingest.entity_id, err)

    async def _async_try_rtsp_ingest_step(
        self, ingest: _CameraIngest, rtsp_empty_attempts: int
    ) -> tuple[bool, int]:
        """Attempt Tier 1 RTSP ingest; return `(continue_loop, updated_empty_attempts)`."""
        desired = ingest.desired_profile()
        target_w, target_h, target_fps, target_fit, target_rot = desired
        stream_url = await self._async_resolve_ingest_stream_source(ingest)
        ffmpeg_bin = await self._async_resolve_ffmpeg_binary() if stream_url else None
        if not stream_url or not ffmpeg_bin:
            return False, rtsp_empty_attempts

        ingest.active_profile = desired
        ingest.stream_fps = target_fps
        frame_profile = (target_w, target_h, target_fit, target_rot)
        live_seq_before = ingest.live_seq
        if not self._ingest_has_frame_for_profile(ingest, frame_profile):
            for pt in list(ingest.prime_tasks):
                if not pt.done():
                    pt.cancel()
            prime_task = self.hass.async_create_background_task(
                self._async_prime_snapshot(ingest, frame_profile, live_seq_before),
                name=f"latter_camera_prime_{ingest.entity_id}",
            )
            ingest.prime_tasks.add(prime_task)
            prime_task.add_done_callback(ingest.prime_tasks.discard)
        ingest.source_tier = "rtsp"
        try:
            restarted = await self._async_run_rtsp_tier(
                ingest, ffmpeg_bin, stream_url, (target_w, target_h, target_fps, target_fit, target_rot)
            )
        finally:
            ingest.active_profile = None
        if not restarted:
            ingest.cached_stream_url = None
            ingest.cached_stream_url_ts = 0.0
        if ingest.closed:
            return True, rtsp_empty_attempts
        if restarted:
            return True, 0
        if ingest.live_seq > live_seq_before:
            await asyncio.sleep(_TIER_RETRY_BACKOFF_S)
            return True, 0
        rtsp_empty_attempts += 1
        if ingest.live_seq > 0 and rtsp_empty_attempts <= MAX_RTSP_EMPTY_RETRIES:
            await asyncio.sleep(_TIER_RETRY_BACKOFF_S)
            return True, rtsp_empty_attempts
        return False, rtsp_empty_attempts

    async def _async_run_ingest(self, ingest: _CameraIngest) -> None:
        rtsp_empty_attempts = 0
        try:
            while not ingest.closed:
                ingest.restart_event.clear()
                keep_rtsp, rtsp_empty_attempts = await self._async_try_rtsp_ingest_step(
                    ingest, rtsp_empty_attempts
                )
                if ingest.closed:
                    return
                if keep_rtsp:
                    continue

                mjpeg_ok = await self._async_run_mjpeg_tier(ingest)
                if ingest.closed:
                    return
                if mjpeg_ok:
                    if not ingest.restart_event.is_set():
                        await asyncio.sleep(_TIER_RETRY_BACKOFF_S)
                    continue

                ingest.source_tier = "snapshot"
                await self._async_run_snapshot_tier(ingest)
                if ingest.closed:
                    return
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Camera ingest loop ended for %s: %s", ingest.entity_id, err)
            ingest.publish_error(err)
        finally:
            ingest.closed = True
            ingest.active_profile = None
            self._cancel_ingest_primes(ingest)
            if (
                ingest.idle_task is not None
                and not ingest.idle_task.done()
                and ingest.idle_task is not asyncio.current_task()
            ):
                ingest.idle_task.cancel()
            ingest.idle_task = None
            proc, ingest.proc = ingest.proc, None
            await self._async_terminate_proc(proc)
            if self._ingests.get(ingest.entity_id) is ingest:
                self._ingests.pop(ingest.entity_id, None)
            if ingest.sem_acquired:
                ingest.sem_acquired = False
                self._media_budget.release("video")
            prev = ingest.next_frame_event
            ingest.next_frame_event = asyncio.Event()
            prev.set()

    async def _async_read_rtsp_stdout_loop(
        self,
        ingest: _CameraIngest,
        stdout: asyncio.StreamReader,
        parser: MjpegStreamParser,
        frame_profile: tuple[int, int, str, int],
    ) -> bool:
        recorded_dims = False
        restart_task = asyncio.create_task(ingest.restart_event.wait())
        try:
            while not ingest.closed:
                if ingest.restart_event.is_set():
                    return True
                read_task = asyncio.create_task(stdout.read(FFMPEG_READ_CHUNK_BYTES))
                try:
                    done, _pending = await asyncio.wait(
                        {read_task, restart_task},
                        timeout=FFMPEG_READ_TIMEOUT_SECONDS,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                finally:
                    if not read_task.done():
                        read_task.cancel()
                        with contextlib.suppress(asyncio.CancelledError, Exception):
                            await read_task
                    elif not read_task.cancelled():
                        read_task.exception()
                if not done:
                    _LOGGER.debug("RTSP FFmpeg read timeout for %s", ingest.entity_id)
                    return False
                if restart_task in done and ingest.restart_event.is_set():
                    return True
                chunk = (
                    read_task.result()
                    if read_task in done and not read_task.cancelled()
                    else b""
                )
                if not chunk:
                    return False
                for frame in parser.feed(chunk):
                    self._cancel_ingest_primes(ingest)
                    if not recorded_dims:
                        self._record_rtsp_output_dims(
                            ingest.entity_id, frame_profile, frame
                        )
                        recorded_dims = True
                    ingest.publish(frame, frame_profile, is_baseline_420=True)
            return False
        finally:
            if not restart_task.done():
                restart_task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await restart_task
            elif not restart_task.cancelled():
                restart_task.exception()

    async def _async_run_rtsp_tier(
        self,
        ingest: _CameraIngest,
        ffmpeg_bin: str,
        stream_url: str,
        full_profile: tuple[int, int, int, str, int],
    ) -> bool:
        width, height, fps, fit, rot = full_profile
        cmd = build_ffmpeg_video_cmd(ffmpeg_bin, stream_url, width, height, fps, fit=fit, rot=rot)
        proc: asyncio.subprocess.Process | None = None
        parser = MjpegStreamParser()
        restarted = False
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
            ingest.proc = proc
            if proc.stdout is None:
                return False
            restarted = await self._async_read_rtsp_stdout_loop(
                ingest, proc.stdout, parser, (width, height, fit, rot)
            )
            return restarted
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("RTSP FFmpeg ingest failed for %s: %s", ingest.entity_id, err)
            return False
        finally:
            if ingest.proc is proc:
                ingest.proc = None
            if restarted and not ingest.closed:
                self._spawn_proc_reaper(ingest.entity_id, proc)
            else:
                await self._async_terminate_proc(proc)

    async def _async_publish_upstream_jpeg(self, ingest: _CameraIngest, raw_frame: bytes) -> None:
        target_w, target_h, _fps, target_fit, target_rot = ingest.desired_profile()
        frame_profile = (target_w, target_h, target_fit, target_rot)
        is_b420, fw, fh = inspect_jpeg_header(raw_frame)
        if (
            is_b420
            and target_rot == 0
            and target_fit == "contain"
            and fw >= MIN_ALIGNED_DIM
            and fh >= MIN_ALIGNED_DIM
            and fw % _MACROBLOCK_ALIGN == 0
            and fh % _MACROBLOCK_ALIGN == 0
            and fw <= target_w
            and fh <= target_h
        ):
            ingest.publish(raw_frame, frame_profile, is_baseline_420=True)
            return
        try:
            encoded = await self._async_transcode_bounded(
                partial(
                    transcode_camera_frame,
                    raw_frame,
                    target_w,
                    target_h,
                    fit=target_fit,
                    rot=target_rot,
                    circular_mask=False,
                    fast_live=True,
                    budget=self._media_budget,
                    image_cache=self._image_cache,
                )
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("MJPEG transcode failed for %s: %s", ingest.entity_id, err)
            return
        ingest.publish(encoded, frame_profile, is_baseline_420=True)

    async def _async_feed_mjpeg_chunk(
        self, ingest: _CameraIngest, parser: MjpegStreamParser, raw_chunk: bytes
    ) -> bool:
        got_frame = False
        for frame in parser.feed(raw_chunk):
            ingest.source_tier = "mjpeg"
            got_frame = True
            await self._async_publish_upstream_jpeg(ingest, frame)
        return got_frame

    async def _async_consume_mjpeg_return_value(
        self, ingest: _CameraIngest, parser: MjpegStreamParser, result: Any
    ) -> bool:
        if result is None:
            return False
        got_frame = False
        if hasattr(result, "__aiter__"):
            async for raw_chunk in result:
                if ingest.closed or ingest.restart_event.is_set():
                    break
                got_frame = await self._async_feed_mjpeg_chunk(ingest, parser, bytes(raw_chunk)) or got_frame
            return got_frame
        if hasattr(result, "content") and hasattr(result.content, "iter_chunked"):
            async for raw_chunk in result.content.iter_chunked(FFMPEG_READ_CHUNK_BYTES):
                if ingest.closed or ingest.restart_event.is_set():
                    break
                got_frame = await self._async_feed_mjpeg_chunk(ingest, parser, bytes(raw_chunk)) or got_frame
            return got_frame
        if isinstance(getattr(result, "body", None), (bytes, bytearray)):
            return await self._async_feed_mjpeg_chunk(ingest, parser, bytes(result.body))
        return False

    async def _async_step_mjpeg_queue(
        self,
        ingest: _CameraIngest,
        queue: asyncio.Queue[bytes | None],
        producer: asyncio.Task[Any],
        parser: MjpegStreamParser,
    ) -> tuple[bool, bool]:
        """Execute one `FIRST_COMPLETED` queue/producer step; return `(keep_looping, got_frame)`."""
        get_task: asyncio.Task[bytes | None] = asyncio.create_task(queue.get())
        restart_task: asyncio.Task[bool] = asyncio.create_task(ingest.restart_event.wait())
        got_frame = False
        queue_eof = False
        try:
            done, _pending = await asyncio.wait(
                {get_task, producer, restart_task},
                timeout=FFMPEG_READ_TIMEOUT_SECONDS,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if not done:
                return False, False
            if restart_task in done and ingest.restart_event.is_set():
                return False, False
            if get_task in done:
                chunk = (
                    None
                    if get_task.cancelled() or get_task.exception() is not None
                    else get_task.result()
                )
                if chunk is None:
                    queue_eof = True
                else:
                    got_frame = await self._async_feed_mjpeg_chunk(ingest, parser, chunk)
        finally:
            for p in (get_task, restart_task):
                if not p.done():
                    p.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await p

        if producer in done or (queue_eof and producer.done()):
            if producer.cancelled():
                return False, got_frame
            if (prod_exc := producer.exception()) is not None:
                raise prod_exc
            extra = await self._async_consume_mjpeg_return_value(ingest, parser, producer.result())
            return False, (got_frame or extra)
        return (not queue_eof), got_frame

    async def _async_run_mjpeg_tier(self, ingest: _CameraIngest) -> bool:
        """Attempt Tier 2 native MJPEG ingest with clean `FIRST_COMPLETED` pending cleanup."""
        try:
            from homeassistant.components import camera as ha_camera
        except Exception:  # noqa: BLE001
            return False

        queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=MJPEG_QUEUE_MAXSIZE)
        transport = LoopbackMjpegTransport(queue)
        request = LoopbackMjpegRequest(transport)
        parser = MjpegStreamParser()
        got_any_frame = False
        ingest.active_profile = ingest.desired_profile()

        async def _invoke_mjpeg() -> Any:
            try:
                return await ha_camera.async_get_mjpeg_stream(
                    self.hass, cast("web.Request", request), ingest.entity_id
                )
            finally:
                transport.close()

        producer = asyncio.create_task(_invoke_mjpeg())
        try:
            while not ingest.closed and not ingest.restart_event.is_set():
                ingest.active_profile = ingest.desired_profile()
                keep_going, step_got = await self._async_step_mjpeg_queue(
                    ingest, queue, producer, parser
                )
                got_any_frame = got_any_frame or step_got
                if not keep_going:
                    break
            return got_any_frame
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Native MJPEG ingest failed for %s: %s", ingest.entity_id, err)
            return got_any_frame
        finally:
            ingest.active_profile = None
            transport.close()
            if not producer.done():
                producer.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await producer

    async def _async_poll_single_snapshot(
        self, ingest: _CameraIngest, profile: tuple[int, int, str, int]
    ) -> bool:
        target_w, target_h, target_fit, target_rot = profile
        try:
            from homeassistant.components import camera as ha_camera

            image_obj = await ha_camera.async_get_image(
                self.hass, ingest.entity_id, timeout=_SNAPSHOT_TIMEOUT_S
            )
            encoded = await self._async_transcode_bounded(
                partial(
                    transcode_camera_frame,
                    image_obj.content,
                    target_w,
                    target_h,
                    fit=target_fit,
                    rot=target_rot,
                    circular_mask=False,
                    fast_live=True,
                    budget=self._media_budget,
                    image_cache=self._image_cache,
                )
            )
            ingest.publish(encoded, profile, is_baseline_420=True)
            return True
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Snapshot ingest failed for %s: %s", ingest.entity_id, err)
            ingest.publish_error(CameraFetchError(str(err)))
            return False

    async def _async_run_snapshot_tier(self, ingest: _CameraIngest) -> None:
        try:
            while not ingest.closed:
                ingest.restart_event.clear()
                t0 = time.monotonic()
                desired = ingest.desired_profile()
                ingest.active_profile = desired
                target_w, target_h, target_fps, target_fit, target_rot = desired
                if not await self._async_poll_single_snapshot(
                    ingest, (target_w, target_h, target_fit, target_rot)
                ):
                    await asyncio.sleep(1.0)
                    continue
                sleep_for = (1.0 / float(max(MIN_VIDEO_FPS, target_fps))) - (time.monotonic() - t0)
                if sleep_for > _MIN_SLEEP_THRESHOLD_S and not ingest.restart_event.is_set():
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(ingest.restart_event.wait(), timeout=sleep_for)
        finally:
            ingest.active_profile = None

    async def _async_format_for_subscriber(
        self, ingest: _CameraIngest, sub: _CameraSubscriber, frame: bytes
    ) -> bytes:
        if (
            ingest.stream_is_baseline_420
            and not sub.circular_mask
            and (sub.width, sub.height, sub.fit, sub.rot)
            == (ingest.stream_w, ingest.stream_h, ingest.stream_fit, ingest.stream_rot)
        ):
            return frame
        eff_rot = (sub.rot - ingest.stream_rot) % _FULL_CIRCLE_DEG
        cached_dims = (
            self._rtsp_output_dims.get(
                (ingest.entity_id, sub.width, sub.height, sub.fit, sub.rot)
            )
            if sub.fit == "contain"
            else None
        )
        return await self._async_transcode_bounded(
            partial(
                transcode_camera_frame,
                frame,
                sub.width,
                sub.height,
                fit=sub.fit,
                rot=eff_rot,
                circular_mask=sub.circular_mask,
                fast_live=True,
                exact_size=cached_dims,
                budget=self._media_budget,
                image_cache=self._image_cache,
            )
        )

    async def async_get_snapshot(
        self,
        entity_id: str,
        width: int,
        height: int,
        *,
        fit: str = "contain",
        rot: int = 0,
        circular_mask: bool = False,
        max_age_s: float = SNAPSHOT_CACHE_MAX_AGE_SECONDS,
    ) -> tuple[bytes, bool]:
        """Return `(jpeg_bytes, from_warm_ingest)` immediately if warm, else fetch & transcode."""
        target_w, target_h = align16(width), align16(height)
        fit_mode = normalize_fit_mode(fit)
        rot_deg = normalize_rotation(rot)
        use_mask = bool(circular_mask and fit_mode == "fill")

        ingest = self._ingests.get(entity_id)
        if (
            ingest is not None
            and ingest.latest_frame is not None
            and (time.monotonic() - ingest.latest_frame_ts) <= max_age_s
            and not ingest.restart_event.is_set()
            and ingest.stream_w >= target_w
            and ingest.stream_h >= target_h
            and not (fit_mode == "contain" and ingest.stream_fit == "fill")
            and ingest.stream_rot in (rot_deg, 0)
        ):
            sub = _CameraSubscriber(target_w, target_h, 1, fit_mode, rot_deg, use_mask)
            try:
                return await self._async_format_for_subscriber(ingest, sub, ingest.latest_frame), True
            except Exception as err:
                raise CameraTranscodeError(str(err)) from err

        try:
            from homeassistant.components import camera as ha_camera

            image_obj = await ha_camera.async_get_image(
                self.hass, entity_id, timeout=_SNAPSHOT_TIMEOUT_S
            )
        except Exception as err:
            raise CameraFetchError(str(err)) from err

        try:
            jpeg = await self._async_transcode_bounded(
                partial(
                    transcode_camera_frame,
                    image_obj.content,
                    target_w,
                    target_h,
                    fit=fit_mode,
                    rot=rot_deg,
                    circular_mask=use_mask,
                    fast_live=True,
                    budget=self._media_budget,
                    image_cache=self._image_cache,
                )
            )
        except Exception as err:
            raise CameraTranscodeError(str(err)) from err
        return jpeg, False

    async def _async_wait_next_ingest_frame(
        self,
        ingest: _CameraIngest,
        sub: _CameraSubscriber,
        wait_timeout_s: float,
        revoke_ev: asyncio.Event | None = None,
        rev_task: asyncio.Task[bool] | None = None,
    ) -> bytes | None:
        ev = ingest.next_frame_event
        if revoke_ev is None:
            try:
                await asyncio.wait_for(ev.wait(), timeout=wait_timeout_s)
            except TimeoutError as err:
                if (
                    ingest.latest_frame is not None
                    and self._ingest_frame_satisfies_subscriber(ingest, sub)
                ):
                    return await self._async_format_for_subscriber(ingest, sub, ingest.latest_frame)
                if ingest.latest_error is not None:
                    raise CameraFetchError(str(ingest.latest_error)) from err
                return None
        else:
            ev_task = asyncio.create_task(ev.wait())
            owns_rev = rev_task is None
            active_rev = rev_task if rev_task is not None else asyncio.create_task(revoke_ev.wait())
            try:
                done, _pending = await asyncio.wait(
                    {ev_task, active_rev},
                    timeout=wait_timeout_s,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            finally:
                if not ev_task.done():
                    ev_task.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await ev_task
                elif not ev_task.cancelled():
                    ev_task.exception()
                if owns_rev and not active_rev.done():
                    active_rev.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await active_rev
            if revoke_ev.is_set():
                return None
            if not done:
                if (
                    ingest.latest_frame is not None
                    and self._ingest_frame_satisfies_subscriber(ingest, sub)
                ):
                    return await self._async_format_for_subscriber(ingest, sub, ingest.latest_frame)
                if ingest.latest_error is not None:
                    raise CameraFetchError(str(ingest.latest_error))
                return None
        if ingest.latest_frame is None and ingest.latest_error is not None:
            raise CameraFetchError(str(ingest.latest_error)) from ingest.latest_error
        return None

    async def async_iter_stream_frames(
        self,
        entity_id: str,
        width: int,
        height: int,
        *,
        fps: int = 10,
        fit: str = "contain",
        rot: int = 0,
        circular_mask: bool = False,
        wait_timeout_s: float = STREAM_WAIT_TIMEOUT_SECONDS,
        device_id: str = "",
    ) -> AsyncIterator[bytes]:
        """Yield Baseline 4:2:0 JPEG frames for one camera from the shared `_CameraIngest` pool."""
        revoke_ev = self._register_stream_handle(device_id, (entity_id,))
        try:
            ingest, sub = await self._subscribe(
                entity_id, width, height, fps, fit=fit, rot=rot, circular_mask=circular_mask
            )
        except BaseException:
            self._unregister_stream_handle(device_id, revoke_ev)
            raise
        min_interval = 1.0 / float(sub.fps)
        last_seq = 0
        last_emit = 0.0
        rev_task = asyncio.create_task(revoke_ev.wait())
        try:
            while not ingest.closed and not revoke_ev.is_set():
                if (
                    ingest.latest_seq > last_seq
                    and ingest.latest_frame is not None
                    and self._ingest_frame_satisfies_subscriber(ingest, sub)
                ):
                    now = time.monotonic()
                    if last_emit > 0.0 and (now - last_emit) < min_interval * 0.9:
                        await asyncio.sleep(min_interval - (now - last_emit))
                    if revoke_ev.is_set():
                        break
                    frame, last_seq = ingest.latest_frame, ingest.latest_seq
                    if frame is None:
                        continue
                    out_bytes = await self._async_format_for_subscriber(ingest, sub, frame)
                    last_emit = time.monotonic()
                    yield out_bytes
                    continue

                if ingest.latest_frame is None and ingest.latest_error is not None:
                    raise CameraFetchError(str(ingest.latest_error)) from ingest.latest_error

                keepalive = await self._async_wait_next_ingest_frame(
                    ingest, sub, wait_timeout_s, revoke_ev=revoke_ev, rev_task=rev_task
                )
                if keepalive is not None and not revoke_ev.is_set():
                    last_emit = time.monotonic()
                    yield keepalive
        finally:
            if not rev_task.done():
                rev_task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await rev_task
            self._unsubscribe(ingest, sub)
            self._unregister_stream_handle(device_id, revoke_ev)

    async def async_iter_mjpeg_chunks(
        self,
        entity_id: str,
        width: int,
        height: int,
        *,
        fps: int = 10,
        fit: str = "contain",
        rot: int = 0,
        circular_mask: bool = False,
        device_id: str = "",
    ) -> AsyncGenerator[bytes]:
        """Yield multipart MJPEG chunks with exact `Content-Length` headers for HTTP streaming."""
        async for frame in self.async_iter_stream_frames(
            entity_id,
            width,
            height,
            fps=fps,
            fit=fit,
            rot=rot,
            circular_mask=circular_mask,
            device_id=device_id,
        ):
            yield format_mjpeg_chunk(frame)

    def _resolve_grid_labels(self, cams: list[str], overrides: Mapping[str, str]) -> list[str]:
        labels: list[str] = []
        for cam in cams:
            if custom_lbl := str(overrides.get(cam) or "").strip():
                labels.append(custom_lbl)
                continue
            st = self.hass.states.get(cam)
            labels.append(
                resolve_entity_display_name(
                    self.hass,
                    cam,
                    st,
                    fallback=cam.split(".", 1)[-1].replace("_", " ").title(),
                )
            )
        return labels

    async def _async_try_subscribe_grid_slot(
        self, cam: str, quad_dims: tuple[int, int, int], fit_mode: str
    ) -> tuple[tuple[_CameraIngest, _CameraSubscriber] | None, CameraIngestLimitError | None]:
        quad_w, quad_h, target_fps = quad_dims
        try:
            pair = await self._subscribe(
                cam, quad_w, quad_h, target_fps, fit=fit_mode, rot=0, circular_mask=False
            )
            return pair, None
        except CameraIngestLimitError as err:
            _LOGGER.debug("Grid slot %s hit video ingest limit: %s", cam, err)
            return None, err
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Grid slot %s unavailable: %s", cam, err)
            return None, None

    async def _async_subscribe_grid_slots(
        self, cams: list[str], quad_dims: tuple[int, int, int], fit_mode: str
    ) -> tuple[list[tuple[_CameraIngest, _CameraSubscriber] | None], CameraIngestLimitError | None]:
        attached: list[tuple[_CameraIngest, _CameraSubscriber] | None] = []
        limit_err: CameraIngestLimitError | None = None
        try:
            for cam in cams:
                pair, slot_limit_err = await self._async_try_subscribe_grid_slot(
                    cam, quad_dims, fit_mode
                )
                if slot_limit_err is not None:
                    limit_err = slot_limit_err
                attached.append(pair)
        except BaseException:
            for pair in attached:
                if pair is not None:
                    self._unsubscribe(pair[0], pair[1])
            raise
        return attached, limit_err

    def _release_grid_attachments(self, producer: _GridProducer) -> None:
        attached, producer.attached = producer.attached, []
        for pair in attached:
            if pair is not None:
                self._unsubscribe(pair[0], pair[1])

    @staticmethod
    def _build_grid_slot_snapshot(
        producer: _GridProducer, now_mono: float
    ) -> tuple[list[bytes | None], _GridDirtySig]:
        slot_frames: list[bytes | None] = []
        tile_seqs: list[int] = []
        stale_flags: list[bool] = []
        for pair in producer.attached:
            is_fresh = (
                pair is not None
                and pair[0].latest_frame is not None
                and (now_mono - pair[0].latest_frame_ts) <= producer.stale_after_s
                and LatterCameraStreamHub._ingest_frame_satisfies_subscriber(
                    pair[0], pair[1]
                )
            )
            if is_fresh and pair is not None:
                slot_frames.append(pair[0].latest_frame)
                tile_seqs.append(pair[0].latest_seq)
                stale_flags.append(False)
            else:
                slot_frames.append(None)
                tile_seqs.append(0)
                stale_flags.append(True)
        return slot_frames, (tuple(tile_seqs), tuple(stale_flags))

    @staticmethod
    async def _async_wait_grid_slot_events(
        producer: _GridProducer, timeout_s: float
    ) -> None:
        active_ingests = [pair[0] for pair in producer.attached if pair is not None]
        if not active_ingests:
            await asyncio.sleep(timeout_s)
            return
        waiters = [
            asyncio.create_task(ing.next_frame_event.wait()) for ing in active_ingests
        ]
        try:
            await asyncio.wait(
                waiters,
                timeout=timeout_s,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            for p in waiters:
                if not p.done():
                    p.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await p

    async def _async_compose_grid_bounded(
        self, slot_frames: list[bytes | None], producer: _GridProducer
    ) -> bytes:
        ingest_w, ingest_h = compute_grid_ingest_size(
            producer.out_w, producer.out_h, producer.fit_mode
        )
        exact_sizes = (
            [
                self._rtsp_output_dims.get(
                    (cam, ingest_w, ingest_h, producer.fit_mode, 0)
                )
                for cam in producer.cams
            ]
            if producer.fit_mode == "contain"
            else None
        )
        async with self._media_budget.acquire_async("grid"):
            out: bytes = await self.hass.async_add_executor_job(
                partial(
                    compose_grid_frame,
                    slot_frames,
                    list(producer.labels),
                    producer.out_w,
                    producer.out_h,
                    fit=producer.fit_mode,
                    exact_sizes=exact_sizes,
                    budget=self._media_budget,
                )
            )
            return out

    async def _async_run_grid_producer(self, producer: _GridProducer) -> None:
        interval = 1.0 / float(producer.fps)
        try:
            first_deadline = time.monotonic() + _GRID_FIRST_FRAME_CAP_S
            while (
                not producer.closed
                and producer.attached
                and not any(
                    pair is not None
                    and pair[0].latest_frame is not None
                    and self._ingest_frame_satisfies_subscriber(pair[0], pair[1])
                    for pair in producer.attached
                )
            ):
                rem = first_deadline - time.monotonic()
                if rem <= _MIN_SLEEP_THRESHOLD_S:
                    break
                await self._async_wait_grid_slot_events(producer, rem)

            while not producer.closed:
                t0 = time.monotonic()
                slot_frames, dirty_sig = self._build_grid_slot_snapshot(producer, t0)
                if (
                    producer.latest_frame is not None
                    and dirty_sig == producer.last_dirty_sig
                ):
                    await self._async_wait_grid_slot_events(producer, interval)
                    continue
                jpeg_bytes = await self._async_compose_grid_bounded(
                    slot_frames, producer
                )
                if producer.closed:
                    return
                producer.publish(jpeg_bytes, dirty_sig)
                sleep_for = interval - (time.monotonic() - t0)
                if sleep_for > _MIN_SLEEP_THRESHOLD_S:
                    await asyncio.sleep(sleep_for)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Grid producer loop ended for %s: %s", producer.cams, err)
            producer.publish_error(err)
        finally:
            producer.closed = True
            if self._grid_producers.get(producer.key) is producer:
                self._grid_producers.pop(producer.key, None)
            self._release_grid_attachments(producer)
            prev = producer.next_frame_event
            producer.next_frame_event = asyncio.Event()
            prev.set()
            grid_lock = self._grid_locks.get(producer.key)
            if (
                grid_lock is not None
                and not grid_lock.locked()
                and producer.key not in self._grid_producers
            ):
                self._grid_locks.pop(producer.key, None)

    async def _subscribe_grid(
        self,
        cams: tuple[str, ...],
        labels: tuple[str, ...],
        out_w: int,
        out_h: int,
        target_fps: int,
        fit_mode: str,
        stale_after_s: float,
    ) -> tuple[_GridProducer, object]:
        key: _GridProducerKey = (cams, out_w, out_h, target_fps, fit_mode, labels)
        grid_lock = self._grid_locks.setdefault(key, asyncio.Lock())
        token = object()
        try:
            async with grid_lock:
                producer = self._grid_producers.get(key)
                if producer is not None and not producer.closed:
                    producer.subscribers.add(token)
                    return producer, token

                if (
                    len(self._grid_producers) + self._grid_reservations
                ) >= _MAX_CONCURRENT_GRID_PRODUCERS:
                    raise CameraIngestLimitError(
                        f"Maximum concurrent grid streams ({_MAX_CONCURRENT_GRID_PRODUCERS}) reached"
                    )

                self._grid_reservations += 1
                try:
                    quad_w, quad_h = compute_grid_ingest_size(out_w, out_h, fit_mode)
                    attached, limit_err = await self._async_subscribe_grid_slots(
                        list(cams), (quad_w, quad_h, target_fps), fit_mode
                    )
                    active_ingests = [pair[0] for pair in attached if pair is not None]
                    if not active_ingests and limit_err is not None:
                        raise limit_err

                    producer = _GridProducer(
                        key=key,
                        cams=cams,
                        labels=labels,
                        out_w=out_w,
                        out_h=out_h,
                        fps=target_fps,
                        fit_mode=fit_mode,
                        stale_after_s=stale_after_s,
                        attached=attached,
                    )
                    producer.subscribers.add(token)
                    self._grid_producers[key] = producer
                finally:
                    self._grid_reservations -= 1
                producer.task = self.hass.async_create_background_task(
                    self._async_run_grid_producer(producer),
                    name=f"latter_camera_grid_{out_w}x{out_h}_{len(cams)}",
                )
                return producer, token
        except BaseException:
            if not grid_lock.locked() and key not in self._grid_producers:
                self._grid_locks.pop(key, None)
            raise

    async def _async_stop_grid_producer(self, producer: _GridProducer) -> None:
        producer.closed = True
        if self._grid_producers.get(producer.key) is producer:
            self._grid_producers.pop(producer.key, None)
        task, producer.task = producer.task, None
        if task is not None and not task.done() and task is not asyncio.current_task():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        self._release_grid_attachments(producer)
        prev = producer.next_frame_event
        producer.next_frame_event = asyncio.Event()
        prev.set()

    async def _async_unsubscribe_grid(
        self, producer: _GridProducer, token: object
    ) -> None:
        grid_lock = self._grid_locks.get(producer.key)
        if grid_lock is None:
            producer.subscribers.discard(token)
            if not producer.subscribers and not producer.closed:
                await self._async_stop_grid_producer(producer)
            return
        async with grid_lock:
            producer.subscribers.discard(token)
            if not producer.subscribers and not producer.closed:
                await self._async_stop_grid_producer(producer)
        if not grid_lock.locked() and producer.key not in self._grid_producers:
            self._grid_locks.pop(producer.key, None)

    async def async_get_grid_snapshot(
        self,
        entity_ids: list[str],
        width: int,
        height: int,
        *,
        fit: str = "contain",
        label_overrides: Mapping[str, str] | None = None,
    ) -> tuple[bytes, bool]:
        """Fetch up to 4 camera snapshots concurrently and compose one 2x2 Baseline 4:2:0 JPEG."""
        cams = [c.strip() for c in entity_ids if c and c.strip()][:_MAX_GRID_SLOTS]
        if not cams:
            raise CameraFetchError("No cameras configured for grid snapshot")
        out_w, out_h = align16(width), align16(height)
        fit_mode = normalize_fit_mode(fit)
        labels = self._resolve_grid_labels(cams, label_overrides or {})
        ingest_w, ingest_h = compute_grid_ingest_size(out_w, out_h, fit_mode)

        results = await asyncio.gather(
            *(
                self.async_get_snapshot(cid, ingest_w, ingest_h, fit=fit_mode)
                for cid in cams
            ),
            return_exceptions=True,
        )
        slot_frames: list[bytes | None] = []
        any_ok = False
        any_warm = False
        first_err: Exception | None = None
        for res in results:
            if isinstance(res, BaseException):
                slot_frames.append(None)
                if isinstance(res, Exception) and first_err is None:
                    first_err = res
            else:
                jpeg_bytes, from_warm = res
                slot_frames.append(jpeg_bytes)
                any_ok = True
                any_warm = any_warm or from_warm
        if not any_ok:
            raise CameraFetchError(
                str(first_err) if first_err is not None else "All grid cameras unavailable"
            )

        exact_sizes = (
            [
                self._rtsp_output_dims.get((cam, ingest_w, ingest_h, fit_mode, 0))
                for cam in cams
            ]
            if fit_mode == "contain"
            else None
        )
        try:
            async with self._media_budget.acquire_async("grid"):
                out: bytes = await self.hass.async_add_executor_job(
                    partial(
                        compose_grid_frame,
                        slot_frames,
                        labels,
                        out_w,
                        out_h,
                        fit=fit_mode,
                        exact_sizes=exact_sizes,
                        budget=self._media_budget,
                    )
                )
        except Exception as err:
            raise CameraTranscodeError(str(err)) from err
        return out, any_warm

    @staticmethod
    async def _async_wait_next_grid_frame(
        producer: _GridProducer,
        wait_timeout_s: float,
        revoke_ev: asyncio.Event | None = None,
        rev_task: asyncio.Task[bool] | None = None,
    ) -> bytes | None:
        ev = producer.next_frame_event
        if revoke_ev is None:
            try:
                await asyncio.wait_for(ev.wait(), timeout=wait_timeout_s)
            except TimeoutError as err:
                if producer.latest_frame is not None:
                    return producer.latest_frame
                if producer.latest_error is not None:
                    raise CameraFetchError(str(producer.latest_error)) from err
                return None
        else:
            ev_task = asyncio.create_task(ev.wait())
            owns_rev = rev_task is None
            active_rev = rev_task if rev_task is not None else asyncio.create_task(revoke_ev.wait())
            try:
                done, _pending = await asyncio.wait(
                    {ev_task, active_rev},
                    timeout=wait_timeout_s,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            finally:
                if not ev_task.done():
                    ev_task.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await ev_task
                elif not ev_task.cancelled():
                    ev_task.exception()
                if owns_rev and not active_rev.done():
                    active_rev.cancel()
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await active_rev
            if revoke_ev.is_set():
                return None
            if not done:
                if producer.latest_frame is not None:
                    return producer.latest_frame
                if producer.latest_error is not None:
                    raise CameraFetchError(str(producer.latest_error))
                return None
        if producer.latest_frame is None and producer.latest_error is not None:
            raise CameraFetchError(str(producer.latest_error)) from producer.latest_error
        return None

    async def async_iter_grid_frames(
        self,
        entity_ids: list[str],
        width: int,
        height: int,
        *,
        fps: int = 5,
        fit: str = "contain",
        stale_after_s: float = GRID_STALE_FRAME_SECONDS,
        label_overrides: Mapping[str, str] | None = None,
        wait_timeout_s: float = STREAM_WAIT_TIMEOUT_SECONDS,
        device_id: str = "",
    ) -> AsyncIterator[bytes]:
        """Subscribe to a shared 2x2 grid producer and yield composited Baseline JPEG frames."""
        cams = tuple(c.strip() for c in entity_ids if c and c.strip())[:_MAX_GRID_SLOTS]
        out_w, out_h = align16(width), align16(height)
        target_fps = normalize_fps(fps, default=5)
        fit_mode = normalize_fit_mode(fit)
        labels = tuple(self._resolve_grid_labels(list(cams), label_overrides or {}))

        revoke_ev = self._register_stream_handle(device_id, cams)
        try:
            producer, token = await self._subscribe_grid(
                cams, labels, out_w, out_h, target_fps, fit_mode, stale_after_s
            )
        except BaseException:
            self._unregister_stream_handle(device_id, revoke_ev)
            raise
        last_seq = 0
        rev_task = asyncio.create_task(revoke_ev.wait())
        try:
            while not producer.closed and not revoke_ev.is_set():
                if producer.latest_seq > last_seq and producer.latest_frame is not None:
                    frame, last_seq = producer.latest_frame, producer.latest_seq
                    yield frame
                    continue
                if producer.latest_frame is None and producer.latest_error is not None:
                    raise CameraFetchError(
                        str(producer.latest_error)
                    ) from producer.latest_error
                keepalive = await self._async_wait_next_grid_frame(
                    producer, wait_timeout_s, revoke_ev=revoke_ev, rev_task=rev_task
                )
                if keepalive is not None and not revoke_ev.is_set():
                    yield keepalive
        finally:
            if not rev_task.done():
                rev_task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await rev_task
            await self._async_unsubscribe_grid(producer, token)
            self._unregister_stream_handle(device_id, revoke_ev)

    async def async_iter_grid_mjpeg_chunks(
        self,
        entity_ids: list[str],
        width: int,
        height: int,
        *,
        fps: int = 5,
        fit: str = "contain",
        label_overrides: Mapping[str, str] | None = None,
        device_id: str = "",
    ) -> AsyncGenerator[bytes]:
        """Yield multipart MJPEG chunks for the server-side 2x2 camera grid."""
        async for frame in self.async_iter_grid_frames(
            entity_ids,
            width,
            height,
            fps=fps,
            fit=fit,
            label_overrides=label_overrides,
            device_id=device_id,
        ):
            yield format_mjpeg_chunk(frame)


def get_camera_stream_hub(
    hass: HomeAssistant, *, site_id: str = DEFAULT_SITE_ID
) -> LatterCameraStreamHub:
    """Return (or lazily create) the singleton `LatterCameraStreamHub` on `LatterDomainData`."""
    domain_data = get_domain_data(hass)
    hub = domain_data.camera_hub
    if not isinstance(hub, LatterCameraStreamHub):
        site = get_site_runtime(hass, site_id)
        hub = LatterCameraStreamHub(
            hass,
            media_budget=site.media_budget,
            image_cache=site.image_cache,
        )
        domain_data.camera_hub = hub
    return hub


async def async_shutdown_camera_stream_hub(hass: HomeAssistant) -> None:
    """Shut down and remove the singleton `LatterCameraStreamHub` on integration unload."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    hub = domain_data.camera_hub
    domain_data.camera_hub = None
    if isinstance(hub, LatterCameraStreamHub):
        await hub.async_shutdown()
