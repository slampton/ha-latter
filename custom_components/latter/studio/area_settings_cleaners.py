"""Pure-stdlib Area fusion, illuminance, climate, pinned-entity, and BLE backup settings cleaners."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import Any
import uuid

from ..const import (
    DEFAULT_AREA_BRIGHT_LUX,
    DEFAULT_AREA_DARK_LUX,
)
from ..presence.ble_math import (
    normalize_ble_area_signatures,
    normalize_ble_scanner_offsets,
)
from .cleaner_types import (
    _AREA_PINNED_DOMAINS,
    _MAX_AREA_ID_LEN,
    _MAX_BACKUP_AREAS,
    _MAX_ENTITY_ID_LEN,
    _MAX_SCANNER_OFFSETS,
    FUSION_MODES,
    FUSION_THRESHOLD_MAX,
    FUSION_THRESHOLD_MIN,
    ILLUMINANCE_BRIGHT_LUX_MAX,
    ILLUMINANCE_BRIGHT_LUX_MIN,
    ILLUMINANCE_DARK_LUX_MAX,
    ILLUMINANCE_DARK_LUX_MIN,
    MAX_AREA_PINNED_ENTITIES,
    AreaClimateConfigDict,
    AreaFusionConfigDict,
    AreaIlluminanceConfigDict,
    SettingsScopeError,
    _clean_entity_id_list,
    _text,
    clean_entity_id,
)


def _seed_area_fusion_current(current: Mapping[str, object]) -> AreaFusionConfigDict:
    out: AreaFusionConfigDict = {}
    if isinstance(raw_mode := current.get("mode"), str):
        out["mode"] = raw_mode
    raw_pct = current.get("threshold_pct")
    if isinstance(raw_pct, int) and not isinstance(raw_pct, bool):
        out["threshold_pct"] = int(raw_pct)
    if isinstance(raw_sensors := current.get("sensors"), list):
        out["sensors"] = [str(s) for s in raw_sensors if isinstance(s, str)]
    return out


def clean_area_fusion(
    current: Mapping[str, object], update: Mapping[str, object], allowed_sensors: set[str]
) -> AreaFusionConfigDict:
    """Return one Area's fusion settings after a Studio change (`area_fusion_config[<area_id>]`)."""
    out = _seed_area_fusion_current(current)
    if "mode" in update:
        mode = _text(update["mode"]).lower()
        if mode not in FUSION_MODES:
            raise SettingsScopeError(f"Unknown fusion mode: {mode or '(empty)'}")
        out["mode"] = mode
    if "threshold_pct" in update:
        raw_pct = update["threshold_pct"]
        if isinstance(raw_pct, bool) or not isinstance(raw_pct, (int, float, str)):
            raise SettingsScopeError("The occupancy threshold must be a whole percent")
        try:
            pct = int(raw_pct)
        except (TypeError, ValueError):
            raise SettingsScopeError("The occupancy threshold must be a whole percent") from None
        out["threshold_pct"] = max(FUSION_THRESHOLD_MIN, min(FUSION_THRESHOLD_MAX, pct))
    if "sensors" in update:
        raw_sensors = update["sensors"]
        if not isinstance(raw_sensors, (list, tuple)):
            raise SettingsScopeError("sensors must be a list of entity IDs")
        sensors: list[str] = []
        for item in raw_sensors:
            ent = _text(item)
            if ent and ent not in sensors:
                sensors.append(ent)
        if unknown := [s for s in sensors if s not in allowed_sensors]:
            raise SettingsScopeError(f"Not a sensor of this Area: {', '.join(unknown)}")
        out["sensors"] = sensors
    return out


def _seed_existing_lux(raw: object, lo: float, hi: float) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return max(lo, min(hi, val)) if math.isfinite(val) else None


def _parse_updated_lux(
    raw: object, *, label: str, bounds: tuple[float, float], range_msg: str, ndigits: int
) -> float:
    lo, hi = bounds
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise SettingsScopeError(f"{label} must be a number")
    try:
        val = float(raw)
    except (TypeError, ValueError):
        raise SettingsScopeError(f"{label} must be a number") from None
    if not math.isfinite(val):
        raise SettingsScopeError(f"{label} must be a finite number")
    if val < lo or val > hi:
        raise SettingsScopeError(range_msg)
    return round(val, ndigits)


def sanitize_sensor_bounds(raw: object) -> dict[str, dict[str, float]]:
    """Sanitize a per-entity `{dark_lux, bright_lux}` ambient light calibration map."""
    if not isinstance(raw, Mapping):
        return {}
    bounds: dict[str, dict[str, float]] = {}
    for raw_eid, raw_pair in raw.items():
        eid = clean_entity_id(raw_eid, ("sensor",), strict=False, label="sensor_bounds")
        if not eid or not isinstance(raw_pair, Mapping):
            continue
        d_val = _seed_existing_lux(
            raw_pair.get("dark_lux"), ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX
        )
        b_val = _seed_existing_lux(
            raw_pair.get("bright_lux"), ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX
        )
        if d_val is None or b_val is None:
            continue
        bounds[eid] = {
            "dark_lux": round(d_val, 2),
            "bright_lux": round(max(d_val + 1.0, b_val), 1),
        }
    return bounds


def _seed_area_illuminance_current(
    current: Mapping[str, object],
) -> tuple[AreaIlluminanceConfigDict, str, dict[str, dict[str, float]]]:
    out: AreaIlluminanceConfigDict = {}
    prev_ent = ""
    if isinstance(current.get("entity_id"), str):
        prev_ent = _text(current["entity_id"])
        out["entity_id"] = prev_ent
    if (cur_d := _seed_existing_lux(current.get("dark_lux"), ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX)) is not None:
        out["dark_lux"] = cur_d
    if (cur_b := _seed_existing_lux(current.get("bright_lux"), ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX)) is not None:
        out["bright_lux"] = cur_b
    if isinstance(current.get("calibrated_entity_id"), str):
        cal_eid = clean_entity_id(
            current["calibrated_entity_id"],
            ("sensor",),
            strict=False,
            label="calibrated_entity_id",
        )
        if cal_eid:
            out["calibrated_entity_id"] = cal_eid
    sensor_bounds = sanitize_sensor_bounds(current.get("sensor_bounds"))
    if sensor_bounds:
        out["sensor_bounds"] = sensor_bounds
    return out, prev_ent, sensor_bounds


def clean_area_illuminance(
    current: Mapping[str, object], update: Mapping[str, object], allowed_sensors: set[str]
) -> AreaIlluminanceConfigDict:
    """Return one Area's ambient light calibration after a Studio change (`area_illuminance_config[<area_id>]`)."""
    out, prev_ent, sensor_bounds = _seed_area_illuminance_current(current)
    has_manual_bounds = "dark_lux" in update or "bright_lux" in update

    if "entity_id" in update:
        ent = _text(update["entity_id"])
        if ent in ("", "auto"):
            out["entity_id"] = "auto"
        elif ent in ("average", "disabled") or ent in allowed_sensors:
            out["entity_id"] = ent
        else:
            raise SettingsScopeError(f"Not an illuminance sensor: {ent}")
        new_ent = out["entity_id"]
        if (
            not has_manual_bounds
            and bool(clean_entity_id(new_ent, ("sensor",), strict=False, label="entity_id"))
            and new_ent != prev_ent
        ):
            if new_ent in sensor_bounds:
                out["dark_lux"] = sensor_bounds[new_ent]["dark_lux"]
                out["bright_lux"] = sensor_bounds[new_ent]["bright_lux"]
                out["calibrated_entity_id"] = new_ent
            else:
                out["dark_lux"] = DEFAULT_AREA_DARK_LUX
                out["bright_lux"] = DEFAULT_AREA_BRIGHT_LUX
                out["calibrated_entity_id"] = ""

    if "dark_lux" in update:
        out["dark_lux"] = _parse_updated_lux(
            update["dark_lux"],
            label="Dark lux",
            bounds=(ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX),
            range_msg="Dark lux must be between 0 and 500 lx",
            ndigits=2,
        )
    if "bright_lux" in update:
        out["bright_lux"] = _parse_updated_lux(
            update["bright_lux"],
            label="Bright lux",
            bounds=(ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX),
            range_msg="Bright lux must be between 1 and 100000 lx",
            ndigits=1,
        )

    dark_eff = float(out.get("dark_lux", DEFAULT_AREA_DARK_LUX))
    bright_eff = float(out.get("bright_lux", DEFAULT_AREA_BRIGHT_LUX))
    if has_manual_bounds and bright_eff <= dark_eff:
        raise SettingsScopeError("Bright lux must be greater than dark lux")
    if bright_eff < dark_eff + 1.0:
        bright_eff = round(min(ILLUMINANCE_BRIGHT_LUX_MAX, dark_eff + 1.0), 1)
        out["bright_lux"] = bright_eff

    eff_ent = str(out.get("entity_id") or "")
    if has_manual_bounds:
        eff_sensor = clean_entity_id(eff_ent, ("sensor",), strict=False, label="entity_id")
        target_bound_eid = (
            eff_sensor
            if eff_sensor
            else (
                clean_entity_id(
                    out.get("calibrated_entity_id"),
                    ("sensor",),
                    strict=False,
                    label="calibrated_entity_id",
                )
                if eff_ent in ("", "auto")
                else ""
            )
        )
        if target_bound_eid:
            sensor_bounds[target_bound_eid] = {
                "dark_lux": round(dark_eff, 2),
                "bright_lux": round(bright_eff, 1),
            }
            out["sensor_bounds"] = sensor_bounds
            out["calibrated_entity_id"] = target_bound_eid
    return out


def clean_area_climate(
    current: Mapping[str, object],
    update: Mapping[str, object],
    allowed_temperature_sensors: set[str],
    allowed_humidity_sensors: set[str],
) -> AreaClimateConfigDict:
    """Return one Area's temperature/humidity sensor override after a Studio change."""
    out: AreaClimateConfigDict = {
        "temperature_entity": _text(current.get("temperature_entity")) or "auto",
        "humidity_entity": _text(current.get("humidity_entity")) or "auto",
    }
    for key, allowed, label in (
        ("temperature_entity", allowed_temperature_sensors, "temperature sensor"),
        ("humidity_entity", allowed_humidity_sensors, "humidity sensor"),
    ):
        if key not in update:
            continue
        ent = _text(update[key])[:_MAX_ENTITY_ID_LEN]
        if ent in ("", "auto"):
            out[key] = "auto"  # type: ignore[literal-required]
        elif ent == "disabled" or ent in allowed:
            out[key] = ent  # type: ignore[literal-required]
        else:
            raise SettingsScopeError(f"Not a {label}: {ent}")
    return out


def _clean_area_pinned_entities(
    raw: object, *, strict: bool = False
) -> dict[str, list[str]]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("area_pinned_entities must be a mapping")
        return {}
    if strict and len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_pinned_entities supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, list[str]] = {}
    items = raw.items() if strict else list(raw.items())[:_MAX_BACKUP_AREAS]
    for raw_area, raw_ents in items:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id:
            continue
        cleaned = _clean_entity_id_list(
            raw_ents,
            _AREA_PINNED_DOMAINS,
            MAX_AREA_PINNED_ENTITIES,
            strict=strict,
            label=f"area_pinned_entities[{area_id}]",
        )
        if cleaned:
            out[area_id] = cleaned
    return out


def _clean_ble_scanner_offsets(raw: object) -> dict[str, float]:
    try:
        return normalize_ble_scanner_offsets(
            raw,
            max_entries=_MAX_SCANNER_OFFSETS,
            max_key_len=_MAX_ENTITY_ID_LEN,
            strict=True,
        )
    except ValueError as err:
        raise SettingsScopeError(str(err)) from None


def _clean_ble_area_signatures(raw: object) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("ble_area_signatures must be a mapping")
    return normalize_ble_area_signatures(
        raw,
        max_areas=_MAX_BACKUP_AREAS,
        max_area_id_len=_MAX_AREA_ID_LEN,
    )


def _clean_backup_area_fusion_config(raw: object) -> dict[str, AreaFusionConfigDict]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("area_fusion_config must be a mapping")
    if len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_fusion_config supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, AreaFusionConfigDict] = {}
    for raw_area, raw_cfg in raw.items():
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        raw_sensors = raw_cfg.get("sensors")
        sensor_list = (
            [_text(s)[:_MAX_ENTITY_ID_LEN] for s in raw_sensors if _text(s)]
            if isinstance(raw_sensors, list)
            else []
        )
        out[area_id] = clean_area_fusion(
            {},
            {
                k: raw_cfg[k]
                for k in ("mode", "threshold_pct", "sensors")
                if k in raw_cfg
            },
            set(sensor_list),
        )
    return out


def _clean_backup_area_illuminance_config(
    raw: object,
) -> dict[str, AreaIlluminanceConfigDict]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("area_illuminance_config must be a mapping")
    if len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_illuminance_config supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, AreaIlluminanceConfigDict] = {}
    for raw_area, raw_cfg in raw.items():
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        ent = _text(raw_cfg.get("entity_id"))[:_MAX_ENTITY_ID_LEN]
        allowed = (
            {ent} if ent and ent not in ("auto", "average", "disabled") else set()
        )
        seed: dict[str, object] = {}
        if "calibrated_entity_id" in raw_cfg:
            seed["calibrated_entity_id"] = raw_cfg["calibrated_entity_id"]
        if "sensor_bounds" in raw_cfg:
            seed["sensor_bounds"] = raw_cfg["sensor_bounds"]
        out[area_id] = clean_area_illuminance(
            seed,
            {k: raw_cfg[k] for k in ("entity_id", "dark_lux", "bright_lux") if k in raw_cfg},
            allowed,
        )
    return out


def _clean_backup_area_climate_config(
    raw: object,
) -> dict[str, AreaClimateConfigDict]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("area_climate_config must be a mapping")
    if len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_climate_config supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, AreaClimateConfigDict] = {}
    for raw_area, raw_cfg in raw.items():
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        t_ent = _text(raw_cfg.get("temperature_entity"))[:_MAX_ENTITY_ID_LEN]
        h_ent = _text(raw_cfg.get("humidity_entity"))[:_MAX_ENTITY_ID_LEN]
        allowed_t = (
            {t_ent}
            if t_ent
            and t_ent not in ("auto", "disabled")
            and clean_entity_id(t_ent, ("sensor",), strict=False, label="temperature_entity")
            else set()
        )
        allowed_h = (
            {h_ent}
            if h_ent
            and h_ent not in ("auto", "disabled")
            and clean_entity_id(h_ent, ("sensor",), strict=False, label="humidity_entity")
            else set()
        )
        out[area_id] = clean_area_climate(
            {},
            {
                k: raw_cfg[k]
                for k in ("temperature_entity", "humidity_entity")
                if k in raw_cfg
            },
            allowed_t,
            allowed_h,
        )
    return out


def _clean_system_ble_uuid(raw: object) -> str:
    raw_str = _text(raw)
    if not raw_str:
        return ""
    try:
        return str(uuid.UUID(raw_str)).upper()
    except ValueError as err:
        raise SettingsScopeError(f"Invalid system_ble_uuid: {err}") from None
