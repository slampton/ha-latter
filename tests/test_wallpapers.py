"""Tests for Shared Photo Library, Wallpapers, Feeds, System Hub, Device Groups, Identity, Backup, & Sensors."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import io
import json
import os
from pathlib import Path
import threading
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

from homeassistant.components.weather.const import (
    DATA_COMPONENT as WEATHER_DATA_COMPONENT,
)
from homeassistant.const import (
    EVENT_CORE_CONFIG_UPDATE,
    EVENT_HOMEASSISTANT_STARTED,
    EVENT_SERVICE_REGISTERED,
)
from homeassistant.core import CoreState, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from PIL import Image, JpegImagePlugin
import pytest

import custom_components.latter as latter_init
from custom_components.latter import (
    backup as backup_mod,
    binary_sensor as binary_sensor_mod,
    config_defaults,
    feeds as feeds_mod,
    hub_registry,
    identity as identity_mod,
    protocol_codec as protocol_codec_mod,
    sensor as sensor_mod,
    system_hub,
)
from custom_components.latter.const import (
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_BLE_CATEGORY,
    CONF_BLE_REF_POWER,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CALENDAR_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_MA_PLAYER_ENTITY,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SITE_ID,
    CONF_SYSTEM_BLE_UUID,
    CONF_SYSTEM_CONFIG_REV,
    CONF_THEME_COLOR_HEX,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    CONF_WEATHER_ENTITY,
    DEFAULT_BLE_CATEGORY,
    DEFAULT_DEVICE_GROUP,
    DEFAULT_SCREENSAVER_CYCLE_MINUTES,
    DOMAIN,
    GLOBAL_STORAGE_KEY,
    STORAGE_VERSION,
    STUDIO_REV,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator import runtime as coordinator_runtime
from custom_components.latter.groups import device_groups
from custom_components.latter.http import signing as resource_signing, wallpaper_views
from custom_components.latter.http.wallpaper_views import LatterWallpaperProxyView
from custom_components.latter.hub_registry import (
    async_save_global_config,
    get_domain_data,
    get_global_config,
    is_media_position_only_tick,
)
from custom_components.latter.media_cache import (
    ImageCacheStore,
    exif_transpose_if_needed,
    flatten_image_to_rgb,
)
from custom_components.latter.protocol_specs import DEVICE_PREF_SPECS, DevicePrefSpec
from custom_components.latter.site_runtime import (
    clear_site_http_caches,
    get_site_runtime,
)
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.settings_cleaners import SettingsScopeError
from custom_components.latter.system_hub import async_broadcast_global_config
from custom_components.latter.wallpapers import (
    media_import as wp_import,
    models as wp_models,
    pools as wp_pools,
    store as wp_store,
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
    LATTER_DIR,
    RealWsCapture,
    add_mock_entry,
    call_ws,
    ensure_area,
    ensure_bluetooth_manager,
    flush_debouncers,
    get_test_manifest,
    make_jpeg_bytes,
    make_subentry_dict,
    mock_service,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    save_test_photo_bytes,
    seed_device_hello_manifest,
)
from tests.helpers.http_and_media import make_mock_request, make_png_bytes


def _make_storage_ctx(config_dir: Path | str) -> SimpleNamespace:
    """Build a lightweight HomeAssistant-like storage context backed by `config_dir`."""

    async def _async_exec(fn: Any, *a: Any) -> Any:
        return fn(*a)

    ctx = SimpleNamespace(
        config=SimpleNamespace(config_dir=str(config_dir)),
        data={},
        async_add_executor_job=_async_exec,
    )
    wp_store._load_photo_library_sync(
        wp_store.get_photo_library_runtime(ctx),
        wp_models.get_wallpaper_root(ctx),
    )
    return ctx


# ---------------------------------------------------------------------------
# Photo Library storage, focal crop math, presets, signing, & /media import
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_source",
    [
        "photo:../x",
        "photo:a/b",
        "photo:Sunset_1234",
        "photo:ab",
        "upload:kitchen/a.jpg",
        "preset:forest_mountains",
        "",
    ],
)
def test_private_root_photo_references_and_confinement(tmp_path: Path, bad_source: str) -> None:
    """Photo references round-trip cleanly, reject path traversal, and confine reads inside originals/."""
    cfg = Path("/config")
    assert wp_models.private_root(cfg) == cfg / ".storage" / "latter" / "wallpapers"
    assert "www" not in wp_models.private_root(cfg).parts

    src = wp_models.make_photo_source("sunset_1a2b3c")
    assert src == "photo:sunset_1a2b3c"
    assert wp_models.parse_photo_source(src) == "sunset_1a2b3c"
    assert wp_models.parse_photo_source(bad_source) is None
    with pytest.raises(ValueError):
        wp_models.make_photo_source("../escape")

    root = tmp_path / "wallpapers"
    (root / "originals").mkdir(parents=True)
    (root / "originals" / "beach_1a2b.jpg").write_bytes(b"jpeg")
    assert wp_models.read_photo_bytes(root, "photo:beach_1a2b") == b"jpeg"
    assert wp_models.read_photo_bytes(root, "photo:missing_1234") is None
    assert wp_models.read_photo_bytes(root, "photo:../../etc") is None
    resolved = wp_models.resolve_photo_path(root, "photo:beach_1a2b")
    assert resolved is not None
    assert resolved.is_relative_to((root / "originals").resolve())


@pytest.mark.parametrize(
    ("legit_res", "tampered_res", "ttl_kind"),
    [
        (
            "wallpaper:photo:beach_1a2b3c|466|466|circle|wallpaper",
            "wallpaper:photo:beach_1a2b3c|466|466|circle|screensaver",
            "payload",
        ),
        (
            "wallpaper:photo:beach_1a2b3c|466|466|circle|wallpaper",
            "wallpaper:photo:beach_1a2b3c|466|466|circle|original",
            "payload",
        ),
        (
            "wallpaper:photo:a_1234|466|466|circle|wallpaper",
            "wallpaper:photo:a_1234|480|466|circle|wallpaper",
            "payload",
        ),
        (
            "wallpaper:photo:a_1234|466|466|circle|wallpaper",
            "wallpaper:photo:b_5678|466|466|circle|wallpaper",
            "payload",
        ),
        (
            "camera:camera.front|466|466|circle",
            "camera:camera.back|466|466|circle",
            "payload",
        ),
        (
            "camera:camera.front|466|466|circle",
            "camera:camera.front|466|466|square",
            "payload",
        ),
        (
            "camera_audio:camera.front|strong|flac",
            "camera_audio:camera.front|off|flac",
            "ondemand",
        ),
        (
            "camera_audio:camera.front|strong|flac",
            "camera_audio:camera.front|strong|wav",
            "ondemand",
        ),
        (
            "media_preview:local|trips/a.jpg|160|160",
            "media_preview:local|../secret.jpg|160|160",
            "ondemand",
        ),
    ],
)
def test_signed_resource_adversarial_cross_device_mode_tamper_and_expiry(
    legit_res: str, tampered_res: str, ttl_kind: str
) -> None:
    """Signed resources reject cross-device replay, mode/query tampering, wrong secrets, and expiry."""
    secret, now = b"s" * 32, 1_800_000_000
    exp_ts = (
        resource_signing.day_bucketed_expiry(now, resource_signing.PAYLOAD_TTL_DAYS)
        if ttl_kind == "payload"
        else resource_signing.exact_expiry(now, resource_signing.ON_DEMAND_TTL_SECONDS)
    )
    sig = resource_signing.sign(secret, "dev_a", legit_res, exp_ts)
    assert resource_signing.verify(secret, "dev_a", legit_res, sig, now) is True
    assert resource_signing.verify(secret, "dev_b", legit_res, sig, now) is False
    assert resource_signing.verify(secret, "system", legit_res, sig, now) is False
    assert resource_signing.verify(secret, "dev_a", tampered_res, sig, now) is False
    assert resource_signing.verify(b"x" * 32, "dev_a", legit_res, sig, now) is False
    assert resource_signing.verify(secret, "dev_a", legit_res, sig, exp_ts + 1) is False


def test_builtin_presets_include_day_night_sky_and_6_jpegs() -> None:
    """7 built-in defaults: Day & Night Sky (dynamic_preset) + 6 bundled 720x720 baseline JPEGs."""
    presets = wp_models.BUILTIN_WALLPAPER_PRESETS
    assert len(presets) == 7
    assert presets[0]["id"] == wp_models.DAY_NIGHT_SKY_PRESET_ID
    assert presets[0]["name"] == "Day & Night Sky"
    assert presets[0]["kind"] == "dynamic_preset"

    wp_dir = LATTER_DIR / "wallpapers"
    photo_presets = [p for p in presets if p["kind"] == "preset"]
    assert len(photo_presets) == 6
    for p in photo_presets:
        jpg_path = wp_dir / p["file"]
        assert jpg_path.is_file(), f"Missing bundled wallpaper {jpg_path}"
        raw = jpg_path.read_bytes()
        assert raw.startswith(b"\xff\xd8\xff")
        assert raw.endswith(b"\xff\xd9")
        with Image.open(io.BytesIO(raw)) as img:
            assert img.size == (720, 720)

    split_img = wp_models.render_day_night_sky_preview_image(240, 240, mode="split")
    day_img = wp_models.render_day_night_sky_preview_image(240, 240, mode="live", is_night=False)
    night_img = wp_models.render_day_night_sky_preview_image(240, 240, mode="live", is_night=True)
    assert split_img.size == (240, 240)
    assert day_img.getpixel((120, 120))[2] > night_img.getpixel((120, 120))[2]


def test_crop_and_fit_image_zero_black_bars_all_orientations() -> None:
    """Non-destructive focal crop guarantees zero black bars across round, square, portrait, and widescreen panels."""
    sources = (
        Image.new("RGB", (1600, 900), (230, 180, 120)),
        Image.new("RGB", (900, 1600), (120, 210, 180)),
        Image.new("RGB", (1000, 1000), (200, 140, 220)),
    )
    targets = ((466, 466), (720, 720), (360, 640), (800, 480))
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
                left, top, right, bottom = wp_models.compute_crop_box(
                    src.width, src.height, dw, dh, cx, cy, cz
                )
                assert left >= 0.0
                assert top >= 0.0
                assert right <= float(src.width) + 1e-6
                assert bottom <= float(src.height) + 1e-6
                assert (right - left) / (bottom - top) == pytest.approx(float(dw) / float(dh), abs=1e-3)
                out = wp_models.crop_and_fit_image(src, dw, dh, cx, cy, cz)
                assert out.size == (dw, dh)
                for px, py in (
                    (0, 0),
                    (dw - 1, 0),
                    (0, dh - 1),
                    (dw - 1, dh - 1),
                    (dw // 2, dh // 2),
                ):
                    r, g, b = out.getpixel((px, py))
                    assert r + g + b > 300

    quad = Image.new("RGB", (400, 400), (0, 0, 0))
    quad.paste(Image.new("RGB", (200, 200), (255, 0, 0)), (0, 0))
    quad.paste(Image.new("RGB", (200, 200), (0, 255, 0)), (200, 200))
    top_left = wp_models.crop_and_fit_image(quad, 100, 100, 0.1, 0.1, 2.5)
    bot_right = wp_models.crop_and_fit_image(quad, 100, 100, 0.9, 0.9, 2.5)
    assert top_left.getpixel((50, 50))[0] > 200
    assert bot_right.getpixel((50, 50))[1] > 200


def test_upload_downscales_collections_crud_pools_and_backup_roundtrip(
    tmp_path: Path,
) -> None:
    """Full Photo Library lifecycle: upload <=2560px, collections CRUD, metadata edit, bulk ops, pools, backup."""
    ctx: Any = _make_storage_ctx(tmp_path)

    col_family = wp_store.create_collection(ctx, "Family")
    col_travel = wp_store.create_collection(ctx, "Travel")
    with pytest.raises(ValueError):
        wp_store.create_collection(ctx, "family")
    renamed = wp_store.rename_collection(ctx, col_travel["id"], "Trips")
    assert renamed["name"] == "Trips"

    rec1 = save_test_photo_bytes(
        ctx,
        "beach_panorama.jpg",
        make_jpeg_bytes(3200, 1600, (190, 120, 80)),
        crop_x=0.25,
        crop_y=0.75,
        crop_zoom=1.5,
        name="Beach Panorama",
        collection_id=col_family["id"],
    )
    assert rec1["id"].startswith("photo:")
    assert (rec1["width"], rec1["height"]) == (2560, 1280)
    assert rec1["crop"] == {"x": 0.25, "y": 0.75, "zoom": 1.5}
    assert rec1["collections"] == [col_family["id"]]

    rec2 = save_test_photo_bytes(ctx, "mountain.jpg", make_jpeg_bytes(400, 300, (80, 160, 210)))

    upd = wp_store.update_photo_metadata(
        ctx,
        rec1["id"],
        name="Sunset Coast",
        crop={"x": 0.6, "y": 0.4, "zoom": 2.0},
        collections=[col_family["id"], col_travel["id"]],
    )
    assert upd["name"] == "Sunset Coast"
    assert upd["crop"] == {"x": 0.6, "y": 0.4, "zoom": 2.0}
    assert upd["crop_changed"] is True

    wp_store.update_photo_metadata(ctx, "preset:forest_mountains", collections=[col_travel["id"]])
    with pytest.raises(ValueError):
        wp_store.update_photo_metadata(ctx, "preset:forest_mountains", name="Renamed")

    assert wp_pools.resolve_photo_pool("off", rec1["id"], "", [], include_dynamic=True, hass=ctx) == []
    assert wp_pools.resolve_photo_pool(
        "single",
        wp_models.DAY_NIGHT_SKY_PRESET_ID,
        "",
        [],
        include_dynamic=True,
        hass=ctx,
    ) == [wp_models.DAY_NIGHT_SKY_PRESET_ID]
    assert (
        wp_pools.resolve_photo_pool(
            "single",
            wp_models.DAY_NIGHT_SKY_PRESET_ID,
            "",
            [],
            include_dynamic=False,
            hass=ctx,
        )
        == []
    )

    all_wp = wp_pools.resolve_photo_pool(
        "collection",
        "",
        wp_models.VIRTUAL_COLLECTION_ALL,
        [],
        include_dynamic=True,
        hass=ctx,
    )
    all_ss = wp_pools.resolve_photo_pool(
        "collection",
        "",
        wp_models.VIRTUAL_COLLECTION_ALL,
        [],
        include_dynamic=False,
        hass=ctx,
    )
    assert wp_models.DAY_NIGHT_SKY_PRESET_ID in all_wp
    assert wp_models.DAY_NIGHT_SKY_PRESET_ID not in all_ss
    assert rec1["id"] in all_ss
    assert wp_pools.resolve_photo_pool(
        "collection",
        "",
        wp_models.VIRTUAL_COLLECTION_UNCATEGORIZED,
        [],
        include_dynamic=True,
        hass=ctx,
    ) == [rec2["id"]]
    assert wp_pools.resolve_photo_pool(
        "collection", "", col_travel["id"], [], include_dynamic=True, hass=ctx
    ) == ["preset:forest_mountains", rec1["id"]]
    assert wp_pools.resolve_photo_pool(
        "custom",
        "",
        "",
        [wp_models.DAY_NIGHT_SKY_PRESET_ID, rec2["id"], "photo:missing_0000"],
        include_dynamic=False,
        hass=ctx,
    ) == [rec2["id"]]

    exported = wp_store.export_photo_library_metadata(ctx)
    assert len(exported["photo_collections"]) == 2
    assert exported["photo_metadata"][rec1["id"]]["name"] == "Sunset Coast"
    assert exported["preset_collections"]["preset:forest_mountains"] == [col_travel["id"]]

    wp_store.update_photo_metadata(ctx, rec1["id"], name="Temp Name")
    wp_store.restore_photo_library_metadata(
        ctx,
        exported["photo_collections"],
        exported["photo_metadata"],
        exported["preset_collections"],
    )
    assert wp_store.get_photo_library_snapshot(ctx).photos[rec1["id"]].name == "Sunset Coast"

    bulk_add = wp_store.bulk_update_photos(ctx, [rec2["id"]], add_collection=col_family["id"])
    assert bulk_add["updated"] == 1
    assert wp_store.delete_collection(ctx, col_family["id"]) is True
    assert col_family["id"] not in wp_store.get_photo_library_snapshot(ctx).photos[rec2["id"]].collections

    bulk_del = wp_store.bulk_update_photos(ctx, [rec1["id"], rec2["id"], "preset:ocean_waves"], delete=True)
    assert set(bulk_del["deleted_ids"]) == {rec1["id"], rec2["id"]}
    assert wp_store.delete_photo(ctx, "preset:ocean_waves") is False

    reloaded = wp_store._load_photo_library_sync(
        wp_store.get_photo_library_runtime(ctx), wp_models.get_wallpaper_root(ctx)
    )
    assert len(reloaded.photos) == 0


async def test_media_folder_browse_import_dedup_confinement_and_deferred_collection(
    tmp_path: Path,
) -> None:
    """HA /media browser and importer enforce path/symlink confinement, SHA-256 dedup, and zero orphan albums."""
    cfg_dir = tmp_path / "config"
    media_root = tmp_path / "media_local"
    outside_dir = tmp_path / "outside_secret"
    (media_root / "vacation").mkdir(parents=True)
    outside_dir.mkdir(parents=True)
    (outside_dir / "secret.jpg").write_bytes(make_jpeg_bytes(64, 64, (255, 0, 0)))

    img_a = make_jpeg_bytes(200, 150, (10, 120, 230))
    img_b = make_jpeg_bytes(180, 180, (230, 80, 40))
    (media_root / "vacation" / "beach.jpg").write_bytes(img_a)
    (media_root / "vacation" / "beach_dup.jpg").write_bytes(img_a)
    (media_root / "vacation" / "sunset.png").write_bytes(img_b)
    (media_root / "vacation" / "notes.txt").write_text("ignore me", encoding="utf-8")
    (media_root / ".hidden.jpg").write_bytes(img_a)

    symlink_created = False
    try:
        os.symlink(outside_dir / "secret.jpg", media_root / "vacation" / "escape_link.jpg")
        symlink_created = True
    except OSError:
        pass

    media_dirs = {"local": str(media_root)}
    ctx: Any = _make_storage_ctx(cfg_dir)

    top = wp_import.list_media_folder_sync(media_dirs, "local", "", hass=ctx)
    assert top["root"] == "local"
    assert [f["name"] for f in top["folders"]] == ["vacation"]
    assert top["images"] == []

    sub = wp_import.list_media_folder_sync(media_dirs, "local", "vacation")
    assert sub["parent_subpath"] == ""
    assert [im["name"] for im in sub["images"]] == [
        "beach.jpg",
        "beach_dup.jpg",
        "sunset.png",
    ]

    with pytest.raises(ValueError):
        wp_import.list_media_folder_sync(media_dirs, "local", "../outside_secret")
    assert wp_import.resolve_media_path(media_dirs, "local", "../outside_secret/secret.jpg") is None
    if symlink_created:
        assert wp_import.resolve_media_path(media_dirs, "local", "vacation/escape_link.jpg") is None

    # Deferred new_collection_name creates zero orphan collections on decode failure, and 1 commit on success
    (media_root / "corrupt.jpg").write_bytes(b"not-a-valid-jpeg")
    res_bad = await wp_import.async_import_media_photos(
        ctx, media_dirs, "local", ["corrupt.jpg"], new_collection_name="Never Created"
    )
    assert res_bad["imported"] == 0
    assert len(res_bad["failed"]) == 1
    assert res_bad.get("collection_id") == ""
    assert wp_store.get_photo_library_snapshot(ctx).collections == ()

    commit_calls = 0
    orig_commit = wp_import.commit_snapshot_locked

    def _count_commit(runtime_arg: object, root_arg: Path, snap_arg: object) -> None:
        nonlocal commit_calls
        commit_calls += 1
        orig_commit(runtime_arg, root_arg, snap_arg)  # type: ignore[arg-type]

    with patch.object(wp_import, "commit_snapshot_locked", side_effect=_count_commit):
        res = await wp_import.async_import_media_photos(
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
            new_collection_name="Vacation",
            deduplicate=True,
        )
    assert commit_calls == 1
    assert res["imported"] == 2
    assert res["skipped"] == 1
    assert len(res["failed"]) == 2
    assert len(res["photos"]) == 2
    cid = str(res.get("collection_id") or "")
    assert cid.startswith("col_")
    assert all(p["source_kind"] == "media_import" and p["collections"] == [cid] for p in res["photos"])

    with pytest.raises(ValueError):
        await wp_import.async_import_media_photos(
            ctx, media_dirs, "local", [f"vacation/p{i}.jpg" for i in range(101)]
        )

    orig_dir = wp_store.originals_dir(wp_models.get_wallpaper_root(ctx))
    assert [p.name for p in orig_dir.iterdir() if p.name.startswith(".")] == []


def test_encode_original_jpeg_uses_dct_draft_and_preserves_exif_orientation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """encode_original_jpeg_file drafts large JPEGs at 2x MAX_ORIGINAL_LONG_EDGE before EXIF transpose."""
    buf = io.BytesIO()
    img = Image.new("RGB", (3600, 1800), (140, 180, 220))
    exif = img.getexif()
    exif[274] = 6
    img.save(buf, format="JPEG", quality=85, exif=exif.tobytes())

    draft_calls: list[tuple[object, object]] = []
    orig_draft = JpegImagePlugin.JpegImageFile.draft

    def _spy_draft(self_im: JpegImagePlugin.JpegImageFile, mode: object, size: object) -> object:
        draft_calls.append((mode, size))
        return orig_draft(self_im, mode, size)  # type: ignore[arg-type]

    rot_path = tmp_path / "rotated.jpg"
    rot_path.write_bytes(buf.getvalue())
    with monkeypatch.context() as mp:
        mp.setattr(JpegImagePlugin.JpegImageFile, "draft", _spy_draft)
        encoded, w, h = wp_store.encode_original_jpeg_file(rot_path)

    expected_draft = wp_models.MAX_ORIGINAL_LONG_EDGE * 2
    assert draft_calls == [("RGB", (expected_draft, expected_draft))]
    assert (w, h) == (1280, 2560)
    with Image.open(io.BytesIO(encoded)) as decoded:
        assert decoded.size == (1280, 2560)


def test_bulk_delete_unlinks_before_commit_and_noop_preserves_token(
    tmp_path: Path,
) -> None:
    """bulk_update_photos unlinks before committing index; no-op rename/metadata preserve snapshot token."""
    ctx: Any = _make_storage_ctx(tmp_path / "store_cfg")
    col = wp_store.create_collection(ctx, "Trips")
    saved = save_test_photo_bytes(
        ctx,
        "lake.jpg",
        make_jpeg_bytes(200, 150, (30, 60, 90)),
        name="Lake",
        collection_id=col["id"],
    )
    pid = saved["id"]

    tok_before = wp_store.wallpaper_snapshot_token(ctx)
    wp_store.rename_collection(ctx, col["id"], "Trips")
    assert wp_store.wallpaper_snapshot_token(ctx) == tok_before
    wp_store.update_photo_metadata(
        ctx,
        pid,
        name="Lake",
        crop={"x": 0.5, "y": 0.5, "zoom": 1.0},
        collections=[col["id"]],
    )
    assert wp_store.wallpaper_snapshot_token(ctx) == tok_before
    wp_store.update_photo_metadata(ctx, "preset:ocean_waves", collections=[])
    assert wp_store.wallpaper_snapshot_token(ctx) == tok_before

    wp_root = wp_models.get_wallpaper_root(ctx)
    with (
        patch.object(wp_store.os, "replace", side_effect=OSError("disk full")),
        pytest.raises(OSError),
    ):
        wp_store._write_index_atomic(wp_root, wp_store.get_photo_library_snapshot(ctx))
    assert [p for p in wp_root.iterdir() if p.name.endswith(".tmp")] == []

    photo_path = wp_models.resolve_photo_path(wp_root, pid)
    assert photo_path is not None
    assert photo_path.is_file()
    file_existed_at_commit: list[bool] = []
    orig_commit = wp_store.commit_snapshot_locked

    def _spy_commit(runtime_arg: object, root_arg: Path, snap_arg: object) -> None:
        file_existed_at_commit.append(photo_path.exists())
        orig_commit(runtime_arg, root_arg, snap_arg)  # type: ignore[arg-type]

    with patch.object(wp_store, "commit_snapshot_locked", side_effect=_spy_commit):
        res_del = wp_store.bulk_update_photos(ctx, [pid], delete=True)
    assert res_del["deleted_ids"] == [pid]
    assert file_existed_at_commit == [False]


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
                    _ = store.get_circular_mask_surfaces(64 + (tid % 3) * 16, 64 + (tid % 3) * 16)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(idx,)) for idx in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10.0)
    assert errors == []


def test_zero_sacrifice_media_cache_and_registry_optimizations() -> None:
    """Cover single-buffer alpha flatten, zero-copy EXIF skip, and zero-alloc media tick checks."""

    # flatten_image_to_rgb: RGB identity, RGBA, LA, and palette-transparency PNG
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
    assert 98 <= mid_px[0] <= 102
    assert 48 <= mid_px[1] <= 52
    assert mid_px[2] == 0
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

    # exif_transpose_if_needed: zero-copy when orientation absent/1 or getexif errors, rotates on 6
    plain = Image.new("RGB", (12, 6), (255, 0, 0))
    assert exif_transpose_if_needed(plain) is plain

    exif_rot6 = plain.getexif()
    exif_rot6[0x0112] = 6
    buf = io.BytesIO()
    plain.save(buf, format="JPEG", exif=exif_rot6.tobytes())
    with Image.open(io.BytesIO(buf.getvalue())) as rot_src:
        assert exif_transpose_if_needed(rot_src).size == (6, 12)

    class _BadExifImg:
        def getexif(self) -> Any:
            raise RuntimeError("corrupt exif")

    bad_img = _BadExifImg()
    assert exif_transpose_if_needed(bad_img) is bad_img  # type: ignore[arg-type]

    # is_media_position_only_tick: zero-alloc in-place attribute comparison
    s1 = SimpleNamespace(
        domain="media_player",
        state="playing",
        attributes={
            "media_title": "Track",
            "media_position": 10.0,
            "volume_level": 0.5,
        },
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
    for other_attrs, expected_tick in (
        (s2_tick.attributes, True),
        ({"media_title": "Track", "media_position": 15.0, "volume_level": 0.6}, False),
        ({"media_title": "Track", "volume_level": 0.5, "media_artist": "New"}, False),
        ({"media_title": "Track"}, False),
    ):
        s_other = SimpleNamespace(domain="media_player", state="playing", attributes=other_attrs)
        assert is_media_position_only_tick(s1, s_other) is expected_tick  # type: ignore[arg-type]


async def test_wallpapers_singleflight_crop_cache_and_ws_delete_cascade(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover photo singleflight, crop cache bust, tmp sweep, 0-dim repair, WS import/delete cascade."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    created_ids: list[str] = []
    try:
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
        req_url = (
            f"/api/latter/wallpaper/{coord.device_slug}"
            f"?src={pid}&w=240&h=240&shape=square&mode=wallpaper&sig={sig}"
        )
        with monkeypatch.context() as mp:
            mp.setattr(wallpaper_views, "_transcode_photo_to_baseline_jpeg", _slow_transcode)
            r1, r2 = await asyncio.gather(
                wp_view.get(make_mock_request(req_url), coord.device_slug),
                wp_view.get(make_mock_request(req_url), coord.device_slug),
            )
            assert r1.status == 200
            assert r2.status == 200
            assert transcode_calls == 1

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
        assert (repaired.width, repaired.height) == (400, 300)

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
        assert conn.errors
        assert conn.errors[-1][1] == "invalid_format"
        assert all(c.name != "Should Not Exist" for c in get_photo_library_snapshot(hass).collections)

        col_a = create_collection(hass, "Trips")
        col_b = create_collection(hass, "Favorites")
        res_imp1 = await async_import_media_photos(
            hass,
            hass.config.media_dirs,
            "local",
            ["lake.jpg"],
            collection_id=col_a["id"],
        )
        assert res_imp1["imported"] == 1
        lake_id = res_imp1["photos"][0]["id"]
        created_ids.append(lake_id)

        res_imp2 = await async_import_media_photos(
            hass,
            hass.config.media_dirs,
            "local",
            ["lake.jpg"],
            collection_id=col_b["id"],
        )
        assert res_imp2["imported"] == 0
        assert res_imp2["skipped"] == 1
        assert res_imp2["tagged_duplicates"] == 1
        lake_rec = get_photo_library_snapshot(hass).photos.get(lake_id)
        assert lake_rec is not None
        assert col_b["id"] in lake_rec.collections

        # Deleting a photo resets wallpaper_cycle_minutes=0 on single-photo devices and device_groups
        coord.prefs.update_device_config(
            {
                **coord.device_data,
                CONF_WALLPAPER_MODE: "single",
                CONF_WALLPAPER_SOURCE: pid,
                CONF_WALLPAPER_CYCLE_MINUTES: 15,
            }
        )
        get_global_config(hass)[CONF_DEVICE_GROUPS] = [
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
        for cfg_target in (
            coord.device_data,
            next(
                g["device_config"]
                for g in get_global_config(hass)[CONF_DEVICE_GROUPS]
                if g["id"] == "bedside"
            ),
        ):
            assert cfg_target[CONF_WALLPAPER_MODE] == "off"
            assert cfg_target[CONF_WALLPAPER_SOURCE] == ""
            assert cfg_target[CONF_WALLPAPER_CYCLE_MINUTES] == 0
    finally:
        for pid in created_ids:
            delete_photo(hass, pid)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# System Hub, Feeds, Store/Import Edge Cases, Device Groups, Identity, Backup
# ---------------------------------------------------------------------------


async def test_hub_sync_helpers_rotation_listeners_and_fallbacks(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover system_hub helpers, HMAC rotation, sky/weather listeners, periodic timers, and error paths."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    for raw_hr, fallback_hr, expected_hr in (
        (True, 22, 22),
        (None, 22, 22),
        ("bad_hour", 7, 7),
        (object(), 7, 7),
        (25, 7, 1),
    ):
        assert system_hub._safe_hour(raw_hr, fallback_hr) == expected_hr

    for hr, start_hr, end_hr, expected_in in (
        (5, 8, 8, False),
        (10, 8, 12, True),
        (14, 8, 12, False),
    ):
        assert system_hub._is_hour_in_bedtime_window(hr, start_hr, end_hr) is expected_in

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None

    sys_obj.url_signer = None
    assert sys_obj.url_signer is not None

    old_secret = sys_obj.hmac_secret
    await sys_obj.async_rotate_hmac_secret()
    assert sys_obj.hmac_secret != old_secret
    assert hub_registry.get_domain_data(hass).hmac_secret == sys_obj.hmac_secret
    assert sys_obj.config["hmac_secret_hex"] == sys_obj.hmac_secret.hex()

    sys_obj._bedtime_sched_trackers.clear()
    sys_obj.seed_bedtime_schedule_trackers()
    assert coord.subentry_id in sys_obj._bedtime_sched_trackers
    assert "sub_tag" not in sys_obj._bedtime_sched_trackers
    seeded_snapshot = sys_obj._bedtime_sched_trackers[coord.subentry_id]
    sys_obj.seed_bedtime_schedule_trackers()
    assert sys_obj._bedtime_sched_trackers[coord.subentry_id] == seeded_snapshot

    sys_obj._bedtime_sched_trackers["stale_removed_sub"] = (True, 22, 7, False)
    await sys_obj.async_evaluate_bedtime_schedules()
    assert "stale_removed_sub" not in sys_obj._bedtime_sched_trackers

    hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE, {})
    await hass.async_block_till_done()

    sys_obj.config[CONF_WEATHER_ENTITY] = "weather.home"
    sys_obj.bind_feed_listeners()
    assert sys_obj._tracked_weather_entity == "weather.home"
    hass.states.async_set("weather.home", "cloudy", {"temperature": 66, "humidity": 55})
    await hass.async_block_till_done()
    assert sys_obj.weather_loaded is True

    sys_obj._handle_sky_state_change()
    hass.states.async_set(
        "sun.sun",
        "below_horizon",
        {"elevation": -14.2, "azimuth": 265.0, "next_rising": "2026-11-24T14:00:00Z"},
    )
    await hass.async_block_till_done()
    assert sys_obj.weather_snapshot is not None
    assert sys_obj.weather_snapshot[1]["sun_state"] == "below_horizon"
    assert coord.domain_cache.weather_attributes["sun_state"] == "below_horizon"

    sys_obj.config[CONF_WEATHER_ENTITY] = "weather.missing_station"
    sys_obj.bind_feed_listeners()
    assert sys_obj._tracked_weather_entity == "weather.missing_station"
    await sys_obj.async_refresh_weather_forecast()
    assert sys_obj.weather_snapshot is not None
    assert sys_obj.weather_snapshot[1]["condition"] == ""
    assert coord.domain_cache.weather_attributes["weather_entity"] == ""
    await sys_obj.async_refresh_weather_forecast(coalesce=True)

    prev_cal_mono = 123.45
    sys_obj._calendar_last_fetch_mono = prev_cal_mono

    async def _raise_cal(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("calendar fetch failure")

    with monkeypatch.context() as mp:
        mp.setattr(system_hub, "async_fetch_raw_calendar_events", _raise_cal)
        with pytest.raises(RuntimeError, match="calendar fetch failure"):
            await sys_obj.async_refresh_calendar_agenda(days=30, coalesce=False)
    assert sys_obj._calendar_last_fetch_mono == prev_cal_mono

    rev_before = hub_registry.get_system_config_rev(hass)
    same_cfg, changed_empty = await hub_registry.async_save_global_config(hass, {})
    assert same_cfg is sys_obj.config
    assert changed_empty == set()
    assert hub_registry.get_system_config_rev(hass) == rev_before

    sys_obj._spawn_task(asyncio.sleep(60), "latter_test_cancel_task")
    assert sys_obj._background_tasks
    spawned_tasks = list(sys_obj._background_tasks)
    sys_obj.async_cleanup_feeds()
    await asyncio.sleep(0)
    assert all(t.cancelled() or t.done() for t in spawned_tasks)

    captured_timers: list[Any] = []
    real_track_interval = system_hub.async_track_time_interval

    def _capture_interval(h: Any, action: Any, interval: timedelta) -> Any:
        captured_timers.append(action)
        return real_track_interval(h, action, interval)

    with monkeypatch.context() as mp:
        mp.setattr(system_hub, "async_track_time_interval", _capture_interval)
        sys_obj.bind_feed_listeners()
    assert len(captured_timers) == 1
    now_dt = dt_util.utcnow()
    for cb in captured_timers:
        await cb(now_dt)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_feeds_parsing_weather_calendar_and_coordinator_fallbacks(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover feeds.py parsing edge cases, weather forecasts, calendar dedup/caps, and standalone fallbacks."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    assert protocol_codec_mod.parse_opt_float("not-a-float") is None
    assert protocol_codec_mod.parse_opt_float(object()) is None
    assert feeds_mod._resolve_hass_temp_unit(None, "unknown_unit") == ""

    hass.states.async_set("sensor.moon_phase", "full_moon")
    assert feeds_mod.read_sun_and_moon_fields(hass)["moon_phase"] == "full_moon"

    now_local = dt_util.now()
    tz = now_local.tzinfo
    start_dt = datetime(2026, 11, 23, 14, 30, tzinfo=tz)
    assert feeds_mod._compute_timed_event_end(start_dt, date(2026, 11, 23), 870, "invalid-end") == (
        date(2026, 11, 23),
        930,
    )
    next_midnight = datetime(2026, 11, 24, 0, 0, 0, tzinfo=tz).isoformat()
    assert feeds_mod._compute_timed_event_end(start_dt, date(2026, 11, 23), 870, next_midnight) == (
        date(2026, 11, 23),
        1440,
    )
    assert feeds_mod._compute_all_day_event_end(date(2026, 11, 23), "2026-11-25") == date(2026, 11, 24)
    assert feeds_mod._compute_all_day_event_end(
        date(2026, 11, 23), datetime(2026, 11, 26, 0, 0, 0, tzinfo=tz).isoformat()
    ) == date(2026, 11, 25)
    assert feeds_mod._compute_all_day_event_end(date(2026, 11, 23), "") == date(2026, 11, 23)

    assert feeds_mod._parse_event_dict({"summary": "No Start"}, "calendar.home", now_local) is None
    assert feeds_mod._parse_event_dict({"start": "not-a-date"}, "calendar.home", now_local) is None
    parsed_all_day = feeds_mod._parse_event_dict(
        {"start": "2026-11-24", "end": "2026-11-26", "summary": "Site Holiday"},
        "calendar.home",
        now_local,
    )
    assert parsed_all_day is not None
    assert parsed_all_day["all_day"] is True
    assert parsed_all_day["start_min"] == -1
    assert parsed_all_day["end_min"] == -1
    assert parsed_all_day["end_ymd"] == "2026-11-25"

    assert (
        await feeds_mod.async_fetch_calendar_window(
            hass, ["calendar.nonexistent"], date(2026, 11, 23), date(2026, 11, 25)
        )
        == []
    )

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    assert await feeds_mod.async_fetch_weather_snapshot(hass, "weather.does_not_exist") is None

    mock_service(
        hass,
        "weather",
        "get_forecasts",
        lambda _call: {
            "weather.home": {
                "forecast": [
                    {
                        "datetime": "2026-11-23T12:00:00+00:00",
                        "condition": "sunny",
                        "temperature": 74.2,
                        "templow": 55.1,
                    },
                    {
                        "datetime": "2026-11-24",
                        "condition": "cloudy",
                        "temperature": 68,
                        "templow": 50,
                    },
                    {
                        "datetime": "bad-timestamp",
                        "condition": "rainy",
                        "temperature": 60,
                        "templow": 45,
                    },
                    "not-a-dict",
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    snap = await feeds_mod.async_fetch_weather_snapshot(hass, "weather.home")
    assert snap is not None
    fc_recs, w_fields = snap
    assert len(fc_recs) == 2
    assert w_fields["high"] == 74.2
    assert w_fields["low"] == 55.1

    hass.states.async_set("calendar.site", "off", {"friendly_name": "Site Calendar"})
    t1 = (dt_util.utcnow() + timedelta(hours=2)).isoformat()
    t2 = (dt_util.utcnow() + timedelta(hours=4)).isoformat()
    t3 = (dt_util.utcnow() + timedelta(hours=6)).isoformat()
    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {
            "calendar.site": {
                "events": [
                    {"summary": "Standup", "start": t1, "uid": "uid-1"},
                    {"summary": "Standup", "start": t1, "uid": "uid-1"},
                    {"summary": "Lunch", "start": t2},
                    {"summary": "Lunch", "start": t2},
                    {"summary": "Wrap Up", "start": t3, "uid": "uid-3"},
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    capped_recs, capped_rows = await feeds_mod.async_fetch_raw_calendar_events(
        hass, ["calendar.site"], days=7, max_events=1
    )
    assert len(capped_recs) == 1
    assert len(capped_rows) == 1

    win_events = await feeds_mod.async_fetch_calendar_window(
        hass,
        ["calendar.site"],
        dt_util.now().date(),
        dt_util.now().date() + timedelta(days=2),
        max_events=2,
    )
    assert [e["summary"] for e in win_events] == ["Standup", "Lunch"]

    # Window prioritization (D-100): cap at 128, keep today/upcoming first, backfill most-recent past
    today_d = dt_util.now().date()
    many_events = [
        {
            "uid": f"past-{i}",
            "summary": f"Past {i}",
            "start": (today_d - timedelta(days=30 - (i // 3))).isoformat(),
            "end": (today_d - timedelta(days=29 - (i // 3))).isoformat(),
        }
        for i in range(80)
    ] + [
        {
            "uid": f"fut-{i}",
            "summary": f"Future {i}",
            "start": (today_d + timedelta(days=i // 3)).isoformat(),
            "end": (today_d + timedelta(days=(i // 3) + 1)).isoformat(),
        }
        for i in range(80)
    ]
    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {"calendar.site": {"events": many_events}},
        supports_response=SupportsResponse.ONLY,
    )
    prio_events = await feeds_mod.async_fetch_calendar_window(
        hass,
        ["calendar.site"],
        today_d - timedelta(days=35),
        today_d + timedelta(days=62),
    )
    assert len(prio_events) == 128
    future_uids = {e["uid"] for e in prio_events if e["uid"].startswith("fut-")}
    past_uids = {e["uid"] for e in prio_events if e["uid"].startswith("past-")}
    assert len(future_uids) == 80
    assert len(past_uids) == 48
    assert "past-79" in past_uids
    assert "past-0" not in past_uids
    assert [e["start_ymd"] for e in prio_events] == sorted(e["start_ymd"] for e in prio_events)

    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {
            "calendar.site": {
                "events": [
                    {
                        "uid": f"e{idx}",
                        "summary": label,
                        "start": (dt_util.now() + timedelta(hours=idx * 2 - 1)).isoformat(),
                        "end": (dt_util.now() + timedelta(hours=idx * 2)).isoformat(),
                    }
                    for idx, label in ((1, "Standup"), (2, "Lunch"), (3, "Wrap"))
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )

    prev_attrs = dict(coord.domain_cache.weather_attributes)
    feeds_mod.apply_coordinator_weather_snapshot(coord, "weather.home", None)
    assert coord.domain_cache.weather_attributes == prev_attrs

    sys_obj.config[CONF_CALENDAR_ENTITIES] = ["calendar.site"]
    sys_obj.config[CONF_WEATHER_ENTITY] = "weather.home"
    popped = sys_obj.coordinators.pop(coord.subentry_id)
    try:
        await feeds_mod.async_refresh_coordinator_calendar(coord, days=30)
        assert len(coord.domain_cache.calendar_events) == 3
        await feeds_mod.async_refresh_coordinator_weather(coord)
        assert coord.domain_cache.weather_attributes["weather_entity"] == "weather.home"
    finally:
        sys_obj.coordinators[coord.subentry_id] = popped

    await feeds_mod.async_refresh_coordinator_calendar(coord, days=7)
    assert len(coord.domain_cache.calendar_events) == 3

    with monkeypatch.context() as mp:
        mp.setattr(feeds_mod, "get_latter_system", lambda _h: None)
        sys_obj.config[CONF_WEATHER_ENTITY] = ""
        await feeds_mod.async_refresh_coordinator_weather(coord)
        assert coord.domain_cache.weather_attributes["weather_entity"] == ""

        sys_obj.config[CONF_WEATHER_ENTITY] = "weather.home"
        await feeds_mod.async_refresh_coordinator_weather(coord)
        assert coord.domain_cache.weather_attributes["weather_entity"] == "weather.home"
        assert coord.domain_cache.weather_attributes["high"] == 74.2

    mock_service(
        hass,
        "weather",
        "get_forecasts",
        lambda _call: {
            "weather.home": {
                "forecast": [
                    {
                        "datetime": f"2026-11-{20 + idx:02d}T12:00:00+00:00",
                        "condition": "sunny",
                        "temperature": 70 + idx,
                        "templow": 50 + idx,
                    }
                    for idx in range(8)
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    site_trunc = get_site_runtime(hass).proto_truncations
    site_trunc.reset()
    snap_8d = await feeds_mod.async_fetch_weather_snapshot(hass, "weather.home")
    assert snap_8d is not None
    assert len(snap_8d[0]) == 5
    assert site_trunc.stats() == {}

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wallpapers_store_models_and_pools_edge_cases(
    hass: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover wallpapers models, store parsing/errors/restore, and pool resolver edge cases in isolation."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    runtime = wp_store.get_photo_library_runtime(hass)
    orig_snap = runtime.snapshot
    orig_root = runtime.loaded_root
    try:
        assert wp_models.normalize_crop(None, True, "not-a-float") == wp_models.PhotoCrop(0.5, 0.5, 1.0)
        assert wp_models.normalize_crop(object(), 0.25, 1.0) == wp_models.PhotoCrop(0.5, 0.25, 1.0)
        with pytest.raises(ValueError, match="invalid dimensions"):
            wp_models.compute_crop_box(0, 100, 200, 200)
        assert wp_models.render_builtin_preset_image("preset:forest_mountains", 720, 720).size == (720, 720)

        raw_cols: list[Any] = [
            "not_a_mapping",
            {"id": "bad_id", "name": "Bad"},
            {"id": "col_aaaa", "name": "First"},
            {"id": "col_aaaa", "name": "Duplicate"},
            *[{"id": f"col_{i:04d}", "name": f"Col {i}"} for i in range(wp_models.MAX_COLLECTIONS + 5)],
        ]
        parsed_cols, valid_cids, col_changed = wp_store._parse_raw_collections(raw_cols)
        assert col_changed is True
        assert len(parsed_cols) == wp_models.MAX_COLLECTIONS
        assert "col_aaaa" in valid_cids

        root = wp_models.get_wallpaper_root(hass)
        orig_dir = wp_store.originals_dir(root)
        orig_dir.mkdir(parents=True, exist_ok=True)
        valid_jpg = orig_dir / "good_1234.jpg"
        valid_jpg.write_bytes(make_jpeg_bytes(120, 90))
        corrupt_jpg = orig_dir / "bad_5678.jpg"
        corrupt_jpg.write_bytes(b"corrupt-jpeg-data")

        assert wp_store._parse_indexed_photo_entry("bad_id", {}, valid_jpg, set()) == (
            None,
            True,
        )
        rec_good, changed_good = wp_store._parse_indexed_photo_entry(
            "photo:good_1234",
            {"width": "bad", "height": "bad", "source_kind": "unsupported_kind"},
            valid_jpg,
            set(),
        )
        assert rec_good is not None
        assert changed_good is True
        assert (rec_good.width, rec_good.height) == (120, 90)
        assert rec_good.source_kind == "upload"

        rec_corrupt, changed_corrupt = wp_store._parse_indexed_photo_entry(
            "photo:bad_5678",
            {"width": "bad", "height": "bad"},
            corrupt_jpg,
            set(),
        )
        assert rec_corrupt is not None
        assert changed_corrupt is True
        assert (rec_corrupt.width, rec_corrupt.height) == (
            wp_store._DEFAULT_FALLBACK_DIM,
            wp_store._DEFAULT_FALLBACK_DIM,
        )
        assert wp_store._adopt_orphan_original("photo:bad_5678", corrupt_jpg) is None

        pcols, pchanged = wp_store._parse_preset_collections(
            {
                "preset:unknown_id": ["col_aaaa"],
                "preset:forest_mountains": "not_a_list",
            },
            {"col_aaaa"},
        )
        assert pcols == {}
        assert pchanged is True

        (root / wp_models.INDEX_FILENAME).write_text("{malformed-json", encoding="utf-8")
        with monkeypatch.context() as mp:

            def _raise_oserror(*_a: Any, **_kw: Any) -> None:
                raise OSError("read-only fs")

            mp.setattr(wp_store, "_write_index_atomic", _raise_oserror)
            loaded = wp_store._load_photo_library_sync(runtime, root)
            assert "photo:good_1234" in loaded.photos
            assert "photo:bad_5678" not in loaded.photos

        alt_root = tmp_path / "alt_wallpapers"
        alt_root.mkdir(parents=True, exist_ok=True)
        with runtime.lock:
            assert wp_store.ensure_loaded_locked(runtime, alt_root).photos == {}

        corrupt_jpg.unlink(missing_ok=True)
        valid_jpg.unlink(missing_ok=True)
        (root / wp_models.INDEX_FILENAME).unlink(missing_ok=True)
        wp_store._load_photo_library_sync(runtime, root)

        zero_dim_jpg = tmp_path / "zero_dim.jpg"
        zero_dim_jpg.write_bytes(make_jpeg_bytes(40, 40))
        with monkeypatch.context() as mp:
            mp.setattr(
                wp_store,
                "exif_transpose_if_needed",
                lambda _im: Image.new("RGB", (0, 0)),
            )
            with pytest.raises(ValueError, match="Invalid image dimensions"):
                wp_store.encode_original_jpeg_file(zero_dim_jpg)

        tokens = iter(["deadbeef", "cafebabe1234"])
        with monkeypatch.context() as mp:
            mp.setattr(wp_store.secrets, "token_hex", lambda _n: next(tokens))
            pid_minted, fname_minted = wp_store.mint_unique_photo_id(
                "scene", {"photo:scene_deadbeef": object()}
            )
        assert pid_minted == "photo:img_cafebabe1234"
        assert fname_minted == "img_cafebabe1234.jpg"

        with pytest.raises(ValueError, match="Collection name is required"):
            wp_store.create_collection(hass, "   ")
        col1 = wp_store.create_collection(hass, "Nature")
        col_tokens = iter([col1["id"].removeprefix("col_"), "1234abcd", "99887766"])
        with monkeypatch.context() as mp:
            mp.setattr(wp_store.secrets, "token_hex", lambda _n: next(col_tokens, "fallback"))
            assert wp_store.create_collection(hass, "City")["id"] == "col_1234abcd"
        with pytest.raises(ValueError, match="Collection name is required"):
            wp_store.rename_collection(hass, col1["id"], "   ")

        with pytest.raises(ValueError, match="Empty photo upload"):
            save_test_photo_bytes(hass, "a.jpg", b"")
        with pytest.raises(ValueError, match="15 MB"):
            save_test_photo_bytes(hass, "huge.jpg", b"x" * (wp_models.MAX_WALLPAPER_UPLOAD_BYTES + 1))
        with pytest.raises(ValueError, match="Unknown collection"):
            save_test_photo_bytes(hass, "ok.jpg", make_jpeg_bytes(80, 60), collection_id="col_missing")

        uploaded = save_test_photo_bytes(
            hass, "harbor.jpg", make_jpeg_bytes(160, 120), collection_id=col1["id"]
        )
        pid = uploaded["id"]

        with pytest.raises(ValueError, match="Unknown collection"):
            wp_store.update_photo_metadata(hass, pid, collections=["", "col_nope"])
        with pytest.raises(ValueError, match="Photo name cannot be empty"):
            wp_store.update_photo_metadata(hass, pid, name="   ")

        wp_store.update_photo_metadata(hass, "preset:forest_mountains", collections=[col1["id"]])
        assert (
            wp_store.update_photo_metadata(hass, "preset:forest_mountains", collections=[])["collections"]
            == []
        )

        assert wp_store.bulk_update_photos(hass, []) == {
            "updated": 0,
            "deleted_ids": [],
        }
        with pytest.raises(ValueError, match="Unknown collection"):
            wp_store.bulk_update_photos(hass, [pid], remove_collection="col_nope")
        wp_store.update_photo_metadata(hass, "preset:ocean_waves", collections=[col1["id"]])
        bulk_rem = wp_store.bulk_update_photos(
            hass, [pid, "preset:ocean_waves"], remove_collection=col1["id"]
        )
        assert bulk_rem["updated"] == 2
        assert "preset:ocean_waves" not in wp_store.get_photo_library_snapshot(hass).preset_collections

        wp_store.update_photo_metadata(hass, pid, collections=[col1["id"]])
        wp_store.update_photo_metadata(hass, "preset:ocean_waves", collections=[col1["id"]])
        wp_store.restore_photo_library_metadata(
            hass,
            collections_in=None,
            photo_metadata_in={
                "photo:ghost_9999": {"name": "Ghost"},
                pid: {"name": "Harbor View", "crop": {"x": 0.2, "y": 0.8, "zoom": 2.0}},
            },
            preset_collections_in=None,
        )
        snap_after = wp_store.get_photo_library_snapshot(hass)
        assert snap_after.photos[pid].crop == wp_models.PhotoCrop(0.2, 0.8, 2.0)
        assert snap_after.preset_collections["preset:ocean_waves"] == (col1["id"],)

        wp_store.restore_photo_library_metadata(
            hass, collections_in=[], photo_metadata_in=None, preset_collections_in=None
        )
        snap_pruned = wp_store.get_photo_library_snapshot(hass)
        assert snap_pruned.photos[pid].collections == ()
        assert dict(snap_pruned.preset_collections) == {}

        full_cols = tuple(
            wp_models.PhotoCollectionRecord(id=f"col_{i:04d}", name=f"Album {i}")
            for i in range(wp_models.MAX_COLLECTIONS)
        )
        with runtime.lock:
            wp_store.commit_snapshot_locked(
                runtime, root, wp_models.PhotoLibrarySnapshot(collections=full_cols)
            )
        with pytest.raises(ValueError, match=f"At most {wp_models.MAX_COLLECTIONS}"):
            wp_store.create_collection(hass, "One Too Many")

        runtime.snapshot = wp_models.PhotoLibrarySnapshot(photo_order=("photo:missing_9999",))
        catalog = wp_pools.browse_photo_library(hass, "pocket")["items"]
        assert all(item["id"] != "photo:missing_9999" for item in catalog)
        assert wp_pools.resolve_photo_pool("collection", "", "", [], include_dynamic=True, hass=hass) == []
        assert (
            wp_pools.resolve_photo_pool("collection", "", "col_unknown", [], include_dynamic=True, hass=hass)
            == []
        )
        assert wp_pools.resolve_photo_pool("bogus_mode", "", "", [], include_dynamic=True, hass=hass) == []
    finally:
        runtime.snapshot = orig_snap
        runtime.loaded_root = orig_root


async def test_wallpapers_media_import_and_runtime_save_edge_cases(
    hass: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover media_import path normalization, symlink/stat/read errors, staged cleanup, and 45s runtime delay."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path / "cfg"))
    runtime = wp_store.get_photo_library_runtime(hass)
    orig_snap = runtime.snapshot
    orig_root = runtime.loaded_root
    try:
        wp_root = wp_models.get_wallpaper_root(hass)
        wp_store._load_photo_library_sync(runtime, wp_root)

        assert wp_import._normalize_media_relpath("/etc/passwd") is None
        assert wp_import._normalize_media_relpath("a\x00b.jpg") is None
        assert wp_import._normalize_media_relpath("album//./shot.jpg") == "album/shot.jpg"

        media_dir = tmp_path / "media_local"
        media_dir.mkdir(parents=True)
        valid_bytes = make_jpeg_bytes(100, 80, (40, 180, 90))
        (media_dir / "valid.jpg").write_bytes(valid_bytes)
        (media_dir / "empty.jpg").write_bytes(b"")
        (media_dir / "corrupt.jpg").write_bytes(b"not-a-jpeg")
        (media_dir / "stat_fail.jpg").write_bytes(valid_bytes)
        (media_dir / "read_fail.jpg").write_bytes(valid_bytes)
        (media_dir / "nested_album").mkdir(parents=True, exist_ok=True)
        outside_file = tmp_path / "outside_escape.jpg"
        outside_file.write_bytes(valid_bytes)

        media_dirs = {"local": str(media_dir)}
        assert wp_import.resolve_media_path(media_dirs, "local", "does_not_exist.jpg") is None

        empty_res = wp_import.list_media_folder_sync({"missing": str(tmp_path / "no_such_dir")})
        assert empty_res["roots"] == []
        assert empty_res["images"] == []

        orig_scandir = wp_import.os.scandir
        orig_resolve = Path.resolve

        class _WrappedEntry:
            def __init__(self, inner: os.DirEntry[str], *, force_symlink: bool = False) -> None:
                self._inner = inner
                self.name = inner.name
                self.path = inner.path
                self._force_symlink = force_symlink

            def is_symlink(self) -> bool:
                return self._force_symlink or self._inner.is_symlink()

            def is_dir(self, *, follow_symlinks: bool = True) -> bool:
                return self._inner.is_dir(follow_symlinks=follow_symlinks)

            def is_file(self, *, follow_symlinks: bool = True) -> bool:
                return self._inner.is_file(follow_symlinks=follow_symlinks)

            def stat(self, *, follow_symlinks: bool = True) -> os.stat_result:
                if self.name == "stat_fail.jpg":
                    raise OSError("stat denied")
                return self._inner.stat(follow_symlinks=follow_symlinks)

        class _WrappedScandir:
            def __init__(self, path: os.PathLike[str] | str) -> None:
                self._cm = orig_scandir(path)

            def __enter__(self) -> list[_WrappedEntry]:
                return [
                    _WrappedEntry(
                        e,
                        force_symlink=(e.name in ("corrupt.jpg", "nested_album", "read_fail.jpg")),
                    )
                    for e in self._cm.__enter__()
                ]

            def __exit__(self, *args: Any) -> None:
                self._cm.__exit__(*args)

        def _flaky_resolve(self: Path, strict: bool = False) -> Path:
            if strict and self.name == "corrupt.jpg":
                raise OSError("broken link simulated")
            if strict and self.name == "read_fail.jpg":
                return outside_file.resolve()
            return orig_resolve(self, strict=strict)

        with monkeypatch.context() as mp:
            mp.setattr(wp_import.os, "scandir", lambda p: _WrappedScandir(p))
            mp.setattr(Path, "resolve", _flaky_resolve)
            listed = wp_import.list_media_folder_sync(media_dirs, "local", "")
        listed_names = [im["name"] for im in listed["images"]]
        assert "valid.jpg" in listed_names
        for blocked_name in ("stat_fail.jpg", "corrupt.jpg", "read_fail.jpg"):
            assert blocked_name not in listed_names
        assert "nested_album" in [f["name"] for f in listed["folders"]]

        with pytest.raises(ValueError, match="does not exist or is outside"):
            wp_import.list_media_folder_sync(media_dirs, "local", "valid.jpg")

        assert wp_import._validate_media_import_source(media_dirs, "local", "empty.jpg") == (
            None,
            "Empty file",
        )
        with monkeypatch.context() as mp:
            mp.setattr(wp_import, "MAX_WALLPAPER_UPLOAD_BYTES", 10)
            assert wp_import._validate_media_import_source(media_dirs, "local", "valid.jpg") == (
                None,
                "File exceeds 15 MB limit",
            )

        orig_stat = Path.stat

        def _fail_stat(self: Path, *, follow_symlinks: bool = True) -> os.stat_result:
            if self.name == "read_fail.jpg":
                raise OSError("disk read failed")
            return orig_stat(self, follow_symlinks=follow_symlinks)

        with monkeypatch.context() as mp:
            mp.setattr(Path, "stat", _fail_stat)
            assert wp_import._validate_media_import_source(media_dirs, "local", "read_fail.jpg") == (
                None,
                "disk read failed",
            )

        with pytest.raises(ValueError, match="Unknown media folder root"):
            await wp_import.async_import_media_photos(hass, media_dirs, "bogus", ["valid.jpg"])
        assert await wp_import.async_import_media_photos(hass, media_dirs, "local", []) == {
            "imported": 0,
            "skipped": 0,
            "tagged_duplicates": 0,
            "failed": [],
            "photos": [],
        }
        corrupt_res = await wp_import.async_import_media_photos(hass, media_dirs, "local", ["corrupt.jpg"])
        assert corrupt_res["imported"] == 0
        assert corrupt_res["failed"][0]["error"].startswith("Invalid image:")

        col_a = wp_store.create_collection(hass, "Season A")
        first_imp = await wp_import.async_import_media_photos(
            hass,
            media_dirs,
            "local",
            ["valid.jpg"],
            collection_id=col_a["id"],
            deduplicate=True,
        )
        assert first_imp["imported"] == 1
        imported_pid = first_imp["photos"][0]["id"]

        orig_dir = wp_store.originals_dir(wp_root)
        staged_orphan = wp_import._stage_encoded_original(orig_dir, valid_bytes)
        assert staged_orphan.is_file()
        with pytest.raises(ValueError, match="Unknown collection"):
            wp_import._commit_prepared_media_batch(
                runtime,
                wp_root,
                "local",
                "col_nope",
                True,
                [
                    (
                        "valid.jpg",
                        "valid.jpg",
                        media_dir / "valid.jpg",
                        "sha_x",
                        (staged_orphan, 100, 80),
                    )
                ],
            )
        assert not staged_orphan.exists()

        valid_sha = wp_store.get_photo_library_snapshot(hass).photos[imported_pid].content_sha256
        staged_dup = wp_import._stage_encoded_original(orig_dir, valid_bytes)
        imp_dup, skip_dup, tagged_dup, _, _ = wp_import._commit_prepared_media_batch(
            runtime,
            wp_root,
            "local",
            col_a["id"],
            True,
            [
                (
                    "valid.jpg",
                    "valid.jpg",
                    media_dir / "valid.jpg",
                    valid_sha,
                    (staged_dup, 100, 80),
                )
            ],
        )
        assert (imp_dup, skip_dup, tagged_dup) == (0, 1, 0)
        assert not staged_dup.exists()

        with monkeypatch.context() as mp:

            def _fail_replace(_src: Any, _dst: Any) -> None:
                raise OSError("rename failed")

            mp.setattr(wp_import.os, "replace", _fail_replace)
            with pytest.raises(OSError, match="rename failed"):
                wp_import._stage_encoded_original(orig_dir, valid_bytes)
        assert [p.name for p in orig_dir.iterdir() if p.name.startswith(".")] == []

        fresh_path = media_dir / "late_decode.jpg"
        fresh_path.write_bytes(make_jpeg_bytes(90, 90, (200, 60, 120)))
        imp_cnt, skip_cnt, tagged_cnt, commit_fails, created = wp_import._commit_prepared_media_batch(
            runtime,
            wp_root,
            "local",
            col_a["id"],
            True,
            [
                (
                    "late_decode.jpg",
                    "late_decode.jpg",
                    fresh_path,
                    "sha_fresh_1",
                    None,
                ),
                (
                    "corrupt.jpg",
                    "corrupt.jpg",
                    media_dir / "corrupt.jpg",
                    "sha_corrupt_1",
                    None,
                ),
            ],
        )
        assert (imp_cnt, skip_cnt, tagged_cnt) == (1, 0, 0)
        assert len(created) == 1
        assert len(commit_fails) == 1
        assert commit_fails[0]["path"] == "corrupt.jpg"

        # LatterDeviceRuntime.schedule_save uses 45s delay and deduplicates unchanged snapshots
        assert coordinator_runtime.RUNTIME_SAVE_DELAY_SECONDS == 45.0
        rt_store = coordinator_runtime.LatterDeviceRuntime(hass, "sub_delay_test")
        delay_calls: list[float] = []
        flush_calls: list[dict[str, Any]] = []

        def _spy_delay_save(_fn: Any, *, delay: float) -> None:
            delay_calls.append(delay)

        async def _spy_save(data: dict[str, Any]) -> None:
            flush_calls.append(dict(data))

        with monkeypatch.context() as mp:
            mp.setattr(rt_store.store, "async_delay_save", _spy_delay_save)
            mp.setattr(rt_store.store, "async_save", _spy_save)
            rt_store.schedule_save(lambda: {"k": 1})
            rt_store.schedule_save(lambda: {"k": 1})
            rt_store.schedule_save(lambda: {"k": 2})
            await rt_store.async_flush({"k": 3})
        assert delay_calls == [45.0, 45.0]
        assert flush_calls == [{"k": 3}]
    finally:
        runtime.snapshot = orig_snap
        runtime.loaded_root = orig_root


async def test_device_groups_and_config_defaults_edge_cases(
    hass: Any, make_esphome_device: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover config_defaults and groups/device_groups hardware traits, matching, batch apply, and reset errors."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    hw_bad_int = config_defaults.compute_hardware_defaults(
        {
            "w": 466,
            "h": 466,
            "stationary": "not_an_int",
            "battery": 1,
            "shape": "circle",
        }
    )
    assert hw_bad_int[CONF_DEVICE_GROUP] == "pocket_carry"

    hw_slots = config_defaults.compute_hardware_defaults({})
    assert hw_slots[CONF_DEVICE_GROUP] == "handhelds"

    merged_ma = config_defaults.merge_device_option_defaults(
        hw_slots,
        None,
        (),
        default_speaker="media_player.spk",
        ma_player_entity="media_player.ma_spk",
    )
    assert merged_ma[CONF_MA_PLAYER_ENTITY] == "media_player.ma_spk"

    assert (
        config_defaults.build_ble_tag_data(
            {"name": "ESPHome   Device", CONF_BLE_TARGET_ADDRESS: "AA:BB:CC:DD:EE:10"}
        )
        is None
    )
    ble_norm = config_defaults.build_ble_tag_data(
        {
            "name": "Key Fob",
            CONF_BLE_TARGET_ADDRESS: "AA:BB:CC:DD:EE:10",
            CONF_BLE_CATEGORY: "unsupported_cat",
        }
    )
    assert ble_norm is not None
    assert ble_norm[CONF_BLE_CATEGORY] == DEFAULT_BLE_CATEGORY

    assert protocol_codec_mod.parse_bool("yes") is True
    assert protocol_codec_mod.parse_bool("off") is False

    def _raising_norm(_raw: object) -> str:
        raise ValueError("bad csv")

    assert device_groups._safe_norm_csv("bad", _raising_norm, "fallback_csv") == "fallback_csv"
    for cfg_in, key_name, expected_val in (
        (
            {
                CONF_BROADCAST_SPEAKER_ENTITIES: [
                    "media_player.a",
                    "light.b",
                    "media_player.a",
                    "media_player.c",
                ]
            },
            CONF_BROADCAST_SPEAKER_ENTITIES,
            ["media_player.a", "media_player.c"],
        ),
        ({CONF_WALLPAPER_CYCLE_MINUTES: "bad"}, CONF_WALLPAPER_CYCLE_MINUTES, 0),
        (
            {CONF_SCREENSAVER_CYCLE_MINUTES: "bad"},
            CONF_SCREENSAVER_CYCLE_MINUTES,
            DEFAULT_SCREENSAVER_CYCLE_MINUTES,
        ),
        ({CONF_SCREENSAVER_SHUFFLE: "true"}, CONF_SCREENSAVER_SHUFFLE, True),
        ({CONF_AREA_FOLLOW_DWELL_S: "bad"}, CONF_AREA_FOLLOW_DWELL_S, 10),
        ({"custom_extra": 99}, "custom_extra", 99),
    ):
        assert device_groups.resolve_behavior_key_value(cfg_in, key_name) == expected_val
    assert device_groups._same_control_val("on", True) is True
    assert device_groups._same_control_val("off", False) is True

    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    esp_pocket, mac_pocket = make_esphome_device(
        hass,
        slug="pocket_dev",
        mac="aa:bb:cc:dd:ee:01",
        name="Pocket Dev",
        shape="circle",
    )
    esp_square, mac_square = make_esphome_device(
        hass,
        slug="square_panel",
        mac="aa:bb:cc:dd:ee:02",
        name="Square Panel",
        shape="square",
        stationary=1,
    )

    entry = add_mock_entry(
        hass,
        entry_id="entry_groups_cov",
        domain=DOMAIN,
        title="Latter",
        unique_id=DOMAIN,
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_pocket.id,
                    "mac": mac_pocket,
                    CONF_DEVICE_SLUG: "pocket_dev",
                    CONF_DEFAULT_AREA: "living_room",
                    CONF_DEFAULT_SPEAKER: "media_player.pocket_dev_music",
                    CONF_WALLPAPER_MODE: "single",
                    CONF_WALLPAPER_SOURCE: "preset:forest_mountains",
                    CONF_THEME_COLOR_HEX: "#112233",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Pocket Dev",
                unique_id=f"{DOMAIN}_{mac_pocket}",
                subentry_id="sub_pocket",
            ),
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_square.id,
                    "mac": mac_square,
                    CONF_DEVICE_SLUG: "square_panel",
                    CONF_DEFAULT_AREA: "living_room",
                    CONF_DEFAULT_SPEAKER: "media_player.square_panel_music",
                    "clock_face": "minimal_digital",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Square Panel",
                unique_id=f"{DOMAIN}_{mac_square}",
                subentry_id="sub_square",
            ),
            make_subentry_dict(
                {
                    CONF_DEVICE_SLUG: "keys_tag",
                    CONF_BLE_TARGET_ADDRESS: "11:22:33:44:55:66",
                },
                subentry_type=SUBENTRY_BLE_TAG,
                title="Keys Tag",
                unique_id="tag_keys",
                subentry_id="sub_tag",
            ),
        ],
    )
    await seed_device_hello_manifest(hass, "sub_pocket", get_test_manifest(hass, esp_pocket.id))
    await seed_device_hello_manifest(hass, "sub_square", get_test_manifest(hass, esp_square.id))
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await flush_debouncers(hass)

    sys_obj = entry.runtime_data
    pocket_coord = sys_obj.coordinators["sub_pocket"]
    square_coord = sys_obj.coordinators["sub_square"]
    tag_coord = sys_obj.coordinators["sub_tag"]

    assert device_groups.coordinator_supports_pref(tag_coord, DEVICE_PREF_SPECS[0]) is False
    assert device_groups.coordinator_supports_group_key(tag_coord, "alert_volume") is False
    future_spec = DevicePrefSpec(
        key="future_pref",
        label="Future",
        domain="switch",
        default=False,
        section="general",
        capability=cast(Any, "unmapped_cap"),
        group_tier="behavior",
    )
    assert device_groups.coordinator_supports_pref(pocket_coord, future_spec) is True

    sys_obj.config[CONF_DEVICE_GROUPS] = [
        "corrupt_item",
        {"id": DEFAULT_DEVICE_GROUP, "name": "Custom"},
        {"id": "retired_builtin", "builtin": True, "name": "Retired"},
        {"id": "custom_alpha", "name": "Alpha", "device_config": {"alert_volume": 50}},
    ]
    group_ids = [g["id"] for g in device_groups.get_device_groups(hass)]
    assert "retired_builtin" not in group_ids
    assert "custom_alpha" in group_ids

    seeded_sq: dict[str, Any] = {
        "id": "sq_display_grp",
        "name": "Square Display",
        "include_display": True,
        "include_interface": True,
        "device_config": {},
    }
    device_groups.seed_group_baseline_from_coordinator(seeded_sq, square_coord)
    seeded_pk: dict[str, Any] = {
        "id": "pk_display_grp",
        "name": "Pocket Display",
        "include_display": True,
        "include_interface": False,
        "device_config": {},
    }
    device_groups.seed_group_baseline_from_coordinator(seeded_pk, pocket_coord)
    assert seeded_pk["device_config"][CONF_WALLPAPER_SOURCE] == "preset:forest_mountains"
    assert seeded_pk["device_config"][CONF_THEME_COLOR_HEX] == "#112233"

    seeded_sq["device_config"]["clock_face"] = "minimal_digital"
    assert (
        device_groups.device_matches_group_baseline(
            hass, square_coord, groups=[seeded_sq], group_id="sq_display_grp"
        )
        is True
    )
    assert device_groups.device_matches_group_baseline(hass, tag_coord) is False
    assert device_groups.device_matches_group_baseline(hass, pocket_coord, group_id="custom") is False
    assert device_groups.device_matches_group_baseline(hass, pocket_coord, group_id="missing_grp") is False

    sq_updates = device_groups._collect_coordinator_group_updates(
        square_coord,
        {**square_coord.device_data, "clock_face": "hybrid_ring"},
        {"clock_face": "chronograph"},
        ("clock_face",),
    )
    assert sq_updates["clock_face"] == "chronograph"

    recorded_wp: list[str] = []
    plain_target = SimpleNamespace(
        visuals=SimpleNamespace(current_wallpaper="", set_configured_wallpaper_source=recorded_wp.append)
    )
    device_groups._apply_wallpaper_override_and_timers(
        plain_target, {CONF_WALLPAPER_SOURCE: "preset:ocean_waves"}, wp_override=True
    )
    assert recorded_wp == ["preset:ocean_waves"]

    apply_res = await device_groups.async_apply_group_baseline_to_coordinators(
        seeded_pk, [tag_coord, pocket_coord]
    )
    assert apply_res["updated_devices"] == 1

    with monkeypatch.context() as mp:
        mp.setattr(device_groups, "clean_device_settings", lambda *_a, **_kw: {})
        bad_grp = {
            **seeded_pk,
            "device_config": {
                **seeded_pk["device_config"],
                "tap_to_wake": "single_tap",
            },
        }
        with pytest.raises(ValueError, match="no valid device settings"):
            await device_groups.async_apply_group_baseline_to_coordinators(bad_grp, [pocket_coord])

    await device_groups.async_reset_device(hass, tag_coord, device_settings=False, latter_options=True)
    assert tag_coord.device_slug == "keys_tag"

    hass.services.async_remove("esphome", "pocket_dev_latter_factory_reset")
    with pytest.raises(ServiceValidationError):
        await device_groups.async_reset_device(hass, pocket_coord, device_settings=True, latter_options=False)

    reset_calls = mock_service(hass, "esphome", "pocket_dev_latter_factory_reset")
    pocket_coord.prefs.update_device_config({**pocket_coord.device_data, "alert_volume": 75})
    assert "alert_volume" in pocket_coord.device_data
    await device_groups.async_reset_device(hass, pocket_coord, device_settings=True, latter_options=False)
    assert "alert_volume" not in pocket_coord.device_data
    assert len(reset_calls) == 1

    def _fail_reset(_call: Any) -> None:
        raise HomeAssistantError("device offline")

    mock_service(hass, "esphome", "pocket_dev_latter_factory_reset", _fail_reset)
    with pytest.raises(HomeAssistantError, match="didn't accept Reset to defaults"):
        await device_groups.async_reset_device(hass, pocket_coord, device_settings=True, latter_options=False)

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_hub_registry_and_identity_edge_cases(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover hub_registry AreaStateIndex/LatterSystemHub edge cases and identity manifest/device lookups."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    hub_registry.async_stop_area_state_index(hass)
    assert not hasattr(hub_registry, "iter_registry_entities")
    assert (
        hub_registry.is_irrelevant_registry_update(
            "unrelated_registry_event", {"action": "update", "changes": {"name": "X"}}
        )
        is False
    )

    assert identity_mod.manifest_flag({"w": True}, "w") is None
    assert identity_mod.manifest_flag({"w": [1]}, "w") is None
    assert identity_mod.manifest_is_round({"shape": "rect"}) is False
    assert identity_mod.manifest_is_round({"shape": "square"}) is False
    assert identity_mod.manifest_is_round({"shape": "circle"}) is True
    no_video_vc = identity_mod.manifest_video_caps({"video": None, "w": 466, "h": 466})
    assert (no_video_vc["max_w"], no_video_vc["max_h"]) == (0, 0)

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    idx = hub_registry.get_area_state_index(hass)
    idx._dirty_registry = True
    idx.start()
    assert idx._dirty_registry is False
    affected = idx._affected_areas_for_metadata_event(
        ar.EVENT_AREA_REGISTRY_UPDATED, {}, {"living_room": set()}
    )
    assert "living_room" in affected
    idx._on_state_changed(SimpleNamespace(data="not-a-mapping"))
    idx._on_state_changed(SimpleNamespace(data={"entity_id": "missing_dot"}))
    assert idx.entities_in_area("") == []
    assert isinstance(idx.entities_in_area("living_room", domains=None), list)

    sys_obj.url_signer = None
    assert sys_obj.url_signer is not None
    sys_obj.rpc_dispatcher = None
    assert sys_obj.rpc_dispatcher is not None

    sys_obj.config[CONF_CALENDAR_ENTITIES] = ["calendar.site", "  "]
    assert sys_obj.calendar_entities == ["calendar.site"]
    sys_obj.config[CONF_CALENDAR_ENTITIES] = "not-a-list"
    assert sys_obj.calendar_entities == []
    sys_obj.config[CONF_SYSTEM_CONFIG_REV] = "corrupt_rev"
    assert hub_registry.get_system_config_rev(hass) == 1

    cal_recs, cal_rows = await sys_obj.async_refresh_calendar_agenda()
    assert cal_recs == sys_obj.calendar_records
    assert cal_rows == sys_obj.calendar_raw_rows
    sys_obj.async_cleanup_feeds()

    assert list(er.async_get(hass).entities.values())
    esp_dev = dr.async_get(hass).async_get(coord.esphome_device_id)
    assert esp_dev is not None

    latter_child = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "child_via_test")},
        name="Pocket Child",
        via_device_id=esp_dev.id,
    )
    resolved_via = identity_mod.get_bound_esphome_device(hass, latter_child)
    assert resolved_via is not None
    assert resolved_via.id == esp_dev.id

    mqtt_dev = register_device(
        hass,
        config_entry_id="mqtt_entry_1",
        identifiers={("mqtt", "sensor_1")},
        name="MQTT Sensor",
        entry_domain="mqtt",
    )
    assert identity_mod.esphome_node_name(hass, mqtt_dev) == ""

    register_entity(
        hass,
        "sensor.custom_alias_entity",
        platform="esphome",
        config_entry_id="esp_entry_pocket_assistant",
        device_id=esp_dev.id,
        original_name="Special Display Metric",
        unique_id="esp_node/custom_metric_suffix",
    )
    assert (
        identity_mod.find_device_entity_by_suffix(
            hass,
            esp_dev.id,
            "sensor",
            ("_no_matching_suffix",),
            original_names=("Special Display Metric",),
        )
        == "sensor.custom_alias_entity"
    )
    assert (
        identity_mod.find_device_entity_by_suffix(
            hass,
            esp_dev.id,
            "sensor",
            ("_no_matching_suffix",),
            unique_id_suffixes=("/custom_metric_suffix",),
        )
        == "sensor.custom_alias_entity"
    )

    model_only_dev = register_device(
        hass,
        config_entry_id="esp_entry_model_only",
        identifiers={("esphome", "aa:bb:cc:dd:ff:99")},
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ff:99")},
        name="Model Only",
        model="Latter Prototype Display",
        entry_domain="esphome",
    )
    assert identity_mod.is_latter_compatible_esphome_device(hass, model_only_dev) is False

    project_sig_dev = register_device(
        hass,
        config_entry_id="esp_entry_project_sig",
        identifiers={("esphome", "aa:bb:cc:dd:ff:98")},
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ff:98")},
        name="Project Signed Display",
        model="ESP32-S3",
        sw_version="2026.12.3 (latter.pocket-assistant-175c 0.9.0)",
        entry_domain="esphome",
    )
    assert identity_mod.is_latter_compatible_esphome_device(hass, project_sig_dev) is True

    found_by_mac = identity_mod.find_esphome_device_by_mac(hass, "aa:bb:cc:dd:ee:01")
    assert found_by_mac is not None
    assert found_by_mac.id == esp_dev.id
    assert identity_mod.find_esphome_device_by_mac(hass, "ff:ee:dd:cc:bb:aa") is None

    assert identity_mod.normalize_hardware_manifest(None) == {}
    assert identity_mod.normalize_hardware_manifest({"bad": 1}) == {}
    assert identity_mod.peek_unbound_hello_manifest(hass, esp_dev.id) == {}

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_init_lifecycle_discovery_and_rollback_edge_cases(
    hass: Any, make_esphome_device: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover __init__.py store repair, discovery guards, not-running startup, rollback, and non-device subentries."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    seed_store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, GLOBAL_STORAGE_KEY)
    await seed_store.async_save(
        {
            "hmac_secret_hex": "z" * 64,
            CONF_SYSTEM_BLE_UUID: "not-a-valid-uuid",
            CONF_WEATHER_ENTITY: "weather.home",
            "extra_legacy_key": "stale",
        }
    )
    domain_data = hub_registry.get_domain_data(hass)
    domain_data.global_store = None
    repaired_cfg = await latter_init._async_ensure_global_store(hass)
    assert repaired_cfg[CONF_WEATHER_ENTITY] == "weather.home"
    assert "extra_legacy_key" not in repaired_cfg
    assert len(domain_data.hmac_secret) == 32
    assert repaired_cfg[CONF_SYSTEM_BLE_UUID] != "not-a-valid-uuid"

    aborted_ids: list[str] = []
    with monkeypatch.context() as mp:
        mp.setattr(
            hass.config_entries.flow,
            "async_progress_by_handler",
            lambda _domain: [
                {"flow_id": ""},
                {"flow_id": "flow_crashed", "step_id": None},
            ],
        )
        mp.setattr(hass.config_entries.flow, "async_abort", aborted_ids.append)
        latter_init._async_scan_all_esphome_devices_for_discovery(hass)
    assert aborted_ids == ["flow_crashed"]

    esp_dev, mac = make_esphome_device(hass, slug="init_test_dev", mac="aa:bb:cc:dd:ee:41")
    mqtt_dev = register_device(
        hass,
        config_entry_id="mqtt_init_1",
        identifiers={("mqtt", "node_1")},
        name="Non-ESPHome Node",
        entry_domain="mqtt",
    )
    domain_data.global_config[CONF_IGNORED_DISCOVERED_DEVICES] = [esp_dev.id]
    latter_init._async_check_esphome_device_for_discovery(hass, esp_dev)
    latter_init._async_check_esphome_device_for_discovery(hass, mqtt_dev)
    domain_data.global_config.pop(CONF_IGNORED_DISCOVERED_DEVICES, None)

    orig_state = hass.state
    try:
        hass.state = CoreState.not_running
        assert await latter_init.async_setup(hass, {}) is True
        assert domain_data.unsub_started_scan is not None

        latter_init._register_domain_bus_listeners(hass, domain_data, lambda _d: None)

        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED, {})
        await hass.async_block_till_done()
        assert domain_data.unsub_started_scan is None

        hass.bus.async_fire(
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
            {"action": "update", "device_id": "nonexistent_device_id"},
        )
        await hass.async_block_till_done()

        hass.state = CoreState.stopping
        hass.bus.async_fire(
            EVENT_SERVICE_REGISTERED,
            {"domain": "esphome", "service": "init_test_dev_latter_ping"},
        )
        await hass.async_block_till_done()

        # Re-register unsub_started_scan so fixture teardown's EVENT_HOMEASSISTANT_STOP cancels it
        hass.state = CoreState.not_running
        assert await latter_init.async_setup(hass, {}) is True
        assert domain_data.unsub_started_scan is not None
    finally:
        hass.state = orig_state

    esp_dev2, mac2 = make_esphome_device(hass, slug="init_test_dev2", mac="aa:bb:cc:dd:ee:42")
    entry = add_mock_entry(
        hass,
        entry_id="entry_init_cov",
        domain=DOMAIN,
        title="Latter",
        unique_id=DOMAIN,
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_dev.id,
                    "mac": mac,
                    CONF_DEVICE_SLUG: "init_test_dev",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Init Dev 1",
                unique_id=f"{DOMAIN}_{mac}",
                subentry_id="sub_init_1",
            ),
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_dev2.id,
                    "mac": mac2,
                    CONF_DEVICE_SLUG: "init_test_dev2",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Init Dev 2",
                unique_id=f"{DOMAIN}_{mac2}",
                subentry_id="sub_init_2",
            ),
            make_subentry_dict(
                {"label": "Auxiliary"},
                subentry_type="aux_non_device",
                title="Aux Entry",
                unique_id="aux_1",
                subentry_id="sub_aux",
            ),
        ],
    )
    with monkeypatch.context() as mp:
        mp.setattr(latter_init, "ensure_latter_system", lambda _h, **_kw: None)
        assert await latter_init.async_setup_entry(hass, entry) is False

    sys_obj = hub_registry.get_latter_system(hass)
    assert sys_obj is not None
    real_coord_setup = latter_init.LatterCoordinator.async_setup
    setup_count = 0

    async def _fail_on_second_setup(self: Any) -> None:
        nonlocal setup_count
        setup_count += 1
        if setup_count == 2:
            raise RuntimeError("boom on second subentry")
        await real_coord_setup(self)

    with monkeypatch.context() as mp:
        mp.setattr(latter_init.LatterCoordinator, "async_setup", _fail_on_second_setup)
        with pytest.raises(RuntimeError, match="boom on second subentry"):
            await latter_init._async_init_entry_coordinators(hass, entry, sys_obj, domain_data.hmac_secret)
    assert sys_obj.coordinators == {}

    orphan_dev = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "orphan_init_dev")},
        name="Orphan Dev",
    )
    assert await latter_init.async_remove_config_entry_device(hass, entry, orphan_dev) is True
    latter_init._cancel_delayed_discovery_scan(domain_data)


async def test_backup_sensor_binary_sensor_and_feed_subscriptions(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover backup.py validation/restore paths, sensor/binary_sensor edge cases, and forecast subscriptions."""
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    await backup_mod.async_pre_backup(hass)

    forecast_cbs: list[tuple[str, Any]] = []
    unsub_called = 0

    def _sub_forecast(fc_type: str, cb: Any) -> Any:
        forecast_cbs.append((fc_type, cb))

        def _unsub() -> None:
            nonlocal unsub_called
            unsub_called += 1

        return _unsub

    fake_weather_ent = SimpleNamespace(async_subscribe_forecast=_sub_forecast)
    hass.data[WEATHER_DATA_COMPONENT] = SimpleNamespace(
        get_entity=lambda eid: fake_weather_ent if eid == "weather.harbor" else None
    )
    hass.states.async_set("weather.harbor", "sunny", {"temperature": 72, "supported_features": 4})
    hass.states.async_set("calendar.family", "off", {"friendly_name": "Family"})
    hass.states.async_set("camera.porch", "idle", {"friendly_name": "Porch"})

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None

    dev_snap = backup_mod._serialize_device_snapshot(hass, coord)
    assert dev_snap["device_config"]["tools_items"] == coord.cfg.tools_items_csv
    assert dev_snap["device_config"]["games_items"] == coord.cfg.games_items_csv

    with pytest.raises(ValueError, match="needs a target Device"):
        backup_mod.build_backup_bundle(hass, "device", [coord], target_coordinator=None)

    with monkeypatch.context() as mp:

        def _raise_dev_scope(*_a: Any, **_kw: Any) -> Any:
            raise SettingsScopeError("invalid device scope")

        mp.setattr(backup_mod, "clean_device_settings", _raise_dev_scope)
        with pytest.raises(ValueError, match="invalid device scope"):
            backup_mod._build_restored_device_config(coord, {"alert_volume": 55}, preserve_slug=True)

    coord.prefs.update_device_config({**coord.device_data, CONF_BLE_REF_POWER: -62})
    restored_cfg = backup_mod._build_restored_device_config(
        coord,
        {
            CONF_BLE_REF_POWER: None,
            CONF_WALLPAPER_FAVORITES: [
                "preset:ocean_waves",
                "  ",
                "preset:mars_crater",
            ],
            CONF_SITE_ID: "North Wing #1!",
        },
        preserve_slug=True,
    )
    assert CONF_BLE_REF_POWER not in restored_cfg
    assert restored_cfg[CONF_WALLPAPER_FAVORITES] == [
        "preset:ocean_waves",
        "preset:mars_crater",
    ]
    assert restored_cfg[CONF_SITE_ID] == "north_wing_1"

    with monkeypatch.context() as mp:

        def _raise_sys_scope(*_a: Any, **_kw: Any) -> Any:
            raise SettingsScopeError("invalid system scope")

        mp.setattr(backup_mod, "clean_system_backup_settings", _raise_sys_scope)
        with pytest.raises(ValueError, match="invalid system scope"):
            backup_mod._preclean_system_global_config({CONF_WEATHER_ENTITY: "weather.home"})

    with pytest.raises(ValueError, match="ignored_discovered_devices"):
        await backup_mod.async_restore_backup_bundle(
            hass,
            {
                "schema": "latter.backup.v1",
                "scope": "system",
                "global_config": {CONF_IGNORED_DISCOVERED_DEVICES: ["esp_ignored_1", "  ", 123]},
                "devices": {},
            },
            [coord],
        )

    sys_res = await backup_mod.async_restore_backup_bundle(
        hass,
        {
            "schema": "latter.backup.v1",
            "scope": "system",
            "global_config": {
                CONF_WEATHER_ENTITY: "weather.home",
                CONF_IGNORED_DISCOVERED_DEVICES: ["esp_ignored_1", "esp_ignored_1"],
            },
            "devices": {},
        },
        [coord],
    )
    assert sys_res["scope"] == "system"
    assert sys_obj.config[CONF_WEATHER_ENTITY] == "weather.home"
    assert sys_obj.config[CONF_IGNORED_DISCOVERED_DEVICES] == ["esp_ignored_1"]

    with pytest.raises(ValueError, match="missing 'device' payload"):
        await backup_mod.async_restore_backup_bundle(
            hass,
            {"schema": "latter.backup.v1", "scope": "device"},
            [coord],
            target_coordinator=coord,
        )
    with pytest.raises(ValueError, match="selected Device"):
        await backup_mod.async_restore_backup_bundle(
            hass,
            {"schema": "latter.backup.v1", "scope": "device", "device": dev_snap},
            [coord],
            target_coordinator=None,
        )

    for area_id_evt in ("", "living_room", "ghost_area_id"):
        hass.bus.async_fire(ar.EVENT_AREA_REGISTRY_UPDATED, {"action": "create", "area_id": area_id_evt})
    await hass.async_block_till_done()

    added_sensors: list[Any] = []
    with monkeypatch.context() as mp:
        mp.setattr(
            sensor_mod,
            "get_ble_proxy_area_ids",
            lambda _h: {"living_room", "ghost_area_id"},
        )
        mp.setattr(sensor_mod, "get_ble_signature_area_ids", lambda _h: set())
        await sensor_mod.async_setup_entry(hass, entry, lambda ents, **_kw: added_sensors.extend(ents))
    assert not any(isinstance(e, sensor_mod.LatterAreaOccupantsSensor) for e in added_sensors)

    added_bs: list[Any] = []
    with monkeypatch.context() as mp:
        mp.setattr(
            binary_sensor_mod,
            "get_ble_proxy_area_ids",
            lambda _h: {"living_room", "ghost_area_id"},
        )
        mp.setattr(binary_sensor_mod, "get_ble_signature_area_ids", lambda _h: set())
        await binary_sensor_mod.async_setup_entry(hass, entry, lambda ents, **_kw: added_bs.extend(ents))
    assert not any(isinstance(e, binary_sensor_mod.LatterAreaOccupancyBinarySensor) for e in added_bs)

    dev_dist_sensor = sensor_mod.LatterBleDistanceSensor(coord)
    assert dev_dist_sensor.native_value is None
    with monkeypatch.context() as mp:
        mp.setattr(
            coord.presence,
            "get_current_area_and_distance",
            lambda: ("Living Room", {"distance_m": 2.345, "area_id": "living_room"}),
        )
        assert dev_dist_sensor.native_value == 2.35
        assert dev_dist_sensor.extra_state_attributes["distance_m"] == 2.345

    person_dist_sensor = sensor_mod.LatterPersonBleDistanceSensor(hass, "person.alex")
    assert person_dist_sensor.native_value is None
    assert isinstance(person_dist_sensor.extra_state_attributes, dict)
    person_dist_sensor._cached_person = ("Living Room", {"distance_m": 1.678})
    assert person_dist_sensor.native_value == 1.68

    assert sensor_mod.format_bounded_occupant_names(["", "   "]) == ""
    assert sensor_mod.LatterAreaOccupantsSensor(hass, "living_room", "Living Room").native_value == "Empty"
    assert (
        binary_sensor_mod.LatterAreaOccupancyBinarySensor(hass, "living_room", "Living Room").is_on is False
    )

    await flush_debouncers(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_weather_forecast_subscription_and_calendar_state_listener(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify event-driven WeatherEntity.async_subscribe_forecast and calendar state listener."""
    forecast_cbs: list[tuple[str, Any]] = []
    unsub_called = 0

    def _sub_forecast(fc_type: str, cb: Any) -> Any:
        forecast_cbs.append((fc_type, cb))

        def _unsub() -> None:
            nonlocal unsub_called
            unsub_called += 1

        return _unsub

    fake_weather_ent = SimpleNamespace(async_subscribe_forecast=_sub_forecast)
    hass.data[WEATHER_DATA_COMPONENT] = SimpleNamespace(
        get_entity=lambda eid: fake_weather_ent if eid == "weather.harbor" else None
    )
    hass.states.async_set("weather.harbor", "sunny", {"temperature": 72, "supported_features": 4})
    hass.states.async_set("calendar.family", "off", {"friendly_name": "Family"})
    hass.states.async_set("camera.porch", "idle", {"friendly_name": "Porch"})

    entry, sys_obj, coord = await setup_latter_hub(hass)
    _, changed = await async_save_global_config(
        hass,
        {
            CONF_WEATHER_ENTITY: "weather.harbor",
            CONF_CALENDAR_ENTITIES: ["calendar.family"],
            CONF_CAMERA_ENTITIES: ["camera.porch"],
        },
    )
    await async_broadcast_global_config(hass, changed)
    sys_obj.bind_feed_listeners()
    assert len(forecast_cbs) == 1
    assert forecast_cbs[0][0] == "twice_daily"
    forecast_cbs[0][1]([])
    hass.states.async_set("calendar.family", "on", {"friendly_name": "Family"})
    await hass.async_block_till_done()
    assert "/api/latter/camera_grid/" in coord.transport.build_camera_grid_url()
    await async_execute_studio_command(
        hass,
        "send_announcement",
        {
            "mode": "notify",
            "target_device": coord.device_slug,
            "title": "Porch",
            "message": "Front porch alert",
            "camera_entity": "camera.porch",
        },
        scope="system",
    )
    with pytest.raises(StudioCommandError) as exc_info:
        await async_execute_studio_command(
            hass,
            "send_announcement",
            {
                "mode": "notify",
                "target_device": coord.device_slug,
                "title": "Porch",
                "message": "Front porch alert",
                "camera_entity": "camera.other",
            },
            scope="system",
        )
    assert exc_info.value.code == "not_allowed"
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert unsub_called >= 1
