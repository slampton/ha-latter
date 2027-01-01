"""Tests for AreaStateIndex, Area icons & 4-tier climate, curated Area entities/actions, wrapped PIN RPC, and doorbell reflex."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.components.calendar import CalendarEntityFeature
from homeassistant.components.climate import ClimateEntityFeature
from homeassistant.components.lock.const import LockEntityFeature
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.core import Event, HomeAssistant, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter import (
    _async_prune_deleted_area_from_site_config,
    feeds as feeds_mod,
    remotes as remotes_mod,
)
from custom_components.latter.areas import actions as actions_mod
from custom_components.latter.areas.actions import async_execute_area_action
from custom_components.latter.areas.catalogs import (
    get_area_available_domains,
    get_area_entities,
    get_areas_summary,
)
from custom_components.latter.areas.curation import (
    COVER_CAP_POSITION,
    COVER_CAP_STOP,
    FAN_CAP_SPEED,
    LIGHT_CAP_BRIGHTNESS,
    LIGHT_CAP_COLOR,
    LIGHT_CAP_COLOR_TEMP,
    LIGHT_CAP_MODE_COLOR,
    compute_entity_caps,
    find_area_media_entities,
    get_entity_level,
    get_light_color_state,
)
from custom_components.latter.areas.registry import (
    _AREA_ARCHETYPE_PATTERNS,
    DEFAULT_UNMATCHED_AREA_ICON,
    infer_area_icon_from_name,
    match_area_by_name_or_id,
    resolve_area_climate_telemetry,
    resolve_area_icon,
)
from custom_components.latter.areas.sync import sync_esphome_device_area
from custom_components.latter.areas.telemetry import (
    get_available_home_categories,
    get_home_alarms_summary,
    get_home_hub_summary,
)
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_AREA_CLIMATE_CONFIG,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_PINNED_ENTITIES,
    CONF_BROADCAST_SPEAKERS,
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_DOCK_ITEMS,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator.hello_prefs import CoordinatorPrefs
from custom_components.latter.doorbell import (
    bind_coordinator_doorbell_listener,
    resolve_doorbell_ring_entities,
    resolve_doorbell_targets,
)
from custom_components.latter.feeds import (
    async_fetch_calendar_agenda,
    compute_moon_phase,
    read_sun_and_moon_fields,
)
from custom_components.latter.groups.device_groups import (
    get_device_groups,
    get_device_groups_readonly,
)
from custom_components.latter.groups.esphome_inspector import (
    get_esphome_device_entities,
)
from custom_components.latter.http.intercom_views import (
    LatterIntercomDoorbellTxView,
    LatterIntercomWsView,
)
from custom_components.latter.hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_global_config,
    get_system_config_rev,
    is_media_position_only_tick,
    is_own_area_write_event,
    reset_domain_runtime_caches,
)
from custom_components.latter.intercom import get_call_hub
from custom_components.latter.intercom.doorbell_bridge import (
    build_noise_reduction_filter,
)
from custom_components.latter.intercom.session import build_streaming_wav_header
from custom_components.latter.media import state_payload as state_payload_mod
from custom_components.latter.presence import (
    area_fusion as area_fusion_mod,
    ble_fabric as ble_fabric_mod,
)
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.protocol_policy import hash_security_pin, wrap_pin_code
from custom_components.latter.remotes import build_remote_live_payload
from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher
from custom_components.latter.site_runtime import get_site_runtime
from custom_components.latter.studio.domains.devices import _cmd_esphome_entity_action
from tests.helpers import (
    call_ws,
    ensure_area,
    get_service_calls,
    make_mock_request,
    make_subentry,
    make_ws_connection,
    mock_service,
    register_device,
    register_entity,
)
from tests.helpers.http_and_media import idle_doorbell_rx_loop


async def test_area_state_index_reactive_lookup_coalescing_and_rev_split(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify O(1) AreaStateIndex lookup, media_position filtering, back-to-back rebuild coalescing, and BLE rev split."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    idx = get_area_state_index(hass)
    domain_data = get_domain_data(hass)
    dev_reg = dr.async_get(hass)
    area_reg = ar.async_get(hass)

    lamp_dev = register_device(
        hass,
        config_entry_id="hue_entry",
        entry_domain="hue",
        identifiers={("hue", "lamp_1")},
        name="Floor Lamp",
        manufacturer="Latter",
        area_id="living_room",
    )
    register_entity(
        hass, "light.floor_lamp", platform="hue", config_entry_id="hue_entry", device_id=lamp_dev.id
    )
    hass.states.async_set(
        "light.floor_lamp", "on", {"brightness": 204, "friendly_name": "Living Room Floor Lamp"}
    )

    register_entity(hass, "media_player.living_speaker", platform="music_assistant", area_id="living_room")
    now_dt = dt_util.utcnow()
    hass.states.async_set(
        "media_player.living_speaker",
        "playing",
        {
            "media_title": "Track One",
            "media_position": 10.0,
            "media_position_updated_at": now_dt,
            "mass_player_type": "player",
        },
    )
    await hass.async_block_till_done()

    assert "light.floor_lamp" in [s.entity_id for s in idx.entities_in_area("living_room", ("light",))]
    assert idx.resolve_entity_area_id("light.floor_lamp") == "living_room"

    fired_events: list[str] = []
    unsub_lr = idx.register_area_listener("living_room", lambda eid="": fired_events.append(str(eid)))

    # Media position tick only -> MUST NOT trigger area invalidation listener
    old_mp = hass.states.get("media_player.living_speaker")
    hass.states.async_set(
        "media_player.living_speaker",
        "playing",
        {
            "media_title": "Track One",
            "media_position": 11.0,
            "media_position_updated_at": now_dt + timedelta(seconds=1),
            "mass_player_type": "player",
        },
    )
    await hass.async_block_till_done()
    assert is_media_position_only_tick(old_mp, hass.states.get("media_player.living_speaker")) is True
    assert fired_events == []

    # Actual track change -> MUST trigger area listener
    hass.states.async_set(
        "media_player.living_speaker",
        "playing",
        {
            "media_title": "Track Two",
            "media_position": 0.0,
            "media_position_updated_at": now_dt + timedelta(seconds=2),
            "mass_player_type": "player",
        },
    )
    await hass.async_block_till_done()
    assert len(fired_events) == 1

    # Move device dynamically from living_room -> kitchen
    dev_reg.async_update_device(lamp_dev.id, area_id="kitchen")
    await hass.async_block_till_done()
    assert idx.resolve_entity_area_id("light.floor_lamp") == "kitchen"
    assert "light.floor_lamp" in [s.entity_id for s in idx.entities_in_area("kitchen", ("light",))]
    assert "light.floor_lamp" not in [s.entity_id for s in idx.entities_in_area("living_room", ("light",))]

    # Dynamic new Area creation & deletion
    patio = ensure_area(hass, "Patio", area_id="patio")
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.latter_system_patio_occupancy") is not None
    area_reg.async_delete(patio.id)
    await hass.async_block_till_done()
    unsub_lr()

    # Back-to-back registry updates coalesce into a SINGLE rebuild + sync-read on-demand rebuild
    ensure_area(hass, "Den", area_id="den")
    ensure_area(hass, "Study", area_id="study")
    coal_dev = register_device(
        hass,
        config_entry_id="ce_coalesce",
        identifiers={("test", "coalesce_dev")},
        name="Coalesce Lamp",
        area_id="den",
    )
    register_entity(
        hass, "light.coalesce_lamp", platform="hue", config_entry_id="ce_coalesce", device_id=coal_dev.id
    )
    hass.states.async_set("light.coalesce_lamp", "on")
    await hass.async_block_till_done()

    domain_data.bound_esphome_ids_cache = {"cached_esp"}
    rev_before = idx.registry_rev
    with patch.object(idx, "rebuild", wraps=idx.rebuild) as rebuild_spy:
        dev_reg.async_update_device(coal_dev.id, area_id="study")
        dev_reg.async_update_device(coal_dev.id, area_id="den")
        assert domain_data.bound_esphome_ids_cache is None
        assert idx.registry_rev > rev_before
        await hass.async_block_till_done()
        assert rebuild_spy.call_count == 1

    with patch.object(idx, "rebuild", wraps=idx.rebuild) as sync_spy:
        dev_reg.async_update_device(coal_dev.id, area_id="study")
        assert "light.coalesce_lamp" in {s.entity_id for s in idx.entities_in_area("study")}
        assert sync_spy.call_count == 1
        await hass.async_block_till_done()
        assert sync_spy.call_count == 1

    # ble_distance_rev vs ble_occupancy_rev split, readonly groups, and single-pass fusion scan
    fabric = get_ble_fabric(hass)
    occ_0, dist_0, dirty_0 = (
        fabric.ble_occupancy_rev,
        fabric.ble_distance_rev,
        domain_data.studio_ble_dirty_rev,
    )
    fabric.notify_distance_listeners()
    assert fabric.ble_distance_rev == dist_0 + 1
    assert fabric.ble_occupancy_rev == occ_0 and domain_data.studio_ble_dirty_rev == dirty_0
    fabric.notify_occupancy_listeners()
    assert fabric.ble_occupancy_rev == occ_0 + 1

    ro_a, ro_b, cp_a = (
        get_device_groups_readonly(hass),
        get_device_groups_readonly(hass),
        get_device_groups(hass),
    )
    assert ro_a[0] is ro_b[0] and cp_a[0] is not ro_a[0]

    motion_ent = register_entity(
        hass, "binary_sensor.living_motion", area_id="living_room", original_device_class="motion"
    )
    hass.states.async_set(
        motion_ent.entity_id, "on", {"device_class": "motion", "friendly_name": "Living Motion"}
    )
    area_fusion_mod.invalidate_area_fusion_index(hass)
    area_count = len(area_reg.async_list_areas())
    with patch.object(
        area_fusion_mod, "discover_area_fusion_sensors", wraps=area_fusion_mod.discover_area_fusion_sensors
    ) as spy_fusion:
        summary = ble_fabric_mod.get_all_areas_presence_summary(hass)
    assert any(r["area_id"] == "living_room" for r in summary)
    assert spy_fusion.call_count == area_count

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calendar_feeds_doorbell_ring_reflex_and_rpc_reactive_lock(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify calendar/forecast builders, doorbell ring reflex & intercom views, reactive _rpc_area_action, and doorbell talk lock."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    assert compute_moon_phase(947182440.0) == "new_moon"
    sky = read_sun_and_moon_fields(hass)
    assert sky["sun_state"] == "above_horizon" and sky["moon_phase"] != ""

    hass.states.async_set("calendar.family", "off", {"friendly_name": "Family"})
    now_local = dt_util.now()
    tomorrow_str = (now_local + timedelta(days=2)).strftime("%Y-%m-%d")
    event_iso = (now_local + timedelta(hours=2)).isoformat()
    end_iso = (now_local + timedelta(hours=3)).isoformat()

    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {
            "calendar.family": {
                "events": [
                    {
                        "summary": "Design Review",
                        "start": event_iso,
                        "end": end_iso,
                        "location": "Downtown HQ",
                    },
                    {
                        "summary": "Design Review",
                        "start": event_iso,
                        "end": end_iso,
                        "location": "Downtown HQ",
                    },
                    {"summary": "Offsite Day", "start": tomorrow_str, "end": tomorrow_str},
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "weather",
        "get_forecasts",
        lambda _call: {
            "weather.home": {
                "forecast": [
                    {
                        "datetime": (now_local + timedelta(days=i)).isoformat(),
                        "condition": "sunny",
                        "temperature": 72 + i,
                        "templow": 55 + i,
                    }
                    for i in range(5)
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )

    records, slots = await async_fetch_calendar_agenda(hass, ["calendar.family"], days=14)
    assert len(records) == 2 and len(slots) == 2
    assert slots[0]["location"] == "Downtown HQ" and "map_url" not in slots[0]

    # Doorbell device with camera, speaker, lock, ring sensor, and motion sensor
    door_dev = register_device(
        hass,
        config_entry_id="protect_entry",
        entry_domain="unifiprotect",
        identifiers={("unifiprotect", "g4_doorbell")},
        name="Front Doorbell",
        manufacturer="Latter",
        area_id="living_room",
    )
    for eid, orig_name, st_val, extra_a in (
        ("camera.front_door_high", "Front Door High", "streaming", {}),
        ("media_player.front_door_speaker", "Speaker", "idle", {"volume_level": 0.9}),
        ("lock.front_door_deadbolt", "Deadbolt", "locked", {}),
        ("binary_sensor.front_door_doorbell", "Doorbell", "off", {}),
        ("binary_sensor.front_door_motion", "Motion", "off", {}),
    ):
        register_entity(
            hass,
            eid,
            platform="unifiprotect",
            config_entry_id="protect_entry",
            device_id=door_dev.id,
            original_name=orig_name,
        )
        hass.states.async_set(eid, st_val, {"friendly_name": orig_name, **extra_a})

    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.front_door_high"]
    bind_coordinator_doorbell_listener(coord)

    ring_map = resolve_doorbell_ring_entities(hass, ["camera.front_door_high"])
    assert "binary_sensor.front_door_doorbell" in ring_map
    assert "binary_sensor.front_door_motion" not in ring_map

    targets = resolve_doorbell_targets(hass, "camera.front_door_high")
    assert targets["door_speaker"] == "media_player.front_door_speaker"
    assert "lock_entity" not in targets and targets["tts_lead_in"] is True

    # Standalone camera MUST NOT substring-match an unrelated speaker on a different device_id
    patio_cam_dev = register_device(
        hass,
        config_entry_id="protect_entry",
        entry_domain="unifiprotect",
        identifiers={("unifiprotect", "patio_cam")},
        name="Patio Cam",
    )
    other_spk_dev = register_device(
        hass,
        config_entry_id="sonos_entry",
        entry_domain="sonos",
        identifiers={("sonos", "patio_spk")},
        name="Patio Cam Speaker",
    )
    register_entity(
        hass,
        "camera.patio_cam",
        platform="unifiprotect",
        config_entry_id="protect_entry",
        device_id=patio_cam_dev.id,
    )
    register_entity(
        hass,
        "media_player.patio_cam_speaker",
        platform="sonos",
        config_entry_id="sonos_entry",
        device_id=other_spk_dev.id,
    )
    hass.states.async_set("camera.patio_cam", "streaming")
    hass.states.async_set("media_player.patio_cam_speaker", "idle")
    assert resolve_doorbell_targets(hass, "camera.patio_cam")["door_speaker"] == ""

    assert "afftdn" not in build_noise_reduction_filter("off")
    assert "nf=-20" in build_noise_reduction_filter("light")
    assert "nf=-26" in build_noise_reduction_filter("strong")
    assert build_streaming_wav_header()[:4] == b"RIFF"

    prev_alert_id = coord.intercom.alert_id
    hass.states.async_set("binary_sensor.front_door_motion", "on")
    await hass.async_block_till_done()
    assert coord.intercom.alert_id == prev_alert_id

    hass.states.async_set("binary_sensor.front_door_doorbell", "on")
    await hass.async_block_till_done()
    assert coord.intercom.alert_id > prev_alert_id
    assert coord.intercom.alert_title == "Doorbell Ringing"
    assert "/api/latter/camera/" in coord.intercom.alert_camera_url

    ws_view = LatterIntercomWsView(hass)
    assert (await ws_view.get(make_mock_request("/api/latter/intercom/ws/unknown"), "unknown")).status == 404
    assert (
        await ws_view.get(
            make_mock_request(f"/api/latter/intercom/ws/{coord.device_slug}?call_id=ic_1&sig=bad"),
            coord.device_slug,
        )
    ).status == 403
    signed_ws_url = coord.transport.build_intercom_ws_url("ic_1")
    assert "call_id=ic_1" in signed_ws_url and "&sig=" in signed_ws_url
    assert (
        await ws_view.get(
            make_mock_request(signed_ws_url.replace("call_id=ic_1", "call_id=ic_2")),
            coord.device_slug,
        )
    ).status == 403
    assert (
        await LatterIntercomDoorbellTxView(hass).get(
            make_mock_request("/api/latter/intercom/tx/ic_1?sig=bad"), "ic_1"
        )
    ).status == 403

    # Fast entity state update wakes _rpc_area_action without sleeping 150ms; no-op plug completes cleanly
    register_entity(hass, "light.fast_lamp", platform="hue", area_id="living_room")
    hass.states.async_set("light.fast_lamp", "off", {"friendly_name": "Fast Lamp"})
    mock_service(hass, "light", "turn_on", lambda _call: hass.states.async_set("light.fast_lamp", "on"))
    dispatcher = LatterRpcDispatcher(hass)
    t0 = time.monotonic()
    await dispatcher._rpc_area_action(coord, {"entity_id": "light.fast_lamp", "action": "turn_on"})
    assert (time.monotonic() - t0) < 0.12 and hass.states.get("light.fast_lamp").state == "on"

    register_entity(hass, "switch.noop_plug", platform="matter", area_id="living_room")
    hass.states.async_set("switch.noop_plug", "off", {"friendly_name": "No-op Plug"})
    mock_service(hass, "switch", "turn_on", lambda _call: None)
    await dispatcher._rpc_area_action(coord, {"entity_id": "switch.noop_plug", "action": "turn_on"})
    assert any(c.domain == "switch" and c.service == "turn_on" for c in get_service_calls(hass))

    # Doorbell quick_reply acquires doorbell_talk_lock using shared `idle_doorbell_rx_loop`
    hass.states.async_set("tts.piper", "unknown", {})
    mock_service(hass, "tts", "speak", lambda _call: None)
    mock_service(hass, "media_player", "play_media", lambda _call: None)
    mock_service(hass, "media_player", "media_stop", lambda _call: None)
    call_hub = get_call_hub(hass)
    with (
        patch(
            "custom_components.latter.intercom.doorbell_bridge.DoorbellBridge._async_get_camera_stream_url",
            return_value="rtsp://10.0.0.10/front_w3",
        ),
        patch(
            "custom_components.latter.intercom.doorbell_bridge.async_resolve_ffmpeg_binary",
            return_value="/usr/bin/ffmpeg",
        ),
        patch(
            "custom_components.latter.intercom.doorbell_bridge.DoorbellBridge._async_rx_loop",
            new=idle_doorbell_rx_loop,
        ),
    ):
        info = await call_hub.async_start_doorbell_call(
            coord, camera_entity="camera.front_door_high", listen_only=True, aec_available=True
        )
        assert info["status"] == "active"
        view = call_hub.build_device_call_view(coord)
        assert view.state == "active" and view.duplex == "listen"

        res_reply = await call_hub.async_quick_reply(
            coord, camera_entity="camera.front_door_high", message="Hello"
        )
        assert res_reply["status"] == "ok"
        await call_hub.async_hangup_call(coord)
        assert call_hub.build_device_call_view(coord).state == "idle"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_area_icon_resolution_wire_packing_and_live_registry_update(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify explicit AreaEntry.icon, 24-archetype name inference, unassigned empty string, and Protocol v1 field 42."""
    assert resolve_area_icon(None) == ""
    assert resolve_area_icon(SimpleNamespace(id="custom", name="Kitchen", icon="  mdi:lamp  ")) == "mdi:lamp"
    assert resolve_area_icon(SimpleNamespace(id="custom", name="Kitchen", icon="   ")) == "mdi:countertop"

    expected_archetypes = {
        "Kitchen": "mdi:countertop",
        "Butler Pantry": "mdi:countertop",
        "Formal Dining": "mdi:silverware-fork-knife",
        "Living Area": "mdi:sofa",
        "Family Lounge": "mdi:sofa",
        "Cozy Den": "mdi:sofa",
        "Baby Nursery": "mdi:baby-carriage",
        "Kids Play": "mdi:teddy-bear",
        "Primary Suite": "mdi:bed-king",
        "Primary Bath": "mdi:shower",
        "Powder Lavatory": "mdi:shower",
        "Home Office": "mdi:desk",
        "HomeTheater": "mdi:television",
        "Arcade Game": "mdi:gamepad-variant",
        "Yoga Gym": "mdi:dumbbell",
        "Laundry Utility": "mdi:washing-machine",
        "Two-Car Garage": "mdi:garage",
        "Craft Workshop": "mdi:tools",
        "Walk-In Closet": "mdi:wardrobe",
        "Front Foyer": "mdi:door-open",
        "Upper Hallway": "mdi:transit-connection-horizontal",
        "Main Stairwell": "mdi:stairs",
        "Upper Attic": "mdi:home-roof",
        "Wine Cellar": "mdi:stairs-down",
        "Basement": "mdi:stairs-down",
        "Backyard Pool": "mdi:pool",
        "Front Porch": "mdi:balcony",
        "Sun Terrace": "mdi:balcony",
        "Herb Garden": "mdi:tree",
        "Music Studio": "mdi:speaker",
        "Zone Alpha": "mdi:map-marker",
        "": "mdi:map-marker",
    }
    assert DEFAULT_UNMATCHED_AREA_ICON == "mdi:map-marker"
    assert all(not icon.endswith("-outline") for _pat, icon in _AREA_ARCHETYPE_PATTERNS)
    for label, expected_icon in expected_archetypes.items():
        assert infer_area_icon_from_name(label) == expected_icon, label

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    area_reg = ar.async_get(hass)
    dev_reg = dr.async_get(hass)
    living = ensure_area(hass, "Living Area", area_id="living")
    assert living.icon is None

    await hass.config.async_set_time_zone("America/Los_Angeles")
    coord.presence.set_active_area("living")
    coord.domain_cache.invalidate("area_telemetry", "device_runtime_config", "device_media_urls")
    area_state, area_attrs = coord.domain_cache.get_area_telemetry_payload()
    _, rc_attrs = coord.domain_cache.get_device_runtime_config_payload()
    _, media_attrs = coord.domain_cache.get_device_media_urls_payload()
    assert area_state == "Living Area" and area_attrs["area_icon"] == "mdi:sofa"
    wire_d = json.loads(area_attrs["payload"])["d"]
    assert wire_d["area_icon"] == "mdi:sofa" and wire_d.get("area_ambient_light") is None
    rc_d = json.loads(rc_attrs["payload"])["d"]
    assert rc_d["local_tz_info"]["z"] == "America/Los_Angeles" and rc_d["local_tz_info"]["c"] == "Los Angeles"
    assert rc_d.get("world_clocks_summary", []) == []
    assert json.loads(media_attrs["payload"])["d"].get("screensaver_photo_url", "") == ""

    area_reg.async_update(living.id, icon="mdi:television-classic")
    await hass.async_block_till_done()
    area_state_updated, area_attrs_updated = coord.domain_cache.get_area_telemetry_payload()
    assert area_state_updated == "Living Area" and area_attrs_updated["area_icon"] == "mdi:television-classic"
    assert json.loads(area_attrs_updated["payload"])["d"]["area_icon"] == "mdi:television-classic"

    if coord.esphome_device_id:
        dev_reg.async_update_device(coord.esphome_device_id, area_id=None)
    hass.config_entries.async_update_subentry(
        entry, coord.live_subentry(), data={**coord.device_data, CONF_DEFAULT_AREA: ""}
    )
    await hass.async_block_till_done()
    coord.presence.clear_active_area()
    coord.domain_cache.clear("area_telemetry")
    unassigned_state, unassigned_attrs = coord.domain_cache.get_area_telemetry_payload()
    assert unassigned_state == "Unassigned" and unassigned_attrs["area_icon"] == ""
    assert json.loads(unassigned_attrs["payload"])["d"].get("area_icon", "") == ""

    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_area_sync_preserves_own_writes_after_return(hass: HomeAssistant, make_esphome_device: Any) -> None:
    """sync_esphome_device_area keeps TTL own_writes after return for nested EventBus listeners."""
    area = ar.async_get(hass).async_create("Workshop")
    dev, _mac = make_esphome_device(hass, slug="workshop_desk", name="Workshop Desk", mac="aa:bb:cc:dd:ee:01")
    assert sync_esphome_device_area(hass, dev.id, area.id, require_ble_proxy_area=False) is not None
    evt = Event(
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        {"action": "update", "device_id": dev.id, "changes": {"area_id": None}},
    )
    assert is_own_area_write_event(hass, evt)


@pytest.mark.asyncio
async def test_area_prune_global_save_and_inflight_task_cancellation(hass: HomeAssistant) -> None:
    """Area prune bumps system_config_rev; reset cancels in-flight async tasks."""
    dd = get_domain_data(hass)
    mock_store = SimpleNamespace(async_save=AsyncMock())
    dd.global_store = mock_store  # type: ignore[assignment]
    dd.global_config[CONF_AREA_FUSION_CONFIG] = {"deleted_area": {"enabled": True}}
    rev_before = get_system_config_rev(hass)

    await _async_prune_deleted_area_from_site_config(hass, "deleted_area")
    assert "deleted_area" not in dd.global_config[CONF_AREA_FUSION_CONFIG]
    assert get_system_config_rev(hass) == rev_before + 1
    mock_store.async_save.assert_awaited_once()

    t_wp = asyncio.create_task(asyncio.sleep(60))
    t_lyr = asyncio.create_task(asyncio.sleep(60))
    t_cal = asyncio.create_task(asyncio.sleep(60))
    site = get_site_runtime(hass)
    site.inflight_wallpaper_transcodes["k"] = t_wp
    site.inflight_lyrics["k"] = t_lyr
    dd.inflight_calendar_windows[("cal", "2026-01-01", "2026-01-02")] = t_cal

    reset_domain_runtime_caches(hass)
    await asyncio.sleep(0)
    assert t_wp.cancelled() and t_lyr.cancelled() and t_cal.cancelled()
    assert not dd.inflight_calendar_windows


async def test_area_climate_priority_ws_backup_and_pruning(hass: Any, setup_latter_hub: Any) -> None:
    """Verify 4-tier Area climate priority, set_area_climate WS, backup round-trip, and Area delete prune."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    try:
        area = ensure_area(hass, "Office", area_id="office")
        hall = ensure_area(hass, "Hallway", area_id="hallway")

        register_entity(hass, "climate.office_hvac", area_id=area.id)
        hass.states.async_set(
            "climate.office_hvac", "heat", {"current_temperature": 68, "current_humidity": 42}
        )
        res_p4 = resolve_area_climate_telemetry(hass, area.id)
        assert (res_p4["temperature_display"], res_p4["temperature_resolved_entity"]) == (
            "68.0°",
            "climate.office_hvac",
        )
        assert (res_p4["humidity_display"], res_p4["humidity_resolved_entity"]) == (
            "42.0%",
            "climate.office_hvac",
        )

        for eid, name, val, dc, unit in (
            ("sensor.aa_office_cpu_temp", "Office CPU Temperature", "132", "temperature", "°F"),
            ("sensor.ab_office_fridge_temp", "Office Fridge Temperature", "37", "temperature", "°F"),
            ("sensor.zz_office_ambient_temp", "Office Temperature", "71", "temperature", "°F"),
            ("sensor.aa_office_outdoor_humidity", "Office Outdoor Humidity", "88", "humidity", "%"),
            ("sensor.zz_office_humidity", "Office Humidity", "48", "humidity", "%"),
            ("sensor.office_ha_native_temp", "Wall Thermostat", "73", "temperature", "°F"),
            ("sensor.office_ha_native_hum", "Wall Hygrometer", "51", "humidity", "%"),
        ):
            if "ha_native" not in eid:
                register_entity(hass, eid, area_id=area.id)
                hass.states.async_set(
                    eid, val, {"friendly_name": name, "device_class": dc, "unit_of_measurement": unit}
                )
        res_p3 = resolve_area_climate_telemetry(hass, area.id)
        assert (res_p3["temperature_resolved_entity"], res_p3["temperature_display"]) == (
            "sensor.zz_office_ambient_temp",
            "71°F",
        )
        assert (res_p3["humidity_resolved_entity"], res_p3["humidity_display"]) == (
            "sensor.zz_office_humidity",
            "48%",
        )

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
        assert (
            res_p2["temperature_resolved_entity"]
            == res_p2["temperature_ha_default"]
            == "sensor.office_ha_native_temp"
        )
        assert (
            res_p2["humidity_resolved_entity"]
            == res_p2["humidity_ha_default"]
            == "sensor.office_ha_native_hum"
        )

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
        assert res_p1["temperature_resolved_entity"] == res_p1["temperature_entity"] == "sensor.hallway_temp"
        assert (
            res_p1["humidity_resolved_entity"],
            res_p1["humidity_display"],
            res_p1["humidity_entity"],
        ) == ("", "", "disabled")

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
        expected_clim_cfg = {"temperature_entity": "sensor.hallway_temp", "humidity_entity": "disabled"}
        assert exported_bundle["global_config"]["area_climate_config"][area.id] == expected_clim_cfg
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
        assert get_global_config(hass)[CONF_AREA_CLIMATE_CONFIG][area.id] == expected_clim_cfg

        ar.async_get(hass).async_delete(area.id)
        await hass.async_block_till_done()
        assert area.id not in get_global_config(hass).get(CONF_AREA_CLIMATE_CONFIG, {})
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_context_builder_curated_entities_and_area_actions(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise Area Context Protocol v1 building, curated filtering, whole-home summary, and all action verbs."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    for eid, platform, st_val, attrs in (
        ("light.lr_ceiling", "hue", "on", {"brightness": 128, "friendly_name": "Living Room Ceiling"}),
        ("cover.lr_shades", "lutron", "open", {"current_position": 80, "device_class": "shade"}),
        ("fan.lr_fan", "bond", "on", {"percentage": 50, "friendly_name": "Ceiling Fan"}),
        ("switch.lr_outlet", "matter", "off", {"friendly_name": "Lamp Outlet"}),
        ("scene.movie_time", "homeassistant", "scening", {"friendly_name": "Movie Time"}),
        ("script.goodnight", "script", "off", {"friendly_name": "Goodnight"}),
        (
            "climate.lr_hvac",
            "ecobee",
            "heat",
            {"temperature": 70, "current_temperature": 68.5, "current_humidity": 44},
        ),
        (
            "sensor.lr_temp",
            "esphome_env",
            "71.4",
            {"device_class": "temperature", "unit_of_measurement": "°F"},
        ),
        ("sensor.lr_hum", "esphome_env", "46", {"device_class": "humidity", "unit_of_measurement": "%"}),
        (
            "media_player.lr_ma",
            "music_assistant",
            "playing",
            {"volume_level": 0.4, "mass_player_type": "player", "friendly_name": "LR Speaker"},
        ),
        ("remote.lr_tv", "androidtv_remote", "on", {"friendly_name": "Living TV"}),
    ):
        register_entity(hass, eid, platform=platform, area_id="living_room")
        hass.states.async_set(eid, st_val, attrs)

    for eid, st_val, attrs in (
        (
            "alarm_control_panel.home_alarm",
            "disarmed",
            {"friendly_name": "Home Alarm", "code_arm_required": False},
        ),
        ("lock.front_door", "locked", {"friendly_name": "Front Door", "supported_features": 0}),
        (
            "lock.side_latch",
            "locked",
            {"friendly_name": "Side Latch", "supported_features": LockEntityFeature.OPEN},
        ),
        ("cover.main_garage", "closed", {"device_class": "garage", "friendly_name": "Main Garage"}),
        ("vacuum.roborock", "docked", {"friendly_name": "Roborock"}),
        ("button.reboot_router", "unknown", {}),
        ("select.theme_mode", "dark", {"options": ["dark", "light"]}),
        ("number.amp_gain", "50", {"min": 0, "max": 100}),
        ("update.node_fw", "on", {}),
    ):
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    assert match_area_by_name_or_id(hass, "Living Room") == "living_room"
    assert match_area_by_name_or_id(hass, "living-room") == "living_room"
    assert match_area_by_name_or_id(hass, "away") is None

    ensure_area(hass, "Garden", area_id="garden")
    assert match_area_by_name_or_id(hass, "Garden") == "garden"
    assert match_area_by_name_or_id(hass, "den") is None

    areas_summary = get_areas_summary(hass, active_area_id="living_room", local_speaker=coord.local_speaker)
    assert areas_summary and areas_summary[0]["id"] == "living_room"
    assert " on" not in areas_summary[0]["subtitle"] and areas_summary[0]["icon"].startswith("mdi:")

    all_lr = get_area_entities(hass, "living_room", "all", coord.local_speaker)
    lr_ids = {item["id"] for item in all_lr}
    assert lr_ids.isdisjoint(
        {
            f"light.{coord.device_slug}_screen",
            f"switch.{coord.device_slug}_screensaver",
            f"switch.{coord.device_slug}_do_not_disturb",
        }
    )
    assert (
        get_area_available_domains(hass, "living_room", coord.local_speaker, all_lr)
        == "scene,light,cover,fan,switch,climate,media"
    )
    assert (
        get_area_available_domains(
            hass, "living_room", coord.local_speaker, all_lr, area_categories="media,light,pinned"
        )
        == "media,light"
    )
    assert (
        get_area_available_domains(
            hass, "living_room", coord.local_speaker, all_lr, area_categories="fan,scene"
        )
        == "fan,scene"
    )
    assert (
        get_area_available_domains(
            hass, "living_room", coord.local_speaker, [], area_categories="pinned,light"
        )
        == ""
    )

    global_cfg = get_global_config(hass)
    global_cfg["area_pinned_entities"] = {
        "living_room": ["fan.lr_fan", "switch.lr_outlet", "light.lr_ceiling", "light.nonexistent"]
    }
    try:
        assert (
            get_area_available_domains(hass, "living_room", coord.local_speaker, all_lr)
            == "pinned,scene,light,cover,fan,switch,climate,media"
        )
        assert [it["id"] for it in get_area_entities(hass, "living_room", "pinned", coord.local_speaker)] == [
            "fan.lr_fan",
            "switch.lr_outlet",
            "light.lr_ceiling",
        ]
    finally:
        global_cfg.pop("area_pinned_entities", None)

    for dom_filter, expected_len in (
        ("lights", 1),
        ("covers", 1),
        ("fans", 1),
        ("switches", 1),
        ("scenes", 1),
        ("light,fan", 2),
    ):
        assert len(get_area_entities(hass, "living_room", dom_filter, coord.local_speaker)) == expected_len

    assert find_area_media_entities(hass, "living_room", coord.local_speaker) == {
        "speaker": "media_player.lr_ma",
        "remote": "remote.lr_tv",
    }
    assert get_home_alarms_summary(hass) == [] and get_home_hub_summary(hass)["thermostats"] == []

    global_cfg.update(
        {
            CONF_ALARM_ENTITIES: ["alarm_control_panel.home_alarm"],
            CONF_THERMOSTAT_ENTITIES: ["climate.lr_hvac"],
            CONF_LOCK_ENTITIES: ["lock.front_door"],
            CONF_GARAGE_ENTITIES: ["cover.main_garage"],
            CONF_VACUUM_ENTITIES: ["vacuum.roborock"],
        }
    )
    wh = get_home_hub_summary(
        hass,
        thermostat_entities=["climate.lr_hvac"],
        lock_entities=["lock.front_door"],
        garage_entities=["cover.main_garage"],
        vacuum_entities=["vacuum.roborock"],
    )
    assert wh["thermostats"][0]["entity_id"] == "climate.lr_hvac"
    assert wh["locks"][0]["entity_id"] == "lock.front_door"
    assert wh["garages"][0]["entity_id"] == "cover.main_garage"
    assert wh["vacuums"][0]["entity_id"] == "vacuum.roborock"
    alarms_sum = get_home_alarms_summary(hass, ["alarm_control_panel.home_alarm"])
    assert get_available_home_categories(alarms_sum, wh) == "alarm,thermostat,entry,vacuum"
    assert get_available_home_categories(alarms_sum, wh, home_categories="vacuum,entry") == "vacuum,entry"
    assert (
        get_available_home_categories(
            [],
            {"thermostats": [], "locks": [{"entity_id": "lock.front_door"}], "garages": [], "vacuums": []},
            home_categories="alarm,thermostat,entry,vacuum",
        )
        == "entry"
    )

    esp_grouped = get_esphome_device_entities(hass, coord.esphome_device_id, coord.device_slug)
    assert (
        esp_grouped["device"]["node_name"] == coord.device_slug and "device_id" not in esp_grouped["device"]
    )

    rem_empty_state, rem_empty_attrs = build_remote_live_payload(coord)
    assert rem_empty_state is None and "payload" in rem_empty_attrs
    global_cfg["remotes_list"] = ["remote.lr_tv"]
    coord.domain_cache.invalidate("remote_catalog", "remote_live")
    rem_state, rem_attrs = build_remote_live_payload(coord)
    assert rem_state == "Living TV" and "payload" in rem_attrs

    area_state, area_attrs = coord.domain_cache.get_area_telemetry_payload()
    assert area_state == "Living Room" and json.loads(area_attrs["payload"])["v"] == 1

    for svc_dom, svcs in {
        "light": ("turn_on", "turn_off", "toggle"),
        "cover": ("open_cover", "close_cover", "set_cover_position"),
        "fan": ("turn_on", "turn_off", "set_percentage"),
        "climate": ("set_hvac_mode", "set_temperature"),
        "scene": ("turn_on",),
        "script": ("turn_on",),
        "vacuum": ("start", "pause", "return_to_base"),
        "lock": ("lock", "unlock", "open"),
        "alarm_control_panel": ("alarm_arm_home", "alarm_disarm"),
        "button": ("press",),
        "select": ("select_option",),
        "number": ("set_value",),
        "update": ("install",),
        "media_player": ("volume_set", "volume_up", "volume_down", "media_play_pause"),
    }.items():
        for s_name in svcs:
            mock_service(hass, svc_dom, s_name)

    calls = get_service_calls(hass)
    calls.clear()
    for eid, act, kw in (
        ("light.lr_ceiling", "set_level", {"level": 80}),
        ("light.lr_ceiling", "set_level", {"level": 0}),
        ("light.lr_ceiling", "set_color", {"level": 60, "code": "#3388FF"}),
        ("light.lr_ceiling", "set_kelvin", {"level": 3200}),
        ("light.lr_ceiling", "step_up", {}),
        ("cover.lr_shades", "toggle", {}),
        ("cover.lr_shades", "set_level", {"level": 45}),
        ("fan.lr_fan", "set_level", {"level": 75}),
        ("fan.lr_fan", "set_level", {"level": 0}),
        ("climate.lr_hvac", "cool", {}),
        ("climate.lr_hvac", "step_up", {}),
        ("scene.movie_time", "turn_on", {}),
        ("script.goodnight", "turn_on", {}),
        ("vacuum.roborock", "dock", {}),
        ("button.reboot_router", "toggle", {}),
        ("select.theme_mode", "select", {"option": "light"}),
        ("number.amp_gain", "set_level", {"level": 65}),
        ("update.node_fw", "install", {}),
        ("media_player.lr_ma", "step_up", {}),
        ("lock.front_door", "unlock", {}),
        ("lock.side_latch", "open", {}),
        ("alarm_control_panel.home_alarm", "arm_home", {"code": "1234"}),
    ):
        await async_execute_area_action(hass, eid, act, **kw)

    for bad_eid, bad_act, expected_key in (
        ("lock.front_door", "toggle", "explicit_action_required"),
        ("lock.front_door", "open", "not_supported"),
        ("alarm_control_panel.home_alarm", "toggle", "explicit_action_required"),
    ):
        with pytest.raises(ServiceValidationError) as exc_err:
            await async_execute_area_action(hass, bad_eid, bad_act)
        assert exc_err.value.translation_key == expected_key

    called_pairs = {(c.domain, c.service) for c in calls}
    assert {
        ("light", "turn_on"),
        ("cover", "close_cover"),
        ("cover", "set_cover_position"),
        ("fan", "set_percentage"),
        ("climate", "set_hvac_mode"),
        ("climate", "set_temperature"),
        ("vacuum", "return_to_base"),
        ("media_player", "volume_up"),
        ("lock", "open"),
        ("alarm_control_panel", "alarm_arm_home"),
    } <= called_pairs

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_home_hub_strict_shared_entities_no_auto_discovery(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify unassigned Shared Entities never auto-discover HA entities or show Home Hub tabs."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, extra_device_data={CONF_DEFAULT_SPEAKER: ""})

    for eid, st_val, attrs in (
        (
            "alarm_control_panel.unassigned_alarm",
            "armed_home",
            {"friendly_name": "Unassigned Alarm", "code_format": "number", "supported_features": 3},
        ),
        (
            "climate.unassigned_hvac",
            "heat",
            {"friendly_name": "Unassigned HVAC", "temperature": 71, "hvac_modes": ["off", "heat"]},
        ),
        ("lock.unassigned_lock", "locked", {"friendly_name": "Unassigned Lock"}),
        (
            "cover.unassigned_garage",
            "closed",
            {"device_class": "garage", "friendly_name": "Unassigned Garage"},
        ),
        ("vacuum.unassigned_vac", "docked", {"friendly_name": "Unassigned Vacuum"}),
        ("camera.unassigned_cam", "idle", {"friendly_name": "Unassigned Camera"}),
        ("tts.piper", "unknown", {"friendly_name": "Piper TTS"}),
        ("media_player.living_room_tv", "idle", {"device_class": "tv", "friendly_name": "Living Room TV"}),
    ):
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    assert get_home_alarms_summary(hass, None) == [] and get_home_alarms_summary(hass) == []
    hub_empty = get_home_hub_summary(hass)
    for k in ("thermostats", "locks", "garages", "vacuums"):
        assert hub_empty[k] == [] and list(hub_empty[f"{k}_meta"]) == []
    assert get_available_home_categories([], hub_empty, coordinator=coord, hass=hass) == ""

    coord.domain_cache.invalidate("device_runtime_config", "home_hub_catalog", "home_hub_live")
    _, empty_attrs = coord.domain_cache.get_home_hub_catalog_payload()
    _, rc_empty_attrs = coord.domain_cache.get_device_runtime_config_payload()
    assert rc_empty_attrs["home_categories"] == ""
    assert all(empty_attrs[k] == [] for k in ("alarms", "thermostats", "locks", "garages", "vacuums"))

    dispatched: list[tuple[str, str, dict[str, Any]]] = []
    mock_service(
        hass,
        "vacuum",
        "return_to_base",
        lambda call: dispatched.append(("vacuum", "return_to_base", dict(call.data))),
    )
    await async_execute_area_action(hass, "", "disarm")
    assert dispatched == []

    global_cfg = get_global_config(hass)
    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.unassigned_alarm"]
    coord.domain_cache.invalidate("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"] == "alarm"

    global_cfg[CONF_CAMERA_ENTITIES] = ["camera.unassigned_cam"]
    coord.domain_cache.invalidate("device_runtime_config", "home_hub_catalog", "cameras_catalog")
    cam_attrs = coord.domain_cache.get_cameras_catalog_payload()[1]
    assert "/api/latter/camera_stream/" in cam_attrs["camera_stream_url"]
    assert cam_attrs["cameras_summary"][0]["id"] == "camera.unassigned_cam"

    for key_to_add, key_to_pop, expected_cats in (
        (CONF_THERMOSTAT_ENTITIES, None, "alarm,thermostat"),
        (CONF_LOCK_ENTITIES, None, "alarm,thermostat,entry"),
        (CONF_GARAGE_ENTITIES, CONF_LOCK_ENTITIES, "alarm,thermostat,entry"),
        (CONF_VACUUM_ENTITIES, None, "alarm,thermostat,entry,vacuum"),
        (CONF_BROADCAST_SPEAKERS, None, "alarm,intercom,thermostat,entry,vacuum"),
    ):
        if key_to_pop:
            global_cfg.pop(key_to_pop, None)
        val_map = {
            CONF_THERMOSTAT_ENTITIES: ["climate.unassigned_hvac"],
            CONF_LOCK_ENTITIES: ["lock.unassigned_lock"],
            CONF_GARAGE_ENTITIES: ["cover.unassigned_garage"],
            CONF_VACUUM_ENTITIES: ["vacuum.unassigned_vac"],
            CONF_BROADCAST_SPEAKERS: ["media_player.living_room_tv"],
        }
        global_cfg[key_to_add] = val_map[key_to_add]
        coord.domain_cache.invalidate("device_runtime_config", "home_hub_catalog", "home_hub_live")
        assert coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"] == expected_cats

    await async_execute_area_action(hass, "vacuum.unassigned_vac", "dock")
    assert dispatched == [("vacuum", "return_to_base", {"entity_id": "vacuum.unassigned_vac"})]

    global_cfg.pop(CONF_BROADCAST_SPEAKERS)
    coord.domain_cache.invalidate("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,thermostat,entry,vacuum"
    )

    esp_dev_2, mac_2 = make_esphome_device(
        hass,
        slug="kitchen_panel",
        mac="aa:bb:cc:dd:ee:09",
        name="Kitchen Panel",
        area_id="kitchen",
        stationary=1,
    )
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            {CONF_ESPHOME_DEVICE_ID: esp_dev_2.id, "mac": mac_2, CONF_DEVICE_SLUG: "kitchen_panel"},
            subentry_type=SUBENTRY_DEVICE,
            title="Kitchen Panel",
            unique_id=mac_2,
            subentry_id="sub_kitchen",
        ),
    )
    await hass.async_block_till_done()
    coord = entry.runtime_data.coordinators["sub_pocket"]
    coord.domain_cache.invalidate("device_runtime_config", "home_hub_catalog", "home_hub_live")
    assert (
        coord.domain_cache.get_device_runtime_config_payload()[1]["home_categories"]
        == "alarm,intercom,thermostat,entry,vacuum"
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wrapped_pin_enforced_on_area_and_shortcut_rpc(hass: Any, setup_latter_hub: Any) -> None:
    """Verify `area_action` and `shortcut_action` enforce `wrap_pin_code` envelopes and anti-replay nonces."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    register_entity(hass, "lock.front_door", platform="zwave_js", area_id="living_room")
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})

    unlocked_calls: list[dict[str, Any]] = []
    mock_service(hass, "lock", "unlock", lambda call: unlocked_calls.append(dict(call.data)))

    coord.prefs.update_device_config(
        {
            **coord.device_data,
            CONF_SECURITY_PIN_POLICY: "require_pin",
            CONF_SECURITY_PIN_HASH: hash_security_pin("2468"),
            CONF_DOCK_ITEMS: [
                {"kind": "entity", "target": "lock.front_door", "action": "unlock", "label": "Unlock"},
            ],
        }
    )
    await hass.async_block_till_done()
    assert coord.transport.refresh_pin_session_key() is True

    with pytest.raises(ServiceValidationError) as exc_plain:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord, "area_action", {"entity_id": "lock.front_door", "action": "unlock", "code": "2468"}
        )
    assert exc_plain.value.translation_key == "security_pin_invalid" and unlocked_calls == []

    wrapped_area = wrap_pin_code(
        coord.transport.pin_key_id, coord.transport.pin_key_bytes, 1, "lock.front_door", "unlock", "2468"
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, "area_action", {"entity_id": "lock.front_door", "action": "unlock", "code": wrapped_area}
    )
    assert len(unlocked_calls) == 1

    with pytest.raises(ServiceValidationError) as exc_replay:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord, "area_action", {"entity_id": "lock.front_door", "action": "unlock", "code": wrapped_area}
        )
    assert exc_replay.value.translation_key == "security_pin_invalid" and len(unlocked_calls) == 1

    wrapped_sc = wrap_pin_code(
        coord.transport.pin_key_id, coord.transport.pin_key_bytes, 2, "lock.front_door", "unlock", "2468"
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, "shortcut_action", {"entity_id": "lock.front_door", "action": "unlock", "code": wrapped_sc}
    )
    assert len(unlocked_calls) == 2

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_light_color_kelvin_export_clamping_and_natural_sort_order(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Area light #RRGGBB + kelvin export, capability tiers, set_kelvin clamping, and D-113 natural sort stability."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    for eid, plat, st_val, attrs in (
        (
            "light.rgb_bulb",
            "hue",
            "on",
            {
                "friendly_name": "RGB Bulb",
                "brightness": 191,
                "rgb_color": (51, 136, 255),
                "color_temp_kelvin": 2700,
                "min_color_temp_kelvin": 2200,
                "max_color_temp_kelvin": 5000,
            },
        ),
        ("light.hs_bulb", "hue", "on", {"friendly_name": "HS Bulb", "hs_color": (120.0, 100.0)}),
        ("light.xy_bulb", "hue", "on", {"friendly_name": "XY Bulb", "xy_color": (0.68, 0.31)}),
        ("light.ct_bulb", "hue", "on", {"friendly_name": "CT Bulb", "color_temp_kelvin": 3000}),
        (
            "light.off_bulb",
            "hue",
            "off",
            {"friendly_name": "Off Bulb", "rgb_color": (255, 0, 0), "color_temp_kelvin": 4000},
        ),
        (
            "light.relay_only",
            "tplink",
            "on",
            {"friendly_name": "Relay Only", "supported_color_modes": ["onoff"]},
        ),
        (
            "light.hue_white_mode",
            "hue",
            "on",
            {
                "friendly_name": "Hue White Mode",
                "supported_color_modes": ["color_temp", "xy"],
                "color_mode": "color_temp",
                "color_temp_kelvin": 3200,
                "rgb_color": (255, 220, 180),
                "min_color_temp_kelvin": 5000,
                "max_color_temp_kelvin": 2000,
            },
        ),
        ("cover.simple_blind", "somfy", "open", {"friendly_name": "Simple Blind", "supported_features": 3}),
        (
            "cover.pos_blind",
            "somfy",
            "open",
            {"friendly_name": "Pos Blind", "supported_features": 15, "current_position": 40},
        ),
        ("fan.relay_fan", "tplink", "on", {"friendly_name": "Relay Fan", "supported_features": 0}),
        (
            "fan.speed_fan",
            "tplink",
            "on",
            {"friendly_name": "Speed Fan", "supported_features": 1, "percentage": 50},
        ),
    ):
        register_entity(hass, eid, platform=plat, area_id="office")
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    by_id = {item["id"]: item for item in get_area_entities(hass, "office", "light", coord.local_speaker)}
    assert (by_id["light.rgb_bulb"]["color_hex"], by_id["light.rgb_bulb"]["kelvin"]) == ("#3388FF", 2700)
    assert (by_id["light.rgb_bulb"]["min_kelvin"], by_id["light.rgb_bulb"]["max_kelvin"]) == (2200, 5000)
    assert by_id["light.rgb_bulb"]["caps"] == (
        LIGHT_CAP_BRIGHTNESS | LIGHT_CAP_COLOR_TEMP | LIGHT_CAP_COLOR | LIGHT_CAP_MODE_COLOR
    )
    assert by_id["light.hs_bulb"]["color_hex"] == "#00FF00" and "kelvin" not in by_id["light.hs_bulb"]
    assert by_id["light.xy_bulb"]["color_hex"].startswith("#")
    assert "color_hex" not in by_id["light.ct_bulb"] and by_id["light.ct_bulb"]["kelvin"] == 3000
    assert by_id["light.ct_bulb"]["caps"] == (LIGHT_CAP_BRIGHTNESS | LIGHT_CAP_COLOR_TEMP)
    assert "color_hex" not in by_id["light.off_bulb"] and "kelvin" not in by_id["light.off_bulb"]
    assert get_light_color_state(hass.states.get("light.off_bulb")) == ("", None)

    assert compute_entity_caps(hass.states.get("light.relay_only")) == (0, 0, 0)
    assert get_entity_level(hass.states.get("light.relay_only")) == -1
    assert compute_entity_caps(hass.states.get("light.hue_white_mode")) == (
        LIGHT_CAP_BRIGHTNESS | LIGHT_CAP_COLOR_TEMP | LIGHT_CAP_COLOR,
        2000,
        6500,
    )
    assert get_light_color_state(hass.states.get("light.hue_white_mode")) == ("", 3200)
    assert compute_entity_caps(hass.states.get("cover.simple_blind")) == (0, 0, 0)
    assert get_entity_level(hass.states.get("cover.simple_blind")) == -1
    assert compute_entity_caps(hass.states.get("cover.pos_blind")) == (
        COVER_CAP_POSITION | COVER_CAP_STOP,
        0,
        0,
    )
    assert get_entity_level(hass.states.get("cover.pos_blind")) == 40
    assert compute_entity_caps(hass.states.get("fan.relay_fan")) == (0, 0, 0)
    assert get_entity_level(hass.states.get("fan.relay_fan")) == -1
    assert compute_entity_caps(hass.states.get("fan.speed_fan")) == (FAN_CAP_SPEED, 0, 0)
    assert get_entity_level(hass.states.get("fan.speed_fan")) == 50

    light_calls: list[dict[str, Any]] = []
    mock_service(hass, "light", "turn_on", lambda call: light_calls.append(dict(call.data)))
    await async_execute_area_action(hass, "light.rgb_bulb", "set_kelvin", level=2000)
    await async_execute_area_action(hass, "light.rgb_bulb", "set_kelvin", level=6200)
    await async_execute_area_action(hass, "light.ct_bulb", "set_kelvin", level=1500)
    assert [c["color_temp_kelvin"] for c in light_calls] == [2200, 5000, 2000]

    ensure_area(hass, "Den", area_id="den")
    for eid, st_val, attrs in (
        ("light.den_wall_2", "on", {"friendly_name": "Den Wall 2", "brightness": 180}),
        ("light.den_wall_1", "off", {"friendly_name": "Den Wall 1"}),
        ("light.den_lamp_10", "off", {"friendly_name": "Den Lamp 10"}),
        ("light.den_lamp_2", "on", {"friendly_name": "Den Lamp 2", "brightness": 255}),
        ("light.den_lamp_1", "on", {"friendly_name": "Den Lamp 1", "brightness": 120}),
        ("switch.den_b", "on", {"friendly_name": "Den Media Amp"}),
        ("switch.den_a", "off", {"friendly_name": "Den Desk Charger"}),
    ):
        register_entity(hass, eid, platform="tplink", area_id="den")
        hass.states.async_set(eid, st_val, attrs)
    await hass.async_block_till_done()

    expected_lights = [
        "light.den_lamp_1",
        "light.den_lamp_2",
        "light.den_lamp_10",
        "light.den_wall_1",
        "light.den_wall_2",
    ]
    assert [
        it["id"] for it in get_area_entities(hass, "den", "light", coord.local_speaker)
    ] == expected_lights
    assert [it["id"] for it in get_area_entities(hass, "den", "switch", coord.local_speaker)] == [
        "switch.den_a",
        "switch.den_b",
    ]

    hass.states.async_set("light.den_wall_1", "on", {"friendly_name": "Den Wall 1", "brightness": 255})
    hass.states.async_set("light.den_lamp_1", "off", {"friendly_name": "Den Lamp 1"})
    hass.states.async_set("switch.den_a", "on", {"friendly_name": "Den Desk Charger"})
    hass.states.async_set("switch.den_b", "off", {"friendly_name": "Den Media Amp"})
    await hass.async_block_till_done()
    assert [
        it["id"] for it in get_area_entities(hass, "den", "light", coord.local_speaker)
    ] == expected_lights
    assert [it["id"] for it in get_area_entities(hass, "den", "switch", coord.local_speaker)] == [
        "switch.den_a",
        "switch.den_b",
    ]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_action_dispatch_water_heater_humidifier_number_and_studio_verbs(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify water_heater/humidifier/number actions, Studio float levels, set_value, option guards, and security."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        calls: list[tuple[str, str, dict[str, Any]]] = []
        for dom, svcs in (
            ("water_heater", ("turn_on", "turn_off", "set_temperature")),
            ("humidifier", ("set_humidity",)),
            ("number", ("set_value",)),
            ("input_number", ("set_value",)),
            ("light", ("turn_on", "turn_off")),
            ("fan", ("set_percentage", "turn_off")),
            ("cover", ("set_cover_position",)),
            ("select", ("select_option",)),
            ("media_player", ("volume_set",)),
        ):
            for svc in svcs:
                mock_service(hass, dom, svc, lambda call, d=dom, s=svc: calls.append((d, s, dict(call.data))))

        hass.states.async_set(
            "water_heater.main", "electric", {"temperature": 50.0, "min_temp": 40.0, "max_temp": 60.0}
        )
        await async_execute_area_action(hass, "water_heater.main", "toggle", blocking=True)
        assert calls[-1] == ("water_heater", "turn_off", {"entity_id": "water_heater.main"})

        hass.states.async_set(
            "water_heater.main", "off", {"temperature": 50.0, "min_temp": 40.0, "max_temp": 60.0}
        )
        await async_execute_area_action(hass, "water_heater.main", "toggle", blocking=True)
        assert calls[-1] == ("water_heater", "turn_on", {"entity_id": "water_heater.main"})

        mock_service(
            hass,
            "water_heater",
            "toggle",
            lambda call: calls.append(("water_heater", "toggle", dict(call.data))),
        )
        await async_execute_area_action(hass, "water_heater.main", "toggle", blocking=True)
        assert calls[-1] == ("water_heater", "toggle", {"entity_id": "water_heater.main"})

        for act, kw, exp_temp in (
            ("set_level", {"level": 52.5}, 52.5),
            ("step_up", {}, 51.0),
            ("step_down", {}, 49.0),
        ):
            await async_execute_area_action(hass, "water_heater.main", act, blocking=True, **kw)
            assert calls[-1] == (
                "water_heater",
                "set_temperature",
                {"entity_id": "water_heater.main", "temperature": exp_temp},
            )

        hass.states.async_set(
            "humidifier.bedroom", "on", {"humidity": 50, "min_humidity": 30, "max_humidity": 60}
        )
        for act, kw, exp_hum in (
            ("set_level", {"level": 75.0}, 60),
            ("step_up", {}, 55),
            ("step_down", {}, 45),
        ):
            await async_execute_area_action(hass, "humidifier.bedroom", act, blocking=True, **kw)
            assert calls[-1] == (
                "humidifier",
                "set_humidity",
                {"entity_id": "humidifier.bedroom", "humidity": exp_hum},
            )

        hass.states.async_set("number.mic_gain", "1.5", {"min": 0.0, "max": 2.0, "step": 0.5})
        await async_execute_area_action(hass, "number.mic_gain", "step_up", blocking=True)
        assert calls[-1] == ("number", "set_value", {"entity_id": "number.mic_gain", "value": 2.0})
        await async_execute_area_action(hass, "number.mic_gain", "step_down", blocking=True)
        assert calls[-1] == ("number", "set_value", {"entity_id": "number.mic_gain", "value": 1.0})

        hass.states.async_set("input_number.offset", "0.2", {"min": 0.0, "max": 1.0, "step": 0.5})
        await async_execute_area_action(hass, "input_number.offset", "step_down", blocking=True)
        assert calls[-1] == ("input_number", "set_value", {"entity_id": "input_number.offset", "value": 0.0})

        # Studio bound ESPHome entity actions
        for eid, st, attrs in (
            ("number.pocket_gain", "1.0", {"min": 0.0, "max": 5.0, "step": 0.5}),
            ("light.pocket_screen", "on", {"brightness": 128}),
            ("fan.pocket_fan", "on", {"percentage": 40}),
            ("cover.pocket_shade", "open", {"current_position": 60}),
            ("media_player.pocket_spk", "idle", {"volume_level": 0.4}),
            ("select.pocket_mode", "Auto", {"options": ["Auto", "Manual"]}),
        ):
            register_entity(hass, eid, platform="esphome", device_id=coord.esphome_device_id)
            hass.states.async_set(eid, st, attrs)

        await _cmd_esphome_entity_action(
            hass, coord, {"entity_id": "number.pocket_gain", "level": 0.5}, {}, {}
        )
        assert calls[-1] == ("number", "set_value", {"entity_id": "number.pocket_gain", "value": 0.5})

        for payload, expected_call in (
            (
                {"entity_id": "light.pocket_screen", "action": "set_value", "level": 42.6},
                ("light", "turn_on", {"entity_id": "light.pocket_screen", "brightness_pct": 43}),
            ),
            (
                {"entity_id": "fan.pocket_fan", "action": "set_value", "level": 55},
                ("fan", "set_percentage", {"entity_id": "fan.pocket_fan", "percentage": 55}),
            ),
            (
                {"entity_id": "cover.pocket_shade", "action": "set_value", "level": 35},
                ("cover", "set_cover_position", {"entity_id": "cover.pocket_shade", "position": 35}),
            ),
        ):
            await _cmd_esphome_entity_action(hass, coord, payload, {}, {})
            assert calls[-1] == expected_call

        await _cmd_esphome_entity_action(
            hass, coord, {"entity_id": "media_player.pocket_spk", "action": "set_value", "level": 65}, {}, {}
        )
        assert (calls[-1][0], calls[-1][1], calls[-1][2]["volume_level"]) == (
            "media_player",
            "volume_set",
            pytest.approx(0.65),
        )

        for eid, act, lvl, exp_call in (
            (
                "light.pocket_screen",
                "turn_on",
                50,
                ("light", "turn_on", {"entity_id": "light.pocket_screen", "brightness_pct": 50}),
            ),
            (
                "fan.pocket_fan",
                "turn_on",
                70,
                ("fan", "set_percentage", {"entity_id": "fan.pocket_fan", "percentage": 70}),
            ),
            (
                "cover.pocket_shade",
                "open",
                80,
                ("cover", "set_cover_position", {"entity_id": "cover.pocket_shade", "position": 80}),
            ),
        ):
            await async_execute_area_action(hass, eid, act, level=lvl, blocking=True)
            assert calls[-1] == exp_call

        calls.clear()
        await async_execute_area_action(
            hass, "select.pocket_mode", "", option="", blocking=True, raise_on_missing=False
        )
        assert calls == []
        with pytest.raises(ServiceValidationError) as exc_opt:
            await async_execute_area_action(
                hass, "select.pocket_mode", "", option="   ", blocking=True, raise_on_missing=True
            )
        assert exc_opt.value.translation_key == "explicit_action_required"

        vol_kwargs: list[dict[str, Any]] = []

        async def _fake_vol(*_a: Any, **kw: Any) -> None:
            vol_kwargs.append(kw)

        monkeypatch.setattr(actions_mod, "async_execute_volume_action", _fake_vol)
        await async_execute_area_action(hass, "media_player.pocket_spk", "step_up", blocking=True)
        assert vol_kwargs == [{"blocking": True}]

        hass.states.async_set("lock.front_door", "locked", {})
        hass.states.async_set("alarm_control_panel.home", "armed_away", {})
        for sec_eid in ("lock.front_door", "alarm_control_panel.home"):
            for bad_verb in ("", "toggle", "step_up", "step_down"):
                with pytest.raises(ServiceValidationError) as exc_sec:
                    await async_execute_area_action(hass, sec_eid, bad_verb, blocking=True)
                assert exc_sec.value.translation_key == "explicit_action_required"
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.asyncio
async def test_pinned_slots_task_uses_tracked_background_task() -> None:
    """`CONF_AREA_PINNED_ENTITIES` slot pushes use `create_background_task`, never untracked `hass.async_create_task`."""
    created_tasks: list[str] = []
    push_calls: list[Any] = []

    async def _on_push(coord_arg: Any) -> None:
        push_calls.append(coord_arg)

    def _create_bg(coro: Any, name: str) -> asyncio.Task[Any]:
        created_tasks.append(name)
        return asyncio.create_task(coro)

    fake_coord = SimpleNamespace(
        is_cleaned_up=False,
        is_ble_tag=False,
        device_slug="desk_panel",
        hass=SimpleNamespace(
            async_create_task=MagicMock(
                side_effect=AssertionError("Must not call untracked hass.async_create_task")
            )
        ),
        presence=SimpleNamespace(
            ble_tracker=None,
            on_area_changed_push_slots=_on_push,
            sync_ble_tracker=MagicMock(),
        ),
        media=SimpleNamespace(refresh_remote_session_pinning=MagicMock()),
        transport=SimpleNamespace(async_push_beacon_uuid=AsyncMock()),
        domain_cache=SimpleNamespace(invalidate=MagicMock()),
        bind_all_listeners=MagicMock(),
        async_notify_listeners=MagicMock(),
        create_background_task=_create_bg,
    )
    await CoordinatorPrefs.async_on_global_config_updated(
        SimpleNamespace(_coord=fake_coord, rebuild_config_snapshot=lambda: None),  # type: ignore[arg-type]
        {CONF_AREA_PINNED_ENTITIES},
        skip_shared_feed_refresh=True,
    )
    await asyncio.sleep(0)
    assert created_tasks == ["latter_area_pinned_slots_desk_panel"]
    assert push_calls == [fake_coord]
    fake_coord.hass.async_create_task.assert_not_called()


def test_entity_feature_bitmask_parity_with_ha_core() -> None:
    """Verify every hardcoded *EntityFeature bitmask matches Home Assistant Core enums."""
    for enum_val, const_val in (
        (MediaPlayerEntityFeature.PAUSE, state_payload_mod._HA_FEATURE_PAUSE),
        (MediaPlayerEntityFeature.SEEK, state_payload_mod._HA_FEATURE_SEEK),
        (MediaPlayerEntityFeature.PREVIOUS_TRACK, state_payload_mod._HA_FEATURE_PREVIOUS_TRACK),
        (MediaPlayerEntityFeature.NEXT_TRACK, state_payload_mod._HA_FEATURE_NEXT_TRACK),
        (MediaPlayerEntityFeature.SHUFFLE_SET, state_payload_mod._HA_FEATURE_SHUFFLE_SET),
        (MediaPlayerEntityFeature.REPEAT_SET, state_payload_mod._HA_FEATURE_REPEAT_SET),
        (MediaPlayerEntityFeature.GROUPING, state_payload_mod._HA_FEATURE_GROUPING),
        (MediaPlayerEntityFeature.PAUSE | MediaPlayerEntityFeature.PLAY, remotes_mod._MP_PLAY_PAUSE_MASK),
        (MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF, remotes_mod._MP_POWER_MASK),
        (WeatherEntityFeature.FORECAST_DAILY, feeds_mod._WEATHER_FORECAST_DAILY_BIT),
        (WeatherEntityFeature.FORECAST_TWICE_DAILY, feeds_mod._WEATHER_FORECAST_TWICE_DAILY_BIT),
        (ClimateEntityFeature.TURN_OFF, 128),
        (ClimateEntityFeature.TURN_ON, 256),
        (CalendarEntityFeature.CREATE_EVENT, 1),
        (CalendarEntityFeature.DELETE_EVENT, 2),
    ):
        assert int(enum_val) == const_val
