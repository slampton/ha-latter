"""Home Assistant Backup platform callbacks and System/Device JSON export/import bundles."""

from __future__ import annotations

import asyncio
import re
import secrets
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_CATEGORY,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_REF_POWER,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_DEVICE_SLUG,
    CONF_DOCK_ITEMS,
    CONF_GAMES_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_MA_PLAYER_ENTITY,
    CONF_NATIVE_BLE_TRACKING,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_SITE_ID,
    CONF_SYNC_DEVICE_AREA,
    CONF_SYSTEM_CONFIG_REV,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_DEVICE_GROUP,
    DEFAULT_SITE_ID,
    GLOBAL_CONFIG_KEYS,
    INTEGRATION_VERSION,
)
from .hub_registry import (
    get_domain_data,
    get_latter_system,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
    mark_studio_ble_dirty,
    notify_studio_subscribers,
    peek_domain_data,
    peek_global_config,
)
from .protocol_codec import REMOTE_MAX_RECORDS
from .protocol_specs import DEVICE_PREF_SPECS, resolve_device_pref_value
from .studio.settings_cleaners import (
    BACKUP_EXTRA_SYSTEM_KEYS,
    DEVICE_SETTING_KEYS,
    SYSTEM_SETTING_KEYS,
    SettingsScopeError,
    clean_device_settings,
    clean_system_backup_settings,
)
from .wallpapers.store import (
    export_photo_library_metadata,
    restore_photo_library_metadata,
)

_MAX_SITE_ID_LEN: Final = 64
_MAX_REMOTE_SLOTS: Final = REMOTE_MAX_RECORDS


class BackupConflictError(ValueError):
    """Raised when `expected_config_rev` mismatches the live revision during backup restore."""

DEVICE_CONFIG_EXPORT_KEYS: Final[tuple[str, ...]] = (
    CONF_DEVICE_SLUG,
    CONF_DEVICE_GROUP,
    CONF_DEFAULT_SPEAKER,
    CONF_MA_PLAYER_ENTITY,
    CONF_DEFAULT_AREA,
    CONF_NATIVE_BLE_TRACKING,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BLE_CATEGORY,
    CONF_BLE_REF_POWER,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_SYNC_DEVICE_AREA,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_DOCK_ITEMS,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_AREA_CATEGORIES,
    CONF_HOME_CATEGORIES,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_TOOLS_ITEMS,
    CONF_GAMES_ITEMS,
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_SECURITY_PIN_POLICY,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_SITE_ID,
    *tuple(s.key for s in DEVICE_PREF_SPECS if s.key != "weather_sim_condition"),
)


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Flush dirty per-device runtime stores to disk before HA creates a backup."""
    if peek_domain_data(hass) is None:
        return

    for coord in iter_coordinators(hass):
        await coord.async_flush_runtime_state_if_dirty()


async def async_post_backup(hass: HomeAssistant) -> None:
    """Complete Home Assistant Core backup hook."""


def _serialize_device_snapshot(_hass: HomeAssistant, coordinator: Any) -> dict[str, Any]:
    """Build a portable dictionary snapshot of a single device's Latter config & live ESPHome controls."""
    pref_keys = {s.key for s in DEVICE_PREF_SPECS}
    dev_cfg: dict[str, Any] = {}
    for k in DEVICE_CONFIG_EXPORT_KEYS:
        val = coordinator.get_opt(k)
        if val is not None:
            dev_cfg[k] = val
        elif k in pref_keys:
            dev_cfg[k] = resolve_device_pref_value(coordinator.device_data, k)
        elif k == CONF_TOOLS_ITEMS:
            dev_cfg[k] = coordinator.tools_items_csv
        elif k == CONF_GAMES_ITEMS:
            dev_cfg[k] = coordinator.games_items_csv
    dev_cfg.setdefault(CONF_DEVICE_GROUP, DEFAULT_DEVICE_GROUP)
    return {
        "device_slug": coordinator.device_slug,
        "title": coordinator.device_slug.replace("_", " ").title(),
        "device_group": str(dev_cfg.get(CONF_DEVICE_GROUP) or DEFAULT_DEVICE_GROUP),
        "display_shape": coordinator.display_shape,
        "active_area_id": coordinator.active_area_id or "",
        "active_speaker": coordinator.active_speaker,
        "active_remote_slot": coordinator.active_remote_slot,
        "device_config": dev_cfg,
    }


def build_backup_bundle(
    hass: HomeAssistant,
    scope: str,
    coordinators: list[Any],
    target_coordinator: Any | None = None,
    name: str = "",
) -> dict[str, Any]:
    """Construct a complete, portable JSON backup bundle for `'system'` or `'device'` scope."""
    now = dt_util.now()
    now_iso = now.isoformat(timespec="seconds")
    clean_scope = "system" if scope == "system" else "device"
    backup_id = f"bkp_{int(now.timestamp())}_{secrets.token_hex(3)}"

    raw_global = dict(peek_global_config(hass))
    global_export = {
        k: raw_global[k]
        for k in GLOBAL_CONFIG_KEYS
        if k != CONF_SECURITY_PIN_HASH and k in raw_global and raw_global[k] is not None
    }

    if clean_scope == "system":
        devices_map = {coord.device_slug: _serialize_device_snapshot(hass, coord) for coord in coordinators}
        label = name.strip() or f"System Backup ({now.strftime('%Y-%m-%d %H:%M')})"
        photo_lib = export_photo_library_metadata()
        return {
            "id": backup_id,
            "schema": "latter.backup.v1",
            "version": INTEGRATION_VERSION,
            "scope": "system",
            "name": label,
            "created_at": now_iso,
            "target_device": "all",
            "device_count": len(devices_map),
            "global_config": global_export,
            "photo_collections": photo_lib["photo_collections"],
            "photo_metadata": photo_lib["photo_metadata"],
            "preset_collections": photo_lib["preset_collections"],
            "devices": devices_map,
        }

    if target_coordinator is None:
        raise ValueError("A Device backup needs a target Device")
    dev_snap = _serialize_device_snapshot(hass, target_coordinator)
    label = name.strip() or f"{dev_snap['title']} ({now.strftime('%Y-%m-%d %H:%M')})"
    return {
        "id": backup_id,
        "schema": "latter.backup.v1",
        "version": INTEGRATION_VERSION,
        "scope": "device",
        "name": label,
        "created_at": now_iso,
        "target_device": target_coordinator.device_slug,
        "device_count": 1,
        "device": dev_snap,
    }


def _build_restored_device_config(
    coord: Any, incoming_cfg: dict[str, Any], *, preserve_slug: bool
) -> dict[str, Any]:
    cfg_copy = dict(incoming_cfg)
    if preserve_slug:
        cfg_copy[CONF_DEVICE_SLUG] = coord.device_slug
    merged: dict[str, Any] = dict(coord.device_data)
    cleanable = {
        k: cfg_copy[k]
        for k in DEVICE_SETTING_KEYS
        if k in cfg_copy and cfg_copy[k] is not None
    }
    if cleanable:
        try:
            sanitized = clean_device_settings(
                cleanable,
                current=merged,
                supports_hw_jpeg=bool(getattr(coord, "supports_hw_jpeg", False)),
            )
        except SettingsScopeError as err:
            raise ValueError(str(err)) from err
        merged.update(sanitized)

    for nullable_ble_key in (
        CONF_BLE_REF_POWER,
        CONF_BLE_DEVICE_ATTENUATION,
        CONF_BLE_DEVICE_MAX_RADIUS_M,
        CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    ):
        if nullable_ble_key in cfg_copy and cfg_copy[nullable_ble_key] is None:
            merged.pop(nullable_ble_key, None)

    if CONF_SITE_ID in cfg_copy and cfg_copy[CONF_SITE_ID] is not None:
        raw_site = str(cfg_copy[CONF_SITE_ID]).strip().lower()
        clean_site = re.sub(r"[^a-z0-9_-]+", "_", raw_site).strip("_-")[:_MAX_SITE_ID_LEN]
        merged[CONF_SITE_ID] = clean_site or DEFAULT_SITE_ID
    if preserve_slug:
        merged[CONF_DEVICE_SLUG] = coord.device_slug
    return merged


async def _async_apply_device_snapshot_to_coordinator(
    hass: HomeAssistant,
    coord: Any,
    dev_snap: dict[str, Any],
    *,
    preserve_slug: bool = True,
) -> None:
    """Restore a pre-validated device snapshot onto a target `LatterCoordinator`."""
    incoming_cfg = dict(dev_snap.get("device_config") or {})
    await coord.async_mutate_device_config(
        lambda _cur: _build_restored_device_config(
            coord, incoming_cfg, preserve_slug=preserve_slug
        ),
        apply_options=True,
    )
    coord.sync_ble_tracker()

    raw_area_id = str(dev_snap.get("active_area_id") or "").strip()
    if raw_area_id and ar.async_get(hass).async_get_area(raw_area_id) is not None:
        coord.active_area_id = raw_area_id
    raw_slot = dev_snap.get("active_remote_slot")
    if isinstance(raw_slot, int) and not isinstance(raw_slot, bool):
        coord.active_remote_slot = max(1, min(_MAX_REMOTE_SLOTS, int(raw_slot)))

    coord.schedule_persist_runtime_state()


def _preclean_system_global_config(global_cfg_in: dict[str, Any]) -> dict[str, Any]:
    """Phase 1 pure validation for System backup `global_config` (all `GLOBAL_CONFIG_KEYS`)."""
    backup_keys = (*SYSTEM_SETTING_KEYS, *BACKUP_EXTRA_SYSTEM_KEYS)
    sys_cleanable = {
        k: global_cfg_in[k]
        for k in backup_keys
        if k in global_cfg_in and global_cfg_in[k] is not None
    }
    try:
        return clean_system_backup_settings(sys_cleanable) if sys_cleanable else {}
    except SettingsScopeError as err:
        raise ValueError(str(err)) from err


async def _async_commit_system_global_config(
    hass: HomeAssistant,
    sanitized_sys: dict[str, Any] | None,
    *,
    expected_system_rev: int | None = None,
) -> None:
    """Phase 2 atomic persistence of pre-cleaned System `global_config` with rev guard."""
    async with get_system_config_lock(hass):
        if expected_system_rev is not None and int(
            expected_system_rev
        ) != get_system_config_rev(hass):
            raise BackupConflictError(
                "Settings changed in another session; refreshed latest state."
            )
        if sanitized_sys is None:
            return
        domain_data = get_domain_data(hass)
        global_cfg = domain_data.global_config
        for k in GLOBAL_CONFIG_KEYS:
            if k != CONF_SECURITY_PIN_HASH and k in sanitized_sys:
                global_cfg[k] = sanitized_sys[k]
        global_cfg[CONF_SYSTEM_CONFIG_REV] = get_system_config_rev(hass) + 1
        domain_data.device_groups_cache = None
        if (sys_obj := get_latter_system(hass)) is not None:
            sys_obj.config = global_cfg
        if domain_data.global_store is not None:
            await domain_data.global_store.async_save(global_cfg)
    mark_studio_ble_dirty(hass)
    if (sys_obj := get_latter_system(hass)) is not None:
        sys_obj.bind_feed_listeners()


def _validate_system_bundle_phase1(
    bundle: dict[str, Any], coordinators: list[Any]
) -> tuple[dict[str, Any] | None, list[tuple[Any, dict[str, Any]]]]:
    """Validate and pre-clean the entire System bundle before mutating any state."""
    sanitized_sys: dict[str, Any] | None = None
    if (raw_global := bundle.get("global_config")) is not None:
        if not isinstance(raw_global, dict):
            raise ValueError("Backup bundle 'global_config' must be an object")
        sanitized_sys = _preclean_system_global_config(raw_global)

    if "photo_collections" in bundle and bundle["photo_collections"] is not None and not isinstance(bundle["photo_collections"], list):
        raise ValueError("Backup bundle 'photo_collections' must be a list")
    if "photo_metadata" in bundle and bundle["photo_metadata"] is not None and not isinstance(bundle["photo_metadata"], dict):
        raise ValueError("Backup bundle 'photo_metadata' must be an object")
    if "preset_collections" in bundle and bundle["preset_collections"] is not None and not isinstance(bundle["preset_collections"], dict):
        raise ValueError("Backup bundle 'preset_collections' must be an object")

    planned_devices: list[tuple[Any, dict[str, Any]]] = []
    if (raw_devices := bundle.get("devices")) is not None:
        if not isinstance(raw_devices, dict):
            raise ValueError("Backup bundle 'devices' must be an object")
        for coord in coordinators:
            if (snap := raw_devices.get(coord.device_slug)) is not None:
                if not isinstance(snap, dict):
                    raise ValueError(
                        f"Backup bundle device entry '{coord.device_slug}' must be an object"
                    )
                _build_restored_device_config(
                    coord, dict(snap.get("device_config") or {}), preserve_slug=True
                )
                planned_devices.append((coord, snap))
    return sanitized_sys, planned_devices


async def async_restore_backup_bundle(
    hass: HomeAssistant,
    bundle: dict[str, Any],
    coordinators: list[Any],
    target_coordinator: Any | None = None,
    *,
    expected_system_rev: int | None = None,
    expected_device_rev: int | None = None,
) -> dict[str, Any]:
    """Restore a System or Device backup bundle atomically (Phase 1 validate, Phase 2 commit)."""
    if not isinstance(bundle, dict) or bundle.get("schema") != "latter.backup.v1":
        raise ValueError("Invalid Latter backup bundle schema")

    scope = str(bundle.get("scope") or "device")
    if scope == "system":
        sanitized_sys, planned_devices = _validate_system_bundle_phase1(
            bundle, coordinators
        )
        if sanitized_sys is not None or expected_system_rev is not None:
            await _async_commit_system_global_config(
                hass, sanitized_sys, expected_system_rev=expected_system_rev
            )
        if any(
            k in bundle
            for k in ("photo_collections", "photo_metadata", "preset_collections")
        ):
            await hass.async_add_executor_job(
                restore_photo_library_metadata,
                hass,
                bundle.get("photo_collections"),
                bundle.get("photo_metadata"),
                bundle.get("preset_collections"),
            )
        restored_slugs = {coord.device_slug for coord, _snap in planned_devices}
        if len(planned_devices) > 1:
            await asyncio.gather(
                *(
                    _async_apply_device_snapshot_to_coordinator(
                        hass, coord, snap, preserve_slug=True
                    )
                    for coord, snap in planned_devices
                )
            )
        elif planned_devices:
            coord, snap = planned_devices[0]
            await _async_apply_device_snapshot_to_coordinator(
                hass, coord, snap, preserve_slug=True
            )
        sys_obj = get_latter_system(hass)
        if sys_obj is not None:
            await sys_obj.async_refresh_weather_forecast(coalesce=False)
            await sys_obj.async_refresh_calendar_agenda(coalesce=False)
        ordered_coords = sorted(
            coordinators, key=lambda c: bool(getattr(c, "is_ble_tag", False))
        )
        if ordered_coords:
            await asyncio.gather(
                *(
                    coord.async_on_global_config_updated(
                        skip_shared_feed_refresh=(sys_obj is not None or idx > 0)
                    )
                    for idx, coord in enumerate(ordered_coords)
                )
            )
        notify_studio_subscribers(hass)
        return {"scope": "system", "restored_devices": len(restored_slugs)}

    dev_snap = bundle.get("device")
    if not isinstance(dev_snap, dict):
        raise ValueError("Backup bundle is missing 'device' payload")
    if target_coordinator is None:
        raise ValueError("A Device backup must be restored onto a selected Device")
    _build_restored_device_config(
        target_coordinator,
        dict(dev_snap.get("device_config") or {}),
        preserve_slug=True,
    )
    async with target_coordinator.config_lock:
        if expected_device_rev is not None and int(expected_device_rev) != int(
            getattr(target_coordinator, "device_config_rev", 0)
        ):
            raise BackupConflictError(
                "Settings changed in another session; refreshed latest state."
            )
        await _async_apply_device_snapshot_to_coordinator(
            hass, target_coordinator, dev_snap, preserve_slug=True
        )
    notify_studio_subscribers(hass)
    return {
        "scope": "device",
        "target_device": target_coordinator.device_slug,
        "restored_devices": 1,
    }
