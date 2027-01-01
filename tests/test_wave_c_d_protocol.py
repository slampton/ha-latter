"""Phase 2 (Wave C & Wave D) regression tests: split/chunked Protocol v1 domains, device_prefs_patch, and multi-panel alarms."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
import pytest

from custom_components.latter.backup import (
    async_restore_backup_bundle,
    build_backup_bundle,
)
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_REMOTES_LIST,
    CONF_SECURITY_PIN_HASH,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
    DOMAIN,
    STUDIO_REV,
)
from custom_components.latter.coordinator.protocol_transport import (
    _MAX_PREFS_PATCH_KEYS,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.protocol_codec import (
    ALARMS_PANELS_MAX,
    CAMERAS_CHUNK_SIZE,
    HOME_HUB_CHUNK_SIZE,
    REMOTE_CHUNK_SIZE,
    DomainPayloadPacker,
)
from custom_components.latter.protocol_policy import hash_security_pin, wrap_pin_code
from custom_components.latter.repairs import (
    async_audit_coordinator_health,
    async_audit_system_health,
)
from custom_components.latter.repairs_keys import missing_mapped_entity_issue_id
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_system_settings,
)
from tests.helpers import (
    call_ws,
    flush_debouncers,
    get_service_calls,
    make_ws_connection,
    mock_service,
)


async def test_multi_panel_alarms_studio_backup_repairs_and_per_panel_pin(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify multi-panel CONF_ALARM_ENTITIES (up to 8), validation, backup, repairs, and per-panel PIN enforcement."""
    assert ALARMS_PANELS_MAX == 8

    # Cleaner validates domain, deduplicates preserving order, and rejects > ALARMS_PANELS_MAX
    cleaned = clean_system_settings(
        {
            CONF_ALARM_ENTITIES: [
                "alarm_control_panel.main_house",
                "alarm_control_panel.guest_house",
                "alarm_control_panel.main_house",
            ]
        }
    )
    assert cleaned == {
        CONF_ALARM_ENTITIES: [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]
    }
    with pytest.raises(SettingsScopeError):
        clean_system_settings({CONF_ALARM_ENTITIES: ["lock.front_door"]})
    with pytest.raises(SettingsScopeError):
        clean_system_settings(
            {
                CONF_ALARM_ENTITIES: [
                    f"alarm_control_panel.zone_{i}"
                    for i in range(ALARMS_PANELS_MAX + 1)
                ]
            }
        )

    entry, sys_obj, coord = await setup_latter_hub(hass)
    try:
        hass.states.async_set(
            "alarm_control_panel.main_house",
            "armed_away",
            {
                "friendly_name": "Main House",
                "code_format": "number",
                "code_arm_required": False,
                "supported_features": 3,
            },
        )
        hass.states.async_set(
            "alarm_control_panel.guest_house",
            "armed_home",
            {
                "friendly_name": "Guest House",
                "code_format": None,
                "code_arm_required": False,
                "supported_features": 7,
            },
        )
        await hass.async_block_till_done()

        # Save via Studio WS save_system_config
        conn = make_ws_connection(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            studio_rev=STUDIO_REV,
            command="save_system_config",
            payload={
                "config": {
                    CONF_ALARM_ENTITIES: [
                        "alarm_control_panel.main_house",
                        "alarm_control_panel.guest_house",
                    ]
                }
            },
        )
        assert conn.errors == []
        assert get_global_config(hass)[CONF_ALARM_ENTITIES] == [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]

        # Catalog & Live frames pack both panels in lockstep order
        coord.invalidate_domains("home_hub_catalog", "home_hub_live")
        _, cat_attrs = coord.domain_cache.get_home_hub_catalog_payload()
        _, live_attrs = coord.domain_cache.get_home_hub_live_payload()
        cat_d = json.loads(cat_attrs["frames"][0])["d"]
        live_d = json.loads(live_attrs["payload"])["d"]
        assert len(cat_attrs["alarms"]) == 2
        assert {"id": "alarm_control_panel.main_house", "n": "Main House", "a": "", "c": 13} in cat_d["alarms_meta"]
        assert {"id": "alarm_control_panel.guest_house", "n": "Guest House", "a": "", "c": 28} in cat_d["alarms_meta"]
        assert live_d["catalog_rev"] == cat_attrs["rev"]
        assert live_d["alarms_state"] == ["armed_away", "armed_home"]

        # Per-panel PIN dispatch: panel 1 uses native HA numeric code; panel 2 uses Latter System PIN
        get_global_config(hass)[CONF_SECURITY_PIN_HASH] = hash_security_pin("2580")
        coord.runtime.hello_manifest = {**coord.hardware_manifest, "stationary": 1}
        assert coord.transport.refresh_pin_session_key() is True

        disarm_calls: list[dict[str, Any]] = []
        mock_service(
            hass,
            "alarm_control_panel",
            "alarm_disarm",
            lambda call: disarm_calls.append(dict(call.data)),
        )

        # Panel 2 (no native code_format) enforces Latter System PIN ("2580")
        bad_pin = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            1,
            "alarm_control_panel.guest_house",
            "disarm",
            "9999",
        )
        with pytest.raises(ServiceValidationError) as exc_bad:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                "area_action",
                {
                    "entity_id": "alarm_control_panel.guest_house",
                    "action": "disarm",
                    "code": bad_pin,
                },
            )
        assert exc_bad.value.translation_key == "security_pin_invalid"

        good_guest_pin = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            2,
            "alarm_control_panel.guest_house",
            "disarm",
            "2580",
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "entity_id": "alarm_control_panel.guest_house",
                "action": "disarm",
                "code": good_guest_pin,
            },
        )
        assert disarm_calls == [
            {"entity_id": "alarm_control_panel.guest_house", "code": "2580"}
        ]

        # Primary panel (alarm_entities[0]) disarms with native numeric PIN; retired "home_hub.alarm" alias is blocked
        disarm_calls.clear()
        good_main_pin = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            3,
            "alarm_control_panel.main_house",
            "disarm",
            "4321",
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {"entity_id": "alarm_control_panel.main_house", "action": "disarm", "code": good_main_pin},
        )
        assert disarm_calls == [
            {"entity_id": "alarm_control_panel.main_house", "code": "4321"}
        ]
        with pytest.raises(ServiceValidationError) as exc_retired_alias:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                "area_action",
                {"entity_id": "home_hub.alarm", "action": "arm_home"},
            )
        assert exc_retired_alias.value.translation_key == "security_action_blocked"

        # Backup export/restore preserves alarm_entities
        bundle = build_backup_bundle(hass, "system", [coord])
        assert bundle["global_config"][CONF_ALARM_ENTITIES] == [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]
        get_global_config(hass)[CONF_ALARM_ENTITIES] = []
        await async_restore_backup_bundle(hass, bundle, [coord])
        assert get_global_config(hass)[CONF_ALARM_ENTITIES] == [
            "alarm_control_panel.main_house",
            "alarm_control_panel.guest_house",
        ]

        # Repairs audit flags missing panel in System CONF_ALARM_ENTITIES and clears once removed
        get_global_config(hass)[CONF_ALARM_ENTITIES] = [
            "alarm_control_panel.main_house",
            "alarm_control_panel.deleted_panel",
        ]
        warnings = async_audit_system_health(hass)
        assert any(
            w.get("code") == "missing_entity"
            and "alarm_control_panel.deleted_panel" in str(w.get("message") or "")
            for w in warnings
        )
        iss_reg = ir.async_get(hass)
        missing_issue = iss_reg.async_get_issue(
            DOMAIN, missing_mapped_entity_issue_id("system")
        )
        assert missing_issue is not None
        assert "alarm_control_panel.deleted_panel" in str(
            (missing_issue.translation_placeholders or {}).get("missing_list") or ""
        )

        get_global_config(hass)[CONF_ALARM_ENTITIES] = [
            "alarm_control_panel.main_house"
        ]
        warnings_after = async_audit_system_health(hass)
        assert not any(
            "alarm_control_panel.deleted_panel" in str(w.get("message") or "")
            for w in warnings_after
        )
        assert (
            iss_reg.async_get_issue(
                DOMAIN, missing_mapped_entity_issue_id("system")
            )
            is None
        )
        assert async_audit_coordinator_health(hass, coord) == []
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_chunked_catalogs_live_alignment_and_missing_entity_stability(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify multi-chunk packing for home_hub_catalog, cameras_catalog, remote_catalog and 1:1 live index alignment."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)

        # 1. Home Hub: 4 alarms + 10 thermostats + 10 locks + 6 garages + 6 vacuums = 36 entities (> 16 chunk size -> 3 chunks)
        alarms = [f"alarm_control_panel.p_{i}" for i in range(4)]
        therms = [f"climate.t_{i}" for i in range(10)]
        locks = [f"lock.l_{i}" for i in range(10)]
        garages = [f"cover.g_{i}" for i in range(6)]
        vacuums = [f"vacuum.v_{i}" for i in range(6)]
        for eid in alarms:
            hass.states.async_set(eid, "disarmed", {"friendly_name": eid})
        for eid in therms:
            hass.states.async_set(
                eid,
                "heat",
                {"friendly_name": eid, "temperature": 70, "current_temperature": 69},
            )
        for eid in locks:
            hass.states.async_set(eid, "locked", {"friendly_name": eid})
        for eid in garages:
            hass.states.async_set(
                eid, "closed", {"device_class": "garage", "friendly_name": eid}
            )
        for eid in vacuums:
            hass.states.async_set(eid, "docked", {"friendly_name": eid})

        global_cfg[CONF_ALARM_ENTITIES] = alarms
        global_cfg[CONF_THERMOSTAT_ENTITIES] = therms
        global_cfg[CONF_LOCK_ENTITIES] = locks
        global_cfg[CONF_GARAGE_ENTITIES] = garages
        global_cfg[CONF_VACUUM_ENTITIES] = vacuums
        await hass.async_block_till_done()

        coord.invalidate_domains("home_hub_catalog", "home_hub_live")
        _, hh_cat = coord.domain_cache.get_home_hub_catalog_payload()
        assert len(hh_cat["frames"]) == (36 + HOME_HUB_CHUNK_SIZE - 1) // HOME_HUB_CHUNK_SIZE
        # Chunk 0 carries broadcast_phrases; subsequent chunks leave broadcast_phrases empty
        hh_d0 = json.loads(hh_cat["frames"][0])["d"]
        hh_d1 = json.loads(hh_cat["frames"][1])["d"]
        assert (hh_d0["chunk_index"], hh_d0["chunk_count"]) == (0, len(hh_cat["frames"]))
        assert (hh_d1["chunk_index"], hh_d1["chunk_count"]) == (1, len(hh_cat["frames"]))
        assert hh_d1.get("broadcast_phrases", []) == []

        # Temporarily remove one lock state AFTER catalog is cached: live still keeps exact 10 slots (1:1 index alignment!)
        hass.states.async_remove("lock.l_3")
        coord.domain_cache.clear("home_hub_live")
        _, hh_live = coord.domain_cache.get_home_hub_live_payload()
        live_d = json.loads(hh_live["payload"])["d"]
        assert live_d["catalog_rev"] == hh_cat["rev"]
        lock_states = live_d["locks_state"]
        assert len(lock_states) == 10
        assert lock_states[3] == ""
        assert lock_states[4] == "locked"

        # 2. Cameras: 18 cameras (> 12 chunk size -> 2 chunks)
        cams = [f"camera.c_{i}" for i in range(18)]
        for eid in cams:
            hass.states.async_set(eid, "idle", {"friendly_name": eid})
        global_cfg[CONF_CAMERA_ENTITIES] = cams
        coord.invalidate_domains("cameras_catalog", "intercom_call")
        _, cam_cat = coord.domain_cache.get_cameras_catalog_payload()
        assert len(cam_cat["frames"]) == (18 + CAMERAS_CHUNK_SIZE - 1) // CAMERAS_CHUNK_SIZE
        assert "/api/latter/camera_stream/" in json.loads(cam_cat["frames"][0])["d"]["camera_stream_url"]
        assert json.loads(cam_cat["frames"][1])["d"].get("camera_stream_url", "") == ""

        # 3. Remotes: 20 remotes (> 16 chunk size -> 2 chunks) + compact 20-char bitstring in remote_live
        rems = [f"remote.r_{i}" for i in range(20)]
        for idx, eid in enumerate(rems):
            hass.states.async_set(
                eid, "on" if idx % 2 == 0 else "off", {"friendly_name": f"TV {idx}"}
            )
        global_cfg[CONF_REMOTES_LIST] = rems
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, rem_cat = coord.domain_cache.get_remote_catalog_payload()
        _, rem_live = coord.domain_cache.get_remote_live_payload()
        assert len(rem_cat["frames"]) == (20 + REMOTE_CHUNK_SIZE - 1) // REMOTE_CHUNK_SIZE
        rem_live_d = json.loads(rem_live["payload"])["d"]
        assert rem_live_d["catalog_rev"] == rem_cat["rev"]
        assert rem_live_d["configured_count"] == 20
        assert rem_live_d["slot_states"] == "10" * 10
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_incremental_device_prefs_patch_and_granular_domain_invalidation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify device_prefs_patch delta pushes, >12-key full fallback, and split domain isolation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    try:
        calls = get_service_calls(hass)

        # 1. Cold push establishes full device_prefs baseline
        coord.transport.clear_last_pushed_proto()
        calls.clear()
        await coord.transport.async_push_dirty_proto_domains()
        prefs_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(prefs_calls) == 1
        assert prefs_calls[0].data["domain"] == "device_prefs"
        rev_full_1 = int(json.loads(str(prefs_calls[0].data["payload"]))["r"])

        # 2. Unchanged push emits zero prefs frames
        calls.clear()
        await coord.transport.async_push_dirty_proto_domains()
        assert not [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]

        # 3. Updating 2 keys pushes compact `device_prefs_patch` with strictly higher shared rev
        calls.clear()
        await coord.async_update_device_prefs(
            {"day_brightness": 88, "do_not_disturb": True}
        )
        await flush_debouncers(hass)
        patch_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(patch_calls) == 1
        assert patch_calls[0].data["domain"] == "device_prefs_patch"
        patch_env = json.loads(str(patch_calls[0].data["payload"]))
        rev_patch = int(patch_env["r"])
        assert rev_patch > rev_full_1
        assert patch_env["d"]["changes"]["day_brightness"] == 88
        assert patch_env["d"]["changes"]["do_not_disturb"] is True

        # 4. Updating > _MAX_PREFS_PATCH_KEYS (13 keys) falls back to full `device_prefs`
        calls.clear()
        bulk_updates = {
            "day_brightness": 72,
            "night_brightness": 18,
            "manual_brightness": 65,
            "day_start_hour": 6,
            "night_start_hour": 21,
            "alert_volume": 75,
            "volume_step_size": 8,
            "do_not_disturb": False,
            "dnd_allow_critical": False,
            "home_show_date": False,
            "home_show_time": False,
            "home_show_weather": False,
            "home_show_battery": False,
        }
        assert len(bulk_updates) > _MAX_PREFS_PATCH_KEYS
        await coord.async_update_device_prefs(bulk_updates)
        await flush_debouncers(hass)
        bulk_calls = [
            c
            for c in calls
            if c.service.endswith("_latter_push_v1")
            and c.data.get("domain") in ("device_prefs", "device_prefs_patch")
        ]
        assert len(bulk_calls) == 1
        assert bulk_calls[0].data["domain"] == "device_prefs"
        rev_full_2 = int(json.loads(str(bulk_calls[0].data["payload"]))["r"])
        assert rev_full_2 > rev_patch

        # 5. Packer unit check: patch shares monotonic rev with full snapshot
        packer = DomainPayloadPacker(epoch=77)
        r1, _ = packer.pack("device_prefs", *(["0"] * 94))
        r2, patch_wire = packer.pack_device_prefs_patch(2, 0, 0, {"day_brightness": 91})
        r3, _ = packer.pack("device_prefs", *(["0"] * 94))
        assert (r1, r2, r3) == (1, 2, 3)
        assert json.loads(patch_wire)["d"]["changes"] == {"day_brightness": 91}

        # 6. Granular domain invalidation: notifications & wallpaper updates do not dirty area_telemetry
        coord.domain_cache.get_area_telemetry_payload()
        coord.domain_cache.get_device_media_urls_payload()
        coord.domain_cache.get_device_runtime_config_payload()
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("device_media_urls") is not None
        assert coord.domain_cache.get_payload("device_runtime_config") is not None

        coord.invalidate_domains("device_media_urls")
        assert coord.domain_cache.get_payload("device_media_urls") is None
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("device_runtime_config") is not None

        coord.domain_cache.get_device_media_urls_payload()
        coord.intercom.async_dispatch_notification(
            title="Test", message="Isolated alert", priority="normal", duration=10
        )
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("device_media_urls") is not None
        assert coord.domain_cache.get_payload("device_runtime_config") is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
