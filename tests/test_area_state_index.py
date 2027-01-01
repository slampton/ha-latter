"""Tests for AreaStateIndex, calendar/weather feeds, doorbell ring reflex, and Area icon wire packing."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import Event, HomeAssistant, SupportsResponse
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter import _async_prune_deleted_area_from_site_config
from custom_components.latter.areas.registry import (
    _AREA_ARCHETYPE_PATTERNS,
    DEFAULT_UNMATCHED_AREA_ICON,
    infer_area_icon_from_name,
    resolve_area_climate_telemetry,
    resolve_area_icon,
)
from custom_components.latter.areas.sync import sync_esphome_device_area
from custom_components.latter.const import (
    CONF_AREA_CLIMATE_CONFIG,
    CONF_AREA_FUSION_CONFIG,
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_AREA,
    STUDIO_REV,
)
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
from custom_components.latter.groups.device_groups import get_device_groups, get_device_groups_readonly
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
from custom_components.latter.intercom.doorbell_bridge import build_noise_reduction_filter
from custom_components.latter.intercom.session import build_streaming_wav_header
from custom_components.latter.presence import area_fusion as area_fusion_mod, ble_fabric as ble_fabric_mod
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.site_runtime import get_site_runtime
from tests.helpers import (
    call_ws,
    ensure_area,
    make_mock_request,
    make_ws_connection,
    mock_service,
    register_device,
    register_entity,
)


async def test_area_state_index_reactive_lookup_and_media_tick_filtering(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify O(1) AreaStateIndex updates on registry events and ignores media_position-only ticks."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    idx = get_area_state_index(hass)
    dev_reg = dr.async_get(hass)
    area_reg = ar.async_get(hass)

    # Register a lamp device in living_room with a light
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
        hass,
        "light.floor_lamp",
        platform="hue",
        config_entry_id="hue_entry",
        device_id=lamp_dev.id,
    )
    hass.states.async_set(
        "light.floor_lamp",
        "on",
        {"brightness": 204, "friendly_name": "Living Room Floor Lamp"},
    )

    register_entity(
        hass,
        "media_player.living_speaker",
        platform="music_assistant",
        area_id="living_room",
    )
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
    unsub_lr = idx.register_area_listener(
        "living_room", lambda eid="": fired_events.append(str(eid))
    )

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
    new_mp = hass.states.get("media_player.living_speaker")
    assert is_media_position_only_tick(old_mp, new_mp) is True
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

    # Move device from living_room -> kitchen dynamically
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
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calendar_feeds_and_doorbell_ring_reflex(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify calendar/forecast snapshot builders and doorbell ring (not motion) auto-wake reflex."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # Calendar + Sun/Moon + Weather forecast
    assert compute_moon_phase(947182440.0) == "new_moon"
    sky = read_sun_and_moon_fields(hass)
    assert sky["sun_state"] == "above_horizon"
    assert sky["moon_phase"] != ""

    hass.states.async_set("calendar.family", "off", {"friendly_name": "Family"})
    now_local = dt_util.now()
    tomorrow_str = (now_local + timedelta(days=2)).strftime("%Y-%m-%d")
    event_iso = (now_local + timedelta(hours=2)).isoformat()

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
                        "end": (now_local + timedelta(hours=3)).isoformat(),
                        "location": "Downtown HQ",
                    },
                    {
                        "summary": "Design Review",
                        "start": event_iso,
                        "end": (now_local + timedelta(hours=3)).isoformat(),
                        "location": "Downtown HQ",
                    },
                    {
                        "summary": "Offsite Day",
                        "start": tomorrow_str,
                        "end": tomorrow_str,
                    },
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

    records, slots = await async_fetch_calendar_agenda(
        hass, ["calendar.family"], days=14
    )
    assert len(records) == 2  # Duplicate deduplicated!
    assert len(slots) == 2
    assert slots[0]["location"] == "Downtown HQ"
    assert "map_url" not in slots[0]
    assert not hasattr(coord, "build_map_snapshot_url")

    # Doorbell device with camera, speaker, lock, ring sensor, AND motion sensor
    door_dev = register_device(
        hass,
        config_entry_id="protect_entry",
        entry_domain="unifiprotect",
        identifiers={("unifiprotect", "g4_doorbell")},
        name="Front Doorbell",
        manufacturer="Latter",
        area_id="living_room",
    )
    for eid, orig_name, st_val in (
        ("camera.front_door_high", "Front Door High", "streaming"),
        ("media_player.front_door_speaker", "Speaker", "idle"),
        ("lock.front_door_deadbolt", "Deadbolt", "locked"),
        ("binary_sensor.front_door_doorbell", "Doorbell", "off"),
        ("binary_sensor.front_door_motion", "Motion", "off"),
    ):
        register_entity(
            hass,
            eid,
            platform="unifiprotect",
            config_entry_id="protect_entry",
            device_id=door_dev.id,
            original_name=orig_name,
        )
        hass.states.async_set(eid, st_val, {"friendly_name": orig_name})

    get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
        "camera.front_door_high"
    ]
    bind_coordinator_doorbell_listener(coord)

    ring_map = resolve_doorbell_ring_entities(hass, ["camera.front_door_high"])
    assert "binary_sensor.front_door_doorbell" in ring_map
    assert "binary_sensor.front_door_motion" not in ring_map

    targets = resolve_doorbell_targets(hass, "camera.front_door_high")
    assert targets["door_speaker"] == "media_player.front_door_speaker"
    assert "lock_entity" not in targets
    assert targets["tts_lead_in"] is True

    # Exact device_id sibling matching: a standalone camera MUST NOT substring-match an unrelated speaker
    patio_cam_dev = register_device(
        hass,
        config_entry_id="protect_entry",
        entry_domain="unifiprotect",
        identifiers={("unifiprotect", "patio_cam")},
        name="Patio Cam",
        manufacturer="Latter",
    )
    other_spk_dev = register_device(
        hass,
        config_entry_id="sonos_entry",
        entry_domain="sonos",
        identifiers={("sonos", "patio_spk")},
        name="Patio Cam Speaker",
        manufacturer="Latter",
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
    wav_bytes = build_streaming_wav_header()
    assert wav_bytes[:4] == b"RIFF"

    prev_alert_id = coord.intercom.alert_id
    # Motion sensor turning on MUST NOT trigger doorbell alert
    hass.states.async_set("binary_sensor.front_door_motion", "on")
    await hass.async_block_till_done()
    assert coord.intercom.alert_id == prev_alert_id

    # Ring sensor turning on MUST wake display with critical Doorbell Ringing alert
    hass.states.async_set("binary_sensor.front_door_doorbell", "on")
    await hass.async_block_till_done()
    assert coord.intercom.alert_id > prev_alert_id
    assert coord.intercom.alert_title == "Doorbell Ringing"
    assert "/api/latter/camera/" in coord.intercom.alert_camera_url

    # Intercom WebSocket & Doorbell TX HTTP Views enforce device lookup + HMAC signature binding
    ws_view = LatterIntercomWsView(hass)
    r_404 = await ws_view.get(make_mock_request("/api/latter/intercom/ws/unknown"), "unknown")
    assert r_404.status == 404

    r_403 = await ws_view.get(
        make_mock_request(
            f"/api/latter/intercom/ws/{coord.device_slug}?call_id=ic_1&sig=bad"
        ),
        coord.device_slug,
    )
    assert r_403.status == 403

    signed_ws_url = coord.transport.build_intercom_ws_url("ic_1")
    assert "call_id=ic_1" in signed_ws_url and "&sig=" in signed_ws_url
    r_tampered = await ws_view.get(
        make_mock_request(signed_ws_url.replace("call_id=ic_1", "call_id=ic_2")),
        coord.device_slug,
    )
    assert r_tampered.status == 403

    tx_view = LatterIntercomDoorbellTxView(hass)
    r_tx_403 = await tx_view.get(
        make_mock_request("/api/latter/intercom/tx/ic_1?sig=bad"),
        "ic_1",
    )
    assert r_tx_403.status == 403

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_area_icon_resolution_wire_packing_and_live_registry_update(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify explicit AreaEntry.icon, 24-archetype name inference, unassigned empty string, and Protocol v1 field 42."""
    assert resolve_area_icon(None) == ""
    assert (
        resolve_area_icon(SimpleNamespace(id="custom", name="Kitchen", icon="  mdi:lamp  "))
        == "mdi:lamp"
    )
    assert (
        resolve_area_icon(SimpleNamespace(id="custom", name="Kitchen", icon="   "))
        == "mdi:countertop"
    )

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
    assert not DEFAULT_UNMATCHED_AREA_ICON.endswith("-outline")
    assert all(not icon.endswith("-outline") for _pat, icon in _AREA_ARCHETYPE_PATTERNS)
    for label, expected_icon in expected_archetypes.items():
        assert infer_area_icon_from_name(label) == expected_icon, label

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    area_reg = ar.async_get(hass)
    dev_reg = dr.async_get(hass)
    living = ensure_area(hass, "Living Area", area_id="living")
    assert living.icon is None

    await hass.config.async_set_time_zone("America/Los_Angeles")
    coord.async_set_active_area("living")
    coord.invalidate_domains("area_telemetry", "device_runtime_config", "device_media_urls")
    area_state, area_attrs = coord.domain_cache.get_area_telemetry_payload()
    _, rc_attrs = coord.domain_cache.get_device_runtime_config_payload()
    _, media_attrs = coord.domain_cache.get_device_media_urls_payload()
    assert area_state == "Living Area"
    assert area_attrs["area_icon"] == "mdi:sofa"
    wire_d = json.loads(area_attrs["payload"])["d"]
    assert wire_d["area_icon"] == "mdi:sofa"
    assert wire_d.get("area_ambient_light") is None
    rc_d = json.loads(rc_attrs["payload"])["d"]
    assert rc_d["local_tz_info"]["z"] == "America/Los_Angeles"
    assert rc_d["local_tz_info"]["c"] == "Los Angeles"
    assert rc_d.get("world_clocks_summary", []) == []
    assert json.loads(media_attrs["payload"])["d"].get("screensaver_photo_url", "") == ""

    # Live Area registry icon edit invalidates cached payload and updates area_icon
    area_reg.async_update(living.id, icon="mdi:television-classic")
    await hass.async_block_till_done()
    area_state_updated, area_attrs_updated = coord.domain_cache.get_area_telemetry_payload()
    assert area_state_updated == "Living Area"
    assert area_attrs_updated["area_icon"] == "mdi:television-classic"
    assert json.loads(area_attrs_updated["payload"])["d"]["area_icon"] == "mdi:television-classic"

    # Unassigned Device sends empty area_icon ("")
    if coord.esphome_device_id:
        dev_reg.async_update_device(coord.esphome_device_id, area_id=None)
    hass.config_entries.async_update_subentry(
        entry,
        coord.live_subentry(),
        data={**coord.device_data, CONF_DEFAULT_AREA: ""},
    )
    await hass.async_block_till_done()
    coord.presence.clear_active_area()
    coord.domain_cache.clear("area_telemetry")
    unassigned_state, unassigned_attrs = coord.domain_cache.get_area_telemetry_payload()
    assert unassigned_state == "Unassigned"
    assert unassigned_attrs["area_icon"] == ""
    assert json.loads(unassigned_attrs["payload"])["d"].get("area_icon", "") == ""

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_area_state_index_coalesces_back_to_back_registry_updates(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify consecutive registry events coalesce into one rebuild, bump registry_rev, and keep sync reads fresh."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    idx = get_area_state_index(hass)
    domain_data = get_domain_data(hass)
    dev_reg = dr.async_get(hass)

    ensure_area(hass, "Den", area_id="den")
    ensure_area(hass, "Study", area_id="study")
    dev = register_device(
        hass,
        config_entry_id="ce_coalesce",
        identifiers={("test", "coalesce_dev")},
        name="Coalesce Lamp",
        area_id="den",
    )
    register_entity(
        hass,
        "light.coalesce_lamp",
        platform="hue",
        config_entry_id="ce_coalesce",
        device_id=dev.id,
    )
    hass.states.async_set("light.coalesce_lamp", "on")
    await hass.async_block_till_done()
    assert "light.coalesce_lamp" in {s.entity_id for s in idx.entities_in_area("den")}

    # 1) Back-to-back device updates coalesce into a SINGLE rebuild on next tick & invalidate bound_esphome_ids_cache
    domain_data.bound_esphome_ids_cache = {"cached_esp"}
    rev_before = idx.registry_rev
    with patch.object(idx, "rebuild", wraps=idx.rebuild) as rebuild_spy:
        dev_reg.async_update_device(dev.id, area_id="study")
        dev_reg.async_update_device(dev.id, area_id="den")
        assert domain_data.bound_esphome_ids_cache is None
        assert idx.registry_rev > rev_before
        await hass.async_block_till_done()
        assert rebuild_spy.call_count == 1

    # 2) Immediate synchronous read after registry event rebuilds on demand without duplicate deferred rebuild
    with patch.object(idx, "rebuild", wraps=idx.rebuild) as sync_spy:
        dev_reg.async_update_device(dev.id, area_id="study")
        assert "light.coalesce_lamp" in {
            s.entity_id for s in idx.entities_in_area("study")
        }
        assert sync_spy.call_count == 1
        await hass.async_block_till_done()
        assert sync_spy.call_count == 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_area_index_rev_ble_rev_split_readonly_groups_and_single_fusion_scan(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify live AreaStateIndex.registry_rev invalidation, ble_occupancy_rev/ble_distance_rev split, readonly groups, and single fusion scan."""
    _entry, _sys_obj, _coord = await setup_latter_hub(hass)

    # 1) Offline registry mutation advances AreaStateIndex.registry_rev
    idx = get_area_state_index(hass)
    rev_before = idx.registry_rev
    ensure_area(hass, "Garage", area_id="garage")
    await hass.async_block_till_done()
    assert idx.registry_rev > rev_before

    # 2) ble_distance_rev increments without bumping ble_occupancy_rev or studio_ble_dirty_rev
    fabric = get_ble_fabric(hass)
    dd = get_domain_data(hass)
    occ_0 = fabric.ble_occupancy_rev
    dist_0 = fabric.ble_distance_rev
    dirty_0 = dd.studio_ble_dirty_rev
    fabric.notify_distance_listeners()
    assert fabric.ble_distance_rev == dist_0 + 1
    assert fabric.ble_occupancy_rev == occ_0
    assert dd.studio_ble_dirty_rev == dirty_0
    fabric.notify_occupancy_listeners()
    assert fabric.ble_occupancy_rev == occ_0 + 1

    # 3) get_device_groups_readonly avoids deepcopy while get_device_groups returns isolated copies
    ro_a = get_device_groups_readonly(hass)
    ro_b = get_device_groups_readonly(hass)
    cp_a = get_device_groups(hass)
    assert ro_a[0] is ro_b[0]
    assert cp_a[0] is not ro_a[0]

    # 4) get_all_areas_presence_summary calls discover_area_fusion_sensors ONCE per Area even with fusion sensors present
    motion_ent = register_entity(
        hass,
        "binary_sensor.living_motion",
        area_id="living_room",
        original_device_class="motion",
    )
    hass.states.async_set(
        motion_ent.entity_id,
        "on",
        {"device_class": "motion", "friendly_name": "Living Motion"},
    )
    area_fusion_mod.invalidate_area_fusion_index(hass)
    area_count = len(ar.async_get(hass).async_list_areas())
    with patch.object(
        area_fusion_mod,
        "discover_area_fusion_sensors",
        wraps=area_fusion_mod.discover_area_fusion_sensors,
    ) as spy_fusion:
        summary = ble_fabric_mod.get_all_areas_presence_summary(hass)
    assert any(r["area_id"] == "living_room" for r in summary)
    assert spy_fusion.call_count == area_count


def test_area_sync_preserves_own_writes_after_return(
    hass: HomeAssistant, make_esphome_device
) -> None:
    """sync_esphome_device_area keeps TTL own_writes after return for nested EventBus listeners."""
    area_reg = ar.async_get(hass)
    area = area_reg.async_create("Workshop")
    dev, _mac = make_esphome_device(
        hass, slug="workshop_desk", name="Workshop Desk", mac="aa:bb:cc:dd:ee:01"
    )
    res = sync_esphome_device_area(
        hass, dev.id, area.id, require_ble_proxy_area=False
    )
    assert res is not None
    evt = Event(
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        {"action": "update", "device_id": dev.id, "changes": {"area_id": None}},
    )
    assert is_own_area_write_event(hass, evt)


@pytest.mark.asyncio
async def test_area_prune_global_save_and_inflight_task_cancellation(
    hass: HomeAssistant,
) -> None:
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

    # M-16: in-flight tasks cancelled on reset
    t_wp = asyncio.create_task(asyncio.sleep(60))
    t_lyr = asyncio.create_task(asyncio.sleep(60))
    t_cal = asyncio.create_task(asyncio.sleep(60))
    site = get_site_runtime(hass)
    site.inflight_wallpaper_transcodes["k"] = t_wp
    site.inflight_lyrics["k"] = t_lyr
    dd.inflight_calendar_windows[("cal", "2026-01-01", "2026-01-02")] = t_cal

    reset_domain_runtime_caches(hass)
    await asyncio.sleep(0)
    assert t_wp.cancelled()
    assert t_lyr.cancelled()
    assert t_cal.cancelled()
    assert not dd.inflight_calendar_windows


async def test_area_climate_priority_ws_backup_and_pruning(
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
