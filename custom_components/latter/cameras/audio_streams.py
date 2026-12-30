"""Per-hass camera audio subprocess registry, semaphore, and lifecycle manager."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
import logging
from typing import Final

from homeassistant.core import HomeAssistant

from ..hub_registry import get_domain_data, peek_domain_data
from ..media_cache import MediaBudgetManager
from ..protocol_specs import STUDIO_LIMITS
from ..site_runtime import get_site_runtime
from .transcode import async_terminate_ffmpeg_process

_LOGGER = logging.getLogger(__name__)

MAX_CONCURRENT_AUDIO_STREAMS: Final[int] = int(
    STUDIO_LIMITS["camera_audio_streams_max"]
)
AUDIO_PREV_PROC_TERM_TIMEOUT_S: Final[float] = 1.5
AUDIO_SEM_ACQUIRE_TIMEOUT_S: Final[float] = 0.25


class CameraAudioStreamManager:
    """Own per-hass FFmpeg camera audio subprocesses, per-device locks, and shared media budget."""

    def __init__(
        self,
        max_concurrent: int = MAX_CONCURRENT_AUDIO_STREAMS,
        *,
        media_budget: MediaBudgetManager | None = None,
    ) -> None:
        """Initialize the per-hass camera audio stream manager."""
        self._media_budget = (
            media_budget
            if media_budget is not None
            else MediaBudgetManager(max_audio=max(1, int(max_concurrent)))
        )
        self._active: dict[
            str, tuple[asyncio.subprocess.Process, Callable[[], None] | None]
        ] = {}
        self._device_locks: dict[str, asyncio.Lock] = {}

    def has_active_stream(self, subentry_id: str) -> bool:
        """Return True when `subentry_id` currently owns an active audio subprocess."""
        return subentry_id in self._active

    def _lock_for(self, subentry_id: str) -> asyncio.Lock:
        return self._device_locks.setdefault(subentry_id, asyncio.Lock())

    @staticmethod
    def _invoke_on_ended(on_ended: Callable[[], None] | None) -> None:
        if on_ended is None:
            return
        try:
            on_ended()
        except Exception:
            _LOGGER.warning("Camera audio on_ended callback failed", exc_info=True)

    async def async_stop_device(
        self,
        subentry_id: str,
        *,
        timeout_s: float = AUDIO_PREV_PROC_TERM_TIMEOUT_S,
        invoke_on_ended: bool = False,
    ) -> bool:
        """Stop and reap any active camera audio subprocess owned by `subentry_id`."""
        if not subentry_id:
            return False
        lock = self._lock_for(subentry_id)
        async with lock:
            entry = self._active.pop(subentry_id, None)
            if entry is None:
                return False
            proc, on_ended = entry
            await async_terminate_ffmpeg_process(proc, timeout_s)
        if invoke_on_ended:
            self._invoke_on_ended(on_ended)
        if not lock.locked() and subentry_id not in self._active:
            self._device_locks.pop(subentry_id, None)
        return True

    async def async_acquire_slot(
        self, timeout_s: float = AUDIO_SEM_ACQUIRE_TIMEOUT_S
    ) -> bool:
        """Acquire one global FFmpeg camera audio slot within `timeout_s`, returning False if full."""
        return await self._media_budget.async_acquire("audio", timeout_s=timeout_s)

    def release_slot(self) -> None:
        """Release one previously acquired global FFmpeg camera audio slot."""
        self._media_budget.release("audio")

    async def async_register_process(
        self,
        subentry_id: str,
        proc: asyncio.subprocess.Process,
        *,
        on_ended: Callable[[], None] | None = None,
    ) -> None:
        """Atomically replace any tracked audio subprocess for `subentry_id` with `proc`."""
        lock = self._lock_for(subentry_id)
        async with lock:
            prev = self._active.get(subentry_id)
            self._active[subentry_id] = (proc, on_ended)
            if prev is not None and prev[0] is not proc:
                await async_terminate_ffmpeg_process(
                    prev[0], AUDIO_PREV_PROC_TERM_TIMEOUT_S
                )

    async def async_finish_process(
        self,
        subentry_id: str,
        proc: asyncio.subprocess.Process | None,
        *,
        timeout_s: float = 3.0,
    ) -> None:
        """Unregister `proc` (if still current), terminate it, and invoke its `on_ended` callback."""
        on_ended: Callable[[], None] | None = None
        lock = self._lock_for(subentry_id)
        async with lock:
            cur = self._active.get(subentry_id)
            if cur is not None and cur[0] is proc:
                self._active.pop(subentry_id, None)
                on_ended = cur[1]
        if proc is not None:
            await async_terminate_ffmpeg_process(proc, timeout_s)
        self._invoke_on_ended(on_ended)
        if not lock.locked() and subentry_id not in self._active:
            self._device_locks.pop(subentry_id, None)

    async def async_shutdown(
        self, timeout_s: float = AUDIO_PREV_PROC_TERM_TIMEOUT_S
    ) -> None:
        """Terminate all active FFmpeg camera audio subprocesses across all Devices."""
        entries = list(self._active.items())
        self._active.clear()
        for _sub_id, (proc, on_ended) in entries:
            with contextlib.suppress(OSError, ProcessLookupError, TimeoutError):
                await async_terminate_ffmpeg_process(proc, timeout_s)
            self._invoke_on_ended(on_ended)
        self._device_locks.clear()


def get_camera_audio_manager(hass: HomeAssistant) -> CameraAudioStreamManager:
    """Return (or lazily create) the per-hass `CameraAudioStreamManager` on `LatterDomainData`."""
    domain_data = get_domain_data(hass)
    mgr = domain_data.camera_audio_manager
    if not isinstance(mgr, CameraAudioStreamManager):
        mgr = CameraAudioStreamManager(
            media_budget=get_site_runtime(hass).media_budget
        )
        domain_data.camera_audio_manager = mgr
    return mgr


async def async_stop_device_audio(
    hass: HomeAssistant, subentry_id: str, *, invoke_on_ended: bool = False
) -> bool:
    """Stop any active FFmpeg camera audio stream for `subentry_id` on `hass`."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return False
    mgr = domain_data.camera_audio_manager
    if not isinstance(mgr, CameraAudioStreamManager):
        return False
    return await mgr.async_stop_device(
        subentry_id, invoke_on_ended=invoke_on_ended
    )


async def async_shutdown_doorbell_streams(
    hass: HomeAssistant | None = None,
) -> None:
    """Terminate all active FFmpeg camera audio subprocesses on unload or HA stop."""
    if hass is None:
        return
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    mgr = domain_data.camera_audio_manager
    domain_data.camera_audio_manager = None
    if isinstance(mgr, CameraAudioStreamManager):
        await mgr.async_shutdown()
