"""Wallpaper and Photo Frame Screensaver pool resolution, signed URLs, and rotation timers."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import secrets
from typing import TYPE_CHECKING, Final

from homeassistant.core import callback
from homeassistant.helpers.event import async_track_time_interval

from ..const import (
    CONF_WALLPAPER_SOURCE,
    DAY_NIGHT_SKY_NATIVE_URL,
    DAY_NIGHT_SKY_PRESET_ID,
)
from ..wallpapers.pools import resolve_photo_pool

if TYPE_CHECKING:
    from .core import LatterCoordinator

_MIN_ROTATION_POOL_LEN: Final = 2


def resolve_active_wallpaper_source(coord: LatterCoordinator) -> str:
    """Return the active wallpaper photo ID from the Device's configured pool."""
    if coord.wallpaper_mode == "off":
        return ""
    pool = coord.resolve_wallpaper_rotation_pool()
    if not pool:
        return ""
    if coord.current_wallpaper in pool:
        return coord.current_wallpaper
    cfg_src = coord.configured_wallpaper_source
    if cfg_src in pool:
        return cfg_src
    return pool[0]


def resolve_active_screensaver_photo_source(coord: LatterCoordinator) -> str:
    """Return the active Photo Frame screensaver photo ID from the configured pool."""
    pool = coord.resolve_screensaver_photo_pool()
    if not pool:
        return ""
    if coord.current_screensaver_photo in pool:
        return coord.current_screensaver_photo
    cfg_src = coord.configured_screensaver_photo_source
    if cfg_src in pool:
        return cfg_src
    return pool[0]


def build_wallpaper_url(coord: LatterCoordinator) -> str:
    """Build the signed LAN URL (or native Day & Night Sky token) for the active wallpaper."""
    src = coord.wallpaper_source
    if not src:
        return ""
    if src == DAY_NIGHT_SKY_PRESET_ID:
        return DAY_NIGHT_SKY_NATIVE_URL
    width, height = coord.wallpaper_dimensions
    return coord.url_signer.build_wallpaper_url(
        coord.device_slug, src, width, height, coord.display_shape, mode="wallpaper"
    )


def build_screensaver_photo_url(coord: LatterCoordinator) -> str:
    """Build the signed LAN URL for the active Photo Frame screensaver photo."""
    if not coord.screensaver_photo_frame_active:
        return ""
    src = coord.screensaver_photo_source
    if not src:
        return ""
    width, height = coord.wallpaper_dimensions
    return coord.url_signer.build_wallpaper_url(
        coord.device_slug, src, width, height, coord.display_shape, mode="screensaver"
    )


def resolve_wallpaper_rotation_pool(coord: LatterCoordinator) -> list[str]:
    """Return valid photo IDs in the Device's active Wallpaper pool."""
    return resolve_photo_pool(
        coord.wallpaper_mode,
        coord.configured_wallpaper_source,
        coord.wallpaper_collection,
        coord.wallpaper_favorites,
        include_dynamic=True,
    )


def resolve_screensaver_photo_pool(coord: LatterCoordinator) -> list[str]:
    """Return valid photo IDs in the Device's Photo Frame Screensaver pool."""
    return resolve_photo_pool(
        coord.screensaver_photo_mode,
        coord.configured_screensaver_photo_source,
        coord.screensaver_photo_collection,
        coord.screensaver_photo_ids,
        include_dynamic=False,
    )


def ensure_active_wallpaper_for_rotation(coord: LatterCoordinator) -> bool:
    """Seed or prune the active wallpaper from the configured wallpaper pool."""
    if coord.is_ble_tag:
        return False
    pool = coord.resolve_wallpaper_rotation_pool()
    if not pool:
        if coord.current_wallpaper:
            coord.current_wallpaper = ""
            coord.schedule_persist_runtime_state()
        return False
    if coord.current_wallpaper in pool:
        return False
    cfg_src = coord.configured_wallpaper_source
    coord.current_wallpaper = cfg_src if cfg_src in pool else pool[0]
    coord.schedule_persist_runtime_state()
    return True


def ensure_active_screensaver_photo(coord: LatterCoordinator) -> bool:
    """Seed or prune the active Photo Frame screensaver photo from the configured pool."""
    if coord.is_ble_tag:
        return False
    pool = coord.resolve_screensaver_photo_pool()
    if not pool or not coord.screensaver_photo_frame_active:
        if (
            coord.current_screensaver_photo
            and coord.current_screensaver_photo not in pool
        ):
            coord.current_screensaver_photo = ""
            coord.schedule_persist_runtime_state()
        return False
    if coord.current_screensaver_photo in pool:
        return False
    cfg_src = coord.configured_screensaver_photo_source
    if cfg_src in pool:
        picked = cfg_src
    elif coord.screensaver_shuffle and len(pool) >= _MIN_ROTATION_POOL_LEN:
        picked = secrets.choice(pool)
    else:
        picked = pool[0]
    coord.current_screensaver_photo = picked
    coord.schedule_persist_runtime_state()
    return True


def bind_wallpaper_cycle_timer(
    coord: LatterCoordinator,
    prev_unsub: Callable[[], None] | None,
) -> Callable[[], None] | None:
    """Cancel any prior wallpaper timer and bind a new periodic rotation timer if eligible."""
    if prev_unsub is not None:
        prev_unsub()

    coord.ensure_active_wallpaper_for_rotation()
    mins = coord.wallpaper_cycle_minutes
    if mins <= 0:
        return None

    pool = coord.resolve_wallpaper_rotation_pool()
    if not (coord.wallpaper_source and len(pool) >= _MIN_ROTATION_POOL_LEN):
        return None

    @callback
    def _on_wallpaper_tick(_now: datetime) -> None:
        if not coord.radio_connected or coord.display_power_state != 0:
            return
        tick_pool = coord.resolve_wallpaper_rotation_pool()
        if len(tick_pool) < _MIN_ROTATION_POOL_LEN:
            return
        cur = coord.wallpaper_source
        try:
            idx = (tick_pool.index(cur) + 1) % len(tick_pool)
        except ValueError:
            idx = 0
        coord.current_wallpaper = tick_pool[idx]
        coord.schedule_persist_runtime_state()
        coord.async_notify_listeners()

    return async_track_time_interval(
        coord.hass, _on_wallpaper_tick, timedelta(minutes=mins)
    )


def bind_screensaver_cycle_timer(
    coord: LatterCoordinator,
    prev_unsub: Callable[[], None] | None,
) -> Callable[[], None] | None:
    """Cancel any prior screensaver timer and bind a new Photo Frame rotation timer if eligible."""
    if prev_unsub is not None:
        prev_unsub()

    if not coord.screensaver_photo_frame_active:
        if coord.current_screensaver_photo and (
            coord.current_screensaver_photo
            not in coord.resolve_screensaver_photo_pool()
        ):
            coord.current_screensaver_photo = ""
            coord.schedule_persist_runtime_state()
        return None

    coord.ensure_active_screensaver_photo()
    mins = coord.screensaver_cycle_minutes
    if mins <= 0:
        return None

    pool = coord.resolve_screensaver_photo_pool()
    if not (coord.screensaver_photo_source and len(pool) >= _MIN_ROTATION_POOL_LEN):
        return None

    @callback
    def _on_screensaver_tick(_now: datetime) -> None:
        if (
            not coord.screensaver_photo_frame_active
            or not coord.radio_connected
            or coord.display_power_state != 1
        ):
            return
        tick_pool = coord.resolve_screensaver_photo_pool()
        if len(tick_pool) < _MIN_ROTATION_POOL_LEN:
            return
        cur = coord.screensaver_photo_source
        if coord.screensaver_shuffle:
            candidates = [p for p in tick_pool if p != cur]
            coord.current_screensaver_photo = secrets.choice(
                candidates or tick_pool
            )
        else:
            try:
                idx = (tick_pool.index(cur) + 1) % len(tick_pool)
            except ValueError:
                idx = 0
            coord.current_screensaver_photo = tick_pool[idx]
        coord.schedule_persist_runtime_state()
        coord.async_notify_listeners()

    return async_track_time_interval(
        coord.hass, _on_screensaver_tick, timedelta(minutes=mins)
    )


def reconcile_visuals_on_options_change(
    coord: LatterCoordinator,
    prev_configured_wallpaper: str,
) -> str:
    """Reconcile active wallpaper and screensaver photos after a subentry options save."""
    new_conf_wp = str(coord.get_opt(CONF_WALLPAPER_SOURCE, "") or "").strip()
    wp_pool = coord.resolve_wallpaper_rotation_pool()
    updated_conf_wp = prev_configured_wallpaper
    if new_conf_wp != prev_configured_wallpaper or (
        coord.current_wallpaper and coord.current_wallpaper not in wp_pool
    ):
        updated_conf_wp = new_conf_wp
        coord.current_wallpaper = (
            new_conf_wp
            if new_conf_wp in wp_pool
            else (wp_pool[0] if wp_pool else "")
        )
        coord.schedule_persist_runtime_state()
    ss_pool = coord.resolve_screensaver_photo_pool()
    if (
        coord.current_screensaver_photo
        and coord.current_screensaver_photo not in ss_pool
    ):
        coord.current_screensaver_photo = ss_pool[0] if ss_pool else ""
        coord.schedule_persist_runtime_state()
    return updated_conf_wp
