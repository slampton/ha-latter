"""Pure-stdlib universal shortcut icon, live value/state, and JSON wire record formatters."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
from typing import Any, Final

from .protocol_codec import clean_proto_text, parse_opt_float, record_proto_truncation
from .protocol_specs import (
    MAX_GRID_COLS,
    MAX_GRID_PAGES,
    MAX_GRID_ROWS,
    MAX_PINNED_ITEMS,
    MAX_PINNED_PAGE_TITLES,
    PINNED_PAGE_TITLE_MAX,
    SHORTCUT_LABEL_MAX,
    SHORTCUT_VALUE_TEXT_MAX,
    normalize_activity_sources,
    normalize_mdi_icon,
    normalize_pinned_page_titles,
    normalize_shortcut_accent,
    normalize_shortcut_badge_style,
    sanitize_shortcut_label,
)

# ---------------------------------------------------------------------------
# Universal Shortcut Engine, Home Dock & Activity Card Policies
# ---------------------------------------------------------------------------

_STATIC_DOMAIN_ICONS: Final[dict[str, str]] = {
    "light": "mdi:lightbulb",
    "fan": "mdi:fan",
    "valve": "mdi:pipe-valve",
    "scene": "mdi:palette",
    "script": "mdi:script-text-play",
    "automation": "mdi:robot",
    "button": "mdi:gesture-tap-button",
    "input_button": "mdi:gesture-tap-button",
    "alarm_control_panel": "mdi:shield-home",
    "vacuum": "mdi:robot-vacuum",
    "lawn_mower": "mdi:robot-mower",
    "climate": "mdi:thermostat",
    "humidifier": "mdi:air-humidifier",
    "siren": "mdi:bullhorn",
    "water_heater": "mdi:water-boiler",
    "select": "mdi:form-select",
    "input_select": "mdi:form-select",
    "person": "mdi:account",
    "device_tracker": "mdi:crosshairs-gps",
    "weather": "mdi:weather-partly-cloudy",
    "number": "mdi:ray-vertex",
    "input_number": "mdi:ray-vertex",
    "counter": "mdi:counter",
}

_STATIC_SENSOR_CLASS_ICONS: Final[dict[str, str]] = {
    "temperature": "mdi:thermometer",
    "humidity": "mdi:water-percent",
    "battery": "mdi:battery",
    "power": "mdi:flash",
    "energy": "mdi:lightning-bolt",
    "illuminance": "mdi:brightness-6",
    "pressure": "mdi:gauge",
    "atmospheric_pressure": "mdi:gauge",
    "carbon_dioxide": "mdi:molecule-co-2",
    "gas": "mdi:meter-gas",
    "wind_speed": "mdi:weather-windy",
    "monetary": "mdi:currency-usd",
}

_STATIC_BINARY_SENSOR_CLASS_ICONS: Final[dict[str, str]] = {
    "motion": "mdi:motion-sensor",
    "occupancy": "mdi:home-account",
    "presence": "mdi:home-account",
    "smoke": "mdi:smoke-detector-variant",
    "plug": "mdi:power-plug",
    "problem": "mdi:alert-circle",
}

_STATIC_COVER_CLASS_ICONS: Final[dict[str, str]] = {
    "gate": "mdi:gate",
    "curtain": "mdi:curtains",
    "blind": "mdi:blinds-horizontal",
    "shade": "mdi:blinds-horizontal",
    "shutter": "mdi:blinds-horizontal",
}

_STATELESS_SHORTCUT_DOMAINS: Final[frozenset[str]] = frozenset(
    {
        "scene",
        "button",
        "input_button",
        "select",
        "input_select",
        "sensor",
        "weather",
        "number",
        "input_number",
        "counter",
    }
)

_ACTIVE_DOMAIN_STATES: Final[dict[str, frozenset[str]]] = {
    "cover": frozenset({"open", "opening"}),
    "valve": frozenset({"open", "opening"}),
    "lock": frozenset({"unlocked", "unlocking", "open", "opening"}),
    "vacuum": frozenset({"cleaning", "mowing", "returning"}),
    "lawn_mower": frozenset({"cleaning", "mowing", "returning"}),
    "media_player": frozenset({"playing", "buffering"}),
    "person": frozenset({"home"}),
    "device_tracker": frozenset({"home"}),
}

_BINARY_SENSOR_LABELS: Final[dict[str, tuple[str, str]]] = {
    "motion": ("Motion", "Clear"),
    "door": ("Open", "Closed"),
    "window": ("Open", "Closed"),
    "garage_door": ("Open", "Closed"),
    "opening": ("Open", "Closed"),
    "moisture": ("Wet", "Dry"),
    "occupancy": ("Detected", "Clear"),
    "presence": ("Detected", "Clear"),
    "smoke": ("Detected", "Clear"),
    "gas": ("Detected", "Clear"),
    "co": ("Detected", "Clear"),
    "lock": ("Unlocked", "Locked"),
    "plug": ("On", "Off"),
    "power": ("On", "Off"),
    "battery": ("Low", "Normal"),
    "problem": ("Problem", "OK"),
    "tamper": ("Problem", "OK"),
    "safety": ("Problem", "OK"),
}

_WEATHER_CONDITION_LABELS: Final[dict[str, str]] = {
    "clear-night": "Clear",
    "cloudy": "Cloudy",
    "exceptional": "Alert",
    "fog": "Fog",
    "hail": "Hail",
    "lightning": "Lightning",
    "lightning-rainy": "Storm",
    "partlycloudy": "Partly Cloudy",
    "pouring": "Pouring",
    "rainy": "Rainy",
    "snowy": "Snowy",
    "snowy-rainy": "Sleet",
    "sunny": "Sunny",
    "windy": "Windy",
    "windy-variant": "Windy",
}

_CLIMATE_MODE_LABELS: Final[dict[str, str]] = {
    "heat": "Heat",
    "cool": "Cool",
    "heat_cool": "Auto",
    "auto": "Auto",
    "fan_only": "Fan",
    "dry": "Dry",
}

_SIMPLE_STATE_LABELS: Final[dict[str, dict[str, str]]] = {
    "cover": {
        "open": "Open",
        "closed": "Closed",
        "opening": "Opening",
        "closing": "Closing",
    },
    "lock": {
        "locked": "Locked",
        "unlocked": "Unlocked",
        "locking": "Locking",
        "unlocking": "Unlocking",
        "jammed": "Jammed",
    },
    "alarm_control_panel": {
        "disarmed": "Disarmed",
        "armed_home": "Armed Home",
        "armed_away": "Armed Away",
        "armed_night": "Armed Night",
        "armed_vacation": "Armed Vacation",
        "triggered": "Triggered",
        "pending": "Pending",
        "arming": "Arming",
    },
    "media_player": {
        "playing": "Playing",
        "paused": "Paused",
        "off": "Off",
        "buffering": "Buffering",
    },
}


def _resolve_cover_shortcut_icon(dclass: str, st: str) -> str:
    if dclass == "garage":
        return "mdi:garage-open" if st in ("open", "opening") else "mdi:garage"
    if dclass == "door":
        return "mdi:door-open" if st in ("open", "opening") else "mdi:door-closed"
    return _STATIC_COVER_CLASS_ICONS.get(dclass, "mdi:window-shutter")


def _resolve_binary_sensor_shortcut_icon(dclass: str, st: str) -> str:
    is_on = st == "on"
    if dclass == "door":
        return "mdi:door-open" if is_on else "mdi:door-closed"
    if dclass == "window":
        return "mdi:window-open-variant" if is_on else "mdi:window-closed-variant"
    if dclass == "garage_door":
        return "mdi:garage-open" if is_on else "mdi:garage"
    if dclass == "lock":
        return "mdi:lock-open" if is_on else "mdi:lock"
    if dclass == "moisture":
        return "mdi:water-alert" if is_on else "mdi:water"
    if dclass == "battery":
        return "mdi:battery-alert" if is_on else "mdi:battery"
    return _STATIC_BINARY_SENSOR_CLASS_ICONS.get(dclass, "mdi:radiobox-marked")


def resolve_shortcut_entity_icon(
    domain: str,
    *,
    device_class: str = "",
    entity_icon: str = "",
    state: str = "",
) -> str:
    """Return the canonical `mdi:<slug>` icon for an entity shortcut when no custom override is set."""
    explicit = normalize_mdi_icon(entity_icon, strict=False)
    if explicit:
        return explicit
    dom = str(domain or "").strip().lower()
    dclass = str(device_class or "").strip().lower()
    st = str(state or "").strip().lower()
    if dom in ("switch", "input_boolean"):
        return "mdi:power-plug" if dclass == "outlet" else "mdi:toggle-switch"
    if dom == "cover":
        return _resolve_cover_shortcut_icon(dclass, st)
    if dom == "lock":
        return (
            "mdi:lock-open"
            if st in ("unlocked", "unlocking", "open", "opening")
            else "mdi:lock"
        )
    if dom == "media_player":
        return "mdi:television" if dclass in ("tv", "receiver") else "mdi:speaker"
    if dom == "sensor":
        return _STATIC_SENSOR_CLASS_ICONS.get(dclass, "mdi:gauge")
    if dom == "binary_sensor":
        return _resolve_binary_sensor_shortcut_icon(dclass, st)
    return _STATIC_DOMAIN_ICONS.get(dom, "mdi:flash")


def _format_numeric_value_text(
    raw_str: str,
    attrs: Mapping[str, Any],
    unit: str,
    *,
    display_precision: int | None = None,
) -> str:
    eff_unit = str(unit or attrs.get("unit_of_measurement") or "").strip()
    num = parse_opt_float(raw_str)
    val_str = raw_str
    if num is not None:
        if display_precision is not None and not isinstance(display_precision, bool):
            prec = max(0, int(display_precision))
            if prec == 0:
                val_str = str(round(num))
            else:
                rounded = round(num, prec) + 0.0
                val_str = f"{rounded:.{prec}f}"
        elif num.is_integer() and "." in raw_str:
            val_str = str(round(num))
    if not eff_unit:
        return val_str
    sep = "" if eff_unit in ("%", "°") else " "
    return f"{val_str}{sep}{eff_unit}"


def _format_climate_value_text(st_low: str, attrs: Mapping[str, Any]) -> str:
    if st_low == "off":
        return "Off"
    mode_lbl = _CLIMATE_MODE_LABELS.get(st_low, st_low.replace("_", " ").title())
    tgt = parse_opt_float(attrs.get("temperature"))
    if tgt is None:
        low_f = parse_opt_float(attrs.get("target_temp_low"))
        high_f = parse_opt_float(attrs.get("target_temp_high"))
        if low_f is not None and high_f is not None:
            tgt = (low_f + high_f) / 2.0
    if tgt is not None:
        return f"{mode_lbl} · {round(tgt)}°"
    cur = parse_opt_float(attrs.get("current_temperature"))
    if cur is not None:
        return f"{round(cur)}°"
    return mode_lbl


def _format_weather_value_text(st_low: str, attrs: Mapping[str, Any]) -> str:
    cond = _WEATHER_CONDITION_LABELS.get(
        st_low, st_low.replace("-", " ").replace("_", " ").title()
    )
    temp = parse_opt_float(attrs.get("temperature"))
    if temp is not None:
        return f"{cond} · {round(temp)}°"
    return cond


def _format_level_domain_value_text(
    dom: str, st_low: str, attrs: Mapping[str, Any]
) -> str:
    if dom == "light":
        if st_low != "on":
            return ""
        bri = parse_opt_float(attrs.get("brightness"))
        if bri is None or bri < 0 or bri > 255:
            return ""
        pct = max(1, min(100, round((bri / 255.0) * 100))) if bri > 0 else 0
        return f"{pct}%"
    if dom == "fan":
        if st_low != "on":
            return ""
        pct_f = parse_opt_float(attrs.get("percentage"))
        if pct_f is None:
            return ""
        pct_i = round(pct_f)
        return f"{pct_i}%" if 1 <= pct_i <= 100 else ""
    if dom == "cover":
        pos_f = parse_opt_float(attrs.get("current_position"))
        if pos_f is not None:
            pos_i = round(pos_f)
            if 1 <= pos_i <= 99:
                return f"{pos_i}%"
        return _SIMPLE_STATE_LABELS["cover"].get(st_low, "")
    return ""


def resolve_shortcut_value_text(
    domain: str,
    raw_state: str | None,
    attributes: Mapping[str, Any] | None = None,
    *,
    unit: str = "",
    display_precision: int | None = None,
) -> str:
    """Format a concise live value readout (`<= 24` chars) for a shortcut entity tile."""
    if raw_state is None:
        return ""
    raw_str = str(raw_state).strip()
    st_low = raw_str.lower()
    if st_low in ("", "unknown", "unavailable"):
        return ""
    dom = str(domain or "").strip().lower()
    attrs = attributes or {}
    text = ""
    if dom in ("sensor", "number", "input_number", "counter"):
        text = _format_numeric_value_text(
            raw_str, attrs, unit, display_precision=display_precision
        )
    elif dom == "binary_sensor":
        if st_low in ("on", "off"):
            dclass = str(attrs.get("device_class") or "").strip().lower()
            on_lbl, off_lbl = _BINARY_SENSOR_LABELS.get(dclass, ("On", "Off"))
            text = on_lbl if st_low == "on" else off_lbl
    elif dom in ("person", "device_tracker"):
        if st_low == "home":
            text = "Home"
        elif st_low == "not_home":
            text = "Away"
        else:
            text = raw_str if any(c.isupper() for c in raw_str) else raw_str.title()
    elif dom == "weather":
        text = _format_weather_value_text(st_low, attrs)
    elif dom == "climate":
        text = _format_climate_value_text(st_low, attrs)
    elif dom in ("light", "fan", "cover"):
        text = _format_level_domain_value_text(dom, st_low, attrs)
    elif dom in ("select", "input_select"):
        text = raw_str
    elif dom in _SIMPLE_STATE_LABELS:
        text = _SIMPLE_STATE_LABELS[dom].get(st_low, "")
    return sanitize_shortcut_label(text, max_chars=SHORTCUT_VALUE_TEXT_MAX)


def _resolve_known_domain_live_state(dom: str, st: str) -> int:
    if dom in ("alarm_control_panel",):
        return 0 if st == "disarmed" else 1
    if dom in ("climate", "water_heater"):
        return 0 if st == "off" else 1
    active_set = _ACTIVE_DOMAIN_STATES.get(dom)
    if active_set is not None:
        return 1 if st in active_set else 0
    return 1 if st == "on" else 0


def resolve_shortcut_live_state(
    domain: str, raw_state: str | None, *, action: str = ""
) -> int:
    """Map an HA entity state to compact shortcut wire state (`-1` stateless, `0` off, `1` on, `2` unavailable)."""
    if raw_state is None:
        return 2
    st = str(raw_state).strip().lower()
    if st == "unavailable":
        return 2
    dom = str(domain or "").strip().lower()
    act = str(action or "").strip().lower()
    if dom in _STATELESS_SHORTCUT_DOMAINS or (
        dom == "automation" and act not in ("toggle", "turn_on", "turn_off")
    ):
        return -1
    if st in ("", "unknown"):
        return 0 if dom in ("script", "automation") else -1
    return _resolve_known_domain_live_state(dom, st)


def _coerce_shortcut_state(kind: str, raw_state: object) -> int:
    if (
        kind != "entity"
        or raw_state is None
        or isinstance(raw_state, bool)
        or not isinstance(raw_state, (int, float, str))
    ):
        return -1
    try:
        f_state = float(raw_state)
        state_val = int(f_state) if math.isfinite(f_state) else -1
    except (TypeError, ValueError, OverflowError):
        return -1
    return state_val if state_val in (-1, 0, 1, 2) else -1


def _populate_shortcut_grid_fields(
    item: Mapping[str, Any], rec: dict[str, Any]
) -> None:
    raw_p, raw_c, raw_r = item.get("page"), item.get("col"), item.get("row")
    if (
        isinstance(raw_p, int)
        and not isinstance(raw_p, bool)
        and isinstance(raw_c, int)
        and not isinstance(raw_c, bool)
        and isinstance(raw_r, int)
        and not isinstance(raw_r, bool)
        and 0 <= raw_p < MAX_GRID_PAGES
        and 0 <= raw_c < MAX_GRID_COLS
        and 0 <= raw_r < MAX_GRID_ROWS
    ):
        rec["p"] = raw_p
        rec["c"] = raw_c
        rec["r"] = raw_r

    raw_cs = item.get("col_span")
    if (
        isinstance(raw_cs, int)
        and not isinstance(raw_cs, bool)
        and 1 < raw_cs <= MAX_GRID_COLS
    ):
        rec["cs"] = raw_cs

    raw_rs = item.get("row_span")
    if (
        isinstance(raw_rs, int)
        and not isinstance(raw_rs, bool)
        and 1 < raw_rs <= MAX_GRID_ROWS
    ):
        rec["rs"] = raw_rs


def shortcut_records(
    items: Iterable[Mapping[str, Any]], *, max_records: int = MAX_PINNED_ITEMS
) -> list[dict[str, Any]]:
    """Encode resolved shortcut items into compact JSON dicts matching firmware `parse_shortcut_record()`."""
    out: list[dict[str, Any]] = []
    dropped = 0
    for it in items:
        if len(out) >= max_records:
            dropped += 1
            continue
        kind = clean_proto_text(it.get("kind"))
        target = clean_proto_text(it.get("target"))
        rec: dict[str, Any] = {"k": kind, "t": target}
        if kind == "entity" and (act := clean_proto_text(it.get("action"))):
            rec["a"] = act
        if label := clean_proto_text(it.get("label"), SHORTCUT_LABEL_MAX):
            rec["l"] = label
        if icon := clean_proto_text(it.get("icon")):
            rec["i"] = icon
        if kind == "entity" and bool(it.get("confirm")):
            rec["cf"] = 1
        state_val = _coerce_shortcut_state(kind, it.get("state"))
        if state_val != -1:
            rec["s"] = state_val
        badge_style = normalize_shortcut_badge_style(
            it.get("badge_style"), strict=False
        )
        if badge_style and badge_style != "glass":
            rec["bs"] = badge_style
        accent = normalize_shortcut_accent(it.get("accent"), strict=False)
        if accent and accent != "default":
            rec["ac"] = accent
        _populate_shortcut_grid_fields(it, rec)
        if kind == "entity":
            value_text = sanitize_shortcut_label(
                it.get("value_text"), max_chars=SHORTCUT_VALUE_TEXT_MAX
            )
            if value_text:
                rec["v"] = value_text
        out.append(rec)
    if dropped > 0:
        record_proto_truncation("shortcuts.items", dropped)
    return out


def pinned_page_title_records(titles: Mapping[str, str]) -> dict[str, str]:
    """Encode normalized Pinned App page titles as a compact `{page_index: title}` dict."""
    clean = normalize_pinned_page_titles(titles, strict=False)
    out: dict[str, str] = {}
    dropped = 0
    for page_str, title in clean.items():
        if len(out) >= MAX_PINNED_PAGE_TITLES:
            dropped += 1
            continue
        out[str(page_str)] = clean_proto_text(title, PINNED_PAGE_TITLE_MAX)
    if dropped > 0:
        record_proto_truncation("shortcuts.pinned_page_titles", dropped)
    return out


def activity_payload(card_on: bool, sources: str) -> tuple[bool, str]:
    """Return `(activity_card, activity_sources)` for Protocol v1 `device_runtime_config`."""
    clean = normalize_activity_sources(sources)
    return bool(card_on and clean), clean
