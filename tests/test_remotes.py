"""Pure-unit async tests for `remotes.py` platform maps, volume parity, telemetry, and listener tracking."""

from __future__ import annotations

from collections.abc import Callable
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.const import STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, State
from homeassistant.helpers import area_registry as ar, entity_registry as er
import pytest

from custom_components.latter.areas import telemetry as telemetry_mod
from custom_components.latter.const import (
    CONF_DEVICE_REMOTE_GROUP,
    CONF_REMOTE_GROUPS,
    CONF_REMOTES_LIST,
    CONF_VOLUME_OVERRIDES,
)
from custom_components.latter.coordinator.runtime import apply_stored_runtime, build_persisted_snapshot
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.media.volume_control import (
    VOLUME_MUTE_FLAG,
    VOLUME_SET_FLAG,
    VOLUME_STEP_FLAG,
)
from custom_components.latter.protocol_codec import DomainPayloadPacker
from custom_components.latter.remotes import (
    REM_CAP_TEXT_INPUT,
    REM_VOL_HALF_STEP,
    REM_VOL_HAS_LEVEL,
    REM_VOL_MUTE,
    REM_VOL_SET,
    REM_VOL_STEP,
    _resolve_slot_platform,
    async_execute_remote_action,
    build_remote_catalog_payload,
    build_remote_live_payload,
    resolve_effective_remote_entities,
    resolve_remote_slot_pair,
)
from tests.helpers import mock_service, register_device, register_entity


def _make_fake_hass(
    states: dict[str, State] | None = None,
    *,
    services: set[tuple[str, str]] | None = None,
) -> SimpleNamespace:
    state_map = dict(states or {})
    svc_set = set(services or set())
    calls: list[tuple[str, str, dict[str, Any]]] = []

    async def _async_call(
        domain: str,
        service: str,
        service_data: dict[str, Any] | None = None,
        *,
        blocking: bool = False,
    ) -> None:
        _ = blocking
        calls.append((domain, service, dict(service_data or {})))

    return SimpleNamespace(
        states=SimpleNamespace(get=lambda eid: state_map.get(eid), _map=state_map),
        services=SimpleNamespace(
            async_call=AsyncMock(side_effect=_async_call),
            has_service=lambda dom, svc: (dom, svc) in svc_set,
        ),
        data={},
        _calls=calls,
    )


def _make_fake_coord(
    hass: SimpleNamespace,
    slots: list[dict[str, str]],
    *,
    active_slot: int = 1,
    volume_overrides: dict[str, str] | None = None,
) -> SimpleNamespace:
    packer = DomainPayloadPacker(epoch=12345)
    domain_payloads: dict[str, Any] = {
        "remote_catalog": None,
        "remote_live": None,
        "area_telemetry": None,
        "active_media": None,
    }
    domain_cache = SimpleNamespace(
        get_payload=lambda dom: domain_payloads.get(dom),
        set_payload=lambda dom, val, rev=None: domain_payloads.__setitem__(dom, val),
        clear=lambda *doms: [domain_payloads.__setitem__(d, None) for d in doms],
    )
    media = SimpleNamespace(
        active_remote_slot=active_slot,
        get_remote_slots=lambda: slots,
        active_speaker="",
        remote_session_active=False,
    )
    prefs = SimpleNamespace(
        volume_overrides=dict(volume_overrides or {}),
        alarm_entities=(),
        thermostat_entities=(),
        lock_entities=(),
        garage_entities=(),
        vacuum_entities=(),
        dock_items=(),
        pinned_items=(),
    )
    presence = SimpleNamespace(
        active_area_id="",
        replace_area_listener_unsubs=MagicMock(),
        replace_area_debounce_unsub=MagicMock(),
        on_area_changed_push_slots=None,
    )
    transport = SimpleNamespace(
        packer=packer,
        pack_domain_payload=packer.pack,
        pack_remote_catalog_frames=packer.pack_remote_catalog,
    )
    coord = SimpleNamespace(
        hass=hass,
        device_slug="test_remote",
        media=media,
        prefs=prefs,
        presence=presence,
        domain_cache=domain_cache,
        transport=transport,
        schedule_persist_runtime_state=MagicMock(),
        async_notify_listeners=MagicMock(),
        schedule_debounced_notify=MagicMock(),
        invalidate_domains=MagicMock(),
    )
    domain_cache.get_remote_catalog_payload = lambda: build_remote_catalog_payload(coord)
    return coord


@pytest.mark.parametrize(
    ("platform", "remote_ent", "mp_ent", "services", "action", "cmd", "expected_call"),
    [
        # 1. androidtv_remote
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "command",
            "back",
            ("remote", "send_command", {"entity_id": "remote.shield", "command": "BACK"}),
        ),
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "command",
            "home",
            ("remote", "send_command", {"entity_id": "remote.shield", "command": "HOME"}),
        ),
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.shield", "command": "MENU"}),
        ),
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "command",
            "select",
            ("remote", "send_command", {"entity_id": "remote.shield", "command": "DPAD_CENTER"}),
        ),
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "long_press",
            "select",
            (
                "remote",
                "send_command",
                {"entity_id": "remote.shield", "command": "DPAD_CENTER", "hold_secs": 0.6},
            ),
        ),
        # 2. androidtv / firetv (with remote.* and ADB fallback)
        (
            "androidtv",
            "remote.atv_adb",
            "media_player.atv_adb",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.atv_adb", "command": "MENU"}),
        ),
        (
            "firetv",
            "",
            "media_player.fire_tv",
            {("androidtv", "adb_command")},
            "command",
            "menu",
            (
                "androidtv",
                "adb_command",
                {"entity_id": "media_player.fire_tv", "command": "input keyevent 82"},
            ),
        ),
        (
            "firetv",
            "",
            "media_player.fire_tv",
            {("androidtv", "adb_command")},
            "long_press",
            "select",
            (
                "androidtv",
                "adb_command",
                {"entity_id": "media_player.fire_tv", "command": "input keyevent --longpress 23"},
            ),
        ),
        # 3. braviatv (IRCC — NOT Android TV!)
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            set(),
            "command",
            "back",
            ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Return"}),
        ),
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            set(),
            "command",
            "home",
            ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Home"}),
        ),
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Options"}),
        ),
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            set(),
            "command",
            "select",
            ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Confirm"}),
        ),
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            set(),
            "long_press",
            "up",
            (
                "remote",
                "send_command",
                {"entity_id": "remote.bravia", "command": "Up", "hold_secs": 0.6},
            ),
        ),
        # 4. apple_tv
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            set(),
            "command",
            "back",
            ("remote", "send_command", {"entity_id": "remote.atv", "command": "menu"}),
        ),
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.atv", "command": "top_menu"}),
        ),
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            set(),
            "command",
            "home",
            ("remote", "send_command", {"entity_id": "remote.atv", "command": "home"}),
        ),
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            set(),
            "long_press",
            "home",
            (
                "remote",
                "send_command",
                {"entity_id": "remote.atv", "command": "home_hold", "hold_secs": 1.0},
            ),
        ),
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            set(),
            "long_press",
            "select",
            (
                "remote",
                "send_command",
                {"entity_id": "remote.atv", "command": "select", "hold_secs": 0.6},
            ),
        ),
        # 5. webostv
        (
            "webostv",
            "",
            "media_player.lg_tv",
            {("webostv", "button")},
            "command",
            "menu",
            ("webostv", "button", {"entity_id": "media_player.lg_tv", "button": "MENU"}),
        ),
        (
            "webostv",
            "",
            "media_player.lg_tv",
            {("webostv", "button")},
            "command",
            "select",
            ("webostv", "button", {"entity_id": "media_player.lg_tv", "button": "ENTER"}),
        ),
        # 6. denonavr
        (
            "denonavr",
            "",
            "media_player.denon",
            {("denonavr", "get_command")},
            "command",
            "home",
            (
                "denonavr",
                "get_command",
                {"entity_id": "media_player.denon", "command": "/goform/formiPhoneAppDirect.xml?MNMEN%20ON"},
            ),
        ),
        (
            "denonavr",
            "",
            "media_player.denon",
            {("denonavr", "get_command")},
            "command",
            "menu",
            (
                "denonavr",
                "get_command",
                {"entity_id": "media_player.denon", "command": "/goform/formiPhoneAppDirect.xml?MNOPT"},
            ),
        ),
        # 7. roku
        (
            "roku",
            "remote.roku",
            "media_player.roku",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.roku", "command": "info"}),
        ),
        (
            "roku",
            "remote.roku",
            "media_player.roku",
            set(),
            "long_press",
            "back",
            (
                "remote",
                "send_command",
                {"entity_id": "remote.roku", "command": "back", "hold_secs": 0.6},
            ),
        ),
        # 8. samsungtv
        (
            "samsungtv",
            "remote.samsung",
            "media_player.samsung",
            set(),
            "command",
            "back",
            ("remote", "send_command", {"entity_id": "remote.samsung", "command": "KEY_RETURN"}),
        ),
        (
            "samsungtv",
            "remote.samsung",
            "media_player.samsung",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.samsung", "command": "KEY_MENU"}),
        ),
        (
            "samsungtv",
            "remote.samsung",
            "media_player.samsung",
            set(),
            "long_press",
            "select",
            (
                "remote",
                "send_command",
                {"entity_id": "remote.samsung", "command": "KEY_ENTER", "hold_secs": 0.6},
            ),
        ),
        # 9. kodi
        (
            "kodi",
            "",
            "media_player.kodi",
            {("kodi", "call_method")},
            "command",
            "menu",
            (
                "kodi",
                "call_method",
                {"entity_id": "media_player.kodi", "method": "Input.ContextMenu"},
            ),
        ),
        (
            "kodi",
            "",
            "media_player.kodi",
            {("kodi", "call_method")},
            "command",
            "Input.ShowOSD",
            (
                "kodi",
                "call_method",
                {"entity_id": "media_player.kodi", "method": "Input.ShowOSD"},
            ),
        ),
        # 10. generic remote.*
        (
            "harmony",
            "remote.harmony",
            "",
            set(),
            "command",
            "menu",
            ("remote", "send_command", {"entity_id": "remote.harmony", "command": "menu"}),
        ),
    ],
)
async def test_all_ten_platform_command_maps(
    platform: str,
    remote_ent: str,
    mp_ent: str,
    services: set[tuple[str, str]],
    action: str,
    cmd: str,
    expected_call: tuple[str, str, dict[str, Any]],
) -> None:
    """Verify nav/menu/back/home/long_press command mapping across all 10 platforms."""
    hass = _make_fake_hass(services=services)
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Test Device",
                "remote_entity": remote_ent,
                "media_player_entity": mp_ent,
                "area_id": "living_room",
                "state": "on",
                "platform": platform,
            }
        ],
    )
    await async_execute_remote_action(hass, coord, slot=1, action=action, command=cmd)
    assert hass._calls == [expected_call]


async def test_remote_volume_parity_set_guards_and_platform_fallback() -> None:
    """Cover volume_set, VOLUME_SET-only step, number guards, and platform remote.* fallback."""
    states = {
        "media_player.avr": State(
            "media_player.avr",
            "on",
            {
                "friendly_name": "Marantz AVR",
                "volume_level": 0.40,
                "is_volume_muted": False,
                "supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG,
            },
        ),
        "media_player.lineout": State(
            "media_player.lineout",
            "playing",
            {"friendly_name": "Line Out", "supported_features": 0},
        ),
        "number.avr_vol": State("number.avr_vol", "30", {"min": 0, "max": 100, "step": 5}),
        "number.unavail_vol": State("number.unavail_vol", STATE_UNAVAILABLE, {"min": 0, "max": 100}),
        "number.bad_bounds": State("number.bad_bounds", "50", {"min": 100, "max": 10}),
    }
    hass = _make_fake_hass(states)

    # 1. VOLUME_SET-only AVR: volume_set (clamped), volume_up via ±0.05 fallback, volume_mute
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Marantz",
                "remote_entity": "media_player.avr",
                "media_player_entity": "media_player.avr",
                "area_id": "living_room",
                "state": "on",
                "platform": "denonavr",
            }
        ],
    )
    await async_execute_remote_action(hass, coord, slot=1, action="volume_set", volume_level=64.0)
    await async_execute_remote_action(hass, coord, slot=1, action="volume_set", volume_level=125.0)
    await async_execute_remote_action(hass, coord, slot=1, action="volume_set", volume_level=-1.0)
    await async_execute_remote_action(hass, coord, slot=1, action="volume_up")
    await async_execute_remote_action(hass, coord, slot=1, action="volume_mute")
    assert hass._calls == [
        ("media_player", "volume_set", {"entity_id": "media_player.avr", "volume_level": 0.64}),
        ("media_player", "volume_set", {"entity_id": "media_player.avr", "volume_level": 1.0}),
        ("media_player", "volume_set", {"entity_id": "media_player.avr", "volume_level": 0.45}),
        ("media_player", "volume_mute", {"entity_id": "media_player.avr", "is_volume_muted": True}),
    ]

    # 2. number.* override: volume_set succeeds, unavailable/bad-bounds guarded against 50.0 fallback!
    hass._calls.clear()
    coord_num = _make_fake_coord(
        hass,
        [
            {
                "name": "Shield",
                "remote_entity": "remote.shield",
                "media_player_entity": "media_player.lineout",
                "area_id": "living_room",
                "state": "on",
                "platform": "androidtv_remote",
            }
        ],
        volume_overrides={"media_player.lineout": "number.avr_vol"},
    )
    await async_execute_remote_action(hass, coord_num, slot=1, action="volume_set", volume_level=72.0)
    assert hass._calls == [("number", "set_value", {"entity_id": "number.avr_vol", "value": 72.0})]

    hass._calls.clear()
    for bad_num in ("number.unavail_vol", "number.bad_bounds"):
        coord_num.prefs.volume_overrides = {"media_player.lineout": bad_num}
        await async_execute_remote_action(hass, coord_num, slot=1, action="volume_set", volume_level=55.0)
    assert hass._calls == []

    # 3. Platform remote.* fallback for volume_up/down/mute (and volume_set NEVER falls back to remote.*)
    for plat, rem_ent, expected_mute in (
        ("braviatv", "remote.bravia", "Mute"),
        ("samsungtv", "remote.samsung", "KEY_MUTE"),
        ("roku", "remote.roku", "volume_mute"),
        ("apple_tv", "remote.atv", None),
    ):
        hass._calls.clear()
        c_plat = _make_fake_coord(
            hass,
            [
                {
                    "name": plat,
                    "remote_entity": rem_ent,
                    "media_player_entity": "media_player.lineout",
                    "area_id": "living_room",
                    "state": "on",
                    "platform": plat,
                }
            ],
        )
        await async_execute_remote_action(hass, c_plat, slot=1, action="volume_set", volume_level=50.0)
        assert hass._calls == []
        await async_execute_remote_action(hass, c_plat, slot=1, action="volume_mute")
        if expected_mute is None:
            assert hass._calls == []
        else:
            assert hass._calls == [("remote", "send_command", {"entity_id": rem_ent, "command": expected_mute})]


async def test_build_remote_config_payload_live_volume_telemetry_and_caps() -> None:
    """Verify live vol_target_name, vol_pct, vol_muted, vol_caps, and Protocol v1 wire packing."""
    states = {
        "media_player.avr": State(
            "media_player.avr",
            "on",
            {
                "friendly_name": "Marantz AVR",
                "volume_level": 0.65,
                "is_volume_muted": True,
                "supported_features": VOLUME_SET_FLAG | VOLUME_STEP_FLAG | VOLUME_MUTE_FLAG,
            },
        ),
        "media_player.sonos": State(
            "media_player.sonos",
            "idle",
            {
                "friendly_name": "Sonos Beam",
                "volume_level": 0.30,
                "is_volume_muted": False,
                "supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG,
            },
        ),
        "media_player.lineout": State(
            "media_player.lineout",
            "playing",
            {"friendly_name": "Shield", "supported_features": 0},
        ),
        "number.amp_gain": State(
            "number.amp_gain",
            "25",
            {"friendly_name": "Amp Gain Master", "min": 0, "max": 50},
        ),
        "number.offline_gain": State(
            "number.offline_gain",
            STATE_UNKNOWN,
            {"friendly_name": "Offline Gain", "min": 0, "max": 100},
        ),
    }
    hass = _make_fake_hass(states)

    # 1. Empty slots -> zeros/None
    coord_empty = _make_fake_coord(hass, [])
    st_empty, attrs_empty = build_remote_live_payload(coord_empty)
    assert st_empty is None
    assert attrs_empty["vol_target_name"] == ""
    assert attrs_empty["vol_pct"] is None
    assert attrs_empty["vol_muted"] is False
    assert attrs_empty["vol_caps"] == 0

    # 2. Full AVR -> caps = 15 (SET|STEP|MUTE|HAS_LEVEL)
    coord_avr = _make_fake_coord(
        hass,
        [
            {
                "name": "Marantz AVR",
                "remote_entity": "media_player.avr",
                "media_player_entity": "media_player.avr",
                "area_id": "living_room",
                "state": "on",
                "platform": "denonavr",
            }
        ],
    )
    st_avr, attrs_avr = build_remote_live_payload(coord_avr)
    assert st_avr == "Marantz AVR"
    assert attrs_avr["vol_target_name"] == "Marantz AVR"
    assert attrs_avr["vol_pct"] == 65
    assert attrs_avr["vol_muted"] is True
    assert attrs_avr["vol_caps"] == (REM_VOL_SET | REM_VOL_STEP | REM_VOL_MUTE | REM_VOL_HAS_LEVEL)
    wire_d = json.loads(attrs_avr["payload"])["d"]
    assert (
        wire_d["vol_target_name"],
        wire_d["vol_pct"],
        wire_d["vol_muted"],
        wire_d["vol_caps"],
    ) == ("Marantz AVR", 65, True, 15)

    # 3. VOLUME_SET + MUTE only -> caps = 13
    coord_sonos = _make_fake_coord(
        hass,
        [
            {
                "name": "Sonos",
                "remote_entity": "media_player.sonos",
                "media_player_entity": "media_player.sonos",
                "area_id": "living_room",
                "state": "idle",
                "platform": "sonos",
            }
        ],
    )
    _, attrs_sonos = build_remote_live_payload(coord_sonos)
    assert attrs_sonos["vol_caps"] == 13
    assert attrs_sonos["vol_pct"] == 30

    # 4. number.* override -> normalized pct (25/50 = 50%), caps = 11, override friendly name
    coord_num = _make_fake_coord(
        hass,
        [
            {
                "name": "Shield",
                "remote_entity": "remote.shield",
                "media_player_entity": "media_player.lineout",
                "area_id": "living_room",
                "state": "on",
                "platform": "androidtv_remote",
            }
        ],
        volume_overrides={"media_player.lineout": "number.amp_gain"},
    )
    _, attrs_num = build_remote_live_payload(coord_num)
    assert attrs_num["vol_target_name"] == "Amp Gain Master"
    assert attrs_num["vol_pct"] == 50
    assert attrs_num["vol_muted"] is False
    assert attrs_num["vol_caps"] == 11

    # 5. Unavailable override -> caps = 0 (does NOT fall back to remote.*)
    coord_num.domain_cache.clear("remote_live")
    coord_num.prefs.volume_overrides = {"media_player.lineout": "number.offline_gain"}
    _, attrs_unavail = build_remote_live_payload(coord_num)
    assert attrs_unavail["vol_target_name"] == "Offline Gain"
    assert attrs_unavail["vol_pct"] is None
    assert attrs_unavail["vol_caps"] == 0

    # 6. media_player sf=0 without override falls back to remote.* caps (6 vs Apple TV 2)
    coord_fb = _make_fake_coord(
        hass,
        [
            {
                "name": "Apple TV",
                "remote_entity": "remote.atv",
                "media_player_entity": "media_player.lineout",
                "area_id": "living_room",
                "state": "on",
                "platform": "apple_tv",
            }
        ],
    )
    _, attrs_atv = build_remote_live_payload(coord_fb)
    assert attrs_atv["vol_caps"] == REM_VOL_STEP
    assert attrs_atv["vol_pct"] is None

    coord_fb.domain_cache.clear("remote_live")
    coord_fb.media.get_remote_slots()[0]["platform"] = "androidtv_remote"
    _, attrs_shield = build_remote_live_payload(coord_fb)
    assert attrs_shield["vol_caps"] == (REM_VOL_STEP | REM_VOL_MUTE)


async def test_resolve_slot_platform_fallback() -> None:
    """Verify _resolve_slot_platform checks explicit platform then entity registry."""
    hass = _make_fake_hass()
    assert _resolve_slot_platform(hass, {"platform": "BraviaTV", "remote_entity": "", "media_player_entity": ""}) == "braviatv"
    fake_reg = SimpleNamespace(
        async_get=lambda eid: SimpleNamespace(platform="samsungtv") if eid == "remote.sam" else None
    )
    with patch("custom_components.latter.remotes.er.async_get", return_value=fake_reg):
        assert _resolve_slot_platform(
            hass,
            {"platform": "", "remote_entity": "remote.sam", "media_player_entity": ""},
        ) == "samsungtv"


async def test_telemetry_bind_remotes_tracks_volume_override_targets() -> None:
    """Verify bind_coordinator_area_listeners subscribes remotes_unsub to resolved volume_overrides targets."""
    hass = _make_fake_hass()
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Shield",
                "remote_entity": "remote.shield",
                "media_player_entity": "media_player.shield",
                "area_id": "living_room",
                "state": "on",
                "platform": "androidtv_remote",
            }
        ],
        volume_overrides={"media_player.shield": "media_player.marantz_avr"},
    )
    tracked_calls: list[tuple[list[str], Callable[[Event[Any]], None]]] = []

    def _fake_track(_hass: Any, entities: Any, cb: Callable[[Event[Any]], None]) -> Callable[[], None]:
        tracked_calls.append((list(entities), cb))
        return lambda: None

    with (
        patch.object(telemetry_mod, "_build_active_area_listener", return_value=None),
        patch.object(telemetry_mod, "_build_shortcuts_listener", return_value=None),
        patch.object(telemetry_mod, "async_track_state_change_event", side_effect=_fake_track),
    ):
        telemetry_mod.bind_coordinator_area_listeners(coord)

    assert len(tracked_calls) == 1
    tracked_entities, on_remote_event = tracked_calls[0]
    assert tracked_entities == ["remote.shield", "media_player.shield", "media_player.marantz_avr"]

    # Media-position-only tick is ignored
    coord.cached_remote_live_payload = (1.0, ("Shield", {}))
    on_remote_event(
        Event(
            "state_changed",
            {
                "entity_id": "media_player.marantz_avr",
                "old_state": State("media_player.marantz_avr", "playing", {"media_position": 10}),
                "new_state": State("media_player.marantz_avr", "playing", {"media_position": 11}),
            },
        )
    )
    assert coord.cached_remote_live_payload is not None
    coord.schedule_debounced_notify.assert_not_called()

    # Volume change on override target invalidates remote_live and pushes immediately
    on_remote_event(
        Event(
            "state_changed",
            {
                "entity_id": "media_player.marantz_avr",
                "old_state": State("media_player.marantz_avr", "on", {"volume_level": 0.40}),
                "new_state": State("media_player.marantz_avr", "on", {"volume_level": 0.55}),
            },
        )
    )
    coord.invalidate_domains.assert_called_once_with(
        "remote_live", persist=False, immediate=True
    )
    coord.schedule_debounced_notify.assert_not_called()

    # Non-volume state change still clears cache and schedules debounced notify
    on_remote_event(
        Event(
            "state_changed",
            {
                "entity_id": "media_player.marantz_avr",
                "old_state": State("media_player.marantz_avr", "off", {"volume_level": 0.55}),
                "new_state": State("media_player.marantz_avr", "on", {"volume_level": 0.55}),
            },
        )
    )
    assert coord.domain_cache.get_payload("remote_live") is None
    coord.schedule_debounced_notify.assert_called_once()


async def test_volume_override_unavailable_invalid_and_mute_never_falls_back() -> None:
    """Unavailable/invalid overrides emit zero calls across all volume actions; valid number.* never falls back on mute."""
    states = {
        "media_player.tv": State(
            "media_player.tv", "on", {"friendly_name": "Sony TV", "supported_features": 0}
        ),
        "media_player.avr_unavail": State(
            "media_player.avr_unavail",
            STATE_UNAVAILABLE,
            {"friendly_name": "AVR Offline", "supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG},
        ),
        "media_player.avr_unknown": State(
            "media_player.avr_unknown",
            STATE_UNKNOWN,
            {"friendly_name": "AVR Unknown", "supported_features": VOLUME_SET_FLAG | VOLUME_STEP_FLAG},
        ),
        "number.avr_vol": State(
            "number.avr_vol", "40", {"friendly_name": "AVR Vol", "min": 0, "max": 100, "step": 5}
        ),
        "number.unavail_vol": State(
            "number.unavail_vol", STATE_UNAVAILABLE, {"friendly_name": "Unavail Vol", "min": 0, "max": 100}
        ),
        "number.bad_bounds": State(
            "number.bad_bounds", "50", {"friendly_name": "Bad Bounds", "min": 100, "max": 10}
        ),
        "input_number.unavail_vol": State(
            "input_number.unavail_vol", STATE_UNKNOWN, {"friendly_name": "Input Unavail", "min": 0, "max": 100}
        ),
        "light.lamp": State("light.lamp", "on", {"friendly_name": "Lamp"}),
    }
    hass = _make_fake_hass(states)
    slot = {
        "name": "Bravia",
        "remote_entity": "remote.bravia",
        "media_player_entity": "media_player.tv",
        "area_id": "living_room",
        "state": "on",
        "platform": "braviatv",
    }

    fake_reg = SimpleNamespace(async_get=lambda _eid: None)
    with patch("custom_components.latter.remotes.er.async_get", return_value=fake_reg):
        for bad_override in (
            "number.unavail_vol",
            "number.bad_bounds",
            "number.missing_vol",
            "input_number.unavail_vol",
            "media_player.avr_unavail",
            "media_player.avr_unknown",
            "media_player.avr_missing",
            "light.lamp",
            "switch.missing_vol",
        ):
            hass._calls.clear()
            coord = _make_fake_coord(hass, [slot], volume_overrides={"media_player.tv": bad_override})
            assert build_remote_live_payload(coord)[1]["vol_caps"] == 0
            await async_execute_remote_action(hass, coord, slot=1, action="volume_set", volume_level=50.0)
            await async_execute_remote_action(hass, coord, slot=1, action="volume_up")
            await async_execute_remote_action(hass, coord, slot=1, action="volume_down")
            await async_execute_remote_action(hass, coord, slot=1, action="volume_mute")
            assert hass._calls == [], f"Unexpected service calls for override {bad_override}: {hass._calls}"

    # Valid number.* override (vol_caps = 11): volume_mute must NOT fall back to remote.bravia Mute
    hass._calls.clear()
    coord_num = _make_fake_coord(hass, [slot], volume_overrides={"media_player.tv": "number.avr_vol"})
    assert build_remote_live_payload(coord_num)[1]["vol_caps"] == (
        REM_VOL_SET | REM_VOL_STEP | REM_VOL_HAS_LEVEL
    )
    await async_execute_remote_action(hass, coord_num, slot=1, action="volume_mute")
    assert hass._calls == []


async def test_volume_set_rejects_non_numeric_and_bool_levels() -> None:
    """Direct Python calls with bool or non-numeric volume_level safely reject without TypeError."""
    states = {
        "media_player.avr": State(
            "media_player.avr",
            "on",
            {"friendly_name": "Marantz AVR", "volume_level": 0.40, "supported_features": VOLUME_SET_FLAG},
        ),
    }
    hass = _make_fake_hass(states)
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Marantz",
                "remote_entity": "media_player.avr",
                "media_player_entity": "media_player.avr",
                "area_id": "living_room",
                "state": "on",
                "platform": "denonavr",
            }
        ],
    )
    for bad_level in ("abc", True, False, float("nan"), float("inf"), float("-inf"), -0.1, None):
        bad_kw: dict[str, Any] = {"volume_level": bad_level}
        await async_execute_remote_action(hass, coord, slot=1, action="volume_set", **bad_kw)
    assert hass._calls == []


@pytest.mark.parametrize(
    ("mp_state", "supported_features"),
    [
        (STATE_UNAVAILABLE, 0),
        (STATE_UNAVAILABLE, VOLUME_SET_FLAG | VOLUME_MUTE_FLAG | VOLUME_STEP_FLAG),
        (STATE_UNAVAILABLE, None),
        (STATE_UNKNOWN, 0),
        (STATE_UNKNOWN, VOLUME_SET_FLAG | VOLUME_MUTE_FLAG | VOLUME_STEP_FLAG),
        (STATE_UNKNOWN, None),
        (None, None),
    ],
)
async def test_non_override_unavailable_unknown_missing_media_player_volume_parity(
    mp_state: str | None, supported_features: int | None
) -> None:
    """Non-override unavailable/unknown/missing media_player.* matches vol_caps telemetry (with remote vs standalone)."""
    states: dict[str, State] = {}
    if mp_state is not None:
        attrs: dict[str, Any] = {"friendly_name": "Living Area TV"}
        if supported_features is not None:
            attrs["supported_features"] = supported_features
        states["media_player.tv"] = State("media_player.tv", mp_state, attrs)
    hass = _make_fake_hass(states)

    # 1. With sibling remote.bravia -> vol_caps == 6 (STEP|MUTE), volume_set -> [], up/down/mute -> remote.send_command
    coord_bravia = _make_fake_coord(
        hass,
        [
            {
                "name": "Bravia",
                "remote_entity": "remote.bravia",
                "media_player_entity": "media_player.tv",
                "area_id": "living_room",
                "state": mp_state or "",
                "platform": "braviatv",
            }
        ],
    )
    assert build_remote_live_payload(coord_bravia)[1]["vol_caps"] == (REM_VOL_STEP | REM_VOL_MUTE)
    await async_execute_remote_action(hass, coord_bravia, slot=1, action="volume_set", volume_level=50.0)
    assert hass._calls == []
    await async_execute_remote_action(hass, coord_bravia, slot=1, action="volume_up")
    await async_execute_remote_action(hass, coord_bravia, slot=1, action="volume_down")
    await async_execute_remote_action(hass, coord_bravia, slot=1, action="volume_mute")
    assert hass._calls == [
        ("remote", "send_command", {"entity_id": "remote.bravia", "command": "VolumeUp"}),
        ("remote", "send_command", {"entity_id": "remote.bravia", "command": "VolumeDown"}),
        ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Mute"}),
    ]

    # 2. Standalone media_player without remote.* -> vol_caps == 0, all 4 volume actions emit []
    hass._calls.clear()
    coord_standalone = _make_fake_coord(
        hass,
        [
            {
                "name": "AVR",
                "remote_entity": "media_player.tv",
                "media_player_entity": "media_player.tv",
                "area_id": "living_room",
                "state": mp_state or "",
                "platform": "denonavr",
            }
        ],
    )
    assert build_remote_live_payload(coord_standalone)[1]["vol_caps"] == 0
    await async_execute_remote_action(hass, coord_standalone, slot=1, action="volume_set", volume_level=50.0)
    await async_execute_remote_action(hass, coord_standalone, slot=1, action="volume_up")
    await async_execute_remote_action(hass, coord_standalone, slot=1, action="volume_down")
    await async_execute_remote_action(hass, coord_standalone, slot=1, action="volume_mute")
    assert hass._calls == []


async def test_non_override_off_media_player_still_dispatches_volume() -> None:
    """STATE_OFF is not in _UNAVAILABLE_STATES, so powered-off media_player.* with caps still dispatches."""
    states = {
        "media_player.avr": State(
            "media_player.avr",
            STATE_OFF,
            {
                "friendly_name": "Marantz AVR",
                "volume_level": 0.30,
                "supported_features": VOLUME_SET_FLAG | VOLUME_STEP_FLAG | VOLUME_MUTE_FLAG,
            },
        )
    }
    hass = _make_fake_hass(states)
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Marantz",
                "remote_entity": "media_player.avr",
                "media_player_entity": "media_player.avr",
                "area_id": "living_room",
                "state": STATE_OFF,
                "platform": "denonavr",
            }
        ],
    )
    assert build_remote_live_payload(coord)[1]["vol_caps"] == (
        REM_VOL_SET | REM_VOL_STEP | REM_VOL_MUTE | REM_VOL_HAS_LEVEL
    )
    await async_execute_remote_action(hass, coord, slot=1, action="volume_set", volume_level=45.0)
    assert hass._calls == [
        ("media_player", "volume_set", {"entity_id": "media_player.avr", "volume_level": 0.45})
    ]


async def test_partial_supported_features_with_sibling_remote_volume_parity() -> None:
    """Partial media_player supported_features + sibling remote.* ORs missing fallback caps 1:1 with dispatch."""
    states = {
        "media_player.set_only": State(
            "media_player.set_only",
            "on",
            {
                "friendly_name": "Partial Set TV",
                "volume_level": 0.40,
                "supported_features": VOLUME_SET_FLAG,
            },
        ),
        "media_player.set_no_level": State(
            "media_player.set_no_level",
            "on",
            {
                "friendly_name": "Partial Set No Level TV",
                "supported_features": VOLUME_SET_FLAG,
            },
        ),
        "media_player.mute_only": State(
            "media_player.mute_only",
            "on",
            {
                "friendly_name": "Partial Mute TV",
                "is_volume_muted": False,
                "supported_features": VOLUME_MUTE_FLAG,
            },
        ),
        "media_player.sonos_set_only": State(
            "media_player.sonos_set_only",
            "idle",
            {
                "friendly_name": "Sonos Set Only",
                "volume_level": 0.25,
                "supported_features": VOLUME_SET_FLAG,
            },
        ),
    }
    hass = _make_fake_hass(states)

    # 1. VOLUME_SET_FLAG-only + remote.bravia -> vol_caps = SET | STEP | MUTE | HAS_LEVEL (15)
    coord_bravia_set = _make_fake_coord(
        hass,
        [
            {
                "name": "Bravia",
                "remote_entity": "remote.bravia",
                "media_player_entity": "media_player.set_only",
                "area_id": "living_area",
                "state": "on",
                "platform": "braviatv",
            }
        ],
    )
    _, attrs_bset = build_remote_live_payload(coord_bravia_set)
    assert attrs_bset["vol_caps"] == (REM_VOL_SET | REM_VOL_STEP | REM_VOL_MUTE | REM_VOL_HAS_LEVEL)
    assert attrs_bset["vol_pct"] == 40
    await async_execute_remote_action(hass, coord_bravia_set, slot=1, action="volume_set", volume_level=55.0)
    await async_execute_remote_action(hass, coord_bravia_set, slot=1, action="volume_up")
    await async_execute_remote_action(hass, coord_bravia_set, slot=1, action="volume_mute")
    assert hass._calls == [
        ("media_player", "volume_set", {"entity_id": "media_player.set_only", "volume_level": 0.55}),
        ("media_player", "volume_set", {"entity_id": "media_player.set_only", "volume_level": 0.45}),
        ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Mute"}),
    ]

    # 1b. VOLUME_SET_FLAG-only without volume_level + remote.bravia -> step falls back to remote.*
    hass._calls.clear()
    coord_bravia_nolevel = _make_fake_coord(
        hass,
        [
            {
                "name": "Bravia",
                "remote_entity": "remote.bravia",
                "media_player_entity": "media_player.set_no_level",
                "area_id": "living_area",
                "state": "on",
                "platform": "braviatv",
            }
        ],
    )
    assert build_remote_live_payload(coord_bravia_nolevel)[1]["vol_caps"] == (
        REM_VOL_SET | REM_VOL_STEP | REM_VOL_MUTE
    )
    await async_execute_remote_action(hass, coord_bravia_nolevel, slot=1, action="volume_up")
    assert hass._calls == [("remote", "send_command", {"entity_id": "remote.bravia", "command": "VolumeUp"})]

    # 2. VOLUME_SET_FLAG-only + remote.apple_tv -> lacks REM_VOL_MUTE (caps = SET | STEP | HAS_LEVEL)
    hass._calls.clear()
    coord_atv_set = _make_fake_coord(
        hass,
        [
            {
                "name": "Apple TV",
                "remote_entity": "remote.atv",
                "media_player_entity": "media_player.set_only",
                "area_id": "living_area",
                "state": "on",
                "platform": "apple_tv",
            }
        ],
    )
    assert build_remote_live_payload(coord_atv_set)[1]["vol_caps"] == (
        REM_VOL_SET | REM_VOL_STEP | REM_VOL_HAS_LEVEL
    )
    await async_execute_remote_action(hass, coord_atv_set, slot=1, action="volume_mute")
    assert hass._calls == []

    # 3. VOLUME_MUTE_FLAG-only + remote.bravia -> vol_caps = STEP | MUTE (6), set->[], up->remote, mute->mp
    hass._calls.clear()
    coord_bravia_mute = _make_fake_coord(
        hass,
        [
            {
                "name": "Bravia",
                "remote_entity": "remote.bravia",
                "media_player_entity": "media_player.mute_only",
                "area_id": "living_area",
                "state": "on",
                "platform": "braviatv",
            }
        ],
    )
    _, attrs_bmute = build_remote_live_payload(coord_bravia_mute)
    assert attrs_bmute["vol_caps"] == (REM_VOL_STEP | REM_VOL_MUTE)
    await async_execute_remote_action(hass, coord_bravia_mute, slot=1, action="volume_set", volume_level=50.0)
    await async_execute_remote_action(hass, coord_bravia_mute, slot=1, action="volume_up")
    await async_execute_remote_action(hass, coord_bravia_mute, slot=1, action="volume_down")
    await async_execute_remote_action(hass, coord_bravia_mute, slot=1, action="volume_mute")
    assert hass._calls == [
        ("remote", "send_command", {"entity_id": "remote.bravia", "command": "VolumeUp"}),
        ("remote", "send_command", {"entity_id": "remote.bravia", "command": "VolumeDown"}),
        ("media_player", "volume_mute", {"entity_id": "media_player.mute_only", "is_volume_muted": True}),
    ]

    # 4. Active volume_override NEVER ORs sibling remote.* fallback caps
    hass._calls.clear()
    coord_override = _make_fake_coord(
        hass,
        [
            {
                "name": "Bravia",
                "remote_entity": "remote.bravia",
                "media_player_entity": "media_player.mute_only",
                "area_id": "living_area",
                "state": "on",
                "platform": "braviatv",
            }
        ],
        volume_overrides={"media_player.mute_only": "media_player.sonos_set_only"},
    )
    assert build_remote_live_payload(coord_override)[1]["vol_caps"] == (REM_VOL_SET | REM_VOL_HAS_LEVEL)
    await async_execute_remote_action(hass, coord_override, slot=1, action="volume_mute")
    assert hass._calls == []


@pytest.mark.parametrize(
    ("platform", "remote_ent", "mp_ent", "services", "cfg_entry_id", "expected_caps"),
    [
        ("androidtv_remote", "remote.shield", "media_player.shield", set(), "", REM_CAP_TEXT_INPUT),
        ("androidtv_remote", "", "media_player.shield", set(), "", 0),
        ("roku", "remote.roku", "media_player.roku", set(), "", REM_CAP_TEXT_INPUT),
        ("androidtv", "", "media_player.atv", {("androidtv", "adb_command")}, "", REM_CAP_TEXT_INPUT),
        ("firetv", "", "media_player.fire", set(), "", 0),
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            {("apple_tv", "set_keyboard_text")},
            "atv_cfg_1",
            REM_CAP_TEXT_INPUT,
        ),
        ("apple_tv", "remote.atv", "media_player.atv", {("apple_tv", "set_keyboard_text")}, "", 0),
        ("apple_tv", "remote.atv", "media_player.atv", set(), "atv_cfg_1", 0),
        ("webostv", "", "media_player.lg_tv", {("webostv", "command")}, "", REM_CAP_TEXT_INPUT),
        ("webostv", "", "media_player.lg_tv", set(), "", 0),
        ("kodi", "", "media_player.kodi", {("kodi", "call_method")}, "", REM_CAP_TEXT_INPUT),
        ("kodi", "", "media_player.kodi", set(), "", 0),
        ("denonavr", "", "media_player.marantz", {("denonavr", "get_command")}, "", 0),
        ("braviatv", "remote.bravia", "media_player.bravia", set(), "", 0),
        ("samsungtv", "remote.samsung", "media_player.samsung", set(), "", 0),
        ("", "remote.ir_generic", "", set(), "", 0),
    ],
)
def test_remote_caps_text_input_matrix(
    platform: str,
    remote_ent: str,
    mp_ent: str,
    services: set[tuple[str, str]],
    cfg_entry_id: str,
    expected_caps: int,
) -> None:
    """Verify remote_caps advertises REM_CAP_TEXT_INPUT iff the active slot supports text injection."""
    hass = _make_fake_hass(services=services)
    reg_entries: dict[str, Any] = {}
    if cfg_entry_id:
        for ent in (remote_ent, mp_ent):
            if ent:
                reg_entries[ent] = SimpleNamespace(platform=platform, config_entry_id=cfg_entry_id)
    fake_reg = SimpleNamespace(async_get=lambda eid: reg_entries.get(eid))
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Target",
                "remote_entity": remote_ent,
                "media_player_entity": mp_ent,
                "area_id": "living_area",
                "state": "on",
                "platform": platform,
            }
        ],
    )
    with patch("custom_components.latter.remotes.er.async_get", return_value=fake_reg):
        _, attrs = build_remote_live_payload(coord)
    assert attrs["remote_caps"] == expected_caps
    assert json.loads(attrs["payload"])["d"]["remote_caps"] == expected_caps


@pytest.mark.parametrize(
    ("platform", "remote_ent", "mp_ent", "services", "cfg_entry_id", "raw_text", "expected_call"),
    [
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "",
            "  latter test... ",
            ("remote", "send_command", {"entity_id": "remote.shield", "command": "text:latter test"}),
        ),
        (
            "roku",
            "remote.roku",
            "media_player.roku",
            set(),
            "",
            "Severance?!",
            ("remote", "send_command", {"entity_id": "remote.roku", "command": "Lit_Severance"}),
        ),
        (
            "androidtv",
            "",
            "media_player.fire_tv",
            {("androidtv", "adb_command")},
            "",
            "the office!",
            (
                "androidtv",
                "adb_command",
                {"entity_id": "media_player.fire_tv", "command": "input text the%soffice"},
            ),
        ),
        (
            "firetv",
            "",
            "media_player.fire_tv",
            {("androidtv", "adb_command")},
            "",
            "don't; reboot",
            (
                "androidtv",
                "adb_command",
                {
                    "entity_id": "media_player.fire_tv",
                    "command": "input text 'don'\"'\"'t;%sreboot'",
                },
            ),
        ),
        (
            "apple_tv",
            "remote.atv",
            "media_player.atv",
            {("apple_tv", "set_keyboard_text")},
            "atv_cfg_42",
            "Ted Lasso.",
            (
                "apple_tv",
                "set_keyboard_text",
                {"config_entry_id": "atv_cfg_42", "text": "Ted Lasso"},
            ),
        ),
        (
            "webostv",
            "",
            "media_player.lg_tv",
            {("webostv", "command")},
            "",
            "nature\ndocs,",
            (
                "webostv",
                "command",
                {
                    "entity_id": "media_player.lg_tv",
                    "command": "com.webos.service.ime/insertText",
                    "payload": {"text": "nature docs", "replace": False},
                },
            ),
        ),
        (
            "kodi",
            "",
            "media_player.kodi",
            {("kodi", "call_method")},
            "",
            "Inception.",
            (
                "kodi",
                "call_method",
                {"entity_id": "media_player.kodi", "method": "Input.SendText", "text": "Inception", "done": False},
            ),
        ),
        (
            "denonavr",
            "",
            "media_player.marantz",
            {("denonavr", "get_command")},
            "",
            "ignored",
            None,
        ),
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            set(),
            "",
            "  ...!?  \x00\x1f ",
            None,
        ),
    ],
)
async def test_remote_send_text_across_platforms_and_sanitization(
    platform: str,
    remote_ent: str,
    mp_ent: str,
    services: set[tuple[str, str]],
    cfg_entry_id: str,
    raw_text: str,
    expected_call: tuple[str, str, dict[str, Any]] | None,
) -> None:
    """Verify send_text sanitizes STT text and dispatches type-only injection per platform."""
    hass = _make_fake_hass(services=services)
    reg_entries: dict[str, Any] = {}
    if cfg_entry_id:
        for ent in (remote_ent, mp_ent):
            if ent:
                reg_entries[ent] = SimpleNamespace(platform=platform, config_entry_id=cfg_entry_id)
    fake_reg = SimpleNamespace(async_get=lambda eid: reg_entries.get(eid))
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Target",
                "remote_entity": remote_ent,
                "media_player_entity": mp_ent,
                "area_id": "living_area",
                "state": "on",
                "platform": platform,
            }
        ],
    )
    with patch("custom_components.latter.remotes.er.async_get", return_value=fake_reg):
        await async_execute_remote_action(hass, coord, slot=1, action="send_text", text=raw_text)
    if expected_call is None:
        assert hass._calls == []
    else:
        assert hass._calls == [expected_call]


async def test_remote_send_text_utf8_byte_cap() -> None:
    """Verify send_text truncates cleanly at 120 UTF-8 bytes without splitting multi-byte chars."""
    hass = _make_fake_hass()
    coord = _make_fake_coord(
        hass,
        [
            {
                "name": "Shield TV",
                "remote_entity": "remote.shield",
                "media_player_entity": "media_player.shield",
                "area_id": "living_area",
                "state": "on",
                "platform": "androidtv_remote",
            }
        ],
    )
    # 41 x 3-byte euro signs = 123 bytes -> cleanly capped to 40 x 3 = 120 bytes
    await async_execute_remote_action(hass, coord, slot=1, action="send_text", text="€" * 41)
    assert len(hass._calls) == 1
    sent_cmd = hass._calls[0][2]["command"]
    assert sent_cmd.startswith("text:")
    sent_text = sent_cmd.removeprefix("text:")
    assert len(sent_text.encode("utf-8")) <= 120
    assert sent_text == "€" * 40


async def test_remotes_slot_resolution_effective_lists_and_platform_lookup(
    hass: Any,
) -> None:
    """Cover empty/missing slots, disabled sibling skipping, `all`/area-group modes, and platform lookup."""
    assert resolve_remote_slot_pair(hass, None)["name"] == "Unassigned"
    assert resolve_remote_slot_pair(hass, "")["remote_entity"] == ""
    assert resolve_remote_slot_pair(hass, "remote.ghost_entity")["name"] == "Unassigned"

    # Device with enabled `remote.*`, disabled sibling `media_player.*`, and enabled sibling `media_player.*`
    avr_dev = register_device(
        hass,
        config_entry_id="entry_denon_avr",
        entry_domain="denonavr",
        identifiers={("denonavr", "avr_1")},
        name="Denon AVR",
        area_id="living_room",
    )
    register_entity(
        hass,
        "remote.denon_avr",
        platform="denonavr",
        device_id=avr_dev.id,
        config_entry_id="entry_denon_avr",
    )
    register_entity(
        hass,
        "media_player.denon_avr_disabled",
        platform="denonavr",
        device_id=avr_dev.id,
        config_entry_id="entry_denon_avr",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    register_entity(
        hass,
        "media_player.denon_avr_main",
        platform="denonavr",
        device_id=avr_dev.id,
        config_entry_id="entry_denon_avr",
    )
    hass.states.async_set("remote.denon_avr", "on", {"friendly_name": "Denon Remote"})
    hass.states.async_set("media_player.denon_avr_main", "playing", {"friendly_name": "Denon Main"})

    pair = resolve_remote_slot_pair(hass, "remote.denon_avr")
    assert pair["remote_entity"] == "remote.denon_avr"
    assert pair["media_player_entity"] == "media_player.denon_avr_main"
    assert pair["platform"] == "denonavr"
    assert pair["name"] == "Denon Main"
    assert pair["state"] == "playing"

    # `mode="all"` slices inventory to max 64 slots
    big_inventory = [f"remote.slot_{i}" for i in range(70)]
    all_res = resolve_effective_remote_entities(
        hass,
        all_inventory=big_inventory,
        groups=[],
        mode="all",
        cur_area="living_room",
    )
    assert len(all_res) == 64
    assert all_res[0] == "remote.slot_0"
    assert all_res[-1] == "remote.slot_63"

    # Area-matched groups merge and deduplicate remotes
    groups = [
        {"id": "g_main", "area_id": "living_room", "remotes": ["remote.tv", "remote.avr"]},
        {"id": "g_aux", "area_id": "living_room", "remotes": ["remote.avr", "remote.atv"]},
        {"id": "g_other", "area_id": "kitchen", "remotes": ["remote.kitchen_tv"]},
    ]
    area_res = resolve_effective_remote_entities(
        hass,
        all_inventory=big_inventory,
        groups=groups,
        mode="auto",
        cur_area="living_room",
    )
    assert area_res == ["remote.tv", "remote.avr", "remote.atv"]

    # Non-matching area when groups exist returns empty list
    assert (
        resolve_effective_remote_entities(
            hass,
            all_inventory=big_inventory,
            groups=groups,
            mode="auto",
            cur_area="garage",
        )
        == []
    )

    # `_resolve_slot_platform` registry scan fallback hit and miss
    assert (
        _resolve_slot_platform(
            hass,
            {
                "platform": "",
                "remote_entity": "remote.not_registered",
                "media_player_entity": "media_player.denon_avr_main",
            },
        )
        == "denonavr"
    )
    assert (
        _resolve_slot_platform(
            hass,
            {
                "platform": "",
                "remote_entity": "remote.not_registered",
                "media_player_entity": "media_player.also_missing",
            },
        )
        == ""
    )


async def test_remotes_volume_targets_and_flags(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Cover number/input_number stepping, domain guards, feature flag telemetry, and mp mute/step."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, extra_device_data={CONF_DEVICE_REMOTE_GROUP: "all"}
    )
    try:
        calls_log: list[tuple[str, str, dict[str, Any]]] = []
        for dom, svcs in (
            ("number", ("set_value",)),
            ("input_number", ("set_value",)),
            ("media_player", ("volume_set", "volume_mute", "volume_up", "volume_down")),
        ):
            for svc in svcs:
                mock_service(
                    hass,
                    dom,
                    svc,
                    lambda call, d=dom, s=svc: calls_log.append((d, s, dict(call.data))),
                )

        hass.states.async_set("media_player.tv_target", "on", {"friendly_name": "TV", "supported_features": 0})
        global_cfg = get_global_config(hass)
        global_cfg[CONF_REMOTES_LIST] = ["media_player.tv_target"]

        # Invalid target format & unsupported domain
        for bad_target in ("", "no_domain_dot", "light.lamp"):
            global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": bad_target}]
            await async_execute_remote_action(hass, coord, slot=1, action="volume_up")

        # `number` / `input_number` volume stepping & guard edge cases
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.avr_vol"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_mute")
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.missing_vol"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")

        hass.states.async_set("number.bad_vol", STATE_UNAVAILABLE, {"min": 0, "max": 100})
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.bad_vol"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, bad_attrs = build_remote_live_payload(coord)
        assert bad_attrs["vol_caps"] == 0

        hass.states.async_set("number.bad_bounds", "50", {"min": 100, "max": 10, "step": 5})
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.bad_bounds"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")

        hass.states.async_set("number.nan_vol", "nan", {"min": 0, "max": 100})
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.nan_vol"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")

        hass.states.async_set("number.avr_vol", "40", {"min": 0, "max": 100, "step": 5, "friendly_name": "AVR Vol"})
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.avr_vol"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, num_attrs = build_remote_live_payload(coord)
        assert num_attrs["vol_target_name"] == "AVR Vol"
        assert num_attrs["vol_pct"] == 40
        assert num_attrs["vol_caps"] == (REM_VOL_SET | REM_VOL_STEP | REM_VOL_HAS_LEVEL)
        assert json.loads(num_attrs["payload"])["d"]["vol_pct"] == 40

        # Half-step number target (`step=0.5`) advertises REM_VOL_HALF_STEP and `.0`/`.5` wire format
        hass.states.async_set("number.avr_half_vol", "40.5", {"min": 0, "max": 100, "step": 0.5, "friendly_name": "AVR Half"})
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "number.avr_half_vol"}]
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, half_num_attrs = build_remote_live_payload(coord)
        assert half_num_attrs["vol_pct"] == 40.5
        assert half_num_attrs["vol_caps"] == (
            REM_VOL_SET | REM_VOL_STEP | REM_VOL_HAS_LEVEL | REM_VOL_HALF_STEP
        )
        assert json.loads(half_num_attrs["payload"])["d"]["vol_pct"] == 40.5

        # `input_number` without explicit `step` defaults to 5% of span and clamps to `min`
        hass.states.async_set("input_number.amp_vol", "2", {"min": 0, "max": 100})
        global_cfg[CONF_VOLUME_OVERRIDES] = [{"speaker": "media_player.tv_target", "target": "input_number.amp_vol"}]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_down")

        # `media_player` step-only vs mute-only vs missing/bool/non-int features
        global_cfg[CONF_VOLUME_OVERRIDES] = []
        hass.states.async_set("media_player.step_only", "on", {"supported_features": 1024})
        global_cfg[CONF_REMOTES_LIST] = ["media_player.step_only"]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_mute")
        await async_execute_remote_action(hass, coord, slot=1, action="volume_down")
        coord.invalidate_domains("remote_catalog", "remote_live")
        assert build_remote_live_payload(coord)[1]["vol_caps"] == REM_VOL_STEP

        hass.states.async_set(
            "media_player.mute_only",
            "on",
            {"supported_features": 8, "is_volume_muted": True},
        )
        global_cfg[CONF_REMOTES_LIST] = ["media_player.mute_only"]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_mute")
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, mute_attrs = build_remote_live_payload(coord)
        assert mute_attrs["vol_caps"] == REM_VOL_MUTE
        assert mute_attrs["vol_muted"] is True

        for raw_sf in (None, True, "not_an_int"):
            attrs: dict[str, Any] = {"is_volume_muted": False}
            if raw_sf is not None:
                attrs["supported_features"] = raw_sf
            hass.states.async_set("media_player.no_sf", "on", attrs)
            global_cfg[CONF_REMOTES_LIST] = ["media_player.no_sf"]
            coord.invalidate_domains("remote_catalog", "remote_live")
            assert build_remote_live_payload(coord)[1]["vol_caps"] == (
                REM_VOL_SET | REM_VOL_STEP | REM_VOL_MUTE
            )
        await async_execute_remote_action(hass, coord, slot=1, action="volume_mute")

        await hass.async_block_till_done()
        assert calls_log == [
            ("number", "set_value", {"entity_id": "number.avr_vol", "value": 45.0}),
            ("input_number", "set_value", {"entity_id": "input_number.amp_vol", "value": 0.0}),
            ("media_player", "volume_down", {"entity_id": "media_player.step_only"}),
            (
                "media_player",
                "volume_mute",
                {"entity_id": "media_player.mute_only", "is_volume_muted": False},
            ),
            (
                "media_player",
                "volume_mute",
                {"entity_id": "media_player.no_sf", "is_volume_muted": True},
            ),
        ]
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_remotes_dispatch_media_volume_denon_webos_and_guards(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Cover empty/select/blank-long-press guards, play_pause, volume overrides, Denon, webOS, and custom cmds."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass, extra_device_data={CONF_DEVICE_REMOTE_GROUP: "all"}
    )
    try:
        calls_log: list[tuple[str, str, dict[str, Any]]] = []
        for dom, svcs in (
            ("media_player", ("media_play_pause", "volume_up", "volume_down", "volume_mute")),
            ("number", ("set_value",)),
            ("remote", ("send_command",)),
            ("denonavr", ("get_command",)),
            ("webostv", ("button",)),
        ):
            for svc in svcs:
                mock_service(
                    hass,
                    dom,
                    svc,
                    lambda call, d=dom, s=svc: calls_log.append((d, s, dict(call.data))),
                )

        # 1) Empty slots returns cleanly
        get_global_config(hass)[CONF_REMOTES_LIST] = []
        await async_execute_remote_action(hass, coord, slot=1, action="up")
        await hass.async_block_till_done()
        assert calls_log == []

        # 2) Seed 6 diverse remote slots
        register_entity(hass, "media_player.denon_avr", platform="denonavr", area_id="living_room")
        register_entity(hass, "media_player.lg_oled", platform="webostv", area_id="living_room")
        register_entity(
            hass, "remote.shield_only", platform="androidtv_remote", area_id="living_room"
        )
        register_entity(hass, "remote.atv_only", platform="apple_tv", area_id="living_room")
        register_entity(hass, "media_player.fixed_amp", platform="generic", area_id="living_room")

        hass.states.async_set(
            "media_player.denon_avr",
            "on",
            {"friendly_name": "Denon AVR", "supported_features": 1 | 8 | 1024},
        )
        hass.states.async_set(
            "media_player.lg_oled",
            "on",
            {"friendly_name": "LG OLED", "supported_features": 1},
        )
        hass.states.async_set("remote.shield_only", "on", {"friendly_name": "Shield"})
        hass.states.async_set("remote.atv_only", "on", {"friendly_name": "Apple TV"})
        hass.states.async_set(
            "media_player.fixed_amp",
            "on",
            {"friendly_name": "Fixed Amp", "supported_features": 0},
        )
        hass.states.async_set("remote.state_only", "on", {"friendly_name": "State Only"})

        get_global_config(hass)[CONF_REMOTES_LIST] = [
            "media_player.denon_avr",
            "media_player.lg_oled",
            "remote.shield_only",
            "remote.atv_only",
            "media_player.fixed_amp",
            "remote.state_only",
        ]

        # 3) `select_slot`, empty action, and `long_press` with blank command return early
        await async_execute_remote_action(hass, coord, slot=2, action="select_slot")
        assert coord.media.active_remote_slot == 2
        await async_execute_remote_action(hass, coord, slot=1, action="")
        assert coord.media.active_remote_slot == 1
        await async_execute_remote_action(hass, coord, slot=1, action="long_press", command="")
        await hass.async_block_till_done()
        assert calls_log == []

        # 4) Media play_pause & volume dispatch paths
        await async_execute_remote_action(hass, coord, slot=1, action="media_play_pause")
        await async_execute_remote_action(hass, coord, slot=1, action="volume_up")

        hass.states.async_set("number.avr_master", "50", {"min": 0, "max": 100, "step": 2})
        get_global_config(hass)[CONF_VOLUME_OVERRIDES] = [
            {"speaker": "media_player.denon_avr", "target": "number.avr_master"}
        ]
        await async_execute_remote_action(hass, coord, slot=1, action="volume_down")

        # Remote-only `media_play_pause` falls back to `remote.send_command` (Android TV vs standard)
        await async_execute_remote_action(hass, coord, slot=3, action="media_play_pause")
        await async_execute_remote_action(hass, coord, slot=4, action="media_play_pause")

        # Fixed media_player with sf=0 and no sibling remote returns False without sending commands
        await async_execute_remote_action(hass, coord, slot=5, action="volume_up")

        # 5) Platform navigation commands: Denon AVR, webOS TV, Apple TV custom cmd, unregistered remote
        await async_execute_remote_action(hass, coord, slot=1, action="command", command="up")
        await async_execute_remote_action(
            hass,
            coord,
            slot=1,
            action="command",
            command="/goform/formiPhoneAppDirect.xml?SIHDMI1",
        )
        await async_execute_remote_action(
            hass, coord, slot=1, action="command", command="unmapped_noop"
        )
        await async_execute_remote_action(hass, coord, slot=2, action="command", command="select")
        await async_execute_remote_action(hass, coord, slot=2, action="command", command="netflix")
        await async_execute_remote_action(
            hass, coord, slot=4, action="command", command="top_shelf"
        )
        await async_execute_remote_action(hass, coord, slot=6, action="command", command="up")

        await hass.async_block_till_done()
        assert calls_log == [
            ("media_player", "media_play_pause", {"entity_id": "media_player.denon_avr"}),
            ("media_player", "volume_up", {"entity_id": "media_player.denon_avr"}),
            ("number", "set_value", {"entity_id": "number.avr_master", "value": 48.0}),
            (
                "remote",
                "send_command",
                {"entity_id": "remote.shield_only", "command": "MEDIA_PLAY_PAUSE"},
            ),
            (
                "remote",
                "send_command",
                {"entity_id": "remote.atv_only", "command": "play_pause"},
            ),
            (
                "denonavr",
                "get_command",
                {
                    "entity_id": "media_player.denon_avr",
                    "command": "/goform/formiPhoneAppDirect.xml?MNCUP",
                },
            ),
            (
                "denonavr",
                "get_command",
                {
                    "entity_id": "media_player.denon_avr",
                    "command": "/goform/formiPhoneAppDirect.xml?SIHDMI1",
                },
            ),
            (
                "webostv",
                "button",
                {"entity_id": "media_player.lg_oled", "button": "ENTER"},
            ),
            (
                "webostv",
                "button",
                {"entity_id": "media_player.lg_oled", "button": "NETFLIX"},
            ),
            (
                "remote",
                "send_command",
                {"entity_id": "remote.atv_only", "command": "top_shelf"},
            ),
            (
                "remote",
                "send_command",
                {"entity_id": "remote.state_only", "command": "up"},
            ),
        ]
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_active_remote_session_pins_area_across_screen_off_drift_and_wake(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Active `PageId::REMOTE` pins its Area's Remote Group across screen-off BLE drift & wake."""
    area_reg = ar.async_get(hass)
    living = area_reg.async_get_or_create("Living Room")
    office = area_reg.async_get_or_create("Office")
    garage = area_reg.async_get_or_create("Garage")
    bedroom = area_reg.async_get_or_create("Bedroom")

    entry, _sys_obj, coord = await setup_latter_hub(
        hass, extra_device_data={CONF_DEVICE_REMOTE_GROUP: "auto"}
    )
    try:
        calls_log: list[tuple[str, str, dict[str, Any]]] = []
        for dom, svc in (("remote", "send_command"), ("webostv", "button")):
            mock_service(
                hass,
                dom,
                svc,
                lambda call, d=dom, s=svc: calls_log.append((d, s, dict(call.data))),
            )

        register_entity(
            hass, "remote.shield_tv", platform="androidtv_remote", area_id=living.id
        )
        register_entity(
            hass, "media_player.lg_tv", platform="webostv", area_id=living.id
        )
        register_entity(
            hass, "remote.bedroom_tv", platform="apple_tv", area_id=bedroom.id
        )
        hass.states.async_set("remote.shield_tv", "on", {"friendly_name": "Shield TV"})
        hass.states.async_set("media_player.lg_tv", "on", {"friendly_name": "LG TV"})
        hass.states.async_set("remote.bedroom_tv", "on", {"friendly_name": "Bedroom TV"})

        global_cfg = get_global_config(hass)
        global_cfg[CONF_REMOTES_LIST] = [
            "remote.shield_tv",
            "media_player.lg_tv",
            "remote.bedroom_tv",
        ]
        global_cfg[CONF_REMOTE_GROUPS] = [
            {
                "id": "grp_living",
                "name": "Living Room",
                "area_id": living.id,
                "remotes": ["remote.shield_tv", "media_player.lg_tv"],
            },
            {
                "id": "grp_bed",
                "name": "Bedroom",
                "area_id": bedroom.id,
                "remotes": ["remote.bedroom_tv"],
            },
        ]

        # 1. User in Living Room selects slot 2 (LG TV) and opens PageId::REMOTE
        coord.async_set_active_area(living.id, sync_device_registry=False)
        coord.media.active_remote_slot = 2
        coord.prefs.apply_display_state(0, 80, remote_active="1")
        assert coord.media.remote_session_active is True
        assert coord.media.remote_session_area_id == living.id

        # 2. Screen turns off -> BLE standby burst drifts to Office (no Remote Group) -> tap to wake
        coord.prefs.apply_display_state(2, 80, remote_active="1")
        coord.async_set_active_area(office.id, sync_device_registry=False, ble_driven=True)
        coord.prefs.apply_display_state(0, 80, remote_active="1")
        await hass.async_block_till_done()

        assert coord.presence.active_area_id == office.id
        assert coord.media.get_effective_remote_entities() == [
            "remote.shield_tv",
            "media_player.lg_tv",
        ]
        assert coord.media.active_remote_slot == 2
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, wake_attrs = build_remote_live_payload(coord)
        assert wake_attrs["configured_count"] == 2
        assert wake_attrs["session_active"] is True
        assert json.loads(wake_attrs["payload"])["d"]["session_active"] is True

        # Remote commands still execute against pinned slot 2 while BLE active Area is Office
        await async_execute_remote_action(hass, coord, slot=2, action="command", command="select")
        await hass.async_block_till_done()
        assert calls_log == [
            ("webostv", "button", {"entity_id": "media_player.lg_tv", "button": "ENTER"}),
        ]

        # 3. Manual Area switch from Garage -> Living Room -> Remote -> snapback to Garage stays pinned
        coord.prefs.apply_display_state(0, 80, remote_active="0")
        coord.async_set_active_area(garage.id, sync_device_registry=False)
        assert coord.media.get_effective_remote_entities() == []
        coord.async_set_active_area(living.id, sync_device_registry=False)
        coord.prefs.apply_display_state(0, 80, remote_active="1")
        coord.async_set_active_area(garage.id, sync_device_registry=False, ble_driven=True)
        assert coord.media.get_effective_remote_entities() == [
            "remote.shield_tv",
            "media_player.lg_tv",
        ]

        # 4. Walking into Bedroom (which has its own Remote Group) switches live & advances pin
        coord.async_set_active_area(bedroom.id, sync_device_registry=False, ble_driven=True)
        assert coord.media.get_effective_remote_entities() == ["remote.bedroom_tv"]
        assert coord.media.remote_session_area_id == bedroom.id
        assert coord.media.active_remote_slot == 1

        # 5. Runtime store persistence round-trip preserves active session across HA restart
        snap = build_persisted_snapshot(coord)
        assert snap["remote_session_active"] is True
        assert snap["remote_session_area_id"] == bedroom.id
        coord.media.restore_remote_session_state(False, "")
        apply_stored_runtime(coord, snap)
        assert coord.media.remote_session_active is True
        assert coord.media.remote_session_area_id == bedroom.id

        # 6. Studio deletes Bedroom group while on PageId::REMOTE -> empty payload + session_active=True
        global_cfg[CONF_REMOTE_GROUPS] = [
            {
                "id": "grp_living",
                "name": "Living Room",
                "area_id": living.id,
                "remotes": ["remote.shield_tv", "media_player.lg_tv"],
            }
        ]
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, deleted_attrs = build_remote_live_payload(coord)
        assert deleted_attrs["configured_count"] == 0
        assert deleted_attrs["slot_states"] == ""
        assert deleted_attrs["session_active"] is True
        assert json.loads(deleted_attrs["payload"])["d"]["session_active"] is True

        # 7. Leaving PageId::REMOTE in Office clears pin -> Home Dock hides Remote
        coord.async_set_active_area(living.id, sync_device_registry=False)
        coord.prefs.apply_display_state(0, 80, remote_active="1")
        coord.async_set_active_area(office.id, sync_device_registry=False, ble_driven=True)
        assert len(coord.media.get_effective_remote_entities()) == 2
        coord.prefs.apply_display_state(0, 80, remote_active="0")
        assert coord.media.remote_session_active is False
        assert coord.media.remote_session_area_id == ""
        assert coord.media.get_effective_remote_entities() == []
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, exit_attrs = build_remote_live_payload(coord)
        assert exit_attrs["configured_count"] == 0
        assert exit_attrs["session_active"] is False

        # 8. Device reboot (`device_hello` with new boot_id) clears active remote session
        coord.async_set_active_area(living.id, sync_device_registry=False)
        coord.prefs.apply_display_state(0, 80, remote_active="1")
        assert coord.media.remote_session_active is True
        await coord.async_handle_device_hello(boot_id="999888777", manifest_raw=None)
        assert coord.media.remote_session_active is False
        assert coord.media.remote_session_area_id == ""
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
