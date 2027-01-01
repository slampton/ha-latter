"""Studio `photos` domain: Photo Library, Collections, Media Import, pool previews, and pruning."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any, Final

from homeassistant.core import HomeAssistant
import probatio as vol

from ...const import (
    CONF_DEVICE_GROUPS,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import get_device_groups
from ...hub_registry import (
    async_persist_global_config_snapshot,
    get_latter_system,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
    notify_studio_subscribers,
)
from ...hub_sync import async_broadcast_global_config, async_save_global_config
from ...protocol_specs import STUDIO_LIMITS
from ...wallpapers.media_import import (
    async_import_media_photos,
    list_media_folder_sync,
    resolve_media_path,
)
from ...wallpapers.models import (
    MAX_COLLECTION_NAME_LEN,
    MAX_MEDIA_IMPORT_BATCH,
    MAX_PHOTO_NAME_LEN,
    PRESET_BY_ID,
    PhotoLibrarySnapshot,
)
from ...wallpapers.pools import (
    DEFAULT_PHOTO_LIBRARY_PAGE_SIZE,
    MAX_PHOTO_LIBRARY_PAGE_SIZE,
    browse_photo_library,
    build_photo_pool_preview,
    build_wallpaper_thumb_url,
    known_wallpaper_ids,
    rebind_collection_pool_coordinators,
)
from ...wallpapers.store import (
    bulk_update_photos,
    create_collection,
    delete_collection,
    delete_photo,
    get_photo_library_snapshot,
    rename_collection,
    update_photo_metadata,
)
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..state_gates import DEFAULT_STUDIO_ACTOR, ActorContext
from .common import (
    CommandHandler,
    StudioCommandError,
    check_expected_system_rev_locked,
)

_ENTITY_ID_MAX_LEN: Final = int(STUDIO_LIMITS["entity_id_max_len"])
_MEDIA_THUMB_DIM: Final = 160


# ---------------------------------------------------------------------------
# Device Photo Pool Preview Builders (used by devices/system payload builders)
# ---------------------------------------------------------------------------


def _build_single_wallpaper_thumb_url(
    coordinator: LatterCoordinator,
    source_id: str,
    snap: PhotoLibrarySnapshot,
) -> str:
    """Sign a single active photo thumbnail URL without building the full wallpaper catalog."""
    if not source_id:
        return ""
    sys_obj = get_latter_system(coordinator.hass)
    use_sys_scope = sys_obj is not None and sys_obj.url_signer is not None
    slug = "system" if use_sys_scope else (coordinator.device_slug or "system")
    preset = PRESET_BY_ID.get(source_id)
    if preset is not None:
        mode = "wallpaper" if preset["kind"] == "dynamic_preset" else "screensaver"
        crop_tag = ""
    elif (rec := snap.photos.get(source_id)) is not None:
        mode = "screensaver"
        crop_tag = rec.crop.crop_hash()
    else:
        return ""
    sign_fn = (
        sys_obj.url_signer.sign_payload_resource
        if use_sys_scope and sys_obj is not None
        else coordinator.transport.sign_payload_resource
    )
    return build_wallpaper_thumb_url(
        slug,
        source_id,
        display_shape="square",
        mode=mode,
        sign_resource=sign_fn,
        crop_tag=crop_tag,
    )


def resolve_active_photo_thumb_urls(
    coordinator: LatterCoordinator,
    active_wp_id: str,
    active_ss_id: str,
) -> tuple[str, str]:
    """Return `(active_wallpaper_thumb_url, active_screensaver_photo_thumb_url)`."""
    snap = get_photo_library_snapshot(coordinator.hass)
    wp_url = _build_single_wallpaper_thumb_url(coordinator, active_wp_id, snap)
    ss_url = (
        wp_url
        if active_ss_id and active_ss_id == active_wp_id
        else _build_single_wallpaper_thumb_url(coordinator, active_ss_id, snap)
    )
    return wp_url, ss_url


def resolve_device_photo_pools_and_previews(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    *,
    include_previews: bool,
) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    """Return compact active photo pool previews (`<= 5` signed square thumbs) and clean ID lists."""
    valid_wp_ids = known_wallpaper_ids(hass, include_dynamic=True)
    valid_ss_ids = known_wallpaper_ids(hass, include_dynamic=False)
    clean_wallpaper_favorites = list(
        dict.fromkeys(
            pid for pid in coordinator.visuals.wallpaper_favorites if pid in valid_wp_ids
        )
    )
    clean_screensaver_photo_ids = list(
        dict.fromkeys(
            pid for pid in coordinator.visuals.screensaver_photo_ids if pid in valid_ss_ids
        )
    )
    if not include_previews:
        return None, clean_wallpaper_favorites, clean_screensaver_photo_ids
    sys_obj = get_latter_system(hass)
    use_sys_scope = sys_obj is not None and sys_obj.url_signer is not None
    slug = "system" if use_sys_scope else coordinator.device_slug
    sign_fn = (
        sys_obj.url_signer.sign_payload_resource
        if use_sys_scope and sys_obj is not None
        else coordinator.transport.sign_payload_resource
    )
    snap = get_photo_library_snapshot(hass)
    previews = {
        "wallpaper": build_photo_pool_preview(
            coordinator.visuals.wallpaper_mode,
            coordinator.visuals.wallpaper_source,
            coordinator.visuals.wallpaper_collection,
            clean_wallpaper_favorites,
            include_dynamic=True,
            device_slug=slug,
            sign_resource=sign_fn,
            snapshot=snap,
        ),
        "screensaver": build_photo_pool_preview(
            coordinator.visuals.screensaver_photo_mode,
            coordinator.visuals.configured_screensaver_photo_source,
            coordinator.visuals.screensaver_photo_collection,
            clean_screensaver_photo_ids,
            include_dynamic=False,
            device_slug=slug,
            sign_resource=sign_fn,
            snapshot=snap,
        ),
    }
    return previews, clean_wallpaper_favorites, clean_screensaver_photo_ids


# ---------------------------------------------------------------------------
# Deleted Photo / Collection Pruning Helpers
# ---------------------------------------------------------------------------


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


async def _prune_deleted_photos_from_device_groups_locked(
    hass: HomeAssistant, deleted_ids: set[str]
) -> set[str]:
    """Prune deleted photo IDs from saved Device Group baselines assuming caller holds `system_config_lock`."""
    if not deleted_ids:
        return set()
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
    if not any_changed:
        return set()
    _, changed_keys = await async_save_global_config(
        hass, {CONF_DEVICE_GROUPS: groups}
    )
    return changed_keys


async def _prune_deleted_collection_from_device_groups_locked(
    hass: HomeAssistant, collection_id: str
) -> set[str]:
    """Prune a deleted collection from saved Device Group baselines assuming caller holds `system_config_lock`."""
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
    if not any_changed:
        return set()
    _, changed_keys = await async_save_global_config(
        hass, {CONF_DEVICE_GROUPS: groups}
    )
    return changed_keys


def _prune_wallpaper_deleted_ids(
    coord: LatterCoordinator, merged: dict[str, Any], deleted_ids: set[str]
) -> bool:
    """Prune `deleted_ids` from a coordinator's wallpaper pool, returning True when mutated."""
    changed = False
    wp_favs = [f for f in coord.visuals.wallpaper_favorites if f not in deleted_ids]
    if wp_favs != coord.visuals.wallpaper_favorites:
        merged[CONF_WALLPAPER_FAVORITES] = wp_favs
        changed = True
    if coord.visuals.wallpaper_mode == "single" and coord.visuals.configured_wallpaper_source in deleted_ids:
        merged[CONF_WALLPAPER_MODE] = "off"
        merged[CONF_WALLPAPER_SOURCE] = ""
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        coord.visuals.current_wallpaper = ""
        coord.visuals.set_configured_wallpaper_source("")
        return True
    if coord.visuals.wallpaper_mode == "custom" and not wp_favs:
        merged[CONF_WALLPAPER_MODE] = "off"
        merged[CONF_WALLPAPER_SOURCE] = ""
        merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
        coord.visuals.current_wallpaper = ""
        return True
    if coord.visuals.current_wallpaper in deleted_ids or coord.visuals.wallpaper_source in deleted_ids:
        coord.visuals.current_wallpaper = ""
        return True
    return changed


def _prune_screensaver_deleted_ids(
    coord: LatterCoordinator, merged: dict[str, Any], deleted_ids: set[str]
) -> bool:
    """Prune `deleted_ids` from a coordinator's screensaver pool, returning True when mutated."""
    changed = False
    ss_ids = [f for f in coord.visuals.screensaver_photo_ids if f not in deleted_ids]
    if ss_ids != coord.visuals.screensaver_photo_ids:
        merged[CONF_SCREENSAVER_PHOTO_IDS] = ss_ids
        changed = True
    if (
        coord.visuals.screensaver_photo_mode == "single"
        and coord.visuals.configured_screensaver_photo_source in deleted_ids
    ) or (coord.visuals.screensaver_photo_mode == "custom" and not ss_ids):
        merged[CONF_SCREENSAVER_PHOTO_MODE] = "off"
        merged[CONF_SCREENSAVER_PHOTO_SOURCE] = ""
        coord.visuals.current_screensaver_photo = ""
        return True
    if (
        coord.visuals.current_screensaver_photo in deleted_ids
        or coord.visuals.screensaver_photo_source in deleted_ids
    ):
        coord.visuals.current_screensaver_photo = ""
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
            coord.visuals.bind_wallpaper_cycle_timer()
            coord.visuals.bind_screensaver_cycle_timer()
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
            coord.visuals.wallpaper_mode == "collection"
            and coord.visuals.wallpaper_collection == collection_id
        ):
            merged[CONF_WALLPAPER_MODE] = "off"
            merged[CONF_WALLPAPER_COLLECTION] = ""
            merged[CONF_WALLPAPER_SOURCE] = ""
            merged[CONF_WALLPAPER_CYCLE_MINUTES] = 0
            coord.visuals.current_wallpaper = ""
            coord.visuals.set_configured_wallpaper_source("")
            changed = True
        if (
            coord.visuals.screensaver_photo_mode == "collection"
            and coord.visuals.screensaver_photo_collection == collection_id
        ):
            merged[CONF_SCREENSAVER_PHOTO_MODE] = "off"
            merged[CONF_SCREENSAVER_PHOTO_COLLECTION] = ""
            coord.visuals.current_screensaver_photo = ""
            changed = True
        if changed:
            coord.update_device_config(merged, mark_applied=True)
            coord.visuals.bind_wallpaper_cycle_timer()
            coord.visuals.bind_screensaver_cycle_timer()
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


# ---------------------------------------------------------------------------
# Photo Library & Media Import Command Handlers
# ---------------------------------------------------------------------------


async def _bump_photo_system_rev_if_unchanged(
    hass: HomeAssistant, prev_rev: int, extra: dict[str, Any]
) -> None:
    if get_system_config_rev(hass) <= prev_rev:
        await async_persist_global_config_snapshot(hass, bump_rev=True)
    extra["_rev_mutated"] = True


async def _cmd_create_photo_collection(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    raw_name = str(body.get("name") or "").strip()
    if not raw_name:
        raise StudioCommandError("invalid_format", "Collection name is required")
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        try:
            col = await hass.async_add_executor_job(
                create_collection, hass, raw_name
            )
        except ValueError as err:
            raise StudioCommandError("invalid_format", str(err)) from err
        await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
    extra["collection"] = col
    notify_studio_subscribers(hass)


async def _cmd_rename_photo_collection(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    col_id = str(body.get("collection_id") or "").strip()
    raw_name = str(body.get("name") or "").strip()
    if not col_id or not raw_name:
        raise StudioCommandError(
            "invalid_format", "collection_id and name are required"
        )
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        try:
            col = await hass.async_add_executor_job(
                rename_collection, hass, col_id, raw_name
            )
        except ValueError as err:
            code = (
                "not_found"
                if "Unknown collection" in str(err)
                else "invalid_format"
            )
            raise StudioCommandError(code, str(err)) from err
        await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
    extra["collection"] = col
    notify_studio_subscribers(hass)


async def _cmd_delete_photo_collection(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    col_id = str(body.get("collection_id") or "").strip()
    if not col_id:
        raise StudioCommandError("invalid_format", "collection_id is required")
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        deleted = await hass.async_add_executor_job(
            delete_collection, hass, col_id
        )
        if not deleted:
            raise StudioCommandError("not_found", f"Unknown collection '{col_id}'")
        changed_keys = await _prune_deleted_collection_from_device_groups_locked(
            hass, col_id
        )
        await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    await _prune_deleted_collection_from_coordinators(hass, col_id)
    notify_studio_subscribers(hass)


async def _cmd_update_photo_metadata(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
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
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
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
        await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
    crop_changed = bool(res.pop("crop_changed", False))
    extra["photo"] = res
    if crop_changed or collections is not None:
        for c in iter_coordinators(hass):
            if c.is_ble_tag:
                continue
            if photo_id in {
                c.visuals.wallpaper_source,
                c.visuals.screensaver_photo_source,
            } or (
                collections is not None
                and "collection"
                in {c.visuals.wallpaper_mode, c.visuals.screensaver_photo_mode}
            ):
                c.visuals.bind_wallpaper_cycle_timer()
                c.visuals.bind_screensaver_cycle_timer()
                c.async_notify_listeners()
    notify_studio_subscribers(hass)


async def _cmd_bulk_update_photos(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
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
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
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
            changed_keys = await _prune_deleted_photos_from_device_groups_locked(
                hass, set(res["deleted_ids"])
            )
        if res["deleted_ids"] or res["updated"] > 0:
            await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    if res["deleted_ids"]:
        await _prune_deleted_photos_from_coordinators(
            hass, set(res["deleted_ids"])
        )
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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    photo_id = str(body.get("photo_id") or "").strip()
    if not photo_id:
        raise StudioCommandError("invalid_format", "photo_id is required")
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        deleted = await hass.async_add_executor_job(delete_photo, hass, photo_id)
        if not deleted:
            raise StudioCommandError(
                "not_found", "That photo isn't a deletable custom photo"
            )
        changed_keys = await _prune_deleted_photos_from_device_groups_locked(
            hass, {photo_id}
        )
        await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    await _prune_deleted_photos_from_coordinators(hass, {photo_id})
    notify_studio_subscribers(hass)


async def _cmd_browse_photo_library(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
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
            sign_fn = first_coord.transport.sign_payload_resource
    raw_ids = body.get("ids")
    ids_arg: list[str] | None = (
        [str(i or "").strip() for i in raw_ids] if isinstance(raw_ids, list) else None
    )
    page_result = browse_photo_library(
        hass,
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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    root = str(body.get("root") or "").strip()
    subpath = str(body.get("subpath") or "").strip()
    media_dirs = getattr(hass.config, "media_dirs", None)
    snap = get_photo_library_snapshot(hass)
    try:
        listing = await hass.async_add_executor_job(
            lambda: list_media_folder_sync(media_dirs, root, subpath, snapshot=snap)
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
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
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
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        if not collection_id and new_col_name:
            has_valid_file = await hass.async_add_executor_job(
                lambda: any(
                    (resolved := resolve_media_path(media_dirs, root, p))
                    is not None
                    and resolved.is_file()
                    for p in clean_paths
                )
            )
            if not has_valid_file:
                raise StudioCommandError(
                    "invalid_format", "No valid media files selected"
                )

        try:
            result = await async_import_media_photos(
                hass,
                media_dirs,
                root,
                clean_paths,
                collection_id=collection_id or None,
                deduplicate=deduplicate,
                new_collection_name=new_col_name if not collection_id else None,
            )
        except ValueError as err:
            raise StudioCommandError("invalid_format", str(err)) from err
        did_mutate = (
            result["imported"] > 0
            or result.get("tagged_duplicates", 0) > 0
            or bool(new_col_name and not collection_id and result.get("collection_id"))
        )
        if did_mutate:
            await _bump_photo_system_rev_if_unchanged(hass, prev_rev, extra)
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


PHOTOS_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "create_photo_collection": _schema({
        vol.Required("name"): _str_cap(MAX_COLLECTION_NAME_LEN),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "rename_photo_collection": _schema({
        vol.Required("collection_id"): _str_cap(64),
        vol.Required("name"): _str_cap(MAX_COLLECTION_NAME_LEN),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "delete_photo_collection": _schema({
        vol.Required("collection_id"): _str_cap(64),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "update_photo_metadata": _schema({
        vol.Required("photo_id"): _str_cap(_ENTITY_ID_MAX_LEN),
        vol.Optional("name"): _str_cap(MAX_PHOTO_NAME_LEN),
        vol.Optional("crop"): dict,
        vol.Optional("collections"): [_str_cap(64)],
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "bulk_update_photos": _schema({
        vol.Required("photo_ids"): [_str_cap(128)],
        vol.Optional("add_collection"): vol.Any(_str_cap(64), None),
        vol.Optional("remove_collection"): vol.Any(_str_cap(64), None),
        vol.Optional("delete"): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "delete_photo": _schema({
        vol.Required("photo_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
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
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

PHOTOS_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "create_photo_collection": _cmd_create_photo_collection,
    "rename_photo_collection": _cmd_rename_photo_collection,
    "delete_photo_collection": _cmd_delete_photo_collection,
    "update_photo_metadata": _cmd_update_photo_metadata,
    "bulk_update_photos": _cmd_bulk_update_photos,
    "delete_photo": _cmd_delete_photo,
    "browse_photo_library": _cmd_browse_photo_library,
    "browse_media_folder": _cmd_browse_media_folder,
    "import_media_photos": _cmd_import_media_photos,
}
