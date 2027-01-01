"""Consolidated real-HA tests for `media/browse.py`, `media/lyrics.py`, and `media/tts_queue.py`."""

from __future__ import annotations

import asyncio
from functools import partial
import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.const import STATE_PLAYING
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.latter.const import RPC_MUSIC_BROWSE
from custom_components.latter.hub_registry import get_domain_data
from custom_components.latter.media import (
    browse as ma_browse,
    commands as commands_mod,
    lyrics as ma_lyrics,
    ma_backend,
    tts_queue,
)
from custom_components.latter.media.linking import clear_ma_counterpart_cache
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from tests.helpers import (
    mock_service,
    register_device,
    register_entity,
    seed_ma_player,
    seed_music_assistant,
)
from tests.helpers.http_and_media import (
    make_ma_library_handler,
    make_ma_track_getter,
    seed_esphome_speaker,
)

_seed_ma_player = partial(
    seed_ma_player,
    ma_entity="media_player.ma_desk",
    queue_id="ma_queue_desk",
    mac="aa:bb:cc:dd:ee:11",
    device_name="Desk MA Player",
    with_track_metadata=False,
)


def _mock_ma_queue(hass: Any, ma_ent: str, payload_or_fn: Any) -> None:
    """Register a `music_assistant.get_queue` response handler for `ma_ent`."""
    handler = payload_or_fn if callable(payload_or_fn) else (lambda _call: {ma_ent: payload_or_fn})
    mock_service(hass, "music_assistant", "get_queue", handler, supports_response=SupportsResponse.ONLY)


# ---------------------------------------------------------------------------
# LRC lyrics parsing, local MA fetch, chunk push, and slot browse formatting
# ---------------------------------------------------------------------------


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

    many_lrc = "\n".join(f"[{i // 60:02d}:{i % 60:02d}.00]Line {i}" for i in range(160))
    synced_many, lines_many = ma_lyrics.parse_lrc_lyrics(many_lrc)
    assert synced_many is True
    assert len(lines_many) == 128
    assert lines_many[-1] == {"t_ms": 127000, "text": "Line 127"}

    long_line = (
        "So I made a big mistake, try to see once my way — this line is well over thirty-two characters wide"
    )
    plain_synced, plain_lines = ma_lyrics.parse_lrc_lyrics(f"{long_line}\nSecond logical line")
    assert plain_synced is False
    assert plain_lines == [
        {"t_ms": -1, "text": long_line},
        {"t_ms": -1, "text": "Second logical line"},
    ]

    extract_fn = vars(ma_lyrics).get("extract_meta_strings") or ma_lyrics._extract_meta_strings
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
    all_lib_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        make_ma_library_handler(
            {
                ("album", "*"): [
                    {
                        "name": "Dirt",
                        "uri": "library://album/67",
                        "year": 1992,
                        "metadata": {"description": long_album_bio},
                    }
                ],
                ("track", "rooster"): [
                    {
                        "name": "Rooster",
                        "uri": "library://track/68",
                        "artists": [{"name": "Alice In Chains"}],
                        "metadata": {
                            "lyrics": "Long unsynced plain lyric line preserved without thirty-two char wrapping"
                        },
                    }
                ],
                ("track", "*"): [
                    {
                        "name": "Would?",
                        "uri": "library://track/67",
                        "artists": [{"name": "Alice In Chains"}],
                        "metadata": {
                            "lyrics": "Plain fallback line that should NOT win when lrc_lyrics exists"
                        },
                    },
                    {
                        "name": "Would?",
                        "uri": "library://track/67b",
                        "artists": [{"name": "Alice In Chains"}],
                        "metadata": {
                            "lrc_lyrics": "[00:08.50]Know me broken by my master\n[00:15.20]Teach thee on child of love hereafter"
                        },
                    },
                ],
            },
            calls_out=all_lib_calls,
        ),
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
            [[8500, "Know me broken by my master"], [15200, "Teach thee on child of love hereafter"]],
            separators=(",", ":"),
        ),
    }
    assert sum(1 for c in all_lib_calls if c.get("media_type") == "track") == 1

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
    assert sum(1 for c in all_lib_calls if c.get("media_type") == "track") == 1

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

    long_album_name = (
        "Jar of Flies / Sap (30th Anniversary Remastered Super Deluxe Edition) — Alice In Chains (1994)"
    )
    assert 64 < len(long_album_name) <= 120
    exact_120_artist_name = (
        "King Gizzard & The Lizard Wizard with Mild High Club & The Melbourne Symphony Orchestra Live! [120]"
        + ("!" * 21)
    )
    assert len(exact_120_artist_name) == 120

    await async_push_browse_slots(
        hass,
        coord,
        mode="album",
        page=1,
        page_size=5,
        items=[
            {"name": long_album_name, "id": "library://album/301", "type": "album"},
            {"name": exact_120_artist_name, "id": "library://artist/302", "type": "artist"},
            {"name": "X" * 145, "id": "library://album/303", "type": "album"},
        ],
        req_id=55,
    )
    assert [r["n"] for r in json.loads(pushed_slots[0]["slots"])] == [
        long_album_name,
        exact_120_artist_name,
        "X" * 120,
    ]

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
            if trk.get("provider") == "library" and trk.get("item_id") == "44":
                return [None, "[00:14.20]Hey Gloria"]
            if trk.get("provider") == "tidal--37riBsf4" and trk.get("item_id") == "2795989":
                return ["Plain Gloria", "[00:21.50]From Tidal provider track"]
        return [None, None]

    uri_catalog: dict[str, dict[str, Any]] = {
        "library://track/44": {
            "item_id": "44",
            "provider": "library",
            "uri": "library://track/44",
            "name": "¡Viva La Gloria!",
            "media_type": "track",
        },
        "library://track/99": {
            "item_id": "99",
            "provider": "library",
            "uri": "library://track/99",
            "name": "American Idiot",
            "media_type": "track",
            "provider_mappings": [
                {"provider_instance": "library", "item_id": "99", "available": True, "priority": 100},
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
        },
        "library://artist/16": {
            "item_id": "16",
            "provider": "library",
            "uri": "library://artist/16",
            "name": "Green Day",
            "metadata": {"description": "American rock band formed in Berkeley."},
        },
        "library://album/3": {
            "item_id": "3",
            "provider": "library",
            "uri": "library://album/3",
            "name": "21st Century Breakdown",
            "year": 2009,
            "metadata": {"description": "Eighth studio album by Green Day."},
        },
    }

    async def _get_item_by_uri(uri: str) -> dict[str, Any]:
        get_item_calls.append(uri)
        return dict(uri_catalog.get(uri, {}))

    mem_queue_obj: dict[str, Any] = {"item": None}
    ma_entry.runtime_data = SimpleNamespace(
        mass=SimpleNamespace(
            player_queues=SimpleNamespace(get=lambda _qid: mem_queue_obj["item"]),
            players=SimpleNamespace(get=lambda _uid: None),
            metadata=SimpleNamespace(),
            music=SimpleNamespace(
                get_item_by_uri=_get_item_by_uri,
                get_track=make_ma_track_getter(name="American Idiot", calls_out=get_track_calls),
            ),
            send_command=_send_command,
        )
    )

    queue_resp_item: dict[str, Any] = {
        "media_type": "track",
        "uri": "library://track/44",
        "name": "¡Viva La Gloria!",
    }

    def _slim_get_queue(_call: Any) -> dict[str, Any]:
        nonlocal get_queue_calls
        get_queue_calls += 1
        return {"media_player.ma_pocket": {"current_item": {"media_item": queue_resp_item}}}

    _mock_ma_queue(hass, "media_player.ma_pocket", _slim_get_queue)
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        make_ma_library_handler(
            {
                ("artist", "*"): [
                    {"media_type": "artist", "uri": "library://artist/16", "name": "Green Day"}
                ],
                ("album", "*"): [
                    {
                        "media_type": "album",
                        "uri": "library://album/3",
                        "name": "21st Century Breakdown",
                    }
                ],
            }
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
    queue_resp_item = {"media_type": "track", "uri": "library://track/99", "name": "American Idiot"}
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
    assert await ma_lyrics.async_fetch_track_lyrics(
        hass, "media_player.ma_pocket", '["Completely Different Song","Other Artist"]'
    ) == ('["Completely Different Song","Other Artist"]', False, [])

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
    coord.media.async_set_active_speaker("media_player.office_speaker", transfer_queue=False)

    with patch.object(commands_mod, "async_set_favorite", AsyncMock(return_value=False)):
        await coord.media.async_execute_media_command(
            "favorite_toggle", speaker="media_player.office_speaker"
        )
    assert coord.media.favorite_overrides == {}

    # Lyrics singleflight deduplicates concurrent misses
    ma_lyrics.clear_lyrics_cache(hass)
    fetch_calls = 0

    async def _slow_get_lyrics(_hass: Any, _item: Any) -> str:
        nonlocal fetch_calls
        fetch_calls += 1
        await asyncio.sleep(0.02)
        return "[00:01.00] Tick tock"

    with (
        patch.object(
            ma_lyrics,
            "_read_current_queue_media_item",
            AsyncMock(return_value={"name": "Time", "item_id": "7", "provider": "library"}),
        ),
        patch.object(ma_lyrics, "_search_library_track_lyrics", AsyncMock(return_value=("", None))),
        patch.object(ma_lyrics, "_fetch_local_ma_controller_lyrics", _slow_get_lyrics),
    ):
        r1, r2 = await asyncio.gather(
            ma_lyrics.async_fetch_track_lyrics(
                hass, "media_player.office_speaker", '["Time","Pink Floyd","DSOTM"]'
            ),
            ma_lyrics.async_fetch_track_lyrics(
                hass, "media_player.office_speaker", '["Time","Pink Floyd","DSOTM"]'
            ),
        )
    assert fetch_calls == 1
    assert r1[1] is True
    assert r2[1] is True

    # Dynamic Format injection does not leak across speakers
    ma_lyrics.clear_lyrics_cache(hass)
    ma_lyrics._format_and_cache_bio_lines(
        hass, "time|pink floyd|dsotm", ("Artist bio", "", 1973, "", "FLAC 24/96")
    )
    cached = ma_lyrics.cache_get(hass, "time|pink floyd|dsotm")
    assert cached is not None
    assert not any(ln.startswith("Format: ") for ln in cached["bio"])

    with (
        patch.object(ma_lyrics, "resolve_ma_counterpart_entity", return_value="media_player.ma_a"),
        patch.object(
            ma_lyrics,
            "read_live_ma_queue_state_sync",
            return_value=SimpleNamespace(audio_format="AAC 256k"),
        ),
    ):
        rows = await ma_lyrics.browse_track_bio(
            hass, None, "media_player.ma_a", '["Time","Pink Floyd","DSOTM"]', "Time"
        )
    assert [r["name"] for r in rows[:2]] == ["Release: 1973", "Format: AAC 256k"]

    # ma_backend.async_get_track_lyrics_raw does not double-invoke send_command
    send_mock = AsyncMock()
    meta_mock = AsyncMock(side_effect=RuntimeError("no lyrics"))
    fake_mass = SimpleNamespace(metadata=SimpleNamespace(get_track_lyrics=meta_mock), send_command=send_mock)
    with patch.object(ma_backend, "get_ma_mass_client", return_value=fake_mass):
        assert await ma_backend.async_get_track_lyrics_raw(hass, {"item_id": "1"}) is None
    assert meta_mock.await_count == 1
    assert send_mock.await_count == 0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Pure browse slot formatting, entity selection, and bounded LRU cache
# ---------------------------------------------------------------------------


DIRT_CHILDREN = [
    {
        "title": "Alice In Chains - Them Bones",
        "media_class": "track",
        "media_content_type": "music",
        "media_content_id": "library://track/831",
    },
    {
        "title": "Alice In Chains - Dam That River",
        "media_class": "track",
        "media_content_type": "music",
        "media_content_id": "library://track/832",
    },
    {
        "title": "Alice In Chains - Rain When I Die",
        "media_class": "track",
        "media_content_type": "music",
        "media_content_id": "library://track/833",
    },
    {
        "title": "Alice In Chains - Would?",
        "media_class": "track",
        "media_content_type": "music",
        "media_content_id": "library://track/843",
    },
]

ARTIST_CHILDREN = [
    {
        "title": "Alice In Chains - Dirt",
        "media_class": "album",
        "media_content_type": "music",
        "media_content_id": "library://album/67",
    },
    {
        "title": "Alice In Chains - Facelift",
        "media_class": "album",
        "media_content_type": "music",
        "media_content_id": "library://album/89",
    },
    {
        "title": "Alice In Chains - Jar Of Flies",
        "media_class": "album",
        "media_content_type": "music",
        "media_content_id": "library://album/144",
    },
    {
        "title": "Alice In Chains - Alice In Chains",
        "media_class": "album",
        "media_content_type": "music",
        "media_content_id": "library://album/359",
    },
]


class _BrowseMediaStub:
    """In-process `BrowseMedia` double exposing `as_dict()` instead of a raw dict."""

    def __init__(self, title: str, children: list[dict[str, Any]]) -> None:
        self.title = title
        self.children = children

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "media_class": "album",
            "children": [dict(c) for c in self.children],
        }


def test_browse_node_dict_and_album_track_slots_desk_regression() -> None:
    """Verify `browse_node_dict` unwraps `BrowseMedia.as_dict()` objects and rejects non-dicts."""
    obj = _BrowseMediaStub("Dirt", DIRT_CHILDREN)
    node = ma_browse.browse_node_dict(obj)
    assert node is not None
    assert [s["name"] for s in ma_browse.album_track_slots(node["children"])] == [
        "1. Them Bones",
        "2. Dam That River",
        "3. Rain When I Die",
        "4. Would?",
    ]
    assert ma_browse.browse_node_dict(obj.as_dict()) == node
    assert ma_browse.browse_node_dict(None) is None
    assert ma_browse.browse_node_dict("Dirt") is None


@pytest.mark.parametrize(
    ("candidates", "available", "expected"),
    [
        (
            ["media_player.desk_assistant", None, None],
            [
                "media_player.desk_assistant",
                "media_player.garage_hifi",
                "media_player.kitchen_speaker",
            ],
            "media_player.desk_assistant",
        ),
        (
            ["media_player.desk_assistant"],
            [
                "media_player.office_amp",
                "media_player.kitchen_speaker",
                "media_player.desk_assistant",
            ],
            "media_player.desk_assistant",
        ),
        (
            [None, "media_player.office_amp"],
            [
                "media_player.office_amp",
                "media_player.kitchen_speaker",
                "media_player.desk_assistant",
            ],
            "media_player.office_amp",
        ),
        (
            [None, None],
            [
                "media_player.office_amp",
                "media_player.kitchen_speaker",
                "media_player.desk_assistant",
            ],
            "media_player.desk_assistant",
        ),
        (
            ["media_player.gone"],
            [
                "media_player.desk_assistant",
                "media_player.kitchen_speaker",
                "media_player.office_amp",
            ],
            "media_player.desk_assistant",
        ),
        (["media_player.x"], [], None),
    ],
)
def test_choose_browse_entity_selection(
    candidates: list[str | None], available: list[str], expected: str | None
) -> None:
    """Verify `choose_browse_entity` prefers the device's own player, then a deterministic alphabetical fallback."""
    assert ma_browse.choose_browse_entity(candidates, available) == expected
    assert ma_browse.text_slot("No Music Assistant player to browse with")[0]["type"] == "text"


def test_album_track_slots_numbering_compilation_and_filtering() -> None:
    """Verify album track numbering, uniform artist stripping, compilation artist preservation, and empty filtering."""
    slots = ma_browse.album_track_slots(DIRT_CHILDREN, current_title="Would?")
    assert [s["name"] for s in slots] == [
        "1. Them Bones",
        "2. Dam That River",
        "3. Rain When I Die",
        "4. Would?",
    ]
    assert [s["id"] for s in slots] == [c["media_content_id"] for c in DIRT_CHILDREN]
    assert [s["active"] for s in slots] == [False, False, False, True]
    assert all(s["type"] == "track" for s in slots)

    mixed = [
        {"title": "Massive Attack - Teardrop", "media_content_id": "library://track/1"},
        {"title": "Portishead - Roads", "media_content_id": "library://track/2"},
    ]
    assert [s["name"] for s in ma_browse.album_track_slots(mixed)] == [
        "1. Massive Attack - Teardrop",
        "2. Portishead - Roads",
    ]
    assert ma_browse.strip_artist_prefix("Alice In Chains - ", "Alice In Chains") == "Alice In Chains - "
    rows = [
        {"title": "A - One", "media_content_id": ""},
        {"title": "", "media_content_id": "x"},
        {"title": "A - Two", "media_content_id": "u"},
    ]
    assert [s["name"] for s in ma_browse.album_track_slots(rows)] == ["1. Two"]


def test_artist_album_slots_sort_orders() -> None:
    """Verify artist album slot ordering across `name`, `year` with ranking list, and unranked `year_desc`."""
    by_name = ma_browse.artist_album_slots(ARTIST_CHILDREN, "Alice In Chains", "name")
    assert [s["name"] for s in by_name] == ["Alice In Chains", "Dirt", "Facelift", "Jar Of Flies"]

    year_order = ["library://album/89", "library://album/67", "library://album/144"]
    by_year = ma_browse.artist_album_slots(ARTIST_CHILDREN, "Alice In Chains", "year", year_order)
    assert [s["name"] for s in by_year] == ["Facelift", "Dirt", "Jar Of Flies", "Alice In Chains"]
    assert all(s["type"] == "album" for s in by_year)

    unranked = ma_browse.artist_album_slots(ARTIST_CHILDREN, "Alice In Chains", "year_desc")
    assert [s["id"] for s in unranked] == [c["media_content_id"] for c in ARTIST_CHILDREN]


def test_bounded_64_entry_lru_cache() -> None:
    """Verify 64-entry LRU eviction and explicit clearing on the browse/lyrics cache."""
    fake_hass: Any = SimpleNamespace(data={})
    ma_browse.clear_browse_cache(fake_hass)
    for i in range(80):
        ma_lyrics.cache_put(fake_hass, f"key_{i}", {"slots": [f"line_{i}"]})
    assert ma_lyrics.cache_get(fake_hass, "key_0") is None
    assert ma_lyrics.cache_get(fake_hass, "key_15") is None
    assert ma_lyrics.cache_get(fake_hass, "key_16") is not None
    ma_lyrics.cache_put(fake_hass, "key_80", {"slots": ["line_80"]})
    assert ma_lyrics.cache_get(fake_hass, "key_16") is not None
    assert ma_lyrics.cache_get(fake_hass, "key_17") is None
    assert ma_lyrics.cache_get(fake_hass, "key_80") is not None
    ma_browse.clear_browse_cache(fake_hass)
    assert ma_lyrics.cache_get(fake_hass, "key_80") is None


# ---------------------------------------------------------------------------
# tts_queue.py coverage tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("uri", "play_media_safe", "expected"),
    [
        ("plain_without_scheme", True, ""),
        ("", True, ""),
        ("https://cdn.example/audio.mp3", True, ""),
        ("http://cdn.example/audio.mp3", True, ""),
        ("rtsp://cam.local/stream", True, ""),
        ("media-source://tts/piper", True, ""),
        ("library://tracks/101", True, "track"),
        ("library://albums/67", True, "album"),
        ("library://podcast_episode/42", True, "track"),
        ("library://podcast_episode/42", False, "podcast_episode"),
        ("library://folder/9", True, ""),
    ],
)
def test_parse_media_uri_type_cases(uri: str, play_media_safe: bool, expected: str) -> None:
    """Exercise `parse_media_uri_type` across safe/raw MA and ephemeral URI schemes."""
    assert ma_backend.parse_media_uri_type(uri, play_media_safe=play_media_safe) == expected


def test_tts_queue_entry_parsing_helpers() -> None:
    """Exercise `_extract_queue_entry_uri` and `_extract_queue_entry_album_ref`."""
    assert tts_queue._extract_queue_entry_uri("not_a_dict") == ""
    assert tts_queue._extract_queue_entry_uri(None) == ""
    assert (
        tts_queue._extract_queue_entry_uri(
            {
                "media_item": {"uri": "https://ha.local/api/tts_proxy/abc.mp3"},
                "uri": "library://track/7",
            }
        )
        == "library://track/7"
    )
    assert tts_queue._extract_queue_entry_uri({"uri": "/api/latter/chime.wav"}) == ""

    assert tts_queue._extract_queue_entry_album_ref(None) == ""
    assert tts_queue._extract_queue_entry_album_ref(["not_a_dict"]) == ""
    assert (
        tts_queue._extract_queue_entry_album_ref({"media_item": {"album": {"uri": "library://album/67"}}})
        == "library://album/67"
    )
    assert tts_queue._extract_queue_entry_album_ref({"media_item": {"album": "  Facelift  "}}) == "Facelift"
    assert tts_queue._extract_queue_entry_album_ref({"media_album_name": "Jar of Flies"}) == "Jar of Flies"


async def test_tts_queue_resume_queries_expansion_and_single_item(hass: Any) -> None:
    """Cover `_async_query_ma_queue_for_resume` and `async_find_queue_resume_items` branches."""
    try:
        spk = "media_player.desk_speaker_music"
        ma_ent = "media_player.ma_desk"
        seed_esphome_speaker(hass, entity_id=spk)
        _seed_ma_player(hass, ma_entity=ma_ent)

        # 1. Non-dict q_data response
        _mock_ma_queue(hass, ma_ent, "malformed_non_dict")
        assert await tts_queue._async_query_ma_queue_for_resume(hass, ma_ent, 12.0) == (
            [],
            "",
            "",
            "",
            12.0,
        )

        # 2. List `queue_items` with valid `current_index` -> direct_uris slice
        resume_q_calls: list[dict[str, Any]] = []

        def _mock_resume_q2(call: Any) -> dict[str, Any]:
            resume_q_calls.append(dict(call.data))
            return {
                ma_ent: {
                    "items": 3,
                    "current_index": 1,
                    "elapsed_time": 34.5,
                    "queue_items": [
                        {"media_item": {"uri": "library://track/1"}},
                        {"media_item": {"uri": "library://track/2"}},
                        {"media_item": {"uri": "library://track/3"}},
                    ],
                }
            }

        _mock_ma_queue(hass, ma_ent, _mock_resume_q2)
        uris, pos, c_uri, s_item = await tts_queue.async_find_queue_resume_items(hass, spk, "", 0.0)
        assert resume_q_calls == [{"entity_id": ma_ent, "limit": 50, "offset": 0}]
        assert uris == ["library://track/2", "library://track/3"]
        assert pos == 34.5
        assert c_uri is None
        assert s_item is None

        # 3. List `queue_items` without `current_index`, matching `cur_uri`
        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "items": 3,
                "current_item": {"media_item": {"uri": "library://track/20"}},
                "queue_items": [
                    {"media_item": {"uri": "library://track/10"}},
                    {"media_item": {"uri": "library://track/20"}},
                    {"media_item": {"uri": "library://track/30"}},
                ],
            },
        )
        direct_uris, cur_u, *_ = await tts_queue._async_query_ma_queue_for_resume(hass, ma_ent, 5.0)
        assert cur_u == "library://track/20"
        assert direct_uris == ["library://track/20", "library://track/30"]

        # 4. List `queue_items` where neither `current_index` nor `cur_uri` matches -> start_idx = 0
        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "items": 2,
                "current_item": {"media_item": {"uri": "library://track/999"}},
                "queue_items": [
                    {"media_item": {"uri": "library://track/11"}},
                    {"media_item": {"uri": "library://track/12"}},
                ],
            },
        )
        direct_zero, *_ = await tts_queue._async_query_ma_queue_for_resume(hass, ma_ent, 8.0)
        assert direct_zero == ["library://track/11", "library://track/12"]

        # 5. `get_queue` raising an exception & 6. No resumable URI
        def _raise_queue(_call: Any) -> dict[str, Any]:
            raise RuntimeError("queue unavailable")

        _mock_ma_queue(hass, ma_ent, _raise_queue)
        assert await tts_queue._async_query_ma_queue_for_resume(hass, ma_ent, 9.5) == (
            [],
            "",
            "",
            "",
            9.5,
        )
        assert await tts_queue.async_find_queue_resume_items(
            hass, spk, "/api/tts_proxy/ephemeral.mp3", 14.0
        ) == ([], 14.0, None, None)

        # 7. `current_item` with album URI -> native `start_item` container tuple
        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "elapsed_time": 18.0,
                "current_item": {
                    "media_item": {"uri": "library://track/50", "album": {"uri": "library://album/7"}}
                },
            },
        )
        assert await tts_queue.async_find_queue_resume_items(hass, spk, "", 0.0) == (
            ["library://track/50"],
            18.0,
            "library://album/7",
            "library://track/50",
        )

        # 8. `current_item` + distinct `next_item` fallback -> `[cur_uri, next_uri]`
        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "elapsed_time": 21.0,
                "current_item": {"media_item": {"uri": "library://track/50"}},
                "next_item": {"media_item": {"uri": "library://track/51"}},
            },
        )
        assert await tts_queue.async_find_queue_resume_items(hass, spk, "", 0.0) == (
            ["library://track/50", "library://track/51"],
            21.0,
            None,
            None,
        )
    finally:
        clear_ma_counterpart_cache(hass)


async def test_tts_queue_play_media_container_expansion_and_validation(hass: Any) -> None:
    """Cover empty list guard, unavailable MA target, Sendspin validation error, and native play_media / start_item."""
    try:
        spk = "media_player.desk_speaker_music"
        ma_ent = "media_player.ma_desk"
        seed_esphome_speaker(hass, entity_id=spk)
        _seed_ma_player(hass, ma_entity=ma_ent, state="unavailable")

        ma_calls: list[dict[str, Any]] = []
        ha_calls: list[dict[str, Any]] = []

        # 1. Empty cleaned media_id list returns immediately
        await tts_queue.async_play_media_with_ma_fallback(hass, spk, ["", "   "])
        assert ma_calls == []

        # 2. Unavailable MA player raises ServiceValidationError on ESPHome Sendspin
        mock_service(hass, "music_assistant", "play_media", lambda call: ma_calls.append(dict(call.data)))
        with pytest.raises(ServiceValidationError):
            await tts_queue.async_play_media_with_ma_fallback(hass, spk, "library://track/1")
        assert ma_calls == []

        hass.states.async_set(
            ma_ent,
            "idle",
            {
                "friendly_name": "Desk MA Player",
                "mass_player_type": "player",
                "active_queue": "ma_queue_desk",
            },
        )
        clear_ma_counterpart_cache(hass)

        # 3. Failing MA play_media raises on ESPHome Sendspin, falls back to media_player.play_media on non-ESPHome
        def _fail_ma_play(call: Any) -> None:
            ma_calls.append(dict(call.data))
            raise RuntimeError("ma play rejected")

        mock_service(hass, "music_assistant", "play_media", _fail_ma_play)
        mock_service(hass, "media_player", "play_media", lambda call: ha_calls.append(dict(call.data)))
        with pytest.raises(ServiceValidationError):
            await tts_queue.async_play_media_with_ma_fallback(
                hass, spk, "library://artist/1", media_type="artist"
            )

        await tts_queue.async_play_media_with_ma_fallback(
            hass, ma_ent, "library://album/67", media_type="album"
        )
        await hass.async_block_till_done()
        assert len(ha_calls) == 1
        assert ha_calls[0]["entity_id"] == ma_ent
        assert ha_calls[0]["media_content_id"] == "library://album/67"

        # 4. `start_item` is forwarded for single string URIs and omitted when blank or a list
        ma_calls.clear()
        mock_service(hass, "music_assistant", "play_media", lambda call: ma_calls.append(dict(call.data)))
        await tts_queue.async_play_media_with_ma_fallback(
            hass, spk, "library://podcast/10", media_type="podcast", start_item=" latest "
        )
        await tts_queue.async_play_media_with_ma_fallback(
            hass, spk, "library://podcast/10", media_type="podcast", start_item="   "
        )
        await tts_queue.async_play_media_with_ma_fallback(
            hass,
            spk,
            ["library://track/1", "library://track/2"],
            media_type="track",
            start_item="latest",
        )
        assert ma_calls == [
            {
                "entity_id": ma_ent,
                "media_id": "library://podcast/10",
                "media_type": "podcast",
                "start_item": "latest",
            },
            {"entity_id": ma_ent, "media_id": "library://podcast/10", "media_type": "podcast"},
            {
                "entity_id": ma_ent,
                "media_id": ["library://track/1", "library://track/2"],
                "media_type": "track",
            },
        ]
    finally:
        clear_ma_counterpart_cache(hass)


async def test_tts_queue_wait_verify_transfer_and_idle_resume(hass: Any) -> None:
    """Cover reactive wait guards, transfer handoff/fallback/timeouts, and idle resume error paths."""
    try:
        local_spk = "media_player.local_desk_music"
        ma_local = "media_player.ma_local_desk"
        ma_target = "media_player.ma_kitchen"
        ma_other = "media_player.ma_patio"

        seed_esphome_speaker(
            hass,
            entity_id=local_spk,
            mac="aa:bb:cc:dd:ee:21",
            slug="local_desk",
            device_name="Local Desk",
            state="idle",
        )
        _seed_ma_player(
            hass,
            ma_entity=ma_local,
            queue_id="ma_q_local",
            mac="aa:bb:cc:dd:ee:21",
            entry_id="entry_ma_xfer",
            state="playing",
        )
        _seed_ma_player(
            hass,
            ma_entity=ma_target,
            queue_id="ma_q_kitchen",
            mac="aa:bb:cc:dd:ee:22",
            entry_id="entry_ma_xfer",
            state="paused",
            extra_attrs={"media_position": 0.0},
        )
        _seed_ma_player(
            hass,
            ma_entity=ma_other,
            queue_id="ma_q_patio",
            mac="aa:bb:cc:dd:ee:23",
            entry_id="entry_ma_xfer",
            state="playing",
        )

        with (
            patch.object(tts_queue, "_SETTLE_WAIT_S", 0.01),
            patch.object(tts_queue, "_HANDOFF_TIMEOUT_S", 0.2),
            patch.object(tts_queue, "_NATIVE_PLAY_WAIT_S", 0.01),
            patch.object(tts_queue, "_COUNTERPART_PLAY_WAIT_S", 0.01),
        ):
            assert await tts_queue._async_wait_entities_playing(hass, [], 0.01) is False

            def _flip_during_subscribe(_hass: Any, _entities: Any, _cb: Any) -> Any:
                hass.states.async_set(local_spk, "playing", {})
                return lambda: None

            with patch.object(
                tts_queue, "async_track_state_change_event", side_effect=_flip_during_subscribe
            ):
                assert await tts_queue._async_wait_entities_playing(hass, [local_spk], 0.05) is True
            hass.states.async_set(local_spk, "idle", {})

            await tts_queue._async_verify_transfer_position_and_state(
                hass,
                "media_player.nonexistent_a",
                "media_player.nonexistent_b",
                25.0,
                was_playing=True,
            )
            await tts_queue._async_verify_transfer_position_and_state(
                hass, ma_target, ma_target, 30.0, was_playing=True
            )

            async def _slow_wait(*_a: Any, **_kw: Any) -> bool:
                await asyncio.sleep(0.05)
                return False

            with (
                patch.object(tts_queue, "_HANDOFF_TIMEOUT_S", 0.001),
                patch.object(tts_queue, "_async_wait_entities_playing", side_effect=_slow_wait),
            ):
                await tts_queue._async_verify_transfer_position_and_state(
                    hass, ma_target, ma_target, 10.0, was_playing=True
                )

            # transfer_queue succeeds + local media_pause raises ServiceNotFound cleanly
            xfer_calls: list[dict[str, Any]] = []
            mock_service(
                hass,
                "music_assistant",
                "transfer_queue",
                lambda call: xfer_calls.append(dict(call.data)),
            )
            await tts_queue.async_execute_ma_queue_transfer(
                hass,
                local_speaker=local_spk,
                source_speaker=local_spk,
                target_speaker=ma_target,
                was_playing=True,
                handoff_position=0.0,
                media_content_id="library://track/1",
                media_content_type="track",
            )
            assert xfer_calls == [{"entity_id": ma_target, "source_player": ma_local, "auto_play": True}]

            # transfer_queue raises, `not is_from_local` -> pauses source + fallback play_media
            pause_calls: list[dict[str, Any]] = []
            ma_play_calls: list[dict[str, Any]] = []

            def _fail_xfer(_call: Any) -> None:
                raise RuntimeError("transfer_queue failed")

            mock_service(hass, "music_assistant", "transfer_queue", _fail_xfer)
            mock_service(
                hass, "media_player", "media_pause", lambda call: pause_calls.append(dict(call.data))
            )
            mock_service(
                hass,
                "music_assistant",
                "play_media",
                lambda call: ma_play_calls.append(dict(call.data)),
            )
            await tts_queue.async_execute_ma_queue_transfer(
                hass,
                local_speaker=local_spk,
                source_speaker=ma_other,
                target_speaker=ma_target,
                was_playing=False,
                handoff_position=0.0,
                media_content_id="library://track/77",
                media_content_type="track",
            )
            await hass.async_block_till_done()
            assert {"entity_id": ma_other} in pause_calls
            assert ma_play_calls[-1]["entity_id"] == ma_target
            assert ma_play_calls[-1]["media_id"] == "library://track/77"

            # Fallback play_media raises (unlinked ESPHome speaker) -> caught cleanly
            unlinked_esp = "media_player.unlinked_esp_music"
            seed_esphome_speaker(
                hass,
                entity_id=unlinked_esp,
                mac="aa:bb:cc:dd:ee:29",
                slug="unlinked_esp",
                device_name="Unlinked ESP",
                state="idle",
            )
            await tts_queue.async_execute_ma_queue_transfer(
                hass,
                local_speaker=local_spk,
                source_speaker=ma_other,
                target_speaker=unlinked_esp,
                was_playing=False,
                handoff_position=0.0,
                media_content_id="library://track/88",
                media_content_type="track",
            )
            await hass.async_block_till_done()

            # `_async_try_counterpart_native_play`: no MA / already tried, success, and exception
            hass.states.async_set(ma_local, "idle", {"active_queue": "ma_q_local"})
            assert (
                await tts_queue._async_try_counterpart_native_play(
                    hass, local_spk, None, [local_spk], already_tried_ma=False
                )
                is False
            )
            assert (
                await tts_queue._async_try_counterpart_native_play(
                    hass, local_spk, ma_local, [local_spk, ma_local], already_tried_ma=True
                )
                is False
            )

            mock_service(
                hass,
                "media_player",
                "media_play",
                lambda call: hass.states.async_set(call.data["entity_id"], "playing", {}),
            )
            assert (
                await tts_queue._async_try_counterpart_native_play(
                    hass, local_spk, ma_local, [local_spk, ma_local], already_tried_ma=False
                )
                is True
            )

            hass.states.async_set(ma_local, "idle", {"active_queue": "ma_q_local"})

            def _play_raises(_call: Any) -> None:
                raise RuntimeError("media_play boom")

            mock_service(hass, "media_player", "media_play", _play_raises)
            assert (
                await tts_queue._async_try_counterpart_native_play(
                    hass, local_spk, ma_local, [local_spk, ma_local], already_tried_ma=False
                )
                is False
            )

            # `async_resume_idle_speaker_queue`: no resumable URI, play_media error, and seek ServiceNotFound
            generic_spk = "media_player.generic_sonos"
            hass.states.async_set(generic_spk, "idle", {"friendly_name": "Generic Sonos"})
            assert (
                await tts_queue.async_resume_idle_speaker_queue(
                    hass, generic_spk, "", 0.0, "music", immediate=True
                )
                is False
            )

            def _fail_ha_play(_call: Any) -> None:
                raise RuntimeError("play_media fail")

            mock_service(hass, "media_player", "play_media", _fail_ha_play)
            assert (
                await tts_queue.async_resume_idle_speaker_queue(
                    hass, generic_spk, "library://track/5", 20.0, "track", immediate=True
                )
                is False
            )

            ha_resume_calls: list[dict[str, Any]] = []
            mock_service(
                hass,
                "media_player",
                "play_media",
                lambda call: ha_resume_calls.append(dict(call.data)),
            )
            assert (
                await tts_queue.async_resume_idle_speaker_queue(
                    hass, generic_spk, "library://track/5", 25.0, "track", immediate=True
                )
                is True
            )
            assert len(ha_resume_calls) == 1
    finally:
        clear_ma_counterpart_cache(hass)


async def test_tts_queue_mutation_commands_and_next_shift(hass: Any) -> None:
    """Cover `async_handle_queue_mutation_command` and `ma_backend.async_queue_mutate` branches."""
    try:
        ma_ent = "media_player.ma_mut"
        assert await tts_queue.async_handle_queue_mutation_command(hass, "other_cmd", ma_ent, "q1", None) == (
            False,
            False,
        )
        for bad_target, bad_qid in ((None, "q1"), (ma_ent, ""), (ma_ent, "q1")):
            assert await tts_queue.async_handle_queue_mutation_command(
                hass, "queue_play", bad_target, bad_qid, None
            ) == (True, False)

        deleted: list[tuple[str, Any]] = []
        moved: list[tuple[str, str, int]] = []

        async def _delete_item(qid: str, item_id_or_index: Any) -> None:
            deleted.append((qid, item_id_or_index))

        async def _move_item(qid: str, queue_item_id: str, pos_shift: int = 1) -> None:
            moved.append((qid, queue_item_id, pos_shift))

        _seed_ma_player(
            hass,
            ma_entity=ma_ent,
            queue_id="ma_q_mut",
            mac="aa:bb:cc:dd:ee:31",
            entry_id="entry_ma_mut",
            mass_client=SimpleNamespace(
                player_queues=SimpleNamespace(
                    delete_item=_delete_item,
                    move_item=_move_item,
                    get=lambda _qid: SimpleNamespace(current_index=1),
                )
            ),
        )

        def _raise_get_queue(_call: Any) -> dict[str, Any]:
            raise RuntimeError("get_queue offline")

        _mock_ma_queue(hass, ma_ent, _raise_get_queue)

        get_domain_data(hass).ma_queue_counts[ma_ent] = 3
        assert await tts_queue.async_handle_queue_mutation_command(
            hass, "queue_delete", ma_ent, "qid_del", None
        ) == (True, True)
        assert deleted == [("ma_q_mut", "qid_del")]
        assert get_domain_data(hass).ma_queue_counts[ma_ent] == 2

        assert await tts_queue.async_handle_queue_mutation_command(
            hass, "queue_move", ma_ent, "qid_x", "not_an_int"
        ) == (True, False)
        assert moved == []

        assert await tts_queue.async_handle_queue_mutation_command(
            hass, "queue_move", ma_ent, "qid_next", "next"
        ) == (True, True)
        assert moved == [("ma_q_mut", "qid_next", 0)]

        _mock_ma_queue(hass, "media_player.unregistered_ma", {"queue_id": "ma_q_from_svc"})
        assert (
            await ma_backend.async_queue_mutate(
                hass, "media_player.unregistered_ma", "queue_move", "qid_fb", pos_shift=-1
            )
            is True
        )
        assert moved[-1] == ("ma_q_from_svc", "qid_fb", -1)
    finally:
        clear_ma_counterpart_cache(hass)


async def test_tts_queue_assist_satellite_resolution_and_announcements(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Cover Assist Satellite lookup, device deduplication, announcement fallback, and MA media URL routing."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    sat_pocket = "assist_satellite.pocket_assistant"
    register_entity(
        hass,
        sat_pocket,
        platform="esphome",
        device_id=coord.esphome_device_id,
        config_entry_id="esp_entry_pocket_assistant",
        unique_id="pocket_assist_sat",
        original_name="Assist Satellite",
    )
    hass.states.async_set(sat_pocket, "idle", {"friendly_name": "Pocket Satellite"})

    ma_pocket = "media_player.ma_pocket"
    _seed_ma_player(
        hass,
        ma_entity=ma_pocket,
        queue_id="ma_q_pocket",
        mac="aa:bb:cc:dd:ee:01",
        entry_id="entry_ma_sat",
        state="idle",
    )

    extra_dev = register_device(
        hass,
        config_entry_id="esp_entry_extra_node",
        entry_domain="esphome",
        identifiers={("esphome", "bb:cc:dd:ee:ff:01")},
        name="Extra Node",
    )
    extra_spk = "media_player.extra_node_music"
    extra_sat = "assist_satellite.extra_node"
    for eid, uid, st in (
        (extra_spk, "extra_spk_uid", "idle"),
        (extra_sat, "extra_sat_uid", "unavailable"),
    ):
        register_entity(
            hass,
            eid,
            platform="esphome",
            device_id=extra_dev.id,
            config_entry_id="esp_entry_extra_node",
            unique_id=uid,
        )
        hass.states.async_set(eid, st, {})

    ma_kitchen = "media_player.ma_kitchen"
    _seed_ma_player(
        hass,
        ma_entity=ma_kitchen,
        queue_id="ma_q_kitchen",
        mac="aa:bb:cc:dd:ee:55",
        entry_id="entry_ma_sat",
        state="idle",
    )
    generic_spk = "media_player.patio_amp"
    hass.states.async_set(generic_spk, "idle", {"friendly_name": "Patio Amp"})
    clear_ma_counterpart_cache(hass)

    assert tts_queue.resolve_assist_satellite_entity(hass, sat_pocket) == sat_pocket
    assert tts_queue.resolve_assist_satellite_entity(hass, extra_sat) is None
    assert tts_queue.resolve_assist_satellite_entity(hass, coord.esphome_device_id) == sat_pocket
    assert tts_queue.resolve_assist_satellite_entity(hass, ma_pocket) == sat_pocket

    hass.states.async_set(extra_sat, "idle", {})
    assert tts_queue.resolve_assist_satellite_entity(hass, extra_spk) == extra_sat

    sat_calls: list[dict[str, Any]] = []
    mock_service(hass, "assist_satellite", "announce", lambda call: sat_calls.append(dict(call.data)))
    await tts_queue.async_announce_on_targets(hass, [], message="ignored")
    await tts_queue.async_announce_on_targets(hass, [coord.local_speaker])
    assert sat_calls == []

    await tts_queue.async_announce_on_targets(
        hass, ["", coord.local_speaker, ma_pocket], message="Dinner is ready", blocking=True
    )
    assert sat_calls == [{"entity_id": [sat_pocket], "message": "Dinner is ready"}]

    sat_calls.clear()
    await tts_queue.async_announce_on_targets(
        hass,
        [coord.local_speaker],
        media_url="https://ha.local/local/sounds/chime.mp3",
        blocking=True,
    )
    assert sat_calls == [{"entity_id": [sat_pocket], "media_id": "https://ha.local/local/sounds/chime.mp3"}]

    # Satellite announce raises -> falls back to MA `play_announcement` + HA `media_player.play_media(announce=True)`
    ma_ann_calls: list[dict[str, Any]] = []
    ha_play_calls: list[dict[str, Any]] = []

    def _fail_sat(_call: Any) -> None:
        raise RuntimeError("satellite unreachable")

    mock_service(hass, "assist_satellite", "announce", _fail_sat)
    mock_service(
        hass,
        "music_assistant",
        "play_announcement",
        lambda call: ma_ann_calls.append(dict(call.data)),
    )
    mock_service(hass, "media_player", "play_media", lambda call: ha_play_calls.append(dict(call.data)))
    await tts_queue.async_announce_on_targets(
        hass,
        [coord.local_speaker, ma_kitchen, generic_spk, generic_spk],
        media_url="https://ha.local/local/sounds/doorbell.mp3",
        blocking=True,
    )
    assert ma_ann_calls == [{"entity_id": [ma_kitchen], "url": "https://ha.local/local/sounds/doorbell.mp3"}]
    assert len(ha_play_calls) == 1
    assert set(ha_play_calls[0]["entity_id"]) == {generic_spk, coord.local_speaker}
    assert ha_play_calls[0]["announce"] is True

    # Without `music_assistant.play_announcement`, MA speaker falls back to `media_player.play_media(announce=True)`
    hass.services.async_remove("music_assistant", "play_announcement")
    ha_play_calls.clear()
    await tts_queue.async_announce_on_targets(
        hass, [ma_kitchen], media_url="https://ha.local/local/sounds/bell.mp3", blocking=True
    )
    assert ha_play_calls == [
        {
            "entity_id": [ma_kitchen],
            "media_content_id": "https://ha.local/local/sounds/bell.mp3",
            "media_content_type": "music",
            "announce": True,
        }
    ]

    # Fallback TTS announcements enable HA TTS audio caching (`cache=True`)
    tts_calls: list[dict[str, Any]] = []
    mock_service(hass, "tts", "speak", lambda call: tts_calls.append(dict(call.data)))
    await tts_queue.async_announce_on_targets(
        hass, [generic_spk], message="Front door bell", tts_entity="tts.piper", blocking=True
    )
    assert tts_calls == [
        {
            "entity_id": "tts.piper",
            "media_player_entity_id": [generic_spk],
            "message": "Front door bell",
            "cache": True,
        }
    ]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# browse.py coverage tests
# ---------------------------------------------------------------------------


async def test_browse_missing_ma_node_errors_track_lookup_and_speakers(hass: Any) -> None:
    """Cover no-MA guards, `_browse_ma_node` error, `async_lookup_ma_track_uri`, and `_browse_speakers`."""
    try:
        assert ma_browse._ma_browse_entity(hass, ["media_player.any"]) is None
        assert await ma_browse.async_browse_media_items(
            hass, "album_tracks", "media_player.any", "", "", search="Dirt"
        ) == ma_browse.text_slot(ma_browse.NO_MA_PLAYER_TEXT)
        assert await ma_browse.async_browse_media_items(hass, "album", "media_player.any", "", "") == []
        assert await ma_browse.async_lookup_ma_track_uri(hass, "   ") == ""
        assert await ma_browse.async_lookup_ma_track_uri(hass, "Would?") == ""

        ma_ent = "media_player.ma_browse_desk"
        _seed_ma_player(
            hass,
            ma_entity=ma_ent,
            queue_id="ma_q_browse",
            mac="aa:bb:cc:dd:ee:61",
            entry_id="entry_ma_browse",
        )

        def _raise_browse(_call: Any) -> dict[str, Any]:
            raise RuntimeError("browse timed out")

        mock_service(
            hass,
            "media_player",
            "browse_media",
            _raise_browse,
            supports_response=SupportsResponse.ONLY,
        )
        assert await ma_browse._browse_ma_node(hass, ma_ent, "album", "library://album/1") is None

        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler(
                {
                    ("track", "*"): [
                        {"name": "Different Track", "uri": "library://track/1"},
                        {"name": "Would?", "uri": ""},
                        {
                            "name": "Would?",
                            "uri": "library://track/2",
                            "artists": [{"name": "Cover Band"}],
                        },
                    ]
                }
            ),
            supports_response=SupportsResponse.ONLY,
        )
        assert (
            await ma_browse.async_lookup_ma_track_uri(hass, "Would?", artist="Alice In Chains")
            == "library://track/2"
        )
        assert (
            await ma_browse.async_lookup_ma_track_uri(hass, "Would?", artist="Cover Band")
            == "library://track/2"
        )

        hass.states.async_set("media_player.local_music_suffix", "idle", {"friendly_name": "Kitchen Music"})
        hass.states.async_set("media_player.local_plain", "idle", {"friendly_name": "Patio Deck"})
        hass.states.async_set("media_player.offline_spk", "unavailable", {})
        register_entity(hass, "media_player.non_ma_cast", platform="cast", unique_id="cast_uid_1")
        hass.states.async_set("media_player.non_ma_cast", "idle", {"friendly_name": "Cast TV"})

        slots_suffix = await ma_browse.async_browse_media_items(
            hass,
            "speakers",
            "media_player.local_music_suffix",
            "media_player.local_music_suffix",
            "media_player.local_music_suffix",
        )
        assert slots_suffix[0]["name"] == "Kitchen"
        assert slots_suffix[0]["active"] is True
        assert {s["id"] for s in slots_suffix} == {"media_player.local_music_suffix", ma_ent}

        slots_plain = await ma_browse.async_browse_media_items(
            hass,
            "speakers",
            "media_player.local_plain",
            "media_player.local_plain",
            "media_player.local_plain",
        )
        assert slots_plain[0]["name"] == "Patio Deck"
    finally:
        clear_ma_counterpart_cache(hass)


async def test_browse_favorites_library_sort_artist_albums_album_tracks_and_podcasts(
    hass: Any,
) -> None:
    """Cover favorites, album sorting, artist albums, album tracks by name, podcast episodes, and unknown modes."""
    try:
        ma_ent = "media_player.ma_lib"
        _seed_ma_player(
            hass,
            ma_entity=ma_ent,
            queue_id="ma_q_lib",
            mac="aa:bb:cc:dd:ee:62",
            entry_id="entry_ma_lib",
        )

        def _lib_routes(call: Any) -> list[dict[str, Any]]:
            mtype = str(call.data.get("media_type") or "")
            if call.data.get("favorite") is True:
                if mtype == "playlist":
                    return [
                        {"name": "Morning Mix", "uri": "library://playlist/1"},
                        {"name": "", "uri": "library://playlist/bad"},
                    ]
                if mtype == "track":
                    return [{"name": "Nutshell", "uri": "library://track/144", "media_type": "track"}]
                return []
            search = str(call.data.get("search") or "").strip().lower()
            if mtype == "album" and not search:
                first_two = (
                    [
                        {"name": "Alpha", "uri": "library://album/1"},
                        {"name": "Beta", "uri": "library://album/2"},
                    ]
                    if str(call.data.get("order_by") or "name") == "year"
                    else [
                        {"name": "Beta", "uri": "library://album/2"},
                        {"name": "Alpha", "uri": "library://album/1"},
                    ]
                )
                return [
                    *first_two,
                    {"name": "Timeless", "uri": "library://album/3"},
                    {"name": "MissingUri", "uri": ""},
                ]
            if mtype == "artist" and search == "alice in chains":
                return [{"name": "Alice In Chains", "uri": "library://artist/1"}]
            if mtype == "album" and search == "alice in chains":
                return [
                    {
                        "name": "Facelift",
                        "uri": "library://album/89",
                        "artists": [{"uri": "library://artist/1"}],
                    },
                    {
                        "name": "Dirt",
                        "uri": "library://album/67",
                        "artists": [{"uri": "library://artist/1"}],
                    },
                ]
            if mtype == "album" and search == "greatest hits":
                return [
                    {
                        "name": "Greatest Hits",
                        "uri": "library://album/901",
                        "artists": [{"name": "Band A"}],
                    },
                    {
                        "name": "Greatest Hits",
                        "uri": "library://album/902",
                        "artists": [{"name": "Band B"}],
                    },
                ]
            if mtype == "podcast":
                return (
                    [{"name": "Tech Talk", "uri": "library://podcast/10"}]
                    if search == "tech talk"
                    else [{"name": "Partial Match Pod", "uri": "library://podcast/20"}]
                )
            return []

        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler(_lib_routes),
            supports_response=SupportsResponse.ONLY,
        )

        fav_slots = await ma_browse.async_browse_media_items(hass, "favorites", ma_ent, ma_ent, ma_ent)
        assert fav_slots == [
            {
                "name": "Morning Mix",
                "id": "library://playlist/1",
                "type": "playlist",
                "active": False,
            },
            {"name": "Nutshell", "id": "library://track/144", "type": "track", "active": False},
        ]

        for sort_mode, expected_names in (
            ("year_desc", ["Beta", "Alpha", "Timeless"]),
            ("year", ["Alpha", "Beta", "Timeless"]),
            ("name", ["Alpha", "Beta", "Timeless"]),
        ):
            albs = await ma_browse.async_browse_media_items(
                hass, "album", ma_ent, ma_ent, ma_ent, album_sort=sort_mode
            )
            assert [s["name"] for s in albs] == expected_names

        # 2. Artist albums: empty search, not found, None node, and year-ordered children
        assert (
            await ma_browse.async_browse_media_items(hass, "artist_albums", ma_ent, ma_ent, ma_ent, search="")
            == []
        )
        assert await ma_browse.async_browse_media_items(
            hass, "artist_albums", ma_ent, ma_ent, ma_ent, search="Nobody"
        ) == ma_browse.text_slot("Artist not found in the library")

        browse_payloads: dict[tuple[str, str], dict[str, Any]] = {}
        mock_service(
            hass,
            "media_player",
            "browse_media",
            lambda call: (
                {ma_ent: browse_payloads[key]}
                if (
                    key := (
                        str(call.data.get("media_content_type") or ""),
                        str(call.data.get("media_content_id") or ""),
                    )
                )
                in browse_payloads
                else {}
            ),
            supports_response=SupportsResponse.ONLY,
        )
        assert (
            await ma_browse.async_browse_media_items(
                hass, "artist_albums", ma_ent, ma_ent, ma_ent, search="Alice In Chains"
            )
            == []
        )

        browse_payloads[("artist", "library://artist/1")] = {
            "title": "Alice In Chains",
            "children": [
                {
                    "title": "Alice In Chains - Dirt",
                    "media_class": "album",
                    "media_content_id": "library://album/67",
                },
                {
                    "title": "Alice In Chains - Facelift",
                    "media_class": "album",
                    "media_content_id": "library://album/89",
                },
            ],
        }
        artist_albs = await ma_browse.async_browse_media_items(
            hass,
            "artist_albums",
            ma_ent,
            ma_ent,
            ma_ent,
            search="Alice In Chains",
            artist_album_sort="year",
        )
        assert [s["name"] for s in artist_albs] == ["Facelift", "Dirt"]

        # 3. Album tracks: empty search, not found, and artist disambiguation
        assert (
            await ma_browse.async_browse_media_items(hass, "album_tracks", ma_ent, ma_ent, ma_ent, search="")
            == []
        )
        assert await ma_browse.async_browse_media_items(
            hass, "album_tracks", ma_ent, ma_ent, ma_ent, search="No Such Album"
        ) == ma_browse.text_slot("Album not found in the library")

        browse_payloads[("album", "library://album/902")] = {
            "title": "Greatest Hits",
            "children": [{"title": "Band B - Hit One", "media_content_id": "library://track/9021"}],
        }
        disambig = await ma_browse.async_browse_media_items(
            hass,
            "album_tracks",
            ma_ent,
            ma_ent,
            ma_ent,
            search="Greatest Hits",
            fallback_artist="Band B",
        )
        assert [s["id"] for s in disambig] == ["library://track/9021"]

        # 4. Podcast episodes: empty search, positioned newest/oldest, unpositioned date-stripped oldest
        assert (
            await ma_browse.async_browse_media_items(
                hass, "podcast_episodes", ma_ent, ma_ent, ma_ent, search=""
            )
            == []
        )
        browse_payloads[("podcast", "library://podcast/10")] = {
            "title": "Tech Talk",
            "children": [
                {"name": "Ep 3", "uri": "library://ep/3"},
                {"name": "Ep 2", "uri": "library://ep/2"},
                {"name": "Ep 1", "uri": "library://ep/1"},
            ],
        }
        for sort_dir, exp_eps in (
            ("newest", ["Ep 3", "Ep 2", "Ep 1"]),
            ("oldest", ["Ep 1", "Ep 2", "Ep 3"]),
        ):
            pod_res = await ma_browse.async_browse_media_items(
                hass,
                "podcast_episodes",
                ma_ent,
                ma_ent,
                ma_ent,
                search="Tech Talk",
                podcast_sort=sort_dir,
            )
            assert [s["name"] for s in pod_res] == exp_eps

        browse_payloads[("podcast", "library://podcast/20")] = {
            "title": "Partial Match Pod",
            "children": [
                {"title": "2026-11-01 - First Ep", "media_content_id": "library://ep/201"},
                {"title": "2026-11-08: Second Ep", "media_content_id": "library://ep/202"},
                {"title": "Empty Uri Ep", "media_content_id": ""},
            ],
        }
        pod_unpos = await ma_browse.async_browse_media_items(
            hass,
            "podcast_episodes",
            ma_ent,
            ma_ent,
            ma_ent,
            search="Partial",
            podcast_sort="oldest",
            fallback_title="2026-11-01 - First Ep",
        )
        assert pod_unpos == [
            {
                "name": "Second Ep",
                "id": "library://ep/202",
                "type": "podcast_episode",
                "active": False,
                "container_id": "library://podcast/20",
                "container_type": "podcast",
            },
            {
                "name": "First Ep",
                "id": "library://ep/201",
                "type": "podcast_episode",
                "active": True,
                "container_id": "library://podcast/20",
                "container_type": "podcast",
            },
        ]

        assert await ma_browse.async_browse_media_items(hass, "not_a_real_mode", ma_ent, ma_ent, ma_ent) == []
    finally:
        clear_ma_counterpart_cache(hass)


async def test_browse_active_queue_error_and_fallback_branches(hass: Any) -> None:
    """Cover `_browse_active_queue` and native HA 2026.12 `get_queue` error and fallback branches."""
    try:
        assert await ma_browse._browse_active_queue(hass, "media_player.unknown", "") == []

        ma_ent = "media_player.ma_qerr"
        _seed_ma_player(
            hass,
            ma_entity=ma_ent,
            queue_id="ma_q_err",
            mac="aa:bb:cc:dd:ee:63",
            entry_id="entry_ma_qerr",
        )
        assert await ma_browse._browse_active_queue(hass, ma_ent, "") == []

        def _raise_get_queue(_call: Any) -> dict[str, Any]:
            raise RuntimeError("get_queue down")

        _mock_ma_queue(hass, ma_ent, _raise_get_queue)
        assert await ma_browse._browse_active_queue(hass, ma_ent, "") == []

        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "queue_id": "ma_q_err",
                "items": 3,
                "current_item": {"queue_item_id": "q2"},
                "queue_items": [
                    {
                        "queue_item_id": "q1",
                        "media_item": {"name": "Song One", "uri": "library://track/1"},
                    },
                    {
                        "queue_item_id": "q2",
                        "media_item": {"name": "Song Two", "uri": "library://track/2"},
                    },
                    {"queue_item_id": "q_empty", "media_item": {"name": "", "uri": ""}},
                ],
            },
        )
        slots = await ma_browse._browse_active_queue(hass, ma_ent, "")
        assert [s["queue_item_id"] for s in slots] == ["q1", "q2"]
        assert [s["is_current"] for s in slots] == [False, True]
        assert get_domain_data(hass).ma_queue_counts[ma_ent] == 3

        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "queue_id": "ma_q_err",
                "queue_items": [
                    {
                        "queue_item_id": "fb1",
                        "media_item": {"name": "Fallback Track", "uri": "library://track/77"},
                    }
                ],
            },
        )
        fb_slots = await ma_browse._browse_active_queue(hass, ma_ent, "Fallback Track")
        assert len(fb_slots) == 1
        assert fb_slots[0]["id"] == "library://track/77"
        assert fb_slots[0]["is_current"] is True
        assert get_domain_data(hass).ma_queue_counts[ma_ent] == 1
    finally:
        clear_ma_counterpart_cache(hass)


# ---------------------------------------------------------------------------
# lyrics.py coverage tests
# ---------------------------------------------------------------------------


def test_lyrics_pure_parsers_extractors_and_bio_formatting() -> None:
    """Exercise `extract_item_dict`, `extract_artist_name`, LRC edge cases, meta/year extraction, and bio caching."""
    fake_hass: Any = SimpleNamespace(data={})
    ma_lyrics.clear_lyrics_cache(fake_hass)
    try:

        class _AsDictObj:
            def as_dict(self) -> dict[str, Any]:
                return {"name": "FromAsDict"}

        class _ToDictObj:
            def as_dict(self) -> str:
                return "not_a_dict"

            def to_dict(self) -> dict[str, Any]:
                return {"name": "FromToDict"}

        class _BrokenToDictObj:
            name = "ReflectedName"
            media_type = SimpleNamespace(value="track")
            year = 1994

            def to_dict(self) -> dict[str, Any]:
                raise ValueError("cannot serialize")

        assert ma_lyrics.extract_item_dict(_AsDictObj()) == {"name": "FromAsDict"}
        assert ma_lyrics.extract_item_dict(_ToDictObj()) == {"name": "FromToDict"}
        assert ma_lyrics.extract_item_dict(_BrokenToDictObj()) == {
            "name": "ReflectedName",
            "media_type": "track",
            "year": 1994,
        }

        assert ma_lyrics.extract_artist_name({"artist": {"name": "Soundgarden"}}) == "Soundgarden"
        assert ma_lyrics.extract_artist_name({"artist": "Pearl Jam"}) == "Pearl Jam"
        assert ma_lyrics.extract_artist_name({}) == ""

        assert ma_lyrics._unwrap_logical_lines("[ti:Title]\n\n[ar:Band]\nReal line") == ["Real line"]
        assert ma_lyrics.parse_lrc_lyrics("   ") == (False, [])
        assert ma_lyrics.parse_lrc_lyrics("[00:05.4]Tenths second") == (
            True,
            [{"t_ms": 5400, "text": "Tenths second"}],
        )
        assert ma_lyrics.parse_lrc_lyrics("[ti:OnlyMeta]\n[ar:Band]") == (False, [])

        class _MetaToDict:
            def to_dict(self) -> dict[str, Any]:
                return {"lyrics": "DictLyrics", "description": "DictDesc"}

        assert ma_lyrics._extract_meta_strings({"metadata": _MetaToDict()}) == (
            "DictLyrics",
            "DictDesc",
        )
        assert ma_lyrics._extract_meta_strings(
            {"metadata": SimpleNamespace(lyrics="NSLyrics", description="NSDesc")}
        ) == ("NSLyrics", "NSDesc")

        assert ma_lyrics._extract_release_year({"year": True, "album": {"year": 1994}}) == 1994
        assert ma_lyrics._extract_release_year({"year": 500, "album": {"year": None}}) is None

        lines = ma_lyrics._format_and_cache_bio_lines(
            fake_hass, "unknown_key", ("", "", None, "[00:02.00]Cached from bio", "")
        )
        assert lines == []
        cached = ma_lyrics.cache_get(fake_hass, "unknown_key")
        assert cached is not None
        assert cached["bio_fallback"] == []
        assert cached["bio_miss_until"] > 0
        assert cached["lyrics_payload"]["synced"] is True
        assert [row["text"] for row in cached["lyrics_payload"]["lines"]] == ["Cached from bio"]
    finally:
        ma_lyrics.clear_lyrics_cache(fake_hass)


async def test_lyrics_ma_queue_controller_library_cache_and_bio(hass: Any) -> None:
    """Cover `call_ma_get_library`, queue item reading, MA controller lyrics, caching, and bio lookup."""
    ma_lyrics.clear_lyrics_cache(hass)
    try:
        assert await ma_backend.async_call_ma_get_library(hass, "missing", "track") == []

        def _raise_lib(_call: Any) -> dict[str, Any]:
            raise RuntimeError("library error")

        mock_service(
            hass,
            "music_assistant",
            "get_library",
            _raise_lib,
            supports_response=SupportsResponse.ONLY,
        )
        assert await ma_backend.async_call_ma_get_library(hass, "entry_x", "track", favorite=True) == []
        assert await ma_lyrics._read_current_queue_media_item(hass, "media_player.nope") is None

        ctrl_response: list[Any] = [("plain fallback", "[00:10.00]Synced from controller")]
        ctrl_raise: list[bool] = [False]

        async def _get_track_lyrics(_item: Any) -> Any:
            if ctrl_raise[0]:
                raise RuntimeError("controller lyrics error")
            return ctrl_response[0]

        mem_q_state: list[Any] = [
            SimpleNamespace(current_item=SimpleNamespace(media_item={"name": "InMemSong", "year": 1995}))
        ]
        mem_q_raise: list[bool] = [False]

        def _pqs_get(_qid: str) -> Any:
            if mem_q_raise[0]:
                raise RuntimeError("in-memory queue error")
            return mem_q_state[0]

        ma_ent = "media_player.ma_lyrics_spk"
        ma_entry = _seed_ma_player(
            hass,
            ma_entity=ma_ent,
            queue_id="ma_q_lyrics",
            mac="aa:bb:cc:dd:ee:71",
            entry_id="entry_ma_lyrics",
            state="idle",
            mass_client=SimpleNamespace(
                player_queues=SimpleNamespace(get=_pqs_get),
                metadata=SimpleNamespace(get_track_lyrics=_get_track_lyrics),
            ),
        )

        _mock_ma_queue(
            hass,
            ma_ent,
            {
                "current_item": {
                    "media_item": {
                        "name": "Black Hole Sun",
                        "year": 1994,
                        "metadata": {
                            "lyrics": "Plain embedded line",
                            "description": "Superunknown fourth studio album.",
                        },
                    }
                }
            },
        )
        got_item = await ma_lyrics._read_current_queue_media_item(hass, ma_ent)
        assert got_item is not None and got_item["name"] == "Black Hole Sun"

        assert await ma_lyrics._fetch_local_ma_controller_lyrics(hass, None) == ""
        assert (
            await ma_lyrics._fetch_local_ma_controller_lyrics(hass, got_item)
            == "[00:10.00]Synced from controller"
        )
        for resp_val, expected_lyr in (
            (("plain only", ""), "plain only"),
            ("  string lyric  ", "string lyric"),
        ):
            ctrl_response[0] = resp_val
            assert await ma_lyrics._fetch_local_ma_controller_lyrics(hass, got_item) == expected_lyr

        ctrl_raise[0] = True
        assert await ma_lyrics._fetch_local_ma_controller_lyrics(hass, got_item) == ""
        ctrl_raise[0] = False

        assert await ma_lyrics._search_library_track_lyrics(hass, None, "Song", "seed") == (
            "seed",
            None,
        )
        assert await ma_lyrics._search_library_track_lyrics(
            hass, ma_entry.entry_id, "Song", "[00:01.00]Already synced"
        ) == ("[00:01.00]Already synced", None)

        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler(
                {
                    ("track", "*"): [
                        {"name": "Song", "metadata": {}},
                        {"name": "Song", "metadata": {"lyrics": "Found Plain"}},
                    ]
                }
            ),
            supports_response=SupportsResponse.ONLY,
        )
        found_plain, matched = await ma_lyrics._search_library_track_lyrics(
            hass, ma_entry.entry_id, "Song", ""
        )
        assert found_plain == "Found Plain"
        assert matched is not None

        assert await ma_lyrics.async_fetch_track_lyrics(hass, ma_ent, "") == ("", False, [])

        ctrl_response[0] = ("plain", "[00:12.00]In my eyes indisposed")
        tkey, synced, lines = await ma_lyrics.async_fetch_track_lyrics(
            hass, ma_ent, '["Black Hole Sun","Soundgarden","Superunknown"]'
        )
        assert tkey == '["Black Hole Sun","Soundgarden"]'
        assert synced is True
        assert lines == [{"t_ms": 12000, "text": "In my eyes indisposed"}]

        cached_bio_rows = await ma_lyrics.browse_track_bio(
            hass, ma_entry.entry_id, ma_ent, '["Black Hole Sun","Soundgarden","Superunknown"]', ""
        )
        cached_bio_texts = [r["name"] for r in cached_bio_rows]
        assert "Artist: Soundgarden" not in cached_bio_texts
        assert "Album: Superunknown" not in cached_bio_texts
        assert "Release: 1994" in cached_bio_texts
        assert "Superunknown fourth studio album." in cached_bio_texts

        def _raise_q(_call: Any) -> dict[str, Any]:
            raise RuntimeError("get_queue failed")

        _mock_ma_queue(hass, ma_ent, _raise_q)
        assert await ma_lyrics._read_current_queue_media_item(hass, ma_ent) == {
            "name": "InMemSong",
            "year": 1995,
        }
        mem_q_raise[0] = True
        assert await ma_lyrics._read_current_queue_media_item(hass, ma_ent) is None
        mem_q_raise[0] = False

        # Negative lyrics cache (miss -> cached miss on second call)
        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler({}),
            supports_response=SupportsResponse.ONLY,
        )
        ctrl_response[0] = ""
        mem_q_state[0] = None
        for _ in range(2):
            assert await ma_lyrics.async_fetch_track_lyrics(
                hass, ma_ent, '["Instrumental Track","NoBand","NoAlbum"]'
            ) == ('["Instrumental Track","NoBand"]', False, [])

        assert await ma_lyrics._fetch_library_artist_album_bio(
            hass, None, "Band", "Alb", ("seed_bio", 2000)
        ) == ("", "seed_bio", 2000)

        mem_q_state[0] = SimpleNamespace(
            current_item=SimpleNamespace(
                media_item={
                    "name": "Spoonman",
                    "year": 1994,
                    "metadata": {"lyrics": "Feel the rhythm"},
                }
            )
        )
        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler(
                {
                    ("artist", "*"): [
                        {
                            "name": "Soundgarden",
                            "metadata": {"description": "Formed in Seattle in 1984."},
                        }
                    ]
                }
            ),
            supports_response=SupportsResponse.ONLY,
        )
        artist_bio_rows = await ma_lyrics.browse_track_bio(
            hass, ma_entry.entry_id, ma_ent, '["Spoonman","Soundgarden","Superunknown"]', ""
        )
        assert "Formed in Seattle in 1984." in [r["name"] for r in artist_bio_rows]

        # Negative bio fallback cache hit on 2nd call
        mem_q_state[0] = None
        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler({}),
            supports_response=SupportsResponse.ONLY,
        )
        fb_1 = await ma_lyrics.browse_track_bio(
            hass, ma_entry.entry_id, ma_ent, '["Ghost","VoidArtist","VoidAlbum"]', ""
        )
        fb_2 = await ma_lyrics.browse_track_bio(
            hass, ma_entry.entry_id, ma_ent, '["Ghost","VoidArtist","VoidAlbum"]', ""
        )
        assert fb_1 == fb_2 == []
    finally:
        clear_ma_counterpart_cache(hass)
        ma_lyrics.clear_lyrics_cache(hass)


async def test_lyrics_push_missing_service_failure_and_multichunk(hass: Any, setup_latter_hub: Any) -> None:
    """Cover `async_push_music_lyrics` missing ESPHome action, multi-chunk push, and service failure."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    orphan_coord = SimpleNamespace(esphome_device_id="missing_esphome_device_id", device_slug="orphan_node")
    assert (
        await ma_lyrics.async_push_music_lyrics(
            hass,
            orphan_coord,
            req_id=1,
            track_key="Track|Artist",
            synced=True,
            lines=[{"t_ms": 1000, "text": "Hello"}],
        )
        is False
    )

    pushed: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        f"{coord.device_slug}_latter_set_music_lyrics",
        lambda call: pushed.append(dict(call.data)),
    )
    forty_lines = [{"t_ms": i * 1000, "text": f"Lyric line {i}"} for i in range(40)]
    assert (
        await ma_lyrics.async_push_music_lyrics(
            hass, coord, req_id=12, track_key="Track|Artist", synced=True, lines=forty_lines
        )
        is True
    )
    assert len(pushed) == 2
    assert pushed[0]["chunk_index"] == 0
    assert pushed[0]["chunk_count"] == 2
    assert len(json.loads(pushed[0]["lines"])) == 32
    assert pushed[1]["chunk_index"] == 1
    assert pushed[1]["chunk_count"] == 2
    assert len(json.loads(pushed[1]["lines"])) == 8
    assert json.loads(pushed[0]["lines"])[0] == [0, "Lyric line 0"]

    def _fail_push(_call: Any) -> None:
        raise RuntimeError("esphome node disconnected")

    mock_service(hass, "esphome", f"{coord.device_slug}_latter_set_music_lyrics", _fail_push)
    assert (
        await ma_lyrics.async_push_music_lyrics(
            hass,
            coord,
            req_id=13,
            track_key="Track|Artist",
            synced=False,
            lines=[{"t_ms": -1, "text": "Line"}],
        )
        is False
    )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_lyrics_schema_fallback_send_command_and_artist_disambiguation(hass: Any) -> None:
    """Cover `InvalidServerVersion` fallback, `send_command` item/track hydration, and artist matching."""
    ma_lyrics.clear_lyrics_cache(hass)
    try:

        async def _raise_schema(_track: Any) -> Any:
            raise RuntimeError("require_schema=101 unsupported on schema 65")

        send_calls: list[tuple[str, dict[str, Any]]] = []
        music_calls: list[str] = []
        track_calls: list[tuple[str, str]] = []

        async def _get_item_by_uri(uri: str) -> dict[str, Any]:
            music_calls.append("get_item_by_uri")
            return {
                "item_id": "77",
                "provider": "library",
                "uri": uri,
                "name": "Track Seventy Seven",
                "provider_mappings": [{"provider_instance": "tidal--1", "item_id": "t77", "priority": 20}],
            }

        async def _send_cmd(command: str, **kwargs: Any) -> Any:
            send_calls.append((command, kwargs))
            return [None, None] if command == "metadata/get_track_lyrics" else None

        async def _get_lib_tracks(search: str = "", limit: int = 10) -> list[dict[str, Any]]:
            _ = limit
            if search == "Same Name":
                return [
                    {
                        "item_id": "1",
                        "provider": "library",
                        "uri": "library://track/1",
                        "name": "Same Name",
                        "artists": [{"name": "Wrong Band"}],
                        "metadata": {"lrc_lyrics": "[00:01.00]Wrong lyrics"},
                    },
                    {
                        "item_id": "2",
                        "provider": "library",
                        "uri": "library://track/2",
                        "name": "Same Name",
                        "artists": [{"name": "Target Band"}],
                        "metadata": {"lrc_lyrics": "[00:02.00]Right lyrics"},
                    },
                ]
            if search == "Fallback Trigger":
                raise RuntimeError("get_library_tracks temporary failure")
            return []

        ma_ent = "media_player.ma_fallback_cov"
        ma_entry = _seed_ma_player(
            hass,
            ma_entity=ma_ent,
            queue_id="ma_q_fallback",
            mac="aa:bb:cc:dd:ee:72",
            entry_id="entry_ma_fallback",
            state="idle",
            mass_client=SimpleNamespace(
                player_queues=SimpleNamespace(get=lambda _qid: None),
                metadata=SimpleNamespace(get_track_lyrics=_raise_schema),
                music=SimpleNamespace(
                    get_library_tracks=_get_lib_tracks,
                    get_item_by_uri=_get_item_by_uri,
                    get_track=make_ma_track_getter(
                        name="Track Seventy Seven",
                        metadata={"lrc_lyrics": "[00:08.00]From music/tracks/get"},
                        calls_out=track_calls,
                    ),
                ),
                send_command=_send_cmd,
            ),
        )

        # Direct `mass.music` hydration without double-invoking `send_command` ([A-20])
        assert (
            await ma_lyrics._fetch_local_ma_controller_lyrics(
                hass, {"uri": "library://track/77", "name": "Track Seventy Seven"}
            )
            == "[00:08.00]From music/tracks/get"
        )
        assert music_calls == ["get_item_by_uri"]
        assert track_calls == [("t77", "tidal--1")]
        assert send_calls == []

        # Artist disambiguation in `mass.music.get_library_tracks`
        lyr, matched = await ma_lyrics._search_library_track_lyrics(
            hass, ma_entry.entry_id, "Same Name", "", artist="Target Band"
        )
        assert lyr == "[00:02.00]Right lyrics"
        assert matched is not None
        assert matched["item_id"] == "2"

        # `get_library_tracks` failure falls back cleanly to `music_assistant.get_library`
        mock_service(
            hass,
            "music_assistant",
            "get_library",
            make_ma_library_handler(
                {
                    ("track", "*"): [
                        {"name": "Fallback Trigger", "artists": [{"name": "Other"}], "metadata": {}},
                        {
                            "name": "Fallback Trigger",
                            "artists": [],
                            "metadata": {"lyrics": "Fallback plain"},
                        },
                    ]
                }
            ),
            supports_response=SupportsResponse.ONLY,
        )
        fb_lyr, _ = await ma_lyrics._search_library_track_lyrics(
            hass, ma_entry.entry_id, "Fallback Trigger", "", artist="NoMatch"
        )
        assert fb_lyr == "Fallback plain"

        assert ma_lyrics._parse_ma_lyrics_response(["plain", "[00:01.00]synced"]) == "[00:01.00]synced"
        assert ma_lyrics._parse_ma_lyrics_response(123) == ""
        assert ma_lyrics._extract_provider_track_ref({"provider_mappings": "bad"}) is None
        assert ma_lyrics._pick_better_lyrics("plain", "") == "plain"
        assert ma_lyrics._pick_better_lyrics("plain", "other plain") == "plain"
        assert ma_lyrics._pick_better_lyrics("plain", "[00:03.00]lrc") == "[00:03.00]lrc"

        # Exception branches on `mass.music` hydration / track fetch and `send_command` lyrics call
        always_fail = AsyncMock(side_effect=RuntimeError("ws error"))
        ma_entry.runtime_data = SimpleNamespace(
            mass=SimpleNamespace(
                music=SimpleNamespace(get_item_by_uri=always_fail, get_track=always_fail),
                send_command=always_fail,
            )
        )
        assert await ma_backend.async_hydrate_item_by_uri(hass, "library://track/1") is None
        assert await ma_backend.async_fetch_provider_track(hass, "tidal", "1") is None
        assert (
            await ma_backend.async_get_track_lyrics_raw(hass, {"item_id": "1", "provider": "tidal"}) is None
        )

        # `async_fetch_track_lyrics` distinct `matched_track` controller fallback when queue item fails
        ma_entry.runtime_data = SimpleNamespace(
            mass=SimpleNamespace(
                player_queues=SimpleNamespace(
                    get=lambda _qid: SimpleNamespace(
                        current_item=SimpleNamespace(
                            media_item={"name": "Distinct Song", "uri": "tidal://track/1"}
                        )
                    )
                ),
                music=SimpleNamespace(
                    get_library_tracks=AsyncMock(
                        return_value=[
                            {
                                "item_id": "88",
                                "provider": "library",
                                "uri": "library://track/88",
                                "name": "Distinct Song",
                                "artists": [{"name": "Target Band"}],
                                "provider_mappings": [
                                    {
                                        "provider_instance": "tidal--1",
                                        "item_id": "t88",
                                        "priority": 10,
                                    }
                                ],
                            }
                        ]
                    ),
                    get_track=make_ma_track_getter(
                        name="Distinct Song", metadata={"lrc_lyrics": "[00:09.00]Matched fallback"}
                    ),
                ),
                send_command=always_fail,
            )
        )
        assert await ma_lyrics.async_fetch_track_lyrics(hass, ma_ent, '["Distinct Song","Target Band"]') == (
            '["Distinct Song","Target Band"]',
            True,
            [{"t_ms": 9000, "text": "Matched fallback"}],
        )
    finally:
        clear_ma_counterpart_cache(hass)
        ma_lyrics.clear_lyrics_cache(hass)
