"""Tests for LRC lyrics parsing, local/MA lyrics fetch & chunk push, unwrapped bio, and 120-char browse slots."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from typing import Any
import unittest
from unittest.mock import AsyncMock, patch

from homeassistant.const import STATE_PLAYING
from homeassistant.core import SupportsResponse
import pytest

from custom_components.latter.const import RPC_MUSIC_BROWSE
from custom_components.latter.media import (
    browse as ma_browse,
    commands as commands_mod,
    lyrics as lyrics_mod,
    lyrics as ma_lyrics,
    ma_backend as ma_backend_mod,
)
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from tests.helpers import (
    mock_service,
    seed_music_assistant,
)


def test_parse_lrc_lyrics_synced_multi_tag_and_plain_unwrapped() -> None:
    """LRC parser handles `[mm:ss.xx]`, `[mm:ss.xxx]`, `[mm:ss]`, multi-tag lines, 128-line cap, and unwrapped plain text."""
    raw_lrc = (
        "[ti:Would?]\n"
        "[ar:Alice In Chains]\n"
        "[00:12.00][00:45.50]Into the flood again\n"
        "[00:05]Know me broken by my master\n"
        "[00:18.250]Same old trip <00:19.10>it was back then\n"
        "[00:22.00]   \n"
        "[00:24.00]♪\n"
    )
    synced, lines = ma_lyrics.parse_lrc_lyrics(raw_lrc)
    assert synced is True
    assert lines == [
        {"t_ms": 5000, "text": "Know me broken by my master"},
        {"t_ms": 12000, "text": "Into the flood again"},
        {"t_ms": 18250, "text": "Same old trip it was back then"},
        {"t_ms": 45500, "text": "Into the flood again"},
    ]

    # Cap at 128 lines
    many_lrc = "\n".join(
        f"[{i // 60:02d}:{i % 60:02d}.00]Line {i}" for i in range(160)
    )
    synced_many, lines_many = ma_lyrics.parse_lrc_lyrics(many_lrc)
    assert synced_many is True
    assert len(lines_many) == 128
    assert lines_many[-1] == {"t_ms": 127000, "text": "Line 127"}

    # Plain lyrics: synced=False, t_ms=-1, NO width=32 hard wrapping!
    long_line = "So I made a big mistake, try to see once my way — this line is well over thirty-two characters wide"
    plain_synced, plain_lines = ma_lyrics.parse_lrc_lyrics(
        f"{long_line}\nSecond logical line"
    )
    assert plain_synced is False
    assert plain_lines == [
        {"t_ms": -1, "text": long_line},
        {"t_ms": -1, "text": "Second logical line"},
    ]

    # _extract_meta_strings prefers lrc_lyrics over plain lyrics
    extract_fn = (
        vars(ma_lyrics).get("extract_meta_strings") or ma_lyrics._extract_meta_strings
    )
    extracted_lyrics, extracted_bio = extract_fn(
        {
            "metadata": {
                "lyrics": "Plain lyrics without timestamps",
                "lrc_lyrics": "[00:10.00]Timestamped LRC line",
                "description": "Dirt is the second studio album by Alice In Chains, released in September 1992.",
            }
        }
    )
    assert extracted_lyrics == "[00:10.00]Timestamped LRC line"
    assert "September 1992" in extracted_bio


@pytest.mark.asyncio
async def test_lyrics_fetch_local_ma_synced_preference_chunk_push_cache_and_unwrapped_bio(
    hass: Any, setup_latter_hub: Any
) -> None:
    """`lyrics_fetch` resolves local MA synced LRC over plain lyrics (Zero-WAN), caches in LRU, and auto-pushes on track change."""
    ma_browse.clear_browse_cache(hass)
    ma_lyrics.clear_lyrics_cache(hass)
    entry, sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    seed_music_assistant(hass)

    pushed_lyrics: list[dict[str, Any]] = []
    pushed_slots: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        f"{coord.device_slug}_latter_set_music_lyrics",
        lambda call: pushed_lyrics.append(dict(call.data)),
    )
    mock_service(
        hass,
        "esphome",
        f"{coord.device_slug}_latter_set_slots",
        lambda call: pushed_slots.append(dict(call.data)),
    )

    long_album_bio = (
        "Dirt is the second studio album by the American rock band Alice in Chains, "
        "released on September 29, 1992, through Columbia Records with acclaim."
    )
    lib_track_calls: list[str] = []

    def _mock_get_library(call: Any) -> dict[str, Any]:
        mtype = call.data.get("media_type")
        search_q = str(call.data.get("search") or "")
        if mtype == "album":
            return {
                "items": [
                    {
                        "name": "Dirt",
                        "uri": "library://album/67",
                        "year": 1992,
                        "metadata": {"description": long_album_bio},
                    }
                ]
            }
        if mtype == "track":
            lib_track_calls.append(search_q)
            if "Rooster" in search_q:
                return {
                    "items": [
                        {
                            "name": "Rooster",
                            "uri": "library://track/68",
                            "artists": [{"name": "Alice In Chains"}],
                            "metadata": {
                                "lyrics": "Long unsynced plain lyric line preserved without thirty-two char wrapping",
                            },
                        }
                    ]
                }
            return {
                "items": [
                    {
                        "name": "Would?",
                        "uri": "library://track/67",
                        "artists": [{"name": "Alice In Chains"}],
                        "metadata": {
                            "lyrics": "Plain fallback line that should NOT win when lrc_lyrics exists",
                        },
                    },
                    {
                        "name": "Would?",
                        "uri": "library://track/67b",
                        "artists": [{"name": "Alice In Chains"}],
                        "metadata": {
                            "lrc_lyrics": "[00:08.50]Know me broken by my master\n[00:15.20]Teach thee on child of love hereafter",
                        },
                    },
                ]
            }
        return {"items": []}

    mock_service(
        hass,
        "music_assistant",
        "get_library",
        _mock_get_library,
        supports_response=SupportsResponse.ONLY,
    )

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MUSIC_BROWSE,
        {
            "req_id": 7,
            "mode": "lyrics_fetch",
            "page": 1,
            "page_size": 128,
            "search": json.dumps(["Would?", "Alice In Chains"], separators=(",", ":")),
        },
    )
    assert len(pushed_lyrics) == 1
    assert pushed_lyrics[0] == {
        "req_id": 7,
        "push_seq": 1,
        "chunk_index": 0,
        "chunk_count": 1,
        "track_key": '["Would?","Alice In Chains"]',
        "synced": True,
        "lines": json.dumps(
            [
                [8500, "Know me broken by my master"],
                [15200, "Teach thee on child of love hereafter"],
            ],
            separators=(",", ":"),
        ),
    }
    assert len(lib_track_calls) == 1

    # Second fetch hits the 64-entry LRU cache without calling get_library(track) again
    pushed_lyrics.clear()
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MUSIC_BROWSE,
        {
            "req_id": 8,
            "mode": "lyrics_fetch",
            "search": json.dumps(["Would?", "Alice In Chains"], separators=(",", ":")),
        },
    )
    assert len(pushed_lyrics) == 1
    assert pushed_lyrics[0]["req_id"] == 8
    assert len(lib_track_calls) == 1  # Cached!

    # Track change while lyrics_watch_active is True auto-pushes new lyrics (req_id=0)
    pushed_lyrics.clear()
    hass.states.async_set(
        "media_player.ma_pocket",
        "playing",
        {
            **dict(hass.states.get("media_player.ma_pocket").attributes),
            "media_title": "Rooster",
            "media_artist": "Alice In Chains",
            "media_album_name": "Dirt",
        },
    )
    await hass.async_block_till_done()
    assert len(pushed_lyrics) == 1
    assert pushed_lyrics[0]["req_id"] == 0
    assert pushed_lyrics[0]["track_key"] == '["Rooster","Alice In Chains"]'
    assert pushed_lyrics[0]["synced"] is False
    assert json.loads(pushed_lyrics[0]["lines"]) == [
        [-1, "Long unsynced plain lyric line preserved without thirty-two char wrapping"]
    ]

    # Bio emits deduplicated metadata (Release/Format + full unwrapped paragraphs, no duplicate Artist/Album)
    pushed_slots.clear()
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_MUSIC_BROWSE,
        {
            "req_id": 9,
            "mode": "bio",
            "page": 1,
            "page_size": 10,
            "search": json.dumps(["Would?", "Alice In Chains", "Dirt"], separators=(",", ":")),
        },
    )
    assert len(pushed_slots) == 1
    bio_rows = [r["n"] for r in json.loads(pushed_slots[0]["slots"])]
    assert "Artist: Alice In Chains" not in bio_rows
    assert "Album: Dirt" not in bio_rows
    assert "Release: 1992" in bio_rows
    assert long_album_bio in bio_rows

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_push_browse_slots_preserves_long_album_and_artist_names_up_to_120_chars(
    hass: Any, setup_latter_hub: Any
) -> None:
    """`async_push_browse_slots` preserves >64-char album/artist/queue names up to 120 chars (512 for bio/lyrics)."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    pushed_slots: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        f"{coord.device_slug}_latter_set_slots",
        lambda call: pushed_slots.append(dict(call.data)),
    )

    long_album_name = "Jar of Flies / Sap (30th Anniversary Remastered Super Deluxe Edition) — Alice In Chains (1994)"
    assert 64 < len(long_album_name) <= 120
    exact_120_artist_name = (
        "King Gizzard & The Lizard Wizard with Mild High Club & The Melbourne Symphony Orchestra Live! [120]"
        + ("!" * 21)
    )
    assert len(exact_120_artist_name) == 120
    over_120_name = "X" * 145

    await async_push_browse_slots(
        hass,
        coord,
        mode="album",
        page=1,
        page_size=5,
        items=[
            {"name": long_album_name, "id": "library://album/301", "type": "album"},
            {
                "name": exact_120_artist_name,
                "id": "library://artist/302",
                "type": "artist",
            },
            {"name": over_120_name, "id": "library://album/303", "type": "album"},
        ],
        req_id=55,
    )
    assert len(pushed_slots) == 1
    rows = [r["n"] for r in json.loads(pushed_slots[0]["slots"])]
    assert rows[0] == long_album_name
    assert rows[1] == exact_120_artist_name
    assert rows[2] == "X" * 120

    # Verify bio / track_info / lyrics retain the 512-char cap
    pushed_slots.clear()
    long_bio = "B" * 300
    await async_push_browse_slots(
        hass,
        coord,
        mode="bio",
        page=1,
        page_size=5,
        items=[{"name": long_bio, "id": "bio_0", "type": "bio"}],
        req_id=56,
    )
    assert len(pushed_slots) == 1
    assert json.loads(pushed_slots[0]["slots"])[0]["n"] == long_bio

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_lyrics_client_1_6_0_slim_queue_provider_bypass_and_bio_hydration(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Mirror live HA 2026.11.3 (`music-assistant-client==1.6.0`) + MA Server `2.10.13` (`schema_version=65`)."""
    ma_browse.clear_browse_cache(hass)
    ma_lyrics.clear_lyrics_cache(hass)
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    ma_entry, _ = seed_music_assistant(hass, with_runtime_mass=False)

    send_commands: list[tuple[str, dict[str, Any]]] = []
    get_item_calls: list[str] = []
    get_track_calls: list[tuple[str, str]] = []
    get_queue_calls = 0

    async def _send_command(command: str, **kwargs: Any) -> Any:
        send_commands.append((command, kwargs))
        if command == "metadata/get_track_lyrics":
            trk = kwargs.get("track") or {}
            # Server returns JSON list (not tuple) and skips library tracks within 30d refresh
            if trk.get("provider") == "library" and trk.get("item_id") == "44":
                return [None, "[00:14.20]Hey Gloria"]
            if trk.get("provider") == "library" and trk.get("item_id") == "99":
                return [None, None]
            if trk.get("provider") == "tidal--37riBsf4" and trk.get("item_id") == "2795989":
                return ["Plain Gloria", "[00:21.50]From Tidal provider track"]
        return [None, None]

    async def _get_item_by_uri(uri: str) -> dict[str, Any]:
        get_item_calls.append(uri)
        if uri == "library://track/44":
            return {
                "item_id": "44",
                "provider": "library",
                "uri": uri,
                "name": "¡Viva La Gloria!",
                "media_type": "track",
            }
        if uri == "library://track/99":
            return {
                "item_id": "99",
                "provider": "library",
                "uri": uri,
                "name": "American Idiot",
                "media_type": "track",
                "provider_mappings": [
                    {
                        "provider_instance": "library",
                        "item_id": "99",
                        "available": True,
                        "priority": 100,
                    },
                    {
                        "provider_instance": "offline_prov",
                        "item_id": "0",
                        "available": False,
                        "priority": 90,
                    },
                    {
                        "provider_instance": "tidal--37riBsf4",
                        "item_id": "2795989",
                        "available": True,
                        "priority": 50,
                    },
                ],
            }
        if uri == "library://artist/16":
            return {
                "item_id": "16",
                "provider": "library",
                "uri": uri,
                "name": "Green Day",
                "metadata": {"description": "American rock band formed in Berkeley."},
            }
        if uri == "library://album/3":
            return {
                "item_id": "3",
                "provider": "library",
                "uri": uri,
                "name": "21st Century Breakdown",
                "year": 2009,
                "metadata": {"description": "Eighth studio album by Green Day."},
            }
        return {}

    async def _get_track(item_id: str, provider_instance_id_or_domain: str) -> dict[str, Any]:
        get_track_calls.append((item_id, provider_instance_id_or_domain))
        return {
            "item_id": item_id,
            "provider": provider_instance_id_or_domain,
            "uri": f"{provider_instance_id_or_domain}://track/{item_id}",
            "name": "American Idiot",
            "media_type": "track",
            "metadata": {},
        }

    # 1. `music-assistant-client==1.6.0` has NO `mass.metadata.get_track_lyrics`
    mem_queue_obj: dict[str, Any] = {"item": None}
    mass_1_6 = SimpleNamespace(
        player_queues=SimpleNamespace(get=lambda _qid: mem_queue_obj["item"]),
        players=SimpleNamespace(get=lambda _uid: None),
        metadata=SimpleNamespace(),
        music=SimpleNamespace(
            get_item_by_uri=_get_item_by_uri,
            get_track=_get_track,
        ),
        send_command=_send_command,
    )
    ma_entry.runtime_data = SimpleNamespace(mass=mass_1_6)

    queue_resp_item: dict[str, Any] = {
        "media_type": "track",
        "uri": "library://track/44",
        "name": "¡Viva La Gloria!",
    }

    def _slim_get_queue(_call: Any) -> dict[str, Any]:
        nonlocal get_queue_calls
        get_queue_calls += 1
        return {"media_player.ma_pocket": {"current_item": {"media_item": queue_resp_item}}}

    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        _slim_get_queue,
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        lambda call: (
            {
                "items": [
                    {
                        "media_type": call.data.get("media_type"),
                        "uri": "library://artist/16"
                        if call.data.get("media_type") == "artist"
                        else "library://album/3",
                        "name": "Green Day"
                        if call.data.get("media_type") == "artist"
                        else "21st Century Breakdown",
                    }
                ]
            }
            if call.data.get("media_type") in ("artist", "album")
            else {"items": []}
        ),
        supports_response=SupportsResponse.ONLY,
    )

    tkey, synced, lines = await ma_lyrics.async_fetch_track_lyrics(
        hass, "media_player.ma_pocket", '["¡Viva La Gloria!","Green Day","21st Century Breakdown"]'
    )
    assert tkey == '["¡Viva La Gloria!","Green Day"]'
    assert synced is True
    assert lines == [{"t_ms": 14200, "text": "Hey Gloria"}]
    assert "library://track/44" in get_item_calls
    assert any(cmd == "metadata/get_track_lyrics" for cmd, _ in send_commands)

    # 2. Slim `get_library` artist & album rows hydrate via `get_item_by_uri` for `bio`
    bio_rows = await ma_lyrics.browse_track_bio(
        hass,
        ma_entry.entry_id,
        "media_player.ma_pocket",
        '["¡Viva La Gloria!","Green Day","21st Century Breakdown"]',
        "",
    )
    bio_texts = [r["name"] for r in bio_rows]
    assert "Release: 2009" in bio_texts
    assert "Eighth studio album by Green Day." in bio_texts
    assert "American rock band formed in Berkeley." in bio_texts

    # 3. MA 2.10.13 library 30-day skip bypasses via `provider_mappings` -> `get_track` -> `metadata/get_track_lyrics`
    ma_lyrics.clear_lyrics_cache(hass)
    queue_resp_item = {
        "media_type": "track",
        "uri": "library://track/99",
        "name": "American Idiot",
    }
    tkey2, synced2, lines2 = await ma_lyrics.async_fetch_track_lyrics(
        hass, "media_player.ma_pocket", '["American Idiot","Green Day","American Idiot"]'
    )
    assert tkey2 == '["American Idiot","Green Day"]'
    assert synced2 is True
    assert lines2 == [{"t_ms": 21500, "text": "From Tidal provider track"}]
    assert ("2795989", "tidal--37riBsf4") in get_track_calls

    # 4. Full in-memory `player_queues.get(qid)` fast path skips `get_queue` & `get_item_by_uri`
    ma_lyrics.clear_lyrics_cache(hass)
    q_calls_before = get_queue_calls
    item_calls_before = len(get_item_calls)
    mem_queue_obj["item"] = SimpleNamespace(
        current_item=SimpleNamespace(
            media_item={
                "item_id": "55",
                "provider": "library",
                "uri": "library://track/55",
                "name": "Basket Case",
                "metadata": {"lrc_lyrics": "[00:04.00]Do you have the time"},
            }
        )
    )
    tkey3, synced3, lines3 = await ma_lyrics.async_fetch_track_lyrics(
        hass, "media_player.ma_pocket", '["Basket Case","Green Day","Dookie"]'
    )
    assert tkey3 == '["Basket Case","Green Day"]'
    assert synced3 is True
    assert lines3 == [{"t_ms": 4000, "text": "Do you have the time"}]
    assert get_queue_calls == q_calls_before
    assert len(get_item_calls) == item_calls_before

    # 5. Stale queue title conflict does NOT leak Basket Case's lyrics onto a different track
    tkey4, synced4, lines4 = await ma_lyrics.async_fetch_track_lyrics(
        hass, "media_player.ma_pocket", '["Completely Different Song","Other Artist"]'
    )
    assert tkey4 == '["Completely Different Song","Other Artist"]'
    assert synced4 is False
    assert lines4 == []

    ma_lyrics.clear_lyrics_cache(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_favorite_rollback_lyrics_singleflight_and_dynamic_bio_format(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Failed favorite reverts override; lyrics singleflights; bio Format is dynamic."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    hass.states.async_set(
        "media_player.office_speaker",
        STATE_PLAYING,
        {
            "media_title": "Time",
            "media_artist": "Pink Floyd",
            "media_album_name": "DSOTM",
            "media_content_id": "library://track/7",
        },
    )
    coord.media.async_set_active_speaker(
        "media_player.office_speaker", transfer_queue=False
    )

    with patch.object(commands_mod, "async_set_favorite", AsyncMock(return_value=False)):
        await coord.media.async_execute_media_command(
            "favorite_toggle", speaker="media_player.office_speaker"
        )
    assert coord.media.favorite_overrides == {}

    # Lyrics singleflight deduplicates concurrent misses
    lyrics_mod.clear_lyrics_cache(hass)
    fetch_calls = 0

    async def _slow_get_lyrics(_hass: Any, _item: Any) -> str:
        nonlocal fetch_calls
        fetch_calls += 1
        await asyncio.sleep(0.02)
        return "[00:01.00] Tick tock"

    with (
        patch.object(
            lyrics_mod,
            "_read_current_queue_media_item",
            AsyncMock(return_value={"name": "Time", "item_id": "7", "provider": "library"}),
        ),
        patch.object(
            lyrics_mod, "_search_library_track_lyrics", AsyncMock(return_value=("", None))
        ),
        patch.object(lyrics_mod, "_fetch_local_ma_controller_lyrics", _slow_get_lyrics),
    ):
        r1, r2 = await asyncio.gather(
            lyrics_mod.async_fetch_track_lyrics(hass, "media_player.office_speaker", '["Time","Pink Floyd","DSOTM"]'),
            lyrics_mod.async_fetch_track_lyrics(hass, "media_player.office_speaker", '["Time","Pink Floyd","DSOTM"]'),
        )
    assert fetch_calls == 1
    assert r1[1] is True and r2[1] is True

    # Dynamic Format injection does not leak across speakers
    lyrics_mod.clear_lyrics_cache(hass)
    lyrics_mod._format_and_cache_bio_lines(
        hass,
        "time|pink floyd|dsotm",
        ("Artist bio", "", 1973, "", "FLAC 24/96"),
    )
    cached = lyrics_mod.cache_get(hass, "time|pink floyd|dsotm")
    assert cached is not None
    assert not any(ln.startswith("Format: ") for ln in cached["bio"])

    with (
        patch.object(lyrics_mod, "resolve_ma_counterpart_entity", return_value="media_player.ma_a"),
        patch.object(
            lyrics_mod,
            "read_live_ma_queue_state_sync",
            return_value=SimpleNamespace(audio_format="AAC 256k"),
        ),
    ):
        rows = await lyrics_mod.browse_track_bio(
            hass, None, "media_player.ma_a", '["Time","Pink Floyd","DSOTM"]', "Time"
        )
    assert [r["name"] for r in rows[:2]] == ["Release: 1973", "Format: AAC 256k"]

    # ma_backend.async_get_track_lyrics_raw does not double-invoke send_command
    send_mock = AsyncMock()
    meta_mock = AsyncMock(side_effect=RuntimeError("no lyrics"))
    fake_mass = SimpleNamespace(
        metadata=SimpleNamespace(get_track_lyrics=meta_mock),
        send_command=send_mock,
    )
    with patch.object(ma_backend_mod, "get_ma_mass_client", return_value=fake_mass):
        assert await ma_backend_mod.async_get_track_lyrics_raw(hass, {"item_id": "1"}) is None
    assert meta_mock.await_count == 1
    assert send_mock.await_count == 0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


DIRT_CHILDREN = [
    {"title": "Alice In Chains - Them Bones", "media_class": "track", "media_content_type": "music", "media_content_id": "library://track/831"},
    {"title": "Alice In Chains - Dam That River", "media_class": "track", "media_content_type": "music", "media_content_id": "library://track/832"},
    {"title": "Alice In Chains - Rain When I Die", "media_class": "track", "media_content_type": "music", "media_content_id": "library://track/833"},
    {"title": "Alice In Chains - Would?", "media_class": "track", "media_content_type": "music", "media_content_id": "library://track/843"},
]


ARTIST_CHILDREN = [
    {"title": "Alice In Chains - Dirt", "media_class": "album", "media_content_type": "music", "media_content_id": "library://album/67"},
    {"title": "Alice In Chains - Facelift", "media_class": "album", "media_content_type": "music", "media_content_id": "library://album/89"},
    {"title": "Alice In Chains - Jar Of Flies", "media_class": "album", "media_content_type": "music", "media_content_id": "library://album/144"},
    {"title": "Alice In Chains - Alice In Chains", "media_class": "album", "media_content_type": "music", "media_content_id": "library://album/359"},
]


class _BrowseMedia:
    """Stands in for homeassistant.components.media_player.BrowseMedia: an object with as_dict(), not a dict."""

    def __init__(self, title: str, children: list[dict]) -> None:
        self.title = title
        self.children = children

    def as_dict(self) -> dict:
        return {"title": self.title, "media_class": "album", "children": [dict(c) for c in self.children]}


class TestDeskRegression(unittest.TestCase):
    """Desk Assistant, 2026-11-08: Albums > Dirt showed 'No items found'."""

    def test_in_process_response_object_is_read(self) -> None:
        resp = {"media_player.desk_assistant": _BrowseMedia("Dirt", DIRT_CHILDREN)}
        node = ma_browse.browse_node_dict(resp["media_player.desk_assistant"])
        self.assertIsNotNone(node)
        assert node is not None
        self.assertEqual(
            [s["name"] for s in ma_browse.album_track_slots(node["children"])],
            ["1. Them Bones", "2. Dam That River", "3. Rain When I Die", "4. Would?"],
        )
        self.assertEqual(ma_browse.browse_node_dict(_BrowseMedia("Dirt", DIRT_CHILDREN).as_dict()), node)
        self.assertIsNone(ma_browse.browse_node_dict(None))
        self.assertIsNone(ma_browse.browse_node_dict("Dirt"))

    def test_desk_browses_on_its_own_ma_player(self) -> None:
        available = ["media_player.desk_assistant", "media_player.garage_hifi", "media_player.kitchen_speaker"]
        self.assertEqual(
            ma_browse.choose_browse_entity(["media_player.desk_assistant", None, None], available),
            "media_player.desk_assistant",
        )


class TestBrowseEntity(unittest.TestCase):
    def test_prefers_the_devices_own_player_then_a_stable_first(self) -> None:
        players = ["media_player.office_amp", "media_player.kitchen_speaker", "media_player.desk_assistant"]
        self.assertEqual(
            ma_browse.choose_browse_entity(["media_player.desk_assistant"], players),
            "media_player.desk_assistant",
        )
        self.assertEqual(
            ma_browse.choose_browse_entity([None, "media_player.office_amp"], players),
            "media_player.office_amp",
        )
        self.assertEqual(ma_browse.choose_browse_entity([None, None], players), "media_player.desk_assistant")
        self.assertEqual(
            ma_browse.choose_browse_entity(["media_player.gone"], list(reversed(players))),
            "media_player.desk_assistant",
        )

    def test_no_player(self) -> None:
        self.assertIsNone(ma_browse.choose_browse_entity(["media_player.x"], []))
        self.assertEqual(ma_browse.text_slot("No Music Assistant player to browse with")[0]["type"], "text")


class TestAlbumTracks(unittest.TestCase):
    def test_album_order_numbering_and_prefix(self) -> None:
        slots = ma_browse.album_track_slots(DIRT_CHILDREN, current_title="Would?")
        self.assertEqual(
            [s["name"] for s in slots],
            ["1. Them Bones", "2. Dam That River", "3. Rain When I Die", "4. Would?"],
        )
        self.assertEqual([s["id"] for s in slots], [c["media_content_id"] for c in DIRT_CHILDREN])
        self.assertEqual([s["active"] for s in slots], [False, False, False, True])
        self.assertTrue(all(s["type"] == "track" for s in slots))

    def test_compilation_keeps_artists(self) -> None:
        mixed = [
            {"title": "Massive Attack - Teardrop", "media_content_id": "library://track/1"},
            {"title": "Portishead - Roads", "media_content_id": "library://track/2"},
        ]
        self.assertEqual(
            [s["name"] for s in ma_browse.album_track_slots(mixed)],
            ["1. Massive Attack - Teardrop", "2. Portishead - Roads"],
        )

    def test_title_equal_to_prefix_and_bad_children(self) -> None:
        self.assertEqual(ma_browse.strip_artist_prefix("Alice In Chains - ", "Alice In Chains"), "Alice In Chains - ")
        rows = [
            {"title": "A - One", "media_content_id": ""},
            {"title": "", "media_content_id": "x"},
            {"title": "A - Two", "media_content_id": "u"},
        ]
        self.assertEqual([s["name"] for s in ma_browse.album_track_slots(rows)], ["1. Two"])


class TestArtistAlbums(unittest.TestCase):
    def test_names_and_orders(self) -> None:
        by_name = ma_browse.artist_album_slots(ARTIST_CHILDREN, "Alice In Chains", "name")
        self.assertEqual([s["name"] for s in by_name], ["Alice In Chains", "Dirt", "Facelift", "Jar Of Flies"])
        year = ["library://album/89", "library://album/67", "library://album/144"]
        by_year = ma_browse.artist_album_slots(ARTIST_CHILDREN, "Alice In Chains", "year", year)
        self.assertEqual([s["name"] for s in by_year], ["Facelift", "Dirt", "Jar Of Flies", "Alice In Chains"])
        unranked = ma_browse.artist_album_slots(ARTIST_CHILDREN, "Alice In Chains", "year_desc")
        self.assertEqual([s["id"] for s in unranked], [c["media_content_id"] for c in ARTIST_CHILDREN])
        self.assertTrue(all(s["type"] == "album" for s in by_year))


class TestOnePath(unittest.TestCase):
    def test_bounded_64_entry_lru_cache(self) -> None:
        from types import SimpleNamespace

        from custom_components.latter.media import lyrics as media_lyrics

        fake_hass: Any = SimpleNamespace(data={})
        ma_browse.clear_browse_cache(fake_hass)
        for i in range(80):
            media_lyrics.cache_put(fake_hass, f"key_{i}", {"slots": [f"line_{i}"]})
        self.assertIsNone(media_lyrics.cache_get(fake_hass, "key_0"))
        self.assertIsNone(media_lyrics.cache_get(fake_hass, "key_15"))
        self.assertIsNotNone(media_lyrics.cache_get(fake_hass, "key_16"))
        media_lyrics.cache_put(fake_hass, "key_80", {"slots": ["line_80"]})
        self.assertIsNotNone(media_lyrics.cache_get(fake_hass, "key_16"))
        self.assertIsNone(media_lyrics.cache_get(fake_hass, "key_17"))
        self.assertIsNotNone(media_lyrics.cache_get(fake_hass, "key_80"))
        ma_browse.clear_browse_cache(fake_hass)
        self.assertIsNone(media_lyrics.cache_get(fake_hass, "key_80"))
