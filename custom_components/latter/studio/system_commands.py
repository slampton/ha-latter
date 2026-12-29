"""Studio WebSocket `latter/system/command` handlers across System config, Groups, Photos, and Presence."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
import logging
import math
import re
from typing import Any, Final
from urllib.parse import quote

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util
import probatio as vol

from ..areas.registry import (
    all_climate_sensor_choices,
    all_illuminance_sensor_choices,
    area_illuminance_sensor_choices,
    resolve_area_ambient_light,
)
from ..areas.telemetry import bind_coordinator_area_listeners
from ..const import (
    CONF_AREA_CLIMATE_CONFIG,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_CATEGORY,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_BLE_TARGET_ADDRESS,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SECURITY_PIN,
    CONF_SECURITY_PIN_HASH,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_BLE_CATEGORY,
    DEFAULT_DEVICE_GROUP,
    DOMAIN,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
    normalize_device_slug,
)
from ..coordinator import LatterCoordinator
from ..doorbell import (
    async_schedule_door_speaker_restore,
    async_speak_to_doorbell_speaker,
    resolve_doorbell_targets,
)
from ..groups.device_groups import (
    BATCH_ALL_DEVICE_KEYS,
    DEFAULT_DEVICE_GROUPS,
    GROUP_ALL_DEVICE_KEYS,
    async_apply_group_baseline_to_coordinators,
    coordinator_supports_group_key,
    default_group_baseline_config,
    get_device_groups,
    get_device_groups_readonly,
    reset_builtin_group_entry,
    resolve_behavior_key_value,
    seed_group_baseline_from_coordinator,
)
from ..hub_registry import (
    get_domain_data,
    get_global_config,
    get_latter_system,
    get_system_config_lock,
    get_system_config_rev,
    get_wallpaper_transcode_sem,
    iter_coordinators,
    mark_studio_ble_dirty,
    notify_studio_subscribers,
)
from ..hub_sync import async_broadcast_global_config, async_save_global_config
from ..identity import (
    bound_elsewhere,
    device_entities,
    device_title,
    device_unique_id,
    get_bound_esphome_device,
    is_esphome_device,
    is_latter_compatible_esphome_device,
)
from ..presence.area_fusion import area_fusion_sensor_choices
from ..presence.ble_fabric import get_ble_fabric
from ..presence.ble_math import (
    BLE_OFFSET_MAX_DB,
    BLE_OFFSET_ZERO_EPS,
    MAX_SIGNATURE_SPOTS,
    extract_signature_spots,
    normalize_ble_scanner_offsets,
)
from ..protocol_policy import hash_security_pin
from ..protocol_specs import STUDIO_LIMITS
from ..wallpapers.media_import import (
    async_import_media_photos,
    list_media_folder_sync,
    resolve_media_path,
)
from ..wallpapers.models import (
    MAX_COLLECTION_NAME_LEN,
    MAX_MEDIA_IMPORT_BATCH,
    MAX_PHOTO_NAME_LEN,
)
from ..wallpapers.pools import (
    DEFAULT_PHOTO_LIBRARY_PAGE_SIZE,
    MAX_PHOTO_LIBRARY_PAGE_SIZE,
    browse_photo_library,
    rebind_collection_pool_coordinators,
)
from ..wallpapers.store import (
    bulk_update_photos,
    create_collection,
    delete_collection,
    delete_photo,
    rename_collection,
    update_photo_metadata,
)
from .device_commands import (
    CommandHandler,
    evaluate_bedtime_if_ready,
    validate_device_camera_lists,
    validate_remote_group_choice,
)
from .payload import (
    StudioCommandError,
    is_coordinator_online_for_studio,
    log_studio_event,
)
from .schema_helpers import (
    non_bool_int as _non_bool_int,
    non_bool_number as _non_bool_number,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from .settings_cleaners import (
    ILLUMINANCE_BRIGHT_LUX_MAX,
    ILLUMINANCE_DARK_LUX_MAX,
    MAX_ANNOUNCE_MESSAGE_LEN,
    MAX_ANNOUNCE_TITLE_LEN,
    MAX_IGNORED_DISCOVERED,
    clean_announcement,
    clean_area_climate,
    clean_area_fusion,
    clean_area_illuminance,
    clean_device_settings,
    clean_entity_id,
    clean_system_settings,
    system_settings_view,
)
from .state_gates import SENSITIVE_PERIMETER_CONFIG_KEYS, find_by_subentry_id

_LOGGER = logging.getLogger(__name__)

_GROUP_NAME_MAX_LEN: Final[int] = int(STUDIO_LIMITS["device_group_name_max_len"])
_GROUP_DESC_MAX_LEN: Final[int] = int(STUDIO_LIMITS["device_group_desc_max_len"])
_GROUP_ID_MAX_LEN: Final[int] = int(STUDIO_LIMITS["device_group_id_max_len"])
_DOORBELL_TEST_REPLY_MAX_LEN: Final[int] = int(STUDIO_LIMITS["doorbell_test_reply_max_len"])
_ENTITY_ID_MAX_LEN: Final[int] = int(STUDIO_LIMITS["entity_id_max_len"])
_GROUP_PREFIX_LEN: Final = 6
_MEDIA_THUMB_DIM: Final = 160
_CAMERA_PREVIEW_TTL_S: Final = 600
_DARK_LUX_MAX: Final[float] = ILLUMINANCE_DARK_LUX_MAX
_BRIGHT_LUX_MAX: Final[float] = ILLUMINANCE_BRIGHT_LUX_MAX
_BRIGHT_LUX_MIN_DELTA: Final = 5.0
_LUX_DECIMAL_CUTOFF: Final = 10.0
_MIN_POS_MEAN_SAMPLES: Final = 4
_SPARSE_POS_MEAN_CUTOFF: Final = 12
_RECORDER_CALIBRATION_DAYS: Final = 7
_RECORDER_HISTORY_FALLBACK_DAYS: Final = 3
_UPDATE_ENTITY_TIMEOUT_S: Final = 30
_IBEACON_PREFIX: Final = "ibeacon:"


def _check_expected_system_rev_locked(
    hass: HomeAssistant, body: Mapping[str, Any]
) -> None:
    """Reject stale System writes under `get_system_config_lock` with `conflict`."""
    expected_rev = body.get("expected_config_rev")
    if expected_rev is not None and int(expected_rev) != get_system_config_rev(hass):
        raise StudioCommandError(
            "conflict",
            "Settings changed in another session; refreshed latest state.",
        )


def _strip_sensitive_keys_inplace(cfg: dict[str, Any]) -> None:
    """Remove perimeter security policy keys from `cfg` in place."""
    for skey in SENSITIVE_PERIMETER_CONFIG_KEYS:
        cfg.pop(skey, None)


# ---------------------------------------------------------------------------
# System Settings, Device Groups, Batch Controls & Security PIN Handlers
# ---------------------------------------------------------------------------


async def _cmd_save_system_config(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    updates: dict[str, Any] = dict(clean_system_settings(dict(body.get("config") or {})))
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        eff_cams_raw = (
            updates[CONF_CAMERA_ENTITIES]
            if CONF_CAMERA_ENTITIES in updates
            else live_cfg.get(CONF_CAMERA_ENTITIES)
        )
        valid_cams = set(eff_cams_raw) if isinstance(eff_cams_raw, list) else set()
        if CONF_CAMERA_CONFIGS in updates and isinstance(
            updates[CONF_CAMERA_CONFIGS], Mapping
        ):
            updates[CONF_CAMERA_CONFIGS] = {
                cid: cfg
                for cid, cfg in updates[CONF_CAMERA_CONFIGS].items()
                if cid in valid_cams
            }
        elif CONF_CAMERA_ENTITIES in updates:
            raw_cfgs = live_cfg.get(CONF_CAMERA_CONFIGS)
            if isinstance(raw_cfgs, Mapping):
                pruned_cfgs = {
                    cid: cfg for cid, cfg in raw_cfgs.items() if cid in valid_cams
                }
                if pruned_cfgs != dict(raw_cfgs):
                    updates[CONF_CAMERA_CONFIGS] = pruned_cfgs
        changed = {k: v for k, v in updates.items() if live_cfg.get(k) != v}
        if changed:
            _, changed_keys = await async_save_global_config(hass, changed)
    if changed_keys:
        if "camera_entities" in changed_keys:
            dd = get_domain_data(hass)
            revoke_all = getattr(dd.camera_hub, "async_revoke_all_streams", None)
            if callable(revoke_all):
                await revoke_all()
            shutdown_aud = getattr(dd.camera_audio_manager, "async_shutdown", None)
            if callable(shutdown_aud):
                await shutdown_aud()
        await async_broadcast_global_config(hass, changed_keys)
        log_studio_event(hass, "INFO", "studio", "Saved System settings")


async def _cmd_create_device_group(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    g_name = str(body.get("name") or "").strip()[:_GROUP_NAME_MAX_LEN]
    g_desc = str(body.get("description") or "").strip()[:_GROUP_DESC_MAX_LEN]
    if not g_name:
        raise StudioCommandError("invalid_format", "A Device Group needs a name")
    g_id = (
        re.sub(r"[^a-z0-9]+", "_", g_name.lower()).strip("_")[:_GROUP_ID_MAX_LEN]
        or "group"
    )
    if g_id in (
        "auto",
        DEFAULT_DEVICE_GROUP,
        "all",
        "online",
        "roaming",
        "stationary",
    ):
        raise StudioCommandError(
            "invalid_format", f"'{g_name}' is a reserved Device Group name"
        )
    source_sub_id = str(body.get("source_subentry_id") or "").strip()
    assign_source = bool(body.get("assign_source"))
    include_display = bool(body.get("include_display", False))
    include_interface = bool(body.get("include_interface", False))
    source_coord: LatterCoordinator | None = None
    if source_sub_id:
        source_coord = find_by_subentry_id(iter_coordinators(hass), source_sub_id)
        if source_coord is None or source_coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{source_sub_id}'"
            )

    allow_sensitive = bool(body.get("_allow_sensitive", True))
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        groups = get_device_groups(hass)
        if any(g.get("id") == g_id for g in groups):
            raise StudioCommandError(
                "already_configured", f"A group named '{g_name}' already exists"
            )
        new_group: dict[str, Any] = {
            "id": g_id,
            "name": g_name,
            "description": g_desc or f"Custom group ({g_name})",
            "builtin": False,
            "include_display": include_display,
            "include_interface": include_interface,
            "device_config": default_group_baseline_config(
                include_display=include_display,
                include_interface=include_interface,
            ),
        }
        if source_coord is not None:
            seed_group_baseline_from_coordinator(new_group, source_coord)
        if not allow_sensitive and isinstance(new_group.get("device_config"), dict):
            _strip_sensitive_keys_inplace(new_group["device_config"])

        groups.append(new_group)
        _, changed_keys = await async_save_global_config(
            hass, {CONF_DEVICE_GROUPS: groups}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    if assign_source and source_coord is not None:
        async with source_coord.config_lock:
            source_coord.update_device_config(
                {**source_coord.device_data, CONF_DEVICE_GROUP: g_id},
                preserve_group=True,
                mark_applied=True,
            )
        source_coord.async_notify_listeners()


async def _cmd_delete_device_group(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    g_id = str(body.get("group_id") or "").strip()
    if not g_id:
        raise StudioCommandError("invalid_format", "group_id is required")
    if any(b["id"] == g_id for b in DEFAULT_DEVICE_GROUPS):
        raise StudioCommandError(
            "not_allowed", "Built-in Device Groups cannot be deleted"
        )
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        existing_groups = get_device_groups(hass)
        if not any(g.get("id") == g_id for g in existing_groups):
            raise StudioCommandError("not_found", f"Unknown Device Group '{g_id}'")
        groups = [g for g in existing_groups if g.get("id") != g_id]
        _, changed_keys = await async_save_global_config(
            hass, {CONF_DEVICE_GROUPS: groups}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    for c in iter_coordinators(hass):
        if (
            not c.is_ble_tag
            and str(c.get_opt(CONF_DEVICE_GROUP) or "").strip() == g_id
        ):
            async with c.config_lock:
                c.update_device_config(
                    {**c.device_data, CONF_DEVICE_GROUP: DEFAULT_DEVICE_GROUP},
                    mark_applied=True,
                )
            c.async_notify_listeners()


def _apply_group_scope_and_seed(
    hass: HomeAssistant,
    grp: dict[str, Any],
    body: dict[str, Any],
    all_coords: list[LatterCoordinator],
    *,
    allow_sensitive: bool = True,
) -> bool:
    """Update scope flags and optional source-device seeding on `grp`, returning `did_update`."""
    prev_cfg = grp.get("device_config")
    prev_sensitive = (
        {
            k: prev_cfg[k]
            for k in SENSITIVE_PERIMETER_CONFIG_KEYS
            if k in prev_cfg
        }
        if isinstance(prev_cfg, Mapping)
        else {}
    )
    did_update = False
    if "include_display" in body:
        grp["include_display"] = bool(body["include_display"])
        did_update = True
    if "include_interface" in body:
        grp["include_interface"] = bool(body["include_interface"])
        did_update = True
    if "include_display" in body or "include_interface" in body:
        seeded_defs = default_group_baseline_config(
            include_display=bool(grp.get("include_display", False)),
            include_interface=bool(grp.get("include_interface", False)),
        )
        cur_cfg = dict(grp.get("device_config") or {})
        for k, v in seeded_defs.items():
            cur_cfg.setdefault(k, v)
        grp["device_config"] = cur_cfg

    source_sub_id = str(body.get("source_subentry_id") or "").strip()
    raw_copy_keys = body.get("copy_keys")
    if source_sub_id:
        source_coord = find_by_subentry_id(all_coords, source_sub_id)
        if source_coord is None or source_coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{source_sub_id}'"
            )
        only_keys: list[str] | None = None
        if raw_copy_keys is not None:
            if not isinstance(raw_copy_keys, list):
                raise StudioCommandError("invalid_format", "copy_keys must be a list")
            only_keys = [
                str(k).strip()
                for k in raw_copy_keys
                if str(k).strip() in GROUP_ALL_DEVICE_KEYS
                and (
                    allow_sensitive
                    or str(k).strip() not in SENSITIVE_PERIMETER_CONFIG_KEYS
                )
            ]
            if not only_keys:
                raise StudioCommandError(
                    "invalid_format", "copy_keys contains no supported group keys"
                )
        seed_group_baseline_from_coordinator(
            grp, source_coord, only_keys=only_keys
        )
        did_update = True
    if not allow_sensitive and isinstance(grp.get("device_config"), dict):
        _strip_sensitive_keys_inplace(grp["device_config"])
        for skey, sval in prev_sensitive.items():
            grp["device_config"][skey] = sval
    return did_update


def _apply_group_config_updates(
    grp: dict[str, Any],
    raw_updates: dict[str, Any],
    global_cfg: dict[str, Any],
) -> bool:
    """Validate and merge `raw_updates` into `grp['device_config']`."""
    filtered = {k: v for k, v in raw_updates.items() if k in GROUP_ALL_DEVICE_KEYS}
    if not filtered:
        raise StudioCommandError(
            "invalid_format",
            "No supported Device Group baseline settings in payload",
        )
    cleaned = clean_device_settings(filtered, current=grp.get("device_config"))
    validate_remote_group_choice(cleaned, global_cfg)
    validate_device_camera_lists(cleaned, global_cfg)
    group_updates = {k: v for k, v in cleaned.items() if k in GROUP_ALL_DEVICE_KEYS}
    if not group_updates:
        return False
    dev_cfg = dict(
        grp.get("device_config")
        or default_group_baseline_config(
            include_display=bool(grp.get("include_display", False)),
            include_interface=bool(grp.get("include_interface", False)),
        )
    )
    dev_cfg.update(group_updates)
    grp["device_config"] = dev_cfg
    return True


def _replace_builtin_group_with_default(
    groups: list[dict[str, Any]], g_id: str
) -> dict[str, Any]:
    """Reset built-in `g_id` in `groups` in place and return the reset entry."""
    reset_grp = reset_builtin_group_entry(g_id)
    if reset_grp is None:
        raise StudioCommandError(
            "not_allowed",
            "Only built-in Device Groups can be reset to preset defaults",
        )
    for idx_g, existing_g in enumerate(groups):
        if existing_g.get("id") == g_id:
            groups[idx_g] = reset_grp
            break
    return reset_grp


async def _cmd_update_group_baseline(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    g_id = str(body.get("group_id") or "").strip()
    is_reset = body.get("reset_to_default") is True
    allow_sensitive = bool(body.get("_allow_sensitive", True))
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_global_cfg = get_global_config(hass)
        groups = get_device_groups(hass)
        grp = next((g for g in groups if g.get("id") == g_id), None)
        if grp is None:
            raise StudioCommandError("not_found", f"Unknown Device Group '{g_id}'")

        all_coords = list(iter_coordinators(hass))
        member_targets = [
            c for c in all_coords if not c.is_ble_tag and c.device_group == g_id
        ]

        if is_reset:
            prev_cfg = grp.get("device_config")
            prev_sensitive = (
                {
                    k: prev_cfg[k]
                    for k in SENSITIVE_PERIMETER_CONFIG_KEYS
                    if k in prev_cfg
                }
                if isinstance(prev_cfg, Mapping)
                else {}
            )
            grp = _replace_builtin_group_with_default(groups, g_id)
            if not allow_sensitive and isinstance(grp.get("device_config"), dict):
                _strip_sensitive_keys_inplace(grp["device_config"])
                if grp.get("include_interface"):
                    grp["device_config"].update(prev_sensitive)
        else:
            did_update = _apply_group_scope_and_seed(
                hass, grp, body, all_coords, allow_sensitive=allow_sensitive
            )
            raw_updates = dict(body.get("config") or {})
            if not allow_sensitive:
                _strip_sensitive_keys_inplace(raw_updates)
            if raw_updates and _apply_group_config_updates(
                grp, raw_updates, live_global_cfg
            ):
                did_update = True
            if not did_update:
                raise StudioCommandError(
                    "invalid_format",
                    "Provide baseline settings, scope toggles, or a source Device to update the group",
                )
        _, changed_keys = await async_save_global_config(
            hass, {CONF_DEVICE_GROUPS: groups}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)

    if member_targets:
        apply_grp = (
            grp
            if allow_sensitive
            else {
                **grp,
                "device_config": {
                    k: v
                    for k, v in (grp.get("device_config") or {}).items()
                    if k not in SENSITIVE_PERIMETER_CONFIG_KEYS
                },
            }
        )
        await async_apply_group_baseline_to_coordinators(apply_grp, member_targets)
    await evaluate_bedtime_if_ready(hass)
    verb = "Reset preset defaults" if is_reset else "Updated baseline"
    log_studio_event(
        hass,
        "INFO",
        "studio",
        f"{verb} for '{grp.get('name', g_id)}' ({len(member_targets)} Device(s))",
    )


def _extract_batch_updates_payload(
    body: dict[str, Any],
    all_coords_full: list[LatterCoordinator],
    global_cfg: dict[str, Any],
    *,
    allow_sensitive: bool = True,
    allow_empty: bool = False,
) -> dict[str, Any]:
    """Resolve and validate batch updates from `config` and optional `source_subentry_id`."""
    raw_updates = dict(body.get("config") or {})
    source_sub_id = str(body.get("source_subentry_id") or "").strip()
    raw_copy_keys = body.get("copy_keys")
    allowed_keys = (
        BATCH_ALL_DEVICE_KEYS
        if allow_sensitive
        else (BATCH_ALL_DEVICE_KEYS - SENSITIVE_PERIMETER_CONFIG_KEYS)
    )

    if source_sub_id:
        source_coord = find_by_subentry_id(all_coords_full, source_sub_id)
        if source_coord is None or source_coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{source_sub_id}'"
            )
        if not isinstance(raw_copy_keys, list) or not raw_copy_keys:
            raise StudioCommandError(
                "invalid_format",
                "copy_keys is required when copying batch settings from a Device",
            )
        src_data = source_coord.device_data
        for raw_k in raw_copy_keys:
            ck = str(raw_k or "").strip()
            if ck in allowed_keys and coordinator_supports_group_key(
                source_coord, ck
            ):
                raw_updates[ck] = (
                    source_coord.wallpaper_source
                    if ck == CONF_WALLPAPER_SOURCE
                    else resolve_behavior_key_value(src_data, ck)
                )

    filtered = {k: v for k, v in raw_updates.items() if k in allowed_keys}
    if not filtered:
        if allow_empty:
            return {}
        raise StudioCommandError(
            "invalid_format", "No supported batch device settings in payload"
        )
    validated_once = clean_device_settings(filtered, current=None)
    validate_remote_group_choice(validated_once, global_cfg)
    validate_device_camera_lists(validated_once, global_cfg)
    return filtered


def _extract_per_device_batch_patches(
    body: dict[str, Any],
    all_coords: list[LatterCoordinator],
    global_cfg: dict[str, Any],
    *,
    allow_sensitive: bool = True,
) -> dict[str, tuple[LatterCoordinator, dict[str, Any]]]:
    """Validate optional `per_device_patches` mapping `subentry_id -> patch` before mutating any Device."""
    raw_map = body.get("per_device_patches")
    if not raw_map:
        return {}
    if not isinstance(raw_map, Mapping):
        raise StudioCommandError(
            "invalid_format", "per_device_patches must be a mapping"
        )
    allowed_keys = (
        BATCH_ALL_DEVICE_KEYS
        if allow_sensitive
        else (BATCH_ALL_DEVICE_KEYS - SENSITIVE_PERIMETER_CONFIG_KEYS)
    )
    resolved: dict[str, tuple[LatterCoordinator, dict[str, Any]]] = {}
    for raw_sub_id, raw_patch in raw_map.items():
        sub_id = str(raw_sub_id or "").strip()
        coord = find_by_subentry_id(all_coords, sub_id)
        if coord is None or coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{sub_id}'"
            )
        if not isinstance(raw_patch, Mapping):
            raise StudioCommandError(
                "invalid_format", f"Patch for Device '{sub_id}' must be an object"
            )
        dev_filtered = {
            k: v for k, v in raw_patch.items() if k in allowed_keys
        }
        if not dev_filtered:
            raise StudioCommandError(
                "invalid_format",
                f"No supported batch settings for Device '{sub_id}'",
            )
        validated = clean_device_settings(
            dev_filtered,
            current=None,
            supports_hw_jpeg=coord.supports_hw_jpeg,
        )
        validate_remote_group_choice(validated, global_cfg)
        validate_device_camera_lists(validated, global_cfg)
        resolved[coord.subentry_id] = (coord, dev_filtered)
    return resolved


def _select_batch_target_coordinators(
    hass: HomeAssistant,
    all_coords: list[LatterCoordinator],
    raw_target: str,
) -> list[LatterCoordinator]:
    """Filter non-BLE coordinators matching `raw_target`, rejecting unknown group targets."""
    if raw_target == "all":
        return all_coords
    if raw_target == "online":
        return [c for c in all_coords if is_coordinator_online_for_studio(hass, c)]
    if raw_target == "roaming":
        return [c for c in all_coords if c.is_roaming_device]
    if raw_target == "stationary":
        return [c for c in all_coords if not c.is_roaming_device]
    target_id = (
        raw_target[_GROUP_PREFIX_LEN:].strip()
        if raw_target.startswith("group:")
        else raw_target
    )
    known_group_ids = {DEFAULT_DEVICE_GROUP} | {
        str(g.get("id") or "").strip()
        for g in get_device_groups_readonly(hass)
        if str(g.get("id") or "").strip()
    }
    if not target_id or target_id not in known_group_ids:
        raise StudioCommandError("not_found", f"Unknown batch target '{raw_target}'")
    return [c for c in all_coords if c.device_group == target_id]


async def _async_apply_batch_to_coordinator(
    coord: LatterCoordinator,
    filtered: dict[str, Any],
    *,
    expected_rev: int | None = None,
) -> bool:
    """Apply supported `filtered` batch settings to a single `coord` under `config_lock`."""
    dev_filtered = {
        k: v for k, v in filtered.items() if coordinator_supports_group_key(coord, k)
    }
    if not dev_filtered:
        return False
    async with coord.config_lock:
        if expected_rev is not None and int(expected_rev) != coord.device_config_rev:
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        dev_cleaned = clean_device_settings(
            dev_filtered,
            current=coord.device_data,
            supports_hw_jpeg=coord.supports_hw_jpeg,
        )
        merged = {**coord.device_data, **dev_cleaned}
        wp_override = CONF_WALLPAPER_SOURCE in dev_cleaned
        if wp_override and CONF_WALLPAPER_MODE not in dev_cleaned:
            wp_val = str(merged.get(CONF_WALLPAPER_SOURCE) or "").strip()
            merged[CONF_WALLPAPER_MODE] = "single" if wp_val else "off"
        if (
            CONF_WALLPAPER_COLLECTION in dev_cleaned
            and CONF_WALLPAPER_MODE not in dev_cleaned
        ):
            col_val = str(merged.get(CONF_WALLPAPER_COLLECTION) or "").strip()
            merged[CONF_WALLPAPER_MODE] = "collection" if col_val else "off"
        if (
            CONF_SCREENSAVER_PHOTO_COLLECTION in dev_cleaned
            and CONF_SCREENSAVER_PHOTO_MODE not in dev_cleaned
        ):
            ss_col = str(merged.get(CONF_SCREENSAVER_PHOTO_COLLECTION) or "").strip()
            merged[CONF_SCREENSAVER_PHOTO_MODE] = "collection" if ss_col else "off"
        if merged != coord.device_data or wp_override:
            if wp_override:
                wp_val = str(merged.get(CONF_WALLPAPER_SOURCE) or "").strip()
                coord.current_wallpaper = wp_val
                coord.set_configured_wallpaper_source(wp_val)
            coord.update_device_config(merged, defer_apply=True)
            await coord.async_apply_options()
            return True
    return False


async def _cmd_apply_batch_device_setting(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    if body.get("expected_config_rev") is not None:
        async with get_system_config_lock(hass):
            _check_expected_system_rev_locked(hass, body)
    allow_sensitive = bool(body.get("_allow_sensitive", True))
    raw_target = str(body.get("target") or "all").strip() or "all"
    all_coords_full = list(iter_coordinators(hass))
    all_coords = [c for c in all_coords_full if not c.is_ble_tag]
    per_device = _extract_per_device_batch_patches(
        body, all_coords, global_cfg, allow_sensitive=allow_sensitive
    )
    filtered = _extract_batch_updates_payload(
        body,
        all_coords_full,
        global_cfg,
        allow_sensitive=allow_sensitive,
        allow_empty=bool(per_device),
    )
    raw_dev_revs = body.get("expected_device_revs")
    expected_dev_revs: dict[str, int] = (
        {str(k): int(v) for k, v in raw_dev_revs.items()}
        if isinstance(raw_dev_revs, Mapping)
        else {}
    )
    planned: dict[str, tuple[LatterCoordinator, dict[str, Any]]] = {}
    if filtered:
        for c in _select_batch_target_coordinators(hass, all_coords, raw_target):
            planned[c.subentry_id] = (c, dict(filtered))
    for sub_id, (c, dev_patch) in per_device.items():
        if sub_id in planned:
            planned[sub_id][1].update(dev_patch)
        else:
            planned[sub_id] = (c, dict(dev_patch))
    for sub_id, (c, _patch) in planned.items():
        if (exp_rev := expected_dev_revs.get(sub_id)) is not None and exp_rev != c.device_config_rev:
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
    saved_flags = (
        list(
            await asyncio.gather(
                *(
                    _async_apply_batch_to_coordinator(
                        c, patch, expected_rev=expected_dev_revs.get(sub_id)
                    )
                    for sub_id, (c, patch) in planned.items()
                )
            )
        )
        if planned
        else []
    )
    if any(saved_flags):
        await evaluate_bedtime_if_ready(hass)


async def _cmd_rotate_signing_key(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    _body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    sys_obj = get_latter_system(hass)
    if sys_obj is None:
        raise StudioCommandError("not_ready", "Latter System is not initialized")
    await sys_obj.async_rotate_hmac_secret()
    log_studio_event(hass, "INFO", "system", "Rotated HTTP resource signing key")


def _reset_pin_lockout(
    hass: HomeAssistant, coord: LatterCoordinator | None = None
) -> None:
    """Clear per-Device PIN brute-force lockout state after an admin PIN update or clear."""
    if coord is not None:
        coord.pin_lockout.reset(coord.subentry_id)
        coord.schedule_persist_runtime_state()
        return
    for c in iter_coordinators(hass):
        c.pin_lockout.reset()
        c.schedule_persist_runtime_state()


async def _cmd_set_device_security_pin(
    hass: HomeAssistant, target_sub_id: str, body: dict[str, Any]
) -> None:
    target_coord = find_by_subentry_id(iter_coordinators(hass), target_sub_id)
    if target_coord is None:
        raise StudioCommandError(
            "not_found", f"No Latter Device with subentry_id '{target_sub_id}'"
        )
    if target_coord.is_ble_tag:
        raise StudioCommandError(
            "not_supported", "BLE tags do not support a security PIN"
        )
    is_clear = bool(body.get("clear"))
    if is_clear:
        pin_hash = ""
        log_msg = f"Cleared security PIN for '{target_coord.device_slug}'"
    else:
        raw_pin = str(body.get("pin") or "").strip()
        try:
            pin_hash = await hass.async_add_executor_job(hash_security_pin, raw_pin)
        except ValueError as err:
            raise StudioCommandError("invalid_format", str(err)) from err
        log_msg = f"Updated security PIN for '{target_coord.device_slug}'"

    async with target_coord.config_lock:
        cur_data = target_coord.device_data
        if (
            is_clear
            and not target_coord.device_security_pin_hash
            and CONF_SECURITY_PIN not in cur_data
        ):
            _reset_pin_lockout(hass, target_coord)
            return
        merged_pin_cfg: dict[str, Any] = {
            **cur_data,
            CONF_SECURITY_PIN_HASH: pin_hash,
        }
        merged_pin_cfg.pop(CONF_SECURITY_PIN, None)
        target_coord.update_device_config(merged_pin_cfg, defer_apply=True)
        await target_coord.async_apply_options()
    _reset_pin_lockout(hass, target_coord)
    target_coord.refresh_pin_session_key()
    log_studio_event(hass, "INFO", target_coord.device_slug, log_msg)


async def _cmd_set_system_security_pin(
    hass: HomeAssistant, body: dict[str, Any]
) -> None:
    if body.get("clear"):
        changed_keys: set[str] = set()
        async with get_system_config_lock(hass):
            live_cfg = get_global_config(hass)
            if not str(live_cfg.get(CONF_SECURITY_PIN_HASH) or "").strip():
                _reset_pin_lockout(hass)
                return
            _, changed_keys = await async_save_global_config(
                hass, {CONF_SECURITY_PIN_HASH: ""}
            )
        _reset_pin_lockout(hass)
        if changed_keys:
            await async_broadcast_global_config(hass, changed_keys)
            for coord in iter_coordinators(hass):
                if not coord.is_ble_tag and not coord.has_device_security_pin:
                    coord.refresh_pin_session_key()
            log_studio_event(hass, "INFO", "system", "Cleared System security PIN")
        return

    raw_pin = str(body.get("pin") or "").strip()
    try:
        pin_hash = await hass.async_add_executor_job(hash_security_pin, raw_pin)
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    async with get_system_config_lock(hass):
        _, changed_keys = await async_save_global_config(
            hass, {CONF_SECURITY_PIN_HASH: pin_hash}
        )
    _reset_pin_lockout(hass)
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        for coord in iter_coordinators(hass):
            if not coord.is_ble_tag and not coord.has_device_security_pin:
                coord.refresh_pin_session_key()
        log_studio_event(hass, "INFO", "system", "Updated System security PIN")


async def _cmd_set_security_pin(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    target_sub_id = str(body.get("subentry_id") or "").strip()
    if target_sub_id:
        await _cmd_set_device_security_pin(hass, target_sub_id, body)
        return
    await _cmd_set_system_security_pin(hass, body)


# ---------------------------------------------------------------------------
# Photo Library, Media Import, Announcements & Camera Preview Handlers
# ---------------------------------------------------------------------------


def _payload_device(
    hass: HomeAssistant, body: dict[str, Any], purpose: str
) -> LatterCoordinator:
    """Return the Device a System command names in its payload (`subentry_id`), else fail."""
    coords: list[LatterCoordinator] = list(iter_coordinators(hass))
    coord = find_by_subentry_id(coords, str(body.get("subentry_id") or ""))
    if coord is None:
        raise StudioCommandError("not_found", f"Choose {purpose}")
    return coord


async def _cmd_test_doorbell_speaker(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    speaker_coord = _payload_device(hass, body, "the Device to test from")
    cameras = system_settings_view(global_cfg)["camera_entities"]
    cam_ent = str(body.get("camera_entity") or "").strip()
    if not cameras:
        raise StudioCommandError(
            "invalid_format", "Add a camera in Shared entities first"
        )
    if cam_ent not in cameras:
        raise StudioCommandError(
            "not_allowed", f"'{cam_ent}' isn't one of the System cameras"
        )
    msg = str(body.get("message") or "").strip()
    if not msg:
        raise StudioCommandError("invalid_format", "message is required")
    target_info = resolve_doorbell_targets(
        hass, cam_ent, speaker_coord.volume_overrides
    )
    door_spk = str(target_info.get("door_speaker") or "").strip()
    if not door_spk:
        raise StudioCommandError(
            "not_supported",
            f"No door speaker is linked to '{cam_ent}'",
        )
    async with speaker_coord.doorbell_talk_lock:
        try:
            prev_vol = await async_speak_to_doorbell_speaker(
                hass,
                door_spk,
                msg,
                tts_lead_in=bool(target_info.get("tts_lead_in")),
                reraise=True,
            )
        except (HomeAssistantError, ServiceValidationError) as err:
            raise StudioCommandError("command_failed", str(err)) from err
        async_schedule_door_speaker_restore(hass, speaker_coord, door_spk, msg, prev_vol)


async def _cmd_send_announcement(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    announcement = clean_announcement(
        body, {c.device_slug for c in iter_coordinators(hass) if not c.is_ble_tag}
    )
    data = dict(announcement["data"])
    if announcement["include_camera"]:
        cameras = system_settings_view(global_cfg)["camera_entities"]
        if not cameras:
            raise StudioCommandError(
                "invalid_format",
                "Add a camera in Shared entities first, or turn off the camera snapshot",
            )
        data["camera_entity"] = cameras[0]
    try:
        await hass.services.async_call(
            DOMAIN, announcement["service"], data, blocking=True
        )
    except (HomeAssistantError, ServiceValidationError) as err:
        raise StudioCommandError("command_failed", str(err)) from err


def _prune_group_baseline_deleted_photos(
    dev_cfg: dict[str, Any], deleted_ids: set[str]
) -> bool:
    """Prune deleted photo IDs from one Device Group baseline dict, returning True when mutated."""
    changed = False
    raw_favs = dev_cfg.get(CONF_WALLPAPER_FAVORITES)
    if isinstance(raw_favs, list):
        kept_favs = [f for f in raw_favs if f not in deleted_ids]
        if kept_favs != raw_favs:
            dev_cfg[CONF_WALLPAPER_FAVORITES] = kept_favs
            changed = True
        if dev_cfg.get(CONF_WALLPAPER_MODE) == "custom" and not kept_favs:
            dev_cfg[CONF_WALLPAPER_MODE] = "off"
            dev_cfg[CONF_WALLPAPER_SOURCE] = ""
            dev_cfg[CONF_WALLPAPER_CYCLE_MINUTES] = 0
            changed = True
    if (
        dev_cfg.get(CONF_WALLPAPER_MODE) == "single"
        and dev_cfg.get(CONF_WALLPAPER_SOURCE) in deleted_ids
    ):
        dev_cfg[CONF_WALLPAPER_MODE] = "off"
        dev_cfg[CONF_WALLPAPER_SOURCE] = ""
        dev_cfg[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        changed = True
    raw_ss = dev_cfg.get(CONF_SCREENSAVER_PHOTO_IDS)
    if isinstance(raw_ss, list):
        kept_ss = [f for f in raw_ss if f not in deleted_ids]
        if kept_ss != raw_ss:
            dev_cfg[CONF_SCREENSAVER_PHOTO_IDS] = kept_ss
            changed = True
        if dev_cfg.get(CONF_SCREENSAVER_PHOTO_MODE) == "custom" and not kept_ss:
            dev_cfg[CONF_SCREENSAVER_PHOTO_MODE] = "off"
            dev_cfg[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
            changed = True
    if (
        dev_cfg.get(CONF_SCREENSAVER_PHOTO_MODE) == "single"
        and dev_cfg.get(CONF_SCREENSAVER_PHOTO_SOURCE) in deleted_ids
    ):
        dev_cfg[CONF_SCREENSAVER_PHOTO_MODE] = "off"
        dev_cfg[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        changed = True
    return changed


async def _prune_deleted_photos_from_device_groups(
    hass: HomeAssistant, deleted_ids: set[str]
) -> None:
    """Prune deleted photo IDs from saved Device Group baselines under `system_config_lock`."""
    if not deleted_ids:
        return
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        groups = [dict(g) for g in get_device_groups(hass)]
        any_changed = False
        for grp in groups:
            raw_cfg = grp.get("device_config")
            if not isinstance(raw_cfg, Mapping):
                continue
            dev_cfg = dict(raw_cfg)
            if _prune_group_baseline_deleted_photos(dev_cfg, deleted_ids):
                grp["device_config"] = dev_cfg
                any_changed = True
        if any_changed:
            _, changed_keys = await async_save_global_config(
                hass, {CONF_DEVICE_GROUPS: groups}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


async def _prune_deleted_collection_from_device_groups(
    hass: HomeAssistant, collection_id: str
) -> None:
    """Prune a deleted collection from saved Device Group baselines under `system_config_lock`."""
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        groups = [dict(g) for g in get_device_groups(hass)]
        any_changed = False
        for grp in groups:
            raw_cfg = grp.get("device_config")
            if not isinstance(raw_cfg, Mapping):
                continue
            dev_cfg = dict(raw_cfg)
            mutated = False
            if (
                dev_cfg.get(CONF_WALLPAPER_MODE) == "collection"
                and dev_cfg.get(CONF_WALLPAPER_COLLECTION) == collection_id
            ):
                dev_cfg[CONF_WALLPAPER_MODE] = "off"
                dev_cfg[CONF_WALLPAPER_COLLECTION] = ""
                dev_cfg[CONF_WALLPAPER_SOURCE] = ""
                dev_cfg[CONF_WALLPAPER_CYCLE_MINUTES] = 0
                mutated = True
            if (
                dev_cfg.get(CONF_SCREENSAVER_PHOTO_MODE) == "collection"
                and dev_cfg.get(CONF_SCREENSAVER_PHOTO_COLLECTION) == collection_id
            ):
                dev_cfg[CONF_SCREENSAVER_PHOTO_MODE] = "off"
                dev_cfg[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
                mutated = True
            if mutated:
                grp["device_config"] = dev_cfg
                any_changed = True
        if any_changed:
            _, changed_keys = await async_save_global_config(
                hass, {CONF_DEVICE_GROUPS: groups}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


def _prune_wallpaper_deleted_ids(
    coord: LatterCoordinator, merged: dict[str, Any], deleted_ids: set[str]
) -> bool:
    """Prune `deleted_ids` from a coordinator's wallpaper pool, returning True when mutated."""
    changed = False
    wp_favs = [f for f in coord.wallpaper_favorites if f not in deleted_ids]
    if wp_favs != coord.wallpaper_favorites:
        merged[CONF_WALLPAPER_FAVORITES] = wp_favs
        changed = True
    if coord.wallpaper_mode == "single" and coord.configured_wallpaper_source in deleted_ids:
        merged[CONF_WALLPAPER_MODE] = "off"
        merged[CONF_WALLPAPER_SOURCE] = ""
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        coord.current_wallpaper = ""
        coord.set_configured_wallpaper_source("")
        return True
    if coord.wallpaper_mode == "custom" and not wp_favs:
        merged[CONF_WALLPAPER_MODE] = "off"
        merged[CONF_WALLPAPER_SOURCE] = ""
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        coord.current_wallpaper = ""
        return True
    if coord.current_wallpaper in deleted_ids or coord.wallpaper_source in deleted_ids:
        coord.current_wallpaper = ""
        return True
    return changed


def _prune_screensaver_deleted_ids(
    coord: LatterCoordinator, merged: dict[str, Any], deleted_ids: set[str]
) -> bool:
    """Prune `deleted_ids` from a coordinator's screensaver pool, returning True when mutated."""
    changed = False
    ss_ids = [f for f in coord.screensaver_photo_ids if f not in deleted_ids]
    if ss_ids != coord.screensaver_photo_ids:
        merged[CONF_SCREENSAVER_PHOTO_IDS] = ss_ids
        changed = True
    if (
        coord.screensaver_photo_mode == "single"
        and coord.configured_screensaver_photo_source in deleted_ids
    ) or (coord.screensaver_photo_mode == "custom" and not ss_ids):
        merged[CONF_SCREENSAVER_PHOTO_MODE] = "off"
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        coord.current_screensaver_photo = ""
        return True
    if (
        coord.current_screensaver_photo in deleted_ids
        or coord.screensaver_photo_source in deleted_ids
    ):
        coord.current_screensaver_photo = ""
        return True
    return changed


async def _prune_coordinator_deleted_photos(
    coord: LatterCoordinator, deleted_ids: set[str]
) -> None:
    """Prune `deleted_ids` from a single coordinator's wallpaper and screensaver pools under lock."""
    async with coord.config_lock:
        merged = dict(coord.device_data)
        wp_changed = _prune_wallpaper_deleted_ids(coord, merged, deleted_ids)
        ss_changed = _prune_screensaver_deleted_ids(coord, merged, deleted_ids)
        if wp_changed or ss_changed:
            if merged != coord.device_data:
                coord.update_device_config(merged, mark_applied=True)
            coord.bind_wallpaper_cycle_timer()
            coord.bind_screensaver_cycle_timer()
            coord.async_notify_listeners()


async def _prune_deleted_photos_from_coordinators(
    hass: HomeAssistant, deleted_ids: set[str]
) -> None:
    """Remove deleted photo IDs from all Devices' wallpaper & screensaver pools under each lock."""
    if not deleted_ids:
        return
    targets = [c for c in iter_coordinators(hass) if not c.is_ble_tag]
    if targets:
        await asyncio.gather(
            *(_prune_coordinator_deleted_photos(c, deleted_ids) for c in targets)
        )


async def _prune_coordinator_deleted_collection(
    coord: LatterCoordinator, collection_id: str
) -> None:
    """Clear references to a deleted collection on a single coordinator under `config_lock`."""
    async with coord.config_lock:
        merged = dict(coord.device_data)
        changed = False
        if (
            coord.wallpaper_mode == "collection"
            and coord.wallpaper_collection == collection_id
        ):
            merged[CONF_WALLPAPER_MODE] = "off"
            merged[CONF_WALLPAPER_COLLECTION] = ""
            merged[CONF_WALLPAPER_SOURCE] = ""
            merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
            coord.current_wallpaper = ""
            coord.set_configured_wallpaper_source("")
            changed = True
        if (
            coord.screensaver_photo_mode == "collection"
            and coord.screensaver_photo_collection == collection_id
        ):
            merged[CONF_SCREENSAVER_PHOTO_MODE] = "off"
            merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
            coord.current_screensaver_photo = ""
            changed = True
        if changed:
            coord.update_device_config(merged, mark_applied=True)
            coord.bind_wallpaper_cycle_timer()
            coord.bind_screensaver_cycle_timer()
            coord.async_notify_listeners()


async def _prune_deleted_collection_from_coordinators(
    hass: HomeAssistant, collection_id: str
) -> None:
    """Clear references to a deleted collection from all Devices' wallpaper & screensaver pools."""
    targets = [c for c in iter_coordinators(hass) if not c.is_ble_tag]
    if targets:
        await asyncio.gather(
            *(_prune_coordinator_deleted_collection(c, collection_id) for c in targets)
        )


async def _cmd_create_photo_collection(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    raw_name = str(body.get("name") or "").strip()
    if not raw_name:
        raise StudioCommandError("invalid_format", "Collection name is required")
    try:
        col = await hass.async_add_executor_job(create_collection, hass, raw_name)
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    extra["collection"] = col
    notify_studio_subscribers(hass)


async def _cmd_rename_photo_collection(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    col_id = str(body.get("collection_id") or "").strip()
    raw_name = str(body.get("name") or "").strip()
    if not col_id or not raw_name:
        raise StudioCommandError(
            "invalid_format", "collection_id and name are required"
        )
    try:
        col = await hass.async_add_executor_job(
            rename_collection, hass, col_id, raw_name
        )
    except ValueError as err:
        code = "not_found" if "Unknown collection" in str(err) else "invalid_format"
        raise StudioCommandError(code, str(err)) from err
    extra["collection"] = col
    notify_studio_subscribers(hass)


async def _cmd_delete_photo_collection(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    col_id = str(body.get("collection_id") or "").strip()
    if not col_id:
        raise StudioCommandError("invalid_format", "collection_id is required")
    deleted = await hass.async_add_executor_job(delete_collection, hass, col_id)
    if not deleted:
        raise StudioCommandError("not_found", f"Unknown collection '{col_id}'")
    await _prune_deleted_collection_from_device_groups(hass, col_id)
    await _prune_deleted_collection_from_coordinators(hass, col_id)
    notify_studio_subscribers(hass)


async def _cmd_update_photo_metadata(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    photo_id = str(body.get("photo_id") or "").strip()
    if not photo_id:
        raise StudioCommandError("invalid_format", "photo_id is required")
    name = body.get("name") if "name" in body else None
    crop = body.get("crop") if "crop" in body else None
    collections = body.get("collections") if "collections" in body else None
    if name is None and crop is None and collections is None:
        raise StudioCommandError(
            "invalid_format", "Provide name, crop, or collections to update"
        )
    try:
        res = await hass.async_add_executor_job(
            lambda: update_photo_metadata(
                hass,
                photo_id,
                name=name,
                crop=crop,
                collections=collections,
            )
        )
    except ValueError as err:
        code = "not_found" if "Unknown photo" in str(err) else "invalid_format"
        raise StudioCommandError(code, str(err)) from err
    crop_changed = bool(res.pop("crop_changed", False))
    extra["photo"] = res
    if crop_changed or collections is not None:
        for c in iter_coordinators(hass):
            if c.is_ble_tag:
                continue
            if photo_id in {
                c.wallpaper_source,
                c.screensaver_photo_source,
            } or (
                collections is not None
                and "collection" in {c.wallpaper_mode, c.screensaver_photo_mode}
            ):
                c.bind_wallpaper_cycle_timer()
                c.bind_screensaver_cycle_timer()
                c.async_notify_listeners()
    notify_studio_subscribers(hass)


async def _cmd_bulk_update_photos(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    photo_ids = body.get("photo_ids")
    if not isinstance(photo_ids, list) or not photo_ids:
        raise StudioCommandError("invalid_format", "photo_ids must be a non-empty list")
    add_col = body.get("add_collection")
    rem_col = body.get("remove_collection")
    do_delete = bool(body.get("delete", False))
    if not do_delete and not add_col and not rem_col:
        raise StudioCommandError(
            "invalid_format",
            "Specify add_collection, remove_collection, or delete",
        )
    try:
        res = await hass.async_add_executor_job(
            lambda: bulk_update_photos(
                hass,
                photo_ids,
                add_collection=add_col,
                remove_collection=rem_col,
                delete=do_delete,
            )
        )
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    if res["deleted_ids"]:
        deleted_set = set(res["deleted_ids"])
        await _prune_deleted_photos_from_device_groups(hass, deleted_set)
        await _prune_deleted_photos_from_coordinators(hass, deleted_set)
    elif res["updated"] > 0:
        rebind_collection_pool_coordinators(hass)
    extra["bulk_result"] = res
    notify_studio_subscribers(hass)


async def _cmd_delete_photo(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    photo_id = str(body.get("photo_id") or "").strip()
    if not photo_id:
        raise StudioCommandError("invalid_format", "photo_id is required")
    deleted = await hass.async_add_executor_job(delete_photo, hass, photo_id)
    if not deleted:
        raise StudioCommandError(
            "not_found", "That photo isn't a deletable custom photo"
        )
    await _prune_deleted_photos_from_device_groups(hass, {photo_id})
    await _prune_deleted_photos_from_coordinators(hass, {photo_id})
    notify_studio_subscribers(hass)


async def _cmd_browse_photo_library(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    sys_obj = get_latter_system(hass)
    sign_fn = (
        sys_obj.url_signer.sign_payload_resource
        if sys_obj is not None and sys_obj.url_signer is not None
        else None
    )
    if sign_fn is None:
        first_coord = next(iter(iter_coordinators(hass)), None)
        if first_coord is not None:
            sign_fn = first_coord.sign_payload_resource
    raw_ids = body.get("ids")
    ids_arg: list[str] | None = (
        [str(i or "").strip() for i in raw_ids] if isinstance(raw_ids, list) else None
    )
    page_result = browse_photo_library(
        "system",
        sign_resource=sign_fn,
        page=int(body.get("page") or 1),
        page_size=int(body.get("page_size") or DEFAULT_PHOTO_LIBRARY_PAGE_SIZE),
        collection=str(body.get("collection") or ""),
        query=str(body.get("query") or ""),
        exclude_dynamic=bool(body.get("exclude_dynamic", False)),
        ids=ids_arg,
    )
    extra.update(page_result)


async def _cmd_browse_media_folder(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    root = str(body.get("root") or "").strip()
    subpath = str(body.get("subpath") or "").strip()
    media_dirs = getattr(hass.config, "media_dirs", None)
    try:
        listing = await hass.async_add_executor_job(
            list_media_folder_sync, media_dirs, root, subpath
        )
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    sys_obj = get_latter_system(hass)
    used_root = str(listing.get("root") or "")
    for img in listing.get("images") or []:
        rel = str(img.get("relpath") or "")
        img["thumb_url"] = (
            sys_obj.url_signer.build_media_preview_url(
                used_root, rel, _MEDIA_THUMB_DIM, _MEDIA_THUMB_DIM
            )
            if (sys_obj is not None and used_root and rel and not img.get("too_large"))
            else ""
        )
    extra.update(listing)


async def _cmd_import_media_photos(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    root = str(body.get("root") or "").strip()
    paths = body.get("paths")
    if not root:
        raise StudioCommandError("invalid_format", "root is required")
    media_dirs = getattr(hass.config, "media_dirs", None)
    if not isinstance(media_dirs, Mapping) or root not in media_dirs:
        raise StudioCommandError(
            "invalid_format", f"Unknown media folder root '{root}'"
        )
    if not isinstance(paths, list) or not paths:
        raise StudioCommandError(
            "invalid_format", "Select at least one photo to import"
        )
    clean_paths = [str(p or "").strip() for p in paths if str(p or "").strip()]
    if not clean_paths:
        raise StudioCommandError(
            "invalid_format", "Select at least one photo to import"
        )
    if len(clean_paths) > MAX_MEDIA_IMPORT_BATCH:
        raise StudioCommandError(
            "invalid_format",
            f"Cannot import more than {MAX_MEDIA_IMPORT_BATCH} photos in one batch",
        )
    collection_id = str(body.get("collection_id") or "").strip()
    new_col_name = str(body.get("new_collection_name") or "").strip()
    deduplicate = bool(body.get("deduplicate", True))
    if not collection_id and new_col_name:
        has_valid_file = await hass.async_add_executor_job(
            lambda: any(
                (resolved := resolve_media_path(media_dirs, root, p)) is not None
                and resolved.is_file()
                for p in clean_paths
            )
        )
        if not has_valid_file:
            raise StudioCommandError("invalid_format", "No valid media files selected")

    sem = get_wallpaper_transcode_sem(hass)
    try:
        result = await async_import_media_photos(
            hass,
            media_dirs,
            root,
            clean_paths,
            collection_id=collection_id or None,
            deduplicate=deduplicate,
            new_collection_name=new_col_name if not collection_id else None,
            transcode_sem=sem,
        )
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    effective_col_id = str(result.get("collection_id") or collection_id)
    extra["import_result"] = {
        "imported": result["imported"],
        "skipped": result["skipped"],
        "failed": result["failed"],
        "collection_id": effective_col_id,
    }
    if result["imported"] > 0 or result.get("tagged_duplicates", 0) > 0:
        rebind_collection_pool_coordinators(hass)
    notify_studio_subscribers(hass)


async def _cmd_mint_camera_preview_url(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    cam_ent = clean_entity_id(
        body.get("camera_entity"),
        ("camera",),
        strict=False,
        label="camera_entity",
    )
    if not cam_ent:
        raise StudioCommandError(
            "invalid_format", "camera_entity must be a valid camera.* entity ID"
        )
    if hass.states.get(cam_ent) is None:
        raise StudioCommandError("not_found", f"Camera '{cam_ent}' was not found")
    sys_obj = get_latter_system(hass)
    if sys_obj is None:
        raise StudioCommandError("not_ready", "Latter System is not initialized")
    sig = sys_obj.url_signer.sign_on_demand_resource(
        f"camera:{cam_ent}|320|180|square|0|contain",
        ttl_s=_CAMERA_PREVIEW_TTL_S,
    )
    extra["camera_entity"] = cam_ent
    extra["preview_url"] = (
        f"/api/latter/camera/system"
        f"?entity_id={quote(cam_ent, safe='')}&w=320&h=180&shape=square&rot=0&fit=contain&sig={sig}"
    )
    extra["expires_in"] = _CAMERA_PREVIEW_TTL_S


# ---------------------------------------------------------------------------
# Area Presence, Illuminance Calibration, BLE Signatures & Onboarding Handlers
# ---------------------------------------------------------------------------


async def _cmd_set_ble_scanner_offset(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    scanner_source = str(body.get("scanner_source") or "").strip().upper()
    if not scanner_source:
        raise StudioCommandError("invalid_format", "scanner_source is required")
    raw_offset = body.get("offset_db", 0.0)
    if isinstance(raw_offset, bool):
        raise StudioCommandError("invalid_format", "offset_db must be a number")
    try:
        offset_val = float(raw_offset if raw_offset is not None else 0.0)
    except (TypeError, ValueError) as err:
        raise StudioCommandError("invalid_format", f"Invalid offset_db: {err}") from None
    if not math.isfinite(offset_val):
        raise StudioCommandError("invalid_format", "offset_db must be a finite number")

    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        offsets = normalize_ble_scanner_offsets(live_cfg.get(CONF_BLE_SCANNER_OFFSETS))
        if abs(offset_val) < BLE_OFFSET_ZERO_EPS:
            offsets.pop(scanner_source, None)
        else:
            clamped_new = max(-BLE_OFFSET_MAX_DB, min(BLE_OFFSET_MAX_DB, offset_val))
            offsets[scanner_source] = round(clamped_new, 1)
        _, changed_keys = await async_save_global_config(
            hass, {CONF_BLE_SCANNER_OFFSETS: offsets}
        )
    if changed_keys:
        mark_studio_ble_dirty(hass)
        await async_broadcast_global_config(hass, changed_keys)


async def _cmd_set_area_fusion(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    area_id = str(body.get("area_id") or "").strip()
    if not area_id or ar.async_get(hass).async_get_area(area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{area_id}'")
    allowed_sensors = {s["entity_id"] for s in area_fusion_sensor_choices(hass, area_id)}
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_fusion = live_cfg.get(CONF_AREA_FUSION_CONFIG) or {}
        fusion_cfg = dict(raw_fusion) if isinstance(raw_fusion, dict) else {}
        current_area = fusion_cfg.get(area_id)
        fusion_cfg[area_id] = clean_area_fusion(
            current_area if isinstance(current_area, dict) else {},
            {k: body[k] for k in ("mode", "threshold_pct", "sensors") if k in body},
            allowed_sensors,
        )
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_FUSION_CONFIG: fusion_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        fabric = get_ble_fabric(hass)
        fabric.rebind_fusion_sensor_listener()
        fabric.notify_ble_areas_changed()
        fabric.notify_occupancy_listeners()


def _percentile(sorted_vals: list[float], q: float) -> float:
    """Linearly interpolated percentile (`q` in `0..1`) over a non-empty sorted list."""
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = max(0.0, min(1.0, q)) * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = min(len(sorted_vals) - 1, lo + 1)
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _append_non_negative_float(dest: list[float], raw: Any) -> None:
    if raw is None or isinstance(raw, bool):
        return
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return
    if math.isfinite(val) and val >= 0.0:
        dest.append(val)


def compute_illuminance_calibration_from_stats(
    rows: list[Mapping[str, Any]],
) -> tuple[float, float] | None:
    """Derive `(dark_lux, bright_lux)` from hourly HA recorder statistics or history buckets."""
    mins: list[float] = []
    means: list[float] = []
    maxes: list[float] = []
    for row in rows:
        _append_non_negative_float(mins, row.get("min"))
        _append_non_negative_float(means, row.get("mean"))
        _append_non_negative_float(maxes, row.get("max"))
    if not means:
        return None
    mins_sorted = sorted(mins or means)
    means_sorted = sorted(means)
    maxes_sorted = sorted(maxes)
    dark_raw = max(0.0, min(_DARK_LUX_MAX, _percentile(mins_sorted, 0.10)))
    dark_lux = round(dark_raw, 1) if dark_raw < _LUX_DECIMAL_CUTOFF else float(round(dark_raw))

    pos_means = [v for v in means_sorted if v > dark_lux + 0.1]
    pos_maxes = [v for v in maxes_sorted if v > dark_lux + 0.1]
    if len(pos_means) >= _SPARSE_POS_MEAN_CUTOFF:
        bright_raw = _percentile(pos_means, 0.90)
    elif pos_means:
        p90_mean = _percentile(pos_means, 0.90)
        if pos_maxes:
            bright_raw = max(p90_mean, _percentile(pos_maxes, 0.75))
        else:
            bright_raw = (
                p90_mean if len(pos_means) >= _MIN_POS_MEAN_SAMPLES else max(pos_means)
            )
    elif pos_maxes:
        bright_raw = _percentile(pos_maxes, 0.75)
    else:
        bright_raw = _percentile(means_sorted, 0.90)
    bright_raw = max(dark_lux + _BRIGHT_LUX_MIN_DELTA, min(_BRIGHT_LUX_MAX, bright_raw))
    bright_lux = (
        round(bright_raw, 1) if bright_raw < _LUX_DECIMAL_CUTOFF else float(round(bright_raw))
    )
    return (dark_lux, bright_lux)


def _refresh_coordinators_ambient_light(
    hass: HomeAssistant, *, rebind_listeners: bool = False
) -> None:
    """Clear ambient-light deadband caches, optionally rebind Area listeners, and notify coordinators."""
    for coord in iter_coordinators(hass):
        coord.last_ambient_light = ("", None, "")
        if rebind_listeners and not coord.is_ble_tag:
            bind_coordinator_area_listeners(coord)
        coord.invalidate_domains("area_telemetry")


async def _cmd_set_area_illuminance(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    area_id = str(body.get("area_id") or "").strip()
    if not area_id or ar.async_get(hass).async_get_area(area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{area_id}'")
    allowed_sensors = {
        str(s["entity_id"]) for s in all_illuminance_sensor_choices(hass)
    }
    entity_changed = False
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_lux = live_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG) or {}
        lux_cfg = dict(raw_lux) if isinstance(raw_lux, dict) else {}
        current_area = lux_cfg.get(area_id)
        prev_ent = (
            str(current_area.get("entity_id") or "auto")
            if isinstance(current_area, dict)
            else "auto"
        )
        cleaned = clean_area_illuminance(
            current_area if isinstance(current_area, dict) else {},
            {k: body[k] for k in ("entity_id", "dark_lux", "bright_lux") if k in body},
            allowed_sensors,
        )
        entity_changed = str(cleaned.get("entity_id") or "auto") != prev_ent
        lux_cfg[area_id] = cleaned
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_ILLUMINANCE_CONFIG: lux_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        _refresh_coordinators_ambient_light(hass, rebind_listeners=entity_changed)


async def _cmd_set_area_climate(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    area_id = str(body.get("area_id") or "").strip()
    if not area_id or ar.async_get(hass).async_get_area(area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{area_id}'")
    temp_choices, hum_choices = all_climate_sensor_choices(hass)
    allowed_temp = {str(s["entity_id"]) for s in temp_choices}
    allowed_hum = {str(s["entity_id"]) for s in hum_choices}
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_climate = live_cfg.get(CONF_AREA_CLIMATE_CONFIG) or {}
        climate_cfg = dict(raw_climate) if isinstance(raw_climate, dict) else {}
        current_area = climate_cfg.get(area_id)
        cleaned = clean_area_climate(
            current_area if isinstance(current_area, dict) else {},
            {
                k: body[k]
                for k in ("temperature_entity", "humidity_entity")
                if k in body
            },
            allowed_temp,
            allowed_hum,
        )
        if (
            cleaned.get("temperature_entity") == "auto"
            and cleaned.get("humidity_entity") == "auto"
        ):
            climate_cfg.pop(area_id, None)
        else:
            climate_cfg[area_id] = cleaned
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_CLIMATE_CONFIG: climate_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


def _collect_illuminance_targets(
    hass: HomeAssistant, target_area_id: str
) -> tuple[list[tuple[str, str, str, list[str]]], list[str]]:
    area_reg = ar.async_get(hass)
    if target_area_id:
        area_entry = area_reg.async_get_area(target_area_id)
        if area_entry is None:
            raise StudioCommandError("not_found", f"Unknown Area '{target_area_id}'")
        target_areas = [area_entry]
    else:
        target_areas = list(area_reg.async_list_areas())

    area_targets: list[tuple[str, str, str, list[str]]] = []
    skipped: list[str] = []
    for area_entry in target_areas:
        ambient = resolve_area_ambient_light(hass, area_entry.id)
        configured_ent = str(ambient["configured_entity"] or "auto")
        if configured_ent == "disabled":
            skipped.append(area_entry.name)
            continue
        primary_eid = str(ambient["resolved_entity"] or "")
        if configured_ent in ("auto", "average"):
            sensor_eids = [
                str(c["entity_id"])
                for c in area_illuminance_sensor_choices(hass, area_entry.id)
                if c.get("entity_id")
            ]
            if primary_eid and primary_eid not in sensor_eids:
                sensor_eids.insert(0, primary_eid)
            if not primary_eid and sensor_eids:
                primary_eid = sensor_eids[0]
        else:
            eff = primary_eid or clean_entity_id(
                configured_ent,
                ("sensor",),
                strict=False,
                label="entity_id",
            )
            sensor_eids = [eff] if eff else []
            primary_eid = eff

        if not sensor_eids:
            if target_area_id:
                raise StudioCommandError(
                    "invalid_format", f"No illuminance sensor found in {area_entry.name}"
                )
            continue
        area_targets.append((area_entry.id, area_entry.name, primary_eid, sensor_eids))

    if not area_targets:
        raise StudioCommandError("invalid_format", "No illuminance sensors found to calibrate")
    return area_targets, skipped


async def _async_fetch_illuminance_stats(
    hass: HomeAssistant, statistic_ids: list[str]
) -> Mapping[str, Sequence[Mapping[str, Any]]]:
    try:
        from homeassistant.components.recorder.statistics import statistics_during_period
        from homeassistant.helpers.recorder import get_instance

        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=_RECORDER_CALIBRATION_DAYS)
        rec = get_instance(hass)
        return await rec.async_add_executor_job(
            statistics_during_period,
            hass,
            start_dt,
            end_dt,
            set(statistic_ids),
            "hour",
            None,
            {"min", "mean", "max"},
        )
    except Exception as err:
        _LOGGER.debug("Recorder statistics unavailable for illuminance calibration: %s", err)
        raise StudioCommandError(
            "command_failed",
            "Recorder hourly statistics are unavailable for ambient light calibration",
        ) from err


def _extract_history_state_sample(item: Any) -> tuple[datetime, float] | None:
    if isinstance(item, Mapping):
        raw_val = item.get("state")
        raw_ts = item.get("last_updated") or item.get("last_changed")
    else:
        raw_val = getattr(item, "state", None)
        raw_ts = getattr(item, "last_updated", None) or getattr(
            item, "last_changed", None
        )
    if raw_val is None or isinstance(raw_val, bool):
        return None
    try:
        val = float(raw_val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0.0:
        return None
    ts = dt_util.parse_datetime(raw_ts) if isinstance(raw_ts, str) else raw_ts
    if not isinstance(ts, datetime):
        return None
    return dt_util.as_utc(ts).replace(minute=0, second=0, microsecond=0), val


def _bucket_history_states_by_hour(
    states: Sequence[Any],
) -> list[dict[str, float]]:
    buckets: dict[datetime, list[float]] = {}
    for item in states:
        sample = _extract_history_state_sample(item)
        if sample is not None:
            buckets.setdefault(sample[0], []).append(sample[1])
    return [
        {
            "min": min(vals),
            "mean": sum(vals) / len(vals),
            "max": max(vals),
        }
        for _hour, vals in sorted(buckets.items())
        if vals
    ]


async def _async_fetch_illuminance_history_buckets(
    hass: HomeAssistant, entity_ids: list[str]
) -> dict[str, list[dict[str, float]]]:
    """Fallback to 3-day raw recorder history bucketed by UTC hour when statistics are empty."""
    if not entity_ids:
        return {}
    try:
        from homeassistant.components.recorder.history import get_significant_states
        from homeassistant.helpers.recorder import get_instance

        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=_RECORDER_HISTORY_FALLBACK_DAYS)
        rec = get_instance(hass)
        raw_history = await rec.async_add_executor_job(
            get_significant_states,
            hass,
            start_dt,
            end_dt,
            list(entity_ids),
            None,
            True,
            False,
            False,
            True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Recorder history fallback unavailable for illuminance calibration: %s", err)
        return {}
    if not isinstance(raw_history, Mapping):
        return {}
    out: dict[str, list[dict[str, float]]] = {}
    for eid in entity_ids:
        rows = _bucket_history_states_by_hour(raw_history.get(eid) or ())
        if rows:
            out[eid] = rows
    return out


def _apply_area_calibration_bounds(
    hass: HomeAssistant,
    lux_cfg: dict[str, Any],
    target: tuple[str, str, str, list[str]],
    stats_by_eid: Mapping[str, Sequence[Mapping[str, Any]]],
) -> dict[str, Any] | None:
    aid, aname, primary_eid, sensor_eids = target
    per_sensor: dict[str, tuple[float, float, int]] = {}
    for eid in sensor_eids:
        rows = list(stats_by_eid.get(eid) or [])
        cal = compute_illuminance_calibration_from_stats(rows)
        if cal is not None:
            per_sensor[eid] = (cal[0], cal[1], len(rows))
    if not per_sensor:
        return None
    eff_primary = primary_eid if primary_eid in per_sensor else next(iter(per_sensor))
    dark_lux, bright_lux, sample_count = per_sensor[eff_primary]
    cur = dict(lux_cfg.get(aid) or {}) if isinstance(lux_cfg.get(aid), dict) else {}
    raw_bounds = cur.get("sensor_bounds")
    bounds: dict[str, dict[str, float]] = (
        dict(raw_bounds) if isinstance(raw_bounds, Mapping) else {}
    )
    for eid, (d_lux, b_lux, _cnt) in per_sensor.items():
        bounds[eid] = {"dark_lux": d_lux, "bright_lux": b_lux}
    cur["dark_lux"] = dark_lux
    cur["bright_lux"] = bright_lux
    cur["calibrated_entity_id"] = eff_primary
    cur["sensor_bounds"] = bounds
    lux_cfg[aid] = cur
    st = hass.states.get(eff_primary)
    unit = (
        str(st.attributes.get("unit_of_measurement") or "lx").strip() or "lx"
        if st is not None
        else "lx"
    )
    return {
        "area_id": aid,
        "area_name": aname,
        "entity_id": eff_primary,
        "dark_lux": dark_lux,
        "bright_lux": bright_lux,
        "unit": unit,
        "samples": sample_count,
    }


async def _cmd_calibrate_area_illuminance(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    if "recorder" not in hass.config.components:
        raise StudioCommandError(
            "not_supported",
            "Home Assistant recorder component is not enabled for ambient light calibration",
        )
    target_area_id = str(body.get("area_id") or "").strip()
    area_targets, skipped = _collect_illuminance_targets(hass, target_area_id)
    all_eids = sorted({eid for _, _, _, eids in area_targets for eid in eids})
    try:
        async with asyncio.timeout(_UPDATE_ENTITY_TIMEOUT_S):
            stats_by_eid: dict[str, Sequence[Mapping[str, Any]]] = dict(
                await _async_fetch_illuminance_stats(hass, all_eids)
            )
            missing_eids = [eid for eid in all_eids if not stats_by_eid.get(eid)]
            if missing_eids:
                hist_buckets = await _async_fetch_illuminance_history_buckets(
                    hass, missing_eids
                )
                stats_by_eid.update(hist_buckets)
    except TimeoutError:
        raise StudioCommandError(
            "command_failed", "Illuminance calibration timed out"
        ) from None

    calibrated: list[dict[str, Any]] = []
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_lux = live_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG) or {}
        lux_cfg = dict(raw_lux) if isinstance(raw_lux, dict) else {}
        for target in area_targets:
            result = _apply_area_calibration_bounds(hass, lux_cfg, target, stats_by_eid)
            if result is None:
                skipped.append(target[1])
            else:
                calibrated.append(result)
        if not calibrated:
            raise StudioCommandError(
                "invalid_format",
                "Not enough recorded illuminance history yet (wait for hourly statistics)",
            )
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_ILLUMINANCE_CONFIG: lux_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        _refresh_coordinators_ambient_light(hass)

    extra["calibrated"] = calibrated
    extra["skipped"] = skipped
    log_studio_event(
        hass, "INFO", "system", f"Auto-calibrated ambient light for {len(calibrated)} Area(s)"
    )


async def _cmd_capture_ble_area_signature(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    target_area_id = str(body.get("area_id") or "").strip()
    survey_id = str(body.get("survey_subentry_id") or "").strip()
    if not target_area_id:
        raise StudioCommandError("invalid_format", "area_id is required")
    if ar.async_get(hass).async_get_area(target_area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{target_area_id}'")
    if not survey_id:
        raise StudioCommandError(
            "invalid_format", "survey_subentry_id is required: select the BLE survey Device"
        )
    survey_coord = find_by_subentry_id(iter_coordinators(hass), survey_id)
    if survey_coord is None:
        raise StudioCommandError("not_found", f"No Latter Device with subentry_id '{survey_id}'")
    tracker = survey_coord.ble_tracker
    if tracker is None:
        raise StudioCommandError(
            "not_supported",
            f"{survey_coord.device_title} has no BLE tracker: enable Track the Area with BLE proxies for it first",
        )

    scanners_sig = tracker.capture_area_signature()
    if not scanners_sig:
        raise StudioCommandError(
            "not_ready",
            "No fresh Bluetooth proxy readings yet for this Device — wait a few seconds and try again",
        )

    mode = str(body.get("mode") or "add").strip().lower()
    if mode not in ("add", "replace"):
        raise StudioCommandError("invalid_format", f"Unknown signature capture mode '{mode}'")

    captured_at = dt_util.utcnow().isoformat(timespec="seconds")
    new_spot = {
        "scanners": scanners_sig,
        "captured_at": captured_at,
        "sample_count": sum(int(v.get("n", 1)) for v in scanners_sig.values()),
    }

    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_sigs = live_cfg.get(CONF_BLE_AREA_SIGNATURES)
        signatures = dict(raw_sigs) if isinstance(raw_sigs, dict) else {}
        existing_spots = (
            []
            if mode == "replace"
            else extract_signature_spots(signatures.get(target_area_id))
        )
        next_spots = [*existing_spots, new_spot][-MAX_SIGNATURE_SPOTS:]
        signatures[target_area_id] = {
            "spots": next_spots,
            "captured_at": captured_at,
            "sample_count": sum(
                int(sp["sample_count"])
                for sp in next_spots
                if isinstance(sp.get("sample_count"), int)
            ),
        }
        _, changed_keys = await async_save_global_config(
            hass, {CONF_BLE_AREA_SIGNATURES: signatures}
        )
    if changed_keys:
        mark_studio_ble_dirty(hass)
        await async_broadcast_global_config(hass, changed_keys)
    get_ble_fabric(hass).notify_ble_areas_changed()
    survey_coord.async_set_active_area(
        target_area_id, handoff_media=False, sync_device_registry=True
    )


async def _cmd_clear_ble_area_signature(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    target_area_id = str(body.get("area_id") or "").strip()
    if not target_area_id:
        raise StudioCommandError("invalid_format", "area_id is required")
    if ar.async_get(hass).async_get_area(target_area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{target_area_id}'")
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_sigs = live_cfg.get(CONF_BLE_AREA_SIGNATURES)
        signatures = dict(raw_sigs) if isinstance(raw_sigs, dict) else {}
        signatures.pop(target_area_id, None)
        _, changed_keys = await async_save_global_config(
            hass, {CONF_BLE_AREA_SIGNATURES: signatures}
        )
    if changed_keys:
        mark_studio_ble_dirty(hass)
        await async_broadcast_global_config(hass, changed_keys)


async def _cmd_check_system_updates(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    _body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    coords = [c for c in iter_coordinators(hass) if not c.is_ble_tag]
    update_ids = {
        c.subentry_id: [
            e.entity_id for e in device_entities(hass, c.esphome_device_id, domain="update")
        ]
        for c in coords
    }
    all_ids = [eid for ids in update_ids.values() for eid in ids]
    if all_ids:
        try:
            async with asyncio.timeout(_UPDATE_ENTITY_TIMEOUT_S):
                await hass.services.async_call(
                    "homeassistant", "update_entity", {"entity_id": all_ids}, blocking=True
                )
        except TimeoutError:
            raise StudioCommandError(
                "timeout", "The firmware check took longer than 30 seconds; try again"
            ) from None
    extra["update_check"] = {
        "checked": sum(1 for ids in update_ids.values() if ids),
        "available": sum(
            1
            for ids in update_ids.values()
            if any((st := hass.states.get(eid)) is not None and st.state == "on" for eid in ids)
        ),
    }


async def _cmd_clear_internal_logs(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    _body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    get_domain_data(hass).internal_logs.clear()
    log_studio_event(hass, "INFO", "studio", "Cleared internal diagnostic log")
    notify_studio_subscribers(hass)


async def _cmd_ignore_discovered_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "esphome_device_id is required")
    dev = get_bound_esphome_device(hass, esp_dev_id)
    if dev is None:
        raise StudioCommandError("not_found", f"Unknown ESPHome device '{esp_dev_id}'")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_ignored = live_cfg.get(CONF_IGNORED_DISCOVERED_DEVICES) or []
        ignored = [
            str(x).strip()
            for x in (raw_ignored if isinstance(raw_ignored, list) else [])
            if str(x or "").strip()
        ]
        if esp_dev_id not in ignored:
            ignored = [*ignored, esp_dev_id][:MAX_IGNORED_DISCOVERED]
            _, changed_keys = await async_save_global_config(
                hass, {CONF_IGNORED_DISCOVERED_DEVICES: ignored}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        log_studio_event(hass, "INFO", "studio", f"Ignored discovered device '{device_title(dev)}'")


async def _cmd_unignore_discovered_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
) -> None:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "esphome_device_id is required")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        _check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_ignored = live_cfg.get(CONF_IGNORED_DISCOVERED_DEVICES) or []
        ignored = [
            str(x).strip()
            for x in (raw_ignored if isinstance(raw_ignored, list) else [])
            if str(x or "").strip() and str(x).strip() != esp_dev_id
        ]
        if ignored != raw_ignored:
            _, changed_keys = await async_save_global_config(
                hass, {CONF_IGNORED_DISCOVERED_DEVICES: ignored}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


async def _cmd_remove_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    target_coord = find_by_subentry_id(
        iter_coordinators(hass), str(body.get("subentry_id") or "")
    )
    if target_coord is None:
        raise StudioCommandError(
            "not_found", "subentry_id of the Device to remove is missing or unknown"
        )
    removed_slug = target_coord.device_slug
    hass.config_entries.async_remove_subentry(target_coord.entry, target_coord.subentry_id)
    log_studio_event(hass, "INFO", "studio", f"Removed device '{removed_slug}' from Latter")
    extra["removed_subentry_id"] = target_coord.subentry_id


def _validate_add_latter_device_request(
    hass: HomeAssistant, system_entry: Any, body: dict[str, Any]
) -> tuple[dr.DeviceEntry, dict[str, Any]]:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "Choose a discovered Latter ESPHome Device")
    dev = get_bound_esphome_device(hass, esp_dev_id)
    if (
        dev is None
        or not is_esphome_device(hass, dev)
        or not is_latter_compatible_esphome_device(hass, dev)
    ):
        raise StudioCommandError(
            "not_latter_device", "Selected ESPHome device is not running Latter firmware"
        )
    if bound_elsewhere(system_entry, dev, device_unique_id(dev)):
        raise StudioCommandError(
            "already_configured", f"'{device_title(dev)}' is already managed in Latter"
        )
    raw_group = str(body.get("device_group") or "auto").strip() or "auto"
    if raw_group not in ("auto", DEFAULT_DEVICE_GROUP) and not any(
        g.get("id") == raw_group for g in get_device_groups_readonly(hass)
    ):
        raise StudioCommandError("not_found", f"Unknown Device Group '{raw_group}'")
    raw_person = str(body.get("assigned_person") or "").strip()
    assigned_person = (
        clean_entity_id(raw_person, ("person",), strict=False, label="assigned_person")
        if raw_person
        else ""
    )
    if raw_person and (
        not assigned_person
        or (
            hass.states.get(assigned_person) is None
            and er.async_get(hass).async_get(assigned_person) is None
        )
    ):
        raise StudioCommandError("not_found", f"Unknown person entity '{raw_person}'")
    init_data: dict[str, Any] = {CONF_ESPHOME_DEVICE_ID: dev.id, CONF_DEVICE_GROUP: raw_group}
    if assigned_person:
        init_data[CONF_ASSIGNED_PERSON] = assigned_person
    return dev, init_data


async def _cmd_add_latter_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    system_entries = hass.config_entries.async_entries(DOMAIN)
    if not system_entries:
        raise StudioCommandError("not_found", "Latter System entry is not set up")
    dev, init_data = _validate_add_latter_device_request(hass, system_entries[0], body)
    flow_res = await hass.config_entries.subentries.async_init(
        (system_entries[0].entry_id, SUBENTRY_DEVICE),
        context={"source": "user"},
        data=init_data,
    )
    if isinstance(flow_res, Mapping) and flow_res.get("type") != "create_entry":
        reason = str(
            flow_res.get("reason")
            or next(iter((flow_res.get("errors") or {}).values()), "")
            or "invalid_format"
        )
        raise StudioCommandError(reason, f"Could not add '{device_title(dev)}' ({reason})")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        live_cfg = get_global_config(hass)
        raw_ignored = live_cfg.get(CONF_IGNORED_DISCOVERED_DEVICES) or []
        if isinstance(raw_ignored, list) and dev.id in raw_ignored:
            cleaned_ignored = [
                str(x).strip()
                for x in raw_ignored
                if str(x or "").strip() and str(x).strip() != dev.id
            ]
            _, changed_keys = await async_save_global_config(
                hass, {CONF_IGNORED_DISCOVERED_DEVICES: cleaned_ignored}
            )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    adopted_coord = next(
        (c for c in iter_coordinators(hass) if c.esphome_device_id == dev.id), None
    )
    matched_sub = (
        adopted_coord.subentry_id
        if adopted_coord is not None
        else next(
            (
                sub.subentry_id
                for sub in system_entries[0].subentries.values()
                if sub.data.get(CONF_ESPHOME_DEVICE_ID) == dev.id
            ),
            "",
        )
    )
    if matched_sub:
        extra["adopted_subentry_id"] = matched_sub
    log_studio_event(hass, "INFO", "studio", f"Adopted Latter device '{device_title(dev)}'")


def _normalize_ble_target_key(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    if re.fullmatch(r"(?:[0-9a-fA-F]{2}[:\-]){5}[0-9a-fA-F]{2}|[0-9a-fA-F]{12}", s):
        return str(dr.format_mac(s)).upper()
    low = s.lower()
    return low[len(_IBEACON_PREFIX) :].strip() if low.startswith(_IBEACON_PREFIX) else low


def _ensure_ble_target_unique(
    hass: HomeAssistant, system_entry: Any, target_slug: str, target_addr: str
) -> None:
    norm_key = _normalize_ble_target_key(target_addr)
    for existing in iter_coordinators(hass):
        if existing.device_slug == target_slug:
            raise StudioCommandError(
                "already_configured", f"A Device named '{target_slug}' already exists"
            )
        existing_addr = str(getattr(existing, "ble_target_address", "") or "").strip()
        if norm_key and existing_addr and _normalize_ble_target_key(existing_addr) == norm_key:
            raise StudioCommandError(
                "already_configured",
                f"Target '{target_addr}' is already tracked by '{existing.device_slug}'",
            )
    for sub in system_entry.subentries.values():
        sub_addr = str(sub.data.get(CONF_BLE_TARGET_ADDRESS) or "").strip()
        if norm_key and sub_addr and _normalize_ble_target_key(sub_addr) == norm_key:
            raise StudioCommandError(
                "already_configured", f"Target '{target_addr}' is already configured in Latter"
            )


async def _cmd_add_ble_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
) -> None:
    system_entries = hass.config_entries.async_entries(DOMAIN)
    if not system_entries:
        raise StudioCommandError("not_found", "Latter System entry is not set up")
    raw_name = str(body.get("name") or "").strip()
    target_addr = str(body.get("target_address") or "").strip()
    raw_person = str(body.get("assigned_person") or "").strip()
    assigned_person = (
        clean_entity_id(raw_person, ("person",), strict=False, label="assigned_person")
        if raw_person
        else ""
    )
    if raw_person and not assigned_person:
        raise StudioCommandError(
            "invalid_format",
            f"Expected a person.* entity for assigned_person, got '{raw_person}'",
        )
    if (
        assigned_person
        and hass.states.get(assigned_person) is None
        and er.async_get(hass).async_get(assigned_person) is None
    ):
        raise StudioCommandError(
            "invalid_format",
            f"Unknown person entity '{assigned_person}'",
        )
    raw_cat = str(body.get(CONF_BLE_CATEGORY) or DEFAULT_BLE_CATEGORY).strip().lower()
    if raw_cat not in ("auto", "phone", "ble_tag"):
        raise StudioCommandError("invalid_format", f"Unknown BLE category '{raw_cat}'")
    target_slug = normalize_device_slug(raw_name) if raw_name else ""
    if not target_slug or target_slug == "esphome_device" or not target_addr:
        raise StudioCommandError("invalid_format", "A BLE tag needs a name and a target address")
    _ensure_ble_target_unique(hass, system_entries[0], target_slug, target_addr)
    flow_res = await hass.config_entries.subentries.async_init(
        (system_entries[0].entry_id, SUBENTRY_BLE_TAG),
        context={"source": "user"},
        data={
            "name": raw_name,
            CONF_BLE_TARGET_ADDRESS: target_addr,
            CONF_BLE_CATEGORY: raw_cat,
            CONF_ASSIGNED_PERSON: assigned_person,
        },
    )
    if isinstance(flow_res, Mapping) and flow_res.get("type") != "create_entry":
        reason = str(
            flow_res.get("reason")
            or next(iter((flow_res.get("errors") or {}).values()), "")
            or "invalid_format"
        )
        raise StudioCommandError(reason, f"Could not add BLE tag '{raw_name}' ({reason})")
    adopted_ble = next(
        (c for c in iter_coordinators(hass) if c.device_slug == target_slug), None
    )
    matched_sub = (
        adopted_ble.subentry_id
        if adopted_ble is not None
        else next(
            (
                sub.subentry_id
                for sub in system_entries[0].subentries.values()
                if sub.subentry_type == SUBENTRY_BLE_TAG
                and str(sub.data.get(CONF_DEVICE_SLUG) or "") == target_slug
            ),
            "",
        )
    )
    if matched_sub:
        extra["adopted_subentry_id"] = matched_sub
    mark_studio_ble_dirty(hass)


# ---------------------------------------------------------------------------
# System Command Schemas & Dispatch Table
# ---------------------------------------------------------------------------


SYSTEM_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "set_ble_scanner_offset": _schema({
        vol.Required("scanner_source"): _str_cap(128),
        vol.Optional("offset_db"): vol.Any(_non_bool_number, None),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_area_fusion": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("mode"): _str_cap(32),
        vol.Optional("threshold_pct"): vol.Any(_non_bool_number, str),
        vol.Optional("sensors"): [_str_cap(128)],
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_area_illuminance": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("entity_id"): _str_cap(128),
        vol.Optional("dark_lux"): vol.Any(_non_bool_number, str),
        vol.Optional("bright_lux"): vol.Any(_non_bool_number, str),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_area_climate": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("temperature_entity"): _str_cap(128),
        vol.Optional("humidity_entity"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "calibrate_area_illuminance": _schema({vol.Optional("area_id"): _str_cap(128)}),
    "capture_ble_area_signature": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("survey_subentry_id"): _str_cap(128),
        vol.Optional("mode"): _str_cap(16),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "clear_ble_area_signature": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "check_system_updates": _schema({}),
    "clear_internal_logs": _schema({}),
    "ignore_discovered_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "unignore_discovered_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "remove_device": _schema({vol.Optional("subentry_id"): _str_cap(128)}),
    "add_latter_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("device_group"): _str_cap(64),
        vol.Optional("assigned_person"): _str_cap(128),
    }),
    "add_ble_device": _schema({
        vol.Required("name"): _str_cap(64),
        vol.Required("target_address"): _str_cap(128),
        vol.Optional("assigned_person"): _str_cap(128),
        vol.Optional(CONF_BLE_CATEGORY): _str_cap(32),
    }),
    "test_doorbell_speaker": _schema({
        vol.Optional("subentry_id"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("camera_entity"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("message"): _str_cap(_DOORBELL_TEST_REPLY_MAX_LEN),
    }),
    "send_announcement": _schema({
        vol.Optional("mode"): _str_cap(32),
        vol.Optional("target_device"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("title"): _str_cap(MAX_ANNOUNCE_TITLE_LEN),
        vol.Optional("message"): _str_cap(MAX_ANNOUNCE_MESSAGE_LEN),
        vol.Optional("priority"): _str_cap(32),
        vol.Optional("include_camera"): bool,
    }),
    "create_photo_collection": _schema({vol.Required("name"): _str_cap(MAX_COLLECTION_NAME_LEN)}),
    "rename_photo_collection": _schema({
        vol.Required("collection_id"): _str_cap(64),
        vol.Required("name"): _str_cap(MAX_COLLECTION_NAME_LEN),
    }),
    "delete_photo_collection": _schema({vol.Required("collection_id"): _str_cap(64)}),
    "update_photo_metadata": _schema({
        vol.Required("photo_id"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("name"): _str_cap(MAX_PHOTO_NAME_LEN),
        vol.Optional("crop"): dict,
        vol.Optional("collections"): [_str_cap(64)],
    }),
    "bulk_update_photos": _schema({
        vol.Required("photo_ids"): [_str_cap(128)],
        vol.Optional("add_collection"): vol.Any(_str_cap(64), None),
        vol.Optional("remove_collection"): vol.Any(_str_cap(64), None),
        vol.Optional("delete"): bool,
    }),
    "delete_photo": _schema({vol.Required("photo_id"): _str_cap(128)}),
    "browse_photo_library": _schema({
        vol.Optional("page", default=1): vol.All(_non_bool_int, vol.Range(min=1, max=1000)),
        vol.Optional("page_size", default=DEFAULT_PHOTO_LIBRARY_PAGE_SIZE): vol.All(
            _non_bool_int, vol.Range(min=1, max=MAX_PHOTO_LIBRARY_PAGE_SIZE)
        ),
        vol.Optional("collection", default=""): _str_cap(64),
        vol.Optional("query", default=""): _str_cap(128),
        vol.Optional("exclude_dynamic", default=False): bool,
        vol.Optional("ids"): [_str_cap(128)],
    }),
    "browse_media_folder": _schema({
        vol.Optional("root"): _str_cap(64),
        vol.Optional("subpath"): _str_cap(512),
    }),
    "import_media_photos": _schema({
        vol.Optional("root"): _str_cap(64),
        vol.Optional("paths"): [_str_cap(512)],
        vol.Optional("collection_id"): vol.Any(_str_cap(64), None),
        vol.Optional("new_collection_name"): vol.Any(_str_cap(MAX_COLLECTION_NAME_LEN), None),
        vol.Optional("deduplicate"): bool,
    }),
    "mint_camera_preview_url": _schema({vol.Required("camera_entity"): _str_cap(_ENTITY_ID_MAX_LEN)}),
    "save_system_config": _schema({
        vol.Optional("config"): dict,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "create_device_group": _schema({
        vol.Optional("name"): _str_cap(_GROUP_NAME_MAX_LEN),
        vol.Optional("description"): _str_cap(_GROUP_DESC_MAX_LEN),
        vol.Optional("source_subentry_id"): _str_cap(128),
        vol.Optional("assign_source"): bool,
        vol.Optional("include_display"): bool,
        vol.Optional("include_interface"): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "delete_device_group": _schema({
        vol.Required("group_id"): _str_cap(64),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "update_group_baseline": _schema({
        vol.Required("group_id"): _str_cap(64),
        vol.Optional("include_display"): bool,
        vol.Optional("include_interface"): bool,
        vol.Optional("source_subentry_id"): _str_cap(128),
        vol.Optional("copy_keys"): [_str_cap(64)],
        vol.Optional("config"): dict,
        vol.Optional("reset_to_default"): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "apply_batch_device_setting": _schema({
        vol.Optional("target"): _str_cap(96),
        vol.Optional("config"): dict,
        vol.Optional("source_subentry_id"): _str_cap(128),
        vol.Optional("copy_keys"): [_str_cap(64)],
        vol.Optional("per_device_patches"): {_str_cap(128): dict},
        vol.Optional("expected_device_revs"): {_str_cap(128): _non_bool_int},
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "rotate_signing_key": _schema({}),
    "set_security_pin": _schema({
        vol.Optional("subentry_id"): _str_cap(128),
        vol.Optional("pin"): _str_cap(32),
        vol.Optional("clear"): bool,
    }),
}

SYSTEM_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "set_ble_scanner_offset": _cmd_set_ble_scanner_offset,
    "set_area_fusion": _cmd_set_area_fusion,
    "set_area_illuminance": _cmd_set_area_illuminance,
    "set_area_climate": _cmd_set_area_climate,
    "calibrate_area_illuminance": _cmd_calibrate_area_illuminance,
    "capture_ble_area_signature": _cmd_capture_ble_area_signature,
    "clear_ble_area_signature": _cmd_clear_ble_area_signature,
    "send_announcement": _cmd_send_announcement,
    "check_system_updates": _cmd_check_system_updates,
    "clear_internal_logs": _cmd_clear_internal_logs,
    "remove_device": _cmd_remove_device,
    "add_latter_device": _cmd_add_latter_device,
    "ignore_discovered_device": _cmd_ignore_discovered_device,
    "unignore_discovered_device": _cmd_unignore_discovered_device,
    "add_ble_device": _cmd_add_ble_device,
    "create_device_group": _cmd_create_device_group,
    "delete_device_group": _cmd_delete_device_group,
    "update_group_baseline": _cmd_update_group_baseline,
    "apply_batch_device_setting": _cmd_apply_batch_device_setting,
    "test_doorbell_speaker": _cmd_test_doorbell_speaker,
    "mint_camera_preview_url": _cmd_mint_camera_preview_url,
    "delete_photo": _cmd_delete_photo,
    "create_photo_collection": _cmd_create_photo_collection,
    "rename_photo_collection": _cmd_rename_photo_collection,
    "delete_photo_collection": _cmd_delete_photo_collection,
    "update_photo_metadata": _cmd_update_photo_metadata,
    "bulk_update_photos": _cmd_bulk_update_photos,
    "browse_photo_library": _cmd_browse_photo_library,
    "browse_media_folder": _cmd_browse_media_folder,
    "import_media_photos": _cmd_import_media_photos,
    "save_system_config": _cmd_save_system_config,
    "rotate_signing_key": _cmd_rotate_signing_key,
    "set_security_pin": _cmd_set_security_pin,
}

__all__ = [
    "SYSTEM_COMMAND_HANDLERS",
    "SYSTEM_COMMAND_SCHEMAS",
    "_cmd_add_ble_device",
    "_cmd_add_latter_device",
    "_cmd_apply_batch_device_setting",
    "_cmd_browse_media_folder",
    "_cmd_browse_photo_library",
    "_cmd_bulk_update_photos",
    "_cmd_calibrate_area_illuminance",
    "_cmd_capture_ble_area_signature",
    "_cmd_check_system_updates",
    "_cmd_clear_ble_area_signature",
    "_cmd_clear_internal_logs",
    "_cmd_create_device_group",
    "_cmd_create_photo_collection",
    "_cmd_delete_device_group",
    "_cmd_delete_photo",
    "_cmd_delete_photo_collection",
    "_cmd_ignore_discovered_device",
    "_cmd_import_media_photos",
    "_cmd_mint_camera_preview_url",
    "_cmd_remove_device",
    "_cmd_rename_photo_collection",
    "_cmd_rotate_signing_key",
    "_cmd_save_system_config",
    "_cmd_send_announcement",
    "_cmd_set_area_climate",
    "_cmd_set_area_fusion",
    "_cmd_set_area_illuminance",
    "_cmd_set_ble_scanner_offset",
    "_cmd_set_security_pin",
    "_cmd_test_doorbell_speaker",
    "_cmd_unignore_discovered_device",
    "_cmd_update_group_baseline",
    "_cmd_update_photo_metadata",
    "compute_illuminance_calibration_from_stats",
]
