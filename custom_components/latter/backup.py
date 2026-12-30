"""Home Assistant Backup platform callbacks and System/Device JSON export/import bundles."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
import copy
import re
import secrets
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util

from .const import (
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_REF_POWER,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_SLUG,
    CONF_GAMES_ITEMS,
    CONF_SECURITY_PIN_HASH,
    CONF_SITE_ID,
    CONF_SYSTEM_CONFIG_REV,
    CONF_TOOLS_ITEMS,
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
from .identity import device_mac, get_bound_esphome_device
from .protocol_codec import REMOTE_MAX_RECORDS
from .protocol_specs import DEVICE_PREF_SPECS, resolve_device_pref_value
from .setting_specs import (
    BACKUP_EXTRA_SYSTEM_KEYS,
    DEVICE_CONFIG_EXPORT_KEYS as DEVICE_CONFIG_EXPORT_KEYS,
    DEVICE_SETTING_KEYS,
    SYSTEM_SETTING_KEYS,
)
from .studio.settings_cleaners import (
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
_MAC_RE: Final = re.compile(r"^(?:[0-9a-fA-F]{2}[:\-]){5}[0-9a-fA-F]{2}$|^[0-9a-fA-F]{12}$")


class BackupConflictError(ValueError):
    """Raised when `expected_config_rev` mismatches the live revision during backup restore."""


def normalize_backup_site_id(raw: Any) -> str:
    """Normalize a backup `site_id` value into a safe lowercase identifier."""
    raw_site = str(raw).strip().lower()
    clean_site = re.sub(r"[^a-z0-9_-]+", "_", raw_site).strip("_-")[:_MAX_SITE_ID_LEN]
    return clean_site or DEFAULT_SITE_ID


def _normalize_mac(raw: str) -> str:
    clean = str(raw or "").strip()
    if not clean or not _MAC_RE.fullmatch(clean):
        return ""
    return str(dr.format_mac(clean)).lower()


def resolve_coordinator_backup_identity(
    hass: HomeAssistant, coordinator: Any
) -> tuple[str, str, str]:
    """Return `(backup_key, unique_id, mac)` for `coordinator` (stable `unique_id`/MAC, slug fallback)."""
    live_sub = (
        coordinator.live_subentry()
        if callable(getattr(coordinator, "live_subentry", None))
        else getattr(coordinator, "subentry", None)
    )
    uid = str(getattr(live_sub, "unique_id", "") or "").strip()
    mac = ""
    esp_dev_id = getattr(coordinator, "esphome_device_id", None)
    if esp_dev_id:
        esp_dev = get_bound_esphome_device(hass, esp_dev_id)
        if esp_dev is not None:
            mac = _normalize_mac(device_mac(esp_dev))
    if not mac:
        mac = _normalize_mac(str(coordinator.get_opt(CONF_BLE_TARGET_ADDRESS) or ""))
    backup_key = uid or (f"mac:{mac}" if mac else str(coordinator.device_slug))
    return backup_key, uid, mac


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Flush dirty per-device runtime stores to disk before HA creates a backup."""
    if peek_domain_data(hass) is None:
        return

    for coord in iter_coordinators(hass):
        await coord.async_flush_runtime_state_if_dirty()


async def async_post_backup(hass: HomeAssistant) -> None:
    """Complete Home Assistant Core backup hook."""


def _serialize_device_snapshot(hass: HomeAssistant, coordinator: Any) -> dict[str, Any]:
    """Build a portable dictionary snapshot of a single device's Latter config & stable identity."""
    pref_keys = {s.key for s in DEVICE_PREF_SPECS}
    dev_cfg: dict[str, Any] = {}
    for k in DEVICE_CONFIG_EXPORT_KEYS:
        val = coordinator.get_opt(k)
        if val is not None:
            dev_cfg[k] = val
        elif k in pref_keys:
            dev_cfg[k] = resolve_device_pref_value(coordinator.device_data, k)
        elif k == CONF_TOOLS_ITEMS:
            dev_cfg[k] = coordinator.prefs.tools_items_csv
        elif k == CONF_GAMES_ITEMS:
            dev_cfg[k] = coordinator.prefs.games_items_csv
    dev_cfg.setdefault(CONF_DEVICE_GROUP, DEFAULT_DEVICE_GROUP)
    backup_key, uid, mac = resolve_coordinator_backup_identity(hass, coordinator)
    return {
        "backup_key": backup_key,
        "unique_id": uid,
        "mac": mac,
        "device_slug": coordinator.device_slug,
        "title": coordinator.device_slug.replace("_", " ").title(),
        "device_group": str(dev_cfg.get(CONF_DEVICE_GROUP) or DEFAULT_DEVICE_GROUP),
        "display_shape": coordinator.display_shape,
        "active_area_id": coordinator.presence.active_area_id or "",
        "active_speaker": coordinator.media.active_speaker,
        "active_remote_slot": coordinator.media.active_remote_slot,
        "device_config": dev_cfg,
    }


def build_backup_bundle(
    hass: HomeAssistant,
    scope: str,
    coordinators: list[Any],
    target_coordinator: Any | None = None,
    name: str = "",
) -> dict[str, Any]:
    """Construct a complete, portable JSON backup bundle keyed by stable `unique_id`/MAC (slug fallback)."""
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
        devices_map: dict[str, dict[str, Any]] = {}
        for coord in coordinators:
            snap = _serialize_device_snapshot(hass, coord)
            key = str(snap["backup_key"] or coord.device_slug)
            if key in devices_map:
                key = str(coord.subentry_id or coord.device_slug)
            devices_map[key] = snap
        label = name.strip() or f"System Backup ({now.strftime('%Y-%m-%d %H:%M')})"
        photo_lib = export_photo_library_metadata(hass)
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
        merged[CONF_SITE_ID] = normalize_backup_site_id(cfg_copy[CONF_SITE_ID])
    if preserve_slug:
        merged[CONF_DEVICE_SLUG] = coord.device_slug
    return merged


def _extract_snapshot_device_config(
    dev_snap: Mapping[str, Any], *, label: str = ""
) -> dict[str, Any]:
    """Return validated `device_config` dict from a backup snapshot, raising `ValueError` if malformed."""
    raw_cfg = dev_snap.get("device_config")
    if raw_cfg is None:
        return {}
    if not isinstance(raw_cfg, Mapping):
        prefix = f"Backup bundle device '{label}'" if label else "Backup bundle device"
        raise ValueError(f"{prefix} 'device_config' must be an object")
    return dict(raw_cfg)


async def _async_apply_device_snapshot_locked(
    hass: HomeAssistant,
    coord: Any,
    dev_snap: dict[str, Any],
    *,
    preserve_slug: bool = True,
) -> None:
    """Restore a pre-validated device snapshot assuming caller already holds `coord.config_lock`."""
    incoming_cfg = _extract_snapshot_device_config(dev_snap)
    await coord.prefs.async_mutate_device_config_locked(
        lambda _cur: _build_restored_device_config(
            coord, incoming_cfg, preserve_slug=preserve_slug
        ),
        apply_options=True,
    )
    coord.sync_ble_tracker()

    raw_area_id = str(dev_snap.get("active_area_id") or "").strip()
    if raw_area_id and ar.async_get(hass).async_get_area(raw_area_id) is not None:
        coord.presence.active_area_id = raw_area_id
    raw_slot = dev_snap.get("active_remote_slot")
    if isinstance(raw_slot, int) and not isinstance(raw_slot, bool):
        coord.media.active_remote_slot = max(1, min(_MAX_REMOTE_SLOTS, int(raw_slot)))

    coord.schedule_persist_runtime_state()


async def _async_apply_device_snapshot_to_coordinator(
    hass: HomeAssistant,
    coord: Any,
    dev_snap: dict[str, Any],
    *,
    preserve_slug: bool = True,
    expected_device_rev: int | None = None,
) -> None:
    """Restore a pre-validated device snapshot onto `coord` under `config_lock` with rollback."""
    async with coord.config_lock:
        if expected_device_rev is not None and int(expected_device_rev) != int(
            coord.prefs.device_config_rev
        ):
            raise BackupConflictError(
                "Settings changed in another session; refreshed latest state."
            )
        _build_restored_device_config(
            coord,
            _extract_snapshot_device_config(dev_snap),
            preserve_slug=preserve_slug,
        )
        prev_snap = coord.prefs.capture_rollback_snapshot()
        try:
            await _async_apply_device_snapshot_locked(
                hass, coord, dev_snap, preserve_slug=preserve_slug
            )
        except Exception:
            await coord.prefs.async_restore_rollback_snapshot_locked(
                prev_snap, sync_ble=True
            )
            raise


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


async def _async_commit_system_global_config_locked(
    hass: HomeAssistant,
    sanitized_sys: dict[str, Any] | None,
) -> None:
    """Phase 2 persistence of pre-cleaned System `global_config` assuming caller holds `system_config_lock`."""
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


async def _async_rollback_system_global_config_locked(
    hass: HomeAssistant, prev_global_cfg: dict[str, Any]
) -> None:
    """Restore `global_config` in memory and on disk assuming caller holds `system_config_lock`."""
    domain_data = get_domain_data(hass)
    domain_data.global_config.clear()
    domain_data.global_config.update(prev_global_cfg)
    domain_data.device_groups_cache = None
    if (sys_obj := get_latter_system(hass)) is not None:
        sys_obj.config = domain_data.global_config
    if domain_data.global_store is not None:
        with contextlib.suppress(Exception):
            await domain_data.global_store.async_save(domain_data.global_config)


def _index_backup_device_snapshots(
    raw_devices: Mapping[str, Any],
) -> tuple[
    dict[str, tuple[str, dict[str, Any]]],
    dict[str, tuple[str, dict[str, Any]]],
    dict[str, tuple[str, dict[str, Any]]],
]:
    """Validate snapshot types and index by `(by_unique_id, by_mac, by_slug)`."""
    by_uid: dict[str, tuple[str, dict[str, Any]]] = {}
    by_mac: dict[str, tuple[str, dict[str, Any]]] = {}
    by_slug: dict[str, tuple[str, dict[str, Any]]] = {}
    for raw_key, snap in raw_devices.items():
        bkey = str(raw_key)
        if not isinstance(snap, dict):
            raise ValueError(f"Backup bundle device entry '{bkey}' must be an object")
        _extract_snapshot_device_config(snap, label=bkey)
        uid = str(snap.get("unique_id") or "").strip()
        mac = _normalize_mac(str(snap.get("mac") or ""))
        if not mac and bkey.startswith("mac:"):
            mac = _normalize_mac(bkey[4:])
        slug = str(snap.get("device_slug") or "").strip()
        if uid:
            by_uid.setdefault(uid, (bkey, snap))
        if bkey and bkey not in by_uid:
            by_uid.setdefault(bkey, (bkey, snap))
        if mac:
            by_mac.setdefault(mac, (bkey, snap))
        if slug:
            by_slug.setdefault(slug, (bkey, snap))
        if bkey and bkey not in by_slug:
            by_slug.setdefault(bkey, (bkey, snap))
    return by_uid, by_mac, by_slug


def _match_coordinator_snapshot(
    hass: HomeAssistant,
    coord: Any,
    indexes: tuple[
        dict[str, tuple[str, dict[str, Any]]],
        dict[str, tuple[str, dict[str, Any]]],
        dict[str, tuple[str, dict[str, Any]]],
    ],
    claimed_keys: set[str],
) -> tuple[str, dict[str, Any], str] | None:
    """Resolve `(backup_key, snap, matched_by)` by `unique_id` -> `mac` -> `device_slug`."""
    by_uid, by_mac, by_slug = indexes
    _bkey, uid, mac = resolve_coordinator_backup_identity(hass, coord)
    for lookup, probe, reason in (
        (by_uid, uid, "unique_id"),
        (by_mac, mac, "mac"),
        (by_slug, str(coord.device_slug), "device_slug"),
    ):
        if probe and (hit := lookup.get(probe)) is not None and hit[0] not in claimed_keys:
            return hit[0], hit[1], reason
    return None


def _validate_system_bundle_phase1(
    hass: HomeAssistant,
    bundle: dict[str, Any],
    coordinators: list[Any],
    *,
    expected_device_revs: Mapping[str, int] | None = None,
) -> tuple[
    dict[str, Any] | None,
    list[tuple[Any, dict[str, Any], str, str]],
    list[dict[str, Any]],
]:
    """Stage & validate the entire System bundle before mutating any state."""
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

    planned_devices: list[tuple[Any, dict[str, Any], str, str]] = []
    skipped_outcomes: list[dict[str, Any]] = []
    if (raw_devices := bundle.get("devices")) is not None:
        if not isinstance(raw_devices, dict):
            raise ValueError("Backup bundle 'devices' must be an object")
        indexes = _index_backup_device_snapshots(raw_devices)
        claimed_keys: set[str] = set()
        for coord in coordinators:
            matched = _match_coordinator_snapshot(hass, coord, indexes, claimed_keys)
            if matched is None:
                skipped_outcomes.append(
                    {
                        "subentry_id": coord.subentry_id,
                        "device_slug": coord.device_slug,
                        "status": "skipped",
                        "reason": "not_in_backup",
                    }
                )
                continue
            bkey, snap, matched_by = matched
            claimed_keys.add(bkey)
            if (
                expected_device_revs is not None
                and (exp_rev := expected_device_revs.get(coord.subentry_id)) is not None
                and int(exp_rev) != int(coord.prefs.device_config_rev)
            ):
                raise BackupConflictError(
                    "Settings changed in another session; refreshed latest state."
                )
            _build_restored_device_config(
                coord, dict(snap.get("device_config") or {}), preserve_slug=True
            )
            planned_devices.append((coord, snap, bkey, matched_by))
        for raw_key, snap in raw_devices.items():
            bkey = str(raw_key)
            if bkey not in claimed_keys:
                skipped_outcomes.append(
                    {
                        "backup_key": bkey,
                        "device_slug": str(snap.get("device_slug") or ""),
                        "unique_id": str(snap.get("unique_id") or ""),
                        "status": "unmatched",
                        "reason": "device_not_found",
                    }
                )
    return sanitized_sys, planned_devices, skipped_outcomes


async def _async_restore_system_bundle(
    hass: HomeAssistant,
    bundle: dict[str, Any],
    coordinators: list[Any],
    *,
    expected_system_rev: int | None = None,
    expected_device_revs: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Acquire `system_config_lock` + sorted target `config_lock`s, validate, commit, or rollback."""
    ordered_input = sorted(coordinators, key=lambda c: str(c.subentry_id))
    has_photo_keys = any(
        k in bundle
        for k in ("photo_collections", "photo_metadata", "preset_collections")
    )
    async with contextlib.AsyncExitStack() as stack:
        await stack.enter_async_context(get_system_config_lock(hass))
        for coord in ordered_input:
            await stack.enter_async_context(coord.config_lock)

        if expected_system_rev is not None and int(
            expected_system_rev
        ) != get_system_config_rev(hass):
            raise BackupConflictError(
                "Settings changed in another session; refreshed latest state."
            )
        sanitized_sys, planned_devices, tail_outcomes = _validate_system_bundle_phase1(
            hass,
            bundle,
            ordered_input,
            expected_device_revs=expected_device_revs,
        )

        prev_global_cfg = copy.deepcopy(get_domain_data(hass).global_config)
        prev_photo_meta = (
            export_photo_library_metadata(hass) if has_photo_keys else None
        )
        coord_rollbacks = [
            (coord, coord.prefs.capture_rollback_snapshot())
            for coord, _snap, _bkey, _mby in planned_devices
        ]
        mutated_global = False
        mutated_photos = False
        mutated_coords: list[tuple[Any, dict[str, Any]]] = []
        try:
            if sanitized_sys is not None:
                mutated_global = True
                await _async_commit_system_global_config_locked(hass, sanitized_sys)
            if has_photo_keys:
                mutated_photos = True
                await hass.async_add_executor_job(
                    restore_photo_library_metadata,
                    hass,
                    bundle.get("photo_collections"),
                    bundle.get("photo_metadata"),
                    bundle.get("preset_collections"),
                )
            for (coord, snap, _bkey, _mby), (_rc, prev_snap) in zip(
                planned_devices, coord_rollbacks, strict=True
            ):
                mutated_coords.append((coord, prev_snap))
                await _async_apply_device_snapshot_locked(
                    hass, coord, snap, preserve_slug=True
                )
        except Exception:
            for prev_coord, prev_snap in reversed(mutated_coords):
                await prev_coord.prefs.async_restore_rollback_snapshot_locked(
                    prev_snap, sync_ble=True
                )
            if mutated_photos and prev_photo_meta is not None:
                with contextlib.suppress(Exception):
                    await hass.async_add_executor_job(
                        restore_photo_library_metadata,
                        hass,
                        prev_photo_meta.get("photo_collections"),
                        prev_photo_meta.get("photo_metadata"),
                        prev_photo_meta.get("preset_collections"),
                    )
            if mutated_global:
                await _async_rollback_system_global_config_locked(
                    hass, prev_global_cfg
                )
            raise

    restored_outcomes = [
        {
            "subentry_id": coord.subentry_id,
            "device_slug": coord.device_slug,
            "backup_key": bkey,
            "matched_by": matched_by,
            "status": "restored",
        }
        for coord, _snap, bkey, matched_by in planned_devices
    ]
    mark_studio_ble_dirty(hass)
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        sys_obj.bind_feed_listeners()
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
    return {
        "scope": "system",
        "restored_devices": len(restored_outcomes),
        "per_device_outcomes": [*restored_outcomes, *tail_outcomes],
    }


async def async_restore_backup_bundle(
    hass: HomeAssistant,
    bundle: dict[str, Any],
    coordinators: list[Any],
    target_coordinator: Any | None = None,
    *,
    expected_system_rev: int | None = None,
    expected_device_rev: int | None = None,
    expected_device_revs: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """Restore a System or Device backup bundle atomically (Phase 1 validate, Phase 2 commit/rollback)."""
    if not isinstance(bundle, dict) or bundle.get("schema") != "latter.backup.v1":
        raise ValueError("Invalid Latter backup bundle schema")

    scope = str(bundle.get("scope") or "device")
    if scope == "system":
        return await _async_restore_system_bundle(
            hass,
            bundle,
            coordinators,
            expected_system_rev=expected_system_rev,
            expected_device_revs=expected_device_revs,
        )

    dev_snap = bundle.get("device")
    if not isinstance(dev_snap, dict):
        raise ValueError("Backup bundle is missing 'device' payload")
    if target_coordinator is None:
        raise ValueError("A Device backup must be restored onto a selected Device")
    await _async_apply_device_snapshot_to_coordinator(
        hass,
        target_coordinator,
        dev_snap,
        preserve_slug=True,
        expected_device_rev=expected_device_rev,
    )
    notify_studio_subscribers(hass)
    return {
        "scope": "device",
        "target_device": target_coordinator.device_slug,
        "restored_devices": 1,
        "per_device_outcomes": [
            {
                "subentry_id": target_coordinator.subentry_id,
                "device_slug": target_coordinator.device_slug,
                "status": "restored",
                "matched_by": "target",
            }
        ],
    }
