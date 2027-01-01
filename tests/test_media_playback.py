"""Consolidated real-HA tests for media playback, active queue, volume, MA linking, state payload, and image cache."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
import io
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_IDLE, STATE_PAUSED, STATE_PLAYING, STATE_UNAVAILABLE
from homeassistant.core import State, SupportsResponse
from homeassistant.helpers import (
    aiohttp_client as ha_aiohttp_client,
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util
from PIL import Image
import pytest

from custom_components.latter import media_cache
from custom_components.latter.cameras.transcode import transcode_camera_frame
from custom_components.latter.const import (
    CONF_DEFAULT_SPEAKER,
    CONF_MUSIC_AUTO_OPEN,
    CONF_VOLUME_OVERRIDES,
    RPC_MEDIA_COMMAND,
    RPC_MUSIC_BROWSE,
)
from custom_components.latter.coordinator.media_state import LYRICS_WATCH_TTL_S
from custom_components.latter.coordinator.runtime import (
    apply_stored_runtime,
    build_persisted_snapshot,
)
from custom_components.latter.groups.device_groups import GROUP_INTERFACE_DEVICE_KEYS
from custom_components.latter.http import proxy_views
from custom_components.latter.http.proxy_views import LatterArtworkTranscoderView
from custom_components.latter.hub_registry import (
    async_persist_global_config_snapshot,
    get_domain_data,
    get_global_config,
    peek_domain_data,
)
from custom_components.latter.media import (
    browse as ma_browse,
    commands as commands_mod,
    linking as linking_mod,
    playback as media_playback,
)
from custom_components.latter.media.commands import (
    execute_coordinator_media_command,
    normalize_repeat_mode,
    read_live_ma_queue_state,
    resolve_effective_favorite,
    resolve_raw_source_favorite,
)
from custom_components.latter.media.linking import (
    _arm_ma_reconnect_grace,
    _candidate_identity,
    _collect_bound_peer_ma_links,
    _collect_device_target_identity,
    _collect_mass_device_info,
    _collect_sendspin_from_config_entries,
    _extract_esphome_sendspin_info,
    _extract_mass_player_identity,
    _record_protocol_or_entity,
    async_heal_coordinator_ma_links,
    clear_ma_counterpart_cache,
    interpolate_speaker_position,
    is_music_assistant_player,
    resolve_ma_counterpart_entity,
    suggest_ma_player,
    suggest_ma_player_for,
)
from custom_components.latter.media.lyrics import clear_lyrics_cache
from custom_components.latter.media.ma_backend import (
    _async_apply_mass_favorite,
    get_ma_mass_client,
    is_ma_non_speaker_entity,
    lookup_mass_player,
    resolve_ma_queue_id_sync,
)
from custom_components.latter.media.playback import (
    _maybe_auto_switch_to_default_speaker,
    bind_coordinator_speaker_listener,
    enforce_local_speaker_if_remote_idle,
    is_default_speaker_entity,
    resolve_default_speaker_entity,
    resolve_speaker_media_snapshot,
    set_coordinator_active_speaker,
)
from custom_components.latter.media.state_payload import (
    MEDIA_CAP_DEFAULT_TRANSPORT,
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
    _read_muted_from_targets,
    build_active_media_payload,
    compute_media_caps,
)
from custom_components.latter.media.volume_control import (
    VOLUME_MUTE_FLAG,
    VOLUME_SET_FLAG,
    VOLUME_STEP_FLAG,
    async_execute_volume_action,
    read_volume_from_target,
    resolve_canonical_volume,
    resolve_volume_half_step_cap,
)
from custom_components.latter.protocol_codec import parse_float, parse_opt_float
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
from tests.helpers import (
    add_mock_entry,
    flush_debouncers,
    make_mock_request,
    make_png_bytes,
    mock_clientsession_get,
    mock_service,
    register_common_target_services,
    register_device,
    register_entity,
    seed_ma_player,
    seed_music_assistant,
)
from tests.helpers.http_and_media import MockHttpResponse, make_ma_library_handler


def _encode_png(img: Image.Image) -> bytes:
    """Serialize a PIL image to PNG bytes."""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _build_queue_items(
    count: int,
    *,
    id_prefix: str = "q_item",
    title_prefix: str = "Track",
    uri_base: int = 100,
    artist_fn: Callable[[int], str] = lambda idx: f"Artist {idx}",
) -> list[dict[str, Any]]:
    """Build synthetic Music Assistant queue items with `media_item` metadata."""
    return [
        {
            "queue_item_id": f"{id_prefix}_{idx}",
            "name": f"{title_prefix} {idx}",
            "media_item": {
                "name": f"{title_prefix} {idx}",
                "uri": f"library://track/{uri_base + idx}",
                "artists": [{"name": artist_fn(idx)}],
            },
        }
        for idx in range(count)
    ]


# ---------------------------------------------------------------------------
# Active queue fetching & offset pagination
# ---------------------------------------------------------------------------


async def test_active_queue_fetches_player_queue_items_when_get_queue_items_is_int(
    hass: Any, setup_latter_hub: Any
) -> None:
    """`music_assistant.get_queue` returns `"items": 15` (int); `_browse_active_queue` must fetch real queue items."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    pushed_slots: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        f"{coord.device_slug}_latter_set_slots",
        lambda call: pushed_slots.append(dict(call.data)),
    )

    fifteen_items = _build_queue_items(15)
    _ma_entry, mass = seed_music_assistant(hass, queue_items=fifteen_items)
    assert mass is not None

    get_queue_calls: list[dict[str, Any]] = []

    def _mock_get_queue_15(call: Any) -> dict[str, Any]:
        get_queue_calls.append(dict(call.data))
        lim = int(call.data.get("limit") or 0)
        off = int(call.data.get("offset") or 0)
        body: dict[str, Any] = {
            "queue_id": "ma_queue_pocket",
            "items": 15,
            "current_index": 2,
            "current_item": fifteen_items[2],
            "next_item": fifteen_items[3],
        }
        if lim > 0:
            body["queue_items"] = fifteen_items[off : off + lim]
        return {"media_player.ma_pocket": body}

    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        _mock_get_queue_15,
        supports_response=SupportsResponse.ONLY,
    )

    slots = await ma_browse.async_browse_media_items(
        hass=hass,
        mode="active_queue",
        speaker="media_player.pocket_assistant_music",
        last_speaker="media_player.pocket_assistant_music",
        local_speaker="media_player.pocket_assistant_music",
    )
    assert len(slots) == 15
    assert get_queue_calls == [{"entity_id": "media_player.ma_pocket", "limit": 50, "offset": 0}]
    assert slots[0] == {
        "name": "Track 0 — Artist 0",
        "id": "library://track/100",
        "type": "track",
        "queue_item_id": "q_item_0",
        "is_current": False,
        "active": False,
    }
    assert slots[2]["name"] == "Track 2 — Artist 2"
    assert slots[2]["queue_item_id"] == "q_item_2"
    assert slots[2]["is_current"] is True
    assert slots[2]["active"] is True
    assert sum(1 for s in slots if s["is_current"]) == 1

    # Verify 7-column latter_set_slots wire encoding via music_browse RPC
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MUSIC_BROWSE, {"req_id": 42, "mode": "active_queue", "page": 1, "page_size": 5}
    )
    assert len(pushed_slots) == 1
    assert pushed_slots[0]["req_id"] == 42
    assert pushed_slots[0]["mode"] == "active_queue"
    assert pushed_slots[0]["page"] == 1
    assert pushed_slots[0]["total_pages"] == 3
    rows = json.loads(pushed_slots[0]["slots"])
    assert len(rows) == 5
    assert rows[0] == {
        "n": "Track 0 — Artist 0",
        "id": "library://track/100",
        "t": "track",
        "a": 0,
        "qid": "q_item_0",
    }
    assert rows[2] == {
        "n": "Track 2 — Artist 2",
        "id": "library://track/102",
        "t": "track",
        "a": 1,
        "qid": "q_item_2",
        "cur": 1,
    }

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_active_queue_graceful_fallback_and_offset_pagination(hass: Any, setup_latter_hub: Any) -> None:
    """Pre-HA-2026.12 payloads lacking `queue_items` return `[]`, while native `get_queue(limit, offset)` pages cleanly."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    _ma_entry, _ = seed_music_assistant(hass, with_runtime_mass=False)
    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        lambda _call: {
            "media_player.ma_pocket": {
                "queue_id": "ma_queue_pocket",
                "items": 15,
                "current_item": {
                    "queue_item_id": "qid_cur",
                    "media_item": {
                        "name": "Nutshell",
                        "uri": "library://track/144",
                        "artists": [{"name": "Alice In Chains"}],
                    },
                },
                "next_item": {
                    "queue_item_id": "qid_next",
                    "media_item": {
                        "name": "I Stay Away",
                        "uri": "library://track/145",
                        "artists": [{"name": "Alice In Chains"}],
                    },
                },
            }
        },
        supports_response=SupportsResponse.ONLY,
    )

    fallback_slots = await ma_browse.async_browse_media_items(
        hass=hass,
        mode="active_queue",
        speaker="media_player.pocket_assistant_music",
        last_speaker="media_player.pocket_assistant_music",
        local_speaker="media_player.pocket_assistant_music",
    )
    assert fallback_slots == []

    # Native HA 2026.12 `get_queue(limit, offset)` with 75 items: verify page 12 (offset=55) pagination
    seventy_five = _build_queue_items(
        75, id_prefix="q75", title_prefix="Song", uri_base=500, artist_fn=lambda _i: "Band"
    )
    fetch_log: list[tuple[str, int, int]] = []

    def _mock_get_queue_75(call: Any) -> dict[str, Any]:
        ent = str(call.data.get("entity_id"))
        lim = int(call.data.get("limit") or 0)
        off = int(call.data.get("offset") or 0)
        fetch_log.append((ent, lim, off))
        return {
            "media_player.ma_pocket": {
                "queue_id": "ma_queue_pocket",
                "items": 75,
                "current_item": seventy_five[0],
                "queue_items": seventy_five[off : off + lim],
            }
        }

    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        _mock_get_queue_75,
        supports_response=SupportsResponse.ONLY,
    )
    pushed_p12: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        f"{coord.device_slug}_latter_set_slots",
        lambda call: pushed_p12.append(dict(call.data)),
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MUSIC_BROWSE, {"req_id": 99, "mode": "active_queue", "page": 12, "page_size": 5}
    )
    assert fetch_log == [("media_player.ma_pocket", 50, 55)]
    assert pushed_p12[0]["page"] == 12
    assert pushed_p12[0]["total_pages"] == 15
    assert [r["n"] for r in json.loads(pushed_p12[0]["slots"])] == [f"Song {i} — Band" for i in range(55, 60)]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Active media 21-field payload, half-step volume, & single-owner invalidation
# ---------------------------------------------------------------------------


async def test_active_media_21_fields_and_mute_shuffle_repeat_favorite_commands(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `active_media` 21-field sync (`shuffle`, `repeat`, `muted`, `favorite`, `queue_count`, `media_caps`) and toggles."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    get_global_config(hass)[CONF_VOLUME_OVERRIDES] = [
        {"speaker": "media_player.pocket_assistant_music", "target": "media_player.living_room_avr"}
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
        {"volume_level": 0.40, "is_volume_muted": True, "supported_features": 4 | 8},
    )

    mute_calls: list[dict[str, Any]] = []
    shuffle_calls: list[dict[str, Any]] = []
    repeat_calls: list[dict[str, Any]] = []
    mock_service(hass, "media_player", "volume_mute", lambda call: mute_calls.append(dict(call.data)))
    mock_service(hass, "media_player", "shuffle_set", lambda call: shuffle_calls.append(dict(call.data)))
    mock_service(hass, "media_player", "repeat_set", lambda call: repeat_calls.append(dict(call.data)))

    await hass.async_block_till_done()
    coord.domain_cache.clear("active_media")
    state_str, attrs = build_active_media_payload(coord)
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
    assert state_str == "playing"
    assert attrs["muted"] is True
    assert attrs["shuffle"] is False
    assert attrs["repeat"] == "off"
    assert attrs["favorite"] is False
    assert attrs["queue_count"] == 15
    assert attrs["media_caps"] == expected_caps

    wire_d = json.loads(attrs["payload"])["d"]
    assert set(wire_d.keys()) <= {f["name"] for f in PROTOCOL_V1_DATA["domains"]["active_media"]["fields"]}
    assert len(PROTOCOL_V1_DATA["domains"]["active_media"]["fields"]) == 21
    assert wire_d["shuffle"] is False
    assert wire_d["repeat"] == "off"
    assert wire_d["muted"] is True
    assert wire_d["favorite"] is False
    assert wire_d["queue_count"] == 15
    assert wire_d["media_caps"] == expected_caps
    assert isinstance(wire_d["is_default_speaker"], bool)

    # 1. mute_toggle targets the configured volume_override entity (living_room_avr)
    await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_MEDIA_COMMAND, {"command": "mute_toggle"})
    assert mute_calls == [{"entity_id": "media_player.living_room_avr", "is_volume_muted": False}]

    # 2. shuffle_toggle toggles False -> True on MA player
    await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_MEDIA_COMMAND, {"command": "shuffle_toggle"})
    assert shuffle_calls == [{"entity_id": "media_player.ma_pocket", "shuffle": True}]

    # 3. repeat_cycle steps off -> all -> one -> off
    for cur_rep, next_rep in (("off", "all"), ("all", "one"), ("one", "off")):
        repeat_calls.clear()
        mass.player_queues.queue_state_obj.repeat_mode = SimpleNamespace(value=cur_rep)
        hass.states.async_set(
            "media_player.ma_pocket",
            "playing",
            {**dict(hass.states.get("media_player.ma_pocket").attributes), "repeat": cur_rep},
        )
        await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_MEDIA_COMMAND, {"command": "repeat_cycle"})
        assert repeat_calls == [{"entity_id": "media_player.ma_pocket", "repeat": next_rep}]

    # 3b. Dynamic / radio mode queue locks shuffle & repeat: mask capability bits and ignore toggles
    shuffle_calls.clear()
    repeat_calls.clear()
    mass.player_queues.queue_state_obj.is_dynamic = True
    mass.player_queues.queue_state_obj.shuffle_enabled = True
    mass.player_queues.queue_state_obj.repeat_mode = SimpleNamespace(value="off")
    coord.domain_cache.clear("active_media")
    _dyn_st, dyn_attrs = build_active_media_payload(coord)
    assert dyn_attrs["media_caps"] == (expected_caps & ~(MEDIA_CAP_SHUFFLE_SET | MEDIA_CAP_REPEAT_SET))
    await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_MEDIA_COMMAND, {"command": "shuffle_toggle"})
    await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_MEDIA_COMMAND, {"command": "repeat_cycle"})
    assert shuffle_calls == []
    assert repeat_calls == []

    mass.player_queues.queue_state_obj.is_dynamic = False
    mass.player_queues.queue_state_obj.shuffle_enabled = False
    coord.domain_cache.clear("active_media")
    assert build_active_media_payload(coord)[1]["media_caps"] == expected_caps

    # 4. favorite_toggle with media_id="" and plain non-URI media_id="Would?" resolves real URI
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MEDIA_COMMAND, {"command": "favorite_toggle", "media_id": ""}
    )
    assert mass.music.fav_set_calls == [("library://track/843", True)]
    coord.domain_cache.clear("active_media")
    assert build_active_media_payload(coord)[1]["favorite"] is True

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MEDIA_COMMAND, {"command": "favorite_toggle", "media_id": "Would?"}
    )
    assert mass.music.fav_set_calls == [("library://track/843", True), ("library://track/843", None)]
    coord.domain_cache.clear("active_media")
    assert build_active_media_payload(coord)[1]["favorite"] is False

    # Idle player without URI/title falls back to async_lookup_ma_track_uri for plain media_id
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
        make_ma_library_handler(
            {
                ("track", "*"): [
                    {
                        "name": "Track Title",
                        "uri": "library://track/901",
                        "artists": [{"name": "Alice In Chains"}],
                    }
                ]
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MEDIA_COMMAND, {"command": "favorite_toggle", "media_id": "Track Title"}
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
        avr_base = {
            "friendly_name": "AVR",
            "is_volume_muted": False,
            "supported_features": 4 | 8 | 1024,
        }
        hass.states.async_set("media_player.avr_main", "on", {**avr_base, "volume_level": 0.61})
        get_global_config(hass)[CONF_VOLUME_OVERRIDES] = [
            {"speaker": "media_player.garage_hifi", "target": "media_player.avr_main"}
        ]
        coord.media.apply_active_speaker_change(
            "media_player.garage_hifi",
            update_last_speaker=False,
            clear_transfer_hold=True,
            reset_lyrics=False,
            persist=False,
        )
        bind_coordinator_speaker_listener(coord)

        # Whole-integer device does NOT expose half-step capability -> integer wire format 61
        coord.domain_cache.clear("active_media")
        _, attrs_int = build_active_media_payload(coord)
        assert (attrs_int["media_caps"] & MEDIA_CAP_VOLUME_HALF_STEP) == 0
        assert json.loads(attrs_int["payload"])["d"]["volume"] == 61

        # Observing a .5 step (0.615) latches half-step capability and triggers immediate push
        immediate_pushes: list[tuple[tuple[str, ...], bool]] = []
        orig_invalidate = coord.domain_cache.invalidate

        def _spy_invalidate(*domains: str, persist: bool = False, immediate: bool = False) -> None:
            immediate_pushes.append((domains, immediate))
            orig_invalidate(*domains, persist=persist, immediate=immediate)

        coord.domain_cache.invalidate = _spy_invalidate  # type: ignore[method-assign]
        hass.states.async_set("media_player.avr_main", "on", {**avr_base, "volume_level": 0.615})
        await hass.async_block_till_done()
        assert any(doms == ("active_media",) and imm for doms, imm in immediate_pushes)

        coord.domain_cache.clear("active_media")
        _, attrs_half = build_active_media_payload(coord)
        assert (attrs_half["media_caps"] & MEDIA_CAP_VOLUME_HALF_STEP) != 0
        assert attrs_half["volume"] == 0.615
        assert json.loads(attrs_half["payload"])["d"]["volume"] == 61.5

        # Returning to an integer (0.61) keeps .0 formatting once half-step is known
        hass.states.async_set("media_player.avr_main", "on", {**avr_base, "volume_level": 0.61})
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
        hass.states.async_set("number.precision_vol", "40", {"min": 0, "max": 100, "step": 0.5})
        hass.states.async_set("number.coarse_vol", "40", {"min": 0, "max": 100, "step": 1.0})
        assert resolve_volume_half_step_cap(hass, "number.precision_vol") is True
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
                async_execute_volume_action(hass, "media_player.avr_main", "down", serialize=True)
                for _ in range(4)
            )
        )
        assert completed == 4
        assert max_concurrent == 1

        # HS-01: 0.5% step preserves round(..., 3) on media_player.volume_set and precision on number.set_value
        vol_set_calls: list[Any] = []
        num_set_calls: list[Any] = []
        mock_service(hass, "media_player", "volume_set", vol_set_calls.append)
        mock_service(hass, "number", "set_value", num_set_calls.append)
        await async_execute_volume_action(hass, "media_player.avr_main", "set", volume_pct=61.5)
        await async_execute_volume_action(hass, "number.precision_vol", "set", volume_pct=61.5)
        assert vol_set_calls[-1].data["volume_level"] == 0.615
        assert num_set_calls[-1].data["value"] == 61.5
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


def _seed_stale_media_caches(coord: Any) -> None:
    """Populate media caches, transfer hold, and lyrics watch state to prove atomic clearing."""
    now = time.monotonic()
    coord.domain_cache.set_payload("active_media", (now, ("media_player.stale", {"title": "Old"})))
    coord.domain_cache.cached_media_anchor = (("media_player.stale", "Old"), now)
    coord.media.transfer_hold_until = now + 30.0
    coord.media.transfer_hold_spinup_until = now + 10.0
    coord.media.transfer_hold_position = 42.0
    coord.media.transfer_hold_title = "Stale Track"
    coord.media.transfer_hold_artist = "Stale Artist"
    coord.media.transfer_hold_album = "Stale Album"
    coord.media.transfer_hold_duration = 180.0
    coord.media.transfer_hold_track_key = "Stale Track|Stale Artist|Stale Album"
    coord.media.transfer_hold_source_speaker = "media_player.stale_source"
    coord.media.transfer_hold_in_flight = True
    coord.media.lyrics_watch_active = True
    coord.media.lyrics_watch_expires_mono = now + 60.0
    coord.media.last_pushed_lyrics_key = "Stale Track|Stale Artist"


def _assert_media_caches_cleared(coord: Any) -> None:
    assert coord.domain_cache.get_payload("active_media") is None
    assert coord.domain_cache.cached_media_anchor is None
    assert coord.media.transfer_hold_until == 0.0
    assert coord.media.transfer_hold_spinup_until == 0.0
    assert coord.media.transfer_hold_title == ""
    assert coord.media.transfer_hold_track_key == ""
    assert coord.media.transfer_hold_source_speaker == ""
    assert coord.media.transfer_hold_in_flight is False
    assert coord.media.lyrics_watch_active is False
    assert coord.media.last_pushed_lyrics_key == ""


async def test_active_speaker_single_owner_invalidation(hass: Any, setup_latter_hub: Any) -> None:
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
        _assert_media_caches_cleared(coord)

        # 2) set_coordinator_active_speaker(transfer_queue=True) preserves new transfer hold
        #    while clearing active_media cache and cached_media_anchor
        coord.media.apply_active_speaker_change("media_player.playing_src", persist=False)
        coord.domain_cache.set_payload("active_media", (time.monotonic(), ("media_player.playing_src", {})))
        coord.domain_cache.cached_media_anchor = (
            ("media_player.playing_src", "Live Song"),
            time.monotonic(),
        )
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
        _assert_media_caches_cleared(coord)

        # 4) _maybe_auto_switch_to_default_speaker clears transfer hold & lyrics watch too
        coord.media.apply_active_speaker_change("media_player.other", persist=False)
        _seed_stale_media_caches(coord)
        switched = _maybe_auto_switch_to_default_speaker(
            coord,
            local_spk,
            State(local_spk, "idle"),
            State(local_spk, "playing", {"media_title": "New Track"}),
        )
        assert switched is True
        assert coord.media.active_speaker == local_spk
        _assert_media_caches_cleared(coord)

        # 5) async_apply_options changing CONF_DEFAULT_SPEAKER clears all stale state
        _seed_stale_media_caches(coord)
        await coord.prefs.async_mutate_device_config(
            lambda cur: {**cur, CONF_DEFAULT_SPEAKER: "media_player.other"}, apply_options=True
        )
        assert coord.media.active_speaker == "media_player.other"
        _assert_media_caches_cleared(coord)
    finally:
        await hass.config_entries.async_unload(entry.entry_id)


# ---------------------------------------------------------------------------
# Enqueue modes, artwork proxy, default speaker auto-open, & area fallback
# ---------------------------------------------------------------------------


async def test_enqueue_modes_radio_mode_and_queue_manipulation_commands(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA `enqueue` (`play|next|add|replace`), `radio_mode`, and `queue_play` / `queue_move` / `queue_delete`."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    q_items = [
        {
            "queue_item_id": f"qi_{idx}",
            "media_item": {"name": name, "uri": f"library://track/{idx + 1}"},
        }
        for idx, name in enumerate(
            ("Them Bones", "Dam That River", "Rain When I Die", "Down in a Hole", "Would?")
        )
    ]
    _ma_entry, mass = seed_music_assistant(hass, queue_items=q_items)
    assert mass is not None
    mass.player_queues.queue_state_obj.current_index = 1

    ma_play_calls: list[dict[str, Any]] = []
    mock_service(hass, "music_assistant", "play_media", lambda call: ma_play_calls.append(dict(call.data)))
    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        lambda _call: {
            "media_player.ma_pocket": {
                "queue_id": "ma_queue_pocket",
                "items": 5,
                "current_index": 1,
                "current_item": q_items[1],
            }
        },
        supports_response=SupportsResponse.ONLY,
    )

    for enq in ("play", "next", "add", "replace"):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_MEDIA_COMMAND,
            {
                "command": "play_media",
                "media_id": "library://track/999",
                "media_type": "track",
                "enqueue": enq,
                "radio_mode": enq == "replace",
            },
        )
    assert [c["enqueue"] for c in ma_play_calls] == ["play", "next", "add", "replace"]
    assert "radio_mode" not in ma_play_calls[0]
    assert ma_play_calls[3]["radio_mode"] is True

    # queue_play jumps in-place via mass.player_queues.play_index
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MEDIA_COMMAND, {"command": "queue_play", "queue_item_id": "qi_4"}
    )
    assert mass.player_queues.play_index_calls == [("ma_queue_pocket", "qi_4")]

    # queue_move supports Move Up (-1), Move Down (+1), and Play Next ("next" -> pos_shift=0)
    for qid, shift in (("qi_3", -1), ("qi_2", "+1"), ("qi_4", "next")):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_MEDIA_COMMAND,
            {"command": "queue_move", "queue_item_id": qid, "pos_shift": shift},
        )
    assert mass.player_queues.move_item_calls == [
        ("ma_queue_pocket", "qi_3", -1),
        ("ma_queue_pocket", "qi_2", 1),
        ("ma_queue_pocket", "qi_4", 0),
    ]

    # queue_delete removes item via mass.player_queues.delete_item
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord, RPC_MEDIA_COMMAND, {"command": "queue_delete", "queue_item_id": "qi_3"}
    )
    assert mass.player_queues.delete_item_calls == [("ma_queue_pocket", "qi_3")]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_desk_720x720_native_album_art_dimensions_and_http_proxy(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """720x720 Desk panels get native 720x720 `art_dimensions` and 1:1 720x720 baseline JPEGs from `proxy_views`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    assert coord is not None

    geometry_cases: list[tuple[dict[str, Any], tuple[int, int], tuple[int, int] | None]] = [
        ({"board": "desk_p4_board", "w": 720, "h": 720, "shape": "square"}, (720, 720), None),
        ({"w": 1200, "h": 1200, "shape": "square"}, (1200, 1200), None),
        ({"w": 1280, "h": 800, "shape": "rect", "art_edge": 800}, (800, 800), (1280, 800)),
        ({"w": 320, "h": 480, "shape": "rect", "art_edge": 320}, (320, 320), (320, 480)),
        ({"w": 1920, "h": 1200, "shape": "rect"}, (800, 800), (1280, 800)),
    ]
    for extra_manifest, exp_art, exp_wall in geometry_cases:
        coord.runtime.hello_manifest = {"v": 2, "contract": 1, "display": 1, **extra_manifest}
        assert coord.art_dimensions == exp_art
        if exp_wall is not None:
            assert coord.wallpaper_dimensions == exp_wall

    # Restore 720x720 Desk manifest and verify signed art_url + HTTP baseline JPEG output
    coord.runtime.hello_manifest = {
        "v": 2,
        "contract": 1,
        "w": 720,
        "h": 720,
        "shape": "square",
        "display": 1,
    }
    hass.states.async_set(
        "media_player.pocket_assistant_music",
        "playing",
        {
            "friendly_name": "Desk Speaker",
            "media_title": "Would?",
            "media_artist": "Alice In Chains",
            "entity_picture": "/api/media_player_proxy/media_player.pocket_assistant_music?token=desk_1000",
            "volume_level": 0.5,
        },
    )
    coord.domain_cache.clear("active_media")
    art_url = build_active_media_payload(coord)[1]["art_url"]
    assert "w=720&h=720" in art_url

    raw_png = make_png_bytes(1000, 1000, mode="RGB", color=(36, 92, 168))
    mock_clientsession_get(
        monkeypatch, lambda _url, **_kw: MockHttpResponse(body=raw_png, content_length=len(raw_png))
    )
    monkeypatch.setattr(proxy_views, "async_get_clientsession", ha_aiohttp_client.async_get_clientsession)

    resp = await LatterArtworkTranscoderView(hass).get(make_mock_request(art_url), coord.device_slug)
    assert resp.status == 200
    assert resp.content_type == "image/jpeg"
    assert resp.body[:2] == b"\xff\xd8"
    with Image.open(io.BytesIO(resp.body)) as out_img:
        assert out_img.size == (720, 720)
        if hasattr(out_img, "info"):
            assert out_img.info.get("progressive", 0) == 0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_default_speaker_auto_open_persistence_listener_and_lyrics_push(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """External `default_speaker` survives idle resets, auto-switches on play, sets `is_default_speaker`, and pushes lyrics."""
    assert CONF_MUSIC_AUTO_OPEN in GROUP_INTERFACE_DEVICE_KEYS

    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    assert coord is not None
    desk_spk = "media_player.office_sonos"
    other_spk = "media_player.kitchen_speaker"

    hass.states.async_set(desk_spk, "idle", {"friendly_name": "Office Sonos"})
    hass.states.async_set(other_spk, "idle", {"friendly_name": "Kitchen Speaker"})

    async def _set_desk_playing(
        title: str, artist: str = "Pink Floyd", content_type: str = "music", **extra: Any
    ) -> None:
        hass.states.async_set(
            desk_spk,
            "playing",
            {
                "friendly_name": "Office Sonos",
                "media_title": title,
                "media_artist": artist,
                "media_content_type": content_type,
                **extra,
            },
        )
        await hass.async_block_till_done()

    # Configure external default_speaker + Lyrics auto-open mode
    coord.prefs.update_device_config(
        {**coord.device_data, CONF_DEFAULT_SPEAKER: desk_spk, CONF_MUSIC_AUTO_OPEN: "lyrics"},
        preserve_group=True,
    )
    await coord.prefs.async_apply_options()
    await hass.async_block_till_done()

    assert resolve_default_speaker_entity(coord) == desk_spk
    assert coord.media.active_speaker == desk_spk
    assert is_default_speaker_entity(coord, desk_spk) is True
    assert is_default_speaker_entity(coord, other_spk) is False
    assert is_default_speaker_entity(coord, coord.local_speaker) is False
    with monkeypatch.context() as mp:
        mp.setattr(
            media_playback,
            "resolve_ma_counterpart_entity",
            lambda _hass, eid: "media_player.office_sonos_ma" if eid == desk_spk else None,
        )
        assert is_default_speaker_entity(coord, "media_player.office_sonos_ma") is True

    # 1. Idle external default_speaker MUST NOT be clobbered back to local_speaker on boot/reconnect
    enforce_local_speaker_if_remote_idle(coord, "ha_startup")
    assert coord.media.active_speaker == desk_spk

    coord.domain_cache.clear("active_media")
    _, attrs = build_active_media_payload(coord)
    assert attrs["is_default_speaker"] is True
    assert json.loads(attrs["payload"])["d"]["is_default_speaker"] is True

    # 2. Idle non-default speaker resets back to configured default_speaker (not local_speaker)
    coord.media.active_speaker = other_spk
    enforce_local_speaker_if_remote_idle(coord, "device_reconnect")
    assert coord.media.active_speaker == desk_spk

    # 3. Starting playback on default_speaker while active_speaker is idle switches back & pushes lyrics
    pushed_lyrics: list[str] = []

    async def _fake_push_lyrics(
        _hass: Any, _coord: Any, *, req_id: int = 0, search: str = "", activate_watch: bool = True
    ) -> None:
        assert activate_watch is False
        pushed_lyrics.append(f"{req_id}:{search}")

    monkeypatch.setattr(media_playback, "async_fetch_and_push_music_lyrics", _fake_push_lyrics)
    monkeypatch.setattr(coord.transport, "is_transport_unavailable", lambda: False)

    coord.media.active_speaker = other_spk
    bind_coordinator_speaker_listener(coord)
    coord.domain_cache.clear("active_media")
    _, attrs2 = build_active_media_payload(coord)
    assert attrs2["is_default_speaker"] is False
    assert json.loads(attrs2["payload"])["d"]["is_default_speaker"] is False

    # Ephemeral TTS announcement on default speaker must NOT hijack active_speaker
    hass.states.async_set(
        desk_spk,
        "playing",
        {
            "friendly_name": "Office Sonos",
            "media_title": "Announcement",
            "media_content_id": "/api/tts_proxy/abc123.mp3",
        },
    )
    await hass.async_block_till_done()
    assert coord.media.active_speaker == other_spk

    # Real music starting on default speaker switches active_speaker -> desk_spk & pushes lyrics
    hass.states.async_set(desk_spk, "idle", {"friendly_name": "Office Sonos"})
    await hass.async_block_till_done()
    await _set_desk_playing("Time")
    assert coord.media.active_speaker == desk_spk
    assert pushed_lyrics == ['0:["Time","Pink Floyd"]']

    # 4. Track change pushes next track's lyrics; same-track updates, podcast, screen-off, and bedtime skip
    await _set_desk_playing("Money")
    assert pushed_lyrics[-1] == '0:["Money","Pink Floyd"]'

    count_same = len(pushed_lyrics)
    await _set_desk_playing("Money", volume_level=0.45)
    assert len(pushed_lyrics) == count_same

    coord.media.lyrics_watch_active = True
    await _set_desk_playing("Money", volume_level=0.50)
    assert len(pushed_lyrics) == count_same
    coord.media.lyrics_watch_active = False

    count_before = len(pushed_lyrics)
    await _set_desk_playing("Episode 42", "Tech Show", "podcast")
    assert len(pushed_lyrics) == count_before

    coord.prefs.display_power_state = 2
    await _set_desk_playing("Us and Them")
    assert len(pushed_lyrics) == count_before

    coord.prefs.display_power_state = 1
    await coord.prefs.async_update_device_prefs({"bedtime_active": True})
    await _set_desk_playing("Eclipse")
    assert len(pushed_lyrics) == count_before

    # 5. Actively playing other_spk is NOT stolen; playing->playing update on default_speaker does not steal
    await coord.prefs.async_update_device_prefs({"bedtime_active": False})
    coord.prefs.display_power_state = 0
    hass.states.async_set(desk_spk, "idle", {"friendly_name": "Office Sonos"})
    hass.states.async_set(other_spk, "playing", {"friendly_name": "Kitchen Speaker", "media_title": "Jazz"})
    coord.media.active_speaker = other_spk
    bind_coordinator_speaker_listener(coord)
    await _set_desk_playing("Rock", "Band")
    assert coord.media.active_speaker == other_spk

    hass.states.async_set(other_spk, "idle", {"friendly_name": "Kitchen Speaker"})
    await _set_desk_playing("Rock 2", "Band")
    assert coord.media.active_speaker == other_spk

    # When music_auto_open == "off", default_speaker starting switches idle active_speaker without pushing lyrics
    cnt_before_off = len(pushed_lyrics)
    await coord.prefs.async_update_device_prefs({CONF_MUSIC_AUTO_OPEN: "off"})
    await hass.async_block_till_done()
    assert coord.media.active_speaker == other_spk
    hass.states.async_set(desk_spk, "idle", {"friendly_name": "Office Sonos"})
    await hass.async_block_till_done()
    await _set_desk_playing("Jazz 2", "Trio")
    assert coord.media.active_speaker == desk_spk
    assert len(pushed_lyrics) == cnt_before_off

    # 6. Passive lyrics_watch_active gating: skips podcasts & Bedtime, pushes awake music, clears on screensaver/TTL
    coord.media.active_speaker = desk_spk
    bind_coordinator_speaker_listener(coord)
    coord.prefs.display_power_state = 0
    await coord.prefs.async_update_device_prefs({"bedtime_active": False, CONF_MUSIC_AUTO_OPEN: "off"})
    coord.media.lyrics_watch_active = True

    cnt_watch = len(pushed_lyrics)
    await _set_desk_playing("Pod Ep 1", "Host", "podcast")
    assert len(pushed_lyrics) == cnt_watch

    await coord.prefs.async_update_device_prefs({"bedtime_active": True})
    await _set_desk_playing("Lullaby", "Band")
    assert len(pushed_lyrics) == cnt_watch
    await coord.prefs.async_update_device_prefs({"bedtime_active": False})

    prev_exp = coord.media._lyrics_watch_expires_mono
    await _set_desk_playing("Breathe")
    assert pushed_lyrics[-1] == '0:["Breathe","Pink Floyd"]'
    assert coord.media._lyrics_watch_expires_mono == prev_exp

    coord.prefs.apply_display_state(1, 50)
    assert coord.prefs.display_power_state == 1
    assert coord.media.lyrics_watch_active is False

    coord.prefs.display_power_state = 0
    coord.media.lyrics_watch_active = True
    coord.media._lyrics_watch_expires_mono -= LYRICS_WATCH_TTL_S + 1.0
    assert coord.media.lyrics_watch_active is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_optimistic_favorite_double_tap_pops_override(hass: Any, setup_latter_hub: Any) -> None:
    """Rapid unfavorite -> re-favorite before MA confirms clears the override instead of pinning it."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_fav_dbl")
    register_entity(
        hass,
        "media_player.ma_fav_spk",
        platform="music_assistant",
        unique_id="up_fav_spk",
        config_entry=ma_entry,
    )
    hass.states.async_set(
        "media_player.ma_fav_spk",
        "playing",
        {
            "media_title": "Blue in Green",
            "media_artist": "Miles Davis",
            "media_content_id": "library://track/77",
            "favorite": True,
        },
    )
    coord.media.apply_active_speaker_change("media_player.ma_fav_spk", persist=False)
    mock_service(hass, "button", "press")

    try:
        with patch.object(commands_mod, "async_set_favorite", AsyncMock(return_value=True)):
            await coord.media.async_execute_media_command(
                "favorite_toggle", speaker="media_player.ma_fav_spk"
            )
            assert coord.media.favorite_overrides["library://track/77"] == (False, True)

            await coord.media.async_execute_media_command(
                "favorite_toggle", speaker="media_player.ma_fav_spk"
            )
            assert "library://track/77" not in coord.media.favorite_overrides
    finally:
        clear_ma_counterpart_cache(hass)


async def test_speakerless_default_speaker_falls_back_to_active_area_speaker(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Speakerless displays with blank `default_speaker` resolve to the active Area's MA speaker."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    assert coord is not None
    area_reg = ar.async_get(hass)
    garage = area_reg.async_get_area_by_name("Garage") or area_reg.async_create("Garage")
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_area_fb_1")
    register_entity(
        hass,
        "media_player.garage_hifi",
        platform="music_assistant",
        unique_id="up_garage_hifi",
        config_entry=ma_entry,
        area_id=garage.id,
    )
    hass.states.async_set(
        "media_player.garage_hifi",
        "idle",
        {"friendly_name": "Garage HiFi", "mass_player_type": "player"},
    )
    coord.presence.active_area_id = garage.id
    coord.prefs.update_device_config(
        {**coord.device_data, CONF_DEFAULT_SPEAKER: ""}, bump_prefs_seq=False, mark_applied=True
    )
    monkeypatch.setattr(type(coord), "local_speaker", property(lambda _self: ""))
    try:
        assert coord.media.resolve_area_fallback_speaker() == "media_player.garage_hifi"
        assert resolve_default_speaker_entity(coord) == "media_player.garage_hifi"
    finally:
        clear_ma_counterpart_cache(hass)


# ---------------------------------------------------------------------------
# Image cache, playback lifecycle, state_payload, and MA linking coverage
# ---------------------------------------------------------------------------


def test_media_cache_validation_mask_eviction_and_transcode_transforms() -> None:
    """Cover image dimension validation, circular mask eviction, rotations, darken, and circular mask."""
    img_store = media_cache.ImageCacheStore()
    try:
        for bad_size in ((media_cache.MAX_IMAGE_SIDE + 1, 1), (0, 16)):
            with pytest.raises(ValueError, match="safety ceiling"):
                media_cache.validate_pil_image_dimensions(Image.new("RGB", bad_size))
        media_cache.validate_pil_image_dimensions(Image.new("RGB", (16, 16)))

        # Fill circular mask cache to _MAX_MASK_CACHE_ENTRIES (16), touch (16, 16), then evict LRU
        first_surfaces = img_store.get_circular_mask_surfaces(16, 16)
        for idx in range(1, 16):
            img_store.get_circular_mask_surfaces(16 + idx, 16 + idx)
        cached_surfaces = img_store.get_circular_mask_surfaces(16, 16)
        assert cached_surfaces[0] is first_surfaces[0]
        assert cached_surfaces[1] is first_surfaces[1]
        assert len(img_store.circular_masks) == 16

        img_store.get_circular_mask_surfaces(48, 48)
        assert len(img_store.circular_masks) == 16
        assert (48, 48) in img_store.circular_masks
        assert (16, 16) in img_store.circular_masks
        assert (17, 17) not in img_store.circular_masks

        # Asymmetric 128x64 source: left half red (240, 20, 20), right half blue (20, 20, 240)
        asym = Image.new("RGB", (128, 64), (20, 20, 240))
        asym.paste(Image.new("RGB", (64, 64), (240, 20, 20)), (0, 0))
        asym_png = _encode_png(asym)

        for rot, out_sz, pt_red, pt_blue in (
            (90, (64, 128), (32, 16), (32, 112)),
            (180, (128, 64), (112, 32), (16, 32)),
            (270, (64, 128), (32, 112), (32, 16)),
        ):
            jpg_rot = transcode_camera_frame(asym_png, out_sz[0], out_sz[1], fit="fill", rot=rot)
            with Image.open(io.BytesIO(jpg_rot)) as img_rot:
                assert img_rot.size == out_sz
                assert img_rot.info.get("progressive", 0) == 0
                px_r = img_rot.getpixel(pt_red)
                px_b = img_rot.getpixel(pt_blue)
                assert isinstance(px_r, tuple) and isinstance(px_b, tuple)
                assert px_r[0] > px_r[2]
                assert px_b[2] > px_b[0]

        # Transparent RGBA PNG composites cleanly onto black in transcode_to_baseline_jpeg
        rgba_src = Image.new("RGBA", (32, 32), (240, 20, 20, 0))
        rgba_src.paste(Image.new("RGBA", (16, 32), (20, 220, 20, 255)), (16, 0))
        jpg_rgba = media_cache.transcode_to_baseline_jpeg(
            _encode_png(rgba_src), 32, 32, image_cache=img_store
        )
        with Image.open(io.BytesIO(jpg_rgba)) as img_rgba:
            assert img_rgba.size == (32, 32)
            bg_px = img_rgba.getpixel((4, 16))
            fg_px = img_rgba.getpixel((24, 16))
            assert isinstance(bg_px, tuple) and isinstance(fg_px, tuple)
            assert sum(bg_px) < 30
            assert fg_px[1] > 180

        # Darkening + circular mask compositing on a bright uniform 48x48 source
        bright_png = make_png_bytes(48, 48, mode="RGB", color=(220, 220, 220))
        jpg_bright = media_cache.transcode_to_baseline_jpeg(
            bright_png, 48, 48, darken=1.0, image_cache=img_store
        )
        jpg_dark_circle = media_cache.transcode_to_baseline_jpeg(
            bright_png, 48, 48, circular_mask=True, darken=0.4, image_cache=img_store
        )
        with (
            Image.open(io.BytesIO(jpg_bright)) as img_b,
            Image.open(io.BytesIO(jpg_dark_circle)) as img_dc,
        ):
            center_b = img_b.getpixel((24, 24))
            center_dc = img_dc.getpixel((24, 24))
            corner_dc = img_dc.getpixel((0, 0))
            assert (
                isinstance(center_b, tuple) and isinstance(center_dc, tuple) and isinstance(corner_dc, tuple)
            )
            assert sum(center_dc) < sum(center_b) * 0.6
            assert sum(corner_dc) < 30
    finally:
        img_store.clear()


async def test_playback_volume_parsers_repeat_and_favorite_helpers(hass: Any) -> None:
    """Cover volume fallback, canonical parser, action aliases, feature parsing, repeat, and favorite helpers."""
    register_common_target_services(hass)
    num_calls = mock_service(hass, "number", "set_value")
    mp_mute_calls = mock_service(hass, "media_player", "volume_mute")
    mp_up_calls = mock_service(hass, "media_player", "volume_up")

    assert read_volume_from_target(hass, "media_player.missing_vol", {"volume_level": 0.42}) == 0.42
    assert read_volume_from_target(hass, "media_player.missing_vol", {"volume_level": 1.8}) == 1.0

    assert resolve_canonical_volume(None, "bad_pct") is None  # type: ignore[arg-type]
    assert resolve_canonical_volume("bad_lvl", None) is None  # type: ignore[arg-type]
    assert resolve_canonical_volume(float("nan"), None) is None
    assert resolve_canonical_volume(0.35, None) == 0.35
    assert resolve_canonical_volume(None, 80) == 0.8

    assert await async_execute_volume_action(hass, "", "up") is False
    assert await async_execute_volume_action(hass, "light.hallway", "up") is False

    hass.states.async_set("number.amp_vol", "50", {"min": 0, "max": 100, "step": 5})
    assert await async_execute_volume_action(hass, "number.amp_vol", "volume_up") is True
    assert await async_execute_volume_action(hass, "number.amp_vol", "volume_down") is True
    assert await async_execute_volume_action(hass, "number.amp_vol", "volume_mute") is False
    await hass.async_block_till_done()
    assert [c.data["value"] for c in num_calls] == [55.0, 45.0]

    hass.states.async_set(
        "media_player.bad_sf_spk",
        STATE_PLAYING,
        {"supported_features": "not_an_int", "is_volume_muted": False},
    )
    assert await async_execute_volume_action(hass, "media_player.bad_sf_spk", "volume_mute") is True
    assert await async_execute_volume_action(hass, "media_player.bad_sf_spk", "volume_up") is True
    await hass.async_block_till_done()
    assert len(mp_mute_calls) == 1
    assert mp_mute_calls[0].data == {"entity_id": "media_player.bad_sf_spk", "is_volume_muted": True}
    assert len(mp_up_calls) == 1
    assert mp_up_calls[0].data == {"entity_id": "media_player.bad_sf_spk"}

    assert normalize_repeat_mode(True) == "all"
    assert normalize_repeat_mode(False) == "off"

    assert resolve_raw_source_favorite({}, {"favorite": True}, None) is True
    assert resolve_raw_source_favorite({"media_favorite": False}, {}, True) is False
    assert resolve_raw_source_favorite({"is_favorite": "1"}, {}, None) is True
    assert resolve_raw_source_favorite({}, {"favorite": "false"}, True) is False
    assert resolve_raw_source_favorite({"favorite": 0}, {}, True) is False

    # _async_apply_mass_favorite edge branches (single-call MA 2.11.3 set_item_favorite)
    assert await _async_apply_mass_favorite(hass, None, "library://track/1", target_fav=True) is False
    assert await _async_apply_mass_favorite(hass, SimpleNamespace(), "", target_fav=True) is False
    assert (
        await _async_apply_mass_favorite(hass, SimpleNamespace(), "library://track/1", target_fav=True)
        is False
    )

    fav_calls: list[tuple[str, bool | None]] = []

    async def _set_fav(uri: str, favorite: bool | None) -> None:
        fav_calls.append((uri, favorite))

    ctrl_set = SimpleNamespace(set_item_favorite=_set_fav)
    for uri, target_fav in (
        ("spotify://track/abc", True),
        ("spotify://track/abc", False),
        ("builtin://radio/http://media.example.com/stream.mp3", False),
    ):
        assert await _async_apply_mass_favorite(hass, ctrl_set, uri, target_fav=target_fav) is True
    assert fav_calls == [
        ("spotify://track/abc", True),
        ("spotify://track/abc", None),
        ("builtin://radio/http://media.example.com/stream.mp3", None),
    ]

    async def _set_boom(_uri: str, _favorite: bool | None) -> None:
        raise RuntimeError("upstream unavailable")

    assert (
        await _async_apply_mass_favorite(
            hass, SimpleNamespace(set_item_favorite=_set_boom), "library://track/1", target_fav=True
        )
        is False
    )


async def test_playback_queue_state_listeners_and_coordinator_commands(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Cover snapshot normalization, position ticks, queue reads, shuffle/favorite fallbacks, join, clear, toggle, and lyrics."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_ble_tag=True)
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]

    pause_calls = mock_service(hass, "media_player", "media_pause")
    play_calls = mock_service(hass, "media_player", "media_play")
    shuffle_calls = mock_service(hass, "media_player", "shuffle_set")
    mute_calls = mock_service(hass, "media_player", "volume_mute")
    join_calls = mock_service(hass, "media_player", "join")
    clear_calls = mock_service(hass, "media_player", "clear_playlist")
    btn_press_calls = mock_service(hass, "button", "press")
    lyrics_push_calls = mock_service(hass, "esphome", f"{coord.device_slug}_latter_set_music_lyrics")

    try:
        # 1. Empty target_spk (BLE tag coordinator) ignores non-lyrics commands
        await execute_coordinator_media_command(tag_coord, "pause")
        await hass.async_block_till_done()
        assert pause_calls == []

        # 2. Blank active speaker is ignored without mutating coordinator.active_speaker
        orig_spk = coord.media.active_speaker
        set_coordinator_active_speaker(coord, "   ")
        assert coord.media.active_speaker == orig_spk

        # 2b. Switching active speaker with transfer_queue=False never leaks previous speaker's playing track
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {
                "friendly_name": "Pocket Assistant",
                "media_title": "Local Track",
                "media_artist": "Local Artist",
                "media_album_name": "Local Album",
                "media_duration": 200,
                "media_position": 42,
            },
        )
        hass.states.async_set(
            "media_player.living_room_tv",
            STATE_IDLE,
            {"friendly_name": "Living Room TV", "volume_level": 0.4},
        )
        coord.media.transfer_hold_until = time.monotonic() + 15.0
        coord.media.transfer_hold_spinup_until = time.monotonic() + 15.0
        set_coordinator_active_speaker(coord, "media_player.living_room_tv", transfer_queue=False)
        assert coord.media.active_speaker == "media_player.living_room_tv"
        assert coord.media.last_speaker == "media_player.pocket_assistant_music"
        assert coord.media.transfer_hold_until == 0.0
        assert coord.media.transfer_hold_spinup_until == 0.0
        st_tv, attrs_tv = build_active_media_payload(coord)
        assert st_tv == STATE_IDLE
        assert attrs_tv["active_speaker"] == "media_player.living_room_tv"
        assert attrs_tv["speaker_name"] == "Living Room TV"
        assert attrs_tv["title"] == ""
        set_coordinator_active_speaker(coord, "media_player.pocket_assistant_music", transfer_queue=False)

        # 3. resolve_speaker_media_snapshot unusual state + podcast & audiobook media types
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            "standby",
            {"media_title": "Ep 1", "media_content_type": "podcast_episode"},
        )
        snap_pod = resolve_speaker_media_snapshot(coord)
        assert snap_pod.state == STATE_IDLE
        assert snap_pod.media_type == "podcast"

        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {"media_title": "Chapter 1", "media_content_type": "audiobook"},
        )
        assert resolve_speaker_media_snapshot(coord).media_type == "audiobook"

        # 4. Position-only state tick clears cached payload and uses debounced notify only
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {"media_title": "Tick Song", "media_position": 10, "volume_level": 0.5},
        )
        await flush_debouncers(hass)
        build_active_media_payload(coord)
        assert coord.domain_cache.get_payload("active_media") is not None
        with (
            patch.object(
                coord, "schedule_debounced_notify", wraps=coord.schedule_debounced_notify
            ) as mock_debounced,
            patch.object(
                coord, "async_notify_listeners", wraps=coord.async_notify_listeners
            ) as mock_full_notify,
        ):
            hass.states.async_set(
                "media_player.pocket_assistant_music",
                STATE_PLAYING,
                {"media_title": "Tick Song", "media_position": 15, "volume_level": 0.5},
            )
            await hass.async_block_till_done()
            assert mock_debounced.call_count == 1
            assert mock_full_notify.call_count == 0
            assert coord.domain_cache.get_payload("active_media") is None
        await flush_debouncers(hass)

        # 5. resolve_effective_favorite dual-key clear & <= 32 FIFO cap; offline MA TTL is 120s
        assert linking_mod._MA_OFFLINE_CACHE_TTL_SECONDS == 120.0
        coord.media.favorite_overrides["library://track/77"] = (True, False)
        coord.media.favorite_overrides["song|artist"] = (True, False)
        assert resolve_effective_favorite(coord, "Song", "Artist", "library://track/77", True) is True
        assert "library://track/77" not in coord.media.favorite_overrides
        assert "song|artist" not in coord.media.favorite_overrides

        coord.media.favorite_overrides.clear()
        for idx in range(40):
            coord.media.favorite_overrides[f"library://track/old_{idx}"] = (True, False)
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {
                "media_title": "Cap Song",
                "media_artist": "Cap Artist",
                "media_content_id": "library://track/cap_new",
            },
        )
        coord.media.active_speaker = "media_player.pocket_assistant_music"
        with patch(
            "custom_components.latter.media.commands.async_set_favorite", AsyncMock(return_value=True)
        ):
            await execute_coordinator_media_command(coord, "favorite_toggle")
        assert len(coord.media.favorite_overrides) <= 32
        assert "library://track/old_0" not in coord.media.favorite_overrides
        assert "library://track/cap_new" in coord.media.favorite_overrides
        btn_press_calls.clear()

        # Pause command syncs persisted media position cleanly
        coord.media.last_media_position = 51.0
        await execute_coordinator_media_command(coord, "pause")
        assert build_persisted_snapshot(coord)["last_media_position"] == 51.0
        pause_calls.clear()

        # 6. read_live_ma_queue_state: raising pqs.get -> fallback tuple; list items + top-level favorite
        def _boom_get(_qid: str) -> Any:
            raise RuntimeError("queue offline")

        ma_entry = seed_ma_player(
            hass,
            runtime_data=SimpleNamespace(
                mass=SimpleNamespace(
                    player_queues=SimpleNamespace(get=_boom_get),
                    players=SimpleNamespace(get=lambda _uid: None),
                )
            ),
            extra_attrs={
                "media_title": "Fav Song",
                "media_artist": "Fav Artist",
                "media_content_id": "library://track/321",
            },
        )
        await hass.async_block_till_done()
        get_domain_data(hass).ma_counterpart_cache.clear()
        assert read_live_ma_queue_state(hass, "media_player.ma_pocket") == (
            None,
            "",
            None,
            None,
            "",
            False,
        )

        live_queue_dict: dict[str, Any] = {
            "shuffle_enabled": True,
            "repeat_mode": "one",
            "items": [{"queue_item_id": "q1"}, {"queue_item_id": "q2"}, {"queue_item_id": "q3"}],
            "current_item": {
                "favorite": True,
                "uri": "library://track/500",
                "media_item": {"name": "Track 500"},
            },
            "is_dynamic": False,
        }
        ma_entry.runtime_data = SimpleNamespace(
            mass=SimpleNamespace(
                player_queues=SimpleNamespace(
                    get=lambda qid: live_queue_dict if qid == "ma_queue_pocket" else None
                ),
                players=SimpleNamespace(get=lambda _uid: None),
            )
        )
        assert read_live_ma_queue_state(hass, "media_player.ma_pocket") == (
            True,
            "one",
            True,
            3,
            "library://track/500",
            False,
        )

        # 7. shuffle_toggle falls back to s_attrs["shuffle"] then live_shuf when m_attrs omits shuffle
        for spk_attrs in (
            {"media_title": "Fav Song", "shuffle": True, "volume_level": 0.5},
            {"media_title": "Fav Song", "volume_level": 0.5},
        ):
            hass.states.async_set("media_player.pocket_assistant_music", STATE_PLAYING, spk_attrs)
            await execute_coordinator_media_command(coord, "shuffle_toggle")
            await hass.async_block_till_done()
        assert [c.data for c in shuffle_calls] == [
            {"entity_id": "media_player.ma_pocket", "shuffle": False},
            {"entity_id": "media_player.ma_pocket", "shuffle": False},
        ]

        # 8. favorite_toggle prefers native button.<player>_favorite_current_song & degrades cleanly without mass
        ma_ent_reg = er.async_get(hass).async_get("media_player.ma_pocket")
        assert ma_ent_reg is not None and ma_ent_reg.device_id is not None
        er.async_get(hass).async_get_or_create(
            "button",
            "music_assistant",
            "ma_pocket_fav_btn",
            suggested_object_id="ma_pocket_favorite_current_song",
            config_entry=ma_entry,
            device_id=ma_ent_reg.device_id,
            translation_key="favorite_now_playing",
        )
        ma_entry.runtime_data = None
        btn_press_calls.clear()
        await execute_coordinator_media_command(coord, "favorite_toggle")
        assert [c.data for c in btn_press_calls] == [{"entity_id": "button.ma_pocket_favorite_current_song"}]
        await execute_coordinator_media_command(coord, "favorite_toggle")

        # 9. play respects resuming_guard_until early return
        coord.media.resuming_guard_until = time.monotonic() + 60.0
        await execute_coordinator_media_command(coord, "play")
        await hass.async_block_till_done()
        assert play_calls == []
        coord.media.resuming_guard_until = 0.0

        # 10. toggle dispatches pause when playing and play when paused
        await execute_coordinator_media_command(coord, "toggle")
        await hass.async_block_till_done()
        assert [c.data for c in pause_calls] == [{"entity_id": "media_player.ma_pocket"}]

        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PAUSED,
            {"media_title": "Fav Song", "volume_level": 0.5},
        )
        ma_st_cur = hass.states.get("media_player.ma_pocket")
        assert ma_st_cur is not None
        hass.states.async_set("media_player.ma_pocket", STATE_PAUSED, dict(ma_st_cur.attributes))
        await execute_coordinator_media_command(coord, "toggle")
        await hass.async_block_till_done()
        assert [c.data for c in play_calls] == [{"entity_id": "media_player.ma_pocket"}]

        # 11. mute_toggle falls back to ma_target when local speaker is unavailable
        hass.states.async_set("media_player.pocket_assistant_music", STATE_UNAVAILABLE)
        ma_st_mute = hass.states.get("media_player.ma_pocket")
        assert ma_st_mute is not None
        hass.states.async_set(
            "media_player.ma_pocket",
            STATE_PLAYING,
            {**dict(ma_st_mute.attributes), "is_volume_muted": False},
        )
        await execute_coordinator_media_command(coord, "mute_toggle")
        await hass.async_block_till_done()
        assert [c.data for c in mute_calls] == [
            {"entity_id": "media_player.ma_pocket", "is_volume_muted": True}
        ]
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {"media_title": "Fav Song", "volume_level": 0.5},
        )

        # 12. join handles string and list group_members, MA translation, invalid prefix, self/dup skip
        kitchen_dev = register_device(
            hass,
            config_entry_id="esp_entry_kitchen",
            entry_domain="esphome",
            connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:02")},
            identifiers={("esphome", "aa:bb:cc:dd:ee:02")},
            name="Kitchen Speaker",
        )
        register_entity(
            hass,
            "media_player.kitchen_spk",
            platform="esphome",
            device_id=kitchen_dev.id,
            config_entry_id="esp_entry_kitchen",
        )
        hass.states.async_set("media_player.kitchen_spk", STATE_IDLE)
        seed_ma_player(
            hass,
            entry_id="entry_ma_cov",
            ma_entity="media_player.ma_kitchen",
            queue_id="ma_queue_kitchen",
            mac="aa:bb:cc:dd:ee:02",
            state=STATE_IDLE,
        )
        await hass.async_block_till_done()
        get_domain_data(hass).ma_counterpart_cache.clear()

        await execute_coordinator_media_command(coord, "join", group_members="media_player.kitchen_spk")
        await execute_coordinator_media_command(
            coord,
            "join",
            group_members=[
                "sensor.ignore_me",
                "media_player.ma_pocket",
                "media_player.kitchen_spk",
                "media_player.kitchen_spk",
                "media_player.unlinked_spk",
            ],
        )
        await execute_coordinator_media_command(coord, "join", group_members=["sensor.only_bad"])
        await hass.async_block_till_done()
        assert [c.data for c in join_calls] == [
            {"entity_id": "media_player.ma_pocket", "group_members": ["media_player.ma_kitchen"]},
            {
                "entity_id": "media_player.ma_pocket",
                "group_members": ["media_player.ma_kitchen", "media_player.unlinked_spk"],
            },
        ]

        # 13. clear_queue resets spinup guard, zeroes cached MA queue count, and calls clear_playlist
        coord.media.transfer_hold_spinup_until = time.monotonic() + 10.0
        get_domain_data(hass).ma_queue_counts["media_player.ma_pocket"] = 9
        await execute_coordinator_media_command(coord, "clear_queue")
        await hass.async_block_till_done()
        assert coord.media.transfer_hold_spinup_until == 0.0
        assert get_domain_data(hass).ma_queue_counts["media_player.ma_pocket"] == 0
        assert [c.data for c in clear_calls] == [{"entity_id": "media_player.ma_pocket"}]

        # 14. lyrics_fetch invokes async_fetch_and_push_music_lyrics and pushes to ESPHome action
        await execute_coordinator_media_command(coord, "lyrics_fetch", media_id="Fav Song|Fav Artist")
        assert coord.media.lyrics_watch_active is True
        assert len(lyrics_push_calls) >= 1
    finally:
        clear_lyrics_cache(hass)
        clear_ma_counterpart_cache(hass)
        await flush_debouncers(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_state_payload_caps_fallbacks_artwork_and_queue_count(hass: Any, setup_latter_hub: Any) -> None:
    """Cover state_payload caps edge cases, mute fallbacks, spinup clear, idle restore, art retention, queue counts, and timestamps."""
    hass.states.async_set("media_player.vol_unavail", STATE_UNAVAILABLE)
    hass.states.async_set("sensor.vol_dummy", "40")
    hass.states.async_set("number.vol_slider", "50", {"min": 0, "max": 100})
    hass.states.async_set("media_player.step_only_amp", "on", {"supported_features": VOLUME_STEP_FLAG})
    hass.states.async_set(
        "media_player.marantz_avr_cap",
        "on",
        {"supported_features": VOLUME_SET_FLAG | VOLUME_MUTE_FLAG | VOLUME_STEP_FLAG},
    )

    full_vol_spk = State(
        "media_player.garage_hifi",
        STATE_PLAYING,
        {"supported_features": 1 | VOLUME_SET_FLAG | VOLUME_MUTE_FLAG},
    )
    for spk_state, vol_target, exp_caps in (
        (
            State("media_player.bad_sf", STATE_PLAYING, {"supported_features": "bad"}),
            "media_player.vol_unavail",
            MEDIA_CAP_DEFAULT_TRANSPORT,
        ),
        (
            State("media_player.pause_only", STATE_PLAYING, {"supported_features": 1}),
            "sensor.vol_dummy",
            MEDIA_CAP_PAUSE,
        ),
        (None, "number.vol_slider", MEDIA_CAP_VOLUME_SET),
        (full_vol_spk, "media_player.step_only_amp", MEDIA_CAP_PAUSE),
        (full_vol_spk, "number.vol_slider", MEDIA_CAP_PAUSE | MEDIA_CAP_VOLUME_SET),
        (
            full_vol_spk,
            "media_player.marantz_avr_cap",
            MEDIA_CAP_PAUSE | MEDIA_CAP_VOLUME_SET | MEDIA_CAP_VOLUME_MUTE,
        ),
    ):
        assert compute_media_caps(hass, spk_state, None, None, vol_target) == exp_caps

    assert _read_muted_from_targets(hass, "", {"is_volume_muted": True}, {}) is True
    assert _read_muted_from_targets(hass, "", {}, {"is_volume_muted": True}) is True
    assert _read_muted_from_targets(hass, "", {}, {}) is False

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    try:
        updated_dt = dt_util.utcnow()
        coord.media.transfer_hold_spinup_until = time.monotonic() + 15.0
        base_art_track = {
            "friendly_name": "Pocket Speaker",
            "media_title": "Art Track",
            "media_artist": "Art Artist",
            "media_album_name": "Art Album",
            "volume_level": 0.55,
        }
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {
                **base_art_track,
                "media_duration": 180,
                "media_position": 25,
                "media_position_updated_at": updated_dt,
                "entity_picture": "/api/media_player_proxy/media_player.pocket_assistant_music?token=t1",
                "shuffle": True,
                "queue_count": 7,
                "is_volume_muted": True,
            },
        )
        coord.domain_cache.clear("active_media")
        st1, attrs1 = build_active_media_payload(coord)
        assert st1 == STATE_PLAYING
        assert coord.media.transfer_hold_spinup_until == 0.0
        assert attrs1["queue_count"] == 7
        assert attrs1["position_updated_at"] == int(updated_dt.timestamp())
        assert attrs1["shuffle"] is True
        assert attrs1["muted"] is True
        first_art_url = attrs1["art_url"]
        assert first_art_url

        # 2. Missing entity_picture on same track retains cached art_url; list items count; ISO & invalid timestamps
        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {
                **base_art_track,
                "media_duration": 180,
                "media_position": 30,
                "media_position_updated_at": "2026-11-22T12:00:00+00:00",
                "items": ["q1", "q2", "q3"],
            },
        )
        coord.domain_cache.clear("active_media")
        _, attrs2 = build_active_media_payload(coord)
        assert attrs2["art_url"] == first_art_url
        assert attrs2["queue_count"] == 3
        assert attrs2["position_updated_at"] > 0

        hass.states.async_set(
            "media_player.pocket_assistant_music",
            STATE_PLAYING,
            {**base_art_track, "media_position_updated_at": "not-a-datetime"},
        )
        coord.domain_cache.clear("active_media")
        assert build_active_media_payload(coord)[1]["position_updated_at"] == 0

        # 3. Idle local speaker without title restores last_media_* snapshot fields
        coord.media.transfer_hold_until = 0.0
        coord.media.last_media_title = "Remembered Song"
        coord.media.last_media_artist = "Remembered Artist"
        coord.media.last_media_album = "Remembered Album"
        coord.media.last_media_duration = 215.0
        coord.media.last_media_position = 64.0
        coord.media.last_media_type = "podcast"
        hass.states.async_set("media_player.pocket_assistant_music", STATE_IDLE, {"volume_level": 0.5})
        coord.domain_cache.clear("active_media")
        st3, attrs3 = build_active_media_payload(coord)
        assert st3 == STATE_IDLE
        assert attrs3["title"] == "Remembered Song"
        assert attrs3["artist"] == "Remembered Artist"
        assert attrs3["album"] == "Remembered Album"
        assert attrs3["duration"] == 215.0
        assert attrs3["position"] == 64.0
        assert attrs3["media_type"] == "podcast"

        # 4. Volume & mute fall back to MA counterpart attributes when local speaker omits them
        seed_ma_player(
            hass,
            entry_id="entry_ma_state_payload",
            ma_entity="media_player.ma_pocket",
            queue_id="ma_queue_pocket",
            mac="aa:bb:cc:dd:ee:01",
            extra_attrs={
                "volume_level": 0.37,
                "is_volume_muted": True,
                "media_title": "MA Volume Track",
            },
        )
        hass.states.async_set(
            "media_player.pocket_assistant_music", STATE_PLAYING, {"media_title": "MA Volume Track"}
        )
        await hass.async_block_till_done()
        get_domain_data(hass).ma_counterpart_cache.clear()
        coord.domain_cache.clear("active_media")
        _, attrs4 = build_active_media_payload(coord)
        assert attrs4["volume"] == 0.37
        assert attrs4["muted"] is True
    finally:
        clear_ma_counterpart_cache(hass)
        await flush_debouncers(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_linking_helpers_sendspin_mass_identity_and_grace_timer(hass: Any) -> None:
    """Cover linking parsers, direct runtime mass lookup, Sendspin/protocol extraction, via_device, and grace expiry."""
    assert peek_domain_data(hass) is None
    clear_ma_counterpart_cache(hass)
    assert peek_domain_data(hass) is None

    assert parse_opt_float("not_a_float") is None
    assert parse_opt_float(object()) is None
    assert parse_float("bad", 3.5) == 3.5

    assert interpolate_speaker_position(None) == 0.0
    st_clamped = State(
        "media_player.interp_clamped",
        STATE_PLAYING,
        {
            "media_duration": 100.0,
            "media_position": 20.0,
            "media_position_updated_at": dt_util.utcnow() - timedelta(seconds=120),
        },
    )
    assert interpolate_speaker_position(st_clamped) == 100.0
    st_unbounded = State(
        "media_player.interp_open",
        STATE_PLAYING,
        {
            "media_duration": 0.0,
            "media_position": 10.0,
            "media_position_updated_at": dt_util.utcnow() - timedelta(seconds=15),
        },
    )
    assert interpolate_speaker_position(st_unbounded) >= 24.0

    assert suggest_ma_player((None, "BoardX"), [("media_player.a", "Latter", "BoardX")]) is None
    assert suggest_ma_player(("Latter", ""), [("media_player.a", "Latter", "BoardX")]) is None

    class _BoomPlayers:
        def get(self, _pid: str) -> Any:
            raise RuntimeError("lookup failed")

    with patch(
        "custom_components.latter.media.ma_backend.get_ma_mass_client",
        return_value=SimpleNamespace(players=_BoomPlayers()),
    ):
        assert lookup_mass_player(hass, "p1") is None
    iter_mass = SimpleNamespace(players=[{"player_id": "p0"}, {"player_id": "p2", "name": "Found"}])
    with patch("custom_components.latter.media.ma_backend.get_ma_mass_client", return_value=iter_mass):
        assert lookup_mass_player(hass, "p2") == {"player_id": "p2", "name": "Found"}
        assert lookup_mass_player(hass, "missing") is None

    direct_runtime = SimpleNamespace(
        player_queues=SimpleNamespace(get=lambda qid: {"queue_id": qid} if qid == "grp_queue_9" else None),
        players=SimpleNamespace(
            get=lambda uid: SimpleNamespace(active_source="grp_queue_9") if uid == "uid_player_9" else None
        ),
    )
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant Direct",
        entry_id="entry_ma_direct",
        data={},
    )
    if hasattr(ma_entry, "mock_state"):
        ma_entry.mock_state(hass, ConfigEntryState.LOADED)
    ma_entry.runtime_data = direct_runtime
    assert get_ma_mass_client(hass) is None
    ma_entry.runtime_data = SimpleNamespace(mass=direct_runtime)
    assert get_ma_mass_client(hass) is direct_runtime

    assert resolve_ma_queue_id_sync(hass, "") == ""
    ma_ent = register_entity(
        hass,
        "media_player.ma_uid_only",
        platform="music_assistant",
        config_entry=ma_entry,
        unique_id="uid_player_9",
    )
    assert resolve_ma_queue_id_sync(hass, "media_player.ma_uid_only", direct_runtime) == "grp_queue_9"

    err_mass = SimpleNamespace(players=_BoomPlayers(), player_queues=SimpleNamespace(get=lambda _: None))
    assert resolve_ma_queue_id_sync(hass, "media_player.ma_uid_only", err_mass) == "uid_player_9"

    esp_ss = add_mock_entry(
        hass,
        domain="esphome",
        title="Sendspin Node",
        entry_id="esp_sendspin_1",
        data={"device_name": "sendspin_node"},
        version=1,
    )
    esp_ss.runtime_data = SimpleNamespace(
        device_capabilities={"sendspin": {"client_id": "", "feature_flags": 7}}
    )
    blank_esp = SimpleNamespace(domain="esphome", entry_id="")
    cids, pending = _collect_sendspin_from_config_entries(hass, [None, ma_entry, blank_esp, esp_ss, esp_ss])
    assert cids == set()
    assert pending is True

    hass.data["esphome"] = SimpleNamespace(sendspin_client_ids={"ss_client_42": esp_ss.entry_id})
    try:
        assert _collect_sendspin_from_config_entries(hass, [esp_ss]) == ({"ss_client_42"}, False)
    finally:
        hass.data.pop("esphome", None)

    assert _extract_esphome_sendspin_info(hass, ["missing_device_id"]) == (set(), False)

    buckets: tuple[set[str], set[str], set[str]] = (set(), set(), set())
    _record_protocol_or_entity("", "sendspin", buckets)
    _record_protocol_or_entity("native", "sendspin", buckets)
    assert buckets == (set(), set(), set())
    _record_protocol_or_entity("media_player.esp_1", "hass_players", buckets)
    _record_protocol_or_entity("aa:bb:cc:dd:ee:88", "sendspin", buckets)
    assert buckets == ({"aa:bb:cc:dd:ee:88"}, {"media_player.esp_1"}, {"aa:bb:cc:dd:ee:88"})

    info_macs: set[str] = set()
    info_protos: set[str] = set()
    _collect_mass_device_info(None, info_macs, info_protos)
    assert info_macs == set()
    assert info_protos == set()
    _collect_mass_device_info(
        {"mac_address": "11:22:33:44:55:66", "identifiers": ["not_a_mapping"]}, info_macs, info_protos
    )
    assert info_macs == {"11:22:33:44:55:66"}
    _collect_mass_device_info(
        {"identifiers": {"blank": "", "device_uuid": "uuid-abc-123", "mac": "aa:bb:cc:dd:ee:77"}},
        info_macs,
        info_protos,
    )
    assert "aa:bb:cc:dd:ee:77" in info_macs
    assert info_protos == {"uuid-abc-123"}

    assert _extract_mass_player_identity(hass, None) == (set(), set(), set())
    rich_player = {
        "player_id": "aa:bb:cc:dd:ee:44",
        "provider": "sendspin",
        "device_info": {
            "mac_address": "aa:bb:cc:dd:ee:45",
            "identifiers": {"empty": "", "uuid": "dev-uuid-9"},
        },
        "protocols": [
            {"protocol_id": "native", "domain": "sendspin"},
            {"protocol_id": "media_player.esp_linked", "domain": "hass_players"},
            {"protocol_id": "aa:bb:cc:dd:ee:46", "domain": "sendspin"},
        ],
        "output_protocols": [
            {
                "output_protocol_id": "out_proto_9",
                "protocol_domain": "sendspin",
                "derived_from": "aa:bb:cc:dd:ee:47",
            }
        ],
    }
    ma_entry.runtime_data = SimpleNamespace(
        mass=SimpleNamespace(
            player_queues=SimpleNamespace(get=lambda _qid: None),
            players=SimpleNamespace(get=lambda uid: rich_player if uid == "uid_player_9" else None),
        )
    )
    macs, ha_ents, protos = _extract_mass_player_identity(hass, ma_ent)
    assert {
        "aa:bb:cc:dd:ee:44",
        "aa:bb:cc:dd:ee:45",
        "aa:bb:cc:dd:ee:46",
        "aa:bb:cc:dd:ee:47",
    } <= macs
    assert ha_ents == {"media_player.esp_linked"}
    assert {"dev-uuid-9", "out_proto_9", "aa:bb:cc:dd:ee:44", "aa:bb:cc:dd:ee:47"} <= protos

    _c_macs1, _c_ha1, c_protos1 = _candidate_identity(hass, ma_ent, None)
    assert "out_proto_9" in c_protos1
    ma_entry.runtime_data = None
    _c_macs2, _c_ha2, c_protos2 = _candidate_identity(hass, ma_ent, None)
    assert "out_proto_9" in c_protos2

    parent_dev = register_device(
        hass,
        config_entry_id=esp_ss.entry_id,
        identifiers={("esphome", "parent_bridge")},
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:10")},
        name="Parent Bridge",
    )
    child_dev = register_device(
        hass,
        config_entry_id=esp_ss.entry_id,
        identifiers={("esphome", "child_node")},
        via_device_id=parent_dev.id,
        name="Child Node",
    )
    assert parent_dev.id in _collect_device_target_identity(hass, esphome_device_id=child_dev.id).dev_ids

    _arm_ma_reconnect_grace(hass, "")
    captured: list[Any] = []
    domain_data = get_domain_data(hass)
    with patch.object(
        linking_mod,
        "async_call_later",
        side_effect=lambda _hass, _delay, cb: (captured.append(cb), lambda: None)[1],
    ):
        _arm_ma_reconnect_grace(hass, "media_player.ma_uid_only")
        assert len(captured) == 1
        domain_data.ma_reconnect_until["media_player.ma_uid_only"] = time.monotonic() - 1.0
        domain_data.ma_counterpart_cache["media_player.stale"] = (None, False, time.monotonic())
        captured[0](dt_util.utcnow())
        assert domain_data.ma_reconnect_timer is None
        assert "media_player.ma_uid_only" not in domain_data.ma_reconnect_until
        assert domain_data.ma_counterpart_cache == {}

    clear_ma_counterpart_cache(hass)


async def test_linking_hub_peers_pending_sendspin_cache_and_healing(hass: Any, setup_latter_hub: Any) -> None:
    """Cover peer exclusion, BLE-tag skip, pending Sendspin grace arming, malformed cache eviction, re-entrancy guard, and heal rebind."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_ble_tag=True)
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]
    domain_data = get_domain_data(hass)

    try:
        assert suggest_ma_player_for(hass, tag_coord) is None
        assert _collect_bound_peer_ma_links(hass, coord.esphome_device_id, set(), exclude_coord=None) == (
            set(),
            set(),
        )

        esp_entry = hass.config_entries.async_get_entry("esp_entry_pocket_assistant")
        assert esp_entry is not None
        esp_entry.runtime_data = SimpleNamespace(
            device_capabilities={"sendspin": {"client_id": "", "feature_flags": 1}}
        )
        domain_data.ma_counterpart_cache.clear()
        assert resolve_ma_counterpart_entity(hass, "media_player.pocket_assistant_music") is None
        assert "media_player.pocket_assistant_music" in domain_data.ma_reconnect_until
        esp_entry.runtime_data = None
        clear_ma_counterpart_cache(hass)

        domain_data.ma_counterpart_cache["media_player.pocket_assistant_music"] = (
            "bad_len",  # type: ignore[assignment]
            True,
        )
        assert resolve_ma_counterpart_entity(hass, "media_player.pocket_assistant_music") is None
        repaired = domain_data.ma_counterpart_cache["media_player.pocket_assistant_music"]
        assert isinstance(repaired, tuple) and len(repaired) == 4

        domain_data.healing_ma_links = True
        async_heal_coordinator_ma_links(hass)
        assert domain_data.healing_ma_links is True
        domain_data.healing_ma_links = False

        seed_ma_player(
            hass,
            entry_id="entry_ma_heal",
            ma_entity="media_player.ma_pocket",
            queue_id="ma_queue_pocket",
            mac="aa:bb:cc:dd:ee:01",
            state=STATE_PLAYING,
        )
        assert suggest_ma_player_for(hass, coord) == "media_player.ma_pocket"

        coord.media.tracked_ma_counterpart = None
        with patch.object(coord, "async_notify_listeners", wraps=coord.async_notify_listeners) as mock_notify:
            async_heal_coordinator_ma_links(hass)
            assert coord.media.tracked_ma_counterpart == "media_player.ma_pocket"
            assert mock_notify.call_count >= 1
        await flush_debouncers(hass)

        clear_ma_counterpart_cache(hass)
        assert domain_data.ma_state_unsub is None
        assert domain_data.ma_tracked_state_entities == frozenset()
        resolve_ma_counterpart_entity(hass, "media_player.pocket_assistant_music")
        assert {
            "media_player.pocket_assistant_music",
            "media_player.ma_pocket",
        } <= domain_data.ma_tracked_state_entities

        register_entity(
            hass, "media_player.unrelated_sonos", platform="sonos", config_entry_id="sonos_entry_1"
        )
        await hass.async_block_till_done()
        assert "media_player.unrelated_sonos" not in domain_data.ma_tracked_state_entities

        with patch.object(
            linking_mod,
            "async_heal_coordinator_ma_links",
            wraps=linking_mod.async_heal_coordinator_ma_links,
        ) as heal_spy:
            hass.states.async_set("sensor.unrelated_temp", "72")
            hass.states.async_set("light.unrelated_lamp", "on")
            hass.states.async_set("media_player.unrelated_sonos", STATE_UNAVAILABLE)
            hass.states.async_set("media_player.unrelated_sonos", STATE_PLAYING)
            await hass.async_block_till_done()
            assert heal_spy.call_count == 0

            seed_ma_player(
                hass,
                entry_id="entry_ma_heal",
                ma_entity="media_player.ma_dynamic",
                queue_id="ma_queue_dynamic",
                mac="aa:bb:cc:dd:ee:99",
                state=STATE_PLAYING,
            )
            await hass.async_block_till_done()
            assert "media_player.ma_dynamic" in domain_data.ma_tracked_state_entities

            hass.states.async_set("media_player.ma_dynamic", STATE_UNAVAILABLE)
            await hass.async_block_till_done()
            assert "media_player.ma_dynamic" in domain_data.ma_reconnect_until
            assert heal_spy.call_count >= 1

            hass.states.async_set("media_player.ma_dynamic", STATE_PLAYING)
            await hass.async_block_till_done()
            assert "media_player.ma_dynamic" not in domain_data.ma_reconnect_until

        clear_ma_counterpart_cache(hass)
        assert domain_data.ma_state_unsub is None
        assert domain_data.ma_tracked_state_entities == frozenset()
    finally:
        clear_ma_counterpart_cache(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_playback_volume_step_prefers_native_over_set(hass: Any) -> None:
    """Verify up/down prefer native volume_up/volume_down and fall back to volume_set only when step is unsupported."""
    mp_up_calls = mock_service(hass, "media_player", "volume_up")
    mp_down_calls = mock_service(hass, "media_player", "volume_down")
    mp_set_calls = mock_service(hass, "media_player", "volume_set")

    hass.states.async_set(
        "media_player.marantz_avr",
        STATE_PLAYING,
        {"volume_level": 0.40, "supported_features": VOLUME_SET_FLAG | VOLUME_STEP_FLAG},
    )
    assert await async_execute_volume_action(hass, "media_player.marantz_avr", "up") is True
    assert await async_execute_volume_action(hass, "media_player.marantz_avr", "up", volume_pct=45) is True
    assert await async_execute_volume_action(hass, "media_player.marantz_avr", "down") is True
    assert await async_execute_volume_action(hass, "media_player.marantz_avr", "set", volume_pct=52) is True
    await hass.async_block_till_done()
    assert len(mp_up_calls) == 2
    assert len(mp_down_calls) == 1
    assert [c.data for c in mp_set_calls] == [{"entity_id": "media_player.marantz_avr", "volume_level": 0.52}]

    mp_up_calls.clear()
    mp_down_calls.clear()
    mp_set_calls.clear()

    hass.states.async_set(
        "media_player.set_only_spk",
        STATE_PLAYING,
        {"volume_level": 0.40, "supported_features": VOLUME_SET_FLAG},
    )
    assert await async_execute_volume_action(hass, "media_player.set_only_spk", "up") is True
    assert await async_execute_volume_action(hass, "media_player.set_only_spk", "down") is True
    assert await async_execute_volume_action(hass, "media_player.set_only_spk", "up", volume_pct=65) is True
    await hass.async_block_till_done()
    assert mp_up_calls == []
    assert mp_down_calls == []
    assert [c.data for c in mp_set_calls] == [
        {"entity_id": "media_player.set_only_spk", "volume_level": 0.45},
        {"entity_id": "media_player.set_only_spk", "volume_level": 0.35},
        {"entity_id": "media_player.set_only_spk", "volume_level": 0.65},
    ]


async def test_playback_podcast_start_item_respects_sort_pref(hass: Any, setup_latter_hub: Any) -> None:
    """Verify podcast container playback passes `start_item='latest'` unless Oldest on Top."""
    entry, _sys, coord = await setup_latter_hub(hass)
    assert coord is not None
    ma_calls: list[dict[str, Any]] = []
    try:
        seed_ma_player(
            hass,
            entry_id="entry_ma_pod_start",
            ma_entity="media_player.ma_pocket",
            queue_id="ma_queue_pocket",
            mac="aa:bb:cc:dd:ee:01",
            state=STATE_IDLE,
        )
        clear_ma_counterpart_cache(hass)
        mock_service(hass, "music_assistant", "play_media", lambda call: ma_calls.append(dict(call.data)))

        for kwargs in (
            {"media_id": "library://podcast/10", "media_type": "podcast", "enqueue": "play"},
            {"media_id": "library://podcast/10", "media_type": None, "enqueue": "replace"},
            {"media_id": "library://podcast/10", "media_type": "podcast", "radio_mode": True},
            {
                "media_id": "library://podcast_episode/42",
                "media_type": "podcast_episode",
                "enqueue": "play",
            },
        ):
            await execute_coordinator_media_command(coord, "play_media", **kwargs)

        hass.config_entries.async_update_subentry(
            entry, coord.subentry, data={**coord.subentry.data, "podcast_sort_order": "oldest_on_top"}
        )
        await execute_coordinator_media_command(
            coord, "play_media", media_id="library://podcast/10", media_type="podcast", enqueue="play"
        )
        await hass.async_block_till_done()

        assert ma_calls == [
            {
                "entity_id": "media_player.ma_pocket",
                "media_id": "library://podcast/10",
                "media_type": "podcast",
                "enqueue": "play",
                "start_item": "latest",
            },
            {
                "entity_id": "media_player.ma_pocket",
                "media_id": "library://podcast/10",
                "media_type": "podcast",
                "enqueue": "replace",
                "start_item": "latest",
            },
            {
                "entity_id": "media_player.ma_pocket",
                "media_id": "library://podcast/10",
                "media_type": "podcast",
                "radio_mode": True,
            },
            {
                "entity_id": "media_player.ma_pocket",
                "media_id": "library://podcast_episode/42",
                "media_type": "podcast_episode",
                "enqueue": "play",
            },
            {
                "entity_id": "media_player.ma_pocket",
                "media_id": "library://podcast/10",
                "media_type": "podcast",
                "enqueue": "play",
            },
        ]
    finally:
        clear_ma_counterpart_cache(hass)
        await flush_debouncers(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ma_211_non_speaker_filtering_and_nullable_favorite(hass: Any) -> None:
    """MA 2.11.0 non-audio players (controller/light/display) and tri-state nullable favorites."""
    mass_players = {
        "ctrl_model_only": SimpleNamespace(
            player_id="ctrl_model_only", type=SimpleNamespace(value="controller")
        ),
        "pair_model_only": SimpleNamespace(
            player_id="pair_model_only", type=SimpleNamespace(value="stereo_pair")
        ),
    }
    ma_entry = add_mock_entry(hass, domain="music_assistant", title="Music Assistant")
    if hasattr(ma_entry, "mock_state"):
        ma_entry.mock_state(hass, ConfigEntryState.LOADED)
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    cases = [
        ("ctrl_attr", "media_player.ma_knob", {"mass_player_type": "controller"}, True),
        ("light_attr", "media_player.ma_wled", {"mass_player_type": "light"}, True),
        ("disp_attr", "media_player.ma_screen", {"mass_player_type": "display"}, True),
        ("dashboard:tv1", "media_player.ma_dash", {}, True),
        ("tv_cls", "media_player.ma_tv_cls", {"device_class": "tv"}, True),
        ("ctrl_model_only", "media_player.ma_knob_model", {}, True),
        (
            "spk_normal",
            "media_player.ma_desk",
            {"mass_player_type": "player", "device_class": "speaker"},
            False,
        ),
        (
            "grp_normal",
            "media_player.ma_group",
            {"mass_player_type": "group", "device_class": "speaker"},
            False,
        ),
        ("pair_model_only", "media_player.ma_pair", {"device_class": "speaker"}, False),
    ]
    for uid, eid, attrs, expect_non_speaker in cases:
        reg_ent = register_entity(hass, eid, platform="music_assistant", config_entry=ma_entry, unique_id=uid)
        hass.states.async_set(eid, STATE_IDLE, attrs)
        st = hass.states.get(eid)
        assert st is not None
        assert is_ma_non_speaker_entity(hass, reg_ent) is expect_non_speaker
        assert is_music_assistant_player(hass, st) is (not expect_non_speaker)

    assert er.async_get(hass).async_get("media_player.ma_knob") is not None

    # Tri-state nullable favorite (MA 2.11.0): un-liking transitions True -> None (neutral)
    coord = SimpleNamespace(media=SimpleNamespace(favorite_overrides={}))
    coord.media.favorite_overrides["library://track/99"] = (False, True)
    coord.media.favorite_overrides["song|artist"] = (False, True)
    assert resolve_effective_favorite(coord, "Song", "Artist", "library://track/99", True) is False
    assert "library://track/99" in coord.media.favorite_overrides
    assert resolve_effective_favorite(coord, "Song", "Artist", "library://track/99", None) is False
    assert "library://track/99" not in coord.media.favorite_overrides
    assert "song|artist" not in coord.media.favorite_overrides
    assert resolve_effective_favorite(coord, "Song", "Artist", "library://track/99", True) is True

    coord.media.favorite_overrides["library://track/100"] = (True, None)
    assert resolve_effective_favorite(coord, "New", "Artist", "library://track/100", None) is True
    assert "library://track/100" in coord.media.favorite_overrides
    assert resolve_effective_favorite(coord, "New", "Artist", "library://track/100", True) is True
    assert "library://track/100" not in coord.media.favorite_overrides


async def test_radio_stream_song_vs_station_favorite_lifecycle(hass: Any, setup_latter_hub: Any) -> None:
    """MA 2.11.2 (#9306/#9073): radio-song favorites stay separate from the radio station."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    btn_press_calls = mock_service(hass, "button", "press")

    fav_set_calls: list[tuple[str, bool | None]] = []

    async def _set_fav(uri: str, favorite: bool | None) -> None:
        fav_set_calls.append((uri, favorite))

    radio_queue = SimpleNamespace(
        queue_id="ma_queue_radio",
        shuffle_enabled=False,
        repeat_mode="off",
        items=1,
        is_dynamic=False,
        current_item=SimpleNamespace(media_item=SimpleNamespace(uri="library://radio/14", favorite=True)),
    )
    ma_entry = seed_ma_player(
        hass,
        entry_id="entry_ma_radio",
        ma_entity="media_player.ma_radio",
        queue_id="ma_queue_radio",
        mac="aa:bb:cc:dd:ee:44",
        runtime_data=SimpleNamespace(
            mass=SimpleNamespace(
                player_queues=SimpleNamespace(get=lambda _qid: radio_queue),
                music=SimpleNamespace(set_item_favorite=_set_fav),
            )
        ),
        state=STATE_PLAYING,
        extra_attrs={
            "media_title": "Midnight City",
            "media_artist": "M83",
            "media_album_name": "",
            "media_content_id": "library://radio/14",
            "media_content_type": "music",
        },
    )
    ma_ent = er.async_get(hass).async_get("media_player.ma_radio")
    assert ma_ent is not None and ma_ent.device_id
    register_entity(
        hass,
        "button.ma_radio_favorite_now_playing",
        platform="music_assistant",
        device_id=ma_ent.device_id,
        config_entry=ma_entry,
        unique_id="ma_queue_radio_favorite_now_playing",
        translation_key="favorite_now_playing",
    )
    hass.states.async_set("button.ma_radio_favorite_now_playing", "2026-12-24T00:00:00+00:00")

    mock_service(
        hass,
        "music_assistant",
        "get_library",
        make_ma_library_handler(
            {
                ("track", "*"): [
                    {
                        "name": "Midnight City",
                        "uri": "library://track/999",
                        "artists": [{"name": "Wrong Artist"}],
                    },
                    {
                        "name": "Midnight City",
                        "uri": "library://track/777",
                        "artists": [{"name": "M83"}],
                    },
                ]
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )

    radio_base = {
        "friendly_name": "MA ma_queue_radio",
        "active_queue": "ma_queue_radio",
        "media_content_id": "library://radio/14",
        "media_content_type": "music",
    }

    try:
        set_coordinator_active_speaker(coord, "media_player.ma_radio")

        # 1. Favorite radio station playing a recognized song must NOT inherit station favorite=True
        assert build_active_media_payload(coord)[1]["favorite"] is False

        await execute_coordinator_media_command(coord, "favorite_toggle")
        await hass.async_block_till_done()
        assert [c.data for c in btn_press_calls] == [{"entity_id": "button.ma_radio_favorite_now_playing"}]
        assert fav_set_calls == []
        assert "library://radio/14" not in coord.media.favorite_overrides
        assert build_active_media_payload(coord)[1]["favorite"] is True

        # 2. Advancing to the next song on the same favorite station automatically resets Heart to False
        hass.states.async_set(
            "media_player.ma_radio",
            STATE_PLAYING,
            {**radio_base, "media_title": "Starlight", "media_artist": "Muse"},
        )
        assert build_active_media_payload(coord)[1]["favorite"] is False

        # 3. Second Heart tap on the already-liked song unfavorites the artist-matched track, never the station
        hass.states.async_set(
            "media_player.ma_radio",
            STATE_PLAYING,
            {**radio_base, "media_title": "Midnight City", "media_artist": "M83"},
        )
        await execute_coordinator_media_command(coord, "favorite_toggle")
        await hass.async_block_till_done()
        assert fav_set_calls == [("library://track/777", None)]
        assert build_active_media_payload(coord)[1]["favorite"] is False

        # 4. Radio station break with no recognized song (empty artist) toggles the station via mass.music
        radio_queue.current_item.media_item.favorite = False
        hass.states.async_set(
            "media_player.ma_radio",
            STATE_PLAYING,
            {**radio_base, "media_title": "KEXP 90.3 FM", "media_artist": ""},
        )
        await execute_coordinator_media_command(coord, "favorite_toggle")
        await hass.async_block_till_done()
        assert len(btn_press_calls) == 1
        assert fav_set_calls == [("library://track/777", None), ("library://radio/14", True)]
    finally:
        clear_ma_counterpart_cache(hass)
        await flush_debouncers(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True
