"""Unit tests for Protocol v1 schema parity, DomainPayloadPacker, compact JSON builders, and absent values."""

from __future__ import annotations

import base64
import json
from typing import Any
import unittest

from homeassistant.core import HomeAssistant

from custom_components.latter import (
    protocol_codec as _PAYLOADS_MOD,
    protocol_shortcuts,
)
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_REMOTES_LIST,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
)
from custom_components.latter.coordinator.protocol_transport import resolve_shortcut_wire_items
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.protocol_codec import (
    CAMERAS_CHUNK_SIZE,
    HOME_HUB_CHUNK_SIZE,
    REMOTE_CHUNK_SIZE,
    DomainPayloadPacker,
    ProtoTruncationTracker,
    bind_proto_truncation_tracker,
    get_proto_truncation_stats,
)
from custom_components.latter.protocol_shortcuts import SHORTCUT_VALUE_TEXT_MAX, shortcut_records
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
from tests.conftest import LATTER_DIR, REPO_ROOT

HA_PROTO_JSON = LATTER_DIR / "protocol_v1.json"
CORE_PROTO_JSON = REPO_ROOT.parent / "esphome-latter-core" / "protocol" / "latter_v1.json"
clean_proto_text = _PAYLOADS_MOD.clean_proto_text


class TestProtocolV1Contract(unittest.TestCase):
    """Verify Protocol v1 schema parity, field counts, and packing/hashing invariants."""

    def setUp(self) -> None:
        self.schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))

    def test_schema_files_byte_identical(self) -> None:
        """Both repos must carry a byte-identical Protocol v1 JSON specification."""
        self.assertTrue(HA_PROTO_JSON.is_file(), f"Missing {HA_PROTO_JSON}")
        if CORE_PROTO_JSON.is_file():
            self.assertEqual(
                HA_PROTO_JSON.read_bytes(),
                CORE_PROTO_JSON.read_bytes(),
                "ha-latter/custom_components/latter/protocol_v1.json and esphome-latter-core/protocol/latter_v1.json differ",
            )

    def test_domain_field_counts_and_contiguous_indices(self) -> None:
        """Every Protocol v1 domain must have contiguous 3..COUNT-1 indices matching expected counts."""
        expected_counts = {
            "area_telemetry": 11,
            "device_media_urls": 3,
            "device_runtime_config": 7,
            "home_hub_catalog": 8,
            "home_hub_live": 6,
            "cameras_catalog": 8,
            "intercom_call": 12,
            "intercom_peers": 1,
            "active_media": 21,
            "remote_catalog": 4,
            "remote_live": 10,
            "weather_forecast": 15,
            "calendar_agenda": 4,
            "device_prefs": 94,
            "device_prefs_patch": 4,
            "shortcuts": 6,
            "icon_pack": 1,
        }
        domains = self.schema.get("domains", {})
        self.assertEqual(set(domains.keys()), set(expected_counts.keys()))
        for dom_name, expected_len in expected_counts.items():
            fields = domains[dom_name]["fields"]
            self.assertEqual(
                len(fields),
                expected_len,
                f"Domain {dom_name} expected {expected_len} fields, got {len(fields)}",
            )
            names = [f["name"] for f in fields]
            enums = [f["cpp_enum"] for f in fields]
            self.assertEqual(len(set(names)), expected_len)
            self.assertEqual(len(set(enums)), expected_len)
            self.assertTrue(all("index" not in f for f in fields))

    def test_content_hashed_revision_and_json_envelope(self) -> None:
        """Unchanged domain content must not bump rev; control characters must be sanitized in JSON."""
        packer = DomainPayloadPacker(epoch=1761900000)
        self.assertEqual(clean_proto_text("a\x1fb\nc"), "a b c")
        for dom_name, dom_spec in self.schema["domains"].items():
            field_count = len(dom_spec["fields"])
            sample_fields = [f"val_{i}\x1finjected\nline" for i in range(field_count)]
            rev1, packed1 = packer.pack(dom_name, *sample_fields)
            self.assertEqual(rev1, 1)
            env = json.loads(packed1)
            self.assertEqual(env["v"], 1)
            self.assertEqual(env["e"], 1761900000)
            self.assertEqual(env["r"], 1)
            self.assertEqual(
                len(env["d"]),
                field_count,
                f"Domain {dom_name} packed field count mismatch",
            )

            # Identical content -> rev stays 1
            rev2, packed2 = packer.pack(dom_name, *sample_fields)
            self.assertEqual(rev2, 1)
            self.assertEqual(packed1, packed2)

            # Mutated field -> rev increments to 2
            mutated = list(sample_fields)
            mutated[0] = "changed_value"
            rev3, packed3 = packer.pack(dom_name, *mutated)
            self.assertEqual(rev3, 2)
            self.assertNotEqual(packed2, packed3)

        # Reconnect / device_hello -> increments rev across all domains
        packer.force_republish_all_domains()
        rev_after_reset, _ = packer.pack(
            "remote_live",
            1,
            0,
            2,
            "10",
            "",
            None,
            False,
            0,
            1,
            False,
        )
        self.assertEqual(rev_after_reset, 3)

    def test_lyrics_track_key_json_encoding(self) -> None:
        """Lyrics track_key emits compact JSON `[title, artist]` symmetrically with firmware `build_music_track_key()`."""
        from custom_components.latter.media.lyrics import build_lyrics_track_key

        self.assertEqual(build_lyrics_track_key("", "Artist"), "")
        self.assertEqual(
            build_lyrics_track_key("Would?", "Alice In Chains"),
            '["Would?","Alice In Chains"]',
        )
        self.assertEqual(
            json.loads(build_lyrics_track_key("Part 1 | Part 2; C\\D", 'A "B"')),
            ["Part 1 | Part 2; C\\D", 'A "B"'],
        )

    def test_show_notification_includes_alert_id(self) -> None:
        """latter_show_notification device action must include alert_id for deduplication."""
        notif_vars = (
            self.schema.get("device_actions", {})
            .get("latter_show_notification", {})
            .get("variables", {})
        )
        self.assertEqual(notif_vars.get("alert_id"), "int")


class TestCalendarAgendaRecords(unittest.TestCase):
    """calendar_agenda.summary: 0x1E-joined time|title|location|all_day records, sanitized and capped."""

    def setUp(self) -> None:
        from datetime import date, datetime

        self.p = _PAYLOADS_MOD
        self.today = date(2026, 11, 8)  # a Sunday
        self.dt = datetime

    def ev(self, y: int, m: int, d: int, hh: int = 0, mm: int = 0, **kw: Any) -> dict[str, Any]:
        return {"start_dt": self.dt(y, m, d, hh, mm), "summary": "Event", "location": "", "all_day": False, **kw}

    def test_spec_names_the_record_layout(self) -> None:
        spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertEqual(spec["wire_encoding"], "json")
        self.assertGreaterEqual(int(spec["protocol_rev"]), 1)
        summary = spec["domains"]["calendar_agenda"]["fields"][0]
        self.assertEqual((summary["name"], summary["type"]), ("summary", "array"))

    def test_time_labels(self) -> None:
        label = self.p.calendar_time_label
        t = self.today
        self.assertEqual(label(self.dt(2026, 11, 8, 14, 30), t, False), "TODAY 14:30")
        self.assertEqual(label(self.dt(2026, 11, 7, 23, 0), t, False), "TODAY 23:00")  # under way
        self.assertEqual(label(self.dt(2026, 11, 9, 9, 0), t, False), "TOM 09:00")
        self.assertEqual(label(self.dt(2026, 11, 13, 18, 0), t, False), "FRI 18:00")
        self.assertEqual(label(self.dt(2026, 11, 20, 8, 5), t, False), "NOV 20 08:05")
        self.assertEqual(label(self.dt(2026, 11, 8), t, True), "TODAY ALL DAY")
        self.assertEqual(label(self.dt(2026, 11, 9), t, True), "TOM ALL DAY")
        self.assertEqual(label(self.dt(2026, 11, 12), t, True), "THU ALL DAY")
        self.assertEqual(label(self.dt(2026, 12, 1), t, True), "DEC 01")
        for case in ("TODAY ALL DAY", "NOV 20 08:05", "WED 18:00"):
            self.assertLessEqual(len(case), self.p.CALENDAR_TIME_MAX)

    def test_encoding_layout_and_all_day(self) -> None:
        events = [
            self.ev(2026, 11, 8, 14, 30, summary="Dentist", location="12 Main St"),
            self.ev(2026, 11, 9, all_day=True, summary="Trip"),
        ]
        records = self.p.calendar_agenda_records(events, self.today)
        self.assertEqual(
            records,
            [
                {"t": "TODAY 14:30", "ti": "Dentist", "l": "12 Main St", "ad": 0},
                {"t": "TOM ALL DAY", "ti": "Trip", "l": "", "ad": 1},
            ],
        )
        _rev, packed = DomainPayloadPacker(epoch=7).pack("calendar_agenda", records, 2, [], [])
        env = json.loads(packed)
        self.assertEqual(env["d"]["summary"], records)
        self.assertEqual(env["d"]["count"], 2)

    def test_no_events_is_empty_list(self) -> None:
        records = self.p.calendar_agenda_records([], self.today)
        _rev, packed = DomainPayloadPacker(epoch=7).pack("calendar_agenda", records, 0, [], [])
        env = json.loads(packed)
        self.assertEqual(env["d"], {"count": 0})

    def test_sanitizing_strips_control_chars_and_preserves_punctuation(self) -> None:
        nasty = "A|B\\C;D\x1fE\x1eF\x1dG\nH\r\tI\x00J\u2028K  \u00a0 L"
        clean = self.p.clean_proto_text(nasty)
        self.assertEqual(clean, "A|B\\C;D E F G H I J K L")
        records = self.p.calendar_agenda_records(
            [self.ev(2026, 11, 8, 9, 0, summary=nasty, location=' Area | 2; "B"\\1\n')], self.today
        )
        self.assertEqual(records[0]["l"], 'Area | 2; "B"\\1')
        packed = DomainPayloadPacker(epoch=7).pack("calendar_agenda", records, 1, [], [])[1]
        env = json.loads(packed)
        self.assertEqual(env["d"]["summary"][0]["l"], 'Area | 2; "B"\\1')

    def test_clean_proto_text_ascii_and_unicode_parity(self) -> None:
        """Control chars (0x00-0x1F, 0x7F) and Unicode separators collapse to single spaces."""
        all_ctrl = "".join(chr(c) for c in range(0x20)) + "\x7f"
        self.assertEqual(
            self.p.clean_proto_text(f"Hello{all_ctrl}World|a;b\\c"),
            "Hello World|a;b\\c",
        )
        unicode_in = "Café\u2028Line\u2029Two\u00a0|ok;yes\\no\x07end"
        self.assertEqual(
            self.p.clean_proto_text(unicode_in),
            "Café Line Two |ok;yes\\no end",
        )

    def test_caps(self) -> None:
        events = [
            self.ev(2026, 11, 8, 8 + i, 0, summary="T" * 200, location="L" * 200) for i in range(9)
        ]
        records = self.p.calendar_agenda_records(events, self.today)
        self.assertEqual(len(records), self.p.CALENDAR_MAX_RECORDS)
        self.assertEqual(self.p.CALENDAR_MAX_RECORDS, 5)
        for rec in records:
            self.assertLessEqual(len(rec["t"]), self.p.CALENDAR_TIME_MAX)
            self.assertEqual(len(rec["ti"]), self.p.CALENDAR_TITLE_MAX)
            self.assertEqual(len(rec["l"]), self.p.CALENDAR_LOCATION_MAX)
            self.assertIn(rec["ad"], (0, 1))
        # Cutting never leaves trailing whitespace.
        self.assertEqual(self.p.clean_proto_text("abc def", 4), "abc")

    def test_rev_is_deterministic(self) -> None:
        events = [self.ev(2026, 11, 8, 9, 0, summary="Standup"), self.ev(2026, 11, 10, 12, 0, summary="Lunch")]
        a = DomainPayloadPacker(epoch=7)
        b = DomainPayloadPacker(epoch=7)
        r1 = a.pack("calendar_agenda", self.p.calendar_agenda_records(events, self.today), 2, [], [])
        r2 = a.pack("calendar_agenda", self.p.calendar_agenda_records(list(events), self.today), 2, [], [])
        r3 = b.pack("calendar_agenda", self.p.calendar_agenda_records(events, self.today), 2, [], [])
        self.assertEqual(r1, r2)
        self.assertEqual(r1, r3)
        r4 = a.pack("calendar_agenda", self.p.calendar_agenda_records(events[:1], self.today), 1, [], [])
        self.assertEqual(r4[0], r1[0] + 1)

    def test_clean_proto_text_strips_control_chars(self) -> None:
        self.assertEqual(clean_proto_text("a\x1eb"), "a b")


class TestStructuredJsonFields(unittest.TestCase):
    """Every array/object field encodes as compact JSON with canonical short keys."""

    def setUp(self) -> None:
        self.p = _PAYLOADS_MOD
        self.spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))

    def test_every_structured_field_uses_canonical_builders(self) -> None:
        structured_fields = {
            (dom, f["name"])
            for dom, spec in self.spec["domains"].items()
            for f in spec["fields"]
            if f["type"] in ("array", "object")
        }
        self.assertEqual(
            structured_fields,
            {
                ("cameras_catalog", "cameras_summary"),
                ("cameras_catalog", "doorbell_reply_phrases"),
                ("cameras_catalog", "screensaver_cameras"),
                ("device_runtime_config", "local_tz_info"),
                ("device_runtime_config", "world_clocks_summary"),
                ("home_hub_catalog", "broadcast_phrases"),
                ("home_hub_catalog", "alarms_meta"),
                ("home_hub_catalog", "thermostats_meta"),
                ("home_hub_catalog", "locks_meta"),
                ("home_hub_catalog", "garages_meta"),
                ("home_hub_catalog", "vacuums_meta"),
                ("home_hub_live", "alarms_state"),
                ("home_hub_live", "thermostats_state"),
                ("home_hub_live", "locks_state"),
                ("home_hub_live", "garages_state"),
                ("home_hub_live", "vacuums_state"),
                ("area_telemetry", "area_ambient_light"),
                ("area_telemetry", "area_climates_summary"),
                ("remote_catalog", "slots_meta"),
                ("device_prefs_patch", "changes"),
                ("weather_forecast", "forecast_5d"),
                ("calendar_agenda", "summary"),
                ("calendar_agenda", "calendars_meta"),
                ("calendar_agenda", "locations_catalog"),
                ("shortcuts", "dock_items"),
                ("shortcuts", "pinned_items"),
                ("shortcuts", "pinned_page_titles"),
                ("icon_pack", "icons"),
                ("intercom_peers", "peers"),
            },
        )

    def test_cameras(self) -> None:
        recs = self.p.camera_records(
            [
                {
                    "entity_id": "camera.front",
                    "name": "Front | Door\n",
                    "area_id": "porch",
                    "caps": 63,
                    "unlock_entity": "lock.front_door",
                },
                {"entity_id": "camera.yard", "name": "Y" * 80, "area_id": "", "caps": 1},
            ]
        )
        self.assertEqual(
            recs[0],
            {
                "id": "camera.front",
                "n": "Front | Door",
                "a": "porch",
                "c": 63,
                "u": "lock.front_door",
            },
        )
        self.assertEqual(recs[1]["n"], "Y" * self.p.CAMERA_NAME_MAX)
        self.assertEqual(recs[1]["a"], "")
        self.assertEqual(recs[1]["c"], 1)
        self.assertNotIn("u", recs[1])
        many = [{"entity_id": f"camera.c{i}", "name": "c", "area_id": "", "caps": 0} for i in range(70)]
        self.assertEqual(len(self.p.camera_records(many)), self.p.CAMERAS_MAX_RECORDS)
        self.assertEqual(self.p.CAMERAS_MAX_RECORDS, 64)
        self.assertEqual(self.p.camera_records([]), [])

    def test_broadcast_phrases(self) -> None:
        recs = self.p.broadcast_phrase_records(
            [
                "Dinner is ready",
                "  Come upstairs  ",
                "Dinner is ready",
                "",
                "A" * 80,
            ]
        )
        self.assertEqual(
            recs,
            ["Dinner is ready", "Come upstairs", "A" * self.p.BROADCAST_PHRASE_MAX_LEN],
        )
        self.assertEqual(
            len(self.p.broadcast_phrase_records([f"Phrase {i}" for i in range(40)])),
            self.p.BROADCAST_PHRASES_MAX_RECORDS,
        )
        self.assertEqual(self.p.BROADCAST_PHRASES_MAX_RECORDS, 32)
        self.assertEqual(self.p.broadcast_phrase_records([]), [])

    def test_home_hub_and_area_climate_records(self) -> None:
        alarms_meta = self.p.alarm_meta_records(
            [{"entity_id": "alarm_control_panel.home", "name": "Home | Main", "area_id": "entry", "caps": 13}]
        )
        self.assertEqual(alarms_meta, [{"id": "alarm_control_panel.home", "n": "Home | Main", "a": "entry", "c": 13}])
        alarms_state = self.p.alarm_state_records([{"state": "armed_home"}])
        self.assertEqual(alarms_state, ["armed_home"])
        therms_meta = self.p.thermostat_meta_records(
            [{"entity_id": "climate.main", "name": "Main|Zone", "area_id": "living", "caps": 7}]
        )
        self.assertEqual(therms_meta, [{"id": "climate.main", "n": "Main|Zone", "a": "living", "c": 7}])
        therms_state = self.p.thermostat_state_records(
            [{"state": "heat", "target_temp": 72, "current_temp": 70.5}]
        )
        self.assertEqual(therms_state, [{"s": "heat", "t": 72, "c": 70.5}])
        locks_meta = self.p.entry_meta_records(
            [{"entity_id": "lock.front", "name": "Front Door", "area_id": "entry"}],
            max_records=self.p.LOCKS_MAX_RECORDS,
        )
        self.assertEqual(locks_meta, [{"id": "lock.front", "n": "Front Door", "a": "entry"}])
        locks_state = self.p.entry_state_records(
            [{"state": "locked"}],
            max_records=self.p.LOCKS_MAX_RECORDS,
        )
        self.assertEqual(locks_state, ["locked"])
        vacs_meta = self.p.vacuum_meta_records(
            [{"entity_id": "vacuum.main", "name": "Downstairs Vac", "area_id": "living", "caps": 7}]
        )
        self.assertEqual(vacs_meta, [{"id": "vacuum.main", "n": "Downstairs Vac", "a": "living", "c": 7}])
        vacs_state = self.p.vacuum_state_records([{"state": "docked"}])
        self.assertEqual(vacs_state, ["docked"])
        climates = self.p.area_climate_records(
            [{"entity_id": "climate.office", "name": "Office Split", "state": "cool", "target_temp": 70, "current_temp": 73.2, "caps": 15}]
        )
        self.assertEqual(
            climates,
            [{"id": "climate.office", "n": "Office Split", "s": "cool", "t": 70, "c": 73.2, "caps": 15}],
        )

    def test_remote_slots(self) -> None:
        recs = self.p.remote_meta_records(
            [
                {"index": 1, "label": "Living TV", "entity_id": "remote.living_tv", "area_id": "living"},
                {"index": 3, "label": "Bedroom\tSpeaker", "entity_id": "media_player.bed", "area_id": ""},
            ]
        )
        self.assertEqual(
            recs,
            [
                {"i": 1, "n": "Living TV", "id": "remote.living_tv", "k": "remote", "a": "living"},
                {"i": 3, "n": "Bedroom Speaker", "id": "media_player.bed", "k": "media_player", "a": ""},
            ],
        )
        with self.assertRaises(ValueError):
            self.p.remote_meta_records([{"index": 1, "label": "x", "entity_id": "switch.tv", "area_id": ""}])

    def test_forecast(self) -> None:
        days = [
            {"day": "SUN", "condition": "partlycloudy", "high": 71.6, "low": 55.4},
            {"day": "MON", "condition": "rainy", "high": None, "low": 50},
        ] + [{"day": "TUE", "condition": "sunny", "high": 70, "low": 60}] * 6
        recs = self.p.forecast_records(days)
        self.assertEqual(recs[0], {"d": "SUN", "c": "partlycloudy", "h": 72, "l": 55})
        self.assertEqual(recs[1], {"d": "MON", "c": "rainy", "l": 50})
        self.assertEqual(len(recs), self.p.FORECAST_MAX_RECORDS)
        packed = DomainPayloadPacker(epoch=9).pack(
            "weather_forecast", "sunny", 70, None, None, None, 72, 55, recs,
            "above_horizon", 42.5, 180.0, "2026-11-09T06:45:00Z", "2026-11-08T17:02:00Z", "waxing_gibbous", "F",
        )[1]
        env = json.loads(packed)
        self.assertEqual(env["d"]["forecast_5d"][0], {"d": "SUN", "c": "partlycloudy", "h": 72, "l": 55})
        self.assertEqual((env["d"]["temperature"], env["d"].get("humidity")), (70, None))
        self.assertEqual(env["d"]["sun_state"], "above_horizon")
        self.assertEqual(env["d"]["moon_phase"], "waxing_gibbous")
        self.assertEqual(env["d"]["temp_unit"], "F")

    def test_shortcuts(self) -> None:
        recs = protocol_shortcuts.shortcut_records(
            [
                {
                    "kind": "route",
                    "target": "weather:moon",
                    "label": "Moon",
                    "icon": "mdi:moon-waning-crescent",
                    "badge_style": "inverted",
                    "accent": "primary",
                },
                {
                    "kind": "entity",
                    "target": "light.desk",
                    "action": "toggle",
                    "label": "Desk",
                    "icon": "mdi:lamp",
                    "confirm": True,
                    "state": 1,
                    "badge_style": "glass",
                    "accent": "orange",
                    "page": 1,
                    "col": 2,
                    "row": 0,
                    "col_span": 2,
                    "row_span": 3,
                    "value_text": "75%",
                },
                {
                    "kind": "route",
                    "target": "app:music",
                    "label": "Music",
                    "page": True,
                    "col": 0,
                    "row": 0,
                    "col_span": 1,
                    "row_span": True,
                },
            ]
        )
        self.assertEqual(
            recs,
            [
                {
                    "k": "route",
                    "t": "weather:moon",
                    "l": "Moon",
                    "i": "mdi:moon-waning-crescent",
                    "bs": "inverted",
                    "ac": "primary",
                },
                {
                    "k": "entity",
                    "t": "light.desk",
                    "a": "toggle",
                    "l": "Desk",
                    "i": "mdi:lamp",
                    "cf": 1,
                    "s": 1,
                    "ac": "orange",
                    "v": "75%",
                    "p": 1,
                    "c": 2,
                    "r": 0,
                    "cs": 2,
                    "rs": 3,
                },
                {
                    "k": "route",
                    "t": "app:music",
                    "l": "Music",
                },
            ],
        )
        title_recs = protocol_shortcuts.pinned_page_title_records(
            {"10": "Media | Zone", "2": "  Lighting  ", "0": "A" * 40, "3": "   "}
        )
        self.assertEqual(
            title_recs,
            {"0": "A" * 24, "2": "Lighting", "10": "Media Zone"},
        )

    def test_records_revs_are_content_hashed(self) -> None:
        packer = DomainPayloadPacker(epoch=9)
        slots = [{"index": 1, "label": "TV", "entity_id": "remote.tv", "area_id": ""}]
        cat_rev1, _ = packer.pack_remote_catalog(self.p.remote_meta_records(slots))
        cat_rev2, _ = packer.pack_remote_catalog(self.p.remote_meta_records(list(slots)))
        self.assertEqual(cat_rev1, cat_rev2)

        r1 = packer.pack("remote_live", cat_rev1, 1, 1, "1", "", None, False, 0, 0, False)
        r2 = packer.pack("remote_live", cat_rev1, 1, 1, "1", "", None, False, 0, 0, False)
        self.assertEqual(r1, r2)
        r3 = packer.pack("remote_live", cat_rev1, 1, 1, "0", "", None, False, 0, 0, False)
        self.assertEqual(r3[0], r1[0] + 1)

        rev_vol, packed_vol = packer.pack(
            "remote_live", cat_rev1, 1, 1, "0", "Marantz AVR", 42, True, 15, 1, True
        )
        env_vol = json.loads(packed_vol)
        self.assertEqual(env_vol["r"], rev_vol)
        self.assertEqual(
            (
                env_vol["d"]["vol_target_name"],
                env_vol["d"]["vol_pct"],
                env_vol["d"]["vol_muted"],
                env_vol["d"]["vol_caps"],
                env_vol["d"]["remote_caps"],
                env_vol["d"]["session_active"],
            ),
            ("Marantz AVR", 42, True, 15, 1, True),
        )

        _, packed_unknown = packer.pack(
            "remote_live", cat_rev1, 1, 1, "0", "", None, False, 2, 0, False
        )
        env_unk = json.loads(packed_unknown)
        self.assertEqual(
            (
                env_unk["d"].get("vol_target_name", ""),
                env_unk["d"].get("vol_pct"),
                env_unk["d"]["vol_muted"],
                env_unk["d"]["vol_caps"],
                env_unk["d"]["remote_caps"],
                env_unk["d"]["session_active"],
            ),
            ("", None, False, 2, 0, False),
        )

        _, packed_zero = packer.pack(
            "remote_live", cat_rev1, 1, 1, "0", "TV", 0, False, 13, 1, True
        )
        env_zero = json.loads(packed_zero)
        self.assertEqual(
            (
                env_zero["d"]["vol_target_name"],
                env_zero["d"]["vol_pct"],
                env_zero["d"]["vol_muted"],
                env_zero["d"]["vol_caps"],
                env_zero["d"]["remote_caps"],
                env_zero["d"]["session_active"],
            ),
            ("TV", 0, False, 13, 1, True),
        )


class TestAbsentValues(unittest.TestCase):
    """Protocol v1 sends "" for a missing value: no none/None/NONE/unknown/Idle placeholders, no made-up states."""

    def test_ha_value(self) -> None:
        ha_value = _PAYLOADS_MOD.ha_value
        for absent in (None, "", "unknown", "Unavailable", " unknown "):
            self.assertEqual(ha_value(absent), "", repr(absent))
        for real in ("off", "locked", "disarmed", 0, 0.0, "None of these"):
            self.assertEqual(ha_value(real), real)
        self.assertEqual(clean_proto_text(ha_value(None)), "")

    def test_spec_states_the_rule(self) -> None:
        spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertIn("empty string", spec["absent_value"])
        state = next(f for f in spec["domains"]["active_media"]["fields"] if f["name"] == "state")
        self.assertIn("buffering", state["description"])
        # Allow the explicit shortcut tap-action token ("action may be none") while still
        # forbidding absent-value "none"/"NONE" placeholders anywhere else in domain specs.
        domains_json = json.dumps(spec["domains"]).replace(
            "action may be none", "action may be display-only"
        )
        self.assertNotRegex(domains_json, r'\b(NONE|none)\b(?![,)])')


def test_byte_budget_chunking_and_truncation_telemetry(hass: HomeAssistant) -> None:
    """Chunked domains enforce max_payload_bytes, UTF-8 value_text bytes, and truncation counts."""
    tracker = ProtoTruncationTracker()
    packer = DomainPayloadPacker(epoch=5)
    with bind_proto_truncation_tracker(tracker):
        # 1) icon_pack with 20 x 1024-byte icons stays <= 16384 bytes per frame
        big_b64 = base64.b64encode(b"\xaa" * 1024).decode("ascii")
        icon_map = {f"{0x10000000 + i:08x}": big_b64 for i in range(20)}
        _, ic_frames = packer.pack_icon_pack(icon_map)
        ic_budget = PROTOCOL_V1_DATA["domains"]["icon_pack"]["max_payload_bytes"]
        assert len(ic_frames) >= 2
        assert all(len(f.encode("utf-8")) <= ic_budget for f in ic_frames)

        # 2) shortcuts with max dock + titles + large pinned stays <= 16384 bytes per frame
        dock = [
            {"k": "entity", "t": f"light.dock_room_{i}", "a": "toggle", "l": "X" * 24, "i": "mdi:lightbulb", "v": "100%"}
            for i in range(24)
        ]
        titles = {str(p): f"Page Title {p:02d} Long" for p in range(32)}
        pinned = [
            {"k": "entity", "t": f"sensor.long_entity_name_number_{i:03d}", "a": "toggle", "l": "L" * 24, "i": "mdi:thermometer", "v": "22.5 C", "p": i // 12, "c": i % 4, "r": (i // 4) % 3}
            for i in range(120)
        ]
        _, sc_frames = packer.pack_shortcuts(dock, pinned, titles)
        sc_budget = PROTOCOL_V1_DATA["domains"]["shortcuts"]["max_payload_bytes"]
        assert all(len(f.encode("utf-8")) <= sc_budget for f in sc_frames)

        # 3) UTF-8 byte cap on shortcut value_text
        recs = shortcut_records(
            [{"kind": "entity", "target": "sensor.t", "action": "toggle", "value_text": "🔥" * 12}]
        )
        assert len(recs[0]["v"].encode("utf-8")) <= SHORTCUT_VALUE_TEXT_MAX

        # 4) resolve_shortcut_wire_items records truncation on overflow
        resolve_shortcut_wire_items(
            hass,
            [{"kind": "route", "target": "app:music"} for _ in range(5)],
            max_len=3,
        )
        stats = get_proto_truncation_stats(tracker=tracker)
        assert stats.get("shortcuts.items", 0) >= 2


async def test_chunked_catalogs_live_alignment_and_missing_entity_stability(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify multi-chunk packing for home_hub_catalog, cameras_catalog, remote_catalog and 1:1 live index alignment."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)

        # 1. Home Hub: 4 alarms + 10 thermostats + 10 locks + 6 garages + 6 vacuums = 36 entities (> 16 chunk size -> 3 chunks)
        alarms = [f"alarm_control_panel.p_{i}" for i in range(4)]
        therms = [f"climate.t_{i}" for i in range(10)]
        locks = [f"lock.l_{i}" for i in range(10)]
        garages = [f"cover.g_{i}" for i in range(6)]
        vacuums = [f"vacuum.v_{i}" for i in range(6)]
        for eid in alarms:
            hass.states.async_set(eid, "disarmed", {"friendly_name": eid})
        for eid in therms:
            hass.states.async_set(
                eid,
                "heat",
                {"friendly_name": eid, "temperature": 70, "current_temperature": 69},
            )
        for eid in locks:
            hass.states.async_set(eid, "locked", {"friendly_name": eid})
        for eid in garages:
            hass.states.async_set(
                eid, "closed", {"device_class": "garage", "friendly_name": eid}
            )
        for eid in vacuums:
            hass.states.async_set(eid, "docked", {"friendly_name": eid})

        global_cfg[CONF_ALARM_ENTITIES] = alarms
        global_cfg[CONF_THERMOSTAT_ENTITIES] = therms
        global_cfg[CONF_LOCK_ENTITIES] = locks
        global_cfg[CONF_GARAGE_ENTITIES] = garages
        global_cfg[CONF_VACUUM_ENTITIES] = vacuums
        await hass.async_block_till_done()

        coord.invalidate_domains("home_hub_catalog", "home_hub_live")
        _, hh_cat = coord.domain_cache.get_home_hub_catalog_payload()
        assert len(hh_cat["frames"]) == (36 + HOME_HUB_CHUNK_SIZE - 1) // HOME_HUB_CHUNK_SIZE
        # Chunk 0 carries broadcast_phrases; subsequent chunks leave broadcast_phrases empty
        hh_d0 = json.loads(hh_cat["frames"][0])["d"]
        hh_d1 = json.loads(hh_cat["frames"][1])["d"]
        assert (hh_d0["chunk_index"], hh_d0["chunk_count"]) == (0, len(hh_cat["frames"]))
        assert (hh_d1["chunk_index"], hh_d1["chunk_count"]) == (1, len(hh_cat["frames"]))
        assert hh_d1.get("broadcast_phrases", []) == []

        # Temporarily remove one lock state AFTER catalog is cached: live still keeps exact 10 slots (1:1 index alignment!)
        hass.states.async_remove("lock.l_3")
        coord.domain_cache.clear("home_hub_live")
        _, hh_live = coord.domain_cache.get_home_hub_live_payload()
        live_d = json.loads(hh_live["payload"])["d"]
        assert live_d["catalog_rev"] == hh_cat["rev"]
        lock_states = live_d["locks_state"]
        assert len(lock_states) == 10
        assert lock_states[3] == ""
        assert lock_states[4] == "locked"

        # 2. Cameras: 18 cameras (> 12 chunk size -> 2 chunks)
        cams = [f"camera.c_{i}" for i in range(18)]
        for eid in cams:
            hass.states.async_set(eid, "idle", {"friendly_name": eid})
        global_cfg[CONF_CAMERA_ENTITIES] = cams
        coord.invalidate_domains("cameras_catalog", "intercom_call")
        _, cam_cat = coord.domain_cache.get_cameras_catalog_payload()
        assert len(cam_cat["frames"]) == (18 + CAMERAS_CHUNK_SIZE - 1) // CAMERAS_CHUNK_SIZE
        assert "/api/latter/camera_stream/" in json.loads(cam_cat["frames"][0])["d"]["camera_stream_url"]
        assert json.loads(cam_cat["frames"][1])["d"].get("camera_stream_url", "") == ""

        # 3. Remotes: 20 remotes (> 16 chunk size -> 2 chunks) + compact 20-char bitstring in remote_live
        rems = [f"remote.r_{i}" for i in range(20)]
        for idx, eid in enumerate(rems):
            hass.states.async_set(
                eid, "on" if idx % 2 == 0 else "off", {"friendly_name": f"TV {idx}"}
            )
        global_cfg[CONF_REMOTES_LIST] = rems
        coord.invalidate_domains("remote_catalog", "remote_live")
        _, rem_cat = coord.domain_cache.get_remote_catalog_payload()
        _, rem_live = coord.domain_cache.get_remote_live_payload()
        assert len(rem_cat["frames"]) == (20 + REMOTE_CHUNK_SIZE - 1) // REMOTE_CHUNK_SIZE
        rem_live_d = json.loads(rem_live["payload"])["d"]
        assert rem_live_d["catalog_rev"] == rem_cat["rev"]
        assert rem_live_d["configured_count"] == 20
        assert rem_live_d["slot_states"] == "10" * 10
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
