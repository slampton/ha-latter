"""Studio `devices` domain: Device settings/actions, photo pools, onboarding, and reset commands."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
import probatio as vol

from ...areas.actions import async_execute_area_action
from ...const import (
    CONF_ASSIGNED_PERSON,
    CONF_BLE_BEACON_UUID,
    CONF_DEVICE_GROUP,
    CONF_ESPHOME_DEVICE_ID,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_MA_PLAYER_ENTITY,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN,
    CONF_SECURITY_PIN_HASH,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_DEVICE_GROUP,
    DOMAIN,
    GLOBAL_CONFIG_KEYS,
    SUBENTRY_DEVICE,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import (
    DeviceResetConflictError,
    active_group_keys,
    async_reset_device,
    coordinator_supports_group_key,
    get_device_groups,
    get_device_groups_readonly,
)
from ...hub_registry import (
    async_persist_global_config_snapshot,
    get_global_config,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
)
from ...hub_sync import (
    async_broadcast_global_config,
    async_save_global_config,
)
from ...identity import (
    bound_elsewhere,
    device_entities,
    device_title,
    device_unique_id,
    get_bound_esphome_device,
    is_esphome_device,
    is_latter_compatible_esphome_device,
)
from ...media.linking import (
    async_refresh_ma_link,
    compatible_ma_player_entries,
)
from ...media.ma_backend import is_ma_non_speaker_entity
from ...presence.ble_registry import normalize_uuid_hex
from ...protocol_specs import (
    normalize_pinned_items,
    normalize_pinned_page_titles,
)
from ...repairs import async_audit_coordinator_health
from ...wallpapers.models import VIRTUAL_COLLECTION_IDS
from ...wallpapers.pools import known_collection_ids, known_wallpaper_ids
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    non_bool_number as _non_bool_number,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..settings_cleaners import (
    MAX_IGNORED_DISCOVERED,
    MAX_PHOTO_POOL_IDS,
    clean_device_settings,
    clean_entity_id,
)
from ..state_gates import (
    ALLOWED_DEVICE_ACTIONS,
    DEFAULT_STUDIO_ACTOR,
    DEVICE_ENTITY_VERBS,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
    allowed_entity_targets,
    checked_entity_verb,
    find_by_subentry_id,
)
from .common import (
    CommandHandler,
    StudioCommandError,
    check_expected_system_rev_locked,
    evaluate_bedtime_if_ready,
    log_studio_event,
    resolve_target_coordinator,
    validate_device_camera_lists,
    validate_remote_group_choice,
)

_OPT_STR_MAX_LEN: Final = 128


# ---------------------------------------------------------------------------
# Device Command Handlers (`save_device_config`, Actions, Photo Pools, Pinned, Reset)
# ---------------------------------------------------------------------------


def _strip_global_keys_from_device_cfg(merged: dict[str, Any]) -> None:
    """Remove write-only PIN and System-scoped keys from a Device config dict."""
    merged.pop(CONF_SECURITY_PIN, None)
    for gk in set(GLOBAL_CONFIG_KEYS) - {CONF_SECURITY_PIN_HASH}:
        merged.pop(gk, None)


def _normalize_device_beacon_uuid_update(
    coordinator: LatterCoordinator, updates: dict[str, Any]
) -> None:
    """Keep auto-derived or default BLE UUIDs unpinned so System UUID rotation stays automatic."""
    if CONF_BLE_BEACON_UUID not in updates or coordinator.is_ble_tag:
        return
    norm_submitted = normalize_uuid_hex(str(updates[CONF_BLE_BEACON_UUID] or ""))
    if norm_submitted in {
        normalize_uuid_hex(DEFAULT_BLE_BEACON_UUID),
        normalize_uuid_hex(coordinator.presence.derived_ble_beacon_uuid),
    }:
        updates[CONF_BLE_BEACON_UUID] = ""


def _resolve_device_group_transition(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    updates: dict[str, Any],
    merged_device: dict[str, Any],
) -> tuple[bool, str, dict[str, Any] | None]:
    """Validate and resolve `(group_changed, new_grp_id, target_grp)` for `save_device_config`."""
    if CONF_DEVICE_GROUP not in updates:
        return False, coordinator.device_group, None
    new_grp_id = str(merged_device.get(CONF_DEVICE_GROUP) or "").strip()
    old_grp_id = coordinator.device_group
    target_grp: dict[str, Any] | None = None
    if new_grp_id in ("", DEFAULT_DEVICE_GROUP):
        new_grp_id = DEFAULT_DEVICE_GROUP
        merged_device[CONF_DEVICE_GROUP] = DEFAULT_DEVICE_GROUP
    else:
        groups = get_device_groups(hass)
        target_grp = next((g for g in groups if g.get("id") == new_grp_id), None)
        if target_grp is None:
            raise StudioCommandError(
                "not_found", f"Unknown Device Group '{new_grp_id}'"
            )
        merged_device[CONF_DEVICE_GROUP] = new_grp_id
    return bool(new_grp_id != old_grp_id), new_grp_id, target_grp


def _validate_ma_player_choice(
    hass: HomeAssistant, coordinator: LatterCoordinator, updates: dict[str, Any]
) -> None:
    """Reject non-speaker or hardware-conflicting Music Assistant entities as `ma_player_entity`."""
    ma_ent = str(updates.get(CONF_MA_PLAYER_ENTITY) or "").strip()
    if not ma_ent:
        return
    reg_ent = er.async_get(hass).async_get(ma_ent)
    if reg_ent is None:
        return
    if is_ma_non_speaker_entity(hass, reg_ent):
        raise StudioCommandError(
            "invalid_format",
            "Selected Music Assistant entity is not a speaker player",
        )
    if reg_ent.platform == "music_assistant" and coordinator.local_speaker:
        allowed = {e.entity_id for e in compatible_ma_player_entries(hass, coordinator)}
        if ma_ent not in allowed:
            raise StudioCommandError(
                "invalid_format",
                "Selected Music Assistant player belongs to a different speaker or Device",
            )


def _prepare_device_config_updates(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    raw_cfg: dict[str, Any],
    current: dict[str, Any],
    global_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Validate and normalize incoming `save_device_config` settings."""
    updates = clean_device_settings(
        raw_cfg,
        current=current,
        supports_hw_jpeg=coordinator.supports_hw_jpeg,
        strict_traits=True,
    )
    _validate_ma_player_choice(hass, coordinator, updates)
    validate_remote_group_choice(updates, global_cfg)
    validate_device_camera_lists(updates, global_cfg)
    _normalize_device_beacon_uuid_update(coordinator, updates)

    if (
        CONF_WALLPAPER_CYCLE_MINUTES in updates
        and updates[CONF_WALLPAPER_CYCLE_MINUTES] == 0
        and CONF_WALLPAPER_SOURCE not in updates
        and coordinator.visuals.current_wallpaper
    ):
        updates[CONF_WALLPAPER_SOURCE] = coordinator.visuals.current_wallpaper
    return updates


def _merge_group_baseline_for_device(
    coordinator: LatterCoordinator,
    current: dict[str, Any],
    target_grp: dict[str, Any],
    new_grp_id: str,
    explicit_other_updates: dict[str, Any],
    *,
    allow_sensitive: bool = True,
) -> tuple[dict[str, Any], bool]:
    """Merge `target_grp`'s active baseline with `explicit_other_updates` for one atomic save."""
    dev_cfg = target_grp.get("device_config") or {}
    baseline_raw: dict[str, Any] = {}
    for key in active_group_keys(target_grp):
        if (
            key not in dev_cfg
            or dev_cfg[key] is None
            or not coordinator_supports_group_key(coordinator, key)
            or (not allow_sensitive and key in SENSITIVE_PERIMETER_CONFIG_KEYS)
        ):
            continue
        baseline_raw[key] = dev_cfg[key]

    baseline_cleaned = (
        clean_device_settings(
            baseline_raw,
            current=current,
            supports_hw_jpeg=coordinator.supports_hw_jpeg,
        )
        if baseline_raw
        else {}
    )
    combined: dict[str, Any] = {
        **current,
        **baseline_cleaned,
        CONF_DEVICE_GROUP: new_grp_id,
        **explicit_other_updates,
    }
    _strip_global_keys_from_device_cfg(combined)
    wp_override = (
        CONF_WALLPAPER_SOURCE in baseline_cleaned
        or CONF_WALLPAPER_SOURCE in explicit_other_updates
    )
    return combined, wp_override


async def _cmd_save_device_config(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    raw_cfg = dict(body.get("config") or {})
    expected_rev = body.get("expected_config_rev")
    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        current = coordinator.device_data
        updates = _prepare_device_config_updates(
            hass, coordinator, raw_cfg, current, global_cfg
        )
        merged_device: dict[str, Any] = {**current, **updates}
        _strip_global_keys_from_device_cfg(merged_device)
        ma_link_changed = merged_device.get(CONF_MA_PLAYER_ENTITY, "") != current.get(
            CONF_MA_PLAYER_ENTITY, ""
        )
        group_changed, new_grp_id, target_grp = _resolve_device_group_transition(
            hass, coordinator, updates, merged_device
        )
        explicit_other_updates = {
            k: v for k, v in updates.items() if k != CONF_DEVICE_GROUP
        }
        did_save = False
        if group_changed and target_grp is not None and not coordinator.is_ble_tag:
            combined, wp_override = _merge_group_baseline_for_device(
                coordinator,
                current,
                target_grp,
                new_grp_id,
                explicit_other_updates,
                allow_sensitive=actor.can_modify_perimeter,
            )
            if combined != current or wp_override:
                if wp_override:
                    wp_val = str(combined.get(CONF_WALLPAPER_SOURCE) or "").strip()
                    coordinator.visuals.current_wallpaper = wp_val
                    coordinator.visuals.set_configured_wallpaper_source(wp_val)
                coordinator.update_device_config(
                    combined,
                    preserve_group=not bool(explicit_other_updates),
                )
                if ma_link_changed:
                    async_refresh_ma_link(hass, coordinator)
                await coordinator.async_apply_options()
                did_save = True
        elif merged_device != current or group_changed:
            coordinator.update_device_config(
                merged_device,
                preserve_group=bool(
                    CONF_DEVICE_GROUP in updates and new_grp_id == DEFAULT_DEVICE_GROUP
                ),
            )
            if ma_link_changed:
                async_refresh_ma_link(hass, coordinator)
            await coordinator.async_apply_options()
            did_save = True
    if not did_save:
        return
    async_audit_coordinator_health(hass, coordinator)
    post_commit = extra.get("_post_commit")
    if isinstance(post_commit, list):
        post_commit.append(lambda: evaluate_bedtime_if_ready(hass))
    else:
        await evaluate_bedtime_if_ready(hass)
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Saved Device settings for '{coordinator.device_slug}'",
    )


def _optional_level(body: dict[str, Any]) -> float | None:
    level = body.get("level")
    if level is None:
        return None
    if isinstance(level, bool):
        raise StudioCommandError("invalid_format", "level must be a number")
    try:
        fval = float(level)
    except (TypeError, ValueError) as err:
        raise StudioCommandError("invalid_format", f"Invalid level: {err}") from None
    if not math.isfinite(fval):
        raise StudioCommandError("invalid_format", "level must be a finite number")
    return fval


def _optional_option(body: dict[str, Any]) -> str | None:
    option = body.get("option")
    return str(option)[:_OPT_STR_MAX_LEN] if option is not None else None


async def _cmd_esphome_entity_action(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    allowed = {e.entity_id for e in device_entities(hass, coordinator.esphome_device_id)}
    (entity_id,) = allowed_entity_targets(
        [body.get("entity_id")], allowed, f"an entity of {coordinator.device_title}"
    )
    action = checked_entity_verb(body, DEVICE_ENTITY_VERBS)
    try:
        await async_execute_area_action(
            hass,
            entity_id=entity_id,
            action=action,
            level=_optional_level(body),
            option=_optional_option(body),
            blocking=True,
            raise_on_missing=True,
        )
    except ServiceValidationError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    except HomeAssistantError as err:
        raise StudioCommandError("command_failed", str(err)) from err


async def _cmd_device_action(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    action = str(body.get("action") or "").strip().lower()
    if action not in ALLOWED_DEVICE_ACTIONS:
        raise StudioCommandError(
            "invalid_format",
            f"Unsupported device action '{action}' (expected one of {', '.join(ALLOWED_DEVICE_ACTIONS)})",
        )
    try:
        await coordinator.async_send_device_command(action, raise_if_offline=True)
    except HomeAssistantError as err:
        raise StudioCommandError("command_failed", str(err)) from err
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Sent device action '{action}' to '{coordinator.device_slug}'",
    )


def _clean_custom_photo_ids(
    raw_photo_ids: Any, known_ids: set[str]
) -> list[str]:
    """Validate and deduplicate `photo_ids` for custom photo pool mode."""
    if not isinstance(raw_photo_ids, list):
        raise StudioCommandError("invalid_format", "photo_ids must be a list")
    cleaned_ids: list[str] = []
    for item in raw_photo_ids:
        pid = str(item or "").strip()
        if pid and pid not in cleaned_ids:
            if pid not in known_ids:
                raise StudioCommandError("not_allowed", f"Unknown photo '{pid}'")
            cleaned_ids.append(pid)
    if not cleaned_ids:
        raise StudioCommandError(
            "invalid_format", "Select at least one photo for custom mode"
        )
    if len(cleaned_ids) > MAX_PHOTO_POOL_IDS:
        raise StudioCommandError(
            "invalid_format",
            f"Custom photo pool cannot exceed {MAX_PHOTO_POOL_IDS} photos",
        )
    return cleaned_ids


def _validate_photo_pool_selection(
    hass: HomeAssistant, body: dict[str, Any], *, target: str, mode: str
) -> tuple[str, str, list[str]]:
    """Validate `source_id`, `collection_id`, or `photo_ids` for `set_device_photo_pool`."""
    known_ids = known_wallpaper_ids(hass, include_dynamic=(target == "wallpaper"))
    valid_collections = VIRTUAL_COLLECTION_IDS | known_collection_ids(hass)
    source_id = str(body.get("source_id") or "").strip()
    collection_id = str(body.get("collection_id") or "").strip()
    cleaned_ids: list[str] = []

    if mode == "single":
        if not source_id or source_id not in known_ids:
            raise StudioCommandError(
                "not_allowed", "Choose a valid photo from the Photo Library"
            )
    elif mode == "collection":
        if not collection_id or collection_id not in valid_collections:
            raise StudioCommandError(
                "not_found",
                f"Unknown photo collection '{collection_id or '(empty)'}'",
            )
    elif mode == "custom":
        cleaned_ids = _clean_custom_photo_ids(body.get("photo_ids"), known_ids)
    return source_id, collection_id, cleaned_ids


def _apply_wallpaper_pool_locked(
    coordinator: LatterCoordinator,
    merged: dict[str, Any],
    mode: str,
    selection: tuple[str, str, list[str]],
    cycle_minutes: Any,
) -> bool:
    """Mutate `merged` and coordinator runtime state for `target == 'wallpaper'`; return `did_change`."""
    prev_data = dict(merged)
    prev_mode = coordinator.visuals.wallpaper_mode
    prev_col = coordinator.visuals.wallpaper_collection
    prev_favs = coordinator.visuals.wallpaper_favorites
    prev_current = coordinator.visuals.current_wallpaper

    source_id, collection_id, cleaned_ids = selection
    merged[CONF_WALLPAPER_MODE] = mode
    next_current = prev_current
    reset_source = False
    if mode == "off":
        merged[CONF_WALLPAPER_SOURCE] = ""
        merged[CONF_WALLPAPER_COLLECTION] = ""
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        next_current = ""
        reset_source = True
    elif mode == "single":
        merged[CONF_WALLPAPER_SOURCE] = source_id
        merged[CONF_WALLPAPER_COLLECTION] = ""
        next_current = source_id
        reset_source = True
        if cycle_minutes is None:
            merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
    elif mode == "collection":
        merged[CONF_WALLPAPER_COLLECTION] = collection_id
        merged[CONF_WALLPAPER_SOURCE] = ""
        if prev_mode != "collection" or prev_col != collection_id:
            next_current = ""
            reset_source = True
    elif mode == "custom":
        merged[CONF_WALLPAPER_FAVORITES] = list(cleaned_ids)
        merged[CONF_WALLPAPER_COLLECTION] = ""
        merged[CONF_WALLPAPER_SOURCE] = ""
        if prev_mode != "custom" or prev_favs != list(cleaned_ids):
            next_current = ""
            reset_source = True
    if cycle_minutes is not None:
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = max(0, int(cycle_minutes))

    if merged == prev_data and next_current == prev_current:
        return False
    if reset_source:
        coordinator.visuals.current_wallpaper = next_current
        coordinator.visuals.set_configured_wallpaper_source(next_current)
    coordinator.update_device_config(merged, mark_applied=True)
    coordinator.visuals.bind_wallpaper_cycle_timer()
    return True


def _apply_screensaver_pool_locked(
    coordinator: LatterCoordinator,
    merged: dict[str, Any],
    mode: str,
    selection: tuple[str, str, list[str]],
    timing: tuple[Any, Any],
) -> bool:
    """Mutate `merged` and coordinator runtime state for `target == 'screensaver'`; return `did_change`."""
    prev_data = dict(merged)
    prev_mode = coordinator.visuals.screensaver_photo_mode
    prev_col = coordinator.visuals.screensaver_photo_collection
    prev_ids = coordinator.visuals.screensaver_photo_ids
    prev_current = coordinator.visuals.current_screensaver_photo

    source_id, collection_id, cleaned_ids = selection
    cycle_minutes, shuffle = timing
    merged[CONF_SCREENSAVER_PHOTO_MODE] = mode
    next_current = prev_current
    if mode == "off":
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
        next_current = ""
    elif mode == "single":
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = source_id
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
        next_current = source_id
    elif mode == "collection":
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = collection_id
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        if prev_mode != "collection" or prev_col != collection_id:
            next_current = ""
    elif mode == "custom":
        merged[CONF_SCREENSAVER_PHOTO_IDS] = list(cleaned_ids)
        merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        if prev_mode != "custom" or prev_ids != list(cleaned_ids):
            next_current = ""
    if cycle_minutes is not None:
        merged[CONF_SCREENSAVER_CYCLE_MINUTES] = max(0, int(cycle_minutes))
    if shuffle is not None:
        merged[CONF_SCREENSAVER_SHUFFLE] = bool(shuffle)

    if merged == prev_data and next_current == prev_current:
        return False
    coordinator.visuals.current_screensaver_photo = next_current
    coordinator.update_device_config(merged, mark_applied=True)
    coordinator.visuals.bind_screensaver_cycle_timer()
    return True


async def _cmd_set_device_photo_pool(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    if coordinator.is_ble_tag:
        raise StudioCommandError(
            "not_supported",
            f"{coordinator.device_title} is a BLE tag and does not support photo pools",
        )
    target = str(body.get("target") or "").strip().lower()
    if target not in ("wallpaper", "screensaver"):
        raise StudioCommandError(
            "invalid_format", "target must be 'wallpaper' or 'screensaver'"
        )
    mode = str(body.get("mode") or "").strip().lower()
    if mode not in ("off", "single", "collection", "custom"):
        raise StudioCommandError(
            "invalid_format", "mode must be one of off, single, collection, custom"
        )
    cycle_minutes = body.get("cycle_minutes")
    shuffle = body.get("shuffle")
    expected_rev = body.get("expected_config_rev")

    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        selection = _validate_photo_pool_selection(hass, body, target=target, mode=mode)
        merged = dict(coordinator.device_data)
        if target == "wallpaper":
            did_change = _apply_wallpaper_pool_locked(
                coordinator, merged, mode, selection, cycle_minutes
            )
        else:
            did_change = _apply_screensaver_pool_locked(
                coordinator, merged, mode, selection, (cycle_minutes, shuffle)
            )
        if did_change:
            coordinator.schedule_persist_runtime_state()
            coordinator.async_notify_listeners()


async def _cmd_copy_pinned_from_device(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    if coordinator.is_ble_tag:
        raise StudioCommandError(
            "not_supported",
            f"{coordinator.device_title} is a BLE tag and does not support pinned shortcuts",
        )
    source_subentry_id = str(body.get("source_subentry_id") or "").strip()
    if not source_subentry_id or source_subentry_id == coordinator.subentry_id:
        raise StudioCommandError(
            "invalid_target",
            "Choose a different Latter display to copy pinned shortcuts from",
        )
    source_coord = resolve_target_coordinator(hass, source_subentry_id)
    if source_coord is None or source_coord.is_ble_tag:
        raise StudioCommandError(
            "invalid_target",
            f"Source Device '{source_subentry_id}' is not a valid Latter display",
        )
    expected_rev = body.get("expected_config_rev")
    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        copied_items = normalize_pinned_items(
            source_coord.prefs.pinned_items, strict=False
        )
        copied_titles = normalize_pinned_page_titles(
            source_coord.prefs.pinned_page_titles, strict=False
        )
        current = coordinator.device_data
        merged: dict[str, Any] = {
            **current,
            CONF_PINNED_ITEMS: copied_items,
            CONF_PINNED_PAGE_TITLES: copied_titles,
        }
        _strip_global_keys_from_device_cfg(merged)
        if merged != current:
            coordinator.update_device_config(merged)
            await coordinator.async_apply_options()
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Copied Pinned layout ({len(copied_items)} tiles) from '{source_coord.device_slug}' to '{coordinator.device_slug}'",
    )


async def _cmd_reset_device(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    expected_rev = body.get("expected_config_rev")
    device_settings = bool(body.get("device_settings", True))
    latter_options = bool(body.get("latter_options", True))
    try:
        await async_reset_device(
            hass,
            coordinator,
            device_settings=device_settings,
            latter_options=latter_options,
            expected_rev=int(expected_rev) if expected_rev is not None else None,
        )
    except DeviceResetConflictError as err:
        raise StudioCommandError("conflict", str(err)) from err
    except ServiceValidationError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    except HomeAssistantError as err:
        raise StudioCommandError("command_failed", str(err)) from err
    parts = [
        p
        for p, on in (
            ("device settings", device_settings),
            ("Latter options", latter_options),
        )
        if on
    ]
    extra["reset_parts"] = parts
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Reset to defaults ({', '.join(parts)})",
    )


# ---------------------------------------------------------------------------
# System-Scoped Device Discovery, Adoption & Removal Handlers
# ---------------------------------------------------------------------------


async def _cmd_ignore_discovered_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "esphome_device_id is required")
    dev = get_bound_esphome_device(hass, esp_dev_id)
    if dev is None:
        raise StudioCommandError("not_found", f"Unknown ESPHome device '{esp_dev_id}'")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    esp_dev_id = str(body.get("esphome_device_id") or "").strip()
    if not esp_dev_id:
        raise StudioCommandError("invalid_format", "esphome_device_id is required")
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        target_coord = find_by_subentry_id(
            iter_coordinators(hass), str(body.get("subentry_id") or "")
        )
        if target_coord is None:
            raise StudioCommandError(
                "not_found", "subentry_id of the Device to remove is missing or unknown"
            )
        removed_slug = target_coord.device_slug
        removed_sub_id = target_coord.subentry_id
        hass.config_entries.async_remove_subentry(target_coord.entry, removed_sub_id)
        if get_system_config_rev(hass) <= prev_rev:
            await async_persist_global_config_snapshot(hass, bump_rev=True)
        extra["_rev_mutated"] = True
    log_studio_event(hass, "INFO", "studio", f"Removed device '{removed_slug}' from Latter")
    extra["removed_subentry_id"] = removed_sub_id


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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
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
        if get_system_config_rev(hass) <= prev_rev:
            await async_persist_global_config_snapshot(hass, bump_rev=True)
        extra["_rev_mutated"] = True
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


DEVICES_DEVICE_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "save_device_config": _schema({
        vol.Optional("config"): dict,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "device_action": _schema({vol.Required("action"): _str_cap(64)}),
    "esphome_entity_action": _schema({
        vol.Optional("entity_id"): vol.Any(_str_cap(128), None),
        vol.Optional("action"): _str_cap(64),
        vol.Optional("level"): vol.Any(_non_bool_number, str, None),
        vol.Optional("option"): vol.Any(_str_cap(128), None),
    }),
    "set_device_photo_pool": _schema({
        vol.Required("target"): _str_cap(32),
        vol.Required("mode"): _str_cap(32),
        vol.Optional("source_id"): vol.Any(_str_cap(128), None),
        vol.Optional("collection_id"): vol.Any(_str_cap(64), None),
        vol.Optional("photo_ids"): [_str_cap(128)],
        vol.Optional("cycle_minutes"): vol.Any(_non_bool_int, None),
        vol.Optional("shuffle"): vol.Any(bool, None),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "copy_pinned_from_device": _schema({
        vol.Optional("source_subentry_id"): vol.Any(_str_cap(128), None),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

DEVICES_DEVICE_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "save_device_config": _cmd_save_device_config,
    "device_action": _cmd_device_action,
    "esphome_entity_action": _cmd_esphome_entity_action,
    "set_device_photo_pool": _cmd_set_device_photo_pool,
    "copy_pinned_from_device": _cmd_copy_pinned_from_device,
}

DEVICES_SYSTEM_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "ignore_discovered_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "unignore_discovered_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "remove_device": _schema({
        vol.Optional("subentry_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "add_latter_device": _schema({
        vol.Required("esphome_device_id"): _str_cap(128),
        vol.Optional("device_group"): _str_cap(64),
        vol.Optional("assigned_person"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

DEVICES_SYSTEM_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "ignore_discovered_device": _cmd_ignore_discovered_device,
    "unignore_discovered_device": _cmd_unignore_discovered_device,
    "remove_device": _cmd_remove_device,
    "add_latter_device": _cmd_add_latter_device,
}

DEVICES_LIFECYCLE_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "reset_device": _schema({
        vol.Optional("device_settings", default=True): bool,
        vol.Optional("latter_options", default=True): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

DEVICES_LIFECYCLE_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "reset_device": _cmd_reset_device,
}

DEVICES_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    **DEVICES_DEVICE_COMMAND_SCHEMAS,
    **DEVICES_SYSTEM_COMMAND_SCHEMAS,
    **DEVICES_LIFECYCLE_COMMAND_SCHEMAS,
}

DEVICES_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    **DEVICES_DEVICE_COMMAND_HANDLERS,
    **DEVICES_SYSTEM_COMMAND_HANDLERS,
    **DEVICES_LIFECYCLE_COMMAND_HANDLERS,
}

__all__ = [
    "DEVICES_COMMAND_HANDLERS",
    "DEVICES_COMMAND_SCHEMAS",
    "DEVICES_DEVICE_COMMAND_HANDLERS",
    "DEVICES_DEVICE_COMMAND_SCHEMAS",
    "DEVICES_LIFECYCLE_COMMAND_HANDLERS",
    "DEVICES_LIFECYCLE_COMMAND_SCHEMAS",
    "DEVICES_SYSTEM_COMMAND_HANDLERS",
    "DEVICES_SYSTEM_COMMAND_SCHEMAS",
    "MAX_PHOTO_POOL_IDS",
    "_cmd_add_latter_device",
    "_cmd_copy_pinned_from_device",
    "_cmd_device_action",
    "_cmd_esphome_entity_action",
    "_cmd_ignore_discovered_device",
    "_cmd_remove_device",
    "_cmd_reset_device",
    "_cmd_save_device_config",
    "_cmd_set_device_photo_pool",
    "_cmd_unignore_discovered_device",
]
