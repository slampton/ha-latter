"""Per-Device doorbell intercom session and alert/notification state collaborator."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import time
from typing import TYPE_CHECKING, Final

from homeassistant.core import callback

from ..const import (
    CONF_DOORBELL_NOISE_REDUCTION,
    DEFAULT_DOORBELL_NOISE_REDUCTION,
    EVENT_LATTER,
    normalize_noise_reduction,
)
from ..protocol_specs import PROTOCOL_LIMITS

if TYPE_CHECKING:
    from .core import LatterCoordinator

_MIN_ALERT_DURATION_S: Final = PROTOCOL_LIMITS["notify_duration_min_s"]
_MAX_ALERT_DURATION_S: Final = PROTOCOL_LIMITS["notify_duration_max_s"]
_DEFAULT_ALERT_DURATION_S: Final = PROTOCOL_LIMITS["notify_duration_default_s"]


class IntercomSession:
    """Owns doorbell intercom state, ring listeners/cooldowns, and alert/notification state."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize doorbell intercom and alert state for `coord`."""
        self._coord = coord
        self.alert_id: int = 0
        self.alert_title: str = ""
        self.alert_message: str = ""
        self.alert_priority: str = "normal"
        self.alert_duration: int = _DEFAULT_ALERT_DURATION_S
        self.alert_chime: bool = True
        self.alert_camera_url: str = ""
        self.alert_camera_entity: str = ""
        self.active_carousel_camera: str = ""
        self.doorbell_talk_state: str = "idle"
        self.doorbell_talk_lock: asyncio.Lock = asyncio.Lock()
        self.doorbell_reply_task: asyncio.Task[object] | None = None
        self.doorbell_reply_resume_listen: bool = False
        self.doorbell_saved_speaker_vol: tuple[str, float] | None = None
        self.doorbell_noise_reduction: str = normalize_noise_reduction(
            coord.get_opt(
                CONF_DOORBELL_NOISE_REDUCTION, DEFAULT_DOORBELL_NOISE_REDUCTION
            )
        )
        self.doorbell_ring_map: dict[str, str] = {}
        self.doorbell_ring_cooldown_until: dict[str, float] = {}
        self._unsub_doorbell_ring_state: Callable[[], None] | None = None
        self._unsub_doorbell_listen_watchdog: Callable[[], None] | None = None

    @callback
    def refresh_noise_reduction(self) -> None:
        """Re-read normalized doorbell noise reduction level from options."""
        self.doorbell_noise_reduction = normalize_noise_reduction(
            self._coord.get_opt(
                CONF_DOORBELL_NOISE_REDUCTION, DEFAULT_DOORBELL_NOISE_REDUCTION
            )
        )

    @callback
    def set_doorbell_ring_map(self, ring_map: dict[str, str]) -> None:
        """Replace the ring-sensor-to-camera mapping."""
        self.doorbell_ring_map = ring_map

    @callback
    def replace_doorbell_ring_unsub(
        self, unsub: Callable[[], None] | None
    ) -> None:
        """Cancel any prior doorbell ring state listener and store `unsub`."""
        if self._unsub_doorbell_ring_state is not None:
            self._unsub_doorbell_ring_state()
        self._unsub_doorbell_ring_state = unsub

    @callback
    def cancel_doorbell_listen_watchdog(self) -> None:
        """Cancel any pending doorbell listen-connect watchdog timer."""
        if self._unsub_doorbell_listen_watchdog is not None:
            self._unsub_doorbell_listen_watchdog()
            self._unsub_doorbell_listen_watchdog = None

    @callback
    def schedule_doorbell_listen_watchdog(
        self, unsub: Callable[[], None]
    ) -> None:
        """Arm a doorbell listen-connect watchdog timer."""
        self.cancel_doorbell_listen_watchdog()
        self._unsub_doorbell_listen_watchdog = unsub

    async def async_dismiss_alert(self) -> None:
        """Dismiss any active ringing alarm/timer/alert on the Device."""
        await self._coord.async_send_device_command("dismiss_ringing")

    @callback
    def async_dispatch_notification(
        self,
        title: str,
        message: str,
        priority: str = "normal",
        duration: int = _DEFAULT_ALERT_DURATION_S,
        chime: bool = True,
        camera_entity: str | None = None,
    ) -> None:
        """Update live alert fields, build optional camera snapshot URL, and fire `EVENT_LATTER`."""
        self.alert_id += 1
        self.alert_title = title.strip() or "Notification"
        self.alert_message = message.strip()
        self.alert_priority = priority.strip().lower() or "normal"
        self.alert_duration = max(
            _MIN_ALERT_DURATION_S, min(_MAX_ALERT_DURATION_S, int(duration))
        )
        self.alert_chime = bool(chime)
        clean_cam = str(camera_entity or "").strip()
        self.alert_camera_entity = clean_cam
        self.alert_camera_url = (
            self._coord.transport.build_camera_snapshot_url(
                clean_cam, cache_bust=f"{self.alert_id}_{int(time.time())}"
            )
            if clean_cam
            else ""
        )
        self._coord.hass.bus.async_fire(
            EVENT_LATTER,
            {
                "type": "notification_dispatched",
                "device_slug": self._coord.device_slug,
                "title": self.alert_title,
                "message": self.alert_message,
                "priority": self.alert_priority,
                "camera_entity": self.alert_camera_entity,
            },
        )
        self._coord.schedule_persist_runtime_state()

    @callback
    def cleanup(self) -> None:
        """Cancel reply tasks, watchdogs, and ring listeners on coordinator unload."""
        self.doorbell_ring_cooldown_until.clear()
        if (
            self.doorbell_reply_task is not None
            and not self.doorbell_reply_task.done()
        ):
            self.doorbell_reply_task.cancel()
        self.doorbell_reply_task = None
        self.replace_doorbell_ring_unsub(None)
        self.cancel_doorbell_listen_watchdog()
