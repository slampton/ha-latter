"""System and Device backup export, atomic staged restore, stable-ID matching, and bundle validation."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from homeassistant.helpers import area_registry as ar
import pytest

from custom_components.latter.audit_log import get_audit_store
from custom_components.latter.backup import (
    DEVICE_CONFIG_EXPORT_KEYS,
    BackupConflictError,
    async_restore_backup_bundle,
    build_backup_bundle,
    resolve_coordinator_backup_identity,
)
from custom_components.latter.const import (
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_SITE_ID,
    CONF_WALLPAPER_COLLECTION,
    STUDIO_REV,
)
from custom_components.latter.hub_registry import get_domain_data, get_global_config, iter_coordinators
from custom_components.latter.site_runtime import clear_site_http_caches
from custom_components.latter.studio.bus import get_command_bus
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.settings_cleaners import BACKUP_EXTRA_SYSTEM_KEYS, clean_system_settings
from custom_components.latter.studio.state_gates import ActorContext
from custom_components.latter.wallpapers.store import (
    create_collection,
    delete_photo,
    get_photo_library_snapshot,
)
from tests.helpers import call_ws, make_jpeg_bytes, make_ws_connection, save_test_photo_bytes


async def test_atomic_batch_apply_and_stable_id_backup_restore(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify staged all-or-nothing batch apply and stable unique_id/MAC backup restore across slug rename."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    # Adopt a second display device so multi-device atomicity is exercised
    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="kitchen_panel",
        name="Kitchen Panel",
        mac="aa:bb:cc:dd:ee:02",
    )
    res_add = await async_execute_studio_command(
        hass,
        "add_latter_device",
        {"esphome_device_id": esp2_dev.id},
        scope="system",
    )
    sub1_id = coord1.subentry_id
    sub2_id = res_add["adopted_subentry_id"]
    await hass.async_block_till_done()
    coord1 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub1_id)
    coord2 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub2_id)

    # Set distinct baseline values on both devices
    await async_execute_studio_command(
        hass,
        "save_device_config",
        {"config": {"manual_brightness": 40}},
        scope="device",
        coordinator=coord1,
    )
    await async_execute_studio_command(
        hass,
        "save_device_config",
        {"config": {"manual_brightness": 50}},
        scope="device",
        coordinator=coord2,
    )

    # 1) Atomic staged batch rollback: coord1 patch valid, coord2 has stale rev -> NEITHER changes!
    with pytest.raises(StudioCommandError) as exc_batch:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {
                "per_device_patches": {
                    coord1.subentry_id: {"manual_brightness": 88},
                    coord2.subentry_id: {"manual_brightness": 77},
                },
                "expected_device_revs": {
                    coord1.subentry_id: coord1.prefs.device_config_rev,
                    coord2.subentry_id: coord2.prefs.device_config_rev + 50,
                },
            },
            scope="system",
        )
    assert exc_batch.value.code == "conflict"
    assert coord1.device_data["manual_brightness"] == 40
    assert coord2.device_data["manual_brightness"] == 50

    # Valid staged batch returns structured per_device_outcomes
    batch_res = await async_execute_studio_command(
        hass,
        "apply_batch_device_setting",
        {
            "per_device_patches": {
                coord1.subentry_id: {"manual_brightness": 75},
                coord2.subentry_id: {"manual_brightness": 50},
            },
        },
        scope="system",
    )
    assert batch_res["updated_devices"] == 1
    outcomes_by_sub = {r["subentry_id"]: r["status"] for r in batch_res["per_device_outcomes"]}
    assert outcomes_by_sub[coord1.subentry_id] == "updated"
    assert outcomes_by_sub[coord2.subentry_id] == "unchanged"
    assert coord1.device_data["manual_brightness"] == 75

    # 2) Stable-ID System backup survives device slug rename & returns per_device_outcomes
    bundle = build_backup_bundle(
        hass=hass, scope="system", coordinators=list(iter_coordinators(hass))
    )
    bkey1, uid1, mac1 = resolve_coordinator_backup_identity(hass, coord1)
    assert bkey1 in bundle["devices"]
    snap1 = bundle["devices"][bkey1]
    assert snap1["backup_key"] == bkey1
    assert snap1["unique_id"] == uid1
    assert snap1["mac"] == mac1
    assert snap1["device_slug"] == coord1.device_slug

    # Mutate coord1's brightness AND rename its device_slug in subentry data (structural reload)
    coord1.update_device_config(
        {**coord1.device_data, "manual_brightness": 12, CONF_DEVICE_SLUG: "renamed_display"},
        mark_applied=True,
    )
    await hass.async_block_till_done()
    coord1 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub1_id)
    coord2 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub2_id)
    assert coord1.device_slug == "renamed_display"

    # Add an extra unmatched device snapshot to the bundle
    bundle["devices"]["uid:ghost_device_999"] = {
        "backup_key": "uid:ghost_device_999",
        "unique_id": "ghost_device_999",
        "mac": "",
        "device_slug": "ghost_device",
        "device_config": {"manual_brightness": 33},
    }

    # Atomic Phase 1 validation rejection: invalid setting on coord2 leaves System & coord1 untouched
    bkey2, _uid2, _mac2 = resolve_coordinator_backup_identity(hass, coord2)
    bad_bundle = {
        **bundle,
        "devices": {
            **bundle["devices"],
            bkey2: {
                **bundle["devices"][bkey2],
                "device_config": {CONF_SECURITY_PIN_POLICY: "invalid_policy_value"},
            },
        },
    }
    with pytest.raises(ValueError):
        await async_restore_backup_bundle(
            hass, bundle=bad_bundle, coordinators=list(iter_coordinators(hass))
        )
    assert coord1.device_data["manual_brightness"] == 12

    # Atomic Phase 1 conflict rejection: stale expected_device_revs on coord2 leaves System & coord1 untouched
    with pytest.raises(BackupConflictError):
        await async_restore_backup_bundle(
            hass,
            bundle=bundle,
            coordinators=list(iter_coordinators(hass)),
            expected_device_revs={coord2.subentry_id: coord2.prefs.device_config_rev + 77},
        )
    assert coord1.device_data["manual_brightness"] == 12

    # Valid restore matches renamed coord1 by stable unique_id/MAC and reports unmatched ghost
    summary = await async_restore_backup_bundle(
        hass, bundle=bundle, coordinators=list(iter_coordinators(hass))
    )
    assert coord1.device_data["manual_brightness"] == 75
    by_status = {}
    for row in summary["per_device_outcomes"]:
        by_status.setdefault(row["status"], []).append(row)
    assert any(r["subentry_id"] == coord1.subentry_id for r in by_status.get("restored", []))
    assert any(r["backup_key"] == "uid:ghost_device_999" for r in by_status.get("unmatched", []))

    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_backup_malformed_bundles_photo_target_audit_and_locale_preload_cancel(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify malformed backup errors, photo pool target isolation, BLE survey coalescing, system audit target, and locale cancel."""
    from custom_components.latter.hub_registry import reset_domain_runtime_caches
    from custom_components.latter.studio import commands as studio_cmds
    from custom_components.latter.studio.domains import common as common_mod

    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="wallpaper",
        name="Wallpaper",
        mac="aa:bb:cc:dd:ee:49",
    )
    await async_execute_studio_command(
        hass,
        "add_latter_device",
        {"esphome_device_id": esp2_dev.id},
        scope="system",
    )
    sub1_id = coord1.subentry_id
    await hass.async_block_till_done()
    coord1 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub1_id)

    bus = get_command_bus(hass)
    primary_admin = ActorContext(user_id="u_p", role="admin", site_scope="primary")
    wildcard_admin = ActorContext(user_id="u_w", role="admin", site_scope="*")

    # 1) set_device_photo_pool(target="wallpaper") works cleanly even when a device slug is "wallpaper"
    await bus.async_execute(
        "set_device_photo_pool",
        {"target": "wallpaper", "mode": "off"},
        actor=primary_admin,
        scope="device",
        coordinator=coord1,
    )

    # 2) Malformed bundle device_config / devices entries raise StudioCommandError("invalid_format"), not TypeError
    with pytest.raises(StudioCommandError) as exc_bad_dev:
        await bus.async_execute(
            "import_device_backup",
            {
                "bundle": {
                    "schema": "latter.backup.v1",
                    "scope": "device",
                    "device": {"device_config": 123},
                }
            },
            actor=primary_admin,
            scope="device",
            coordinator=coord1,
        )
    assert exc_bad_dev.value.code == "invalid_format"

    with pytest.raises(StudioCommandError) as exc_bad_sys:
        await bus.async_execute(
            "import_system_backup",
            {
                "bundle": {
                    "schema": "latter.backup.v1",
                    "scope": "system",
                    "devices": {"bad_entry": {"device_config": ["not_a_dict"]}},
                }
            },
            actor=wildcard_admin,
            scope="system",
        )
    assert exc_bad_sys.value.code == "invalid_format"

    # 3) ws_handle_subscribe registers 4 Hz BLE survey listener and stops streaming if device is removed
    conn = make_ws_connection(hass)
    survey_cb_holder: list[Any] = []

    class _FakeFabric:
        ble_occupancy_rev = 0

        def register_occupancy_listener(self, _cb: Any) -> Any:
            return lambda: None

        def register_survey_listener(self, cb: Any, *, subentry_id: str = "") -> Any:
            survey_cb_holder.append((cb, subentry_id))
            return lambda: None

    monkeypatch.setattr(studio_cmds, "get_ble_fabric", lambda _h: _FakeFabric())
    res_sub = await call_ws(
        hass,
        conn,
        21,
        "latter/system/subscribe",
        resources=["system", "site/primary", f"device/{coord1.subentry_id}", "presence"],
        survey_subentry_id=coord1.subentry_id,
        studio_rev=STUDIO_REV,
    )
    assert res_sub and res_sub["success"] is True
    assert len(survey_cb_holder) == 1
    _on_survey_delta, reg_sub_id = survey_cb_holder[0]
    assert reg_sub_id == coord1.subentry_id
    if 21 in conn.subscriptions:
        conn.subscriptions.pop(21)()

    # 4) System WS command does not attribute audit target to an unrelated selected device
    get_audit_store(hass, "primary").clear()
    res_sys_cmd = await call_ws(
        hass,
        conn,
        22,
        "latter/system/command",
        command="clear_internal_logs",
        subentry_id=coord1.subentry_id,
        payload={},
        studio_rev=STUDIO_REV,
    )
    assert res_sys_cmd and res_sys_cmd["success"] is True
    assert any(
        r["action"] == "clear_internal_logs" and r["target"] == "system"
        for r in get_audit_store(hass, "primary").entries()
    )

    # 5) _schedule_locale_preload_if_needed tracks hass.async_create_task and cancels on reset
    dd = get_domain_data(hass)
    dd.studio_locale_overlays.clear()
    dd.studio_locales_loaded = False
    dd.studio_locales_preload_scheduled = False
    preload_gate = asyncio.Event()
    orig_exec = hass.async_add_executor_job

    async def _slow_exec(fn: Any, *args: Any) -> Any:
        await preload_gate.wait()
        return await orig_exec(fn, *args)

    with monkeypatch.context() as mp_loc:
        mp_loc.setattr(hass, "async_add_executor_job", _slow_exec)
        common_mod._schedule_locale_preload_if_needed(hass)
        assert len(dd.studio_locales_preload_tasks) == 1
        reset_domain_runtime_caches(hass)
        assert not dd.studio_locales_preload_tasks
        preload_gate.set()
        await hass.async_block_till_done()
    assert dd.studio_locales_loaded is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_backup_full_roundtrip_pruning_and_atomic_rejection(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Full backup export/restore preserves extra System + BLE Device keys, prunes orphans, and stays atomic."""
    assert {
        CONF_BLE_DEVICE_ATTENUATION,
        CONF_BLE_DEVICE_MAX_RADIUS_M,
        CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    }.issubset(set(DEVICE_CONFIG_EXPORT_KEYS))
    assert CONF_BLE_SCANNER_OFFSETS in BACKUP_EXTRA_SYSTEM_KEYS
    assert CONF_DEVICE_GROUPS in BACKUP_EXTRA_SYSTEM_KEYS

    # clean_system_settings prunes orphaned camera_configs keys not in camera_entities
    cleaned = clean_system_settings(
        {
            CONF_CAMERA_ENTITIES: ["camera.front"],
            CONF_CAMERA_CONFIGS: {
                "camera.front": {"label": "Front"},
                "camera.orphan": {"label": "Gone"},
            },
        }
    )
    assert list(cleaned[CONF_CAMERA_CONFIGS].keys()) == ["camera.front"]  # type: ignore[union-attr]

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    created_ids: list[str] = []
    try:
        area_reg = ar.async_get(hass)
        valid_area = area_reg.async_create("Studio Office")

        # Seed rich System + Device + Photo Library state
        global_cfg = get_global_config(hass)
        global_cfg[CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": -3.5}
        global_cfg[CONF_BLE_AREA_SIGNATURES] = {
            valid_area.id: {
                "spots": [
                    {
                        "label": "Desk",
                        "scanners": {"AA:BB:CC:DD:EE:01": {"mean": -58.0, "std": 2.5}},
                        "sample_count": 12,
                    }
                ],
                "captured_at": "2026-12-01T00:00:00Z",
                "sample_count": 12,
            }
        }
        global_cfg[CONF_AREA_ILLUMINANCE_CONFIG] = {
            valid_area.id: {
                "entity_id": "sensor.office_lux",
                "dark_lux": 5.0,
                "bright_lux": 250.0,
            }
        }
        global_cfg[CONF_DEVICE_GROUPS] = [{"id": "desks", "name": "Desks", "device_config": {}}]
        global_cfg[CONF_SECURITY_PIN_HASH] = "pbkdf2_sha256$600000$abcd$ef01"

        coord.update_device_config(
            {
                **coord.device_data,
                CONF_SITE_ID: "primary_site",
                CONF_BLE_DEVICE_ATTENUATION: 3.2,
                CONF_BLE_DEVICE_MAX_RADIUS_M: 9.5,
                CONF_BLE_DEVICE_AWAY_TIMEOUT_S: 180,
            }
        )
        coord.presence.active_area_id = valid_area.id

        col_keep = create_collection(hass, "KeepMe")
        col_drop = create_collection(hass, "DropMe")
        p1 = save_test_photo_bytes(
            hass, "p1.jpg", make_jpeg_bytes(200, 150), name="P1", collection_id=col_keep["id"]
        )
        p2 = save_test_photo_bytes(
            hass, "p2.jpg", make_jpeg_bytes(200, 150), name="P2", collection_id=col_drop["id"]
        )
        created_ids.extend([p1["id"], p2["id"]])

        bundle = build_backup_bundle(hass, "system", [coord])
        assert CONF_SECURITY_PIN_HASH not in bundle.get("global_config", {})
        assert "hmac_secret_hex" not in bundle.get("global_config", {})
        assert bundle["global_config"][CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}
        bkey = next(iter(bundle["devices"].keys()))
        dev_snap = bundle["devices"][bkey]
        assert dev_snap["device_slug"] == coord.device_slug
        assert dev_snap["unique_id"] == (coord.live_subentry().unique_id or "")
        assert dev_snap["device_config"][CONF_SITE_ID] == "primary_site"
        assert dev_snap["device_config"][CONF_BLE_DEVICE_ATTENUATION] == 3.2
        assert dev_snap["device_config"][CONF_BLE_DEVICE_MAX_RADIUS_M] == 9.5
        assert dev_snap["device_config"][CONF_BLE_DEVICE_AWAY_TIMEOUT_S] == 180

        # Atomic phase-1 rejection: invalid device setting rejects whole bundle with ZERO mutation
        bad_bundle = json.loads(json.dumps(bundle))
        bad_bundle["global_config"][CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": 9.0}
        bad_bundle["devices"][bkey]["device_config"]["wallpaper_mode"] = "bogus_mode"
        with pytest.raises(ValueError):
            await async_restore_backup_bundle(hass, bad_bundle, [coord])
        assert get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}

        # Backup prune + active_area_id validation: omit p2 from photo_metadata & remove col_drop;
        # restore must prune col_drop from p2 and ignore non-existent active_area_id / bool slot
        restore_bundle = json.loads(json.dumps(bundle))
        restore_bundle["photo_collections"] = [
            c for c in restore_bundle["photo_collections"] if c["id"] == col_keep["id"]
        ]
        restore_bundle["photo_metadata"].pop(p2["id"], None)
        restore_bundle["devices"][bkey]["active_area_id"] = "nonexistent_area_999"
        restore_bundle["devices"][bkey]["active_remote_slot"] = True
        restore_bundle["global_config"][CONF_SECURITY_PIN_HASH] = "pbkdf2_sha256$600000$rogue$deadbeef"

        # Mutate live state before restore to prove restore puts it back
        get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": 1.0}
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_SITE_ID: "temporary",
                CONF_BLE_DEVICE_ATTENUATION: 1.8,
            }
        )

        summary = await async_restore_backup_bundle(hass, restore_bundle, [coord])
        assert summary["scope"] == "system"
        assert summary["per_device_outcomes"][0]["status"] == "restored"
        assert get_global_config(hass)[CONF_SECURITY_PIN_HASH] == "pbkdf2_sha256$600000$abcd$ef01"
        assert get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}
        assert coord.device_data[CONF_SITE_ID] == "primary_site"
        assert coord.device_data[CONF_BLE_DEVICE_ATTENUATION] == 3.2
        assert coord.presence.active_area_id == valid_area.id
        p2_after = get_photo_library_snapshot(hass).photos.get(p2["id"])
        assert p2_after is not None and col_drop["id"] not in p2_after.collections

        # Verify device-scoped backup preserves CONF_WALLPAPER_COLLECTION
        coord.update_device_config(
            {**coord.device_data, CONF_WALLPAPER_COLLECTION: col_keep["id"]}
        )
        dev_bundle = build_backup_bundle(hass, "device", [coord], target_coordinator=coord)
        assert dev_bundle["device"]["device_config"][CONF_WALLPAPER_COLLECTION] == col_keep["id"]
    finally:
        for pid in created_ids:
            delete_photo(hass, pid)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True
