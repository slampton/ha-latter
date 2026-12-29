"""Curated Area entity filtering, capability bitmasks, slot naming, and media discovery."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import colorsys
import math
from typing import Any, Final

from homeassistant.components.alarm_control_panel.const import (
    AlarmControlPanelEntityFeature,
)
from homeassistant.components.climate.const import ClimateEntityFeature
from homeassistant.components.cover.const import CoverEntityFeature
from homeassistant.components.fan.const import FanEntityFeature
from homeassistant.components.vacuum.const import VacuumEntityFeature
from homeassistant.const import (
    STATE_ON,
    STATE_OPEN,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util.color import color_xy_to_RGB

from ..const import DOMAIN
from ..hub_registry import get_area_state_index, resolve_entity_display_name
from ..media.linking import is_music_assistant_player
from ..media.ma_backend import is_ma_non_speaker_entity
from ..protocol_codec import ha_value
from ..protocol_specs import PROTOCOL_LIMITS
from .registry import latter_bound_esphome_device_ids, resolve_entity_area_id

AREA_CONTROL_DOMAINS: Final[tuple[str, ...]] = (
    "scene",
    "light",
    "cover",
    "fan",
    "switch",
    "input_boolean",
    "climate",
    "media_player",
)

SLIDER_CAPABLE_DOMAINS: Final[set[str]] = {
    "light",
    "cover",
    "fan",
}

LIGHT_CAP_BRIGHTNESS: Final = 0x01
LIGHT_CAP_COLOR_TEMP: Final = 0x02
LIGHT_CAP_COLOR: Final = 0x04
LIGHT_CAP_MODE_COLOR: Final = 0x08
COVER_CAP_POSITION: Final = 0x01
COVER_CAP_STOP: Final = 0x02
FAN_CAP_SPEED: Final = 0x01

_LIGHT_COLOR_MODES: Final[frozenset[str]] = frozenset(
    {"hs", "xy", "rgb", "rgbw", "rgbww"}
)
_LIGHT_BRIGHTNESS_MODES: Final[frozenset[str]] = frozenset(
    {"brightness", "color_temp", "hs", "xy", "rgb", "rgbw", "rgbww", "white"}
)
_LIGHT_COLOR_ATTRS: Final[tuple[str, ...]] = (
    "rgb_color",
    "hs_color",
    "xy_color",
    "rgbw_color",
    "rgbww_color",
)
_DEFAULT_MIN_KELVIN: Final = 2000
_DEFAULT_MAX_KELVIN: Final = 6500
_MIN_KELVIN_BOUND: Final = 1500
_MAX_KELVIN_BOUND: Final = 10000

WINDOW_COVER_CLASSES: Final[set[str]] = {
    "awning",
    "blind",
    "curtain",
    "drape",
    "shade",
    "shutter",
    "window",
    "",
}

_WINDOW_COVER_KEYWORDS: Final[tuple[str, ...]] = (
    "curtain",
    "drape",
    "sheer",
    "blind",
    "shade",
    "shutter",
    "window",
)


def _safe_finite_float(val: object) -> float | None:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return None
    try:
        parsed = float(val)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def is_curated_area_entity(
    hass: HomeAssistant,
    state_obj: State,
    local_speaker: str = "",
    *,
    ent_reg: er.EntityRegistry | None = None,
    bound_device_ids: set[str] | None = None,
) -> bool:
    """Filter out config/diagnostic entities, Latter/ESPHome bound entities, and non-MA speakers."""
    if ent_reg is None:
        ent_reg = er.async_get(hass)
    entry = ent_reg.async_get(state_obj.entity_id)
    if entry is not None and (
        entry.platform == DOMAIN
        or bool(entry.disabled_by)
        or bool(entry.hidden_by)
        or entry.entity_category is not None
    ):
        return False

    if entry is not None and entry.device_id:
        if bound_device_ids is None:
            bound_device_ids = latter_bound_esphome_device_ids(hass)
        if entry.device_id in bound_device_ids:
            return False

    domain = state_obj.domain
    attrs = state_obj.attributes
    if domain in ("light", "scene", "fan", "climate", "switch", "input_boolean"):
        return True
    if domain == "cover":
        name_low = resolve_entity_display_name(
            hass, state_obj.entity_id, state_obj, entry
        ).lower()
        return (
            any(k in name_low for k in _WINDOW_COVER_KEYWORDS)
            or str(attrs.get("device_class") or "").lower() in WINDOW_COVER_CLASSES
        )
    return bool(
        domain == "media_player"
        and state_obj.entity_id != local_speaker
        and is_music_assistant_player(hass, state_obj)
    )


def _compute_light_caps(attrs: dict[str, Any]) -> tuple[int, int, int]:
    """Compute `(caps, min_kelvin, max_kelvin)` for a `light` entity."""
    modes = {str(m).lower() for m in (attrs.get("supported_color_modes") or ()) if m}
    color_mode = str(attrs.get("color_mode") or "").lower()
    has_color_attr = any(attrs.get(k) is not None for k in _LIGHT_COLOR_ATTRS)
    caps = 0
    if modes:
        if modes != {"onoff"}:
            if modes & _LIGHT_BRIGHTNESS_MODES:
                caps |= LIGHT_CAP_BRIGHTNESS
            if "color_temp" in modes:
                caps |= LIGHT_CAP_COLOR_TEMP
            if modes & _LIGHT_COLOR_MODES:
                caps |= LIGHT_CAP_COLOR
    elif color_mode != "onoff":
        if attrs.get("brightness") is not None or color_mode in _LIGHT_BRIGHTNESS_MODES:
            caps |= LIGHT_CAP_BRIGHTNESS
        if (
            attrs.get("color_temp_kelvin") is not None
            or attrs.get("min_color_temp_kelvin") is not None
            or attrs.get("max_color_temp_kelvin") is not None
            or color_mode == "color_temp"
        ):
            caps |= LIGHT_CAP_COLOR_TEMP | LIGHT_CAP_BRIGHTNESS
        if has_color_attr or color_mode in _LIGHT_COLOR_MODES:
            caps |= LIGHT_CAP_COLOR | LIGHT_CAP_BRIGHTNESS
        if caps == 0:
            caps = LIGHT_CAP_BRIGHTNESS

    if (caps & LIGHT_CAP_COLOR) and (
        color_mode in _LIGHT_COLOR_MODES
        or (not color_mode and has_color_attr)
    ):
        caps |= LIGHT_CAP_MODE_COLOR

    if not (caps & LIGHT_CAP_COLOR_TEMP):
        return (caps, 0, 0)

    min_f = _safe_finite_float(attrs.get("min_color_temp_kelvin"))
    max_f = _safe_finite_float(attrs.get("max_color_temp_kelvin"))
    min_k = (
        max(_MIN_KELVIN_BOUND, min(_MAX_KELVIN_BOUND, round(min_f)))
        if min_f is not None
        else _DEFAULT_MIN_KELVIN
    )
    max_k = (
        max(_MIN_KELVIN_BOUND, min(_MAX_KELVIN_BOUND, round(max_f)))
        if max_f is not None
        else _DEFAULT_MAX_KELVIN
    )
    if min_k >= max_k:
        min_k, max_k = _DEFAULT_MIN_KELVIN, _DEFAULT_MAX_KELVIN
    return (caps, min_k, max_k)


def _compute_cover_caps(attrs: dict[str, Any]) -> int:
    """Compute capability bitmask for a `cover` entity."""
    if "supported_features" not in attrs:
        return COVER_CAP_POSITION | COVER_CAP_STOP
    sf = int(attrs.get("supported_features") or 0)
    caps = 0
    if bool(sf & CoverEntityFeature.SET_POSITION) or attrs.get("current_position") is not None:
        caps |= COVER_CAP_POSITION
    if bool(sf & CoverEntityFeature.STOP):
        caps |= COVER_CAP_STOP
    return caps


def _compute_fan_caps(attrs: dict[str, Any]) -> int:
    """Compute capability bitmask for a `fan` entity."""
    if "supported_features" not in attrs:
        return FAN_CAP_SPEED
    sf = int(attrs.get("supported_features") or 0)
    if bool(sf & FanEntityFeature.SET_SPEED) or attrs.get("percentage") is not None:
        return FAN_CAP_SPEED
    return 0


def compute_entity_caps(state_obj: State) -> tuple[int, int, int]:
    """Return `(caps, min_kelvin, max_kelvin)` for Area Control slider domains."""
    domain = state_obj.domain
    attrs = state_obj.attributes
    if domain == "light":
        return _compute_light_caps(attrs)
    if domain == "cover":
        return (_compute_cover_caps(attrs), 0, 0)
    if domain == "fan":
        return (_compute_fan_caps(attrs), 0, 0)
    return (0, 0, 0)


def get_entity_level(state_obj: State) -> int:
    """Return `0..100` for level-capable entities (`light`, `cover`, `fan`) or `-1` otherwise."""
    domain = state_obj.domain
    if domain not in SLIDER_CAPABLE_DOMAINS:
        return -1

    caps, _, _ = compute_entity_caps(state_obj)
    attrs = state_obj.attributes
    is_active = state_obj.state in (STATE_ON, STATE_OPEN)

    if domain == "cover":
        if not (caps & COVER_CAP_POSITION):
            return -1
        pos_f = _safe_finite_float(attrs.get("current_position"))
        return (
            max(0, min(100, round(pos_f)))
            if pos_f is not None
            else (100 if state_obj.state == STATE_OPEN else 0)
        )

    if domain == "light":
        if not (caps & LIGHT_CAP_BRIGHTNESS):
            return -1
        if not is_active:
            return 0
        bri_f = _safe_finite_float(attrs.get("brightness"))
        return (
            max(1, min(100, round((bri_f / 255.0) * 100)))
            if bri_f is not None
            else 100
        )

    if not (caps & FAN_CAP_SPEED):
        return -1
    if not is_active:
        return 0
    pct_f = _safe_finite_float(attrs.get("percentage"))
    return max(1, min(100, round(pct_f))) if pct_f is not None else 100


def _clamp_rgb_byte(val: float) -> int:
    return max(0, min(255, round(val)))


def _rgb_seq_to_hex(raw: object) -> str:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)) or len(raw) < 3:
        return ""
    r_f = _safe_finite_float(raw[0])
    g_f = _safe_finite_float(raw[1])
    b_f = _safe_finite_float(raw[2])
    if r_f is None or g_f is None or b_f is None:
        return ""
    r = _clamp_rgb_byte(r_f)
    g = _clamp_rgb_byte(g_f)
    b = _clamp_rgb_byte(b_f)
    if (r | g | b) == 0:
        return ""
    return f"#{r:02X}{g:02X}{b:02X}"


def _extract_light_color_hex(attrs: dict[str, Any]) -> str:
    if hex_rgb := _rgb_seq_to_hex(attrs.get("rgb_color")):
        return hex_rgb

    hs_raw = attrs.get("hs_color")
    if isinstance(hs_raw, Sequence) and not isinstance(hs_raw, (str, bytes)) and len(hs_raw) >= 2:
        h_f = _safe_finite_float(hs_raw[0])
        s_f = _safe_finite_float(hs_raw[1])
        if h_f is not None and s_f is not None:
            r_u, g_u, b_u = colorsys.hsv_to_rgb(
                (h_f % 360.0) / 360.0,
                max(0.0, min(100.0, s_f)) / 100.0,
                1.0,
            )
            return _rgb_seq_to_hex((r_u * 255.0, g_u * 255.0, b_u * 255.0))

    for key in ("rgbw_color", "rgbww_color"):
        if hex_rgb := _rgb_seq_to_hex(attrs.get(key)):
            return hex_rgb

    xy_raw = attrs.get("xy_color")
    if isinstance(xy_raw, Sequence) and not isinstance(xy_raw, (str, bytes)) and len(xy_raw) >= 2:
        x_f = _safe_finite_float(xy_raw[0])
        y_f = _safe_finite_float(xy_raw[1])
        if x_f is not None and y_f is not None and y_f > 0.0:
            return _rgb_seq_to_hex(color_xy_to_RGB(x_f, y_f))

    return ""


def get_light_color_state(state_obj: State) -> tuple[str, int | None]:
    """Return `(color_hex, kelvin)` for an active `light` entity, or `("", None)`."""
    if state_obj.domain != "light" or state_obj.state != STATE_ON:
        return ("", None)
    attrs = state_obj.attributes
    k_f = _safe_finite_float(attrs.get("color_temp_kelvin"))
    kelvin = round(k_f) if k_f is not None and k_f >= 1000.0 else None
    if str(attrs.get("color_mode") or "").lower() == "color_temp":
        return ("", kelvin)
    return (_extract_light_color_hex(attrs), kelvin)


def base_entity_display_name(state_obj: State, area_name: str = "") -> str:
    """Return the stable, state-independent display name for an Area entity."""
    friendly = resolve_entity_display_name(None, state_obj.entity_id, state_obj)
    if area_name and friendly.lower().startswith(area_name.lower() + " "):
        friendly = friendly[len(area_name) + 1 :].strip() or friendly
    return friendly


def format_entity_slot_name(state_obj: State, area_name: str = "") -> str:
    """Format a compact, informative slot label for ESPHome display cards."""
    friendly = base_entity_display_name(state_obj, area_name)

    domain = state_obj.domain
    level = get_entity_level(state_obj)

    if (
        (domain in ("light", "fan") and state_obj.state == STATE_ON and level >= 0)
        or (domain == "cover" and level >= 0)
    ):
        return f"{friendly} ({level}%)"
    if domain == "climate":
        temp_f = _safe_finite_float(state_obj.attributes.get("temperature"))
        if temp_f is None:
            temp_f = _safe_finite_float(state_obj.attributes.get("current_temperature"))
        return f"{friendly} ({round(temp_f)}°)" if temp_f is not None else friendly
    if domain == "media_player":
        return f"Speaker: {friendly}"
    if domain == "alarm_control_panel":
        return f"Alarm: {state_obj.state.replace('_', ' ').title()}"
    return friendly


def extract_climate_temps(state_obj: State) -> tuple[int | float | None, float | None]:
    """Extract target setpoint (or `target_temp_low`/`high` midpoint) and current temperature."""
    tgt_out: int | float | None = None
    cur_out: float | None = None
    tgt_f = _safe_finite_float(state_obj.attributes.get("temperature"))
    if tgt_f is not None:
        val_f = round(tgt_f, 1)
        tgt_out = int(val_f) if val_f.is_integer() else val_f
    else:
        low_f = _safe_finite_float(state_obj.attributes.get("target_temp_low"))
        high_f = _safe_finite_float(state_obj.attributes.get("target_temp_high"))
        if low_f is not None and high_f is not None:
            mid_f = round((low_f + high_f) / 2.0, 1)
            tgt_out = int(mid_f) if mid_f.is_integer() else mid_f
        elif low_f is not None:
            val_f = round(low_f, 1)
            tgt_out = int(val_f) if val_f.is_integer() else val_f
    cur_f = _safe_finite_float(state_obj.attributes.get("current_temperature"))
    if cur_f is not None:
        cur_out = round(cur_f, 1)
    return tgt_out, cur_out


def compute_alarm_caps(state_obj: State | None) -> int:
    """Compute Protocol v1 `alarm_caps` u16 bitmask from an `alarm_control_panel` state."""
    if state_obj is None:
        return 0
    attrs = state_obj.attributes
    caps = 0
    code_fmt = str(attrs.get("code_format") or "").strip().lower()
    if code_fmt == "number":
        caps |= 0x01
        if bool(attrs.get("code_arm_required", False)):
            caps |= 0x02
    sf = int(attrs.get("supported_features", 0) or 0)
    if bool(sf & AlarmControlPanelEntityFeature.ARM_HOME) or sf == 0:
        caps |= 0x04
    if bool(sf & AlarmControlPanelEntityFeature.ARM_AWAY) or sf == 0:
        caps |= 0x08
    if bool(sf & AlarmControlPanelEntityFeature.ARM_NIGHT):
        caps |= 0x10
    if bool(sf & AlarmControlPanelEntityFeature.ARM_VACATION):
        caps |= 0x20
    return caps


def compute_climate_caps(state_obj: State | None) -> int:
    """Compute Protocol v1 `climate_caps` u16 bitmask from a `climate` state."""
    if state_obj is None:
        return 0
    attrs = state_obj.attributes
    hvac_modes = {str(m).lower() for m in (attrs.get("hvac_modes") or ())}
    sf = int(attrs.get("supported_features", 0) or 0)
    caps = 0
    for mode_tok, flag in (
        ("off", 0x01),
        ("heat", 0x02),
        ("cool", 0x04),
        ("fan_only", 0x10),
        ("dry", 0x20),
    ):
        if mode_tok in hvac_modes:
            caps |= flag
    if "heat_cool" in hvac_modes or "auto" in hvac_modes:
        caps |= 0x08
    if (
        bool(sf & ClimateEntityFeature.TARGET_TEMPERATURE)
        or bool(sf & ClimateEntityFeature.TARGET_TEMPERATURE_RANGE)
        or attrs.get("temperature") is not None
        or attrs.get("target_temp_low") is not None
    ):
        caps |= 0x40
    if str(attrs.get("temperature_unit") or "").upper().endswith("C"):
        caps |= 0x80
    return caps


def compute_vacuum_caps(state_obj: State | None) -> int:
    """Compute Protocol v1 `vacuum_caps` u16 bitmask from a `vacuum` state."""
    if state_obj is None:
        return 0
    sf = int(state_obj.attributes.get("supported_features", 0) or 0)
    if sf == 0:
        return 0x0B
    caps = 0
    if bool(sf & VacuumEntityFeature.START) or bool(sf & VacuumEntityFeature.TURN_ON):
        caps |= 0x01
    if bool(sf & VacuumEntityFeature.PAUSE):
        caps |= 0x02
    if bool(sf & VacuumEntityFeature.STOP) or bool(sf & VacuumEntityFeature.TURN_OFF):
        caps |= 0x04
    if bool(sf & VacuumEntityFeature.RETURN_HOME):
        caps |= 0x08
    if bool(sf & VacuumEntityFeature.CLEAN_SPOT):
        caps |= 0x10
    if bool(sf & VacuumEntityFeature.LOCATE):
        caps |= 0x20
    return caps


def get_home_alarms_summary(
    hass: HomeAssistant,
    configured_alarm_entities: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Return explicitly configured Home Hub `alarm_control_panel` summaries (up to 8)."""
    if not configured_alarm_entities or isinstance(configured_alarm_entities, (str, bytes)):
        return []
    idx = get_area_state_index(hass)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    limit = PROTOCOL_LIMITS["alarms_panels_max"]
    seen: set[str] = set()
    alarms: list[dict[str, Any]] = []
    for raw_eid in configured_alarm_entities:
        clean_alarm = str(raw_eid or "").strip()
        if not clean_alarm or clean_alarm in seen:
            continue
        seen.add(clean_alarm)
        if len(alarms) >= limit:
            break
        state_obj = hass.states.get(clean_alarm)
        if state_obj is None:
            continue
        area_id = (
            (idx.resolve_entity_area_id(state_obj.entity_id) or "")
            if idx.started
            else (
                resolve_entity_area_id(
                    hass, state_obj.entity_id, ent_reg=ent_reg, dev_reg=dev_reg
                )
                or ""
            )
        )
        alarms.append(
            {
                "entity_id": state_obj.entity_id,
                "state": ha_value(state_obj.state),
                "name": resolve_entity_display_name(
                    hass,
                    state_obj.entity_id,
                    state_obj,
                    ent_reg.async_get(state_obj.entity_id),
                    fallback="Home Alarm",
                ),
                "area_id": area_id,
                "supported_features": int(
                    state_obj.attributes.get("supported_features") or 0
                ),
                "code_arm_required": bool(
                    state_obj.attributes.get("code_arm_required", False)
                ),
                "alarm_caps": compute_alarm_caps(state_obj),
            }
        )
    return alarms


def find_area_media_entities(
    hass: HomeAssistant, area_id: str | None, local_speaker: str
) -> dict[str, str]:
    """Discover the primary Music Assistant speaker and TV/remote entity inside an Area."""
    result = {"speaker": "", "remote": ""}
    if not area_id:
        return result

    idx = get_area_state_index(hass)
    ent_reg = er.async_get(hass)
    for state_obj in sorted(
        idx.entities_in_area(area_id, ("media_player",)), key=lambda s: s.entity_id
    ):
        if state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            continue
        if state_obj.entity_id == local_speaker:
            continue
        if is_music_assistant_player(hass, state_obj) and not result["speaker"]:
            result["speaker"] = state_obj.entity_id
        dev_class = str(state_obj.attributes.get("device_class") or "").lower()
        reg_ent = ent_reg.async_get(state_obj.entity_id)
        if (
            dev_class == "tv"
            and not result["remote"]
            and not (reg_ent is not None and is_ma_non_speaker_entity(hass, reg_ent))
        ):
            result["remote"] = state_obj.entity_id

    for state_obj in sorted(
        idx.entities_in_area(area_id, ("remote",)), key=lambda s: s.entity_id
    ):
        if state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            continue
        result["remote"] = state_obj.entity_id
        break

    return result
