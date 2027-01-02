"""Wallpaper and Photo Frame Screensaver state, pool resolution, signed URLs, and rotation timers."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import secrets
from typing import TYPE_CHECKING, Final

from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval

from ..const import (
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DAY_NIGHT_SKY_NATIVE_URL,
    DAY_NIGHT_SKY_PRESET_ID,
    DEFAULT_SCREENSAVER_CYCLE_MINUTES,
    DEFAULT_SCREENSAVER_PHOTO_COLLECTION,
    DEFAULT_SCREENSAVER_PHOTO_MODE,
    DEFAULT_SCREENSAVER_SHUFFLE,
    DEFAULT_WALLPAPER_COLLECTION,
    DEFAULT_WALLPAPER_CYCLE_MINUTES,
    DEFAULT_WALLPAPER_MODE,
)
from ..wallpapers.pools import resolve_photo_pool

if TYPE_CHECKING:
    from .core import LatterCoordinator

_MIN_ROTATION_POOL_LEN: Final = 2


class CoordinatorVisuals:
    """Owns per-Device wallpaper & Photo Frame screensaver state, pools, and rotation timers."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize wallpaper and screensaver runtime state for `coord`."""
        self._coord = coord
        self.configured_wallpaper_source_applied: str = str(
            coord.get_opt(CONF_WALLPAPER_SOURCE, "") or ""
        ).strip()
        self.current_wallpaper: str = ""
        self.current_screensaver_photo: str = ""
        self._unsub_wallpaper_timer: Callable[[], None] | None = None
        self._unsub_screensaver_timer: Callable[[], None] | None = None

    @property
    def wallpaper_mode(self) -> str:
        raw = str(self._coord.get_opt(CONF_WALLPAPER_MODE, "") or "").strip().lower()
        if raw in ("off", "single", "collection", "custom"):
            return raw
        return DEFAULT_WALLPAPER_MODE

    @property
    def wallpaper_collection(self) -> str:
        return str(
            self._coord.get_opt(
                CONF_WALLPAPER_COLLECTION, DEFAULT_WALLPAPER_COLLECTION
            )
            or ""
        ).strip()

    @property
    def configured_wallpaper_source(self) -> str:
        return str(self._coord.get_opt(CONF_WALLPAPER_SOURCE, "") or "").strip()

    @callback
    def set_configured_wallpaper_source(self, value: str) -> None:
        """Record the last applied configured wallpaper source ID."""
        self.configured_wallpaper_source_applied = str(value or "").strip()

    @property
    def wallpaper_favorites(self) -> list[str]:
        val = self._coord.get_opt(CONF_WALLPAPER_FAVORITES, [])
        return [str(x) for x in val] if isinstance(val, (list, tuple)) else []

    @property
    def wallpaper_cycle_minutes(self) -> int:
        try:
            return max(
                0,
                int(
                    self._coord.get_opt(
                        CONF_WALLPAPER_CYCLE_MINUTES,
                        DEFAULT_WALLPAPER_CYCLE_MINUTES,
                    )
                ),
            )
        except (ValueError, TypeError):
            return 0

    @property
    def screensaver_photo_mode(self) -> str:
        raw = (
            str(self._coord.get_opt(CONF_SCREENSAVER_PHOTO_MODE, "") or "")
            .strip()
            .lower()
        )
        if raw in ("off", "single", "collection", "custom"):
            return raw
        return DEFAULT_SCREENSAVER_PHOTO_MODE

    @property
    def screensaver_photo_collection(self) -> str:
        return str(
            self._coord.get_opt(
                CONF_SCREENSAVER_PHOTO_COLLECTION,
                DEFAULT_SCREENSAVER_PHOTO_COLLECTION,
            )
            or DEFAULT_SCREENSAVER_PHOTO_COLLECTION
        ).strip()

    @property
    def configured_screensaver_photo_source(self) -> str:
        return str(
            self._coord.get_opt(CONF_SCREENSAVER_PHOTO_SOURCE, "") or ""
        ).strip()

    @property
    def screensaver_photo_ids(self) -> list[str]:
        val = self._coord.get_opt(CONF_SCREENSAVER_PHOTO_IDS, [])
        return [str(x) for x in val] if isinstance(val, (list, tuple)) else []

    @property
    def screensaver_cycle_minutes(self) -> int:
        try:
            return max(
                0,
                int(
                    self._coord.get_opt(
                        CONF_SCREENSAVER_CYCLE_MINUTES,
                        DEFAULT_SCREENSAVER_CYCLE_MINUTES,
                    )
                ),
            )
        except (ValueError, TypeError):
            return DEFAULT_SCREENSAVER_CYCLE_MINUTES

    @property
    def screensaver_shuffle(self) -> bool:
        return bool(
            self._coord.get_opt(
                CONF_SCREENSAVER_SHUFFLE, DEFAULT_SCREENSAVER_SHUFFLE
            )
        )

    @property
    def screensaver_photo_frame_active(self) -> bool:
        return bool(
            not self._coord.is_ble_tag
            and self._coord.get_device_pref("screensaver_style") == "photo_frame"
            and self._coord.get_device_pref("screensaver_mode") != "never"
        )

    @property
    def wallpaper_source(self) -> str:
        """Return the active wallpaper photo ID from the Device's configured pool."""
        if self.wallpaper_mode == "off":
            return ""
        pool = self.resolve_wallpaper_rotation_pool()
        if not pool:
            return ""
        if self.current_wallpaper in pool:
            return self.current_wallpaper
        cfg_src = self.configured_wallpaper_source
        if cfg_src in pool:
            return cfg_src
        return pool[0]

    @property
    def screensaver_photo_source(self) -> str:
        """Return the active Photo Frame screensaver photo ID from the configured pool."""
        pool = self.resolve_screensaver_photo_pool()
        if not pool:
            return ""
        if self.current_screensaver_photo in pool:
            return self.current_screensaver_photo
        cfg_src = self.configured_screensaver_photo_source
        if cfg_src in pool:
            return cfg_src
        return pool[0]

    def build_wallpaper_url(self) -> str:
        """Build the signed LAN URL (or native Day & Night Sky token) for the active wallpaper."""
        src = self.wallpaper_source
        if not src:
            return ""
        if src == DAY_NIGHT_SKY_PRESET_ID:
            return DAY_NIGHT_SKY_NATIVE_URL
        width, height = self._coord.wallpaper_dimensions
        return self._coord.transport.url_signer.build_wallpaper_url(
            self._coord.device_slug,
            src,
            width,
            height,
            self._coord.display_shape,
            mode="wallpaper",
            device_ip=self._coord.transport.resolve_device_ip(),
        )

    def build_screensaver_photo_url(self) -> str:
        """Build the signed LAN URL for the active Photo Frame screensaver photo."""
        if not self.screensaver_photo_frame_active:
            return ""
        src = self.screensaver_photo_source
        if not src:
            return ""
        width, height = self._coord.wallpaper_dimensions
        return self._coord.transport.url_signer.build_wallpaper_url(
            self._coord.device_slug,
            src,
            width,
            height,
            self._coord.display_shape,
            mode="screensaver",
            device_ip=self._coord.transport.resolve_device_ip(),
        )

    def build_va_asset_url(self) -> str:
        """Build the signed LAN URL for `va_jazzy.lpk2` when `va_visual_profile == 'jazzy'`."""
        if self._coord.is_ble_tag:
            return ""
        profile = (
            str(self._coord.get_device_pref("va_visual_profile") or "")
            .strip()
            .lower()
        )
        if profile != "jazzy":
            return ""
        return self._coord.transport.url_signer.build_va_asset_url(
            self._coord.device_slug,
            "jazzy",
            device_ip=self._coord.transport.resolve_device_ip(),
        )

    def resolve_wallpaper_rotation_pool(self) -> list[str]:
        """Return valid photo IDs in the Device's active Wallpaper pool."""
        return resolve_photo_pool(
            self.wallpaper_mode,
            self.configured_wallpaper_source,
            self.wallpaper_collection,
            self.wallpaper_favorites,
            include_dynamic=True,
            hass=self._coord.hass,
        )

    def resolve_screensaver_photo_pool(self) -> list[str]:
        """Return valid photo IDs in the Device's Photo Frame Screensaver pool."""
        return resolve_photo_pool(
            self.screensaver_photo_mode,
            self.configured_screensaver_photo_source,
            self.screensaver_photo_collection,
            self.screensaver_photo_ids,
            include_dynamic=False,
            hass=self._coord.hass,
        )

    @callback
    def ensure_active_wallpaper_for_rotation(self) -> bool:
        """Seed or prune the active wallpaper from the configured wallpaper pool."""
        if self._coord.is_ble_tag:
            return False
        pool = self.resolve_wallpaper_rotation_pool()
        if not pool:
            if self.current_wallpaper:
                self.current_wallpaper = ""
                self._coord.schedule_persist_runtime_state()
            return False
        if self.current_wallpaper in pool:
            return False
        cfg_src = self.configured_wallpaper_source
        self.current_wallpaper = cfg_src if cfg_src in pool else pool[0]
        self._coord.schedule_persist_runtime_state()
        return True

    @callback
    def ensure_active_screensaver_photo(self) -> bool:
        """Seed or prune the active Photo Frame screensaver photo from the configured pool."""
        if self._coord.is_ble_tag:
            return False
        pool = self.resolve_screensaver_photo_pool()
        if not pool or not self.screensaver_photo_frame_active:
            if (
                self.current_screensaver_photo
                and self.current_screensaver_photo not in pool
            ):
                self.current_screensaver_photo = ""
                self._coord.schedule_persist_runtime_state()
            return False
        if self.current_screensaver_photo in pool:
            return False
        cfg_src = self.configured_screensaver_photo_source
        if cfg_src in pool:
            picked = cfg_src
        elif self.screensaver_shuffle and len(pool) >= _MIN_ROTATION_POOL_LEN:
            picked = secrets.choice(pool)
        else:
            picked = pool[0]
        self.current_screensaver_photo = picked
        self._coord.schedule_persist_runtime_state()
        return True

    @callback
    def bind_wallpaper_cycle_timer(self) -> None:
        """Cancel any prior wallpaper timer and bind a new periodic rotation timer if eligible."""
        if self._unsub_wallpaper_timer is not None:
            self._unsub_wallpaper_timer()
            self._unsub_wallpaper_timer = None

        self.ensure_active_wallpaper_for_rotation()
        mins = self.wallpaper_cycle_minutes
        if mins <= 0:
            return

        pool = self.resolve_wallpaper_rotation_pool()
        if not (self.wallpaper_source and len(pool) >= _MIN_ROTATION_POOL_LEN):
            return

        @callback
        def _on_wallpaper_tick(_now: datetime) -> None:
            if (
                not self._coord.transport.radio_connected
                or self._coord.prefs.display_power_state != 0
            ):
                return
            tick_pool = self.resolve_wallpaper_rotation_pool()
            if len(tick_pool) < _MIN_ROTATION_POOL_LEN:
                return
            cur = self.wallpaper_source
            try:
                idx = (tick_pool.index(cur) + 1) % len(tick_pool)
            except ValueError:
                idx = 0
            self.current_wallpaper = tick_pool[idx]
            self._coord.domain_cache.invalidate("device_media_urls", persist=True)

        self._unsub_wallpaper_timer = async_track_time_interval(
            self._coord.hass, _on_wallpaper_tick, timedelta(minutes=mins)
        )

    @callback
    def bind_screensaver_cycle_timer(self) -> None:
        """Cancel any prior screensaver timer and bind a new Photo Frame rotation timer if eligible."""
        if self._unsub_screensaver_timer is not None:
            self._unsub_screensaver_timer()
            self._unsub_screensaver_timer = None

        if not self.screensaver_photo_frame_active:
            if self.current_screensaver_photo and (
                self.current_screensaver_photo
                not in self.resolve_screensaver_photo_pool()
            ):
                self.current_screensaver_photo = ""
                self._coord.schedule_persist_runtime_state()
            return

        self.ensure_active_screensaver_photo()
        mins = self.screensaver_cycle_minutes
        if mins <= 0:
            return

        pool = self.resolve_screensaver_photo_pool()
        if not (
            self.screensaver_photo_source
            and len(pool) >= _MIN_ROTATION_POOL_LEN
        ):
            return

        @callback
        def _on_screensaver_tick(_now: datetime) -> None:
            if (
                not self.screensaver_photo_frame_active
                or not self._coord.transport.radio_connected
                or self._coord.prefs.display_power_state != 1
            ):
                return
            tick_pool = self.resolve_screensaver_photo_pool()
            if len(tick_pool) < _MIN_ROTATION_POOL_LEN:
                return
            cur = self.screensaver_photo_source
            if self.screensaver_shuffle:
                candidates = [p for p in tick_pool if p != cur]
                self.current_screensaver_photo = secrets.choice(
                    candidates or tick_pool
                )
            else:
                try:
                    idx = (tick_pool.index(cur) + 1) % len(tick_pool)
                except ValueError:
                    idx = 0
                self.current_screensaver_photo = tick_pool[idx]
            self._coord.domain_cache.invalidate("device_media_urls", persist=True)

        self._unsub_screensaver_timer = async_track_time_interval(
            self._coord.hass, _on_screensaver_tick, timedelta(minutes=mins)
        )

    @callback
    def reconcile_on_options_change(self) -> None:
        """Reconcile active wallpaper and screensaver photos after a subentry options save."""
        new_conf_wp = self.configured_wallpaper_source
        wp_pool = self.resolve_wallpaper_rotation_pool()
        if new_conf_wp != self.configured_wallpaper_source_applied or (
            self.current_wallpaper and self.current_wallpaper not in wp_pool
        ):
            self.configured_wallpaper_source_applied = new_conf_wp
            self.current_wallpaper = (
                new_conf_wp
                if new_conf_wp in wp_pool
                else (wp_pool[0] if wp_pool else "")
            )
            self._coord.schedule_persist_runtime_state()
        ss_pool = self.resolve_screensaver_photo_pool()
        if (
            self.current_screensaver_photo
            and self.current_screensaver_photo not in ss_pool
        ):
            self.current_screensaver_photo = ss_pool[0] if ss_pool else ""
            self._coord.schedule_persist_runtime_state()

    @callback
    def cleanup(self) -> None:
        """Cancel periodic wallpaper and screensaver timers on coordinator unload."""
        if self._unsub_wallpaper_timer is not None:
            self._unsub_wallpaper_timer()
            self._unsub_wallpaper_timer = None
        if self._unsub_screensaver_timer is not None:
            self._unsub_screensaver_timer()
            self._unsub_screensaver_timer = None
