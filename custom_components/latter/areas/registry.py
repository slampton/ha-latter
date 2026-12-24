"""Area name/icon matching, AreaStateIndex helpers, `D-075` illuminance calibration, and active/person Area resolution."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import math
import re
from statistics import median
import time
from typing import Any, Final

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, EntityCategory
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from ..const import (
    AMBIENT_LIGHT_DEADBAND_PCT,
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_DEFAULT_AREA,
    CONF_ESPHOME_DEVICE_ID,
    DEFAULT_AREA_BRIGHT_LUX,
    DEFAULT_AREA_DARK_LUX,
    DOMAIN,
    SUBENTRY_DEVICE,
)
from ..hub_registry import (
    get_area_state_index,
    get_domain_data,
    iter_coordinators,
    peek_global_config,
    resolve_entity_display_name,
)
from ..identity import resolve_bound_esphome_device_id

DEFAULT_UNMATCHED_AREA_ICON: Final = "mdi:map-marker"

_NON_AREA_LOOKUP_TOKENS: Final[frozenset[str]] = frozenset(
    {"unknown", "unavailable", "not_home", "away", "none", ""}
)
_MIN_REPORTED_LUX: Final = 0.05
_MAX_CLAMPED_LUX: Final = 100000.0
_DECIMAL_LUX_CEILING: Final = 10.0
_MAX_DARK_LUX: Final = 500.0
_MAX_BRIGHT_LUX: Final = 100000.0
_ILLUMINANCE_UNITS: Final[frozenset[str]] = frozenset({"lx", "lux", "fc"})

_CAMEL_SPLIT_RE: Final = re.compile(r"([a-z0-9])([A-Z])")
_AREA_ARCHETYPE_PATTERNS: Final[tuple[tuple[re.Pattern[str], str], ...]] = tuple(
    (re.compile(pat, re.IGNORECASE), icon)
    for pat, icon in (
        (r"\b(?:kitchen\w*|pantry|kitchenette)\b", "mdi:countertop"),
        (r"\b(?:dining|breakfast)\b", "mdi:silverware-fork-knife"),
        (r"\b(?:nursery|baby|crib)\b", "mdi:baby-carriage"),
        (r"\b(?:kids?|child\w*|play\w*)\b", "mdi:teddy-bear"),
        (r"\b(?:bath\w*|shower\w*|powder|rest\w*|lavatory|toilet|ensuite)\b", "mdi:shower"),
        (r"\b(?:laundry|utility|mud\w*)\b", "mdi:washing-machine"),
        (r"\b(?:office|study|library|desk\w*)\b", "mdi:desk"),
        (r"\b(?:media|theat(?:er|re)|cinema|tv)\b", "mdi:television"),
        (r"\b(?:gam(?:e|es|ing)|arcade)\b", "mdi:gamepad-variant"),
        (r"\b(?:gym\w*|fitness|workout|yoga|exercise)\b", "mdi:dumbbell"),
        (r"\b(?:garage|carport)\b", "mdi:garage"),
        (r"\b(?:workshop|tools?|craft\w*)\b", "mdi:tools"),
        (r"\b(?:closet|wardrobe|dressing)\b", "mdi:wardrobe"),
        (r"\b(?:pool\w*|spa|hot\s*tub|jacuzzi)\b", "mdi:pool"),
        (r"\b(?:patio|deck|porch|balcony|terrace|lanai|veranda)\b", "mdi:balcony"),
        (r"\b(?:garden\w*|yard|lawn|outdoor\w*|backyard|courtyard)\b", "mdi:tree"),
        (r"\b(?:attic|loft)\b", "mdi:home-roof"),
        (r"\b(?:basement|cellar)\b", "mdi:stairs-down"),
        (r"\b(?:stairs?|stairwell|staircase)\b", "mdi:stairs"),
        (r"\b(?:hall\w*|corridor|landing|passage\w*)\b", "mdi:transit-connection-horizontal"),
        (r"\b(?:entry\w*|entrance|foyer|vestibule|front)\b", "mdi:door-open"),
        (r"\b(?:studio|music)\b", "mdi:speaker"),
        (r"\b(?:living|family|great|den|lounge|parlor|sitting)\b", "mdi:sofa"),
        (r"\b(?:primary|master|guest|bed\w*|bunk|dorm\w*)\b", "mdi:bed-king"),
    )
)


def resolve_entity_area_id(
    hass: HomeAssistant,
    entity_id: str,
    *,
    ent_reg: er.EntityRegistry | None = None,
    dev_reg: dr.DeviceRegistry | None = None,
) -> str | None:
    """Resolve the Home Assistant `area_id` for an entity (directly or via its parent device)."""
    if ent_reg is None and dev_reg is None:
        return get_area_state_index(hass).resolve_entity_area_id(entity_id)
    if ent_reg is None:
        ent_reg = er.async_get(hass)

    entry = ent_reg.async_get(entity_id)
    if entry is None:
        return None
    if entry.area_id:
        return str(entry.area_id)
    if entry.device_id:
        if dev_reg is None:
            dev_reg = dr.async_get(hass)
        device = dev_reg.async_get(entry.device_id)
        if device and device.area_id:
            return str(device.area_id)
    return None


def latter_bound_esphome_device_ids(hass: HomeAssistant) -> set[str]:
    """Return all Device Registry IDs belonging to Latter or its bound ESPHome devices."""
    idx = get_area_state_index(hass)
    domain_data = get_domain_data(hass)
    if (
        idx.started
        and domain_data.bound_esphome_ids_cache is not None
        and domain_data.bound_esphome_ids_cache_rev == idx.registry_rev
    ):
        return set(domain_data.bound_esphome_ids_cache)

    out: set[str] = set()
    dev_reg = dr.async_get(hass)
    for entry in hass.config_entries.async_entries(DOMAIN):
        for child_dev in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
            out.add(child_dev.id)
        for sub in entry.subentries.values():
            if sub.subentry_type != SUBENTRY_DEVICE:
                continue
            dev_id = resolve_bound_esphome_device_id(
                hass,
                str(sub.data.get(CONF_ESPHOME_DEVICE_ID) or "") or None,
                str(sub.data.get("mac") or "") or None,
            )
            if dev_id:
                out.add(dev_id)
    if idx.started:
        domain_data.bound_esphome_ids_cache = set(out)
        domain_data.bound_esphome_ids_cache_rev = idx.registry_rev
    return out


def apply_ha_display_precision(
    entry: er.RegistryEntry | None, raw_val: float, default_precision: int = 0
) -> int | float:
    """Format a numeric sensor value using Home Assistant's Entity Registry `display_precision`."""
    prec: int | None = None
    if entry is not None and isinstance(entry.options, Mapping):
        sensor_opts = entry.options.get("sensor")
        if isinstance(sensor_opts, Mapping):
            if sensor_opts.get("display_precision") is not None:
                prec = int(sensor_opts["display_precision"])
            elif sensor_opts.get("suggested_display_precision") is not None:
                prec = int(sensor_opts["suggested_display_precision"])
    if prec is None:
        prec = default_precision
    if prec <= 0:
        return round(raw_val)
    return round(raw_val, prec)


def match_area_by_name_or_id(hass: HomeAssistant, raw_value: str) -> str | None:
    """Match an Area name, slug, or `area_id` to a valid HA `area_id` (exact match only)."""
    val = raw_value.strip()
    if val.lower() in _NON_AREA_LOOKUP_TOKENS:
        return None

    area_reg = ar.async_get(hass)
    if area_reg.async_get_area(val) is not None:
        return val

    val_low = val.lower()
    val_norm = val_low.replace("_", " ").replace("-", " ").strip()

    for area in area_reg.async_list_areas():
        a_low = area.name.lower()
        a_norm = a_low.replace("_", " ").replace("-", " ").strip()
        if val_low == a_low or val_norm == a_norm or val_low == area.id.lower():
            return str(area.id)

    return None


def infer_area_icon_from_name(area_name: str) -> str:
    """Infer a canonical Material Design icon key from an Area display name."""
    cleaned = _CAMEL_SPLIT_RE.sub(r"\1 \2", str(area_name or ""))
    cleaned = cleaned.replace("_", " ").replace("-", " ").strip()
    if not cleaned:
        return DEFAULT_UNMATCHED_AREA_ICON
    for pat, icon in _AREA_ARCHETYPE_PATTERNS:
        if pat.search(cleaned):
            return icon
    return DEFAULT_UNMATCHED_AREA_ICON


def resolve_area_icon(area_entry: ar.AreaEntry | None) -> str:
    """Return explicit Home Assistant `AreaEntry` icon or inferred archetype icon; empty when unassigned."""
    if area_entry is None:
        return ""
    explicit_icon = getattr(area_entry, "icon", None)
    if isinstance(explicit_icon, str) and explicit_icon.strip():
        return explicit_icon.strip()
    return infer_area_icon_from_name(getattr(area_entry, "name", "") or "")


def normalize_ambient_lux(
    lux: float,
    dark_lux: float = DEFAULT_AREA_DARK_LUX,
    bright_lux: float = DEFAULT_AREA_BRIGHT_LUX,
) -> int:
    """Map an illuminance reading (`lx`) onto a perceptual `0..100` level between `dark_lux` and `bright_lux`."""
    if not math.isfinite(lux):
        return 0
    lo = max(0.0, float(dark_lux)) if math.isfinite(dark_lux) else DEFAULT_AREA_DARK_LUX
    hi = (
        max(lo + 1.0, float(bright_lux))
        if math.isfinite(bright_lux)
        else max(lo + 1.0, DEFAULT_AREA_BRIGHT_LUX)
    )
    above = max(0.0, float(lux) - lo)
    span = max(1.0, hi - lo)
    norm = math.log1p(above) / math.log1p(span)
    return max(0, min(100, round(norm * 100.0)))


def format_ambient_lux(lux: float) -> str:
    """Format a lux reading compactly for Protocol v1 and Studio (`0`, `5.6`, `42`)."""
    if not math.isfinite(lux) or lux < _MIN_REPORTED_LUX:
        return "0"
    clamped = min(_MAX_CLAMPED_LUX, float(lux))
    if clamped < _DECIMAL_LUX_CEILING:
        formatted = f"{clamped:.1f}".rstrip("0").rstrip(".")
        return formatted or "0"
    return str(round(clamped))


def _coerce_finite_lux(raw: object) -> float | None:
    if raw is None or isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None
    try:
        parsed = float(raw)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _sanitize_sensor_bounds(raw: object) -> dict[str, dict[str, float]]:
    """Sanitize a per-entity `{dark_lux, bright_lux}` calibration map."""
    if not isinstance(raw, Mapping):
        return {}
    bounds: dict[str, dict[str, float]] = {}
    for raw_eid, raw_pair in raw.items():
        eid = str(raw_eid or "").strip()
        if not eid.startswith("sensor.") or not isinstance(raw_pair, Mapping):
            continue
        cand_dark = _coerce_finite_lux(raw_pair.get("dark_lux"))
        cand_bright = _coerce_finite_lux(raw_pair.get("bright_lux"))
        if cand_dark is None or cand_bright is None:
            continue
        lo = max(0.0, min(_MAX_DARK_LUX, cand_dark))
        hi = max(lo + 1.0, min(_MAX_BRIGHT_LUX, cand_bright))
        bounds[eid] = {"dark_lux": round(lo, 2), "bright_lux": round(hi, 1)}
    return bounds


def area_illuminance_settings(
    hass: HomeAssistant, area_id: str | None
) -> dict[str, Any]:
    """Return effective ambient light calibration settings for one Area (`D-075`)."""
    entity_id = "auto"
    dark_lux = float(DEFAULT_AREA_DARK_LUX)
    bright_lux = float(DEFAULT_AREA_BRIGHT_LUX)
    calibrated_entity_id = ""
    sensor_bounds: dict[str, dict[str, float]] = {}
    if area_id:
        global_cfg = peek_global_config(hass)
        raw_map = (
            global_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG)
            if isinstance(global_cfg, Mapping)
            else None
        )
        entry = raw_map.get(area_id) if isinstance(raw_map, Mapping) else None
        if isinstance(entry, Mapping):
            raw_ent = str(entry.get("entity_id") or "").strip()
            if raw_ent:
                entity_id = raw_ent
            cand_dark = _coerce_finite_lux(entry.get("dark_lux"))
            if cand_dark is not None:
                dark_lux = max(0.0, min(_MAX_DARK_LUX, cand_dark))
            cand_bright = _coerce_finite_lux(entry.get("bright_lux"))
            if cand_bright is not None:
                bright_lux = max(dark_lux + 1.0, min(_MAX_BRIGHT_LUX, cand_bright))
            raw_cal = str(entry.get("calibrated_entity_id") or "").strip()
            if raw_cal.startswith("sensor."):
                calibrated_entity_id = raw_cal
            sensor_bounds = _sanitize_sensor_bounds(entry.get("sensor_bounds"))
    bright_lux = max(bright_lux, dark_lux + 1.0)
    return {
        "entity_id": entity_id,
        "dark_lux": round(dark_lux, 2),
        "bright_lux": round(bright_lux, 1),
        "calibrated_entity_id": calibrated_entity_id,
        "sensor_bounds": sensor_bounds,
    }


def _parse_illuminance_state(state_obj: State | None) -> float | None:
    """Parse a finite non-negative numeric illuminance value from `state_obj`, or `None`."""
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    val = _coerce_finite_lux(state_obj.state)
    if val is None or val < 0.0:
        return None
    return val


def _is_illuminance_sensor(
    state_obj: State, entry: er.RegistryEntry | None
) -> bool:
    """Return True when `state_obj` is an eligible illuminance sensor (including diagnostic & onboard sensors)."""
    if state_obj.domain != "sensor":
        return False
    if entry is not None and (
        entry.platform == DOMAIN
        or bool(entry.disabled_by)
        or bool(entry.hidden_by)
        or entry.entity_category == EntityCategory.CONFIG
    ):
        return False
    attrs = state_obj.attributes
    dev_class = str(
        attrs.get("device_class")
        or (entry.device_class if entry is not None else "")
        or (entry.original_device_class if entry is not None else "")
        or ""
    ).strip().lower()
    if dev_class == "illuminance":
        return True
    unit = str(attrs.get("unit_of_measurement") or "").strip().lower()
    return unit in _ILLUMINANCE_UNITS


def _build_lux_choice_item(
    hass: HomeAssistant,
    state_obj: State,
    *,
    area_id: str = "",
    area_name: str = "",
    reg_entry: er.RegistryEntry | None = None,
) -> dict[str, Any]:
    lux_val = _parse_illuminance_state(state_obj)
    attrs = state_obj.attributes
    unit = str(attrs.get("unit_of_measurement") or "lx").strip() or "lx"
    has_statistics = (
        str(attrs.get("state_class") or "").strip().lower() == "measurement"
    )
    return {
        "entity_id": state_obj.entity_id,
        "name": resolve_entity_display_name(
            hass, state_obj.entity_id, state_obj, reg_entry
        ),
        "lux": lux_val,
        "lux_display": format_ambient_lux(lux_val) if lux_val is not None else "",
        "unit": unit,
        "has_statistics": has_statistics,
        "area_id": area_id,
        "area_name": area_name,
        "available": lux_val is not None,
    }


def area_illuminance_sensor_choices(
    hass: HomeAssistant,
    area_id: str | None,
) -> list[dict[str, Any]]:
    """Return illuminance (`lx`/`fc`) sensor choices assigned to `area_id` (plus any explicit cross-Area sensor)."""
    if not area_id:
        return []
    idx = get_area_state_index(hass)
    ent_reg = er.async_get(hass)
    area_reg = ar.async_get(hass)
    area_entry = area_reg.async_get_area(area_id)
    area_name = area_entry.name if area_entry is not None else ""
    choices: list[dict[str, Any]] = []
    seen_eids: set[str] = set()
    for state_obj in sorted(
        idx.entities_in_area(area_id, ("sensor",)), key=lambda s: s.entity_id
    ):
        entry = ent_reg.async_get(state_obj.entity_id)
        if not _is_illuminance_sensor(state_obj, entry):
            continue
        seen_eids.add(state_obj.entity_id)
        choices.append(
            _build_lux_choice_item(
                hass,
                state_obj,
                area_id=area_id,
                area_name=area_name,
                reg_entry=entry,
            )
        )

    cfg_ent = str(area_illuminance_settings(hass, area_id)["entity_id"])
    if (
        cfg_ent not in ("auto", "average", "disabled")
        and cfg_ent.startswith("sensor.")
        and cfg_ent not in seen_eids
        and (cfg_st := hass.states.get(cfg_ent)) is not None
    ):
        cfg_aid = idx.resolve_entity_area_id(cfg_ent) or ""
        cfg_area = area_reg.async_get_area(cfg_aid) if cfg_aid else None
        choices.append(
            _build_lux_choice_item(
                hass,
                cfg_st,
                area_id=cfg_aid,
                area_name=cfg_area.name if cfg_area is not None else "",
                reg_entry=ent_reg.async_get(cfg_ent),
            )
        )
    return choices


def all_illuminance_sensor_choices(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return every eligible illuminance sensor across the entire Home Assistant System."""
    idx = get_area_state_index(hass)
    ent_reg = er.async_get(hass)
    area_reg = ar.async_get(hass)
    choices: list[dict[str, Any]] = []
    for state_obj in sorted(idx.states_for_domain("sensor"), key=lambda s: s.entity_id):
        reg_ent = ent_reg.async_get(state_obj.entity_id)
        if not _is_illuminance_sensor(state_obj, reg_ent):
            continue
        aid = idx.resolve_entity_area_id(state_obj.entity_id) or ""
        area_entry = area_reg.async_get_area(aid) if aid else None
        choices.append(
            _build_lux_choice_item(
                hass,
                state_obj,
                area_id=aid,
                area_name=area_entry.name if area_entry is not None else "",
                reg_entry=reg_ent,
            )
        )
    return choices


def get_tracked_illuminance_entity_ids(hass: HomeAssistant) -> set[str]:
    """Return illuminance sensor entity IDs referenced by explicit Area configs or auto/average Areas."""
    tracked: set[str] = set()
    global_cfg = peek_global_config(hass)
    raw_map = (
        global_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG)
        if isinstance(global_cfg, Mapping)
        else None
    )
    skip_auto_areas: set[str] = set()
    if isinstance(raw_map, Mapping):
        for aid, entry in raw_map.items():
            if not isinstance(entry, Mapping):
                continue
            ent = str(entry.get("entity_id") or "").strip()
            if ent.startswith("sensor."):
                tracked.add(ent)
                skip_auto_areas.add(str(aid))
            elif ent == "disabled":
                skip_auto_areas.add(str(aid))

    idx = get_area_state_index(hass)
    ent_reg = er.async_get(hass)
    for area in ar.async_get(hass).async_list_areas():
        if area.id in skip_auto_areas:
            continue
        for state_obj in idx.entities_in_area(area.id, ("sensor",)):
            if _is_illuminance_sensor(state_obj, ent_reg.async_get(state_obj.entity_id)):
                tracked.add(state_obj.entity_id)
    return tracked


def _pick_primary_lux_choice(
    avail: list[dict[str, Any]], calibrated_entity_id: str
) -> dict[str, Any]:
    """Select preferred available sensor: calibrated -> has_statistics -> alphabetical entity_id."""
    return min(
        avail,
        key=lambda item: (
            str(item["entity_id"]) != calibrated_entity_id
            if calibrated_entity_id
            else False,
            not bool(item.get("has_statistics")),
            str(item["entity_id"]),
        ),
    )


def _bounds_for_lux_sensor(
    eid: str,
    cfg: Mapping[str, Any],
    *,
    allow_uncalibrated_top_level: bool,
) -> tuple[float, float]:
    """Return scale-safe `(dark_lux, bright_lux)` for `eid` without applying another sensor's scale."""
    sensor_bounds = cfg.get("sensor_bounds")
    if isinstance(sensor_bounds, Mapping) and eid in sensor_bounds:
        pair = sensor_bounds[eid]
        return (float(pair["dark_lux"]), float(pair["bright_lux"]))
    cal_eid = str(cfg.get("calibrated_entity_id") or "")
    if (cal_eid and eid == cal_eid) or (allow_uncalibrated_top_level and not cal_eid):
        return (float(cfg["dark_lux"]), float(cfg["bright_lux"]))
    return (float(DEFAULT_AREA_DARK_LUX), float(DEFAULT_AREA_BRIGHT_LUX))


def _is_lux_sensor_calibrated(
    eid: str,
    cfg: Mapping[str, Any],
    *,
    allow_uncalibrated_top_level: bool,
) -> bool:
    """Return True when `eid` uses calibrated or customized bounds instead of default range."""
    sensor_bounds = cfg.get("sensor_bounds")
    if isinstance(sensor_bounds, Mapping) and eid in sensor_bounds:
        return True
    cal_eid = str(cfg.get("calibrated_entity_id") or "")
    if cal_eid and eid == cal_eid:
        return True
    if allow_uncalibrated_top_level and not cal_eid:
        return (
            float(cfg["dark_lux"]) != float(DEFAULT_AREA_DARK_LUX)
            or float(cfg["bright_lux"]) != float(DEFAULT_AREA_BRIGHT_LUX)
        )
    return False


def _resolve_average_ambient_light(
    out: dict[str, Any],
    cfg: Mapping[str, Any],
    choices: list[dict[str, Any]],
) -> dict[str, Any]:
    avail = [
        c for c in choices if c.get("available") and c.get("lux") is not None
    ]
    eval_choices = avail or choices
    out["is_calibrated"] = any(
        _is_lux_sensor_calibrated(
            str(c["entity_id"]), cfg, allow_uncalibrated_top_level=False
        )
        for c in eval_choices
    )
    if not avail:
        return out
    primary = _pick_primary_lux_choice(avail, str(cfg["calibrated_entity_id"] or ""))
    p_lo, p_hi = _bounds_for_lux_sensor(
        str(primary["entity_id"]), cfg, allow_uncalibrated_top_level=False
    )
    pcts: list[int] = []
    lux_vals: list[float] = []
    for item in avail:
        eid = str(item["entity_id"])
        lux_v = float(item["lux"])
        lo, hi = _bounds_for_lux_sensor(eid, cfg, allow_uncalibrated_top_level=False)
        pcts.append(normalize_ambient_lux(lux_v, lo, hi))
        lux_vals.append(lux_v)
    ambient_pct = round(sum(pcts) / len(pcts))
    med_lux = float(median(lux_vals))
    lux_disp = format_ambient_lux(med_lux)
    out.update(
        {
            "resolved_entity": str(primary["entity_id"]),
            "resolved_name": f"Average ({len(avail)} sensors)",
            "lux": med_lux,
            "lux_display": lux_disp,
            "unit": str(primary.get("unit") or "lx"),
            "ambient_pct": ambient_pct,
            "dark_lux": p_lo,
            "bright_lux": p_hi,
            "mode_average_active": True,
            "wire": f"{ambient_pct}|{lux_disp}",
        }
    )
    return out


def _resolve_auto_ambient_light(
    hass: HomeAssistant,
    out: dict[str, Any],
    cfg: Mapping[str, Any],
    choices: list[dict[str, Any]],
) -> dict[str, Any]:
    avail = [c for c in choices if c.get("available")]
    if not avail:
        if choices:
            fallback_eid = str(choices[0]["entity_id"])
            out["resolved_entity"] = fallback_eid
            out["resolved_name"] = str(choices[0]["name"])
            out["unit"] = str(choices[0].get("unit") or "lx")
            lo, hi = _bounds_for_lux_sensor(
                fallback_eid, cfg, allow_uncalibrated_top_level=True
            )
            out["dark_lux"] = lo
            out["bright_lux"] = hi
            out["is_calibrated"] = _is_lux_sensor_calibrated(
                fallback_eid, cfg, allow_uncalibrated_top_level=True
            )
        else:
            out["is_calibrated"] = bool(
                cfg.get("calibrated_entity_id")
                or cfg.get("sensor_bounds")
                or float(cfg["dark_lux"]) != float(DEFAULT_AREA_DARK_LUX)
                or float(cfg["bright_lux"]) != float(DEFAULT_AREA_BRIGHT_LUX)
            )
        return out
    primary = _pick_primary_lux_choice(avail, str(cfg["calibrated_entity_id"] or ""))
    chosen_eid = str(primary["entity_id"])
    out["resolved_entity"] = chosen_eid
    out["resolved_name"] = str(primary["name"])
    out["unit"] = str(primary.get("unit") or "lx")
    lo, hi = _bounds_for_lux_sensor(chosen_eid, cfg, allow_uncalibrated_top_level=True)
    out["dark_lux"] = lo
    out["bright_lux"] = hi
    out["is_calibrated"] = _is_lux_sensor_calibrated(
        chosen_eid, cfg, allow_uncalibrated_top_level=True
    )
    lux_val = _parse_illuminance_state(hass.states.get(chosen_eid))
    if lux_val is None:
        return out
    ambient_pct = normalize_ambient_lux(lux_val, lo, hi)
    lux_disp = format_ambient_lux(lux_val)
    out["lux"] = lux_val
    out["lux_display"] = lux_disp
    out["ambient_pct"] = ambient_pct
    out["wire"] = f"{ambient_pct}|{lux_disp}"
    return out


def _resolve_explicit_ambient_light(
    hass: HomeAssistant,
    out: dict[str, Any],
    cfg: Mapping[str, Any],
    configured_ent: str,
) -> dict[str, Any]:
    sensor_bounds = cfg.get("sensor_bounds")
    if isinstance(sensor_bounds, Mapping) and configured_ent in sensor_bounds:
        lo = float(sensor_bounds[configured_ent]["dark_lux"])
        hi = float(sensor_bounds[configured_ent]["bright_lux"])
    else:
        lo = float(cfg["dark_lux"])
        hi = float(cfg["bright_lux"])
    out["dark_lux"] = lo
    out["bright_lux"] = hi
    out["is_calibrated"] = _is_lux_sensor_calibrated(
        configured_ent, cfg, allow_uncalibrated_top_level=True
    )
    st = hass.states.get(configured_ent)
    if st is None:
        return out
    out["resolved_entity"] = configured_ent
    out["resolved_name"] = resolve_entity_display_name(hass, configured_ent, st)
    out["unit"] = str(st.attributes.get("unit_of_measurement") or "lx").strip() or "lx"
    lux_val = _parse_illuminance_state(st)
    if lux_val is None:
        return out
    ambient_pct = normalize_ambient_lux(lux_val, lo, hi)
    lux_disp = format_ambient_lux(lux_val)
    out["lux"] = lux_val
    out["lux_display"] = lux_disp
    out["ambient_pct"] = ambient_pct
    out["wire"] = f"{ambient_pct}|{lux_disp}"
    return out


def resolve_area_ambient_light(
    hass: HomeAssistant,
    area_id: str | None,
    *,
    lux_choices: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Resolve active Area illuminance reading and calibrated Protocol v1 `area_ambient_light` payload."""
    cfg = area_illuminance_settings(hass, area_id)
    configured_ent = str(cfg["entity_id"] or "auto")
    out: dict[str, Any] = {
        "configured_entity": configured_ent,
        "resolved_entity": "",
        "resolved_name": "",
        "lux": None,
        "lux_display": "",
        "unit": "lx",
        "ambient_pct": None,
        "dark_lux": float(cfg["dark_lux"]),
        "bright_lux": float(cfg["bright_lux"]),
        "calibrated_entity_id": str(cfg["calibrated_entity_id"]),
        "is_calibrated": False,
        "mode_average_active": False,
        "wire": "",
    }
    if not area_id or configured_ent == "disabled":
        return out

    if configured_ent in ("auto", "average"):
        choices = (
            lux_choices
            if lux_choices is not None
            else area_illuminance_sensor_choices(hass, area_id)
        )
        if configured_ent == "average":
            return _resolve_average_ambient_light(out, cfg, choices)
        return _resolve_auto_ambient_light(hass, out, cfg, choices)

    return _resolve_explicit_ambient_light(hass, out, cfg, configured_ent)


def apply_ambient_light_deadband(
    prev: tuple[str, int | None, str],
    area_id: str,
    ambient_pct: int | None,
    wire: str,
    *,
    deadband_pct: int = AMBIENT_LIGHT_DEADBAND_PCT,
) -> tuple[str, int | None, str]:
    """Suppress minor ambient-lux jitter within the same Area to keep Protocol v1 quiet."""
    prev_area, prev_pct, _prev_wire = prev
    if (
        area_id != prev_area
        or (prev_pct is None) != (ambient_pct is None)
        or ambient_pct is None
        or prev_pct is None
    ):
        return (area_id, ambient_pct, wire)
    if ambient_pct in (0, 100) and ambient_pct != prev_pct:
        return (area_id, ambient_pct, wire)
    if abs(ambient_pct - prev_pct) >= max(1, int(deadband_pct)):
        return (area_id, ambient_pct, wire)
    return prev


def resolve_active_area_entry(coordinator: Any) -> ar.AreaEntry | None:
    """Resolve the current `AreaEntry` for `coordinator` from BLE lock, sticky Area, default, or ESPHome Area."""
    if coordinator.is_device_away():
        return None
    area_reg = ar.async_get(coordinator.hass)
    explicit_default = str(coordinator.get_opt(CONF_DEFAULT_AREA) or "").strip()
    esp_default = ""
    if not coordinator.is_ble_tag and coordinator.esphome_device_id:
        esp_dev = dr.async_get(coordinator.hass).async_get(
            coordinator.esphome_device_id
        )
        esp_default = str(esp_dev.area_id or "").strip() if esp_dev else ""
    ble_tracker = coordinator.ble_tracker
    if (
        not coordinator.is_ble_tag
        and coordinator.native_ble_tracking_enabled
        and coordinator.ble_auto_switch_enabled
        and ble_tracker is not None
        and ble_tracker.is_away
    ):
        return None
    ble_area_id = (
        ble_tracker.current_area_id
        if (coordinator.native_ble_tracking_enabled and ble_tracker is not None)
        else None
    )
    if coordinator.is_ble_tag:
        eff_id = ble_area_id or coordinator.active_area_id or explicit_default
    else:
        ble_fallback = ble_area_id if coordinator.ble_auto_switch_enabled else None
        eff_id = (
            coordinator.active_area_id
            or ble_fallback
            or explicit_default
            or esp_default
        )
    return area_reg.async_get_area(eff_id) if eff_id else None


_FRESH_PERSON_BLE_WINDOW_S: Final = 30.0
_RECENT_PHONE_SWITCH_WINDOW_S: Final = 60.0
_STALE_WEARABLE_SWITCH_WINDOW_S: Final = 300.0
_PERSON_CARRY_RANK_FALLBACK: Final = 2
_CARRY_RANK_PHONE: Final = 4
_CARRY_RANK_WEARABLE: Final = 5
_RSSI_BUCKET_STEP_DB: Final = 3.0
_MISSING_RSSI_BUCKET: Final = -40


def _effective_person_carry_rank(
    coord: Any,
    now_mono: float,
    *,
    last_switch: float,
    has_recent_phone_switch: bool,
) -> int:
    carry_rank = int(getattr(coord, "person_carry_rank", _PERSON_CARRY_RANK_FALLBACK))
    if (
        carry_rank >= _CARRY_RANK_WEARABLE
        and has_recent_phone_switch
        and (last_switch <= 0.0 or (now_mono - last_switch) > _STALE_WEARABLE_SWITCH_WINDOW_S)
    ):
        return _CARRY_RANK_PHONE - 1
    return carry_rank


def _person_coordinator_sort_key(
    coord: Any,
    now_mono: float,
    *,
    has_recent_phone_switch: bool = False,
) -> tuple[bool, bool, int, float, float, int, str]:
    """Build deterministic carry-priority sort key preventing multi-device 1 Hz ping-pong."""
    bt = getattr(coord, "ble_tracker", None)
    last_pkt = (
        float(getattr(bt, "last_packet_monotonic", 0.0) or 0.0)
        if bt is not None
        else 0.0
    )
    pkts = int(getattr(bt, "packets_seen", 0) or 0) if bt is not None else 0
    is_fresh = (
        pkts > 0
        and last_pkt > 0.0
        and (now_mono - last_pkt) <= _FRESH_PERSON_BLE_WINDOW_S
    )
    has_area = bool(coord.get_current_area_and_distance()[1].get("area_id"))
    last_switch = (
        float(getattr(bt, "last_switch_monotonic", 0.0) or 0.0)
        if bt is not None
        else 0.0
    )
    carry_rank = _effective_person_carry_rank(
        coord,
        now_mono,
        last_switch=last_switch,
        has_recent_phone_switch=has_recent_phone_switch,
    )
    win_rssi = getattr(bt, "winning_rssi", None) if bt is not None else None
    rssi_bucket = (
        round(float(win_rssi) / _RSSI_BUCKET_STEP_DB)
        if isinstance(win_rssi, (int, float))
        else _MISSING_RSSI_BUCKET
    )
    slug = str(getattr(coord, "device_slug", "") or "")
    return (
        has_area,
        is_fresh,
        carry_rank,
        last_switch if is_fresh else 0.0,
        last_pkt if not is_fresh else 0.0,
        rssi_bucket,
        slug,
    )


def resolve_person_primary_coordinator(
    hass: HomeAssistant,
    person_entity: str,
    *,
    coordinators: Iterable[Any] | None = None,
) -> Any | None:
    """Select the canonical active Device for `person_entity` using carry-priority arbitration."""
    target_low = str(person_entity or "").strip().lower()
    if not target_low:
        return None
    source_coords = coordinators if coordinators is not None else iter_coordinators(hass)
    p_coords = [
        v
        for v in source_coords
        if str(getattr(v, "assigned_person", "") or "").strip().lower() == target_low
    ]
    if not p_coords:
        return None
    carried_coords = [
        c
        for c in p_coords
        if not bool(getattr(c, "is_stationary", False))
        and not bool(getattr(c, "is_usb_docked", False))
    ]
    if carried_coords and all(c.is_device_away() for c in carried_coords):
        pool = carried_coords
    else:
        home_coords = [c for c in p_coords if not c.is_device_away()]
        pool = home_coords if home_coords else p_coords
    if len(pool) == 1:
        return pool[0]
    now_mono = time.monotonic()
    has_recent_phone_switch = any(
        int(getattr(c, "person_carry_rank", 0)) == _CARRY_RANK_PHONE
        and (bt := getattr(c, "ble_tracker", None)) is not None
        and float(getattr(bt, "last_switch_monotonic", 0.0) or 0.0) > 0.0
        and (now_mono - float(getattr(bt, "last_switch_monotonic", 0.0) or 0.0))
        <= _RECENT_PHONE_SWITCH_WINDOW_S
        for c in pool
    )
    return max(
        pool,
        key=lambda c: _person_coordinator_sort_key(
            c, now_mono, has_recent_phone_switch=has_recent_phone_switch
        ),
    )


def resolve_person_area_and_distance(
    hass: HomeAssistant, person_entity: str
) -> tuple[str, dict[str, Any]]:
    """Resolve the canonical Area and metric BLE distance across all Latter devices carried by a person."""
    best_c = resolve_person_primary_coordinator(hass, person_entity)
    if best_c is None:
        return "Unassigned", {
            "person_entity": person_entity,
            "area_id": "",
            "area_name": "Unassigned",
            "floor_id": "",
            "floor_name": "Unassigned",
            "is_home": False,
            "distance_m": None,
            "closest_proxy": "",
            "match_method": "",
            "source_device": "",
        }
    area_name, r_attrs = best_c.get_current_area_and_distance()
    return str(area_name), {
        "person_entity": person_entity,
        "area_id": r_attrs["area_id"],
        "area_name": area_name,
        "floor_id": r_attrs["floor_id"],
        "floor_name": r_attrs["floor_name"],
        "is_home": r_attrs["is_home"],
        "distance_m": r_attrs["distance_m"],
        "closest_proxy": r_attrs["closest_proxy"],
        "match_method": r_attrs["match_method"],
        "source_device": best_c.device_slug,
    }
