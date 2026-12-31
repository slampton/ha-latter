"""Unit tests for device reset policy, Protocol v1 `device_prefs` packing/dirty_prefs, and Universal Shortcut Engine."""

from __future__ import annotations

import ast
import json
from types import SimpleNamespace
from typing import Any, ClassVar
import unittest

from custom_components.latter import (
    protocol_codec,
    protocol_policy,
    protocol_shortcuts,
    protocol_specs,
)
from custom_components.latter.groups import device_groups as reset_policy
from custom_components.latter.studio import settings_cleaners as studio_scope
from tests.conftest import LATTER_DIR

HA_PROTO_JSON = LATTER_DIR / "protocol_v1.json"
DomainPayloadPacker = protocol_codec.DomainPayloadPacker
_PAYLOADS_MOD = SimpleNamespace(
    **(
        vars(protocol_specs)
        | vars(protocol_codec)
        | vars(protocol_policy)
        | vars(protocol_shortcuts)
    )
)


def _const_conf_values() -> set[str]:
    """Return every CONF_* string value defined in const.py."""
    values: set[str] = set()
    for node in ast.parse((LATTER_DIR / "const.py").read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(getattr(node, "value", None), ast.Constant):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id.startswith("CONF_") for t in targets):
                values.add(str(node.value.value))
    return values


class TestResetPolicy(unittest.TestCase):
    """Reset to defaults: keep/reset decision and flag validation, exercised through `reset_policy.py`."""

    CURRENT: ClassVar[dict[str, Any]] = {
        "esphome_device_id": "dev123",
        "mac": "aa:bb:cc:dd:ee:ff",
        "device_slug": "desk_assistant",
        "ma_player_entity": "media_player.desk_assistant",
        "dock_items": [{"kind": "route", "target": "app:music", "action": "", "label": "", "icon": "", "confirm": False}],
        "pinned_items": [{"kind": "entity", "target": "script.baby_help", "action": "turn_on", "label": "Baby Help", "icon": "mdi:baby-face-outline", "confirm": False}],
        "wallpaper_source": "photo:desk_beach_1234",
        "wallpaper_favorites": ["a", "b"],
        "device_custom_color": "#FF0000",
        "default_area": "kitchen",
        "native_ble_tracking": True,
        "custom_colors": [{"name": "x", "hex": "#000000"}],
    }
    DEFAULTS: ClassVar[dict[str, Any]] = {
        "device_group": "wall_panels",
        "area_categories": "pinned,scene,light,cover,fan,switch,climate,media",
        "native_ble_tracking": False,
        "ble_auto_switch": False,
        "sync_device_area": False,
        "area_handoff": False,
        "default_area": "office",
        "dock_items": protocol_specs.default_dock_items(),
        "pinned_items": [],
        "default_speaker": "media_player.desk_assistant_music",
        "esphome_device_id": "must_not_win",
    }

    def test_device_reset_keeps_identity_and_link_and_restores_defaults(self) -> None:
        out = reset_policy.reset_subentry_data(
            self.CURRENT, self.DEFAULTS, reset_policy.DEVICE_IDENTITY_KEYS
        )
        for key in ("esphome_device_id", "mac", "device_slug", "ma_player_entity"):
            self.assertEqual(out[key], self.CURRENT[key], key)
        self.assertEqual(out["dock_items"], self.DEFAULTS["dock_items"])
        self.assertEqual(out["pinned_items"], [])
        self.assertEqual(out["default_area"], "office")
        self.assertFalse(out["native_ble_tracking"])
        for dropped in ("wallpaper_source", "wallpaper_favorites", "device_custom_color", "custom_colors"):
            self.assertNotIn(dropped, out)

    def test_ble_tag_reset_keeps_name_and_address(self) -> None:
        current = {"device_slug": "alexs_phone", "ble_target_address": "AA:BB:CC:DD:EE:FF", "assigned_person": "person.alex"}
        defaults = {"device_slug": "x", "ble_target_address": "y", "assigned_person": "", "native_ble_tracking": True}
        out = reset_policy.reset_subentry_data(current, defaults, reset_policy.BLE_TAG_IDENTITY_KEYS)
        self.assertEqual(out["device_slug"], "alexs_phone")
        self.assertEqual(out["ble_target_address"], "AA:BB:CC:DD:EE:FF")
        self.assertEqual(out["assigned_person"], "")
        self.assertTrue(out["native_ble_tracking"])

    def test_missing_identity_keys_are_not_invented(self) -> None:
        out = reset_policy.reset_subentry_data({"device_slug": "x"}, {}, reset_policy.DEVICE_IDENTITY_KEYS)
        self.assertEqual(out, {"device_slug": "x"})

    def test_flag_validation(self) -> None:
        err = reset_policy.reset_flags_error
        self.assertIsNone(err(True, True, is_ble_tag=False))
        self.assertIsNone(err(True, False, is_ble_tag=False))
        self.assertIsNone(err(False, True, is_ble_tag=False))
        self.assertIsNone(err(False, True, is_ble_tag=True))
        self.assertEqual(err(False, False, is_ble_tag=False), "reset_nothing_selected")
        self.assertEqual(err(False, False, is_ble_tag=True), "reset_nothing_selected")
        self.assertEqual(err(True, True, is_ble_tag=True), "reset_ble_tag_has_no_device_settings")

    def test_field_lists_name_real_subentry_keys(self) -> None:
        """Every enumerated key is a real config key (const.py CONF_* value), and identity lists only share device_slug."""
        conf_values = _const_conf_values() | {"mac"}
        keys = reset_policy.DEVICE_IDENTITY_KEYS + reset_policy.BLE_TAG_IDENTITY_KEYS
        self.assertFalse(set(keys) - conf_values, sorted(set(keys) - conf_values))
        self.assertEqual(set(reset_policy.DEVICE_IDENTITY_KEYS) & set(reset_policy.BLE_TAG_IDENTITY_KEYS), {"device_slug"})

    def test_reset_error_keys_are_translated(self) -> None:
        strings = json.loads((LATTER_DIR / "strings.json").read_text(encoding="utf-8"))
        for key in ("reset_nothing_selected", "reset_ble_tag_has_no_device_settings", "factory_reset_unsupported", "factory_reset_failed"):
            self.assertIn(key, strings["exceptions"], key)


class TestDevicePrefsProtocol(unittest.TestCase):
    """Protocol v1 `device_prefs` packing, offline `dirty_prefs` parsing, and `PowerProfile` cascade."""

    def test_pack_device_prefs_matches_schema_field_count_and_ble_consolidation(self) -> None:
        schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        spec_fields = schema["domains"]["device_prefs"]["fields"]
        fields = _PAYLOADS_MOD.pack_device_prefs_fields(
            9,
            {
                "power_profile": "Handheld Roaming",
                "clock_face": "Chronograph",
                "screensaver_clock_face": "Split-Flap",
                "clock_show_weather": False,
                "clock_show_alarm": True,
                "alert_volume": 75,
            },
            native_ble_tracking=True,
            custom_color_hex="#112233",
        )
        self.assertEqual(len(fields), len(spec_fields))
        self.assertEqual(fields[0], 9)
        idx_by_name = {f["name"]: i for i, f in enumerate(spec_fields)}
        # D-105: all 8 clock faces (including Chronograph) are supported on every panel shape
        self.assertEqual(fields[idx_by_name["clock_face"]], "Chronograph")
        self.assertEqual(fields[idx_by_name["screensaver_clock_face"]], "Split-Flap")
        self.assertIs(fields[idx_by_name["clock_show_weather"]], False)
        self.assertIs(fields[idx_by_name["clock_show_alarm"]], True)
        self.assertIs(fields[idx_by_name["ble_beacon_enabled"]], True)
        self.assertEqual(fields[idx_by_name["theme_color_hex"]], "#112233")
        self.assertEqual(fields[idx_by_name["alert_volume"]], 75)

        round_fields = _PAYLOADS_MOD.pack_device_prefs_fields(
            9,
            {"clock_face": "Chronograph"},
            native_ble_tracking=True,
            custom_color_hex="#112233",
        )
        self.assertEqual(round_fields[idx_by_name["clock_face"]], "Chronograph")

        packer = _PAYLOADS_MOD.DomainPayloadPacker()
        _rev, wire = packer.pack("device_prefs", *fields)
        wire_d = json.loads(wire)["d"]
        self.assertEqual(len(wire_d), len(spec_fields))
        self.assertIs(wire_d["ble_beacon_enabled"], True)
        self.assertEqual(wire_d["clock_face"], "Chronograph")

    def test_parse_dirty_prefs_records_validates_and_maps_ble_beacon(self) -> None:
        raw = json.dumps(
            {
                "alert_volume": 65,
                "ble_beacon_enabled": 0,
                "screensaver_mode": "Always",
                "screensaver_photo_clock": 1,
                "weather_app_background": 0,
                "accent_color": "NotARealProfile",
                "clock_face": "Hybrid Ring",
                "home_clock_tap_action": "Clock Face",
                "local_clock_label": "  Harbor Studio  ",
                "show_utc_clock": 1,
                "do_not_disturb": 1,
                "world_clocks": "London|Europe/London;Kyoto|Asia/Tokyo",
                "alarms_summary": "06:47|1|1;08:30|0|2;09:15|1|3",
                "tools_items": "dice,flashlight,dice",
                "games_items": "blocks,bricks",
                "invalid_empty_tools": "",
            }
        )
        parsed = _PAYLOADS_MOD.parse_dirty_prefs_records(raw)
        self.assertEqual(
            parsed,
            {
                "alert_volume": 65,
                "native_ble_tracking": False,
                "screensaver_mode": "Always",
                "screensaver_photo_clock": True,
                "weather_app_background": False,
                "clock_face": "Hybrid Ring",
                "home_clock_tap_action": "Clock Face",
                "local_clock_label": "Harbor Studio",
                "show_utc_clock": True,
                "do_not_disturb": True,
                "world_clocks": "London|Europe/London;Kyoto|Asia/Tokyo",
                "alarms_summary": "06:47|1|1;08:30|0|2;09:15|1|3",
                "tools_items": "dice,flashlight",
                "games_items": "blocks,bricks",
            },
        )
        bad_raw = json.dumps({"tools_items": "", "games_items": "not_a_game"})
        self.assertEqual(_PAYLOADS_MOD.parse_dirty_prefs_records(bad_raw), {})

    def test_power_profile_retired_and_activity_sources_in_scope(self) -> None:
        for retired_key in (
            "power_profile",
            "show_speaker_shortcut",
            "show_library_shortcut",
            "docked_screensaver",
            "hold_crown_power_off",
        ):
            self.assertNotIn(retired_key, protocol_specs.DEVICE_PREF_KEYS)
            self.assertNotIn(retired_key, studio_scope.DEVICE_SETTING_KEYS)
            with self.assertRaises(studio_scope.SettingsScopeError):
                studio_scope.clean_device_settings({retired_key: "1"})
        self.assertEqual(len(protocol_specs.DEVICE_PREF_SPECS), 87)
        self.assertEqual(
            protocol_specs.DEVICE_PREF_SPEC_MAP["home_clock_tap_action"].options,
            ("Time App", "Clock Face", "None"),
        )
        self.assertEqual(
            protocol_specs.DEVICE_PREF_SPEC_MAP["home_date_tap_action"].options,
            ("Day View", "Overview", "None"),
        )
        wt_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["home_weather_tap_action"]
        self.assertEqual(
            (wt_spec.domain, wt_spec.section, wt_spec.group_tier, wt_spec.default, wt_spec.options),
            ("select", "interface", "interface", "Current Weather", ("Current Weather", "5-Day Forecast", "None")),
        )
        batt_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["home_show_battery"]
        self.assertEqual(
            (batt_spec.domain, batt_spec.section, batt_spec.group_tier, batt_spec.default, batt_spec.capability),
            ("switch", "interface", "interface", True, "battery"),
        )
        for show_key in ("home_show_date", "home_show_time", "home_show_weather"):
            sp = protocol_specs.DEVICE_PREF_SPEC_MAP[show_key]
            self.assertEqual((sp.domain, sp.section, sp.group_tier, sp.default, sp.capability),
                             ("switch", "interface", "interface", True, "always"))
        dnd_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["do_not_disturb"]
        self.assertEqual(
            (dnd_spec.domain, dnd_spec.section, dnd_spec.group_tier, dnd_spec.capability),
            ("switch", "power", None, "always"),
        )
        glass_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["glass_style"]
        self.assertEqual(
            (glass_spec.domain, glass_spec.section, glass_spec.group_tier, glass_spec.default, glass_spec.options),
            ("select", "display", "display", "Auto", ("Auto", "Clear", "Dark")),
        )
        mao_spec = protocol_specs.DEVICE_PREF_SPEC_MAP["music_auto_open"]
        self.assertEqual(
            (mao_spec.domain, mao_spec.section, mao_spec.group_tier, mao_spec.default),
            ("select", "interface", "interface", "Now Playing"),
        )
        raw_schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertTrue(all("esphome_section" not in s for s in raw_schema["device_pref_specs"]))
        self.assertEqual(protocol_specs.MAX_DOCK_ITEMS, 24)

        expected_cutoffs = {
            "okay_nabu": 230,
            "hey_jarvis": 251,
            "hey_mycroft": 254,
        }
        for model_key, default_cutoff in expected_cutoffs.items():
            sens_spec = protocol_specs.DEVICE_PREF_SPEC_MAP[f"ww_sens_{model_key}"]
            self.assertEqual(sens_spec.default, "Slightly sensitive")
            self.assertEqual(
                sens_spec.options,
                ("Slightly sensitive", "Moderately sensitive", "Very sensitive", "Custom"),
            )
            cutoff_spec = protocol_specs.DEVICE_PREF_SPEC_MAP[f"ww_cutoff_{model_key}"]
            self.assertEqual(
                (
                    cutoff_spec.domain,
                    cutoff_spec.section,
                    cutoff_spec.group_tier,
                    cutoff_spec.capability,
                    cutoff_spec.min_val,
                    cutoff_spec.max_val,
                    cutoff_spec.step,
                    cutoff_spec.default,
                ),
                ("number", "audio", None, "always", 77, 254, 1, default_cutoff),
            )

        cleaned = studio_scope.clean_device_settings(
            {
                "ww_sens_okay_nabu": "Custom",
                "ww_cutoff_okay_nabu": 240,
                "ww_cutoff_hey_jarvis": 50,
                "ww_cutoff_hey_mycroft": 255,
            }
        )
        self.assertEqual(cleaned["ww_sens_okay_nabu"], "Custom")
        self.assertEqual(cleaned["ww_cutoff_okay_nabu"], 240)
        self.assertEqual(cleaned["ww_cutoff_hey_jarvis"], 77)
        self.assertEqual(cleaned["ww_cutoff_hey_mycroft"], 254)

        spec_fields = raw_schema["domains"]["device_prefs"]["fields"]
        idx_by_name = {f["name"]: i for i, f in enumerate(spec_fields)}
        packed = _PAYLOADS_MOD.pack_device_prefs_fields(
            12, cleaned, native_ble_tracking=False, custom_color_hex="#3898FF"
        )
        self.assertEqual(packed[idx_by_name["ww_sens_okay_nabu"]], "Custom")
        self.assertEqual(packed[idx_by_name["ww_cutoff_okay_nabu"]], 240)
        self.assertEqual(packed[idx_by_name["ww_cutoff_hey_jarvis"]], 77)
        self.assertEqual(packed[idx_by_name["ww_cutoff_hey_mycroft"]], 254)

        dirty_parsed = _PAYLOADS_MOD.parse_dirty_prefs_records(
            json.dumps(
                {
                    "ww_sens_okay_nabu": "Custom",
                    "ww_cutoff_okay_nabu": 240,
                    "ww_cutoff_hey_jarvis": 50,
                    "ww_cutoff_hey_mycroft": 255,
                }
            )
        )
        self.assertEqual(
            dirty_parsed,
            {
                "ww_sens_okay_nabu": "Custom",
                "ww_cutoff_okay_nabu": 240,
                "ww_cutoff_hey_jarvis": 77,
                "ww_cutoff_hey_mycroft": 254,
            },
        )

        for key, default_val in (
            ("manual_brightness", 70),
            ("day_brightness", 80),
            ("night_brightness", 20),
            ("bedtime_brightness", 5),
        ):
            spec = protocol_specs.DEVICE_PREF_SPEC_MAP[key]
            self.assertEqual(spec.domain, "number")
            self.assertEqual(spec.default, default_val)
            self.assertEqual(spec.min_val, 1)
            self.assertEqual(spec.max_val, 100)
            self.assertEqual(spec.step, 1)
            self.assertEqual(spec.unit, "%")

        cleaned_bri = studio_scope.clean_device_settings(
            {
                "manual_brightness": 42,
                "day_brightness": 100,
                "night_brightness": 1,
                "bedtime_brightness": 12,
            }
        )
        self.assertEqual(cleaned_bri["manual_brightness"], 42)
        self.assertEqual(cleaned_bri["day_brightness"], 100)
        self.assertEqual(cleaned_bri["night_brightness"], 1)
        self.assertEqual(cleaned_bri["bedtime_brightness"], 12)
        parsed_bri = _PAYLOADS_MOD.parse_dirty_prefs_records(
            json.dumps({"manual_brightness": 55, "bedtime_brightness": 8})
        )
        self.assertEqual(parsed_bri, {"manual_brightness": 55, "bedtime_brightness": 8})

        cleaned = studio_scope.clean_device_settings(
            {
                "tap_to_wake": "Double Tap",
                "wallpaper_source": "preset:aurora",
                "activity_sources": ["timers", "calendar"],
                "home_date_tap_action": "Overview",
                "calendar_lookahead_days": 14,
                "calendar_week_start": "Monday",
            }
        )
        self.assertEqual(cleaned["tap_to_wake"], "Double Tap")
        self.assertEqual(cleaned["wallpaper_source"], "preset:aurora")
        self.assertEqual(cleaned["activity_sources"], "calendar,timers")
        self.assertEqual(cleaned["home_date_tap_action"], "Overview")
        self.assertEqual(cleaned["calendar_lookahead_days"], 14)
        self.assertEqual(cleaned["calendar_week_start"], "Monday")

        # Calendar sources, locations, and structured window chunk packing
        srcs = _PAYLOADS_MOD.calendar_sources_records(
            [
                {"entity_id": "calendar.family", "label": "Family | Shared", "color_idx": 0, "can_create": True, "can_delete": True},
                {"entity_id": "calendar.holidays", "label": "Holidays", "color_idx": 3, "can_create": False, "can_delete": False},
            ]
        )
        self.assertEqual(len(srcs), 2)
        self.assertEqual(
            srcs[0],
            {"id": "calendar.family", "l": "Family | Shared", "ci": 0, "cc": 1, "cd": 1},
        )
        self.assertEqual(
            srcs[1],
            {"id": "calendar.holidays", "l": "Holidays", "ci": 3, "cc": 0, "cd": 0},
        )

        locs = _PAYLOADS_MOD.calendar_locations_records(["Home", "Downtown HQ", "home", "", "  Gym  "])
        self.assertEqual(locs, ["Home", "Downtown HQ", "Gym"])

        win_events = [
            {
                "start_ymd": "2026-11-17",
                "end_ymd": "2026-11-17",
                "start_min": 540 + i,
                "end_min": 600 + i,
                "all_day": False,
                "cal_idx": i % 2,
                "uid": f"uid_{i}",
                "recurrence_id": "",
                "summary": f"Sync | #{i}",
                "location": "Lab",
                "description": "Notes",
            }
            for i in range(15)
        ]
        chunks = _PAYLOADS_MOD.pack_calendar_window_chunks(
            win_events, "2026-10-15", "2027-01-20", req_id=9, chunk_size=12
        )
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["chunk_index"], 0)
        self.assertEqual(chunks[0]["chunk_count"], 2)
        self.assertNotIn("map_url", chunks[0])
        self.assertIn("Sync | #0", chunks[0]["events"])
        self.assertEqual(chunks[1]["chunk_index"], 1)
        self.assertEqual(len(json.loads(chunks[1]["events"])), 3)

    def test_area_categories_parse_and_normalize(self) -> None:
        self.assertEqual(_PAYLOADS_MOD.parse_area_categories(None), [])
        self.assertEqual(
            _PAYLOADS_MOD.parse_area_categories(_PAYLOADS_MOD.DEFAULT_AREA_CATEGORIES),
            ["pinned", "scene", "light", "cover", "fan", "switch", "climate", "media"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_area_categories("media, light, bogus, media, pinned, all"),
            ["media", "light", "pinned"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.normalize_area_categories(" Media , light , media , PINNED "),
            "media,light,pinned",
        )
        for bad in ("", "   ", "bogus", "light,bogus"):
            with self.assertRaises(ValueError):
                _PAYLOADS_MOD.normalize_area_categories(bad)

    def test_home_categories_and_single_app_start_screen_coercion(self) -> None:
        self.assertEqual(_PAYLOADS_MOD.parse_home_categories(None), [])
        self.assertEqual(
            _PAYLOADS_MOD.parse_home_categories(_PAYLOADS_MOD.DEFAULT_HOME_CATEGORIES),
            ["alarm", "intercom", "thermostat", "entry", "vacuum"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_home_categories("entry, alarm, bogus, entry"),
            ["entry", "alarm"],
        )
        self.assertEqual(
            _PAYLOADS_MOD.normalize_home_categories(" Entry , alarm , entry "),
            "entry,alarm",
        )
        for bad in ("", "   ", "bogus", "entry,bogus"):
            with self.assertRaises(ValueError):
                _PAYLOADS_MOD.normalize_home_categories(bad)

        # Tools & Games CSV catalogs, normalizers, and Studio scope validation
        self.assertEqual(
            _PAYLOADS_MOD.normalize_tools_items(" Dice , flashlight , dice , COIN_FLIP "),
            "dice,flashlight,coin_flip",
        )
        with self.assertRaisesRegex(ValueError, "Keep at least one Tool enabled"):
            _PAYLOADS_MOD.normalize_tools_items("  ,  ")
        with self.assertRaisesRegex(ValueError, "Unknown Tool: calendar"):
            _PAYLOADS_MOD.normalize_tools_items("flashlight,calendar")

        self.assertEqual(
            _PAYLOADS_MOD.normalize_games_items(" blocks , archery , blocks , DROP_FOUR "),
            "blocks,archery,drop_four",
        )
        with self.assertRaisesRegex(ValueError, "Keep at least one Game enabled"):
            _PAYLOADS_MOD.normalize_games_items("")
        with self.assertRaisesRegex(ValueError, "Unknown Game: chomp"):
            _PAYLOADS_MOD.normalize_games_items("chomp")
        with self.assertRaisesRegex(ValueError, "Unknown Game: tetris"):
            _PAYLOADS_MOD.normalize_games_items("blocks,tetris")
        with self.assertRaisesRegex(ValueError, "Unknown Game: 2048"):
            _PAYLOADS_MOD.normalize_games_items("2048")
        with self.assertRaisesRegex(ValueError, "Unknown Game: memory"):
            _PAYLOADS_MOD.normalize_games_items("memory")

        cleaned_tg = studio_scope.clean_device_settings(
            {"tools_items": " dice , calculator ", "games_items": ["drop_four", "blocks"]}
        )
        self.assertEqual(cleaned_tg["tools_items"], "dice,calculator")
        self.assertEqual(cleaned_tg["games_items"], "drop_four,blocks")
        with self.assertRaisesRegex(studio_scope.SettingsScopeError, "Keep at least one Tool enabled"):
            studio_scope.clean_device_settings({"tools_items": ""})
        with self.assertRaisesRegex(studio_scope.SettingsScopeError, "Keep at least one Game enabled"):
            studio_scope.clean_device_settings({"games_items": ""})

        coerced = studio_scope.clean_device_settings({"home_screen_enabled": False})
        self.assertFalse(coerced["home_screen_enabled"])
        self.assertEqual(coerced["start_screen"], "Time App")

        kept = studio_scope.clean_device_settings(
            {"home_screen_enabled": False, "start_screen": "Area Controls", "return_to_home_timeout": "5 min"}
        )
        self.assertEqual(kept["start_screen"], "Area Controls")
        self.assertEqual(kept["return_to_home_timeout"], "5 min")

        schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        spec_fields = schema["domains"]["device_prefs"]["fields"]
        idx_by_name = {f["name"]: i for i, f in enumerate(spec_fields)}
        packed = _PAYLOADS_MOD.pack_device_prefs_fields(
            1,
            {"home_screen_enabled": False, "start_screen": "Home", "return_to_home_timeout": "1 min"},
            native_ble_tracking=False,
            custom_color_hex="",
        )
        self.assertIs(packed[idx_by_name["home_screen_enabled"]], False)
        self.assertEqual(packed[idx_by_name["start_screen"]], "Time App")
        self.assertEqual(packed[idx_by_name["return_to_home_timeout"]], "1 min")
        self.assertEqual(packed[idx_by_name["tools_items"]], _PAYLOADS_MOD.DEFAULT_TOOLS_ITEMS)
        self.assertEqual(packed[idx_by_name["games_items"]], _PAYLOADS_MOD.DEFAULT_GAMES_ITEMS)

    def test_time_app_world_clocks_alarms_and_tz_payloads(self) -> None:
        from datetime import UTC, datetime

        self.assertEqual(
            protocol_specs.sanitize_clock_label("  San  Francisco | Bay ; Home  "),
            "San Francisco Bay Home",
        )
        self.assertEqual(
            protocol_specs.sanitize_clock_label("1234567890123456789012345678901é"),
            "1234567890123456789012345678901",
        )
        cleaned_lbl = studio_scope.clean_device_settings({"local_clock_label": "  Harbor | Studio  "})
        self.assertEqual(cleaned_lbl["local_clock_label"], "Harbor Studio")

        self.assertEqual(
            protocol_specs.normalize_world_clocks_spec(
                " Akron |America/New_York ; Kyoto|Asia/Tokyo ; akron|America/New_York ; "
                "Hanoi|Asia/Bangkok ; Bangkok|Asia/Bangkok ",
                strict=True,
            ),
            "Akron|America/New_York;Kyoto|Asia/Tokyo;Hanoi|Asia/Bangkok;Bangkok|Asia/Bangkok",
        )
        self.assertEqual(
            protocol_specs.normalize_world_clocks_spec(
                "Baker Island|Etc/GMT+12;Kiritimati|Pacific/Kiritimati",
                strict=True,
            ),
            "Baker Island|Etc/GMT+12;Kiritimati|Pacific/Kiritimati",
        )
        self.assertEqual(protocol_specs.normalize_world_clocks_spec("", strict=True), "")
        for bad_wc in (
            " |America/New_York",
            "|Europe/London",
            "UTC|UTC",
            "London|Etc/UTC",
            "London|Etc/GMT+0",
            "Europe/London",
            "City|Not/AZone",
            "London|Europe/London;Tokyo|Asia/Tokyo;Kolkata|Asia/Kolkata;Sydney|Australia/Sydney;NYC|America/New_York",
        ):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_world_clocks_spec(bad_wc, strict=True)
            with self.assertRaises(studio_scope.SettingsScopeError):
                studio_scope.clean_device_settings({"world_clocks": bad_wc})

        self.assertEqual(
            protocol_specs.normalize_alarms_summary("", strict=True),
            "",
        )
        self.assertEqual(
            protocol_specs.normalize_alarms_summary("7:05|1|0", strict=True),
            "07:05|1|0",
        )
        self.assertEqual(
            protocol_specs.normalize_alarms_summary("6:07|1|0;08:30|0|2;23:59|1|3", strict=True),
            "06:07|1|0;08:30|0|2;23:59|1|3",
        )
        six_alarms = ";".join(f"{7 + i:02d}:00|0|1" for i in range(6))
        self.assertEqual(
            protocol_specs.normalize_alarms_summary(six_alarms, strict=True),
            six_alarms,
        )
        seven_alarms = ";".join(f"{7 + i:02d}:00|0|1" for i in range(7))
        for bad_alarms in (seven_alarms, "25:00|1|0;08:30|0|2", "07:60|1|0;08:30|0|2", "07:00|1|9;08:30|0|2"):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_alarms_summary(bad_alarms, strict=True)
            with self.assertRaises(studio_scope.SettingsScopeError):
                studio_scope.clean_device_settings({"alarms_summary": bad_alarms})

        summer_utc = datetime(2026, 7, 15, 18, 0, 0, tzinfo=UTC)
        local_summer, wc_summer = _PAYLOADS_MOD.build_time_zone_payloads(
            "America/Los_Angeles",
            "Westminster|Europe/London;Bengaluru|Asia/Kolkata;Hanoi|Asia/Bangkok;Bangkok|Asia/Bangkok;UTC|UTC",
            now_utc=summer_utc,
        )
        self.assertEqual(
            local_summer,
            {"z": "America/Los_Angeles", "c": "Los Angeles", "a": "PDT", "o": -420, "d": True},
        )
        self.assertEqual(
            wc_summer,
            [
                {"z": "Europe/London", "l": "Westminster", "a": "BST", "o": 60, "d": True},
                {"z": "Asia/Kolkata", "l": "Bengaluru", "a": "IST", "o": 330, "d": False},
                {"z": "Asia/Bangkok", "l": "Hanoi", "a": "ICT", "o": 420, "d": False},
                {"z": "Asia/Bangkok", "l": "Bangkok", "a": "ICT", "o": 420, "d": False},
            ],
        )

        winter_utc = datetime(2026, 1, 15, 18, 0, 0, tzinfo=UTC)
        local_winter, wc_winter = _PAYLOADS_MOD.build_time_zone_payloads(
            "America/Los_Angeles",
            "|Australia/Sydney",
            now_utc=winter_utc,
        )
        self.assertEqual(
            local_winter,
            {"z": "America/Los_Angeles", "c": "Los Angeles", "a": "PST", "o": -480, "d": False},
        )
        self.assertEqual(
            wc_winter,
            [{"z": "Australia/Sydney", "l": "Sydney", "a": "AEDT", "o": 660, "d": True}],
        )


class TestShortcutsProtocolAndPolicy(unittest.TestCase):
    """Universal Shortcut Engine: normalization, confirm defaults, explicit security verbs, live state, and multi-chunk packing."""

    def test_shortcut_item_normalization_and_confirm_defaults(self) -> None:
        # Badge style & accent catalogs stay in 1:1 parity with protocol_v1.json
        spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertEqual(
            protocol_specs.SHORTCUT_BADGE_STYLE_TOKENS,
            tuple(item["token"] for item in spec["catalogs"]["shortcut_badge_styles"]),
        )
        self.assertEqual(
            protocol_specs.SHORTCUT_ACCENT_TOKENS,
            tuple(item["token"] for item in spec["catalogs"]["shortcut_accents"]),
        )
        for d_item in protocol_specs.default_dock_items():
            self.assertEqual(d_item["badge_style"], "")
            self.assertEqual(d_item["accent"], "")

        # Entity on App Dock defaults confirm=True; entity in Pinned defaults confirm=False
        dock_ent = protocol_specs.normalize_shortcut_item(
            {
                "kind": "entity",
                "target": "Script.Baby_Help",
                "action": "turn_on",
                "label": "  Baby | Help  ",
                "icon": "baby_face_outline",
                "badge_style": "inverted",
                "accent": "gold",
            },
            is_dock=True,
        )
        assert dock_ent is not None
        self.assertEqual(dock_ent["target"], "script.baby_help")
        self.assertEqual(dock_ent["label"], "Baby Help")
        self.assertEqual(dock_ent["icon"], "mdi:baby-face-outline")
        self.assertTrue(dock_ent["confirm"])
        self.assertEqual(dock_ent["badge_style"], "inverted")
        self.assertEqual(dock_ent["accent"], "gold")

        pinned_ent = protocol_specs.normalize_shortcut_item(
            {
                "kind": "entity",
                "target": "light.nursery_lamp",
                "action": "toggle",
                "badge_style": "glass",
                "accent": "default",
            },
            is_dock=False,
        )
        assert pinned_ent is not None
        self.assertFalse(pinned_ent["confirm"])
        self.assertEqual(pinned_ent["badge_style"], "")
        self.assertEqual(pinned_ent["accent"], "")

        styled_route = protocol_specs.normalize_shortcut_item(
            {
                "kind": "route",
                "target": "weather:moon",
                "label": "Moon",
                "badge_style": "inverted",
                "accent": "primary",
            },
            is_dock=False,
        )
        assert styled_route is not None
        self.assertEqual(styled_route["badge_style"], "inverted")
        self.assertEqual(styled_route["accent"], "primary")

        # Strict mode rejects unknown badge_style or accent on both route and entity items
        for bad_item in (
            {"kind": "route", "target": "weather:moon", "badge_style": "solid"},
            {"kind": "route", "target": "weather:moon", "accent": "purple"},
            {"kind": "entity", "target": "light.desk", "action": "toggle", "badge_style": "flat"},
            {"kind": "entity", "target": "light.desk", "action": "toggle", "accent": "teal"},
        ):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_shortcut_item(bad_item, is_dock=False, strict=True)
            lenient = protocol_specs.normalize_shortcut_item(bad_item, is_dock=False, strict=False)
            assert lenient is not None
            self.assertEqual(lenient["badge_style"], "")
            self.assertEqual(lenient["accent"], "")

        # Legacy settings:root / app:settings routes are rejected on dock (strict=True) or dropped (strict=False)
        for bad_settings in ("settings:root", "app:settings"):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_shortcut_item(
                    {"kind": "route", "target": bad_settings}, is_dock=True
                )
            self.assertIsNone(
                protocol_specs.normalize_shortcut_item(
                    {"kind": "route", "target": bad_settings},
                    is_dock=True,
                    strict=False,
                )
            )
        # app:pinned is dock_only — rejected inside Pinned App
        with self.assertRaises(ValueError):
            protocol_specs.normalize_shortcut_item({"kind": "route", "target": "app:pinned"}, is_dock=False)

        # lock and alarm_control_panel NEVER allow toggle
        for bad_target in ("lock.front_door", "alarm_control_panel.home_alarm"):
            with self.assertRaises(ValueError):
                protocol_specs.normalize_shortcut_item(
                    {"kind": "entity", "target": bad_target, "action": "toggle"},
                    is_dock=False,
                )

    def test_live_state_and_entity_icon_resolution(self) -> None:
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("light", "on"), 1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("light", "off"), 0)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("light", "unavailable"), 2)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("scene", "scening"), -1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("lock", "unlocked"), 1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("lock", "locked"), 0)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("cover", "open"), 1)
        self.assertEqual(_PAYLOADS_MOD.resolve_shortcut_live_state("cover", "closed"), 0)
        self.assertEqual(
            _PAYLOADS_MOD.resolve_shortcut_entity_icon("cover", device_class="garage", state="open"),
            "mdi:garage-open",
        )
        self.assertEqual(
            _PAYLOADS_MOD.resolve_shortcut_entity_icon("switch", entity_icon="mdi:coffee-maker"),
            "mdi:coffee-maker",
        )

    def test_multi_chunk_shortcuts_packing_shares_single_revision(self) -> None:
        packer = DomainPayloadPacker(epoch=777)
        dock_recs = _PAYLOADS_MOD.shortcut_records(
            [
                {"kind": "route", "target": "app:pinned", "action": "", "label": "", "icon": "", "confirm": False, "state": -1},
                {
                    "kind": "entity",
                    "target": "scene.movie_night",
                    "action": "turn_on",
                    "label": "Movie",
                    "icon": "mdi:movie-open",
                    "confirm": True,
                    "state": -1,
                    "badge_style": "inverted",
                    "accent": "gold",
                },
            ],
            max_records=protocol_specs.MAX_DOCK_ITEMS,
        )
        pinned_items = [
            {
                "kind": "entity",
                "target": f"switch.zone_{idx}",
                "action": "toggle",
                "label": f"Zone {idx}",
                "icon": "mdi:toggle-switch",
                "confirm": False,
                "state": idx % 2,
                "badge_style": "inverted" if idx == 0 else "",
                "accent": "red" if idx == 0 else "",
                **({"page": 0, "col": 1, "row": 0, "col_span": 2, "row_span": 1} if idx == 1 else {}),
            }
            for idx in range(25)
        ]
        pinned_recs = _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS)
        title_recs = _PAYLOADS_MOD.pinned_page_title_records({"2": "Office", "0": "Favorites"})
        rev1, frames1 = packer.pack_shortcuts(dock_recs, pinned_recs, pinned_page_titles=title_recs)
        self.assertEqual(rev1, 1)
        self.assertEqual(len(frames1), 2)

        # Chunk 0 carries dock_items + first 18 pinned items + pinned_page_titles; Chunk 1 carries empty dock_items + remaining 7 pinned items + empty titles
        env0 = json.loads(frames1[0])
        env1 = json.loads(frames1[1])
        self.assertEqual((env0["v"], env0["e"], env0["r"]), (1, 777, 1))
        self.assertEqual((env1["v"], env1["e"], env1["r"]), (1, 777, 1))
        self.assertEqual((env0["d"]["chunk_index"], env0["d"]["chunk_count"]), (0, 2))
        self.assertEqual((env1["d"]["chunk_index"], env1["d"]["chunk_count"]), (1, 2))
        dock_wire_rows = env0["d"]["dock_items"]
        self.assertEqual(dock_wire_rows[0]["k"], "route")
        self.assertEqual(dock_wire_rows[0]["t"], "app:pinned")
        self.assertEqual(
            dock_wire_rows[1],
            {
                "k": "entity",
                "t": "scene.movie_night",
                "a": "turn_on",
                "l": "Movie",
                "i": "mdi:movie-open",
                "cf": 1,
                "bs": "inverted",
                "ac": "gold",
            },
        )
        self.assertEqual(env1["d"].get("dock_items", []), [])
        self.assertEqual(env0["d"]["pinned_total"], 25)
        self.assertEqual(env1["d"]["pinned_total"], 25)
        pinned_wire_rows0 = env0["d"]["pinned_items"]
        self.assertEqual(len(pinned_wire_rows0), _PAYLOADS_MOD.SHORTCUTS_CHUNK_SIZE)
        self.assertEqual(pinned_wire_rows0[0]["t"], "switch.zone_0")
        self.assertEqual(pinned_wire_rows0[0]["bs"], "inverted")
        self.assertEqual(pinned_wire_rows0[0]["ac"], "red")
        self.assertEqual((pinned_wire_rows0[1]["p"], pinned_wire_rows0[1]["c"], pinned_wire_rows0[1]["r"], pinned_wire_rows0[1]["cs"]), (0, 1, 0, 2))
        self.assertEqual(len(env1["d"]["pinned_items"]), 25 - _PAYLOADS_MOD.SHORTCUTS_CHUNK_SIZE)
        self.assertEqual(env0["d"]["pinned_page_titles"], {"0": "Favorites", "2": "Office"})
        self.assertEqual(env1["d"].get("pinned_page_titles", {}), {})

        # Identical snapshot preserves rev; mutated state, accent, or page title increments rev across all chunks
        rev_same, _ = packer.pack_shortcuts(dock_recs, pinned_recs, pinned_page_titles=title_recs)
        self.assertEqual(rev_same, 1)
        pinned_items[0]["state"] = 1
        rev2, frames2 = packer.pack_shortcuts(
            dock_recs,
            _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS),
            pinned_page_titles=title_recs,
        )
        self.assertEqual(rev2, 2)
        self.assertTrue(all((json.loads(f)["e"], json.loads(f)["r"]) == (777, 2) for f in frames2))

        pinned_items[0]["accent"] = "green"
        rev3, frames3 = packer.pack_shortcuts(
            dock_recs,
            _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS),
            pinned_page_titles=title_recs,
        )
        self.assertEqual(rev3, 3)
        self.assertEqual(json.loads(frames3[0])["d"]["pinned_items"][0]["ac"], "green")

        rev4, frames4 = packer.pack_shortcuts(
            dock_recs,
            _PAYLOADS_MOD.shortcut_records(pinned_items, max_records=protocol_specs.MAX_PINNED_ITEMS),
            pinned_page_titles=_PAYLOADS_MOD.pinned_page_title_records({"0": "Media Wall"}),
        )
        self.assertEqual(rev4, 4)
        self.assertEqual(json.loads(frames4[0])["d"]["pinned_page_titles"], {"0": "Media Wall"})
        self.assertEqual(json.loads(frames4[1])["d"].get("pinned_page_titles", {}), {})

    def test_extended_prefs_and_doorbell_reply_wire_roundtrip(self) -> None:
        """0/6 alarms, nav_bar_overflow, screensaver clock toggles, ww_cutoff_*, and doorbell_reply_phrases pack cleanly."""
        schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        idx_by_name = {f["name"]: i for i, f in enumerate(schema["domains"]["device_prefs"]["fields"])}
        six_alarms = ";".join(f"{6 + i:02d}:15|1|{i % 4}" for i in range(6))

        empty_fields = _PAYLOADS_MOD.pack_device_prefs_fields(
            1,
            {"alarms_summary": "", "nav_bar_overflow": "More Menu", "screensaver_clock_face": "Split-Flap", "clock_show_weather": False, "clock_show_alarm": False, "ww_cutoff_okay_nabu": 195},
            native_ble_tracking=False,
            custom_color_hex="#3898FF",
        )
        self.assertEqual(empty_fields[idx_by_name["alarms_summary"]], "")
        self.assertEqual(empty_fields[idx_by_name["nav_bar_overflow"]], "More Menu")
        self.assertEqual(empty_fields[idx_by_name["screensaver_clock_face"]], "Split-Flap")
        self.assertIs(empty_fields[idx_by_name["clock_show_weather"]], False)
        self.assertIs(empty_fields[idx_by_name["clock_show_alarm"]], False)
        self.assertEqual(empty_fields[idx_by_name["ww_cutoff_okay_nabu"]], 195)

        dirty_roundtrip = _PAYLOADS_MOD.parse_dirty_prefs_records(
            json.dumps(
                {
                    "alarms_summary": "",
                    "nav_bar_overflow": "More Menu",
                    "screensaver_clock_face": "Hybrid Ring",
                    "clock_show_weather": 0,
                    "clock_show_alarm": 1,
                    "ww_cutoff_okay_nabu": 195,
                    "ww_cutoff_hey_mycroft": 220,
                }
            )
        )
        self.assertEqual(
            dirty_roundtrip,
            {
                "alarms_summary": "",
                "nav_bar_overflow": "More Menu",
                "screensaver_clock_face": "Hybrid Ring",
                "clock_show_weather": False,
                "clock_show_alarm": True,
                "ww_cutoff_okay_nabu": 195,
                "ww_cutoff_hey_mycroft": 220,
            },
        )
        self.assertEqual(
            _PAYLOADS_MOD.parse_dirty_prefs_records(json.dumps({"screensaver_clock_face": "Bogus Face"})),
            {},
        )
        dirty_six = _PAYLOADS_MOD.parse_dirty_prefs_records(json.dumps({"alarms_summary": six_alarms}))
        self.assertEqual(dirty_six["alarms_summary"], six_alarms)

        reply_recs = _PAYLOADS_MOD.doorbell_reply_phrase_records(
            ["One moment; please!", "Leave | at \\ door"]
        )
        self.assertEqual(
            reply_recs,
            ["One moment; please!", "Leave | at \\ door"],
        )
