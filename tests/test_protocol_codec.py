"""Unit, property-based Hypothesis fuzz, MDI catalog, and contract tests for Protocol v1."""

from __future__ import annotations

import base64
from collections import OrderedDict
from datetime import date, datetime
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
from typing import Any, ClassVar
import unittest
from unittest.mock import AsyncMock, MagicMock

from homeassistant.core import HomeAssistant
from hypothesis import configuration, given, settings, strategies as st
import pytest

from custom_components.latter import (
    diagnostics as diagnostics_sanitizer,
    identity as traits,
    mdi_pack,
    protocol_codec as _PAYLOADS_MOD,
    protocol_policy as security_policy,
    protocol_shortcuts,
    repairs_keys as health,
)
from custom_components.latter.const import (
    ALL_RPC_METHODS,
    CONF_ALARM_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_REMOTES_LIST,
    CONF_THERMOSTAT_ENTITIES,
    CONF_VACUUM_ENTITIES,
    DOMAIN,
    PROTOCOL_CAP_BITS,
    PUBLIC_SERVICES,
)
from custom_components.latter.coordinator.protocol_transport import (
    CoordinatorTransport,
    _collect_cached_persistent_icon_slugs,
    resolve_shortcut_wire_items,
)
from custom_components.latter.http import signing as resource_signing
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.mdi_pack import (
    MdiCatalog,
    get_mdi_catalog,
    is_core_mdi_icon,
    mdi_icon_hash,
    resolve_non_core_icon_bytecodes,
    warm_mdi_catalog,
)
from custom_components.latter.media import linking as ma_link
from custom_components.latter.media.lyrics import build_lyrics_track_key
from custom_components.latter.presence import ble_math
from custom_components.latter.protocol_codec import (
    CAMERAS_CHUNK_SIZE,
    HOME_HUB_CHUNK_SIZE,
    REMOTE_CHUNK_SIZE,
    DomainPayloadPacker,
    ProtoTruncationTracker,
    bind_proto_truncation_tracker,
    clean_proto_text,
    encode_proto_json,
    get_proto_truncation_stats,
)
from custom_components.latter.protocol_shortcuts import (
    SHORTCUT_VALUE_TEXT_MAX,
    shortcut_records,
)
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
from custom_components.latter.services import rpc_receiver as rpc_protocol
from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher
from custom_components.latter.studio import state_gates as studio_scope
from tests.conftest import LATTER_DIR

configuration.set_hypothesis_home_dir(Path(tempfile.gettempdir()) / "latter_hypothesis")

HA_PROTO_JSON = LATTER_DIR / "protocol_v1.json"
EXPECTED_PUBLIC_SERVICES = {
    "notify",
    "intercom_broadcast",
    "set_active_area",
    "set_active_speaker",
    "reset_device",
    "navigate",
    "dump_ble_diagnostics",
}

AreaFollowDwell = ble_math.AreaFollowDwell
FollowAction = ble_math.FollowAction
manifest_is_roaming = traits.manifest_is_roaming

_ADVERSARIAL_ALPHABET = (
    "|;\x1f\x1e\\\x00\t\r\n\x7f\u2028\u2029abcXYZ0129:/=-_.'\"éüñΩЖ✨🔥🎵\u0301\u0308\u200d"
)
_ADVERSARIAL_TEXT = st.one_of(
    st.text(alphabet=_ADVERSARIAL_ALPHABET, min_size=0, max_size=80),
    st.text(min_size=0, max_size=80),
)
_UNSAFE_CTRL_RE = re.compile(r"[\x00-\x1f\x7f\u2028\u2029]")


class TestProtocolV1Contract(unittest.TestCase):
    """Verify Protocol v1 schema field counts, packing/hashing invariants, and device actions."""

    def setUp(self) -> None:
        self.schema = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))

    def test_domain_field_counts_and_contiguous_indices(self) -> None:
        """Every Protocol v1 domain must match expected field counts with unique names and enums."""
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
            "device_prefs": 95,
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
            self.assertEqual(len({f["name"] for f in fields}), expected_len)
            self.assertEqual(len({f["cpp_enum"] for f in fields}), expected_len)
            self.assertTrue(all("index" not in f for f in fields))

    def test_content_hashed_revision_and_json_envelope(self) -> None:
        """Unchanged domain content must not bump rev; control characters must be sanitized in JSON."""
        packer = DomainPayloadPacker(epoch=1761900000)
        for dom_name, dom_spec in self.schema["domains"].items():
            field_count = len(dom_spec["fields"])
            sample_fields = [f"val_{i}\x1finjected\nline" for i in range(field_count)]
            rev1, packed1 = packer.pack(dom_name, *sample_fields)
            self.assertEqual(rev1, 1)
            env = json.loads(packed1)
            self.assertEqual((env["v"], env["e"], env["r"]), (1, 1761900000, 1))
            self.assertEqual(len(env["d"]), field_count)

            rev2, packed2 = packer.pack(dom_name, *sample_fields)
            self.assertEqual(rev2, 1)
            self.assertEqual(packed1, packed2)

            mutated = list(sample_fields)
            mutated[0] = "changed_value"
            rev3, packed3 = packer.pack(dom_name, *mutated)
            self.assertEqual(rev3, 2)
            self.assertNotEqual(packed2, packed3)

        packer.force_republish_all_domains()
        rev_after_reset, _ = packer.pack("remote_live", 1, 0, 2, "10", "", None, False, 0, 1, False)
        self.assertEqual(rev_after_reset, 3)

    def test_lyrics_track_key_and_notification_alert_id(self) -> None:
        """Lyrics track_key emits compact JSON `[title, artist]`; show_notification includes alert_id."""
        self.assertEqual(build_lyrics_track_key("", "Artist"), "")
        self.assertEqual(
            build_lyrics_track_key("Would?", "Alice In Chains"),
            '["Would?","Alice In Chains"]',
        )
        self.assertEqual(
            json.loads(build_lyrics_track_key("Part 1 | Part 2; C\\D", 'A "B"')),
            ["Part 1 | Part 2; C\\D", 'A "B"'],
        )
        notif_vars = (
            self.schema.get("device_actions", {}).get("latter_show_notification", {}).get("variables", {})
        )
        self.assertEqual(notif_vars.get("alert_id"), "int")


class TestCalendarAgendaRecords(unittest.TestCase):
    """calendar_agenda.summary time|title|location|all_day records, sanitization, and caps."""

    def setUp(self) -> None:
        self.p = _PAYLOADS_MOD
        self.today = date(2026, 11, 8)
        self.dt = datetime

    def ev(self, y: int, m: int, d: int, hh: int = 0, mm: int = 0, **kw: Any) -> dict[str, Any]:
        return {
            "start_dt": self.dt(y, m, d, hh, mm),
            "summary": "Event",
            "location": "",
            "all_day": False,
            **kw,
        }

    def test_spec_names_the_record_layout_and_time_labels(self) -> None:
        spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertEqual(spec["wire_encoding"], "json")
        self.assertGreaterEqual(int(spec["protocol_rev"]), 1)
        summary = spec["domains"]["calendar_agenda"]["fields"][0]
        self.assertEqual((summary["name"], summary["type"]), ("summary", "array"))

        label = self.p.calendar_time_label
        t = self.today
        self.assertEqual(label(self.dt(2026, 11, 8, 14, 30), t, False), "TODAY 14:30")
        self.assertEqual(label(self.dt(2026, 11, 7, 23, 0), t, False), "TODAY 23:00")
        self.assertEqual(label(self.dt(2026, 11, 9, 9, 0), t, False), "TOM 09:00")
        self.assertEqual(label(self.dt(2026, 11, 13, 18, 0), t, False), "FRI 18:00")
        self.assertEqual(label(self.dt(2026, 11, 20, 8, 5), t, False), "NOV 20 08:05")
        self.assertEqual(label(self.dt(2026, 11, 8), t, True), "TODAY ALL DAY")
        self.assertEqual(label(self.dt(2026, 11, 9), t, True), "TOM ALL DAY")
        self.assertEqual(label(self.dt(2026, 11, 12), t, True), "THU ALL DAY")
        self.assertEqual(label(self.dt(2026, 12, 1), t, True), "DEC 01")
        for case in ("TODAY ALL DAY", "NOV 20 08:05", "WED 18:00"):
            self.assertLessEqual(len(case), self.p.CALENDAR_TIME_MAX)

    def test_encoding_layout_all_day_and_empty_list(self) -> None:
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

        empty_recs = self.p.calendar_agenda_records([], self.today)
        _rev_e, packed_e = DomainPayloadPacker(epoch=7).pack("calendar_agenda", empty_recs, 0, [], [])
        self.assertEqual(json.loads(packed_e)["d"], {"count": 0})

    def test_sanitizing_strips_control_chars_and_preserves_punctuation(self) -> None:
        nasty = "A|B\\C;D\x1fE\x1eF\x1dG\nH\r\tI\x00J\u2028K  \u00a0 L"
        self.assertEqual(clean_proto_text(nasty), "A|B\\C;D E F G H I J K L")
        all_ctrl = "".join(chr(c) for c in range(0x20)) + "\x7f"
        self.assertEqual(
            clean_proto_text(f"Hello{all_ctrl}World|a;b\\c"),
            "Hello World|a;b\\c",
        )
        self.assertEqual(
            clean_proto_text("Café\u2028Line\u2029Two\u00a0|ok;yes\\no\x07end"),
            "Café Line Two |ok;yes\\no end",
        )
        self.assertEqual(clean_proto_text("a|b\\c;d", 4), "a|b\\")
        self.assertEqual(clean_proto_text("abc def", 4), "abc")

        records = self.p.calendar_agenda_records(
            [self.ev(2026, 11, 8, 9, 0, summary=nasty, location=' Area | 2; "B"\\1\n')],
            self.today,
        )
        self.assertEqual(records[0]["l"], 'Area | 2; "B"\\1')
        packed = DomainPayloadPacker(epoch=7).pack("calendar_agenda", records, 1, [], [])[1]
        self.assertEqual(json.loads(packed)["d"]["summary"][0]["l"], 'Area | 2; "B"\\1')

        items = [
            {"k": "entity", "t": "light.k1", "l": "Alpha | Beta; C\\D"},
            {"k": "entity", "t": "light.k2", "l": 'Second "Entry"'},
        ]
        self.assertEqual(json.loads(encode_proto_json(items)), items)

    def test_caps_and_deterministic_rev(self) -> None:
        events = [self.ev(2026, 11, 8, 8 + i, 0, summary="T" * 200, location="L" * 200) for i in range(9)]
        records = self.p.calendar_agenda_records(events, self.today)
        self.assertEqual(len(records), self.p.CALENDAR_MAX_RECORDS)
        self.assertEqual(self.p.CALENDAR_MAX_RECORDS, 5)
        for rec in records:
            self.assertLessEqual(len(rec["t"]), self.p.CALENDAR_TIME_MAX)
            self.assertEqual(len(rec["ti"]), self.p.CALENDAR_TITLE_MAX)
            self.assertEqual(len(rec["l"]), self.p.CALENDAR_LOCATION_MAX)
            self.assertIn(rec["ad"], (0, 1))

        ev_pair = [
            self.ev(2026, 11, 8, 9, 0, summary="Standup"),
            self.ev(2026, 11, 10, 12, 0, summary="Lunch"),
        ]
        a = DomainPayloadPacker(epoch=7)
        b = DomainPayloadPacker(epoch=7)
        r1 = a.pack("calendar_agenda", self.p.calendar_agenda_records(ev_pair, self.today), 2, [], [])
        r2 = a.pack("calendar_agenda", self.p.calendar_agenda_records(list(ev_pair), self.today), 2, [], [])
        r3 = b.pack("calendar_agenda", self.p.calendar_agenda_records(ev_pair, self.today), 2, [], [])
        self.assertEqual(r1, r2)
        self.assertEqual(r1, r3)
        r4 = a.pack("calendar_agenda", self.p.calendar_agenda_records(ev_pair[:1], self.today), 1, [], [])
        self.assertEqual(r4[0], r1[0] + 1)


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

    def test_cameras_and_broadcast_phrases(self) -> None:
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
            {"id": "camera.front", "n": "Front | Door", "a": "porch", "c": 63, "u": "lock.front_door"},
        )
        self.assertEqual(recs[1]["n"], "Y" * self.p.CAMERA_NAME_MAX)
        self.assertEqual((recs[1]["a"], recs[1]["c"]), ("", 1))
        self.assertNotIn("u", recs[1])
        many = [{"entity_id": f"camera.c{i}", "name": "c", "area_id": "", "caps": 0} for i in range(70)]
        self.assertEqual(len(self.p.camera_records(many)), 64)
        self.assertEqual(self.p.camera_records([]), [])

        phrases = self.p.broadcast_phrase_records(
            ["Dinner is ready", "  Come upstairs  ", "Dinner is ready", "", "A" * 80]
        )
        self.assertEqual(
            phrases,
            ["Dinner is ready", "Come upstairs", "A" * self.p.BROADCAST_PHRASE_MAX_LEN],
        )
        self.assertEqual(
            len(self.p.broadcast_phrase_records([f"Phrase {i}" for i in range(40)])),
            32,
        )
        self.assertEqual(self.p.broadcast_phrase_records([]), [])

    def test_home_hub_and_area_climate_records(self) -> None:
        self.assertEqual(
            self.p.alarm_meta_records(
                [
                    {
                        "entity_id": "alarm_control_panel.home",
                        "name": "Home | Main",
                        "area_id": "entry",
                        "caps": 13,
                    }
                ]
            ),
            [{"id": "alarm_control_panel.home", "n": "Home | Main", "a": "entry", "c": 13}],
        )
        self.assertEqual(self.p.alarm_state_records([{"state": "armed_home"}]), ["armed_home"])
        self.assertEqual(
            self.p.thermostat_meta_records(
                [{"entity_id": "climate.main", "name": "Main|Zone", "area_id": "living", "caps": 7}]
            ),
            [{"id": "climate.main", "n": "Main|Zone", "a": "living", "c": 7}],
        )
        self.assertEqual(
            self.p.thermostat_state_records([{"state": "heat", "target_temp": 72, "current_temp": 70.5}]),
            [{"s": "heat", "t": 72, "c": 70.5}],
        )
        self.assertEqual(
            self.p.entry_meta_records(
                [{"entity_id": "lock.front", "name": "Front Door", "area_id": "entry"}],
                max_records=self.p.LOCKS_MAX_RECORDS,
            ),
            [{"id": "lock.front", "n": "Front Door", "a": "entry"}],
        )
        self.assertEqual(
            self.p.entry_state_records([{"state": "locked"}], max_records=self.p.LOCKS_MAX_RECORDS),
            ["locked"],
        )
        self.assertEqual(
            self.p.vacuum_meta_records(
                [{"entity_id": "vacuum.main", "name": "Downstairs Vac", "area_id": "living", "caps": 7}]
            ),
            [{"id": "vacuum.main", "n": "Downstairs Vac", "a": "living", "c": 7}],
        )
        self.assertEqual(self.p.vacuum_state_records([{"state": "docked"}]), ["docked"])
        self.assertEqual(
            self.p.area_climate_records(
                [
                    {
                        "entity_id": "climate.office",
                        "name": "Office Split",
                        "state": "cool",
                        "target_temp": 70,
                        "current_temp": 73.2,
                        "caps": 15,
                    }
                ]
            ),
            [{"id": "climate.office", "n": "Office Split", "s": "cool", "t": 70, "c": 73.2, "caps": 15}],
        )

    def test_remote_slots_and_forecast(self) -> None:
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

        days = [
            {"day": "SUN", "condition": "partlycloudy", "high": 71.6, "low": 55.4},
            {"day": "MON", "condition": "rainy", "high": None, "low": 50},
        ] + [{"day": "TUE", "condition": "sunny", "high": 70, "low": 60}] * 6
        f_recs = self.p.forecast_records(days)
        self.assertEqual(f_recs[0], {"d": "SUN", "c": "partlycloudy", "h": 72, "l": 55})
        self.assertEqual(f_recs[1], {"d": "MON", "c": "rainy", "l": 50})
        self.assertEqual(len(f_recs), self.p.FORECAST_MAX_RECORDS)
        packed = DomainPayloadPacker(epoch=9).pack(
            "weather_forecast",
            "sunny",
            70,
            None,
            None,
            None,
            72,
            55,
            f_recs,
            "above_horizon",
            42.5,
            180.0,
            "2026-11-09T06:45:00Z",
            "2026-11-08T17:02:00Z",
            "waxing_gibbous",
            "F",
        )[1]
        env = json.loads(packed)
        self.assertEqual(env["d"]["forecast_5d"][0], {"d": "SUN", "c": "partlycloudy", "h": 72, "l": 55})
        self.assertEqual((env["d"]["temperature"], env["d"].get("humidity")), (70, None))
        self.assertEqual(
            (env["d"]["sun_state"], env["d"]["moon_phase"], env["d"]["temp_unit"]),
            ("above_horizon", "waxing_gibbous", "F"),
        )

    def test_shortcuts_and_records_content_hashed_revs(self) -> None:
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
                {"k": "route", "t": "app:music", "l": "Music"},
            ],
        )
        self.assertEqual(
            protocol_shortcuts.pinned_page_title_records(
                {"10": "Media | Zone", "2": "  Lighting  ", "0": "A" * 40, "3": "   "}
            ),
            {"0": "A" * 24, "2": "Lighting", "10": "Media Zone"},
        )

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

        _, packed_unknown = packer.pack("remote_live", cat_rev1, 1, 1, "0", "", None, False, 2, 0, False)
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

        _, packed_zero = packer.pack("remote_live", cat_rev1, 1, 1, "0", "TV", 0, False, 13, 1, True)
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
    """Protocol v1 sends "" for missing values: no none/None/NONE/unknown/Idle placeholders."""

    def test_ha_value_and_spec_rule(self) -> None:
        ha_value = _PAYLOADS_MOD.ha_value
        for absent in (None, "", "unknown", "Unavailable", " unknown "):
            self.assertEqual(ha_value(absent), "", repr(absent))
        for real in ("off", "locked", "disarmed", 0, 0.0, "None of these"):
            self.assertEqual(ha_value(real), real)
        self.assertEqual(clean_proto_text(ha_value(None)), "")

        spec = json.loads(HA_PROTO_JSON.read_text(encoding="utf-8"))
        self.assertIn("empty string", spec["absent_value"])
        state = next(f for f in spec["domains"]["active_media"]["fields"] if f["name"] == "state")
        self.assertIn("buffering", state["description"])
        domains_json = json.dumps(spec["domains"]).replace("action may be none", "action may be display-only")
        self.assertNotRegex(domains_json, r"\b(NONE|none)\b(?![,)])")


def test_mdi_catalog_loads_and_distinguishes_core_vs_exotic() -> None:
    """Catalog loads all 7,447 icons, marks curated Core Pack icons, and decodes exotic ones."""
    cat = get_mdi_catalog()
    assert cat.icon_count == 7447
    assert 300 <= cat.core_count <= 700
    assert cat.mdi_version == "7.4.47"

    assert is_core_mdi_icon("mdi:lightbulb")
    assert is_core_mdi_icon("mdi:lightbulb-outline")
    assert is_core_mdi_icon("mdi:home")
    assert resolve_non_core_icon_bytecodes(["mdi:lightbulb", "mdi:home"]) == {}

    assert cat.has_icon("mdi:abacus")
    assert not is_core_mdi_icon("mdi:abacus")
    resolved = resolve_non_core_icon_bytecodes(["mdi:abacus"])
    abacus_hex = f"{mdi_icon_hash('mdi:abacus'):08x}"
    assert abacus_hex in resolved
    raw_bc = base64.b64decode(resolved[abacus_hex])
    assert 4 <= len(raw_bc) <= 1024


def test_mdi_catalog_resolves_outline_counterpart_and_respects_already_pushed() -> None:
    """Exotic icon resolution includes `-outline`/solid pairs and skips already-pushed hashes."""
    cat = MdiCatalog()
    assert cat.has_icon("mdi:alien")
    assert cat.has_icon("mdi:alien-outline")
    assert not cat.is_core_icon("mdi:alien")

    both = cat.resolve_non_core_bytecodes(["mdi:alien"])
    h_solid = mdi_icon_hash("mdi:alien")
    h_outline = mdi_icon_hash("mdi:alien-outline")
    assert f"{h_solid:08x}" in both
    assert f"{h_outline:08x}" in both

    only_outline = cat.resolve_non_core_bytecodes(["mdi:alien"], already_pushed={h_solid})
    assert f"{h_solid:08x}" not in only_outline
    assert f"{h_outline:08x}" in only_outline


def test_pack_icon_pack_chunks_and_collect_cached_slugs() -> None:
    """`DomainPayloadPacker.pack_icon_pack` chunks deterministically and slug collector reads cache."""
    packer = DomainPayloadPacker(epoch=77)
    icon_map = {f"{0x10000000 + i:08x}": "ACgoBA==" for i in range(20)}
    rev, frames = packer.pack_icon_pack(icon_map, chunk_size=16)
    assert len(frames) == 2
    f0 = json.loads(frames[0])
    f1 = json.loads(frames[1])
    assert f0["v"] == 1 and f0["e"] == 77
    assert f1["r"] == f0["r"] + 1 == rev
    assert len(f0["d"]["icons"]) == 16
    assert len(f1["d"]["icons"]) == 4

    coord = SimpleNamespace(
        domain_cache=SimpleNamespace(
            area_icon_slug="mdi:abacus",
            shortcuts_icon_slugs=("mdi:alien", "mdi:lightbulb"),
        )
    )
    assert _collect_cached_persistent_icon_slugs(coord) == [
        "mdi:abacus",
        "mdi:alien",
        "mdi:lightbulb",
    ]


@pytest.mark.asyncio
async def test_async_push_non_core_icons_gates_deduplicates_and_lru_evicts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`async_push_non_core_icons` preloads via executor, gates, deduplicates, and mirrors 64-slot LRU."""
    cold_catalog = MdiCatalog()
    assert not cold_catalog.is_loaded
    monkeypatch.setattr(mdi_pack, "_DEFAULT_CATALOG", cold_catalog)

    hass = MagicMock()
    hass.services = MagicMock()
    hass.services.async_call = AsyncMock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))

    coord = SimpleNamespace(
        hass=hass,
        esphome_device_id="dev1",
        is_cleaned_up=False,
        is_ble_tag=False,
        supports_icon_cache=True,
        firmware_proto_caps=1 << PROTOCOL_CAP_BITS["icon_cache"],
    )
    transport = SimpleNamespace(
        _coord=coord,
        entered_hibernate=False,
        pushed_icon_hashes=OrderedDict(),
        packer=DomainPayloadPacker(epoch=5),
        is_transport_unavailable=lambda: False,
    )

    # 1) Cold preload via executor + initial push
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus", "mdi:lightbulb"], svc="desk_latter_push_v1"
    )
    assert cold_catalog.is_loaded
    assert hass.async_add_executor_job.await_count == 1
    assert hass.async_add_executor_job.await_args.args == (warm_mdi_catalog,)
    assert hass.services.async_call.await_count == 1
    call_args = hass.services.async_call.await_args
    assert call_args.args[:2] == ("esphome", "desk_latter_push_v1")
    assert call_args.args[2]["domain"] == "icon_pack"
    h_abacus = mdi_icon_hash("mdi:abacus")
    assert h_abacus in transport.pushed_icon_hashes

    # 2) Duplicate request skips executor preload and push
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert hass.async_add_executor_job.await_count == 1
    assert hass.services.async_call.await_count == 1

    # 3) 64-slot / 24 KB LRU eviction forces re-push of evicted icons; ephemeral overflow resets cache
    fake_icons = {f"{0x20000000 + i:08x}": base64.b64encode(b"x" * 16).decode("ascii") for i in range(65)}
    CoordinatorTransport._record_pushed_icon_map(transport, fake_icons)
    assert len(transport.pushed_icon_hashes) <= 64
    assert h_abacus not in transport.pushed_icon_hashes
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert hass.services.async_call.await_count == 2
    assert h_abacus in transport.pushed_icon_hashes

    transport.pushed_icon_hashes.clear()
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:abacus"], svc="desk_latter_push_v1"
    )
    assert await CoordinatorTransport.async_push_non_core_icons(
        transport, ["mdi:account-cowboy-hat"], svc="desk_latter_push_v1", ephemeral=True
    )
    h_cowboy = mdi_icon_hash("mdi:account-cowboy-hat")
    assert h_cowboy not in transport.pushed_icon_hashes
    assert h_cowboy in transport._ephemeral_icon_bytes
    overflow_eph = {f"{0x30000000 + i:08x}": base64.b64encode(b"y" * 16).decode("ascii") for i in range(65)}
    CoordinatorTransport._record_pushed_icon_map(transport, overflow_eph, ephemeral=True)
    assert len(transport.pushed_icon_hashes) == 0
    assert len(transport._ephemeral_icon_bytes) == 0

    # 4) Legacy/no-cache firmware skips cleanly
    calls_before_gate = hass.services.async_call.await_count
    coord.supports_icon_cache = False
    await CoordinatorTransport.async_push_non_core_icons(transport, ["mdi:abacus"], svc="desk_latter_push_v1")
    assert hass.services.async_call.await_count == calls_before_gate


class _FollowHarness:
    """Drives production `AreaFollowDwell` with deterministic clock and registry write log."""

    def __init__(self, manifest: dict[str, Any], esphome_device_id: str, dwell_s: float = 10.0) -> None:
        self.manifest = manifest
        self.esphome_device_id = esphome_device_id
        self.dwell_s = dwell_s
        self.sync_device_area = True
        self.device_area_id: str | None = "kitchen"
        self.dwell = AreaFollowDwell()
        self.timer: tuple[float, str] | None = None
        self.registry_writes: list[tuple[str, str]] = []

    @property
    def is_roaming_device(self) -> bool:
        return manifest_is_roaming(self.manifest)

    def _allowed(self) -> bool:
        return self.is_roaming_device and self.sync_device_area

    def _write(self, area_id: str) -> None:
        if self.device_area_id != area_id:
            self.device_area_id = area_id
            self.registry_writes.append((self.esphome_device_id, area_id))

    def cancel(self) -> None:
        self.timer = None
        self.dwell.cancel()

    def set_area(self, area_id: str, *, ble_driven: bool, now: float) -> None:
        if not self._allowed():
            self.cancel()
            return
        action = self.dwell.request(area_id, ble_driven=ble_driven, dwell_s=self.dwell_s, now=now)
        if action is FollowAction.PENDING:
            return
        self.timer = None
        if action is FollowAction.IGNORE:
            return
        if action is FollowAction.DWELL:
            self.timer = (now + self.dwell_s, area_id)
            return
        self._write(area_id)

    def advance_clock(self, now: float) -> None:
        if self.timer is not None and now >= self.timer[0]:
            target = self.timer[1]
            self.timer = None
            if self.dwell.take_due(target, now) and self._allowed():
                self._write(target)


class TestVoiceFollowsMe(unittest.TestCase):
    """Voice Follows Me invariants, exercised through `ble_math.AreaFollowDwell`."""

    def test_roaming_and_wearable_come_from_hardware_traits_only(self) -> None:
        self.assertTrue(manifest_is_roaming({"stationary": 0}))
        self.assertTrue(manifest_is_roaming({"stationary": 0, "wearable": 1}))
        self.assertTrue(manifest_is_roaming({"wearable": 1}))
        self.assertFalse(manifest_is_roaming({"stationary": 1, "wearable": 0}))
        self.assertFalse(manifest_is_roaming({}))
        self.assertFalse(manifest_is_roaming({"stationary": "x"}))
        self.assertFalse(manifest_is_roaming({"display": 1}))
        self.assertTrue(traits.manifest_is_wearable({"wearable": 1}))
        self.assertFalse(traits.manifest_is_wearable({"wearable": 0}))
        self.assertFalse(traits.manifest_is_wearable({}))

    def test_stationary_device_never_writes_area(self) -> None:
        harness = _FollowHarness(manifest={"stationary": 1}, esphome_device_id="esp_stationary_01")
        self.assertFalse(harness.is_roaming_device)
        harness.set_area("office", ble_driven=True, now=100.0)
        harness.advance_clock(now=200.0)
        harness.set_area("office", ble_driven=False, now=205.0)
        self.assertEqual(harness.registry_writes, [])
        self.assertEqual(harness.device_area_id, "kitchen")

    def test_roaming_dwell_bounce_and_away_preservation(self) -> None:
        harness = _FollowHarness(manifest={"stationary": 0}, esphome_device_id="esp_roaming_01", dwell_s=10.0)
        harness.set_area("hallway", ble_driven=True, now=10.0)
        harness.advance_clock(now=14.0)
        self.assertEqual(harness.registry_writes, [])
        harness.set_area("office", ble_driven=True, now=14.0)
        harness.advance_clock(now=20.0)
        self.assertEqual(harness.registry_writes, [])
        harness.advance_clock(now=24.0)
        self.assertEqual(harness.registry_writes, [("esp_roaming_01", "office")])
        harness.set_area("bedroom", ble_driven=True, now=30.0)
        harness.set_area("away", ble_driven=True, now=35.0)
        harness.advance_clock(now=50.0)
        self.assertEqual(harness.device_area_id, "office")
        self.assertIsNone(harness.dwell.pending_area_id)
        harness.set_area("den", ble_driven=False, now=55.0)
        self.assertEqual(
            harness.registry_writes,
            [("esp_roaming_01", "office"), ("esp_roaming_01", "den")],
        )

    def test_repeated_ble_report_non_area_states_and_zero_dwell(self) -> None:
        dwell = AreaFollowDwell()
        self.assertIs(
            dwell.request("hallway", ble_driven=True, dwell_s=10, now=10.0),
            FollowAction.DWELL,
        )
        self.assertIs(
            dwell.request("hallway", ble_driven=True, dwell_s=10, now=15.0),
            FollowAction.PENDING,
        )
        self.assertFalse(dwell.take_due("hallway", now=19.0))
        self.assertTrue(dwell.take_due("hallway", now=20.0))
        self.assertIsNone(dwell.pending_area_id)

        dwell.request("office", ble_driven=True, dwell_s=10, now=0.0)
        for placeholder in ("", "unknown", "unavailable", "none", "away", "not_home", "Away"):
            self.assertIs(
                dwell.request(placeholder, ble_driven=True, dwell_s=10, now=1.0),
                FollowAction.IGNORE,
            )
            self.assertIsNone(dwell.pending_area_id)
        self.assertIs(
            dwell.request("office", ble_driven=True, dwell_s=0, now=2.0),
            FollowAction.COMMIT,
        )
        self.assertFalse(dwell.take_due("office", now=100.0))


class TestBleAreaScoring(unittest.TestCase):
    """BLE Area hysteresis, silence decay constants, deadband, and path-loss distance math."""

    def test_silence_decay_and_hysteresis_takeover(self) -> None:
        self.assertLess(12.5, ble_math.STALE_PROXY_SECONDS)
        decayed_missed_burst = -58.0 - ble_math.SILENCE_DECAY_DB_PER_S * max(
            0.0, 12.5 - ble_math.SILENCE_GRACE_SECONDS
        )
        self.assertAlmostEqual(decayed_missed_burst, -58.0 - 6.0 * 1.0)
        hold_decision = ble_math.decide_area(
            {"area_a": decayed_missed_burst, "area_b": -72.0},
            "area_a",
            12.5,
            last_switch=0.0,
        )
        assert hold_decision is not None
        self.assertEqual(hold_decision.best_area_id, "area_a")
        self.assertFalse(hold_decision.switch)

        decayed_a = -58.0 - ble_math.SILENCE_DECAY_DB_PER_S * max(0.0, 16.5 - ble_math.SILENCE_GRACE_SECONDS)
        self.assertAlmostEqual(decayed_a, -58.0 - 10.0 * 1.0)
        decision = ble_math.decide_area(
            {"area_a": decayed_a, "area_b": -64.0}, "area_a", 16.5, last_switch=0.0
        )
        assert decision is not None
        self.assertEqual(decision.best_area_id, "area_b")
        self.assertFalse(decision.switch)

        decayed_a2 = -58.0 - ble_math.SILENCE_DECAY_DB_PER_S * max(0.0, 17.5 - ble_math.SILENCE_GRACE_SECONDS)
        decision = ble_math.decide_area(
            {"area_a": decayed_a2, "area_b": -64.0}, "area_a", 17.5, last_switch=0.0
        )
        assert decision is not None
        self.assertTrue(decision.switch)
        self.assertEqual(decision.best_area_id, "area_b")
        self.assertGreater(18.5, ble_math.STALE_PROXY_SECONDS)

    def test_cross_floor_penalty_hold_override_and_distance_roundtrip(self) -> None:
        self.assertAlmostEqual(ble_math.CROSS_FLOOR_ATTENUATION_DB, 6.0)
        scores = {
            "upstairs": -60.0 - ble_math.CROSS_FLOOR_ATTENUATION_DB,
            "kitchen": -63.0,
        }
        decision = ble_math.decide_area(scores, "kitchen", 10.0, last_switch=0.0)
        assert decision is not None
        self.assertEqual(decision.best_area_id, "kitchen")
        self.assertFalse(decision.switch)

        decision = ble_math.decide_area({"a": -70.0, "b": -64.0}, "a", now=11.0, last_switch=10.0)
        assert decision is not None
        self.assertFalse(decision.switch)
        decision = ble_math.decide_area({"a": -70.0, "b": -61.0}, "a", now=11.0, last_switch=10.0)
        assert decision is not None
        self.assertTrue(decision.switch)
        self.assertIsNone(ble_math.decide_area({"a": -90.0}, None, now=0.0, last_switch=0.0))
        self.assertIsNone(ble_math.decide_area({}, None, now=0.0, last_switch=0.0))
        decision = ble_math.decide_area({"a": -80.0}, None, now=0.0, last_switch=0.0)
        assert decision is not None
        self.assertTrue(decision.switch)

        self.assertFalse(ble_math.within_rssi_deadband(None, -70))
        self.assertTrue(ble_math.within_rssi_deadband(-70, -68))
        self.assertFalse(ble_math.within_rssi_deadband(-70, -67))
        self.assertAlmostEqual(ble_math.rssi_to_distance_m(-59.0), 1.0)
        dist = ble_math.continuous_distance_m(-68.0, 2.2)
        self.assertAlmostEqual(ble_math.distance_m_to_norm_dbm(dist, 2.2), -68.0, places=5)


class TestResourceSigning(unittest.TestCase):
    """HMAC resource signatures, exercised through `http/signing.py`."""

    SECRET = bytes.fromhex("a5" * 32)
    DAY_START = 1761955200

    def _sign_bucketed(self, resource: str, now_s: int, scope: str = "sub_abc") -> str:
        exp = resource_signing.day_bucketed_expiry(now_s, resource_signing.PAYLOAD_TTL_DAYS)
        return resource_signing.sign(self.SECRET, scope, resource, exp)

    def test_day_bucketed_is_deterministic_scoped_and_expires(self) -> None:
        res = "artwork|480|480|circle"
        sig_t0 = self._sign_bucketed(res, self.DAY_START + 10)
        self.assertEqual(sig_t0, self._sign_bucketed(res, self.DAY_START + 3600))
        self.assertNotEqual(sig_t0, self._sign_bucketed(res, self.DAY_START + 86400 + 10))
        now = self.DAY_START + 7200
        self.assertTrue(resource_signing.verify(self.SECRET, "sub_abc", res, sig_t0, now))
        self.assertFalse(resource_signing.verify(self.SECRET, "sub_other", res, sig_t0, now))
        self.assertFalse(
            resource_signing.verify(self.SECRET, "sub_abc", "artwork|720|720|square", sig_t0, now)
        )
        self.assertFalse(
            resource_signing.verify(
                self.SECRET, "sub_abc", "camera:camera.front_door|480|480|circle", sig_t0, now
            )
        )

        self.assertEqual(resource_signing.PAYLOAD_TTL_DAYS, 2)
        for offset in (0, 43200, 86399):
            cur = self.DAY_START + offset
            exp = resource_signing.day_bucketed_expiry(cur, resource_signing.PAYLOAD_TTL_DAYS)
            self.assertEqual(exp % 86400, 0)
            self.assertGreaterEqual(exp - cur, 2 * 86400)
            self.assertLessEqual(exp - cur, 3 * 86400)
        sig = self._sign_bucketed("wallpaper:preset:aurora|480|480|circle", self.DAY_START)
        exp = int(sig.split(".", 1)[0])
        self.assertTrue(
            resource_signing.verify(
                self.SECRET, "sub_abc", "wallpaper:preset:aurora|480|480|circle", sig, exp
            )
        )
        self.assertFalse(
            resource_signing.verify(
                self.SECRET, "sub_abc", "wallpaper:preset:aurora|480|480|circle", sig, exp + 1
            )
        )

        now_od = self.DAY_START + 12345
        exp_od = resource_signing.exact_expiry(now_od, resource_signing.ON_DEMAND_TTL_SECONDS)
        sig_od = resource_signing.sign(self.SECRET, "sub_abc", "camera_audio:camera.door", exp_od)
        self.assertTrue(
            resource_signing.verify(self.SECRET, "sub_abc", "camera_audio:camera.door", sig_od, now_od + 600)
        )
        self.assertFalse(
            resource_signing.verify(self.SECRET, "sub_abc", "camera_audio:camera.door", sig_od, now_od + 601)
        )

    def test_rejects_tampered_malformed_and_bad_ttl(self) -> None:
        res = "artwork|480|480|circle"
        sig = self._sign_bucketed(res, self.DAY_START)
        now = self.DAY_START + 100
        tampered = f"{sig[:-1]}{'0' if sig[-1] != '0' else '1'}"
        for bad in (
            tampered,
            "malformed",
            None,
            "",
            ".",
            "abc.def",
            f"{sig}é",
            "\uff11\uff12\uff13.abcd",
            f"+{sig}",
        ):
            self.assertFalse(resource_signing.verify(self.SECRET, "sub_abc", res, bad, now), bad)
        with self.assertRaises(ValueError):
            resource_signing.day_bucketed_expiry(now, 0)
        with self.assertRaises(ValueError):
            resource_signing.exact_expiry(now, 0)


class _Dev:
    def __init__(self, subentry_id: str, slug: str) -> None:
        self.subentry_id = subentry_id
        self.device_slug = slug


class TestStudioTargetingHealthAndMaLinking(unittest.TestCase):
    """Studio command scopes, per-Device repair health evaluations, and MA player link matching."""

    CANDIDATES: ClassVar[list[tuple[str, str, str]]] = [
        ("media_player.desk_assistant", "Latter", "desk-assistant-p4-86"),
        ("media_player.mobile_assistant", "Latter", "mobile-assistant-s3-206"),
        ("media_player.office_amp", "Music Assistant", "Sendspin"),
    ]

    def test_studio_targeting_and_command_scopes(self) -> None:
        devs = [_Dev("sub_a", "kitchen"), _Dev("sub_b", "mobile")]
        find = studio_scope.find_by_subentry_id
        self.assertIs(find(devs, "sub_b"), devs[1])
        self.assertIs(find(devs, " sub_a "), devs[0])
        for missing in (None, "", "   ", "mobile", "SUB_A", "sub", "entry_hub"):
            self.assertIsNone(find(devs, missing), missing)
        self.assertIsNone(find([], "sub_a"))

        self.assertFalse(studio_scope.SYSTEM_COMMANDS & studio_scope.DEVICE_COMMANDS)
        for retired in (
            "save_config",
            "system_entity_action",
            "log_client_error",
            "export_backup_json",
            "restore_backup",
            "format_disk",
            "capture_profile",
            "apply_profile",
            "seed_group_baseline",
            "sync_device_group",
            "set_group_device_setting",
        ):
            self.assertNotIn(retired, studio_scope.SYSTEM_COMMANDS)
            self.assertNotIn(retired, studio_scope.DEVICE_COMMANDS)

    def test_device_issue_ids_and_health_transitions(self) -> None:
        self.assertEqual(
            set(health.device_issue_ids("sub_a")),
            {
                "link_ma_player_sub_a",
                "missing_mapped_entity_sub_a",
                "ble_no_proxies_sub_a",
                "slot_push_failing_sub_a",
                "device_crashed_sub_a",
                "device_brownout_sub_a",
                "firmware_rolled_back_sub_a",
                "outdated_firmware_sub_a",
                "integration_update_recommended_sub_a",
            },
        )
        for reason in ("panic", "int-wdt", "task-wdt", "wdt", "stall"):
            acts = health.evaluate_device_health(
                health.parse_device_health({"core_rev": 41, "reset": reason, "crash": 1, "rollback": 0})
            )
            self.assertEqual(
                acts.raise_issues,
                {"device_crashed": {"reason": reason, "core_rev": "41"}},
            )
            self.assertEqual(acts.delete_issues, {"firmware_rolled_back"})

        brownout = health.evaluate_device_health(
            health.parse_device_health({"core_rev": 41, "reset": "brownout", "crash": 0})
        )
        self.assertEqual(brownout.raise_issues, {"device_brownout": {"core_rev": "41"}})

        for reason in ("power-on", "external", "software", "deep-sleep"):
            clean = health.evaluate_device_health(
                health.parse_device_health({"core_rev": 41, "reset": reason, "crash": 0, "rollback": 0})
            )
            self.assertEqual(clean.raise_issues, {})
            self.assertEqual(
                clean.delete_issues,
                {"device_crashed", "device_brownout", "firmware_rolled_back"},
            )

        rb = health.evaluate_device_health(health.parse_device_health({"reset": "panic", "rollback": "1"}))
        self.assertEqual(set(rb.raise_issues), {"device_crashed", "firmware_rolled_back"})
        carried = health.evaluate_device_health(
            health.parse_device_health({"core_rev": 41, "reset": "software", "crash": 1, "rollback": 0})
        )
        self.assertEqual(
            carried.raise_issues,
            {"device_crashed": {"reason": "prior-crash", "core_rev": "41"}},
        )
        self.assertEqual(carried.delete_issues, {"firmware_rolled_back"})
        self.assertEqual(
            health.parse_device_health(None),
            health.DeviceHealth(None, None, None, None),
        )

    def test_ma_player_configured_link_and_exact_suggestion(self) -> None:
        ma_ids = [c[0] for c in self.CANDIDATES]
        self.assertEqual(
            ma_link.configured_link("media_player.desk_assistant", ma_ids),
            "media_player.desk_assistant",
        )
        self.assertIsNone(ma_link.configured_link("media_player.gone", ma_ids))
        self.assertIsNone(ma_link.configured_link("", ma_ids))
        self.assertIsNone(ma_link.configured_link(None, ma_ids))

        suggest = ma_link.suggest_ma_player
        self.assertEqual(
            suggest(("Latter", "desk-assistant-p4-86"), self.CANDIDATES),
            "media_player.desk_assistant",
        )
        self.assertEqual(
            suggest(("latter", "desk-assistant-p4-86"), self.CANDIDATES),
            "media_player.desk_assistant",
        )
        hw_candidates = [
            ("media_player.desk_assistant", "Latter", "Desk Assistant"),
            ("media_player.wrist_assist", "Latter", "Wrist Assist"),
            ("media_player.office_amp", "Music Assistant", "Sendspin"),
        ]
        self.assertEqual(
            suggest(("latter", "desk-assistant-p4-86"), hw_candidates),
            "media_player.desk_assistant",
        )
        self.assertEqual(
            suggest(("latter", "wrist-assist-206"), hw_candidates),
            "media_player.wrist_assist",
        )
        self.assertIsNone(suggest(("Latter", "remote-assistant-p4-35"), self.CANDIDATES))
        self.assertIsNone(suggest(("Other", "desk-assistant-p4-86"), self.CANDIDATES))
        self.assertIsNone(suggest(("", "Desk Assistant"), hw_candidates))
        twins = [*self.CANDIDATES, ("media_player.desk_assistant_2", "Latter", "desk-assistant-p4-86")]
        self.assertIsNone(suggest(("Latter", "desk-assistant-p4-86"), twins))
        hw_twins = [*hw_candidates, ("media_player.desk_assistant_2", "Latter", "Desk Assistant")]
        self.assertIsNone(suggest(("latter", "desk-assistant-p4-86"), hw_twins))


class TestBoundRpcDeduplicatorSecurityAndSanitizer(unittest.TestCase):
    """Bound `RpcDeduplicator` 16 KB framing, 3-tier security PIN policy, and diagnostics sanitizer."""

    def test_atomic_frame_unicode_reboot_and_16k_limit(self) -> None:
        self.assertEqual(rpc_protocol.MAX_RPC_BYTES, 16384)
        rx = rpc_protocol.RpcDeduplicator()
        frame1 = '1a2b3c4d:1|{"s":"area_action","d":{"entity_id":"light.kitchen","action":"turn_on"}}'
        msg = rx.feed(frame1)
        assert msg is not None
        self.assertEqual((msg[0], msg[1]["entity_id"]), ("area_action", "light.kitchen"))
        self.assertIsNone(rx.feed(frame1))

        body = json.dumps(
            {
                "s": "device_hello",
                "d": {"manifest": {"v": 2, "label": "Café Living — Panel ✨", "w": 720, "h": 720}},
            },
            ensure_ascii=False,
        )
        done = rx.feed(f"00aa11bb:7|{body}")
        assert done is not None
        self.assertEqual((done[0], done[1]["manifest"]["label"]), ("device_hello", "Café Living — Panel ✨"))

        big_payload = json.dumps({"s": "device_telemetry", "d": {"pad": "x" * 2048}})
        self.assertEqual(
            rx.feed(f"00aa11bb:8|{big_payload}"),
            ("device_telemetry", {"pad": "x" * 2048}),
        )
        self.assertIsNone(rx.feed(f"00aa11bb:9|{{{'x' * rpc_protocol.MAX_RPC_BYTES}"))

        fresh = rx.feed('99ff0011:1|{"s":"calendar_fetch","d":{"req_id":4}}')
        assert fresh is not None
        self.assertEqual((fresh[0], fresh[1]["req_id"]), ("calendar_fetch", 4))

    def test_pbkdf2_pin_and_three_tier_enforcement(self) -> None:
        hashed = security_policy.hash_security_pin("2580")
        self.assertTrue(security_policy.verify_security_pin("2580", hashed))
        self.assertFalse(security_policy.verify_security_pin("2581", hashed))
        for bad_pin in ("123", "1234567890123", "12ab", ""):
            with self.assertRaises(ValueError):
                security_policy.hash_security_pin(bad_pin)

        self.assertFalse(
            security_policy.is_sensitive_perimeter_action("lock", "lock", entity_id="lock.front_door")
        )
        self.assertFalse(
            security_policy.is_sensitive_perimeter_action(
                "cover", "open_cover", entity_id="cover.living_room_shades"
            )
        )
        self.assertTrue(
            security_policy.is_sensitive_perimeter_action("lock", "unlock", entity_id="lock.front_door")
        )
        self.assertTrue(
            security_policy.is_sensitive_perimeter_action(
                "alarm_control_panel", "disarm", entity_id="alarm_control_panel.home"
            )
        )
        self.assertTrue(
            security_policy.is_sensitive_perimeter_action(
                "cover", "open_cover", entity_id="cover.garage_door"
            )
        )

        self.assertEqual(
            security_policy.effective_security_pin_policy("auto", is_roaming=False, alarm_has_code=False),
            "require_pin",
        )
        self.assertEqual(
            security_policy.effective_security_pin_policy("auto", is_roaming=True, alarm_has_code=False),
            "allow",
        )
        self.assertEqual(
            security_policy.check_perimeter_action_allowed(
                "block", provided_code="2580", stored_pin_hash=hashed
            ),
            (False, "security_action_blocked"),
        )
        self.assertEqual(
            security_policy.check_perimeter_action_allowed(
                "require_pin", provided_code="", stored_pin_hash=hashed
            ),
            (False, "security_pin_required"),
        )
        self.assertEqual(
            security_policy.check_perimeter_action_allowed(
                "require_pin", provided_code="0000", stored_pin_hash=hashed
            ),
            (False, "security_pin_invalid"),
        )
        self.assertEqual(
            security_policy.check_perimeter_action_allowed(
                "require_pin", provided_code="2580", stored_pin_hash=hashed
            ),
            (True, ""),
        )

    def test_sanitizes_sigs_macs_payloads_and_calendar_pii(self) -> None:
        raw = {
            "system_config": {
                "security_pin_hash": "pbkdf2_sha256$200000$aa$bb",
                "system_ble_uuid": "11223344-5566-7788-99aa-bbccddeeff00",
            },
            "ble_scanners": {
                "AA:BB:CC:DD:EE:FF": {
                    "url": "http://192.168.1.10:8123/api/latter/camera/desk?w=466&sig=1762000000.deadbeef"
                }
            },
            "sensors": {
                "area_context": {"payload": "v1\x1f1\x1f1\x1fsecret", "rev": 4},
                "calendar_agenda": {
                    "records": [["TODAY 14:30", "Doctor Appointment", "123 Private Way", "0"]],
                    "event_count": 1,
                },
            },
        }
        clean = diagnostics_sanitizer.sanitize_diagnostics_payload(raw)
        self.assertEqual(clean["system_config"]["security_pin_hash"], "**REDACTED**")
        self.assertEqual(clean["system_config"]["system_ble_uuid"], "**REDACTED**")
        self.assertNotIn("AA:BB:CC:DD:EE:FF", clean["ble_scanners"])
        scanner_key = next(iter(clean["ble_scanners"]))
        self.assertTrue(scanner_key.startswith("mac_"))
        self.assertIn("sig=**REDACTED**", clean["ble_scanners"][scanner_key]["url"])
        self.assertEqual(clean["sensors"]["area_context"]["payload"], "**REDACTED**")
        self.assertEqual(
            clean["sensors"]["calendar_agenda"]["records"],
            [["TODAY 14:30", "**REDACTED**", "**REDACTED**", "0"]],
        )


def _flip_hex_char(hex_str: str, idx: int) -> str:
    pos = idx % len(hex_str)
    replacement = "0" if hex_str[pos] != "0" else "1"
    return f"{hex_str[:pos]}{replacement}{hex_str[pos + 1 :]}"


class TestHypothesisProtocolAndSecurityFuzz(unittest.TestCase):
    """Property-based Hypothesis fuzzers for Protocol v1 delimiters, UTF-8 truncation, PIN AEAD wrap, and RPC framing."""

    @settings(max_examples=100, deadline=None, database=None)
    @given(
        subfields=st.lists(_ADVERSARIAL_TEXT, min_size=1, max_size=8),
        records=st.lists(st.lists(_ADVERSARIAL_TEXT, min_size=1, max_size=5), min_size=1, max_size=6),
    )
    def test_proto_compact_json_encoding_and_domain_packing(
        self, subfields: list[str], records: list[list[str]]
    ) -> None:
        cleaned = [clean_proto_text(s) for s in subfields]
        for c in cleaned:
            self.assertIsNone(_UNSAFE_CTRL_RE.search(c))
        self.assertEqual(json.loads(encode_proto_json(cleaned)), cleaned)

        packer = DomainPayloadPacker(epoch=123456)
        padded_area = [*subfields, *([""] * (11 - len(subfields)))]
        _rev, frame = packer.pack("area_telemetry", *padded_area)
        env = json.loads(frame)
        self.assertEqual((env["v"], env["e"]), (1, 123456))
        self.assertLessEqual(len(env["d"]), 11)
        for val in env["d"].values():
            if isinstance(val, str):
                self.assertIsNone(_UNSAFE_CTRL_RE.search(val))

        padded_hh = [*subfields[:6], *([""] * (6 - min(6, len(subfields))))]
        _rev_hh, frame_hh = packer.pack("home_hub_live", *padded_hh)
        self.assertLessEqual(len(json.loads(frame_hh)["d"]), 6)

        padded_ic = [*subfields[:12], *([""] * (12 - min(12, len(subfields))))]
        _rev_ic, frame_ic = packer.pack("intercom_call", *padded_ic)
        self.assertLessEqual(len(json.loads(frame_ic)["d"]), 12)

        encoded_recs = encode_proto_json([[clean_proto_text(col) for col in row] for row in records])
        decoded_recs = json.loads(encoded_recs)
        self.assertEqual(len(decoded_recs), len(records))
        for dec_row, orig_row in zip(decoded_recs, records, strict=True):
            self.assertEqual(len(dec_row), len(orig_row))
            for col in dec_row:
                self.assertIsNone(_UNSAFE_CTRL_RE.search(col))

    @settings(max_examples=100, deadline=None, database=None)
    @given(
        text=_ADVERSARIAL_TEXT,
        max_bytes=st.integers(min_value=0, max_value=512),
    )
    def test_utf8_safe_truncate_never_splits_multibyte_sequences(self, text: str, max_bytes: int) -> None:
        out = _PAYLOADS_MOD.utf8_safe_truncate(text, max_bytes)
        encoded = out.encode("utf-8")
        self.assertLessEqual(len(encoded), max_bytes)
        self.assertTrue(text.startswith(out))
        if "\ufffd" not in text:
            self.assertNotIn("\ufffd", out)
        if len(out) < len(text):
            next_char_bytes = len((out + text[len(out)]).encode("utf-8"))
            self.assertGreater(next_char_bytes, max_bytes)
        self.assertEqual(_PAYLOADS_MOD.utf8_safe_truncate(text, -5), "")

    @settings(max_examples=100, deadline=None, database=None)
    @given(
        pins=st.lists(
            st.text(
                alphabet="0123456789",
                min_size=security_policy.MIN_PIN_LEN,
                max_size=security_policy.MAX_PIN_LEN,
            ),
            min_size=1,
            max_size=6,
        ),
        nonce_steps=st.lists(st.integers(min_value=1, max_value=5000), min_size=6, max_size=6),
        entity_id=st.sampled_from(["lock.front_door", "alarm_control_panel.site", "cover.garage_door"]),
        action=st.sampled_from(["unlock", "disarm", "open_cover"]),
        tamper_idx=st.integers(min_value=0, max_value=63),
    )
    def test_pin_session_key_wrap_unwrap_and_tamper_replay_rejection(
        self,
        pins: list[str],
        nonce_steps: list[int],
        entity_id: str,
        action: str,
        tamper_idx: int,
    ) -> None:
        key_id, key_bytes = security_policy.derive_pin_session_key(bytes(range(1, 33)), "boot-fuzz-1")
        last_nonce = 0
        last_wrapped = ""
        for pin, step in zip(pins, nonce_steps, strict=False):
            nonce = last_nonce + step
            wrapped = security_policy.wrap_pin_code(key_id, key_bytes, nonce, entity_id, action, pin)
            self.assertTrue(security_policy.is_wrapped_pin_code(wrapped))
            unwrapped_pin, unwrapped_nonce = security_policy.unwrap_pin_code(
                key_id, key_bytes, last_nonce, entity_id, action, wrapped
            )
            self.assertEqual(unwrapped_pin, pin)
            self.assertEqual(unwrapped_nonce, nonce)

            with self.assertRaises(security_policy.PinWrapError) as replay_ctx:
                security_policy.unwrap_pin_code(key_id, key_bytes, nonce, entity_id, action, wrapped)
            self.assertEqual(replay_ctx.exception.reason, "replay")
            last_nonce = nonce
            last_wrapped = wrapped

        parts = last_wrapped.split(":")
        bad_ct = ":".join([parts[0], parts[1], parts[2], _flip_hex_char(parts[3], tamper_idx), parts[4]])
        with self.assertRaises(security_policy.PinWrapError) as ct_ctx:
            security_policy.unwrap_pin_code(key_id, key_bytes, 0, entity_id, action, bad_ct)
        self.assertEqual(ct_ctx.exception.reason, "bad_mac")

        bad_mac = ":".join([parts[0], parts[1], parts[2], parts[3], _flip_hex_char(parts[4], tamper_idx)])
        with self.assertRaises(security_policy.PinWrapError) as mac_ctx:
            security_policy.unwrap_pin_code(key_id, key_bytes, 0, entity_id, action, bad_mac)
        self.assertEqual(mac_ctx.exception.reason, "bad_mac")

        bad_kid = ":".join([parts[0], _flip_hex_char(parts[1], tamper_idx), parts[2], parts[3], parts[4]])
        with self.assertRaises(security_policy.PinWrapError) as kid_ctx:
            security_policy.unwrap_pin_code(key_id, key_bytes, 0, entity_id, action, bad_kid)
        self.assertEqual(kid_ctx.exception.reason, "key_mismatch")

        with self.assertRaises(security_policy.PinWrapError) as aad_ctx:
            security_policy.unwrap_pin_code(key_id, key_bytes, 0, f"{entity_id}_other", action, last_wrapped)
        self.assertEqual(aad_ctx.exception.reason, "bad_mac")

    @settings(max_examples=100, deadline=None, database=None)
    @given(data=st.data())
    def test_rpc_reassembler_chunking_out_of_order_duplicates_and_bounds(self, data: st.DataObject) -> None:
        svc = data.draw(st.sampled_from(["area_action", "device_hello", "set_device_prefs", "music_browse"]))
        payload_dict = data.draw(
            st.dictionaries(
                keys=st.text(alphabet="abcdefghij_", min_size=1, max_size=12),
                values=st.one_of(_ADVERSARIAL_TEXT, st.integers(-9999, 9999), st.booleans()),
                min_size=0,
                max_size=6,
            )
        )
        encoded_json = json.dumps({"s": svc, "d": payload_dict}, ensure_ascii=False)
        rx = rpc_protocol.RpcDeduplicator()
        boot_id = "deadbeef"
        seq = data.draw(st.integers(min_value=1, max_value=10000))
        raw_frame = f"{boot_id}:{seq}|{encoded_json}"
        result = rx.feed(raw_frame)
        assert result is not None
        self.assertEqual(result, (svc, payload_dict))
        self.assertIsNone(rx.feed(raw_frame))

        oversized_body = "x" * (rpc_protocol.MAX_RPC_BYTES + 64)
        self.assertIsNone(rx.feed(f"{boot_id}:{seq + 1}|{oversized_body}"))


def test_hass_byte_budget_chunking_and_truncation_telemetry(hass: HomeAssistant) -> None:
    """Chunked domains enforce max_payload_bytes, UTF-8 value_text bytes, and truncation counts."""
    tracker = ProtoTruncationTracker()
    packer = DomainPayloadPacker(epoch=5)
    with bind_proto_truncation_tracker(tracker):
        big_b64 = base64.b64encode(b"\xaa" * 1024).decode("ascii")
        icon_map = {f"{0x10000000 + i:08x}": big_b64 for i in range(20)}
        _, ic_frames = packer.pack_icon_pack(icon_map)
        ic_budget = PROTOCOL_V1_DATA["domains"]["icon_pack"]["max_payload_bytes"]
        assert len(ic_frames) >= 2
        assert all(len(f.encode("utf-8")) <= ic_budget for f in ic_frames)

        dock = [
            {
                "k": "entity",
                "t": f"light.dock_room_{i}",
                "a": "toggle",
                "l": "X" * 24,
                "i": "mdi:lightbulb",
                "v": "100%",
            }
            for i in range(24)
        ]
        titles = {str(p): f"Page Title {p:02d} Long" for p in range(32)}
        pinned = [
            {
                "k": "entity",
                "t": f"sensor.long_entity_name_number_{i:03d}",
                "a": "toggle",
                "l": "L" * 24,
                "i": "mdi:thermometer",
                "v": "22.5 C",
                "p": i // 12,
                "c": i % 4,
                "r": (i // 4) % 3,
            }
            for i in range(120)
        ]
        _, sc_frames = packer.pack_shortcuts(dock, pinned, titles)
        sc_budget = PROTOCOL_V1_DATA["domains"]["shortcuts"]["max_payload_bytes"]
        assert all(len(f.encode("utf-8")) <= sc_budget for f in sc_frames)

        recs = shortcut_records(
            [{"kind": "entity", "target": "sensor.t", "action": "toggle", "value_text": "🔥" * 12}]
        )
        assert len(recs[0]["v"].encode("utf-8")) <= SHORTCUT_VALUE_TEXT_MAX

        resolve_shortcut_wire_items(
            hass,
            [{"kind": "route", "target": "app:music"} for _ in range(5)],
            max_len=3,
        )
        stats = get_proto_truncation_stats(tracker=tracker)
        assert stats.get("shortcuts.items", 0) >= 2


async def test_hass_chunked_catalogs_live_alignment_and_missing_entity_stability(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify multi-chunk packing for home_hub_catalog, cameras_catalog, remote_catalog and 1:1 live index alignment."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)

        alarms = [f"alarm_control_panel.p_{i}" for i in range(4)]
        therms = [f"climate.t_{i}" for i in range(10)]
        locks = [f"lock.l_{i}" for i in range(10)]
        garages = [f"cover.g_{i}" for i in range(6)]
        vacuums = [f"vacuum.v_{i}" for i in range(6)]
        for eid in alarms:
            hass.states.async_set(eid, "disarmed", {"friendly_name": eid})
        for eid in therms:
            hass.states.async_set(
                eid, "heat", {"friendly_name": eid, "temperature": 70, "current_temperature": 69}
            )
        for eid in locks:
            hass.states.async_set(eid, "locked", {"friendly_name": eid})
        for eid in garages:
            hass.states.async_set(eid, "closed", {"device_class": "garage", "friendly_name": eid})
        for eid in vacuums:
            hass.states.async_set(eid, "docked", {"friendly_name": eid})

        global_cfg[CONF_ALARM_ENTITIES] = alarms
        global_cfg[CONF_THERMOSTAT_ENTITIES] = therms
        global_cfg[CONF_LOCK_ENTITIES] = locks
        global_cfg[CONF_GARAGE_ENTITIES] = garages
        global_cfg[CONF_VACUUM_ENTITIES] = vacuums
        await hass.async_block_till_done()

        coord.domain_cache.invalidate("home_hub_catalog", "home_hub_live")
        _, hh_cat = coord.domain_cache.get_home_hub_catalog_payload()
        assert len(hh_cat["frames"]) == (36 + HOME_HUB_CHUNK_SIZE - 1) // HOME_HUB_CHUNK_SIZE
        hh_d0 = json.loads(hh_cat["frames"][0])["d"]
        hh_d1 = json.loads(hh_cat["frames"][1])["d"]
        assert (hh_d0["chunk_index"], hh_d0["chunk_count"]) == (0, len(hh_cat["frames"]))
        assert (hh_d1["chunk_index"], hh_d1["chunk_count"]) == (1, len(hh_cat["frames"]))
        assert hh_d1.get("broadcast_phrases", []) == []

        hass.states.async_remove("lock.l_3")
        coord.domain_cache.clear("home_hub_live")
        _, hh_live = coord.domain_cache.get_home_hub_live_payload()
        live_d = json.loads(hh_live["payload"])["d"]
        assert live_d["catalog_rev"] == hh_cat["rev"]
        lock_states = live_d["locks_state"]
        assert len(lock_states) == 10
        assert lock_states[3] == ""
        assert lock_states[4] == "locked"

        cams = [f"camera.c_{i}" for i in range(18)]
        for eid in cams:
            hass.states.async_set(eid, "idle", {"friendly_name": eid})
        global_cfg[CONF_CAMERA_ENTITIES] = cams
        coord.domain_cache.invalidate("cameras_catalog", "intercom_call")
        _, cam_cat = coord.domain_cache.get_cameras_catalog_payload()
        assert len(cam_cat["frames"]) == (18 + CAMERAS_CHUNK_SIZE - 1) // CAMERAS_CHUNK_SIZE
        assert "/api/latter/camera_stream/" in json.loads(cam_cat["frames"][0])["d"]["camera_stream_url"]
        assert json.loads(cam_cat["frames"][1])["d"].get("camera_stream_url", "") == ""

        rems = [f"remote.r_{i}" for i in range(20)]
        for idx, eid in enumerate(rems):
            hass.states.async_set(eid, "on" if idx % 2 == 0 else "off", {"friendly_name": f"TV {idx}"})
        global_cfg[CONF_REMOTES_LIST] = rems
        coord.domain_cache.invalidate("remote_catalog", "remote_live")
        _, rem_cat = coord.domain_cache.get_remote_catalog_payload()
        _, rem_live = coord.domain_cache.get_remote_live_payload()
        assert len(rem_cat["frames"]) == (20 + REMOTE_CHUNK_SIZE - 1) // REMOTE_CHUNK_SIZE
        rem_live_d = json.loads(rem_live["payload"])["d"]
        assert rem_live_d["catalog_rev"] == rem_cat["rev"]
        assert rem_live_d["configured_count"] == 20
        assert rem_live_d["slot_states"] == "10" * 10
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_live_hub_registers_only_seven_public_services_and_private_rpc_dispatcher(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify runtime `hass.services` exposes ONLY the 7 public actions while `hub.rpc_dispatcher` handles all 22 RPCs."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    live_services = set(hass.services.async_services_for_domain(DOMAIN))
    assert live_services == set(PUBLIC_SERVICES) == EXPECTED_PUBLIC_SERVICES
    assert len(ALL_RPC_METHODS) == len(PROTOCOL_V1_DATA["rpc_methods"])
    assert isinstance(sys_obj.rpc_dispatcher, LatterRpcDispatcher)
    for internal_rpc in set(ALL_RPC_METHODS) - set(PUBLIC_SERVICES):
        assert not hass.services.has_service(DOMAIN, internal_rpc)

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "display_state",
        {"power_state": 1, "brightness_pct": 45, "screensaver_active": True},
    )
    assert coord.prefs.screensaver_active is True
    assert coord.prefs.display_brightness_pct == 45
    assert await hass.config_entries.async_unload(entry.entry_id) is True
