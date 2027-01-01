"""Tests for Music Assistant active queue fetching, graceful fallback, and offset pagination."""

from __future__ import annotations

import json
from typing import Any

from homeassistant.core import SupportsResponse
import pytest

from custom_components.latter.const import RPC_MUSIC_BROWSE
from custom_components.latter.media import browse as ma_browse
from tests.helpers import (
    mock_service,
    seed_music_assistant,
)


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

    fifteen_items = [
        {
            "queue_item_id": f"q_item_{idx}",
            "name": f"Track {idx}",
            "media_item": {
                "name": f"Track {idx}",
                "uri": f"library://track/{100 + idx}",
                "artists": [{"name": f"Artist {idx}"}],
            },
        }
        for idx in range(15)
    ]
    _ma_entry, mass = seed_music_assistant(hass, queue_items=fifteen_items)
    assert mass is not None

    # Realistic HA 2026.12 get_queue payload: "items" is int count, "queue_items" is the paged slice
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
    assert get_queue_calls == [
        {"entity_id": "media_player.ma_pocket", "limit": 50, "offset": 0}
    ]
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
        coord,
        RPC_MUSIC_BROWSE,
        {
            "req_id": 42,
            "mode": "active_queue",
            "page": 1,
            "page_size": 5,
        },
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
async def test_active_queue_graceful_fallback_and_offset_pagination(
    hass: Any, setup_latter_hub: Any
) -> None:
    """When `mass` runtime client is unreachable and `items` is an int, fallback returns current + next item."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    _ma_entry, _ = seed_music_assistant(hass, with_runtime_mass=False)
    cur_item = {
        "queue_item_id": "qid_cur",
        "media_item": {
            "name": "Nutshell",
            "uri": "library://track/144",
            "artists": [{"name": "Alice In Chains"}],
        },
    }
    nxt_item = {
        "queue_item_id": "qid_next",
        "media_item": {
            "name": "I Stay Away",
            "uri": "library://track/145",
            "artists": [{"name": "Alice In Chains"}],
        },
    }
    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        lambda _call: {
            "media_player.ma_pocket": {
                "queue_id": "ma_queue_pocket",
                "items": 15,  # int! Must not short-circuit fallback to []
                "current_item": cur_item,
                "next_item": nxt_item,
            }
        },
        supports_response=SupportsResponse.ONLY,
    )

    # Pre-HA-2026.12 payloads lacking `queue_items` return empty cleanly (no legacy fallback shim).
    fallback_slots = await ma_browse.async_browse_media_items(
        hass=hass,
        mode="active_queue",
        speaker="media_player.pocket_assistant_music",
        last_speaker="media_player.pocket_assistant_music",
        local_speaker="media_player.pocket_assistant_music",
    )
    assert fallback_slots == []

    # Native HA 2026.12 `get_queue(limit, offset)` with 75 items: verify page 12 (offset=50) pagination
    seventy_five = [
        {
            "queue_item_id": f"q75_{i}",
            "media_item": {
                "name": f"Song {i}",
                "uri": f"library://track/{500 + i}",
                "artists": [{"name": "Band"}],
            },
        }
        for i in range(75)
    ]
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
        coord,
        RPC_MUSIC_BROWSE,
        {
            "req_id": 99,
            "mode": "active_queue",
            "page": 12,
            "page_size": 5,
        },
    )
    assert fetch_log == [("media_player.ma_pocket", 50, 55)]
    assert pushed_p12[0]["page"] == 12
    assert pushed_p12[0]["total_pages"] == 15
    p12_names = [r["n"] for r in json.loads(pushed_p12[0]["slots"])]
    assert p12_names == [f"Song {i} — Band" for i in range(55, 60)]

    assert await hass.config_entries.async_unload(entry.entry_id) is True
