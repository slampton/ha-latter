"""Comprehensive tests for the Latter Device Settings Audit (v3.0.0, STUDIO_REV = 54)."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from homeassistant.const import EntityCategory
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.latter.backup import (
    async_restore_backup_bundle,
    build_backup_bundle,
)
from custom_components.latter.const import (
    CONF_AREA_HANDOFF,
    CONF_BLE_AUTO_SWITCH,
    CONF_DOORBELL_REPLY_PHRASES,
    CONF_SECURITY_PIN_HASH,
    CONF_SYNC_DEVICE_AREA,
    DEFAULT_DOORBELL_REPLY_PHRASES,
    DOMAIN,
    STUDIO_REV,
)
from custom_components.latter.groups.device_groups import (
    resolve_effective_device_group,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.protocol_policy import (
    hash_security_pin,
    wrap_pin_code,
)
from custom_components.latter.protocol_specs import (
    GROUP_DRIFT_EXEMPT_KEYS,
    normalize_screensaver_brightness,
)
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_system_settings,
    system_settings_view,
)
from tests.helpers import call_ws, make_ws_connection

_TIER_A_ENTITIES: tuple[tuple[str, str], ...] = (
    ("select", "screensaver_mode"),
    ("select", "screensaver_style"),
    ("select", "auto_brightness_mode"),
    ("select", "accent_color"),
    ("select", "start_screen"),
    ("switch", "home_screen"),
    ("switch", "wake_screen_on_assist"),
    ("switch", "media_handoff"),
)

_TIER_B_ENTITIES: tuple[tuple[str, str], ...] = (
    ("select", "bedtime_display"),
    ("select", "music_auto_open"),
    ("select", "tap_to_wake"),
    ("select", "pickup_to_wake"),
    ("select", "clock_face"),
    ("switch", "ble_auto_switch"),
    ("switch", "voice_follows_me"),
    ("number", "bedtime_brightness"),
)


def test_normalize_screensaver_brightness_and_doorbell_phrases_cleaners() -> None:
    """Verify screensaver_brightness clamping and doorbell_reply_phrases max-32 cleaning."""
    assert normalize_screensaver_brightness(0) == 0
    assert normalize_screensaver_brightness(-5) == 0
    assert normalize_screensaver_brightness(1) == 1
    assert normalize_screensaver_brightness(4) == 4
    assert normalize_screensaver_brightness(12) == 12
    assert normalize_screensaver_brightness(140) == 100

    with pytest.raises(SettingsScopeError, match="at most 32"):
        clean_system_settings(
            {
                CONF_DOORBELL_REPLY_PHRASES: [
                    "  Be right out! ",
                    "",
                    "Be right out!",
                    *(f"Phrase {i}" for i in range(1, 35)),
                ]
            }
        )

    cleaned = clean_system_settings(
        {
            CONF_DOORBELL_REPLY_PHRASES: [
                "  Be right out! ",
                "",
                "Be right out!",
                *(f"Phrase {i}" for i in range(1, 32)),
            ]
        }
    )
    phrases = cleaned[CONF_DOORBELL_REPLY_PHRASES]
    assert len(phrases) == 32
    assert phrases[0] == "Be right out!"
    assert phrases[-1] == "Phrase 31"

    capped_view = system_settings_view(
        {CONF_DOORBELL_REPLY_PHRASES: [f"Phrase {i}" for i in range(1, 36)]}
    )
    assert len(capped_view["doorbell_reply_phrases"]) == 32

    default_view = system_settings_view({})
    assert default_view["doorbell_reply_phrases"] == list(DEFAULT_DOORBELL_REPLY_PHRASES)


async def test_sixteen_new_config_entities_gating_options_and_pruning(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify all 16 new EntityCategory.CONFIG entities, Tier A/B registry state, option filters, and capability pruning."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    slug = coord.device_slug
    ent_reg = er.async_get(hass)

    # All 8 Tier A entities are enabled by default and EntityCategory.CONFIG
    for domain, suffix in _TIER_A_ENTITIES:
        eid = f"{domain}.{slug}_{suffix}"
        reg_entry = ent_reg.async_get(eid)
        assert reg_entry is not None, f"Missing Tier A entity {eid}"
        assert reg_entry.disabled_by is None, f"Tier A entity {eid} should be enabled by default"
        assert reg_entry.entity_category == EntityCategory.CONFIG
        st = hass.states.get(eid)
        assert st is not None and st.state not in ("unavailable", "unknown")

    # All 8 Tier B entities exist in registry as disabled by default (Integration) and EntityCategory.CONFIG
    for domain, suffix in _TIER_B_ENTITIES:
        eid = f"{domain}.{slug}_{suffix}"
        reg_entry = ent_reg.async_get(eid)
        assert reg_entry is not None, f"Missing Tier B entity {eid}"
        assert reg_entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION, (
            f"Tier B entity {eid} should default disabled"
        )
        assert reg_entry.entity_category == EntityCategory.CONFIG

    # Enable Tier B entities and verify state + mutations work sleep-safely
    for domain, suffix in _TIER_B_ENTITIES:
        ent_reg.async_update_entity(f"{domain}.{slug}_{suffix}", disabled_by=None)
    await hass.config_entries.async_reload(_entry.entry_id)
    await hass.async_block_till_done()

    # Fetch reloaded coordinator
    reloaded_coord = next(iter(_entry.runtime_data.coordinators.values()))

    # D-090 lifted: both round and rectangular displays expose all 8 unified clock faces
    reloaded_coord.runtime.hello_manifest = {
        "w": 466,
        "h": 466,
        "shape": "circle",
        "display": 1,
        "touch": 1,
        "imu": 1,
        "mic": 1,
        "spk": 1,
        "battery": 1,
        "stationary": 0,
        "beacon": {"tx_power": -59},
    }
    reloaded_coord.async_update_listeners()
    await hass.async_block_till_done()
    cf_state = hass.states.get(f"select.{slug}_clock_face")
    assert cf_state is not None
    assert "chronograph" in cf_state.attributes["options"]

    reloaded_coord.runtime.hello_manifest = {
        "w": 480,
        "h": 480,
        "shape": "square",
        "display": 1,
        "touch": 1,
        "imu": 1,
        "mic": 1,
        "spk": 1,
        "battery": 1,
        "stationary": 0,
        "beacon": {"tx_power": -59},
    }
    reloaded_coord.async_update_listeners()
    await hass.async_block_till_done()
    cf_state_sq = hass.states.get(f"select.{slug}_clock_face")
    assert cf_state_sq is not None
    assert "chronograph" in cf_state_sq.attributes["options"]

    # Disabling home_screen filters "home" from start_screen options
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": f"switch.{slug}_home_screen"}, blocking=True
    )
    assert reloaded_coord.get_device_pref("home_screen_enabled") is False
    ss_state = hass.states.get(f"select.{slug}_start_screen")
    assert ss_state is not None
    assert "home" not in ss_state.attributes["options"]

    # Mutate Tier A select, Tier B number, and option switches
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{slug}_screensaver_style", "option": "aurora"},
        blocking=True,
    )
    assert reloaded_coord.get_device_pref("screensaver_style") == "aurora"

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": f"number.{slug}_bedtime_brightness", "value": 1},
        blocking=True,
    )
    assert reloaded_coord.get_device_pref("bedtime_brightness") == 1

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": f"number.{slug}_bedtime_brightness", "value": 75},
        blocking=True,
    )
    assert reloaded_coord.get_device_pref("bedtime_brightness") == 75

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": f"number.{slug}_bedtime_brightness", "value": 25},
        blocking=True,
    )
    assert reloaded_coord.get_device_pref("bedtime_brightness") == 25

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": f"switch.{slug}_media_handoff"}, blocking=True
    )
    assert bool(reloaded_coord.get_opt(CONF_AREA_HANDOFF)) is True

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": f"switch.{slug}_ble_auto_switch"}, blocking=True
    )
    assert bool(reloaded_coord.get_opt(CONF_BLE_AUTO_SWITCH)) is False

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": f"switch.{slug}_voice_follows_me"}, blocking=True
    )
    assert bool(reloaded_coord.get_opt(CONF_SYNC_DEVICE_AREA)) is False

    # Reconcile capability pruning: stationary wall panel with no IMU prunes roaming/IMU entities
    reloaded_coord.runtime.hello_manifest = {
        "v": 1,
        "w": 720,
        "h": 720,
        "shape": "square",
        "imu": 0,
        "battery": 0,
        "stationary": 1,
    }
    from custom_components.latter.coordinator.device_sync import reconcile_capability_entities

    reconcile_capability_entities(reloaded_coord)
    assert ent_reg.async_get(f"select.{slug}_pickup_to_wake") is None
    assert ent_reg.async_get(f"switch.{slug}_ble_auto_switch") is None
    assert ent_reg.async_get(f"switch.{slug}_voice_follows_me") is None
    assert ent_reg.async_get(f"switch.{slug}_wake_screen_on_assist") is not None
    assert ent_reg.async_get(f"select.{slug}_screensaver_mode") is not None


async def test_group_drift_exempt_keys_push_without_detaching(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify GROUP_DRIFT_EXEMPT_KEYS push on Group apply but never detach a Device to Custom."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    conn = make_ws_connection(hass)

    await call_ws(
        hass,
        conn,
        1,
        "latter/device/command",
        studio_rev=STUDIO_REV,
        subentry_id=coord.subentry_id,
        command="save_device_config",
        payload={"config": {"device_group": "handhelds"}},
    )
    assert conn.errors == []
    assert resolve_effective_device_group(hass, coord) == "handhelds"

    # Every drift-exempt key edited individually preserves group membership
    await coord.async_update_device_prefs(
        {
            "manual_brightness": 42,
            "day_brightness": 77,
            "night_brightness": 19,
            "bedtime_brightness": 10,
            "screensaver_brightness": 25,
            "alert_volume": 65,
        }
    )
    assert {"screensaver_brightness"} == set(GROUP_DRIFT_EXEMPT_KEYS)
    assert resolve_effective_device_group(hass, coord) == "handhelds"


async def test_verify_settings_pin_rpc_ok_denied_locked_and_no_pin(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify verify_settings_pin RPC emits settings_unlock:<ok|denied|locked|no_pin> cleanly."""
    _entry, sys_obj, coord = await setup_latter_hub(hass)
    sent_cmds: list[str] = []

    async def _capture_cmd(cmd: str, **_kwargs: Any) -> bool:
        sent_cmds.append(cmd)
        return True

    coord.async_send_device_command = AsyncMock(side_effect=_capture_cmd)  # type: ignore[method-assign]

    # 1. No PIN configured -> settings_unlock:no_pin
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, "verify_settings_pin", {"code": "1234"}
    )
    assert sent_cmds[-1] == "settings_unlock:no_pin"

    # 2. Configure Device PIN and mint session key -> valid wrapped PIN returns ok
    pin_hash = hash_security_pin("2468")
    coord.update_device_config({**coord.device_data, CONF_SECURITY_PIN_HASH: pin_hash})
    assert coord.transport.refresh_pin_session_key() is True
    nonce = 0

    def _wrap(pin: str) -> str:
        nonlocal nonce
        nonce += 1
        return wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            nonce,
            "system.settings",
            "unlock",
            pin,
        )

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, "verify_settings_pin", {"code": _wrap("2468")}
    )
    assert sent_cmds[-1] == "settings_unlock:ok"

    # 3. Wrong wrapped PIN returns denied, and repeated failures trigger locked
    for _ in range(4):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord, "verify_settings_pin", {"code": _wrap("9999")}
        )
        assert sent_cmds[-1] == "settings_unlock:denied"
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, "verify_settings_pin", {"code": _wrap("9999")}
    )
    assert sent_cmds[-1] == "settings_unlock:locked"


async def test_dnd_allow_critical_and_doorbell_reply_phrases_wire_and_backup(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify dnd_allow_critical suppression in latter.notify and doorbell_reply_phrases packing & backup."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    conn = make_ws_connection(hass)

    # Save custom doorbell reply phrases and verify cameras[7] + backup export/restore
    custom_phrases = ["Coming right out!", "Leave on bench"]
    await call_ws(
        hass,
        conn,
        10,
        "latter/system/command",
        studio_rev=STUDIO_REV,
        command="save_system_config",
        payload={"config": {CONF_DOORBELL_REPLY_PHRASES: custom_phrases}},
    )
    assert conn.errors == []
    assert get_global_config(hass)[CONF_DOORBELL_REPLY_PHRASES] == custom_phrases

    coord.invalidate_domains("cameras_catalog")
    _st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
    cam_d = json.loads(cam_attrs["frames"][0])["d"]
    assert "Coming right out!" in cam_d["doorbell_reply_phrases"]
    assert "Leave on bench" in cam_d["doorbell_reply_phrases"]

    bundle = build_backup_bundle(hass, "system", [coord])
    assert bundle["global_config"][CONF_DOORBELL_REPLY_PHRASES] == custom_phrases
    restored = await async_restore_backup_bundle(hass, bundle, [coord])
    assert restored["scope"] == "system"
    assert get_global_config(hass)[CONF_DOORBELL_REPLY_PHRASES] == custom_phrases

    # Verify dnd_allow_critical=False suppresses non-doorbell critical alerts during DND
    coord.intercom.async_dispatch_notification = MagicMock(return_value=True)  # type: ignore[method-assign]
    await coord.async_update_device_prefs(
        {"do_not_disturb": True, "dnd_allow_critical": False}
    )
    await hass.services.async_call(
        DOMAIN,
        "notify",
        {
            "target_device": coord.device_slug,
            "title": "Water Leak",
            "message": "Basement sensor wet",
            "priority": "critical",
        },
        blocking=True,
    )
    assert coord.intercom.async_dispatch_notification.call_count == 0

    # Enabling dnd_allow_critical=True delivers critical alert despite DND
    await coord.async_update_device_prefs({"dnd_allow_critical": True})
    await hass.services.async_call(
        DOMAIN,
        "notify",
        {
            "target_device": coord.device_slug,
            "title": "Water Leak",
            "message": "Basement sensor wet",
            "priority": "critical",
        },
        blocking=True,
    )
    assert coord.intercom.async_dispatch_notification.call_count == 1


async def test_system_backup_restore_ble_tag_first_refreshes_shared_feeds_once(
    hass: Any, setup_latter_hub: Any
) -> None:
    """System restore with a BLE tag first still refreshes weather/calendar feeds once via sys_obj."""
    entry, sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, with_ble_tag=True
    )
    tag_coord = sys_obj.coordinators["sub_tag"]
    bundle = build_backup_bundle(hass, "system", [tag_coord, coord])

    sys_obj.async_refresh_weather_forecast = AsyncMock()
    sys_obj.async_refresh_calendar_agenda = AsyncMock()
    tag_coord.prefs.async_on_global_config_updated = AsyncMock()
    coord.prefs.async_on_global_config_updated = AsyncMock()

    res = await async_restore_backup_bundle(hass, bundle, [tag_coord, coord])
    assert res["scope"] == "system"
    assert sys_obj.async_refresh_weather_forecast.await_count == 1
    assert sys_obj.async_refresh_calendar_agenda.await_count == 1
    assert coord.prefs.async_on_global_config_updated.await_count == 1
    assert tag_coord.prefs.async_on_global_config_updated.await_count == 1
    assert (
        coord.prefs.async_on_global_config_updated.call_args.kwargs[
            "skip_shared_feed_refresh"
        ]
        is True
    )
    assert await hass.config_entries.async_unload(entry.entry_id) is True
