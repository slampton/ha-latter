"""Phase 5 architectural overhaul regression suite across Pillars 5.1, 5.2, 5.3, and 5.4."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
import pytest

from custom_components.latter import LatterAppContainer
from custom_components.latter.audit_log import (
    MAX_AUDIT_ENTRIES,
    SecurityAuditStore,
    get_audit_store,
)
from custom_components.latter.backup import (
    BACKUP_EXTRA_SYSTEM_KEYS,
    DEVICE_CONFIG_EXPORT_KEYS,
    BackupConflictError,
    async_restore_backup_bundle,
    build_backup_bundle,
    resolve_coordinator_backup_identity,
)
from custom_components.latter.const import (
    CONF_DEVICE_SLUG,
    CONF_SECURITY_PIN_POLICY,
    CONF_WEATHER_ENTITY,
    DOMAIN,
    GLOBAL_CONFIG_KEYS,
    STUDIO_REV,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_system_config_rev,
    iter_coordinators,
)
from custom_components.latter.identity import is_latter_compatible_esphome_device
from custom_components.latter.media.ma_backend import (
    MA_PRIVATE_CAPABILITY_KEYS,
    probe_ma_capabilities,
)
from custom_components.latter.media_cache import (
    DEFAULT_MAX_PILLOW_THREADS,
    DEFAULT_MAX_TOTAL_ASYNC_SLOTS,
)
from custom_components.latter.repairs_keys import ma_capabilities_degraded_issue_id
from custom_components.latter.setting_specs import (
    BACKUP_EXTRA_SYSTEM_KEYS as SPEC_BACKUP_EXTRA,
    DEVICE_BOOL_KEYS as SPEC_DEVICE_BOOL,
    DEVICE_CONFIG_EXPORT_KEYS as SPEC_DEVICE_EXPORT,
    DEVICE_SETTING_KEYS as SPEC_DEVICE_SETTING,
    DEVICE_TEXT_KEYS as SPEC_DEVICE_TEXT,
    GLOBAL_CONFIG_KEYS as SPEC_GLOBAL_KEYS,
    SENSITIVE_PERIMETER_CONFIG_KEYS as SPEC_SENSITIVE_KEYS,
    SETTING_SPECS,
    SYSTEM_ENTITY_KEYS as SPEC_SYSTEM_ENTITY,
    SYSTEM_SETTING_KEYS as SPEC_SYSTEM_SETTING,
)
from custom_components.latter.site_runtime import (
    clear_site_http_caches,
    get_site_runtime,
)
from custom_components.latter.studio.bus import get_command_bus, get_query_bus
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains.common import (
    StudioCommandError,
    get_combined_system_and_studio_logs,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.studio.settings_cleaners import (
    DEVICE_BOOL_KEYS,
    DEVICE_SETTING_KEYS,
    DEVICE_TEXT_KEYS,
    SYSTEM_ENTITY_KEYS,
    SYSTEM_SETTING_KEYS,
)
from custom_components.latter.studio.state_gates import (
    COMMAND_POLICIES,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
)
from tests.helpers import (
    LATTER_DIR,
    add_mock_entry,
    call_ws,
    make_ws_connection,
    register_device,
)

# ---------------------------------------------------------------------------
# Pillar 5.1 — Explicit Composition Root, Plain asyncio.Lock & Core Diet
# ---------------------------------------------------------------------------


async def test_pillar51_composition_root_plain_lock_and_serialized_mutations(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify DI container wiring, plain non-reentrant asyncio.Lock, no double-apply, and core LOC budget."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 1) Composition root owns factories and Studio buses on LatterDomainData
    container = LatterAppContainer.ensure(hass)
    dd = get_domain_data(hass)
    assert dd.app_container is container
    assert dd.command_bus is container.command_bus
    assert dd.query_bus is container.query_bus
    assert dd.hub_hooks is container.hub_hooks
    assert dd.rpc_receiver_factory is container.rpc_receiver_factory
    assert dd.ble_fabric_factory is container.ble_fabric_factory
    assert dd.speaker_rebind_callback is container.speaker_rebind_callback

    # 2) coordinator.config_lock is a plain stdlib asyncio.Lock (non-reentrant)
    assert type(coord.config_lock) is asyncio.Lock
    async with coord.config_lock:
        assert coord.config_lock.locked() is True
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(coord.config_lock.acquire(), timeout=0.02)

    # 3) update_device_config(..., mark_applied=True) suppresses redundant update-listener apply
    apply_calls = 0
    orig_apply = coord.async_apply_options

    async def _counting_apply() -> None:
        nonlocal apply_calls
        apply_calls += 1
        await orig_apply()

    coord.async_apply_options = _counting_apply  # type: ignore[method-assign]
    async with coord.config_lock:
        coord.update_device_config(
            {**coord.device_data, "manual_brightness": 61}, mark_applied=True
        )
    await hass.async_block_till_done()
    assert apply_calls == 0

    # 4) Concurrent async_mutate_device_config calls serialize under config_lock without lost writes
    await asyncio.gather(
        coord.async_mutate_device_config(
            lambda cur: {**cur, "manual_brightness": 62}, apply_options=False
        ),
        coord.async_mutate_device_config(
            lambda cur: {**cur, "alert_volume": 44}, apply_options=False
        ),
    )
    assert coord.device_data["manual_brightness"] == 62
    assert coord.device_data["alert_volume"] == 44

    # 5) coordinator/core.py stays within the <= 1,200 LOC architectural budget
    core_lines = (LATTER_DIR / "coordinator" / "core.py").read_text(
        encoding="utf-8"
    ).splitlines()
    assert len(core_lines) <= 1200

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Pillar 5.2 — Multi-Site Runtime Isolation & Global MediaBudgetManager
# ---------------------------------------------------------------------------


async def test_pillar52_multi_site_runtime_isolation_and_global_media_budget(
    hass: Any,
) -> None:
    """Verify two SiteRuntime instances isolate caches/stores while honoring MediaBudgetManager limits."""
    primary = get_site_runtime(hass, "primary")
    guest = get_site_runtime(hass, "guest_house")
    assert primary is not guest
    assert primary.site_id == "primary"
    assert guest.site_id == "guest_house"

    art_key = ("art_a", 128, 128, False, 1.0)
    primary.image_cache.artwork[art_key] = b"primary-jpeg"
    guest.image_cache.artwork[art_key] = b"guest-jpeg"
    assert primary.image_cache.artwork.get(art_key) == b"primary-jpeg"
    assert guest.image_cache.artwork.get(art_key) == b"guest-jpeg"

    clear_site_http_caches(hass, site_id="guest_house")
    assert guest.image_cache.artwork.get(art_key) is None
    assert primary.image_cache.artwork.get(art_key) == b"primary-jpeg"

    # Separate persistent audit stores per site
    audit_primary = get_audit_store(hass, "primary")
    audit_guest = get_audit_store(hass, "guest_house")
    assert audit_primary is not audit_guest
    audit_primary.record(action="test_p", message="primary event")
    audit_guest.record(action="test_g", message="guest event")
    assert [e["action"] for e in audit_primary.entries()] == ["test_p"]
    assert [e["action"] for e in audit_guest.entries()] == ["test_g"]

    # Unified MediaBudgetManager enforces bounded global async & Pillow limits
    assert primary.media_budget.max_total_async == DEFAULT_MAX_TOTAL_ASYNC_SLOTS
    assert primary.media_budget.max_pillow_threads == DEFAULT_MAX_PILLOW_THREADS
    async with primary.media_budget.acquire_async("image"):
        snap = primary.media_budget.snapshot()
        assert snap["active"]["image"] == 1
        assert snap["total_async_active"] == 1
    assert primary.media_budget.snapshot()["total_async_active"] == 0


# ---------------------------------------------------------------------------
# Pillar 5.3 — SettingSpec Single-Source Parity
# ---------------------------------------------------------------------------


def test_pillar53_setting_spec_single_source_parity() -> None:
    """Verify every consumer key set derives identically from `setting_specs.py`."""
    assert len(SETTING_SPECS) > 40
    assert GLOBAL_CONFIG_KEYS == SPEC_GLOBAL_KEYS
    assert SYSTEM_ENTITY_KEYS == SPEC_SYSTEM_ENTITY
    assert SYSTEM_SETTING_KEYS == SPEC_SYSTEM_SETTING
    assert BACKUP_EXTRA_SYSTEM_KEYS == SPEC_BACKUP_EXTRA
    assert DEVICE_TEXT_KEYS == SPEC_DEVICE_TEXT
    assert DEVICE_BOOL_KEYS == SPEC_DEVICE_BOOL
    assert DEVICE_SETTING_KEYS == SPEC_DEVICE_SETTING
    assert DEVICE_CONFIG_EXPORT_KEYS == SPEC_DEVICE_EXPORT
    assert SENSITIVE_PERIMETER_CONFIG_KEYS == SPEC_SENSITIVE_KEYS
    assert len(COMMAND_POLICIES) == 43


# ---------------------------------------------------------------------------
# Pillar 5.3 — CommandBus RBAC, Site Scope, MCP Shield & Declarative Rev
# ---------------------------------------------------------------------------


async def test_pillar53_command_bus_rbac_site_scope_mcp_privacy_and_declarative_rev(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify CommandBus enforces RBAC roles, site boundaries, MCP shield, declarative rev, and lifecycle commands."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    bus = get_command_bus(hass)

    # 1) Viewer role denied on operator and admin commands
    viewer = ActorContext(user_id="u_viewer", role="viewer", origin="studio")
    for cmd, scope, payload in (
        ("device_action", "device", {"action": "find_my"}),
        ("save_system_config", "system", {"config": {CONF_WEATHER_ENTITY: ""}}),
        ("rotate_signing_key", "system", {}),
    ):
        with pytest.raises(StudioCommandError) as exc:
            await bus.async_execute(
                cmd,
                payload,
                actor=viewer,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc.value.code == "not_allowed"

    # 2) Operator role denied on admin-only commands
    operator = ActorContext(user_id="u_op", role="operator", origin="studio")
    for admin_cmd, scope, payload in (
        ("save_system_config", "system", {"config": {CONF_WEATHER_ENTITY: ""}}),
        ("rotate_signing_key", "system", {}),
        ("reset_device", "device", {"device_settings": False, "latter_options": True}),
    ):
        with pytest.raises(StudioCommandError) as exc:
            await bus.async_execute(
                admin_cmd,
                payload,
                actor=operator,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc.value.code == "not_allowed"

    # 3) Cross-site boundary enforcement (device in primary vs actor scoped to guest_house)
    guest_admin = ActorContext(
        user_id="u_guest", role="admin", site_scope="guest_house", origin="studio"
    )
    with pytest.raises(StudioCommandError) as exc_site:
        await bus.async_execute(
            "save_device_config",
            {"config": {"manual_brightness": 55}},
            actor=guest_admin,
            scope="device",
            coordinator=coord,
        )
    assert exc_site.value.code == "not_allowed"

    # Wildcard site_scope="*" is permitted across sites
    super_admin = ActorContext(
        user_id="u_super", role="admin", site_scope="*", origin="studio"
    )
    res_super = await bus.async_execute(
        "save_device_config",
        {"config": {"manual_brightness": 55}},
        actor=super_admin,
        scope="device",
        coordinator=coord,
    )
    assert res_super["device_config_rev"] == coord.prefs.device_config_rev

    # 4) MCP Privacy Shield blocks sensitive_admin & destructive reset commands + perimeter in backup bundles
    mcp = ActorContext(user_id="u_mcp", role="admin", origin="mcp")
    for blocked_cmd, scope, payload in (
        ("set_security_pin", "system", {"pin": "1234"}),
        ("rotate_signing_key", "system", {}),
        ("mint_camera_preview_url", "system", {"camera_entity": "camera.front"}),
        ("remove_device", "system", {"subentry_id": coord.subentry_id}),
        ("reset_device", "device", {"device_settings": False, "latter_options": True}),
    ):
        with pytest.raises(StudioCommandError) as exc_mcp:
            await bus.async_execute(
                blocked_cmd,
                payload,
                actor=mcp,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc_mcp.value.code == "not_allowed"

    # Non-secret JSON backup export is allowed for MCP (and audited), while perimeter restore is blocked
    mcp_exp = await bus.async_execute("export_system_backup", {}, actor=mcp, scope="system")
    assert mcp_exp["bundle"]["scope"] == "system"

    # Backup bundle carrying perimeter key blocked for MCP
    perimeter_bundle = {
        "scope": "device",
        "version": 1,
        "device": {"device_config": {CONF_SECURITY_PIN_POLICY: "allow"}},
    }
    with pytest.raises(StudioCommandError) as exc_bundle:
        await bus.async_execute(
            "import_device_backup",
            {"bundle": perimeter_bundle},
            actor=mcp,
            scope="device",
            coordinator=coord,
        )
    assert exc_bundle.value.code == "not_allowed"

    # 5) Declarative expected_config_rev enforcement on previously-uncovered mutating commands
    stale_sys_rev = get_system_config_rev(hass) + 999
    stale_dev_rev = coord.prefs.device_config_rev + 999
    for rev_cmd, scope, payload in (
        ("rotate_signing_key", "system", {"expected_config_rev": stale_sys_rev}),
        ("set_security_pin", "system", {"pin": "2468", "expected_config_rev": stale_sys_rev}),
        ("create_photo_collection", "system", {"name": "Trips", "expected_config_rev": stale_sys_rev}),
        ("delete_photo", "system", {"photo_id": "upload:missing", "expected_config_rev": stale_sys_rev}),
        ("remove_device", "system", {"subentry_id": coord.subentry_id, "expected_config_rev": stale_sys_rev}),
        (
            "add_ble_device",
            "system",
            {"name": "TagX", "target_address": "AA:BB:CC:DD:EE:FF", "expected_config_rev": stale_sys_rev},
        ),
        ("calibrate_area_illuminance", "system", {"expected_config_rev": stale_sys_rev}),
        (
            "reset_device",
            "device",
            {
                "device_settings": False,
                "latter_options": True,
                "expected_config_rev": stale_dev_rev,
            },
        ),
    ):
        with pytest.raises(StudioCommandError) as exc_rev:
            await bus.async_execute(
                rev_cmd,
                payload,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc_rev.value.code == "conflict", f"{rev_cmd} did not reject stale rev"

    # ActorContext.expected_rev fallback also triggers conflict
    stale_actor = ActorContext(role="admin", expected_rev=stale_sys_rev)
    with pytest.raises(StudioCommandError) as exc_actor_rev:
        await bus.async_execute("rotate_signing_key", {}, actor=stale_actor, scope="system")
    assert exc_actor_rev.value.code == "conflict"

    # 6) Lifecycle commands work end-to-end through CommandBus
    sys_exp = await bus.async_execute("export_system_backup", {}, scope="system")
    assert sys_exp["bundle"]["scope"] == "system"
    dev_exp = await bus.async_execute(
        "export_device_backup", {}, scope="device", coordinator=coord
    )
    assert dev_exp["bundle"]["scope"] == "device"
    reset_res = await bus.async_execute(
        "reset_device",
        {"device_settings": False, "latter_options": True},
        scope="device",
        coordinator=coord,
    )
    assert reset_res["reset_parts"] == ["Latter options"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Pillar 5.3 — QueryBus Typed Queries & RBAC
# ---------------------------------------------------------------------------


async def test_pillar53_query_bus_typed_queries_and_rbac(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify QueryBus executes all 12 typed queries and enforces viewer vs admin RBAC."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    qbus = get_query_bus(hass)

    viewer = ActorContext(user_id="u_v", role="viewer", origin="studio")
    admin = ActorContext(user_id="u_a", role="admin", origin="studio")

    # Viewer can read standard operational views
    assert qbus.query("studio_state", {"subentry_id": coord.subentry_id}, actor=viewer)["type"] == "state"
    assert qbus.query(
        "studio_partial_state",
        {"subentry_id": coord.subentry_id, "sections": ["issues"]},
        actor=viewer,
    )["partial_sections"] is True
    assert "system_devices" in qbus.query("system", actor=viewer)
    assert "discovered_latter_devices" in qbus.query("devices", actor=viewer)
    assert qbus.query("device_detail", {"subentry_id": coord.subentry_id}, actor=viewer)["subentry_id"] == coord.subentry_id
    assert "device_groups" in qbus.query("groups", actor=viewer)
    assert "area_presence_grid" in qbus.query("presence", actor=viewer)
    assert "photo_collections" in qbus.query("photos", actor=viewer)
    assert "catalog" in qbus.query("catalog", {"subentry_id": coord.subentry_id}, actor=viewer)
    assert "issues" in qbus.query("issues", actor=viewer)

    # Viewer denied on admin-only queries (logs, backup_export)
    for restricted in ("logs", "backup_export"):
        with pytest.raises(StudioCommandError) as exc_q:
            qbus.query(restricted, actor=viewer)
        assert exc_q.value.code == "not_allowed"

    # Admin succeeds on logs and backup_export (system + device)
    assert "internal_logs" in qbus.query("logs", actor=admin)
    assert qbus.query("backup_export", {"scope": "system"}, actor=admin)["bundle"]["scope"] == "system"
    assert (
        qbus.query("backup_export", {"scope": "device", "subentry_id": coord.subentry_id}, actor=admin)["bundle"]["scope"]
        == "device"
    )

    # Error paths: unknown query, missing device, cross-site denial
    with pytest.raises(StudioCommandError) as exc_unk:
        qbus.query("nonexistent_query", actor=admin)
    assert exc_unk.value.code == "unknown_query"

    with pytest.raises(StudioCommandError) as exc_miss:
        qbus.query("device_detail", {"subentry_id": "missing_id"}, actor=admin)
    assert exc_miss.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_bmiss:
        qbus.query("backup_export", {"scope": "device", "subentry_id": "missing_id"}, actor=admin)
    assert exc_bmiss.value.code == "not_found"

    other_site_viewer = ActorContext(role="viewer", site_scope="beach_house")
    with pytest.raises(StudioCommandError) as exc_qsite:
        qbus.query("device_detail", {"subentry_id": coord.subentry_id}, actor=other_site_viewer)
    assert exc_qsite.value.code == "not_allowed"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Pillar 5.3 — Atomic Staged Batch Apply & Stable-ID Backup Restore
# ---------------------------------------------------------------------------


async def test_pillar53_atomic_batch_apply_and_stable_id_backup_restore(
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


# ---------------------------------------------------------------------------
# Pillar 5.3 — Persistent SecurityAuditStore Ring, Reload & Diagnostics
# ---------------------------------------------------------------------------


async def test_pillar53_persistent_security_audit_store_ring_reload_and_diagnostics(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify SecurityAuditStore ring cap (200), disk persistence across reload, Studio logs, and Diagnostics."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    store = get_audit_store(hass)

    # 1) Ring buffer caps strictly at MAX_AUDIT_ENTRIES (200)
    for i in range(MAX_AUDIT_ENTRIES + 25):
        store.record(action=f"evt_{i:03d}", message=f"msg {i}")
    rows = store.entries()
    assert len(rows) == MAX_AUDIT_ENTRIES
    assert rows[0]["action"] == "evt_025"
    assert rows[-1]["action"] == f"evt_{MAX_AUDIT_ENTRIES + 24:03d}"

    # 2) Flush and re-load from HA Store verifies persistence across restarts
    await store.async_flush(close=False)
    assert store.is_dirty is False
    reloaded = SecurityAuditStore(hass)
    await reloaded.async_load()
    assert reloaded.loaded is True
    assert len(reloaded.entries()) == MAX_AUDIT_ENTRIES
    assert reloaded.entries()[-1]["action"] == rows[-1]["action"]

    # 3) Audited command + denied command record to store, appear in combined Studio logs & Diagnostics
    store.clear()
    await async_execute_studio_command(
        hass, "rotate_signing_key", {}, scope="system"
    )
    with pytest.raises(StudioCommandError):
        await async_execute_studio_command(
            hass,
            "rotate_signing_key",
            {},
            scope="system",
            actor=ActorContext(user_id="viewer_1", role="viewer"),
        )

    audit_rows = store.entries()
    assert any(r["action"] == "rotate_signing_key" and r["outcome"] == "ok" for r in audit_rows)
    assert any(r["action"] == "rotate_signing_key" and r["outcome"] == "denied" for r in audit_rows)

    # Clear volatile internal_logs -> persistent security audit rows STILL appear in combined logs
    await async_execute_studio_command(hass, "clear_internal_logs", {}, scope="system")
    combined = get_combined_system_and_studio_logs(hass)
    assert any(row["source"].startswith("audit.") for row in combined)

    # Diagnostics surfaces security_audit_log
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert "security_audit_log" in diag
    assert any(r["action"] == "rotate_signing_key" for r in diag["security_audit_log"])

    # WS export/import/reset also route through CommandBus cleanly
    conn = make_ws_connection(hass)
    res_exp = await call_ws(hass, conn, 1, "latter/system/export", studio_rev=STUDIO_REV)
    assert res_exp and res_exp["success"] is True
    assert res_exp["result"]["bundle"]["scope"] == "system"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Pillar 5.4 — MA 7-Entrypoint Capability Probe & Identity Tightening
# ---------------------------------------------------------------------------


async def test_pillar54_ma_capability_probe_degraded_repair_and_identity_tightening(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA connect-time 7-entrypoint probe, Repair creation/clearing, Studio surfacing, and strict identity matching."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 1) Without MA installed -> connected=False, not degraded, no repair issue
    rep_none = probe_ma_capabilities(hass, force=True)
    assert rep_none.connected is False
    assert rep_none.is_degraded is False
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is None

    # 2) Degraded MA client (missing private methods) -> creates Repair issue & surfaces in Studio
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_probe_entry")
    ma_entry._async_set_state(hass, ConfigEntryState.LOADED, None)
    degraded_mass = SimpleNamespace(
        players=SimpleNamespace(),
        player_queues=SimpleNamespace(),
        music=SimpleNamespace(),
    )
    ma_entry.runtime_data = SimpleNamespace(mass=degraded_mass)

    rep_deg = probe_ma_capabilities(hass, force=True)
    assert rep_deg.connected is True
    assert rep_deg.is_degraded is True
    assert set(rep_deg.degraded) == set(MA_PRIVATE_CAPABILITY_KEYS)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is not None

    studio_state = build_studio_state_payload(hass, coord, include_catalog=False)
    assert studio_state["system_info"]["ma_capabilities"]["connected"] is True
    assert len(studio_state["system_info"]["ma_capabilities"]["degraded"]) == 7

    # 3) Full healthy MA client (all 7 entrypoints present) -> clears Repair issue!
    noop = AsyncMock()
    healthy_mass = SimpleNamespace(
        players=SimpleNamespace(get=lambda _pid: None),
        player_queues=SimpleNamespace(
            get=lambda _pid: None,
            play_index=noop,
            delete_item=noop,
            move_item=noop,
        ),
        music=SimpleNamespace(
            set_item_favorite=noop,
            get_item_by_uri=noop,
            get_track=noop,
            recently_played=noop,
            get_library_tracks=noop,
            get_library_artists=noop,
            get_library_albums=noop,
        ),
        metadata=SimpleNamespace(get_track_lyrics=noop),
    )
    ma_entry.runtime_data = SimpleNamespace(mass=healthy_mass)
    rep_ok = probe_ma_capabilities(hass, force=True)
    assert rep_ok.connected is True
    assert rep_ok.is_degraded is False
    assert rep_ok.degraded == ()
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is None

    # 4) Tightened identity.py rejects freeform ESPHome device with "Latter" model name but zero contract
    fake_esp_entry = add_mock_entry(hass, domain="esphome", entry_id="esp_impostor_1")
    impostor = register_device(
        hass,
        config_entry_id=fake_esp_entry.entry_id,
        identifiers={("esphome", "impostor_mac")},
        name="Latter Impostor",
        manufacturer="DIY",
        model="Latter Custom Board",
    )
    assert is_latter_compatible_esphome_device(hass, impostor) is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True
