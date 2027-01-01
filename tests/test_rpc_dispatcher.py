"""Tests for RPC framing/dedup/target pinning, slots, calendar, remotes, media/MA/Sendspin, and intercom."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
import json
import logging
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import State, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.helpers.recorder import DATA_INSTANCE as RECORDER_DATA_INSTANCE
from homeassistant.util import dt as dt_util
import pytest

from custom_components.latter.areas.actions import async_execute_area_action
from custom_components.latter.config_flow import _apply_onboarding_profile_and_defaults
from custom_components.latter.const import (
    ALL_RPC_METHODS,
    CONF_CALENDAR_ENTITIES,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_CUSTOM_COLORS,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_DOCK_ITEMS,
    CONF_ESPHOME_DEVICE_ID,
    CONF_HOME_CATEGORIES,
    CONF_MA_PLAYER_ENTITY,
    CONF_REMOTES_LIST,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
    CONF_VOLUME_OVERRIDES,
    DOMAIN,
    RPC_AREA_ACTION,
    RPC_AREA_BROWSE,
    RPC_CALENDAR_CREATE_EVENT,
    RPC_CALENDAR_DELETE_EVENT,
    RPC_CALENDAR_FETCH,
    RPC_DEVICE_HELLO,
    RPC_INTERCOM_CALL,
    RPC_MEDIA_COMMAND,
    RPC_MEDIA_VOLUME,
    RPC_MUSIC_BROWSE,
    RPC_REMOTE_ACTION,
    RPC_SAVE_CUSTOM_COLOR,
    RPC_SET_ACTIVE_SPEAKER,
    SERVICE_SET_ACTIVE_SPEAKER,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.http.proxy_views import (
    _resolve_artwork_candidates_and_path,
)
from custom_components.latter.hub_registry import get_domain_data, get_global_config
from custom_components.latter.identity import peek_unbound_hello_manifest
from custom_components.latter.media import (
    linking as linking_mod,
    lyrics as _lyrics_mod,
    state_payload as state_payload_mod,
)
from custom_components.latter.media.browse import clear_browse_cache
from custom_components.latter.media.commands import execute_coordinator_media_command
from custom_components.latter.media.linking import (
    async_heal_coordinator_ma_links,
    async_set_ma_player_link,
    clear_ma_counterpart_cache,
    resolve_ma_counterpart_entity,
    suggest_ma_player_for,
)
from custom_components.latter.media.playback import set_coordinator_active_speaker
from custom_components.latter.media.state_payload import build_active_media_payload
from custom_components.latter.media.volume_control import (
    VOLUME_MUTE_FLAG,
    VOLUME_SET_FLAG,
    VOLUME_STEP_FLAG,
    async_execute_volume_action,
)
from custom_components.latter.protocol_codec import (
    parse_bool,
    parse_int,
    parse_opt_float,
)
from custom_components.latter.repairs_keys import slot_push_failing_issue_id
from custom_components.latter.services import rpc_dispatcher as rpc_mod
from custom_components.latter.services.rpc_dispatcher import (
    LatterRpcDispatcher,
    async_dispatch_bound_rpc,
    get_rpc_dispatcher,
)
from custom_components.latter.services.rpc_receiver import (
    DEDUP_HISTORY_LIMIT,
    MAX_RPC_BYTES,
    RpcDeduplicator,
    ensure_rpc_event_excluded_from_recorder,
    parse_rpc_frame,
)
from custom_components.latter.services.rpc_slots import (
    _is_calendar_deletable,
    _is_calendar_writable,
    _pack_browse_slot_rows,
    _parse_calendar_event_window,
    _parse_speaker_list,
    async_execute_calendar_create_event,
    async_execute_calendar_delete_event,
    async_push_browse_slots,
)
from custom_components.latter.site_runtime import get_site_runtime
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    ensure_area,
    fire_latter_rpc,
    get_service_calls,
    make_subentry,
    mock_service,
    register_device,
    register_entity,
    set_esphome_available,
)
from tests.helpers.ha_setup import add_device_subentry


def test_rpc_slots_parsers_and_receiver_frame_reassembler_edge_cases() -> None:
    """Exercise rpc_slots scalar/window parsers and rpc_receiver header/envelope/size/dedup edges."""
    assert parse_bool(None, default=True) is True
    assert parse_bool(None, default=False) is False
    assert parse_bool(True) is True
    assert parse_bool(0) is False
    assert parse_bool(2.5) is True
    for truthy in ("true", "TRUE", "1", "yes", "on", " Yes "):
        assert parse_bool(truthy, default=False) is True
    for falsy in ("false", "0", "no", "off", "", "   "):
        assert parse_bool(falsy, default=True) is False
    assert parse_bool("unrecognized", default=True) is True
    assert parse_bool("unrecognized", default=False) is False

    assert parse_int(None, 4) == 4
    assert parse_int(True, 4) == 4
    assert parse_int("   ", 7) == 7
    assert parse_int("42", 0) == 42
    assert parse_int("3.9", 0) == 3
    assert parse_int("inf", 5) == 5
    assert parse_int("nan", 5) == 5
    assert parse_int("not-a-number", 9) == 9

    assert parse_opt_float(None) is None
    assert parse_opt_float(False) is None
    assert parse_opt_float("   ") is None
    assert parse_opt_float("not-a-float") is None
    assert parse_opt_float("nan") is None
    assert parse_opt_float("inf") is None
    assert parse_opt_float("12.5") == 12.5

    assert _parse_speaker_list([" media_player.a ", "", "media_player.b"]) == [
        "media_player.a",
        "media_player.b",
    ]
    assert _parse_speaker_list(("media_player.x", " ")) == ["media_player.x"]
    assert _parse_speaker_list("media_player.one, , media_player.two ") == [
        "media_player.one",
        "media_player.two",
    ]
    assert _parse_speaker_list(None) == []

    all_day_flag, sd, ed = _parse_calendar_event_window(
        {"all_day": True, "start_date": "2026-11-20", "end_date": "2026-11-20"}
    )
    assert all_day_flag is True
    assert sd == date(2026, 11, 20)
    assert ed == date(2026, 11, 21)

    timed_flag, start_dt, end_dt = _parse_calendar_event_window(
        {
            "all_day": False,
            "start_date_time": "2026-11-20 14:00:00",
            "end_date_time": "2026-11-20 13:00:00",
        }
    )
    assert timed_flag is False
    assert isinstance(start_dt, datetime)
    assert isinstance(end_dt, datetime)
    assert end_dt - start_dt == timedelta(minutes=60)

    rows = _pack_browse_slot_rows(
        [
            {
                "name": "Track One",
                "id": "library://track/1",
                "type": "track",
                "active": True,
                "queue_item_id": "qi_1",
                "is_current": True,
            }
        ],
        "active_queue",
        include_levels=False,
    )
    assert rows == [
        {
            "n": "Track One",
            "id": "library://track/1",
            "t": "track",
            "a": 1,
            "qid": "qi_1",
            "cur": 1,
        }
    ]

    light_rows = _pack_browse_slot_rows(
        [
            {
                "name": "Desk Lamp",
                "id": "light.desk_lamp",
                "type": "light",
                "active": True,
                "level": 65,
                "color_hex": "#3388FF",
                "kelvin": 2700,
                "caps": 15,
                "min_kelvin": 2200,
                "max_kelvin": 6500,
            },
            {
                "name": "Warm Lamp",
                "id": "light.warm_lamp",
                "type": "light",
                "active": True,
                "level": 80,
                "kelvin": 2700,
            },
            {
                "name": "Accent Light",
                "id": "light.accent_light",
                "type": "light",
                "active": False,
                "level": 0,
            },
        ],
        "entities",
        include_levels=True,
    )
    assert light_rows == [
        {
            "n": "Desk Lamp",
            "id": "light.desk_lamp",
            "t": "light",
            "a": 1,
            "lv": 65,
            "col": "#3388FF",
            "k": 2700,
            "caps": 15,
            "mk": 2200,
            "xk": 6500,
        },
        {
            "n": "Warm Lamp",
            "id": "light.warm_lamp",
            "t": "light",
            "a": 1,
            "lv": 80,
            "k": 2700,
        },
        {
            "n": "Accent Light",
            "id": "light.accent_light",
            "t": "light",
            "a": 0,
            "lv": 0,
        },
    ]

    area_rows = _pack_browse_slot_rows(
        [
            {
                "name": "Garage",
                "id": "garage",
                "type": "area",
                "active": True,
                "level": -1,
                "icon": "mdi:garage",
                "subtitle": "71° · 2 on",
            }
        ],
        "areas",
        include_levels=False,
    )
    assert area_rows == [
        {
            "n": "Garage",
            "id": "garage",
            "t": "area",
            "a": 1,
            "i": "mdi:garage",
            "sub": "71° · 2 on",
        }
    ]


def test_rpc_receiver_frame_parser_and_deduplicator_limits() -> None:
    """Exercise `parse_rpc_frame` header/size guards and `RpcDeduplicator` boot rollover & LRU eviction."""
    for bad_frame in (
        "not_a_valid_frame",
        "onlyone|{}",
        "a1b2:notint|{}",
        "a1b2:1:1/1|{}",
        "zzzz:1|{}",
        "a1b2:0|{}",
        "a1b2:1|" + ("x" * (MAX_RPC_BYTES + 10)),
    ):
        assert parse_rpc_frame(bad_frame) is None

    dedup = RpcDeduplicator()
    assert dedup.feed("a1b2:1|{bad_json") is None
    assert dedup.feed("a1b2:2|[1,2,3]") is None
    assert dedup.feed('a1b2:3|{"s":""}') is None
    assert dedup.feed('a1b2:4|{"s":"caf\u00e9"}') is None
    assert dedup.feed("a1b2:5|" + ("a" * (MAX_RPC_BYTES + 1))) is None
    assert dedup.feed('a1b2:6|{"s":"device_hello"}') == ("device_hello", {})
    assert dedup.feed('a1b2:7|{"s":"device_hello","d":["bad"]}') is None

    assert dedup.feed('c0de:1|{"s":"device_hello"}') == ("device_hello", {})
    assert dedup._last_boot_id == "c0de"
    assert list(dedup._completed.keys()) == [("c0de", 1)]

    for seq in range(2, DEDUP_HISTORY_LIMIT + 6):
        assert dedup.feed(f'c0de:{seq}|{{"s":"device_hello"}}') == ("device_hello", {})
    assert len(dedup._completed) == DEDUP_HISTORY_LIMIT
    assert ("c0de", 1) not in dedup._completed
    assert ("c0de", DEDUP_HISTORY_LIMIT + 5) in dedup._completed


async def test_rpc_dispatcher_standalone_singletons_and_calendar_feature_defaults(
    hass: Any,
) -> None:
    """Verify domain-level fallback singletons without a hub and calendar feature defaults."""
    disp_a = get_rpc_dispatcher(hass)
    disp_b = get_rpc_dispatcher(hass)
    assert isinstance(disp_a, LatterRpcDispatcher)
    assert disp_a is disp_b
    assert get_domain_data(hass).rpc_dispatcher is disp_a

    hass.states.async_set("calendar.unadorned", "off", {"friendly_name": "Unadorned"})
    assert _is_calendar_writable(hass, "calendar.unadorned") is True
    assert _is_calendar_deletable(hass, "calendar.unadorned") is True
    assert _is_calendar_writable(hass, "calendar.nonexistent") is True
    assert _is_calendar_deletable(hass, "calendar.nonexistent") is True


async def test_rpc_event_dispatch_dedup_and_target_pinning(
    hass: Any, setup_latter_hub: Any, caplog: Any
) -> None:
    """Verify native `esphome.latter_rpc` events dispatch atomically, deduplicate replays, and pin target_device."""
    entry, _sys_obj, coord_a = await setup_latter_hub(hass)
    _dev_b, coord_b = await add_device_subentry(
        hass,
        entry,
        slug="panel_b",
        mac="aa:bb:cc:dd:ee:99",
        area_id="bedroom",
        stationary=1,
        subentry_id="sub_panel_b",
    )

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

    # 3. Atomic RPC frame executes area_action in active Area + set_color pushes col/k slots without brightness override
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

    await coord_a.prefs.async_handle_device_hello("a1b2", None)
    await hass.async_block_till_done()
    assert coord_a.transport.is_online is True
    calls.clear()
    hass.states.async_set(
        "light.kitchen_ceiling",
        "on",
        {
            "friendly_name": "Kitchen Ceiling",
            "brightness": 128,
            "rgb_color": (51, 136, 255),
            "color_temp_kelvin": 3200,
        },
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

    # 4. Offline push skip + silent reconnect fallback republishes all 8 Protocol v1 domains
    before_reconnect_idx = len(calls)
    set_esphome_available(hass, "pocket_assistant", False)
    await hass.async_block_till_done()

    push_count_offline = len(calls)
    await coord_a.transport.async_push_dirty_proto_domains()
    assert len(calls) == push_count_offline

    set_esphome_available(hass, "pocket_assistant", True)
    await hass.async_block_till_done()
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

    # 5. Transient ESPHome service failure never poisons last_pushed_proto; disallowed RPC is rejected
    async def _failing_push(_call: Any) -> None:
        raise HomeAssistantError("Not connected to panel_b")

    mock_service(hass, "esphome", "panel_b_latter_push_v1", _failing_push)
    coord_b.transport.last_pushed_proto.clear()
    await coord_b.transport.async_push_dirty_proto_domains()
    assert coord_b.transport.last_pushed_proto == {}

    await async_dispatch_bound_rpc(hass, coord_a, "reset_device", {})
    assert "Rejected unsupported RPC 'reset_device'" in caplog.text

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_receiver_dedup_recorder_dispatch_error_and_availability(
    hass: Any, setup_latter_hub: Any, caplog: Any
) -> None:
    """Verify recorder exclusion, `(boot_id, seq)` dedup, dispatch error logging, and HS-15 runtime_data availability."""
    fake_rec = SimpleNamespace(exclude_event_types=set())
    hass.data[RECORDER_DATA_INSTANCE] = fake_rec

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert ensure_rpc_event_excluded_from_recorder(hass) is True
    assert "esphome.latter_rpc" in fake_rec.exclude_event_types

    receiver = coord.transport.rpc_receiver
    dev_id = str(coord.esphome_device_id)
    assert receiver is not None
    assert get_domain_data(hass).rpc_receivers_by_esphome_id.get(dev_id) is receiver

    # 1. Deduplication across (boot_id, seq) without foreign entity mutations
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

    # First emission of (b00742, seq=17) dispatches once; duplicate seq=17 is ignored; seq=18 dispatches
    fire_latter_rpc(
        hass, dev_id, "b00742", 17, "area_action", {"entity_id": "light.living_lamp", "action": "toggle"}
    )
    await hass.async_block_till_done()
    assert len([c for c in calls if c.domain == "light"]) == 1

    fire_latter_rpc(
        hass, dev_id, "b00742", 17, "area_action", {"entity_id": "light.living_lamp", "action": "toggle"}
    )
    await hass.async_block_till_done()
    assert len([c for c in calls if c.domain == "light"]) == 1

    fire_latter_rpc(
        hass, dev_id, "b00742", 18, "area_action", {"entity_id": "light.living_lamp", "action": "toggle"}
    )
    await hass.async_block_till_done()
    light_calls = [c for c in calls if c.domain == "light"]
    assert len(light_calls) == 2
    assert light_calls[-1].service == "toggle"
    assert light_calls[-1].data == {"entity_id": "light.living_lamp"}

    # 2. Dispatch error inside _async_safe_dispatch logs warning cleanly
    with caplog.at_level(logging.WARNING):
        fire_latter_rpc(hass, dev_id, "d00d", 1, "save_custom_color", {"hex_color": "#ZZZZZZ"})
        await hass.async_block_till_done()
    assert "Bound RPC 'save_custom_color' from device 'pocket_assistant' failed:" in caplog.text

    # 3. Missing ESPHome runtime_data is treated as unavailable (HS-15; no fallback entity probes)
    esp_entry = hass.config_entries.async_get_entry(f"esp_entry_{coord.device_slug}")
    assert esp_entry is not None
    orig_rt = esp_entry.runtime_data
    try:
        esp_entry.runtime_data = None
        receiver.rebind()
        assert receiver.is_device_unavailable() is True
        assert coord.transport.is_transport_unavailable() is True

        esp_entry.runtime_data = orig_rt
        assert receiver.is_device_unavailable() is False
        assert coord.transport.is_transport_unavailable() is False
        fire_latter_rpc(hass, dev_id, "d00d", 2, "display_state", {"power_state": 0})
        await hass.async_block_till_done()
    finally:
        esp_entry.runtime_data = orig_rt

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_event_keys_and_unbound_hello_lru(hass: Any, setup_latter_hub: Any) -> None:
    """Verify [B-1] strict event key validation (`device_id` & `p`) and 32-entry unbound `device_hello` LRU."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    dev_id = str(coord.esphome_device_id)

    # Events missing required `device_id` or `p` are ignored; extra metadata keys remain forward-compatible
    orig_area = coord.presence.active_area_id
    spoof_body = json.dumps({"s": "set_active_area", "d": {"area_id": "kitchen"}}, separators=(",", ":"))
    hass.bus.async_fire("esphome.latter_rpc", {"device_id": dev_id})
    hass.bus.async_fire("esphome.latter_rpc", {"p": f"abcd0001:1|{spoof_body}"})
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == orig_area

    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"device_id": dev_id, "p": f"abcd0001:1|{spoof_body}", "device_name": "pocket_assistant"},
    )
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "kitchen"
    coord.presence.set_active_area(orig_area, sync_device_registry=False)

    # Unbound `device_hello` LRU cache stays bounded to 32 entries
    for idx in range(36):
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
            f"unbound_dev_{idx:02d}",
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

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_slots_push_failures_recovery_and_headless_skip(
    hass: Any, setup_latter_hub: Any, caplog: Any
) -> None:
    """Verify slot-push failure counting, rate-limited warnings, Repairs creation/cleanup, and missing service skip."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)
    issue_id = slot_push_failing_issue_id(coord.subentry_id)
    sample_items = [{"name": "Blue Train", "id": "library://album/1", "type": "album"}]

    def _fail_slots(_call: Any) -> None:
        raise RuntimeError("esphome transport disconnected")

    mock_service(hass, "esphome", "pocket_assistant_latter_set_slots", _fail_slots)

    with caplog.at_level(logging.WARNING):
        for attempt in range(1, 6):
            await async_push_browse_slots(hass, coord, "albums", page=1, items=sample_items)
            assert get_domain_data(hass).slot_push_failures[coord.subentry_id] == attempt

    warn_msgs = [
        rec.message
        for rec in caplog.records
        if "Failed to push pocket_assistant_latter_set_slots slots" in rec.message
    ]
    assert len(warn_msgs) == 1
    assert (DOMAIN, issue_id) in issue_reg.issues

    pushed_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_set_slots",
        lambda call: pushed_calls.append(dict(call.data)),
    )
    await async_push_browse_slots(hass, coord, "albums", page=1, items=sample_items)
    assert coord.subentry_id not in get_domain_data(hass).slot_push_failures
    assert (DOMAIN, issue_id) not in issue_reg.issues
    assert len(pushed_calls) == 1

    hass.services.async_remove("esphome", "pocket_assistant_latter_set_slots")
    await async_push_browse_slots(hass, coord, "albums", page=1, items=sample_items)
    assert len(pushed_calls) == 1
    mock_service(hass, "esphome", "pocket_assistant_latter_set_slots")

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_slots_calendar_window_clamping_and_push_resilience(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify calendar window defaults, far-future end clamp, 180-day ceiling, and missing/failing push service tolerance."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    today = dt_util.now().date()

    cal_view_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_set_calendar_view",
        lambda call: cal_view_calls.append(dict(call.data)),
    )
    await coord.transport.async_push_calendar_window(req_id=1)
    assert coord.transport.last_cal_window == (
        today - timedelta(days=35),
        today + timedelta(days=62),
    )

    far_start = today + timedelta(days=200)
    await coord.transport.async_push_calendar_window(
        req_id=2, start_date_raw=far_start.isoformat(), end_date_raw=""
    )
    assert coord.transport.last_cal_window == (far_start, far_start + timedelta(days=62))

    await coord.transport.async_push_calendar_window(
        req_id=3, start_date_raw="2026-01-01", end_date_raw="2027-01-01"
    )
    assert coord.transport.last_cal_window == (
        date(2026, 1, 1),
        date(2026, 1, 1) + timedelta(days=180),
    )
    assert len(cal_view_calls) >= 3

    def _fail_cal_view(_call: Any) -> None:
        raise RuntimeError("calendar view push failed")

    mock_service(hass, "esphome", "pocket_assistant_latter_set_calendar_view", _fail_cal_view)
    await coord.transport.async_push_calendar_window(req_id=4)

    hass.services.async_remove("esphome", "pocket_assistant_latter_set_calendar_view")
    await coord.transport.async_push_calendar_window(req_id=5)
    mock_service(hass, "esphome", "pocket_assistant_latter_set_calendar_view")

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_calendar_crud_rrule_delete_and_hub_refresh(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise read-only calendar rejection, timed/all-day create, rrule validation, delete, and window expansion."""
    entry, sys_obj, coord = await setup_latter_hub(hass)

    # 1. Read-only rejection and no-writable-calendar early return
    hass.states.async_set(
        "calendar.readonly_feed",
        "off",
        {"friendly_name": "Readonly", "supported_features": 0},
    )
    get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.readonly_feed"]
    with pytest.raises(ServiceValidationError) as exc_ro:
        await async_execute_calendar_create_event(
            hass,
            coord,
            {"calendar_entity": "calendar.readonly_feed", "summary": "Blocked"},
        )
    assert exc_ro.value.translation_key == "not_supported"
    await async_execute_calendar_create_event(hass, coord, {"summary": "Skipped"})

    # 4. Writable/deletable calendars: timed + all-day service-call create, rrule validation, entity create & delete
    hass.states.async_set(
        "calendar.site_schedule",
        "off",
        {"friendly_name": "Site Schedule", "supported_features": 3},
    )
    hass.states.async_set(
        "calendar.personal",
        "off",
        {"friendly_name": "Personal", "supported_features": 1},
    )
    get_global_config(hass)[CONF_CALENDAR_ENTITIES] = [
        "calendar.readonly_feed",
        "calendar.site_schedule",
        "calendar.personal",
    ]
    mock_service(
        hass,
        "calendar",
        "get_events",
        lambda _call: {
            "calendar.site_schedule": {
                "events": [
                    {
                        "summary": "Standup",
                        "start": "2026-11-18T09:00:00-08:00",
                        "end": "2026-11-18T09:30:00-08:00",
                        "location": "Downtown HQ",
                        "uid": "evt-1",
                    }
                ]
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    created_svc_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "calendar",
        "create_event",
        lambda call: created_svc_calls.append(dict(call.data)),
    )

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_CALENDAR_FETCH,
        {"mode": "window", "start_date": "2026-11-01", "end_date": "2026-11-30", "days": 30},
    )
    await async_execute_calendar_create_event(
        hass,
        coord,
        {
            "summary": "Quarterly Sync",
            "start_date_time": "2026-11-22 10:00:00",
            "end_date_time": "2026-11-22 11:00:00",
            "location": "Main Hall",
        },
    )
    assert len(created_svc_calls) == 1
    assert created_svc_calls[0]["entity_id"] == "calendar.site_schedule"
    assert str(created_svc_calls[0]["start_date_time"]).startswith("2026-11-22T10:00:00")
    assert str(created_svc_calls[0]["end_date_time"]).startswith("2026-11-22T11:00:00")
    assert created_svc_calls[0]["location"] == "Main Hall"

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_CALENDAR_CREATE_EVENT,
        {
            "calendar_entity": "calendar.personal",
            "summary": "Trip",
            "all_day": True,
            "start_date": "2026-11-20",
            "end_date": "2026-11-21",
        },
    )
    assert len(created_svc_calls) == 2

    with pytest.raises(ServiceValidationError) as exc_rr:
        await async_execute_calendar_create_event(
            hass,
            coord,
            {
                "calendar_entity": "calendar.site_schedule",
                "summary": "Bad Recurrence",
                "rrule": "EVERY_TUESDAY",
            },
        )
    assert exc_rr.value.translation_key == "not_supported"

    entity_created: list[dict[str, Any]] = []
    deleted_events: list[tuple[str, Any, Any]] = []

    class _CalEntityStub:
        async def async_create_event(self, **kwargs: Any) -> None:
            entity_created.append(kwargs)

        async def async_delete_event(
            self,
            uid: str,
            recurrence_id: str | None = None,
            recurrence_range: str | None = None,
        ) -> None:
            deleted_events.append((uid, recurrence_id, recurrence_range))

    class _CalComponentStub:
        def get_entity(self, eid: str) -> Any:
            return _CalEntityStub() if eid == "calendar.site_schedule" else None

    hass.data["calendar"] = _CalComponentStub()
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_CALENDAR_CREATE_EVENT,
        {
            "calendar_entity": "calendar.site_schedule",
            "summary": "Weekly Standup",
            "rrule": "FREQ=WEEKLY",
            "location": "Studio B",
            "start_date_time": "2026-11-23 09:00:00",
            "end_date_time": "2026-11-23 09:30:00",
        },
    )
    assert len(entity_created) == 1
    assert entity_created[0]["rrule"] == "FREQ=WEEKLY"
    assert entity_created[0]["location"] == "Studio B"

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_CALENDAR_DELETE_EVENT,
        {
            "calendar_entity": "calendar.site_schedule",
            "uid": "evt-1",
            "recurrence_id": "20261118T170000Z",
        },
    )
    assert deleted_events == [("evt-1", "20261118T170000Z", None)]

    # Delete validation errors (non-deletable calendar, empty uid, missing entity delete method)
    hass.data.pop("calendar", None)
    for bad_del in (
        {"calendar_entity": "calendar.readonly_feed", "uid": "evt-1"},
        {"calendar_entity": "calendar.site_schedule", "uid": ""},
        {"calendar_entity": "calendar.site_schedule", "uid": "evt-99"},
    ):
        with pytest.raises(ServiceValidationError) as exc_del:
            await async_execute_calendar_delete_event(hass, coord, bad_del)
        assert exc_del.value.translation_key == "not_supported"

    # 5. Post-create window expansion + periodic/config-change hub calendar refresh
    cal_view_after: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_set_calendar_view",
        lambda call: cal_view_after.append(dict(call.data)),
    )
    coord.transport.last_cal_window = (date(2026, 11, 1), date(2026, 12, 1))
    await async_execute_calendar_create_event(
        hass,
        coord,
        {
            "calendar_entity": "calendar.site_schedule",
            "summary": "Spring Planning",
            "rrule": "FREQ=MONTHLY",
            "start_date": "2027-02-15",
            "end_date": "2027-02-16",
        },
    )
    assert coord.transport.last_cal_window is not None
    assert coord.transport.last_cal_window[0] <= date(2027, 2, 15) <= coord.transport.last_cal_window[1]
    assert len(cal_view_after) >= 1

    cal_view_after.clear()
    await sys_obj.async_refresh_calendar_agenda(coalesce=False)
    assert len(cal_view_after) >= 1

    cal_view_after.clear()
    get_global_config(hass)[CONF_CALENDAR_ENTITIES] = ["calendar.site_schedule"]
    await sys_obj.async_refresh_calendar_agenda(coalesce=True)
    assert len(cal_view_after) >= 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_dispatcher_media_browse_area_and_palette_edges(
    hass: Any, setup_latter_hub: Any, caplog: Any
) -> None:
    """Exercise rpc_dispatcher branches across device_hello, speaker/remote/volume, queue/lyrics, area, and palettes."""
    clear_browse_cache(hass)
    entry, sys_obj, coord = await setup_latter_hub(hass)
    dispatcher = sys_obj.rpc_dispatcher

    # 1. device_hello contract version warning & set_active_speaker RPC (non-empty and empty entity_id)
    with caplog.at_level(logging.WARNING):
        await dispatcher.async_dispatch(
            coord,
            RPC_DEVICE_HELLO,
            {"contract": 2, "boot_id": "boot_v2", "manifest": {}},
        )
    assert "unsupported Protocol contract 2" in caplog.text

    hass.states.async_set("media_player.office_speaker", "idle", {"friendly_name": "Office Speaker"})
    await dispatcher.async_dispatch(
        coord,
        RPC_SET_ACTIVE_SPEAKER,
        {"entity_id": "media_player.office_speaker", "transfer_queue": "false"},
    )
    assert coord.media.active_speaker == "media_player.office_speaker"
    await dispatcher.async_dispatch(coord, RPC_SET_ACTIVE_SPEAKER, {"entity_id": ""})
    assert coord.media.active_speaker == "media_player.office_speaker"

    # 2. remote_action hold_secs clamping (> 5.0 -> 5.0) & media_volume empty speaker / negative level
    remote_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "remote",
        "send_command",
        lambda call: remote_calls.append(dict(call.data)),
    )
    rem_ent = register_entity(
        hass,
        "remote.studio_tv",
        platform="androidtv_remote",
        area_id="living_room",
    )
    hass.states.async_set(rem_ent.entity_id, "on", {"friendly_name": "Studio TV"})
    get_global_config(hass)[CONF_REMOTES_LIST] = [rem_ent.entity_id]
    coord.presence.set_active_area("living_room")
    await dispatcher.async_dispatch(
        coord,
        RPC_REMOTE_ACTION,
        {"slot": 1, "action": "long_press", "command": "select", "hold_secs": 12.0},
    )
    await hass.async_block_till_done()
    assert {
        "entity_id": rem_ent.entity_id,
        "command": "DPAD_CENTER",
        "hold_secs": 5.0,
    } in remote_calls

    prev_spk = coord.media.active_speaker
    coord.media.active_speaker = ""
    await dispatcher.async_dispatch(coord, RPC_MEDIA_VOLUME, {"action": "up"})
    coord.media.active_speaker = prev_spk
    vol_up_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "media_player",
        "volume_up",
        lambda call: vol_up_calls.append(dict(call.data)),
    )
    hass.states.async_set(
        coord.media.active_speaker,
        "playing",
        {"volume_level": 0.4, "supported_features": 1024},
    )
    await dispatcher.async_dispatch(coord, RPC_MEDIA_VOLUME, {"action": "up", "volume_level": -10})
    await hass.async_block_till_done()
    assert len(vol_up_calls) == 1

    # 3. music_browse: _resolve_active_queue_total edges, active_queue offset fallback, and lyrics_fetch mode
    assert dispatcher._resolve_active_queue_total("", []) is None
    assert dispatcher._resolve_active_queue_total("media_player.unlinked", [{"id": "1"}]) is None

    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_q_entry",
        data={},
    )
    if hasattr(ma_entry, "mock_state"):
        ma_entry.mock_state(hass, ConfigEntryState.LOADED)
    ma_entry.runtime_data = SimpleNamespace(
        mass=SimpleNamespace(player_queues=SimpleNamespace(get=lambda _qid: None))
    )
    ma_q_ent = register_entity(
        hass,
        "media_player.pocket_ma_queue",
        platform="music_assistant",
        unique_id="ma_q_uid",
        config_entry=ma_entry,
    )
    hass.states.async_set(ma_q_ent.entity_id, "playing", {"friendly_name": "Pocket MA"})
    mock_service(
        hass,
        "music_assistant",
        "get_queue",
        lambda call: {
            ma_q_ent.entity_id: {
                "queue_id": "ma_q_uid",
                "items": 3,
                "queue_items": (
                    []
                    if int(call.data.get("offset") or 0) > 0
                    else [
                        {
                            "queue_item_id": f"qi_{idx}",
                            "media_item": {"name": f"Track {idx}", "uri": f"library://track/{idx}"},
                        }
                        for idx in (1, 2, 3)
                    ]
                ),
            }
        },
        supports_response=SupportsResponse.ONLY,
    )
    await async_set_ma_player_link(hass, coord, ma_q_ent.entity_id)
    coord.media.active_speaker = coord.local_speaker
    clear_ma_counterpart_cache(hass)

    get_domain_data(hass).ma_queue_counts[ma_q_ent.entity_id] = 10
    assert dispatcher._resolve_active_queue_total(coord.local_speaker, [{"id": "t1"}]) is None

    slot_pushes: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_set_slots",
        lambda call: slot_pushes.append(dict(call.data)),
    )
    await dispatcher.async_dispatch(
        coord,
        RPC_MUSIC_BROWSE,
        {"req_id": 7, "mode": "active_queue", "page": 11, "page_size": 5},
    )
    assert any(p.get("mode") == "active_queue" and "Track 1" in str(p.get("slots", "")) for p in slot_pushes)

    lyric_pushes: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_set_music_lyrics",
        lambda call: lyric_pushes.append(dict(call.data)),
    )
    await dispatcher.async_dispatch(coord, RPC_MUSIC_BROWSE, {"mode": "lyrics_fetch", "search": "Blue Train"})
    assert coord.media.lyrics_watch_active is True
    assert len(lyric_pushes) >= 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_dispatcher_area_calendar_fallback_palette_and_recovery_edges(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise empty-Area browse, area_action switching, calendar_fetch fallback, palettes, and dispatcher recovery."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    dispatcher = sys_obj.rpc_dispatcher
    slot_pushes: list[dict[str, Any]] = []
    mock_service(
        hass,
        "esphome",
        "pocket_assistant_latter_set_slots",
        lambda call: slot_pushes.append(dict(call.data)),
    )

    # 1. area_browse empty Area, area_action active_area switch + empty entity_id, calendar_fetch fallback
    ensure_area(hass, "Patio", area_id="patio")
    await dispatcher.async_dispatch(coord, RPC_AREA_BROWSE, {"mode": "entities", "area_id": "patio"})
    assert any(p.get("mode") == "area_empty" for p in slot_pushes)

    light_ent = register_entity(hass, "light.kitchen_spot", platform="hue", area_id="kitchen")
    hass.states.async_set(light_ent.entity_id, "off", {"friendly_name": "Kitchen Spot"})
    coord.presence.set_active_area("living_room")
    await dispatcher.async_dispatch(
        coord,
        RPC_AREA_ACTION,
        {"area_id": "kitchen", "entity_id": light_ent.entity_id, "action": "toggle"},
    )
    assert coord.presence.active_area_id == "kitchen"
    await hass.async_block_till_done()

    calls_before_empty = len(get_service_calls(hass))
    await dispatcher.async_dispatch(coord, RPC_AREA_ACTION, {"entity_id": "", "action": "toggle"})
    assert not any(c.domain == "light" for c in get_service_calls(hass)[calls_before_empty:])

    with (
        patch.object(rpc_mod, "get_latter_system", return_value=None),
        patch.object(
            coord.domain_cache,
            "async_refresh_calendar_agenda",
            wraps=coord.domain_cache.async_refresh_calendar_agenda,
        ) as refresh_spy,
    ):
        await dispatcher.async_dispatch(coord, RPC_CALENDAR_FETCH, {"req_id": 12, "days": 14})
        refresh_spy.assert_awaited_once_with(days=30, exclude_subentry_id=coord.subentry_id)

    # 2. save_custom_color: hex normalization, invalid_hex_color translation, and duplicate deduplication
    await dispatcher.async_dispatch(coord, RPC_SAVE_CUSTOM_COLOR, {"hex_color": "33AAFF", "name": "Ocean"})
    assert coord.device_data.get("theme_color_hex") == "#33AAFF"

    with pytest.raises(ServiceValidationError) as exc_hex:
        await dispatcher.async_dispatch(coord, RPC_SAVE_CUSTOM_COLOR, {"hex_color": "#ZZZZZZ"})
    assert exc_hex.value.translation_domain == DOMAIN
    assert exc_hex.value.translation_key == "invalid_hex_color"

    await dispatcher.async_dispatch(coord, RPC_SAVE_CUSTOM_COLOR, {"hex_color": "#445566"})
    await dispatcher.async_dispatch(coord, RPC_SAVE_CUSTOM_COLOR, {"hex_color": "#445566"})
    colors = get_global_config(hass).get(CONF_CUSTOM_COLORS)
    assert isinstance(colors, list)
    assert [c for c in colors if c.get("hex") == "#445566"] == [
        {"name": "Custom (#445566)", "hex": "#445566"}
    ]

    # 3. get_rpc_dispatcher recreation and defensive synthetic_unhandled fallback
    sys_obj.rpc_dispatcher = "corrupted"
    recreated = get_rpc_dispatcher(hass)
    assert isinstance(recreated, LatterRpcDispatcher)
    assert sys_obj.rpc_dispatcher is recreated

    with patch.object(
        rpc_mod,
        "ALL_RPC_METHODS",
        (*ALL_RPC_METHODS, "synthetic_unhandled"),
    ):
        assert await recreated.async_dispatch(coord, "synthetic_unhandled", {}) is None

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_area_action_device_allowlist_and_kiosk_area_lock(hass: Any, setup_latter_hub: Any) -> None:
    """Verify per-Device entity allowlist branches (shortcuts, camera unlock, Home Hub) and kiosk_area_only lock."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    dispatcher = get_rpc_dispatcher(hass)
    calls = get_service_calls(hass)
    mock_service(hass, "switch", "turn_on", lambda _c: None)
    mock_service(hass, "climate", "turn_on", lambda _c: None)
    mock_service(hass, "vacuum", "start", lambda _c: None)

    register_entity(hass, "switch.secret_office", platform="test", area_id="office")
    hass.states.async_set("switch.secret_office", "off")
    hass.states.async_set("switch.gate_strike", "off")
    hass.states.async_set("climate.hall_hvac", "heat")
    hass.states.async_set("vacuum.downstairs", "docked")

    with pytest.raises(ServiceValidationError):
        await dispatcher._rpc_area_action(coord, {"entity_id": "switch.secret_office", "action": "turn_on"})

    global_cfg = get_global_config(hass)
    global_cfg[CONF_CAMERA_ENTITIES] = ["camera.gate"]
    global_cfg[CONF_CAMERA_CONFIGS] = {"camera.gate": {"unlock_entity": "switch.gate_strike"}}
    global_cfg[CONF_THERMOSTAT_ENTITIES] = ["climate.hall_hvac"]
    global_cfg[CONF_VACUUM_ENTITIES] = ["vacuum.downstairs"]
    async with coord.config_lock:
        coord.prefs.update_device_config(
            {
                **coord.device_data,
                "security_pin_policy": "allow",
                CONF_HOME_CATEGORIES: "thermostat,vacuum",
                CONF_DOCK_ITEMS: [
                    {"kind": "entity", "target": "switch.secret_office"},
                    {"kind": "route", "target": "app:home_hub"},
                ],
                "kiosk_area_only": True,
            },
            mark_applied=True,
        )

    for ent, act in (
        ("switch.secret_office", "turn_on"),
        ("switch.gate_strike", "turn_on"),
        ("climate.hall_hvac", "turn_on"),
        ("vacuum.downstairs", "start"),
    ):
        await dispatcher._rpc_area_action(coord, {"entity_id": ent, "action": act})
    assert any(c.domain == "vacuum" and c.service == "start" for c in calls)

    with pytest.raises(ServiceValidationError):
        await dispatcher._rpc_set_active_area(coord, {"area_id": "kitchen"})
    with pytest.raises(ServiceValidationError):
        await dispatcher._rpc_area_action(
            coord,
            {"area_id": "kitchen", "entity_id": "switch.secret_office", "action": "turn_on"},
        )
    await dispatcher._rpc_area_browse(coord, {"mode": "entities", "area_id": "kitchen"})
    assert coord.presence.active_area_id != "kitchen"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_all_domain_services_ma_link_and_browse_lru(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise 64-entry lyrics LRU, MA linking, device_hello, media container fallback, volume override, and browse."""
    clear_browse_cache(hass)
    cache_dict = get_site_runtime(hass).lyrics_bio_cache
    for i in range(80):
        _lyrics_mod.cache_put(hass, f"song_{i}", {"lines": [f"Line {i}"]})
    assert len(cache_dict) == 64
    assert "song_0" not in cache_dict
    assert "song_79" in cache_dict

    entry, sys_obj, coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)
    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_entry", data={}
    )

    ma_unlinked_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        identifiers={("music_assistant", "other_spk")},
        name="Pocket Assistant",
        manufacturer="Latter",
    )
    register_entity(
        hass,
        "media_player.pocket_assistant_ma_wrong",
        platform="music_assistant",
        device_id=ma_unlinked_dev.id,
        config_entry=ma_entry,
    )
    hass.states.async_set(
        "media_player.pocket_assistant_ma_wrong",
        "idle",
        {"mass_player_type": "player", "friendly_name": "Wrong MA"},
    )
    clear_ma_counterpart_cache(hass)
    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) is None
    assert any("link_ma_player" in k[1] for k in issue_reg.issues)

    ma_true_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:01")},
        identifiers={("music_assistant", "aa:bb:cc:dd:ee:01")},
        name="Pocket Sendspin",
        manufacturer="Latter",
    )
    register_entity(
        hass,
        "media_player.pocket_sendspin",
        platform="music_assistant",
        device_id=ma_true_dev.id,
        config_entry=ma_entry,
        area_id="living_room",
    )
    hass.states.async_set(
        "media_player.pocket_sendspin",
        "playing",
        {
            "mass_player_type": "player",
            "volume_level": 0.4,
            "media_title": "Blue Train",
            "media_artist": "John Coltrane",
            "friendly_name": "Pocket Sendspin",
        },
    )
    clear_ma_counterpart_cache(hass)
    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) == "media_player.pocket_sendspin"

    calls_log: list[tuple[str, str, dict[str, Any]]] = []
    for dom, svcs in {
        "media_player": (
            "media_play_pause",
            "media_play",
            "media_pause",
            "media_next_track",
            "media_previous_track",
            "media_seek",
            "volume_set",
            "volume_up",
            "volume_down",
            "volume_mute",
            "shuffle_set",
            "repeat_set",
            "play_media",
            "media_stop",
            "join",
            "unjoin",
            "toggle",
        ),
        "number": ("set_value",),
    }.items():
        for s in svcs:
            mock_service(
                hass,
                dom,
                s,
                lambda call, d=dom, sv=s: calls_log.append((d, sv, dict(call.data))),
            )

    def _ma_play_media(call: Any) -> None:
        calls_log.append(("music_assistant", "play_media", dict(call.data)))
        if call.data.get("media_id") == "library://album/42":
            raise RuntimeError("Container play failed")

    mock_service(hass, "music_assistant", "play_media", _ma_play_media)
    mock_service(
        hass,
        "music_assistant",
        "transfer_queue",
        lambda call: calls_log.append(("music_assistant", "transfer_queue", dict(call.data))),
    )
    mock_service(
        hass,
        "music_assistant",
        "get_library",
        lambda call: {
            "items": [
                {
                    "uri": "library://track/101",
                    "name": "Blue Train",
                    "artists": [{"name": "John Coltrane"}],
                    "media_type": str(call.data.get("media_type") or "track"),
                }
            ]
        },
        supports_response=SupportsResponse.ONLY,
    )
    mock_service(
        hass,
        "music_assistant",
        "search",
        lambda _call: {
            "tracks": [
                {"uri": "library://track/202", "name": "Giant Steps", "artists": [{"name": "Coltrane"}]}
            ]
        },
        supports_response=SupportsResponse.OPTIONAL,
    )
    mock_service(
        hass,
        "media_player",
        "browse_media",
        lambda _call: {
            "title": "Blue Train",
            "children": [
                {
                    "title": "1. Blue Train",
                    "media_content_id": "library://track/101",
                    "media_content_type": "track",
                }
            ],
        },
        supports_response=SupportsResponse.ONLY,
    )

    manifest = json.dumps(
        {
            "v": 2,
            "contract": 1,
            "board": "pocket_board",
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "stationary": 0,
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
            "beacon": {
                "uuid": "E2C56DB5-DFFB-48D2-B060-D0F5A71096E1",
                "major": 1,
                "minor": 2,
            },
        }
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_DEVICE_HELLO,
        {"contract": 1, "boot_id": "boot_abc", "manifest": manifest},
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_ACTIVE_SPEAKER,
        {
            "target_device": coord.device_slug,
            "entity_id": "media_player.pocket_sendspin",
            "transfer_queue": True,
        },
        blocking=True,
    )
    for cmd_extra in (
        {"command": "play"},
        {"command": "pause"},
        {"command": "next"},
        {"command": "previous"},
        {"command": "seek", "seek_position": 42.5},
        {"command": "shuffle", "enqueue": "true"},
        {"command": "repeat", "enqueue": "all"},
        {"command": "play_media", "media_id": "library://album/42", "media_type": "album"},
    ):
        await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_MEDIA_COMMAND, cmd_extra)
    await hass.async_block_till_done()

    hass.states.async_set("number.avr_volume", "40", {"min": 0, "max": 100, "step": 5})
    get_global_config(hass)[CONF_VOLUME_OVERRIDES] = [
        {"speaker": coord.media.active_speaker, "target": "number.avr_volume"}
    ]
    for vol_act in ("up", "down", "set", "mute"):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_MEDIA_VOLUME,
            {"action": vol_act, "volume_level": 60},
        )
    await hass.async_block_till_done()
    assert ("number", "set_value") in {(d, s) for d, s, _ in calls_log}

    for browse_mode in ("speakers", "playlists", "albums", "artists", "tracks", "radio", "search"):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_MUSIC_BROWSE,
            {"mode": browse_mode, "search": "Coltrane"},
        )
    await hass.async_block_till_done()

    register_entity(hass, "light.kitchen_island", platform="hue", area_id="kitchen")
    hass.states.async_set("light.kitchen_island", "on", {"brightness": 200})
    for area_mode in ("areas", "home", "entities"):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_BROWSE,
            {"mode": area_mode, "area_id": "kitchen"},
        )
    await hass.async_block_till_done()

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_AREA_ACTION,
        {"entity_id": "light.kitchen_island", "action": "set_level", "level": 50},
    )
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_remote_long_press_android_apple_and_firetv_adb(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise Android TV short/long_press, Apple TV InputAction.Hold >= 1.0s, and Fire TV ADB fallback."""
    entry, sys_obj, coord = await setup_latter_hub(hass)

    calls_log: list[tuple[str, str, dict[str, Any]]] = []
    for dom, svcs in {
        "remote": ("send_command", "toggle"),
        "androidtv": ("adb_command",),
    }.items():
        for s in svcs:
            mock_service(
                hass,
                dom,
                s,
                lambda call, d=dom, sv=s: calls_log.append((d, sv, dict(call.data))),
            )

    register_entity(hass, "remote.shield_tv", platform="androidtv_remote", area_id="kitchen")
    register_entity(hass, "remote.lounge_atv", platform="apple_tv", area_id="kitchen")
    register_entity(hass, "media_player.bedroom_fire_tv", platform="firetv", area_id="kitchen")
    hass.states.async_set("remote.shield_tv", "on", {"friendly_name": "Shield TV"})
    hass.states.async_set("remote.lounge_atv", "on", {"friendly_name": "Apple TV"})
    hass.states.async_set("media_player.bedroom_fire_tv", "on", {"friendly_name": "Fire TV"})
    get_global_config(hass)[CONF_REMOTES_LIST] = [
        "remote.shield_tv",
        "remote.lounge_atv",
        "media_player.bedroom_fire_tv",
    ]
    coord.presence.set_active_area("kitchen")

    for slot_idx, rem_act, rem_cmd in (
        (1, "command", "up"),
        (1, "command", "select"),
        (1, "long_press", "select"),
        (1, "toggle", "power"),
        (2, "long_press", "select"),
        (2, "long_press", "back"),
        (2, "long_press", "home"),
        (3, "long_press", "select"),
    ):
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_REMOTE_ACTION,
            {"slot": slot_idx, "action": rem_act, "command": rem_cmd},
        )
    await hass.async_block_till_done()

    remote_send_calls = [d for dom, svc, d in calls_log if (dom, svc) == ("remote", "send_command")]
    for expected_remote in (
        {"entity_id": "remote.shield_tv", "command": "DPAD_CENTER"},
        {"entity_id": "remote.shield_tv", "command": "DPAD_CENTER", "hold_secs": 0.6},
        {"entity_id": "remote.lounge_atv", "command": "select", "hold_secs": 0.6},
        {"entity_id": "remote.lounge_atv", "command": "menu", "hold_secs": 0.6},
        {"entity_id": "remote.lounge_atv", "command": "home_hold", "hold_secs": 1.0},
    ):
        assert expected_remote in remote_send_calls

    adb_calls = [d for dom, svc, d in calls_log if (dom, svc) == ("androidtv", "adb_command")]
    assert {
        "entity_id": "media_player.bedroom_fire_tv",
        "command": "input keyevent --longpress 23",
    } in adb_calls

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_intercom_call_doorbell_lifecycle_and_retired_actions(hass: Any, setup_latter_hub: Any) -> None:
    """Exercise full two-way doorbell `intercom_call` lifecycle and reject retired legacy verbs."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    mock_service(hass, "tts", "speak", lambda _call: None)

    db_dev = register_device(
        hass,
        config_entry_id="entry_db_rbac",
        entry_domain="unifiprotect",
        identifiers={("unifiprotect", "front_rbac")},
        name="Front Doorbell",
    )
    register_entity(
        hass,
        "camera.front",
        platform="unifiprotect",
        device_id=db_dev.id,
        config_entry_id="entry_db_rbac",
    )
    register_entity(
        hass,
        "media_player.front_speaker",
        platform="unifiprotect",
        device_id=db_dev.id,
        config_entry_id="entry_db_rbac",
    )
    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.front"]
    hass.states.async_set("camera.front", "streaming", {"friendly_name": "Front"})
    hass.states.async_set("media_player.front_speaker", "idle", {"volume_level": 0.2})

    async def _idle_rx(self_b: Any, _cmd: Any) -> None:
        await self_b._stop_event.wait()

    with (
        patch(
            "custom_components.latter.intercom.doorbell_bridge.DoorbellBridge._async_get_camera_stream_url",
            return_value="rtsp://10.0.0.10/front",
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
        for ic_act, expected_status in (
            ("listen_doorbell", "active"),
            ("call_doorbell", "active"),
            ("mute", "ok"),
            ("unmute", "ok"),
            ("ptt_start", "ok"),
            ("ptt_stop", "ok"),
            ("quick_reply", "ok"),
            ("hangup", "ended"),
        ):
            res_ic = await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                RPC_INTERCOM_CALL,
                {
                    "action": ic_act,
                    "camera_entity": "camera.front",
                    "noise_reduction": "light",
                    "message": "Leave it on the mat",
                    "aec_available": True,
                },
            )
            assert res_ic["status"] == expected_status

    for dead_act in ("listen_start", "talk_message", "listen_stop", "select_camera"):
        with pytest.raises(ServiceValidationError):
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                RPC_INTERCOM_CALL,
                {"action": dead_act, "camera_entity": "camera.front"},
            )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_volume_supported_features_and_remote_fallback(hass: Any, setup_latter_hub: Any) -> None:
    """Verify HA 2026.10+ VOLUME_SET/VOLUME_STEP/VOLUME_MUTE gating (webostv ARC, Spotify, remote fallback)."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    coord.presence.active_area_id = "living_room"

    calls_log: list[tuple[str, str, dict[str, Any]]] = []
    for dom, svcs in (
        ("media_player", ("volume_set", "volume_up", "volume_down", "volume_mute")),
        ("remote", ("send_command",)),
    ):
        for s in svcs:
            mock_service(
                hass,
                dom,
                s,
                lambda call, d=dom, sv=s: calls_log.append((d, sv, dict(call.data))),
            )

    # 1. LG webOS ARC soundbar: exposes numeric volume_level, supports STEP + MUTE, omits VOLUME_SET
    hass.states.async_set(
        "media_player.lg_arc_tv",
        "on",
        {
            "friendly_name": "LG OLED TV",
            "volume_level": 0.31,
            "is_volume_muted": False,
            "supported_features": VOLUME_MUTE_FLAG | VOLUME_STEP_FLAG,
        },
    )
    assert await async_execute_volume_action(hass, "media_player.lg_arc_tv", "up", volume_level=41) is True
    await async_execute_area_action(hass, "media_player.lg_arc_tv", "step_down")
    assert await async_execute_volume_action(hass, "media_player.lg_arc_tv", "set", volume_level=50) is False
    await async_execute_area_action(hass, "media_player.lg_arc_tv", "set_level", level=50)
    await hass.async_block_till_done()

    assert calls_log == [
        ("media_player", "volume_up", {"entity_id": "media_player.lg_arc_tv"}),
        ("media_player", "volume_down", {"entity_id": "media_player.lg_arc_tv"}),
    ]
    calls_log.clear()

    # 2. Spotify / fixed line-out device: exposes volume_level=1.0 with zero volume flags
    hass.states.async_set(
        "media_player.spotify_fixed",
        "playing",
        {"friendly_name": "Spotify Fixed", "volume_level": 1.0, "supported_features": 0},
    )
    for act, lvl in (("set", 60.0), ("up", 70.0), ("down", 50.0), ("mute", None)):
        assert (
            await async_execute_volume_action(hass, "media_player.spotify_fixed", act, volume_level=lvl)
            is False
        )
    await hass.async_block_till_done()
    assert calls_log == []

    # 3. Paired TV remote + line-out media_player on the same DeviceEntry falls back to remote.send_command
    tv_dev = register_device(
        hass,
        config_entry_id=entry.entry_id,
        entry_domain=DOMAIN,
        identifiers={("androidtv_remote", "shield_lineout")},
        name="Living Room Shield",
        manufacturer="Latter",
        area_id="living_room",
    )
    register_entity(
        hass,
        "media_player.shield_lineout",
        platform="androidtv_remote",
        device_id=tv_dev.id,
        area_id="living_room",
    )
    register_entity(
        hass,
        "remote.shield_lineout",
        platform="androidtv_remote",
        device_id=tv_dev.id,
        area_id="living_room",
    )
    hass.states.async_set(
        "media_player.shield_lineout",
        "playing",
        {"friendly_name": "Living Room Shield", "volume_level": 1.0, "supported_features": 0},
    )
    hass.states.async_set("remote.shield_lineout", "on", {"friendly_name": "Living Room Shield"})
    get_global_config(hass)[CONF_REMOTES_LIST] = ["media_player.shield_lineout"]

    await sys_obj.rpc_dispatcher.async_dispatch(coord, RPC_REMOTE_ACTION, {"slot": 1, "action": "volume_up"})
    await hass.async_block_till_done()
    assert calls_log == [
        ("remote", "send_command", {"entity_id": "remote.shield_lineout", "command": "VOLUME_UP"})
    ]

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_remote_speaker_queue_transfer_spinup_hold_pause_and_empty_queue_recovery(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify queue transfer holds playing state during MA spin-up, honors immediate pause, and recovers empty queues."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_entry_1", data={}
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

    # Remote target speaker starts idle still holding its previous queue's track & artwork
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

    set_coordinator_active_speaker(coord, "media_player.garage_hifi", transfer_queue=True)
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

    # Re-arm spinup guard and verify Pause while spinning up clears hold & calls media_pause
    hass.states.async_set(
        "media_player.garage_hifi",
        "idle",
        {"friendly_name": "Garage HiFi", "volume_level": 0.50},
    )
    coord.media.transfer_hold_spinup_until = time.monotonic() + 10.0

    await execute_coordinator_media_command(coord, "pause")
    assert coord.media.transfer_hold_spinup_until == 0.0
    assert any(
        c.domain == "media_player"
        and c.service == "media_pause"
        and c.data.get("entity_id") == "media_player.garage_hifi"
        for c in get_service_calls(hass)
    )

    # Empty MA queue on media_play is caught cleanly and falls back to play_media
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
        hass, extra_device_data={CONF_MA_PLAYER_ENTITY: "media_player.pocket_assistant"}
    )
    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_entry_heal", data={}
    )

    for uid, eid in (
        ("ghost_up1", "media_player.pocket_assistant"),
        ("live_up2", "media_player.pocket_assistant_2"),
    ):
        dev = register_device(
            hass,
            config_entry_id=ma_entry.entry_id,
            entry_domain="music_assistant",
            identifiers={("music_assistant", uid)},
            name="Pocket Assistant",
            manufacturer="Latter",
            model="pocket_assistant-board",
        )
        register_entity(
            hass,
            eid,
            platform="music_assistant",
            unique_id=uid,
            device_id=dev.id,
            config_entry=ma_entry,
        )

    hass.states.async_set(coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"})
    hass.states.async_set(
        "media_player.pocket_assistant", "unavailable", {"friendly_name": "Pocket Assistant"}
    )
    hass.states.async_set("media_player.pocket_assistant_2", "idle", {"friendly_name": "Pocket Assistant"})
    await hass.async_block_till_done()

    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) == "media_player.pocket_assistant_2"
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
    ma_catalog = {item["id"]: item["name"] for item in studio_payload["catalog"]["ma_players"]}
    assert ma_catalog["media_player.pocket_assistant"].endswith("(unavailable)")
    assert not ma_catalog["media_player.pocket_assistant_2"].endswith("(unavailable)")

    # Ambiguity guard: identical (manufacturer, model) twin refuses to guess and raises link_ma_player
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
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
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
        ),
    )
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
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_entry_lib", data={}
    )
    register_entity(
        hass,
        "media_player.pocket_assistant_2",
        platform="music_assistant",
        unique_id="live_ma_2",
        config_entry=ma_entry,
    )
    hass.states.async_set(coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"})
    hass.states.async_set("media_player.pocket_assistant_2", "idle", {"friendly_name": "Pocket Assistant"})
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
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify cold-boot Play preserves remaining album tracks, album drilldown queues album tail, and TTS never pollutes last_media_uri."""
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
    hass.states.async_set(coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"})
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
    # 1. Voice Assistant TTS stream on local ESPHome media_player must NEVER overwrite last_media_uri
    assert coord.media.last_media_uri == "library://track/42"
    assert coord.media.last_media_duration == 215.0

    hass.states.async_set(coord.local_speaker, "idle", {"friendly_name": "Pocket Assistant Music"})
    hass.states.async_set("media_player.pocket_assistant_ma", "idle", {"friendly_name": "Pocket Assistant"})
    await hass.async_block_till_done()

    album_children = [
        {"title": "99th Dream", "media_content_id": "library://track/41", "media_content_type": "track"},
        {"title": "Up From The Sea", "media_content_id": "library://track/42", "media_content_type": "track"},
        {
            "title": "She Weaves A Tender Trap",
            "media_content_id": "library://track/43",
            "media_content_type": "track",
        },
        {"title": "These Times", "media_content_id": "library://track/44", "media_content_type": "track"},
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
            "media_player.pocket_assistant_ma": {"title": "99th Dream", "children": album_children}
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

    assert set(LatterRpcDispatcher._RPC_HANDLERS) == set(ALL_RPC_METHODS)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sendspin_mass_players_mac_auto_links_twin_boards_and_heals_cross_link(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA 2.10 `universal_player` (`up...`) auto-links twin same-model boards via `mass.players` MACs without cross-linking."""
    entry, _sys_obj_init, _pocket_coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)

    mass_players: dict[str, Any] = {
        "up4a1a675f": SimpleNamespace(
            player_id="up4a1a675f",
            device_info=SimpleNamespace(
                mac_address="E8:F6:0A:E0:F2:FE",
                identifiers={"mac_address": "E8:F6:0A:E0:F2:FE"},
            ),
            protocols=[],
            output_protocols=[],
        ),
        "up94060b4a": SimpleNamespace(
            player_id="up94060b4a",
            device_info=SimpleNamespace(
                mac_address="E8:F6:0A:E0:F2:DA",
                identifiers={"mac_address": "E8:F6:0A:E0:F2:DA"},
            ),
            protocols=[],
            output_protocols=[],
        ),
    }
    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_sendspin_twins", data={}
    )
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    for uid, eid, title in (
        ("up4a1a675f", "media_player.desk_assistant", "Desk Assistant"),
        ("up94060b4a", "media_player.garage_assistant", "Garage Assistant"),
    ):
        ma_dev = register_device(
            hass,
            config_entry_id=ma_entry.entry_id,
            entry_domain="music_assistant",
            identifiers={("music_assistant", uid)},
            name=title,
            manufacturer="Latter",
            model="desk-assistant-p4-86",
        )
        register_entity(
            hass,
            eid,
            platform="music_assistant",
            unique_id=uid,
            device_id=ma_dev.id,
            config_entry=ma_entry,
        )

    esp_desk_entry = add_mock_entry(
        hass,
        domain="esphome",
        title="Desk Assistant",
        entry_id="esp_desk_p4",
        data={"device_name": "desk_assistant"},
    )
    esp_desk_dev = register_device(
        hass,
        config_entry_id=esp_desk_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "e8:f6:0a:e0:f2:fe")},
        name="Desk Assistant",
        manufacturer="Latter",
        model="desk-assistant-p4-86",
        area_id="living_room",
    )
    register_entity(
        hass,
        "media_player.desk_assistant_music",
        platform="esphome",
        device_id=esp_desk_dev.id,
        config_entry=esp_desk_entry,
    )
    hass.states.async_set("media_player.desk_assistant_music", "unavailable", {})
    hass.states.async_set("media_player.desk_assistant", "unavailable", {})
    hass.states.async_set("media_player.garage_assistant", "idle", {})

    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            {
                CONF_ESPHOME_DEVICE_ID: esp_desk_dev.id,
                "mac": "e8:f6:0a:e0:f2:fe",
                CONF_DEVICE_SLUG: "desk_assistant",
                CONF_DEFAULT_AREA: "living_room",
                CONF_MA_PLAYER_ENTITY: "media_player.garage_assistant",
            },
            subentry_type=SUBENTRY_DEVICE,
            title="Desk Assistant",
            unique_id="latter_e8:f6:0a:e0:f2:fe",
            subentry_id="sub_desk_p4",
        ),
    )
    await hass.async_block_till_done()

    esp_garage_entry = add_mock_entry(
        hass,
        domain="esphome",
        title="Garage Assistant",
        entry_id="esp_garage_p4",
        data={"device_name": "garage_assistant"},
    )
    esp_garage_dev = register_device(
        hass,
        config_entry_id=esp_garage_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "e8:f6:0a:e0:f2:da")},
        name="Garage Assistant",
        manufacturer="Latter",
        model="desk-assistant-p4-86",
        area_id="garage",
    )
    register_entity(
        hass,
        "media_player.garage_assistant_music",
        platform="esphome",
        device_id=esp_garage_dev.id,
        config_entry=esp_garage_entry,
    )
    hass.states.async_set("media_player.garage_assistant_music", "idle", {})

    clear_ma_counterpart_cache(hass)
    onboarded_data = _apply_onboarding_profile_and_defaults(
        hass, esp_garage_dev, {"device_group": "auto"}, rebind_hardware=True
    )
    assert onboarded_data[CONF_MA_PLAYER_ENTITY] == "media_player.garage_assistant"

    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            {k: v for k, v in onboarded_data.items() if k != CONF_MA_PLAYER_ENTITY},
            subentry_type=SUBENTRY_DEVICE,
            title="Garage Assistant",
            unique_id="latter_e8:f6:0a:e0:f2:da",
            subentry_id="sub_garage_p4",
        ),
    )
    await hass.async_block_till_done()

    async_heal_coordinator_ma_links(hass)
    sys_obj = entry.runtime_data
    coord_desk = sys_obj.coordinators["sub_desk_p4"]
    coord_garage = sys_obj.coordinators["sub_garage_p4"]

    assert (
        resolve_ma_counterpart_entity(hass, "media_player.garage_assistant_music")
        == "media_player.garage_assistant"
    )
    assert coord_garage.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.garage_assistant"
    assert not any("sub_garage_p4" in k[1] for k in issue_reg.issues)

    assert (
        resolve_ma_counterpart_entity(hass, "media_player.desk_assistant_music")
        == "media_player.desk_assistant"
    )
    assert coord_desk.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.desk_assistant"
    assert not any("sub_desk_p4" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_firmware_flash_and_reboot_stagger_never_flashes_transient_ma_repair(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify firmware flash / restart staggered reconnects never briefly raise `link_ma_player`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)

    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_reboot_test", data={}
    )
    mass_players: dict[str, Any] = {
        "up_pocket": SimpleNamespace(
            player_id="up_pocket",
            device_info=SimpleNamespace(
                mac_address="AA:BB:CC:DD:EE:01",
                identifiers={"mac_address": "AA:BB:CC:DD:EE:01"},
            ),
            protocols=[],
            output_protocols=[],
        ),
        "up_hifi": SimpleNamespace(
            player_id="up_hifi",
            device_info=SimpleNamespace(mac_address=None, identifiers={}),
            protocols=[],
            output_protocols=[],
        ),
    }
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    for uid, eid, name in (
        ("up_pocket", "media_player.pocket_ma", "Pocket Assistant"),
        ("up_hifi", "media_player.site_hifi", "Site HiFi"),
    ):
        d = register_device(
            hass,
            config_entry_id=ma_entry.entry_id,
            entry_domain="music_assistant",
            identifiers={("music_assistant", uid)},
            name=name,
            manufacturer="Latter",
        )
        register_entity(
            hass,
            eid,
            platform="music_assistant",
            unique_id=uid,
            device_id=d.id,
            config_entry=ma_entry,
        )

    hass.states.async_set(coord.local_speaker, "idle", {})
    hass.states.async_set("media_player.site_hifi", "idle", {})
    hass.states.async_set("media_player.pocket_ma", "idle", {})
    await hass.async_block_till_done()

    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) == "media_player.pocket_ma"
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    mass_players["up_pocket"].device_info = SimpleNamespace(mac_address=None, identifiers={})
    hass.states.async_set("media_player.pocket_ma", "unavailable", {})
    await hass.async_block_till_done()
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    hass.states.async_set(coord.local_speaker, "unavailable", {})
    await hass.async_block_till_done()
    hass.states.async_set(coord.local_speaker, "idle", {})
    await hass.async_block_till_done()
    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) == "media_player.pocket_ma"
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    await async_set_ma_player_link(hass, coord, "media_player.site_hifi")
    hass.states.async_set("media_player.site_hifi", "unavailable", {})
    await hass.async_block_till_done()
    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) == "media_player.site_hifi"
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ma_2_10_encrypted_sendspin_client_id_and_nth_twin_bijection(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA 2.10.12 encrypted Sendspin (`output_protocols` client_id, empty `identifiers`) + Nth twin bijection."""
    entry, _sys_obj_init, _pocket_coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)

    mass_players: dict[str, Any] = {
        uid: SimpleNamespace(
            player_id=uid,
            provider="universal_player--inst",
            device_info=SimpleNamespace(mac_address=None, identifiers={}),
            protocols=[],
            output_protocols=[
                SimpleNamespace(
                    output_protocol_id=ss_cid,
                    protocol_domain="sendspin",
                    derived_from=None,
                )
            ],
        )
        for uid, ss_cid in (
            ("up4a1a675f", "ss_noise_key_desk_01"),
            ("up94060b4a", "ss_noise_key_garage_02"),
            ("upefc5c691", "ss_noise_key_test_03"),
        )
    }
    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_210_sendspin", data={}
    )
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    boards = [
        (
            "desk_assistant",
            "Desk Assistant",
            "e8:f6:0a:e0:f2:fe",
            "ss_noise_key_desk_01",
            "up4a1a675f",
            "media_player.desk_assistant",
            "unavailable",
        ),
        (
            "garage_assistant",
            "Garage Assistant",
            "e8:f6:0a:e0:f2:da",
            "ss_noise_key_garage_02",
            "up94060b4a",
            "media_player.garage_assistant",
            "idle",
        ),
        (
            "test_assistant",
            "Test Assistant",
            "30:ed:a0:e2:3d:92",
            "ss_noise_key_test_03",
            "upefc5c691",
            "media_player.desk_assistant_2",
            "idle",
        ),
    ]
    esp_devs: dict[str, Any] = {}
    for slug, title, mac, ss_cid, ma_uid, ma_eid, st in boards:
        ma_dev = register_device(
            hass,
            config_entry_id=ma_entry.entry_id,
            entry_domain="music_assistant",
            identifiers={("music_assistant", ma_uid)},
            name=title,
            manufacturer="Latter",
            model="desk-assistant-p4-86",
        )
        register_entity(
            hass,
            ma_eid,
            platform="music_assistant",
            unique_id=ma_uid,
            device_id=ma_dev.id,
            config_entry=ma_entry,
        )
        hass.states.async_set(ma_eid, st, {"friendly_name": title})

        esp_ce = add_mock_entry(
            hass, domain="esphome", title=title, entry_id=f"esp_{slug}", data={"device_name": slug}
        )
        esp_ce.runtime_data = SimpleNamespace(
            device_capabilities=SimpleNamespace(sendspin=SimpleNamespace(client_id=ss_cid, feature_flags=1))
        )
        esp_d = register_device(
            hass,
            config_entry_id=esp_ce.entry_id,
            connections={(dr.CONNECTION_NETWORK_MAC, mac)},
            name=title,
            manufacturer="Latter",
            model="desk-assistant-p4-86",
        )
        esp_devs[slug] = esp_d
        register_entity(
            hass, f"media_player.{slug}_music", platform="esphome", device_id=esp_d.id, config_entry=esp_ce
        )
        hass.states.async_set(f"media_player.{slug}_music", st, {})

    clear_ma_counterpart_cache(hass)
    for slug, _title, _mac, _ss_cid, _ma_uid, expected_ma_eid, _st in boards:
        onboarded = _apply_onboarding_profile_and_defaults(
            hass, esp_devs[slug], {"device_group": "auto"}, rebind_hardware=True
        )
        assert onboarded[CONF_MA_PLAYER_ENTITY] == expected_ma_eid

    # Nth-twin unbound bijection when `mass` client is temporarily unavailable during onboarding
    ma_entry.runtime_data = None
    clear_ma_counterpart_cache(hass)
    for slug, title, mac, ma_eid in (
        ("desk_assistant", "Desk Assistant", "e8:f6:0a:e0:f2:fe", "media_player.desk_assistant"),
        ("garage_assistant", "Garage Assistant", "e8:f6:0a:e0:f2:da", "media_player.garage_assistant"),
    ):
        hass.config_entries.async_add_subentry(
            entry,
            make_subentry(
                {
                    CONF_ESPHOME_DEVICE_ID: esp_devs[slug].id,
                    "mac": mac,
                    CONF_DEVICE_SLUG: slug,
                    CONF_MA_PLAYER_ENTITY: ma_eid,
                },
                subentry_type=SUBENTRY_DEVICE,
                title=title,
                unique_id=f"latter_{mac}",
                subentry_id=f"sub_{slug}",
            ),
        )
    await hass.async_block_till_done()

    onboarded_test = _apply_onboarding_profile_and_defaults(
        hass, esp_devs["test_assistant"], {"device_group": "auto"}, rebind_hardware=True
    )
    assert onboarded_test[CONF_MA_PLAYER_ENTITY] == "media_player.desk_assistant_2"

    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            {k: v for k, v in onboarded_test.items() if k != CONF_MA_PLAYER_ENTITY},
            subentry_type=SUBENTRY_DEVICE,
            title="Test Assistant",
            unique_id="latter_30:ed:a0:e2:3d:92",
            subentry_id="sub_test_assistant",
        ),
    )
    await hass.async_block_till_done()
    async_heal_coordinator_ma_links(hass)

    c_test = entry.runtime_data.coordinators["sub_test_assistant"]
    assert c_test.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.desk_assistant_2"
    assert not any("sub_test_assistant" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sendspin_uses_config_entry_id_and_caches_ma_misses(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Prevent MainThread CPU storms: never touch deprecated DeviceEntry.config_entries, cache offline/None MA lookups, and coalesce active_media builds."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    def _forbid_deprecated_config_entries(_self: Any) -> set[str]:
        raise AssertionError("Must not access deprecated DeviceEntry.config_entries")

    esp_ce = add_mock_entry(hass, domain="esphome", title="Strict", entry_id="esp_strict_entry", data={})
    esp_ce.runtime_data = SimpleNamespace(
        device_capabilities=SimpleNamespace(
            sendspin=SimpleNamespace(client_id="ss_strict_client_123", feature_flags=1)
        )
    )
    strict_dev = register_device(
        hass,
        config_entry_id=esp_ce.entry_id,
        identifiers={("esphome", "strict_no_legacy")},
        name="Strict",
        manufacturer="Latter",
    )
    with monkeypatch.context() as mp:
        mp.setattr(
            dr.DeviceEntry,
            "config_entries",
            property(_forbid_deprecated_config_entries),
            raising=False,
        )
        extract_fn = (
            vars(linking_mod).get("extract_esphome_sendspin_info")
            or linking_mod._extract_esphome_sendspin_info
        )
        cids, pending = extract_fn(hass, [strict_dev.id])
    assert cids == {"ss_strict_client_123"}
    assert pending is False

    clear_ma_counterpart_cache(hass)
    scan_calls = 0
    cand_attr = (
        "build_ma_candidates" if "build_ma_candidates" in vars(linking_mod) else "_build_ma_candidates"
    )
    orig_build_candidates = vars(linking_mod)[cand_attr]

    def _counting_build_candidates(h: Any) -> Any:
        nonlocal scan_calls
        scan_calls += 1
        return orig_build_candidates(h)

    monkeypatch.setattr(linking_mod, cand_attr, _counting_build_candidates)

    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) is None
    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) is None
    assert scan_calls == 1

    resolve_calls = 0
    orig_resolve = linking_mod.resolve_ma_counterpart_entity

    def _counting_resolve(h: Any, spk: str) -> Any:
        nonlocal resolve_calls
        resolve_calls += 1
        return orig_resolve(h, spk)

    monkeypatch.setattr(linking_mod, "resolve_ma_counterpart_entity", _counting_resolve)
    monkeypatch.setattr(state_payload_mod, "resolve_ma_counterpart_entity", _counting_resolve)
    coord.domain_cache.clear("active_media")
    _state1, _attrs1 = build_active_media_payload(coord)
    _state2, _attrs2 = build_active_media_payload(coord)
    assert resolve_calls == 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


def _make_unit_rpc_coord(
    *, active_speaker: str = "media_player.avr", vol_target: str = ""
) -> SimpleNamespace:
    return SimpleNamespace(
        media=SimpleNamespace(
            active_speaker=active_speaker,
            get_remote_slots=list,
            active_remote_slot=1,
        ),
        cfg=SimpleNamespace(volume_overrides={}),
        prefs=SimpleNamespace(
            get_volume_target_entity=lambda spk: vol_target or spk,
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
        vol_mock.assert_awaited_with(hass, "media_player.avr", "set", volume_pct=68.0, serialize=True)

        await dispatcher.async_dispatch(
            _make_unit_rpc_coord(active_speaker="media_player.tv"),
            RPC_MEDIA_VOLUME,
            {"action": "up", "volume_level": -10},
        )
        vol_mock.assert_awaited_with(hass, "media_player.tv", "up", volume_pct=None, serialize=True)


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
        cfg=SimpleNamespace(volume_overrides=dict(overrides)),
        prefs=SimpleNamespace(get_volume_target_entity=lambda spk: spk),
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
