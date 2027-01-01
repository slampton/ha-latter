"""Shared 2x2 camera grid producer, dirty-signature compositor, and snapshot/MJPEG stream iterators."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Mapping
import contextlib
from dataclasses import dataclass, field
from functools import partial
import logging
import time
from typing import TYPE_CHECKING, Final

from .capabilities import resolve_camera_label
from .transcode import (
    GRID_STALE_FRAME_SECONDS,
    STREAM_WAIT_TIMEOUT_SECONDS,
    CameraFetchError,
    CameraIngest as _CameraIngest,
    CameraIngestLimitError,
    CameraSubscriber as _CameraSubscriber,
    CameraTranscodeError,
    align16,
    compose_grid_frame,
    compute_grid_ingest_size,
    normalize_fit_mode,
    normalize_fps,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..media_cache import MediaBudgetManager

_LOGGER = logging.getLogger(__name__)
_MAX_GRID_SLOTS: Final[int] = 4
_MAX_CONCURRENT_GRID_PRODUCERS: Final[int] = 4
_MAX_CONCURRENT_GRID_COMPOSES: Final[int] = 2
_MIN_SLEEP_THRESHOLD_S: Final[float] = 0.005
_GRID_FIRST_FRAME_CAP_S: Final[float] = 1.5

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


async def _async_wait_grid_slot_events(producer: _GridProducer, timeout_s: float) -> None:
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


class CameraGridComposer:
    """Shared 2x2 camera grid producer, dirty-signature compositor, and snapshot/MJPEG iterators."""

    hass: HomeAssistant
    _media_budget: MediaBudgetManager
    _grid_producers: dict[_GridProducerKey, _GridProducer]
    _grid_reservations: int
    _grid_locks: dict[_GridProducerKey, asyncio.Lock]
    _rtsp_output_dims: dict[tuple[str, int, int, str, int], tuple[int, int]]

    async def _subscribe(
        self,
        entity_id: str,
        width: int,
        height: int,
        fps: int,
        *,
        fit: str = "contain",
        rot: int = 0,
        circular_mask: bool = False,
    ) -> tuple[_CameraIngest, _CameraSubscriber]:
        raise NotImplementedError

    def _unsubscribe(self, ingest: _CameraIngest, sub: _CameraSubscriber) -> None:
        raise NotImplementedError

    @staticmethod
    def _ingest_frame_satisfies_subscriber(
        ingest: _CameraIngest, sub: _CameraSubscriber
    ) -> bool:
        raise NotImplementedError

    def _register_stream_handle(
        self, device_id: str, cameras: tuple[str, ...] | list[str] | set[str] = ()
    ) -> asyncio.Event:
        raise NotImplementedError

    def _unregister_stream_handle(
        self, device_id: str, revoke_ev: asyncio.Event
    ) -> None:
        raise NotImplementedError

    async def async_get_snapshot(
        self,
        entity_id: str,
        width: int,
        height: int,
        *,
        fit: str = "contain",
        rot: int = 0,
        circular_mask: bool = False,
    ) -> tuple[bytes, bool]:
        raise NotImplementedError

    def _resolve_grid_labels(
        self, cams: list[str], overrides: Mapping[str, str]
    ) -> list[str]:
        return [resolve_camera_label(self.hass, cam, overrides) for cam in cams]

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
        self,
        cams: list[str],
        quad_dims: tuple[int, int, int],
        fit_mode: str,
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

    def _build_grid_slot_snapshot(
        self, producer: _GridProducer, now_mono: float
    ) -> tuple[list[bytes | None], _GridDirtySig]:
        slot_frames: list[bytes | None] = []
        tile_seqs: list[int] = []
        stale_flags: list[bool] = []
        for pair in producer.attached:
            is_fresh = (
                pair is not None
                and pair[0].latest_frame is not None
                and (now_mono - pair[0].latest_frame_ts) <= producer.stale_after_s
                and self._ingest_frame_satisfies_subscriber(pair[0], pair[1])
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
                await _async_wait_grid_slot_events(producer, rem)

            while not producer.closed:
                t0 = time.monotonic()
                slot_frames, dirty_sig = self._build_grid_slot_snapshot(producer, t0)
                if (
                    producer.latest_frame is not None
                    and dirty_sig == producer.last_dirty_sig
                ):
                    await _async_wait_grid_slot_events(producer, interval)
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
            active_rev = (
                rev_task if rev_task is not None else asyncio.create_task(revoke_ev.wait())
            )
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
    ) -> AsyncGenerator[bytes]:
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
