"""Regression tests for Waves A & B scaling, domain caching, Area climate, TTS, and Studio WS diet."""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
import logging
from types import SimpleNamespace
from typing import Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.areas.registry import resolve_area_climate_telemetry
from custom_components.latter.areas.telemetry import _AREA_CACHE_TTL_S
from custom_components.latter.cameras.stream_hub import (
    MAX_STREAM_SUBSCRIBERS_PER_DEVICE,
    MAX_TOTAL_STREAM_SUBSCRIBERS,
)
from custom_components.latter.const import (
    CONF_AREA_CLIMATE_CONFIG,
    CONF_CALENDAR_ENTITIES,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_LOCK_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_TTS_ENTITY,
    RPC_AREA_ACTION,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.feeds import async_fetch_calendar_window
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.media.state_payload import (
    _CACHE_TTL_S as MEDIA_CACHE_TTL_S,
)
from custom_components.latter.media.tts_queue import resolve_default_tts_entity
from custom_components.latter.protocol_codec import (
    CAMERAS_MAX_RECORDS,
    camera_records,
    get_proto_truncation_stats,
    pack_calendar_window_chunks,
    record_proto_truncation,
    reset_proto_truncation_stats,
)
from custom_components.latter.protocol_policy import hash_security_pin, wrap_pin_code
from custom_components.latter.protocol_specs import PROTOCOL_LIMITS, STUDIO_LIMITS
from custom_components.latter.remotes import _PAYLOAD_CACHE_TTL_S as REMOTE_CACHE_TTL_S
from custom_components.latter.studio.domains.common import CATALOG_RELEVANT_DOMAINS
from custom_components.latter.studio.state_gates import (
    ResourceChangeGate,
    is_catalog_relevant_registry_event,
    quantize_rssi_bucket,
)
from tests.helpers import (
    call_ws,
    ensure_area,
    flush_debouncers,
    make_jpeg_bytes,
    make_subentry,
    make_ws_connection,
    mock_service,
    register_entity,
    save_test_photo_bytes,
)


async def test_wave_a_selective_domain_caches_and_stream_limits(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 15s domain cache TTLs, selective domain invalidation, and contract-owned stream caps."""
    assert _AREA_CACHE_TTL_S == 15.0
    assert REMOTE_CACHE_TTL_S == 15.0
    assert MEDIA_CACHE_TTL_S == 15.0
    assert STUDIO_LIMITS["intercom_calls_max"] == 4
    assert MAX_TOTAL_STREAM_SUBSCRIBERS == STUDIO_LIMITS["camera_stream_subscribers_max"] == 32
    assert (
        MAX_STREAM_SUBSCRIBERS_PER_DEVICE
        == STUDIO_LIMITS["camera_stream_subscribers_per_device_max"]
        == 4
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # Warm split area, home_hub, media, and remote caches
        coord.domain_cache.get_area_telemetry_payload()
        coord.domain_cache.get_home_hub_catalog_payload()
        coord.domain_cache.get_home_hub_live_payload()
        coord.domain_cache.get_active_media_payload()
        coord.domain_cache.get_remote_catalog_payload()
        coord.domain_cache.get_remote_live_payload()

        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("home_hub_live") is not None
        assert coord.domain_cache.get_payload("active_media") is not None
        assert coord.domain_cache.get_payload("remote_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        # Media-only invalidation keeps area, home_hub, and remote caches warm!
        coord.invalidate_domains("active_media")
        assert coord.domain_cache.get_payload("active_media") is None
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("home_hub_live") is not None
        assert coord.domain_cache.get_payload("remote_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        # Shortcuts-only invalidation leaves area/home_hub/remote caches untouched
        coord.invalidate_domains("shortcuts")
        assert coord.domain_cache.get_payload("area_telemetry") is not None
        assert coord.domain_cache.get_payload("home_hub_catalog") is not None
        assert coord.domain_cache.get_payload("remote_live") is not None

        # Area telemetry invalidation clears area cache without nuking remote cache
        coord.invalidate_domains("area_telemetry")
        assert coord.domain_cache.get_payload("area_telemetry") is None
        assert coord.domain_cache.get_payload("remote_live") is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave_a_calendar_window_coalescing_inflight_and_hub_fanout(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify identical calendar windows coalesce both in-flight and across multi-Device hub refresh."""
    entry, sys_obj, coord_a = await setup_latter_hub(hass)
    try:
        # Add a second Display Device sharing the exact same System calendar window
        dev_b, _ = make_esphome_device(
            hass,
            slug="kitchen_panel",
            mac="aa:bb:cc:dd:ee:02",
            name="Kitchen Panel",
            area_id="living_room",
            stationary=1,
            w=720,
            h=720,
            shape="square",
        )
        hass.config_entries.async_add_subentry(
            entry,
            make_subentry(
                subentry_id="sub_kitchen",
                subentry_type=SUBENTRY_DEVICE,
                title="Kitchen Panel",
                data={
                    CONF_DEVICE_SLUG: "kitchen_panel",
                    CONF_ESPHOME_DEVICE_ID: dev_b.id,
                },
            ),
        )
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        sys_obj = entry.runtime_data
        coord_a = sys_obj.coordinators["sub_pocket"]
        coord_b = sys_obj.coordinators["sub_kitchen"]
        coord_a.update_device_config(
            {**coord_a.device_data, "calendar_lookahead_days": "14"}
        )
        coord_b.update_device_config(
            {**coord_b.device_data, "calendar_lookahead_days": "14"}
        )

        get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.home"]
        hass.states.async_set("calendar.home", "off", {"friendly_name": "Home"})

        fetch_count = 0
        start_d = date(2026, 12, 28)
        end_d = start_d + timedelta(days=14)

        async def _fake_get_events(call: Any) -> dict[str, Any]:
            nonlocal fetch_count
            fetch_count += 1
            await asyncio.sleep(0)
            return {
                "calendar.home": {
                    "events": [
                        {
                            "uid": "evt_1",
                            "summary": "Standup",
                            "start": f"{start_d.isoformat()}T09:00:00-08:00",
                            "end": f"{start_d.isoformat()}T09:30:00-08:00",
                        }
                    ]
                }
            }

        hass.services.async_register(
            "calendar",
            "get_events",
            _fake_get_events,
            supports_response="only",
        )

        # 1) Concurrent in-flight calls for the same window execute only ONE HA service call
        res_a, res_b = await asyncio.gather(
            async_fetch_calendar_window(hass, ["calendar.home"], start_d, end_d),
            async_fetch_calendar_window(hass, ["calendar.home"], start_d, end_d),
        )
        assert fetch_count == 1
        assert len(res_a) == 1 and len(res_b) == 1
        assert res_a[0]["summary"] == "Standup"

        # 2) Hub fan-out across 2 Devices sharing the same window also executes only ONE fetch
        fetch_count = 0
        await sys_obj.async_refresh_calendar_agenda()
        await flush_debouncers(hass)
        assert fetch_count == 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave_a_per_device_pin_lockout_isolation(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify failed PIN attempts on Device A never lock out Device B sharing the System PIN."""
    entry, _sys_obj, _coord_a = await setup_latter_hub(hass)
    try:
        dev_b, _ = make_esphome_device(
            hass,
            slug="hall_panel",
            mac="aa:bb:cc:dd:ee:09",
            name="Hall Panel",
            area_id="living_room",
            stationary=1,
            w=720,
            h=720,
            shape="square",
        )
        hass.config_entries.async_add_subentry(
            entry,
            make_subentry(
                subentry_id="sub_hall",
                subentry_type=SUBENTRY_DEVICE,
                title="Hall Panel",
                data={
                    CONF_DEVICE_SLUG: "hall_panel",
                    CONF_ESPHOME_DEVICE_ID: dev_b.id,
                },
            ),
        )
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        sys_obj = entry.runtime_data
        coord_a = sys_obj.coordinators["sub_pocket"]
        coord_b = sys_obj.coordinators["sub_hall"]
        global_cfg = get_global_config(hass)
        global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("2468")
        global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
        for c in (coord_a, coord_b):
            c.update_device_config(
                {**c.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"}
            )
            if not c.last_boot_id:
                c.runtime.last_boot_id = f"boot_{c.subentry_id}"
            assert c.transport.refresh_pin_session_key() is True

        hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
        unlocks: list[dict[str, Any]] = []
        mock_service(hass, "lock", "unlock", lambda call: unlocks.append(dict(call.data)))

        # Exhaust lockout on Device A (6 consecutive failures -> locked out)
        for nonce in range(1, 7):
            bad_code = wrap_pin_code(
                coord_a.transport.pin_key_id,
                coord_a.transport.pin_key_bytes,
                nonce,
                "lock.front_door",
                "unlock",
                "9999",
            )
            with pytest.raises(ServiceValidationError):
                await sys_obj.rpc_dispatcher.async_dispatch(
                    coord_a,
                    RPC_AREA_ACTION,
                    {"entity_id": "lock.front_door", "action": "unlock", "code": bad_code},
                )
        assert coord_a.prefs.pin_lockout.is_locked_out(coord_a.subentry_id) is True

        # Device B sharing the exact same System PIN is NOT locked out and unlocks cleanly!
        assert coord_b.prefs.pin_lockout.is_locked_out(coord_b.subentry_id) is False
        good_b = wrap_pin_code(
            coord_b.transport.pin_key_id,
            coord_b.transport.pin_key_bytes,
            1,
            "lock.front_door",
            "unlock",
            "2468",
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord_b,
            RPC_AREA_ACTION,
            {"entity_id": "lock.front_door", "action": "unlock", "code": good_b},
        )
        assert len(unlocks) == 1

        # Changing System PIN resets per-Device lockout across all coordinators
        conn = make_ws_connection(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="set_security_pin",
            payload={"pin": "1357"},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        assert coord_a.prefs.pin_lockout.is_locked_out(coord_a.subentry_id) is False
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave_a_area_climate_priority_ws_backup_and_pruning(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 4-tier Area climate priority, set_area_climate WS, backup round-trip, and Area delete prune."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    try:
        area = ensure_area(hass, "Office", area_id="office")
        hall = ensure_area(hass, "Hallway", area_id="hallway")

        # Seed climate entity + non-ambient CPU/fridge sensors (sort earlier!) + ambient sensor + cross-area sensor
        register_entity(hass, "climate.office_hvac", area_id=area.id)
        hass.states.async_set(
            "climate.office_hvac",
            "heat",
            {"current_temperature": 68, "current_humidity": 42},
        )
        # Priority 4: climate.* fallback when no sensor.* exists
        res_p4 = resolve_area_climate_telemetry(hass, area.id)
        assert res_p4["temperature_display"] == "68.0°"
        assert res_p4["temperature_resolved_entity"] == "climate.office_hvac"
        assert res_p4["humidity_display"] == "42.0%"
        assert res_p4["humidity_resolved_entity"] == "climate.office_hvac"

        # Priority 3: smart ambient scoring deprioritizes CPU & fridge sensors even though they sort first
        for eid, name, val, dc, unit in (
            ("sensor.aa_office_cpu_temp", "Office CPU Temperature", "132", "temperature", "°F"),
            ("sensor.ab_office_fridge_temp", "Office Fridge Temperature", "37", "temperature", "°F"),
            ("sensor.zz_office_ambient_temp", "Office Temperature", "71", "temperature", "°F"),
            ("sensor.aa_office_outdoor_humidity", "Office Outdoor Humidity", "88", "humidity", "%"),
            ("sensor.zz_office_humidity", "Office Humidity", "48", "humidity", "%"),
        ):
            register_entity(hass, eid, area_id=area.id)
            hass.states.async_set(
                eid,
                val,
                {"friendly_name": name, "device_class": dc, "unit_of_measurement": unit},
            )
        res_p3 = resolve_area_climate_telemetry(hass, area.id)
        assert res_p3["temperature_resolved_entity"] == "sensor.zz_office_ambient_temp"
        assert res_p3["temperature_display"] == "71°F"
        assert res_p3["humidity_resolved_entity"] == "sensor.zz_office_humidity"
        assert res_p3["humidity_display"] == "48%"

        # Priority 2: HA native AreaEntry.temperature_entity_id / humidity_entity_id wins over smart auto
        register_entity(hass, "sensor.office_ha_native_temp", area_id=area.id)
        hass.states.async_set(
            "sensor.office_ha_native_temp",
            "73",
            {"friendly_name": "Wall Thermostat", "device_class": "temperature", "unit_of_measurement": "°F"},
        )
        register_entity(hass, "sensor.office_ha_native_hum", area_id=area.id)
        hass.states.async_set(
            "sensor.office_ha_native_hum",
            "51",
            {"friendly_name": "Wall Hygrometer", "device_class": "humidity", "unit_of_measurement": "%"},
        )
        ar.async_get(hass).async_update(
            area.id,
            temperature_entity_id="sensor.office_ha_native_temp",
            humidity_entity_id="sensor.office_ha_native_hum",
        )
        res_p2 = resolve_area_climate_telemetry(hass, area.id)
        assert res_p2["temperature_resolved_entity"] == "sensor.office_ha_native_temp"
        assert res_p2["temperature_ha_default"] == "sensor.office_ha_native_temp"
        assert res_p2["humidity_resolved_entity"] == "sensor.office_ha_native_hum"
        assert res_p2["humidity_ha_default"] == "sensor.office_ha_native_hum"

        # Priority 1: explicit Latter override (including cross-Area sensor & "disabled") via Studio WS command
        register_entity(hass, "sensor.hallway_temp", area_id=hall.id)
        hass.states.async_set(
            "sensor.hallway_temp",
            "70",
            {"friendly_name": "Hallway Temp", "device_class": "temperature", "unit_of_measurement": "°F"},
        )
        conn = make_ws_connection(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="set_area_climate",
            payload={
                "area_id": area.id,
                "temperature_entity": "sensor.hallway_temp",
                "humidity_entity": "disabled",
            },
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        res_p1 = resolve_area_climate_telemetry(hass, area.id)
        assert res_p1["temperature_resolved_entity"] == "sensor.hallway_temp"
        assert res_p1["temperature_entity"] == "sensor.hallway_temp"
        assert res_p1["humidity_resolved_entity"] == ""
        assert res_p1["humidity_display"] == ""
        assert res_p1["humidity_entity"] == "disabled"

        # Backup export & import round-trips area_climate_config cleanly
        await call_ws(
            hass,
            conn,
            2,
            "latter/system/command",
            command="export_system_backup",
            payload={},
            studio_rev=STUDIO_REV,
        )
        exported_bundle = conn.results[-1][1]["bundle"]
        assert exported_bundle["global_config"]["area_climate_config"][area.id] == {
            "temperature_entity": "sensor.hallway_temp",
            "humidity_entity": "disabled",
        }
        get_global_config(hass)[CONF_AREA_CLIMATE_CONFIG] = {}
        await call_ws(
            hass,
            conn,
            3,
            "latter/system/command",
            command="import_system_backup",
            payload={"bundle": exported_bundle},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        assert get_global_config(hass)[CONF_AREA_CLIMATE_CONFIG][area.id] == {
            "temperature_entity": "sensor.hallway_temp",
            "humidity_entity": "disabled",
        }

        # Deleting the Area prunes its entry from CONF_AREA_CLIMATE_CONFIG
        ar.async_get(hass).async_delete(area.id)
        await hass.async_block_till_done()
        assert area.id not in get_global_config(hass).get(CONF_AREA_CLIMATE_CONFIG, {})
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave_a_tts_resolution_and_truncation_diagnostics(
    hass: Any, setup_latter_hub: Any, caplog: Any
) -> None:
    """Verify 4-tier TTS resolution, System tts_entity setting, and runtime truncation counters in Diagnostics."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    try:
        register_entity(hass, "tts.piper", platform="piper")
        hass.states.async_set("tts.unavailable_one", "unavailable")
        hass.states.async_set("tts.google_en", "idle", {"friendly_name": "Google TTS"})
        hass.states.async_set("tts.piper", "idle", {"friendly_name": "Piper"})

        # 1) Explicit argument always wins
        assert resolve_default_tts_entity(hass, "tts.google_en") == "tts.google_en"

        # 2) Fallback without config/pipeline picks first available tts.* (skipping unavailable)
        assert resolve_default_tts_entity(hass) == "tts.google_en"

        # 3) Preferred Assist pipeline tts_engine wins when CONF_TTS_ENTITY is unset (both entity_id and platform)
        hass.data["assist_pipeline"] = SimpleNamespace(
            pipeline_store=SimpleNamespace(
                async_get_preferred_item=lambda: "pipe_default",
                data={"pipe_default": SimpleNamespace(tts_engine="piper")},
            )
        )
        assert resolve_default_tts_entity(hass) == "tts.piper"

        # 4) Explicit System CONF_TTS_ENTITY saved via Studio overrides Assist pipeline
        conn = make_ws_connection(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="save_system_config",
            payload={"config": {CONF_TTS_ENTITY: "tts.google_en"}},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        assert resolve_default_tts_entity(hass) == "tts.google_en"
        await call_ws(hass, conn, 2, "latter/system/get_state", studio_rev=STUDIO_REV)
        catalog = conn.results[-1][1]["catalog"]
        assert any(t["id"] == "tts.piper" for t in catalog["tts_engines"])

        # 5) Runtime truncation telemetry emits deduplicated warning & surfaces in Diagnostics
        from custom_components.latter.protocol_codec import bind_proto_truncation_tracker
        from custom_components.latter.site_runtime import get_site_runtime

        site_tracker = get_site_runtime(hass).proto_truncations
        reset_proto_truncation_stats(tracker=site_tracker)
        with bind_proto_truncation_tracker(site_tracker), caplog.at_level(logging.WARNING):
            overflow_cams = [
                {
                    "entity_id": f"camera.cam_{i}",
                    "name": f"Cam {i}",
                    "area_id": "living_room",
                    "caps": 1,
                    "unlock_entity": "",
                }
                for i in range(CAMERAS_MAX_RECORDS + 3)
            ]
            packed = camera_records(overflow_cams)
            assert len(packed) == CAMERAS_MAX_RECORDS
            record_proto_truncation("cameras_catalog.summary", 2)
            max_ev = PROTOCOL_LIMITS["calendar_window_max_events"]
            pack_calendar_window_chunks(
                [
                    {
                        "uid": f"u{i}",
                        "start_ymd": "2026-12-28",
                        "end_ymd": "2026-12-28",
                        "summary": f"Ev {i}",
                    }
                    for i in range(max_ev + 4)
                ],
                "2026-12-28",
                "2027-01-11",
            )
        stats = get_proto_truncation_stats(tracker=site_tracker)
        assert stats["cameras_catalog.summary"] == 5
        assert stats["calendar_window.events"] == 4
        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert diag["proto_truncated_records"]["cameras_catalog.summary"] == 5
        assert diag["proto_truncated_records"]["calendar_window.events"] == 4
    finally:
        hass.data.pop("assist_pipeline", None)
        reset_proto_truncation_stats()
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave_b_photo_pagination_controls_gating_catalog_filter_and_rssi_deadband(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify browse_photo_library pagination, opt-in include_controls, catalog domain filtering, and 3 dBm RSSI deadband."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        uploaded = save_test_photo_bytes(
            hass, "sunset.jpg", make_jpeg_bytes(48, 48), name="Sunset Pier"
        )
        conn = make_ws_connection(hass)

        # 1) browse_photo_library pagination, filtering, search, exclude_dynamic, and explicit ids lookup
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="browse_photo_library",
            payload={"page": 1, "page_size": 2, "collection": "__all__"},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        p1 = conn.results[-1][1]
        assert len(p1["items"]) == 2
        assert p1["total"] >= 3
        assert p1["total_pages"] >= 2
        assert all("shape=square" in item["thumb_url"] for item in p1["items"])

        await call_ws(
            hass,
            conn,
            2,
            "latter/system/command",
            command="browse_photo_library",
            payload={"query": "Sunset Pier", "collection": "__uploads__", "exclude_dynamic": True},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        search_res = conn.results[-1][1]
        assert [item["id"] for item in search_res["items"]] == [uploaded["id"]]

        await call_ws(
            hass,
            conn,
            3,
            "latter/system/command",
            command="browse_photo_library",
            payload={"ids": [uploaded["id"]]},
            studio_rev=STUDIO_REV,
        )
        assert [item["id"] for item in conn.results[-1][1]["items"]] == [uploaded["id"]]

        # 2) Resource-scoped subscribe with "groups" includes device_groups + system_devices[*]["prefs"] and omits retired system_controls
        sub_conn = make_ws_connection(hass)
        await call_ws(
            hass,
            sub_conn,
            10,
            "latter/system/subscribe",
            resources=["system", f"device/{coord.subentry_id}", "groups"],
            studio_rev=STUDIO_REV,
        )
        evt = sub_conn.messages[0]["event"]
        assert "device_groups" in evt
        assert "system_controls" not in evt
        assert isinstance(evt["system_devices"][0]["prefs"], dict)

        # 3) Catalog-relevant registry event filter ignores unrelated domains (update/sun/zone)
        assert is_catalog_relevant_registry_event(
            "entity_registry_updated",
            {"entity_id": "update.core_update"},
            CATALOG_RELEVANT_DOMAINS,
        ) is False
        assert is_catalog_relevant_registry_event(
            "entity_registry_updated",
            {"entity_id": "tts.piper"},
            CATALOG_RELEVANT_DOMAINS,
        ) is True
        assert is_catalog_relevant_registry_event(
            "area_registry_updated",
            {"area_id": "living_room"},
            CATALOG_RELEVANT_DOMAINS,
        ) is True

        # 4) 3 dBm Wi-Fi RSSI deadband in ResourceChangeGate & live WS entity listener
        assert quantize_rssi_bucket(-61) == -60
        assert quantize_rssi_bucket(-60) == -60
        assert quantize_rssi_bucket(-65) == -66
        hgate = ResourceChangeGate()
        hgate.record_initial(
            {"system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -61}]},
        )
        same_bucket = {"system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -60}]}
        assert hgate.filter_unchanged(same_bucket) is False
        assert "system_devices" not in same_bucket
        cross_bucket = {"system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -65}]}
        assert hgate.filter_unchanged(cross_bucket) is True
        assert "system_devices" in cross_bucket

        # Live _wi_fi_signal state change within same 3 dBm bucket (-61 -> -60) does NOT wake subscriber!
        wifi_eid = f"sensor.{coord.device_slug}_wi_fi_signal"
        hass.states.async_set(wifi_eid, "-61", {"unit_of_measurement": "dBm"})
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        sub_conn.messages.clear()

        hass.states.async_set(wifi_eid, "-60", {"unit_of_measurement": "dBm"})
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        assert [m for m in sub_conn.messages if m["event"].get("type") == "state"] == []
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
