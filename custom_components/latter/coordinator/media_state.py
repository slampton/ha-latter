"""Per-Device media playback, queue-transfer hold, lyrics watch, and Remote session collaborator."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from datetime import datetime
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

from ..areas.curation import find_area_media_entities
from ..areas.telemetry import bind_coordinator_area_listeners
from ..const import CONF_DEFAULT_AREA, CONF_DEFAULT_SPEAKER
from ..media.commands import execute_coordinator_media_command
from ..media.playback import (
    bind_coordinator_speaker_listener,
    set_coordinator_active_speaker,
)
from ..protocol_codec import REMOTE_MAX_RECORDS
from ..remotes import resolve_effective_remote_entities, resolve_remote_slot_pair

if TYPE_CHECKING:
    from .core import LatterCoordinator

LYRICS_WATCH_TTL_S: Final[float] = 1800.0


class CoordinatorMedia:
    """Owns speaker state, playback continuity, queue-transfer hold, lyrics watch, and Remote session pinning."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize media and remote-session runtime state for `coord`."""
        self._coord = coord
        self.active_speaker: str = (
            str(coord.get_opt(CONF_DEFAULT_SPEAKER) or "").strip()
            or coord.local_speaker
        )
        self.last_speaker: str = self.active_speaker
        self.configured_default_speaker: str = ""
        self.last_media_uri: str = ""
        self.last_media_type: str = "music"
        self.last_media_title: str = ""
        self.last_media_artist: str = ""
        self.last_media_album: str = ""
        self.last_media_duration: float = 0.0
        self.last_media_position: float = 0.0
        self.persisted_media_position: float = 0.0
        self.resuming_guard_until: float = 0.0
        self.local_needs_cold_resume: bool = True
        self.browsed_container: tuple[str, str, frozenset[str]] | None = None
        self._lyrics_watch_active: bool = False
        self._lyrics_watch_expires_mono: float = 0.0
        self.last_pushed_lyrics_key: str = ""
        self.favorite_overrides: dict[str, tuple[bool, bool | None]] = {}
        self.last_valid_raw_pic: str = ""
        self.last_art_track_key: str = ""
        self.last_art_proxy_url: str = ""
        self.transfer_hold_until: float = 0.0
        self.transfer_hold_spinup_until: float = 0.0
        self.transfer_hold_position: float = 0.0
        self.transfer_hold_title: str = ""
        self.transfer_hold_artist: str = ""
        self.transfer_hold_album: str = ""
        self.transfer_hold_duration: float = 0.0
        self.transfer_hold_track_key: str = ""
        self.transfer_hold_source_speaker: str = ""
        self.transfer_hold_in_flight: bool = False
        self._queue_transfer_task: asyncio.Task[Any] | None = None
        self._queue_transfer_gen: int = 0
        self._unsub_transfer_spinup_refresh: Callable[[], None] | None = None
        self._unsub_speaker_state: Callable[[], None] | None = None
        self.tracked_ma_counterpart: str | None = None
        self._browse_tasks: dict[str, asyncio.Task[Any]] = {}
        self.active_remote_slot: int = 1
        self._remote_session_active: bool = False
        self._remote_session_area_id: str = ""
        self._last_populated_remote_area_id: str = ""

    @property
    def lyrics_watch_active(self) -> bool:
        """Return True while the Device has an active, non-expired Music Lyrics screen session."""
        if not self._lyrics_watch_active:
            return False
        if (
            self._lyrics_watch_expires_mono > 0.0
            and time.monotonic() >= self._lyrics_watch_expires_mono
        ):
            self._lyrics_watch_active = False
            self._lyrics_watch_expires_mono = 0.0
            return False
        return True

    @lyrics_watch_active.setter
    def lyrics_watch_active(self, value: bool) -> None:
        active = bool(value)
        self._lyrics_watch_active = active
        self._lyrics_watch_expires_mono = (
            time.monotonic() + LYRICS_WATCH_TTL_S if active else 0.0
        )

    @callback
    def clear_transfer_hold(self) -> None:
        """Clear all synthetic queue-transfer hold fields."""
        self.transfer_hold_until = 0.0
        self.transfer_hold_spinup_until = 0.0
        self.transfer_hold_position = 0.0
        self.transfer_hold_title = ""
        self.transfer_hold_artist = ""
        self.transfer_hold_album = ""
        self.transfer_hold_duration = 0.0
        self.transfer_hold_track_key = ""
        self.transfer_hold_source_speaker = ""
        self.transfer_hold_in_flight = False

    @callback
    def apply_active_speaker_change(
        self,
        new_speaker: str,
        *,
        update_last_speaker: bool = True,
        clear_transfer_hold: bool = True,
        reset_lyrics: bool = True,
        persist: bool = True,
    ) -> bool:
        """Canonical single-owner transition for `active_speaker` and dependent media caches."""
        target = str(new_speaker or "").strip()
        prev = self.active_speaker
        changed = target != prev
        if update_last_speaker and changed:
            self.last_speaker = prev
        self.active_speaker = target
        if changed:
            self._coord.domain_cache.clear("active_media")
            self._coord.domain_cache.cached_media_anchor = None
            if clear_transfer_hold:
                self.clear_transfer_hold()
            if reset_lyrics:
                self._lyrics_watch_active = False
                self._lyrics_watch_expires_mono = 0.0
                self.last_pushed_lyrics_key = ""
            if persist:
                self._coord.schedule_persist_runtime_state()
        return changed

    @callback
    def sync_persisted_media_position(self) -> None:
        """Snapshot the latest playback position for runtime store flushing."""
        self.persisted_media_position = self.last_media_position

    @callback
    def replace_speaker_state_unsub(
        self, unsub: Callable[[], None] | None
    ) -> None:
        """Cancel any prior speaker state listener and store `unsub`."""
        if self._unsub_speaker_state is not None:
            self._unsub_speaker_state()
        self._unsub_speaker_state = unsub

    @callback
    def rebind_speaker_listener(self) -> None:
        """Rebind the active speaker state listener directly."""
        if not self._coord.is_ble_tag and self.active_speaker:
            bind_coordinator_speaker_listener(self._coord)

    @callback
    def next_queue_transfer_gen(self) -> int:
        """Advance the monotonic queue-transfer generation and cancel any prior transfer task."""
        self._queue_transfer_gen += 1
        if (
            self._queue_transfer_task is not None
            and not self._queue_transfer_task.done()
        ):
            self._queue_transfer_task.cancel()
        self._queue_transfer_task = None
        return self._queue_transfer_gen

    @property
    def queue_transfer_gen(self) -> int:
        """Return the current queue-transfer generation token."""
        return self._queue_transfer_gen

    @callback
    def track_queue_transfer_task(self, task: asyncio.Task[Any]) -> None:
        """Track the active queue-transfer task for cancellation on superseding handoff."""
        self._queue_transfer_task = task

    @callback
    def schedule_transfer_spinup_refresh(self, delay_s: float) -> None:
        """Schedule a single listener refresh when synthetic playing spinup expires."""
        if self._unsub_transfer_spinup_refresh is not None:
            self._unsub_transfer_spinup_refresh()
            self._unsub_transfer_spinup_refresh = None
        if self._coord.is_cleaned_up or delay_s <= 0.0:
            return

        @callback
        def _on_spinup_expired(_now: datetime) -> None:
            self._unsub_transfer_spinup_refresh = None
            if self._coord.is_cleaned_up:
                return
            if (
                self.transfer_hold_until > 0.0
                and time.monotonic() >= self.transfer_hold_until
            ):
                self.clear_transfer_hold()
                self._coord.domain_cache.cached_media_anchor = None
            self._coord.domain_cache.clear("active_media")
            self._coord.async_notify_listeners()

        self._unsub_transfer_spinup_refresh = async_call_later(
            self._coord.hass, delay_s, _on_spinup_expired
        )

    @callback
    def replace_browse_task(
        self, key: str, coro: Coroutine[Any, Any, Any], name: str
    ) -> asyncio.Task[Any]:
        """Cancel any in-flight browse task for `key` and spawn a tracked replacement."""
        prev = self._browse_tasks.pop(key, None)
        if prev is not None and not prev.done():
            prev.cancel()
        task = self._coord.hass.async_create_task(coro, name)
        self._browse_tasks[key] = task

        def _done(t: asyncio.Task[Any]) -> None:
            if self._browse_tasks.get(key) is t:
                self._browse_tasks.pop(key, None)

        task.add_done_callback(_done)
        return task

    @callback
    def cancel_browse_tasks(self) -> None:
        """Cancel all in-flight browse tasks (e.g., on disconnect or cleanup)."""
        for task in list(self._browse_tasks.values()):
            if not task.done():
                task.cancel()
        self._browse_tasks.clear()

    def resolve_area_fallback_speaker(self) -> str:
        """Return the active Area's primary Music Assistant speaker for speakerless displays."""
        if self._coord.is_ble_tag or not self._coord.presence.active_area_id:
            return ""
        return str(
            find_area_media_entities(
                self._coord.hass,
                self._coord.presence.active_area_id,
                self._coord.local_speaker,
            ).get("speaker")
            or ""
        ).strip()

    def resolved_configured_default_speaker(self) -> str:
        """Resolve the Device's configured default speaker with local/Area fallbacks."""
        target = (
            str(self._coord.get_opt(CONF_DEFAULT_SPEAKER) or "").strip()
            or self._coord.local_speaker
        )
        if not target:
            target = self.resolve_area_fallback_speaker()
        if (
            self._coord.local_speaker
            and target
            and self._coord.is_local_speaker_entity(target)
        ):
            return self._coord.local_speaker
        return target

    @callback
    def refresh_configured_default_speaker(self) -> None:
        """Refresh the cached resolved default speaker after healing or migration."""
        self.configured_default_speaker = self.resolved_configured_default_speaker()

    def apply_default_speaker_option_change(self) -> bool:
        """Switch `active_speaker` when the configured default speaker changes."""
        target_def_spk = self.resolved_configured_default_speaker()
        def_spk_changed = target_def_spk != self.configured_default_speaker
        self.configured_default_speaker = target_def_spk
        if (
            target_def_spk
            and target_def_spk != self.active_speaker
            and (def_spk_changed or not self.active_speaker)
        ):
            self.apply_active_speaker_change(
                target_def_spk,
                update_last_speaker=True,
                clear_transfer_hold=True,
                reset_lyrics=True,
                persist=True,
            )
            return True
        return False

    @callback
    def async_set_active_speaker(
        self, speaker_entity_id: str, transfer_queue: bool = True
    ) -> None:
        """Switch the Device's active speaker with optional Music Assistant queue transfer."""
        set_coordinator_active_speaker(
            self._coord, speaker_entity_id, transfer_queue=transfer_queue
        )

    async def async_execute_media_command(
        self,
        command: str,
        speaker: str | None = None,
        seek_position: float | None = None,
        media_id: str | None = None,
        media_type: str | None = None,
        enqueue: str | None = None,
        group_members: list[str] | str | None = None,
        *,
        radio_mode: bool = False,
        queue_item_id: str | None = None,
        pos_shift: int | str | None = None,
    ) -> None:
        """Execute a media playback or queue mutation command for this Device."""
        await execute_coordinator_media_command(
            self._coord,
            command,
            speaker,
            seek_position,
            media_id,
            media_type,
            enqueue,
            group_members,
            radio_mode=radio_mode,
            queue_item_id=queue_item_id,
            pos_shift=pos_shift,
        )

    @property
    def remote_session_active(self) -> bool:
        """Return True while the Device's on-screen Remote app (`PageId::REMOTE`) is active."""
        return self._remote_session_active

    @property
    def remote_session_area_id(self) -> str:
        """Return the Area ID pinned for the active Remote session (or `""` when unpinned)."""
        return self._remote_session_area_id

    @callback
    def restore_remote_session_state(self, active: bool, area_id: str) -> None:
        """Restore persisted active Remote session pinning from `.storage/latter.runtime.*`."""
        self._remote_session_active = bool(active)
        clean_area = str(area_id or "").strip()
        self._remote_session_area_id = clean_area if self._remote_session_active else ""
        if clean_area:
            self._last_populated_remote_area_id = clean_area

    @callback
    def set_remote_session_active(
        self, active: bool, *, notify: bool = True
    ) -> bool:
        """Update active Remote app session state and pin/unpin the last populated Remote Area."""
        next_active = bool(active)
        prev_active = self._remote_session_active
        prev_pin = self._remote_session_area_id
        prev_entities = (
            [] if self._coord.is_ble_tag else self.get_effective_remote_entities()
        )
        if next_active:
            cur_area = (
                self._coord.presence.active_area_id
                or str(self._coord.get_opt(CONF_DEFAULT_AREA) or "")
            ).strip()
            direct = resolve_effective_remote_entities(
                self._coord.hass,
                all_inventory=self._coord.prefs.get_remote_entities_list(),
                groups=self._coord.prefs.remote_groups,
                mode=self._coord.prefs.device_remote_group,
                cur_area=cur_area,
            )
            self._remote_session_active = True
            if direct and cur_area:
                self._last_populated_remote_area_id = cur_area
                self._remote_session_area_id = cur_area
            elif (
                not self._remote_session_area_id
                and self._last_populated_remote_area_id
            ):
                self._remote_session_area_id = self._last_populated_remote_area_id
        else:
            self._remote_session_active = False
            self._remote_session_area_id = ""
        new_entities = (
            [] if self._coord.is_ble_tag else self.get_effective_remote_entities()
        )
        changed = (
            self._remote_session_active != prev_active
            or self._remote_session_area_id != prev_pin
            or new_entities != prev_entities
        )
        if changed:
            self._coord.domain_cache.clear("remote_catalog")
            self._coord.domain_cache.clear("remote_live")
            if new_entities != prev_entities and not self._coord.is_ble_tag:
                bind_coordinator_area_listeners(self._coord)
            self._coord.schedule_persist_runtime_state()
            if notify:
                self._coord.async_notify_listeners()
        return changed

    @callback
    def refresh_remote_session_pinning(self) -> bool:
        """Re-evaluate Remote session pinning after Area, option, or inventory updates."""
        if self._coord.is_ble_tag:
            return False
        all_inv = self._coord.prefs.get_remote_entities_list()
        groups = self._coord.prefs.remote_groups
        mode = self._coord.prefs.device_remote_group
        cur_area = (
            self._coord.presence.active_area_id
            or str(self._coord.get_opt(CONF_DEFAULT_AREA) or "")
        ).strip()
        prev_last = self._last_populated_remote_area_id
        prev_pin = self._remote_session_area_id
        direct = resolve_effective_remote_entities(
            self._coord.hass,
            all_inventory=all_inv,
            groups=groups,
            mode=mode,
            cur_area=cur_area,
        )
        if direct:
            if cur_area:
                self._last_populated_remote_area_id = cur_area
                if self._remote_session_active:
                    self._remote_session_area_id = cur_area
        elif (
            self._remote_session_active
            and self._remote_session_area_id
            and mode != "all"
            and not mode.startswith("group:")
        ):
            pinned = resolve_effective_remote_entities(
                self._coord.hass,
                all_inventory=all_inv,
                groups=groups,
                mode=mode,
                cur_area=self._remote_session_area_id,
            )
            if not pinned:
                if (
                    self._last_populated_remote_area_id
                    == self._remote_session_area_id
                ):
                    self._last_populated_remote_area_id = ""
                self._remote_session_area_id = ""
        changed = (
            self._last_populated_remote_area_id != prev_last
            or self._remote_session_area_id != prev_pin
        )
        if changed:
            self._coord.domain_cache.clear("remote_catalog")
            self._coord.domain_cache.clear("remote_live")
            self._coord.schedule_persist_runtime_state()
        return changed

    def get_effective_remote_entities(self) -> list[str]:
        """Resolve the ordered list of Remote entity IDs visible on this Device."""
        all_inv = self._coord.prefs.get_remote_entities_list()
        groups = self._coord.prefs.remote_groups
        mode = self._coord.prefs.device_remote_group
        cur_area = (
            self._coord.presence.active_area_id
            or str(self._coord.get_opt(CONF_DEFAULT_AREA) or "")
        ).strip()
        direct = resolve_effective_remote_entities(
            self._coord.hass,
            all_inventory=all_inv,
            groups=groups,
            mode=mode,
            cur_area=cur_area,
        )
        if direct:
            return direct
        if (
            self._remote_session_active
            and self._remote_session_area_id
            and mode != "all"
            and not mode.startswith("group:")
        ):
            pinned = resolve_effective_remote_entities(
                self._coord.hass,
                all_inventory=all_inv,
                groups=groups,
                mode=mode,
                cur_area=self._remote_session_area_id,
            )
            if pinned:
                return pinned
        return direct

    def get_remote_slots(self) -> list[dict[str, str]]:
        """Resolve up to `REMOTE_MAX_RECORDS` remote slots for this Device."""
        return [
            resolve_remote_slot_pair(self._coord.hass, eid)
            for eid in self.get_effective_remote_entities()[:REMOTE_MAX_RECORDS]
        ]

    @callback
    def cleanup(self) -> None:
        """Cancel browse tasks, queue-transfer tasks, and speaker/spinup timers."""
        self.cancel_browse_tasks()
        if (
            self._queue_transfer_task is not None
            and not self._queue_transfer_task.done()
        ):
            self._queue_transfer_task.cancel()
        self._queue_transfer_task = None
        if self._unsub_transfer_spinup_refresh is not None:
            self._unsub_transfer_spinup_refresh()
            self._unsub_transfer_spinup_refresh = None
        self.replace_speaker_state_unsub(None)
