"""Phase 5 architectural overhaul regression suite across Pillars 5.1, 5.2, 5.3, and 5.4."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
import pytest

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
from custom_components.latter.coordinator import DeviceConfigSnapshot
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
from custom_components.latter.studio.bus import (
    LocalSiteBackend,
    get_command_bus,
    get_query_bus,
    get_site_backend,
    list_registered_site_ids,
    register_site_backend,
)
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
from custom_components.latter.system_hub import LatterSystemHub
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
    """Verify system_hub orchestration, DeviceConfigSnapshot, plain asyncio.Lock, no double-apply, and serialized mutations."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 1) Orchestration-tier LatterSystemHub + Studio buses + LocalSiteBackend without double-DI hooks
    assert isinstance(sys_obj, LatterSystemHub)
    assert not hasattr(sys_obj, "hooks")
    dd = get_domain_data(hass)
    assert not hasattr(dd, "app_container")
    assert not hasattr(dd, "hub_hooks")
    assert not hasattr(dd, "rpc_receiver_factory")
    cmd_bus = get_command_bus(hass)
    qry_bus = get_query_bus(hass)
    site_backend = get_site_backend(hass)
    assert dd.command_bus is cmd_bus
    assert dd.query_bus is qry_bus
    assert isinstance(site_backend, LocalSiteBackend)
    assert site_backend.site_id == "primary"

    # 1b) coord.cfg returns immutable pre-cleaned DeviceConfigSnapshot with O(1) cache identity
    snap1 = coord.cfg
    snap2 = coord.cfg
    assert isinstance(snap1, DeviceConfigSnapshot)
    assert snap1 is snap2
    assert coord.prefs.tools_items_csv == snap1.tools_items_csv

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
    assert coord.cfg is not snap1

    # 4) Concurrent async_mutate_device_config calls serialize under config_lock without lost writes
    await asyncio.gather(
        coord.prefs.async_mutate_device_config(
            lambda cur: {**cur, "manual_brightness": 62}, apply_options=False
        ),
        coord.prefs.async_mutate_device_config(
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
    """Verify QueryBus executes sole `resource_snapshot` query, enforces RBAC, and redacts Privacy Shield secrets."""
    from custom_components.latter.const import (
        CONF_CALENDAR_ENTITIES,
        CONF_CAMERA_CONFIGS,
        CONF_CAMERA_ENTITIES,
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    qbus = get_query_bus(hass)

    hass.states.async_set("calendar.private_home", "off", {"friendly_name": "Private Home"})
    hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})
    get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.private_home"]
    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
    get_global_config(hass)[CONF_CAMERA_CONFIGS] = {
        "camera.front_door": {"label": "Secret Porch", "show_listen": True}
    }

    guest = ActorContext(
        user_id="u_v",
        role="guest",
        origin="studio",
        area_scope=frozenset({"living_room"}),
    )
    admin = ActorContext(user_id="u_a", role="admin", origin="studio")

    # 1) Guest can read standard operational resource_snapshot views; session exposes area_scope
    snap_guest = qbus.query(
        "resource_snapshot",
        {
            "resources": [
                "system",
                f"device/{coord.subentry_id}",
                "groups",
                "presence",
                "photos",
                "discovered",
            ],
            "include_catalog": True,
            "include_locale": False,
        },
        actor=guest,
    )
    assert snap_guest["type"] == "state"
    assert snap_guest["subentry_id"] == coord.subentry_id
    assert "system_devices" in snap_guest
    assert "discovered_latter_devices" in snap_guest
    assert "device_groups" in snap_guest
    assert "area_presence_grid" in snap_guest["live"]
    assert "photo_collections" in snap_guest
    assert "catalog" in snap_guest
    assert "issues" in snap_guest
    assert guest.area_scope == frozenset({"living_room"})
    assert admin.is_privacy_shield_blocked is False
    assert snap_guest["session"]["role"] == "guest"

    # 2) Retired legacy queries all raise unknown_query
    for retired_query in (
        "studio_state",
        "studio_partial_state",
        "system",
        "devices",
        "device_detail",
        "groups",
        "presence",
        "photos",
        "catalog",
        "issues",
        "logs",
        "backup_export",
        "nonexistent_query",
    ):
        with pytest.raises(StudioCommandError) as exc_unk:
            qbus.query(retired_query, actor=admin)
        assert exc_unk.value.code == "unknown_query"

    # 3) Non-admin roles (guest & member) denied on logs (`resources=["logs"]` or `include_logs=True`)
    for low_role in ("guest", "member"):
        low_actor = ActorContext(user_id="u_low", role=low_role, origin="studio")  # type: ignore[arg-type]
        for log_params in ({"resources": ["logs"]}, {"include_logs": True}):
            with pytest.raises(StudioCommandError) as exc_log:
                qbus.query("resource_snapshot", log_params, actor=low_actor)
            assert exc_log.value.code == "not_allowed"

    # Admin succeeds on logs, and explicit capabilities override restricts custom actors cleanly
    assert "internal_logs" in qbus.query(
        "resource_snapshot",
        {"resources": ["logs"], "include_catalog": False, "include_locale": False},
        actor=admin,
    )
    readonly_custom = ActorContext(
        user_id="u_cap",
        role="admin",
        capabilities=frozenset({"system.read"}),
    )
    snap_cap = qbus.query(
        "resource_snapshot",
        {"resources": ["system"], "include_catalog": False, "include_locale": False},
        actor=readonly_custom,
    )
    assert snap_cap["session"]["permissions"] == ["system.read"]
    with pytest.raises(StudioCommandError) as exc_cap_denied:
        await get_command_bus(hass).async_execute(
            "rotate_signing_key", {}, actor=readonly_custom, scope="system"
        )
    assert exc_cap_denied.value.code == "not_allowed"

    # 4) Privacy Shield redacts camera_configs, private calendars, and live camera/intercom URLs
    for shielded_actor in (
        ActorContext(user_id="u_msp", role="msp_admin", site_scope="*", origin="studio"),
        ActorContext(user_id="u_sh", role="admin", privacy_shield_blocked=True),
        ActorContext(user_id="u_mcp", role="admin", origin="mcp"),
    ):
        shielded_snap = qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", f"device/{coord.subentry_id}"],
                "include_catalog": True,
                "include_locale": False,
            },
            actor=shielded_actor,
        )
        assert shielded_actor.is_privacy_shield_blocked is True
        assert "cameras.stream" not in shielded_snap["session"]["permissions"]
        assert shielded_snap["system_config"]["camera_configs"] == {}
        assert shielded_snap["system_config"]["calendar_entities"] == []
        assert shielded_snap["catalog"]["calendars"] == []
        assert shielded_snap["live"].get("alert_camera_url", "") == ""

    # 5) Missing device raises not_found; cross-site actor denied
    with pytest.raises(StudioCommandError) as exc_miss:
        qbus.query(
            "resource_snapshot",
            {"resources": ["device/missing_id"]},
            actor=admin,
        )
    assert exc_miss.value.code == "not_found"

    other_site_guest = ActorContext(role="guest", site_scope="beach_house")
    with pytest.raises(StudioCommandError) as exc_qsite:
        qbus.query(
            "resource_snapshot",
            {"site_id": "primary", "resources": ["system"]},
            actor=other_site_guest,
        )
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

    # Canonical 4-WS export command routes through SiteBackend -> CommandBus cleanly
    conn = make_ws_connection(hass)
    res_exp = await call_ws(
        hass,
        conn,
        1,
        "latter/system/command",
        command="export_system_backup",
        payload={},
        studio_rev=STUDIO_REV,
    )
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


async def test_wave4_site_backend_routing_mcp_shield_and_mid_commit_rollback(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify SiteBackend multi-site routing seam, MCP group/backup perimeter shield, and atomic Phase 2 rollback."""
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

    coord1.update_device_config(
        {
            **coord1.device_data,
            "manual_brightness": 35,
            CONF_SECURITY_PIN_POLICY: "block",
        },
        mark_applied=True,
    )
    coord2.update_device_config(
        {**coord2.device_data, "manual_brightness": 45},
        mark_applied=True,
    )

    bus = get_command_bus(hass)
    qbus = get_query_bus(hass)
    primary_admin = ActorContext(user_id="u_p", role="admin", site_scope="primary")
    guest_admin = ActorContext(user_id="u_g", role="admin", site_scope="guest_house")
    wildcard_admin = ActorContext(user_id="u_w", role="admin", site_scope="*")
    mcp_admin = ActorContext(user_id="u_m", role="admin", site_scope="*", origin="mcp")

    # 1) Unregistered remote site raises not_found; cross-site actor denied with SecurityAuditStore record
    with pytest.raises(StudioCommandError) as exc_missing_site:
        get_site_backend(hass, "unregistered_annex", actor=wildcard_admin)
    assert exc_missing_site.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_cross_site:
        get_site_backend(
            hass, "guest_house", actor=primary_admin, action_label="save_system_config"
        )
    assert exc_cross_site.value.code == "not_allowed"
    assert any(
        r["action"] == "save_system_config" and r["outcome"] == "denied"
        for r in get_audit_store(hass, "guest_house").entries()
    )

    # 2) Registering a bridged SiteBackend routes both commands and queries cleanly by site_id
    bridged_backend = LocalSiteBackend(hass, bus, qbus, site_id="guest_house")
    register_site_backend(hass, bridged_backend)
    assert "guest_house" in list_registered_site_ids(hass)

    get_audit_store(hass, "primary").clear()
    get_audit_store(hass, "guest_house").clear()
    get_audit_store(hass, "primary").record(
        action="primary_only_evt", message="primary secret detail"
    )
    get_audit_store(hass, "guest_house").record(
        action="guest_only_evt", message="guest secret detail"
    )
    guest_snap = get_site_backend(hass, "guest_house", actor=guest_admin).query_snapshot(
        {"resources": ["logs"], "include_catalog": False, "include_locale": False},
        actor=guest_admin,
    )
    assert guest_snap["session"]["active_site_id"] == "guest_house"
    guest_msgs = [r["message"] for r in guest_snap["internal_logs"]]
    assert any("guest_only_evt" in m for m in guest_msgs)
    assert not any("primary_only_evt" in m for m in guest_msgs)

    # Blank site_scope normalizes to primary and never leaks guest_house audit entries
    blank_admin = ActorContext(user_id="u_blank", role="admin", site_scope="   ")
    primary_snap = get_site_backend(hass, None, actor=blank_admin).query_snapshot(
        {"resources": ["logs"], "include_catalog": False, "include_locale": False},
        actor=blank_admin,
    )
    primary_msgs = [r["message"] for r in primary_snap["internal_logs"]]
    assert any("primary_only_evt" in m for m in primary_msgs)
    assert not any("guest_only_evt" in m for m in primary_msgs)

    # 3) MCP Privacy Shield blocks perimeter keys hidden inside global_config.device_groups in backup bundle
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

    # 4) MCP switching device_group cannot downgrade device's security_pin_policy="block"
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

    # 5) Atomic Phase 2 rollback on batch apply when second coordinator raises mid-commit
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

    # 6) Atomic Phase 2 rollback on System backup restore when second coordinator fails mid-commit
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

    # 7) Camera stream hub wires SiteRuntime.media_budget + SiteRuntime.image_cache into transcode_camera_frame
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


async def test_wave4_four_canonical_ws_endpoints_and_querybus_routing(
    hass: Any,
    setup_latter_hub: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify all 4 canonical WS endpoints route reads through QueryBus(`resource_snapshot`) and retired WS types fail."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None

    qbus = get_query_bus(hass)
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

    # Retired 5 bespoke WS types are no longer registered
    for idx, retired_ws in enumerate(
        (
            "latter/system/export",
            "latter/device/export",
            "latter/system/import",
            "latter/device/import",
            "latter/device/reset",
        ),
        start=1,
    ):
        await call_ws(hass, conn, idx, retired_ws, studio_rev=STUDIO_REV)
        assert conn.errors[-1][:2] == (idx, "unknown_command")
    conn.errors.clear()

    res_sub = await call_ws(
        hass,
        conn,
        10,
        "latter/system/subscribe",
        subentry_id=coord1.subentry_id,
        site_id="primary",
        studio_rev=STUDIO_REV,
    )
    assert res_sub and res_sub["success"] is True
    assert queried_names[-1] == "resource_snapshot"
    if 10 in conn.subscriptions:
        conn.subscriptions.pop(10)()

    res_cmd = await call_ws(
        hass,
        conn,
        11,
        "latter/device/command",
        command="save_device_config",
        subentry_id=coord1.subentry_id,
        site_id="primary",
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
        "latter/device/command",
        command="import_device_backup",
        subentry_id=coord1.subentry_id,
        payload={"bundle": dev_bundle},
        studio_rev=STUDIO_REV,
    )
    assert res_dimp and res_dimp["success"] is True
    assert queried_names[-1] == "resource_snapshot"

    sys_bundle = build_backup_bundle(hass, "system", [coord1])
    res_simp = await call_ws(
        hass,
        conn,
        13,
        "latter/system/command",
        command="import_system_backup",
        subentry_id=coord1.subentry_id,
        payload={"bundle": sys_bundle},
        studio_rev=STUDIO_REV,
    )
    assert res_simp and res_simp["success"] is True
    assert queried_names[-1] == "resource_snapshot"

    res_rst = await call_ws(
        hass,
        conn,
        14,
        "latter/device/command",
        command="reset_device",
        subentry_id=coord1.subentry_id,
        payload={"device_settings": False, "latter_options": True},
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
    from pathlib import Path

    from homeassistant.helpers.storage import Store

    from custom_components.latter import async_remove_entry
    from custom_components.latter.audit_log import (
        AUDIT_STORAGE_VERSION,
        audit_storage_key_for_site,
    )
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

    coord.device_data["dock_items"].append("corrupted")
    coord.prefs.applied_options_snapshot["nested_meta"]["items"].append("corrupted")
    assert snap["device_data"]["dock_items"] == ["home", "music"]
    assert snap["applied_options_snapshot"]["nested_meta"]["items"] == ["orig"]

    async with coord.config_lock:
        await coord.prefs.async_restore_rollback_snapshot_locked(snap)
    assert coord.device_data["dock_items"] == ["home", "music"]
    assert coord.prefs.applied_options_snapshot["nested_meta"]["items"] == ["orig"]

    # 4) async_remove_entry removes ALL site-scoped audit log files (default, subentry site_id, active SiteRuntime, and disk orphan)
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

    get_domain_data(hass).sites.pop("guest_house", None)
    orphan_site = "retired_annex"
    orphan_key = audit_storage_key_for_site(orphan_site)
    orphan_store = Store[dict[str, Any]](hass, AUDIT_STORAGE_VERSION, orphan_key)
    await orphan_store.async_save(
        {"version": 1, "site_id": orphan_site, "entries": [{"action": "old"}]}
    )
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

        for site_id, st_probe in stores_by_site.items():
            assert await st_probe.async_load() is None, (
                f"Audit store for {site_id} was not removed on uninstall"
            )
        assert await orphan_store.async_load() is None
        assert get_domain_data(hass).sites == {}
    finally:
        await hass.async_add_executor_job(
            lambda: orphan_file.unlink(missing_ok=True)
        )


async def test_wave4_malformed_bundles_photo_target_audit_and_locale_preload_cancel(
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
