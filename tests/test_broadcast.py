"""Tests for Site Broadcast speakers, phrases, caller exclusion, and Bedtime Mode quietness."""

from __future__ import annotations

import json
import logging
from types import SimpleNamespace
from typing import Any

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
import probatio as vol
import pytest

from custom_components.latter.const import (
    CONF_BLE_BEACON_ENABLED,
    CONF_BROADCAST_PHRASES,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_BROADCAST_SPEAKERS,
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_DO_NOT_DISTURB,
    CONF_ESPHOME_DEVICE_ID,
    CONF_TTS_ENTITY,
    DEFAULT_BROADCAST_PHRASES,
    DOMAIN,
    EVENT_LATTER,
    RPC_INTERCOM_BROADCAST,
    SERVICE_INTERCOM_BROADCAST,
    SERVICE_NOTIFY,
    SERVICE_SET_ACTIVE_AREA,
    SERVICE_SET_ACTIVE_SPEAKER,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.doorbell import bind_coordinator_doorbell_listener
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.media.tts_queue import resolve_default_tts_entity
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.protocol_codec import (
    CAMERAS_MAX_RECORDS,
    camera_records,
    get_proto_truncation_stats,
    pack_calendar_window_chunks,
    record_proto_truncation,
    reset_proto_truncation_stats,
)
from custom_components.latter.protocol_specs import PROTOCOL_LIMITS
from custom_components.latter.services.rpc_slots import (
    async_execute_intercom_broadcast as _async_execute_intercom_broadcast,
)
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_device_settings,
    clean_system_settings,
    system_settings_view,
)
from tests.helpers import (
    call_ws,
    ensure_area,
    make_subentry,
    make_ws_connection,
    mock_service,
    register_device,
    register_entity,
)


def test_broadcast_settings_validation_and_defaults() -> None:
    """Validate System broadcast_speakers/broadcast_phrases and per-Device broadcast_speaker_entities."""
    view_default = system_settings_view({})
    assert view_default["broadcast_speakers"] == []
    assert view_default["broadcast_phrases"] == list(DEFAULT_BROADCAST_PHRASES)

    cleaned_sys = clean_system_settings(
        {
            "broadcast_speakers": [
                "media_player.kitchen",
                "media_player.kitchen",
                "media_player.living_room",
            ],
            "broadcast_phrases": ["  Dinner time  ", "Dinner time", "", "A" * 80],
        }
    )
    assert cleaned_sys["broadcast_speakers"] == [
        "media_player.kitchen",
        "media_player.living_room",
    ]
    assert cleaned_sys["broadcast_phrases"] == ["Dinner time", "A" * 64]

    view_empty_phrases = system_settings_view({"broadcast_phrases": []})
    assert view_empty_phrases["broadcast_phrases"] == []

    with pytest.raises(SettingsScopeError):
        clean_system_settings({"broadcast_speakers": ["light.kitchen"]})

    cleaned_dev = clean_device_settings(
        {"broadcast_speaker_entities": ["media_player.kitchen"]}
    )
    assert cleaned_dev["broadcast_speaker_entities"] == ["media_player.kitchen"]

    with pytest.raises(SettingsScopeError):
        clean_device_settings({"broadcast_speaker_entities": ["switch.lamp"]})


@pytest.mark.asyncio
async def test_broadcast_delivery_excludes_caller_and_bedtime_displays(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify configured speaker routing, per-Device override, caller exclusion, and Bedtime Mode skip."""
    entry, _sys_obj_init, _caller_init = await setup_latter_hub(hass)

    # Add a 2nd Latter display in the Bedroom that is currently in Bedtime Mode
    esp_dev_2, mac_2 = make_esphome_device(
        hass,
        slug="bedroom_panel",
        mac="aa:bb:cc:dd:ee:44",
        name="Bedroom Panel",
        area_id="bedroom",
        stationary=1,
    )
    sub_bedroom = make_subentry(
        {
            CONF_ESPHOME_DEVICE_ID: esp_dev_2.id,
            "mac": mac_2,
            CONF_DEVICE_SLUG: "bedroom_panel",
            "bedtime_active": True,
        },
        subentry_type=SUBENTRY_DEVICE,
        title="Bedroom Panel",
        unique_id=mac_2,
        subentry_id="sub_bedroom",
    )
    hass.config_entries.async_add_subentry(entry, sub_bedroom)
    await hass.async_block_till_done()

    sys_obj = entry.runtime_data
    caller = sys_obj.coordinators["sub_pocket"]
    bed_coord = sys_obj.coordinators["sub_bedroom"]

    # Register speakers: caller's local speaker, bedroom display's local speaker, kitchen MA speaker, unconfigured TV
    ma_dev = register_device(
        hass,
        config_entry_id="ma_entry_sonos",
        entry_domain="music_assistant",
        identifiers={("music_assistant", "kitchen_sonos")},
        name="Kitchen Sonos",
        manufacturer="Latter",
    )
    register_entity(
        hass,
        "media_player.kitchen_sonos",
        platform="music_assistant",
        device_id=ma_dev.id,
        config_entry_id="ma_entry_sonos",
        original_name="Kitchen Sonos",
        unique_id="kitchen_sonos_uid",
    )
    register_entity(
        hass,
        "media_player.bedroom_panel_media_player",
        platform="esphome",
        device_id=esp_dev_2.id,
        config_entry_id="esp_entry_bedroom_panel",
        original_name="Bedroom Speaker",
        unique_id="bedroom_panel_spk_uid",
    )
    hass.states.async_set(
        caller.local_speaker, "idle", {"friendly_name": "Desk Speaker"}
    )
    hass.states.async_set(
        "media_player.bedroom_panel_media_player",
        "idle",
        {"friendly_name": "Bedroom Speaker"},
    )
    hass.states.async_set(
        "media_player.kitchen_sonos",
        "idle",
        {"friendly_name": "Kitchen Sonos", "mass_player_type": "player"},
    )
    hass.states.async_set(
        "media_player.unconfigured_avr",
        "idle",
        {"friendly_name": "Living Room AVR", "mass_player_type": "player"},
    )
    hass.states.async_set("tts.piper", "unknown", {})

    tts_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "tts",
        "speak",
        lambda call: tts_calls.append(dict(call.data)),
    )

    global_cfg = get_global_config(hass)
    global_cfg[CONF_BROADCAST_SPEAKERS] = [
        caller.local_speaker,
        "media_player.bedroom_panel_media_player",
        "media_player.kitchen_sonos",
    ]
    global_cfg[CONF_BROADCAST_PHRASES] = ["Dinner is ready", "Time to leave"]

    # Home Hub catalog packs custom broadcast phrases at field index 10 and device_runtime_config enables 'intercom'
    caller.invalidate_domains("device_runtime_config", "home_hub_catalog")
    _rc_st, rc_attrs = caller.domain_cache.get_device_runtime_config_payload()
    _st, attrs = caller.domain_cache.get_home_hub_catalog_payload()
    assert "intercom" in rc_attrs["home_categories"].split(",")
    assert json.loads(attrs["frames"][0])["d"]["broadcast_phrases"] == [
        "Dinner is ready",
        "Time to leave",
    ]

    # 1. Device-originated broadcast excludes caller's own speaker + Bedtime Mode display + unconfigured AVR
    res = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": caller.device_slug, "message": "Dinner is ready"},
        blocking=True,
        return_response=True,
    )
    assert res["delivered"] is True
    assert res["targets"] == ["media_player.kitchen_sonos"]

    # 2. Turning off Bedtime Mode on Bedroom Panel includes it while still excluding caller
    bed_coord.update_device_config(
        {**bed_coord.device_data, "bedtime_active": False}
    )
    res_awake = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": caller.device_slug, "message": "Time to leave"},
        blocking=True,
        return_response=True,
    )
    assert res_awake["delivered"] is True
    assert res_awake["targets"] == [
        "media_player.bedroom_panel_media_player",
        "media_player.kitchen_sonos",
    ]

    # 3. Studio WS save_device_config enforces System membership for broadcast_speaker_entities
    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        1,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=caller.subentry_id,
        command="save_device_config",
        payload={
            "config": {
                CONF_BROADCAST_SPEAKER_ENTITIES: ["media_player.unconfigured_avr"]
            }
        },
    )
    assert conn.errors and conn.errors[-1][1] == "not_found"
    conn.errors.clear()

    await call_ws(
        hass,
        conn,
        2,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=caller.subentry_id,
        command="save_device_config",
        payload={
            "config": {CONF_BROADCAST_SPEAKER_ENTITIES: ["media_player.kitchen_sonos"]}
        },
    )
    assert conn.errors == []
    assert caller.prefs.effective_broadcast_speakers == ["media_player.kitchen_sonos"]

    res_subset = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": caller.device_slug, "message": "Subset test"},
        blocking=True,
        return_response=True,
    )
    assert res_subset["targets"] == ["media_player.kitchen_sonos"]

    # 4. System-wide target_device="all" uses System broadcast_speakers and skips unconfigured AVR + Bedtime displays
    bed_coord.update_device_config(
        {**bed_coord.device_data, "bedtime_active": True}
    )
    res_all = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": "all", "message": "Site-wide notice"},
        blocking=True,
        return_response=True,
    )
    assert res_all["delivered"] is True
    assert res_all["targets"] == [caller.local_speaker, "media_player.kitchen_sonos"]
    assert "media_player.bedroom_panel_media_player" not in res_all["targets"]
    assert "media_player.unconfigured_avr" not in res_all["targets"]

    # 5. target_device="occupied_areas" intersects System broadcast_speakers with occupied areas
    ensure_area(hass, "Kitchen", area_id="kitchen")
    er.async_get(hass).async_update_entity(
        "media_player.kitchen_sonos", area_id="kitchen", name="Kitchen Sonos"
    )
    await hass.async_block_till_done()

    fabric = get_ble_fabric(hass)
    orig_occ = fabric.get_area_occupancy
    fabric.get_area_occupancy = lambda area_id: {
        "is_occupied": area_id == "kitchen",
        "persons": [],
    }
    try:
        res_occ = await hass.services.async_call(
            DOMAIN,
            SERVICE_INTERCOM_BROADCAST,
            {"target_device": "occupied_areas", "message": "Occupied only"},
            blocking=True,
            return_response=True,
        )
    finally:
        fabric.get_area_occupancy = orig_occ
    assert res_occ["delivered"] is True
    assert res_occ["targets"] == ["media_player.kitchen_sonos"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_broadcast_caller_exclusion_empty_pool_and_dnd_behavior(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify caller_subentry_id & empty broadcast_speakers error, plus DND suppression & silent doorbell."""
    entry, _initial_sys, _initial_pocket = await setup_latter_hub(hass)

    # Add a second display Device in Kitchen (`desk_panel`) via real ConfigSubentry + reload
    esp_desk, mac_desk = make_esphome_device(
        hass,
        slug="desk_panel",
        mac="aa:bb:cc:dd:ee:02",
        name="Desk Panel",
        area_id="kitchen",
        stationary=1,
    )
    sub_desk = make_subentry(
        {
            CONF_ESPHOME_DEVICE_ID: esp_desk.id,
            "mac": mac_desk,
            CONF_DEVICE_SLUG: "desk_panel",
            CONF_DEFAULT_AREA: "kitchen",
            CONF_DEFAULT_SPEAKER: "media_player.desk_panel_music",
            CONF_BLE_BEACON_ENABLED: False,
        },
        subentry_type=SUBENTRY_DEVICE,
        title="Desk Panel",
        unique_id=mac_desk,
        subentry_id="sub_desk",
    )
    hass.config_entries.async_add_subentry(entry, sub_desk)
    await hass.async_block_till_done()
    if "sub_desk" not in entry.runtime_data.coordinators:
        assert await hass.config_entries.async_reload(entry.entry_id) is True
        await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    coord_pocket = sys_obj.coordinators["sub_pocket"]
    coord_desk = sys_obj.coordinators["sub_desk"]

    tts_calls: list[dict[str, Any]] = []
    hass.states.async_set("tts.piper", "unknown", {})
    mock_service(
        hass, "tts", "speak", lambda call: tts_calls.append(dict(call.data))
    )

    pocket_notifies: list[dict[str, Any]] = []
    desk_notifies: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_show_notification",
        lambda call: pocket_notifies.append(dict(call.data)),
    )
    mock_service(
        hass,
        "esphome",
        "desk_panel_latter_show_notification",
        lambda call: desk_notifies.append(dict(call.data)),
    )

    # 1. Empty broadcast_speakers raises ServiceValidationError(translation_key="no_broadcast_speakers")
    get_global_config(hass)[CONF_BROADCAST_SPEAKERS] = []
    with pytest.raises(ServiceValidationError) as exc_empty:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_INTERCOM_BROADCAST,
            {"message": "Hello everyone"},
            blocking=True,
        )
    assert exc_empty.value.translation_key == "no_broadcast_speakers"
    assert tts_calls == []

    # Configure both speakers in broadcast_speakers
    get_global_config(hass)[CONF_BROADCAST_SPEAKERS] = [
        "media_player.pocket_assistant_music",
        "media_player.desk_panel_music",
    ]

    # Caller exclusion with caller_subentry_id excludes caller WITHOUT clobbering target_device!
    res_caller = await _async_execute_intercom_broadcast(
        hass,
        {"target_device": "desk_panel", "message": "Dinner in kitchen"},
        caller_subentry_id="sub_pocket",
    )
    assert res_caller["delivered"] is True
    assert res_caller["targets"] == ["media_player.desk_panel_music"]
    assert tts_calls[-1]["media_player_entity_id"] == ["media_player.desk_panel_music"]

    # Device-originated RPC intercom_broadcast from sub_pocket with target="all" excludes sub_pocket speaker
    tts_calls.clear()
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord_pocket,
        RPC_INTERCOM_BROADCAST,
        {"message": "Broadcast from pocket"},
    )
    assert len(tts_calls) == 1
    assert tts_calls[0]["media_player_entity_id"] == ["media_player.desk_panel_music"]

    # 2. Enable Do Not Disturb on desk_panel -> suppresses normal/warning notify & intercom_broadcast,
    # critical notify breaks through, and doorbell ring dispatches silent visual popup (chime=False)!
    coord_desk.update_device_config(
        {**coord_desk.device_data, CONF_DO_NOT_DISTURB: True}
    )
    assert coord_desk.prefs.do_not_disturb is True

    pocket_notifies.clear()
    desk_notifies.clear()
    tts_calls.clear()

    for prio in ("normal", "warning"):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NOTIFY,
            {
                "target_device": "all",
                "title": "Heads Up",
                "message": f"{prio} note",
                "priority": prio,
                "announce": True,
            },
            blocking=True,
        )
    # Pocket received both; Desk in DND received ZERO!
    assert len(pocket_notifies) == 2
    assert desk_notifies == []

    # Intercom broadcast to "all" skips Desk (in DND) and delivers only to Pocket
    tts_calls.clear()
    res_dnd_bc = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": "all", "message": "Quiet check"},
        blocking=True,
        return_response=True,
    )
    assert res_dnd_bc["targets"] == ["media_player.pocket_assistant_music"]

    # Critical notify breaks through DND on Desk!
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {
            "target_device": "desk_panel",
            "title": "Smoke Alarm",
            "message": "Check kitchen immediately",
            "priority": "critical",
            "chime": True,
        },
        blocking=True,
    )
    assert len(desk_notifies) == 1
    assert desk_notifies[0]["priority"] == "critical"

    # Doorbell ring on configured camera: Desk (in DND) gets visual popup with chime=False; Pocket gets chime=True!
    door_dev = register_device(
        hass,
        config_entry_id="entry_doorbell_cam",
        entry_domain="doorbell_cam",
        identifiers={("doorbell_cam", "front_doorbell")},
        name="Front Doorbell",
        manufacturer="Latter",
        area_id="living_room",
    )
    register_entity(
        hass,
        "camera.front_doorbell",
        platform="doorbell_cam",
        config_entry_id="entry_doorbell_cam",
        device_id=door_dev.id,
        area_id="living_room",
    )
    register_entity(
        hass,
        "binary_sensor.front_doorbell_visitor",
        platform="doorbell_cam",
        config_entry_id="entry_doorbell_cam",
        device_id=door_dev.id,
        area_id="living_room",
        original_name="Visitor",
    )
    hass.states.async_set(
        "camera.front_doorbell", "streaming", {"friendly_name": "Front Doorbell"}
    )
    hass.states.async_set(
        "binary_sensor.front_doorbell_visitor", "off", {"friendly_name": "Visitor"}
    )
    get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
        "camera.front_doorbell"
    ]
    bind_coordinator_doorbell_listener(coord_pocket)
    bind_coordinator_doorbell_listener(coord_desk)

    pocket_notifies.clear()
    desk_notifies.clear()
    hass.states.async_set(
        "binary_sensor.front_doorbell_visitor", "on", {"friendly_name": "Visitor"}
    )
    await hass.async_block_till_done()

    assert len(pocket_notifies) == 1
    assert pocket_notifies[0]["camera_entity"] == "camera.front_doorbell"
    assert pocket_notifies[0]["chime"] is True

    assert len(desk_notifies) == 1
    assert desk_notifies[0]["camera_entity"] == "camera.front_doorbell"
    assert desk_notifies[0]["chime"] is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_tts_resolution_and_truncation_diagnostics(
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


async def test_event_latter_omits_signed_camera_url_and_invalid_priority_rejected(
    hass: Any, setup_latter_hub: Any
) -> None:
    """EVENT_LATTER omits signed camera_url and notify rejects invalid priority."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    fired: list[dict[str, Any]] = []
    hass.bus.async_listen(EVENT_LATTER, lambda ev: fired.append(dict(ev.data)))

    await hass.services.async_call(
        DOMAIN,
        "notify",
        {
            "title": "Front Door",
            "message": "Someone is at the door",
            "camera_entity": "camera.front_door",
        },
        blocking=True,
    )
    await hass.async_block_till_done()
    assert fired
    assert "camera_url" not in fired[-1]
    assert fired[-1]["camera_entity"] == "camera.front_door"

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "notify",
            {"title": "Test", "message": "Hello", "priority": "emergency_bypass"},
            blocking=True,
        )
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_public_services_reject_blank_area_and_non_media_player_speaker(
    hass: Any, setup_latter_hub: Any
) -> None:
    """`latter.set_active_area` rejects blank area_id and `latter.set_active_speaker` rejects non-media_player entities."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)

    for bad_area in ("", "   "):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_ACTIVE_AREA,
                {"target_device": coord.device_slug, "area_id": bad_area},
                blocking=True,
            )

    for bad_speaker in ("light.living_room", "switch.kitchen", "", "   "):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_ACTIVE_SPEAKER,
                {"target_device": coord.device_slug, "entity_id": bad_speaker},
                blocking=True,
            )

    assert await hass.config_entries.async_unload(entry.entry_id) is True
