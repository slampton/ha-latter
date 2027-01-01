"""Studio `CommandBus`, `QueryBus` (`resource_snapshot`), `SiteBackend`, Privacy Shield, and audit log tests."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.core import HomeAssistant
import pytest

from custom_components.latter.audit_log import MAX_AUDIT_ENTRIES, SecurityAuditStore, get_audit_store
from custom_components.latter.backup import (
    BACKUP_EXTRA_SYSTEM_KEYS,
    DEVICE_CONFIG_EXPORT_KEYS,
    async_restore_backup_bundle,
    build_backup_bundle,
    resolve_coordinator_backup_identity,
)
from custom_components.latter.cameras.stream_hub import get_camera_stream_hub
from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_BEACON_UUID,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SECURITY_PIN_POLICY,
    CONF_SYNC_DEVICE_AREA,
    CONF_WEATHER_ENTITY,
    DOMAIN,
    GLOBAL_CONFIG_KEYS,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.hub_registry import get_global_config, get_system_config_rev, iter_coordinators
from custom_components.latter.media_cache import (
    DEFAULT_MAX_AUDIO_SLOTS,
    DEFAULT_MAX_GRID_SLOTS,
    DEFAULT_MAX_IMAGE_SLOTS,
    DEFAULT_MAX_PILLOW_THREADS,
    DEFAULT_MAX_VIDEO_SLOTS,
)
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
from custom_components.latter.site_runtime import clear_site_http_caches, get_site_runtime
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
from tests.conftest import NODE_BIN, run_studio_node_esm
from tests.helpers import (
    add_mock_entry,
    call_ws,
    ensure_area,
    ensure_bluetooth_manager,
    ensure_floor,
    flush_debouncers,
    get_test_manifest,
    make_subentry_dict,
    make_ws_connection,
    prepare_latter_dependencies,
    seed_ble_proxies,
    seed_device_hello_manifest,
)


async def test_multi_site_runtime_isolation_and_global_media_budget(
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


def test_setting_spec_single_source_parity() -> None:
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


async def test_command_bus_rbac_site_scope_mcp_privacy_and_declarative_rev(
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


async def test_query_bus_resource_snapshot_privacy_shield_and_rbac(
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


async def test_persistent_security_audit_store_ring_reload_and_diagnostics(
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


async def test_site_backend_routing_mcp_shield_and_mid_commit_rollback(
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


async def test_four_canonical_ws_endpoints_and_querybus_routing(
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


@pytest.mark.asyncio
async def test_audit_store_reload_no_duplication_and_non_primary_site(
    hass: HomeAssistant,
) -> None:
    """Unload + reload must not double entries and must re-hydrate non-primary sites."""
    for site_id in ("primary", "guest_house"):
        store = get_audit_store(hass, site_id)
        await store.async_load()
        store.record(action="test_op", message=f"evt-1-{site_id}")
        store.record(action="test_op", message=f"evt-2-{site_id}")
        await store.async_flush(close=True)
        assert not store.loaded
        assert store.entries() == []

    # Reload via site reset (mirrors real integration unload/setup)
    for site_id in ("primary", "guest_house"):
        get_site_runtime(hass, site_id).reset()
        reloaded = get_audit_store(hass, site_id)
        assert not reloaded.loaded
        await reloaded.async_load()
        assert reloaded.loaded
        rows = reloaded.entries()
        assert len(rows) == 2
        reloaded.record(action="test_op", message=f"evt-3-{site_id}")
        await reloaded.async_flush(close=False)
        assert len(reloaded.entries()) == 3


async def build_golden_querybus_snapshots(
    hass: Any, make_esphome_device: Any
) -> tuple[Any, dict[str, dict[str, Any]]]:
    """Spin up a real multi-device Latter hub and capture in-memory `QueryBus` snapshots."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)

    f1 = ensure_floor(hass, "Main Floor", floor_id="main_floor", level=1)
    ensure_area(hass, "Harbor Studio", area_id="harbor_studio", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)
    await seed_ble_proxies(
        hass,
        [
            ("harbor_proxy", "aa:bb:cc:00:00:11", "Harbor Proxy", "harbor_studio"),
            ("kitchen_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
        ],
    )

    hass.states.async_set(
        "person.alex",
        "home",
        {"friendly_name": "Alex"},
    )
    hass.states.async_set(
        "weather.harbor",
        "sunny",
        {"temperature": 70, "humidity": 52, "friendly_name": "Harbor Weather"},
    )

    desk_dev, desk_mac = make_esphome_device(
        hass,
        slug="desk_assistant",
        mac="aa:bb:cc:11:22:01",
        name="Desk Assistant",
        area_id="harbor_studio",
        stationary=1,
        w=720,
        h=720,
        shape="square",
    )
    pocket_dev, pocket_mac = make_esphome_device(
        hass,
        slug="pocket_assistant",
        mac="aa:bb:cc:11:22:02",
        name="Pocket Assistant",
        area_id="kitchen",
        stationary=0,
        w=466,
        h=466,
        shape="circle",
    )

    subentries_data = [
        make_subentry_dict(
            {
                CONF_ESPHOME_DEVICE_ID: desk_dev.id,
                "mac": desk_mac,
                CONF_DEVICE_SLUG: "desk_assistant",
                CONF_DEFAULT_AREA: "harbor_studio",
                CONF_DEFAULT_SPEAKER: "media_player.desk_assistant_music",
                CONF_BLE_BEACON_ENABLED: False,
                CONF_BLE_AUTO_SWITCH: False,
                CONF_BLE_BEACON_UUID: "11111111-2222-4333-8444-555555555501",
                CONF_SYNC_DEVICE_AREA: False,
            },
            subentry_type=SUBENTRY_DEVICE,
            title="Desk Assistant",
            unique_id=desk_mac,
            subentry_id="sub_desk",
        ),
        make_subentry_dict(
            {
                CONF_ESPHOME_DEVICE_ID: pocket_dev.id,
                "mac": pocket_mac,
                CONF_DEVICE_SLUG: "pocket_assistant",
                CONF_DEFAULT_AREA: "kitchen",
                CONF_DEFAULT_SPEAKER: "media_player.pocket_assistant_music",
                CONF_ASSIGNED_PERSON: "person.alex",
                CONF_BLE_BEACON_ENABLED: True,
                CONF_BLE_AUTO_SWITCH: True,
                CONF_BLE_BEACON_UUID: "11111111-2222-4333-8444-555555555502",
                CONF_SYNC_DEVICE_AREA: True,
            },
            subentry_type=SUBENTRY_DEVICE,
            title="Pocket Assistant",
            unique_id=pocket_mac,
            subentry_id="sub_pocket",
        ),
    ]
    await seed_device_hello_manifest(
        hass, "sub_desk", get_test_manifest(hass, desk_dev.id)
    )
    await seed_device_hello_manifest(
        hass, "sub_pocket", get_test_manifest(hass, pocket_dev.id)
    )

    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_hub",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=subentries_data,
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    await flush_debouncers(hass)

    qbus = get_query_bus(hass)
    admin = ActorContext(
        user_id="golden_admin", role="admin", site_scope="*", origin="studio"
    )

    snapshots: dict[str, dict[str, Any]] = {
        "desk_full": qbus.query(
            "resource_snapshot",
            {
                "resources": [
                    "system",
                    "device/sub_desk",
                    "groups",
                    "presence",
                    "photos",
                    "discovered",
                ],
                "subentry_id": "sub_desk",
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        ),
        "pocket_nocat": qbus.query(
            "resource_snapshot",
            {
                "resources": [
                    "system",
                    "device/sub_pocket",
                    "groups",
                    "presence",
                    "photos",
                ],
                "subentry_id": "sub_pocket",
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
        "system_only": qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", "groups", "discovered", "photos"],
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        ),
        "presence": qbus.query(
            "resource_snapshot",
            {
                "resources": ["presence"],
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
        "photos": qbus.query(
            "resource_snapshot",
            {
                "resources": ["photos"],
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
    }
    return entry, snapshots


async def test_in_memory_querybus_and_e2e_payload_contract_parity(
    hass: Any, make_esphome_device: Any
) -> None:
    """Assert live `QueryBus` snapshots and `buildPayloadFromHub` share canonical payload keys in memory."""
    entry, snapshots = await build_golden_querybus_snapshots(hass, make_esphome_device)
    try:
        desk = snapshots["desk_full"]
        pocket = snapshots["pocket_nocat"]
        sys_only = snapshots["system_only"]
        presence = snapshots["presence"]
        photos = snapshots["photos"]

        assert desk["studio_rev"] == STUDIO_REV
        assert desk["subentry_id"] == "sub_desk"
        assert desk["session"]["role"] == "admin"
        assert "system.read" in desk["session"]["permissions"]
        assert "device/sub_desk" in desk["subscribed_resources"]
        assert "catalog" in desk
        assert "discovered_ble_devices" in desk

        assert pocket["subentry_id"] == "sub_pocket"
        assert "catalog" not in pocket
        assert "discovered_ble_devices" not in pocket

        assert sys_only["subentry_id"] == ""
        assert sys_only.get("device_photo_previews") is None
        assert len(presence["live"]["area_presence_grid"]) >= 2
        assert isinstance(photos["photo_collections"], list)
        assert isinstance(photos["photo_library_counts"], dict)
        assert isinstance(photos["wallpaper_token"], (int, str))

        if NODE_BIN:
            mock_shape = run_studio_node_esm(
                """
                import { createDefaultMockHubState } from "./e2e/studio-fixtures.js";
                import { buildPayloadFromHub } from "./e2e/studio-payload.js";
                const hub = createDefaultMockHubState();
                const full = buildPayloadFromHub(hub, "sub_desk", {
                  includeLogs: true,
                  includeCatalog: true,
                  includeDiscoveredBle: true,
                });
                const nocat = buildPayloadFromHub(hub, "sub_pocket", {
                  includeCatalog: false,
                  includeDiscoveredBle: false,
                });
                process.stdout.write(JSON.stringify({
                  studioRev: full.studio_rev,
                  fullKeys: Object.keys(full).sort(),
                  nocatKeys: Object.keys(nocat).sort(),
                  catalogKeys: Object.keys(full.catalog || {}).sort(),
                  systemInfoKeys: Object.keys(full.system_info || {}).sort(),
                  sessionKeys: Object.keys(full.session || {}).sort(),
                  linksKeys: Object.keys(full.links || {}).sort(),
                  previewKeys: Object.keys(full.device_photo_previews || {}).sort(),
                }));
                """
            )
            assert mock_shape["studioRev"] == STUDIO_REV
            live_full_keys = set(desk.keys()) - {"locale_strings"}
            mock_full_keys = set(mock_shape["fullKeys"])
            missing_in_mock = sorted(live_full_keys - mock_full_keys)
            assert not missing_in_mock, (
                f"studio-payload.ts is missing canonical QueryBus keys: {missing_in_mock}"
            )
            live_nocat_keys = set(pocket.keys()) - {"locale_strings"}
            mock_nocat_keys = set(mock_shape["nocatKeys"])
            assert not sorted(live_nocat_keys - mock_nocat_keys)
            assert "catalog" not in mock_nocat_keys
            assert "discovered_ble_devices" not in mock_nocat_keys
            assert set(mock_shape["catalogKeys"]) <= set(desk["catalog"].keys())
            assert set(mock_shape["systemInfoKeys"]) <= set(desk["system_info"].keys())
            assert set(mock_shape["sessionKeys"]) == set(desk["session"].keys())
            assert set(mock_shape["linksKeys"]) == set(desk["links"].keys())
            assert set(mock_shape["previewKeys"]) == set(
                desk["device_photo_previews"].keys()
            )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
