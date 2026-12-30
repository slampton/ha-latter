"""Architecture ownership regression matrix and static AST single-owner guardrails for `ha-latter`."""

from __future__ import annotations

import ast
import asyncio
from pathlib import Path
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import State
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.latter import _async_update_listener
from custom_components.latter.areas import actions as actions_mod
from custom_components.latter.areas.actions import async_execute_area_action
from custom_components.latter.backup import _async_apply_device_snapshot_to_coordinator
from custom_components.latter.const import (
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_GROUP,
    CONF_WALLPAPER_SOURCE,
)
from custom_components.latter.groups.device_groups import async_reset_device
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.intercom import get_call_hub
from custom_components.latter.media.playback import (
    _maybe_auto_switch_to_default_speaker,
    enforce_local_speaker_if_remote_idle,
    set_coordinator_active_speaker,
)
from custom_components.latter.select import LatterDeviceGroupSelect
from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher
from custom_components.latter.studio.domains.devices import _cmd_esphome_entity_action
from tests.helpers import (
    get_service_calls,
    mock_service,
    register_device,
    register_entity,
)

_LATTER_ROOT = Path(__file__).resolve().parent.parent / "custom_components" / "latter"


def _seed_stale_media_caches(coord: Any) -> None:
    """Populate media caches, transfer hold, and lyrics watch state to prove atomic clearing."""
    coord.domain_cache.set_payload(
        "active_media", (time.monotonic(), ("media_player.stale", {"title": "Old"}))
    )
    coord.domain_cache.cached_media_anchor = (("media_player.stale", "Old"), time.monotonic())
    coord.media.transfer_hold_until = time.monotonic() + 30.0
    coord.media.transfer_hold_spinup_until = time.monotonic() + 10.0
    coord.media.transfer_hold_position = 42.0
    coord.media.transfer_hold_title = "Stale Track"
    coord.media.transfer_hold_artist = "Stale Artist"
    coord.media.transfer_hold_album = "Stale Album"
    coord.media.transfer_hold_duration = 180.0
    coord.media.transfer_hold_track_key = "Stale Track|Stale Artist|Stale Album"
    coord.media.transfer_hold_source_speaker = "media_player.stale_source"
    coord.media.transfer_hold_in_flight = True
    coord.media.lyrics_watch_active = True
    coord.media.lyrics_watch_expires_mono = time.monotonic() + 60.0
    coord.media.last_pushed_lyrics_key = "Stale Track|Stale Artist"


def _assert_media_caches_cleared(coord: Any, *, check_transfer_hold: bool = True) -> None:
    assert coord.domain_cache.get_payload("active_media") is None
    assert coord.domain_cache.cached_media_anchor is None
    if check_transfer_hold:
        assert coord.media.transfer_hold_until == 0.0
        assert coord.media.transfer_hold_spinup_until == 0.0
        assert coord.media.transfer_hold_title == ""
        assert coord.media.transfer_hold_track_key == ""
        assert coord.media.transfer_hold_source_speaker == ""
        assert coord.media.transfer_hold_in_flight is False
        assert coord.media.lyrics_watch_active is False
        assert coord.media.last_pushed_lyrics_key == ""


async def test_action_dispatch_water_heater_humidifier_number(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify water_heater toggle/level/step, humidifier level/step, and number fractional step."""
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    try:
        calls: list[tuple[str, str, dict[str, Any]]] = []
        for dom, svcs in (
            ("water_heater", ("turn_on", "turn_off", "set_temperature")),
            ("humidifier", ("set_humidity",)),
            ("number", ("set_value",)),
            ("input_number", ("set_value",)),
        ):
            for svc in svcs:
                mock_service(
                    hass,
                    dom,
                    svc,
                    lambda call, d=dom, s=svc: calls.append((d, s, dict(call.data))),
                )

        # water_heater toggle without water_heater.toggle falls back to state-aware turn_off/turn_on
        hass.states.async_set(
            "water_heater.main",
            "electric",
            {"temperature": 50.0, "min_temp": 40.0, "max_temp": 60.0},
        )
        await async_execute_area_action(hass, "water_heater.main", "toggle", blocking=True)
        assert calls[-1] == ("water_heater", "turn_off", {"entity_id": "water_heater.main"})

        hass.states.async_set(
            "water_heater.main",
            "off",
            {"temperature": 50.0, "min_temp": 40.0, "max_temp": 60.0},
        )
        await async_execute_area_action(hass, "water_heater.main", "toggle", blocking=True)
        assert calls[-1] == ("water_heater", "turn_on", {"entity_id": "water_heater.main"})

        # When water_heater.toggle IS registered, prefer it
        mock_service(
            hass,
            "water_heater",
            "toggle",
            lambda call: calls.append(("water_heater", "toggle", dict(call.data))),
        )
        await async_execute_area_action(hass, "water_heater.main", "toggle", blocking=True)
        assert calls[-1] == ("water_heater", "toggle", {"entity_id": "water_heater.main"})

        # water_heater set_level / set_temperature / step_up / step_down
        await async_execute_area_action(
            hass, "water_heater.main", "set_level", level=52.5, blocking=True
        )
        assert calls[-1] == (
            "water_heater",
            "set_temperature",
            {"entity_id": "water_heater.main", "temperature": 52.5},
        )
        await async_execute_area_action(hass, "water_heater.main", "step_up", blocking=True)
        assert calls[-1] == (
            "water_heater",
            "set_temperature",
            {"entity_id": "water_heater.main", "temperature": 51.0},
        )
        await async_execute_area_action(hass, "water_heater.main", "step_down", blocking=True)
        assert calls[-1] == (
            "water_heater",
            "set_temperature",
            {"entity_id": "water_heater.main", "temperature": 49.0},
        )

        # humidifier set_level / step_up / step_down clamped to min/max
        hass.states.async_set(
            "humidifier.bedroom",
            "on",
            {"humidity": 50, "min_humidity": 30, "max_humidity": 60},
        )
        await async_execute_area_action(
            hass, "humidifier.bedroom", "set_level", level=75.0, blocking=True
        )
        assert calls[-1] == (
            "humidifier",
            "set_humidity",
            {"entity_id": "humidifier.bedroom", "humidity": 60},
        )
        await async_execute_area_action(hass, "humidifier.bedroom", "step_up", blocking=True)
        assert calls[-1] == (
            "humidifier",
            "set_humidity",
            {"entity_id": "humidifier.bedroom", "humidity": 55},
        )
        await async_execute_area_action(hass, "humidifier.bedroom", "step_down", blocking=True)
        assert calls[-1] == (
            "humidifier",
            "set_humidity",
            {"entity_id": "humidifier.bedroom", "humidity": 45},
        )

        # number & input_number fractional step_up / step_down + clamping
        hass.states.async_set(
            "number.mic_gain",
            "1.5",
            {"min": 0.0, "max": 2.0, "step": 0.5},
        )
        await async_execute_area_action(hass, "number.mic_gain", "step_up", blocking=True)
        assert calls[-1] == ("number", "set_value", {"entity_id": "number.mic_gain", "value": 2.0})
        await async_execute_area_action(hass, "number.mic_gain", "step_down", blocking=True)
        assert calls[-1] == ("number", "set_value", {"entity_id": "number.mic_gain", "value": 1.0})

        hass.states.async_set(
            "input_number.offset",
            "0.2",
            {"min": 0.0, "max": 1.0, "step": 0.5},
        )
        await async_execute_area_action(hass, "input_number.offset", "step_down", blocking=True)
        assert calls[-1] == (
            "input_number",
            "set_value",
            {"entity_id": "input_number.offset", "value": 0.0},
        )
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


async def test_studio_verbs_select_option_media_step_and_security(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Studio float level, set_value, turn_on+level, empty option guard, blocking step, and security."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        calls: list[tuple[str, str, dict[str, Any]]] = []
        for dom, svcs in (
            ("number", ("set_value",)),
            ("light", ("turn_on", "turn_off")),
            ("fan", ("set_percentage", "turn_off")),
            ("cover", ("set_cover_position",)),
            ("select", ("select_option",)),
            ("media_player", ("volume_set",)),
        ):
            for svc in svcs:
                mock_service(
                    hass,
                    dom,
                    svc,
                    lambda call, d=dom, s=svc: calls.append((d, s, dict(call.data))),
                )

        # Register entities bound to the coordinator's ESPHome device so Studio gate accepts them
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

        # Studio fractional float level on number.* preserved (not rounded to int!)
        await _cmd_esphome_entity_action(
            hass, coord, {"entity_id": "number.pocket_gain", "level": 0.5}, {}, {}
        )
        assert calls[-1] == ("number", "set_value", {"entity_id": "number.pocket_gain", "value": 0.5})

        # set_value + level accepted across light/fan/cover/media_player (rounds integer domains)
        await _cmd_esphome_entity_action(
            hass,
            coord,
            {"entity_id": "light.pocket_screen", "action": "set_value", "level": 42.6},
            {},
            {},
        )
        assert calls[-1] == (
            "light",
            "turn_on",
            {"entity_id": "light.pocket_screen", "brightness_pct": 43},
        )
        await _cmd_esphome_entity_action(
            hass,
            coord,
            {"entity_id": "fan.pocket_fan", "action": "set_value", "level": 55},
            {},
            {},
        )
        assert calls[-1] == ("fan", "set_percentage", {"entity_id": "fan.pocket_fan", "percentage": 55})
        await _cmd_esphome_entity_action(
            hass,
            coord,
            {"entity_id": "cover.pocket_shade", "action": "set_value", "level": 35},
            {},
            {},
        )
        assert calls[-1] == (
            "cover",
            "set_cover_position",
            {"entity_id": "cover.pocket_shade", "position": 35},
        )
        await _cmd_esphome_entity_action(
            hass,
            coord,
            {"entity_id": "media_player.pocket_spk", "action": "set_value", "level": 65},
            {},
            {},
        )
        assert calls[-1][0] == "media_player"
        assert calls[-1][1] == "volume_set"
        assert calls[-1][2]["volume_level"] == pytest.approx(0.65)

        # turn_on + level on light/fan and open + level on cover do NOT drop level
        await async_execute_area_action(
            hass, "light.pocket_screen", "turn_on", level=50, blocking=True
        )
        assert calls[-1] == (
            "light",
            "turn_on",
            {"entity_id": "light.pocket_screen", "brightness_pct": 50},
        )
        await async_execute_area_action(
            hass, "fan.pocket_fan", "turn_on", level=70, blocking=True
        )
        assert calls[-1] == ("fan", "set_percentage", {"entity_id": "fan.pocket_fan", "percentage": 70})
        await async_execute_area_action(
            hass, "cover.pocket_shade", "open", level=80, blocking=True
        )
        assert calls[-1] == (
            "cover",
            "set_cover_position",
            {"entity_id": "cover.pocket_shade", "position": 80},
        )

        # Empty option="" on select never calls select_option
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

        # _execute_media_step forwards blocking=True
        vol_kwargs: list[dict[str, Any]] = []

        async def _fake_vol(*_args: Any, **kwargs: Any) -> None:
            vol_kwargs.append(kwargs)

        monkeypatch.setattr(actions_mod, "async_execute_volume_action", _fake_vol)
        await async_execute_area_action(
            hass, "media_player.pocket_spk", "step_up", blocking=True
        )
        assert vol_kwargs == [{"blocking": True}]

        # Explicit-only security domains still reject toggle, step_up, step_down, and blank action
        hass.states.async_set("lock.front_door", "locked", {})
        hass.states.async_set("alarm_control_panel.home", "armed_away", {})
        for sec_eid in ("lock.front_door", "alarm_control_panel.home"):
            for bad_verb in ("", "toggle", "step_up", "step_down"):
                with pytest.raises(ServiceValidationError) as exc_sec:
                    await async_execute_area_action(hass, sec_eid, bad_verb, blocking=True)
                assert exc_sec.value.translation_key == "explicit_action_required"
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


async def test_active_speaker_single_owner_invalidation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Every active_speaker transition atomically invalidates stale caches, holds, and lyrics."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        local_spk = coord.local_speaker
        hass.states.async_set(local_spk, "idle", {})
        hass.states.async_set("media_player.other", "idle", {})
        hass.states.async_set(
            "media_player.playing_src",
            "playing",
            {"media_title": "Live Song", "media_artist": "Live Artist"},
        )
        hass.states.async_set("media_player.third", "idle", {})

        # 1) set_coordinator_active_speaker(transfer_queue=False) clears everything
        _seed_stale_media_caches(coord)
        set_coordinator_active_speaker(coord, "media_player.other", transfer_queue=False)
        assert coord.media.active_speaker == "media_player.other"
        assert coord.media.last_speaker == local_spk
        _assert_media_caches_cleared(coord, check_transfer_hold=True)

        # 2) set_coordinator_active_speaker(transfer_queue=True) preserves new transfer hold
        #    while still clearing active_media cache and cached_media_anchor
        coord.apply_active_speaker_change("media_player.playing_src", persist=False)
        coord.domain_cache.set_payload(
            "active_media", (time.monotonic(), ("media_player.playing_src", {}))
        )
        coord.domain_cache.cached_media_anchor = (("media_player.playing_src", "Live Song"), time.monotonic())
        set_coordinator_active_speaker(coord, "media_player.third", transfer_queue=True)
        assert coord.media.active_speaker == "media_player.third"
        assert coord.domain_cache.get_payload("active_media") is None
        assert coord.domain_cache.cached_media_anchor is None
        assert coord.media.transfer_hold_until > 0.0
        assert coord.media.transfer_hold_title == "Live Song"

        # 3) enforce_local_speaker_if_remote_idle clears all stale state
        _seed_stale_media_caches(coord)
        enforce_local_speaker_if_remote_idle(coord, "ownership_test")
        assert coord.media.active_speaker == local_spk
        _assert_media_caches_cleared(coord, check_transfer_hold=True)

        # 4) _maybe_auto_switch_to_default_speaker clears transfer hold & lyrics watch too
        coord.apply_active_speaker_change("media_player.other", persist=False)
        _seed_stale_media_caches(coord)
        switched = _maybe_auto_switch_to_default_speaker(
            coord,
            local_spk,
            State(local_spk, "idle"),
            State(local_spk, "playing", {"media_title": "New Track"}),
        )
        assert switched is True
        assert coord.media.active_speaker == local_spk
        _assert_media_caches_cleared(coord, check_transfer_hold=True)

        # 5) async_apply_options changing CONF_DEFAULT_SPEAKER clears all stale state
        _seed_stale_media_caches(coord)
        await coord.async_mutate_device_config(
            lambda cur: {**cur, CONF_DEFAULT_SPEAKER: "media_player.other"},
            apply_options=True,
        )
        assert coord.media.active_speaker == "media_player.other"
        _assert_media_caches_cleared(coord, check_transfer_hold=True)
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


async def test_config_lock_and_no_double_apply(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify select Custom runs async_apply_options once and backup/reset/RPC serialize under config_lock."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # 1) Selecting "Custom" on LatterDeviceGroupSelect applies options exactly ONCE
        apply_count = 0
        orig_apply = coord.async_apply_options

        async def _counting_apply() -> None:
            nonlocal apply_count
            apply_count += 1
            await orig_apply()

        monkeypatch.setattr(coord, "async_apply_options", _counting_apply)
        coord.update_device_config(
            {**coord.device_data, CONF_DEVICE_GROUP: "handhelds"},
            preserve_group=True,
            mark_applied=True,
        )
        sel = LatterDeviceGroupSelect(coord)
        await sel.async_select_option("Custom")
        await hass.async_block_till_done()
        assert apply_count == 1
        assert coord.device_group == "custom"

        # 2) backup._async_apply_device_snapshot_to_coordinator reads device_data INSIDE config_lock
        restore_started = asyncio.Event()
        async with coord.config_lock:
            restore_task = asyncio.create_task(
                _async_apply_device_snapshot_to_coordinator(
                    hass,
                    coord,
                    {"device_config": {CONF_DEFAULT_SPEAKER: "media_player.backup_spk"}},
                )
            )
            await asyncio.sleep(0)
            restore_started.set()
            # Mutate an unrelated key while holding config_lock; backup must NOT clobber it!
            coord.update_device_config(
                {**coord.device_data, CONF_WALLPAPER_SOURCE: "photo:concurrent_keep"},
                bump_prefs_seq=False,
                mark_applied=True,
            )
        await restore_task
        assert restore_started.is_set()
        assert coord.device_data.get(CONF_DEFAULT_SPEAKER) == "media_player.backup_spk"
        assert coord.device_data.get(CONF_WALLPAPER_SOURCE) == "photo:concurrent_keep"

        # 3) async_reset_device, async_update_device_prefs, _rpc_save_custom_color, and
        #    _async_update_listener all wait for config_lock before mutating/applying
        events: list[str] = []
        dispatcher = LatterRpcDispatcher(hass)
        async with coord.config_lock:
            t_color = asyncio.create_task(
                dispatcher._rpc_save_custom_color(
                    coord, {"hex_color": "#112233", "name": "Test"}
                )
            )
            t_prefs = asyncio.create_task(
                coord.async_update_device_prefs({"bedtime_active": True})
            )
            t_reset = asyncio.create_task(
                async_reset_device(hass, coord, latter_options=False, device_settings=True)
            )
            t_listener = asyncio.create_task(_async_update_listener(hass, entry))
            await asyncio.sleep(0)
            assert not t_color.done()
            assert not t_prefs.done()
            assert not t_reset.done()
            assert not t_listener.done()
            events.append("released_lock")
        await asyncio.gather(t_color, t_prefs, t_reset, t_listener)
        assert events == ["released_lock"]
    finally:
        await hass.config_entries.async_unload(entry.entry_id)

    # Post-unload guard: late notify/apply calls must not resurrect debouncer timers
    coord.schedule_debounced_notify()
    coord.schedule_persist_runtime_state()
    await coord.async_apply_options()
    assert coord._notify_debouncer._timer_task is None


async def test_rpc_area_action_reactive_and_doorbell_lock(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify _rpc_area_action wakes immediately on state_changed and doorbell restore honors lock."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # 1) Fast entity state update wakes _rpc_area_action without sleeping 150ms
        register_entity(hass, "light.fast_lamp", platform="hue", area_id="living_room")
        hass.states.async_set("light.fast_lamp", "off", {"friendly_name": "Fast Lamp"})
        mock_service(
            hass,
            "light",
            "turn_on",
            lambda _call: hass.states.async_set("light.fast_lamp", "on"),
        )
        dispatcher = LatterRpcDispatcher(hass)
        t0 = time.monotonic()
        await dispatcher._rpc_area_action(
            coord, {"entity_id": "light.fast_lamp", "action": "turn_on"}
        )
        elapsed_fast = time.monotonic() - t0
        assert elapsed_fast < 0.12
        assert hass.states.get("light.fast_lamp").state == "on"

        # No-op entity completes cleanly within timeout cap
        register_entity(hass, "switch.noop_plug", platform="matter", area_id="living_room")
        hass.states.async_set("switch.noop_plug", "off", {"friendly_name": "No-op Plug"})
        mock_service(hass, "switch", "turn_on", lambda _call: None)
        await dispatcher._rpc_area_action(
            coord, {"entity_id": "switch.noop_plug", "action": "turn_on"}
        )
        assert any(
            c.domain == "switch" and c.service == "turn_on"
            for c in get_service_calls(hass)
        )

        # 2) Doorbell _post_reply_restore acquires doorbell_talk_lock and never overwrites idle
        db_dev = register_device(
            hass,
            config_entry_id="entry_db_w3",
            entry_domain="unifiprotect",
            identifiers={("unifiprotect", "db_w3")},
            name="Front Door",
            area_id="entryway",
        )
        register_entity(
            hass,
            "camera.front_w3",
            platform="unifiprotect",
            device_id=db_dev.id,
            config_entry_id="entry_db_w3",
        )
        register_entity(
            hass,
            "media_player.front_w3_spk",
            platform="unifiprotect",
            device_id=db_dev.id,
            config_entry_id="entry_db_w3",
        )
        hass.states.async_set("camera.front_w3", "streaming", {})
        hass.states.async_set("media_player.front_w3_spk", "idle", {"volume_level": 0.9})
        hass.states.async_set("tts.piper", "unknown", {})
        mock_service(hass, "tts", "speak", lambda _call: None)
        mock_service(hass, "media_player", "play_media", lambda _call: None)
        mock_service(hass, "media_player", "media_stop", lambda _call: None)
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.front_w3"]

        call_hub = get_call_hub(hass)

        async def _idle_rx(self_b: Any, _cmd: Any) -> None:
            await self_b._stop_event.wait()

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
                new=_idle_rx,
            ),
        ):
            info = await call_hub.async_start_doorbell_call(
                coord,
                camera_entity="camera.front_w3",
                listen_only=True,
                aec_available=True,
            )
            assert info["status"] == "active"
            view = call_hub.build_device_call_view(coord)
            assert view.state == "active" and view.duplex == "listen"

            res_reply = await call_hub.async_quick_reply(
                coord,
                camera_entity="camera.front_w3",
                message="Hello",
            )
            assert res_reply["status"] == "ok"
            await call_hub.async_hangup_call(coord)
            assert call_hub.build_device_call_view(coord).state == "idle"
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


def _is_attr_named(node: ast.AST, attr_name: str) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == attr_name


def _collect_target_attrs(target: ast.AST, attr_name: str) -> list[ast.Attribute]:
    if isinstance(target, ast.Attribute) and target.attr == attr_name:
        return [target]
    if isinstance(target, (ast.Tuple, ast.List)):
        found: list[ast.Attribute] = []
        for elt in target.elts:
            found.extend(_collect_target_attrs(elt, attr_name))
        return found
    return []


def _with_acquires_config_lock(node: ast.AsyncWith) -> bool:
    for item in node.items:
        ctx = item.context_expr
        if isinstance(ctx, ast.Attribute) and ctx.attr == "config_lock":
            return True
    return False


def _find_unlocked_update_calls(func: ast.AsyncFunctionDef) -> list[int]:
    """Return line numbers of `*.update_device_config(...)` calls outside `async with *.config_lock:`."""
    bad_lines: list[int] = []

    def _walk(node: ast.AST, in_lock: bool) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not func:
            return
        if isinstance(node, ast.AsyncWith):
            next_lock = in_lock or _with_acquires_config_lock(node)
            for child in node.body:
                _walk(child, next_lock)
            return
        if (
            not in_lock
            and isinstance(node, ast.Call)
            and _is_attr_named(node.func, "update_device_config")
        ):
            bad_lines.append(node.lineno)
        for child in ast.iter_child_nodes(node):
            _walk(child, in_lock)

    for stmt in func.body:
        _walk(stmt, False)
    return bad_lines


_ALLOWED_SPEAKER_WRITERS: frozenset[tuple[str, str]] = frozenset(
    {
        ("coordinator/media_state.py", "__init__"),
        ("coordinator/media_state.py", "apply_active_speaker_change"),
    }
)
_ALLOWED_SUBENTRY_WRITERS: frozenset[tuple[str, str]] = frozenset(
    {
        ("coordinator/hello_prefs.py", "update_device_config"),
        ("coordinator/device_sync.py", "sync_ha_device_name"),
    }
)
_ALLOWED_LOCKED_CONFIG_HELPERS: frozenset[tuple[str, str]] = frozenset(
    {
        ("backup.py", "_async_apply_device_snapshot_locked"),
        ("coordinator/hello_prefs.py", "async_mutate_device_config_locked"),
        ("groups/device_groups.py", "_async_apply_group_to_single_coord_locked"),
    }
)


def _inspect_ast_module(
    rel: str,
    tree: ast.AST,
    speaker_violations: list[str],
    subentry_violations: list[str],
    unlocked_config_violations: list[str],
) -> None:
    def _inspect(node: ast.AST, func_name: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            cur_fn = node.name
            if (
                isinstance(node, ast.AsyncFunctionDef)
                and rel != "coordinator/core.py"
                and (rel, cur_fn) not in _ALLOWED_LOCKED_CONFIG_HELPERS
            ):
                unlocked_config_violations.extend(
                    f"{rel}:{lineno} ({cur_fn})"
                    for lineno in _find_unlocked_update_calls(node)
                )
            for child in ast.iter_child_nodes(node):
                _inspect(child, cur_fn)
            return

        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                speaker_violations.extend(
                    f"{rel}:{attr.lineno} ({func_name})"
                    for attr in _collect_target_attrs(tgt, "active_speaker")
                    if (rel, func_name) not in _ALLOWED_SPEAKER_WRITERS
                )
        elif isinstance(node, ast.AnnAssign):
            speaker_violations.extend(
                f"{rel}:{attr.lineno} ({func_name})"
                for attr in _collect_target_attrs(node.target, "active_speaker")
                if (rel, func_name) not in _ALLOWED_SPEAKER_WRITERS
            )
        elif (
            isinstance(node, ast.Call)
            and _is_attr_named(node.func, "async_update_subentry")
            and (rel, func_name) not in _ALLOWED_SUBENTRY_WRITERS
        ):
            subentry_violations.append(f"{rel}:{node.lineno} ({func_name})")

        for child in ast.iter_child_nodes(node):
            _inspect(child, func_name)

    _inspect(tree, "<module>")


def test_ast_single_owner_guardrails() -> None:
    """Enforce single-owner active_speaker, async_update_subentry, and locked async config writes."""
    speaker_violations: list[str] = []
    subentry_violations: list[str] = []
    unlocked_config_violations: list[str] = []

    for py_path in sorted(_LATTER_ROOT.rglob("*.py")):
        rel = py_path.relative_to(_LATTER_ROOT).as_posix()
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=rel)
        _inspect_ast_module(
            rel,
            tree,
            speaker_violations,
            subentry_violations,
            unlocked_config_violations,
        )

    assert speaker_violations == [], f"Unauthorized active_speaker writes: {speaker_violations}"
    assert subentry_violations == [], f"Unauthorized async_update_subentry calls: {subentry_violations}"
    assert unlocked_config_violations == [], (
        f"Unlocked async update_device_config calls: {unlocked_config_violations}"
    )


def test_sync_ble_tracker_target_change_clears_matched_addresses() -> None:
    """Reconfiguring a BLE target address or UUID clears old matched addresses so ghost MACs cannot match."""
    from custom_components.latter.coordinator.ble_presence import sync_ble_tracker

    old_tracker = MagicMock()
    old_tracker.beacon_uuid = "E2C56DB5-DFFB-48D2-B060-D0F5A71096E1"
    old_tracker.target_address = "11:22:33:44:55:66"

    cleared_calls: list[bool] = []
    created_kwargs: list[dict[str, Any]] = []

    class _FakeTracker:
        def __init__(self, **kwargs: Any) -> None:
            created_kwargs.append(kwargs)

        def async_start(self) -> None:
            pass

    coord = SimpleNamespace(
        hass=SimpleNamespace(),
        native_ble_tracking_enabled=True,
        ble_beacon_uuid="E2C56DB5-DFFB-48D2-B060-D0F5A71096E1",
        ble_target_address="AA:BB:CC:DD:EE:FF",
        hardware_manifest={},
        device_slug="keys_tag",
        ble_scanner_offsets={},
        ble_area_signatures={},
        ble_ref_power=None,
        ble_attenuation=2.4,
        ble_max_radius_m=18.0,
        ble_max_velocity_mps=4.0,
        ble_away_timeout_s=180,
        esphome_device_id=None,
        is_ble_sleep_expected=lambda: False,
        subentry_id="sub_tag",
    )

    with patch(
        "custom_components.latter.coordinator.ble_presence.LatterNativeBleTracker",
        side_effect=_FakeTracker,
    ):
        new_tracker = sync_ble_tracker(
            coord,  # type: ignore[arg-type]
            old_tracker,
            initial_matched_addresses=["11:22:33:44:55:66"],
            on_area_detected=lambda _a, _s: None,
            on_address_matched=lambda _addr: None,
            clear_matched_addresses=lambda: cleared_calls.append(True),
        )

    assert isinstance(new_tracker, _FakeTracker)
    old_tracker.async_stop.assert_called_once()
    assert cleared_calls == [True]
    assert len(created_kwargs) == 1
    assert created_kwargs[0]["initial_matched_addresses"] == []
    assert created_kwargs[0]["target_address"] == "AA:BB:CC:DD:EE:FF"


@pytest.mark.asyncio
async def test_pinned_slots_task_uses_tracked_background_task() -> None:
    """`CONF_AREA_PINNED_ENTITIES` slot pushes use `create_background_task`, never untracked `hass.async_create_task`."""
    from custom_components.latter.const import CONF_AREA_PINNED_ENTITIES
    from custom_components.latter.coordinator.hello_prefs import CoordinatorPrefs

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
        bind_all_listeners=MagicMock(),
        async_notify_listeners=MagicMock(),
        invalidate_domains=MagicMock(),
        create_background_task=_create_bg,
    )
    fake_prefs = SimpleNamespace(_coord=fake_coord)

    await CoordinatorPrefs.async_on_global_config_updated(
        fake_prefs,  # type: ignore[arg-type]
        {CONF_AREA_PINNED_ENTITIES},
        skip_shared_feed_refresh=True,
    )
    await asyncio.sleep(0)
    assert created_tasks == ["latter_area_pinned_slots_desk_panel"]
    assert push_calls == [fake_coord]
    fake_coord.hass.async_create_task.assert_not_called()


def test_ble_fabric_stop_invalidates_fusion_index_and_distance_unrecorded_attrs() -> None:
    """`_async_stop_fabric` clears `fusion_index` and diagnostic BLE distance sensors exclude churn attrs."""
    from homeassistant.const import EntityCategory

    from custom_components.latter.hub_registry import DOMAIN_DATA_KEY, LatterDomainData
    from custom_components.latter.presence.ble_fabric import LatterBleFabric
    from custom_components.latter.sensor import (
        _PRESENCE_UNRECORDED_ATTRS,
        LatterBleDistanceSensor,
        LatterPersonBleDistanceSensor,
    )

    domain_data = LatterDomainData()
    domain_data.fusion_index["living_room"] = ["binary_sensor.motion"]
    fake_hass = SimpleNamespace(data={DOMAIN_DATA_KEY: domain_data})
    fabric = LatterBleFabric(fake_hass)  # type: ignore[arg-type]
    fabric._async_stop_fabric()
    assert domain_data.fusion_index == {}

    fake_dev_coord = SimpleNamespace(subentry_id="sub_1")
    fake_person_hass = SimpleNamespace(states=SimpleNamespace(get=lambda _eid: None))
    instances = (
        LatterBleDistanceSensor(fake_dev_coord),  # type: ignore[arg-type]
        LatterPersonBleDistanceSensor(fake_person_hass, "person.alex"),  # type: ignore[arg-type]
    )
    for ent in instances:
        assert ent.entity_category == EntityCategory.DIAGNOSTIC
        assert ent.entity_registry_enabled_default is False
        assert _PRESENCE_UNRECORDED_ATTRS.issubset(type(ent)._unrecorded_attributes)
