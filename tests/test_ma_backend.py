"""Real-HA tests for `MaBackendAdapter` and the v3.0.0 Music Assistant audit upgrades."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import SupportsResponse
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
import pytest

from custom_components.latter.const import DOMAIN
from custom_components.latter.identity import is_latter_compatible_esphome_device
from custom_components.latter.media import (
    browse as ma_browse,
    lyrics as ma_lyrics,
    ma_backend,
)
from custom_components.latter.media.commands import execute_coordinator_media_command
from custom_components.latter.media.linking import (
    clear_ma_counterpart_cache,
    ma_player_entities,
    resolve_ma_counterpart_with_source,
)
from custom_components.latter.media.ma_backend import (
    MA_PRIVATE_CAPABILITY_KEYS,
    async_set_favorite,
    probe_ma_capabilities,
)
from custom_components.latter.repairs_keys import ma_capabilities_degraded_issue_id
from custom_components.latter.services.rpc_slots import async_push_browse_slots
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import (
    add_mock_entry,
    mock_service,
    register_device,
    register_entity,
)


def _seed_ma_with_player(
    hass: Any,
    *,
    entry_id: str = "entry_ma_adapter",
    ma_entity: str = "media_player.ma_office",
    queue_id: str = "up_office",
    mac: str = "aa:bb:cc:dd:ee:99",
    runtime_data: Any = None,
    state: str = "playing",
    extra_attrs: dict[str, Any] | None = None,
) -> tuple[Any, Any]:
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id=entry_id,
        data={},
    )
    if hasattr(ma_entry, "mock_state"):
        ma_entry.mock_state(hass, ConfigEntryState.LOADED)
    ma_entry.runtime_data = runtime_data
    dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        identifiers={("music_assistant", queue_id)},
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        name="Office Assistant",
    )
    register_entity(
        hass,
        ma_entity,
        platform="music_assistant",
        unique_id=queue_id,
        config_entry=ma_entry,
        device_id=dev.id,
    )
    attrs = {
        "friendly_name": "Office Assistant",
        "active_queue": queue_id,
        "supported_features": 8320575,
        **(extra_attrs or {}),
    }
    hass.states.async_set(ma_entity, state, attrs)
    return ma_entry, dev


def test_format_ma_audio_format_variants() -> None:
    """Verify concise formatting of MA `AudioFormat` payloads."""
    assert (
        ma_backend.format_ma_audio_format(
            {"content_type": "flac", "sample_rate": 44100, "bit_depth": 16}
        )
        == "FLAC 44.1 kHz · 16-bit"
    )
    assert (
        ma_backend.format_ma_audio_format(
            {"content_type": SimpleNamespace(value="mp3"), "sample_rate": 48000, "bit_rate": 320000}
        )
        == "MP3 48 kHz · 320 kbps"
    )
    assert (
        ma_backend.format_ma_audio_format({"content_type": "opus", "sample_rate": 48000})
        == "OPUS 48 kHz"
    )
    assert ma_backend.format_ma_audio_format({"content_type": "?"}) == ""
    assert ma_backend.format_ma_audio_format(None) == ""


@pytest.mark.asyncio
async def test_ma_backend_favorite_queue_pagination_and_recently_played(hass: Any) -> None:
    """Verify native-first Favorite button, HA 2026.12 get_queue pagination probe, and Recently Played."""
    try:
        fav_calls: list[tuple[str, bool | None]] = []
        recent_calls: list[int] = []

        async def _set_fav(uri: str, favorite: bool | None) -> None:
            fav_calls.append((uri, favorite))

        async def _recently_played(limit: int = 10) -> list[dict[str, Any]]:
            recent_calls.append(limit)
            return [
                {"name": "Dookie", "uri": "library://album/1", "media_type": "album"},
                {"name": "500 Random Tracks", "uri": "library://playlist/4", "media_type": "playlist"},
            ]

        mass_client = SimpleNamespace(
            music=SimpleNamespace(
                set_item_favorite=_set_fav,
                recently_played=_recently_played,
            ),
        )
        ma_entry, ma_dev = _seed_ma_with_player(
            hass,
            runtime_data=SimpleNamespace(mass=mass_client),
        )
        # Register native MA `button.<player>_favorite_current_song`
        er.async_get(hass).async_get_or_create(
            "button",
            "music_assistant",
            "up_office_fav",
            suggested_object_id="ma_office_favorite_current_song",
            config_entry=ma_entry,
            device_id=ma_dev.id,
            translation_key="favorite_now_playing",
        )
        btn_calls = mock_service(hass, "button", "press")

        # 1. Adding current song uses native button.press first
        assert (
            await ma_backend.async_set_favorite(
                hass,
                "media_player.ma_office",
                "library://track/10",
                target_fav=True,
                is_current_track=True,
            )
            is True
        )
        assert len(btn_calls) == 1
        assert btn_calls[0].data == {"entity_id": "button.ma_office_favorite_current_song"}

        # 2. Clearing favorite uses single-call `mass.music.set_item_favorite(uri, None)` (MA 2.11.3 #9423)
        assert (
            await ma_backend.async_set_favorite(
                hass,
                "media_player.ma_office",
                "library://track/10",
                target_fav=False,
                is_current_track=True,
            )
            is True
        )
        assert (
            await ma_backend.async_set_favorite(
                hass,
                "media_player.ma_office",
                "builtin://radio/http://media.example.com/live.mp3",
                target_fav=False,
                is_current_track=True,
                allow_now_playing_button=False,
            )
            is True
        )
        assert fav_calls == [
            ("library://track/10", None),
            ("builtin://radio/http://media.example.com/live.mp3", None),
        ]

        # 3. Native HA 2026.12 `get_queue(limit, offset)` returns `items` (int) + `queue_items` (list)
        native_q_calls: list[dict[str, Any]] = []

        async def _native_get_queue(call: Any) -> dict[str, Any]:
            native_q_calls.append(dict(call.data))
            return {
                "media_player.ma_office": {
                    "items": 42,
                    "current_index": 5,
                    "current_item": {"queue_item_id": "q5"},
                    "queue_items": [
                        {"queue_item_id": "q5", "media_item": {"name": "Basket Case", "uri": "library://track/5"}},
                        {"queue_item_id": "q6", "media_item": {"name": "She", "uri": "library://track/6"}},
                    ],
                }
            }

        mock_service(
            hass,
            "music_assistant",
            "get_queue",
            _native_get_queue,
            supports_response=SupportsResponse.ONLY,
        )
        page = await ma_backend.async_get_queue_items_page(
            hass, "media_player.ma_office", limit=50, offset=0
        )
        assert page.source == "ha_service"
        assert page.total_items == 42
        assert page.current_index == 5
        assert page.current_item_id == "q5"
        assert len(page.items) == 2
        assert native_q_calls == [{"entity_id": "media_player.ma_office", "limit": 50, "offset": 0}]

        # 4. Recently Played prefers cross-type MA playlog and falls back to native `get_library(last_played_desc)`
        recent = await ma_backend.async_get_recently_played_items(hass, ma_entry.entry_id, limit=20)
        assert recent_calls == [20]
        assert [(r["name"], r["type"]) for r in recent] == [
            ("Dookie", "album"),
            ("500 Random Tracks", "playlist"),
        ]

        # Clear `mass` -> falls back seamlessly to native `music_assistant.get_library(order_by="last_played_desc")`
        ma_entry.runtime_data = None
        lib_orders: list[tuple[str, str]] = []

        def _mock_recent_lib(call: Any) -> dict[str, Any]:
            lib_orders.append((str(call.data.get("media_type")), str(call.data.get("order_by"))))
            if call.data.get("media_type") == "album":
                return {"items": [{"name": "Insomniac", "uri": "library://album/2"}]}
            return {"items": []}

        mock_service(
            hass,
            "music_assistant",
            "get_library",
            _mock_recent_lib,
            supports_response=SupportsResponse.ONLY,
        )
        fb_recent = await ma_backend.async_get_recently_played_items(hass, ma_entry.entry_id, limit=20)
        assert [(r["name"], r["type"]) for r in fb_recent] == [("Insomniac", "album")]
        assert all(order == "last_played_desc" for _, order in lib_orders)
    finally:
        clear_ma_counterpart_cache(hass)


@pytest.mark.asyncio
async def test_b1_b2_b4_b6_b7_shuffle_and_browse_cache(
    hass: Any, setup_latter_hub: Any
) -> None:
    """End-to-end verification of B-1, B-2, B-4, B-6, B-7, Play Shuffled, and 45s TTL browse cache."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    ma_browse.clear_browse_cache(hass)
    ma_lyrics.clear_lyrics_cache(hass)
    try:
        queue_obj = SimpleNamespace(
            shuffle_enabled=False,
            repeat_mode="off",
            items=3,
            is_dynamic=False,
            current_item=SimpleNamespace(
                favorite=False,
                uri="library://track/42",
                media_item={
                    "name": "Basket Case",
                    "uri": "library://track/42",
                    "year": 1994,
                    "metadata": {"description": "Third studio album by Green Day."},
                },
                streamdetails={
                    "audio_format": {
                        "content_type": "flac",
                        "sample_rate": 44100,
                        "bit_depth": 16,
                    }
                },
            ),
        )
        mass = SimpleNamespace(
            player_queues=SimpleNamespace(get=lambda qid: queue_obj if qid == "up_office" else None),
            music=SimpleNamespace(set_item_favorite=lambda _u, _f: None),
        )
        ma_entry, _ = _seed_ma_with_player(
            hass,
            entry_id="entry_ma_e2e",
            ma_entity="media_player.ma_office",
            queue_id="up_office",
            mac=coord.device_mac,
            runtime_data=SimpleNamespace(mass=mass),
            extra_attrs={
                "volume_level": 0.44,
                "group_members": ["media_player.ma_office", "media_player.ma_kitchen"],
            },
        )
        # Seed a grouped peer speaker and a non-grouping speaker
        register_entity(
            hass,
            "media_player.ma_kitchen",
            platform="music_assistant",
            unique_id="up_kitchen",
            config_entry=ma_entry,
        )
        hass.states.async_set(
            "media_player.ma_kitchen",
            "playing",
            {
                "friendly_name": "Kitchen",
                "volume_level": 0.62,
                "supported_features": 8320575,
            },
        )
        register_entity(
            hass,
            "media_player.ma_mono",
            platform="music_assistant",
            unique_id="up_mono",
            config_entry=ma_entry,
        )
        hass.states.async_set(
            "media_player.ma_mono",
            "idle",
            {
                "friendly_name": "Mono",
                "volume_level": 0.25,
                "supported_features": 4,
            },
        )
        clear_ma_counterpart_cache(hass)

        # B-7: resolve_ma_counterpart_with_source + Studio payload expose resolved_ma_player & ma_link_source
        ent_id, link_src = resolve_ma_counterpart_with_source(hass, coord.local_speaker)
        assert ent_id == "media_player.ma_office"
        assert link_src == "mac"
        studio_payload = build_studio_state_payload(
            hass, coord, include_logs=False
        )
        assert studio_payload["live"]["resolved_ma_player"] == "media_player.ma_office"
        assert studio_payload["live"]["ma_link_source"] == "mac"

        # B-1: Album library trusts MA SQL `year` order even when HA strips `year`
        lib_calls = 0

        def _mock_lib(call: Any) -> dict[str, Any]:
            nonlocal lib_calls
            lib_calls += 1
            if (
                call.data.get("media_type") == "album"
                and call.data.get("order_by") == "year"
            ):
                return {
                    "items": [
                        {"name": "Kerplunk!", "uri": "library://album/2"},
                        {"name": "Dookie", "uri": "library://album/1"},
                        {"name": "American Idiot", "uri": "library://album/3"},
                    ]
                }
            return {"items": []}

        mock_service(
            hass,
            "music_assistant",
            "get_library",
            _mock_lib,
            supports_response=SupportsResponse.ONLY,
        )
        yr_albums = await ma_browse.async_browse_media_items(
            hass, "album", coord.local_speaker, coord.local_speaker, coord.local_speaker, album_sort="year"
        )
        assert [a["name"] for a in yr_albums] == ["Kerplunk!", "Dookie", "American Idiot"]
        assert lib_calls == 1

        # 45s TTL browse cache serves identical album request without calling get_library again
        yr_albums_cached = await ma_browse.async_browse_media_items(
            hass, "album", coord.local_speaker, coord.local_speaker, coord.local_speaker, album_sort="year"
        )
        assert yr_albums_cached == yr_albums
        assert lib_calls == 1

        # Play Shuffled (`enqueue="shuffle"`): uses native HA 2026.12 `play_media(shuffle=True)` without `shuffle_set`
        call_order: list[tuple[str, dict[str, Any]]] = []
        mock_service(
            hass,
            "media_player",
            "shuffle_set",
            lambda call: call_order.append(("shuffle_set", dict(call.data))),
        )
        mock_service(
            hass,
            "music_assistant",
            "play_media",
            lambda call: call_order.append(("play_media", dict(call.data))),
        )
        await execute_coordinator_media_command(
            coord,
            "play_slot",
            speaker=coord.local_speaker,
            media_id="library://playlist/4",
            media_type="playlist",
            enqueue="shuffle",
        )
        assert [name for name, _ in call_order] == ["play_media"]
        assert call_order[0][1] == {
            "entity_id": "media_player.ma_office",
            "media_id": "library://playlist/4",
            "media_type": "playlist",
            "enqueue": "replace",
            "shuffle": True,
        }

        # B-2: Long-press single-track Play Next inside a browsed album does NOT expand container
        coord.media.browsed_container = (
            "library://album/1",
            "album",
            frozenset({"library://track/10", "library://track/11"}),
        )
        call_order.clear()
        await execute_coordinator_media_command(
            coord,
            "play_slot",
            speaker=coord.local_speaker,
            media_id="library://track/11",
            media_type="track",
            enqueue="next",
        )
        assert call_order == [
            (
                "play_media",
                {
                    "entity_id": "media_player.ma_office",
                    "media_id": "library://track/11",
                    "media_type": "track",
                    "enqueue": "next",
                },
            )
        ]

        # B-4: Track Info includes Release + Format + Bio and omits duplicate Artist/Album
        bio_rows = await ma_lyrics.browse_track_bio(
            hass,
            ma_entry.entry_id,
            coord.local_speaker,
            "Basket Case|Green Day|Dookie",
            "",
        )
        bio_texts = [r["name"] for r in bio_rows]
        assert "Release: 1994" in bio_texts
        assert "Format: FLAC 44.1 kHz · 16-bit" in bio_texts
        assert "Third studio album by Green Day." in bio_texts
        assert not any(t.startswith(("Artist:", "Album:")) for t in bio_texts)

        # B-6: Speakers carry live volume level + group state, and rpc_slots packs level without shrinking list_slot_capacity
        spk_rows = await ma_browse.async_browse_media_items(
            hass, "speakers", coord.local_speaker, coord.local_speaker, coord.local_speaker
        )
        by_id = {r["id"]: r for r in spk_rows}
        assert by_id["media_player.ma_kitchen"]["type"] == "speaker_grouped"
        assert by_id["media_player.ma_kitchen"]["level"] == 62
        assert by_id["media_player.ma_mono"]["type"] == "speaker_nogroup"
        assert by_id["media_player.ma_mono"]["level"] == 25

        pushed: list[dict[str, Any]] = []
        mock_service(
            hass,
            "esphome",
            f"{coord.device_slug}_latter_set_slots",
            lambda call: pushed.append(dict(call.data)),
        )
        await async_push_browse_slots(
            hass, coord, mode="speakers", page=1, items=spk_rows, req_id=77
        )
        assert len(pushed) == 1
        packed_rows = json.loads(pushed[0]["slots"])
        kitchen_packed = next(r for r in packed_rows if r["id"] == "media_player.ma_kitchen")
        assert kitchen_packed["t"] == "speaker_grouped"
        assert kitchen_packed["lv"] == 62
    finally:
        clear_ma_counterpart_cache(hass)
        ma_lyrics.clear_lyrics_cache(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_ma_dashboard_tv_entities_excluded_and_non_ma_shuffle_fallback(
    hass: Any,
) -> None:
    """Exclude MA Dashboard TV entities from linking/browsing and preserve generic speaker shuffle fallback."""
    try:
        ma_entry, _ = _seed_ma_with_player(
            hass,
            entry_id="entry_ma_dash",
            ma_entity="media_player.ma_den",
            queue_id="up_den",
            mac="aa:bb:cc:dd:ee:88",
        )
        # Register a MusicAssistantDashboardPlayer (unique_id="dashboard:*" and device_class="tv")
        register_entity(
            hass,
            "media_player.ma_kitchen_dashboard",
            platform="music_assistant",
            unique_id="dashboard:kitchen_tablet",
            config_entry=ma_entry,
            original_device_class="tv",
        )
        hass.states.async_set(
            "media_player.ma_kitchen_dashboard",
            "idle",
            {"friendly_name": "Kitchen Dashboard", "device_class": "tv"},
        )
        # Also register a TV-class MA entity detected via state attribute alone
        register_entity(
            hass,
            "media_player.ma_hall_display",
            platform="music_assistant",
            unique_id="up_hall_display",
            config_entry=ma_entry,
        )
        hass.states.async_set(
            "media_player.ma_hall_display",
            "idle",
            {"friendly_name": "Hall Display", "device_class": "tv"},
        )

        # 1. `ma_player_entities`, `_ma_browse_entity`, and `_browse_speakers` exclude dashboard displays
        assert [e.entity_id for e in ma_player_entities(hass)] == ["media_player.ma_den"]
        assert ma_browse._ma_browse_entity(hass, []) == "media_player.ma_den"
        spk_rows = await ma_browse.async_browse_media_items(
            hass, "speakers", "", "", ""
        )
        assert [r["id"] for r in spk_rows] == ["media_player.ma_den"]

        # 2. Non-MA generic media_player still falls back to `media_player.shuffle_set` before `play_media`
        hass.states.async_set(
            "media_player.generic_sonos",
            "idle",
            {"friendly_name": "Generic Sonos"},
        )
        generic_calls: list[tuple[str, dict[str, Any]]] = []
        mock_service(
            hass,
            "media_player",
            "shuffle_set",
            lambda call: generic_calls.append(("shuffle_set", dict(call.data))),
        )
        mock_service(
            hass,
            "media_player",
            "play_media",
            lambda call: generic_calls.append(("play_media", dict(call.data))),
        )
        from custom_components.latter.media.tts_queue import (
            async_play_media_with_ma_fallback,
        )

        await async_play_media_with_ma_fallback(
            hass,
            "media_player.generic_sonos",
            "library://playlist/9",
            media_type="playlist",
            enqueue="replace",
            shuffle=True,
        )
        assert [name for name, _ in generic_calls] == ["shuffle_set", "play_media"]
        assert generic_calls[0][1] == {
            "entity_id": "media_player.generic_sonos",
            "shuffle": True,
        }
    finally:
        clear_ma_counterpart_cache(hass)


async def test_ma_non_speaker_guards_across_linking_repairs_curation_and_studio(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA 2.11+ dashboard/display non-speaker players are rejected across all 5 surfaces."""
    from homeassistant.helpers import area_registry as ar
    import pytest

    from custom_components.latter.areas.curation import find_area_media_entities
    from custom_components.latter.const import CONF_MA_PLAYER_ENTITY
    from custom_components.latter.media.linking import (
        _collect_tracked_ma_linking_entities,
        resolve_ma_counterpart_with_source,
    )
    from custom_components.latter.repairs import LinkMaPlayerRepairFlow
    from custom_components.latter.studio.commands import async_execute_studio_command
    from custom_components.latter.studio.domains.common import StudioCommandError
    from custom_components.latter.studio.domains.system import build_base_entity_catalog

    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    area_reg = ar.async_get(hass)
    kit = area_reg.async_get_area_by_name("Kitchen") or area_reg.async_create("Kitchen")
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_hygiene_1")

    register_entity(
        hass,
        "media_player.ma_real_spk",
        platform="music_assistant",
        unique_id="up_real_spk",
        config_entry=ma_entry,
        area_id=kit.id,
    )
    hass.states.async_set(
        "media_player.ma_real_spk", "idle", {"friendly_name": "Kitchen Speaker"}
    )
    register_entity(
        hass,
        "media_player.ma_tablet_dash",
        platform="music_assistant",
        unique_id="dashboard:kitchen_tablet",
        config_entry=ma_entry,
        area_id=kit.id,
        original_device_class="tv",
    )
    hass.states.async_set(
        "media_player.ma_tablet_dash",
        "idle",
        {"friendly_name": "Kitchen Dashboard", "device_class": "tv"},
    )
    await hass.async_block_till_done()

    try:
        assert resolve_ma_counterpart_with_source(
            hass, "media_player.ma_tablet_dash"
        ) == (None, "unmatched")
        assert resolve_ma_counterpart_with_source(
            hass, "media_player.ma_real_spk"
        ) == ("media_player.ma_real_spk", "direct")

        tracked = _collect_tracked_ma_linking_entities(hass)
        assert "media_player.ma_real_spk" in tracked
        assert "media_player.ma_tablet_dash" not in tracked

        flow = LinkMaPlayerRepairFlow(coord.subentry_id)
        flow.hass = hass
        form = await flow.async_step_pick()
        assert form["type"] == "form"
        schema_vals = list(form["data_schema"].schema.values())
        assert schema_vals[0].config.get("include_entities") == ["media_player.ma_real_spk"]

        area_media = find_area_media_entities(hass, kit.id, "")
        assert area_media["speaker"] == "media_player.ma_real_spk"
        assert area_media["remote"] == ""

        cat = build_base_entity_catalog(hass)
        assert all(item["id"] != "media_player.ma_tablet_dash" for item in cat["remotes"])
        assert all(
            item["id"] != "media_player.ma_tablet_dash" for item in cat["volume_targets"]
        )
        with pytest.raises(StudioCommandError) as exc_ma:
            await async_execute_studio_command(
                hass,
                "save_device_config",
                {"config": {CONF_MA_PLAYER_ENTITY: "media_player.ma_tablet_dash"}},
                scope="device",
                coordinator=coord,
            )
        assert exc_ma.value.code == "invalid_format"
    finally:
        clear_ma_counterpart_cache(hass)


async def test_conflicting_external_ma_player_rejected_healed_and_deduplicated(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Reject external Sendspin/MA speakers as built-in pairing, self-heal stale cross-links, and keep speaker picker deduplicated."""
    from custom_components.latter.const import CONF_DEFAULT_SPEAKER, CONF_MA_PLAYER_ENTITY
    from custom_components.latter.media.browse import async_browse_media_items
    from custom_components.latter.media.linking import (
        async_heal_coordinator_ma_links,
        compatible_ma_player_entries,
    )
    from custom_components.latter.studio.commands import async_execute_studio_command
    from custom_components.latter.studio.domains.common import StudioCommandError
    from custom_components.latter.studio.domains.system import (
        build_base_entity_catalog,
        tailor_catalog_for_coordinator,
    )

    _entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    assert coord is not None
    dev_reg = dr.async_get(hass)
    esp_dev = dev_reg.async_get(coord.esphome_device_id)
    assert esp_dev is not None
    esp_cfg_id = esp_dev.config_entry_id
    assert esp_cfg_id is not None
    esp_entry = hass.config_entries.async_get_entry(esp_cfg_id)
    assert esp_entry is not None
    esp_entry.runtime_data = SimpleNamespace(
        device_capabilities=SimpleNamespace(
            sendspin=SimpleNamespace(client_id="pl7b4a378de4f3", feature_flags=1)
        )
    )

    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_conflict_1")
    ma_builtin_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        identifiers={("music_assistant", "pl7b4a378de4f3")},
        name="Garage Assistant",
        manufacturer="Latter",
        model="Garage Assistant",
    )
    register_entity(
        hass,
        "media_player.garage_assistant",
        platform="music_assistant",
        unique_id="pl7b4a378de4f3",
        device_id=ma_builtin_dev.id,
        config_entry=ma_entry,
    )
    hass.states.async_set(
        "media_player.garage_assistant",
        "idle",
        {"friendly_name": "Garage Assistant", "mass_player_type": "player"},
    )

    ma_hifi_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        identifiers={("music_assistant", "up98f5ba9b")},
        name="Garage HiFi",
        manufacturer="sendspin-cpp",
        model="sendspin-client",
    )
    register_entity(
        hass,
        "media_player.garage_hifi",
        platform="music_assistant",
        unique_id="up98f5ba9b",
        device_id=ma_hifi_dev.id,
        config_entry=ma_entry,
    )
    hass.states.async_set(
        "media_player.garage_hifi",
        "idle",
        {"friendly_name": "Garage HiFi", "mass_player_type": "player"},
    )
    ma_entry.runtime_data = SimpleNamespace(
        mass=SimpleNamespace(
            players={
                "pl7b4a378de4f3": SimpleNamespace(
                    player_id="pl7b4a378de4f3",
                    provider="sendspin",
                    device_info=None,
                    protocols=(),
                    output_protocols=(),
                ),
                "up98f5ba9b": SimpleNamespace(
                    player_id="up98f5ba9b",
                    provider="sendspin",
                    device_info=None,
                    protocols=(),
                    output_protocols=(),
                ),
            }
        )
    )
    await hass.async_block_till_done()

    try:
        clear_ma_counterpart_cache(hass)
        # 1. Compatible MA candidates exclude conflicting external Sendspin player (`up98f5ba9b`)
        compat_ids = [e.entity_id for e in compatible_ma_player_entries(hass, coord)]
        assert "media_player.garage_assistant" in compat_ids
        assert "media_player.garage_hifi" not in compat_ids

        # 2. Studio save_device_config rejects assigning external Garage HiFi as built-in ma_player_entity
        with pytest.raises(StudioCommandError) as exc_conflict:
            await async_execute_studio_command(
                hass,
                "save_device_config",
                {"config": {CONF_MA_PLAYER_ENTITY: "media_player.garage_hifi"}},
                scope="device",
                coordinator=coord,
            )
        assert exc_conflict.value.code == "invalid_format"

        # 3. Pre-existing corrupted subentry data with conflicting ma_player_entity is ignored & self-healed
        coord.update_device_config(
            {**coord.device_data, CONF_MA_PLAYER_ENTITY: "media_player.garage_hifi"},
            bump_prefs_seq=False,
            mark_applied=True,
        )
        clear_ma_counterpart_cache(hass)
        assert resolve_ma_counterpart_with_source(hass, coord.local_speaker) == (
            "media_player.garage_assistant",
            "sendspin",
        )
        async_heal_coordinator_ma_links(hass)
        assert coord.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.garage_assistant"

        # 4. Speaker picker shows built-in speaker once (never duplicate) and keeps Garage HiFi visible
        slots = await async_browse_media_items(
            hass,
            "speakers",
            coord.local_speaker,
            coord.local_speaker,
            coord.local_speaker,
        )
        slot_ids = [s["id"] for s in slots]
        assert coord.local_speaker in slot_ids
        assert "media_player.garage_hifi" in slot_ids
        assert "media_player.garage_assistant" not in slot_ids

        # 5. Tailored Studio catalog keeps Garage HiFi in ma_speakers (Default music speaker)
        #    while filtering Garage HiFi out of ma_players (Built-in speaker pairing)
        tailored = tailor_catalog_for_coordinator(hass, build_base_entity_catalog(hass), coord)
        spk_ids = [item["id"] for item in tailored["ma_speakers"]]
        ma_ids = [item["id"] for item in tailored["ma_players"]]
        assert coord.local_speaker in spk_ids
        assert "media_player.garage_hifi" in spk_ids
        assert "media_player.garage_assistant" not in spk_ids
        assert "media_player.garage_assistant" in ma_ids
        assert "media_player.garage_hifi" not in ma_ids

        # 6. Changing default_speaker + clearing ma_player_entity together updates active_speaker cleanly
        await async_execute_studio_command(
            hass,
            "save_device_config",
            {
                "config": {
                    CONF_DEFAULT_SPEAKER: "media_player.garage_hifi",
                    CONF_MA_PLAYER_ENTITY: "",
                }
            },
            scope="device",
            coordinator=coord,
        )
        assert coord.media.active_speaker == "media_player.garage_hifi"
    finally:
        clear_ma_counterpart_cache(hass)


async def test_ma_capability_probe_degraded_repair_and_identity_tightening(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA connect-time 7-entrypoint probe, Repair creation/clearing, Studio surfacing, and strict identity matching."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None

    # 1) Without MA installed -> connected=False, not degraded, no repair issue
    rep_none = probe_ma_capabilities(hass, force=True)
    assert rep_none.connected is False
    assert rep_none.is_degraded is False
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is None

    # 2) Degraded MA client (missing private methods) -> creates Repair issue & surfaces in Studio
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_probe_entry")
    ma_entry._async_set_state(hass, ConfigEntryState.LOADED, None)
    degraded_mass = SimpleNamespace(
        players=SimpleNamespace(),
        player_queues=SimpleNamespace(),
        music=SimpleNamespace(),
    )
    ma_entry.runtime_data = SimpleNamespace(mass=degraded_mass)

    rep_deg = probe_ma_capabilities(hass, force=True)
    assert rep_deg.connected is True
    assert rep_deg.is_degraded is True
    assert set(rep_deg.degraded) == set(MA_PRIVATE_CAPABILITY_KEYS)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is not None

    studio_state = build_studio_state_payload(hass, coord, include_catalog=False)
    assert studio_state["system_info"]["ma_capabilities"]["connected"] is True
    assert len(studio_state["system_info"]["ma_capabilities"]["degraded"]) == 7

    # 3) Full healthy MA client (all 7 entrypoints present) -> clears Repair issue!
    noop = AsyncMock()
    healthy_mass = SimpleNamespace(
        players=SimpleNamespace(get=lambda _pid: None),
        player_queues=SimpleNamespace(
            get=lambda _pid: None,
            play_index=noop,
            delete_item=noop,
            move_item=noop,
        ),
        music=SimpleNamespace(
            set_item_favorite=noop,
            get_item_by_uri=noop,
            get_track=noop,
            recently_played=noop,
            get_library_tracks=noop,
            get_library_artists=noop,
            get_library_albums=noop,
        ),
        metadata=SimpleNamespace(get_track_lyrics=noop),
    )
    ma_entry.runtime_data = SimpleNamespace(mass=healthy_mass)
    rep_ok = probe_ma_capabilities(hass, force=True)
    assert rep_ok.connected is True
    assert rep_ok.is_degraded is False
    assert rep_ok.degraded == ()
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is None

    # 4) Tightened identity.py rejects freeform ESPHome device with "Latter" model name or "splatter." sw_version
    fake_esp_entry = add_mock_entry(hass, domain="esphome", entry_id="esp_impostor_1")
    impostor = register_device(
        hass,
        config_entry_id=fake_esp_entry.entry_id,
        identifiers={("esphome", "impostor_mac")},
        name="Latter Impostor",
        manufacturer="DIY",
        model="Latter Custom Board",
        sw_version="2026.12.0 (splatter.board 1.0)",
    )
    assert is_latter_compatible_esphome_device(hass, impostor) is False

    genuine_sw = register_device(
        hass,
        config_entry_id=fake_esp_entry.entry_id,
        identifiers={("esphome", "genuine_mac")},
        name="Genuine Display",
        manufacturer="Waveshare",
        model="ESP32-S3",
        sw_version="2026.12.0 (latter.pocket 0.9.0)",
    )
    assert is_latter_compatible_esphome_device(hass, genuine_sw) is True

    # 5) Transient MA runtime error creates Repair, then subsequent success auto-clears it
    failing_fav = AsyncMock(side_effect=RuntimeError("transient MA disconnect"))
    healthy_mass.music.set_item_favorite = failing_fav
    assert (
        await async_set_favorite(
            hass,
            None,
            "library://track/1",
            target_fav=True,
            is_current_track=False,
        )
        is False
    )
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is not None
    assert "item_favorite" in probe_ma_capabilities(hass).runtime_errors

    healthy_mass.music.set_item_favorite = AsyncMock()
    assert (
        await async_set_favorite(
            hass,
            None,
            "library://track/1",
            target_fav=True,
            is_current_track=False,
        )
        is True
    )
    assert probe_ma_capabilities(hass).runtime_errors == {}
    assert ir.async_get(hass).async_get_issue(DOMAIN, ma_capabilities_degraded_issue_id()) is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True
