"""Pure-unit async tests for `LatterRpcDispatcher` `remote_action` and `media_volume` dispatch."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import State
import pytest

from custom_components.latter.const import RPC_MEDIA_VOLUME, RPC_REMOTE_ACTION
from custom_components.latter.media.volume_control import VOLUME_MUTE_FLAG, VOLUME_SET_FLAG
from custom_components.latter.services import rpc_dispatcher as rpc_mod
from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher


def _make_coord(*, active_speaker: str = "media_player.avr", vol_target: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        media=SimpleNamespace(
            active_speaker=active_speaker,
            get_remote_slots=list,
            active_remote_slot=1,
        ),
        prefs=SimpleNamespace(
            get_volume_target_entity=lambda spk: vol_target or spk,
            volume_overrides={},
        ),
        domain_cache=SimpleNamespace(
            get_payload=lambda _dom: None,
            set_payload=lambda _dom, _val, rev=None: None,
            clear=lambda *_doms: None,
        ),
        schedule_persist_runtime_state=MagicMock(),
        async_notify_listeners=MagicMock(),
    )


@pytest.mark.parametrize(
    ("raw_level", "expected_level"),
    [
        (0, 0.0),
        (42, 42.0),
        (75.5, 75.5),
        ("60", 60.0),
        (150, 100.0),
        (-5, None),
        ("nan", None),
        ("bad", None),
        (None, None),
        (True, None),
    ],
)
async def test_rpc_remote_action_parses_and_clamps_volume_level(
    raw_level: Any, expected_level: float | None
) -> None:
    """Verify _rpc_remote_action parses, clamps (0..100), and rejects invalid volume_level values."""
    hass = SimpleNamespace(services=SimpleNamespace(async_call=AsyncMock()), data={})
    dispatcher = LatterRpcDispatcher(hass)
    coord = _make_coord()

    with patch.object(rpc_mod, "async_execute_remote_action", new=AsyncMock()) as exec_mock:
        await dispatcher.async_dispatch(
            coord,
            RPC_REMOTE_ACTION,
            {
                "slot": 2,
                "action": "volume_set",
                "command": "",
                "hold_secs": 0.0,
                "volume_level": raw_level,
            },
        )
        exec_mock.assert_awaited_once_with(
            hass,
            coord,
            slot=2,
            action="volume_set",
            command="",
            hold_secs=0.0,
            volume_level=expected_level,
            text=None,
        )


async def test_rpc_remote_action_hold_secs_and_nav_dispatch() -> None:
    """Verify hold_secs clamping (0.0..5.0), nav pass-through, and send_text pass-through."""
    hass = SimpleNamespace(services=SimpleNamespace(async_call=AsyncMock()), data={})
    dispatcher = LatterRpcDispatcher(hass)
    coord = _make_coord()

    with patch.object(rpc_mod, "async_execute_remote_action", new=AsyncMock()) as exec_mock:
        await dispatcher.async_dispatch(
            coord,
            RPC_REMOTE_ACTION,
            {"slot": "1", "action": "long_press", "command": "home", "hold_secs": 12.0},
        )
        exec_mock.assert_awaited_with(
            hass,
            coord,
            slot=1,
            action="long_press",
            command="home",
            hold_secs=5.0,
            volume_level=None,
            text=None,
        )

        await dispatcher.async_dispatch(
            coord,
            RPC_REMOTE_ACTION,
            {"action": "command", "command": "menu", "hold_secs": -2.0},
        )
        exec_mock.assert_awaited_with(
            hass,
            coord,
            slot=None,
            action="command",
            command="menu",
            hold_secs=0.0,
            volume_level=None,
            text=None,
        )

        await dispatcher.async_dispatch(
            coord,
            RPC_REMOTE_ACTION,
            {"slot": 1, "action": "send_text", "text": "latter test"},
        )
        exec_mock.assert_awaited_with(
            hass,
            coord,
            slot=1,
            action="send_text",
            command=None,
            hold_secs=None,
            volume_level=None,
            text="latter test",
        )


async def test_rpc_media_volume_parity_and_empty_speaker_guard() -> None:
    """Verify _rpc_media_volume resolves volume target, clamps negative volume_level, and guards empty speaker."""
    hass = SimpleNamespace(services=SimpleNamespace(async_call=AsyncMock()), data={})
    dispatcher = LatterRpcDispatcher(hass)

    with patch.object(rpc_mod, "async_execute_volume_action", new=AsyncMock()) as vol_mock:
        await dispatcher.async_dispatch(
            _make_coord(active_speaker=""),
            RPC_MEDIA_VOLUME,
            {"action": "set", "volume_level": 50},
        )
        vol_mock.assert_not_awaited()

        await dispatcher.async_dispatch(
            _make_coord(active_speaker="media_player.tv", vol_target="media_player.avr"),
            RPC_MEDIA_VOLUME,
            {"action": "set", "volume_level": 68},
        )
        vol_mock.assert_awaited_with(
            hass, "media_player.avr", "set", volume_pct=68.0, serialize=True
        )

        await dispatcher.async_dispatch(
            _make_coord(active_speaker="media_player.tv"),
            RPC_MEDIA_VOLUME,
            {"action": "up", "volume_level": -10},
        )
        vol_mock.assert_awaited_with(
            hass, "media_player.tv", "up", volume_pct=None, serialize=True
        )


@pytest.mark.parametrize(
    ("platform", "remote_ent", "mp_ent", "states", "overrides", "expected_call"),
    [
        (
            "denonavr",
            "media_player.avr",
            "media_player.avr",
            {
                "media_player.avr": State(
                    "media_player.avr",
                    "on",
                    {
                        "is_volume_muted": False,
                        "supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG,
                    },
                )
            },
            {},
            ("media_player", "volume_mute", {"entity_id": "media_player.avr", "is_volume_muted": True}),
        ),
        (
            "kodi",
            "media_player.kodi",
            "media_player.kodi",
            {
                "media_player.kodi": State(
                    "media_player.kodi",
                    "playing",
                    {
                        "is_volume_muted": True,
                        "supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG,
                    },
                )
            },
            {},
            ("media_player", "volume_mute", {"entity_id": "media_player.kodi", "is_volume_muted": False}),
        ),
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            {
                "media_player.bravia": State("media_player.bravia", "on", {"supported_features": 0}),
                "media_player.sonos": State(
                    "media_player.sonos",
                    "idle",
                    {
                        "is_volume_muted": False,
                        "supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG,
                    },
                ),
            },
            {"media_player.bravia": "media_player.sonos"},
            ("media_player", "volume_mute", {"entity_id": "media_player.sonos", "is_volume_muted": True}),
        ),
        (
            "braviatv",
            "remote.bravia",
            "media_player.bravia",
            {"media_player.bravia": State("media_player.bravia", "on", {"supported_features": 0})},
            {},
            ("remote", "send_command", {"entity_id": "remote.bravia", "command": "Mute"}),
        ),
        (
            "androidtv_remote",
            "remote.shield",
            "media_player.shield",
            {"media_player.shield": State("media_player.shield", "on", {"supported_features": 0})},
            {},
            ("remote", "send_command", {"entity_id": "remote.shield", "command": "VOLUME_MUTE"}),
        ),
        (
            "androidtv",
            "remote.atv_adb",
            "media_player.atv_adb",
            {"media_player.atv_adb": State("media_player.atv_adb", "on", {"supported_features": 0})},
            {},
            ("remote", "send_command", {"entity_id": "remote.atv_adb", "command": "MUTE"}),
        ),
        (
            "samsungtv",
            "remote.samsung",
            "media_player.samsung",
            {"media_player.samsung": State("media_player.samsung", "on", {"supported_features": 0})},
            {},
            ("remote", "send_command", {"entity_id": "remote.samsung", "command": "KEY_MUTE"}),
        ),
        (
            "roku",
            "remote.roku",
            "media_player.roku",
            {"media_player.roku": State("media_player.roku", "on", {"supported_features": 0})},
            {},
            ("remote", "send_command", {"entity_id": "remote.roku", "command": "volume_mute"}),
        ),
        (
            "harmony",
            "remote.harmony",
            "",
            {},
            {},
            ("remote", "send_command", {"entity_id": "remote.harmony", "command": "volume_mute"}),
        ),
    ],
)
async def test_rpc_remote_action_volume_mute_dispatches_all_platforms(
    platform: str,
    remote_ent: str,
    mp_ent: str,
    states: dict[str, State],
    overrides: dict[str, str],
    expected_call: tuple[str, str, dict[str, Any]],
) -> None:
    """Verify LatterRpcDispatcher remote_action with action='volume_mute' dispatches end-to-end."""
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

    hass = SimpleNamespace(
        states=SimpleNamespace(get=lambda eid: states.get(eid)),
        services=SimpleNamespace(
            async_call=AsyncMock(side_effect=_async_call),
            has_service=lambda _d, _s: False,
        ),
        data={},
    )
    dispatcher = LatterRpcDispatcher(hass)
    coord = SimpleNamespace(
        media=SimpleNamespace(
            active_speaker="",
            get_remote_slots=lambda: [
                {
                    "name": platform,
                    "remote_entity": remote_ent,
                    "media_player_entity": mp_ent,
                    "area_id": "living_area",
                    "state": "on",
                    "platform": platform,
                }
            ],
            active_remote_slot=1,
            remote_session_active=False,
        ),
        prefs=SimpleNamespace(
            get_volume_target_entity=lambda spk: spk,
            volume_overrides=dict(overrides),
        ),
        domain_cache=SimpleNamespace(
            get_payload=lambda _dom: None,
            set_payload=lambda _dom, _val, rev=None: None,
            clear=lambda *_doms: None,
        ),
        schedule_persist_runtime_state=MagicMock(),
        async_notify_listeners=MagicMock(),
    )

    await dispatcher.async_dispatch(
        coord,
        RPC_REMOTE_ACTION,
        {"slot": 1, "action": "volume_mute", "command": ""},
    )
    assert calls == [expected_call]
