"""System and Device backup export, atomic staged restore, stable-ID matching, and diagnostics redaction."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
)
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
    CONF_SYSTEM_BLE_UUID,
    CONF_WALLPAPER_COLLECTION,
    DOMAIN,
)
from custom_components.latter.diagnostics import (
    async_get_config_entry_diagnostics,
    async_get_device_diagnostics,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    iter_coordinators,
    reset_domain_runtime_caches,
)
from custom_components.latter.protocol_policy import hash_security_pin
from custom_components.latter.site_runtime import clear_site_http_caches
from custom_components.latter.studio import commands as studio_cmds
from custom_components.latter.studio.bus import get_command_bus
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains import common as common_mod
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.settings_cleaners import (
    BACKUP_EXTRA_SYSTEM_KEYS,
    clean_system_settings,
)
from custom_components.latter.studio.state_gates import ActorContext
from custom_components.latter.wallpapers.store import (
    create_collection,
    delete_photo,
    get_photo_library_snapshot,
)
from tests.helpers import make_jpeg_bytes, save_test_photo_bytes
from tests.helpers.ha_setup import add_device_subentry, make_studio_ws


async def test_diagnostics_redacts_secrets_pins_ble_uuids_macs_and_signed_urls(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Ensure zero leakage of HMAC keys, PIN hashes, BLE UUIDs, MAC addresses, or signed URLs."""
    pin_hash = hash_security_pin("432198")
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        with_device=True,
        with_ble_tag=True,
        extra_device_data={CONF_SECURITY_PIN_HASH: pin_hash},
    )
    global_cfg = get_global_config(hass)
    secret_hex = global_cfg["hmac_secret_hex"]
    ble_uuid = global_cfg[CONF_SYSTEM_BLE_UUID]
    global_cfg[CONF_SECURITY_PIN_HASH] = pin_hash
    global_cfg["leaked_preview"] = (
        "http://192.168.1.50:8123/api/latter/art?src=abc&sig=deadbeefcafebabe&exp=999"
    )
    global_cfg["alert_title"] = "Private Alert Heading"
    global_cfg["alert_message"] = "Sensitive door unlock details"
    global_cfg["ble_scanner_offsets"] = {"Proxy [AABBCCDDEEFF]": 1.5}
    global_cfg["closest_proxy"] = "AABBCCDDEEFF"
    global_cfg["scanner_note"] = "Heard on Proxy [AABBCCDDEEFF]"

    coord.domain_cache.calendar_events = [{"summary": "Private Doctor Visit", "location": "123 Secret St"}]
    coord.domain_cache.calendar_records = [("10:00", "Private Doctor Visit", "123 Secret St", "0")]

    entry_diag = await async_get_config_entry_diagnostics(hass, entry)
    serialized = json.dumps(entry_diag)
    for secret in (
        secret_hex,
        pin_hash,
        "432198",
        ble_uuid,
        "E2C56DB5-DFFB-48D2-B060-D0F5A71096E1",
        "11:22:33:44:55:66",
        "aa:bb:cc:dd:ee:01",
        "deadbeefcafebabe",
        "Private Doctor Visit",
        "123 Secret St",
        "Private Alert Heading",
        "Sensitive door unlock details",
        "AABBCCDDEEFF",
    ):
        assert secret not in serialized

    dev_reg = dr.async_get(hass)
    latter_idents = coord.get_device_info().identifiers
    assert isinstance(latter_idents, set)
    latter_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=latter_idents,
        name="Pocket Assistant",
    )
    dev_diag = await async_get_device_diagnostics(hass, entry, latter_dev)
    dev_serialized = json.dumps(dev_diag)
    assert pin_hash not in dev_serialized
    assert "aa:bb:cc:dd:ee:01" not in dev_serialized
    assert dev_diag["runtime"]["has_security_pin"] is True

    sys_dev = next(
        (
            d
            for d in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
            if (DOMAIN, "system") in d.identifiers
        ),
        None,
    )
    assert sys_dev is not None
    sys_diag = await async_get_device_diagnostics(hass, entry, sys_dev)
    assert "devices" in sys_diag
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_atomic_batch_apply_and_stable_id_backup_restore(hass: Any, setup_latter_hub: Any) -> None:
    """Verify staged all-or-nothing batch apply and stable unique_id/MAC backup restore across slug rename."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    _esp2_dev, coord2 = await add_device_subentry(
        hass,
        entry,
        slug="kitchen_panel",
        mac="aa:bb:cc:dd:ee:02",
        name="Kitchen Panel",
        area_id="living_room",
    )
    sub1_id = coord1.subentry_id
    sub2_id = coord2.subentry_id
    coord1 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub1_id)
    coord2 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub2_id)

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

    # 1) Atomic staged batch rollback: coord1 patch valid, coord2 stale rev -> NEITHER changes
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
    bundle = build_backup_bundle(hass=hass, scope="system", coordinators=list(iter_coordinators(hass)))
    bkey1, uid1, mac1 = resolve_coordinator_backup_identity(hass, coord1)
    assert bkey1 in bundle["devices"]
    snap1 = bundle["devices"][bkey1]
    assert (snap1["backup_key"], snap1["unique_id"], snap1["mac"], snap1["device_slug"]) == (
        bkey1,
        uid1,
        mac1,
        coord1.device_slug,
    )

    coord1.prefs.update_device_config(
        {
            **coord1.device_data,
            "manual_brightness": 12,
            CONF_DEVICE_SLUG: "renamed_display",
        },
        mark_applied=True,
    )
    await hass.async_block_till_done()
    coord1 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub1_id)
    coord2 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub2_id)
    assert coord1.device_slug == "renamed_display"

    bundle["devices"]["uid:ghost_device_999"] = {
        "backup_key": "uid:ghost_device_999",
        "unique_id": "ghost_device_999",
        "mac": "",
        "device_slug": "ghost_device",
        "device_config": {"manual_brightness": 33},
    }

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
        await async_restore_backup_bundle(hass, bundle=bad_bundle, coordinators=list(iter_coordinators(hass)))
    assert coord1.device_data["manual_brightness"] == 12

    with pytest.raises(BackupConflictError):
        await async_restore_backup_bundle(
            hass,
            bundle=bundle,
            coordinators=list(iter_coordinators(hass)),
            expected_device_revs={coord2.subentry_id: coord2.prefs.device_config_rev + 77},
        )
    assert coord1.device_data["manual_brightness"] == 12

    summary = await async_restore_backup_bundle(
        hass, bundle=bundle, coordinators=list(iter_coordinators(hass))
    )
    assert coord1.device_data["manual_brightness"] == 75
    by_status: dict[str, list[dict[str, Any]]] = {}
    for row in summary["per_device_outcomes"]:
        by_status.setdefault(row["status"], []).append(row)
    assert any(r["subentry_id"] == coord1.subentry_id for r in by_status.get("restored", []))
    assert any(r["backup_key"] == "uid:ghost_device_999" for r in by_status.get("unmatched", []))

    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_backup_malformed_bundles_photo_target_audit_and_locale_preload_cancel(
    hass: Any,
    setup_latter_hub: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify malformed backup errors, photo pool target isolation, BLE survey coalescing, system audit target, and locale cancel."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    await add_device_subentry(
        hass,
        entry,
        slug="wallpaper",
        mac="aa:bb:cc:dd:ee:49",
        name="Wallpaper",
        area_id="living_room",
    )
    sub1_id = coord1.subentry_id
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

    # 2) Malformed bundle device_config / devices entries raise StudioCommandError("invalid_format")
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

    # 3) ws_handle_subscribe registers 4 Hz BLE survey listener and unsubscribes cleanly
    ws = make_studio_ws(hass, coord1.subentry_id)
    survey_cb_holder: list[Any] = []

    class _FakeFabric:
        ble_occupancy_rev = 0

        def register_occupancy_listener(self, _cb: Any) -> Any:
            return lambda: None

        def register_survey_listener(self, cb: Any, *, subentry_id: str = "") -> Any:
            survey_cb_holder.append((cb, subentry_id))
            return lambda: None

    monkeypatch.setattr(studio_cmds, "get_ble_fabric", lambda _h: _FakeFabric())
    sub_mid = await ws.subscribe(
        resources=["system", "site/primary", f"device/{coord1.subentry_id}", "presence"],
        survey_subentry_id=coord1.subentry_id,
    )
    assert len(survey_cb_holder) == 1
    assert survey_cb_holder[0][1] == coord1.subentry_id
    if sub_mid in ws.conn.subscriptions:
        ws.conn.subscriptions.pop(sub_mid)()

    # 4) System WS command does not attribute audit target to an unrelated selected device
    get_audit_store(hass, "primary").clear()
    await ws.sys_cmd("clear_internal_logs")
    assert any(
        r["action"] == "clear_internal_logs" and r["target"] == "system"
        for r in get_audit_store(hass, "primary").entries()
    )

    # 5) _schedule_locale_preload_if_needed tracks task and cancels on reset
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
async def test_backup_full_roundtrip_pruning_and_atomic_rejection(hass: Any, setup_latter_hub: Any) -> None:
    """Full backup export/restore preserves extra System + BLE Device keys, prunes orphans, and stays atomic."""
    assert {
        CONF_BLE_DEVICE_ATTENUATION,
        CONF_BLE_DEVICE_MAX_RADIUS_M,
        CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    }.issubset(set(DEVICE_CONFIG_EXPORT_KEYS))
    assert CONF_BLE_SCANNER_OFFSETS in BACKUP_EXTRA_SYSTEM_KEYS
    assert CONF_DEVICE_GROUPS in BACKUP_EXTRA_SYSTEM_KEYS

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
        valid_area = ar.async_get(hass).async_create("Studio Office")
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

        coord.prefs.update_device_config(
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

        bad_bundle = json.loads(json.dumps(bundle))
        bad_bundle["global_config"][CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": 9.0}
        bad_bundle["devices"][bkey]["device_config"]["wallpaper_mode"] = "bogus_mode"
        with pytest.raises(ValueError):
            await async_restore_backup_bundle(hass, bad_bundle, [coord])
        assert get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] == {"AA:BB:CC:DD:EE:01": -3.5}

        restore_bundle = json.loads(json.dumps(bundle))
        restore_bundle["photo_collections"] = [
            c for c in restore_bundle["photo_collections"] if c["id"] == col_keep["id"]
        ]
        restore_bundle["photo_metadata"].pop(p2["id"], None)
        restore_bundle["devices"][bkey]["active_area_id"] = "nonexistent_area_999"
        restore_bundle["devices"][bkey]["active_remote_slot"] = True
        restore_bundle["global_config"][CONF_SECURITY_PIN_HASH] = "pbkdf2_sha256$600000$rogue$deadbeef"

        get_global_config(hass)[CONF_BLE_SCANNER_OFFSETS] = {"AA:BB:CC:DD:EE:01": 1.0}
        coord.prefs.update_device_config(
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

        coord.prefs.update_device_config({**coord.device_data, CONF_WALLPAPER_COLLECTION: col_keep["id"]})
        dev_bundle = build_backup_bundle(hass, "device", [coord], target_coordinator=coord)
        assert dev_bundle["device"]["device_config"][CONF_WALLPAPER_COLLECTION] == col_keep["id"]
    finally:
        for pid in created_ids:
            delete_photo(hass, pid)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_system_backup_restore_ble_tag_first_refreshes_shared_feeds_once(
    hass: Any, setup_latter_hub: Any
) -> None:
    """System restore with a BLE tag first still refreshes weather/calendar feeds once via sys_obj."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    tag_coord = sys_obj.coordinators["sub_tag"]
    bundle = build_backup_bundle(hass, "system", [tag_coord, coord])

    sys_obj.async_refresh_weather_forecast = AsyncMock()
    sys_obj.async_refresh_calendar_agenda = AsyncMock()
    tag_coord.prefs.async_on_global_config_updated = AsyncMock()
    coord.prefs.async_on_global_config_updated = AsyncMock()

    res = await async_restore_backup_bundle(hass, bundle, [tag_coord, coord])
    assert res["scope"] == "system"
    assert sys_obj.async_refresh_weather_forecast.await_count == 1
    assert sys_obj.async_refresh_calendar_agenda.await_count == 1
    assert coord.prefs.async_on_global_config_updated.await_count == 1
    assert tag_coord.prefs.async_on_global_config_updated.await_count == 1
    assert coord.prefs.async_on_global_config_updated.call_args.kwargs["skip_shared_feed_refresh"] is True
    assert await hass.config_entries.async_unload(entry.entry_id) is True
