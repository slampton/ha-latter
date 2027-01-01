"""Tests for RPC outbox framing/target pinning, remote speaker queue transfer, MA orphan healing, and cold-boot resume."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import State, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.recorder import DATA_INSTANCE as RECORDER_DATA_INSTANCE
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter.const import (
    ALL_RPC_METHODS,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_MA_PLAYER_ENTITY,
    RPC_DEVICE_HELLO,
    RPC_MEDIA_VOLUME,
    RPC_REMOTE_ACTION,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.hub_registry import get_domain_data
from custom_components.latter.identity import peek_unbound_hello_manifest
from custom_components.latter.media.commands import execute_coordinator_media_command
from custom_components.latter.media.linking import (
    async_set_ma_player_link,
    clear_ma_counterpart_cache,
    resolve_ma_counterpart_entity,
    suggest_ma_player_for,
)
from custom_components.latter.media.playback import set_coordinator_active_speaker
from custom_components.latter.media.state_payload import build_active_media_payload
from custom_components.latter.media.volume_control import VOLUME_MUTE_FLAG, VOLUME_SET_FLAG
from custom_components.latter.services import rpc_dispatcher as rpc_mod
from custom_components.latter.services.rpc_dispatcher import (
    LatterRpcDispatcher,
    async_dispatch_bound_rpc,
)
from custom_components.latter.services.rpc_receiver import (
    MAX_RPC_BYTES,
    RpcDeduplicator,
    ensure_rpc_event_excluded_from_recorder,
    parse_rpc_frame,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    fire_latter_rpc,
    get_service_calls,
    make_subentry,
    mock_service,
    register_device,
    register_entity,
    set_esphome_available,
)


async def test_rpc_event_dispatch_dedup_and_target_pinning(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any, caplog: Any
) -> None:
    """Verify native `esphome.latter_rpc` events dispatch atomically, deduplicate replays, and pin target_device."""
    entry, _sys_obj_init, _coord_a_init = await setup_latter_hub(hass)

    # Add a second device B so we can prove Device A cannot spoof target_device="panel_b"
    dev_b, mac_b = make_esphome_device(
        hass, slug="panel_b", mac="aa:bb:cc:dd:ee:99", name="Panel B", area_id="bedroom", stationary=1
    )
    sub_b = make_subentry(
        {CONF_ESPHOME_DEVICE_ID: dev_b.id, "mac": mac_b, CONF_DEVICE_SLUG: "panel_b", CONF_DEFAULT_AREA: "bedroom"},
        subentry_type=SUBENTRY_DEVICE,
        title="Panel B",
        unique_id=mac_b,
        subentry_id="sub_panel_b",
    )
    hass.config_entries.async_add_subentry(entry, sub_b)
    await hass.async_block_till_done()

    sys_obj = entry.runtime_data
    coord_a = sys_obj.coordinators["sub_pocket"]
    coord_b = sys_obj.coordinators["sub_panel_b"]

    # Register a light in kitchen so area_action can run
    register_entity(hass, "light.kitchen_ceiling", platform="hue", area_id="kitchen")
    hass.states.async_set("light.kitchen_ceiling", "off", {"friendly_name": "Kitchen Ceiling"})

    # 1. Atomic event RPC attempting to spoof target_device="panel_b" while setting active area to kitchen
    fire_latter_rpc(
        hass,
        str(coord_a.esphome_device_id),
        "a1b2",
        1,
        "set_active_area",
        {"target_device": "panel_b", "area_id": "kitchen"},
    )
    await hass.async_block_till_done()

    # Device A moved to kitchen; Device B stayed in bedroom!
    assert coord_a.presence.active_area_id == "kitchen"
    assert coord_b.presence.active_area_id == "bedroom"

    # 2. Replay of exact same (boot_id, seq) is ignored
    coord_a.presence.active_area_id = "living_room"
    fire_latter_rpc(
        hass,
        str(coord_a.esphome_device_id),
        "a1b2",
        1,
        "set_active_area",
        {"target_device": "panel_b", "area_id": "kitchen"},
    )
    await hass.async_block_till_done()
    assert coord_a.presence.active_area_id == "living_room"

    # 3. Atomic RPC frame executes area_action in active Area
    coord_a.presence.active_area_id = "kitchen"
    calls = get_service_calls(hass)
    fire_latter_rpc(
        hass,
        str(coord_a.esphome_device_id),
        "a1b2",
        2,
        "area_action",
        {"action": "turn_on", "entity_id": "light.kitchen_ceiling"},
    )
    await hass.async_block_till_done()
    if coord_a._background_tasks:
        await asyncio.gather(*list(coord_a._background_tasks))
    await hass.async_block_till_done()
    assert any(c.domain == "light" and c.service == "turn_on" for c in calls)

    # 3b. Single-frame area_action set_color passes plaintext #RRGGBB without brightness override and pushes light slots
    await coord_a.async_handle_device_hello("a1b2", None)
    await hass.async_block_till_done()
    assert coord_a.transport.is_online is True
    calls.clear()
    hass.states.async_set(
        "light.kitchen_ceiling",
        "on",
        {"friendly_name": "Kitchen Ceiling", "brightness": 128, "rgb_color": (51, 136, 255), "color_temp_kelvin": 3200},
    )
    fire_latter_rpc(
        hass,
        str(coord_a.esphome_device_id),
        "a1b2",
        3,
        "area_action",
        {
            "entity_id": "light.kitchen_ceiling",
            "action": "set_color",
            "level": "-1",
            "area_id": "kitchen",
            "code": "#3388FF",
        },
    )
    await hass.async_block_till_done()
    if coord_a._background_tasks:
        await asyncio.gather(*list(coord_a._background_tasks))
    await hass.async_block_till_done()
    light_color_calls = [
        c for c in calls if c.domain == "light" and c.service == "turn_on" and "rgb_color" in c.data
    ]
    assert len(light_color_calls) == 1
    assert light_color_calls[0].data == {
        "entity_id": "light.kitchen_ceiling",
        "rgb_color": [51, 136, 255],
    }
    slot_pushes = [
        c for c in calls if c.domain == "esphome" and c.service == "pocket_assistant_latter_set_slots"
    ]
    assert slot_pushes
    pushed_slots = json.loads(str(slot_pushes[-1].data.get("slots", "[]")))
    assert any(s.get("col") == "#3388FF" and s.get("k") == 3200 for s in pushed_slots)

    # 4. Disconnect retains `_last_pushed_proto` (same-boot delta sync);
    # silent reconnect fallback (no device_hello) clears push cache and republishes all Protocol v1 domains
    before_reconnect_idx = len(calls)
    set_esphome_available(hass, "pocket_assistant", False)
    await hass.async_block_till_done()

    # Pushing while unavailable is skipped cleanly without calling ESPHome services
    push_count_offline = len(calls)
    await coord_a.transport.async_push_dirty_proto_domains()
    assert len(calls) == push_count_offline

    set_esphome_available(hass, "pocket_assistant", True)
    await hass.async_block_till_done()
    # Reconnect fallback is deferred briefly so `device_hello` can arrive first
    from pytest_homeassistant.common import async_fire_time_changed

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    reconnected_domains = {
        c.data.get("domain")
        for c in calls[before_reconnect_idx:]
        if c.domain == "esphome" and c.service == "pocket_assistant_latter_push_v1"
    }
    assert {
        "active_media",
        "weather_forecast",
        "area_telemetry",
        "device_media_urls",
        "device_runtime_config",
        "calendar_agenda",
        "remote_catalog",
        "remote_live",
    } <= reconnected_domains

    # 5. Transient ESPHome service failure (e.g., ConnectionNotEstablishedAPIError) never poisons _last_pushed_proto
    async def _failing_push(_call: Any) -> None:
        raise HomeAssistantError("Not connected to panel_b")

    mock_service(hass, "esphome", "panel_b_latter_push_v1", _failing_push)
    coord_b.transport.last_pushed_proto.clear()
    await coord_b.transport.async_push_dirty_proto_domains()
    assert coord_b.transport.last_pushed_proto == {}

    # 6. Malformed / oversize / unauthorized service RPCs are rejected safely
    assert parse_rpc_frame("not_a_valid_frame") is None
    assert parse_rpc_frame("zzzz:1|{}") is None
    assert parse_rpc_frame("a1b2:1|" + ("x" * (MAX_RPC_BYTES + 10))) is None
    r = RpcDeduplicator()
    assert r.feed("a1b2:5|" + ("a" * (MAX_RPC_BYTES + 1))) is None

    # Disallowed admin service via bound RPC is rejected and logged
    await async_dispatch_bound_rpc(hass, coord_a, "reset_device", {})
    assert "Rejected unsupported RPC 'reset_device'" in caplog.text

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_remote_speaker_queue_transfer_spinup_hold_pause_and_empty_queue_recovery(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify queue transfer holds playing state during MA spin-up, honors immediate pause, and recovers empty queues."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # Local Sendspin speaker is playing while track metadata lives on its linked MA counterpart
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_entry_1",
        data={},
    )
    register_entity(
        hass,
        "media_player.pocket_assistant",
        platform="music_assistant",
        unique_id="ma_pocket_assistant",
        config_entry=ma_entry,
    )
    register_entity(
        hass,
        "media_player.garage_hifi",
        platform="music_assistant",
        unique_id="ma_garage_hifi",
        config_entry=ma_entry,
    )
    await async_set_ma_player_link(hass, coord, "media_player.pocket_assistant")
    hass.states.async_set(
        coord.local_speaker,
        "playing",
        {"friendly_name": "Pocket Assistant Music", "volume_level": 0.65},
    )
    hass.states.async_set(
        "media_player.pocket_assistant",
        "playing",
        {
            "friendly_name": "Pocket Assistant",
            "media_title": "Up From The Sea",
            "media_artist": "Swervedriver",
            "media_album_name": "99th Dream",
            "media_duration": 212.0,
            "media_position": 18.0,
            "media_content_id": "library://track/42",
            "media_content_type": "music",
            "entity_picture": "/api/media_player_proxy/track_42",
            "volume_level": 0.65,
        },
    )
    # Capture pre-transfer local artwork URL so we can verify speaker-scoped cache busting
    coord.domain_cache.clear("active_media")
    _, attrs_before_xfer = build_active_media_payload(coord)
    pre_xfer_art_url = attrs_before_xfer["art_url"]
    assert pre_xfer_art_url

    # Remote target speaker starts idle STILL holding its previous queue's track & artwork
    hass.states.async_set(
        "media_player.garage_hifi",
        "idle",
        {
            "friendly_name": "Garage HiFi",
            "media_title": "Old Queued Track",
            "media_artist": "Old Artist",
            "media_album_name": "Old Album",
            "entity_picture": "/api/media_player_proxy/old_queued_art",
            "volume_level": 0.50,
        },
    )

    from custom_components.latter.http.proxy_views import (
        _resolve_artwork_candidates_and_path,
    )

    set_coordinator_active_speaker(
        coord, "media_player.garage_hifi", transfer_queue=True
    )
    await hass.async_block_till_done()

    # While target speaker is still idle with its stale pre-transfer queue, payload & artwork
    # proxy must mask the stale track/art instead of leaking Old Queued Track's cover art.
    coord.domain_cache.clear("active_media")
    state_during_spinup, attrs_during_spinup = build_active_media_payload(coord)
    assert state_during_spinup == "playing"
    assert attrs_during_spinup["title"] == "Up From The Sea"
    assert attrs_during_spinup["is_local"] is False
    assert attrs_during_spinup["art_url"] == pre_xfer_art_url
    cands_spinup, pic_spinup = _resolve_artwork_candidates_and_path(hass, coord)
    assert cands_spinup[0] == coord.local_speaker
    assert pic_spinup == "/api/media_player_proxy/track_42"

    # Once target speaker starts playing the transferred track (even with identical upstream
    # entity_picture URL), art_url gets a distinct speaker-scoped digest and proxy serves target.
    hass.states.async_set(
        "media_player.garage_hifi",
        "playing",
        {
            "friendly_name": "Garage HiFi",
            "media_title": "Up From The Sea",
            "media_artist": "Swervedriver",
            "media_album_name": "99th Dream",
            "entity_picture": "/api/media_player_proxy/track_42",
            "volume_level": 0.50,
        },
    )
    coord.domain_cache.clear("active_media")
    state_post_xfer, attrs_post_xfer = build_active_media_payload(coord)
    assert state_post_xfer == "playing"
    assert attrs_post_xfer["title"] == "Up From The Sea"
    assert attrs_post_xfer["art_url"]
    assert attrs_post_xfer["art_url"] != pre_xfer_art_url
    cands_post, pic_post = _resolve_artwork_candidates_and_path(hass, coord)
    assert cands_post[0] == "media_player.garage_hifi"
    assert pic_post == "/api/media_player_proxy/track_42"

    # Re-arm spinup guard and verify Pause while spinning up still clears hold & calls media_pause
    hass.states.async_set(
        "media_player.garage_hifi",
        "idle",
        {"friendly_name": "Garage HiFi", "volume_level": 0.50},
    )
    coord.media.transfer_hold_spinup_until = time.monotonic() + 10.0

    # User taps Pause while remote speaker is still spinning up -> clears spinup hold & calls media_pause
    await execute_coordinator_media_command(coord, "pause")
    assert coord.media.transfer_hold_spinup_until == 0.0
    assert any(
        c.domain == "media_player"
        and c.service == "media_pause"
        and c.data.get("entity_id") == "media_player.garage_hifi"
        for c in get_service_calls(hass)
    )

    # Empty MA queue on media_play is caught cleanly (never raises uncaught HomeAssistantError) and falls back to play_media
    coord.media.resuming_guard_until = 0.0
    coord.media.last_media_uri = "library://album/4"
    coord.media.last_media_type = "album"

    play_media_calls: list[dict[str, Any]] = []

    def _fail_media_play(_call: Any) -> None:
        raise HomeAssistantError("The queue is empty")

    mock_service(hass, "media_player", "media_play", _fail_media_play)
    mock_service(
        hass,
        "media_player",
        "play_media",
        lambda call: play_media_calls.append(dict(call.data)),
    )
    await execute_coordinator_media_command(coord, "play")

    assert len(play_media_calls) >= 1
    assert play_media_calls[0]["media_content_id"] == "library://album/4"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_orphaned_unavailable_ma_link_self_heals_and_guards_ambiguous_twins(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify recreated `_2` MA players heal orphaned unavailable links without cross-linking identical twins."""
    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        extra_device_data={CONF_MA_PLAYER_ENTITY: "media_player.pocket_assistant"},
    )
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_entry_heal",
        data={},
    )

    ghost_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        identifiers={("music_assistant", "ghost_up1")},
        name="Pocket Assistant",
        manufacturer="Latter",
        model="pocket_assistant-board",
    )
    live_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        identifiers={("music_assistant", "live_up2")},
        name="Pocket Assistant",
        manufacturer="Latter",
        model="pocket_assistant-board",
    )
    register_entity(
        hass,
        "media_player.pocket_assistant",
        platform="music_assistant",
        unique_id="ghost_up1",
        device_id=ghost_dev.id,
        config_entry=ma_entry,
    )
    register_entity(
        hass,
        "media_player.pocket_assistant_2",
        platform="music_assistant",
        unique_id="live_up2",
        device_id=live_dev.id,
        config_entry=ma_entry,
    )
    hass.states.async_set(
        coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"}
    )
    hass.states.async_set(
        "media_player.pocket_assistant",
        "unavailable",
        {"friendly_name": "Pocket Assistant"},
    )
    # Transitioning the recreated `_2` entity online triggers live cache invalidation + subentry self-healing
    hass.states.async_set(
        "media_player.pocket_assistant_2",
        "idle",
        {"friendly_name": "Pocket Assistant"},
    )
    await hass.async_block_till_done()

    assert (
        resolve_ma_counterpart_entity(hass, coord.local_speaker)
        == "media_player.pocket_assistant_2"
    )
    assert coord.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.pocket_assistant_2"
    assert coord.media.tracked_ma_counterpart == "media_player.pocket_assistant_2"
    assert suggest_ma_player_for(hass, coord) == "media_player.pocket_assistant_2"

    ma_play_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "music_assistant",
        "play_media",
        lambda call: ma_play_calls.append(dict(call.data)),
    )
    await execute_coordinator_media_command(
        coord,
        "play_media",
        speaker=coord.local_speaker,
        media_id="library://album/2",
        media_type="album",
        enqueue="replace",
    )
    assert len(ma_play_calls) == 1
    assert ma_play_calls[0]["entity_id"] == "media_player.pocket_assistant_2"
    assert ma_play_calls[0]["media_id"] == "library://album/2"

    studio_payload = build_studio_state_payload(hass, coord)
    ma_catalog = {
        item["id"]: item["name"] for item in studio_payload["catalog"]["ma_players"]
    }
    assert ma_catalog["media_player.pocket_assistant"].endswith("(unavailable)")
    assert not ma_catalog["media_player.pocket_assistant_2"].endswith("(unavailable)")

    # Ambiguity guard: if a second ESPHome device of the exact same (manufacturer, model) exists,
    # unlinked resolution refuses to guess and raises `link_ma_player` repair instead.
    esp_twin_entry = add_mock_entry(
        hass,
        domain="esphome",
        title="Pocket Twin",
        entry_id="esp_twin_2",
        data={"device_name": "pocket_twin"},
    )
    esp_twin_dev = register_device(
        hass,
        config_entry_id=esp_twin_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:77")},
        identifiers={("esphome", "aa:bb:cc:dd:ee:77")},
        name="Pocket Twin",
        manufacturer="Latter",
        model="pocket_assistant-board",
    )
    register_entity(
        hass,
        "media_player.pocket_twin_music",
        platform="esphome",
        device_id=esp_twin_dev.id,
        config_entry=esp_twin_entry,
    )
    hass.states.async_set("media_player.pocket_twin_music", "idle", {})
    sub_twin = make_subentry(
        {
            CONF_ESPHOME_DEVICE_ID: esp_twin_dev.id,
            "mac": "aa:bb:cc:dd:ee:77",
            CONF_DEVICE_SLUG: "pocket_twin",
            CONF_DEFAULT_AREA: "bedroom",
            CONF_MA_PLAYER_ENTITY: "media_player.pocket_assistant",
        },
        subentry_type=SUBENTRY_DEVICE,
        title="Pocket Twin",
        unique_id="aa:bb:cc:dd:ee:77",
        subentry_id="sub_twin",
    )
    hass.config_entries.async_add_subentry(entry, sub_twin)
    await hass.async_block_till_done()
    clear_ma_counterpart_cache(hass)

    assert resolve_ma_counterpart_entity(hass, "media_player.pocket_twin_music") is None
    issue_reg = ir.async_get(hass)
    assert any("link_ma_player_sub_twin" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_idle_play_resumes_displayed_track_via_ma_library_when_uri_missing(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify tapping Play on an idle speaker with empty MA queue and empty last_media_uri resumes by title + artist."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_entry_lib",
        data={},
    )
    register_entity(
        hass,
        "media_player.pocket_assistant_2",
        platform="music_assistant",
        unique_id="live_ma_2",
        config_entry=ma_entry,
    )
    hass.states.async_set(
        coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"}
    )
    hass.states.async_set(
        "media_player.pocket_assistant_2", "idle", {"friendly_name": "Pocket Assistant"}
    )
    await async_set_ma_player_link(hass, coord, "media_player.pocket_assistant_2")

    coord.media.local_needs_cold_resume = False
    coord.media.resuming_guard_until = 0.0
    coord.media.last_media_uri = ""
    coord.media.last_media_title = "Up From The Sea"
    coord.media.last_media_artist = "Swervedriver"
    coord.media.last_media_type = "track"

    ma_play_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        lambda _call: {"media_player.pocket_assistant_2": {"current_item": None}},
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        lambda _call: {
            "items": [
                {
                    "name": "Up From The Sea",
                    "artist_str": "Swervedriver",
                    "uri": "library://track/99",
                }
            ]
        },
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "music_assistant",
        "play_media",
        lambda call: ma_play_calls.append(dict(call.data)),
    )

    def _fail_media_play(_call: Any) -> None:
        raise HomeAssistantError("Queue is empty")

    mock_service(hass, "media_player", "media_play", _fail_media_play)
    await execute_coordinator_media_command(coord, "play")

    assert len(ma_play_calls) == 1
    assert ma_play_calls[0]["entity_id"] == "media_player.pocket_assistant_2"
    assert ma_play_calls[0]["media_id"] == "library://track/99"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_cold_boot_resume_and_album_drilldown_preserve_remaining_tracks_and_ignore_tts(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify cold-boot Play preserves remaining album tracks, album track drilldown queues the album tail, and TTS never pollutes last_media_uri."""
    _ = monkeypatch
    entry, sys_obj, coord = await setup_latter_hub(hass)
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_entry_album_tail",
        data={},
    )
    if hasattr(ma_entry, "mock_state"):
        ma_entry.mock_state(hass, ConfigEntryState.LOADED)
    register_entity(
        hass,
        "media_player.pocket_assistant_ma",
        platform="music_assistant",
        unique_id="live_ma_tail",
        config_entry=ma_entry,
    )
    hass.states.async_set(
        coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"}
    )
    hass.states.async_set(
        "media_player.pocket_assistant_ma",
        "paused",
        {
            "friendly_name": "Pocket Assistant",
            "media_title": "Up From The Sea",
            "media_artist": "Swervedriver",
            "media_album_name": "99th Dream",
            "media_content_id": "library://track/42",
            "media_duration": 215.0,
        },
    )
    await async_set_ma_player_link(hass, coord, "media_player.pocket_assistant_ma")
    await hass.async_block_till_done()

    # 1. Voice Assistant TTS stream on local ESPHome media_player must NEVER overwrite last_media_uri
    assert coord.media.last_media_uri == "library://track/42"
    hass.states.async_set(
        coord.local_speaker,
        "playing",
        {
            "friendly_name": "Pocket Assistant Music",
            "media_content_id": "http://10.0.20.10/api/tts_proxy/6v3JLHVdy6kXxeopWCRxaQ.flac",
            "media_duration": 1.4,
        },
    )
    await hass.async_block_till_done()
    assert coord.media.last_media_uri == "library://track/42"
    assert coord.media.last_media_duration == 215.0

    hass.states.async_set(
        coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"}
    )
    hass.states.async_set(
        "media_player.pocket_assistant_ma",
        "idle",
        {"friendly_name": "Pocket Assistant"},
    )
    await hass.async_block_till_done()

    album_children = [
        {
            "title": "99th Dream",
            "media_content_id": "library://track/41",
            "media_content_type": "track",
        },
        {
            "title": "Up From The Sea",
            "media_content_id": "library://track/42",
            "media_content_type": "track",
        },
        {
            "title": "She Weaves A Tender Trap",
            "media_content_id": "library://track/43",
            "media_content_type": "track",
        },
        {
            "title": "These Times",
            "media_content_id": "library://track/44",
            "media_content_type": "track",
        },
    ]
    ma_play_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        lambda _call: {
            "media_player.pocket_assistant_ma": {
                "current_item": {
                    "media_item": {
                        "uri": "library://track/42",
                        "album": {"uri": "library://album/4", "name": "99th Dream"},
                    }
                },
                "next_item": {"media_item": {"uri": "library://track/43"}},
                "elapsed_time": 0.0,
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        lambda _call: {"items": [{"name": "99th Dream", "uri": "library://album/4"}]},
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "media_player",
        "browse_media",
        lambda _call: {
            "media_player.pocket_assistant_ma": {
                "title": "99th Dream",
                "children": album_children,
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "music_assistant",
        "play_media",
        lambda call: ma_play_calls.append(dict(call.data)),
    )

    # 2. Cold-boot Play where Sendspin Noise handshake flips local speaker to playing on event bus:
    # must NOT invoke play_media or clobber the existing Music Assistant queue.
    async def _flip_playing_shortly() -> None:
        await asyncio.sleep(0)
        hass.states.async_set(coord.local_speaker, "playing", {})

    coord.media.local_needs_cold_resume = True
    coord.media.resuming_guard_until = 0.0
    flip_task = asyncio.create_task(_flip_playing_shortly())
    await execute_coordinator_media_command(coord, "play")
    await flip_task
    assert ma_play_calls == []
    assert coord.media.local_needs_cold_resume is False

    # 3. Cold-boot Play when media_play raises empty-queue error: uses native start_item on album URI
    hass.states.async_set(coord.local_speaker, "idle", {})
    coord.media.local_needs_cold_resume = True
    coord.media.resuming_guard_until = 0.0

    def _fail_media_play(_call: Any) -> None:
        raise HomeAssistantError("Queue is empty")

    mock_service(hass, "media_player", "media_play", _fail_media_play)
    await execute_coordinator_media_command(coord, "play")

    assert len(ma_play_calls) == 1
    assert ma_play_calls[0]["media_id"] == "library://album/4"
    assert ma_play_calls[0]["media_type"] == "album"
    assert ma_play_calls[0]["start_item"] == "library://track/42"
    assert ma_play_calls[0]["enqueue"] == "replace"

    # 4. Drilling into album_tracks via music_browse and tapping track 2 uses native start_item (B-2)
    ma_play_calls.clear()
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "music_browse",
        {
            "req_id": 1,
            "mode": "album_tracks",
            "page": 1,
            "page_size": 5,
            "search": "library://album/4",
            "speaker": coord.local_speaker,
        },
    )
    await execute_coordinator_media_command(
        coord,
        "play_media",
        speaker=coord.local_speaker,
        media_id="library://track/42",
        media_type="track",
        enqueue="replace",
    )
    assert len(ma_play_calls) == 1
    assert ma_play_calls[0]["media_id"] == "library://album/4"
    assert ma_play_calls[0]["media_type"] == "album"
    assert ma_play_calls[0]["start_item"] == "library://track/42"
    assert ma_play_calls[0]["enqueue"] == "replace"

    # PC-20/HS-26: static handler dispatch table covers every method in ALL_RPC_METHODS
    assert set(LatterRpcDispatcher._RPC_HANDLERS) == set(ALL_RPC_METHODS)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_receiver_event_dedup_and_recorder_exclusion(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify native `esphome.latter_rpc` deduplicates `(boot_id, seq)` without foreign entity mutations."""
    from types import SimpleNamespace

    from homeassistant.helpers.recorder import DATA_INSTANCE as RECORDER_DATA_INSTANCE

    from custom_components.latter.services.rpc_receiver import (
        ensure_rpc_event_excluded_from_recorder,
    )
    from tests.helpers import fire_latter_rpc

    fake_recorder = SimpleNamespace(exclude_event_types=set())
    hass.data[RECORDER_DATA_INSTANCE] = fake_recorder

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert ensure_rpc_event_excluded_from_recorder(hass) is True
    assert "esphome.latter_rpc" in fake_recorder.exclude_event_types

    register_entity(
        hass,
        "light.living_lamp",
        platform="hue",
        config_entry_id="entry_hue_bridge",
        area_id="living_room",
    )
    hass.states.async_set("light.living_lamp", "off", {"friendly_name": "Living Lamp"})
    calls = get_service_calls(hass)
    calls.clear()

    # First emission of (b00742, seq=17) dispatches once
    fire_latter_rpc(
        hass,
        str(coord.esphome_device_id),
        "b00742",
        17,
        "area_action",
        {"entity_id": "light.living_lamp", "action": "toggle"},
    )
    await hass.async_block_till_done()
    assert len([c for c in calls if c.domain == "light"]) == 1

    # Re-emitting (b00742, seq=17) is ignored by RpcDeduplicator
    fire_latter_rpc(
        hass,
        str(coord.esphome_device_id),
        "b00742",
        17,
        "area_action",
        {"entity_id": "light.living_lamp", "action": "toggle"},
    )
    await hass.async_block_till_done()
    assert len([c for c in calls if c.domain == "light"]) == 1

    # Emitting (b00742, seq=18) dispatches normally!
    fire_latter_rpc(
        hass,
        str(coord.esphome_device_id),
        "b00742",
        18,
        "area_action",
        {"entity_id": "light.living_lamp", "action": "toggle"},
    )
    await hass.async_block_till_done()
    light_calls = [c for c in calls if c.domain == "light"]
    assert len(light_calls) == 2
    assert light_calls[-1].service == "toggle"
    assert light_calls[-1].data == {"entity_id": "light.living_lamp"}
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_event_keys_unbound_lru_and_fallback_availability(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-1] strict event key validation, 32-entry unbound hello cache, and fallback availability."""
    fake_rec = SimpleNamespace(exclude_event_types=set())
    hass.data[RECORDER_DATA_INSTANCE] = fake_rec

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert ensure_rpc_event_excluded_from_recorder(hass) is True
    assert "esphome.latter_rpc" in fake_rec.exclude_event_types

    # Events missing required `device_id` or `p` keys are silently ignored; extra HA metadata keys remain forward-compatible
    orig_area = coord.presence.active_area_id
    spoof_body = json.dumps(
        {"s": "set_active_area", "d": {"area_id": "kitchen"}}, separators=(",", ":")
    )
    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"device_id": str(coord.esphome_device_id)},
    )
    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"p": f"abcd0001:1|{spoof_body}"},
    )
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == orig_area

    hass.bus.async_fire(
        "esphome.latter_rpc",
        {
            "device_id": str(coord.esphome_device_id),
            "p": f"abcd0001:1|{spoof_body}",
            "device_name": "pocket_assistant",
        },
    )
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "kitchen"
    coord.async_set_active_area(orig_area, sync_device_registry=False)

    # Unbound `device_hello` LRU cache stays bounded to 32 entries
    for idx in range(36):
        dev_id = f"unbound_dev_{idx:02d}"
        manifest = {
            "v": 2,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
            "minor": idx,
        }
        fire_latter_rpc(
            hass,
            dev_id,
            "cafe0001",
            1,
            RPC_DEVICE_HELLO,
            {"boot_id": "cafe0001", "manifest": manifest},
        )
    await hass.async_block_till_done()
    cache = get_domain_data(hass).unbound_hello_manifests
    assert len(cache) == 32
    assert peek_unbound_hello_manifest(hass, "unbound_dev_00") == {}
    assert peek_unbound_hello_manifest(hass, "unbound_dev_35").get("w") == 466

    # Unloaded/missing ESPHome `runtime_data` is treated as unavailable (`HS-15`, no entity suffix probe)
    esp_entry = hass.config_entries.async_get_entry(f"esp_entry_{coord.device_slug}")
    assert esp_entry is not None
    orig_rt = esp_entry.runtime_data
    try:
        esp_entry.runtime_data = None
        assert coord.transport.rpc_receiver is not None
        coord.transport.rpc_receiver.rebind()
        assert coord.is_transport_unavailable() is True
        esp_entry.runtime_data = SimpleNamespace(available=True)
        assert coord.is_transport_unavailable() is False
    finally:
        esp_entry.runtime_data = orig_rt

    assert await hass.config_entries.async_unload(entry.entry_id) is True


def _make_unit_rpc_coord(*, active_speaker: str = "media_player.avr", vol_target: str = "") -> SimpleNamespace:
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
    coord = _make_unit_rpc_coord()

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
    coord = _make_unit_rpc_coord()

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
            _make_unit_rpc_coord(active_speaker=""),
            RPC_MEDIA_VOLUME,
            {"action": "set", "volume_level": 50},
        )
        vol_mock.assert_not_awaited()

        await dispatcher.async_dispatch(
            _make_unit_rpc_coord(active_speaker="media_player.tv", vol_target="media_player.avr"),
            RPC_MEDIA_VOLUME,
            {"action": "set", "volume_level": 68},
        )
        vol_mock.assert_awaited_with(
            hass, "media_player.avr", "set", volume_pct=68.0, serialize=True
        )

        await dispatcher.async_dispatch(
            _make_unit_rpc_coord(active_speaker="media_player.tv"),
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
