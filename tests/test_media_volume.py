"""Tests for 21-field active_media Protocol v1 payload and mute/shuffle/repeat/favorite commands."""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace
from typing import Any

from homeassistant.core import State, SupportsResponse

from custom_components.latter.const import (
    CONF_DEFAULT_SPEAKER,
    CONF_VOLUME_OVERRIDES,
    RPC_MEDIA_COMMAND,
)
from custom_components.latter.coordinator.runtime import (
    apply_stored_runtime,
    build_persisted_snapshot,
)
from custom_components.latter.hub_registry import (
    async_persist_global_config_snapshot,
    get_global_config,
    peek_domain_data,
)
from custom_components.latter.media.playback import (
    _maybe_auto_switch_to_default_speaker,
    bind_coordinator_speaker_listener,
    enforce_local_speaker_if_remote_idle,
    set_coordinator_active_speaker,
)
from custom_components.latter.media.state_payload import (
    MEDIA_CAP_FAVORITE,
    MEDIA_CAP_GROUPING,
    MEDIA_CAP_MUSIC_ASSISTANT,
    MEDIA_CAP_NEXT_TRACK,
    MEDIA_CAP_PAUSE,
    MEDIA_CAP_PREVIOUS_TRACK,
    MEDIA_CAP_REPEAT_SET,
    MEDIA_CAP_SEEK,
    MEDIA_CAP_SHUFFLE_SET,
    MEDIA_CAP_VOLUME_HALF_STEP,
    MEDIA_CAP_VOLUME_MUTE,
    MEDIA_CAP_VOLUME_SET,
    build_active_media_payload,
)
from custom_components.latter.media.volume_control import (
    async_execute_volume_action,
    resolve_volume_half_step_cap,
)
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
from tests.helpers import (
    mock_service,
    seed_music_assistant,
)


async def test_active_media_21_fields_and_mute_shuffle_repeat_favorite_commands(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `active_media` 21-field sync (`shuffle`, `repeat`, `muted`, `favorite`, `queue_count`, `media_caps`) and toggles."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    get_global_config(hass)[
        CONF_VOLUME_OVERRIDES
    ] = [
        {
            "speaker": "media_player.pocket_assistant_music",
            "target": "media_player.living_room_avr",
        }
    ]

    q_items = [
        {
            "queue_item_id": f"qi_{i}",
            "media_item": {
                "name": "Would?" if i == 1 else f"Song {i}",
                "uri": "library://track/843" if i == 1 else f"library://track/{i}",
                "favorite": False,
            },
        }
        for i in range(15)
    ]
    _ma_entry, mass = seed_music_assistant(hass, queue_items=q_items)
    assert mass is not None

    hass.states.async_set(
        "media_player.living_room_avr",
        "on",
        {
            "volume_level": 0.40,
            "is_volume_muted": True,
            "supported_features": 4 | 8,  # VOLUME_SET | VOLUME_MUTE
        },
    )

    mute_calls: list[dict[str, Any]] = []
    shuffle_calls: list[dict[str, Any]] = []
    repeat_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "media_player",
        "volume_mute",
        lambda call: mute_calls.append(dict(call.data)),
    )
    mock_service(
        hass,
        "media_player",
        "shuffle_set",
        lambda call: shuffle_calls.append(dict(call.data)),
    )
    mock_service(
        hass,
        "media_player",
        "repeat_set",
        lambda call: repeat_calls.append(dict(call.data)),
    )

    await hass.async_block_till_done()
    coord.domain_cache.clear("active_media")
    state_str, attrs = build_active_media_payload(coord)
    assert state_str == "playing"
    assert attrs["muted"] is True
    assert attrs["shuffle"] is False
    assert attrs["repeat"] == "off"
    assert attrs["favorite"] is False
    assert attrs["queue_count"] == 15
    expected_caps = (
        MEDIA_CAP_PAUSE
        | MEDIA_CAP_SEEK
        | MEDIA_CAP_VOLUME_SET
        | MEDIA_CAP_VOLUME_MUTE
        | MEDIA_CAP_PREVIOUS_TRACK
        | MEDIA_CAP_NEXT_TRACK
        | MEDIA_CAP_SHUFFLE_SET
        | MEDIA_CAP_REPEAT_SET
        | MEDIA_CAP_GROUPING
        | MEDIA_CAP_MUSIC_ASSISTANT
        | MEDIA_CAP_FAVORITE
    )
    assert attrs["media_caps"] == expected_caps

    wire_env = json.loads(attrs["payload"])
    wire_d = wire_env["d"]
    assert set(wire_d.keys()) <= {
        f["name"] for f in PROTOCOL_V1_DATA["domains"]["active_media"]["fields"]
    }
    assert len(PROTOCOL_V1_DATA["domains"]["active_media"]["fields"]) == 21
    assert wire_d["shuffle"] is False
    assert wire_d["repeat"] == "off"
    assert wire_d["muted"] is True  # from volume_override AVR!
    assert wire_d["favorite"] is False
    assert wire_d["queue_count"] == 15
    assert wire_d["media_caps"] == expected_caps
    assert isinstance(wire_d["is_default_speaker"], bool)

    # 1. mute_toggle targets the configured volume_override entity (living_room_avr)
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {"command": "mute_toggle"},
    )
    assert mute_calls == [
        {"entity_id": "media_player.living_room_avr", "is_volume_muted": False}
    ]

    # 2. shuffle_toggle toggles False -> True on MA player
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {"command": "shuffle_toggle"},
    )
    assert shuffle_calls == [{"entity_id": "media_player.ma_pocket", "shuffle": True}]

    # 3. repeat_cycle steps off -> all -> one -> off
    for cur_rep, next_rep in (("off", "all"), ("all", "one"), ("one", "off")):
        repeat_calls.clear()
        mass.player_queues.queue_state_obj.repeat_mode = SimpleNamespace(value=cur_rep)
        hass.states.async_set(
            "media_player.ma_pocket",
            "playing",
            {
                **dict(hass.states.get("media_player.ma_pocket").attributes),
                "repeat": cur_rep,
            },
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_MEDIA_COMMAND,
            {"command": "repeat_cycle"},
        )
        assert repeat_calls == [
            {"entity_id": "media_player.ma_pocket", "repeat": next_rep}
        ]

    # 3b. Dynamic / radio mode queue locks shuffle & repeat: mask capability bits and ignore toggles
    shuffle_calls.clear()
    repeat_calls.clear()
    mass.player_queues.queue_state_obj.is_dynamic = True
    mass.player_queues.queue_state_obj.shuffle_enabled = True
    mass.player_queues.queue_state_obj.repeat_mode = SimpleNamespace(value="off")
    coord.domain_cache.clear("active_media")
    _dyn_st, dyn_attrs = build_active_media_payload(coord)
    assert dyn_attrs["media_caps"] == (
        expected_caps & ~(MEDIA_CAP_SHUFFLE_SET | MEDIA_CAP_REPEAT_SET)
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {"command": "shuffle_toggle"},
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {"command": "repeat_cycle"},
    )
    assert shuffle_calls == []
    assert repeat_calls == []
    mass.player_queues.queue_state_obj.is_dynamic = False
    mass.player_queues.queue_state_obj.shuffle_enabled = False
    coord.domain_cache.clear("active_media")
    _restored_st, restored_attrs = build_active_media_payload(coord)
    assert restored_attrs["media_caps"] == expected_caps

    # 4. favorite_toggle with media_id="" and plain non-URI media_id="Track Title" resolves real URI
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {"command": "favorite_toggle", "media_id": ""},
    )
    assert mass.music.fav_set_calls == [("library://track/843", True)]
    coord.domain_cache.clear("active_media")
    _st2, attrs2 = build_active_media_payload(coord)
    assert attrs2["favorite"] is True

    # Passing a plain track title (non-URI without "://") must NOT pass raw title to set_item_favorite
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {
            "command": "favorite_toggle",
            "media_id": "Would?",
        },
    )
    assert mass.music.fav_set_calls == [
        ("library://track/843", True),
        ("library://track/843", None),
    ]
    coord.domain_cache.clear("active_media")
    _st3, attrs3 = build_active_media_payload(coord)
    assert attrs3["favorite"] is False

    # When player has no URI or title, plain media_id="Track Title" acts as title fallback via async_lookup_ma_track_uri
    mass.music.fav_set_calls.clear()
    mass.player_queues.queue_state_obj.current_item = None
    coord.media.last_media_uri = ""
    coord.media.last_media_title = ""
    hass.states.async_set(
        "media_player.ma_pocket",
        "idle",
        {
            "friendly_name": "Pocket Assistant MA",
            "mass_player_type": "player",
            "active_queue": "ma_queue_pocket",
        },
    )
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        lambda _call: {
            "items": [
                {
                    "name": "Track Title",
                    "uri": "library://track/901",
                    "artists": [{"name": "Alice In Chains"}],
                }
            ]
        },
        supports_response=SupportsResponse.ONLY,
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MEDIA_COMMAND,
        {
            "command": "favorite_toggle",
            "media_id": "Track Title",
        },
    )
    assert mass.music.fav_set_calls == [("library://track/901", True)]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_half_step_volume_capability_persistence_serialization_and_immediate_push(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify capability-gated `.0`/`.5` volume packing, per-target serialization, and immediate push."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    try:
        hass.states.async_set(
            "media_player.garage_hifi",
            "playing",
            {
                "friendly_name": "Garage HiFi",
                "media_title": "Test Track",
                "volume_level": 0.0,
                "supported_features": 1 | 4 | 8 | 1024,
            },
        )
        hass.states.async_set(
            "media_player.avr_main",
            "on",
            {
                "friendly_name": "AVR",
                "volume_level": 0.61,
                "is_volume_muted": False,
                "supported_features": 4 | 8 | 1024,
            },
        )
        get_global_config(hass)[CONF_VOLUME_OVERRIDES] = [
            {
                "speaker": "media_player.garage_hifi",
                "target": "media_player.avr_main",
            }
        ]
        coord.apply_active_speaker_change(
            "media_player.garage_hifi",
            update_last_speaker=False,
            clear_transfer_hold=True,
            reset_lyrics=False,
            persist=False,
        )
        bind_coordinator_speaker_listener(coord)

        # Whole-integer device does NOT expose half-step capability -> integer wire format "61"
        coord.domain_cache.clear("active_media")
        _, attrs_int = build_active_media_payload(coord)
        assert (attrs_int["media_caps"] & MEDIA_CAP_VOLUME_HALF_STEP) == 0
        assert json.loads(attrs_int["payload"])["d"]["volume"] == 61

        # Observing a .5 step (0.615) latches half-step capability and triggers immediate push
        immediate_pushes: list[tuple[tuple[str, ...], bool]] = []
        orig_invalidate = coord.invalidate_domains

        def _spy_invalidate(
            *domains: str, persist: bool = False, immediate: bool = False
        ) -> None:
            immediate_pushes.append((domains, immediate))
            orig_invalidate(*domains, persist=persist, immediate=immediate)

        coord.invalidate_domains = _spy_invalidate  # type: ignore[method-assign]
        hass.states.async_set(
            "media_player.avr_main",
            "on",
            {
                "friendly_name": "AVR",
                "volume_level": 0.615,
                "is_volume_muted": False,
                "supported_features": 4 | 8 | 1024,
            },
        )
        await hass.async_block_till_done()
        assert any(
            doms == ("active_media",) and imm for doms, imm in immediate_pushes
        )

        coord.domain_cache.clear("active_media")
        _, attrs_half = build_active_media_payload(coord)
        assert (attrs_half["media_caps"] & MEDIA_CAP_VOLUME_HALF_STEP) != 0
        assert attrs_half["volume"] == 0.615
        assert json.loads(attrs_half["payload"])["d"]["volume"] == 61.5

        # Returning to an integer (0.61) keeps .0 formatting once half-step is known
        hass.states.async_set(
            "media_player.avr_main",
            "on",
            {
                "friendly_name": "AVR",
                "volume_level": 0.61,
                "is_volume_muted": False,
                "supported_features": 4 | 8 | 1024,
            },
        )
        await hass.async_block_till_done()
        coord.domain_cache.clear("active_media")
        _, attrs_zero = build_active_media_payload(coord)
        assert (attrs_zero["media_caps"] & MEDIA_CAP_VOLUME_HALF_STEP) != 0
        assert json.loads(attrs_zero["payload"])["d"]["volume"] == 61.0

        # Global site store persists learned half-step entities (never per-device runtime files)
        snap = build_persisted_snapshot(coord)
        assert "half_step_volume_entities" not in snap
        domain_data = peek_domain_data(hass)
        assert domain_data is not None
        assert "media_player.avr_main" in domain_data.half_step_volume_entities
        persisted_global = await async_persist_global_config_snapshot(hass)
        assert "media_player.avr_main" in persisted_global["half_step_volume_entities"]
        apply_stored_runtime(coord, snap)

        # Explicit number entity with step=0.5 exposes half-step even at whole values
        hass.states.async_set(
            "number.precision_vol",
            "40",
            {"min": 0, "max": 100, "step": 0.5},
        )
        assert resolve_volume_half_step_cap(hass, "number.precision_vol") is True
        hass.states.async_set(
            "number.coarse_vol",
            "40",
            {"min": 0, "max": 100, "step": 1.0},
        )
        assert resolve_volume_half_step_cap(hass, "number.coarse_vol") is False

        # Per-target volume serialization guarantees non-overlapping execution
        active_calls = 0
        max_concurrent = 0
        completed = 0

        async def _slow_vol_down(_call: Any) -> None:
            nonlocal active_calls, max_concurrent, completed
            active_calls += 1
            max_concurrent = max(max_concurrent, active_calls)
            await asyncio.sleep(0.01)
            active_calls -= 1
            completed += 1

        mock_service(hass, "media_player", "volume_down", _slow_vol_down)
        await asyncio.gather(
            *(
                async_execute_volume_action(
                    hass, "media_player.avr_main", "down", serialize=True
                )
                for _ in range(4)
            )
        )
        assert completed == 4
        assert max_concurrent == 1

        # HS-01: 0.5% step preserves round(..., 3) on media_player.volume_set and 4-decimal precision on number.set_value
        vol_set_calls: list[Any] = []
        num_set_calls: list[Any] = []
        mock_service(hass, "media_player", "volume_set", vol_set_calls.append)
        mock_service(hass, "number", "set_value", num_set_calls.append)
        await async_execute_volume_action(
            hass, "media_player.avr_main", "set", volume_pct=61.5
        )
        assert vol_set_calls[-1].data["volume_level"] == 0.615
        await async_execute_volume_action(
            hass, "number.precision_vol", "set", volume_pct=61.5
        )
        assert num_set_calls[-1].data["value"] == 61.5
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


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
        await coord.prefs.async_mutate_device_config(
            lambda cur: {**cur, CONF_DEFAULT_SPEAKER: "media_player.other"},
            apply_options=True,
        )
        assert coord.media.active_speaker == "media_player.other"
        _assert_media_caches_cleared(coord, check_transfer_hold=True)
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
