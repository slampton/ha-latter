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
from custom_components.latter.cameras.stream_hub import get_camera_stream_hub
from custom_components.latter.const import (
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_SECURITY_PIN_POLICY,
    CONF_SITE_ID,
    CONF_WEATHER_ENTITY,
    DOMAIN,
    GLOBAL_CONFIG_KEYS,
    STUDIO_REV,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    get_system_config_rev,
    iter_coordinators,
)
from custom_components.latter.identity import is_latter_compatible_esphome_device
from custom_components.latter.media.ma_backend import (
    MA_PRIVATE_CAPABILITY_KEYS,
    async_set_favorite,
    probe_ma_capabilities,
)
from custom_components.latter.media_cache import (
    DEFAULT_MAX_AUDIO_SLOTS,
    DEFAULT_MAX_GRID_SLOTS,
    DEFAULT_MAX_IMAGE_SLOTS,
    DEFAULT_MAX_PILLOW_THREADS,
    DEFAULT_MAX_VIDEO_SLOTS,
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

    # Disjoint MediaBudgetManager enforces bounded per-resource async & Pillow limits
    assert primary.media_budget.max_total_async == (
        DEFAULT_MAX_VIDEO_SLOTS
        + DEFAULT_MAX_AUDIO_SLOTS
        + DEFAULT_MAX_GRID_SLOTS
        + DEFAULT_MAX_IMAGE_SLOTS
    )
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

    # 1) Guest role denied on member and admin commands
    guest = ActorContext(user_id="u_guest_role", role="guest", origin="studio")
    for cmd, scope, payload in (
        ("device_action", "device", {"action": "find_my"}),
        ("save_system_config", "system", {"config": {CONF_WEATHER_ENTITY: ""}}),
        ("rotate_signing_key", "system", {}),
    ):
        with pytest.raises(StudioCommandError) as exc:
            await bus.async_execute(
                cmd,
                payload,
                actor=guest,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc.value.code == "not_allowed"

    # 2) Member role denied on admin-only commands
    member = ActorContext(user_id="u_mem", role="member", origin="studio")
    for admin_cmd, scope, payload in (
        ("save_system_config", "system", {"config": {CONF_WEATHER_ENTITY: ""}}),
        ("rotate_signing_key", "system", {}),
        ("reset_device", "device", {"device_settings": False, "latter_options": True}),
    ):
        with pytest.raises(StudioCommandError) as exc:
            await bus.async_execute(
                admin_cmd,
                payload,
                actor=member,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc.value.code == "not_allowed"

    # 2b) msp_admin allowed on sensitive_admin & perimeter in interactive Studio, DENIED on privacy_shielded & MCP
    msp_admin = ActorContext(
        user_id="u_msp", role="msp_admin", site_scope="*", origin="studio"
    )
    await bus.async_execute("rotate_signing_key", {}, actor=msp_admin, scope="system")
    await bus.async_execute(
        "save_device_config",
        {"config": {CONF_SECURITY_PIN_POLICY: "auto"}},
        actor=msp_admin,
        scope="device",
        coordinator=coord,
    )
    with pytest.raises(StudioCommandError) as exc_msp_priv:
        await bus.async_execute(
            "mint_camera_preview_url",
            {"camera_entity": "camera.front"},
            actor=msp_admin,
            scope="system",
        )
    assert exc_msp_priv.value.code == "not_allowed"

    msp_mcp = ActorContext(
        user_id="u_msp_mcp", role="msp_admin", site_scope="*", origin="mcp"
    )
    with pytest.raises(StudioCommandError) as exc_msp_mcp:
        await bus.async_execute("rotate_signing_key", {}, actor=msp_mcp, scope="system")
    assert exc_msp_mcp.value.code == "not_allowed"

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

    # Backup export/import are blocked for MCP (`mcp_exposed=False`), while MCP can edit non-perimeter device config
    with pytest.raises(StudioCommandError) as exc_mcp_exp:
        await bus.async_execute("export_system_backup", {}, actor=mcp, scope="system")
    assert exc_mcp_exp.value.code == "not_allowed"

    mcp_save = await bus.async_execute(
        "save_device_config",
        {"config": {"manual_brightness": 61}},
        actor=mcp,
        scope="device",
        coordinator=coord,
    )
    assert mcp_save["device_config_rev"] == coord.prefs.device_config_rev

    with pytest.raises(StudioCommandError) as exc_mcp_perim:
        await bus.async_execute(
            "save_device_config",
            {"config": {CONF_SECURITY_PIN_POLICY: "allow"}},
            actor=mcp,
            scope="device",
            coordinator=coord,
        )
    assert exc_mcp_perim.value.code == "not_allowed"

    # Backup bundle carrying perimeter key also blocked for MCP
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

    guest = ActorContext(user_id="u_v", role="guest", origin="studio")
    admin = ActorContext(user_id="u_a", role="admin", origin="studio")

    # Guest can read standard operational views
    assert qbus.query("studio_state", {"subentry_id": coord.subentry_id}, actor=guest)["type"] == "state"
    assert qbus.query(
        "studio_partial_state",
        {"subentry_id": coord.subentry_id, "sections": ["issues"]},
        actor=guest,
    )["partial_sections"] is True
    assert "system_devices" in qbus.query("system", actor=guest)
    assert "discovered_latter_devices" in qbus.query("devices", actor=guest)
    assert qbus.query("device_detail", {"subentry_id": coord.subentry_id}, actor=guest)["subentry_id"] == coord.subentry_id
    assert "device_groups" in qbus.query("groups", actor=guest)
    assert "area_presence_grid" in qbus.query("presence", actor=guest)
    assert "photo_collections" in qbus.query("photos", actor=guest)
    assert "catalog" in qbus.query("catalog", {"subentry_id": coord.subentry_id}, actor=guest)
    assert "issues" in qbus.query("issues", actor=guest)

    # Guest denied on admin-only queries (logs, backup_export)
    for restricted in ("logs", "backup_export"):
        with pytest.raises(StudioCommandError) as exc_q:
            qbus.query(restricted, actor=guest)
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

    other_site_guest = ActorContext(role="guest", site_scope="beach_house")
    with pytest.raises(StudioCommandError) as exc_qsite:
        qbus.query("device_detail", {"subentry_id": coord.subentry_id}, actor=other_site_guest)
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
            actor=ActorContext(user_id="guest_1", role="guest"),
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

    # 4) Tightened identity.py rejects freeform ESPHome device with "Latter" model name or "splatter." sw_version
    fake_esp_entry = add_mock_entry(hass, domain="esphome", entry_id="esp_impostor_1")
    impostor = register_device(
        hass,
        config_entry_id=fake_esp_entry.entry_id,
        identifiers={("esphome", "impostor_mac")},
        name="Latter Impostor",
        manufacturer="DIY",
        model="Latter Custom Board",
        sw_version="2026.12.0 (splatter.board 1.0)",
    )
    assert is_latter_compatible_esphome_device(hass, impostor) is False

    genuine_sw = register_device(
        hass,
        config_entry_id=fake_esp_entry.entry_id,
        identifiers={("esphome", "genuine_mac")},
        name="Genuine Display",
        manufacturer="Waveshare",
        model="ESP32-S3",
        sw_version="2026.12.0 (latter.pocket 0.9.0)",
    )
    assert is_latter_compatible_esphome_device(hass, genuine_sw) is True

    # 5) Transient MA runtime error creates Repair, then subsequent success auto-clears it
    failing_fav = AsyncMock(side_effect=RuntimeError("transient MA disconnect"))
    healthy_mass.music.set_item_favorite = failing_fav
    assert (
        await async_set_favorite(
            hass,
            None,
            "library://track/1",
            target_fav=True,
            is_current_track=False,
        )
        is False
    )
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is not None
    assert "item_favorite" in probe_ma_capabilities(hass).runtime_errors

    healthy_mass.music.set_item_favorite = AsyncMock()
    assert (
        await async_set_favorite(
            hass,
            None,
            "library://track/1",
            target_fav=True,
            is_current_track=False,
        )
        is True
    )
    assert probe_ma_capabilities(hass).runtime_errors == {}
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_phase5_multi_site_isolation_mcp_shield_and_mid_commit_rollback(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify strict multi-site isolation, MCP group/backup perimeter shield, and atomic Phase 2 rollback."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="guest_panel",
        name="Guest Panel",
        mac="aa:bb:cc:dd:ee:09",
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

    # Put coord2 into site "guest_house" while coord1 stays in "primary"
    coord2.update_device_config(
        {**coord2.device_data, CONF_SITE_ID: "guest_house", "manual_brightness": 45},
        mark_applied=True,
    )
    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "primary", "manual_brightness": 35, CONF_SECURITY_PIN_POLICY: "block"},
        mark_applied=True,
    )

    bus = get_command_bus(hass)
    qbus = get_query_bus(hass)
    primary_admin = ActorContext(user_id="u_p", role="admin", site_scope="primary")
    guest_admin = ActorContext(user_id="u_g", role="admin", site_scope="guest_house")
    wildcard_admin = ActorContext(user_id="u_w", role="admin", site_scope="*")
    mcp_admin = ActorContext(user_id="u_m", role="admin", site_scope="*", origin="mcp")

    # 1) Primary admin batch target="all" ONLY mutates primary device, never guest_house
    await bus.async_execute(
        "apply_batch_device_setting",
        {"target": "all", "config": {"manual_brightness": 66}},
        actor=primary_admin,
        scope="system",
    )
    assert coord1.device_data["manual_brightness"] == 66
    assert coord2.device_data["manual_brightness"] == 45

    # 2) Primary admin explicit cross-site per_device_patches & copy_pinned_from_device DENIED
    with pytest.raises(StudioCommandError) as exc_patch:
        await bus.async_execute(
            "apply_batch_device_setting",
            {"per_device_patches": {coord2.subentry_id: {"manual_brightness": 99}}},
            actor=primary_admin,
            scope="system",
        )
    assert exc_patch.value.code == "not_allowed"

    with pytest.raises(StudioCommandError) as exc_target:
        await bus.async_execute(
            "apply_batch_device_setting",
            {"target": coord2.device_slug, "config": {"manual_brightness": 99}},
            actor=primary_admin,
            scope="system",
        )
    assert exc_target.value.code == "not_allowed"

    with pytest.raises(StudioCommandError) as exc_copy:
        await bus.async_execute(
            "copy_pinned_from_device",
            {"source_subentry_id": coord2.subentry_id},
            actor=primary_admin,
            scope="device",
            coordinator=coord1,
        )
    assert exc_copy.value.code == "not_allowed"

    # Secondary-site admin cannot overwrite System-wide global_config via import_system_backup
    with pytest.raises(StudioCommandError) as exc_guest_imp:
        await bus.async_execute(
            "import_system_backup",
            {"bundle": {"schema": "latter.backup.v1", "scope": "system", "global_config": {}}},
            actor=guest_admin,
            scope="system",
        )
    assert exc_guest_imp.value.code == "not_allowed"

    # 3) Guest admin can batch-update its own site, and QueryBus filters by site_scope
    await bus.async_execute(
        "apply_batch_device_setting",
        {"target": "all", "config": {"manual_brightness": 58}},
        actor=guest_admin,
        scope="system",
    )
    assert coord2.device_data["manual_brightness"] == 58
    assert coord1.device_data["manual_brightness"] == 66

    guest_devs = qbus.query("devices", actor=guest_admin)["system_devices"]
    assert [d["subentry_id"] for d in guest_devs] == [coord2.subentry_id]
    primary_exp = await bus.async_execute("export_system_backup", {}, actor=primary_admin, scope="system")
    assert primary_exp["bundle"]["device_count"] == 1

    # 4) MCP Privacy Shield blocks perimeter keys hidden inside global_config.device_groups in backup bundle
    sneaky_bundle = {
        "schema": "latter.backup.v1",
        "scope": "system",
        "global_config": {
            CONF_DEVICE_GROUPS: [
                {
                    "id": "evil_group",
                    "name": "Evil Group",
                    "include_interface": True,
                    "device_config": {CONF_SECURITY_PIN_POLICY: "allow"},
                }
            ]
        },
        "devices": {},
    }
    with pytest.raises(StudioCommandError) as exc_mcp_grp:
        await bus.async_execute(
            "import_system_backup",
            {"bundle": sneaky_bundle},
            actor=mcp_admin,
            scope="system",
        )
    assert exc_mcp_grp.value.code == "not_allowed"

    # 5) MCP switching device_group cannot downgrade device's security_pin_policy="block"
    get_global_config(hass)[CONF_DEVICE_GROUPS] = [
        {
            "id": "open_grp",
            "name": "Open Group",
            "builtin": False,
            "include_display": False,
            "include_interface": True,
            "device_config": {
                CONF_SECURITY_PIN_POLICY: "allow",
                "clock_face": "word_clock",
            },
        }
    ]
    await bus.async_execute(
        "save_device_config",
        {"config": {CONF_DEVICE_GROUP: "open_grp"}},
        actor=mcp_admin,
        scope="device",
        coordinator=coord1,
    )
    assert coord1.device_data[CONF_SECURITY_PIN_POLICY] == "block"

    # 6) Atomic Phase 2 rollback on batch apply when second coordinator raises mid-commit
    before_bri_1 = coord1.device_data["manual_brightness"]
    before_rev_1 = coord1.prefs.device_config_rev

    async def _boom_apply() -> None:
        raise RuntimeError("simulated mid-commit apply failure")

    orig_apply_2 = coord2.async_apply_options
    monkeypatch.setattr(coord2, "async_apply_options", _boom_apply)
    with pytest.raises(RuntimeError, match="simulated mid-commit"):
        await bus.async_execute(
            "apply_batch_device_setting",
            {
                "per_device_patches": {
                    coord1.subentry_id: {"manual_brightness": 91},
                    coord2.subentry_id: {"manual_brightness": 92},
                }
            },
            actor=wildcard_admin,
            scope="system",
        )
    assert coord1.device_data["manual_brightness"] == before_bri_1
    assert coord1.prefs.device_config_rev == before_rev_1

    # 7) Atomic Phase 2 rollback on System backup restore when second coordinator fails mid-commit
    full_bundle = build_backup_bundle(
        hass=hass, scope="system", coordinators=[coord1, coord2]
    )
    bkey1, _, _ = resolve_coordinator_backup_identity(hass, coord1)
    bkey2, _, _ = resolve_coordinator_backup_identity(hass, coord2)
    full_bundle["global_config"][CONF_WEATHER_ENTITY] = "weather.rollback_test"
    full_bundle["devices"][bkey1]["device_config"]["manual_brightness"] = 19
    full_bundle["devices"][bkey2]["device_config"]["manual_brightness"] = 29
    prev_weather = get_global_config(hass).get(CONF_WEATHER_ENTITY)
    with pytest.raises(RuntimeError, match="simulated mid-commit"):
        await async_restore_backup_bundle(
            hass, bundle=full_bundle, coordinators=[coord1, coord2]
        )
    assert get_global_config(hass).get(CONF_WEATHER_ENTITY) == prev_weather
    assert coord1.device_data["manual_brightness"] == before_bri_1
    monkeypatch.setattr(coord2, "async_apply_options", orig_apply_2)

    # 8) Camera stream hub wires SiteRuntime.media_budget + SiteRuntime.image_cache into transcode_camera_frame
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 20, 30)).save(buf, format="JPEG")
    raw_jpg = buf.getvalue()
    site = get_site_runtime(hass)
    site.image_cache.clear()
    hub = get_camera_stream_hub(hass)
    from homeassistant.components import camera as ha_camera

    monkeypatch.setattr(
        ha_camera,
        "async_get_image",
        AsyncMock(return_value=SimpleNamespace(content=raw_jpg)),
    )
    out_jpg, from_warm = await hub.async_get_snapshot(
        "camera.front_door", 64, 64, fit="fill", circular_mask=True
    )
    assert from_warm is False
    assert out_jpg.startswith(b"\xff\xd8")
    assert (64, 64) in site.image_cache.circular_masks

    # Multi-site audit store entries aggregate into Diagnostics
    get_audit_store(hass, "guest_house").record(action="guest_evt", message="from guest")
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert any(r["action"] == "guest_evt" for r in diag["security_audit_log"])

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_phase5_multisite_privilege_escalation_and_site_migration_blocked(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
) -> None:
    """Verify secondary-site actors cannot bypass System site checks or migrate Devices across sites."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="guest_panel_esc",
        name="Guest Panel Esc",
        mac="aa:bb:cc:dd:ee:19",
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

    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "primary", "manual_brightness": 30},
        mark_applied=True,
    )
    coord2.update_device_config(
        {**coord2.device_data, CONF_SITE_ID: "guest_house", "manual_brightness": 40},
        mark_applied=True,
    )

    bus = get_command_bus(hass)
    guest_admin = ActorContext(user_id="u_g", role="admin", site_scope="guest_house")
    primary_admin = ActorContext(user_id="u_p", role="admin", site_scope="primary")

    # 1) import_system_backup with guest expected_device_revs must NOT bypass DEFAULT_SITE_ID check
    prev_weather = get_global_config(hass).get(CONF_WEATHER_ENTITY)
    with pytest.raises(StudioCommandError) as exc_imp_bypass:
        await bus.async_execute(
            "import_system_backup",
            {
                "bundle": {
                    "schema": "latter.backup.v1",
                    "scope": "system",
                    "global_config": {CONF_WEATHER_ENTITY: "weather.pwned"},
                    "devices": {},
                },
                "expected_device_revs": {coord2.subentry_id: coord2.prefs.device_config_rev},
            },
            actor=guest_admin,
            scope="system",
        )
    assert exc_imp_bypass.value.code == "not_allowed"
    assert get_global_config(hass).get(CONF_WEATHER_ENTITY) == prev_weather

    # 2) create_device_group & update_group_baseline with guest source_subentry_id must NOT bypass DEFAULT_SITE_ID
    prev_groups = list(get_global_config(hass).get(CONF_DEVICE_GROUPS) or [])
    with pytest.raises(StudioCommandError) as exc_grp_create:
        await bus.async_execute(
            "create_device_group",
            {"name": "Rogue Guest Group", "source_subentry_id": coord2.subentry_id},
            actor=guest_admin,
            scope="system",
        )
    assert exc_grp_create.value.code == "not_allowed"
    assert list(get_global_config(hass).get(CONF_DEVICE_GROUPS) or []) == prev_groups

    with pytest.raises(StudioCommandError) as exc_grp_upd:
        await bus.async_execute(
            "update_group_baseline",
            {
                "group_id": "pocket_carry",
                "source_subentry_id": coord2.subentry_id,
                "copy_keys": ["tap_to_wake"],
            },
            actor=guest_admin,
            scope="system",
        )
    assert exc_grp_upd.value.code == "not_allowed"

    # 3) import_device_backup cannot migrate a Device to another site (or empty -> primary)
    for target_site in ("primary", "other_site", ""):
        with pytest.raises(StudioCommandError) as exc_mig:
            await bus.async_execute(
                "import_device_backup",
                {
                    "bundle": {
                        "schema": "latter.backup.v1",
                        "scope": "device",
                        "device": {
                            "device_config": {
                                CONF_SITE_ID: target_site,
                                "manual_brightness": 88,
                            }
                        },
                    }
                },
                actor=guest_admin,
                scope="device",
                coordinator=coord2,
            )
        assert exc_mig.value.code == "not_allowed"
    assert coord2.device_data[CONF_SITE_ID] == "guest_house"
    assert coord2.device_data["manual_brightness"] == 40

    # Same-site import_device_backup is allowed for guest_admin
    await bus.async_execute(
        "import_device_backup",
        {
            "bundle": {
                "schema": "latter.backup.v1",
                "scope": "device",
                "device": {
                    "device_config": {
                        CONF_SITE_ID: "guest_house",
                        "manual_brightness": 57,
                    }
                },
            }
        },
        actor=guest_admin,
        scope="device",
        coordinator=coord2,
    )
    assert coord2.device_data[CONF_SITE_ID] == "guest_house"
    assert coord2.device_data["manual_brightness"] == 57

    # 4) Primary admin cannot embed a secondary site_id in System backup devices
    bkey1, _, _ = resolve_coordinator_backup_identity(hass, coord1)
    with pytest.raises(StudioCommandError) as exc_sys_mig:
        await bus.async_execute(
            "import_system_backup",
            {
                "bundle": {
                    "schema": "latter.backup.v1",
                    "scope": "system",
                    "global_config": {},
                    "devices": {
                        bkey1: {
                            "device_config": {
                                CONF_SITE_ID: "guest_house",
                                "manual_brightness": 44,
                            }
                        }
                    },
                }
            },
            actor=primary_admin,
            scope="system",
        )
    assert exc_sys_mig.value.code == "not_allowed"
    assert coord1.device_data[CONF_SITE_ID] == "primary"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_phase5_query_bus_site_isolation_and_ws_routing(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify QueryBus site isolation on partial/detail/survey queries and full Studio WS QueryBus routing."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="guest_panel_qry",
        name="Guest Panel Qry",
        mac="aa:bb:cc:dd:ee:29",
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

    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "primary"}, mark_applied=True
    )
    coord2.update_device_config(
        {**coord2.device_data, CONF_SITE_ID: "guest_house"}, mark_applied=True
    )

    get_audit_store(hass, "primary").clear()
    get_audit_store(hass, "guest_house").clear()
    get_audit_store(hass, "primary").record(
        action="primary_secret_act", message="primary-only audit detail"
    )
    get_audit_store(hass, "guest_house").record(
        action="guest_visible_act", message="guest-only audit detail"
    )

    qbus = get_query_bus(hass)
    guest_admin = ActorContext(user_id="u_g", role="admin", site_scope="guest_house")

    # 1) studio_partial_state scopes system_devices and internal_logs to actor.site_scope
    partial = qbus.query(
        "studio_partial_state",
        {
            "subentry_id": coord2.subentry_id,
            "sections": ["system_devices", "internal_logs"],
            "include_logs": True,
        },
        actor=guest_admin,
    )
    assert [d["subentry_id"] for d in partial["system_devices"]] == [coord2.subentry_id]
    partial_msgs = [row["message"] for row in partial["internal_logs"]]
    assert any("guest_visible_act" in m for m in partial_msgs)
    assert not any("primary_secret_act" in m for m in partial_msgs)

    # 2) studio_state with include_logs scopes both system_devices and audit logs
    full_guest = qbus.query(
        "studio_state",
        {"subentry_id": coord2.subentry_id, "include_logs": True},
        actor=guest_admin,
    )
    assert [d["subentry_id"] for d in full_guest["system_devices"]] == [coord2.subentry_id]
    full_msgs = [row["message"] for row in full_guest["internal_logs"]]
    assert any("guest_visible_act" in m for m in full_msgs)
    assert not any("primary_secret_act" in m for m in full_msgs)

    # 3) device_detail scopes system_devices via system_section_override (no cross-site leak)
    detail = qbus.query(
        "device_detail",
        {"subentry_id": coord2.subentry_id},
        actor=guest_admin,
    )
    assert detail["subentry_id"] == coord2.subentry_id
    assert [d["subentry_id"] for d in detail["system_devices"]] == [coord2.subentry_id]

    # 4) survey_subentry_id is authorized against actor.site_scope across queries
    for qname, qparams in (
        ("studio_state", {"survey_subentry_id": coord1.subentry_id}),
        ("system", {"survey_subentry_id": coord1.subentry_id}),
        (
            "studio_state",
            {
                "subentry_id": coord2.subentry_id,
                "survey_subentry_id": coord1.subentry_id,
            },
        ),
    ):
        with pytest.raises(StudioCommandError) as exc_survey:
            qbus.query(qname, qparams, actor=guest_admin)
        assert exc_survey.value.code == "not_allowed"

    # Same-site survey_subentry_id is allowed
    same_survey = qbus.query(
        "studio_state",
        {"survey_subentry_id": coord2.subentry_id},
        actor=guest_admin,
    )
    assert [d["subentry_id"] for d in same_survey["system_devices"]] == [coord2.subentry_id]

    # 5) All WS reads hit QueryBus
    queried_names: list[str] = []
    orig_query = qbus.query

    def _spy_query(
        query_name: str,
        params: Any = None,
        *,
        actor: ActorContext | None = None,
    ) -> dict[str, Any]:
        queried_names.append(query_name)
        return orig_query(query_name, params, actor=actor)

    monkeypatch.setattr(qbus, "query", _spy_query)
    conn = make_ws_connection(hass)

    res_sub = await call_ws(
        hass, conn, 10, "latter/system/subscribe", subentry_id=coord1.subentry_id, studio_rev=STUDIO_REV
    )
    assert res_sub and res_sub["success"] is True
    assert queried_names[-1] == "resource_snapshot"
    # Clean up subscription
    if 10 in conn.subscriptions:
        conn.subscriptions.pop(10)()

    res_cmd = await call_ws(
        hass,
        conn,
        11,
        "latter/device/command",
        command="save_device_config",
        subentry_id=coord1.subentry_id,
        payload={"config": {"manual_brightness": 48}},
        studio_rev=STUDIO_REV,
    )
    assert res_cmd and res_cmd["success"] is True
    assert queried_names[-1] == "resource_snapshot"

    dev_bundle = build_backup_bundle(hass, "device", [coord1], target_coordinator=coord1)
    res_dimp = await call_ws(
        hass,
        conn,
        12,
        "latter/device/import",
        subentry_id=coord1.subentry_id,
        bundle=dev_bundle,
        studio_rev=STUDIO_REV,
    )
    assert res_dimp and res_dimp["success"] is True
    assert queried_names[-1] == "resource_snapshot"

    sys_bundle = build_backup_bundle(hass, "system", [coord1])
    res_simp = await call_ws(
        hass,
        conn,
        13,
        "latter/system/import",
        subentry_id=coord1.subentry_id,
        bundle=sys_bundle,
        studio_rev=STUDIO_REV,
    )
    assert res_simp and res_simp["success"] is True
    assert queried_names[-1] == "resource_snapshot"

    res_rst = await call_ws(
        hass,
        conn,
        14,
        "latter/device/reset",
        subentry_id=coord1.subentry_id,
        device_settings=False,
        latter_options=True,
        studio_rev=STUDIO_REV,
    )
    assert res_rst and res_rst["success"] is True
    assert queried_names[-1] == "resource_snapshot"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_phase5_locale_domain_data_rollback_deepcopy_and_multisite_uninstall(
    hass: Any,
    setup_latter_hub: Any,
) -> None:
    """Verify zero module locale globals, deep-copy rollback snapshots, and multi-site audit uninstall cleanup."""
    from custom_components.latter import async_remove_entry
    from custom_components.latter.audit_log import audit_storage_key_for_site
    from custom_components.latter.hub_registry import reset_domain_runtime_caches
    from custom_components.latter.studio.domains import common as common_mod

    # 1) No module-level mutable locale globals remain on studio/domains/common.py
    for removed_attr in (
        "_LOCALE_OVERLAYS_CACHE",
        "_LOCALES_LOADED",
        "_LOCALES_PRELOAD_SCHEDULED",
        "_LOCALES_PRELOAD_TASKS",
    ):
        assert not hasattr(common_mod, removed_attr)

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 2) Pending locale preload tasks & cache on LatterDomainData are cleaned up by reset_domain_runtime_caches
    dd = get_domain_data(hass)
    dd.studio_locale_overlays["fr"] = {"hello": "Bonjour"}
    dd.studio_locales_loaded = True
    dd.studio_locales_preload_scheduled = True
    blocker = asyncio.Event()
    pending_task: asyncio.Task[None] = asyncio.create_task(blocker.wait())
    dd.studio_locales_preload_tasks.add(pending_task)
    reset_domain_runtime_caches(hass)
    assert dd.studio_locale_overlays == {}
    assert dd.studio_locales_loaded is False
    assert dd.studio_locales_preload_scheduled is False
    assert not dd.studio_locales_preload_tasks
    with pytest.raises(asyncio.CancelledError):
        await pending_task

    # 3) CoordinatorPrefs.capture_rollback_snapshot deep-copies nested mutable lists/dicts
    coord.update_device_config(
        {
            **coord.device_data,
            CONF_SITE_ID: "guest_house",
            "dock_items": ["home", "music"],
        },
        mark_applied=True,
    )
    coord.prefs.applied_options_snapshot["nested_meta"] = {"items": ["orig"]}
    snap = coord.prefs.capture_rollback_snapshot()

    # Mutate live nested structures in place after snapshot capture
    coord.device_data["dock_items"].append("corrupted")
    coord.prefs.applied_options_snapshot["nested_meta"]["items"].append("corrupted")
    assert snap["device_data"]["dock_items"] == ["home", "music"]
    assert snap["applied_options_snapshot"]["nested_meta"]["items"] == ["orig"]

    async with coord.config_lock:
        await coord.prefs.async_restore_rollback_snapshot_locked(snap)
    assert coord.device_data["dock_items"] == ["home", "music"]
    assert coord.prefs.applied_options_snapshot["nested_meta"]["items"] == ["orig"]

    # 4) async_remove_entry removes ALL site-scoped audit log files (default, subentry site_id, and active SiteRuntime)
    from homeassistant.helpers.storage import Store

    from custom_components.latter.audit_log import AUDIT_STORAGE_VERSION

    for site_id in ("primary", "guest_house", "cabin"):
        st = get_audit_store(hass, site_id)
        st.record(action=f"evt_{site_id}", message=f"persisted {site_id}")
        await st.async_flush(close=False)

    stores_by_site = {
        site_id: Store[dict[str, Any]](
            hass, AUDIT_STORAGE_VERSION, audit_storage_key_for_site(site_id)
        )
        for site_id in ("primary", "guest_house", "cabin")
    }
    for site_id, st_probe in stores_by_site.items():
        loaded = await st_probe.async_load()
        assert isinstance(loaded, dict) and loaded.get("entries"), (
            f"Expected persisted audit store for {site_id}"
        )

    # Remove guest_house from active SiteRuntimes so we prove entry.subentries[CONF_SITE_ID] alone triggers removal,
    # while cabin remains in iter_site_runtimes(hass) to prove active SiteRuntime cleanup too.
    get_domain_data(hass).sites.pop("guest_house", None)

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    await hass.config_entries.async_remove(entry.entry_id)
    # Also ensure direct async_remove_entry works cleanly when called idempotently
    await async_remove_entry(hass, entry)

    for site_id, st_probe in stores_by_site.items():
        assert await st_probe.async_load() is None, (
            f"Audit store for {site_id} was not removed on uninstall"
        )
    assert get_domain_data(hass).sites == {}


async def test_phase5_query_bus_log_rbac_and_site_scope_normalization(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
) -> None:
    """Verify viewer/operator log RBAC enforcement and normalized empty/wildcard/explicit site_scope filters."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="guest_panel_norm",
        name="Guest Panel Norm",
        mac="aa:bb:cc:dd:ee:39",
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
    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "primary"}, mark_applied=True
    )
    coord2.update_device_config(
        {**coord2.device_data, CONF_SITE_ID: "guest_house"}, mark_applied=True
    )

    get_audit_store(hass, "primary").clear()
    get_audit_store(hass, "guest_house").clear()
    get_audit_store(hass, "primary").record(
        action="primary_only_evt", message="primary secret detail"
    )
    get_audit_store(hass, "guest_house").record(
        action="guest_only_evt", message="guest secret detail"
    )

    qbus = get_query_bus(hass)

    # 1) Empty / whitespace site_scope defaults strictly to primary and NEVER leaks guest_house logs
    for blank_scope in ("", "   "):
        blank_actor = ActorContext(user_id="u_blank", role="admin", site_scope=blank_scope)
        for qname, qparams in (
            ("logs", {}),
            ("studio_state", {"include_logs": True}),
            ("studio_partial_state", {"sections": ["internal_logs"]}),
        ):
            res = qbus.query(qname, qparams, actor=blank_actor)
            msgs = [row["message"] for row in res["internal_logs"]]
            assert any("primary_only_evt" in m for m in msgs)
            assert not any("guest_only_evt" in m for m in msgs)

    # 2) Padded wildcard " * " returns all sites; explicit site_id narrows wildcard queries
    padded_wild = ActorContext(user_id="u_w", role="admin", site_scope=" * ")
    all_msgs = [r["message"] for r in qbus.query("logs", actor=padded_wild)["internal_logs"]]
    assert any("primary_only_evt" in m for m in all_msgs)
    assert any("guest_only_evt" in m for m in all_msgs)

    narrow_logs = qbus.query("logs", {"site_id": "guest_house"}, actor=padded_wild)
    narrow_msgs = [r["message"] for r in narrow_logs["internal_logs"]]
    assert any("guest_only_evt" in m for m in narrow_msgs)
    assert not any("primary_only_evt" in m for m in narrow_msgs)

    narrow_devs = qbus.query("devices", {"site_id": "guest_house"}, actor=padded_wild)
    assert [d["subentry_id"] for d in narrow_devs["system_devices"]] == [coord2.subentry_id]

    # 3) Non-admin roles (guest & member) cannot bypass admin-only logs via studio_state/partial/system
    for non_admin_role in ("guest", "member"):
        actor = ActorContext(user_id="u_low", role=non_admin_role, site_scope="primary")  # type: ignore[arg-type]
        # Normal non-log reads remain allowed
        ok_state = qbus.query("studio_state", {"include_logs": False}, actor=actor)
        assert ok_state["internal_logs"] == []
        ok_partial = qbus.query(
            "studio_partial_state", {"sections": ["system_devices"]}, actor=actor
        )
        assert "internal_logs" not in ok_partial

        for qname, qparams in (
            ("studio_state", {"include_logs": True}),
            ("studio_partial_state", {"sections": ["system_log"]}),
            ("studio_partial_state", {"sections": ["internal_logs"]}),
            ("studio_partial_state", {"sections": ["issues"], "include_logs": True}),
            ("system", {"include_logs": True}),
        ):
            with pytest.raises(StudioCommandError) as exc_log:
                qbus.query(qname, qparams, actor=actor)
            assert exc_log.value.code == "not_allowed"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_phase5_edge_cases_malformed_bundles_photo_target_and_subscribe_migration(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify malformed backup errors, photo pool target isolation, subscribe migration, locale cancel, and orphan cleanup."""
    from pathlib import Path

    from homeassistant.helpers.storage import Store

    from custom_components.latter import async_remove_entry
    from custom_components.latter.audit_log import (
        AUDIT_STORAGE_VERSION,
        audit_storage_key_for_site,
    )
    from custom_components.latter.hub_registry import reset_domain_runtime_caches
    from custom_components.latter.studio import commands as studio_cmds
    from custom_components.latter.studio.domains import common as common_mod

    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    # Adopt a secondary-site device whose slug is literally "wallpaper" to test target collision
    esp2_dev, _esp2_mac = make_esphome_device(
        hass,
        slug="wallpaper",
        name="Wallpaper",
        mac="aa:bb:cc:dd:ee:49",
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
    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "primary"}, mark_applied=True
    )
    coord2.update_device_config(
        {**coord2.device_data, CONF_SITE_ID: "guest_house"}, mark_applied=True
    )

    bus = get_command_bus(hass)
    primary_admin = ActorContext(user_id="u_p", role="admin", site_scope="primary")
    wildcard_admin = ActorContext(user_id="u_w", role="admin", site_scope="*")

    # 1) set_device_photo_pool(target="wallpaper") is NOT falsely denied by cross-site slug "wallpaper"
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

    # Mixed-case site_id in System backup is normalized and blocked for primary_admin
    with pytest.raises(StudioCommandError) as exc_mixed_case:
        await bus.async_execute(
            "import_system_backup",
            {
                "bundle": {
                    "schema": "latter.backup.v1",
                    "scope": "system",
                    "devices": {
                        "bad_non_mapping": "ignored_by_extractor",
                        "k1": {"device_config": {CONF_SITE_ID: "GUEST_HOUSE"}},
                    },
                }
            },
            actor=primary_admin,
            scope="system",
        )
    assert exc_mixed_case.value.code == "not_allowed"

    # 3) ws_handle_subscribe scopes coordinator watchers and stops 4 Hz BLE survey deltas after site migration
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
    on_survey_delta, reg_sub_id = survey_cb_holder[0]
    assert reg_sub_id == coord1.subentry_id

    # Migrate coord1 to guest_house mid-subscription; survey delta & live push must drop coord1 cleanly
    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "guest_house"}, mark_applied=True
    )
    before_msgs = len(conn.messages)
    fake_tracker = SimpleNamespace(
        subentry_id=coord1.subentry_id,
        device_slug=coord1.device_slug,
        get_scanner_calibration_telemetry=lambda: [],
        winning_rssi=-55,
        winning_distance_m=1.2,
        packets_seen=3,
    )
    on_survey_delta(fake_tracker)
    await asyncio.sleep(0.3)
    await hass.async_block_till_done()
    assert not any(
        m.get("event", {}).get("type") == "ble_survey_delta"
        for m in conn.messages[before_msgs:]
    )
    # _live_spec_for_actor degrades both target and survey_subentry_id cleanly
    from custom_components.latter.studio.state_gates import parse_subscription_resources

    orig_spec = parse_subscription_resources(
        ["system", f"device/{coord1.subentry_id}", "presence"]
    )
    degraded_spec, survey_after = studio_cmds._live_spec_for_actor(
        hass, primary_admin, orig_spec, coord1.subentry_id
    )
    assert degraded_spec.device_subentry_id is None
    assert survey_after == ""
    assert studio_cmds._scoped_subscribe_coordinators(hass, primary_admin, None) == []
    if 21 in conn.subscriptions:
        conn.subscriptions.pop(21)()

    # 4) System WS command does not attribute audit target to an unrelated selected device
    coord1.update_device_config(
        {**coord1.device_data, CONF_SITE_ID: "primary"}, mark_applied=True
    )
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

    # 6) async_remove_entry discovers and removes orphaned .storage/latter.audit_log.<old_site> files
    orphan_site = "retired_annex"
    orphan_key = audit_storage_key_for_site(orphan_site)
    orphan_store = Store[dict[str, Any]](hass, AUDIT_STORAGE_VERSION, orphan_key)
    await orphan_store.async_save({"version": 1, "site_id": orphan_site, "entries": [{"action": "old"}]})
    storage_dir = Path(hass.config.path(".storage"))
    orphan_file = storage_dir / orphan_key

    def _seed_orphan() -> None:
        storage_dir.mkdir(parents=True, exist_ok=True)
        orphan_file.write_text("{}", encoding="utf-8")

    await hass.async_add_executor_job(_seed_orphan)
    try:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
        await hass.config_entries.async_remove(entry.entry_id)
        await async_remove_entry(hass, entry)
        assert await orphan_store.async_load() is None
    finally:
        await hass.async_add_executor_job(
            lambda: orphan_file.unlink(missing_ok=True)
        )
