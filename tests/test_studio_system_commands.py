"""Studio System, Photo Library, Media Import, Camera Preview, Doorbell/Announcements, PIN Secrecy, and Presence Calibration tests."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from PIL import Image
import probatio as vol
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.backup import async_restore_backup_bundle, build_backup_bundle
from custom_components.latter.const import (
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_BLE_TARGET_ADDRESS,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SECURITY_PIN_HASH,
    DAY_NIGHT_SKY_NATIVE_URL,
    DAY_NIGHT_SKY_PRESET_ID,
    DOMAIN,
    SUBENTRY_BLE_TAG,
)
from custom_components.latter.doorbell import bind_coordinator_doorbell_listener
from custom_components.latter.http import wallpaper_views as wp_views_mod
from custom_components.latter.http.wallpaper_views import LatterWallpaperUploadView
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    iter_coordinators,
    prune_removed_entity_runtime_state,
    register_studio_subscriber,
)
from custom_components.latter.media_cache import MediaBudgetManager
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from custom_components.latter.studio.domains import (
    SYSTEM_COMMAND_SCHEMAS,
    intercom as intercom_domain,
    presence as presence_domain,
    security as security_domain,
)
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.domains.devices import _cmd_add_latter_device
from custom_components.latter.studio.domains.intercom import _cmd_mint_camera_preview_url
from custom_components.latter.studio.domains.photos import _prune_deleted_photos_from_coordinators
from custom_components.latter.studio.domains.presence import (
    _cmd_add_ble_device,
    _cmd_set_ble_scanner_offset,
    _ensure_ble_target_unique,
    _normalize_ble_target_key,
    compute_illuminance_calibration_from_stats,
)
from custom_components.latter.studio.domains.security import _cmd_rotate_signing_key
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.wallpapers.media_import import async_import_media_photos
from custom_components.latter.wallpapers.models import MAX_WALLPAPER_UPLOAD_BYTES
from custom_components.latter.wallpapers.store import (
    _adopt_orphan_original,
    delete_photo,
    get_wallpaper_root,
)
from tests.helpers import (
    MultipartPartMock,
    MultipartRequestMock,
    add_mock_entry,
    get_service_calls,
    make_jpeg_bytes,
    make_subentry_dict,
    mock_service,
    register_entity,
    save_test_photo_bytes,
    seed_ble_proxies,
)
from tests.helpers.ha_setup import make_studio_ws


async def test_system_command_pure_guards_and_illuminance_stats(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify uninitialized-hub guards, BLE target normalization/uniqueness, illuminance stats math, and schemas."""
    with pytest.raises(StudioCommandError) as exc_rot_none:
        await _cmd_rotate_signing_key(hass, None, {}, {}, {})
    assert exc_rot_none.value.code == "not_ready"

    rotate_mock = AsyncMock()
    with monkeypatch.context() as mp:
        mp.setattr(
            security_domain,
            "get_latter_system",
            lambda _h: SimpleNamespace(async_rotate_hmac_secret=rotate_mock),
        )
        await _cmd_rotate_signing_key(hass, None, {}, {}, {})
    rotate_mock.assert_awaited_once_with()

    hass.states.async_set("camera.driveway", "idle")
    with pytest.raises(StudioCommandError) as exc_cam_nr:
        await _cmd_mint_camera_preview_url(
            hass,
            None,
            {"camera_entity": "camera.driveway"},
            {},
            {},
        )
    assert exc_cam_nr.value.code == "not_ready"

    for fn in (_cmd_add_latter_device, _cmd_add_ble_device):
        with pytest.raises(StudioCommandError) as exc_no_entry:
            await fn(hass, None, {}, {}, {})
        assert exc_no_entry.value.code == "not_found"

    assert _normalize_ble_target_key("") == ""
    assert _normalize_ble_target_key("aa-bb-cc-dd-ee-ff") == "AA:BB:CC:DD:EE:FF"
    assert (
        _normalize_ble_target_key("ibeacon:E2C56DB5-DFFB-48D2-B060-D0F5A71096E1")
        == "e2c56db5-dffb-48d2-b060-d0f5a71096e1"
    )
    assert _normalize_ble_target_key("CustomBeacon") == "custombeacon"

    sub_only_entry = add_mock_entry(
        hass,
        domain=DOMAIN,
        entry_id="entry_sub_only_ble",
        subentries_data=[
            make_subentry_dict(
                {CONF_BLE_TARGET_ADDRESS: "99:88:77:66:55:44"},
                subentry_type=SUBENTRY_BLE_TAG,
                title="Orphan Tag",
                subentry_id="sub_orphan_tag",
            )
        ],
    )
    with pytest.raises(StudioCommandError) as exc_sub_dup:
        _ensure_ble_target_unique(
            hass,
            sub_only_entry,
            "new_tag",
            "99-88-77-66-55-44",
        )
    assert exc_sub_dup.value.code == "already_configured"

    assert compute_illuminance_calibration_from_stats(
        [
            {"min": None, "mean": True},
            {"min": "bad", "mean": "also_bad"},
            {"min": 1.5, "mean": 25.0},
        ]
    ) == (1.5, 25.0)
    assert compute_illuminance_calibration_from_stats(
        [
            {"min": 1.0, "mean": 1.0},
            {"min": 1.0, "mean": 42.0},
        ]
    ) == (1.0, 42.0)
    assert compute_illuminance_calibration_from_stats(
        [
            {"min": 0.0, "mean": 0.0},
            {"min": 0.0, "mean": 0.0},
        ]
    ) == (0.0, 5.0)

    with pytest.raises(vol.Invalid):
        SYSTEM_COMMAND_SCHEMAS["save_system_config"]({"expected_config_rev": True})
    for bad_off in (True, float("nan"), float("inf")):
        with pytest.raises(vol.Invalid):
            SYSTEM_COMMAND_SCHEMAS["set_ble_scanner_offset"](
                {
                    "scanner_source": "AA:BB",
                    "offset_db": bad_off,
                }
            )
        with pytest.raises(StudioCommandError) as exc_off:
            await _cmd_set_ble_scanner_offset(
                hass,
                None,
                {
                    "scanner_source": "AA:BB",
                    "offset_db": bad_off,
                },
                {},
                {},
            )
        assert exc_off.value.code == "invalid_format"


async def test_zero_device_hub_photo_browse_pagination_and_camera_preview_minting(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 0-device hub get_state, browse_photo_library pagination/search/ids, and mint_camera_preview_url."""
    hass.states.async_set(
        "camera.front_door",
        "idle",
        {"friendly_name": "Front Door"},
    )
    entry0, _sys0, _coord0 = await setup_latter_hub(hass, with_device=False)
    uploaded = save_test_photo_bytes(
        hass,
        "sunset.jpg",
        make_jpeg_bytes(48, 48),
        name="Sunset Pier",
    )
    ws = make_studio_ws(hass)

    try:
        st0 = await ws.get_state()
        assert "system_wallpapers" not in st0
        assert "wallpapers" not in st0
        assert isinstance(st0["wallpaper_token"], int)
        assert st0["photo_library_counts"]["__defaults__"] >= 1
        assert st0["catalog"]["cameras"]
        assert all("preview_url" not in c for c in st0["catalog"]["cameras"])

        p1 = await ws.sys_cmd(
            "browse_photo_library",
            {
                "page": 1,
                "page_size": 2,
                "collection": "__all__",
            },
        )
        assert len(p1["items"]) == 2
        assert p1["total"] >= 3
        assert p1["total_pages"] >= 2
        assert all(
            "/api/latter/wallpaper/system" in item["thumb_url"] and "shape=square" in item["thumb_url"]
            for item in p1["items"]
        )

        search_res = await ws.sys_cmd(
            "browse_photo_library",
            {
                "query": "Sunset Pier",
                "collection": "__uploads__",
                "exclude_dynamic": True,
            },
        )
        assert [item["id"] for item in search_res["items"]] == [uploaded["id"]]

        ids_res = await ws.sys_cmd("browse_photo_library", {"ids": [uploaded["id"]]})
        assert [item["id"] for item in ids_res["items"]] == [uploaded["id"]]

        minted = await ws.sys_cmd("mint_camera_preview_url", {"camera_entity": "camera.front_door"})
        assert minted["camera_entity"] == "camera.front_door"
        assert minted["expires_in"] == 600
        assert minted["preview_url"].startswith("/api/latter/camera/system?")
        assert "&rot=0&fit=contain&sig=" in minted["preview_url"]

        assert (
            await ws.sys_cmd_err(
                "mint_camera_preview_url",
                {"camera_entity": "light.not_a_camera"},
            )
            == "invalid_format"
        )
        assert (
            await ws.sys_cmd_err(
                "mint_camera_preview_url",
                {"camera_entity": "camera.not_registered"},
            )
            == "not_found"
        )
    finally:
        delete_photo(hass, uploaded["id"])
        assert await hass.config_entries.async_unload(entry0.entry_id) is True


async def test_photo_library_pools_pruning_upload_and_media_import(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise Photo Library CRUD/errors, pool rotation, group/device pruning, subscriber isolation, upload, and /media import."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    ws = make_studio_ws(hass, coord.subentry_id)
    await _prune_deleted_photos_from_coordinators(hass, set())

    # Retired wallpaper WS commands rejected
    assert await ws.sys_cmd_err("delete_wallpaper") == "unknown_command"
    for retired_dev_cmd in (
        "upload_wallpaper",
        "select_wallpaper",
        "toggle_wallpaper_favorite",
    ):
        assert await ws.dev_cmd_err(retired_dev_cmd) == "unknown_command"

    # Subscriber isolation: photo mutations notify Studio subscribers without waking BLE occupancy listeners
    fabric = get_ble_fabric(hass)
    occ_hits = 0
    studio_hits = 0
    unsub_occ = fabric.register_occupancy_listener(lambda: None)
    unsub_occ()

    def _on_occ() -> None:
        nonlocal occ_hits
        occ_hits += 1

    def _on_studio() -> None:
        nonlocal studio_hits
        studio_hits += 1

    unsub_occ = fabric.register_occupancy_listener(_on_occ)
    unsub_studio = register_studio_subscriber(hass, _on_studio)
    sub_mid = await ws.subscribe(resources=["system", f"device/{coord.subentry_id}", "photos"])
    ws.conn.messages.clear()

    try:
        # Collection CRUD & validation errors
        assert await ws.sys_cmd_err("create_photo_collection", {"name": ""}) == "invalid_format"
        col_created = await ws.sys_cmd("create_photo_collection", {"name": "Family"})
        col_id = col_created["collection"]["id"]
        col_b = (await ws.sys_cmd("create_photo_collection", {"name": "Album B"}))["collection"]["id"]
        assert await ws.sys_cmd_err("create_photo_collection", {"name": "Family"}) == "invalid_format"

        col_renamed = await ws.sys_cmd(
            "rename_photo_collection",
            {
                "collection_id": col_id,
                "name": "Favorites",
            },
        )
        assert col_renamed["collection"]["name"] == "Favorites"
        assert occ_hits == 0
        assert studio_hits >= 2

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        assert any(
            "photo_collections" in m["event"] for m in ws.conn.messages if m["event"].get("type") == "state"
        )

        for bad_ren, code in (
            ({"collection_id": "", "name": "New"}, "invalid_format"),
            ({"collection_id": col_id, "name": ""}, "invalid_format"),
            (
                {
                    "collection_id": "col_unknown",
                    "name": "New",
                },
                "not_found",
            ),
            (
                {
                    "collection_id": col_id,
                    "name": "Album B",
                },
                "invalid_format",
            ),
        ):
            assert await ws.sys_cmd_err("rename_photo_collection", bad_ren) == code
        for bad_del_col, code in (
            ({"collection_id": ""}, "invalid_format"),
            ({"collection_id": "col_unknown"}, "not_found"),
        ):
            assert await ws.sys_cmd_err("delete_photo_collection", bad_del_col) == code

        # Upload 4 distinct photos & exercise metadata/bulk/delete validation + device pools + Day & Night Sky
        uploaded_ids = [
            (
                await hass.async_add_executor_job(
                    lambda rgb=rgb, idx=idx: save_test_photo_bytes(
                        hass, f"photo_{idx}.jpg", make_jpeg_bytes(64, 64, rgb), collection_id=col_id
                    )
                )
            )["id"]
            for idx, rgb in enumerate(
                ((80, 120, 200), (40, 90, 120), (80, 130, 60), (140, 70, 50)),
                start=1,
            )
        ]
        p1, p2, p3, p4 = uploaded_ids

        upd_meta = await ws.sys_cmd(
            "update_photo_metadata",
            {
                "photo_id": p1,
                "name": "Living Wall",
                "crop": {"x": 0.4, "y": 0.6, "zoom": 1.4},
                "collections": [col_id],
            },
        )
        assert upd_meta["photo"]["name"] == "Living Wall"
        assert upd_meta["photo"]["crop"] == {"x": 0.4, "y": 0.6, "zoom": 1.4}

        for bad_meta, code in (
            ({"photo_id": ""}, "invalid_format"),
            ({"photo_id": p1}, "invalid_format"),
            (
                {
                    "photo_id": "photo:unknown",
                    "name": "Nope",
                },
                "not_found",
            ),
            (
                {
                    "photo_id": "preset:ocean_waves",
                    "name": "Nope",
                },
                "invalid_format",
            ),
        ):
            assert await ws.sys_cmd_err("update_photo_metadata", bad_meta) == code
        for bad_bulk, code in (
            ({"photo_ids": [], "delete": True}, "invalid_format"),
            ({"photo_ids": [p1]}, "invalid_format"),
            (
                {
                    "photo_ids": [p1],
                    "add_collection": "col_missing",
                },
                "invalid_format",
            ),
        ):
            assert await ws.sys_cmd_err("bulk_update_photos", bad_bulk) == code
        for bad_del, code in (
            ({"photo_id": ""}, "invalid_format"),
            ({"photo_id": "preset:ocean_waves"}, "not_found"),
        ):
            assert await ws.sys_cmd_err("delete_photo", bad_del) == code
        assert await ws.dev_cmd_err("delete_photo", {"photo_id": p1}) == "wrong_scope"

        # Wallpaper single -> Day & Night Sky -> screensaver custom pool -> dynamic preset rejected on screensaver
        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "single",
                "source_id": p1,
            },
        )
        assert "mode=wallpaper" in coord.visuals.build_wallpaper_url()

        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "single",
                "source_id": DAY_NIGHT_SKY_PRESET_ID,
            },
        )
        assert coord.visuals.build_wallpaper_url() == DAY_NIGHT_SKY_NATIVE_URL
        _, media_attrs = coord.domain_cache.get_device_media_urls_payload()
        assert media_attrs["wallpaper_url"] == DAY_NIGHT_SKY_NATIVE_URL
        assert media_attrs["screensaver_photo_url"] == ""

        await ws.dev_cmd(
            "save_device_config",
            {
                "config": {
                    "screensaver_mode": "always",
                    "screensaver_style": "photo_frame",
                    "screensaver_photo_clock": True,
                    "weather_app_background": False,
                }
            },
        )
        ss_state = await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "screensaver",
                "mode": "custom",
                "photo_ids": ["preset:ocean_waves", p1],
                "cycle_minutes": 5,
                "shuffle": True,
            },
        )
        assert ss_state["config"]["screensaver_photo_ids"] == ["preset:ocean_waves", p1]
        _, media_attrs_ss = coord.domain_cache.get_device_media_urls_payload()
        assert "mode=screensaver" in media_attrs_ss["screensaver_photo_url"]
        assert (
            await ws.dev_cmd_err(
                "set_device_photo_pool",
                {
                    "target": "screensaver",
                    "mode": "single",
                    "source_id": DAY_NIGHT_SKY_PRESET_ID,
                },
            )
            == "not_allowed"
        )

        # Pruning across device pools & group baselines (holding coord.config_lock)
        await ws.sys_cmd(
            "update_group_baseline",
            {
                "group_id": "wall_panels",
                "include_display": True,
                "config": {
                    "wallpaper_mode": "single",
                    "wallpaper_source": p1,
                    "wallpaper_favorites": [p1],
                    "screensaver_photo_mode": "single",
                    "screensaver_photo_source": p1,
                    "screensaver_photo_ids": [p1],
                },
            },
        )
        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "single",
                "source_id": p1,
            },
        )
        await ws.sys_cmd("delete_photo", {"photo_id": p1})
        assert coord.visuals.wallpaper_mode == "off"
        assert coord.visuals.screensaver_photo_ids == ["preset:ocean_waves"]

        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "custom",
                "photo_ids": [p2],
                "cycle_minutes": 5,
            },
        )
        await ws.sys_cmd("bulk_update_photos", {"photo_ids": [p2], "delete": True})
        assert coord.visuals.wallpaper_mode == "off"
        assert coord.visuals.wallpaper_favorites == []
        assert coord.visuals.wallpaper_cycle_minutes == 0

        await ws.sys_cmd(
            "bulk_update_photos",
            {
                "photo_ids": ["preset:forest_mountains"],
                "add_collection": col_id,
            },
        )
        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "collection",
                "collection_id": col_id,
                "cycle_minutes": 15,
            },
        )
        coord.visuals.current_wallpaper = p3
        await ws.sys_cmd("delete_photo", {"photo_id": p3})
        assert coord.visuals.current_wallpaper != p3

        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "screensaver",
                "mode": "single",
                "source_id": p4,
            },
        )
        await ws.sys_cmd("delete_photo", {"photo_id": p4})
        assert coord.visuals.screensaver_photo_mode == "off"
        assert coord.visuals.current_screensaver_photo == ""

        await ws.sys_cmd(
            "update_group_baseline",
            {
                "group_id": "wall_panels",
                "include_display": True,
                "config": {
                    "wallpaper_mode": "collection",
                    "wallpaper_collection": col_id,
                    "screensaver_photo_mode": "collection",
                    "screensaver_photo_collection": col_id,
                },
            },
        )
        await ws.dev_cmd(
            "set_device_photo_pool",
            {
                "target": "screensaver",
                "mode": "collection",
                "collection_id": col_id,
            },
        )
        lock_held: list[bool] = []
        orig_update = coord.prefs.update_device_config
        with patch.object(
            coord.prefs,
            "update_device_config",
            side_effect=lambda *a, **kw: (
                lock_held.append(coord.config_lock.locked()) or orig_update(*a, **kw)
            ),
        ):
            await ws.sys_cmd("delete_photo_collection", {"collection_id": col_id})
        assert lock_held == [True]
        assert occ_hits == 0
        assert coord.visuals.wallpaper_mode == "off"
        assert coord.visuals.screensaver_photo_mode == "off"
        assert coord.device_data[CONF_SCREENSAVER_PHOTO_COLLECTION] == ""

        # HA /media browse & import WS commands + validation errors
        media_dir = tmp_path / "ws_media"
        (media_dir / "trip").mkdir(parents=True)
        (media_dir / "trip" / "a.jpg").write_bytes(make_jpeg_bytes(64, 64))
        hass.config.media_dirs = {"local": str(media_dir)}

        browse_res = await ws.sys_cmd("browse_media_folder", {"root": "local", "subpath": "trip"})
        assert len(browse_res["images"]) == 1
        assert browse_res["images"][0]["thumb_url"].startswith("/api/latter/wallpaper/system?")
        assert (
            await ws.sys_cmd_err(
                "browse_media_folder",
                {"root": "no_such_root", "subpath": ""},
            )
            == "invalid_format"
        )

        for bad_imp in (
            {"root": "", "paths": ["trip/a.jpg"]},
            {"root": "local", "paths": []},
            {
                "root": "local",
                "paths": ["trip/a.jpg"],
                "new_collection_name": "Album B",
            },
            {
                "root": "local",
                "paths": ["trip/a.jpg"],
                "collection_id": "col_missing",
            },
        ):
            assert await ws.sys_cmd_err("import_media_photos", bad_imp) == "invalid_format"

        import_res = await ws.sys_cmd(
            "import_media_photos",
            {
                "root": "local",
                "paths": ["trip/a.jpg"],
                "new_collection_name": "Trip Import",
                "deduplicate": True,
            },
        )
        assert import_res["import_result"]["imported"] == 1
        for p in import_res["import_result"].get("photos", []):
            delete_photo(hass, p["id"])
        await ws.sys_cmd(
            "delete_photo_collection",
            {"collection_id": import_res["import_result"]["collection_id"]},
        )
        await ws.sys_cmd("delete_photo_collection", {"collection_id": col_b})
        await ws.dev_cmd("set_device_photo_pool", {"target": "wallpaper", "mode": "off"})

        # Streaming upload temp cleanup (200 & 413), per-photo import semaphore, and orphan guards
        created_temps: list[Path] = []
        real_open_tmp = wp_views_mod._open_upload_temp_file_sync
        monkeypatch.setattr(
            wp_views_mod,
            "_open_upload_temp_file_sync",
            lambda: (lambda pair: created_temps.append(pair[0]) or pair)(real_open_tmp()),
        )
        upload_view = LatterWallpaperUploadView(hass)
        r_ok = await upload_view.post(
            MultipartRequestMock(
                [
                    MultipartPartMock("name", text_val="Streamed Photo"),
                    MultipartPartMock(
                        "file",
                        file_bytes=make_jpeg_bytes(96, 64),
                        filename="streamed.jpg",
                    ),
                ]
            )
        )
        assert r_ok.status == 200
        body = json.loads(r_ok.body.decode("utf-8"))
        uploaded_stream_id = body["photo_id"]
        assert body["ok"] is True
        assert "system_wallpapers" not in body
        assert not created_temps[-1].exists()
        delete_photo(hass, uploaded_stream_id)

        r_big = await upload_view.post(
            MultipartRequestMock(
                [
                    MultipartPartMock(
                        "file",
                        file_bytes=b"\xff\xd8" + (b"\x00" * (MAX_WALLPAPER_UPLOAD_BYTES + 1024)),
                        filename="huge.jpg",
                    )
                ]
            )
        )
        assert r_big.status == 413
        assert not created_temps[-1].exists()

        batch_root = tmp_path / "media_batch"
        batch_root.mkdir()
        for i in range(3):
            (batch_root / f"img_{i}.jpg").write_bytes(make_jpeg_bytes(68 + i * 4, 64, (20 + i * 40, 80, 140)))
        sem_events: list[str] = []

        class _TrackingBudget(MediaBudgetManager):
            async def async_acquire(self, kind: Any, *, timeout_s: float | None = None) -> bool:
                sem_events.append("enter")
                return await super().async_acquire(kind, timeout_s=timeout_s)

            def release(self, kind: Any) -> None:
                super().release(kind)
                sem_events.append("exit")

        imp_batch = await async_import_media_photos(
            hass,
            {"local": str(batch_root)},
            "local",
            ["img_0.jpg", "img_1.jpg", "img_2.jpg"],
            media_budget=_TrackingBudget(),
        )
        for p in imp_batch["photos"]:
            delete_photo(hass, p["id"])
        assert imp_batch["imported"] == 3
        assert sem_events == ["enter", "exit"] * 3

        orig_dir = get_wallpaper_root(hass) / "originals"
        orig_dir.mkdir(parents=True, exist_ok=True)
        oversize_orphan = orig_dir / "oversize_orphan.jpg"
        oversize_orphan.write_bytes(b"\xff\xd8" + b"\x00" * 16)
        with patch(
            "custom_components.latter.wallpapers.store.MAX_WALLPAPER_UPLOAD_BYTES",
            8,
        ):
            assert _adopt_orphan_original(oversize_orphan, {}) is None
        oversize_orphan.unlink(missing_ok=True)

        bomb_orphan = orig_dir / "bomb_orphan.jpg"
        Image.new("RGB", (64, 64), (10, 20, 30)).save(bomb_orphan, format="JPEG")
        with patch(
            "custom_components.latter.wallpapers.store.validate_pil_image_dimensions",
            side_effect=ValueError("too big"),
        ):
            assert _adopt_orphan_original(bomb_orphan, {}) is None
        bomb_orphan.unlink(missing_ok=True)

        # Device backup active_speaker roundtrip & square display compact wallpaper dedup
        hass.states.async_set(
            "media_player.office_sonos",
            "idle",
            {"friendly_name": "Office Sonos"},
        )
        coord.media.active_speaker = "media_player.office_sonos"
        dev_bundle = build_backup_bundle(hass, "device", [coord], target_coordinator=coord)
        assert dev_bundle["device"]["active_speaker"] == "media_player.office_sonos"
        coord.media.active_speaker = coord.local_speaker
        await async_restore_backup_bundle(
            hass,
            dev_bundle,
            [coord],
            target_coordinator=coord,
        )
        assert coord.media.active_speaker == "media_player.office_sonos"

        coord.runtime.hello_manifest = {
            "v": 1,
            "w": 720,
            "h": 720,
            "shape": "square",
        }
        sq_payload = build_studio_state_payload(hass, coord, include_catalog=False)
        assert "system_wallpapers" not in sq_payload
        assert "wallpapers" not in sq_payload
        assert "device_photo_previews" in sq_payload
    finally:
        ws.conn.subscriptions.pop(sub_mid, lambda: None)()
        unsub_occ()
        unsub_studio()
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_security_pin_secrecy_shortcuts_wire_doorbell_announcements_and_pruning(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify write-only security_pin secrecy, shortcuts wire records, doorbell test, announcements, and runtime map pruning."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    ws = make_studio_ws(hass, coord.subentry_id)

    # 1) Write-only security_pin secrecy + 15-col Pinned/Dock wire serialization + retired keys rejection
    secret_pin = "846291"
    await ws.dev_cmd(
        "save_device_config",
        {
            "config": {
                "security_pin_policy": "require_pin",
                "dock_items": [
                    {"kind": "route", "target": "app:pinned"},
                    {"kind": "route", "target": "app:music"},
                    {
                        "kind": "entity",
                        "target": "scene.movie_night",
                        "action": "turn_on",
                        "label": "Movie",
                        "confirm": True,
                        "badge_style": "inverted",
                        "accent": "gold",
                    },
                ],
                "pinned_items": [
                    {
                        "kind": "route",
                        "target": "weather:moon",
                        "label": "Moon",
                        "badge_style": "inverted",
                        "accent": "primary",
                        "page": 0,
                        "col": 0,
                        "row": 0,
                        "col_span": 2,
                        "row_span": 1,
                    },
                    {
                        "kind": "route",
                        "target": "music:lyrics",
                        "badge_style": "glass",
                        "accent": "default",
                    },
                    {
                        "kind": "entity",
                        "target": "script.baby_help",
                        "action": "turn_on",
                        "label": "Baby Help",
                        "confirm": False,
                        "accent": "red",
                        "page": 1,
                        "col": 1,
                        "row": 1,
                        "col_span": 1,
                        "row_span": 2,
                    },
                ],
                "pinned_page_titles": {"1": "Scenes & Scripts", "0": "Favorites"},
            }
        },
    )
    state_after_pin = await ws.sys_cmd(
        "set_security_pin",
        {
            "subentry_id": coord.subentry_id,
            "pin": secret_pin,
        },
    )
    serialized = json.dumps(state_after_pin)
    assert secret_pin not in serialized
    assert coord.device_data[CONF_SECURITY_PIN_HASH] not in serialized
    assert "security_pin" not in coord.device_data
    assert state_after_pin["config"]["has_security_pin"] is True
    caps = state_after_pin["capabilities"]
    assert caps["screen_w"] == coord.screen_width
    assert caps["screen_h"] == coord.screen_height
    assert caps["grid_cols"] == coord.grid_cols
    assert caps["grid_rows"] == coord.grid_rows

    _, sc_frames = coord.domain_cache.get_shortcuts_payload()
    sc_d = json.loads(sc_frames[0])["d"]
    assert sc_d["dock_items"][2]["bs"] == "inverted"
    assert sc_d["pinned_items"][0]["cs"] == 2
    assert sc_d["pinned_items"][2]["rs"] == 2
    assert sc_d["pinned_page_titles"] == {"0": "Favorites", "1": "Scenes & Scripts"}

    (
        hass.states.async_set(
            "sensor.office_temp",
            "72.4",
            {"device_class": "temperature", "unit_of_measurement": "°F", "friendly_name": "Office Temp"},
        ),
    )
    await ws.dev_cmd(
        "save_device_config",
        {
            "config": {
                "pinned_items": [
                    {
                        "kind": "page",
                        "target": "1",
                        "label": "Scenes",
                        "icon": "mdi:folder-open",
                        "page": 0,
                        "col": 0,
                        "row": 0,
                    },
                    {
                        "kind": "entity",
                        "target": "sensor.office_temp",
                        "action": "none",
                        "confirm": True,
                        "page": 0,
                        "col": 1,
                        "row": 0,
                    },
                ]
            }
        },
    )
    pinned_wire2 = json.loads(coord.domain_cache.get_shortcuts_payload()[1][0])["d"]["pinned_items"]
    assert pinned_wire2[0] == {
        "k": "page",
        "t": "1",
        "l": "Scenes",
        "i": "mdi:folder-open",
        "p": 0,
        "c": 0,
        "r": 0,
    }
    assert pinned_wire2[1]["v"] == "72.4 °F"

    for bad_sc in (
        {
            "dock_items": [
                {
                    "kind": "route",
                    "target": "weather:moon",
                    "badge_style": "neon",
                }
            ]
        },
        {
            "dock_items": [
                {
                    "kind": "page",
                    "target": "1",
                    "label": "Next",
                }
            ]
        },
        {
            "pinned_items": [
                {
                    "kind": "page",
                    "target": "99",
                    "label": "OOB",
                }
            ]
        },
        {
            "pinned_items": [
                {
                    "kind": "route",
                    "target": "weather:moon",
                    "accent": "cyan",
                }
            ]
        },
        {
            "pinned_items": [
                {
                    "kind": "route",
                    "target": "weather:moon",
                    "page": 0,
                    "col": 1,
                }
            ]
        },
        {"pinned_page_titles": {"99": "Invalid Page"}},
        {"show_speaker_shortcut": True},
        {"show_library_shortcut": True},
    ):
        assert await ws.dev_cmd_err("save_device_config", {"config": bad_sc}) == "invalid_format"

    for bad_pin, code in (
        (
            {
                "subentry_id": "missing_sub",
                "pin": "1234",
            },
            "not_found",
        ),
        (
            {
                "subentry_id": coord.subentry_id,
                "pin": "12",
            },
            "invalid_format",
        ),
        ({"pin": "abcd"}, "invalid_format"),
    ):
        assert await ws.sys_cmd_err("set_security_pin", bad_pin) == code

    await ws.sys_cmd("set_security_pin", {"pin": "1357"})
    await ws.sys_cmd("set_security_pin", {"clear": True})
    await ws.sys_cmd(
        "set_security_pin",
        {
            "subentry_id": coord.subentry_id,
            "clear": True,
        },
    )
    assert (await ws.dev_cmd("save_device_config", {"config": {"security_pin_policy": "auto"}}))["config"][
        "has_security_pin"
    ] is False

    # 2) Quick Action button press, remote groups, camera_configs pruning, doorbell test, & announcements
    for btn_id, btn_name in (
        ("button.pocket_actions_find_my_device", "Actions: Find My Device"),
        ("button.pocket_actions_trigger_voice_assistant", "Actions: Trigger Voice Assistant"),
        ("button.pocket_actions_activate_screensaver", "Actions: Activate Screensaver"),
        ("button.pocket_actions_hibernate_device", "Actions: Hibernate Device"),
        ("button.pocket_actions_restart_device", "Actions: Restart Device"),
    ):
        register_entity(
            hass,
            btn_id,
            platform="esphome",
            config_entry_id=f"esp_entry_{coord.device_slug}",
            device_id=coord.esphome_device_id,
            original_name=btn_name,
            has_entity_name=True,
        )
        hass.states.async_set(btn_id, "unknown", {"friendly_name": btn_name})

    calls = get_service_calls(hass)
    calls.clear()
    st_actions = await ws.dev_cmd(
        "esphome_entity_action",
        {
            "entity_id": "button.pocket_actions_find_my_device",
            "action": "press",
        },
    )
    assert [c.data.get("entity_id") for c in calls if (c.domain, c.service) == ("button", "press")] == [
        "button.pocket_actions_find_my_device"
    ]
    assert len(next(s for s in st_actions["esphome"]["sections"] if s["id"] == "actions")["items"]) >= 5

    await ws.sys_cmd(
        "save_system_config",
        {
            "config": {
                "remote_groups": [
                    {
                        "id": "living_tv",
                        "name": "Living TV",
                        "area_id": "living_room",
                        "remotes": [],
                    }
                ]
            }
        },
    )
    await ws.dev_cmd(
        "save_device_config",
        {"config": {"device_remote_group": "group:living_tv"}},
    )
    assert coord.cfg.device_remote_group == "group:living_tv"
    assert (
        await ws.dev_cmd_err(
            "save_device_config",
            {"config": {"device_remote_group": "group:missing"}},
        )
        == "not_found"
    )
    assert (
        await ws.sys_cmd_err(
            "set_device_remote_group",
            {
                "subentry_id": coord.subentry_id,
                "device_remote_group": "all",
            },
        )
        == "unknown_command"
    )

    # Doorbell test & announcement errors before cameras configured, then happy paths + camera_configs orphan pruning
    assert (
        await ws.sys_cmd_err(
            "test_doorbell_speaker",
            {
                "subentry_id": "missing_sub",
                "camera_entity": "camera.front",
                "message": "Hi",
            },
        )
        == "not_found"
    )
    assert (
        await ws.sys_cmd_err(
            "test_doorbell_speaker",
            {
                "subentry_id": coord.subentry_id,
                "camera_entity": "camera.front",
                "message": "Hi",
            },
        )
        == "invalid_format"
    )
    assert (
        await ws.sys_cmd_err(
            "send_announcement",
            {
                "mode": "notify",
                "target_device": "all",
                "title": "Door",
                "message": "Visitor",
                "include_camera": True,
            },
        )
        == "invalid_format"
    )

    hass.states.async_set(
        "camera.front_door",
        "idle",
        {"friendly_name": "Front Door"},
    )
    await ws.sys_cmd(
        "save_system_config",
        {
            "config": {
                CONF_CAMERA_ENTITIES: ["camera.front_door"],
                CONF_CAMERA_CONFIGS: {
                    "camera.front_door": {"label": "Front Door"},
                    "camera.deleted_cam": {"label": "Stale"},
                },
                "broadcast_speakers": [f"media_player.{coord.device_slug}_music"],
            }
        },
    )
    assert list(get_global_config(hass)[CONF_CAMERA_CONFIGS]) == ["camera.front_door"]

    assert (
        await ws.sys_cmd_err(
            "test_doorbell_speaker",
            {
                "subentry_id": coord.subentry_id,
                "camera_entity": "camera.not_configured",
                "message": "Hi",
            },
        )
        == "not_allowed"
    )
    assert (
        await ws.sys_cmd_err(
            "test_doorbell_speaker",
            {
                "subentry_id": coord.subentry_id,
                "camera_entity": "camera.front_door",
                "message": "",
            },
        )
        == "invalid_format"
    )
    assert (
        await ws.sys_cmd_err(
            "test_doorbell_speaker",
            {
                "subentry_id": coord.subentry_id,
                "camera_entity": "camera.front_door",
                "message": "Leave it",
            },
        )
        == "not_supported"
    )

    speak_mock = AsyncMock()
    with monkeypatch.context() as mp:
        mp.setattr(
            intercom_domain,
            "resolve_doorbell_targets",
            lambda _h, _c, _ov: {
                "door_speaker": "media_player.front_door_speaker",
                "tts_lead_in": True,
            },
        )
        mp.setattr(intercom_domain, "async_speak_to_doorbell_speaker", speak_mock)
        await ws.sys_cmd(
            "test_doorbell_speaker",
            {
                "subentry_id": coord.subentry_id,
                "camera_entity": "camera.front_door",
                "message": "Please leave it by the gate",
            },
        )
    speak_mock.assert_awaited_once_with(
        hass,
        "media_player.front_door_speaker",
        "Please leave it by the gate",
        tts_lead_in=True,
        reraise=True,
    )

    calls.clear()
    await ws.sys_cmd(
        "send_announcement",
        {
            "mode": "notify",
            "target_device": "all",
            "title": "Front Entry",
            "message": "Package arrived",
            "priority": "warning",
            "include_camera": True,
        },
    )
    assert [c.data["camera_entity"] for c in calls if (c.domain, c.service) == (DOMAIN, "notify")] == [
        "camera.front_door"
    ]
    await ws.sys_cmd(
        "send_announcement",
        {
            "mode": "broadcast",
            "target_device": "all",
            "message": "Dinner is served",
        },
    )
    assert any((c.domain, c.service) == (DOMAIN, "intercom_broadcast") for c in calls)

    # 3) Runtime map pruning (ma_queue_counts, EntityRegistry removal, slot_push_last_warn, doorbell_ring_cooldown_until)
    dd = get_domain_data(hass)
    for m in (
        dd.ma_queue_counts,
        dd.ma_known_macs,
        dd.ma_known_protocols,
        dd.ma_reconnect_until,
    ):
        m["media_player.deleted_spk"] = 1  # type: ignore[assignment]
    prune_removed_entity_runtime_state(hass, "media_player.deleted_spk")
    assert all(
        "media_player.deleted_spk" not in m
        for m in (
            dd.ma_queue_counts,
            dd.ma_known_macs,
            dd.ma_known_protocols,
            dd.ma_reconnect_until,
        )
    )

    ent = register_entity(hass, "media_player.temp_ma_spk")
    dd.ma_queue_counts[ent.entity_id] = 7
    er.async_get(hass).async_remove(ent.entity_id)
    await hass.async_block_till_done()
    assert ent.entity_id not in dd.ma_queue_counts

    dd.slot_push_failures[coord.subentry_id] = 3
    dd.slot_push_last_warn[coord.subentry_id] = 1234.5
    await async_push_browse_slots(
        hass,
        coord,
        "lights",
        page=1,
        items=[
            {
                "name": "Lamp",
                "id": "light.lamp",
                "type": "light",
                "active": 1,
            }
        ],
    )
    assert coord.subentry_id not in dd.slot_push_failures
    assert coord.subentry_id not in dd.slot_push_last_warn

    coord.intercom.doorbell_ring_cooldown_until.update(
        {
            "camera.expired": 0.0,
            "camera.unwatched": 1e12,
        }
    )
    bind_coordinator_doorbell_listener(coord)
    assert "camera.expired" not in coord.intercom.doorbell_ring_cooldown_until
    assert "camera.unwatched" not in coord.intercom.doorbell_ring_cooldown_until

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ble_presence_calibration_illuminance_history_updates_and_ble_onboarding(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise BLE scanner offsets, Area fusion/signatures, 3-day illuminance calibration, firmware update checks, and add_ble_device."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    await seed_ble_proxies(hass)
    ws = make_studio_ws(hass, coord.subentry_id)

    try:
        # 1) BLE scanner offset validation, malformed dict cleanup, live survey row offset, fusion, signatures, & ref_power
        assert (
            await ws.sys_cmd_err(
                "set_ble_scanner_offset",
                {"scanner_source": "", "offset_db": 1.0},
            )
            == "invalid_format"
        )
        assert (
            await ws.sys_cmd_err(
                "set_ble_scanner_offset",
                {
                    "scanner_source": "AA:BB",
                    "offset_db": True,
                },
            )
            == "invalid_format"
        )

        get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] = {
            "": 2.0,
            "AA:BB:CC:00:00:99": "bad_float",
            "AA:BB:CC:00:00:11": 3.0,
        }
        await ws.sys_cmd(
            "set_ble_scanner_offset",
            {
                "scanner_source": "AA:BB:CC:00:00:22",
                "offset_db": -2.5,
            },
        )
        assert get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] == {
            "AA:BB:CC:00:00:11": 3.0,
            "AA:BB:CC:00:00:22": -2.5,
        }

        assert coord.presence.ble_tracker is not None
        coord.presence.ble_tracker.ingest_proxy_observation(
            "AA:BB:CC:00:00:11",
            -56,
            time.monotonic(),
            "Living Room Proxy",
        )
        st_offset = await ws.sys_cmd(
            "set_ble_scanner_offset",
            {
                "scanner_source": "aa:bb:cc:00:00:11",
                "offset_db": 4.5,
            },
        )
        assert any(
            r["scanner_source"] == "AA:BB:CC:00:00:11" and r["offset_db"] == 4.5
            for d in st_offset["system_devices"]
            if d["subentry_id"] == coord.subentry_id
            for r in d["ble_survey_rows"]
        )
        await ws.sys_cmd(
            "set_ble_scanner_offset",
            {
                "scanner_source": "AA:BB:CC:00:00:11",
                "offset_db": 0.0,
            },
        )

        assert (
            await ws.sys_cmd_err(
                "set_area_fusion",
                {
                    "area_id": "no_such_area",
                    "mode": "weighted",
                },
            )
            == "not_found"
        )
        assert (
            await ws.sys_cmd_err(
                "set_area_illuminance",
                {
                    "area_id": "no_such_area",
                    "entity_id": "auto",
                },
            )
            == "not_found"
        )
        await ws.sys_cmd(
            "set_area_fusion",
            {
                "area_id": "living_room",
                "mode": "weighted",
                "threshold_pct": 60,
            },
        )

        st_sig = await ws.sys_cmd(
            "capture_ble_area_signature",
            {
                "area_id": "living_room",
                "survey_subentry_id": coord.subentry_id,
            },
        )
        lr_sig = next(s for s in st_sig["ble_area_signatures"] if s["area_id"] == "living_room")
        assert lr_sig["has_signature"] is True
        assert lr_sig["scanner_count"] >= 1
        st_cleared = await ws.sys_cmd("clear_ble_area_signature", {"area_id": "living_room"})
        assert (
            next(s for s in st_cleared["ble_area_signatures"] if s["area_id"] == "living_room")[
                "has_signature"
            ]
            is False
        )

        for bad_sig, code in (
            (
                {
                    "area_id": "",
                    "survey_subentry_id": coord.subentry_id,
                },
                "invalid_format",
            ),
            (
                {
                    "area_id": "no_area",
                    "survey_subentry_id": coord.subentry_id,
                },
                "not_found",
            ),
            (
                {
                    "area_id": "living_room",
                    "survey_subentry_id": "",
                },
                "invalid_format",
            ),
            (
                {
                    "area_id": "living_room",
                    "survey_subentry_id": "missing_sub",
                },
                "not_found",
            ),
            (
                {
                    "area_id": "living_room",
                    "survey_subentry_id": "sub_tag",
                },
                "not_ready",
            ),
        ):
            assert await ws.sys_cmd_err("capture_ble_area_signature", bad_sig) == code
        assert await ws.sys_cmd_err("clear_ble_area_signature", {"area_id": ""}) == "invalid_format"

        st_spatial = await ws.sys_cmd(
            "save_system_config",
            {
                "config": {
                    "weather_entity": "weather.home",
                    "ble_attenuation": 2.6,
                    "ble_max_radius_m": 14.5,
                    "ble_max_velocity_mps": 4.0,
                    "ble_away_timeout_s": 240,
                }
            },
        )
        assert st_spatial["system_config"]["ble_attenuation"] == 2.6
        assert st_spatial["system_config"]["ble_away_timeout_s"] == 240
        st_ref = await ws.dev_cmd("save_device_config", {"config": {"ble_ref_power": -52}})
        assert st_ref["config"]["ble_ref_power"] == -52
        assert st_ref["live"]["ble_detected_ref_power"] == -52
        assert (await ws.dev_cmd("save_device_config", {"config": {"ble_ref_power": None}}))["config"][
            "ble_ref_power"
        ] is None

        # Disabling BLE tracking makes capture_ble_area_signature return not_supported
        await ws.dev_cmd("save_device_config", {"config": {"ble_beacon_enabled": False}})
        assert (
            await ws.sys_cmd_err(
                "capture_ble_area_signature",
                {
                    "area_id": "living_room",
                    "survey_subentry_id": coord.subentry_id,
                },
            )
            == "not_supported"
        )

        # 2) 3-day recorder history fallback cap & calibrate_area_illuminance branches
        assert presence_domain._RECORDER_HISTORY_FALLBACK_DAYS == 3
        captured_windows: list[timedelta] = []
        with (
            patch(
                "homeassistant.components.recorder.history.get_significant_states",
                side_effect=lambda _h, start_dt, end_dt, *_a, **_kw: (
                    captured_windows.append(end_dt - start_dt) or {}
                ),
            ),
            patch(
                "homeassistant.helpers.recorder.get_instance",
                return_value=SimpleNamespace(
                    async_add_executor_job=AsyncMock(side_effect=lambda fn, *a: fn(*a))
                ),
            ),
        ):
            await presence_domain._async_fetch_illuminance_history_buckets(
                hass,
                ["sensor.living_lux"],
            )
        assert captured_windows == [timedelta(days=3)]

        assert (
            await ws.sys_cmd_err("calibrate_area_illuminance", {"area_id": "living_room"}) == "not_supported"
        )
        hass.config.components.add("recorder")
        try:
            assert (
                await ws.sys_cmd_err("calibrate_area_illuminance", {"area_id": "no_such_area"}) == "not_found"
            )
            assert (
                await ws.sys_cmd_err("calibrate_area_illuminance", {"area_id": "bedroom"}) == "invalid_format"
            )
            assert await ws.sys_cmd_err("calibrate_area_illuminance", {}) == "invalid_format"

            lr_lux, kit_lux = "sensor.living_area_lux", "sensor.kitchen_area_lux"
            register_entity(hass, lr_lux, platform="esphome", area_id="living_room")
            register_entity(hass, kit_lux, platform="esphome", area_id="kitchen")
            hass.states.async_set(
                lr_lux,
                "12.0",
                {
                    "device_class": "illuminance",
                    "unit_of_measurement": "lx",
                },
            )
            hass.states.async_set(
                kit_lux,
                "25.0",
                {
                    "device_class": "illuminance",
                    "unit_of_measurement": "lx",
                },
            )
            await hass.async_block_till_done()

            await ws.sys_cmd(
                "set_area_illuminance",
                {
                    "area_id": "living_room",
                    "entity_id": "disabled",
                },
            )
            assert await ws.sys_cmd_err("calibrate_area_illuminance", {}) == "command_failed"

            with monkeypatch.context() as mp:
                mp.setattr(
                    presence_domain,
                    "_async_fetch_illuminance_stats",
                    AsyncMock(side_effect=TimeoutError()),
                )
                assert await ws.sys_cmd_err("calibrate_area_illuminance", {}) == "command_failed"

            with monkeypatch.context() as mp:
                mp.setattr(
                    presence_domain,
                    "_async_fetch_illuminance_stats",
                    AsyncMock(return_value={kit_lux: []}),
                )
                assert await ws.sys_cmd_err("calibrate_area_illuminance", {}) == "invalid_format"

            await ws.sys_cmd(
                "set_area_illuminance",
                {
                    "area_id": "living_room",
                    "entity_id": "auto",
                },
            )
            kit_stats = [
                {"min": 1.0, "mean": 2.0},
                {"min": 1.0, "mean": 15.0},
                {"min": 2.0, "mean": 30.0},
                {"min": 5.0, "mean": 60.0},
                {"min": 10.0, "mean": 90.0},
            ]
            with monkeypatch.context() as mp:
                mp.setattr(
                    presence_domain,
                    "_async_fetch_illuminance_stats",
                    AsyncMock(return_value={kit_lux: kit_stats, lr_lux: []}),
                )
                res_cal = await ws.sys_cmd("calibrate_area_illuminance", {})
            assert [c["area_id"] for c in res_cal["calibrated"]] == ["kitchen"]
            assert "Living Room" in res_cal["skipped"]
            assert "kitchen" in get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]
        finally:
            if "recorder" in hass.config.components:
                hass.config.components.remove("recorder")

        # 3) check_system_updates (empty, with update entity, TimeoutError) & clear_internal_logs
        await ws.sys_cmd("check_system_updates")
        await ws.sys_cmd("clear_internal_logs")
        upd_eid = f"update.{coord.device_slug}_project_firmware"
        register_entity(
            hass,
            upd_eid,
            platform="esphome",
            config_entry_id=f"esp_entry_{coord.device_slug}",
            device_id=coord.esphome_device_id,
            original_name="Project Firmware",
        )
        hass.states.async_set(upd_eid, "on")
        upd_calls = mock_service(hass, "homeassistant", "update_entity")
        assert (await ws.sys_cmd("check_system_updates"))["update_check"] == {"checked": 1, "available": 1}
        assert len(upd_calls) == 1

        mock_service(
            hass,
            "homeassistant",
            "update_entity",
            handler=lambda _c: (_ for _ in ()).throw(TimeoutError()),
        )
        assert await ws.sys_cmd_err("check_system_updates") == "timeout"

        # 4) add_ble_device validation, ghost person, duplicates, non-create_entry error, and happy path
        for bad_ble, code in (
            (
                {
                    "name": "Ghost Tag",
                    "target_address": "11:22:33:44:55:99",
                    "assigned_person": "person.ghost",
                },
                "invalid_format",
            ),
            (
                {
                    "name": "Tag",
                    "target_address": "22:33:44:55:66:77",
                    "ble_category": "bogus",
                },
                "invalid_format",
            ),
            (
                {
                    "name": "",
                    "target_address": "22:33:44:55:66:77",
                },
                "invalid_format",
            ),
            ({"name": "Tag", "target_address": ""}, "invalid_format"),
            (
                {
                    "name": "Keys Tag",
                    "target_address": "22:33:44:55:66:77",
                },
                "already_configured",
            ),
            (
                {
                    "name": "Dup Mac",
                    "target_address": "11-22-33-44-55-66",
                },
                "already_configured",
            ),
        ):
            assert await ws.sys_cmd_err("add_ble_device", bad_ble) == code

        with monkeypatch.context() as mp:
            mp.setattr(
                hass.config_entries.subentries,
                "async_init",
                AsyncMock(
                    return_value={
                        "type": "form",
                        "errors": {"base": "ble_tag_incomplete"},
                    }
                ),
            )
            assert (
                await ws.sys_cmd_err(
                    "add_ble_device",
                    {
                        "name": "Backpack Tag",
                        "target_address": "22:33:44:55:66:77",
                    },
                )
                == "ble_tag_incomplete"
            )

        orig_sub_init = hass.config_entries.subentries.async_init

        async def _sync_sub_init(*a: Any, **kw: Any) -> Any:
            out = await orig_sub_init(*a, **kw)
            await hass.async_block_till_done()
            return out

        with monkeypatch.context() as mp:
            mp.setattr(hass.config_entries.subentries, "async_init", _sync_sub_init)
            res_ble = await ws.sys_cmd(
                "add_ble_device",
                {
                    "name": "Backpack Tag",
                    "target_address": "22:33:44:55:66:77",
                    "ble_category": "ble_tag",
                    "assigned_person": "person.alex",
                },
            )
        assert res_ble["adopted_subentry_id"]
        assert any(c.device_slug == "backpack_tag" for c in iter_coordinators(hass))
    finally:
        for unsub in hass.data.pop("_latter_test_bt_unsubs", []):
            unsub()
        assert await hass.config_entries.async_unload(entry.entry_id) is True
