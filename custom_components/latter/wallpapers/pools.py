"""Wallpaper & Screensaver Photo Frame catalog builders and rotation pool resolvers."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Sequence
import threading
import time
from typing import Any, Final
from urllib.parse import quote

from homeassistant.core import HomeAssistant

from ..const import DEFAULT_DISPLAY_SHAPE, normalize_device_slug
from ..hub_registry import iter_coordinators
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
from .store import collection_counts, get_photo_library_snapshot

_CATALOG_CACHE_LOCK: Final = threading.Lock()
_MAX_CATALOG_CACHE_ENTRIES: Final = 8
_SECONDS_PER_DAY: Final = 86400
_WALLPAPER_CATALOG_CACHE: OrderedDict[
    tuple[Any, ...], tuple[dict[str, Any], ...]
] = OrderedDict()


def clear_wallpaper_catalog_cache() -> None:
    """Clear the memoized `list_wallpaper_catalog` LRU cache."""
    with _CATALOG_CACHE_LOCK:
        _WALLPAPER_CATALOG_CACHE.clear()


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


def build_single_wallpaper_catalog_item(
    device_slug: str,
    photo_id: str,
    *,
    sign_resource: Callable[[str], str] | None = None,
    display_shape: str = DEFAULT_DISPLAY_SHAPE,
) -> dict[str, Any] | None:
    """Sign and serialize a single uploaded photo catalog entry in O(1) without scanning the library."""
    snap = get_photo_library_snapshot()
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


def ordered_wallpaper_ids(*, include_dynamic: bool = True) -> list[str]:
    """Return all library photo IDs in deterministic display order (defaults, then custom photos)."""
    snap = get_photo_library_snapshot()
    preset_ids = [
        p["id"]
        for p in BUILTIN_WALLPAPER_PRESETS
        if include_dynamic or p["kind"] != "dynamic_preset"
    ]
    return preset_ids + list(snap.photo_order)


def known_wallpaper_ids(*, include_dynamic: bool = True) -> set[str]:
    """Return the set of valid photo IDs (defaults + custom photos)."""
    return set(ordered_wallpaper_ids(include_dynamic=include_dynamic))


def known_collection_ids(snapshot: PhotoLibrarySnapshot | None = None) -> set[str]:
    """Return valid user collection IDs (`col_*`)."""
    snap = snapshot if snapshot is not None else get_photo_library_snapshot()
    return {c.id for c in snap.collections}


def list_photo_collections(
    snapshot: PhotoLibrarySnapshot | None = None,
) -> list[dict[str, Any]]:
    """Return all user photo collections with live item counts."""
    snap = snapshot if snapshot is not None else get_photo_library_snapshot()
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
            coord.wallpaper_mode == "collection"
            or coord.screensaver_photo_mode == "collection"
        ):
            coord.bind_wallpaper_cycle_timer()
            coord.bind_screensaver_cycle_timer()
            coord.async_notify_listeners()


def list_wallpaper_catalog(
    device_slug: str,
    *,
    sign_resource: Callable[[str], str] | None = None,
    display_shape: str = DEFAULT_DISPLAY_SHAPE,
) -> list[dict[str, Any]]:
    """Return built-in default presets + shared custom photos with signed Studio URLs & metadata."""
    snap = get_photo_library_snapshot()
    slug = normalize_device_slug(device_slug or "system")
    wp_shape = "square" if display_shape == "square" else "circle"
    cacheable, signer_ident = _signer_cache_identity(sign_resource)
    cache_key: tuple[Any, ...] | None = (
        (slug, id(snap), signer_ident, int(time.time() // _SECONDS_PER_DAY), wp_shape)
        if cacheable
        else None
    )
    if cache_key is not None:
        with _CATALOG_CACHE_LOCK:
            cached = _WALLPAPER_CATALOG_CACHE.get(cache_key)
            if cached is not None:
                _WALLPAPER_CATALOG_CACHE.move_to_end(cache_key)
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
        with _CATALOG_CACHE_LOCK:
            _WALLPAPER_CATALOG_CACHE[cache_key] = frozen_items
            _WALLPAPER_CATALOG_CACHE.move_to_end(cache_key)
            while len(_WALLPAPER_CATALOG_CACHE) > _MAX_CATALOG_CACHE_ENTRIES:
                _WALLPAPER_CATALOG_CACHE.popitem(last=False)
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
    snapshot: PhotoLibrarySnapshot | None = None,
) -> list[str]:
    """Pure pool resolver for Wallpaper and Screensaver Photo Frame pools."""
    snap = snapshot if snapshot is not None else get_photo_library_snapshot()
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
