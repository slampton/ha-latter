"""Studio CommandBus, QueryBus, SiteBackend, ResourceChangeGate, RBAC/MCP, and audit store tests."""

from __future__ import annotations

import io
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.components import camera as ha_camera
from homeassistant.core import HomeAssistant
from PIL import Image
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
    CONF_CALENDAR_ENTITIES,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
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
    STUDIO_CONTRACT,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.groups.device_groups import get_device_groups_readonly
from custom_components.latter.hub_registry import (
    get_global_config,
    get_system_config_rev,
    iter_coordinators,
)
from custom_components.latter.media_cache import (
    DEFAULT_MAX_AUDIO_SLOTS,
    DEFAULT_MAX_GRID_SLOTS,
    DEFAULT_MAX_IMAGE_SLOTS,
    DEFAULT_MAX_PILLOW_THREADS,
    DEFAULT_MAX_VIDEO_SLOTS,
    MediaBudgetManager,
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
    CATALOG_RELEVANT_DOMAINS,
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
    DEVICE_COMMANDS,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    SYSTEM_COMMANDS,
    ActorContext,
    CatalogGate,
    ResourceChangeGate,
    compute_actor_permissions,
    find_by_subentry_id,
    is_catalog_relevant_registry_event,
    parse_subscription_resources,
    quantize_rssi_bucket,
)
from tests.conftest import NODE_BIN, run_studio_node_esm
from tests.helpers import (
    add_mock_entry,
    ensure_area,
    ensure_bluetooth_manager,
    ensure_floor,
    flush_debouncers,
    get_test_manifest,
    make_subentry_dict,
    prepare_latter_dependencies,
    seed_ble_proxies,
    seed_device_hello_manifest,
)
from tests.helpers.ha_setup import add_device_subentry, make_studio_ws


def test_setting_specs_gates_permissions_and_targeting() -> None:
    """Verify SettingSpec single-source parity, CatalogGate, ResourceChangeGate, RBAC permissions, and targeting."""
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
    assert int(STUDIO_CONTRACT["studio_rev"]) == STUDIO_REV
    assert not (SYSTEM_COMMANDS & DEVICE_COMMANDS)

    # CatalogGate opens once per registry dirty mark
    cgate = CatalogGate()
    assert cgate.take() is False
    cgate.mark_dirty()
    cgate.mark_dirty()
    assert cgate.take() is True
    assert cgate.take() is False

    # Catalog-relevant registry event filter ignores unrelated domains
    assert (
        is_catalog_relevant_registry_event(
            "entity_registry_updated", {"entity_id": "update.core_update"}, CATALOG_RELEVANT_DOMAINS
        )
        is False
    )
    assert (
        is_catalog_relevant_registry_event(
            "entity_registry_updated", {"entity_id": "tts.piper"}, CATALOG_RELEVANT_DOMAINS
        )
        is True
    )
    assert (
        is_catalog_relevant_registry_event(
            "area_registry_updated", {"area_id": "living_room"}, CATALOG_RELEVANT_DOMAINS
        )
        is True
    )

    # Exact subentry_id targeting
    devs = [
        SimpleNamespace(subentry_id="sub_a", device_slug="kitchen"),
        SimpleNamespace(subentry_id="sub_b", device_slug="mobile"),
    ]
    assert find_by_subentry_id(devs, "sub_b") is devs[1]
    assert find_by_subentry_id(devs, " sub_a ") is devs[0]
    for missing in (None, "", "   ", "mobile", "SUB_A", "sub", "entry_hub"):
        assert find_by_subentry_id(devs, missing) is None
    assert find_by_subentry_id([], "sub_a") is None

    # Subscription resource spec parsing & opt-in flags
    spec = parse_subscription_resources(
        [
            "system",
            "site/primary",
            "device/sub_a",
            "presence",
            "photos",
        ]
    )
    assert spec.include_system is True
    assert spec.site_id == "primary"
    assert spec.device_subentry_id == "sub_a"
    assert spec.include_presence is True
    assert spec.include_photos is True
    assert spec.include_discovered is False
    assert spec.include_groups is False
    assert spec.include_logs is False

    spec_opt = parse_subscription_resources(["system", "discovered", "groups", "presence"])
    assert spec_opt.include_discovered is True
    assert spec_opt.include_groups is True
    assert spec_opt.include_presence is True

    default_spec = parse_subscription_resources(None, fallback_subentry_id="sub_b")
    assert default_spec.include_system is True
    assert default_spec.device_subentry_id == "sub_b"

    for bad in (
        ["bogus"],
        ["device/"],
        ["site/a", "site/b"],
        ["device/a", "device/b"],
    ):
        with pytest.raises(ValueError):
            parse_subscription_resources(bad)

    # 3 dBm RSSI quantization + ResourceChangeGate selective slice filtering, rev pass-through, & eviction
    assert quantize_rssi_bucket(-61) == -60
    assert quantize_rssi_bucket(-60) == -60
    assert quantize_rssi_bucket(-65) == -66
    gate = ResourceChangeGate()
    baseline: dict[str, Any] = {
        "type": "state",
        "subentry_id": "sub_a",
        "system_config_rev": 1,
        "device_config_rev": 1,
        "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -61}],
        "device_groups": [{"id": "wall_panels"}],
        "system_config": {"weather_entity": "weather.home"},
        "config": {"device_group": "wall_panels"},
        "capabilities": {"has_imu": False},
        "device_prefs": [{"key": "manual_brightness", "value": 80}],
        "photo_collections": [{"id": "col_1"}],
        "discovered_ble_devices": [{"id": "d1"}],
        "ble_area_signatures": [{"area_id": "living_room"}],
        "live": {"area_presence_grid": [{"area_id": "kitchen", "lux": "100"}]},
    }
    gate.record_initial(baseline)

    # Same RSSI bucket (-61 -> -60) and unchanged slices are completely suppressed
    same = {
        **baseline,
        "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -60}],
        "live": {"area_presence_grid": [{"area_id": "kitchen", "lux": "100"}]},
    }
    assert gate.filter_unchanged(same) is False
    assert "system_devices" not in same
    assert "live" not in same

    # Cross-bucket RSSI (-65) & mutated slice pass through while unchanged slices are stripped
    mutated = {
        **baseline,
        "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -65}],
        "device_prefs": [{"key": "manual_brightness", "value": 60}],
    }
    assert gate.filter_unchanged(mutated) is True
    assert set(mutated) >= {"system_devices", "device_prefs"}
    assert "photo_collections" not in mutated
    assert "device_groups" not in mutated

    # Rev-only bump is never dropped
    rev_only = {
        **baseline,
        "system_config_rev": 2,
        "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -65}],
        "device_prefs": [{"key": "manual_brightness", "value": 60}],
    }
    assert gate.filter_unchanged(rev_only) is True
    assert rev_only["system_config_rev"] == 2
    assert "system_devices" not in rev_only

    # Disappearing slice evicts digest so reappearance delivers cleanly
    without_prefs = {
        "subentry_id": "",
        "system_config_rev": 2,
        "device_config_rev": 0,
        "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -65}],
    }
    assert gate.filter_unchanged(without_prefs) is True
    reappeared = {
        "subentry_id": "sub_a",
        "system_config_rev": 2,
        "device_config_rev": 1,
        "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -65}],
        "device_prefs": [{"key": "manual_brightness", "value": 60}],
    }
    assert gate.filter_unchanged(reappeared) is True
    assert "device_prefs" in reappeared


@pytest.mark.parametrize(
    ("role", "origin", "must_have", "must_lack"),
    [
        (
            "admin",
            "studio",
            {
                "privacy.shielded",
                "security.admin",
                "logs.read",
                "system.write",
            },
            set(),
        ),
        (
            "msp_admin",
            "studio",
            {"security.admin", "logs.read", "system.write"},
            {"privacy.shielded"},
        ),
        (
            "admin",
            "mcp",
            {"devices.write"},
            {"privacy.shielded", "security.admin"},
        ),
        (
            "member",
            "studio",
            {"devices.operate"},
            {"system.write", "security.admin"},
        ),
        (
            "guest",
            "studio",
            {"system.read"},
            {"devices.operate", "system.write"},
        ),
    ],
)
def test_actor_permissions_by_role_and_origin(
    role: Any, origin: Any, must_have: set[str], must_lack: set[str]
) -> None:
    """Verify RBAC permission derivation across all roles and origins."""
    perms = set(compute_actor_permissions(ActorContext(role=role, origin=origin)))
    assert must_have <= perms
    assert not (must_lack & perms)
    if role == "guest":
        assert perms == {"system.read"}


async def test_multi_site_runtime_isolation_and_global_media_budget(hass: Any) -> None:
    """Verify two SiteRuntime instances isolate caches/stores while honoring MediaBudgetManager limits."""
    primary = get_site_runtime(hass, "primary")
    guest = get_site_runtime(hass, "guest_house")
    assert primary is not guest
    assert primary.site_id == "primary"
    assert guest.site_id == "guest_house"

    art_key = ("art_a", 128, 128, False, 1.0)
    primary.image_cache.artwork[art_key] = b"primary-jpeg"
    guest.image_cache.artwork[art_key] = b"guest-jpeg"
    clear_site_http_caches(hass, site_id="guest_house")
    assert guest.image_cache.artwork.get(art_key) is None
    assert primary.image_cache.artwork.get(art_key) == b"primary-jpeg"

    audit_primary = get_audit_store(hass, "primary")
    audit_guest = get_audit_store(hass, "guest_house")
    assert audit_primary is not audit_guest
    audit_primary.record(action="test_p", message="primary event")
    audit_guest.record(action="test_g", message="guest event")
    assert [e["action"] for e in audit_primary.entries()] == ["test_p"]
    assert [e["action"] for e in audit_guest.entries()] == ["test_g"]

    budget = MediaBudgetManager()
    assert budget.capacity_for("image") == DEFAULT_MAX_IMAGE_SLOTS == 2
    assert budget.max_pillow_threads == DEFAULT_MAX_PILLOW_THREADS == 2
    assert (
        primary.media_budget.max_total_async
        == (
            DEFAULT_MAX_VIDEO_SLOTS
            + DEFAULT_MAX_AUDIO_SLOTS
            + DEFAULT_MAX_GRID_SLOTS
            + DEFAULT_MAX_IMAGE_SLOTS
        )
        == 14
    )
    async with primary.media_budget.acquire_async("image"):
        snap = primary.media_budget.snapshot()
        assert snap["active"]["image"] == 1
        assert snap["total_async_active"] == 1
    assert primary.media_budget.snapshot()["total_async_active"] == 0


async def test_command_bus_rbac_mcp_perimeter_and_stale_rev_matrix(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify CommandBus RBAC roles, site boundaries, MCP perimeter shield, and stale-rev conflicts across all mutations."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    bus = get_command_bus(hass)

    with pytest.raises(StudioCommandError) as exc_unk:
        await async_execute_studio_command(hass, "no_such_cmd", {}, scope="system")
    assert exc_unk.value.code == "unknown_command"

    # 1) Guest & Member RBAC denials
    guest = ActorContext(user_id="u_guest_role", role="guest", origin="studio")
    member = ActorContext(user_id="u_mem", role="member", origin="studio")
    for actor, denied_cases in (
        (
            guest,
            (
                ("device_action", "device", {"action": "find_my"}),
                (
                    "save_system_config",
                    "system",
                    {"config": {CONF_WEATHER_ENTITY: ""}},
                ),
                ("rotate_signing_key", "system", {}),
            ),
        ),
        (
            member,
            (
                (
                    "save_system_config",
                    "system",
                    {"config": {CONF_WEATHER_ENTITY: ""}},
                ),
                ("rotate_signing_key", "system", {}),
                (
                    "reset_device",
                    "device",
                    {
                        "device_settings": False,
                        "latter_options": True,
                    },
                ),
            ),
        ),
    ):
        for cmd, scope, payload in denied_cases:
            with pytest.raises(StudioCommandError) as exc_rbac:
                await bus.async_execute(
                    cmd,
                    payload,
                    actor=actor,
                    scope=scope,  # type: ignore[arg-type]
                    coordinator=coord if scope == "device" else None,
                )
            assert exc_rbac.value.code == "not_allowed"

    # 2) msp_admin allowed on sensitive_admin & perimeter in interactive Studio, denied on privacy_shielded & MCP
    msp_admin = ActorContext(
        user_id="u_msp",
        role="msp_admin",
        site_scope="*",
        origin="studio",
    )
    await bus.async_execute("rotate_signing_key", {}, actor=msp_admin, scope="system")
    await bus.async_execute(
        "save_device_config",
        {"config": {CONF_SECURITY_PIN_POLICY: "auto"}},
        actor=msp_admin,
        scope="device",
        coordinator=coord,
    )
    for msp_denied_actor, cmd, payload in (
        (
            msp_admin,
            "mint_camera_preview_url",
            {"camera_entity": "camera.front"},
        ),
        (
            ActorContext(
                user_id="u_msp_mcp",
                role="msp_admin",
                site_scope="*",
                origin="mcp",
            ),
            "rotate_signing_key",
            {},
        ),
    ):
        with pytest.raises(StudioCommandError) as exc_msp:
            await bus.async_execute(cmd, payload, actor=msp_denied_actor, scope="system")
        assert exc_msp.value.code == "not_allowed"

    # 3) Cross-site boundary enforcement vs wildcard site_scope="*"
    with pytest.raises(StudioCommandError) as exc_site:
        await bus.async_execute(
            "save_device_config",
            {"config": {"manual_brightness": 55}},
            actor=ActorContext(
                user_id="u_guest",
                role="admin",
                site_scope="guest_house",
                origin="studio",
            ),
            scope="device",
            coordinator=coord,
        )
    assert exc_site.value.code == "not_allowed"

    super_admin = ActorContext(
        user_id="u_super",
        role="admin",
        site_scope="*",
        origin="studio",
    )
    res_super = await bus.async_execute(
        "save_device_config",
        {"config": {"manual_brightness": 55}},
        actor=super_admin,
        scope="device",
        coordinator=coord,
    )
    assert res_super["device_config_rev"] == coord.prefs.device_config_rev

    # 4) MCP Privacy & Perimeter Shield across commands, copy_keys, per_device_patches, group seeding, and reset
    mcp = ActorContext(user_id="u_mcp", role="admin", origin="mcp")
    non_mcp_cmds = {
        cmd for cmd, spec in STUDIO_CONTRACT["command_policies"].items() if not spec.get("mcp_exposed", True)
    }
    assert {
        "set_security_pin",
        "rotate_signing_key",
        "remove_device",
        "mint_camera_preview_url",
    } <= non_mcp_cmds

    mcp_blocked_cases: tuple[tuple[str, str, dict[str, Any]], ...] = (
        ("set_security_pin", "system", {"pin": "1234"}),
        ("rotate_signing_key", "system", {}),
        (
            "mint_camera_preview_url",
            "system",
            {"camera_entity": "camera.front"},
        ),
        ("remove_device", "system", {"subentry_id": coord.subentry_id}),
        ("export_system_backup", "system", {}),
        (
            "reset_device",
            "device",
            {
                "device_settings": False,
                "latter_options": True,
            },
        ),
        (
            "save_device_config",
            "device",
            {"config": {CONF_SECURITY_PIN_POLICY: "allow"}},
        ),
        (
            "save_device_config",
            "device",
            {"config": {"settings_access_policy": "open"}},
        ),
        (
            "apply_batch_device_setting",
            "system",
            {
                "target": "all",
                "config": {CONF_SECURITY_PIN_POLICY: "allow"},
            },
        ),
        (
            "apply_batch_device_setting",
            "system",
            {
                "target": "all",
                "config": {"settings_access_policy": "open"},
            },
        ),
        (
            "update_group_baseline",
            "system",
            {
                "group_id": "pocket_carry",
                "config": {CONF_SECURITY_PIN_POLICY: "allow"},
            },
        ),
        (
            "update_group_baseline",
            "system",
            {
                "group_id": "pocket_carry",
                "config": {"settings_access_policy": "open"},
            },
        ),
        (
            "update_group_baseline",
            "system",
            {
                "group_id": "wall_panels",
                "source_subentry_id": coord.subentry_id,
                "copy_keys": [CONF_SECURITY_PIN_POLICY],
            },
        ),
        (
            "apply_batch_device_setting",
            "system",
            {
                "target": "all",
                "source_subentry_id": coord.subentry_id,
                "copy_keys": ["settings_access_policy"],
            },
        ),
        (
            "apply_batch_device_setting",
            "system",
            {"per_device_patches": {coord.subentry_id: {CONF_SECURITY_PIN_POLICY: "allow"}}},
        ),
        (
            "import_device_backup",
            "device",
            {
                "bundle": {
                    "scope": "device",
                    "version": 1,
                    "device": {"device_config": {CONF_SECURITY_PIN_POLICY: "allow"}},
                }
            },
        ),
    )
    for blocked_cmd, scope, payload in mcp_blocked_cases:
        with pytest.raises(StudioCommandError) as exc_mcp:
            await bus.async_execute(
                blocked_cmd,
                payload,
                actor=mcp,
                scope=scope,  # type: ignore[arg-type]
                coordinator=coord if scope == "device" else None,
            )
        assert exc_mcp.value.code == "not_allowed", f"{blocked_cmd} was not blocked for MCP"

    # External callers cannot spoof internal `_allow_sensitive` key
    with pytest.raises(StudioCommandError) as exc_spoof:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {
                "target": "all",
                "config": {"backlight": 50},
                "_allow_sensitive": True,
            },
            scope="system",
            actor=mcp,
        )
    assert exc_spoof.value.code == "invalid_format"

    # MCP can execute non-perimeter system/device mutations and receives updated config revs
    sys_extra = await async_execute_studio_command(
        hass, "save_system_config", {"config": {CONF_WEATHER_ENTITY: ""}}, scope="system", actor=mcp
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
        actor=mcp,
    )
    assert dev_extra["device_config_rev"] == coord.prefs.device_config_rev

    # MCP create_device_group seeding strips perimeter keys; MCP reset_to_default preserves member perimeter policies
    coord.prefs.update_device_config(
        {
            **coord.device_data,
            "device_group": "wall_panels",
            CONF_SECURITY_PIN_POLICY: "block",
            "settings_access_policy": "require_pin",
        },
        mark_applied=True,
    )
    await async_execute_studio_command(
        hass,
        "create_device_group",
        {
            "name": "Automated Seed",
            "source_subentry_id": coord.subentry_id,
            "include_display": True,
            "include_interface": True,
        },
        scope="system",
        actor=mcp,
    )
    raw_created = next(
        g for g in (get_global_config(hass).get("device_groups") or []) if g["name"] == "Automated Seed"
    )
    for sk in SENSITIVE_PERIMETER_CONFIG_KEYS:
        assert sk not in raw_created["device_config"]
    created_grp = next(g for g in get_device_groups_readonly(hass) if g["name"] == "Automated Seed")
    assert created_grp["device_config"].get(CONF_SECURITY_PIN_POLICY) != "block"

    await async_execute_studio_command(
        hass,
        "update_group_baseline",
        {
            "group_id": "wall_panels",
            "reset_to_default": True,
        },
        scope="system",
        actor=mcp,
    )
    assert coord.device_data.get(CONF_SECURITY_PIN_POLICY) == "block"
    assert coord.device_data.get("settings_access_policy") == "require_pin"

    # 5) Exhaustive stale expected_config_rev conflict check across all site/device mutations & backup imports
    esp_extra, _ = make_esphome_device(
        hass, slug="unadopted_panel", mac="aa:bb:cc:dd:ee:99", name="Unadopted Panel"
    )
    await async_execute_studio_command(
        hass,
        "create_device_group",
        {"name": "Deletable Target"},
        scope="system",
    )
    stale_sys_rev = get_system_config_rev(hass) + 999
    stale_dev_rev = coord.prefs.device_config_rev + 999

    stale_rev_cases: tuple[tuple[str, str, dict[str, Any]], ...] = (
        (
            "save_system_config",
            "system",
            {
                "config": {"ble_away_timeout_s": 210},
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "rotate_signing_key",
            "system",
            {"expected_config_rev": stale_sys_rev},
        ),
        (
            "set_security_pin",
            "system",
            {
                "pin": "2468",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "create_photo_collection",
            "system",
            {
                "name": "Trips",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "delete_photo",
            "system",
            {
                "photo_id": "upload:missing",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "remove_device",
            "system",
            {
                "subentry_id": coord.subentry_id,
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "add_ble_device",
            "system",
            {
                "name": "TagX",
                "target_address": "AA:BB:CC:DD:EE:FF",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "calibrate_area_illuminance",
            "system",
            {"expected_config_rev": stale_sys_rev},
        ),
        (
            "set_area_fusion",
            "system",
            {
                "area_id": "living_room",
                "mode": "ble_only",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "set_area_illuminance",
            "system",
            {
                "area_id": "living_room",
                "entity_id": "auto",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "set_ble_scanner_offset",
            "system",
            {
                "scanner_source": "AA:BB:CC:DD:EE:FF",
                "offset_db": 2.0,
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "capture_ble_area_signature",
            "system",
            {
                "area_id": "living_room",
                "survey_subentry_id": coord.subentry_id,
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "clear_ble_area_signature",
            "system",
            {
                "area_id": "living_room",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "create_device_group",
            "system",
            {
                "name": "Conflict Group",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "update_group_baseline",
            "system",
            {
                "group_id": "wall_panels",
                "config": {"backlight": 55},
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "delete_device_group",
            "system",
            {
                "group_id": "deletable_target",
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "apply_batch_device_setting",
            "system",
            {
                "target": "all",
                "config": {"backlight": 55},
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "ignore_discovered_device",
            "system",
            {
                "esphome_device_id": esp_extra.id,
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "unignore_discovered_device",
            "system",
            {
                "esphome_device_id": esp_extra.id,
                "expected_config_rev": stale_sys_rev,
            },
        ),
        (
            "save_device_config",
            "device",
            {
                "config": {"area_handoff": False},
                "expected_config_rev": stale_dev_rev,
            },
        ),
        (
            "set_device_photo_pool",
            "device",
            {
                "target": "wallpaper",
                "mode": "single",
                "source_id": "preset:ocean_waves",
                "expected_config_rev": stale_dev_rev,
            },
        ),
        (
            "reset_device",
            "device",
            {
                "device_settings": False,
                "latter_options": True,
                "expected_config_rev": stale_dev_rev,
            },
        ),
    )
    assert coord.presence.ble_tracker is not None
    with patch.object(
        coord.presence.ble_tracker,
        "capture_area_signature",
        return_value={"AA:BB:CC:DD:EE:FF": {"rssi": -55.0, "n": 3}},
    ):
        for rev_cmd, scope, payload in stale_rev_cases:
            with pytest.raises(StudioCommandError) as exc_rev:
                await bus.async_execute(
                    rev_cmd,
                    payload,
                    scope=scope,  # type: ignore[arg-type]
                    coordinator=coord if scope == "device" else None,
                )
            assert exc_rev.value.code == "conflict", f"{rev_cmd} did not reject stale rev"

    with pytest.raises(StudioCommandError) as exc_actor_rev:
        await bus.async_execute(
            "rotate_signing_key",
            {},
            actor=ActorContext(role="admin", expected_rev=stale_sys_rev),
            scope="system",
        )
    assert exc_actor_rev.value.code == "conflict"

    # Backup export/import stale rev via WS + CommandBus lifecycle happy path
    ws = make_studio_ws(hass, coord.subentry_id)
    sys_bundle = (await ws.sys_cmd("export_system_backup"))["bundle"]
    assert sys_bundle["scope"] == "system"
    assert (
        await ws.sys_cmd_err(
            "import_system_backup",
            {
                "bundle": sys_bundle,
                "expected_config_rev": stale_sys_rev,
            },
        )
        == "conflict"
    )

    dev_bundle = (await ws.dev_cmd("export_device_backup"))["bundle"]
    assert dev_bundle["scope"] == "device"
    assert (
        await ws.dev_cmd_err(
            "import_device_backup", {"bundle": dev_bundle}, expected_config_rev=stale_dev_rev
        )
        == "conflict"
    )

    reset_res = await bus.async_execute(
        "reset_device",
        {
            "device_settings": False,
            "latter_options": True,
        },
        scope="device",
        coordinator=coord,
    )
    assert reset_res["reset_parts"] == ["Latter options"]
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_query_bus_resource_snapshot_privacy_shield_and_site_auth(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify QueryBus executes sole `resource_snapshot` query, enforces site/role RBAC, and redacts Privacy Shield secrets."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    qbus = get_query_bus(hass)

    hass.states.async_set(
        "calendar.private_home",
        "off",
        {"friendly_name": "Private Home"},
    )
    hass.states.async_set(
        "camera.front_door",
        "idle",
        {"friendly_name": "Front Door"},
    )
    get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.private_home"]
    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
    get_global_config(hass)[CONF_CAMERA_CONFIGS] = {
        "camera.front_door": {
            "label": "Secret Porch",
            "show_listen": True,
        }
    }

    guest = ActorContext(
        user_id="u_v",
        role="guest",
        origin="studio",
        area_scope=frozenset({"living_room"}),
    )
    admin = ActorContext(user_id="u_a", role="admin", origin="studio")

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
    for expected_slice in (
        "system_devices",
        "discovered_latter_devices",
        "device_groups",
        "photo_collections",
        "catalog",
        "issues",
    ):
        assert expected_slice in snap_guest
    assert "area_presence_grid" in snap_guest["live"]
    assert guest.area_scope == frozenset({"living_room"})
    assert admin.is_privacy_shield_blocked is False
    assert snap_guest["session"]["role"] == "guest"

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

    for low_role in ("guest", "member"):
        low_actor = ActorContext(user_id="u_low", role=low_role, origin="studio")  # type: ignore[arg-type]
        for log_params in ({"resources": ["logs"]}, {"include_logs": True}):
            with pytest.raises(StudioCommandError) as exc_log:
                qbus.query("resource_snapshot", log_params, actor=low_actor)
            assert exc_log.value.code == "not_allowed"

    assert "internal_logs" in qbus.query(
        "resource_snapshot",
        {
            "resources": ["logs"],
            "include_catalog": False,
            "include_locale": False,
        },
        actor=admin,
    )
    readonly_custom = ActorContext(
        user_id="u_cap",
        role="admin",
        capabilities=frozenset({"system.read"}),
    )
    snap_cap = qbus.query(
        "resource_snapshot",
        {
            "resources": ["system"],
            "include_catalog": False,
            "include_locale": False,
        },
        actor=readonly_custom,
    )
    assert snap_cap["session"]["permissions"] == ["system.read"]
    with pytest.raises(StudioCommandError) as exc_cap_denied:
        await get_command_bus(hass).async_execute(
            "rotate_signing_key",
            {},
            actor=readonly_custom,
            scope="system",
        )
    assert exc_cap_denied.value.code == "not_allowed"

    for shielded_actor in (
        ActorContext(
            user_id="u_msp",
            role="msp_admin",
            site_scope="*",
            origin="studio",
        ),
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

    with pytest.raises(StudioCommandError) as exc_miss:
        qbus.query(
            "resource_snapshot",
            {"resources": ["device/missing_id"]},
            actor=admin,
        )
    assert exc_miss.value.code == "not_found"

    # Cross-site auth checks via explicit site_id and raw device/<subentry_id> resource parsing
    for cross_params, cross_actor in (
        (
            {
                "site_id": "primary",
                "resources": ["system"],
            },
            ActorContext(role="guest", site_scope="beach_house"),
        ),
        (
            {"resources": [f"device/{coord.subentry_id}"]},
            ActorContext(user_id="u_annex", role="admin", site_scope="annex"),
        ),
    ):
        with pytest.raises(StudioCommandError) as exc_qsite:
            qbus.query("resource_snapshot", cross_params, actor=cross_actor)
        assert exc_qsite.value.code == "not_allowed"

    wildcard_admin = ActorContext(user_id="u_root", role="admin", site_scope="*", origin="studio")
    annex_snap = qbus.query(
        "resource_snapshot",
        {"resources": ["site/annex"]},
        actor=wildcard_admin,
    )
    assert annex_snap["system_devices"] == []
    assert annex_snap["session"]["active_site_id"] in ("primary", "annex")

    dev_snap = qbus.query(
        "resource_snapshot",
        {"resources": [f"device/{coord.subentry_id}"]},
        actor=wildcard_admin,
    )
    assert dev_snap["subentry_id"] == coord.subentry_id
    assert dev_snap["device_prefs"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_persistent_security_audit_store_ring_reload_and_diagnostics(
    hass: HomeAssistant, setup_latter_hub: Any
) -> None:
    """Verify SecurityAuditStore ring cap (200), non-duplicating reload across sites, Studio logs, and Diagnostics."""
    for site_id in ("primary", "guest_house"):
        st = get_audit_store(hass, site_id)
        await st.async_load()
        st.record(action="test_op", message=f"evt-1-{site_id}")
        st.record(action="test_op", message=f"evt-2-{site_id}")
        await st.async_flush(close=True)
        assert not st.loaded
        assert st.entries() == []

    for site_id in ("primary", "guest_house"):
        get_site_runtime(hass, site_id).reset()
        reloaded_site = get_audit_store(hass, site_id)
        await reloaded_site.async_load()
        assert reloaded_site.loaded
        assert len(reloaded_site.entries()) == 2
        reloaded_site.record(action="test_op", message=f"evt-3-{site_id}")
        await reloaded_site.async_flush(close=False)
        assert len(reloaded_site.entries()) == 3
        reloaded_site.clear()

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    store = get_audit_store(hass)

    for i in range(MAX_AUDIT_ENTRIES + 25):
        store.record(action=f"evt_{i:03d}", message=f"msg {i}")
    rows = store.entries()
    assert len(rows) == MAX_AUDIT_ENTRIES
    assert rows[0]["action"] == "evt_025"
    assert rows[-1]["action"] == f"evt_{MAX_AUDIT_ENTRIES + 24:03d}"

    await store.async_flush(close=False)
    assert store.is_dirty is False
    reloaded = SecurityAuditStore(hass)
    await reloaded.async_load()
    assert reloaded.loaded
    assert len(reloaded.entries()) == MAX_AUDIT_ENTRIES
    assert reloaded.entries()[-1]["action"] == rows[-1]["action"]

    store.clear()
    await async_execute_studio_command(hass, "rotate_signing_key", {}, scope="system")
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

    await async_execute_studio_command(hass, "clear_internal_logs", {}, scope="system")
    assert any(row["source"].startswith("audit.") for row in get_combined_system_and_studio_logs(hass))

    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert any(r["action"] == "rotate_signing_key" for r in diag["security_audit_log"])

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_site_backend_routing_mcp_group_shield_and_mid_commit_rollback(
    hass: Any,
    setup_latter_hub: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify SiteBackend multi-site routing seam, MCP group/backup perimeter shield, and atomic Phase 2 rollback."""
    entry, _sys_obj, coord1 = await setup_latter_hub(hass, with_device=True)
    assert coord1 is not None
    sub1_id = coord1.subentry_id
    _esp2_dev, coord2 = await add_device_subentry(
        hass, entry, slug="guest_panel", name="Guest Panel", mac="aa:bb:cc:dd:ee:09"
    )
    coord1 = next(c for c in iter_coordinators(hass) if c.subentry_id == sub1_id)

    coord1.prefs.update_device_config(
        {
            **coord1.device_data,
            "manual_brightness": 35,
            CONF_SECURITY_PIN_POLICY: "block",
        },
        mark_applied=True,
    )
    coord2.prefs.update_device_config(
        {
            **coord2.device_data,
            "manual_brightness": 45,
        },
        mark_applied=True,
    )

    bus = get_command_bus(hass)
    qbus = get_query_bus(hass)
    primary_admin = ActorContext(user_id="u_p", role="admin", site_scope="primary")
    guest_admin = ActorContext(user_id="u_g", role="admin", site_scope="guest_house")
    wildcard_admin = ActorContext(user_id="u_w", role="admin", site_scope="*")
    mcp_admin = ActorContext(user_id="u_m", role="admin", site_scope="*", origin="mcp")

    with pytest.raises(StudioCommandError) as exc_missing_site:
        get_site_backend(hass, "unregistered_annex", actor=wildcard_admin)
    assert exc_missing_site.value.code == "not_found"

    with pytest.raises(StudioCommandError) as exc_cross_site:
        get_site_backend(
            hass,
            "guest_house",
            actor=primary_admin,
            action_label="save_system_config",
        )
    assert exc_cross_site.value.code == "not_allowed"
    assert any(
        r["action"] == "save_system_config" and r["outcome"] == "denied"
        for r in get_audit_store(hass, "guest_house").entries()
    )

    register_site_backend(
        hass,
        LocalSiteBackend(hass, bus, qbus, site_id="guest_house"),
    )
    assert "guest_house" in list_registered_site_ids(hass)

    get_audit_store(hass, "primary").clear()
    get_audit_store(hass, "guest_house").clear()
    get_audit_store(hass, "primary").record(
        action="primary_only_evt",
        message="primary secret detail",
    )
    get_audit_store(hass, "guest_house").record(
        action="guest_only_evt",
        message="guest secret detail",
    )

    guest_snap = get_site_backend(hass, "guest_house", actor=guest_admin).query_snapshot(
        {
            "resources": ["logs"],
            "include_catalog": False,
            "include_locale": False,
        },
        actor=guest_admin,
    )
    assert guest_snap["session"]["active_site_id"] == "guest_house"
    guest_msgs = [r["message"] for r in guest_snap["internal_logs"]]
    assert any("guest_only_evt" in m for m in guest_msgs)
    assert not any("primary_only_evt" in m for m in guest_msgs)

    blank_admin = ActorContext(user_id="u_blank", role="admin", site_scope="   ")
    primary_snap = get_site_backend(hass, None, actor=blank_admin).query_snapshot(
        {
            "resources": ["logs"],
            "include_catalog": False,
            "include_locale": False,
        },
        actor=blank_admin,
    )
    primary_msgs = [r["message"] for r in primary_snap["internal_logs"]]
    assert any("primary_only_evt" in m for m in primary_msgs)
    assert not any("guest_only_evt" in m for m in primary_msgs)

    # MCP blocks perimeter keys hidden inside global_config.device_groups in backup bundle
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

    # MCP switching device_group cannot downgrade device's security_pin_policy="block"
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

    # Atomic Phase 2 rollback on batch apply & System backup restore when second coordinator raises mid-commit
    before_bri_1 = coord1.device_data["manual_brightness"]
    before_rev_1 = coord1.prefs.device_config_rev

    async def _boom_apply() -> None:
        raise RuntimeError("simulated mid-commit apply failure")

    orig_apply_2 = coord2.prefs.async_apply_options
    monkeypatch.setattr(coord2.prefs, "async_apply_options", _boom_apply)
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

    full_bundle = build_backup_bundle(hass=hass, scope="system", coordinators=[coord1, coord2])
    bkey1, _, _ = resolve_coordinator_backup_identity(hass, coord1)
    bkey2, _, _ = resolve_coordinator_backup_identity(hass, coord2)
    full_bundle["global_config"][CONF_WEATHER_ENTITY] = "weather.rollback_test"
    full_bundle["devices"][bkey1]["device_config"]["manual_brightness"] = 19
    full_bundle["devices"][bkey2]["device_config"]["manual_brightness"] = 29
    prev_weather = get_global_config(hass).get(CONF_WEATHER_ENTITY)
    with pytest.raises(RuntimeError, match="simulated mid-commit"):
        await async_restore_backup_bundle(
            hass,
            bundle=full_bundle,
            coordinators=[coord1, coord2],
        )
    assert get_global_config(hass).get(CONF_WEATHER_ENTITY) == prev_weather
    assert coord1.device_data["manual_brightness"] == before_bri_1
    monkeypatch.setattr(coord2.prefs, "async_apply_options", orig_apply_2)

    # Camera stream hub wires SiteRuntime.media_budget + SiteRuntime.image_cache into transcode_camera_frame
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 20, 30)).save(buf, format="JPEG")
    site = get_site_runtime(hass)
    site.image_cache.clear()
    monkeypatch.setattr(
        ha_camera, "async_get_image", AsyncMock(return_value=SimpleNamespace(content=buf.getvalue()))
    )
    out_jpg, from_warm = await get_camera_stream_hub(hass).async_get_snapshot(
        "camera.front_door", 64, 64, fit="fill", circular_mask=True
    )
    assert from_warm is False
    assert out_jpg.startswith(b"\xff\xd8")
    assert (64, 64) in site.image_cache.circular_masks

    get_audit_store(hass, "guest_house").record(
        action="guest_evt",
        message="from guest",
    )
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
        query_name: str, params: Any = None, *, actor: ActorContext | None = None
    ) -> dict[str, Any]:
        queried_names.append(query_name)
        return orig_query(query_name, params, actor=actor)

    monkeypatch.setattr(qbus, "query", _spy_query)
    ws = make_studio_ws(hass, coord1.subentry_id)

    for retired_ws in (
        "latter/system/export",
        "latter/device/export",
        "latter/system/import",
        "latter/device/import",
        "latter/device/reset",
    ):
        await ws.raw(retired_ws, studio_rev=STUDIO_REV)
        assert ws.conn.errors[-1][1] == "unknown_command"
        ws.conn.errors.clear()

    sub_id = await ws.subscribe(subentry_id=coord1.subentry_id, site_id="primary")
    assert queried_names[-1] == "resource_snapshot"
    ws.conn.subscriptions.pop(sub_id)()

    await ws.dev_cmd(
        "save_device_config",
        {"config": {"manual_brightness": 48}},
        site_id="primary",
    )
    assert queried_names[-1] == "resource_snapshot"

    dev_bundle = build_backup_bundle(hass, "device", [coord1], target_coordinator=coord1)
    await ws.dev_cmd("import_device_backup", {"bundle": dev_bundle})
    assert queried_names[-1] == "resource_snapshot"

    sys_bundle = build_backup_bundle(hass, "system", [coord1])
    await ws.sys_cmd("import_system_backup", {"bundle": sys_bundle})
    assert queried_names[-1] == "resource_snapshot"

    await ws.dev_cmd(
        "reset_device",
        {
            "device_settings": False,
            "latter_options": True,
        },
    )
    assert queried_names[-1] == "resource_snapshot"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_in_memory_querybus_and_e2e_payload_contract_parity(
    hass: Any, make_esphome_device: Any
) -> None:
    """Assert live `QueryBus` snapshots and `buildPayloadFromHub` share canonical payload keys in memory."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)

    f1 = ensure_floor(hass, "Main Floor", floor_id="main_floor", level=1)
    ensure_area(
        hass,
        "Harbor Studio",
        area_id="harbor_studio",
        floor_id=f1.floor_id,
    )
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)
    await seed_ble_proxies(
        hass,
        [
            (
                "harbor_proxy",
                "aa:bb:cc:00:00:11",
                "Harbor Proxy",
                "harbor_studio",
            ),
            ("kitchen_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
        ],
    )
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    hass.states.async_set(
        "weather.harbor",
        "sunny",
        {
            "temperature": 70,
            "humidity": 52,
            "friendly_name": "Harbor Weather",
        },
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
        hass,
        "sub_desk",
        get_test_manifest(hass, desk_dev.id),
    )
    await seed_device_hello_manifest(
        hass,
        "sub_pocket",
        get_test_manifest(hass, pocket_dev.id),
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

    try:
        qbus = get_query_bus(hass)
        admin = ActorContext(
            user_id="golden_admin",
            role="admin",
            site_scope="*",
            origin="studio",
        )
        desk = qbus.query(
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
        )
        pocket = qbus.query(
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
        )
        sys_only = qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", "groups", "discovered", "photos"],
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        )
        presence = qbus.query(
            "resource_snapshot",
            {
                "resources": ["presence"],
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        )
        photos = qbus.query(
            "resource_snapshot",
            {
                "resources": ["photos"],
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        )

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
            assert not sorted((set(desk.keys()) - {"locale_strings"}) - set(mock_shape["fullKeys"]))
            mock_nocat_keys = set(mock_shape["nocatKeys"])
            assert not sorted((set(pocket.keys()) - {"locale_strings"}) - mock_nocat_keys)
            assert "catalog" not in mock_nocat_keys
            assert "discovered_ble_devices" not in mock_nocat_keys
            assert set(mock_shape["catalogKeys"]) <= set(desk["catalog"].keys())
            assert set(mock_shape["systemInfoKeys"]) <= set(desk["system_info"].keys())
            assert set(mock_shape["sessionKeys"]) == set(desk["session"].keys())
            assert set(mock_shape["linksKeys"]) == set(desk["links"].keys())
            assert set(mock_shape["previewKeys"]) == set(desk["device_photo_previews"].keys())
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
