"""Tests for Shared Photo Library, Collections, Non-Destructive Crop, HA /media Import, & Pool Resolver."""

from __future__ import annotations

import asyncio
import io
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
from typing import Any
import unittest

from PIL import Image
import pytest

from custom_components.latter.const import (
    CONF_DEVICE_GROUPS,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    STUDIO_REV,
)
from custom_components.latter.http import signing as resource_signing, wallpaper_views
from custom_components.latter.http.wallpaper_views import LatterWallpaperProxyView
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    is_media_position_only_tick,
)
from custom_components.latter.media_cache import (
    ImageCacheStore,
    exif_transpose_if_needed,
    flatten_image_to_rgb,
)
from custom_components.latter.site_runtime import clear_site_http_caches
from custom_components.latter.wallpapers import (
    media_import as _wp_import,
    models as _wp_models,
    pools as _wp_pools,
    store as _wp_store,
)
from custom_components.latter.wallpapers.media_import import async_import_media_photos
from custom_components.latter.wallpapers.models import get_wallpaper_root
from custom_components.latter.wallpapers.store import (
    async_refresh_wallpaper_cache,
    create_collection,
    delete_photo,
    get_photo_library_snapshot,
    originals_dir,
    update_photo_metadata,
)
from tests.helpers import (
    RealWsCapture,
    call_ws,
    make_jpeg_bytes,
    make_mock_request,
    make_png_bytes,
    save_test_photo_bytes,
)

wp = SimpleNamespace(
    **(
        vars(_wp_models)
        | vars(_wp_store)
        | vars(_wp_import)
        | vars(_wp_pools)
        | {
            "_load_photo_library_sync": vars(_wp_store).get(
                "_load_photo_library_sync"
            )
            or vars(_wp_store).get("load_photo_library_sync")
        }
    )
)

REPO_ROOT = Path(__file__).resolve().parent.parent
LATTER_DIR = REPO_ROOT / "custom_components" / "latter"


def _make_jpeg(w: int = 120, h: int = 80, color: tuple[int, int, int] = (220, 140, 60)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, format="JPEG", quality=92, progressive=False)
    return buf.getvalue()


def _make_storage_ctx(config_dir: str) -> SimpleNamespace:
    async def _async_exec(fn: Any, *a: Any) -> Any:
        return fn(*a)

    return SimpleNamespace(
        config=SimpleNamespace(config_dir=config_dir),
        data={},
        async_add_executor_job=_async_exec,
    )


def _save_photo_bytes(
    ctx: Any,
    filename: str,
    raw_bytes: bytes,
    **kwargs: Any,
) -> dict[str, Any]:
    suffix = Path(filename).suffix or ".jpg"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / f"upload{suffix}"
        tmp_path.write_bytes(raw_bytes)
        return wp.save_uploaded_photo_file(ctx, filename, tmp_path, **kwargs)


class TestPhotoLibraryAndCrop(unittest.TestCase):
    """Photo Library storage, references, non-destructive crop math, collections, pools, and /media import."""

    def test_private_root(self) -> None:
        cfg = Path("/config")
        self.assertEqual(wp.private_root(cfg), cfg / ".storage" / "latter" / "wallpapers")
        self.assertNotIn("www", wp.private_root(cfg).parts)

    def test_photo_references_round_trip_and_reject_traversal(self) -> None:
        src = wp.make_photo_source("sunset_1a2b3c")
        self.assertEqual(src, "photo:sunset_1a2b3c")
        self.assertEqual(wp.parse_photo_source(src), "sunset_1a2b3c")
        for bad in (
            "photo:../x",
            "photo:a/b",
            "photo:Sunset_1234",
            "photo:ab",
            "upload:kitchen/a.jpg",
            "preset:forest_mountains",
            "",
        ):
            self.assertIsNone(wp.parse_photo_source(bad), bad)
        with self.assertRaises(ValueError):
            wp.make_photo_source("../escape")

    def test_resolve_and_read_stay_inside_originals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "wallpapers"
            (root / "originals").mkdir(parents=True)
            (root / "originals" / "beach_1a2b.jpg").write_bytes(b"jpeg")
            self.assertEqual(wp.read_photo_bytes(root, "photo:beach_1a2b"), b"jpeg")
            self.assertIsNone(wp.read_photo_bytes(root, "photo:missing_1234"))
            self.assertIsNone(wp.read_photo_bytes(root, "photo:../../etc"))
            path = wp.resolve_photo_path(root, "photo:beach_1a2b")
            self.assertIsNotNone(path)
            assert path is not None
            self.assertTrue(path.is_relative_to((root / "originals").resolve()))

    def test_signed_view_resource_binds_source_and_mode(self) -> None:
        """The wallpaper view verifies wallpaper:<src>|w|h|shape|mode; signatures never transfer across modes or sources."""
        secret, now = b"k" * 32, 1_800_000_000
        exp = resource_signing.day_bucketed_expiry(now, resource_signing.PAYLOAD_TTL_DAYS)
        src = "photo:beach_1a2b3c"
        sig = resource_signing.sign(secret, "sub_kitchen", f"wallpaper:{src}|466|466|circle|wallpaper", exp)
        self.assertTrue(
            resource_signing.verify(secret, "sub_kitchen", f"wallpaper:{src}|466|466|circle|wallpaper", sig, now)
        )
        self.assertFalse(
            resource_signing.verify(secret, "sub_kitchen", f"wallpaper:{src}|466|466|circle|screensaver", sig, now)
        )
        self.assertFalse(
            resource_signing.verify(secret, "sub_kitchen", f"wallpaper:{src}|466|466|circle|original", sig, now)
        )
        self.assertFalse(
            resource_signing.verify(secret, "sub_office", f"wallpaper:{src}|466|466|circle|wallpaper", sig, now)
        )
        self.assertFalse(
            resource_signing.verify(secret, "sub_kitchen", f"wallpaper:{src}|466|466|circle|wallpaper", sig, exp + 1)
        )

    def test_builtin_presets_include_day_night_sky_and_6_jpegs(self) -> None:
        """7 built-in defaults: Day & Night Sky (dynamic_preset) + 6 bundled 720x720 baseline JPEGs."""
        presets = wp.BUILTIN_WALLPAPER_PRESETS
        self.assertEqual(len(presets), 7)
        self.assertEqual(presets[0]["id"], wp.DAY_NIGHT_SKY_PRESET_ID)
        self.assertEqual(presets[0]["name"], "Day & Night Sky")
        self.assertEqual(presets[0]["kind"], "dynamic_preset")

        wp_dir = LATTER_DIR / "wallpapers"
        photo_presets = [p for p in presets if p["kind"] == "preset"]
        self.assertEqual(len(photo_presets), 6)
        for p in photo_presets:
            jpg_path = wp_dir / p["file"]
            self.assertTrue(jpg_path.is_file(), f"Missing bundled wallpaper {jpg_path}")
            raw = jpg_path.read_bytes()
            self.assertTrue(raw.startswith(b"\xff\xd8\xff"), p["file"])
            self.assertTrue(raw.endswith(b"\xff\xd9"), p["file"])
            with Image.open(io.BytesIO(raw)) as img:
                self.assertEqual(img.size, (720, 720), p["file"])

        # Day & Night Sky preview generator produces distinct day/night/split images
        split_img = wp.render_day_night_sky_preview_image(240, 240, mode="split")
        day_img = wp.render_day_night_sky_preview_image(240, 240, mode="live", is_night=False)
        night_img = wp.render_day_night_sky_preview_image(240, 240, mode="live", is_night=True)
        self.assertEqual(split_img.size, (240, 240))
        self.assertGreater(day_img.getpixel((120, 120))[2], night_img.getpixel((120, 120))[2])

    def test_crop_and_fit_image_zero_black_bars_all_orientations(self) -> None:
        """Non-destructive focal crop guarantees zero black bars across round, square, portrait, and widescreen panels."""
        sources = (
            Image.new("RGB", (1600, 900), (230, 180, 120)),   # 16:9 landscape
            Image.new("RGB", (900, 1600), (120, 210, 180)),   # 9:16 portrait
            Image.new("RGB", (1000, 1000), (200, 140, 220)),  # 1:1 square
        )
        targets = (
            (466, 466),   # Round / square
            (720, 720),   # High-res square
            (360, 640),   # Portrait
            (800, 480),   # Widescreen
        )
        crops = (
            (0.5, 0.5, 1.0),
            (0.0, 0.0, 1.0),
            (1.0, 1.0, 1.0),
            (0.15, 0.85, 2.2),
            (0.95, 0.05, 3.0),
        )
        for src in sources:
            for dw, dh in targets:
                for cx, cy, cz in crops:
                    left, top, right, bottom = wp.compute_crop_box(
                        src.width, src.height, dw, dh, cx, cy, cz
                    )
                    self.assertGreaterEqual(left, 0.0)
                    self.assertGreaterEqual(top, 0.0)
                    self.assertLessEqual(right, float(src.width) + 1e-6)
                    self.assertLessEqual(bottom, float(src.height) + 1e-6)
                    self.assertAlmostEqual(
                        (right - left) / (bottom - top),
                        float(dw) / float(dh),
                        places=3,
                    )
                    out = wp.crop_and_fit_image(src, dw, dh, cx, cy, cz)
                    self.assertEqual(out.size, (dw, dh))
                    # Corners and center must never be black (zero letterboxing/bars)
                    for px, py in ((0, 0), (dw - 1, 0), (0, dh - 1), (dw - 1, dh - 1), (dw // 2, dh // 2)):
                        r, g, b = out.getpixel((px, py))
                        self.assertGreater(r + g + b, 300)

        # Focal point shifts visible quadrant cleanly
        quad = Image.new("RGB", (400, 400), (0, 0, 0))
        quad.paste(Image.new("RGB", (200, 200), (255, 0, 0)), (0, 0))
        quad.paste(Image.new("RGB", (200, 200), (0, 255, 0)), (200, 200))
        top_left = wp.crop_and_fit_image(quad, 100, 100, 0.1, 0.1, 2.5)
        bot_right = wp.crop_and_fit_image(quad, 100, 100, 0.9, 0.9, 2.5)
        self.assertGreater(top_left.getpixel((50, 50))[0], 200)
        self.assertGreater(bot_right.getpixel((50, 50))[1], 200)

    def test_upload_downscales_exif_collections_crud_pools_and_backup_roundtrip(self) -> None:
        """Full Photo Library lifecycle: upload <=1600px, collections CRUD, metadata edit, bulk ops, pools, backup."""
        with tempfile.TemporaryDirectory() as tmp:
            ctx = _make_storage_ctx(tmp)
            wp._load_photo_library_sync(
                wp.get_photo_library_runtime(ctx), wp.get_wallpaper_root(ctx)
            )

            # 1) Collection CRUD
            col_family = wp.create_collection(ctx, "Family")
            col_travel = wp.create_collection(ctx, "Travel")
            with self.assertRaises(ValueError):
                wp.create_collection(ctx, "family")
            renamed = wp.rename_collection(ctx, col_travel["id"], "Trips")
            self.assertEqual(renamed["name"], "Trips")

            # 2) Upload oversized 3200x1600 image -> downscaled to 2560x1280 preserving aspect ratio
            big_raw = _make_jpeg(3200, 1600, (190, 120, 80))
            rec1 = _save_photo_bytes(
                ctx,
                "beach_panorama.jpg",
                big_raw,
                crop_x=0.25,
                crop_y=0.75,
                crop_zoom=1.5,
                name="Beach Panorama",
                collection_id=col_family["id"],
            )
            self.assertTrue(rec1["id"].startswith("photo:"))
            self.assertEqual((rec1["width"], rec1["height"]), (2560, 1280))
            self.assertEqual(rec1["crop"], {"x": 0.25, "y": 0.75, "zoom": 1.5})
            self.assertEqual(rec1["collections"], [col_family["id"]])

            rec2 = _save_photo_bytes(
                ctx, "mountain.jpg", _make_jpeg(400, 300, (80, 160, 210))
            )

            # 3) Update metadata & preset collection tagging
            upd = wp.update_photo_metadata(
                ctx,
                rec1["id"],
                name="Sunset Coast",
                crop={"x": 0.6, "y": 0.4, "zoom": 2.0},
                collections=[col_family["id"], col_travel["id"]],
            )
            self.assertEqual(upd["name"], "Sunset Coast")
            self.assertEqual(upd["crop"], {"x": 0.6, "y": 0.4, "zoom": 2.0})
            self.assertTrue(upd["crop_changed"])

            wp.update_photo_metadata(
                ctx,
                "preset:forest_mountains",
                collections=[col_travel["id"]],
            )
            with self.assertRaises(ValueError):
                wp.update_photo_metadata(ctx, "preset:forest_mountains", name="Renamed")

            # 4) Pure pool resolver (include_dynamic=True vs False)
            self.assertEqual(
                wp.resolve_photo_pool("off", rec1["id"], "", [], include_dynamic=True, hass=ctx), []
            )
            self.assertEqual(
                wp.resolve_photo_pool("single", wp.DAY_NIGHT_SKY_PRESET_ID, "", [], include_dynamic=True, hass=ctx),
                [wp.DAY_NIGHT_SKY_PRESET_ID],
            )
            self.assertEqual(
                wp.resolve_photo_pool("single", wp.DAY_NIGHT_SKY_PRESET_ID, "", [], include_dynamic=False, hass=ctx),
                [],
            )
            all_wp = wp.resolve_photo_pool("collection", "", wp.VIRTUAL_COLLECTION_ALL, [], include_dynamic=True, hass=ctx)
            all_ss = wp.resolve_photo_pool("collection", "", wp.VIRTUAL_COLLECTION_ALL, [], include_dynamic=False, hass=ctx)
            self.assertIn(wp.DAY_NIGHT_SKY_PRESET_ID, all_wp)
            self.assertNotIn(wp.DAY_NIGHT_SKY_PRESET_ID, all_ss)
            self.assertIn(rec1["id"], all_ss)
            self.assertEqual(
                wp.resolve_photo_pool("collection", "", wp.VIRTUAL_COLLECTION_UNCATEGORIZED, [], include_dynamic=True, hass=ctx),
                [rec2["id"]],
            )
            self.assertEqual(
                wp.resolve_photo_pool("collection", "", col_travel["id"], [], include_dynamic=True, hass=ctx),
                ["preset:forest_mountains", rec1["id"]],
            )
            self.assertEqual(
                wp.resolve_photo_pool(
                    "custom",
                    "",
                    "",
                    [wp.DAY_NIGHT_SKY_PRESET_ID, rec2["id"], "photo:missing_0000"],
                    include_dynamic=False,
                    hass=ctx,
                ),
                [rec2["id"]],
            )

            # 5) Backup metadata export + restore round-trip
            exported = wp.export_photo_library_metadata(ctx)
            self.assertEqual(len(exported["photo_collections"]), 2)
            self.assertEqual(exported["photo_metadata"][rec1["id"]]["name"], "Sunset Coast")
            self.assertEqual(exported["preset_collections"]["preset:forest_mountains"], [col_travel["id"]])

            # Mutate then restore
            wp.update_photo_metadata(ctx, rec1["id"], name="Temp Name")
            wp.restore_photo_library_metadata(
                ctx,
                exported["photo_collections"],
                exported["photo_metadata"],
                exported["preset_collections"],
            )
            self.assertEqual(wp.get_photo_library_snapshot(ctx).photos[rec1["id"]].name, "Sunset Coast")

            # 6) Bulk update & delete collection / photos
            bulk_add = wp.bulk_update_photos(
                ctx, [rec2["id"]], add_collection=col_family["id"]
            )
            self.assertEqual(bulk_add["updated"], 1)
            self.assertTrue(wp.delete_collection(ctx, col_family["id"]))
            self.assertNotIn(
                col_family["id"], wp.get_photo_library_snapshot(ctx).photos[rec2["id"]].collections
            )
            bulk_del = wp.bulk_update_photos(
                ctx, [rec1["id"], rec2["id"], "preset:ocean_waves"], delete=True
            )
            self.assertEqual(set(bulk_del["deleted_ids"]), {rec1["id"], rec2["id"]})
            self.assertFalse(wp.delete_photo(ctx, "preset:ocean_waves"))

            # Reload from disk confirms clean empty custom library
            reloaded = wp._load_photo_library_sync(
                wp.get_photo_library_runtime(ctx), wp.get_wallpaper_root(ctx)
            )
            self.assertEqual(len(reloaded.photos), 0)

    def test_media_folder_browse_import_dedup_and_confinement(self) -> None:
        """HA /media browser and batch importer enforce strict path/symlink confinement, 15 MB cap, and SHA-256 dedup."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg_dir = base / "config"
            media_root = base / "media_local"
            outside_dir = base / "outside_secret"
            (media_root / "vacation").mkdir(parents=True)
            outside_dir.mkdir(parents=True)
            (outside_dir / "secret.jpg").write_bytes(_make_jpeg(64, 64, (255, 0, 0)))

            img_a = _make_jpeg(200, 150, (10, 120, 230))
            img_b = _make_jpeg(180, 180, (230, 80, 40))
            (media_root / "vacation" / "beach.jpg").write_bytes(img_a)
            (media_root / "vacation" / "beach_dup.jpg").write_bytes(img_a)  # identical bytes
            (media_root / "vacation" / "sunset.png").write_bytes(img_b)
            (media_root / "vacation" / "notes.txt").write_text("ignore me", encoding="utf-8")
            (media_root / ".hidden.jpg").write_bytes(img_a)

            # Optional symlink escape test (skipped silently only if OS denies unprivileged symlink creation)
            symlink_created = False
            try:
                os.symlink(outside_dir / "secret.jpg", media_root / "vacation" / "escape_link.jpg")
                symlink_created = True
            except OSError:
                pass

            media_dirs = {"local": str(media_root)}
            ctx = _make_storage_ctx(str(cfg_dir))
            wp._load_photo_library_sync(
                wp.get_photo_library_runtime(ctx), wp.get_wallpaper_root(ctx)
            )

            # Root listing shows subfolder, skips dotfiles
            top = wp.list_media_folder_sync(media_dirs, "local", "", hass=ctx)
            self.assertEqual(top["root"], "local")
            self.assertEqual([f["name"] for f in top["folders"]], ["vacation"])
            self.assertEqual(top["images"], [])

            # Subfolder listing shows valid images only (never notes.txt, never symlink escape)
            sub = wp.list_media_folder_sync(media_dirs, "local", "vacation")
            self.assertEqual(sub["parent_subpath"], "")
            listed_names = [im["name"] for im in sub["images"]]
            self.assertEqual(listed_names, ["beach.jpg", "beach_dup.jpg", "sunset.png"])
            self.assertNotIn("escape_link.jpg", listed_names)

            # Traversal rejected
            with self.assertRaises(ValueError):
                wp.list_media_folder_sync(media_dirs, "local", "../outside_secret")
            self.assertIsNone(wp.resolve_media_path(media_dirs, "local", "../outside_secret/secret.jpg"))
            if symlink_created:
                self.assertIsNone(wp.resolve_media_path(media_dirs, "local", "vacation/escape_link.jpg"))

            # Batch import with SHA-256 deduplication and collection tagging
            col = wp.create_collection(ctx, "Vacation")
            res = asyncio.run(
                wp.async_import_media_photos(
                    ctx,
                    media_dirs,
                    "local",
                    [
                        "vacation/beach.jpg",
                        "vacation/beach_dup.jpg",
                        "vacation/sunset.png",
                        "../outside_secret/secret.jpg",
                        "vacation/notes.txt",
                    ],
                    collection_id=col["id"],
                    deduplicate=True,
                )
            )
            self.assertEqual(res["imported"], 2)
            self.assertEqual(res["skipped"], 1)
            self.assertEqual(len(res["failed"]), 2)
            self.assertEqual(len(res["photos"]), 2)
            self.assertTrue(all(p["source_kind"] == "media_import" for p in res["photos"]))

            # Batch > 100 rejected
            with self.assertRaises(ValueError):
                asyncio.run(
                    wp.async_import_media_photos(
                        ctx, media_dirs, "local", [f"vacation/p{i}.jpg" for i in range(101)]
                    )
                )

            # Staged atomic writes leave zero leftover temp/staged dotfiles in originals/
            orig_dir = wp.originals_dir(wp.get_wallpaper_root(ctx))
            leftover_hidden = [p.name for p in orig_dir.iterdir() if p.name.startswith(".")]
            self.assertEqual(leftover_hidden, [])

    def test_encode_original_jpeg_uses_dct_draft_and_preserves_exif_orientation(self) -> None:
        """encode_original_jpeg drafts large JPEGs at 2x MAX_ORIGINAL_LONG_EDGE before EXIF transpose."""
        from PIL import JpegImagePlugin

        # Build a 3600x1800 JPEG tagged with EXIF Orientation=6 (rotate 90 CW -> 1800x3600 -> 800x1600)
        buf = io.BytesIO()
        img = Image.new("RGB", (3600, 1800), (140, 180, 220))
        exif = img.getexif()
        exif[274] = 6
        img.save(buf, format="JPEG", quality=85, exif=exif.tobytes())
        raw_rotated = buf.getvalue()

        draft_calls: list[tuple[object, object]] = []
        orig_draft = JpegImagePlugin.JpegImageFile.draft

        def _spy_draft(self_im: JpegImagePlugin.JpegImageFile, mode: object, size: object) -> object:
            draft_calls.append((mode, size))
            return orig_draft(self_im, mode, size)  # type: ignore[arg-type]

        JpegImagePlugin.JpegImageFile.draft = _spy_draft  # type: ignore[method-assign]
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                rot_path = Path(tmpdir) / "rotated.jpg"
                rot_path.write_bytes(raw_rotated)
                encoded, w, h = wp.encode_original_jpeg_file(rot_path)
        finally:
            JpegImagePlugin.JpegImageFile.draft = orig_draft  # type: ignore[method-assign]

        expected_draft = wp.MAX_ORIGINAL_LONG_EDGE * 2
        self.assertEqual(draft_calls, [("RGB", (expected_draft, expected_draft))])
        self.assertEqual((w, h), (1280, 2560))
        with Image.open(io.BytesIO(encoded)) as decoded:
            self.assertEqual(decoded.size, (1280, 2560))

    def test_bulk_delete_unlinks_before_commit_and_noop_preserves_token(self) -> None:
        """bulk_update_photos unlinks before committing index; no-op rename/metadata preserve snapshot token."""
        from unittest.mock import patch

        from custom_components.latter.wallpapers import store as wp_store

        with tempfile.TemporaryDirectory() as tmp:
            ctx = _make_storage_ctx(tmp)
            wp._load_photo_library_sync(
                wp.get_photo_library_runtime(ctx), wp.get_wallpaper_root(ctx)
            )
            raw = _make_jpeg(200, 150, (30, 60, 90))
            col = wp.create_collection(ctx, "Trips")
            saved = _save_photo_bytes(
                ctx, "lake.jpg", raw, name="Lake", collection_id=col["id"]
            )
            pid = saved["id"]

            # No-op rename & no-op metadata update must NOT bust wallpaper_snapshot_token
            tok_before = wp.wallpaper_snapshot_token(ctx)
            wp.rename_collection(ctx, col["id"], "Trips")
            self.assertEqual(wp.wallpaper_snapshot_token(ctx), tok_before)
            wp.update_photo_metadata(
                ctx, pid, name="Lake", crop={"x": 0.5, "y": 0.5, "zoom": 1.0}, collections=[col["id"]]
            )
            self.assertEqual(wp.wallpaper_snapshot_token(ctx), tok_before)
            wp.update_photo_metadata(ctx, "preset:ocean_waves", collections=[])
            self.assertEqual(wp.wallpaper_snapshot_token(ctx), tok_before)

            # _write_index_atomic removes temp file on os.replace failure
            wp_root = wp.get_wallpaper_root(ctx)
            with (
                patch.object(wp_store.os, "replace", side_effect=OSError("disk full")),
                self.assertRaises(OSError),
            ):
                wp_store._write_index_atomic(wp_root, wp.get_photo_library_snapshot(ctx))
            self.assertEqual([p for p in wp_root.iterdir() if p.name.endswith(".tmp")], [])

            # bulk_update_photos(delete=True) unlinks file BEFORE commit_snapshot_locked
            photo_path = wp.resolve_photo_path(wp_root, pid)
            self.assertIsNotNone(photo_path)
            assert photo_path is not None
            self.assertTrue(photo_path.is_file())
            file_existed_at_commit: list[bool] = []
            orig_commit = wp_store.commit_snapshot_locked

            def _spy_commit(runtime_arg: object, root_arg: Path, snap_arg: object) -> None:
                file_existed_at_commit.append(photo_path.exists())
                orig_commit(runtime_arg, root_arg, snap_arg)  # type: ignore[arg-type]

            with patch.object(wp_store, "commit_snapshot_locked", side_effect=_spy_commit):
                res_del = wp.bulk_update_photos(ctx, [pid], delete=True)
            self.assertEqual(res_del["deleted_ids"], [pid])
            self.assertEqual(file_existed_at_commit, [False])

    def test_deferred_new_collection_import_creates_zero_orphans_on_decode_failure(self) -> None:
        """Deferred new_collection_name skips creation when all files fail decode, and commits once on success."""
        from unittest.mock import patch

        from custom_components.latter.wallpapers import media_import as wp_import

        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config"
            media_root = Path(tmp) / "media"
            media_root.mkdir(parents=True, exist_ok=True)
            (media_root / "corrupt.jpg").write_bytes(b"not-a-valid-jpeg")
            (media_root / "good.jpg").write_bytes(_make_jpeg(160, 120, (80, 90, 100)))
            ctx = _make_storage_ctx(str(cfg))
            wp._load_photo_library_sync(
                wp.get_photo_library_runtime(ctx), wp.get_wallpaper_root(ctx)
            )
            media_dirs = {"local": str(media_root)}

            res_bad = asyncio.run(
                wp.async_import_media_photos(
                    ctx,
                    media_dirs,
                    "local",
                    ["corrupt.jpg"],
                    new_collection_name="Never Created",
                )
            )
            self.assertEqual(res_bad["imported"], 0)
            self.assertEqual(len(res_bad["failed"]), 1)
            self.assertEqual(res_bad.get("collection_id"), "")
            self.assertEqual(wp.get_photo_library_snapshot(ctx).collections, ())

            commit_calls = 0
            orig_commit = wp_import.commit_snapshot_locked

            def _count_commit(runtime_arg: object, root_arg: Path, snap_arg: object) -> None:
                nonlocal commit_calls
                commit_calls += 1
                orig_commit(runtime_arg, root_arg, snap_arg)  # type: ignore[arg-type]

            with patch.object(wp_import, "commit_snapshot_locked", side_effect=_count_commit):
                res_ok = asyncio.run(
                    wp.async_import_media_photos(
                        ctx,
                        media_dirs,
                        "local",
                        ["good.jpg"],
                        new_collection_name="Single Commit Album",
                    )
                )
            self.assertEqual(res_ok["imported"], 1)
            self.assertEqual(commit_calls, 1)
            cid = str(res_ok.get("collection_id") or "")
            self.assertTrue(cid.startswith("col_"))
            self.assertEqual([c.name for c in wp.get_photo_library_snapshot(ctx).collections], ["Single Commit Album"])
            self.assertEqual(res_ok["photos"][0]["collections"], [cid])

    def test_url_signer_adversarial_cross_device_tamper_and_expiry(self) -> None:
        """Signed resources reject cross-device replay, query parameter tampering, wrong secrets, and expiry."""
        secret, now = b"s" * 32, 1_800_000_000
        exp_long = resource_signing.day_bucketed_expiry(now, resource_signing.PAYLOAD_TTL_DAYS)
        exp_short = resource_signing.exact_expiry(now, resource_signing.ON_DEMAND_TTL_SECONDS)

        cases = (
            ("wallpaper:photo:a_1234|466|466|circle|wallpaper", "wallpaper:photo:a_1234|480|466|circle|wallpaper", exp_long),
            ("wallpaper:photo:a_1234|466|466|circle|wallpaper", "wallpaper:photo:b_5678|466|466|circle|wallpaper", exp_long),
            ("camera:camera.front|466|466|circle", "camera:camera.back|466|466|circle", exp_long),
            ("camera:camera.front|466|466|circle", "camera:camera.front|466|466|square", exp_long),
            ("camera_audio:camera.front|strong|flac", "camera_audio:camera.front|off|flac", exp_short),
            ("camera_audio:camera.front|strong|flac", "camera_audio:camera.front|strong|wav", exp_short),
            ("media_preview:local|trips/a.jpg|160|160", "media_preview:local|../secret.jpg|160|160", exp_short),
        )
        for legit_res, tampered_res, exp_ts in cases:
            sig = resource_signing.sign(secret, "dev_a", legit_res, exp_ts)
            self.assertTrue(resource_signing.verify(secret, "dev_a", legit_res, sig, now))
            self.assertFalse(resource_signing.verify(secret, "dev_b", legit_res, sig, now))
            self.assertFalse(resource_signing.verify(secret, "system", legit_res, sig, now))
            self.assertFalse(resource_signing.verify(secret, "dev_a", tampered_res, sig, now))
            self.assertFalse(resource_signing.verify(b"x" * 32, "dev_a", legit_res, sig, now))
            self.assertFalse(resource_signing.verify(secret, "dev_a", legit_res, sig, exp_ts + 1))


if __name__ == "__main__":
    unittest.main()


def test_multithreaded_lru_cache_and_mask_concurrency_stress() -> None:
    """Verify concurrent ImageCacheStore artwork/thumb reads, writes, and evictions never raise."""
    store = ImageCacheStore()
    errors: list[BaseException] = []
    barrier = threading.Barrier(8)

    def _worker(tid: int) -> None:
        try:
            barrier.wait(timeout=5.0)
            for i in range(250):
                key = (f"photo:photo_{i % 48}", 240, 240, tid % 2 == 0, 1.0)
                store.put(store.artwork, key, b"\xff\xd8\xff\xd9", limit=24)
                store.put(store.thumbs, key, b"\xff\xd8\xff\xd9", limit=32)
                _ = store.get(store.artwork, key)
                _ = store.get(store.thumbs, key)
                if i % 7 == 0:
                    store.evict_wallpaper(f"photo:photo_{i % 48}")
                if i % 19 == 0:
                    _ = store.get_circular_mask_surfaces(
                        64 + (tid % 3) * 16, 64 + (tid % 3) * 16
                    )
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(idx,)) for idx in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10.0)

    assert errors == []


@pytest.mark.asyncio
async def test_wallpapers_singleflight_crop_cache_and_media_import(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover photo singleflight, crop cache bust, tmp sweep, 0-dim repair, media import, and pool fallbacks."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    created_ids: list[str] = []
    try:
        # Leftover dot-prefixed .tmp and .staged_*.jpg files are swept on cold load
        wp_root = get_wallpaper_root(hass)
        orig_dir = originals_dir(wp_root)
        orig_dir.mkdir(parents=True, exist_ok=True)
        stray_tmp = wp_root / ".photo_orphan.jpg.tmp"
        stray_staged = orig_dir / ".staged_leftover.jpg"
        stray_tmp.write_bytes(b"partial")
        stray_staged.write_bytes(b"partial")
        await async_refresh_wallpaper_cache(hass)
        assert not stray_tmp.exists()
        assert not stray_staged.exists()

        # Upload an RGBA PNG (alpha flattening) and verify crop cache bust + singleflight
        png_rgba = make_png_bytes(400, 300, mode="RGBA", color=(20, 180, 220, 128))
        rec = save_test_photo_bytes(hass, "sky.png", png_rgba, name="Sky")
        pid = rec["id"]
        created_ids.append(pid)

        wp_view = LatterWallpaperProxyView(hass)
        clear_site_http_caches(hass)
        transcode_calls = 0
        orig_transcode = wallpaper_views._transcode_photo_to_baseline_jpeg

        def _slow_transcode(*args: Any, **kwargs: Any) -> bytes:
            nonlocal transcode_calls
            transcode_calls += 1
            return orig_transcode(*args, **kwargs)

        sig = coord.transport.sign_payload_resource(f"wallpaper:{pid}|240|240|square|wallpaper")
        req_url = f"/api/latter/wallpaper/{coord.device_slug}?src={pid}&w=240&h=240&shape=square&mode=wallpaper&sig={sig}"
        with monkeypatch.context() as mp:
            mp.setattr(wallpaper_views, "_transcode_photo_to_baseline_jpeg", _slow_transcode)
            r1, r2 = await asyncio.gather(
                wp_view.get(make_mock_request(req_url), coord.device_slug),
                wp_view.get(make_mock_request(req_url), coord.device_slug),
            )
            assert r1.status == 200 and r2.status == 200
            assert transcode_calls == 1

        # Editing crop immediately busts the cached JPEG (X-Latter-Cache == MISS)
        update_photo_metadata(hass, pid, crop={"x": 0.2, "y": 0.8, "zoom": 2.0})
        r_after_crop = await wp_view.get(make_mock_request(req_url), coord.device_slug)
        assert r_after_crop.status == 200
        assert r_after_crop.headers["X-Latter-Cache"] == "MISS"

        # 0-dimension metadata entry in index.json is repaired from the real JPEG on disk
        idx_path = wp_root / "index.json"
        idx_raw = json.loads(idx_path.read_text(encoding="utf-8"))
        idx_raw["photos"][pid]["width"] = 0
        idx_raw["photos"][pid]["height"] = 0
        idx_path.write_text(json.dumps(idx_raw), encoding="utf-8")
        await async_refresh_wallpaper_cache(hass)
        repaired = get_photo_library_snapshot(hass).photos.get(pid)
        assert repaired is not None
        assert repaired.width == 400 and repaired.height == 300

        # /media import pre-validates paths before creating collection & reports tagged_duplicates
        media_dir = Path(hass.config.config_dir) / "media_w6"
        media_dir.mkdir(parents=True, exist_ok=True)
        (media_dir / "lake.jpg").write_bytes(make_jpeg_bytes(320, 240))
        hass.config.media_dirs = {"local": str(media_dir)}

        conn = RealWsCapture(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="import_media_photos",
            payload={
                "root": "local",
                "paths": ["../escape.jpg"],
                "new_collection_name": "Should Not Exist",
            },
            studio_rev=STUDIO_REV,
        )
        assert conn.errors and conn.errors[-1][1] == "invalid_format"
        assert all(
            c.name != "Should Not Exist" for c in get_photo_library_snapshot(hass).collections
        )

        col_a = create_collection(hass, "Trips")
        col_b = create_collection(hass, "Favorites")
        res_imp1 = await async_import_media_photos(
            hass, hass.config.media_dirs, "local", ["lake.jpg"], collection_id=col_a["id"]
        )
        assert res_imp1["imported"] == 1
        lake_id = res_imp1["photos"][0]["id"]
        created_ids.append(lake_id)

        # Re-importing the same /media file into col_b tags it and returns tagged_duplicates
        res_imp2 = await async_import_media_photos(
            hass, hass.config.media_dirs, "local", ["lake.jpg"], collection_id=col_b["id"]
        )
        assert res_imp2["imported"] == 0
        assert res_imp2["skipped"] == 1
        assert res_imp2["tagged_duplicates"] == 1
        lake_rec = get_photo_library_snapshot(hass).photos.get(lake_id)
        assert lake_rec is not None and col_b["id"] in lake_rec.collections

        # Deleting a photo resets wallpaper_cycle_minutes=0 when single-photo device falls back,
        # and prunes orphaned device_groups baseline references
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_WALLPAPER_MODE: "single",
                CONF_WALLPAPER_SOURCE: pid,
                CONF_WALLPAPER_CYCLE_MINUTES: 15,
            }
        )
        global_cfg = get_global_config(hass)
        global_cfg[CONF_DEVICE_GROUPS] = [
            {
                "id": "bedside",
                "name": "Bedside",
                "device_config": {
                    CONF_WALLPAPER_MODE: "single",
                    CONF_WALLPAPER_SOURCE: pid,
                    CONF_WALLPAPER_CYCLE_MINUTES: 30,
                },
            }
        ]
        get_domain_data(hass).device_groups_cache = None
        conn_del = RealWsCapture(hass)
        await call_ws(
            hass,
            conn_del,
            2,
            "latter/system/command",
            command="delete_photo",
            payload={"photo_id": pid},
            studio_rev=STUDIO_REV,
        )
        assert not conn_del.errors
        assert coord.device_data[CONF_WALLPAPER_MODE] == "off"
        assert coord.device_data[CONF_WALLPAPER_SOURCE] == ""
        assert coord.device_data[CONF_WALLPAPER_CYCLE_MINUTES] == 0
        grp_cfg = next(
            g["device_config"]
            for g in get_global_config(hass)[CONF_DEVICE_GROUPS]
            if g["id"] == "bedside"
        )
        assert grp_cfg[CONF_WALLPAPER_MODE] == "off"
        assert grp_cfg[CONF_WALLPAPER_SOURCE] == ""
        assert grp_cfg[CONF_WALLPAPER_CYCLE_MINUTES] == 0
    finally:
        for pid in created_ids:
            delete_photo(hass, pid)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_zero_sacrifice_media_cache_and_registry_optimizations() -> None:
    """Cover single-buffer alpha flatten, zero-copy EXIF skip, and zero-alloc media tick checks."""
    # 1. flatten_image_to_rgb: RGB identity, RGBA, LA, and palette-transparency PNG
    rgb_src = Image.new("RGB", (8, 8), (10, 20, 30))
    assert flatten_image_to_rgb(rgb_src) is rgb_src

    rgba = Image.new("RGBA", (3, 1), (0, 0, 0, 0))
    rgba.putpixel((0, 0), (255, 0, 0, 0))
    rgba.putpixel((1, 0), (200, 100, 0, 128))
    rgba.putpixel((2, 0), (10, 220, 30, 255))
    flat_rgba = flatten_image_to_rgb(rgba)
    assert flat_rgba.mode == "RGB"
    assert flat_rgba.getpixel((0, 0)) == (0, 0, 0)
    mid_px = flat_rgba.getpixel((1, 0))
    assert isinstance(mid_px, tuple)
    assert 98 <= mid_px[0] <= 102 and 48 <= mid_px[1] <= 52 and mid_px[2] == 0
    assert flat_rgba.getpixel((2, 0)) == (10, 220, 30)

    la = Image.new("LA", (2, 1), (200, 0))
    la.putpixel((1, 0), (200, 255))
    flat_la = flatten_image_to_rgb(la)
    assert flat_la.getpixel((0, 0)) == (0, 0, 0)
    assert flat_la.getpixel((1, 0)) == (200, 200, 200)

    pal = Image.new("P", (2, 1))
    pal.putpalette([255, 0, 0, 0, 200, 0] + [0] * (768 - 6))
    pal.putpixel((0, 0), 0)
    pal.putpixel((1, 0), 1)
    pal.info["transparency"] = 0
    flat_pal = flatten_image_to_rgb(pal)
    assert flat_pal.getpixel((0, 0)) == (0, 0, 0)
    assert flat_pal.getpixel((1, 0)) == (0, 200, 0)

    # 2. exif_transpose_if_needed: zero-copy when orientation absent/1 or getexif errors, rotates on 6
    plain = Image.new("RGB", (12, 6), (255, 0, 0))
    assert exif_transpose_if_needed(plain) is plain

    exif_rot6 = plain.getexif()
    exif_rot6[0x0112] = 6
    buf = io.BytesIO()
    plain.save(buf, format="JPEG", exif=exif_rot6.tobytes())
    with Image.open(io.BytesIO(buf.getvalue())) as rot_src:
        rotated = exif_transpose_if_needed(rot_src)
        assert rotated.size == (6, 12)

    class _BadExifImg:
        def getexif(self) -> Any:
            raise RuntimeError("corrupt exif")

    bad_img = _BadExifImg()
    assert exif_transpose_if_needed(bad_img) is bad_img  # type: ignore[arg-type]

    # 3. is_media_position_only_tick: zero-alloc in-place attribute comparison
    s1 = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track", "media_position": 10.0, "volume_level": 0.5},
    )
    s2_tick = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={
            "media_title": "Track",
            "media_position": 15.0,
            "media_position_updated_at": "2026-12-01T00:00:05Z",
            "volume_level": 0.5,
        },
    )
    s3_vol = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track", "media_position": 15.0, "volume_level": 0.6},
    )
    s4_added = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track", "volume_level": 0.5, "media_artist": "New"},
    )
    s5_removed = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={"media_title": "Track"},
    )
    assert is_media_position_only_tick(s1, s2_tick) is True  # type: ignore[arg-type]
    assert is_media_position_only_tick(s1, s3_vol) is False  # type: ignore[arg-type]
    assert is_media_position_only_tick(s1, s4_added) is False  # type: ignore[arg-type]
    assert is_media_position_only_tick(s1, s5_removed) is False  # type: ignore[arg-type]
