"""Pure-stdlib Protocol v1 compact JSON payload packer and domain record builders."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
import contextlib
from contextvars import ContextVar
from datetime import UTC, date, datetime, timedelta
import hashlib
import json
import logging
import math
import re
import secrets
from typing import Any, Final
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

SHORTCUTS_CHUNK_SIZE: Final = PROTOCOL_LIMITS["shortcuts_chunk_size"]
SHORTCUTS_MAX_CHUNKS: Final = PROTOCOL_LIMITS["shortcuts_max_chunks"]
HOME_HUB_CHUNK_SIZE: Final = PROTOCOL_LIMITS["home_hub_chunk_size"]
HOME_HUB_MAX_CHUNKS: Final = PROTOCOL_LIMITS["home_hub_max_chunks"]
CAMERAS_CHUNK_SIZE: Final = PROTOCOL_LIMITS["cameras_chunk_size"]
CAMERAS_MAX_CHUNKS: Final = PROTOCOL_LIMITS["cameras_max_chunks"]
REMOTE_CHUNK_SIZE: Final = PROTOCOL_LIMITS["remote_chunk_size"]
REMOTE_MAX_CHUNKS: Final = PROTOCOL_LIMITS["remote_max_chunks"]
ICON_PACK_CHUNK_SIZE: Final = PROTOCOL_LIMITS["icon_pack_chunk_size"]
ALARMS_PANELS_MAX: Final = PROTOCOL_LIMITS["alarms_panels_max"]
ALERT_QUEUE_MAX: Final = PROTOCOL_LIMITS["alert_queue_max"]

_CTRL_MAX_ORD: Final = 0x1F
_DEL_ORD: Final = 0x7F
_DAYS_PER_WEEK: Final = 7
_MINUTES_PER_HOUR: Final = 60
CALENDAR_WINDOW_MAX_CHUNKS: Final = PROTOCOL_LIMITS["calendar_window_max_chunks"]
_YMD_DATE_MAX_BYTES: Final = 10
_MAX_CAL_IDX: Final = PROTOCOL_LIMITS["calendar_sources_max_records"] - 1
_MAX_MINUTE_IN_DAY: Final = 1439
_MIDNIGHT_END_MINUTE: Final = 1440
_MAX_PERCENT: Final = 100
_COLOR_PALETTE_MOD: Final = 6
_EPOCH_BITS: Final = 31

_PROTO_CTRL_RE: Final = re.compile(r"[\x00-\x1f\x7f\u2028\u2029]")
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
_DOMAIN_FIELD_NAMES: Final[dict[str, tuple[str, ...]]] = {
    dom: tuple(str(f["name"]) for f in spec.get("fields", ()))
    for dom, spec in PROTOCOL_V1_DATA.get("domains", {}).items()
    if isinstance(spec, Mapping)
}
_DOMAIN_FIELD_COUNTS: Final[dict[str, int]] = {
    dom: len(names) for dom, names in _DOMAIN_FIELD_NAMES.items()
}
_DOMAIN_MAX_PAYLOAD_BYTES: Final[dict[str, int]] = {
    dom: int(spec["max_payload_bytes"])
    for dom, spec in PROTOCOL_V1_DATA.get("domains", {}).items()
    if isinstance(spec, Mapping) and "max_payload_bytes" in spec
}

_LOGGER = logging.getLogger(__name__)


class ProtoTruncationTracker:
    """Site-scoped counter for clipped Protocol v1 records (zero process-global state)."""

    __slots__ = ("_counts",)

    def __init__(self) -> None:
        """Initialize an empty Protocol v1 truncation tracker."""
        self._counts: dict[str, int] = {}

    def record(self, context: str, dropped_count: int = 1) -> None:
        """Record clipped Protocol v1 records and emit a deduplicated first-occurrence warning."""
        dropped = max(1, int(dropped_count))
        key = str(context or "proto_records").strip() or "proto_records"
        prev = self._counts.get(key, 0)
        self._counts[key] = prev + dropped
        if prev == 0:
            _LOGGER.warning(
                "Protocol v1 cap clipped %d record(s) in %s (further clips counted in Diagnostics)",
                dropped,
                key,
            )

    def stats(self) -> dict[str, int]:
        """Return non-zero Protocol v1 record truncation counts keyed by domain/field context."""
        return {k: v for k, v in sorted(self._counts.items()) if v > 0}

    def reset(self) -> None:
        """Clear accumulated Protocol v1 truncation counters."""
        self._counts.clear()


_ACTIVE_TRUNCATION_TRACKER: ContextVar[ProtoTruncationTracker | None] = ContextVar(
    "latter_proto_truncation_tracker", default=None
)

_ASCII_CTRL_TRANS: Final[dict[int, str]] = {
    **{c: " " for c in range(_CTRL_MAX_ORD + 1)},
    _DEL_ORD: " ",
}


@contextlib.contextmanager
def bind_proto_truncation_tracker(
    tracker: ProtoTruncationTracker,
) -> Iterator[ProtoTruncationTracker]:
    """Bind `tracker` as the active Protocol v1 truncation sink for the current context."""
    token = _ACTIVE_TRUNCATION_TRACKER.set(tracker)
    try:
        yield tracker
    finally:
        _ACTIVE_TRUNCATION_TRACKER.reset(token)


def _current_truncation_tracker() -> ProtoTruncationTracker:
    tracker = _ACTIVE_TRUNCATION_TRACKER.get()
    if tracker is None:
        tracker = ProtoTruncationTracker()
        _ACTIVE_TRUNCATION_TRACKER.set(tracker)
    return tracker


def record_proto_truncation(
    context: str,
    dropped_count: int = 1,
    *,
    tracker: ProtoTruncationTracker | None = None,
) -> None:
    """Record clipped Protocol v1 records onto `tracker` (or the context-bound tracker)."""
    target = tracker if tracker is not None else _current_truncation_tracker()
    target.record(context, dropped_count)


def get_proto_truncation_stats(
    *, tracker: ProtoTruncationTracker | None = None
) -> dict[str, int]:
    """Return non-zero Protocol v1 record truncation counts from `tracker` (or current context)."""
    target = tracker if tracker is not None else _ACTIVE_TRUNCATION_TRACKER.get()
    return target.stats() if target is not None else {}


def reset_proto_truncation_stats(
    *, tracker: ProtoTruncationTracker | None = None
) -> None:
    """Clear accumulated Protocol v1 truncation counters on `tracker` (or current context)."""
    if tracker is not None:
        tracker.reset()
        return
    existing = _ACTIVE_TRUNCATION_TRACKER.get()
    if existing is not None:
        existing.reset()
    else:
        _ACTIVE_TRUNCATION_TRACKER.set(ProtoTruncationTracker())


def encode_proto_json(obj: Any) -> str:
    """Serialize `obj` to compact UTF-8 RFC 8259 JSON with zero extraneous whitespace."""
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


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


def _is_control_or_sep_char(ch: str) -> bool:
    code = ord(ch)
    return code <= _CTRL_MAX_ORD or code == _DEL_ORD or unicodedata.category(ch) in ("Cc", "Zl", "Zp")


def clean_proto_text(val: object, max_bytes: int | None = None) -> str:
    """Strip control/line-separator characters, collapse whitespace, and UTF-8-bound a JSON text value."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, float) and not math.isfinite(val):
        return ""
    text = str(val)
    if text.isascii():
        s = " ".join(text.translate(_ASCII_CTRL_TRANS).split())
    else:
        s = " ".join("".join(" " if _is_control_or_sep_char(ch) else ch for ch in text).split())
    if max_bytes is not None and len(s.encode("utf-8")) > max_bytes:
        s = utf8_safe_truncate(s, max_bytes).rstrip()
    return s


def _clean_json_scalar(val: object) -> Any:
    """Sanitize a scalar or nested JSON value for Protocol v1 frames (preserving native JSON types)."""
    if val is None or isinstance(val, bool):
        return val
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return val if math.isfinite(val) else None
    if isinstance(val, str):
        return _PROTO_CTRL_RE.sub(" ", val)
    if isinstance(val, Mapping):
        return {str(k): _clean_json_scalar(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_clean_json_scalar(item) for item in val]
    return _PROTO_CTRL_RE.sub(" ", str(val))


def _whole_number_opt(val: object) -> int | None:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return None
    try:
        fval = float(val)
        return round(fval) if math.isfinite(fval) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _finite_float_opt(val: object) -> float | None:
    if val is None or isinstance(val, bool) or val == "" or not isinstance(val, (int, float, str)):
        return None
    try:
        fval = float(val)
    except (TypeError, ValueError, OverflowError):
        return None
    return fval if math.isfinite(fval) else None


def _temp_tenths_opt(val: object) -> int | float | None:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return None
    try:
        fval = float(val)
        if not math.isfinite(fval):
            return None
        val_f = round(fval, 1)
        return int(val_f) if val_f.is_integer() else val_f
    except (TypeError, ValueError, OverflowError):
        return None


def _int_or_zero(val: object) -> int:
    if isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return 0
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def alarm_meta_records(alarms: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Metadata records for Home Hub security alarm panels."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for a in alarms:
        if len(out) >= ALARMS_PANELS_MAX:
            dropped += 1
            continue
        out.append(
            {
                "id": clean_proto_text(a.get("entity_id")),
                "n": clean_proto_text(a.get("name"), HUB_ENTITY_NAME_MAX),
                "a": clean_proto_text(a.get("area_id")),
                "c": _int_or_zero(a.get("alarm_caps", a.get("caps"))),
            }
        )
    if dropped > 0:
        record_proto_truncation("home_hub_catalog.alarms", dropped)
    return out


def alarm_state_records(alarms: Iterable[Mapping[str, Any]]) -> list[str]:
    """Live state records for Home Hub security alarm panels."""
    out: list[str] = []
    dropped = 0
    for a in alarms:
        if len(out) >= ALARMS_PANELS_MAX:
            dropped += 1
            continue
        out.append(clean_proto_text(a.get("state"), HUB_ENTITY_STATE_MAX))
    if dropped > 0:
        record_proto_truncation("home_hub_live.alarms", dropped)
    return out


def thermostat_meta_records(thermostats: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Metadata records for Home Hub thermostats."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for t in thermostats:
        if len(out) >= THERMOSTATS_MAX_RECORDS:
            dropped += 1
            continue
        out.append(
            {
                "id": clean_proto_text(t.get("entity_id")),
                "n": clean_proto_text(t.get("name"), HUB_ENTITY_NAME_MAX),
                "a": clean_proto_text(t.get("area_id")),
                "c": _int_or_zero(t.get("caps")),
            }
        )
    if dropped > 0:
        record_proto_truncation("home_hub_catalog.thermostats", dropped)
    return out


def thermostat_state_records(thermostats: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Live state records for Home Hub thermostats (`{s, t, c}`)."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for t in thermostats:
        if len(out) >= THERMOSTATS_MAX_RECORDS:
            dropped += 1
            continue
        rec: dict[str, Any] = {"s": clean_proto_text(t.get("state"), HUB_ENTITY_STATE_MAX)}
        if (tgt := _temp_tenths_opt(t.get("target_temp"))) is not None:
            rec["t"] = tgt
        if (cur := _temp_tenths_opt(t.get("current_temp"))) is not None:
            rec["c"] = cur
        out.append(rec)
    if dropped > 0:
        record_proto_truncation("home_hub_live.thermostats", dropped)
    return out


def entry_meta_records(
    entries: Iterable[Mapping[str, Any]],
    max_records: int,
    *,
    context: str = "home_hub_catalog.entries",
) -> list[dict[str, Any]]:
    """Metadata records for Home Hub locks or garage doors."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for e in entries:
        if len(out) >= max_records:
            dropped += 1
            continue
        out.append(
            {
                "id": clean_proto_text(e.get("entity_id")),
                "n": clean_proto_text(e.get("name"), HUB_ENTITY_NAME_MAX),
                "a": clean_proto_text(e.get("area_id")),
            }
        )
    if dropped > 0:
        record_proto_truncation(context, dropped)
    return out


def entry_state_records(
    entries: Iterable[Mapping[str, Any]],
    max_records: int,
    *,
    context: str = "home_hub_live.entries",
) -> list[str]:
    """Live state records for Home Hub locks or garage doors."""
    out: list[str] = []
    dropped = 0
    for e in entries:
        if len(out) >= max_records:
            dropped += 1
            continue
        out.append(clean_proto_text(e.get("state"), HUB_ENTITY_STATE_MAX))
    if dropped > 0:
        record_proto_truncation(context, dropped)
    return out


def vacuum_meta_records(vacuums: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Metadata records for Home Hub robot vacuums."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for v in vacuums:
        if len(out) >= VACUUMS_MAX_RECORDS:
            dropped += 1
            continue
        out.append(
            {
                "id": clean_proto_text(v.get("entity_id")),
                "n": clean_proto_text(v.get("name"), HUB_ENTITY_NAME_MAX),
                "a": clean_proto_text(v.get("area_id")),
                "c": _int_or_zero(v.get("caps")),
            }
        )
    if dropped > 0:
        record_proto_truncation("home_hub_catalog.vacuums", dropped)
    return out


def vacuum_state_records(vacuums: Iterable[Mapping[str, Any]]) -> list[str]:
    """Live state records for Home Hub robot vacuums."""
    out: list[str] = []
    dropped = 0
    for v in vacuums:
        if len(out) >= VACUUMS_MAX_RECORDS:
            dropped += 1
            continue
        out.append(clean_proto_text(v.get("state"), HUB_ENTITY_STATE_MAX))
    if dropped > 0:
        record_proto_truncation("home_hub_live.vacuums", dropped)
    return out


def area_climate_records(climates: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Records for active-Area climate entities (`{id, n, s, t, c, caps}`)."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for c in climates:
        if len(out) >= AREA_CLIMATES_MAX_RECORDS:
            dropped += 1
            continue
        rec: dict[str, Any] = {
            "id": clean_proto_text(c.get("entity_id")),
            "n": clean_proto_text(c.get("name"), HUB_ENTITY_NAME_MAX),
            "s": clean_proto_text(c.get("state"), HUB_ENTITY_STATE_MAX),
            "caps": _int_or_zero(c.get("caps")),
        }
        if (tgt := _temp_tenths_opt(c.get("target_temp"))) is not None:
            rec["t"] = tgt
        if (cur := _temp_tenths_opt(c.get("current_temp"))) is not None:
            rec["c"] = cur
        out.append(rec)
    if dropped > 0:
        record_proto_truncation("area_telemetry.climates", dropped)
    return out


def camera_records(cameras: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Records for configured cameras in configured order (`{id, n, a, c, u}`)."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for c in cameras:
        if len(out) >= CAMERAS_MAX_RECORDS:
            dropped += 1
            continue
        rec: dict[str, Any] = {
            "id": clean_proto_text(c.get("entity_id")),
            "n": clean_proto_text(c.get("name"), CAMERA_NAME_MAX),
            "a": clean_proto_text(c.get("area_id")),
            "c": _int_or_zero(c.get("caps")),
        }
        if unlock := clean_proto_text(c.get("unlock_entity")):
            rec["u"] = unlock
        out.append(rec)
    if dropped > 0:
        record_proto_truncation("cameras_catalog.summary", dropped)
    return out


def broadcast_phrase_records(phrases: Iterable[object]) -> list[str]:
    """Pack ordered Quick Broadcast phrases for `home_hub_catalog.broadcast_phrases`."""
    out: list[str] = []
    seen: set[str] = set()
    dropped = 0
    for item in phrases:
        clean = clean_proto_text(item, BROADCAST_PHRASE_MAX_LEN)
        if clean and clean not in seen:
            seen.add(clean)
            if len(out) >= BROADCAST_PHRASES_MAX_RECORDS:
                dropped += 1
                continue
            out.append(clean)
    if dropped > 0:
        record_proto_truncation("home_hub_catalog.broadcast_phrases", dropped)
    return out


def doorbell_reply_phrase_records(phrases: Iterable[object]) -> list[str]:
    """Pack ordered Doorbell Quick Reply phrases for `cameras_catalog.doorbell_reply_phrases`."""
    out: list[str] = []
    seen: set[str] = set()
    dropped = 0
    for item in phrases:
        clean = clean_proto_text(item, DOORBELL_REPLY_PHRASE_MAX_LEN)
        if clean and clean not in seen:
            seen.add(clean)
            if len(out) >= DOORBELL_REPLY_PHRASES_MAX_RECORDS:
                dropped += 1
                continue
            out.append(clean)
    if dropped > 0:
        record_proto_truncation("cameras_catalog.doorbell_reply_phrases", dropped)
    return out


def remote_meta_records(slots: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Metadata records for configured remote slots (`{i, n, id, k, a}`)."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for s in slots:
        entity_id = clean_proto_text(s.get("entity_id"))
        kind = entity_id.split(".", 1)[0] if "." in entity_id else ""
        if kind not in REMOTE_KINDS:
            raise ValueError(f"A remote slot needs a remote or media_player entity, got {entity_id!r}")
        if len(out) >= REMOTE_MAX_RECORDS:
            dropped += 1
            continue
        out.append(
            {
                "i": int(s["index"]),
                "n": clean_proto_text(s.get("label"), REMOTE_LABEL_MAX),
                "id": entity_id,
                "k": kind,
                "a": clean_proto_text(s.get("area_id")),
            }
        )
    if dropped > 0:
        record_proto_truncation("remote_catalog.slots", dropped)
    return out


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


def forecast_records(days: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Daily forecast records (`{d, c, h, l}`) with whole-degree highs/lows."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for d in days:
        if len(out) >= FORECAST_MAX_RECORDS:
            dropped += 1
            continue
        rec: dict[str, Any] = {
            "d": clean_proto_text(d.get("day"), 3),
            "c": clean_proto_text(d.get("condition"), FORECAST_COND_MAX),
        }
        if (hi := _whole_number_opt(d.get("high"))) is not None:
            rec["h"] = hi
        if (lo := _whole_number_opt(d.get("low"))) is not None:
            rec["l"] = lo
        out.append(rec)
    if dropped > 0:
        record_proto_truncation("weather_forecast.days", dropped)
    return out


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
    forecast_5d: Sequence[Mapping[str, Any]] | None = None,
    sun_state: Any = "",
    sun_elevation: Any = None,
    sun_azimuth: Any = None,
    sun_next_rising: Any = "",
    sun_next_setting: Any = "",
    moon_phase: Any = "",
    temp_unit: Any = "",
) -> tuple[Any, ...]:
    """Return the 15 ordered body fields for Protocol v1 `weather_forecast`."""
    return (
        ha_value(condition),
        _finite_float_opt(temperature),
        _finite_float_opt(humidity),
        _finite_float_opt(wind_speed),
        _finite_float_opt(wind_bearing),
        _finite_float_opt(high),
        _finite_float_opt(low),
        list(forecast_5d) if forecast_5d else [],
        ha_value(sun_state),
        _finite_float_opt(sun_elevation),
        _finite_float_opt(sun_azimuth),
        ha_value(sun_next_rising),
        ha_value(sun_next_setting),
        ha_value(moon_phase),
        normalize_temp_unit(temp_unit),
    )


MEDIA_CAP_VOLUME_HALF_STEP: Final[int] = 2048


def format_proto_volume_field(
    volume: int | float | None, *, half_step: bool = False
) -> int | float | None:
    """Format a `0..100` volume value for Protocol v1 JSON (`61`, `61.5`, or `None` when absent)."""
    if volume is None or isinstance(volume, bool):
        return None
    try:
        fvol = float(volume)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(fvol):
        return None
    clamped = max(0.0, min(float(_MAX_PERCENT), fvol))
    if half_step:
        half_units = max(0, min(_MAX_PERCENT * 2, math.floor(clamped * 2.0 + 0.5)))
        return half_units / 2.0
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
    """Return the 21 ordered body fields for Protocol v1 `active_media`."""
    caps_int = max(0, int(media_caps or 0))
    return (
        ha_value(state), ha_value(title), ha_value(artist), ha_value(album),
        _finite_float_opt(duration), _finite_float_opt(position),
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


def calendar_agenda_records(
    events: Iterable[Mapping[str, Any]], today: date
) -> list[dict[str, Any]]:
    """Return `calendar_agenda.summary` JSON records (`{t, ti, l, ad}`) for sorted events."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for ev in events:
        if len(out) >= CALENDAR_MAX_RECORDS:
            dropped += 1
            continue
        all_day = bool(ev.get("all_day"))
        out.append(
            {
                "t": clean_proto_text(calendar_time_label(ev["start_dt"], today, all_day), CALENDAR_TIME_MAX),
                "ti": clean_proto_text(ev.get("summary"), CALENDAR_TITLE_MAX),
                "l": clean_proto_text(ev.get("location"), CALENDAR_LOCATION_MAX),
                "ad": all_day,
            }
        )
    if dropped > 0:
        record_proto_truncation("calendar_agenda.summary", dropped)
    return out


def calendar_sources_records(sources: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Records for configured/discovered calendars (`{id, l, ci, cc, cd}`)."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for idx, src in enumerate(sources):
        ent_id = clean_proto_text(src.get("entity_id"))
        if not ent_id:
            continue
        if len(out) >= CALENDAR_SOURCES_MAX:
            dropped += 1
            continue
        default_lbl = ent_id.split(".", 1)[-1].replace("_", " ").title()
        label = clean_proto_text(src.get("label") or default_lbl, CALENDAR_SOURCE_LABEL_MAX)
        out.append(
            {
                "id": ent_id,
                "l": label,
                "ci": int(src.get("color_idx", idx % _COLOR_PALETTE_MOD)) % _COLOR_PALETTE_MOD,
                "cc": bool(src.get("can_create", False)),
                "cd": bool(src.get("can_delete", False)),
            }
        )
    if dropped > 0:
        record_proto_truncation("calendar_agenda.sources", dropped)
    return out


def calendar_locations_records(locations: Iterable[object]) -> list[str]:
    """Deduplicated location suggestions (`zone.*` friendly names + recent locations)."""
    out: list[str] = []
    seen: set[str] = set()
    dropped = 0
    for raw in locations:
        clean = clean_proto_text(raw, CALENDAR_LOCATION_ITEM_MAX)
        if clean and (key := clean.lower()) not in seen:
            seen.add(key)
            if len(out) >= CALENDAR_LOCATIONS_MAX:
                dropped += 1
                continue
            out.append(clean)
    if dropped > 0:
        record_proto_truncation("calendar_agenda.locations", dropped)
    return out


def pack_calendar_window_chunks(
    events: Sequence[Mapping[str, Any]],
    window_start: str,
    window_end: str,
    *,
    req_id: int = 0,
    push_seq: int = 0,
    chunk_size: int = CALENDAR_WINDOW_CHUNK_SIZE,
) -> list[dict[str, Any]]:
    """Pack up to 128 structured calendar events into compact JSON `latter_set_calendar_view` chunks."""
    if len(events) > CALENDAR_WINDOW_MAX_EVENTS:
        record_proto_truncation(
            "calendar_window.events", len(events) - CALENDAR_WINDOW_MAX_EVENTS
        )
    encoded_records: list[dict[str, Any]] = []
    for ev in events[:CALENDAR_WINDOW_MAX_EVENTS]:
        start_ymd = clean_proto_text(ev.get("start_ymd"), _YMD_DATE_MAX_BYTES)
        end_ymd = clean_proto_text(ev.get("end_ymd") or start_ymd, _YMD_DATE_MAX_BYTES)
        if not start_ymd:
            continue
        all_day = bool(ev.get("all_day"))
        start_min = -1 if all_day else max(-1, min(_MAX_MINUTE_IN_DAY, int(ev.get("start_min", 0))))
        end_min = -1 if all_day else max(-1, min(_MIDNIGHT_END_MINUTE, int(ev.get("end_min", -1))))
        cal_idx = max(0, min(_MAX_CAL_IDX, int(ev.get("cal_idx", 0))))
        rec: dict[str, Any] = {
            "s": start_ymd,
            "e": end_ymd,
            "sm": start_min,
            "em": end_min,
            "ad": all_day,
            "ci": cal_idx,
            "t": clean_proto_text(ev.get("summary") or "Event", CALENDAR_WINDOW_TITLE_MAX) or "Event",
        }
        if uid := clean_proto_text(ev.get("uid"), CALENDAR_WINDOW_UID_MAX):
            rec["u"] = uid
        if rec_id := clean_proto_text(ev.get("recurrence_id"), CALENDAR_WINDOW_UID_MAX):
            rec["r"] = rec_id
        if loc := clean_proto_text(ev.get("location"), CALENDAR_WINDOW_LOCATION_MAX):
            rec["l"] = loc
        if desc := clean_proto_text(ev.get("description"), CALENDAR_WINDOW_DESC_MAX):
            rec["d"] = desc
        encoded_records.append(rec)

    min_chunk_for_cap = max(
        1, math.ceil(len(encoded_records) / CALENDAR_WINDOW_MAX_CHUNKS)
    )
    eff_chunk_size = max(
        min_chunk_for_cap,
        min(CALENDAR_WINDOW_MAX_EVENTS, max(1, int(chunk_size))),
    )
    chunk_count = max(1, math.ceil(len(encoded_records) / eff_chunk_size))
    clean_req = max(0, int(req_id))
    clean_push_seq = max(0, int(push_seq))
    clean_ws = clean_proto_text(window_start, _YMD_DATE_MAX_BYTES)
    clean_we = clean_proto_text(window_end, _YMD_DATE_MAX_BYTES)
    return [
        {
            "req_id": clean_req,
            "push_seq": clean_push_seq,
            "chunk_index": idx,
            "chunk_count": chunk_count,
            "window_start": clean_ws,
            "window_end": clean_we,
            "events": encode_proto_json(
                encoded_records[idx * eff_chunk_size : (idx + 1) * eff_chunk_size]
            ),
        }
        for idx in range(chunk_count)
    ]


class DomainPayloadPacker:
    """Content-hashed per-domain Protocol v1 compact JSON packer (`{"v":1,"e":...,"r":...,"d":{...}}`)."""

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

    def _envelope(self, rev: int, data_obj: Mapping[str, Any]) -> str:
        return encode_proto_json({"v": 1, "e": self.epoch, "r": rev, "d": data_obj})

    def pack(self, domain: str, *fields: object) -> tuple[int, str]:
        """Pack domain fields as compact JSON with content-hashed per-domain revision and arity check."""
        field_names = _DOMAIN_FIELD_NAMES.get(domain)
        if field_names is not None and len(fields) != len(field_names):
            raise ValueError(
                f"Protocol v1 domain {domain!r} expects {len(field_names)} body fields, got {len(fields)}"
            )
        names = field_names if field_names is not None else tuple(f"f{i}" for i in range(len(fields)))
        keep_empty = domain == "device_prefs"
        data_obj: dict[str, Any] = {}
        for name, raw_val in zip(names, fields, strict=True):
            cleaned = _clean_json_scalar(raw_val)
            if keep_empty:
                data_obj[name] = "" if cleaned is None else cleaned
            elif cleaned not in (None, "", [], {}):
                data_obj[name] = cleaned
        body_json = encode_proto_json(data_obj)
        digest = hashlib.sha256(body_json.encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev(domain, digest)
        return cur_rev, self._envelope(cur_rev, data_obj)

    def _fits_domain_budget(
        self, domain: str, rev: int, data_obj: Mapping[str, Any]
    ) -> bool:
        max_bytes = _DOMAIN_MAX_PAYLOAD_BYTES.get(domain, 0)
        if max_bytes <= 0:
            return True
        return len(self._envelope(rev, data_obj).encode("utf-8")) <= max_bytes

    def pack_shortcuts(
        self,
        dock_records: Sequence[Mapping[str, Any]],
        pinned_records: Sequence[Mapping[str, Any]],
        pinned_page_titles: Mapping[str, str] | None = None,
        *,
        chunk_size: int = SHORTCUTS_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack byte-budgeted chunked `shortcuts` frames sharing one content-hashed revision."""
        eff_chunk_size = max(1, int(chunk_size))
        dock_list = list(dock_records)
        pinned_list = list(pinned_records)
        titles_dict = dict(pinned_page_titles) if pinned_page_titles else {}
        digest_src = encode_proto_json({"dk": dock_list, "pn": pinned_list, "pt": titles_dict})
        digest = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("shortcuts", digest)

        chunk_pinned_lists: list[list[Mapping[str, Any]]] = [[]]
        dropped_pinned = 0
        for rec in pinned_list:
            cur_idx = len(chunk_pinned_lists) - 1
            cur_bucket = chunk_pinned_lists[cur_idx]
            cand_bucket = [*cur_bucket, rec]
            probe: dict[str, Any] = {
                "chunk_index": cur_idx,
                "chunk_count": SHORTCUTS_MAX_CHUNKS,
                "pinned_total": len(pinned_list),
                "pinned_items": cand_bucket,
            }
            if cur_idx == 0:
                if dock_list:
                    probe["dock_items"] = dock_list
                if titles_dict:
                    probe["pinned_page_titles"] = titles_dict
            if (
                len(cur_bucket) < eff_chunk_size
                and self._fits_domain_budget("shortcuts", cur_rev, probe)
            ):
                cur_bucket.append(rec)
                continue
            if len(chunk_pinned_lists) >= SHORTCUTS_MAX_CHUNKS:
                dropped_pinned += 1
                continue
            chunk_pinned_lists.append([rec])

        if dropped_pinned > 0:
            record_proto_truncation("shortcuts.items", dropped_pinned)
        pinned_total = sum(len(b) for b in chunk_pinned_lists)
        chunk_count = len(chunk_pinned_lists)
        frames: list[str] = []
        for chunk_idx, chunk_slice in enumerate(chunk_pinned_lists):
            data_obj: dict[str, Any] = {
                "chunk_index": chunk_idx,
                "chunk_count": chunk_count,
                "pinned_total": pinned_total,
            }
            if chunk_idx == 0:
                if dock_list:
                    data_obj["dock_items"] = dock_list
                if titles_dict:
                    data_obj["pinned_page_titles"] = titles_dict
            if chunk_slice:
                data_obj["pinned_items"] = chunk_slice
            frames.append(self._envelope(cur_rev, data_obj))
        return cur_rev, tuple(frames)

    def pack_home_hub_catalog(
        self,
        alarms_meta: Sequence[Mapping[str, Any]],
        thermostats_meta: Sequence[Mapping[str, Any]],
        locks_meta: Sequence[Mapping[str, Any]],
        garages_meta: Sequence[Mapping[str, Any]],
        vacuums_meta: Sequence[Mapping[str, Any]],
        broadcast_phrases: Sequence[str] | None = None,
        *,
        chunk_size: int = HOME_HUB_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack byte-budgeted chunked `home_hub_catalog` frames sharing one content-hashed revision."""
        eff_chunk = max(1, int(chunk_size))
        lists = (
            list(alarms_meta),
            list(thermostats_meta),
            list(locks_meta),
            list(garages_meta),
            list(vacuums_meta),
        )
        phrases_list = list(broadcast_phrases) if broadcast_phrases else []
        digest_src = encode_proto_json({"l": lists, "bp": phrases_list})
        digest = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("home_hub_catalog", digest)

        keys = (
            "alarms_meta",
            "thermostats_meta",
            "locks_meta",
            "garages_meta",
            "vacuums_meta",
        )
        chunk_buckets: list[list[list[Mapping[str, Any]]]] = [
            [[], [], [], [], []]
        ]
        cur_used = 0
        dropped = 0
        for list_idx, rec_list in enumerate(lists):
            for rec in rec_list:
                cidx = len(chunk_buckets) - 1
                cur_bucket = chunk_buckets[cidx]
                cur_bucket[list_idx].append(rec)
                probe: dict[str, Any] = {
                    "chunk_index": cidx,
                    "chunk_count": HOME_HUB_MAX_CHUNKS,
                    **{k: recs for k, recs in zip(keys, cur_bucket, strict=True) if recs},
                }
                if cidx == 0 and phrases_list:
                    probe["broadcast_phrases"] = phrases_list
                fits = cur_used < eff_chunk and self._fits_domain_budget(
                    "home_hub_catalog", cur_rev, probe
                )
                if fits:
                    cur_used += 1
                    continue
                cur_bucket[list_idx].pop()
                if len(chunk_buckets) >= HOME_HUB_MAX_CHUNKS:
                    dropped += 1
                    continue
                next_bucket: list[list[Mapping[str, Any]]] = [[], [], [], [], []]
                next_bucket[list_idx].append(rec)
                chunk_buckets.append(next_bucket)
                cur_used = 1

        if dropped > 0:
            record_proto_truncation("home_hub_catalog.items", dropped)
        chunk_count = len(chunk_buckets)
        frames: list[str] = []
        for cidx, bucket in enumerate(chunk_buckets):
            data_obj: dict[str, Any] = {
                "chunk_index": cidx,
                "chunk_count": chunk_count,
                **{k: recs for k, recs in zip(keys, bucket, strict=True) if recs},
            }
            if cidx == 0 and phrases_list:
                data_obj["broadcast_phrases"] = phrases_list
            frames.append(self._envelope(cur_rev, data_obj))
        return cur_rev, tuple(frames)

    def pack_cameras_catalog(
        self,
        camera_snapshot_url: str,
        camera_stream_url: str,
        cameras_summary: Sequence[Mapping[str, Any]],
        doorbell_reply_phrases: Sequence[str] | None = None,
        screensaver_cameras: str = "",
        *,
        chunk_size: int = CAMERAS_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack byte-budgeted chunked `cameras_catalog` frames sharing one content-hashed revision."""
        eff_chunk = max(1, int(chunk_size))
        snap_s = clean_proto_text(camera_snapshot_url)
        stream_s = clean_proto_text(camera_stream_url)
        cams_list = list(cameras_summary)
        replies_list = list(doorbell_reply_phrases) if doorbell_reply_phrases else []
        ss_s = clean_proto_text(screensaver_cameras)
        digest_src = encode_proto_json(
            {"sn": snap_s, "st": stream_s, "cs": cams_list, "dr": replies_list, "sc": ss_s}
        )
        digest = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("cameras_catalog", digest)

        chunk_cams: list[list[Mapping[str, Any]]] = [[]]
        dropped = 0
        for rec in cams_list:
            cidx = len(chunk_cams) - 1
            cur_bucket = chunk_cams[cidx]
            cand_bucket = [*cur_bucket, rec]
            probe: dict[str, Any] = {
                "chunk_index": cidx,
                "chunk_count": CAMERAS_MAX_CHUNKS,
                "cameras_summary": cand_bucket,
            }
            if cidx == 0:
                if snap_s:
                    probe["camera_snapshot_url"] = snap_s
                if stream_s:
                    probe["camera_stream_url"] = stream_s
                if replies_list:
                    probe["doorbell_reply_phrases"] = replies_list
                if ss_s:
                    probe["screensaver_cameras"] = ss_s
            if len(cur_bucket) < eff_chunk and self._fits_domain_budget(
                "cameras_catalog", cur_rev, probe
            ):
                cur_bucket.append(rec)
                continue
            if len(chunk_cams) >= CAMERAS_MAX_CHUNKS:
                dropped += 1
                continue
            chunk_cams.append([rec])

        if dropped > 0:
            record_proto_truncation("cameras_catalog.summary", dropped)
        chunk_count = len(chunk_cams)
        frames: list[str] = []
        for cidx, chunk_slice in enumerate(chunk_cams):
            data_obj: dict[str, Any] = {
                "chunk_index": cidx,
                "chunk_count": chunk_count,
            }
            if cidx == 0:
                if snap_s:
                    data_obj["camera_snapshot_url"] = snap_s
                if stream_s:
                    data_obj["camera_stream_url"] = stream_s
                if replies_list:
                    data_obj["doorbell_reply_phrases"] = replies_list
                if ss_s:
                    data_obj["screensaver_cameras"] = ss_s
            if chunk_slice:
                data_obj["cameras_summary"] = chunk_slice
            frames.append(self._envelope(cur_rev, data_obj))
        return cur_rev, tuple(frames)

    def pack_remote_catalog(
        self,
        slots_meta: Sequence[Mapping[str, Any]],
        *,
        chunk_size: int = REMOTE_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack byte-budgeted chunked `remote_catalog` frames sharing one content-hashed revision."""
        eff_chunk = max(1, int(chunk_size))
        slots_list = list(slots_meta)
        digest = hashlib.sha256(encode_proto_json(slots_list).encode("utf-8")).hexdigest()[:16]
        cur_rev = self._bump_or_keep_rev("remote_catalog", digest)

        chunk_slots: list[list[Mapping[str, Any]]] = [[]]
        dropped = 0
        for rec in slots_list:
            cidx = len(chunk_slots) - 1
            cur_bucket = chunk_slots[cidx]
            cand_bucket = [*cur_bucket, rec]
            probe: dict[str, Any] = {
                "chunk_index": cidx,
                "chunk_count": REMOTE_MAX_CHUNKS,
                "total_count": len(slots_list),
                "slots_meta": cand_bucket,
            }
            if len(cur_bucket) < eff_chunk and self._fits_domain_budget(
                "remote_catalog", cur_rev, probe
            ):
                cur_bucket.append(rec)
                continue
            if len(chunk_slots) >= REMOTE_MAX_CHUNKS:
                dropped += 1
                continue
            chunk_slots.append([rec])

        if dropped > 0:
            record_proto_truncation("remote_catalog.slots", dropped)
        total_count = sum(len(b) for b in chunk_slots)
        chunk_count = len(chunk_slots)
        frames: list[str] = []
        for cidx, chunk_slice in enumerate(chunk_slots):
            data_obj: dict[str, Any] = {
                "chunk_index": cidx,
                "chunk_count": chunk_count,
                "total_count": total_count,
            }
            if chunk_slice:
                data_obj["slots_meta"] = chunk_slice
            frames.append(self._envelope(cur_rev, data_obj))
        return cur_rev, tuple(frames)

    def pack_icon_pack(
        self,
        icon_map: Mapping[str, str],
        *,
        chunk_size: int = ICON_PACK_CHUNK_SIZE,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack byte-budgeted chunked `icon_pack` frames (`{"icons": {hex_hash: b64_bytecode}}`)."""
        eff_chunk = max(1, int(chunk_size))
        items = sorted(
            (str(k).strip().lower(), str(v).strip())
            for k, v in icon_map.items()
            if str(k).strip() and str(v).strip()
        )
        if not items:
            return self._domain_revs.get("icon_pack", 1), ()
        frames: list[str] = []
        cur_rev = self._domain_revs.get("icon_pack", 1)
        batch: dict[str, str] = {}

        def _flush_batch() -> None:
            nonlocal cur_rev, batch
            if not batch:
                return
            cur_rev = max(1, self._domain_revs.get("icon_pack", 1)) + 1
            self._domain_revs["icon_pack"] = cur_rev
            self.rev = max(self.rev, cur_rev)
            frames.append(self._envelope(cur_rev, {"icons": batch}))
            batch = {}

        dropped = 0
        for key, val in items:
            probe_rev = max(1, self._domain_revs.get("icon_pack", 1)) + 1
            if batch and (
                len(batch) >= eff_chunk
                or not self._fits_domain_budget(
                    "icon_pack", probe_rev, {"icons": {**batch, key: val}}
                )
            ):
                _flush_batch()
            if not self._fits_domain_budget(
                "icon_pack", probe_rev, {"icons": {**batch, key: val}}
            ):
                dropped += 1
                continue
            batch[key] = val
        _flush_batch()
        if dropped > 0:
            record_proto_truncation("icon_pack.icons", dropped)
        return cur_rev, tuple(frames)

    def pack_device_prefs_patch(
        self,
        prefs_seq: int,
        acked_boot_id: int,
        acked_client_seq: int,
        changes: Mapping[str, object],
    ) -> tuple[int, str]:
        """Pack an incremental `device_prefs_patch` frame sharing `device_prefs`'s monotonic `rev`."""
        clean_changes = {
            str(k).strip(): ("" if (c := _clean_json_scalar(v)) is None else c)
            for k, v in sorted(changes.items())
            if str(k).strip()
        }
        data_obj: dict[str, Any] = {
            "prefs_seq": max(0, int(prefs_seq)),
            "acked_boot_id": max(0, int(acked_boot_id)),
            "acked_client_seq": max(0, int(acked_client_seq)),
            "changes": clean_changes,
        }
        cur_rev = max(1, self._domain_revs.get("device_prefs", 1)) + 1
        self._domain_revs["device_prefs"] = cur_rev
        self._domain_revs["device_prefs_patch"] = cur_rev
        # Sentinel digest guarantees the next full `device_prefs` snapshot advances `rev` past this patch.
        self._domain_hashes["device_prefs"] = "__patch__"
        self.rev = max(self.rev, cur_rev)
        return cur_rev, self._envelope(cur_rev, data_obj)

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
    """Return the ordered body fields for Protocol v1 `device_prefs`."""
    home_enabled = bool(resolve_device_pref_value(cfg, "home_screen_enabled"))
    clean_hex = str(custom_color_hex or "").strip().upper()
    if clean_hex and not HEX_RGB_RE.fullmatch(clean_hex):
        clean_hex = ""
    overrides: dict[str, bool | int | str] = {
        "prefs_seq": max(0, int(prefs_seq)),
        "ble_beacon_enabled": bool(native_ble_tracking),
        "theme_color_hex": clean_hex,
        "acked_boot_id": max(0, int(acked_boot_id)),
        "acked_client_seq": max(0, int(acked_client_seq)),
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
) -> dict[str, Any]:
    """Return `{pref_key: wire_value}` for all patchable `device_prefs` fields."""
    fields = pack_device_prefs_fields(
        0,
        cfg,
        native_ble_tracking=native_ble_tracking,
        custom_color_hex=custom_color_hex,
        supports_hw_jpeg=supports_hw_jpeg,
        do_not_disturb=do_not_disturb,
    )
    return {
        name: ("" if (c := _clean_json_scalar(val)) is None else c)
        for name, val in zip(_DEVICE_PREFS_BODY_NAMES, fields, strict=True)
        if name not in _DEVICE_PREFS_META_FIELDS
    }


def _parse_strict_switch_token(val: object) -> bool | None:
    if isinstance(val, bool):
        return val
    low = str(val).strip().lower()
    if low in _SWITCH_TRUE_TOKENS:
        return True
    return False if low in _SWITCH_FALSE_TOKENS else None


def _parse_dirty_special_key(key: str, val: object, out: dict[str, Any]) -> bool:
    if key == "ble_beacon_enabled":
        sw_val = _parse_strict_switch_token(val)
        if sw_val is not None:
            out["native_ble_tracking"] = sw_val
        return True
    if key == "theme_color_hex":
        s = str(val).strip()
        if HEX_RGB_RE.fullmatch(s):
            out["device_custom_color"] = s.upper()
        return True
    if key in ("tools_items", "games_items"):
        norm = normalize_tools_items if key == "tools_items" else normalize_games_items
        try:
            out[key] = norm(str(val).strip())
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


def _parse_dirty_number_spec_value(spec: DevicePrefSpec, val: object) -> int | None:
    if isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return None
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


def _parse_dirty_spec_value(spec: DevicePrefSpec, val: object) -> bool | int | str | None:
    if spec.domain == "switch":
        return _parse_strict_switch_token(val)
    if spec.domain == "select":
        s = str(val).strip()
        return s if s in spec.options else None
    if spec.domain == "text":
        return _parse_dirty_text_spec_value(spec.key, str(val).strip())
    return _parse_dirty_number_spec_value(spec, val)


def parse_dirty_prefs_records(raw: str | Mapping[str, Any] | None) -> dict[str, Any]:
    """Parse compact JSON `{"key": val, ...}` dirty preference map from `device_hello` or `set_device_prefs`."""
    out: dict[str, Any] = {}
    if not raw:
        return out
    parsed_obj: Any
    if isinstance(raw, Mapping):
        parsed_obj = raw
    else:
        text = str(raw).strip()
        if not text.startswith("{"):
            return out
        try:
            parsed_obj = json.loads(text)
        except ValueError:
            return out
    if not isinstance(parsed_obj, Mapping):
        return out
    for raw_key, raw_val in parsed_obj.items():
        if raw_val is None or isinstance(raw_val, (dict, list)):
            continue
        key = str(raw_key).strip()
        if not key:
            continue
        val: object = raw_val.strip() if isinstance(raw_val, str) else raw_val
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
    iana: str,
    now_utc: datetime | None = None,
    custom_label: str | None = None,
    *,
    label_key: str = "c",
) -> dict[str, Any] | None:
    """Format `{z, c|l, a, o, d}` JSON object for `device_runtime_config`."""
    clean_iana = clean_proto_text(iana)
    if not clean_iana:
        return None
    if clean_iana in UTC_ZONE_ALIASES:
        return {"z": clean_iana, label_key: "UTC", "a": "UTC", "o": 0, "d": False}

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
        city = sanitize_clock_label(raw_city) or clean_iana

    tz = get_cached_zoneinfo(clean_iana)
    if tz is None:
        return None
    local_dt = now.astimezone(tz)
    off_td = local_dt.utcoffset() or timedelta(0)
    dst_td = local_dt.dst() or timedelta(0)
    off_min = round(off_td.total_seconds() / _MINUTES_PER_HOUR)
    is_dst = dst_td.total_seconds() != 0
    raw_abbr = _PROTO_CTRL_RE.sub("", local_dt.tzname() or "").strip()
    if (not raw_abbr or raw_abbr[0] in "+-") and cat_entry is not None:
        raw_abbr = str(cat_entry["dst_abbr" if is_dst else "std_abbr"])
    abbr = raw_abbr or _format_utc_offset_abbr(off_min)
    return {
        "z": clean_iana,
        label_key: city,
        "a": abbr,
        "o": off_min,
        "d": is_dst,
    }


def build_time_zone_payloads(
    hass_time_zone: str | None,
    world_clocks_spec: str | None,
    now_utc: datetime | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Build `(local_tz_info, world_clocks_summary)` JSON structures for `device_runtime_config`."""
    now = (now_utc or datetime.now(UTC)).astimezone(UTC)
    local_tz_info = format_tz_record(
        str(hass_time_zone or "").strip(), now, label_key="c"
    )
    world_records = [
        rec
        for lbl, zone_id in parse_world_clocks_spec(world_clocks_spec, strict=False)
        if (rec := format_tz_record(zone_id, now, custom_label=lbl, label_key="l")) is not None
    ]
    return local_tz_info, world_records
