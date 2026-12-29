"""Pure-stdlib Protocol v1 payload packer, multi-tier delimiter escaping, and record formatters."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
import hashlib
import logging
import math
import re
import secrets
from typing import Any, Final, SupportsIndex, overload
import unicodedata

from .protocol_specs import (
    DEFAULT_GAMES_ITEMS,
    DEFAULT_TOOLS_ITEMS,
    DEVICE_PREF_SPEC_MAP,
    HEX_RGB_RE,
    PROTOCOL_LIMITS,
    PROTOCOL_V1_DATA,
    PROTOCOL_V1_DOMAINS,
    UTC_ZONE_ALIASES,
    WORLD_CLOCK_CATALOG_MAP,
    DevicePrefSpec,
    get_cached_zoneinfo,
    normalize_alarms_summary,
    normalize_games_items,
    normalize_screensaver_brightness,
    normalize_tools_items,
    normalize_world_clocks_spec,
    parse_world_clocks_spec,
    resolve_device_pref_value,
    sanitize_clock_label,
    snap_calendar_lookahead_days,
)

FIELD_SEP: Final = "\x1f"
RECORD_SEP: Final = "\x1e"
SUBFIELD_SEP: Final = "|"
SHORTCUTS_CHUNK_SIZE: Final = PROTOCOL_LIMITS["shortcuts_chunk_size"]
HOME_HUB_CHUNK_SIZE: Final = PROTOCOL_LIMITS["home_hub_chunk_size"]
HOME_HUB_MAX_CHUNKS: Final = PROTOCOL_LIMITS["home_hub_max_chunks"]
CAMERAS_CHUNK_SIZE: Final = PROTOCOL_LIMITS["cameras_chunk_size"]
CAMERAS_MAX_CHUNKS: Final = PROTOCOL_LIMITS["cameras_max_chunks"]
REMOTE_CHUNK_SIZE: Final = PROTOCOL_LIMITS["remote_chunk_size"]
REMOTE_MAX_CHUNKS: Final = PROTOCOL_LIMITS["remote_max_chunks"]
ALARMS_PANELS_MAX: Final = PROTOCOL_LIMITS["alarms_panels_max"]
ALERT_QUEUE_MAX: Final = PROTOCOL_LIMITS["alert_queue_max"]

_CTRL_MAX_ORD: Final = 0x1F
_DEL_ORD: Final = 0x7F
_DAYS_PER_WEEK: Final = 7
_MINUTES_PER_HOUR: Final = 60
_MAX_CAL_CHUNK_SIZE: Final = PROTOCOL_LIMITS["calendar_window_max_chunks"]
_MAX_CAL_IDX: Final = PROTOCOL_LIMITS["calendar_sources_max_records"] - 1
_MAX_MINUTE_IN_DAY: Final = 1439
_MIDNIGHT_END_MINUTE: Final = 1440
_MAX_PERCENT: Final = 100
_COLOR_PALETTE_MOD: Final = 6
_EPOCH_BITS: Final = 31

_PROTO_FIELD_UNSAFE_RE: Final = re.compile(r"[\x00-\x1f\x7f\u2028\u2029]")
_SWITCH_TRUE_TOKENS: Final[frozenset[str]] = frozenset({"1", "true", "on", "yes"})
_SWITCH_FALSE_TOKENS: Final[frozenset[str]] = frozenset({"0", "false", "off", "no"})

CALENDAR_MAX_RECORDS: Final = PROTOCOL_LIMITS["calendar_summary_max_records"]
CALENDAR_TIME_MAX: Final = PROTOCOL_LIMITS["calendar_summary_time_max_bytes"]
CALENDAR_TITLE_MAX: Final = PROTOCOL_LIMITS["calendar_summary_title_max_bytes"]
CALENDAR_LOCATION_MAX: Final = PROTOCOL_LIMITS["calendar_summary_location_max_bytes"]
_DAY_ABBR: Final[tuple[str, ...]] = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_MONTH_ABBR: Final[tuple[str, ...]] = (
    "", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
)
HA_ABSENT_STATES: Final[frozenset[str]] = frozenset({"", "unknown", "unavailable"})

CAMERAS_MAX_RECORDS: Final = PROTOCOL_LIMITS["cameras_max_records"]
CAMERA_NAME_MAX: Final = PROTOCOL_LIMITS["camera_name_max_bytes"]
HUB_ENTITY_NAME_MAX: Final = PROTOCOL_LIMITS["hub_entity_name_max_bytes"]
HUB_ENTITY_STATE_MAX: Final = PROTOCOL_LIMITS["hub_entity_state_max_bytes"]
THERMOSTATS_MAX_RECORDS: Final = PROTOCOL_LIMITS["thermostats_max_records"]
LOCKS_MAX_RECORDS: Final = PROTOCOL_LIMITS["locks_max_records"]
GARAGES_MAX_RECORDS: Final = PROTOCOL_LIMITS["garages_max_records"]
VACUUMS_MAX_RECORDS: Final = PROTOCOL_LIMITS["vacuums_max_records"]
AREA_CLIMATES_MAX_RECORDS: Final = PROTOCOL_LIMITS["area_climates_max_records"]
BROADCAST_PHRASES_MAX_RECORDS: Final = PROTOCOL_LIMITS["broadcast_phrases_max_records"]
BROADCAST_PHRASE_MAX_LEN: Final = PROTOCOL_LIMITS["broadcast_phrase_max_bytes"]
DOORBELL_REPLY_PHRASES_MAX_RECORDS: Final = PROTOCOL_LIMITS["doorbell_reply_phrases_max_records"]
DOORBELL_REPLY_PHRASE_MAX_LEN: Final = PROTOCOL_LIMITS["doorbell_reply_phrase_max_bytes"]
REMOTE_MAX_RECORDS: Final = PROTOCOL_LIMITS["remotes_max_records"]
REMOTE_LABEL_MAX: Final = PROTOCOL_LIMITS["remote_label_max_bytes"]
REMOTE_KINDS: Final[tuple[str, ...]] = ("remote", "media_player")
FORECAST_MAX_RECORDS: Final = PROTOCOL_LIMITS["forecast_max_records"]
FORECAST_COND_MAX: Final = PROTOCOL_LIMITS["forecast_cond_max_bytes"]
CALENDAR_SOURCES_MAX: Final = PROTOCOL_LIMITS["calendar_sources_max_records"]
CALENDAR_SOURCE_LABEL_MAX: Final = PROTOCOL_LIMITS["calendar_source_label_max_bytes"]
CALENDAR_LOCATIONS_MAX: Final = PROTOCOL_LIMITS["calendar_locations_max_records"]
CALENDAR_LOCATION_ITEM_MAX: Final = PROTOCOL_LIMITS["calendar_location_max_bytes"]
CALENDAR_WINDOW_MAX_EVENTS: Final = PROTOCOL_LIMITS["calendar_window_max_events"]
CALENDAR_WINDOW_CHUNK_SIZE: Final = PROTOCOL_LIMITS["calendar_window_chunk_size"]
CALENDAR_WINDOW_UID_MAX: Final = PROTOCOL_LIMITS["calendar_window_uid_max_bytes"]
CALENDAR_WINDOW_TITLE_MAX: Final = PROTOCOL_LIMITS["calendar_window_title_max_bytes"]
CALENDAR_WINDOW_LOCATION_MAX: Final = PROTOCOL_LIMITS["calendar_window_location_max_bytes"]
CALENDAR_WINDOW_DESC_MAX: Final = PROTOCOL_LIMITS["calendar_window_desc_max_bytes"]

_DEVICE_PREFS_BODY_NAMES: Final[tuple[str, ...]] = tuple(
    str(f["name"]) for f in PROTOCOL_V1_DATA["domains"]["device_prefs"]["fields"]
)
_DOMAIN_FIELD_COUNTS: Final[dict[str, int]] = {
    dom: len(spec.get("fields", ()))
    for dom, spec in PROTOCOL_V1_DATA.get("domains", {}).items()
    if isinstance(spec, Mapping)
}
_UNESCAPE_MAP: Final[dict[str, str]] = {"\\": "\\", "p": "|", "s": ";"}

_LOGGER = logging.getLogger(__name__)
_PROTO_TRUNCATION_COUNTS: dict[str, int] = {}


def record_proto_truncation(context: str, dropped_count: int = 1) -> None:
    """Record clipped Protocol v1 records and emit a deduplicated first-occurrence warning."""
    dropped = max(1, int(dropped_count))
    key = str(context or "proto_records").strip() or "proto_records"
    prev = _PROTO_TRUNCATION_COUNTS.get(key, 0)
    _PROTO_TRUNCATION_COUNTS[key] = prev + dropped
    if prev == 0:
        _LOGGER.warning(
            "Protocol v1 cap clipped %d record(s) in %s (further clips counted in Diagnostics)",
            dropped,
            key,
        )


def get_proto_truncation_stats() -> dict[str, int]:
    """Return non-zero Protocol v1 record truncation counts keyed by domain/field context."""
    return {k: v for k, v in sorted(_PROTO_TRUNCATION_COUNTS.items()) if v > 0}


def reset_proto_truncation_stats() -> None:
    """Clear accumulated Protocol v1 truncation counters (used by tests)."""
    _PROTO_TRUNCATION_COUNTS.clear()


def parse_opt_bool(val: object) -> bool | None:
    """Parse an optional boolean or string flag (`'1'`/`'true'`/`'yes'`/`'on'` vs `'0'`/`'false'`/`'no'`/`'off'`)."""
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val) if math.isfinite(val) else None
    s = str(val).strip().lower()
    if not s:
        return None
    if s in _SWITCH_TRUE_TOKENS:
        return True
    if s in _SWITCH_FALSE_TOKENS:
        return False
    return None


def parse_bool(val: object, default: bool = False) -> bool:
    """Safely parse booleans or YAML string booleans (`'true'`, `'false'`, `'1'`, `'0'`)."""
    if val is None:
        return default
    if isinstance(val, str) and not val.strip():
        return False
    parsed = parse_opt_bool(val)
    return default if parsed is None else parsed


def parse_opt_float(val: object) -> float | None:
    """Safely parse an optional finite float, rejecting booleans and non-finite values."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, str):
        val = val.strip()
        if not val:
            return None
    elif not isinstance(val, (int, float)):
        return None
    try:
        parsed = float(val)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def parse_float(val: object, default: float = 0.0) -> float:
    """Safely parse a finite float, returning `default` when absent, boolean, or non-finite."""
    return parsed if (parsed := parse_opt_float(val)) is not None else default


def parse_int(val: object, default: int = 0) -> int:
    """Safely parse a truncating integer, rejecting booleans and non-finite floats."""
    return int(parsed) if (parsed := parse_opt_float(val)) is not None else default


def parse_opt_int(val: object) -> int | None:
    """Safely parse an optional truncating integer, rejecting booleans and non-finite floats."""
    return int(parsed) if (parsed := parse_opt_float(val)) is not None else None


def parse_round_int(val: object, default: int = 0) -> int:
    """Safely parse a rounded integer, rejecting booleans and non-finite floats."""
    return round(parsed) if (parsed := parse_opt_float(val)) is not None else default


def parse_opt_round_int(val: object) -> int | None:
    """Safely parse an optional rounded integer, rejecting booleans and non-finite floats."""
    return round(parsed) if (parsed := parse_opt_float(val)) is not None else None


def ha_value(val: Any) -> Any:
    """Return `""` for a value Home Assistant reports as absent (`None`, `""`, `unknown`, `unavailable`)."""
    if val is None:
        return ""
    if isinstance(val, str) and val.strip().lower() in HA_ABSENT_STATES:
        return ""
    return val


def utf8_safe_truncate(s: str | None, max_bytes: int) -> str:
    """Truncate `s` to at most `max_bytes` UTF-8 bytes without splitting any multi-byte codepoint."""
    if not s or max_bytes <= 0:
        return ""
    raw = str(s).encode("utf-8", errors="replace")
    return raw[:max_bytes].decode("utf-8", errors="ignore")


def escape_proto_subfield(val: object) -> str:
    """Escape `\\` -> `\\\\`, `|` -> `\\p`, `;` -> `\\s` after stripping control characters."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "1" if val else "0"
    clean = _PROTO_FIELD_UNSAFE_RE.sub(" ", str(val))
    return clean.replace("\\", "\\\\").replace("|", "\\p").replace(";", "\\s")


def unescape_proto_subfield(val: str | None) -> str:
    """Decode a subfield encoded with `escape_proto_subfield` (`\\\\` -> `\\`, `\\p` -> `|`, `\\s` -> `;`)."""
    if not val:
        return ""
    s = str(val)
    if "\\" not in s:
        return s
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n and (mapped := _UNESCAPE_MAP.get(s[i + 1])) is not None:
            out.append(mapped)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


class ProtoRecords(tuple[Sequence[Any], ...]):
    """A Protocol v1 `records` field: a tuple of records, each a sequence of subfields."""

    _sanitized: bool = False

    @classmethod
    def from_sanitized(cls, rows: Iterable[Sequence[str]]) -> ProtoRecords:
        """Build `ProtoRecords` whose subfields are already escaped via `sanitize_proto_subfield`."""
        inst = cls(rows)
        inst._sanitized = True
        return inst

    @overload
    def __getitem__(self, key: SupportsIndex, /) -> Sequence[Any]: ...

    @overload
    def __getitem__(self, key: slice[Any, Any, Any], /) -> ProtoRecords: ...

    def __getitem__(self, key: SupportsIndex | slice[Any, Any, Any], /) -> Any:
        result = super().__getitem__(key)
        if isinstance(key, slice):
            return ProtoRecords.from_sanitized(result) if self._sanitized else ProtoRecords(result)
        return result


_ASCII_CTRL_TRANS: Final[dict[int, str]] = {
    **{c: " " for c in range(_CTRL_MAX_ORD + 1)},
    _DEL_ORD: " ",
}


def _is_control_or_sep_char(ch: str) -> bool:
    code = ord(ch)
    return code <= _CTRL_MAX_ORD or code == _DEL_ORD or unicodedata.category(ch) in ("Cc", "Zl", "Zp")


def sanitize_proto_subfield(val: object, max_len: int | None = None) -> str:
    """Return one escaped, delimiter-safe records subfield (`\\` -> `\\\\`, `|` -> `\\p`, `;` -> `\\s`)."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "1" if val else "0"
    text = str(val)
    if text.isascii():
        s = " ".join(text.translate(_ASCII_CTRL_TRANS).split())
    else:
        s = " ".join("".join(" " if _is_control_or_sep_char(ch) else ch for ch in text).split())
    if max_len is not None and len(s.encode("utf-8")) > max_len:
        s = utf8_safe_truncate(s, max_len).rstrip()
    return s.replace("\\", "\\\\").replace("|", "\\p").replace(";", "\\s")


def encode_proto_records(records: Iterable[Sequence[object]]) -> str:
    """Encode records as `0x1E`-joined records of `|`-joined, sanitized subfields."""
    if isinstance(records, ProtoRecords) and records._sanitized:
        return RECORD_SEP.join(SUBFIELD_SEP.join(str(sub) for sub in rec) for rec in records)
    return RECORD_SEP.join(
        SUBFIELD_SEP.join(sanitize_proto_subfield(sub) for sub in rec) for rec in records
    )


def build_proto_records(
    rows: Iterable[Sequence[object]],
    caps: Sequence[int | None],
    max_records: int,
    *,
    context: str = "",
) -> ProtoRecords:
    """Return up to `max_records` sanitized records; `caps[i]` caps subfield `i` (`None` = uncapped)."""
    out: list[tuple[str, ...]] = []
    dropped = 0
    for row in rows:
        if len(out) >= max_records:
            dropped += 1
            continue
        out.append(
            tuple(
                sanitize_proto_subfield(val, cap)
                for val, cap in zip(row, caps, strict=True)
            )
        )
    if dropped > 0:
        record_proto_truncation(context or "proto_records", dropped)
    return ProtoRecords.from_sanitized(out)


def _whole_number(val: object) -> str:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return ""
    try:
        fval = float(val)
        return str(round(fval)) if math.isfinite(fval) else ""
    except (TypeError, ValueError, OverflowError):
        return ""


def _finite_float_field(val: object) -> float | str:
    if val is None or isinstance(val, bool) or val == "" or not isinstance(val, (int, float, str)):
        return ""
    try:
        fval = float(val)
    except (TypeError, ValueError, OverflowError):
        return ""
    return fval if math.isfinite(fval) else ""


def _temp_tenths(val: object) -> str:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return ""
    try:
        fval = float(val)
        if not math.isfinite(fval):
            return ""
        val_f = round(fval, 1)
        return str(int(val_f)) if val_f.is_integer() else f"{val_f:.1f}"
    except (TypeError, ValueError, OverflowError):
        return ""


def _int_or_zero(val: object) -> int:
    if isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return 0
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def alarm_meta_records(alarms: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Metadata records for Home Hub security alarm panels (`entity_id|name|area_id|caps`)."""
    rows = (
        (
            a.get("entity_id"),
            a.get("name"),
            a.get("area_id"),
            _int_or_zero(a.get("alarm_caps", a.get("caps"))),
        )
        for a in alarms
    )
    return build_proto_records(
        rows,
        (None, HUB_ENTITY_NAME_MAX, None, None),
        ALARMS_PANELS_MAX,
        context="home_hub_catalog.alarms",
    )


def alarm_state_records(alarms: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Live state records for Home Hub security alarm panels (`state`)."""
    rows = ((a.get("state"),) for a in alarms)
    return build_proto_records(
        rows,
        (HUB_ENTITY_STATE_MAX,),
        ALARMS_PANELS_MAX,
        context="home_hub_live.alarms",
    )


def thermostat_meta_records(thermostats: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Metadata records for Home Hub thermostats (`entity_id|name|area_id|caps`)."""
    rows = (
        (t.get("entity_id"), t.get("name"), t.get("area_id"), _int_or_zero(t.get("caps")))
        for t in thermostats
    )
    return build_proto_records(
        rows,
        (None, HUB_ENTITY_NAME_MAX, None, None),
        THERMOSTATS_MAX_RECORDS,
        context="home_hub_catalog.thermostats",
    )


def thermostat_state_records(thermostats: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Live state records for Home Hub thermostats (`state|target_temp|current_temp`)."""
    rows = (
        (
            t.get("state"),
            _temp_tenths(t.get("target_temp")),
            _temp_tenths(t.get("current_temp")),
        )
        for t in thermostats
    )
    return build_proto_records(
        rows,
        (HUB_ENTITY_STATE_MAX, None, None),
        THERMOSTATS_MAX_RECORDS,
        context="home_hub_live.thermostats",
    )


def entry_meta_records(
    entries: Iterable[Mapping[str, Any]],
    max_records: int,
    *,
    context: str = "home_hub_catalog.entries",
) -> ProtoRecords:
    """Metadata records for Home Hub locks or garage doors (`entity_id|name|area_id`)."""
    rows = ((e.get("entity_id"), e.get("name"), e.get("area_id")) for e in entries)
    return build_proto_records(
        rows,
        (None, HUB_ENTITY_NAME_MAX, None),
        max_records,
        context=context,
    )


def entry_state_records(
    entries: Iterable[Mapping[str, Any]],
    max_records: int,
    *,
    context: str = "home_hub_live.entries",
) -> ProtoRecords:
    """Live state records for Home Hub locks or garage doors (`state`)."""
    rows = ((e.get("state"),) for e in entries)
    return build_proto_records(
        rows,
        (HUB_ENTITY_STATE_MAX,),
        max_records,
        context=context,
    )


def vacuum_meta_records(vacuums: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Metadata records for Home Hub robot vacuums (`entity_id|name|area_id|caps`)."""
    rows = (
        (v.get("entity_id"), v.get("name"), v.get("area_id"), _int_or_zero(v.get("caps")))
        for v in vacuums
    )
    return build_proto_records(
        rows,
        (None, HUB_ENTITY_NAME_MAX, None, None),
        VACUUMS_MAX_RECORDS,
        context="home_hub_catalog.vacuums",
    )


def vacuum_state_records(vacuums: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Live state records for Home Hub robot vacuums (`state`)."""
    rows = ((v.get("state"),) for v in vacuums)
    return build_proto_records(
        rows,
        (HUB_ENTITY_STATE_MAX,),
        VACUUMS_MAX_RECORDS,
        context="home_hub_live.vacuums",
    )


def area_climate_records(climates: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Records for active-Area climate entities (`entity_id|name|state|target_temp|current_temp|caps`)."""
    rows = (
        (
            c.get("entity_id"), c.get("name"), c.get("state"),
            _temp_tenths(c.get("target_temp")), _temp_tenths(c.get("current_temp")), _int_or_zero(c.get("caps")),
        )
        for c in climates
    )
    return build_proto_records(
        rows,
        (None, HUB_ENTITY_NAME_MAX, HUB_ENTITY_STATE_MAX, None, None, None),
        AREA_CLIMATES_MAX_RECORDS,
        context="area_telemetry.climates",
    )


def camera_records(cameras: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Records for configured cameras, in configured order (`entity_id|name|area_id|caps|unlock_entity`)."""
    rows = (
        (c.get("entity_id"), c.get("name"), c.get("area_id"), _int_or_zero(c.get("caps")), c.get("unlock_entity") or "")
        for c in cameras
    )
    return build_proto_records(
        rows,
        (None, CAMERA_NAME_MAX, None, None, None),
        CAMERAS_MAX_RECORDS,
        context="cameras_catalog.summary",
    )


def broadcast_phrase_records(phrases: Iterable[object]) -> ProtoRecords:
    """Pack ordered Quick Broadcast phrases for `home_hub_catalog.broadcast_phrases`."""
    rows: list[tuple[str]] = []
    seen: set[str] = set()
    for item in phrases:
        clean = str(item or "").strip()
        if clean and clean not in seen:
            seen.add(clean)
            rows.append((clean,))
    return build_proto_records(
        rows,
        (BROADCAST_PHRASE_MAX_LEN,),
        BROADCAST_PHRASES_MAX_RECORDS,
        context="home_hub_catalog.broadcast_phrases",
    )


def doorbell_reply_phrase_records(phrases: Iterable[object]) -> ProtoRecords:
    """Pack ordered Doorbell Quick Reply phrases for `cameras_catalog.doorbell_reply_phrases`."""
    rows: list[tuple[str]] = []
    seen: set[str] = set()
    for item in phrases:
        clean = str(item or "").strip()
        if clean and clean not in seen:
            seen.add(clean)
            rows.append((clean,))
    return build_proto_records(
        rows,
        (DOORBELL_REPLY_PHRASE_MAX_LEN,),
        DOORBELL_REPLY_PHRASES_MAX_RECORDS,
        context="cameras_catalog.doorbell_reply_phrases",
    )


def remote_meta_records(slots: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Metadata records for configured remote slots (`index|label|entity_id|kind|area_id`)."""
    rows: list[tuple[object, ...]] = []
    for s in slots:
        entity_id = str(s.get("entity_id") or "")
        kind = entity_id.split(".", 1)[0] if "." in entity_id else ""
        if kind not in REMOTE_KINDS:
            raise ValueError(f"A remote slot needs a remote or media_player entity, got {entity_id!r}")
        rows.append((int(s["index"]), s.get("label"), entity_id, kind, s.get("area_id")))
    return build_proto_records(
        rows,
        (None, REMOTE_LABEL_MAX, None, None, None),
        REMOTE_MAX_RECORDS,
        context="remote_catalog.slots",
    )


_REMOTE_OFF_STATES: Final[frozenset[str]] = frozenset(
    {"", "off", "standby", "unavailable", "unknown"}
)


def remote_slot_states_bits(slots: Iterable[Mapping[str, Any]]) -> str:
    """Compact `'0'`/`'1'` ASCII power bitstring aligned 1:1 with `remote_catalog.slots_meta`."""
    bits: list[str] = []
    for s in slots:
        if len(bits) >= REMOTE_MAX_RECORDS:
            break
        raw_st = str(s.get("state") or "").strip().lower()
        bits.append("0" if raw_st in _REMOTE_OFF_STATES else "1")
    return "".join(bits)


def forecast_records(days: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Daily forecast records: `day` (`MON..SUN`), `condition`, `high` and `low` as whole degrees."""
    rows = (
        (d.get("day"), d.get("condition"), _whole_number(d.get("high")), _whole_number(d.get("low")))
        for d in days
    )
    return build_proto_records(
        rows,
        (3, FORECAST_COND_MAX, None, None),
        FORECAST_MAX_RECORDS,
        context="weather_forecast.days",
    )


def normalize_temp_unit(unit: object) -> str:
    """Normalize a temperature unit token to `'C'`, `'F'`, or `''`."""
    raw = str(unit or "").strip().lstrip("°").strip().upper()
    if raw in ("C", "CELSIUS"):
        return "C"
    return "F" if raw in ("F", "FAHRENHEIT") else ""


def pack_weather_forecast_fields(
    condition: Any = "",
    temperature: Any = None,
    humidity: Any = None,
    wind_speed: Any = None,
    wind_bearing: Any = None,
    high: Any = None,
    low: Any = None,
    forecast_5d: ProtoRecords | None = None,
    sun_state: Any = "",
    sun_elevation: Any = None,
    sun_azimuth: Any = None,
    sun_next_rising: Any = "",
    sun_next_setting: Any = "",
    moon_phase: Any = "",
    temp_unit: Any = "",
) -> tuple[Any, ...]:
    """Return the 15 ordered body fields (`indices 3..17`) for Protocol v1 `weather_forecast`."""
    return (
        ha_value(condition),
        _finite_float_field(temperature),
        _finite_float_field(humidity),
        _finite_float_field(wind_speed),
        _finite_float_field(wind_bearing),
        _finite_float_field(high),
        _finite_float_field(low),
        forecast_5d if isinstance(forecast_5d, ProtoRecords) else ProtoRecords(),
        ha_value(sun_state),
        _finite_float_field(sun_elevation),
        _finite_float_field(sun_azimuth),
        ha_value(sun_next_rising),
        ha_value(sun_next_setting),
        ha_value(moon_phase),
        normalize_temp_unit(temp_unit),
    )


MEDIA_CAP_VOLUME_HALF_STEP: Final[int] = 2048


def format_proto_volume_field(
    volume: int | float | None, *, half_step: bool = False
) -> int | str:
    """Format a `0..100` volume value for Protocol v1 (`'61'` or `'61.0'`/`'61.5'` when `half_step`)."""
    if volume is None or isinstance(volume, bool):
        return ""
    try:
        fvol = float(volume)
    except (TypeError, ValueError, OverflowError):
        return ""
    if not math.isfinite(fvol):
        return ""
    clamped = max(0.0, min(float(_MAX_PERCENT), fvol))
    if half_step:
        half_units = max(0, min(_MAX_PERCENT * 2, math.floor(clamped * 2.0 + 0.5)))
        return f"{half_units // 2}.{5 if (half_units & 1) else 0}"
    return max(0, min(_MAX_PERCENT, math.floor(clamped + 0.5)))


def pack_active_media_fields(
    state: Any = "",
    title: Any = "",
    artist: Any = "",
    album: Any = "",
    duration: Any = None,
    position: Any = None,
    volume: int | float | None = None,
    media_type: Any = "",
    art_url: Any = "",
    active_speaker: Any = "",
    speaker_name: Any = "",
    last_speaker: Any = "",
    local_speaker: Any = "",
    is_local: bool = False,
    shuffle: bool = False,
    repeat: Any = "",
    muted: bool = False,
    favorite: bool = False,
    queue_count: int = 0,
    media_caps: int = 0,
    is_default_speaker: bool = False,
) -> tuple[Any, ...]:
    """Return the 21 ordered body fields (`indices 3..23`) for Protocol v1 `active_media`."""
    caps_int = max(0, int(media_caps or 0))
    return (
        ha_value(state), ha_value(title), ha_value(artist), ha_value(album),
        _finite_float_field(duration), _finite_float_field(position),
        format_proto_volume_field(volume, half_step=bool(caps_int & MEDIA_CAP_VOLUME_HALF_STEP)),
        ha_value(media_type), ha_value(art_url), ha_value(active_speaker), ha_value(speaker_name),
        ha_value(last_speaker), ha_value(local_speaker), bool(is_local), bool(shuffle),
        ha_value(repeat), bool(muted), bool(favorite), max(0, int(queue_count or 0)), caps_int,
        bool(is_default_speaker),
    )


def calendar_time_label(local_start: datetime, today: date, all_day: bool) -> str:
    """Return the agenda record's time: `'TODAY 14:30'`, `'TOM 09:00'`, `'FRI 18:00'`, `'NOV 08 14:30'`."""
    days_ahead = (local_start.date() - today).days
    time_str = "ALL DAY" if all_day else local_start.strftime("%H:%M")
    if days_ahead <= 0:
        return f"TODAY {time_str}"
    if days_ahead == 1:
        return f"TOM {time_str}"
    if days_ahead < _DAYS_PER_WEEK:
        return f"{_DAY_ABBR[local_start.weekday()]} {time_str}"
    month_day = f"{_MONTH_ABBR[local_start.month]} {local_start.day:02d}"
    return month_day if all_day else f"{month_day} {time_str}"


def calendar_agenda_records(events: Iterable[Mapping[str, Any]], today: date) -> ProtoRecords:
    """Return `calendar_agenda.summary` records for events already sorted by start."""
    out: list[tuple[str, str, str, str]] = []
    dropped = 0
    for ev in events:
        if len(out) >= CALENDAR_MAX_RECORDS:
            dropped += 1
            continue
        all_day = bool(ev.get("all_day"))
        out.append(
            (
                sanitize_proto_subfield(calendar_time_label(ev["start_dt"], today, all_day), CALENDAR_TIME_MAX),
                sanitize_proto_subfield(ev.get("summary"), CALENDAR_TITLE_MAX),
                sanitize_proto_subfield(ev.get("location"), CALENDAR_LOCATION_MAX),
                "1" if all_day else "0",
            )
        )
    if dropped > 0:
        record_proto_truncation("calendar_agenda.summary", dropped)
    return ProtoRecords.from_sanitized(out)


def calendar_sources_records(sources: Iterable[Mapping[str, Any]]) -> ProtoRecords:
    """Records for configured/discovered calendars (`entity_id|label|color_idx|can_create|can_delete`)."""
    rows: list[tuple[object, ...]] = []
    for idx, src in enumerate(sources):
        ent_id = str(src.get("entity_id") or "").strip()
        if not ent_id:
            continue
        default_lbl = ent_id.split(".", 1)[-1].replace("_", " ").title()
        label = str(src.get("label") or default_lbl).strip()
        color_idx = int(src.get("color_idx", idx % _COLOR_PALETTE_MOD)) % _COLOR_PALETTE_MOD
        can_create = "1" if bool(src.get("can_create", False)) else "0"
        can_delete = "1" if bool(src.get("can_delete", False)) else "0"
        rows.append((ent_id, label, str(color_idx), can_create, can_delete))
    return build_proto_records(
        rows,
        (None, CALENDAR_SOURCE_LABEL_MAX, 1, 1, 1),
        CALENDAR_SOURCES_MAX,
        context="calendar_agenda.sources",
    )


def calendar_locations_records(locations: Iterable[object]) -> ProtoRecords:
    """Single-subfield `0x1E`-joined location suggestions (`zone.*` friendly names + recent locations)."""
    rows: list[tuple[str]] = []
    seen: set[str] = set()
    dropped = 0
    for raw in locations:
        clean = sanitize_proto_subfield(raw, CALENDAR_LOCATION_ITEM_MAX)
        if clean and (key := clean.lower()) not in seen:
            seen.add(key)
            if len(rows) >= CALENDAR_LOCATIONS_MAX:
                dropped += 1
                continue
            rows.append((clean,))
    if dropped > 0:
        record_proto_truncation("calendar_agenda.locations", dropped)
    return ProtoRecords.from_sanitized(rows)


def _sanitize_window_field(val: object, max_len: int | None = None) -> str:
    """Sanitize a `latter_set_calendar_view` `0x1F`-delimited event field while preserving literal `|`."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "1" if val else "0"
    s = " ".join("".join(" " if _is_control_or_sep_char(ch) else ch for ch in str(val)).split())
    if max_len is not None and len(s.encode("utf-8")) > max_len:
        return utf8_safe_truncate(s, max_len).rstrip()
    return s


def pack_calendar_window_chunks(
    events: Sequence[Mapping[str, Any]],
    window_start: str,
    window_end: str,
    *,
    req_id: int = 0,
    push_seq: int = 0,
    chunk_size: int = CALENDAR_WINDOW_CHUNK_SIZE,
) -> list[dict[str, Any]]:
    """Pack up to 128 structured calendar events into `latter_set_calendar_view` action chunk dicts."""
    eff_chunk_size = max(1, min(_MAX_CAL_CHUNK_SIZE, int(chunk_size)))
    if len(events) > CALENDAR_WINDOW_MAX_EVENTS:
        record_proto_truncation(
            "calendar_window.events", len(events) - CALENDAR_WINDOW_MAX_EVENTS
        )
    encoded_records: list[str] = []
    for ev in events[:CALENDAR_WINDOW_MAX_EVENTS]:
        start_ymd = _sanitize_window_field(ev.get("start_ymd"), 10)
        end_ymd = _sanitize_window_field(ev.get("end_ymd") or start_ymd, 10)
        if not start_ymd:
            continue
        all_day = bool(ev.get("all_day"))
        start_min = -1 if all_day else max(-1, min(_MAX_MINUTE_IN_DAY, int(ev.get("start_min", 0))))
        end_min = -1 if all_day else max(-1, min(_MIDNIGHT_END_MINUTE, int(ev.get("end_min", -1))))
        cal_idx = max(0, min(_MAX_CAL_IDX, int(ev.get("cal_idx", 0))))
        uid = _sanitize_window_field(ev.get("uid"), CALENDAR_WINDOW_UID_MAX)
        rec_id = _sanitize_window_field(ev.get("recurrence_id"), CALENDAR_WINDOW_UID_MAX)
        title = _sanitize_window_field(ev.get("summary") or "Event", CALENDAR_WINDOW_TITLE_MAX) or "Event"
        loc = _sanitize_window_field(ev.get("location"), CALENDAR_WINDOW_LOCATION_MAX)
        desc = _sanitize_window_field(ev.get("description"), CALENDAR_WINDOW_DESC_MAX)
        encoded_records.append(
            FIELD_SEP.join(
                (
                    start_ymd, end_ymd, str(start_min), str(end_min), "1" if all_day else "0",
                    str(cal_idx), uid, rec_id, title, loc, desc,
                )
            )
        )

    chunk_count = max(1, math.ceil(len(encoded_records) / eff_chunk_size))
    clean_req = max(0, int(req_id))
    clean_push_seq = max(0, int(push_seq))
    clean_ws = _sanitize_window_field(window_start, 10)
    clean_we = _sanitize_window_field(window_end, 10)
    return [
        {
            "req_id": clean_req,
            "push_seq": clean_push_seq,
            "chunk_index": idx,
            "chunk_count": chunk_count,
            "window_start": clean_ws,
            "window_end": clean_we,
            "events": RECORD_SEP.join(encoded_records[idx * eff_chunk_size : (idx + 1) * eff_chunk_size]),
        }
        for idx in range(chunk_count)
    ]


def sanitize_proto_field(val: object) -> str:
    """Convert a field value to a delimiter-safe Protocol v1 string (`ProtoRecords` encoded as records)."""
    if val is None:
        return ""
    if isinstance(val, ProtoRecords):
        return encode_proto_records(val)
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, float) and not math.isfinite(val):
        return ""
    return _PROTO_FIELD_UNSAFE_RE.sub(" ", str(val))


class DomainPayloadPacker:
    """Content-hashed per-domain Protocol v1 payload packer (`'v1\\x1f<epoch>\\x1f<rev>\\x1f...'`)."""

    def __init__(self, epoch: int | None = None) -> None:
        """Initialize the packer with a 31-bit session epoch."""
        self.epoch: int = int(epoch) if epoch else (secrets.randbits(_EPOCH_BITS) or 1)
        self.rev: int = 1
        self._domain_hashes: dict[str, str] = {}
        self._domain_revs: dict[str, int] = dict.fromkeys(PROTOCOL_V1_DOMAINS, 1)

    def _bump_or_keep_rev(self, domain: str, digest: str) -> int:
        prev_digest = self._domain_hashes.get(domain)
        cur_rev = self._domain_revs.get(domain, 0)
        if prev_digest is None:
            cur_rev = max(1, cur_rev)
            self._domain_hashes[domain] = digest
            self._domain_revs[domain] = cur_rev
        elif prev_digest != digest:
            cur_rev = max(1, cur_rev) + 1
            self._domain_hashes[domain] = digest
            self._domain_revs[domain] = cur_rev
            self.rev = max(self.rev, cur_rev)
        return cur_rev

    def pack(self, domain: str, *fields: object) -> tuple[int, str]:
        """Pack domain fields with content-hashed per-domain revision and schema arity check."""
        expected_len = _DOMAIN_FIELD_COUNTS.get(domain)
        if expected_len is not None and len(fields) != expected_len:
            raise ValueError(
                f"Protocol v1 domain {domain!r} expects {expected_len} body fields, got {len(fields)}"
            )
        body = FIELD_SEP.join(sanitize_proto_field(f) for f in fields)
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev(domain, digest)
        return cur_rev, f"v1\x1f{self.epoch}\x1f{cur_rev}\x1f{body}"

    def pack_shortcuts(
        self,
        dock_records: ProtoRecords,
        pinned_records: ProtoRecords,
        pinned_page_titles: Iterable[Sequence[object]] = (),
        *,
        chunk_size: int = SHORTCUTS_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `shortcuts` frames sharing one content-hashed revision across all chunks."""
        eff_chunk_size = max(1, int(chunk_size))
        dock_blob = encode_proto_records(dock_records)
        pinned_full_blob = encode_proto_records(pinned_records)
        pinned_titles_blob = encode_proto_records(pinned_page_titles)
        digest = hashlib.sha256(
            f"{dock_blob}\x1f{pinned_full_blob}\x1f{pinned_titles_blob}".encode()
        ).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("shortcuts", digest)
        pinned_total = len(pinned_records)
        chunk_count = max(1, math.ceil(pinned_total / eff_chunk_size))
        frames = [
            f"v1\x1f{self.epoch}\x1f{cur_rev}\x1f"
            + FIELD_SEP.join(
                (
                    str(chunk_idx),
                    str(chunk_count),
                    dock_blob if chunk_idx == 0 else "",
                    str(pinned_total),
                    encode_proto_records(pinned_records[chunk_idx * eff_chunk_size : (chunk_idx + 1) * eff_chunk_size]),
                    pinned_titles_blob if chunk_idx == 0 else "",
                )
            )
            for chunk_idx in range(chunk_count)
        ]
        return cur_rev, tuple(frames)

    def pack_home_hub_catalog(
        self,
        alarms_meta: ProtoRecords,
        thermostats_meta: ProtoRecords,
        locks_meta: ProtoRecords,
        garages_meta: ProtoRecords,
        vacuums_meta: ProtoRecords,
        broadcast_phrases: ProtoRecords | None = None,
        *,
        chunk_size: int = HOME_HUB_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `home_hub_catalog` frames sharing one content-hashed revision."""
        eff_chunk = max(1, int(chunk_size))
        lists = (alarms_meta, thermostats_meta, locks_meta, garages_meta, vacuums_meta)
        phrases_blob = encode_proto_records(broadcast_phrases or ProtoRecords())
        full_blobs = [encode_proto_records(lst) for lst in lists]
        digest = hashlib.sha256(
            FIELD_SEP.join((*full_blobs, phrases_blob)).encode("utf-8")
        ).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("home_hub_catalog", digest)

        # Distribute records sequentially across chunks of <= eff_chunk combined entities
        chunk_buckets: list[list[list[Sequence[Any]]]] = []
        cur_bucket: list[list[Sequence[Any]]] = [[], [], [], [], []]
        cur_used = 0
        for list_idx, rec_list in enumerate(lists):
            for rec in rec_list:
                if cur_used >= eff_chunk:
                    chunk_buckets.append(cur_bucket)
                    cur_bucket = [[], [], [], [], []]
                    cur_used = 0
                cur_bucket[list_idx].append(rec)
                cur_used += 1
        if cur_used > 0 or not chunk_buckets:
            chunk_buckets.append(cur_bucket)

        chunk_count = len(chunk_buckets)
        frames = [
            f"v1\x1f{self.epoch}\x1f{cur_rev}\x1f"
            + FIELD_SEP.join(
                (
                    str(cidx),
                    str(chunk_count),
                    *(encode_proto_records(ProtoRecords.from_sanitized(b)) for b in bucket),
                    phrases_blob if cidx == 0 else "",
                )
            )
            for cidx, bucket in enumerate(chunk_buckets)
        ]
        return cur_rev, tuple(frames)

    def pack_cameras_catalog(
        self,
        camera_snapshot_url: str,
        camera_stream_url: str,
        cameras_summary: ProtoRecords,
        doorbell_reply_phrases: ProtoRecords | None = None,
        screensaver_cameras: str = "",
        *,
        chunk_size: int = CAMERAS_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `cameras_catalog` frames sharing one content-hashed revision."""
        eff_chunk = max(1, int(chunk_size))
        snap_s = sanitize_proto_field(camera_snapshot_url)
        stream_s = sanitize_proto_field(camera_stream_url)
        cams_full = encode_proto_records(cameras_summary)
        replies_blob = encode_proto_records(doorbell_reply_phrases or ProtoRecords())
        ss_s = sanitize_proto_field(screensaver_cameras)
        digest = hashlib.sha256(
            FIELD_SEP.join((snap_s, stream_s, cams_full, replies_blob, ss_s)).encode("utf-8")
        ).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("cameras_catalog", digest)

        chunk_count = max(1, math.ceil(len(cameras_summary) / eff_chunk))
        frames = [
            f"v1\x1f{self.epoch}\x1f{cur_rev}\x1f"
            + FIELD_SEP.join(
                (
                    str(cidx),
                    str(chunk_count),
                    snap_s if cidx == 0 else "",
                    stream_s if cidx == 0 else "",
                    encode_proto_records(cameras_summary[cidx * eff_chunk : (cidx + 1) * eff_chunk]),
                    replies_blob if cidx == 0 else "",
                    ss_s if cidx == 0 else "",
                )
            )
            for cidx in range(chunk_count)
        ]
        return cur_rev, tuple(frames)

    def pack_remote_catalog(
        self,
        slots_meta: ProtoRecords,
        *,
        chunk_size: int = REMOTE_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `remote_catalog` frames sharing one content-hashed revision."""
        eff_chunk = max(1, int(chunk_size))
        slots_full = encode_proto_records(slots_meta)
        digest = hashlib.sha256(slots_full.encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("remote_catalog", digest)

        total_count = len(slots_meta)
        chunk_count = max(1, math.ceil(total_count / eff_chunk))
        frames = [
            f"v1\x1f{self.epoch}\x1f{cur_rev}\x1f"
            + FIELD_SEP.join(
                (
                    str(cidx),
                    str(chunk_count),
                    str(total_count),
                    encode_proto_records(slots_meta[cidx * eff_chunk : (cidx + 1) * eff_chunk]),
                )
            )
            for cidx in range(chunk_count)
        ]
        return cur_rev, tuple(frames)

    def pack_device_prefs_patch(
        self,
        prefs_seq: int,
        acked_boot_id: int,
        acked_client_seq: int,
        changes: Mapping[str, object],
    ) -> tuple[int, str]:
        """Pack an incremental `device_prefs_patch` frame sharing `device_prefs`'s monotonic `rev`."""
        pairs = [
            f"{str(k).strip()}={sanitize_proto_field(v)}"
            for k, v in sorted(changes.items())
            if str(k).strip()
        ]
        changes_blob = RECORD_SEP.join(pairs)
        body = FIELD_SEP.join(
            (
                str(max(0, int(prefs_seq))),
                str(max(0, int(acked_boot_id))),
                str(max(0, int(acked_client_seq))),
                changes_blob,
            )
        )
        cur_rev = max(1, self._domain_revs.get("device_prefs", 1)) + 1
        self._domain_revs["device_prefs"] = cur_rev
        self._domain_revs["device_prefs_patch"] = cur_rev
        # Sentinel digest guarantees the next full `device_prefs` snapshot advances `rev` past this patch.
        self._domain_hashes["device_prefs"] = "__patch__"
        self.rev = max(self.rev, cur_rev)
        return cur_rev, f"v1\x1f{self.epoch}\x1f{cur_rev}\x1f{body}"

    def force_republish_all_domains(self) -> None:
        """Bump per-domain revisions across all Protocol v1 domains so a reconnected device receives a full snapshot."""
        for dom in PROTOCOL_V1_DOMAINS:
            self._domain_revs[dom] = max(1, self._domain_revs.get(dom, 1)) + 1
            self.rev = max(self.rev, self._domain_revs[dom])
        self._domain_hashes.clear()

    def bump_domain_rev(self, domain: str) -> None:
        """Force a revision bump for one domain so re-sent ACK/republish frames advance `rev`."""
        self._domain_revs[domain] = max(1, self._domain_revs.get(domain, 1)) + 1
        self.rev = max(self.rev, self._domain_revs[domain])
        self._domain_hashes.pop(domain, None)


def _safe_launcher_csv(raw: object, normalizer: Any, fallback: str) -> str:
    try:
        return str(normalizer(raw))
    except ValueError:
        return fallback


def _apply_pref_trait_clamps(
    name: str,
    val: bool | int | str,
    *,
    home_enabled: bool,
    supports_hw_jpeg: bool,
) -> bool | int | str:
    if name == "start_screen" and not home_enabled and val == "Home":
        return "Time App"
    if name == "camera_doorbell_popup" and not supports_hw_jpeg:
        return "Snapshot"
    return val


def _resolve_pref_body_field(
    name: str,
    cfg: Mapping[str, Any],
    *,
    overrides: Mapping[str, bool | int | str],
    home_enabled: bool,
    supports_hw_jpeg: bool,
) -> bool | int | str:
    if name in overrides:
        return overrides[name]
    if name == "tools_items":
        return _safe_launcher_csv(cfg.get("tools_items", DEFAULT_TOOLS_ITEMS), normalize_tools_items, DEFAULT_TOOLS_ITEMS)
    if name == "games_items":
        return _safe_launcher_csv(cfg.get("games_items", DEFAULT_GAMES_ITEMS), normalize_games_items, DEFAULT_GAMES_ITEMS)
    val = resolve_device_pref_value(cfg, name)
    return _apply_pref_trait_clamps(
        name, val, home_enabled=home_enabled, supports_hw_jpeg=supports_hw_jpeg
    )


def pack_device_prefs_fields(
    prefs_seq: int,
    cfg: Mapping[str, Any],
    *,
    native_ble_tracking: bool,
    custom_color_hex: str,
    supports_hw_jpeg: bool = True,
    do_not_disturb: bool | None = None,
    acked_boot_id: int = 0,
    acked_client_seq: int = 0,
) -> tuple[Any, ...]:
    """Return the ordered body fields (`indices 3..96`) for Protocol v1 `device_prefs`."""
    home_enabled = bool(resolve_device_pref_value(cfg, "home_screen_enabled"))
    clean_hex = str(custom_color_hex or "").strip().upper()
    if clean_hex and not HEX_RGB_RE.fullmatch(clean_hex):
        clean_hex = ""
    overrides: dict[str, bool | int | str] = {
        "prefs_seq": max(0, int(prefs_seq)),
        "ble_beacon_enabled": bool(native_ble_tracking),
        "theme_color_hex": clean_hex,
        "acked_boot_id": str(max(0, int(acked_boot_id))),
        "acked_client_seq": str(max(0, int(acked_client_seq))),
    }
    if do_not_disturb is not None:
        overrides["do_not_disturb"] = bool(do_not_disturb)
    return tuple(
        _resolve_pref_body_field(
            name,
            cfg,
            overrides=overrides,
            home_enabled=home_enabled,
            supports_hw_jpeg=supports_hw_jpeg,
        )
        for name in _DEVICE_PREFS_BODY_NAMES
    )


_DEVICE_PREFS_META_FIELDS: Final[frozenset[str]] = frozenset(
    {"prefs_seq", "acked_boot_id", "acked_client_seq"}
)


def build_device_prefs_map(
    cfg: Mapping[str, Any],
    *,
    native_ble_tracking: bool,
    custom_color_hex: str,
    supports_hw_jpeg: bool = True,
    do_not_disturb: bool | None = None,
) -> dict[str, str]:
    """Return `{pref_key: sanitized_wire_value}` for all patchable `device_prefs` fields."""
    fields = pack_device_prefs_fields(
        0,
        cfg,
        native_ble_tracking=native_ble_tracking,
        custom_color_hex=custom_color_hex,
        supports_hw_jpeg=supports_hw_jpeg,
        do_not_disturb=do_not_disturb,
    )
    return {
        name: sanitize_proto_field(val)
        for name, val in zip(_DEVICE_PREFS_BODY_NAMES, fields, strict=True)
        if name not in _DEVICE_PREFS_META_FIELDS
    }


def _parse_strict_switch_token(val: str) -> bool | None:
    low = val.lower()
    if low in _SWITCH_TRUE_TOKENS:
        return True
    return False if low in _SWITCH_FALSE_TOKENS else None


def _parse_dirty_special_key(key: str, val: str, out: dict[str, Any]) -> bool:
    if key == "ble_beacon_enabled":
        sw_val = _parse_strict_switch_token(val)
        if sw_val is not None:
            out["native_ble_tracking"] = sw_val
        return True
    if key == "theme_color_hex":
        if HEX_RGB_RE.fullmatch(val):
            out["device_custom_color"] = val.upper()
        return True
    if key in ("tools_items", "games_items"):
        norm = normalize_tools_items if key == "tools_items" else normalize_games_items
        try:
            out[key] = norm(val)
        except ValueError:
            pass
        return True
    return False


def _parse_dirty_text_spec_value(key: str, val: str) -> str | None:
    if key == "world_clocks":
        return normalize_world_clocks_spec(val, strict=False)
    if key == "local_clock_label":
        return sanitize_clock_label(val)
    if key == "alarms_summary":
        try:
            return normalize_alarms_summary(val, strict=True)
        except ValueError:
            return None
    return None


def _parse_dirty_number_spec_value(spec: DevicePrefSpec, val: str) -> int | None:
    try:
        fval = float(val)
        if not math.isfinite(fval):
            return None
        ival = int(fval)
    except (TypeError, ValueError, OverflowError):
        return None
    if spec.key == "calendar_lookahead_days":
        return snap_calendar_lookahead_days(ival)
    if spec.key == "screensaver_brightness":
        return normalize_screensaver_brightness(ival)
    if spec.min_val is not None:
        ival = max(spec.min_val, ival)
    if spec.max_val is not None:
        ival = min(spec.max_val, ival)
    return ival


def _parse_dirty_spec_value(spec: DevicePrefSpec, val: str) -> bool | int | str | None:
    if spec.domain == "switch":
        return _parse_strict_switch_token(val)
    if spec.domain == "select":
        return val if val in spec.options else None
    if spec.domain == "text":
        return _parse_dirty_text_spec_value(spec.key, val)
    return _parse_dirty_number_spec_value(spec, val)


def parse_dirty_prefs_records(raw: str | None) -> dict[str, Any]:
    """Parse `0x1E`-delimited `key=val` preference records from `device_hello` or `set_device_prefs`."""
    out: dict[str, Any] = {}
    text = str(raw or "")
    if not text:
        return out
    for rec in text.split(RECORD_SEP):
        if "=" not in rec:
            continue
        raw_key, raw_val = rec.split("=", 1)
        key, val = raw_key.strip(), raw_val.strip()
        if _parse_dirty_special_key(key, val, out):
            continue
        spec = DEVICE_PREF_SPEC_MAP.get(key)
        if spec is not None and (parsed := _parse_dirty_spec_value(spec, val)) is not None:
            out[key] = parsed
    return out


# ---------------------------------------------------------------------------
# Time Zone & World Clock Wire Builders (`device_runtime_config`)
# ---------------------------------------------------------------------------


def _format_utc_offset_abbr(offset_min: int) -> str:
    if offset_min == 0:
        return "UTC"
    sign = "+" if offset_min >= 0 else "-"
    hh, mm = divmod(abs(offset_min), _MINUTES_PER_HOUR)
    return f"UTC{sign}{hh}" if mm == 0 else f"UTC{sign}{hh}:{mm:02d}"


def format_tz_record(
    iana: str, now_utc: datetime | None = None, custom_label: str | None = None
) -> str:
    """Format `<iana>|<label>|<abbr>|<utc_offset_min>|<is_dst>` for `device_runtime_config`."""
    clean_iana = sanitize_proto_field(iana).strip()
    if not clean_iana:
        return ""
    safe_iana = escape_proto_subfield(clean_iana)
    if clean_iana in UTC_ZONE_ALIASES:
        return f"{safe_iana}|UTC|UTC|0|0"

    now = (now_utc or datetime.now(UTC)).astimezone(UTC)
    cat_entry = WORLD_CLOCK_CATALOG_MAP.get(clean_iana)
    override_lbl = sanitize_clock_label(custom_label) if custom_label else ""
    if override_lbl:
        city = override_lbl
    else:
        raw_city = (
            str(cat_entry["city"])
            if cat_entry is not None and "city" in cat_entry
            else clean_iana.rsplit("/", 1)[-1].replace("_", " ")
        )
        city = sanitize_clock_label(raw_city) or safe_iana
    safe_city = escape_proto_subfield(city)

    tz = get_cached_zoneinfo(clean_iana)
    if tz is None:
        return ""
    local_dt = now.astimezone(tz)
    off_td = local_dt.utcoffset() or timedelta(0)
    dst_td = local_dt.dst() or timedelta(0)
    off_min = round(off_td.total_seconds() / _MINUTES_PER_HOUR)
    is_dst = dst_td.total_seconds() != 0
    raw_abbr = _PROTO_FIELD_UNSAFE_RE.sub("", local_dt.tzname() or "").replace("|", "").replace(";", "").strip()
    if (not raw_abbr or raw_abbr[0] in "+-") and cat_entry is not None:
        raw_abbr = str(cat_entry["dst_abbr" if is_dst else "std_abbr"])
    abbr = escape_proto_subfield(raw_abbr or _format_utc_offset_abbr(off_min))
    return f"{safe_iana}|{safe_city}|{abbr}|{off_min}|{'1' if is_dst else '0'}"


def build_time_zone_payloads(
    hass_time_zone: str | None, world_clocks_spec: str | None, now_utc: datetime | None = None
) -> tuple[str, str]:
    """Build `(local_tz_info, world_clocks_summary)` for Protocol v1 `device_runtime_config`."""
    now = (now_utc or datetime.now(UTC)).astimezone(UTC)
    local_tz_info = format_tz_record(str(hass_time_zone or "").strip(), now)
    world_records = [
        rec
        for lbl, zone_id in parse_world_clocks_spec(world_clocks_spec, strict=False)
        if (rec := format_tz_record(zone_id, now, custom_label=lbl))
    ]
    return local_tz_info, ";".join(world_records)
