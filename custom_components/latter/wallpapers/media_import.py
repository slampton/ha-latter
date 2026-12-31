"""Symlink-confined Home Assistant `/media` folder browser and lock-free batch importer."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import contextlib
from datetime import UTC, datetime
from functools import partial
import hashlib
import os
from pathlib import Path
import secrets
import stat
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from ..const import DEFAULT_SITE_ID
from ..media_cache import MediaBudgetManager
from ..site_runtime import PhotoLibraryRuntime, get_site_runtime
from .models import (
    IMAGE_SUFFIXES,
    MAX_COLLECTION_NAME_LEN,
    MAX_COLLECTIONS,
    MAX_LIBRARY_PHOTOS,
    MAX_MEDIA_IMPORT_BATCH,
    MAX_WALLPAPER_UPLOAD_BYTES,
    PhotoCollectionRecord,
    PhotoCrop,
    PhotoLibrarySnapshot,
    PhotoRecord,
    clean_display_name,
    get_wallpaper_root,
    humanize_filename_stem,
)
from .store import (
    commit_snapshot_locked,
    encode_original_jpeg,
    ensure_loaded_locked,
    get_photo_library_snapshot,
    mint_unique_photo_id,
    originals_dir,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

type _StagedOriginal = tuple[Path, int, int]
type _PreparedItem = tuple[str, str, Path, str, _StagedOriginal | None]


def _normalize_media_relpath(relpath: str) -> str | None:
    raw = str(relpath or "").replace("\\", "/").strip()
    if not raw or raw == ".":
        return ""
    if "\x00" in raw or raw.startswith("/"):
        return None
    parts: list[str] = []
    for seg in raw.split("/"):
        if not seg or seg == ".":
            continue
        if seg == ".." or seg.startswith("."):
            return None
        parts.append(seg)
    return "/".join(parts)


def resolve_media_path(
    media_dirs: Mapping[str, str] | None, root: str, relpath: str = ""
) -> Path | None:
    """Resolve `(root, relpath)` strictly inside `media_dirs[root]` with symlink-escape rejection."""
    raw_root_dir = (
        media_dirs.get(str(root or "").strip())
        if isinstance(media_dirs, Mapping) and media_dirs
        else None
    )
    norm_rel = _normalize_media_relpath(relpath) if raw_root_dir else None
    if not raw_root_dir or norm_rel is None:
        return None
    try:
        root_dir = Path(raw_root_dir).resolve(strict=True)
        target = (root_dir / norm_rel) if norm_rel else root_dir
        resolved = target.resolve(strict=True)
    except OSError:
        return None
    return resolved if root_dir.is_dir() and resolved.is_relative_to(root_dir) else None


def _discover_valid_media_roots(
    raw_dirs: Mapping[str, str],
) -> tuple[list[dict[str, str]], dict[str, Path]]:
    roots: list[dict[str, str]] = []
    valid_dirs: dict[str, Path] = {}
    for key in sorted(raw_dirs.keys(), key=lambda k: (k != "local", k.lower())):
        try:
            rpath = Path(raw_dirs[key]).resolve(strict=True)
        except OSError:
            continue
        if rpath.is_dir():
            valid_dirs[key] = rpath
            roots.append({"id": str(key), "name": str(key).replace("_", " ").title()})
    return roots, valid_dirs


def _classify_symlink_entry(
    entry: os.DirEntry[str], root_dir: Path
) -> tuple[bool, int] | None:
    """Resolve and confine a symlinked directory entry strictly inside `root_dir`."""
    resolved = Path(entry.path).resolve(strict=True)
    if not resolved.is_relative_to(root_dir):
        return None
    st = entry.stat(follow_symlinks=True)
    if stat.S_ISDIR(st.st_mode):
        return True, 0
    if (
        stat.S_ISREG(st.st_mode)
        and os.path.splitext(entry.name)[1].lower() in IMAGE_SUFFIXES
        and resolved.suffix.lower() in IMAGE_SUFFIXES
        and st.st_size > 0
    ):
        return False, st.st_size
    return None


def _classify_media_scandir_entry(
    entry: os.DirEntry[str], root_dir: Path
) -> tuple[bool, int] | None:
    """Classify one `os.scandir` entry with symlink confinement and minimal `stat()` calls."""
    try:
        if entry.is_symlink():
            return _classify_symlink_entry(entry, root_dir)
        if entry.is_dir(follow_symlinks=False):
            return True, 0
        if os.path.splitext(entry.name)[1].lower() not in IMAGE_SUFFIXES:
            return None
        if not entry.is_file(follow_symlinks=False):
            return None
        size_bytes = entry.stat(follow_symlinks=False).st_size
        return (False, size_bytes) if size_bytes > 0 else None
    except OSError:
        return None


def _scan_media_directory_entries(
    target_dir: Path,
    root_dir: Path,
    selected_root: str,
    norm_sub: str,
    imported_paths: set[str],
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    folders: list[dict[str, str]] = []
    images: list[dict[str, Any]] = []
    with os.scandir(target_dir) as scan_it:
        for entry in scan_it:
            if entry.name.startswith("."):
                continue
            classified = _classify_media_scandir_entry(entry, root_dir)
            if classified is None:
                continue
            is_dir, size_bytes = classified
            rel_posix = f"{norm_sub}/{entry.name}" if norm_sub else entry.name
            if is_dir:
                folders.append({"name": entry.name, "subpath": rel_posix})
            else:
                images.append(
                    {
                        "name": entry.name,
                        "relpath": rel_posix,
                        "too_large": size_bytes > MAX_WALLPAPER_UPLOAD_BYTES,
                        "already_imported": f"{selected_root}/{rel_posix}" in imported_paths,
                    }
                )
    folders.sort(key=lambda item: item["name"].lower())
    images.sort(key=lambda item: str(item["name"]).lower())
    return folders, images


def list_media_folder_sync(
    media_dirs: Mapping[str, str] | None,
    root: str = "",
    subpath: str = "",
    *,
    hass: HomeAssistant | None = None,
    snapshot: PhotoLibrarySnapshot | None = None,
) -> dict[str, Any]:
    """List subfolders and supported image files strictly confined inside `hass.config.media_dirs`."""
    raw_dirs = media_dirs if isinstance(media_dirs, Mapping) else {}
    roots, valid_dirs = _discover_valid_media_roots(raw_dirs)
    if not valid_dirs:
        return {
            "roots": [],
            "root": "",
            "subpath": "",
            "parent_subpath": None,
            "folders": [],
            "images": [],
        }

    selected_root = str(root or "").strip() or ("local" if "local" in valid_dirs else roots[0]["id"])
    if selected_root not in valid_dirs:
        raise ValueError(f"Unknown media folder root '{selected_root}'")

    norm_sub = _normalize_media_relpath(subpath)
    if norm_sub is None:
        raise ValueError("Invalid media folder subpath")

    target_dir = resolve_media_path(raw_dirs, selected_root, norm_sub)
    if target_dir is None or not target_dir.is_dir():
        raise ValueError("Media folder does not exist or is outside allowed media directory")

    snap = (
        snapshot
        if snapshot is not None
        else (get_photo_library_snapshot(hass) if hass is not None else PhotoLibrarySnapshot())
    )
    imported_paths = {rec.media_source_path for rec in snap.photos.values() if rec.media_source_path}
    folders, images = _scan_media_directory_entries(
        target_dir, valid_dirs[selected_root], selected_root, norm_sub, imported_paths
    )
    parent_subpath: str | None = (
        (norm_sub.rsplit("/", 1)[0] if "/" in norm_sub else "") if norm_sub else None
    )
    return {
        "roots": roots,
        "root": selected_root,
        "subpath": norm_sub,
        "parent_subpath": parent_subpath,
        "folders": folders,
        "images": images,
    }


def _validate_media_import_source(
    media_dirs: Mapping[str, str], root_key: str, relpath: str
) -> tuple[tuple[str, Path, bytes] | None, str | None]:
    norm_rel = _normalize_media_relpath(relpath)
    resolved = resolve_media_path(media_dirs, root_key, norm_rel) if norm_rel else None
    if not norm_rel or resolved is None or not resolved.is_file():
        return None, "Invalid media path" if not norm_rel else "File not found or outside media root"
    if resolved.suffix.lower() not in IMAGE_SUFFIXES:
        return None, "Unsupported image format"
    try:
        size_bytes = resolved.stat().st_size
        if size_bytes <= 0 or size_bytes > MAX_WALLPAPER_UPLOAD_BYTES:
            return None, "Empty file" if size_bytes <= 0 else "File exceeds 15 MB limit"
        return (norm_rel, resolved, resolved.read_bytes()), None
    except OSError as err:
        return None, str(err)


def _cleanup_staged_paths(paths: Iterable[Path]) -> None:
    """Best-effort unlink of unused staged import files."""
    for path in paths:
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)


def _stage_encoded_original(orig_dir: Path, jpeg_bytes: bytes) -> Path:
    """Atomically write an encoded original JPEG to a hidden staged file inside `orig_dir`."""
    tmp_path = orig_dir / f".import_{secrets.token_hex(8)}.tmp"
    staged_path = orig_dir / f".staged_{secrets.token_hex(8)}.jpg"
    try:
        tmp_path.write_bytes(jpeg_bytes)
        os.replace(tmp_path, staged_path)
    except Exception:
        with contextlib.suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise
    return staged_path


def _prepare_single_media_item(
    media_dirs: Mapping[str, str],
    root_key: str,
    relpath: str,
    orig_dir: Path,
    dedup_state: tuple[bool, set[str], set[str]],
    *,
    budget: MediaBudgetManager | None = None,
) -> tuple[_PreparedItem | None, str | None]:
    deduplicate, initial_shas, batch_seen_sha = dedup_state
    validated, err_msg = _validate_media_import_source(media_dirs, root_key, relpath)
    if validated is None:
        return None, err_msg
    norm_rel, resolved, raw_bytes = validated
    content_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    if deduplicate and (content_sha256 in initial_shas or content_sha256 in batch_seen_sha):
        return (relpath, norm_rel, resolved, content_sha256, None), None

    try:
        jpeg_bytes, width, height = encode_original_jpeg(raw_bytes, budget=budget)
        staged_path = _stage_encoded_original(orig_dir, jpeg_bytes)
    except Exception as err:  # noqa: BLE001
        return None, f"Invalid image: {err}"
    if deduplicate:
        batch_seen_sha.add(content_sha256)
    return (relpath, norm_rel, resolved, content_sha256, (staged_path, width, height)), None


def _tag_existing_duplicate_photo(
    new_photos: dict[str, PhotoRecord], existing_pid: str, cid: str
) -> bool:
    ex_rec = new_photos[existing_pid]
    if not cid or cid in ex_rec.collections:
        return False
    new_photos[existing_pid] = PhotoRecord(
        id=ex_rec.id,
        filename=ex_rec.filename,
        name=ex_rec.name,
        width=ex_rec.width,
        height=ex_rec.height,
        crop=ex_rec.crop,
        collections=(*ex_rec.collections, cid),
        content_sha256=ex_rec.content_sha256,
        source_kind=ex_rec.source_kind,
        media_source_path=ex_rec.media_source_path,
        added_at=ex_rec.added_at,
    )
    return True


def _promote_staged_original(
    orig_dir: Path,
    staged: _StagedOriginal,
    out_name: str,
    staged_to_clean: set[Path],
) -> tuple[int, int]:
    """Promote a pre-staged original atomically to `orig_dir / out_name` under `LIBRARY_LOCK`."""
    staged_path, width, height = staged
    os.replace(staged_path, orig_dir / out_name)
    staged_to_clean.discard(staged_path)
    return width, height


def _stage_late_item_outside_lock(
    orig_dir: Path,
    item: _PreparedItem,
    *,
    budget: MediaBudgetManager | None = None,
) -> tuple[_PreparedItem | None, dict[str, str] | None]:
    """Encode and stage an item outside `PhotoLibraryRuntime.lock` when a raced duplicate vanished."""
    relpath, norm_rel, resolved, content_sha256, _opt_staged = item
    try:
        size_bytes = resolved.stat().st_size
        if size_bytes <= 0:
            return None, {"path": relpath, "error": "Empty media file"}
        if size_bytes > MAX_WALLPAPER_UPLOAD_BYTES:
            return None, {
                "path": relpath,
                "error": "Media file exceeds 15 MB limit",
            }
        jpeg_bytes, width, height = encode_original_jpeg(
            resolved.read_bytes(), budget=budget
        )
        staged_path = _stage_encoded_original(orig_dir, jpeg_bytes)
    except Exception as err:  # noqa: BLE001
        return None, {"path": relpath, "error": f"Invalid image: {err}"}
    return (relpath, norm_rel, resolved, content_sha256, (staged_path, width, height)), None


def _photo_record_response(rec: PhotoRecord) -> dict[str, Any]:
    return {
        "id": rec.id,
        "filename": rec.filename,
        "name": rec.name,
        "kind": "uploaded",
        "width": rec.width,
        "height": rec.height,
        "crop": rec.crop.as_dict(),
        "collections": list(rec.collections),
        "source_kind": rec.source_kind,
        "media_source_path": rec.media_source_path,
        "added_at": rec.added_at,
    }


def _validate_new_collection_name(snap: PhotoLibrarySnapshot, raw_name: str) -> str:
    clean_name = clean_display_name(raw_name, "", MAX_COLLECTION_NAME_LEN)
    if not clean_name:
        raise ValueError("Collection name is required")
    if len(snap.collections) >= MAX_COLLECTIONS:
        raise ValueError(f"At most {MAX_COLLECTIONS} collections are supported")
    if any(c.name.lower() == clean_name.lower() for c in snap.collections):
        raise ValueError(f"A collection named '{clean_name}' already exists")
    return clean_name


def _mint_pending_collection(snap: PhotoLibrarySnapshot, raw_name: str) -> PhotoCollectionRecord:
    clean_name = _validate_new_collection_name(snap, raw_name)
    existing_ids = {c.id for c in snap.collections}
    col_id = f"col_{secrets.token_hex(4)}"
    while col_id in existing_ids:
        col_id = f"col_{secrets.token_hex(4)}"
    return PhotoCollectionRecord(id=col_id, name=clean_name)


def _commit_media_pass_locked(
    runtime: PhotoLibraryRuntime,
    wp_root: Path,
    orig_dir: Path,
    root_key: str,
    cid: str,
    pending_col_name: str,
    deduplicate: bool,
    pending_items: list[_PreparedItem],
    staged_to_clean: set[Path],
    totals: list[int],
    commit_failures: list[dict[str, str]],
    created_photos: list[dict[str, Any]],
) -> tuple[list[_PreparedItem], str]:
    """Commit one pass of prepared media items under `runtime.lock`; return `(retry, created_cid)`."""
    snap = ensure_loaded_locked(runtime, wp_root)
    if cid and cid not in {c.id for c in snap.collections}:
        raise ValueError(f"Unknown collection '{cid}'")
    pending_col = (
        _mint_pending_collection(snap, pending_col_name)
        if (not cid and pending_col_name)
        else None
    )
    eff_cid = cid or (pending_col.id if pending_col is not None else "")
    new_photos = dict(snap.photos)
    new_order = list(snap.photo_order)
    sha_to_pid = {
        rec.content_sha256: pid
        for pid, rec in new_photos.items()
        if rec.content_sha256
    }
    unstaged_retry: list[_PreparedItem] = []
    mutated = False

    for item in pending_items:
        relpath, norm_rel, resolved, content_sha256, opt_staged = item
        existing_pid = sha_to_pid.get(content_sha256) if deduplicate else None
        if existing_pid is not None and existing_pid in new_photos:
            totals[1] += 1
            if _tag_existing_duplicate_photo(new_photos, existing_pid, eff_cid):
                totals[2] += 1
                mutated = True
            continue
        if opt_staged is None:
            unstaged_retry.append(item)
            continue
        if len(new_photos) >= MAX_LIBRARY_PHOTOS:
            commit_failures.append(
                {
                    "path": relpath,
                    "error": f"Photo library is full (maximum {MAX_LIBRARY_PHOTOS} photos)",
                }
            )
            continue

        photo_id, out_name = mint_unique_photo_id(resolved.stem, new_photos)
        try:
            width, height = _promote_staged_original(
                orig_dir, opt_staged, out_name, staged_to_clean
            )
        except Exception as err:  # noqa: BLE001
            commit_failures.append({"path": relpath, "error": f"Invalid image: {err}"})
            continue

        rec = PhotoRecord(
            id=photo_id,
            filename=out_name,
            name=humanize_filename_stem(resolved.name),
            width=width,
            height=height,
            crop=PhotoCrop(),
            collections=(eff_cid,) if eff_cid else (),
            content_sha256=content_sha256,
            source_kind="media_import",
            media_source_path=f"{root_key}/{norm_rel}",
            added_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        new_photos[photo_id] = rec
        new_order.append(photo_id)
        sha_to_pid[content_sha256] = photo_id
        totals[0] += 1
        mutated = True
        created_photos.append(_photo_record_response(rec))

    created_cid = ""
    if mutated:
        next_collections = (
            (*snap.collections, pending_col)
            if pending_col is not None
            else snap.collections
        )
        commit_snapshot_locked(
            runtime,
            wp_root,
            PhotoLibrarySnapshot(
                next_collections,
                MappingProxyType(new_photos),
                tuple(new_order),
                snap.preset_collections,
            ),
        )
        if pending_col is not None:
            created_cid = pending_col.id
    return unstaged_retry, created_cid


def _commit_prepared_media_batch(
    runtime: PhotoLibraryRuntime,
    wp_root: Path,
    root_key: str,
    cid: str,
    deduplicate: bool,
    prepared_items: list[_PreparedItem],
    *,
    new_collection_name: str = "",
    created_collection_id_out: list[str] | None = None,
    budget: MediaBudgetManager | None = None,
) -> tuple[int, int, int, list[dict[str, str]], list[dict[str, Any]]]:
    orig_dir = originals_dir(wp_root)
    totals = [0, 0, 0]
    commit_failures: list[dict[str, str]] = []
    created_photos: list[dict[str, Any]] = []
    pending_items = list(prepared_items)
    staged_to_clean: set[Path] = {
        opt_staged[0] for *_rest, opt_staged in pending_items if opt_staged is not None
    }
    pending_col_name = new_collection_name if not cid else ""

    try:
        for _pass in range(2):
            with runtime.lock:
                unstaged_retry, created_cid = _commit_media_pass_locked(
                    runtime,
                    wp_root,
                    orig_dir,
                    root_key,
                    cid,
                    pending_col_name,
                    deduplicate,
                    pending_items,
                    staged_to_clean,
                    totals,
                    commit_failures,
                    created_photos,
                )
            if created_cid:
                cid = created_cid
                pending_col_name = ""
                if created_collection_id_out is not None:
                    created_collection_id_out.append(cid)
            if not unstaged_retry:
                break
            pending_items = []
            for retry_item in unstaged_retry:
                staged_item, stage_err = _stage_late_item_outside_lock(
                    orig_dir, retry_item, budget=budget
                )
                if stage_err is not None:
                    commit_failures.append(stage_err)
                elif staged_item is not None:
                    pending_items.append(staged_item)
                    if staged_item[4] is not None:
                        staged_to_clean.add(staged_item[4][0])
            if not pending_items:
                break
    finally:
        _cleanup_staged_paths(staged_to_clean)
    return totals[0], totals[1], totals[2], commit_failures, created_photos


def _init_media_import_batch_sync(
    hass: HomeAssistant,
    media_dirs: Mapping[str, str] | None,
    root: str,
    paths: Sequence[str],
    collection_id: str | None,
    new_collection_name: str | None,
    site_id: str = DEFAULT_SITE_ID,
) -> tuple[str, list[str], Path, Path, str, str, set[str]]:
    """Validate batch inputs, ensure `originals/` exists, and snapshot existing content hashes."""
    root_key = str(root or "").strip()
    if not isinstance(media_dirs, Mapping) or root_key not in media_dirs:
        raise ValueError(f"Unknown media folder root '{root_key}'")
    path_list = [str(p or "").strip() for p in (paths or ()) if str(p or "").strip()]
    if len(path_list) > MAX_MEDIA_IMPORT_BATCH:
        raise ValueError(
            f"Cannot import more than {MAX_MEDIA_IMPORT_BATCH} photos in one batch"
        )
    wp_root = get_wallpaper_root(hass)
    orig_dir = originals_dir(wp_root)
    cid = str(collection_id or "").strip()
    new_col_raw = str(new_collection_name or "").strip()
    if not path_list:
        return root_key, path_list, wp_root, orig_dir, cid, new_col_raw, set()
    orig_dir.mkdir(parents=True, exist_ok=True)
    runtime = get_site_runtime(hass, site_id).photo_library
    with runtime.lock:
        initial_snap = ensure_loaded_locked(runtime, wp_root)
        if cid and cid not in {c.id for c in initial_snap.collections}:
            raise ValueError(f"Unknown collection '{cid}'")
        if not cid and new_col_raw:
            _validate_new_collection_name(initial_snap, new_col_raw)
        initial_shas = {
            rec.content_sha256
            for rec in initial_snap.photos.values()
            if rec.content_sha256
        }
    return root_key, path_list, wp_root, orig_dir, cid, new_col_raw, initial_shas


def _build_media_import_response(
    imported: int,
    skipped: int,
    tagged_duplicates: int,
    failed: list[dict[str, str]],
    created_photos: list[dict[str, Any]],
    *,
    cid: str,
    new_col_raw: str,
    created_col_ids: list[str],
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "imported": imported,
        "skipped": skipped,
        "tagged_duplicates": tagged_duplicates,
        "failed": failed,
        "photos": created_photos,
    }
    if new_col_raw or created_col_ids:
        out["collection_id"] = created_col_ids[0] if created_col_ids else cid
    return out


async def async_import_media_photos(
    hass: HomeAssistant,
    media_dirs: Mapping[str, str] | None,
    root: str,
    paths: Sequence[str],
    collection_id: str | None = None,
    deduplicate: bool = True,
    *,
    new_collection_name: str | None = None,
    media_budget: MediaBudgetManager | None = None,
    site_id: str = DEFAULT_SITE_ID,
) -> dict[str, Any]:
    """Batch-import images from HA `/media`, acquiring/releasing the Site's image budget per photo."""
    site = get_site_runtime(hass, site_id)
    eff_budget = media_budget if media_budget is not None else site.media_budget
    root_key, path_list, wp_root, orig_dir, cid, new_col_raw, initial_shas = (
        await hass.async_add_executor_job(
            _init_media_import_batch_sync,
            hass,
            media_dirs,
            root,
            paths,
            collection_id,
            new_collection_name,
            site_id,
        )
    )
    if not path_list or not isinstance(media_dirs, Mapping):
        return {"imported": 0, "skipped": 0, "tagged_duplicates": 0, "failed": [], "photos": []}

    failed: list[dict[str, str]] = []
    prepared_items: list[_PreparedItem] = []
    batch_seen_sha: set[str] = set()
    try:
        for relpath in path_list:
            async with eff_budget.acquire_async("image"):
                item, err_msg = await hass.async_add_executor_job(
                    partial(
                        _prepare_single_media_item,
                        media_dirs,
                        root_key,
                        relpath,
                        orig_dir,
                        (deduplicate, initial_shas, batch_seen_sha),
                        budget=eff_budget,
                    )
                )
            if err_msg is not None:
                failed.append({"path": relpath, "error": err_msg})
            elif item is not None:
                prepared_items.append(item)
    except BaseException:
        staged = [
            opt_staged[0]
            for *_rest, opt_staged in prepared_items
            if opt_staged is not None
        ]
        if staged:
            await hass.async_add_executor_job(_cleanup_staged_paths, staged)
        raise

    if not prepared_items:
        return _build_media_import_response(
            0, 0, 0, failed, [], cid=cid, new_col_raw=new_col_raw, created_col_ids=[]
        )

    created_col_ids: list[str] = []
    imported, skipped, tagged_duplicates, commit_failures, created_photos = (
        await hass.async_add_executor_job(
            lambda: _commit_prepared_media_batch(
                site.photo_library,
                wp_root,
                root_key,
                cid,
                deduplicate,
                prepared_items,
                new_collection_name=new_col_raw if not cid else "",
                created_collection_id_out=created_col_ids,
                budget=eff_budget,
            )
        )
    )
    failed.extend(commit_failures)
    return _build_media_import_response(
        imported,
        skipped,
        tagged_duplicates,
        failed,
        created_photos,
        cid=cid,
        new_col_raw=new_col_raw,
        created_col_ids=created_col_ids,
    )


def import_media_photos_sync(
    hass: HomeAssistant,
    media_dirs: Mapping[str, str] | None,
    root: str,
    paths: Sequence[str],
    collection_id: str | None = None,
    deduplicate: bool = True,
    *,
    new_collection_name: str | None = None,
    site_id: str = DEFAULT_SITE_ID,
) -> dict[str, Any]:
    """Batch-import images from HA `/media` into the Photo Library with lock-free staged disk writes."""
    site = get_site_runtime(hass, site_id)
    root_key, path_list, wp_root, orig_dir, cid, new_col_raw, initial_shas = (
        _init_media_import_batch_sync(
            hass,
            media_dirs,
            root,
            paths,
            collection_id,
            new_collection_name,
            site_id,
        )
    )
    if not path_list or not isinstance(media_dirs, Mapping):
        return {"imported": 0, "skipped": 0, "tagged_duplicates": 0, "failed": [], "photos": []}

    failed: list[dict[str, str]] = []
    prepared_items: list[_PreparedItem] = []
    batch_seen_sha: set[str] = set()
    try:
        for relpath in path_list:
            item, err_msg = _prepare_single_media_item(
                media_dirs,
                root_key,
                relpath,
                orig_dir,
                (deduplicate, initial_shas, batch_seen_sha),
                budget=site.media_budget,
            )
            if err_msg is not None:
                failed.append({"path": relpath, "error": err_msg})
            elif item is not None:
                prepared_items.append(item)
    except BaseException:
        _cleanup_staged_paths(
            opt_staged[0] for *_rest, opt_staged in prepared_items if opt_staged is not None
        )
        raise

    if not prepared_items:
        return _build_media_import_response(
            0, 0, 0, failed, [], cid=cid, new_col_raw=new_col_raw, created_col_ids=[]
        )

    created_col_ids: list[str] = []
    imported, skipped, tagged_duplicates, commit_failures, created_photos = (
        _commit_prepared_media_batch(
            site.photo_library,
            wp_root,
            root_key,
            cid,
            deduplicate,
            prepared_items,
            new_collection_name=new_col_raw if not cid else "",
            created_collection_id_out=created_col_ids,
            budget=site.media_budget,
        )
    )
    failed.extend(commit_failures)
    return _build_media_import_response(
        imported,
        skipped,
        tagged_duplicates,
        failed,
        created_photos,
        cid=cid,
        new_col_raw=new_col_raw,
        created_col_ids=created_col_ids,
    )
