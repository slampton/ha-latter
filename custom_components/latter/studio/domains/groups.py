"""Studio `groups` domain: Device Group lifecycle & atomic staged Batch Apply commands."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
import re
from typing import Any, Final

from homeassistant.core import HomeAssistant
import probatio as vol

from ...const import (
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_DEVICE_GROUP,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import (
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
from ...hub_registry import (
    get_global_config,
    get_system_config_lock,
    iter_coordinators,
)
from ...hub_sync import async_broadcast_global_config, async_save_global_config
from ...protocol_specs import STUDIO_LIMITS
from ...repairs import async_audit_coordinator_health
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..settings_cleaners import clean_device_settings
from ..state_gates import (
    DEFAULT_STUDIO_ACTOR,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
    actor_allows_site,
    find_by_subentry_id,
)
from .common import (
    CommandHandler,
    StudioCommandError,
    check_expected_system_rev_locked,
    evaluate_bedtime_if_ready,
    is_coordinator_online_for_studio,
    log_studio_event,
    strip_sensitive_keys_inplace,
    validate_device_camera_lists,
    validate_remote_group_choice,
)

_GROUP_ID_MAX_LEN: Final = int(STUDIO_LIMITS["device_group_id_max_len"])
_GROUP_NAME_MAX_LEN: Final = int(STUDIO_LIMITS["device_group_name_max_len"])
_GROUP_DESC_MAX_LEN: Final = int(STUDIO_LIMITS["device_group_desc_max_len"])
_GROUP_PREFIX_LEN: Final = 6


# ---------------------------------------------------------------------------
# Device Group & Atomic Staged Batch Command Handlers
# ---------------------------------------------------------------------------


async def _cmd_create_device_group(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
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

    allow_sensitive = actor.can_modify_perimeter
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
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
            strip_sensitive_keys_inplace(new_group["device_config"])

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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    g_id = str(body.get("group_id") or "").strip()
    if not g_id:
        raise StudioCommandError("invalid_format", "group_id is required")
    if any(b["id"] == g_id for b in DEFAULT_DEVICE_GROUPS):
        raise StudioCommandError(
            "not_allowed", "Built-in Device Groups cannot be deleted"
        )
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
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
        strip_sensitive_keys_inplace(grp["device_config"])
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
    extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    g_id = str(body.get("group_id") or "").strip()
    is_reset = body.get("reset_to_default") is True
    allow_sensitive = actor.can_modify_perimeter
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_global_cfg = get_global_config(hass)
        groups = get_device_groups(hass)
        grp = next((g for g in groups if g.get("id") == g_id), None)
        if grp is None:
            raise StudioCommandError("not_found", f"Unknown Device Group '{g_id}'")

        all_coords = [
            c
            for c in iter_coordinators(hass)
            if actor_allows_site(actor, c.site_id)
        ]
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
                strip_sensitive_keys_inplace(grp["device_config"])
                if grp.get("include_interface"):
                    grp["device_config"].update(prev_sensitive)
        else:
            did_update = _apply_group_scope_and_seed(
                grp, body, all_coords, allow_sensitive=allow_sensitive
            )
            raw_updates = dict(body.get("config") or {})
            if not allow_sensitive:
                strip_sensitive_keys_inplace(raw_updates)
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
        for mc in member_targets:
            async_audit_coordinator_health(hass, mc)
    post_commit = extra.get("_post_commit")
    if isinstance(post_commit, list):
        post_commit.append(lambda: evaluate_bedtime_if_ready(hass))
    else:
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
    """Resolve and validate shared batch updates from `config` and optional `source_subentry_id`."""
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
                    source_coord.visuals.wallpaper_source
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


def _stage_batch_merge(
    coord: LatterCoordinator,
    filtered: dict[str, Any],
    global_cfg: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], bool] | None:
    """Phase 1 pure validation & merge staging for one target coordinator."""
    dev_filtered = {
        k: v for k, v in filtered.items() if coordinator_supports_group_key(coord, k)
    }
    if not dev_filtered:
        return None
    dev_cleaned = clean_device_settings(
        dev_filtered,
        current=coord.device_data,
        supports_hw_jpeg=coord.supports_hw_jpeg,
    )
    validate_remote_group_choice(dev_cleaned, global_cfg)
    validate_device_camera_lists(dev_cleaned, global_cfg)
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
    return dev_cleaned, merged, wp_override


async def _async_apply_batch_to_coordinator_locked(
    coord: LatterCoordinator,
    staged: tuple[dict[str, Any], dict[str, Any], bool] | None,
    prev_snap: dict[str, Any],
    mutated_records: list[tuple[LatterCoordinator, dict[str, Any]]],
) -> dict[str, Any]:
    """Commit pre-staged batch settings assuming caller holds `coord.config_lock`."""
    if staged is None:
        return {
            "subentry_id": coord.subentry_id,
            "device_slug": coord.device_slug,
            "status": "skipped",
            "changed_keys": [],
        }
    dev_cleaned, merged, wp_override = staged
    if merged != coord.device_data or wp_override:
        mutated_records.append((coord, prev_snap))
        if wp_override:
            wp_val = str(merged.get(CONF_WALLPAPER_SOURCE) or "").strip()
            coord.visuals.current_wallpaper = wp_val
            coord.visuals.set_configured_wallpaper_source(wp_val)
        await coord.prefs.async_mutate_device_config_locked(
            lambda _cur: merged,
            apply_options=True,
        )
        return {
            "subentry_id": coord.subentry_id,
            "device_slug": coord.device_slug,
            "status": "updated",
            "changed_keys": sorted(dev_cleaned.keys()),
        }
    return {
        "subentry_id": coord.subentry_id,
        "device_slug": coord.device_slug,
        "status": "unchanged",
        "changed_keys": [],
    }


async def _cmd_apply_batch_device_setting(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if body.get("expected_config_rev") is not None:
        async with get_system_config_lock(hass):
            check_expected_system_rev_locked(hass, body)
    allow_sensitive = actor.can_modify_perimeter
    raw_target = str(body.get("target") or "all").strip() or "all"
    all_coords_full = [
        c for c in iter_coordinators(hass) if actor_allows_site(actor, c.site_id)
    ]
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

    ordered_plan = sorted(planned.items(), key=lambda kv: kv[0])
    outcomes: list[dict[str, Any]] = []
    async with contextlib.AsyncExitStack() as stack:
        for _sub_id, (c, _patch) in ordered_plan:
            await stack.enter_async_context(c.config_lock)

        # Phase 1: locked validation + optimistic rev checks + rollback snapshots before ANY write
        staged_plan: list[
            tuple[
                LatterCoordinator,
                tuple[dict[str, Any], dict[str, Any], bool] | None,
                dict[str, Any],
            ]
        ] = []
        for sub_id, (c, patch) in ordered_plan:
            if (
                exp_rev := expected_dev_revs.get(sub_id)
            ) is not None and exp_rev != c.prefs.device_config_rev:
                raise StudioCommandError(
                    "conflict",
                    "Settings changed in another session; refreshed latest state.",
                )
            staged = _stage_batch_merge(c, patch, global_cfg)
            staged_plan.append((c, staged, c.prefs.capture_rollback_snapshot()))

        # Phase 2: locked parallel commit with atomic rollback if any coordinator fails mid-commit
        mutated_records: list[tuple[LatterCoordinator, dict[str, Any]]] = []
        results = await asyncio.gather(
            *(
                _async_apply_batch_to_coordinator_locked(
                    c, staged, prev_snap, mutated_records
                )
                for c, staged, prev_snap in staged_plan
            ),
            return_exceptions=True,
        )
        first_err = next(
            (res for res in results if isinstance(res, BaseException)), None
        )
        if first_err is not None:
            if mutated_records:
                await asyncio.gather(
                    *(
                        prev_coord.prefs.async_restore_rollback_snapshot_locked(
                            prev_snap
                        )
                        for prev_coord, prev_snap in reversed(mutated_records)
                    ),
                    return_exceptions=True,
                )
            raise first_err
        outcomes.extend(res for res in results if not isinstance(res, BaseException))

    updated_sub_ids = {
        str(row["subentry_id"])
        for row in outcomes
        if row.get("status") == "updated"
    }
    updated_count = len(updated_sub_ids)
    extra["per_device_outcomes"] = outcomes
    extra["updated_devices"] = updated_count
    if updated_count > 0:
        for sub_id, (c, _patch) in ordered_plan:
            if sub_id in updated_sub_ids:
                async_audit_coordinator_health(hass, c)
        post_commit = extra.get("_post_commit")
        if isinstance(post_commit, list):
            post_commit.append(lambda: evaluate_bedtime_if_ready(hass))
        else:
            await evaluate_bedtime_if_ready(hass)


GROUPS_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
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
}

GROUPS_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "create_device_group": _cmd_create_device_group,
    "delete_device_group": _cmd_delete_device_group,
    "update_group_baseline": _cmd_update_group_baseline,
    "apply_batch_device_setting": _cmd_apply_batch_device_setting,
}
