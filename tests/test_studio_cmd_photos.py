"""Tests for Studio Photo Library collections, metadata, pools, Day & Night Sky, and HA /media import."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.helpers import entity_registry as er
from PIL import Image
import pytest

from custom_components.latter.backup import async_restore_backup_bundle, build_backup_bundle
from custom_components.latter.const import (
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_WEATHER_ENTITY,
    DAY_NIGHT_SKY_NATIVE_URL,
    DAY_NIGHT_SKY_PRESET_ID,
    STUDIO_CONTRACT,
    STUDIO_REV,
)
from custom_components.latter.http import wallpaper_views as wp_views_mod
from custom_components.latter.http.wallpaper_views import LatterWallpaperUploadView
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    get_system_config_rev,
    prune_removed_entity_runtime_state,
)
from custom_components.latter.media_cache import MediaBudgetManager
from custom_components.latter.protocol_specs import normalize_alarms_summary
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from custom_components.latter.site_runtime import get_site_runtime
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains import presence as studio_presence_domain
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.domains.presence import _cmd_add_ble_device
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_device_settings,
    clean_entity_id,
    clean_system_backup_settings,
    clean_system_settings,
)
from custom_components.latter.studio.state_gates import ActorContext
from custom_components.latter.wallpapers.media_import import async_import_media_photos
from custom_components.latter.wallpapers.models import (
    _MAX_CROP_ZOOM,
    MAX_WALLPAPER_UPLOAD_BYTES,
    normalize_crop,
)
from custom_components.latter.wallpapers.store import _adopt_orphan_original, delete_photo, get_wallpaper_root
from tests.helpers import (
    MultipartPartMock,
    MultipartRequestMock,
    call_ws,
    ensure_area,
    make_jpeg_bytes,
    make_ws_connection,
    register_entity,
    save_test_photo_bytes,
)


async def test_studio_commands_photo_library_pools_and_media_import(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise Studio Photo Library collections, wallpaper/screensaver pools, and /media import."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ensure_area(hass, "Living Room", area_id="living_room")
    conn = make_ws_connection(hass)
    msg_seq = 100

    async def _sys_cmd(
        command: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        nonlocal msg_seq
        msg_seq += 1
        await call_ws(
            hass,
            conn,
            msg_seq,
            "latter/system/command",
            command=command,
            subentry_id=coord.subentry_id,
            payload=payload or {},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors, f"{command} failed: {conn.errors}"
        return conn.results[-1][1]

    async def _dev_cmd(
        command: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        nonlocal msg_seq
        msg_seq += 1
        await call_ws(
            hass,
            conn,
            msg_seq,
            "latter/device/command",
            command=command,
            subentry_id=coord.subentry_id,
            payload=payload or {},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors, f"{command} failed: {conn.errors}"
        return conn.results[-1][1]

    # Retired wallpaper WS commands must be rejected as unknown_command
    for retired_scope, retired_cmd in (
        ("device", "upload_wallpaper"),
        ("device", "select_wallpaper"),
        ("device", "toggle_wallpaper_favorite"),
        ("system", "delete_wallpaper"),
    ):
        msg_seq += 1
        await call_ws(
            hass,
            conn,
            msg_seq,
            f"latter/{retired_scope}/command",
            command=retired_cmd,
            **({"subentry_id": coord.subentry_id} if retired_scope == "device" else {}),
            payload={},
            studio_rev=STUDIO_REV,
        )
        assert conn.errors[-1][1] == "unknown_command"
        conn.errors.clear()

    # Photo Library Collections + Metadata + Bulk + Device Photo Pool (`STUDIO_REV = 44`)
    col_created = await _sys_cmd("create_photo_collection", {"name": "Family"})
    col_id = col_created["collection"]["id"]
    assert any(
        c["id"] == col_id and c["name"] == "Family"
        for c in col_created["photo_collections"]
    )
    col_renamed = await _sys_cmd(
        "rename_photo_collection", {"collection_id": col_id, "name": "Favorites"}
    )
    assert col_renamed["collection"]["name"] == "Favorites"

    sample_jpg = make_jpeg_bytes(64, 64, (80, 120, 200))
    dev_photo_rec = await hass.async_add_executor_job(
        lambda: save_test_photo_bytes(
            hass, "dev_bg.jpg", sample_jpg, collection_id=col_id
        )
    )
    dev_wp_id = dev_photo_rec["id"]
    assert dev_wp_id.startswith("photo:")

    upd_meta = await _sys_cmd(
        "update_photo_metadata",
        {
            "photo_id": dev_wp_id,
            "name": "Living Wall",
            "crop": {"x": 0.4, "y": 0.6, "zoom": 1.4},
            "collections": [col_id],
        },
    )
    assert upd_meta["photo"]["name"] == "Living Wall"
    assert upd_meta["photo"]["crop"] == {"x": 0.4, "y": 0.6, "zoom": 1.4}

    # Select single uploaded photo on Device wallpaper pool
    await _dev_cmd(
        "set_device_photo_pool",
        {"target": "wallpaper", "mode": "single", "source_id": dev_wp_id},
    )
    assert coord.visuals.wallpaper_mode == "single"
    assert coord.visuals.wallpaper_source == dev_wp_id
    assert "mode=wallpaper" in coord.visuals.build_wallpaper_url()

    # Select Day & Night Sky -> native sentinel `latter://day_night_sky` pushed in `device_media_urls`
    await _dev_cmd(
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

    # Screensaver Photo Frame pool + area_context field 41 (`screensaver_photo_url`)
    await _dev_cmd(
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
    ss_pool_state = await _dev_cmd(
        "set_device_photo_pool",
        {
            "target": "screensaver",
            "mode": "custom",
            "photo_ids": ["preset:ocean_waves", dev_wp_id],
            "cycle_minutes": 5,
            "shuffle": True,
        },
    )
    assert coord.visuals.screensaver_photo_mode == "custom"
    assert coord.visuals.screensaver_shuffle is True
    assert coord.visuals.screensaver_cycle_minutes == 5
    assert coord.visuals._unsub_screensaver_timer is not None
    assert ss_pool_state["config"]["screensaver_photo_ids"] == [
        "preset:ocean_waves",
        dev_wp_id,
    ]
    _, media_attrs_ss = coord.domain_cache.get_device_media_urls_payload()
    assert "mode=screensaver" in media_attrs_ss["screensaver_photo_url"]
    assert (
        json.loads(media_attrs_ss["payload"])["d"]["screensaver_photo_url"]
        == media_attrs_ss["screensaver_photo_url"]
    )

    # Dynamic preset rejected on screensaver pool
    msg_seq += 1
    await call_ws(
        hass,
        conn,
        msg_seq,
        "latter/device/command",
        command="set_device_photo_pool",
        subentry_id=coord.subentry_id,
        payload={
            "target": "screensaver",
            "mode": "single",
            "source_id": DAY_NIGHT_SKY_PRESET_ID,
        },
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][1] == "not_allowed"
    conn.errors.clear()

    # `delete_photo` is canonical on System scope; calling it on Device scope fails with `wrong_scope`
    msg_seq += 1
    await call_ws(
        hass,
        conn,
        msg_seq,
        "latter/device/command",
        command="delete_photo",
        subentry_id=coord.subentry_id,
        payload={"photo_id": dev_wp_id},
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][1] == "wrong_scope"
    conn.errors.clear()

    # Deleting `dev_wp_id` prunes it cleanly from the Device's screensaver custom pool
    await _sys_cmd("delete_photo", {"photo_id": dev_wp_id})
    assert dev_wp_id not in coord.visuals.screensaver_photo_ids
    assert coord.visuals.screensaver_photo_ids == ["preset:ocean_waves"]

    # Wallpaper pool rotation state machine: custom -> collection -> delete collection prunes -> off
    rot_state = await _dev_cmd(
        "set_device_photo_pool",
        {
            "target": "wallpaper",
            "mode": "custom",
            "photo_ids": ["preset:ocean_waves", "preset:mars_crater"],
            "cycle_minutes": 5,
        },
    )
    assert coord.visuals.wallpaper_cycle_minutes == 5
    assert coord.visuals.wallpaper_source == "preset:ocean_waves"
    assert coord.visuals._unsub_wallpaper_timer is not None
    assert rot_state["config"]["wallpaper_favorites"] == [
        "preset:ocean_waves",
        "preset:mars_crater",
    ]

    await _sys_cmd(
        "bulk_update_photos",
        {
            "photo_ids": ["preset:forest_mountains", "preset:wheat_field"],
            "add_collection": col_id,
        },
    )
    await _dev_cmd(
        "set_device_photo_pool",
        {
            "target": "wallpaper",
            "mode": "collection",
            "collection_id": col_id,
            "cycle_minutes": 15,
        },
    )
    assert coord.visuals.wallpaper_mode == "collection"
    assert coord.visuals.wallpaper_collection == col_id
    assert coord.visuals.wallpaper_source == "preset:forest_mountains"

    # Deleting the active collection cleanly resets wallpaper pool to off
    await _sys_cmd("delete_photo_collection", {"collection_id": col_id})
    assert coord.visuals.wallpaper_mode == "off"
    assert coord.visuals.wallpaper_collection == ""
    assert coord.visuals.wallpaper_source == ""

    # HA `/media` browse & import WS commands
    def _seed_media_file() -> Path:
        m_dir = Path(hass.config.config_dir) / "ws_media"
        (m_dir / "trip").mkdir(parents=True, exist_ok=True)
        (m_dir / "trip" / "a.jpg").write_bytes(sample_jpg)
        return m_dir

    media_dir = await hass.async_add_executor_job(_seed_media_file)
    hass.config.media_dirs = {"local": str(media_dir)}

    msg_seq += 1
    await call_ws(
        hass,
        conn,
        msg_seq,
        "latter/system/command",
        command="browse_media_folder",
        payload={"root": "local", "subpath": "trip"},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    browse_res = conn.results[-1][1]
    assert browse_res["root"] == "local"
    assert len(browse_res["images"]) == 1
    assert browse_res["images"][0]["thumb_url"].startswith(
        "/api/latter/wallpaper/system?"
    )

    import_res = await _sys_cmd(
        "import_media_photos",
        {
            "root": "local",
            "paths": ["trip/a.jpg"],
            "new_collection_name": "Trip Import",
            "deduplicate": True,
        },
    )
    assert import_res["import_result"]["imported"] == 1
    assert import_res["import_result"]["collection_id"].startswith("col_")

    # Reset screensaver style back to default for downstream group tests
    await _dev_cmd(
        "save_device_config",
        {
            "config": {
                "screensaver_mode": "docked_only",
                "screensaver_style": "clock_face",
            }
        },
    )

    # Turn Off Wallpaper resets active source & rotation timer
    final_off = await _dev_cmd(
        "set_device_photo_pool", {"target": "wallpaper", "mode": "off"}
    )
    assert coord.visuals.wallpaper_source == ""
    assert coord.visuals.wallpaper_cycle_minutes == 0
    assert coord.visuals._unsub_wallpaper_timer is None
    assert final_off["config"]["wallpaper_cycle_minutes"] == 0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_photo_mutations_notify_studio_subscribers_without_waking_occupancy(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify photo/collection commands notify Studio subscribers without triggering HA Area occupancy listeners, and acquire `coord.config_lock` while pruning."""
    from datetime import timedelta
    from unittest.mock import patch

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant.common import async_fire_time_changed

    from custom_components.latter.hub_registry import register_studio_subscriber
    from custom_components.latter.presence.ble_fabric import get_ble_fabric

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    conn = make_ws_connection(hass)

    fabric = get_ble_fabric(hass)
    occ_hits = 0
    studio_hits = 0

    def _on_occ() -> None:
        nonlocal occ_hits
        occ_hits += 1

    def _on_studio() -> None:
        nonlocal studio_hits
        studio_hits += 1

    unsub_occ = fabric.register_occupancy_listener(_on_occ)
    unsub_studio = register_studio_subscriber(hass, _on_studio)

    await call_ws(
        hass,
        conn,
        40,
        "latter/system/subscribe",
        resources=["system", f"device/{coord.subentry_id}", "photos"],
        studio_rev=STUDIO_REV,
    )
    conn.messages.clear()

    # Photo collection mutations wake Studio subscribers, NOT BLE occupancy listeners
    res_create = await call_ws(
        hass,
        conn,
        41,
        "latter/system/command",
        command="create_photo_collection",
        payload={"name": "Quiet Album"},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert res_create is not None and res_create["success"] is True
    col_id = res_create["result"]["collection"]["id"]

    await call_ws(
        hass,
        conn,
        42,
        "latter/system/command",
        command="rename_photo_collection",
        payload={"collection_id": col_id, "name": "Quiet Album 2"},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert occ_hits == 0
    assert studio_hits >= 2

    # Active Studio subscription receives refreshed `photo_collections` via `register_studio_subscriber`
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    pushed = [m["event"] for m in conn.messages if m["event"].get("type") == "state"]
    assert pushed
    assert any("photo_collections" in ev for ev in pushed)

    # Assigning collection to both a Device Group baseline and Device, then deleting it, prunes both
    await call_ws(
        hass,
        conn,
        43,
        "latter/system/command",
        command="update_group_baseline",
        payload={
            "group_id": "wall_panels",
            "include_display": True,
            "config": {
                "wallpaper_mode": "collection",
                "wallpaper_collection": col_id,
                "screensaver_photo_mode": "collection",
                "screensaver_photo_collection": col_id,
            },
        },
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    await call_ws(
        hass,
        conn,
        44,
        "latter/device/command",
        subentry_id=coord.subentry_id,
        command="set_device_photo_pool",
        payload={"target": "wallpaper", "mode": "collection", "collection_id": col_id},
        studio_rev=STUDIO_REV,
    )
    lock_held_on_prune: list[bool] = []
    orig_update = coord.update_device_config

    def _spy_update(*args: Any, **kwargs: Any) -> None:
        lock_held_on_prune.append(coord.config_lock.locked())
        orig_update(*args, **kwargs)

    with patch.object(coord, "update_device_config", side_effect=_spy_update):
        await call_ws(
            hass,
            conn,
            45,
            "latter/system/command",
            command="delete_photo_collection",
            payload={"collection_id": col_id},
            studio_rev=STUDIO_REV,
        )
    assert not conn.errors
    assert occ_hits == 0
    assert lock_held_on_prune == [True]

    # Deleting a custom photo referenced in a Device Group baseline prunes the baseline too
    uploaded = await hass.async_add_executor_job(
        lambda: save_test_photo_bytes(
            hass, "group_prune.jpg", make_jpeg_bytes(64, 64)
        )
    )
    pid = str(uploaded["id"])
    await call_ws(
        hass,
        conn,
        46,
        "latter/system/command",
        command="update_group_baseline",
        payload={
            "group_id": "wall_panels",
            "include_display": True,
            "config": {
                "wallpaper_mode": "single",
                "wallpaper_source": pid,
                "wallpaper_favorites": [pid],
                "screensaver_photo_mode": "single",
                "screensaver_photo_source": pid,
                "screensaver_photo_ids": [pid],
            },
        },
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    await call_ws(
        hass,
        conn,
        47,
        "latter/system/command",
        command="delete_photo",
        payload={"photo_id": pid},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors

    conn.subscriptions.pop(40)()
    unsub_occ()
    unsub_studio()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_streaming_upload_media_import_and_orphan_guard(
    hass: Any, setup_latter_hub: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify streaming upload temp cleanup, per-photo import semaphore, and orphan guards."""
    _entry, _sys_obj, _coord = await setup_latter_hub(hass)

    # 1) Streaming upload creates temp file, signs ONLY newly uploaded photo, cleans temp file on success & 413
    created_temps: list[Path] = []
    real_open_tmp = wp_views_mod._open_upload_temp_file_sync

    def _track_open_tmp() -> tuple[Path, Any]:
        p, fh = real_open_tmp()
        created_temps.append(p)
        return p, fh

    monkeypatch.setattr(wp_views_mod, "_open_upload_temp_file_sync", _track_open_tmp)
    upload_view = LatterWallpaperUploadView(hass)
    uploaded_id = ""
    try:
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
        uploaded_id = body["photo_id"]
        assert body["ok"] is True
        assert body["id"] == uploaded_id
        assert "system_wallpapers" not in body
        assert body["photo"]["id"] == uploaded_id
        assert body["photo"]["name"] == "Streamed Photo"
        assert isinstance(body["wallpaper_token"], int)
        assert created_temps and not created_temps[-1].exists()

        # Oversize upload returns 413 and unlinks temp file immediately
        oversize = b"\xff\xd8" + (b"\x00" * (MAX_WALLPAPER_UPLOAD_BYTES + 1024))
        r_big = await upload_view.post(
            MultipartRequestMock(
                [MultipartPartMock("file", file_bytes=oversize, filename="huge.jpg")]
            )
        )
        assert r_big.status == 413
        assert len(created_temps) >= 2 and not created_temps[-1].exists()
    finally:
        if uploaded_id:
            delete_photo(hass, uploaded_id)

    # 3) Per-photo semaphore release in async_import_media_photos
    media_root = tmp_path / "media_photos"
    media_root.mkdir()
    for i in range(3):
        (media_root / f"img_{i}.jpg").write_bytes(make_jpeg_bytes(64 + i * 4, 64))

    sem_events: list[str] = []

    class _TrackingBudget(MediaBudgetManager):
        async def async_acquire(
            self, kind: Any, *, timeout_s: float | None = None
        ) -> bool:
            sem_events.append("enter")
            return await super().async_acquire(kind, timeout_s=timeout_s)

        def release(self, kind: Any) -> None:
            super().release(kind)
            sem_events.append("exit")

    tracking_budget = _TrackingBudget()
    imp_res = await async_import_media_photos(
        hass,
        {"local": str(media_root)},
        "local",
        ["img_0.jpg", "img_1.jpg", "img_2.jpg"],
        media_budget=tracking_budget,
    )
    try:
        assert imp_res["imported"] == 3
        assert sem_events == ["enter", "exit", "enter", "exit", "enter", "exit"]
        assert get_site_runtime(hass).media_budget.snapshot()["total_async_active"] == 0
    finally:
        for p in imp_res["photos"]:
            delete_photo(hass, p["id"])

    # 4) _adopt_orphan_original enforces MAX_WALLPAPER_UPLOAD_BYTES and dimension validation
    wp_root = get_wallpaper_root(hass)
    orig_dir = wp_root / "originals"
    orig_dir.mkdir(parents=True, exist_ok=True)
    oversize_orphan = orig_dir / "oversize_orphan.jpg"
    oversize_orphan.write_bytes(b"\xff\xd8" + b"\x00" * 16)
    with patch(
        "custom_components.latter.wallpapers.store.MAX_WALLPAPER_UPLOAD_BYTES", 8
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


@pytest.mark.asyncio
async def test_preview_url_camera_prune_history_cap_and_runtime_pruning(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify mint_camera_preview_url rot/fit binding, L8 camera_configs prune, L5 3-day window, and L4 map pruning."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})

    # 1) M8b: mint_camera_preview_url binds rot=0 & fit=contain
    preview_res = await async_execute_studio_command(
        hass,
        "mint_camera_preview_url",
        {"camera_entity": "camera.front_door"},
        scope="system",
    )
    assert "&rot=0&fit=contain&sig=" in preview_res["preview_url"]

    # 2) L8: saving camera_configs prunes cameras absent from live camera_entities
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_CAMERA_ENTITIES: ["camera.front_door"]}},
        scope="system",
    )
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {
            "config": {
                CONF_CAMERA_CONFIGS: {
                    "camera.front_door": {"label": "Front Door"},
                    "camera.deleted_cam": {"label": "Stale Cam"},
                }
            }
        },
        scope="system",
    )
    saved_cfgs = get_global_config(hass).get(CONF_CAMERA_CONFIGS) or {}
    assert "camera.front_door" in saved_cfgs
    assert "camera.deleted_cam" not in saved_cfgs

    # 3) L5: raw recorder history fallback window capped at 3 days
    assert studio_presence_domain._RECORDER_HISTORY_FALLBACK_DAYS == 3
    captured_windows: list[timedelta] = []

    def _fake_get_sig_states(
        _hass: Any, start_dt: Any, end_dt: Any, *_args: Any, **_kwargs: Any
    ) -> dict[str, list[Any]]:
        captured_windows.append(end_dt - start_dt)
        return {}

    fake_rec = SimpleNamespace(
        async_add_executor_job=AsyncMock(
            side_effect=lambda fn, *a: fn(*a)
        )
    )
    with (
        patch(
            "homeassistant.components.recorder.history.get_significant_states",
            side_effect=_fake_get_sig_states,
        ),
        patch(
            "homeassistant.helpers.recorder.get_instance",
            return_value=fake_rec,
        ),
    ):
        await studio_presence_domain._async_fetch_illuminance_history_buckets(
            hass, ["sensor.living_lux"]
        )
    assert captured_windows == [timedelta(days=3)]

    # 4) L4: ma_queue_counts, doorbell_ring_cooldown_until, and slot_push_last_warn pruning
    dd = get_domain_data(hass)
    dd.ma_queue_counts["media_player.deleted_spk"] = 42
    dd.ma_known_macs["media_player.deleted_spk"] = "aa:bb:cc:dd:ee:ff"
    dd.ma_known_protocols["media_player.deleted_spk"] = "airplay"
    dd.ma_reconnect_until["media_player.deleted_spk"] = 999999.0
    prune_removed_entity_runtime_state(hass, "media_player.deleted_spk")
    assert "media_player.deleted_spk" not in dd.ma_queue_counts
    assert "media_player.deleted_spk" not in dd.ma_known_macs
    assert "media_player.deleted_spk" not in dd.ma_known_protocols
    assert "media_player.deleted_spk" not in dd.ma_reconnect_until

    # EntityRegistry removal automatically prunes ma_queue_counts via AreaStateIndex
    ent = register_entity(hass, "media_player.temp_ma_spk")
    dd.ma_queue_counts[ent.entity_id] = 7
    er.async_get(hass).async_remove(ent.entity_id)
    await hass.async_block_till_done()
    assert ent.entity_id not in dd.ma_queue_counts

    # slot_push_last_warn pruned upon recovery in async_push_browse_slots
    dd.slot_push_failures[coord.subentry_id] = 3
    dd.slot_push_last_warn[coord.subentry_id] = 1234.5
    slot_calls: list[Any] = []
    svc_name = f"{coord.device_slug}_latter_set_slots"

    async def _fake_slots_svc(call: Any) -> None:
        slot_calls.append(call.data)

    hass.services.async_register("esphome", svc_name, _fake_slots_svc)
    with patch(
        "custom_components.latter.services.rpc_slots.esphome_service",
        return_value=svc_name,
    ):
        await async_push_browse_slots(
            hass,
            coord,
            "lights",
            page=1,
            items=[{"name": "Lamp", "id": "light.lamp", "type": "light", "active": 1}],
        )
    assert len(slot_calls) == 1
    assert coord.subentry_id not in dd.slot_push_failures
    assert coord.subentry_id not in dd.slot_push_last_warn

    # doorbell_ring_cooldown_until pruned of expired & unwatched entries on rebind & cleared on cleanup
    from custom_components.latter.doorbell import bind_coordinator_doorbell_listener

    coord.intercom.doorbell_ring_cooldown_until["camera.expired"] = 0.0
    coord.intercom.doorbell_ring_cooldown_until["camera.unwatched"] = 1e12
    dd.slot_push_last_warn[coord.subentry_id] = 5678.0
    bind_coordinator_doorbell_listener(coord)
    assert "camera.expired" not in coord.intercom.doorbell_ring_cooldown_until
    assert "camera.unwatched" not in coord.intercom.doorbell_ring_cooldown_until
    coord.intercom.doorbell_ring_cooldown_until["camera.front_door"] = 1e12
    coord.async_cleanup()
    assert coord.intercom.doorbell_ring_cooldown_until == {}
    assert coord.subentry_id not in dd.slot_push_last_warn


def test_clean_entity_id_and_settings_cleaners_reject_malformed_ids_and_scope_ignored_devices() -> None:
    """Verify clean_entity_id grammar/length/domain checks and ignored_discovered_devices backup scope."""
    long_id = f"camera.{'a' * 125}"
    assert len(long_id) > 128

    # Direct clean_entity_id strict vs non-strict validation
    assert clean_entity_id("camera.front_door", ("camera",), strict=True, label="cam") == "camera.front_door"
    assert clean_entity_id("", ("camera",), strict=True, label="cam", allow_empty=True) == ""
    assert clean_entity_id("camera.foo|bar", ("camera",), strict=False, label="cam") == ""
    assert clean_entity_id(long_id, ("camera",), strict=False, label="cam") == ""

    for bad_raw in ("", "camera.foo|bar", long_id, "light.porch", "camera.Upper"):
        with pytest.raises(SettingsScopeError):
            clean_entity_id(bad_raw, ("camera",), strict=True, label="cam")

    # System settings reject malformed entity IDs and wrong domains in volume_overrides / remote_groups
    for bad_sys in (
        {"camera_entities": ["camera.foo|bar"]},
        {"camera_entities": [long_id]},
        {"weather_entity": "weather.bad|pipe"},
        {"volume_overrides": [{"speaker": "media_player.tv", "target": "light.avr_vol"}]},
        {"volume_overrides": [{"speaker": "light.lamp", "target": "media_player.avr"}]},
        {"volume_overrides": [{"speaker": "media_player.a|b", "target": "remote.tv"}]},
        {"remote_groups": [{"id": "lr", "remotes": ["light.lamp"]}]},
        {"remote_groups": [{"id": "lr", "remotes": ["remote.tv|bad"]}]},
        {"remote_groups": [{"id": "lr", "remotes": [f"remote.{'x' * 125}"]}]},
    ):
        with pytest.raises(SettingsScopeError):
            clean_system_settings(bad_sys)

    # Valid volume_overrides and remote_groups pass strict validation
    ok_sys = clean_system_settings(
        {
            "volume_overrides": [
                {"speaker": "media_player.living_tv", "target": "remote.living_avr"},
                {"speaker": "media_player.office_tv", "target": "number.office_avr_vol"},
            ],
            "remote_groups": [
                {"id": "lr", "name": "Living Room", "remotes": ["remote.living_tv", "media_player.living_avr"]}
            ],
        }
    )
    assert ok_sys["volume_overrides"] == [
        {"speaker": "media_player.living_tv", "target": "remote.living_avr"},
        {"speaker": "media_player.office_tv", "target": "number.office_avr_vol"},
    ]
    assert ok_sys["remote_groups"] == [
        {
            "id": "lr",
            "name": "Living Room",
            "area_id": "",
            "remotes": ["remote.living_tv", "media_player.living_avr"],
        }
    ]

    # Device settings reject malformed entity IDs across single and list fields
    for bad_dev in (
        {"default_speaker": "media_player.foo|bar"},
        {"default_speaker": f"media_player.{'s' * 120}"},
        {"assigned_person": "person.alex|bad"},
        {"camera_pinned_entity": "camera.front|bad"},
        {"camera_visible_entities": ["camera.foo|bar"]},
        {"screensaver_camera_entity": long_id},
        {"broadcast_speaker_entities": ["light.not_speaker"]},
        {"theme_color_hex": "#ZZZZZZ"},
    ):
        with pytest.raises(SettingsScopeError):
            clean_device_settings(bad_dev)

    # ignored_discovered_devices rejected by clean_system_settings, accepted by clean_system_backup_settings
    with pytest.raises(SettingsScopeError):
        clean_system_settings({"ignored_discovered_devices": ["esp_dev_1"]})

    backup_out = clean_system_backup_settings(
        {"ignored_discovered_devices": ["esp_dev_1", "esp_dev_1", "esp_dev_2"]}
    )
    assert backup_out["ignored_discovered_devices"] == ["esp_dev_1", "esp_dev_2"]


def test_alarms_trailing_semicolon_and_crop_zoom_cap() -> None:
    """Non-strict normalize_alarms_summary tolerates trailing ';', strict rejects it; _MAX_CROP_ZOOM == 3.0."""
    assert normalize_alarms_summary("07:00|1|0;", strict=False) == "07:00|1|0"
    with pytest.raises(ValueError, match="Invalid alarm record"):
        normalize_alarms_summary("07:00|1|0;", strict=True)

    assert _MAX_CROP_ZOOM == 3.0
    assert normalize_crop(0.5, 0.5, 5.0).zoom == 3.0
    assert STUDIO_CONTRACT["studio_rev"] == STUDIO_REV


async def test_command_guards_concurrency_and_square_wallpaper_dedup(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify _cmd_add_ble_device person check, photo pool conflict rev, allow_sensitive gate, and square wallpaper dedup."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    # 1) _cmd_add_ble_device rejects non-existent person.ghost
    with pytest.raises(StudioCommandError) as exc_ghost:
        await _cmd_add_ble_device(
            hass,
            None,
            {
                "name": "Ghost Tag",
                "target_address": "11:22:33:44:55:66",
                "assigned_person": "person.ghost",
            },
            {},
            {},
        )
    assert exc_ghost.value.code == "invalid_format"

    # 2) set_device_photo_pool rejects stale expected_config_rev with conflict
    stale_rev = coord.prefs.device_config_rev + 99
    with pytest.raises(StudioCommandError) as exc_conflict:
        await async_execute_studio_command(
            hass,
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "single",
                "source_id": "preset:ocean_waves",
                "expected_config_rev": stale_rev,
            },
            scope="device",
            coordinator=coord,
        )
    assert exc_conflict.value.code == "conflict"

    # 3) MCP actor rejects all non-MCP-exposed / sensitive / privacy-shielded commands with not_allowed
    mcp_actor = ActorContext(origin="mcp")
    non_mcp_cmds = {
        cmd
        for cmd, spec in STUDIO_CONTRACT["command_policies"].items()
        if not spec.get("mcp_exposed", True)
    }
    assert {
        "set_security_pin",
        "rotate_signing_key",
        "remove_device",
        "mint_camera_preview_url",
    } <= non_mcp_cmds
    for sensitive_cmd, payload in (
        ("set_security_pin", {"pin": "1234"}),
        ("rotate_signing_key", {}),
        ("remove_device", {"subentry_id": coord.subentry_id}),
        ("mint_camera_preview_url", {"camera_entity": "camera.front"}),
    ):
        with pytest.raises(StudioCommandError) as exc_sens:
            await async_execute_studio_command(
                hass,
                sensitive_cmd,
                payload,
                scope="system",
                actor=mcp_actor,
            )
        assert exc_sens.value.code == "not_allowed"

    # 3b) Device backup export & restore preserves runtime `active_speaker`
    hass.states.async_set(
        "media_player.office_sonos", "idle", {"friendly_name": "Office Sonos"}
    )
    coord.media.active_speaker = "media_player.office_sonos"
    dev_bundle = build_backup_bundle(hass, "device", [coord], target_coordinator=coord)
    assert dev_bundle["device"]["active_speaker"] == "media_player.office_sonos"
    coord.media.active_speaker = coord.local_speaker
    await async_restore_backup_bundle(hass, dev_bundle, [coord], target_coordinator=coord)
    assert coord.media.active_speaker == "media_player.office_sonos"

    # 4) Allowed mutations return system_config_rev and (for device scope) device_config_rev
    sys_extra = await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_WEATHER_ENTITY: ""}},
        scope="system",
        actor=mcp_actor,
    )
    assert sys_extra["system_config_rev"] == get_system_config_rev(hass)

    dev_extra = await async_execute_studio_command(
        hass,
        "set_device_photo_pool",
        {
            "target": "wallpaper",
            "mode": "single",
            "source_id": "preset:ocean_waves",
            "expected_config_rev": coord.prefs.device_config_rev,
        },
        scope="device",
        coordinator=coord,
        actor=mcp_actor,
    )
    assert dev_extra["system_config_rev"] == get_system_config_rev(hass)
    assert dev_extra["device_config_rev"] == coord.prefs.device_config_rev

    # 5) Square display omits full wallpaper catalogs in favor of compact previews & library counts
    coord.runtime.hello_manifest = {"v": 1, "w": 720, "h": 720, "shape": "square"}
    sq_payload = build_studio_state_payload(hass, coord, include_catalog=False)
    assert "system_wallpapers" not in sq_payload
    assert "wallpapers" not in sq_payload
    assert "device_photo_previews" in sq_payload
    assert sq_payload["photo_library_counts"]["__defaults__"] >= 1
    assert isinstance(sq_payload["wallpaper_token"], int)

    assert await hass.config_entries.async_unload(entry.entry_id) is True
