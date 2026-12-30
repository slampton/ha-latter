"""Wallpaper & Screensaver Photo Frame catalog builders and rotation pool resolvers."""

from __future__ import annotations

from collections.abc import Callable, Sequence
import math
import time
from typing import Any, Final
from urllib.parse import quote

from homeassistant.core import HomeAssistant

from ..const import DEFAULT_DISPLAY_SHAPE, DEFAULT_SITE_ID, normalize_device_slug
from ..hub_registry import iter_coordinators
from ..protocol_specs import STUDIO_LIMITS
from ..site_runtime import get_site_runtime
from .models import (
    BUILTIN_WALLPAPER_PRESETS,
    PRESET_BY_ID,
    VIRTUAL_COLLECTION_ALL,
    VIRTUAL_COLLECTION_DEFAULTS,
    VIRTUAL_COLLECTION_UNCATEGORIZED,
    VIRTUAL_COLLECTION_UPLOADS,
    PhotoCrop,
    PhotoLibrarySnapshot,
    PhotoRecord,
)
from .store import (
    collection_counts,
    get_photo_library_snapshot,
    wallpaper_snapshot_token,
)

MAX_PHOTO_LIBRARY_PAGE_SIZE: Final[int] = int(
    STUDIO_LIMITS["photo_library_page_size_max"]
)
DEFAULT_PHOTO_LIBRARY_PAGE_SIZE: Final[int] = 36
_VIRTUAL_COLLECTION_LABELS: Final[dict[str, str]] = {
    VIRTUAL_COLLECTION_ALL: "All photos",
    VIRTUAL_COLLECTION_DEFAULTS: "Defaults",
    VIRTUAL_COLLECTION_UPLOADS: "My photos",
    VIRTUAL_COLLECTION_UNCATEGORIZED: "Uncategorized",
}

_MAX_CATALOG_CACHE_ENTRIES: Final = 8
_SECONDS_PER_DAY: Final = 86400


def clear_wallpaper_catalog_cache(
    hass: HomeAssistant, *, site_id: str = DEFAULT_SITE_ID
) -> None:
    """Clear the Site's memoized `list_wallpaper_catalog` LRU cache."""
    site = get_site_runtime(hass, site_id)
    with site.wallpaper_catalog_lock:
        site.wallpaper_catalog_cache.clear()


def _signer_cache_identity(
    sign_resource: Callable[[str], str] | None,
) -> tuple[bool, tuple[str, bytes] | None]:
    """Return `(cacheable, (entry_id, hmac_secret) | None)` for a bound `UrlSigner` method."""
    if sign_resource is None:
        return True, None
    owner = getattr(sign_resource, "__self__", None)
    if owner is None:
        return False, None
    secret = getattr(owner, "_hmac_secret", None)
    entry_id = getattr(owner, "entry_id", None)
    if isinstance(secret, bytes) and isinstance(entry_id, str):
        return True, (entry_id, secret)
    signer = getattr(owner, "url_signer", None)
    if signer is not None:
        secret = getattr(signer, "_hmac_secret", None)
        entry_id = getattr(signer, "entry_id", None)
        if isinstance(secret, bytes) and isinstance(entry_id, str):
            return True, (entry_id, secret)
    return False, None


def _clone_catalog_items(items: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return shallow-copied catalog item dicts with fresh mutable subcontainers."""
    return [
        {
            **item,
            "crop": dict(item["crop"]),
            "collections": list(item["collections"]),
        }
        for item in items
    ]


def _build_wallpaper_orig_url(
    slug: str,
    src_id: str,
    *,
    sign_resource: Callable[[str], str] | None,
) -> str:
    if sign_resource is None or not src_id:
        return ""
    sig = sign_resource(f"wallpaper:{src_id}|1200|1200|square|original")
    return (
        f"/api/latter/wallpaper/{slug}"
        f"?w=1200&h=1200&shape=square&mode=original"
        f"&src={quote(src_id, safe='')}&sig={sig}"
    )


def _resolve_snapshot(
    hass: HomeAssistant | None,
    snapshot: PhotoLibrarySnapshot | None,
    *,
    site_id: str = DEFAULT_SITE_ID,
) -> PhotoLibrarySnapshot:
    if snapshot is not None:
        return snapshot
    if hass is not None:
        return get_photo_library_snapshot(hass, site_id=site_id)
    return PhotoLibrarySnapshot()


def build_single_wallpaper_catalog_item(
    hass: HomeAssistant,
    device_slug: str,
    photo_id: str,
    *,
    sign_resource: Callable[[str], str] | None = None,
    display_shape: str = DEFAULT_DISPLAY_SHAPE,
    site_id: str = DEFAULT_SITE_ID,
) -> dict[str, Any] | None:
    """Sign and serialize a single uploaded photo catalog entry in O(1) without scanning the library."""
    snap = get_photo_library_snapshot(hass, site_id=site_id)
    rec = snap.photos.get(str(photo_id or "").strip())
    if rec is None:
        return None
    slug = normalize_device_slug(device_slug or "system")
    return _serialize_photo_item(
        rec,
        thumb_url=build_wallpaper_thumb_url(
            slug,
            rec.id,
            display_shape=display_shape,
            mode="screensaver",
            sign_resource=sign_resource,
            crop_tag=rec.crop.crop_hash(),
        ),
        orig_url=_build_wallpaper_orig_url(slug, rec.id, sign_resource=sign_resource),
    )


def ordered_wallpaper_ids(
    hass: HomeAssistant | None = None,
    *,
    include_dynamic: bool = True,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> list[str]:
    """Return all library photo IDs in deterministic display order (defaults, then custom photos)."""
    snap = _resolve_snapshot(hass, snapshot)
    preset_ids = [
        p["id"]
        for p in BUILTIN_WALLPAPER_PRESETS
        if include_dynamic or p["kind"] != "dynamic_preset"
    ]
    return preset_ids + list(snap.photo_order)


def known_wallpaper_ids(
    hass: HomeAssistant | None = None,
    *,
    include_dynamic: bool = True,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> set[str]:
    """Return the set of valid photo IDs (defaults + custom photos)."""
    return set(
        ordered_wallpaper_ids(
            hass, include_dynamic=include_dynamic, snapshot=snapshot
        )
    )


def known_collection_ids(
    hass: HomeAssistant | None = None,
    *,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> set[str]:
    """Return valid user collection IDs (`col_*`)."""
    snap = _resolve_snapshot(hass, snapshot)
    return {c.id for c in snap.collections}


def list_photo_collections(
    hass: HomeAssistant | None = None,
    *,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> list[dict[str, Any]]:
    """Return all user photo collections with live item counts."""
    snap = _resolve_snapshot(hass, snapshot)
    counts = collection_counts(snap)
    return [{"id": c.id, "name": c.name, "count": counts.get(c.id, 0)} for c in snap.collections]


def _serialize_photo_item(
    rec: PhotoRecord,
    *,
    thumb_url: str,
    orig_url: str,
) -> dict[str, Any]:
    return {
        "id": rec.id,
        "name": rec.name,
        "kind": "uploaded",
        "deletable": True,
        "thumb_url": thumb_url,
        "orig_url": orig_url,
        "width": rec.width,
        "height": rec.height,
        "crop": rec.crop.as_dict(),
        "collections": list(rec.collections),
        "source_kind": rec.source_kind,
        "media_source_path": rec.media_source_path,
    }


def build_wallpaper_thumb_url(
    slug: str,
    source_id: str,
    *,
    display_shape: str = DEFAULT_DISPLAY_SHAPE,
    mode: str = "screensaver",
    sign_resource: Callable[[str], str] | None = None,
    crop_tag: str = "",
) -> str:
    """Build a signed 240x240 thumbnail URL for a wallpaper preset or uploaded photo."""
    if sign_resource is None or not source_id:
        return ""
    norm_slug = normalize_device_slug(slug or "system")
    wp_shape = "square" if display_shape == "square" else "circle"
    sig = sign_resource(f"wallpaper:{source_id}|240|240|{wp_shape}|{mode}")
    v_q = f"&v={crop_tag}" if crop_tag else ""
    return (
        f"/api/latter/wallpaper/{norm_slug}"
        f"?w=240&h=240&shape={wp_shape}&mode={mode}"
        f"&src={quote(source_id, safe='')}&sig={sig}{v_q}"
    )


def rebind_collection_pool_coordinators(hass: HomeAssistant) -> None:
    """Refresh cycle timers on coordinators currently using a collection pool."""
    for coord in iter_coordinators(hass):
        if not coord.is_ble_tag and (
            coord.visuals.wallpaper_mode == "collection"
            or coord.visuals.screensaver_photo_mode == "collection"
        ):
            coord.visuals.bind_wallpaper_cycle_timer()
            coord.visuals.bind_screensaver_cycle_timer()
            coord.invalidate_domains("device_media_urls", persist=True)


def list_wallpaper_catalog(
    hass: HomeAssistant,
    device_slug: str,
    *,
    sign_resource: Callable[[str], str] | None = None,
    display_shape: str = DEFAULT_DISPLAY_SHAPE,
    site_id: str = DEFAULT_SITE_ID,
) -> list[dict[str, Any]]:
    """Return built-in default presets + shared custom photos with signed Studio URLs & metadata."""
    site = get_site_runtime(hass, site_id)
    snap = site.photo_library.snapshot
    slug = normalize_device_slug(device_slug or "system")
    wp_shape = "square" if display_shape == "square" else "circle"
    cacheable, signer_ident = _signer_cache_identity(sign_resource)
    cache_key: tuple[Any, ...] | None = (
        (slug, id(snap), signer_ident, int(time.time() // _SECONDS_PER_DAY), wp_shape)
        if cacheable
        else None
    )
    if cache_key is not None:
        with site.wallpaper_catalog_lock:
            cached = site.wallpaper_catalog_cache.get(cache_key)
            if cached is not None:
                site.wallpaper_catalog_cache.move_to_end(cache_key)
                return _clone_catalog_items(cached)

    items: list[dict[str, Any]] = []
    for preset in BUILTIN_WALLPAPER_PRESETS:
        pid = preset["id"]
        thumb_mode = "wallpaper" if preset["kind"] == "dynamic_preset" else "screensaver"
        items.append(
            {
                "id": pid,
                "name": preset["name"],
                "kind": preset["kind"],
                "deletable": False,
                "thumb_url": build_wallpaper_thumb_url(
                    slug,
                    pid,
                    display_shape=display_shape,
                    mode=thumb_mode,
                    sign_resource=sign_resource,
                ),
                "orig_url": "",
                "width": 720,
                "height": 720,
                "crop": PhotoCrop().as_dict(),
                "collections": list(snap.preset_collections.get(pid, ())),
                "source_kind": preset["kind"],
                "media_source_path": "",
            }
        )

    for pid in snap.photo_order:
        if (rec := snap.photos.get(pid)) is None:
            continue
        items.append(
            _serialize_photo_item(
                rec,
                thumb_url=build_wallpaper_thumb_url(
                    slug,
                    pid,
                    display_shape=display_shape,
                    mode="screensaver",
                    sign_resource=sign_resource,
                    crop_tag=rec.crop.crop_hash(),
                ),
                orig_url=_build_wallpaper_orig_url(
                    slug, pid, sign_resource=sign_resource
                ),
            )
        )
    if cache_key is not None:
        frozen_items = tuple(_clone_catalog_items(items))
        with site.wallpaper_catalog_lock:
            site.wallpaper_catalog_cache[cache_key] = frozen_items
            site.wallpaper_catalog_cache.move_to_end(cache_key)
            while len(site.wallpaper_catalog_cache) > _MAX_CATALOG_CACHE_ENTRIES:
                site.wallpaper_catalog_cache.popitem(last=False)
    return items


def _resolve_collection_pool(
    col: str, snap: PhotoLibrarySnapshot, *, include_dynamic: bool
) -> list[str]:
    if not col:
        return []
    preset_ids = [
        p["id"]
        for p in BUILTIN_WALLPAPER_PRESETS
        if include_dynamic or p["kind"] != "dynamic_preset"
    ]
    virtual_pools: dict[str, list[str]] = {
        VIRTUAL_COLLECTION_ALL: preset_ids + list(snap.photo_order),
        VIRTUAL_COLLECTION_DEFAULTS: preset_ids,
        VIRTUAL_COLLECTION_UPLOADS: list(snap.photo_order),
    }
    if col in virtual_pools:
        return virtual_pools[col]
    if col == VIRTUAL_COLLECTION_UNCATEGORIZED:
        return [
            pid
            for pid in snap.photo_order
            if (rec := snap.photos.get(pid)) is not None and not rec.collections
        ]
    if col in {c.id for c in snap.collections}:
        matched_presets = [
            pid for pid in preset_ids if col in snap.preset_collections.get(pid, ())
        ]
        matched_photos = [
            pid
            for pid in snap.photo_order
            if (rec := snap.photos.get(pid)) is not None and col in rec.collections
        ]
        return matched_presets + matched_photos
    return []


def resolve_photo_pool(
    mode: str,
    single_source: str,
    collection_id: str,
    custom_ids: Sequence[str],
    *,
    include_dynamic: bool,
    hass: HomeAssistant | None = None,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> list[str]:
    """Pure pool resolver for Wallpaper and Screensaver Photo Frame pools."""
    snap = _resolve_snapshot(hass, snapshot)
    clean_mode = str(mode or "off").strip().lower()
    if clean_mode == "off":
        return []

    def _allowed_preset(pid: str) -> bool:
        preset = PRESET_BY_ID.get(pid)
        return preset is not None and (include_dynamic or preset["kind"] != "dynamic_preset")

    if clean_mode == "single":
        sid = str(single_source or "").strip()
        return [sid] if sid and (sid in snap.photos or _allowed_preset(sid)) else []
    if clean_mode == "collection":
        return _resolve_collection_pool(
            str(collection_id or "").strip(), snap, include_dynamic=include_dynamic
        )
    if clean_mode == "custom":
        out: list[str] = []
        seen: set[str] = set()
        for raw_id in custom_ids or ():
            pid = str(raw_id or "").strip()
            if pid and pid not in seen and (pid in snap.photos or _allowed_preset(pid)):
                seen.add(pid)
                out.append(pid)
        return out
    return []


def _serialize_library_item(
    slug: str,
    pid: str,
    snap: PhotoLibrarySnapshot,
    *,
    sign_resource: Callable[[str], str] | None,
    display_shape: str = DEFAULT_DISPLAY_SHAPE,
) -> dict[str, Any] | None:
    preset = PRESET_BY_ID.get(pid)
    if preset is not None:
        thumb_mode = "wallpaper" if preset["kind"] == "dynamic_preset" else "screensaver"
        return {
            "id": pid,
            "name": preset["name"],
            "kind": preset["kind"],
            "deletable": False,
            "thumb_url": build_wallpaper_thumb_url(
                slug,
                pid,
                display_shape=display_shape,
                mode=thumb_mode,
                sign_resource=sign_resource,
            ),
            "orig_url": "",
            "width": 720,
            "height": 720,
            "crop": PhotoCrop().as_dict(),
            "collections": list(snap.preset_collections.get(pid, ())),
            "source_kind": preset["kind"],
            "media_source_path": "",
        }
    rec = snap.photos.get(pid)
    if rec is None:
        return None
    return _serialize_photo_item(
        rec,
        thumb_url=build_wallpaper_thumb_url(
            slug,
            pid,
            display_shape=display_shape,
            mode="screensaver",
            sign_resource=sign_resource,
            crop_tag=rec.crop.crop_hash(),
        ),
        orig_url=_build_wallpaper_orig_url(slug, pid, sign_resource=sign_resource),
    )


def photo_library_counts(
    snapshot: PhotoLibrarySnapshot | None = None,
    *,
    hass: HomeAssistant | None = None,
    exclude_dynamic: bool = False,
) -> dict[str, int]:
    """Return photo counts for virtual and user collections in O(N) without HMAC signing."""
    snap = _resolve_snapshot(hass, snapshot)
    preset_ids = [
        p["id"]
        for p in BUILTIN_WALLPAPER_PRESETS
        if not exclude_dynamic or p["kind"] != "dynamic_preset"
    ]
    upload_count = len(snap.photo_order)
    uncat_count = sum(
        1
        for pid in snap.photo_order
        if (rec := snap.photos.get(pid)) is not None and not rec.collections
    )
    out: dict[str, int] = {
        VIRTUAL_COLLECTION_ALL: len(preset_ids) + upload_count,
        VIRTUAL_COLLECTION_DEFAULTS: len(preset_ids),
        VIRTUAL_COLLECTION_UPLOADS: upload_count,
        VIRTUAL_COLLECTION_UNCATEGORIZED: uncat_count,
    }
    raw_counts = collection_counts(snap)
    for col in snap.collections:
        if exclude_dynamic:
            excluded_in_col = sum(
                1
                for p in BUILTIN_WALLPAPER_PRESETS
                if p["kind"] == "dynamic_preset"
                and col.id in snap.preset_collections.get(p["id"], ())
            )
            out[col.id] = max(0, raw_counts.get(col.id, 0) - excluded_in_col)
        else:
            out[col.id] = raw_counts.get(col.id, 0)
    return out


def _matches_photo_query(
    pid: str, q_low: str, snap: PhotoLibrarySnapshot
) -> bool:
    if not q_low:
        return True
    if q_low in pid.lower():
        return True
    preset = PRESET_BY_ID.get(pid)
    if preset is not None:
        return q_low in str(preset.get("name") or "").lower()
    rec = snap.photos.get(pid)
    if rec is None:
        return False
    return (
        q_low in rec.name.lower()
        or q_low in rec.media_source_path.lower()
    )


def browse_photo_library(
    hass: HomeAssistant,
    device_slug: str = "system",
    *,
    sign_resource: Callable[[str], str] | None = None,
    page: int = 1,
    page_size: int = DEFAULT_PHOTO_LIBRARY_PAGE_SIZE,
    collection: str = VIRTUAL_COLLECTION_ALL,
    query: str = "",
    exclude_dynamic: bool = False,
    ids: Sequence[str] | None = None,
    site_id: str = DEFAULT_SITE_ID,
) -> dict[str, Any]:
    """Return one paginated, filtered slice of the photo library signing ONLY returned items."""
    snap = get_photo_library_snapshot(hass, site_id=site_id)
    slug = normalize_device_slug(device_slug or "system")
    eff_page_size = max(1, min(MAX_PHOTO_LIBRARY_PAGE_SIZE, int(page_size or DEFAULT_PHOTO_LIBRARY_PAGE_SIZE)))
    counts = photo_library_counts(snap, exclude_dynamic=exclude_dynamic)

    if ids is not None:
        allowed_all = set(
            _resolve_collection_pool(
                VIRTUAL_COLLECTION_ALL, snap, include_dynamic=not exclude_dynamic
            )
        )
        candidates: list[str] = []
        seen_ids: set[str] = set()
        for raw_id in ids:
            pid = str(raw_id or "").strip()
            if pid and pid not in seen_ids and pid in allowed_all:
                seen_ids.add(pid)
                candidates.append(pid)
    else:
        col_key = str(collection or VIRTUAL_COLLECTION_ALL).strip() or VIRTUAL_COLLECTION_ALL
        candidates = _resolve_collection_pool(
            col_key, snap, include_dynamic=not exclude_dynamic
        )

    q_low = str(query or "").strip().lower()
    matched = (
        [pid for pid in candidates if _matches_photo_query(pid, q_low, snap)]
        if q_low
        else candidates
    )
    total = len(matched)
    total_pages = max(1, math.ceil(total / eff_page_size))
    eff_page = max(1, min(total_pages, int(page or 1)))
    start = (eff_page - 1) * eff_page_size
    page_ids = matched[start : start + eff_page_size]

    items = [
        serialized
        for pid in page_ids
        if (
            serialized := _serialize_library_item(
                slug,
                pid,
                snap,
                sign_resource=sign_resource,
                display_shape="square",
            )
        )
        is not None
    ]
    return {
        "items": items,
        "total": total,
        "page": eff_page,
        "page_size": eff_page_size,
        "total_pages": total_pages,
        "counts": counts,
        "wallpaper_token": wallpaper_snapshot_token(hass, site_id=site_id),
    }


def build_photo_pool_preview(
    mode: str,
    single_source: str,
    collection_id: str,
    custom_ids: Sequence[str],
    *,
    include_dynamic: bool,
    device_slug: str = "system",
    sign_resource: Callable[[str], str] | None = None,
    preview_limit: int = 5,
    hass: HomeAssistant | None = None,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> dict[str, Any]:
    """Return compact resolved pool summary signing at most `preview_limit` square thumbs."""
    snap = _resolve_snapshot(hass, snapshot)
    clean_mode = str(mode or "off").strip().lower()
    col_key = str(collection_id or "").strip()
    col_name = _VIRTUAL_COLLECTION_LABELS.get(col_key, "")
    if not col_name and col_key:
        col_name = next((c.name for c in snap.collections if c.id == col_key), "")
    pool_ids = resolve_photo_pool(
        clean_mode,
        single_source,
        col_key,
        custom_ids,
        include_dynamic=include_dynamic,
        snapshot=snap,
    )
    slug = normalize_device_slug(device_slug or "system")
    previews: list[dict[str, Any]] = []
    for pid in pool_ids[: max(0, int(preview_limit))]:
        item = _serialize_library_item(
            slug,
            pid,
            snap,
            sign_resource=sign_resource,
            display_shape="square",
        )
        if item is not None:
            previews.append(
                {
                    "id": item["id"],
                    "name": item["name"],
                    "kind": item["kind"],
                    "thumb_url": item["thumb_url"],
                }
            )
    return {
        "mode": clean_mode,
        "collection": col_key,
        "collection_name": col_name,
        "total_count": len(pool_ids),
        "previews": previews,
    }
