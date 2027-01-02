"""Studio settings cleaners, shortcut/activity/issue policy, section classifier, and payload builders."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch
from urllib.parse import quote

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import pytest

from custom_components.latter import (
    backup,
    const as latter_const,
    protocol_shortcuts,
    protocol_specs,
    repairs_keys as issue_ids,
    setting_specs,
)
from custom_components.latter.const import (
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GAMES_ITEMS,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_MA_PLAYER_ENTITY,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DAY_NIGHT_SKY_PRESET_ID,
    DOMAIN,
    STUDIO_CONTRACT,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.groups import (
    device_groups,
    esphome_inspector as entity_sections,
)
from custom_components.latter.groups.device_groups import (
    _normalize_group_entry,
    resolve_effective_device_group,
)
from custom_components.latter.hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_global_config,
    reset_domain_runtime_caches,
    resolve_entity_display_name,
)
from custom_components.latter.presence.ble_math import normalize_ble_scanner_offsets
from custom_components.latter.setting_specs import DEVICE_PREFS_DOMAIN_KEYS
from custom_components.latter.studio import (
    settings_cleaners as cleaners,
    state_gates as scope,
)
from custom_components.latter.studio.commands import _actor_from_ws_connection
from custom_components.latter.studio.domains import (
    common as common_mod,
    devices_queries as devices_queries_mod,
    photos as photos_domain,
    presence as presence_domain,
    system as system_mod,
)
from custom_components.latter.wallpapers.media_import import _stage_late_item_outside_lock
from custom_components.latter.wallpapers.models import (
    _MAX_CROP_ZOOM,
    MAX_WALLPAPER_UPLOAD_BYTES,
    PRESET_BY_ID,
    normalize_crop,
)
from tests.helpers.ble_and_ws import ensure_bluetooth_manager
from tests.helpers.ha_setup import (
    add_mock_entry,
    ensure_area,
    flush_debouncers,
    get_test_manifest,
    make_subentry_dict,
    prepare_latter_dependencies,
    register_device,
    register_entity,
    seed_device_hello_manifest,
    set_esphome_available,
)


def test_shortcut_activity_issue_and_entity_action_policies() -> None:
    """Verify Universal Shortcut Engine, Activity Card, issue attribution, and entity action allowlists."""
    # 1) Dock and Pinned shortcut lists, route/badge/accent catalogs, and multi-span grid placement
    dock_out = protocol_specs.normalize_dock_items(
        [
            {"kind": "route", "target": "app:pinned"},
            {
                "kind": "route",
                "target": "weather:moon",
                "label": "Moon Phase",
                "badge_style": "inverted",
                "accent": "primary",
            },
            {"kind": "route", "target": "not:a_route"},
            {
                "kind": "entity",
                "target": "scene.evening",
                "action": "turn_on",
                "badge_style": "glass",
                "accent": "gold",
            },
        ]
    )
    assert [it["target"] for it in dock_out] == ["app:pinned", "weather:moon", "scene.evening"]
    assert dock_out[0]["badge_style"] == ""
    assert dock_out[0]["accent"] == ""
    assert dock_out[1]["badge_style"] == "inverted"
    assert dock_out[1]["accent"] == "primary"
    assert dock_out[2]["badge_style"] == ""
    assert dock_out[2]["accent"] == "gold"
    assert dock_out[2]["confirm"] is True

    pinned_out = protocol_specs.normalize_pinned_items(
        [
            {
                "kind": "route",
                "target": "time:stopwatch",
            },
            {
                "kind": "route",
                "target": "music:album_tracks",
            },
            {"kind": "route", "target": "music:lyrics"},
            {"kind": "route", "target": "music:info"},
            {
                "kind": "entity",
                "target": "script.baby_help",
                "action": "turn_on",
                "label": "Baby Help",
                "badge_style": "inverted",
                "accent": "red",
            },
        ]
    )
    assert [it["target"] for it in pinned_out] == [
        "time:stopwatch",
        "music:album_tracks",
        "music:lyrics",
        "music:info",
        "script.baby_help",
    ]
    assert pinned_out[-1]["confirm"] is False
    assert pinned_out[-1]["badge_style"] == "inverted"
    assert pinned_out[-1]["accent"] == "red"

    protocol_json = protocol_specs.PROTOCOL_V1_DATA
    default_routes = protocol_json["defaults"]["dock_routes"]
    assert protocol_specs.DEFAULT_DOCK_ROUTES == latter_const.DEFAULT_DOCK_ROUTES == default_routes
    for route in protocol_json["catalogs"]["shortcut_routes"]:
        assert route["token"] in protocol_specs.SHORTCUT_ROUTE_MAP
    for style_item in protocol_json["catalogs"]["shortcut_badge_styles"]:
        assert style_item["token"] in protocol_specs.SHORTCUT_BADGE_STYLE_TOKENS
    for accent_item in protocol_json["catalogs"]["shortcut_accents"]:
        assert accent_item["token"] in protocol_specs.SHORTCUT_ACCENT_TOKENS
    for music_tok, music_lbl in (
        ("music:album_tracks", "Album Tracks"),
        ("music:lyrics", "Music Lyrics"),
        ("music:info", "Track Info"),
    ):
        assert protocol_specs.SHORTCUT_ROUTE_MAP[music_tok]["label"] == music_lbl
    assert "ha_services" not in protocol_specs.STUDIO_CONTRACT_DATA
    assert protocol_json["rpc_methods"]["shortcut_action"]["fields"] == ["entity_id", "action", "code"]
    for rpc in ("set_active_area", "area_browse"):
        assert "handoff_media" not in protocol_json["rpc_methods"][rpc]["fields"]
    assert "area_handoff" in cleaners.DEVICE_SETTING_KEYS
    for key in ("dock_items", "pinned_items", "pinned_page_titles"):
        assert key in cleaners.DEVICE_SETTING_KEYS
        assert key in device_groups.GROUP_INTERFACE_DEVICE_KEYS
        assert key in backup.DEVICE_CONFIG_EXPORT_KEYS

    for w, h, is_round, expected_dims in (
        (466, 466, True, (2, 3)),
        (800, 800, True, (2, 3)),
        (1280, 800, False, (4, 3)),
        (1024, 600, False, (4, 3)),
        (800, 520, False, (4, 2)),
        (720, 720, False, (3, 3)),
        (600, 600, False, (3, 3)),
        (410, 502, False, (2, 3)),
    ):
        assert protocol_specs.tile_grid_dims_for_screen(w, h, is_round=is_round) == expected_dims

    dock_with_grid = protocol_specs.normalize_dock_items(
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 0,
                "col": 0,
                "row": 0,
                "col_span": 2,
                "row_span": 2,
            }
        ],
        strict=True,
    )
    assert not ({"page", "col", "row", "col_span", "row_span"} & set(dock_with_grid[0]))

    pinned_spans = protocol_specs.normalize_pinned_items(
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 0,
                "col": 1,
                "row": 2,
                "col_span": 2,
                "row_span": 1,
            },
            {
                "kind": "entity",
                "target": "light.desk",
                "action": "toggle",
                "col_span": 1,
                "row_span": 3,
            },
        ],
        strict=True,
    )
    assert pinned_spans[0]["page"] == 0
    assert pinned_spans[0]["col"] == 1
    assert pinned_spans[0]["row"] == 2
    assert pinned_spans[0]["col_span"] == 2
    assert "row_span" not in pinned_spans[0]
    assert "page" not in pinned_spans[1]
    assert "col_span" not in pinned_spans[1]
    assert pinned_spans[1]["row_span"] == 3

    for bad_pinned in (
        [{"kind": "route", "target": "app:pinned"}],
        [{"kind": "route", "target": "not:a_route"}],
        [
            {
                "kind": "entity",
                "target": "lock.front",
                "action": "toggle",
            }
        ],
        [
            {
                "kind": "route",
                "target": "weather:moon",
                "badge_style": "solid",
            }
        ],
        [
            {
                "kind": "entity",
                "target": "light.desk",
                "action": "toggle",
                "accent": "magenta",
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 0,
                "col": 1,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": True,
                "col": 0,
                "row": 0,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 32,
                "col": 0,
                "row": 0,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 0,
                "col": 4,
                "row": 0,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 0,
                "col": 0,
                "row": 3,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "col_span": 0,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "col_span": 5,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "col_span": True,
            }
        ],
        [
            {
                "kind": "route",
                "target": "app:music",
                "row_span": 4,
            }
        ],
    ):
        with pytest.raises(ValueError):
            protocol_specs.normalize_pinned_items(bad_pinned, strict=True)
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_device_settings({"pinned_items": bad_pinned})

    relaxed = protocol_specs.normalize_pinned_items(
        [
            {
                "kind": "route",
                "target": "app:music",
                "page": 0,
                "col": 1,
                "col_span": 9,
                "row_span": 0,
            },
            {
                "kind": "route",
                "target": "app:weather",
                "page": 99,
                "col": 0,
                "row": 0,
                "col_span": "bad",
            },
        ],
        strict=False,
    )
    assert "page" not in relaxed[0]
    assert relaxed[0]["col_span"] == 4
    assert "row_span" not in relaxed[0]
    assert "page" not in relaxed[1]
    assert "col_span" not in relaxed[1]

    assert protocol_specs.normalize_pinned_page_titles(None, strict=True) == {}
    cleaned_titles = cleaners.clean_device_settings(
        {
            "pinned_page_titles": {
                "10": "Media\x1f|Wall\n",
                "2": "  Lighting  ",
                "0": "X" * 30,
                "1": "   ",
                "3": None,
            }
        }
    )["pinned_page_titles"]
    assert list(cleaned_titles.items()) == [
        ("0", "X" * 24),
        ("2", "Lighting"),
        ("10", "Media Wall"),
    ]
    for bad_titles in (
        "not_a_dict",
        {"32": "Too High"},
        {"-1": "Neg"},
        {True: "Bool"},
        {"0": 123},
    ):
        with pytest.raises(ValueError):
            protocol_specs.normalize_pinned_page_titles(bad_titles, strict=True)
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_device_settings({"pinned_page_titles": bad_titles})
    assert protocol_specs.normalize_pinned_page_titles(
        {
            "bad": "Skip",
            "99": "Skip",
            "1": 123,
            "0": "Valid",
        },
        strict=False,
    ) == {"0": "Valid"}
    assert protocol_specs.normalize_pinned_page_titles("not_a_dict", strict=False) == {}

    # Media handoff is a single Latter device setting (no ha_services contract key or RPC handoff_media field)
    assert "ha_services" not in protocol_specs.STUDIO_CONTRACT_DATA
    for rpc in ("set_active_area", "area_browse"):
        assert "handoff_media" not in protocol_json["rpc_methods"][rpc]["fields"]
    assert "area_handoff" in cleaners.DEVICE_SETTING_KEYS

    # 2) Activity Card policy & defaults
    assert protocol_specs.normalize_activity_sources("timers, Calendar,timers") == "calendar,timers"
    assert protocol_specs.normalize_activity_sources(["alarms", "music_queue"]) == "music_queue,alarms"
    assert protocol_specs.normalize_activity_sources("") == ""
    with pytest.raises(ValueError):
        protocol_specs.normalize_activity_sources("calendar,weather")
    assert protocol_shortcuts.activity_payload(True, "calendar,timers") == (1, "calendar,timers")
    assert protocol_shortcuts.activity_payload(False, "calendar,timers") == (0, "calendar,timers")
    assert protocol_shortcuts.activity_payload(True, "") == (0, "")
    assert protocol_json["defaults"]["activity_card"] == "1"
    assert protocol_json["defaults"]["activity_sources"] == ",".join(protocol_specs.ACTIVITY_SOURCE_KEYS)
    assert latter_const.DEFAULT_ACTIVITY_CARD is True
    assert protocol_json["defaults"]["activity_sources"] == latter_const.DEFAULT_ACTIVITY_SOURCES
    rt_fields = {f["name"]: f for f in protocol_json["domains"]["device_runtime_config"]["fields"]}
    assert rt_fields["activity_card"]["type"] == "bool"
    assert rt_fields["activity_sources"]["type"] == "csv"
    assert "activity_card" in cleaners.DEVICE_BOOL_KEYS
    assert "activity_sources" in cleaners.DEVICE_TEXT_KEYS
    assert "activity_card" not in device_groups.reset_subentry_data(
        {"activity_card": False}, {}, device_groups.DEVICE_IDENTITY_KEYS
    )
    assert {"activity_card", "activity_sources"} <= set(backup.DEVICE_CONFIG_EXPORT_KEYS)
    assert "activity_sources" in device_groups.GROUP_INTERFACE_DEVICE_KEYS

    # 3) Per-Device repair issue attribution
    subs = {"01JABC", "01JXYZ"}
    for issue_id in issue_ids.device_issue_ids("01JABC"):
        parsed = issue_ids.parse_device_issue_id(issue_id, subs)
        assert parsed is not None
        assert parsed[1] == "01JABC"
        assert f"{parsed[0]}_01JABC" == issue_id
    assert issue_ids.parse_device_issue_id("device_crashed_01JXYZ", subs) == ("device_crashed", "01JXYZ")
    assert issue_ids.parse_device_issue_id("device_crashed_01JGONE", subs) is None
    assert issue_ids.parse_device_issue_id("something_else", subs) is None

    # 4) Entity action target & verb allowlist
    allowed = {
        "select.kitchen_clock_face",
        "switch.kitchen_dock_saver",
    }
    assert scope.allowed_entity_targets(
        [
            " select.kitchen_clock_face ",
            "select.kitchen_clock_face",
            "",
        ],
        allowed,
        "x",
    ) == ["select.kitchen_clock_face"]
    for bad_targets in (
        ["lock.front_door"],
        ["select.kitchen_clock_face", "lock.front_door"],
        [],
        [None],
        ["  "],
    ):
        with pytest.raises(scope.TargetNotAllowed):
            scope.allowed_entity_targets(bad_targets, allowed, "an entity of Kitchen")
    for verb in ("press", "install", "check", "toggle", "turn_on", "turn_off"):
        assert scope.checked_entity_verb({"action": verb}, scope.DEVICE_ENTITY_VERBS) == verb
    for bad_verb in (
        {"action": "unlock"},
        {"action": "disarm"},
        {},
        {"action": ""},
        {"option": "Analog", "action": "unlock"},
    ):
        with pytest.raises(scope.TargetNotAllowed):
            scope.checked_entity_verb(bad_verb, scope.DEVICE_ENTITY_VERBS)
    assert "system_entity_action" not in scope.SYSTEM_COMMANDS
    assert scope.checked_entity_verb({"option": "Analog"}, scope.DEVICE_ENTITY_VERBS) == ""
    assert scope.checked_entity_verb({"level": 40}, scope.DEVICE_ENTITY_VERBS) == ""


def test_save_scopes_and_settings_cleaners_comprehensive(tmp_path: Path) -> None:
    """Cover System, Device, Backup, Area, Announcement, Entity ID, and media-staging cleaners."""
    conf_values = {v for k, v in vars(latter_const).items() if k.startswith("CONF_") and isinstance(v, str)}
    global_keys = set(setting_specs.GLOBAL_CONFIG_KEYS)
    assert set(cleaners.SYSTEM_SETTING_KEYS) <= conf_values
    assert set(cleaners.DEVICE_SETTING_KEYS) <= (conf_values | set(protocol_specs.DEVICE_PREF_KEYS))
    assert set(cleaners.SYSTEM_SETTING_KEYS) <= global_keys
    assert not (set(cleaners.DEVICE_SETTING_KEYS) & global_keys)
    assert "companion_base_url" not in global_keys
    assert "area_follow_dwell_s" in cleaners.DEVICE_SETTING_KEYS
    assert "area_follow_dwell_s" not in global_keys
    assert {CONF_TOOLS_ITEMS, CONF_GAMES_ITEMS} <= set(DEVICE_PREFS_DOMAIN_KEYS)
    after_reset = device_groups.reset_subentry_data(
        dict.fromkeys(cleaners.DEVICE_SETTING_KEYS, "custom"), {}, device_groups.DEVICE_IDENTITY_KEYS
    )
    assert set(after_reset) <= set(device_groups.DEVICE_IDENTITY_KEYS)

    # Cross-scope and retired keys rejected in both scopes
    with pytest.raises(cleaners.SettingsScopeError):
        cleaners.clean_system_settings(
            {
                "weather_entity": "weather.home",
                "device_group": "x",
            }
        )
    with pytest.raises(cleaners.SettingsScopeError):
        cleaners.clean_device_settings(
            {
                "default_area": "kitchen",
                "weather_entity": "weather.home",
            }
        )
    for retired in (
        "camera_entity",
        "companion_base_url",
        "display_shape",
        "art_size",
        "vol_speaker_1",
        "remote_1",
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_system_settings({retired: "x"})
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_device_settings({retired: "x"})

    # Entity ID grammar & length validation
    long_id = f"camera.{'a' * 125}"
    assert (
        cleaners.clean_entity_id(
            "camera.front_door",
            ("camera",),
            strict=True,
            label="cam",
        )
        == "camera.front_door"
    )
    assert (
        cleaners.clean_entity_id(
            "",
            ("camera",),
            strict=True,
            label="cam",
            allow_empty=True,
        )
        == ""
    )
    assert (
        cleaners.clean_entity_id(
            "camera.foo|bar",
            ("camera",),
            strict=False,
            label="cam",
        )
        == ""
    )
    assert cleaners.clean_entity_id(long_id, ("camera",), strict=False, label="cam") == ""
    for bad_eid in ("", "camera.foo|bar", long_id, "light.porch", "camera.Upper"):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_entity_id(bad_eid, ("camera",), strict=True, label="cam")

    # System settings normalization, clamping, and strict rejections
    sys_out = cleaners.clean_system_settings(
        {
            "camera_entities": [f"camera.c{i}" for i in range(128)] + ["camera.c1", ""],
            "volume_overrides": [
                {
                    "speaker": "media_player.living_tv",
                    "target": "remote.living_avr",
                },
                {
                    "speaker": "media_player.office_tv",
                    "target": "number.office_avr_vol",
                },
                {"speaker": ""},
                "junk",
            ],
            "doorbell_noise_reduction": "loud",
            "custom_colors": [{"name": "", "hex": "#00ff88"}, {"hex": "#00FF88"}],
            "remote_groups": [
                {
                    "id": "rg_1",
                    "remotes": ["remote.tv", "remote.tv", "media_player.avr"],
                },
                {"name": "no id"},
            ],
            "remotes_list": [
                "remote.den_tv",
                "media_player.avr",
                "remote.den_tv",
            ],
            "broadcast_phrases": None,
            "area_pinned_entities": {
                "living_room": [
                    "light.sofa",
                    "fan.ceiling",
                    "light.sofa",
                    "switch.lamp",
                ],
                "empty": [],
            },
            "ble_attenuation": 0.8,
            "ble_max_radius_m": 80.0,
            "ble_max_velocity_mps": 3.46,
            "ble_away_timeout_s": 10,
        }
    )
    assert sys_out["camera_entities"] == [f"camera.c{i}" for i in range(128)]
    assert sys_out["volume_overrides"] == [
        {
            "speaker": "media_player.living_tv",
            "target": "remote.living_avr",
        },
        {
            "speaker": "media_player.office_tv",
            "target": "number.office_avr_vol",
        },
    ]
    assert sys_out["doorbell_noise_reduction"] == "light"
    assert sys_out["custom_colors"] == [{"name": "#00FF88", "hex": "#00FF88"}]
    assert sys_out["remote_groups"] == [
        {
            "id": "rg_1",
            "name": "rg_1",
            "area_id": "",
            "remotes": ["remote.tv", "media_player.avr"],
        }
    ]
    assert sys_out["remotes_list"] == ["remote.den_tv", "media_player.avr"]
    assert sys_out["broadcast_phrases"] == []
    assert sys_out["area_pinned_entities"] == {"living_room": ["light.sofa", "fan.ceiling", "switch.lamp"]}
    assert sys_out["ble_attenuation"] == 1.5
    assert sys_out["ble_max_radius_m"] == 50.0
    assert sys_out["ble_max_velocity_mps"] == 3.5
    assert sys_out["ble_away_timeout_s"] == 30
    assert cleaners.clean_system_settings(
        {
            "custom_colors": [],
            "camera_entities": [],
        }
    ) == {
        "custom_colors": [],
        "camera_entities": [],
    }
    assert (
        len(
            cleaners.clean_system_settings(
                {"remote_groups": [{"id": f"g{i}", "remotes": []} for i in range(cleaners.MAX_REMOTE_GROUPS)]}
            )["remote_groups"]
        )
        == cleaners.MAX_REMOTE_GROUPS
    )

    for bad_sys in (
        {"camera_entities": [f"camera.c{i}" for i in range(132)]},
        {"camera_entities": "camera.front"},
        {"camera_entities": ["camera.foo|bar"]},
        {"camera_entities": [long_id]},
        {"weather_entity": "sensor.outside_temp"},
        {"weather_entity": "weather.bad|pipe"},
        {"alarm_entity": "lock.front_door"},
        {"broadcast_phrases": "Dinner"},
        {"custom_colors": ["not-a-mapping"]},
        {"custom_colors": [{"hex": "blue"}]},
        {"ignored_discovered_devices": ["dev_1"]},
        {"ignored_discovered_devices": [123]},
        {"area_pinned_entities": {"living_room": ["sensor.temp"]}},
        {"remotes_list": "remote.living_tv"},
        {"remotes_list": ["light.lamp"]},
        {"volume_overrides": "bad"},
        {
            "volume_overrides": [
                {
                    "speaker": "media_player.tv",
                    "target": "light.avr_vol",
                }
            ]
        },
        {
            "volume_overrides": [
                {
                    "speaker": "light.lamp",
                    "target": "media_player.avr",
                }
            ]
        },
        {
            "volume_overrides": [
                {
                    "speaker": "media_player.a|b",
                    "target": "remote.tv",
                }
            ]
        },
        {"camera_configs": ["not_a_mapping"]},
        {"camera_configs": {"light.entry": {"label": "Entry"}}},
        {"camera_configs": {"camera.front": "not_a_mapping"}},
        {"camera_configs": {"camera.front": {"unlock_entity": "switch.gate"}}},
        {"camera_configs": {"camera.front": {"show_talk": "yes"}}},
        {"remote_groups": "not_a_list"},
        {"remote_groups": [{"id": f"g{i}", "remotes": []} for i in range(cleaners.MAX_REMOTE_GROUPS + 1)]},
        {"remote_groups": ["not_a_dict"]},
        {"remote_groups": [{"id": "invalid id!", "remotes": []}]},
        {
            "remote_groups": [
                {"id": "dup_1", "remotes": []},
                {"id": "dup_1", "remotes": []},
            ]
        },
        {"remote_groups": [{"id": "lr", "remotes": ["light.lamp"]}]},
        {"remote_groups": [{"id": "lr", "remotes": ["remote.tv|bad"]}]},
        {
            "remote_groups": [
                {
                    "id": "lr",
                    "remotes": [f"remote.{'x' * 125}"],
                }
            ]
        },
        {"ble_attenuation": "fast"},
        {"ble_attenuation": True},
        {"ble_attenuation": [2.2]},
        {"ble_attenuation": float("nan")},
        {"ble_max_radius_m": "far"},
        {"ble_max_radius_m": float("inf")},
        {"ble_max_velocity_mps": "sprint"},
        {"ble_away_timeout_s": "never"},
        {"ble_away_timeout_s": False},
        {"ble_away_timeout_s": {"s": 60}},
        {"ble_away_timeout_s": float("-inf")},
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_system_settings(bad_sys)

    # Non-strict system_settings_view fallbacks
    view = cleaners.system_settings_view(
        {
            "camera_entities": ["camera.door"],
            "weather_entity": "weather.home",
            "broadcast_phrases": "not_a_list",
            "camera_configs": {
                "light.porch": {"label": "Skip"},
                "camera.bad_entry": "not_a_dict",
                "camera.front": {
                    "label": "Front | Gate",
                    "unlock_entity": "switch.relay",
                    "show_listen": "yes",
                    "show_talk": True,
                    "show_reply": False,
                },
            },
            "remote_groups": [
                "not_a_mapping",
                {"id": "bad id!"},
                {
                    "id": "rg_a",
                    "name": "Alpha",
                    "remotes": ["remote.tv"],
                },
                {"id": "rg_a", "name": "Dup"},
            ],
            "ble_attenuation": True,
            "ble_max_radius_m": "unparseable",
            "ble_max_velocity_mps": float("inf"),
            "ble_away_timeout_s": "never",
        }
    )
    assert set(view) == set(cleaners.SYSTEM_SETTING_KEYS)
    assert view["camera_entities"] == ["camera.door"]
    assert view["weather_entity"] == "weather.home"
    assert view["alarm_entities"] == []
    assert view["broadcast_phrases"] == []
    assert view["camera_configs"] == {
        "camera.front": {
            "label": "Front   Gate",
            "show_talk": True,
            "show_reply": False,
        }
    }
    assert view["remote_groups"] == [
        {
            "id": "rg_a",
            "name": "Alpha",
            "area_id": "",
            "remotes": ["remote.tv"],
        }
    ]
    assert view["ble_attenuation"] == cleaners.DEFAULT_BLE_ATTENUATION
    assert view["ble_max_radius_m"] == cleaners.DEFAULT_BLE_MAX_RADIUS_M
    assert view["ble_max_velocity_mps"] == cleaners.DEFAULT_BLE_MAX_VELOCITY_MPS
    assert view["ble_away_timeout_s"] == cleaners.DEFAULT_BLE_AWAY_TIMEOUT_S
    assert (
        cleaners.system_settings_view(
            {
                "camera_configs": "bad",
                "ble_away_timeout_s": float("nan"),
            }
        )["camera_configs"]
        == {}
    )
    assert (
        len(
            cleaners.system_settings_view(
                {"remote_groups": [{"id": f"g_{i}"} for i in range(cleaners.MAX_REMOTE_GROUPS + 3)]}
            )["remote_groups"]
        )
        == cleaners.MAX_REMOTE_GROUPS
    )

    # System backup settings cleaners
    backup_ok = cleaners.clean_system_backup_settings(
        {
            "ignored_discovered_devices": ["esp_1", "esp_1", "esp_2"],
            "ble_scanner_offsets": {"aa:bb:cc:dd:ee:ff": 2.5},
            "ble_area_signatures": {"kitchen": {"aa:bb:cc:dd:ee:ff": -62.0}},
            "area_fusion_config": {
                "kitchen": {
                    "mode": "weighted",
                    "threshold_pct": 60,
                    "sensors": ["binary_sensor.kitchen_motion"],
                }
            },
            "area_illuminance_config": {
                "kitchen": {
                    "entity_id": "sensor.kitchen_lux",
                    "dark_lux": 5.0,
                    "bright_lux": 250.0,
                    "calibrated_entity_id": "sensor.kitchen_lux",
                    "sensor_bounds": {"sensor.kitchen_lux": {"dark_lux": 5.0, "bright_lux": 250.0}},
                }
            },
            "area_climate_config": {
                "kitchen": {
                    "temperature_entity": "sensor.kitchen_temp",
                    "humidity_entity": "sensor.kitchen_humidity",
                }
            },
            "device_groups": [
                {
                    "id": "custom_panels",
                    "name": "Custom Panels",
                    "description": "Wall group",
                    "builtin": False,
                    "include_display": True,
                    "include_interface": False,
                    "device_config": {"glass_style": "dark"},
                }
            ],
        }
    )
    assert backup_ok["ignored_discovered_devices"] == ["esp_1", "esp_2"]
    assert backup_ok["ble_scanner_offsets"] == {"AA:BB:CC:DD:EE:FF": 2.5}
    assert "kitchen" in backup_ok["area_fusion_config"]
    assert "kitchen" in backup_ok["area_illuminance_config"]
    assert "kitchen" in backup_ok["area_climate_config"]
    assert backup_ok["device_groups"][0]["id"] == "custom_panels"
    assert (
        len(
            cleaners.clean_system_backup_settings(
                {"ignored_discovered_devices": [f"d_{i}" for i in range(cleaners.MAX_IGNORED_DISCOVERED)]}
            )["ignored_discovered_devices"]
        )
        == cleaners.MAX_IGNORED_DISCOVERED
    )

    for bad_bkp in (
        {"ignored_discovered_devices": "dev_1"},
        {"ignored_discovered_devices": [f"d_{i}" for i in range(cleaners.MAX_IGNORED_DISCOVERED + 5)]},
        {"ble_area_signatures": "not_a_dict"},
        {"area_fusion_config": "not_a_dict"},
        {"area_illuminance_config": "not_a_dict"},
        {"area_climate_config": "not_a_dict"},
        {"device_groups": "not_a_list"},
        {"device_groups": ["not_a_dict"]},
        {"device_groups": [{"id": "bad id!", "name": "Bad"}]},
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_system_backup_settings(bad_bkp)

    # Device settings normalization, coercion, traits, & strict rejections
    dev_out = cleaners.clean_device_settings(
        {
            "area_categories": " Media , light , media , PINNED ",
            "nav_bar_overflow": "more_menu",
            "wallpaper_cycle_minutes": -5,
            "area_handoff": "YES",
            "activity_card": "false",
            "screensaver_shuffle": " 1 ",
            "home_screen_enabled": "off",
            "assigned_person": " person.alex ",
            "ble_beacon_uuid": "e2c56db5-dffb-48d2-b060-d0f5a71096e1",
            "default_speaker": "media_player.kitchen",
            "ma_player_entity": "media_player.kitchen_ma",
            "theme_color_hex": "#3898ff",
            "device_remote_group": " group:living_tv ",
            "wallpaper_mode": "CUSTOM",
            "wallpaper_favorites": ["p1", "p1", "", "p2"],
            "screensaver_photo_ids": [f"img_{i}" for i in range(cleaners.MAX_PHOTO_POOL_IDS)],
            "clock_face": "chronograph",
        },
        strict_traits=True,
    )
    assert dev_out["area_categories"] == "media,light,pinned"
    assert dev_out["nav_bar_overflow"] == "more_menu"
    assert dev_out["wallpaper_cycle_minutes"] == 0
    assert dev_out["area_handoff"] is True
    assert dev_out["activity_card"] is False
    assert dev_out["screensaver_shuffle"] is True
    assert dev_out["home_screen_enabled"] is False
    assert dev_out["start_screen"] == "time_app"
    assert dev_out["ble_beacon_uuid"] == "E2C56DB5-DFFB-48D2-B060-D0F5A71096E1"
    assert dev_out["theme_color_hex"] == "#3898FF"
    assert dev_out["device_remote_group"] == "group:living_tv"
    assert dev_out["wallpaper_mode"] == "custom"
    assert dev_out["wallpaper_favorites"] == ["p1", "p2"]
    assert dev_out["clock_face"] == "chronograph"
    assert len(dev_out["screensaver_photo_ids"]) == cleaners.MAX_PHOTO_POOL_IDS
    assert cleaners.clean_device_settings({"device_remote_group": ""}) == {"device_remote_group": "area_auto"}
    assert cleaners.clean_device_settings(
        {"camera_doorbell_popup": "live_video"},
        supports_hw_jpeg=False,
        strict_traits=False,
    ) == {"camera_doorbell_popup": "snapshot"}
    assert cleaners._clean_text_pref_spec("generic_text_pref", "  trimmed  ") == "trimmed"
    for raw_ref, want_ref in (("", None), (None, None), (-95, -90), (-20, -30), ("-51", -51)):
        assert cleaners.clean_device_settings({"ble_ref_power": raw_ref}) == {"ble_ref_power": want_ref}
    for raw_cat, want_cat in (("", "auto"), (" Phone ", "phone"), ("BLE_TAG", "ble_tag")):
        assert cleaners.clean_device_settings({"ble_category": raw_cat}) == {"ble_category": want_cat}
    assert "ble_category" in backup.DEVICE_CONFIG_EXPORT_KEYS
    for raw_dwell, want_dwell in ((1, 3), (25, 25), ("100", 60)):
        assert cleaners.clean_device_settings({"area_follow_dwell_s": raw_dwell}) == {
            "area_follow_dwell_s": want_dwell
        }

    # VA visual profiles (9 canonical options + stale group coercion)
    for opt in (
        "nebula",
        "solaris",
        "reticle",
        "filament",
        "mirage",
        "ridge",
        "bloom",
        "rim_aura",
        "jazzy",
    ):
        assert cleaners.clean_device_settings({"va_visual_profile": opt}) == {"va_visual_profile": opt}
    assert (
        _normalize_group_entry(
            {
                "id": "g1",
                "name": "G1",
                "include_display": True,
                "device_config": {"va_visual_profile": "UnknownVisual"},
            }
        )["device_config"]["va_visual_profile"]
        == "nebula"
    )
    assert (
        _normalize_group_entry(
            {
                "id": "g2",
                "name": "G2",
                "include_display": True,
                "device_config": {"va_visual_profile": "jazzy"},
            }
        )["device_config"]["va_visual_profile"]
        == "jazzy"
    )

    for bad_dev in (
        {"nav_bar_overflow": "Invalid"},
        {"device_remote_group": "bogus"},
        {"theme_color_hex": "red"},
        {"theme_color_hex": "#ZZZZZZ"},
        {"area_categories": ""},
        {"area_categories": "bogus"},
        {"ble_ref_power": "loud"},
        {"ble_ref_power": True},
        {"ble_ref_power": [-59]},
        {"ble_ref_power": float("nan")},
        {"ble_ref_power": float("inf")},
        {"ble_category": "laptop"},
        {"area_follow_dwell_s": "soon"},
        {"area_follow_dwell_s": None},
        {"wallpaper_cycle_minutes": True},
        {"ble_beacon_uuid": "not-a-uuid"},
        {"default_speaker": "light.kitchen"},
        {"default_speaker": "media_player.foo|bar"},
        {"default_speaker": f"media_player.{'s' * 120}"},
        {"ma_player_entity": "sensor.speaker"},
        {"assigned_person": "device_tracker.phone"},
        {"assigned_person": "person.alex|bad"},
        {"camera_pinned_entity": "camera.front|bad"},
        {"camera_visible_entities": ["camera.foo|bar"]},
        {"screensaver_camera_entity": long_id},
        {"broadcast_speaker_entities": ["light.not_speaker"]},
        {"wallpaper_mode": "invalid_mode"},
        {"screensaver_photo_mode": ""},
        {"wallpaper_favorites": "photo_1"},
        {"screensaver_photo_ids": [f"img_{i}" for i in range(cleaners.MAX_PHOTO_POOL_IDS + 1)]},
        {"time_format": "99-Hour"},
        {"security_pin_policy": "always_open"},
        {"va_visual_profile": "InvalidOption"},
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_device_settings(bad_dev)

    # Area fusion, Area illuminance, Announcements, scanner offsets, alarms trailing ';', crop zoom, and media staging cap
    allowed_pir = {
        "binary_sensor.kitchen_motion",
        "binary_sensor.kitchen_mmwave",
    }
    cur_fusion = {
        "mode": "weighted",
        "threshold_pct": 50,
        "sensors": [],
    }
    assert cleaners.clean_area_fusion(
        cur_fusion,
        {
            "threshold_pct": 99,
            "sensors": [
                "binary_sensor.kitchen_mmwave",
                "binary_sensor.kitchen_mmwave",
            ],
        },
        allowed_pir,
    ) == {
        "mode": "weighted",
        "threshold_pct": 95,
        "sensors": ["binary_sensor.kitchen_mmwave"],
    }
    assert cleaners.clean_area_fusion(cur_fusion, {"threshold_pct": 5}, allowed_pir)["threshold_pct"] == 20
    assert cleaners.clean_area_fusion({}, {"mode": "BLE_ONLY"}, allowed_pir) == {"mode": "ble_only"}
    assert cleaners.clean_area_fusion({}, {"mode": "sensor_only"}, allowed_pir) == {"mode": "sensor_only"}
    assert cleaners.clean_area_fusion(cur_fusion, {"sensors": []}, allowed_pir)["sensors"] == []
    for bad_fusion in (
        {"sensors": ["binary_sensor.front_door"]},
        {"sensors": ["lock.front_door"]},
        {"sensors": "binary_sensor.kitchen_motion"},
        {"mode": "bayesian"},
        {"threshold_pct": "high"},
        {"threshold_pct": True},
        {"threshold_pct": None},
        {"threshold_pct": [50]},
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_area_fusion(cur_fusion, bad_fusion, allowed_pir)

    assert (
        cleaners.clean_area_illuminance(
            {
                "dark_lux": "corrupt",
                "bright_lux": "bad",
            },
            {},
            set(),
        )
        == {}
    )
    assert cleaners.clean_area_illuminance(
        {},
        {"dark_lux": 10.0, "bright_lux": 10.4},
        set(),
    ) == {"dark_lux": 10.0, "bright_lux": 11.0}
    for bad_lux in (
        {"dark_lux": "abc"},
        {"bright_lux": "xyz"},
        {"dark_lux": -1.0},
        {"bright_lux": 200000.0},
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_area_illuminance({}, bad_lux, set())

    slugs = {"kitchen", "desk"}
    notify = cleaners.clean_announcement(
        {
            "mode": "notify",
            "target_device": "kitchen",
            "title": " Door ",
            "message": "Hi",
            "include_camera": 1,
        },
        slugs,
    )
    assert notify["service"] == "notify"
    assert notify["include_camera"] is True
    assert notify["data"] == {
        "target_device": "kitchen",
        "title": "Door",
        "message": "Hi",
        "priority": "normal",
        "chime": True,
    }
    assert cleaners.clean_announcement(
        {
            "mode": "broadcast",
            "target_device": "occupied_areas",
            "message": "Dinner",
        },
        slugs,
    ) == {
        "service": "intercom_broadcast",
        "data": {
            "message": "Dinner",
            "target_device": "occupied_areas",
        },
        "include_camera": False,
    }
    assert cleaners.clean_announcement(
        {
            "mode": "broadcast",
            "target_device": "all",
            "message": "Dinner",
        },
        slugs,
    )["data"] == {"message": "Dinner"}
    for bad_ann in (
        {
            "mode": "notify",
            "target_device": "garage",
            "title": "t",
            "message": "m",
        },
        {
            "mode": "notify",
            "target_device": "kitchen",
            "title": "",
            "message": "m",
        },
        {
            "mode": "notify",
            "target_device": "kitchen",
            "title": "t",
            "message": "m",
            "priority": "urgent",
        },
        {
            "mode": "broadcast",
            "target_device": "kitchen",
            "message": "m",
        },
        {
            "mode": "broadcast",
            "target_device": "all",
            "message": " ",
        },
        {
            "mode": "sms",
            "target_device": "all",
            "message": "m",
        },
        {
            "mode": "broadcast",
            "target_device": "all",
            "message": "m" * 501,
        },
        {
            "mode": "notify",
            "target_device": "kitchen",
            "title": "t" * 65,
            "message": "Alert",
        },
    ):
        with pytest.raises(cleaners.SettingsScopeError):
            cleaners.clean_announcement(bad_ann, slugs)

    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_ble_scanner_offsets({"  ": 1.0}, strict=True)
    with pytest.raises(ValueError, match="at most 1"):
        normalize_ble_scanner_offsets(
            {"AA": 1.0, "BB": 2.0},
            max_entries=1,
            strict=True,
        )

    assert protocol_specs.normalize_alarms_summary("07:00|1|0;", strict=False) == "07:00|1|0"
    with pytest.raises(ValueError, match="Invalid alarm record"):
        protocol_specs.normalize_alarms_summary("07:00|1|0;", strict=True)
    assert _MAX_CROP_ZOOM == 3.0
    assert normalize_crop(0.5, 0.5, 5.0).zoom == 3.0
    assert STUDIO_CONTRACT["studio_rev"] == STUDIO_REV

    big_file = tmp_path / "huge.jpg"
    with big_file.open("wb") as fh:
        fh.seek(MAX_WALLPAPER_UPLOAD_BYTES)
        fh.write(b"\x00")
    staged, err = _stage_late_item_outside_lock(
        tmp_path,
        ("huge.jpg", "huge.jpg", big_file, "abc", None),
    )
    assert staged is None
    assert err is not None
    assert "15 MB" in err["error"]


@pytest.mark.parametrize(
    (
        "entity_id",
        "name",
        "domain",
        "dev_class",
        "cat",
        "tkey",
        "prefixes",
        "expected",
    ),
    [
        (
            "switch.pocket_home_sun",
            "Home: Sun",
            "switch",
            "",
            "config",
            None,
            (),
            "other",
        ),
        (
            "switch.pocket_home_moon",
            "Home: Moon",
            "switch",
            "",
            "config",
            None,
            (),
            "other",
        ),
        (
            "select.desk_display_assistant",
            "Assistant",
            "select",
            "",
            "config",
            "pipeline",
            ("latter_desk_display", "desk_display"),
            "voice",
        ),
        (
            "select.desk_display_finished_speaking_detection",
            "Finished speaking detection",
            "select",
            "",
            "config",
            "vad_sensitivity",
            ("desk_display",),
            "voice",
        ),
        (
            "select.desk_display_wake_word",
            "Wake word",
            "select",
            "",
            "config",
            "wake_word",
            ("desk_display",),
            "voice",
        ),
        (
            "select.desk_display_wake_word_2",
            "Wake word 2",
            "select",
            "",
            "config",
            "wake_word_n",
            ("desk_display",),
            "voice",
        ),
        (
            "assist_satellite.desk_display_assist_satellite",
            "Assist satellite",
            "assist_satellite",
            "",
            "config",
            None,
            ("desk_display",),
            "voice",
        ),
        (
            "timer_list.desk_display_timers",
            "Timers",
            "timer_list",
            "",
            "config",
            "timers",
            ("desk_display",),
            "voice",
        ),
        (
            "switch.desk_display_mute",
            "Mute",
            "switch",
            "",
            "config",
            None,
            ("desk_display",),
            "other",
        ),
        (
            "select.desk_display_voice_visual_profile",
            "Voice: Visual Profile",
            "select",
            "",
            "config",
            None,
            ("desk_display",),
            "other",
        ),
        (
            "select.desk_display_display_clock_face",
            "Display: Clock Face",
            "select",
            "",
            "config",
            None,
            ("desk_display",),
            "other",
        ),
        (
            "sensor.desk_assistant_battery_level",
            "Battery Level",
            "sensor",
            "",
            "config",
            None,
            ("desk_assistant",),
            "battery",
        ),
        (
            "binary_sensor.desk_assistant_battery_charging",
            "Battery Charging",
            "binary_sensor",
            "",
            "config",
            None,
            ("desk_assistant",),
            "battery",
        ),
        (
            "switch.desk_assistant_speaker_enable",
            "Speaker Enable",
            "switch",
            "",
            "config",
            None,
            ("desk_assistant",),
            "other",
        ),
        (
            "binary_sensor.desk_assistant_boot_button",
            "Boot Button",
            "binary_sensor",
            "",
            "config",
            None,
            ("desk_assistant",),
            "other",
        ),
        (
            "button.desk_display_actions_hibernate_device",
            "Actions: Hibernate Device",
            "button",
            "",
            "config",
            None,
            ("desk_display",),
            "actions",
        ),
        (
            "button.desk_display_actions_restart_device",
            "Actions: Restart Device",
            "button",
            "",
            "config",
            None,
            ("desk_display",),
            "actions",
        ),
        (
            "button.desk_display_restart",
            "Restart",
            "button",
            "",
            "config",
            None,
            ("desk_display",),
            "actions",
        ),
        (
            "sensor.desk_display_wi_fi_signal",
            "Wi-Fi Signal",
            "sensor",
            "signal_strength",
            "diagnostic",
            None,
            ("desk_display",),
            "network",
        ),
        (
            "sensor.desk_display_timer_ends",
            "Timer Ends",
            "sensor",
            "timestamp",
            "diagnostic",
            None,
            ("desk_display",),
            "network",
        ),
    ],
)
def test_classify_esphome_entity_sections(
    entity_id: str,
    name: str,
    domain: str,
    dev_class: str,
    cat: str,
    tkey: str | None,
    prefixes: tuple[str, ...],
    expected: str,
) -> None:
    """Verify ESPHome entity Studio section classification across voice, battery, actions, network, and other."""
    assert (
        entity_sections.classify_esphome_entity_section(
            entity_id,
            name,
            domain,
            dev_class,
            cat,
            translation_key=tkey,
            device_object_prefixes=prefixes,
        )
        == expected
    )


async def test_payload_locale_overlays_and_combined_logs(
    hass: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover Studio locale overlay sync/async preload paths and combined system + studio log extraction."""
    locales_dir = tmp_path / "locales"
    locales_dir.mkdir()
    (locales_dir / "en.json").write_text(
        '{"ignored": "English"}',
        encoding="utf-8",
    )
    (locales_dir / "fr.json").write_text(
        '{"hello": "Bonjour", "non_str": 42}',
        encoding="utf-8",
    )
    (locales_dir / "pt_BR.json").write_text(
        '{"save": "Salvar"}',
        encoding="utf-8",
    )
    (locales_dir / "bad.json").write_text("{malformed json", encoding="utf-8")
    (locales_dir / "list.json").write_text('["not_a_dict"]', encoding="utf-8")

    domain_data = get_domain_data(hass)
    orig_lang = hass.config.language
    orig_cache = dict(domain_data.studio_locale_overlays)
    orig_loaded = domain_data.studio_locales_loaded
    orig_scheduled = domain_data.studio_locales_preload_scheduled
    monkeypatch.setattr(
        common_mod,
        "__file__",
        str(tmp_path / "domains" / "common.py"),
    )

    try:
        assert common_mod.load_studio_locales_sync() == {
            "fr": {"hello": "Bonjour"},
            "pt-br": {"save": "Salvar"},
        }

        domain_data.studio_locale_overlays.clear()
        domain_data.studio_locales_loaded = False
        domain_data.studio_locales_preload_scheduled = False
        await hass.async_add_executor_job(
            common_mod._schedule_locale_preload_if_needed,
            hass,
        )
        assert common_mod.studio_locales_loaded(hass) is True
        assert domain_data.studio_locale_overlays["fr"] == {"hello": "Bonjour"}

        domain_data.studio_locale_overlays.clear()
        domain_data.studio_locales_loaded = False
        domain_data.studio_locales_preload_scheduled = False
        hass.config.language = "fr"
        preload_gate = asyncio.Event()
        orig_exec = hass.async_add_executor_job

        async def _gated_exec(target: Any, *args: Any) -> Any:
            await preload_gate.wait()
            return await orig_exec(target, *args)

        with monkeypatch.context() as mp_gate:
            mp_gate.setattr(hass, "async_add_executor_job", _gated_exec)
            assert common_mod.resolve_studio_locale_strings(hass) == {}
            assert domain_data.studio_locales_preload_scheduled is True
            common_mod._schedule_locale_preload_if_needed(hass)
            preload_gate.set()
            await hass.async_block_till_done()
        assert domain_data.studio_locales_loaded is True
        assert domain_data.studio_locales_preload_scheduled is False

        for lang, want in (
            ("pt-BR", {"save": "Salvar"}),
            ("fr-CA", {"hello": "Bonjour"}),
            ("de", {}),
            ("en-US", {}),
        ):
            hass.config.language = lang
            assert common_mod.resolve_studio_locale_strings(hass) == want

        domain_data.studio_locales_preload_scheduled = True
        with patch.object(
            common_mod,
            "load_studio_locales_sync",
            side_effect=RuntimeError("disk error"),
        ):
            await common_mod.async_preload_studio_locales(hass)
        assert domain_data.studio_locales_preload_scheduled is False

        domain_data.studio_locales_loaded = False
        domain_data.studio_locales_preload_scheduled = False
        with patch.object(common_mod, "hasattr", create=True, return_value=False):
            common_mod._schedule_locale_preload_if_needed(hass)
        pending = list(domain_data.studio_locales_preload_tasks)
        assert len(pending) == 1
        await asyncio.gather(*pending)
        await hass.async_block_till_done()
        assert domain_data.studio_locales_loaded is True
        assert not domain_data.studio_locales_preload_tasks

        reset_domain_runtime_caches(hass)
        assert common_mod.studio_locales_loaded(hass) is False
    finally:
        hass.config.language = orig_lang
        domain_data.studio_locale_overlays.clear()
        domain_data.studio_locale_overlays.update(orig_cache)
        domain_data.studio_locales_loaded = orig_loaded
        domain_data.studio_locales_preload_scheduled = orig_scheduled

    # Combined system_log + Studio event extraction across dict, list, and broken stores
    common_mod.log_studio_event(hass, "info", "studio", "Studio panel connected")
    latter_rec = MagicMock()
    latter_rec.to_dict.return_value = {
        "name": "custom_components.latter.rpc",
        "message": ["RPC push timeout"],
        "exception": "Traceback: timeout",
        "timestamp": 1700000000.0,
        "level": "error",
    }
    unrelated_rec = MagicMock()
    unrelated_rec.to_dict.return_value = {
        "name": "homeassistant.core",
        "message": ["Unrelated core message"],
        "exception": "",
        "timestamp": 1700000001.0,
        "level": "warning",
    }
    esphome_plain_rec = MagicMock()
    esphome_plain_rec.to_dict.return_value = {
        "name": "aioesphomeapi.connection",
        "message": "Disconnected from node",
        "exception": "",
        "timestamp": 0,
        "level": "WARNING",
    }
    orig_syslog = hass.data.get("system_log")
    try:
        hass.data["system_log"] = MagicMock(
            records={
                "k1": latter_rec,
                "k2": unrelated_rec,
                "k3": esphome_plain_rec,
            }
        )
        combined = common_mod.get_combined_system_and_studio_logs(hass)
        sources = [e["source"] for e in combined]
        assert {
            "studio",
            "ha:custom_components.latter.rpc",
            "ha:aioesphomeapi.connection",
        } <= set(sources)
        assert "ha:homeassistant.core" not in sources
        rpc_entry = next(e for e in combined if e["source"] == "ha:custom_components.latter.rpc")
        assert rpc_entry["message"] == "RPC push timeout\nTraceback: timeout"
        assert rpc_entry["level"] == "ERROR"
        assert rpc_entry["ts"].startswith("2023-11-14T")
        assert next(e for e in combined if e["source"] == "ha:aioesphomeapi.connection")["ts"] == ""

        hass.data["system_log"] = MagicMock(records=[latter_rec, object()])
        assert any(
            e["source"] == "ha:custom_components.latter.rpc"
            for e in common_mod.get_combined_system_and_studio_logs(hass)
        )

        class _BrokenLogHandler:
            @property
            def records(self) -> Any:
                raise RuntimeError("corrupt log store")

        hass.data["system_log"] = _BrokenLogHandler()
        fallback = common_mod.get_combined_system_and_studio_logs(hass)
        assert len(fallback) == 1
        assert fallback[0]["source"] == "studio"
    finally:
        if orig_syslog is None:
            hass.data.pop("system_log", None)
        else:
            hass.data["system_log"] = orig_syslog


def test_unit_overview_survey_rows_ws_actor_and_entity_display_name(hass: HomeAssistant) -> None:
    """Verify Overview survey rows for active BLE tracker, WS admin site_scope, hibernate offline, and display-name fallback."""
    actor = _actor_from_ws_connection(
        SimpleNamespace(hass=hass, user=SimpleNamespace(id="admin-1", is_admin=True)),
        {"expected_config_rev": 3},
    )  # type: ignore[arg-type]
    assert actor is not None
    assert actor.site_scope == "*"
    assert actor.expected_rev == 3

    hib_coord = SimpleNamespace(
        is_ble_tag=False,
        transport=SimpleNamespace(
            is_transport_unavailable=lambda: False,
            entered_hibernate=True,
        ),
    )
    assert common_mod.is_coordinator_online_for_studio(MagicMock(), hib_coord) is False  # type: ignore[arg-type]

    tracker = SimpleNamespace(
        get_scanner_calibration_telemetry=lambda: [{"scanner": "proxy_a", "rssi": -62}],
        winning_rssi=-62,
        winning_distance_m=1.4,
        packets_seen=12,
        current_area_id="office",
    )
    ble_stub = SimpleNamespace(
        subentry_id="ble_sub_1",
        device_slug="keys_tag",
        device_title="Keys",
        is_ble_tag=True,
        esphome_device_id="",
        device_group="ble_tags",
        hardware_manifest={},
        has_battery=True,
        has_ble_beacon=False,
        is_round_display=False,
        has_imu=False,
        is_roaming_device=True,
        supports_hw_jpeg=False,
        is_online=True,
        is_ble_sleep_expected=lambda: False,
        device_state=lambda *_a: None,
        device_entity=lambda *_a: None,
        presence=SimpleNamespace(
            active_area_id="office",
            active_area_name="Office",
            assigned_person="",
            ble_tracker=tracker,
            native_ble_tracking_enabled=False,
            has_assigned_area=False,
            configured_default_area="",
            ble_target_address="",
            configured_ble_category="ble_tag",
            cached_ble_model=None,
            is_device_away=lambda: False,
            get_current_area_and_distance=lambda: ("Office", {"distance_m": 1.4}),
        ),
        prefs=SimpleNamespace(
            device_config_rev=1,
            device_telemetry={},
            last_device_health=None,
        ),
        transport=SimpleNamespace(
            entered_hibernate=False,
            is_transport_unavailable=lambda: False,
        ),
        cfg=SimpleNamespace(
            device_remote_group="",
            pinned_items=[],
            has_security_pin=False,
        ),
        live_subentry_data=lambda: {},
        get_opt=lambda _k, d=None: d,
    )
    item = devices_queries_mod.build_system_device_item(
        hass,
        ble_stub,  # type: ignore[arg-type]
        current_subentry_id="ble_sub_1",
        group_name_map={},
        registries=(
            ar.async_get(hass),
            dr.async_get(hass),
            MagicMock(entities=SimpleNamespace(values=lambda: [])),
        ),
        is_online=True,
        survey_subentry_id="",
    )
    assert item["ble_survey_rows"] == [{"scanner": "proxy_a", "rssi": -62}]

    # resolve_entity_display_name fallback chain
    reg_entry = register_entity(
        hass,
        "light.kitchen_disp",
        platform="test",
        unique_id="kitchen_light_disp",
        original_name="Registry Original",
    )
    hass.states.async_set(
        "light.kitchen_disp",
        "on",
        {"friendly_name": "Kitchen Pendant"},
    )
    assert resolve_entity_display_name(hass, "light.kitchen_disp") == "Kitchen Pendant"
    assert (
        resolve_entity_display_name(
            hass,
            "light.hall",
            state=SimpleNamespace(entity_id="light.hall", attributes={}, name="Hallway Sconce"),
            reg_entry=reg_entry,
        )
        == "Hallway Sconce"
    )
    assert (
        resolve_entity_display_name(
            hass,
            "light.kitchen_disp",
            state=SimpleNamespace(
                entity_id="light.kitchen_disp",
                attributes={},
                name="light.kitchen_disp",
            ),
            reg_entry=reg_entry,
        )
        == "Registry Original"
    )
    assert (
        resolve_entity_display_name(
            hass,
            "sensor.missing_xyz",
            fallback="Custom Fallback",
        )
        == "Custom Fallback"
    )
    assert resolve_entity_display_name(hass, "sensor.missing_xyz") == "sensor.missing_xyz"


async def test_studio_payload_scopes_optimizations_telemetry_and_d098(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify Studio payload across Device/BLE/System scopes, skip_sections, single-pass group/BLE caches, telemetry, and D-098."""
    entry, sys_obj, coord = await setup_latter_hub(
        hass,
        with_device=True,
        with_ble_tag=True,
        extra_device_data={"ble_beacon_mode": "handheld_screen_off"},
    )
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]
    esp_dev_id = coord.esphome_device_id
    assert esp_dev_id is not None

    # Seed diagnostic, voice, action, and update entities (including C6 co-processor tie-breaker)
    for eid, name, state, cat, tkey in (
        (
            "select.pocket_assistant_wake_word",
            "Wake word",
            "okay_nabu",
            None,
            "wake_word",
        ),
        (
            "button.pocket_assistant_actions_find_my_device",
            "Actions: Find My Device",
            "unknown",
            None,
            None,
        ),
        (
            "update.pocket_assistant_aaa_c6_co_processor_firmware",
            "System: C6 Co-Processor Firmware",
            "off",
            "config",
            None,
        ),
        (
            "update.pocket_assistant_firmware",
            "Firmware",
            "on",
            "config",
            None,
        ),
        (
            "sensor.pocket_assistant_wifi_signal",
            "Wi-Fi signal",
            "-54",
            "diagnostic",
            None,
        ),
        (
            "sensor.pocket_assistant_ip_address",
            "IP address",
            "192.168.1.44",
            "diagnostic",
            None,
        ),
        (
            "sensor.pocket_assistant_battery_level",
            "Battery Level",
            "82",
            "diagnostic",
            None,
        ),
        (
            "binary_sensor.pocket_assistant_battery_charging",
            "Battery Charging",
            "on",
            "diagnostic",
            None,
        ),
        (
            "sensor.pocket_assistant_system_link_report",
            "System: Link Report",
            "up=7320 rst=POWERON bto=1 disc=2 rsn=0 rssi=-55/-62 n=120",
            "diagnostic",
            None,
        ),
    ):
        register_entity(
            hass,
            eid,
            platform="esphome",
            device_id=esp_dev_id,
            original_name=name,
            translation_key=tkey,
        )
        attrs: dict[str, Any] = {"friendly_name": name}
        if eid.startswith("update."):
            attrs.update(
                {
                    "installed_version": "0.9.0",
                    "latest_version": "0.9.1",
                }
            )
        if cat:
            attrs["entity_category"] = cat
        hass.states.async_set(eid, state, attrs)

    disc_dev, _ = make_esphome_device(
        hass,
        slug="kitchen_panel",
        mac="aa:bb:cc:22:33:44",
        name="Kitchen Panel",
        area_id="kitchen",
        stationary=1,
    )
    ignored_dev, _ = make_esphome_device(
        hass,
        slug="test_bench",
        mac="aa:bb:cc:22:33:55",
        name="Test Bench",
        area_id=None,
        stationary=0,
    )
    get_global_config(hass)[CONF_IGNORED_DISCOVERED_DEVICES] = [ignored_dev.id]

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "device_telemetry",
        {
            "link_json": {
                "state": "connected",
                "rssi": -58,
                "uptime_s": 7320,
                "reset_reason": "POWERON",
            },
            "int_ram_free_kb": 64,
            "int_ram_min_kb": 48,
            "int_ram_largest_kb": 32,
            "psram_min_kb": 4096,
            "ble_active": True,
            "profiler_on": False,
        },
    )
    coord.prefs.display_power_state = 2

    # 1) Full Device scope + Telemetry + Discovered/Ignored + Batchable prefs + D-098 calibration hints
    dev_payload = system_mod.build_studio_state_payload(hass, coord, include_catalog=True)
    assert dev_payload["config"]["kind"] == "device"
    assert "catalog" in dev_payload
    assert "has_display" not in dev_payload["capabilities"]
    assert "system_controls" not in dev_payload
    assert dev_payload["live"]["fw_update_available"] is True
    assert dev_payload["live"]["fw_update_entity"] == "update.pocket_assistant_firmware"
    assert dev_payload["live"]["telemetry"]["int_ram_free_kb"] == 64
    assert dev_payload["system_info"]["integration_version"] == "0.9.0"
    alex_person = next(p for p in dev_payload["catalog"]["persons"] if p["id"] == "person.alex")
    assert "(sensor.latter_system_alex_current_area)" in alex_person["name"]
    assert any(p["key"] == "time_format" for p in dev_payload["device_prefs"])

    sec_by_id = {s["id"]: s["items"] for s in dev_payload["esphome"]["sections"]}
    assert any(it["entity_id"] == "select.pocket_assistant_wake_word" for it in sec_by_id["voice"])
    assert any(
        it["entity_id"] == "button.pocket_assistant_actions_find_my_device" for it in sec_by_id["actions"]
    )

    sys_dev_map = {d["subentry_id"]: d for d in dev_payload["system_devices"]}
    latter_dev = sys_dev_map[coord.subentry_id]
    ble_dev_mac = sys_dev_map[tag_coord.subentry_id]
    assert latter_dev["has_imu"] == coord.has_imu
    assert ble_dev_mac["has_imu"] is False
    assert latter_dev["ip_address"] == "192.168.1.44"
    assert latter_dev["battery_level"] == 82
    assert latter_dev["is_charging"] is True
    assert latter_dev["is_online"] is True
    assert latter_dev["ble_beacon_mode"] == "handheld_screen_off"
    assert latter_dev["display_power_state"] == 2
    assert latter_dev["ble_transmitter_state"] == ""
    assert latter_dev["ble_transmitter_low_power"] is False
    assert ble_dev_mac["kind"] == "ble_tag"
    assert ble_dev_mac["ble_beacon_mode"] == ""
    assert ble_dev_mac["display_power_state"] is None
    assert ble_dev_mac["prefs"] == {}
    for expected_pref in (
        "clock_face",
        "wake_word_mode",
        "alert_volume",
        "ble_beacon_enabled",
        "tools_items",
        "games_items",
        "do_not_disturb",
    ):
        assert expected_pref in latter_dev["prefs"]

    disc_ids = [d["esphome_device_id"] for d in dev_payload["discovered_latter_devices"]]
    ignored_ids = [d["esphome_device_id"] for d in dev_payload["ignored_latter_devices"]]
    assert disc_dev.id in disc_ids
    assert ignored_dev.id not in disc_ids
    assert ignored_dev.id in ignored_ids

    # 2) Diet, BLE tag, and System-only (`coordinator=None`) scopes
    diet_payload = system_mod.build_studio_state_payload(hass, coord, include_catalog=False)
    assert "catalog" not in diet_payload
    assert len(diet_payload["system_devices"]) == 2

    ble_payload = system_mod.build_studio_state_payload(hass, tag_coord, include_catalog=False)
    assert ble_payload["config"]["kind"] == "ble_tag"
    assert "has_display" not in ble_payload["capabilities"]

    sys_payload = system_mod.build_studio_state_payload(hass, None, include_catalog=True)
    assert "system_config" in sys_payload
    assert "catalog" in sys_payload
    assert sys_payload["links"]["entry_id"] == entry.entry_id

    # 3) skip_sections, single-pass group resolution, and cached BLE model description
    coord.prefs.update_device_config(
        {
            **coord.device_data,
            CONF_WALLPAPER_MODE: "single",
            CONF_WALLPAPER_SOURCE: "preset:ocean_waves",
            CONF_WALLPAPER_FAVORITES: ["preset:ocean_waves", "missing_photo_id"],
            CONF_SCREENSAVER_PHOTO_IDS: ["preset:ocean_waves", "missing_ss_id"],
        }
    )
    coord.visuals.current_wallpaper = "preset:ocean_waves"
    all_skipped = (
        "discovered_ble_devices",
        "discovered_latter_devices",
        "ignored_latter_devices",
        "ble_area_signatures",
        "photo_collections",
        "locale_strings",
        "device_photo_previews",
    )
    with patch.object(
        photos_domain,
        "build_photo_pool_preview",
        side_effect=AssertionError("should not be called"),
    ):
        slim = system_mod.build_studio_state_payload(
            hass,
            coord,
            include_catalog=True,
            skip_sections=all_skipped,
        )
    for skipped_key in all_skipped:
        assert skipped_key not in slim
    assert slim["config"]["wallpaper_favorites"] == ["preset:ocean_waves"]
    assert slim["config"]["screensaver_photo_ids"] == ["preset:ocean_waves"]
    assert "preset%3Aocean_waves" in slim["live"]["active_wallpaper_thumb_url"]

    grp_calls: list[str] = []
    with patch.object(
        system_mod,
        "resolve_effective_device_group",
        side_effect=lambda *a, **kw: (
            grp_calls.append(a[1].subentry_id) or resolve_effective_device_group(*a, **kw)
        ),
    ):
        system_mod.build_studio_state_payload(hass, coord, include_catalog=False)
    assert grp_calls == [coord.subentry_id]

    tag_coord.presence.cached_ble_model = None
    with patch.object(
        presence_domain,
        "describe_ble_target_model",
        return_value="Apple AirTag",
    ) as mock_desc:
        p1 = system_mod.build_studio_state_payload(hass, tag_coord, include_catalog=False)
        p2 = system_mod.build_studio_state_payload(hass, tag_coord, include_catalog=False)
    assert mock_desc.call_count == 1
    assert (
        next(d for d in p1["system_devices"] if d["subentry_id"] == "sub_tag")["model_label"]
        == "Apple AirTag"
    )
    assert (
        next(d for d in p2["system_devices"] if d["subentry_id"] == "sub_tag")["model_label"]
        == "Apple AirTag"
    )

    # 4) Offline clears display_power_state; Companion App BLE transmitter reflects low-power vs high; stationary clears ble_beacon_mode
    set_esphome_available(hass, "pocket_assistant", False)
    hass.states.async_set("sensor.pocket_assistant_wifi_signal", "unavailable")
    hass.states.async_set("sensor.pocket_assistant_ip_address", "unavailable")
    hass.states.async_set("media_player.pocket_assistant_music", "unavailable")
    latter_offline = next(
        d
        for d in system_mod.build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == coord.subentry_id
    )
    assert latter_offline["is_online"] is False
    assert latter_offline["display_power_state"] is None
    set_esphome_available(hass, "pocket_assistant", True)

    tag_sub = entry.subentries["sub_tag"]
    hass.config_entries.async_update_subentry(
        entry,
        tag_sub,
        data={
            **tag_sub.data,
            CONF_BLE_TARGET_ADDRESS: "sensor.test_phone_ble_transmitter",
        },
    )
    hass.states.async_set(
        "sensor.test_phone_ble_transmitter",
        "Stopped",
        {
            "Transmitting power": "ultraLow",
            "Advertise mode": "lowPower",
        },
    )
    ble_off = next(
        d
        for d in system_mod.build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == "sub_tag"
    )
    assert ble_off["ble_transmitter_state"] == "Stopped"
    assert ble_off["ble_transmitter_low_power"] is True

    hass.states.async_set(
        "sensor.test_phone_ble_transmitter",
        "Transmitting",
        {
            "Transmitting power": "high",
            "Advertise mode": "lowLatency",
        },
    )
    ble_high = next(
        d
        for d in system_mod.build_studio_state_payload(hass, coord, include_catalog=False)["system_devices"]
        if d["subentry_id"] == "sub_tag"
    )
    assert ble_high["ble_transmitter_state"] == "Transmitting"
    assert ble_high["ble_transmitter_low_power"] is False

    coord.runtime.hello_manifest = {
        "v": 1,
        "w": 720,
        "h": 720,
        "shape": "rect",
        "battery": 0,
        "ble": 1,
        "stationary": 1,
    }
    wall_payload = system_mod.build_studio_state_payload(hass, coord, include_catalog=False)
    assert wall_payload["capabilities"]["has_battery"] is False
    wall_row = next(d for d in wall_payload["system_devices"] if d["subentry_id"] == coord.subentry_id)
    assert wall_row["ble_beacon_mode"] == ""
    assert wall_row["prefs"]["security_pin_policy"] == "auto"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_payload_device_system_catalog_online_and_edge_branches(
    hass: Any, make_esphome_device: Any
) -> None:
    """Cover Studio payload device/system/catalog/online/issue/config edge branches on real HA."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)
    ensure_area(hass, "Office", area_id="office")
    ensure_area(hass, "Kitchen", area_id="kitchen")

    wall_dev, wall_mac = make_esphome_device(
        hass,
        slug="wall_panel",
        mac="aa:bb:cc:dd:ee:11",
        name="Wall Panel",
        area_id="office",
        stationary=0,
        shape="square",
        with_speaker=True,
    )
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="entry_ma_test",
        version=1,
    )
    register_entity(
        hass,
        "media_player.wall_panel_ma",
        platform="music_assistant",
        config_entry=ma_entry,
        original_name="Wall Panel MA",
    )
    hass.states.async_set(
        "media_player.wall_panel_ma",
        "idle",
        {"friendly_name": "Wall Panel MA"},
    )
    register_entity(
        hass,
        "sensor.wall_panel_battery_level",
        platform="esphome",
        device_id=wall_dev.id,
        original_name="Battery Level",
    )
    hass.states.async_set("sensor.wall_panel_battery_level", "not_a_number")
    register_entity(
        hass,
        "update.wall_panel_project_firmware",
        platform="esphome",
        device_id=wall_dev.id,
        original_name="Project Firmware",
    )
    hass.states.async_set(
        "update.wall_panel_project_firmware",
        "on",
        {
            "installed_version": "0.9.0",
            "latest_version": "0.9.1",
        },
    )

    stat_dev, stat_mac = make_esphome_device(
        hass,
        slug="kitchen_panel",
        mac="aa:bb:cc:dd:ee:22",
        name="Kitchen Panel",
        area_id="kitchen",
        stationary=1,
        with_speaker=False,
    )

    probe_mac = "aa:bb:cc:dd:ee:33"
    probe_esp_entry = add_mock_entry(
        hass,
        domain="esphome",
        title="Probe Node",
        data={"device_name": "probe_node"},
        entry_id="esp_entry_probe_node",
        version=1,
    )
    probe_dev = register_device(
        hass,
        config_entry_id=probe_esp_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, probe_mac)},
        identifiers={("esphome", probe_mac)},
        name="Probe Node",
        manufacturer="Latter",
        model="probe-board",
        sw_version="0.9.0",
        area_id="office",
    )
    register_entity(
        hass,
        "button.probe_node_restart",
        platform="esphome",
        config_entry=probe_esp_entry,
        device_id=probe_dev.id,
        original_name="Restart",
    )
    hass.states.async_set("button.probe_node_restart", "unknown")
    register_entity(
        hass,
        "sensor.probe_node_temp",
        platform="esphome",
        config_entry=probe_esp_entry,
        device_id=probe_dev.id,
        original_name="Temp",
    )
    hass.states.async_set("sensor.probe_node_temp", STATE_UNAVAILABLE)
    register_entity(
        hass,
        "binary_sensor.probe_node_status",
        platform="esphome",
        config_entry=probe_esp_entry,
        device_id=probe_dev.id,
        original_name="Status",
        original_device_class="connectivity",
    )
    hass.states.async_set(
        "binary_sensor.probe_node_status",
        "off",
        {"device_class": "connectivity"},
    )

    hass.states.async_set(
        "remote.den_tv",
        "on",
        {"friendly_name": "Den TV Remote"},
    )
    hass.states.async_set(
        "calendar.main",
        "off",
        {"friendly_name": "Main Calendar"},
    )

    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_cov",
        domain=DOMAIN,
        title="Latter",
        data={},
        unique_id=DOMAIN,
        subentries_data=[
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: wall_dev.id,
                    "mac": wall_mac,
                    CONF_DEVICE_SLUG: "wall_panel",
                    CONF_DEFAULT_AREA: "office",
                    CONF_MA_PLAYER_ENTITY: "media_player.wall_panel_ma",
                    CONF_DEFAULT_SPEAKER: "media_player.wall_panel_ma",
                    CONF_BLE_BEACON_ENABLED: True,
                    "home_screen_enabled": False,
                    "start_screen": "home",
                    "clock_face": "chronograph",
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Wall Panel",
                unique_id=wall_mac,
                subentry_id="sub_square",
            ),
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: stat_dev.id,
                    "mac": stat_mac,
                    CONF_DEVICE_SLUG: "kitchen_panel",
                    CONF_DEFAULT_AREA: "",
                    CONF_BLE_BEACON_ENABLED: False,
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Kitchen Panel",
                unique_id=stat_mac,
                subentry_id="sub_stationary",
            ),
            make_subentry_dict(
                {
                    CONF_ESPHOME_DEVICE_ID: probe_dev.id,
                    "mac": probe_mac,
                    CONF_DEVICE_SLUG: "probe_node",
                    CONF_DEFAULT_AREA: "office",
                    CONF_BLE_BEACON_ENABLED: False,
                },
                subentry_type=SUBENTRY_DEVICE,
                title="Probe Node",
                unique_id=probe_mac,
                subentry_id="sub_probe",
            ),
        ],
    )
    await seed_device_hello_manifest(
        hass,
        "sub_square",
        get_test_manifest(hass, wall_dev.id),
    )
    await seed_device_hello_manifest(
        hass,
        "sub_stationary",
        get_test_manifest(hass, stat_dev.id),
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    await flush_debouncers(hass)

    sys_obj = entry.runtime_data
    wall_coord = sys_obj.coordinators["sub_square"]
    stat_coord = sys_obj.coordinators["sub_stationary"]
    probe_coord = sys_obj.coordinators["sub_probe"]

    assert common_mod.is_coordinator_online_for_studio(hass, probe_coord) is False
    probe_esp_entry.runtime_data = SimpleNamespace(available=False)
    assert common_mod.is_coordinator_online_for_studio(hass, probe_coord) is False
    probe_esp_entry.runtime_data = SimpleNamespace(available=True)
    assert common_mod.is_coordinator_online_for_studio(hass, probe_coord) is True
    register_entity(
        hass,
        "sensor.probe_node_wi_fi_signal",
        platform="esphome",
        config_entry=probe_esp_entry,
        device_id=probe_dev.id,
        original_name="Wi-Fi Signal",
    )
    hass.states.async_set("sensor.probe_node_wi_fi_signal", STATE_UNAVAILABLE)
    probe_lookup = common_mod._DeviceEntityLookup.for_device(er.async_get(hass), probe_dev.id)
    assert (
        common_mod.is_coordinator_online_for_studio(
            hass,
            probe_coord,
            lookup=probe_lookup,
        )
        is False
    )
    probe_coord.transport.entered_hibernate = True
    assert common_mod.is_coordinator_online_for_studio(hass, probe_coord) is False
    probe_coord.transport.entered_hibernate = False

    ir.async_create_issue(
        hass,
        "other_domain",
        "unrelated_1",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="unrelated",
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"device_crashed_{wall_coord.subentry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="device_crashed",
        translation_placeholders={"reason": "watchdog"},
    )

    global_cfg = get_global_config(hass)
    global_cfg["volume_overrides"] = [
        {
            "speaker": "media_player.wall_panel_music",
            "target": "number.avr_vol",
        },
        {"speaker": "", "target": "number.ignored"},
        "invalid_entry",
    ]
    assert system_mod._extract_volume_overrides_map(hass) == {
        "media_player.wall_panel_music": "number.avr_vol"
    }
    global_cfg["volume_overrides"] = "invalid"
    assert system_mod._extract_volume_overrides_map(hass) == {}

    wall_coord.prefs.display_power_state = 1
    get_domain_data(hass).ma_counterpart_cache.clear()
    wall_payload = system_mod.build_studio_state_payload(hass, wall_coord, include_catalog=True)
    assert wall_payload["config"]["default_speaker"] == "media_player.wall_panel_music"
    assert wall_payload["config"]["start_screen"] == "time_app"
    prefs_by_key = {p["key"]: p for p in wall_payload["device_prefs"]}
    assert prefs_by_key["start_screen"]["value"] == "time_app"
    assert prefs_by_key["clock_face"]["value"] == "chronograph"
    assert "chronograph" in prefs_by_key["clock_face"]["options"]
    wall_sys_row = next(d for d in wall_payload["system_devices"] if d["subentry_id"] == "sub_square")
    assert wall_sys_row["prefs"]["clock_face"] == "chronograph"
    assert wall_sys_row["battery_level"] is None
    assert wall_sys_row["status_code"] == "update"
    assert "deactivate_screensaver" in [a["key"] for a in wall_payload["quick_actions"]]
    assert any(
        i["kind"] == "device_crashed" and i["subentry_id"] == wall_coord.subentry_id
        for i in wall_payload["issues"]
    )
    assert all("issue_id" not in i and i["kind"] != "unrelated_1" for i in wall_payload["issues"])
    assert any(r["id"] == "remote.den_tv" for r in wall_payload["catalog"]["remotes"])
    assert any(c["id"] == "calendar.main" for c in wall_payload["catalog"]["calendars"])

    assert (
        devices_queries_mod._select_primary_fw_update_entity(
            [{"entity_id": "update.p4_c6_co_processor_firmware"}]
        )
        == "update.p4_c6_co_processor_firmware"
    )

    hass.states.async_set(
        "light.office_lamp",
        "on",
        {"friendly_name": "Office Lamp"},
    )
    idx = get_area_state_index(hass)
    dup_state = hass.states.get("light.office_lamp")
    orig_states_for_domain = idx.states_for_domain
    with patch.object(
        idx,
        "states_for_domain",
        side_effect=lambda dom: (
            [dup_state, dup_state] if dom == "light" else list(orig_states_for_domain(dom))
        ),
    ):
        shortcuts = system_mod._build_shortcut_entities_catalog(
            hass,
            idx,
            {"office": "Office"},
            er.async_get(hass),
        )
    assert sum(1 for item in shortcuts if item["id"] == "light.office_lamp") == 1

    dr.async_get(hass).async_update_device(stat_dev.id, area_id="kitchen")
    orig_stat_get_opt = stat_coord.get_opt
    with patch.object(
        stat_coord,
        "get_opt",
        side_effect=lambda k, d=None: "" if k == CONF_DEFAULT_AREA else orig_stat_get_opt(k, d),
    ):
        stat_payload = system_mod.build_studio_state_payload(
            hass,
            stat_coord,
            include_catalog=False,
        )
    assert stat_payload["speaker_volume"] is None
    assert stat_payload["config"]["default_area"] == "kitchen"

    dr.async_get(hass).async_update_device(stat_dev.id, area_id=None)
    await hass.async_block_till_done()
    stat_row = next(
        d
        for d in system_mod.build_system_section(hass, "sub_stationary")["system_devices"]
        if d["subentry_id"] == "sub_stationary"
    )
    assert stat_row["area_id"] == ""
    assert stat_row["area_label"] == ""
    assert stat_row["has_assigned_area"] is False

    ss_preset = next(pid for pid, p in PRESET_BY_ID.items() if p["kind"] != "dynamic_preset")
    wall_coord.prefs.update_device_config(
        {
            **wall_coord.device_data,
            "wallpaper_mode": "single",
            "wallpaper_source": DAY_NIGHT_SKY_PRESET_ID,
            "screensaver_photo_mode": "single",
            "screensaver_photo_source": ss_preset,
        }
    )
    wall_payload = system_mod.build_studio_state_payload(hass, wall_coord, include_catalog=True)
    assert "wallpapers" not in wall_payload
    assert "system_wallpapers" not in wall_payload
    assert "device_photo_previews" in wall_payload
    assert wall_payload["speaker_volume"]["name"] == "Built-in Speaker Volume"
    assert (
        f"src={quote(DAY_NIGHT_SKY_PRESET_ID, safe='')}" in wall_payload["live"]["active_wallpaper_thumb_url"]
    )
    assert f"src={quote(ss_preset, safe='')}" in wall_payload["live"]["active_screensaver_photo_thumb_url"]

    assert await hass.config_entries.async_unload(entry.entry_id) is True
