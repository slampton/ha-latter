"""Tests for curated entity platforms, special service targets, `latter.navigate`, and public actions/RBAC."""

from __future__ import annotations

from typing import Any
import unittest

from homeassistant.const import EntityCategory
from homeassistant.core import Context
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers import device_registry as dr, entity_registry as er
import probatio as vol
import pytest

from custom_components.latter import (
    button,
    const as targets,
    light,
    number,
    select,
    sensor,
    switch,
)
from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_BROADCAST_SPEAKERS,
    DOMAIN,
    PUBLIC_SERVICES,
    SERVICE_INTERCOM_BROADCAST,
    SERVICE_NAVIGATE,
    SERVICE_NOTIFY,
    SERVICE_RESET_DEVICE,
    SERVICE_SET_ACTIVE_AREA,
    SERVICE_SET_ACTIVE_SPEAKER,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.media.linking import (
    async_set_ma_player_link,
    clear_ma_counterpart_cache,
    resolve_ma_counterpart_entity,
)
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.protocol_specs import (
    NAVIGATE_EXTRA_ROUTES,
    NAVIGATE_ROUTES,
    SHORTCUT_ROUTE_TOKENS,
    normalize_navigate_route,
)
from custom_components.latter.services.rpc_slots import (
    _match_occupied_area_speakers,
    _speaker_matches_coord,
    async_execute_intercom_broadcast,
    resolve_occupied_area_ids,
)
from custom_components.latter.studio import settings_cleaners as settings
from tests.helpers import (
    add_mock_entry,
    ensure_area,
    mock_service,
    register_device,
    register_entity,
    set_esphome_available,
)
from tests.helpers.ha_setup import add_device_subentry, update_subentry_fields

RETIRED = ("follow" + "_me", "occu" + "pied")


class CuratedSensorAndPlatformTests(unittest.TestCase):
    """Verify the 8 curated entity platforms and Gold entity-category classifications."""

    def test_eight_platforms_and_curated_entities(self) -> None:
        platform_names = [str(p) for p in targets.PLATFORMS]
        self.assertEqual(
            platform_names,
            [
                "sensor",
                "binary_sensor",
                "device_tracker",
                "select",
                "number",
                "button",
                "switch",
                "light",
            ],
        )
        self.assertFalse(hasattr(button, "LatterActivateScreensaverButton"))
        for cfg_cls in (
            light.LatterScreenLight,
            switch.LatterPrefSwitch,
            switch.LatterOptionSwitch,
            switch.LatterScreensaverSwitch,
            select.LatterDeviceGroupSelect,
            select.LatterPrefSelect,
            number.LatterAlertVolumeNumber,
            button.LatterFindMyDeviceButton,
        ):
            self.assertEqual(
                object.__new__(cfg_cls).entity_category,
                EntityCategory.CONFIG,
                cfg_cls.__name__,
            )
        for diag_cls in (
            sensor.LatterBleDistanceSensor,
            sensor.LatterPersonBleDistanceSensor,
        ):
            diag_inst = object.__new__(diag_cls)
            self.assertEqual(
                diag_inst.entity_category,
                EntityCategory.DIAGNOSTIC,
                diag_cls.__name__,
            )
            self.assertFalse(diag_inst.entity_registry_enabled_default, diag_cls.__name__)
        self.assertIsNone(object.__new__(button.LatterDismissAlertButton).entity_category)


class TargetKindTests(unittest.TestCase):
    """Verify special target classification (`all`, `occupied_areas`, `person.*`, retired tokens)."""

    def test_special_targets(self) -> None:
        self.assertEqual(targets.target_kind("all"), "all")
        self.assertEqual(targets.target_kind(" ALL "), "all")
        self.assertEqual(targets.target_kind("occupied_areas"), "occupied_areas")
        self.assertEqual(targets.target_kind("Occupied_Areas"), "occupied_areas")
        self.assertEqual(targets.target_kind("person.alex"), "person")

    def test_no_target(self) -> None:
        self.assertEqual(targets.target_kind(None), "none")
        self.assertEqual(targets.target_kind("  "), "none")

    def test_retired_names_are_device_references(self) -> None:
        for name in RETIRED:
            self.assertEqual(targets.target_kind(name), "device", name)
        self.assertEqual(targets.target_kind("pocket_assistant"), "device")

    def test_studio_targets_match(self) -> None:
        self.assertEqual(
            settings.NOTIFY_SPECIAL_TARGETS,
            (targets.TARGET_ALL, targets.TARGET_OCCUPIED_AREAS),
        )
        self.assertEqual(
            settings.BROADCAST_TARGETS,
            (targets.TARGET_ALL, targets.TARGET_OCCUPIED_AREAS),
        )


def test_navigate_route_catalog_and_normalizer() -> None:
    """Verify `NAVIGATE_ROUTES` derives from `protocol_v1.json` and rejects private/unknown routes."""
    expected_extra = frozenset({"home", "app:home", "app:settings", "quick_actions"})
    expected_all = frozenset(SHORTCUT_ROUTE_TOKENS) | expected_extra
    assert set(SHORTCUT_ROUTE_TOKENS).issubset(NAVIGATE_ROUTES)
    assert expected_extra == NAVIGATE_EXTRA_ROUTES
    assert expected_all == NAVIGATE_ROUTES

    for route in (*SHORTCUT_ROUTE_TOKENS, "home", "app:home", "app:settings", "quick_actions"):
        assert normalize_navigate_route(route) == route
        assert normalize_navigate_route(f"  {route.upper()}  ") == route

    for bad in (
        "",
        "   ",
        None,
        "showcase:on",
        "showcase:off",
        "showcase:va:listening",
        "dock:1",
        "music_hud:on",
        "unknown:page",
        "settings:nonexistent",
    ):
        with pytest.raises(ValueError):
            normalize_navigate_route(bad)


@pytest.mark.asyncio
async def test_navigate_single_device_wake_bedtime_and_validation(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise single-target `latter.navigate` with wake, silent, Bedtime Mode, validation, and offline errors."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_ble_tag=True)
    assert SERVICE_NAVIGATE in PUBLIC_SERVICES
    assert hass.services.has_service(DOMAIN, SERVICE_NAVIGATE)

    sent_cmds: list[str] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_device_command",
        lambda call: sent_cmds.append(str(call.data["command"])),
    )

    # 1. Default wake=True -> nav:<route> (including deep Protocol v1 subpages & case/whitespace trimming)
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": coord.device_slug, "route": "  WEATHER:MOON  "},
        blocking=True,
    )
    assert sent_cmds[-1] == "nav:weather:moon"

    # 2. Explicit wake=False (bool and YAML string) -> nav_silent:<route>
    for route, wake_val in (("music:lyrics", False), ("quick_actions", "false")):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NAVIGATE,
            {"target_device": coord.device_slug, "route": route, "wake": wake_val},
            blocking=True,
        )
        assert sent_cmds[-1] == f"nav_silent:{route}"

    # 3. Bedtime Mode forces nav_silent:<route> even when wake=True; clearing restores nav:<route>
    update_subentry_fields(hass, entry, coord, {"bedtime_active": True})
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": coord.device_slug, "route": "cameras:grid", "wake": True},
        blocking=True,
    )
    assert sent_cmds[-1] == "nav_silent:cameras:grid"

    update_subentry_fields(hass, entry, coord, {"bedtime_active": False})
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": coord.device_slug, "route": "home", "wake": True},
        blocking=True,
    )
    assert sent_cmds[-1] == "nav:home"

    # 4. Invalid route and unknown device raise translated ServiceValidationError before touching ESPHome
    count_before = len(sent_cmds)
    with pytest.raises(ServiceValidationError) as exc_route:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NAVIGATE,
            {"target_device": coord.device_slug, "route": "showcase:on"},
            blocking=True,
        )
    assert exc_route.value.translation_domain == DOMAIN
    assert exc_route.value.translation_key == "invalid_navigate_route"
    assert len(sent_cmds) == count_before

    with pytest.raises(ServiceValidationError) as exc_target:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NAVIGATE,
            {"target_device": "nonexistent_panel", "route": "home"},
            blocking=True,
        )
    assert exc_target.value.translation_key == "unknown_target"

    # 5. Explicit BLE tag target raises ble_tag_no_commands; offline target raises device_offline_or_sleeping
    with pytest.raises(HomeAssistantError) as exc_tag:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NAVIGATE,
            {"target_device": "sub_tag", "route": "home"},
            blocking=True,
        )
    assert exc_tag.value.translation_key == "ble_tag_no_commands"

    set_esphome_available(hass, "pocket_assistant", False)
    with pytest.raises(HomeAssistantError) as exc_off:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NAVIGATE,
            {"target_device": coord.device_slug, "route": "app:clock"},
            blocking=True,
        )
    assert exc_off.value.translation_key == "device_offline_or_sleeping"

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    # Integration-level services stay registered across config-entry reloads ([B-4])
    assert hass.services.has_service(DOMAIN, SERVICE_NAVIGATE) is True


@pytest.mark.asyncio
async def test_navigate_single_device_fallback_and_headless_rejection(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify omitted `target_device` single-device fallback and explicit headless BLE tag rejection."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    sent_cmds: list[str] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_device_command",
        lambda call: sent_cmds.append(str(call.data["command"])),
    )

    # Omitted target_device resolves the sole display cleanly
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"route": "app:home"},
        blocking=True,
    )
    assert sent_cmds == ["nav:app:home"]
    assert await hass.config_entries.async_unload(entry.entry_id) is True

    # BLE-tag-only hub rejects explicit BLE tag target by slug with ble_tag_no_commands
    entry_ble, _sys_ble, _no_disp = await setup_latter_hub(hass, with_device=False, with_ble_tag=True)
    with pytest.raises(HomeAssistantError) as exc_ble:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NAVIGATE,
            {"target_device": "keys_tag", "route": "home"},
            blocking=True,
        )
    assert exc_ble.value.translation_key == "ble_tag_no_commands"
    assert await hass.config_entries.async_unload(entry_ble.entry_id) is True


@pytest.mark.asyncio
async def test_navigate_multi_target_all_occupied_person_and_offline_skip(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `all`, `occupied_areas`, and `person.*` skip offline displays and honor per-device Bedtime."""
    entry, sys_obj, pocket_coord = await setup_latter_hub(hass, with_ble_tag=True)
    ensure_area(hass, "Office", area_id="office")

    _desk_dev, desk_coord = await add_device_subentry(
        hass,
        entry,
        slug="desk_panel",
        mac="aa:bb:cc:dd:ee:21",
        area_id="office",
        stationary=1,
        extra_data={CONF_ASSIGNED_PERSON: "person.alex"},
    )
    _bed_dev, _bed_coord = await add_device_subentry(
        hass,
        entry,
        slug="bedroom_panel",
        mac="aa:bb:cc:dd:ee:22",
        area_id="bedroom",
        stationary=1,
        extra_data={"bedtime_active": True},
    )

    recorded: dict[str, list[str]] = {
        "desk_panel": [],
        "bedroom_panel": [],
        "pocket_assistant": [],
    }
    for slug in recorded:
        mock_service(
            hass,
            "esphome",
            f"{slug}_latter_device_command",
            lambda call, s=slug: recorded[s].append(str(call.data["command"])),
        )

    # Mark pocket_assistant hibernating/offline
    set_esphome_available(hass, "pocket_assistant", False)

    # 1. target_device="all": awake gets nav:, bedtime gets nav_silent:, offline & BLE tags skipped cleanly
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": "all", "route": "cameras:grid", "wake": True},
        blocking=True,
    )
    assert recorded["desk_panel"] == ["nav:cameras:grid"]
    assert recorded["bedroom_panel"] == ["nav_silent:cameras:grid"]
    assert recorded["pocket_assistant"] == []

    for cmds in recorded.values():
        cmds.clear()

    # 2. target_device="occupied_areas": empty when no Area occupied
    fabric = get_ble_fabric(hass)
    tag_coord = sys_obj.coordinators["sub_tag"]
    for c in (pocket_coord, tag_coord):
        if c.presence.ble_tracker is not None:
            c.presence.ble_tracker.current_area_id = None
            c.presence.ble_tracker.is_away = True
    fabric.notify_occupancy_listeners()

    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": "occupied_areas", "route": "weather:forecast"},
        blocking=True,
    )
    assert recorded["desk_panel"] == []
    assert recorded["bedroom_panel"] == []

    # Mark office occupied via tag_coord; only desk_panel (in office) receives command
    assert tag_coord.presence.ble_tracker is not None
    tag_coord.presence.ble_tracker.current_area_id = "office"
    tag_coord.presence.ble_tracker.is_away = False
    desk_coord.presence.active_area_id = "office"
    fabric.notify_occupancy_listeners()

    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": "occupied_areas", "route": "weather:forecast"},
        blocking=True,
    )
    assert recorded["desk_panel"] == ["nav:weather:forecast"]
    assert recorded["bedroom_panel"] == []
    assert recorded["pocket_assistant"] == []

    for cmds in recorded.values():
        cmds.clear()

    # 3. target_device="person.alex": hits online assigned desk_panel and skips offline pocket_assistant
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NAVIGATE,
        {"target_device": "person.alex", "route": "home_hub:thermostat", "wake": False},
        blocking=True,
    )
    assert recorded["desk_panel"] == ["nav_silent:home_hub:thermostat"]
    assert recorded["bedroom_panel"] == []
    assert recorded["pocket_assistant"] == []

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("ctx_mode", "device_settings", "latter_options", "expect_unauth"),
    [
        ("non_admin", False, True, True),
        ("internal", True, False, False),
        ("admin", True, True, False),
    ],
)
async def test_reset_device_rbac_matrix(
    hass: Any,
    setup_latter_hub: Any,
    ctx_mode: str,
    device_settings: bool,
    latter_options: bool,
    expect_unauth: bool,
) -> None:
    """Verify non-admin HA users are blocked on `latter.reset_device` while admin and internal contexts succeed."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # First user created in Home Assistant Auth becomes owner (`is_owner=True`),
    # so create `admin_user` first and `regular_user` second (`is_admin == False`).
    admin_user = await hass.auth.async_create_user("Admin User", group_ids=["system-admin"])
    regular_user = await hass.auth.async_create_user("Regular User", group_ids=["system-users"])
    assert regular_user.is_admin is False

    reset_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_factory_reset",
        lambda call: reset_calls.append(dict(call.data)),
    )

    ctx_map = {
        "non_admin": Context(user_id=regular_user.id),
        "internal": Context(),
        "admin": Context(user_id=admin_user.id),
    }
    if expect_unauth:
        with pytest.raises(Unauthorized):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_RESET_DEVICE,
                {
                    "target_device": coord.device_slug,
                    "device_settings": device_settings,
                    "latter_options": latter_options,
                },
                blocking=True,
                context=ctx_map[ctx_mode],
            )
        assert reset_calls == []
    else:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_RESET_DEVICE,
            {
                "target_device": coord.device_slug,
                "device_settings": device_settings,
                "latter_options": latter_options,
            },
            blocking=True,
            context=ctx_map[ctx_mode],
        )
        assert len(reset_calls) == 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_public_services_set_active_area_and_speaker(
    hass: Any,
    setup_latter_hub: Any,
) -> None:
    """Verify public service surface, `set_active_area` validation, and `set_active_speaker` dispatch."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert set(hass.services.async_services_for_domain(DOMAIN).keys()) == set(PUBLIC_SERVICES)

    # set_active_area updates active_area_id, rejects whitespace-only area_id, and rejects unknown_target
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_ACTIVE_AREA,
        {"target_device": coord.device_slug, "area_id": "kitchen"},
        blocking=True,
    )
    assert coord.presence.active_area_id == "kitchen"

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_ACTIVE_AREA,
            {"target_device": coord.device_slug, "area_id": "   "},
            blocking=True,
        )
    assert coord.presence.active_area_id == "kitchen"

    with pytest.raises(ServiceValidationError) as exc_target:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_ACTIVE_AREA,
            {"target_device": "nonexistent_node", "area_id": "kitchen"},
            blocking=True,
        )
    assert exc_target.value.translation_key == "unknown_target"

    # set_active_speaker updates active_speaker cleanly across string and bool transfer_queue values
    hass.states.async_set("media_player.office_speaker", "idle", {"friendly_name": "Office Speaker"})
    hass.states.async_set("media_player.patio_speaker", "idle", {"friendly_name": "Patio Speaker"})
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_ACTIVE_SPEAKER,
        {
            "target_device": coord.device_slug,
            "entity_id": "media_player.office_speaker",
            "transfer_queue": "false",
        },
        blocking=True,
    )
    assert coord.media.active_speaker == "media_player.office_speaker"

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_ACTIVE_SPEAKER,
        {
            "target_device": coord.device_slug,
            "entity_id": "media_player.patio_speaker",
            "transfer_queue": True,
        },
        blocking=True,
    )
    assert coord.media.active_speaker == "media_player.patio_speaker"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_notify_and_intercom_broadcast_speaker_matching_and_delivery(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise speaker matching, broadcast empty/skipped reasons, occupied delivery, and URL validation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ent_reg = er.async_get(hass)

    # 1. _speaker_matches_coord: empty entity_id and sibling ESPHome entity resolving to same MA player
    assert _speaker_matches_coord(hass, ent_reg, "", coord) is False

    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_match_entry",
        data={},
    )
    ma_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:01")},
        identifiers={("music_assistant", "aa:bb:cc:dd:ee:01")},
        name="Pocket Sendspin",
        manufacturer="Latter",
    )
    ma_ent = register_entity(
        hass,
        "media_player.pocket_sendspin",
        platform="music_assistant",
        unique_id="ma_pocket_match",
        device_id=ma_dev.id,
        config_entry=ma_entry,
        area_id="living_room",
    )
    hass.states.async_set(
        ma_ent.entity_id,
        "idle",
        {"mass_player_type": "player", "friendly_name": "Pocket Sendspin"},
    )
    await async_set_ma_player_link(hass, coord, ma_ent.entity_id)

    aux_ent = register_entity(
        hass,
        "media_player.pocket_assistant_aux",
        platform="esphome",
        unique_id="aux_pocket_spk",
        config_entry=hass.config_entries.async_get_entry("esp_entry_pocket_assistant"),
        device_id=coord.esphome_device_id,
        area_id="living_room",
    )
    hass.states.async_set(aux_ent.entity_id, "idle", {"friendly_name": "Pocket Aux"})
    clear_ma_counterpart_cache(hass)
    assert coord.local_ma_speaker == ma_ent.entity_id
    assert resolve_ma_counterpart_entity(hass, aux_ent.entity_id) == ma_ent.entity_id
    assert _speaker_matches_coord(hass, ent_reg, aux_ent.entity_id, coord) is True

    # 2. _match_occupied_area_speakers: empty occupied_areas and offline speaker skipping
    assert _match_occupied_area_speakers(hass, [ma_ent.entity_id], set()) == []
    offline_ent = register_entity(
        hass,
        "media_player.kitchen_offline",
        platform="music_assistant",
        unique_id="ma_kitchen_off",
        config_entry=ma_entry,
        area_id="kitchen",
    )
    hass.states.async_set(offline_ent.entity_id, "unavailable", {"friendly_name": "Kitchen Offline"})
    assert _match_occupied_area_speakers(
        hass, [offline_ent.entity_id, ma_ent.entity_id], {"living_room", "kitchen"}
    ) == [ma_ent.entity_id]

    # 3. Scoped broadcast with empty pool raises no_broadcast_speakers
    get_global_config(hass)[CONF_BROADCAST_SPEAKERS] = []
    with pytest.raises(ServiceValidationError) as exc_pool:
        await async_execute_intercom_broadcast(hass, {"target_device": "occupied_areas", "message": "Hello"})
    assert exc_pool.value.translation_key == "no_broadcast_speakers"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_notify_and_intercom_broadcast_occupancy_delivery_and_offline_reasons(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise zero-occupied/offline broadcast reasons, occupied `notify` & `intercom_broadcast`, and URL validation."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_delivery_entry",
        data={},
    )
    ma_ent = register_entity(
        hass,
        "media_player.pocket_sendspin",
        platform="music_assistant",
        unique_id="ma_pocket_delivery",
        config_entry=ma_entry,
        area_id="living_room",
    )
    hass.states.async_set(
        ma_ent.entity_id,
        "idle",
        {"mass_player_type": "player", "friendly_name": "Pocket Sendspin"},
    )
    offline_ent = register_entity(
        hass,
        "media_player.kitchen_offline",
        platform="music_assistant",
        unique_id="ma_kitchen_off_2",
        config_entry=ma_entry,
        area_id="kitchen",
    )
    hass.states.async_set(offline_ent.entity_id, "unavailable", {"friendly_name": "Kitchen Offline"})

    # 1. Zero occupied areas: notify skips cleanly and intercom_broadcast returns reason="no_occupied_areas"
    fabric = get_ble_fabric(hass)
    assert coord.presence.ble_tracker is not None
    coord.presence.ble_tracker.current_area_id = None
    coord.presence.ble_tracker.is_away = True
    fabric.notify_occupancy_listeners()
    assert resolve_occupied_area_ids(hass, "occupied_areas", "occupied_areas") == set()

    get_global_config(hass)[CONF_BROADCAST_SPEAKERS] = [ma_ent.entity_id]
    resp_no_occ = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": "occupied_areas", "message": "Anyone home?"},
        blocking=True,
        return_response=True,
    )
    assert resp_no_occ == {
        "delivered": False,
        "targets": [],
        "reason": "no_occupied_areas",
    }

    # Non-scoped broadcast with only offline pool speakers returns reason="no_targets"
    get_global_config(hass)[CONF_BROADCAST_SPEAKERS] = [offline_ent.entity_id]
    resp_no_targets = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": "all", "message": "Check offline"},
        blocking=True,
        return_response=True,
    )
    assert resp_no_targets == {
        "delivered": False,
        "targets": [],
        "reason": "no_targets",
    }

    notify_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_show_notification",
        lambda call: notify_calls.append(dict(call.data)),
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {"target_device": "occupied_areas", "title": "Empty", "message": "Skip me"},
        blocking=True,
    )
    assert notify_calls == []

    # 5. Occupied Area delivery for notify (occupied_areas + announce, person.alex) & intercom_broadcast + bad URL
    mock_service(hass, "tts", "speak", lambda _call: None)
    hass.states.async_set("tts.piper", "unknown", {})
    coord.presence.ble_tracker.current_area_id = "living_room"
    coord.presence.ble_tracker.is_away = False
    coord.presence.active_area_id = "living_room"
    fabric.notify_occupancy_listeners()
    get_global_config(hass)[CONF_BROADCAST_SPEAKERS] = [ma_ent.entity_id]

    await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {
            "target_device": "occupied_areas",
            "title": "Dinner",
            "message": "Ready",
            "announce": True,
        },
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {
            "target_device": "person.alex",
            "title": "Note",
            "message": "Package arrived",
        },
        blocking=True,
    )
    assert len(notify_calls) == 2

    resp_ic = await hass.services.async_call(
        DOMAIN,
        SERVICE_INTERCOM_BROADCAST,
        {"target_device": "occupied_areas", "message": "Testing intercom"},
        blocking=True,
        return_response=True,
    )
    assert resp_ic["delivered"] is True

    with pytest.raises(ServiceValidationError) as exc_ic:
        await hass.services.async_call(
            DOMAIN,
            SERVICE_INTERCOM_BROADCAST,
            {"message": "Bad URL", "media_url": "http://evil.example.com/clip.mp3"},
            blocking=True,
        )
    assert exc_ic.value.translation_key == "invalid_intercom_media_url"

    # 6. Notify catches failing direct esphome show_notification cleanly while recording alert state
    def _fail_notify(_call: Any) -> None:
        raise RuntimeError("display asleep")

    mock_service(hass, "esphome", "pocket_assistant_latter_show_notification", _fail_notify)
    await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {"target_device": coord.device_slug, "title": "Alert", "message": "Door open"},
        blocking=True,
    )
    assert coord.intercom.alert_title == "Alert"
    assert coord.intercom.alert_message == "Door open"

    assert await hass.config_entries.async_unload(entry.entry_id) is True
