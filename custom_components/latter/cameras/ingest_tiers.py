"""Camera ingest tier runners (RTSP FFmpeg, native MJPEG loopback, snapshot polling, and subscriber formatting)."""

from __future__ import annotations

import asyncio
import contextlib
from functools import partial
import logging
import time
from typing import TYPE_CHECKING, Any, Final, cast

if TYPE_CHECKING:
    from aiohttp import web
    from homeassistant.core import HomeAssistant

    from ..media_cache import ImageCacheStore, MediaBudgetManager

from .transcode import (
    DEFAULT_CAMERA_ROI,
    FFMPEG_READ_CHUNK_BYTES,
    FFMPEG_READ_TIMEOUT_SECONDS,
    MAX_RTSP_EMPTY_RETRIES,
    MIN_ALIGNED_DIM,
    MIN_VIDEO_FPS,
    MJPEG_QUEUE_MAXSIZE,
    SNAPSHOT_PRIMER_TIMEOUT_SECONDS,
    CameraFetchError,
    CameraIngest as _CameraIngest,
    CameraSubscriber as _CameraSubscriber,
    LoopbackMjpegRequest,
    LoopbackMjpegTransport,
    MjpegStreamParser,
    build_ffmpeg_video_cmd,
    inspect_jpeg_header,
    transcode_camera_frame,
)

_LOGGER = logging.getLogger(__name__)
_MACROBLOCK_ALIGN: Final[int] = 16
_FULL_CIRCLE_DEG: Final[int] = 360
_SNAPSHOT_TIMEOUT_S: Final[int] = 8
_MIN_SLEEP_THRESHOLD_S: Final[float] = 0.005
_TIER_RETRY_BACKOFF_S: Final[float] = 0.5
_PRIMER_UNCACHED_GRACE_S: Final[float] = 0.04


class CameraIngestRunner:
    """Three-tier camera ingest runner (RTSP FFmpeg -> native MJPEG -> snapshot) and per-subscriber ROI formatter."""

    hass: HomeAssistant
    _media_budget: MediaBudgetManager
    _image_cache: ImageCacheStore | None
    _ingests: dict[str, _CameraIngest]
    _rtsp_output_dims: dict[tuple[str, int, int, str, int], tuple[int, int]]

    async def _async_transcode_bounded(self, fn: Any) -> bytes:
        raise NotImplementedError

    async def _async_resolve_ffmpeg_binary(self) -> str | None:
        raise NotImplementedError

    async def _async_resolve_ingest_stream_source(self, ingest: _CameraIngest) -> str | None:
        raise NotImplementedError

    async def _async_terminate_proc(self, proc: asyncio.subprocess.Process | None) -> None:
        raise NotImplementedError

    def _spawn_proc_reaper(
        self, entity_id: str, proc: asyncio.subprocess.Process | None
    ) -> None:
        raise NotImplementedError

    @staticmethod
    def _cancel_ingest_primes(ingest: _CameraIngest) -> list[asyncio.Task[None]]:
        raise NotImplementedError

    def _record_rtsp_output_dims(
        self, entity_id: str, frame_profile: tuple[int, int, str, int], frame: bytes
    ) -> None:
        raise NotImplementedError

    @staticmethod
    def _ingest_has_frame_for_profile(
        ingest: _CameraIngest, frame_profile: tuple[int, int, str, int]
    ) -> bool:
        raise NotImplementedError

    async def _async_prime_snapshot(
        self,
        ingest: _CameraIngest,
        profile: tuple[int, int, str, int],
        live_seq_at_start: int | None = None,
    ) -> None:
        """Publish a fast warm snapshot primer while RTSP FFmpeg starts up."""
        width, height, fit, rot = profile
        expected_live_seq = (
            ingest.live_seq if live_seq_at_start is None else live_seq_at_start
        )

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
            cached_dims = self._rtsp_output_dims.get(
                (ingest.entity_id, width, height, fit, rot)
            )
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
                ingest,
                ffmpeg_bin,
                stream_url,
                (target_w, target_h, target_fps, target_fit, target_rot),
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
        """Run the 3-tier camera ingest state machine (RTSP -> MJPEG -> Snapshot) until closed."""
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
        """Read Baseline 4:2:0 JPEG frames from FFmpeg stdout until EOF, timeout, or profile restart."""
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
        """Spawn FFmpeg RTSP -> MJPEG ingest process and stream frames until exit or restart."""
        width, height, fps, fit, rot = full_profile
        cmd = build_ffmpeg_video_cmd(
            ffmpeg_bin, stream_url, width, height, fps, fit=fit, rot=rot
        )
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

    async def _async_publish_upstream_jpeg(
        self, ingest: _CameraIngest, raw_frame: bytes
    ) -> None:
        """Publish a native MJPEG frame directly when compatible or transcode under `MediaBudgetManager`."""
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
        self,
        ingest: _CameraIngest,
        parser: MjpegStreamParser,
        raw_chunk: bytes,
    ) -> bool:
        got_frame = False
        for frame in parser.feed(raw_chunk):
            ingest.source_tier = "mjpeg"
            got_frame = True
            await self._async_publish_upstream_jpeg(ingest, frame)
        return got_frame

    async def _async_consume_mjpeg_return_value(
        self,
        ingest: _CameraIngest,
        parser: MjpegStreamParser,
        result: Any,
    ) -> bool:
        if result is None:
            return False
        got_frame = False
        if hasattr(result, "__aiter__"):
            async for raw_chunk in result:
                if ingest.closed or ingest.restart_event.is_set():
                    break
                got_frame = (
                    await self._async_feed_mjpeg_chunk(ingest, parser, bytes(raw_chunk))
                    or got_frame
                )
            return got_frame
        if hasattr(result, "content") and hasattr(result.content, "iter_chunked"):
            async for raw_chunk in result.content.iter_chunked(FFMPEG_READ_CHUNK_BYTES):
                if ingest.closed or ingest.restart_event.is_set():
                    break
                got_frame = (
                    await self._async_feed_mjpeg_chunk(ingest, parser, bytes(raw_chunk))
                    or got_frame
                )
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
        restart_task: asyncio.Task[bool] = asyncio.create_task(
            ingest.restart_event.wait()
        )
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
            extra = await self._async_consume_mjpeg_return_value(
                ingest, parser, producer.result()
            )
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
                sleep_for = (1.0 / float(max(MIN_VIDEO_FPS, target_fps))) - (
                    time.monotonic() - t0
                )
                if (
                    sleep_for > _MIN_SLEEP_THRESHOLD_S
                    and not ingest.restart_event.is_set()
                ):
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(
                            ingest.restart_event.wait(), timeout=sleep_for
                        )
        finally:
            ingest.active_profile = None

    async def _async_format_for_subscriber(
        self, ingest: _CameraIngest, sub: _CameraSubscriber, frame: bytes
    ) -> bytes:
        has_roi = sub.roi != DEFAULT_CAMERA_ROI
        if (
            ingest.stream_is_baseline_420
            and not sub.circular_mask
            and not has_roi
            and (sub.width, sub.height, sub.fit, sub.rot)
            == (ingest.stream_w, ingest.stream_h, ingest.stream_fit, ingest.stream_rot)
        ):
            return frame
        eff_rot = (sub.rot - ingest.stream_rot) % _FULL_CIRCLE_DEG
        cached_dims = (
            self._rtsp_output_dims.get(
                (ingest.entity_id, sub.width, sub.height, sub.fit, sub.rot)
            )
            if sub.fit == "contain" and not has_roi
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
                roi=sub.roi,
                budget=self._media_budget,
                image_cache=self._image_cache,
            )
        )
