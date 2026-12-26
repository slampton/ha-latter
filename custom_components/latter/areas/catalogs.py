"""Curated Area summaries, domain availability, and controllable entity catalogs."""

from __future__ import annotations

import math
import re
from typing import Any, Final

from homeassistant.const import (
    STATE_ON,
    STATE_OPEN,
    STATE_PLAYING,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar, entity_registry as er

from ..const import CONF_AREA_PINNED_ENTITIES, DOMAIN
from ..hub_registry import get_area_state_index, peek_global_config
from ..protocol_specs import DEFAULT_AREA_CATEGORIES, parse_area_categories
from .curation import (
    AREA_CONTROL_DOMAINS,
    LIGHT_CAP_COLOR_TEMP,
    base_entity_display_name,
    compute_climate_caps,
    compute_entity_caps,
    extract_climate_temps,
    format_entity_slot_name,
    get_entity_level,
    get_home_alarm_summary,
    get_light_color_state,
    is_curated_area_entity,
)
from .registry import (
    apply_ha_display_precision,
    latter_bound_esphome_device_ids,
    resolve_area_icon,
)

__all__ = [
    "get_area_available_domains",
    "get_area_entities",
    "get_area_pinned_entity_ids",
    "get_areas_summary",
    "get_home_wide_entities",
    "get_single_entity_slot",
]

_INSPECTABLE_SINGLE_DOMAINS: Final[frozenset[str]] = frozenset(
    {"light", "cover", "fan", "climate", "switch", "input_boolean"}
)
_CLIMATE_HVAC_MODE_CODES: Final[dict[str, int]] = {
    "off": 0,
    "heat": 1,
    "cool": 2,
    "heat_cool": 3,
    "auto": 3,
    "fan_only": 4,
    "dry": 5,
}

_DOMAIN_PRIORITY: Final[dict[str, int]] = {
    "light": 1,
    "cover": 2,
    "fan": 3,
    "scene": 4,
    "climate": 5,
    "switch": 6,
    "input_boolean": 6,
    "media_player": 7,
}
_DEFAULT_DOMAIN_PRIORITY: Final = 99
_NATURAL_SORT_RE: Final = re.compile(r"(\d+)")


def _natural_sort_key(text: str) -> tuple[tuple[int, int | str], ...]:
    """Return a natural case-insensitive sort key (`Lamp 2` < `Lamp 10`)."""
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part)
        for part in _NATURAL_SORT_RE.split(text.casefold())
        if part
    )
_ACTIVE_ENTITY_STATES: Final[frozenset[str]] = frozenset(
    {
        STATE_ON,
        STATE_OPEN,
        STATE_PLAYING,
        "heat",
        "cool",
        "heat_cool",
        "auto",
    }
)
_DOMAIN_FILTER_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    "scene": ("scene",),
    "scenes": ("scene",),
    "light": ("light",),
    "lights": ("light",),
    "cover": ("cover",),
    "covers": ("cover",),
    "shades": ("cover",),
    "blinds": ("cover",),
    "curtains": ("cover",),
    "fan": ("fan",),
    "fans": ("fan",),
    "switch": ("switch", "input_boolean"),
    "switches": ("switch", "input_boolean"),
    "outlet": ("switch", "input_boolean"),
    "outlets": ("switch", "input_boolean"),
    "helper": ("switch", "input_boolean"),
    "helpers": ("switch", "input_boolean"),
    "media": ("media_player",),
    "media_player": ("media_player",),
    "speaker": ("media_player",),
    "speakers": ("media_player",),
}


def get_home_wide_entities(
    hass: HomeAssistant,
    configured_alarm_entity: str | None = None,
) -> list[dict[str, Any]]:
    """Return home-wide security alarm entities (`mode='home'`)."""
    alarm_info = get_home_alarm_summary(hass, configured_alarm_entity)
    if not alarm_info["entity_id"]:
        return []
    state_obj = hass.states.get(alarm_info["entity_id"])
    if state_obj is None:
        return []
    return [
        {
            "name": format_entity_slot_name(state_obj),
            "id": state_obj.entity_id,
            "type": "alarm_control_panel",
            "active": state_obj.state != "disarmed",
            "level": -1,
        }
    ]


def _resolve_area_sensor_temp(
    sensor_states: list[State],
    ent_reg: er.EntityRegistry,
    bound_device_ids: set[str],
) -> int | float | None:
    for state_obj in sorted(sensor_states, key=lambda s: s.entity_id):
        if state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            continue
        if str(state_obj.attributes.get("device_class") or "").lower() != "temperature":
            continue
        entry = ent_reg.async_get(state_obj.entity_id)
        if entry is not None and (
            entry.platform == DOMAIN
            or bool(entry.disabled_by)
            or bool(entry.hidden_by)
            or entry.entity_category is not None
            or (entry.device_id and entry.device_id in bound_device_ids)
        ):
            continue
        try:
            raw_f = float(state_obj.state)
            if math.isfinite(raw_f):
                return apply_ha_display_precision(entry, raw_f, default_precision=0)
        except (TypeError, ValueError):
            continue
    return None


def get_areas_summary(
    hass: HomeAssistant,
    active_area_id: str | None = None,
    local_speaker: str = "",
) -> list[dict[str, Any]]:
    """Return a sorted list of Home Assistant Areas that contain curated controllable entities."""
    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    idx = get_area_state_index(hass)
    bound_device_ids = latter_bound_esphome_device_ids(hass)

    items: list[dict[str, Any]] = []
    for area in area_reg.async_list_areas():
        area_temp = _resolve_area_sensor_temp(
            idx.entities_in_area(area.id, ("sensor",)), ent_reg, bound_device_ids
        )
        total = 0
        climate_fallback: float | None = None

        for state_obj in idx.entities_in_area(area.id, AREA_CONTROL_DOMAINS):
            if state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                continue
            if not is_curated_area_entity(
                hass,
                state_obj,
                local_speaker,
                ent_reg=ent_reg,
                bound_device_ids=bound_device_ids,
            ):
                continue
            total += 1
            if (
                state_obj.domain == "climate"
                and climate_fallback is None
                and state_obj.attributes.get("current_temperature") is not None
            ):
                try:
                    cand_t = float(state_obj.attributes["current_temperature"])
                    if math.isfinite(cand_t):
                        climate_fallback = round(cand_t, 1)
                except (TypeError, ValueError):
                    continue

        if total == 0:
            continue
        temp_val = area_temp if area_temp is not None else climate_fallback
        subtitle = f"{round(temp_val)}°" if temp_val is not None else ""
        items.append(
            {
                "name": area.name,
                "id": area.id,
                "type": "area",
                "active": area.id == active_area_id,
                "level": -1,
                "icon": resolve_area_icon(area),
                "subtitle": subtitle,
                "_raw_name": area.name,
            }
        )

    items.sort(key=lambda x: (not x["active"], x["_raw_name"].lower()))
    return items


def _parse_domain_filter(domain_filter: str) -> tuple[str, ...]:
    raw = domain_filter.strip().lower()
    if not raw or raw == "all":
        return AREA_CONTROL_DOMAINS
    if raw in _DOMAIN_FILTER_ALIASES:
        return _DOMAIN_FILTER_ALIASES[raw]
    if "," in raw:
        parts = [p.strip() for p in raw.split(",") if p.strip() in AREA_CONTROL_DOMAINS]
        if parts:
            return tuple(parts)
    if raw in AREA_CONTROL_DOMAINS:
        return (raw,)
    return AREA_CONTROL_DOMAINS


def get_area_pinned_entity_ids(
    hass: HomeAssistant, area_id: str | None
) -> list[str]:
    """Return the System-configured ordered list of pinned entity IDs for `area_id`."""
    if not area_id:
        return []
    raw_map = peek_global_config(hass).get(CONF_AREA_PINNED_ENTITIES)
    if not isinstance(raw_map, dict):
        return []
    raw_list = raw_map.get(area_id)
    if not isinstance(raw_list, (list, tuple)):
        return []
    out: list[str] = []
    for item in raw_list:
        eid = str(item or "").strip()
        if eid and eid not in out:
            out.append(eid)
    return out


def get_area_available_domains(
    hass: HomeAssistant,
    area_id: str | None,
    local_speaker: str = "",
    entities: list[dict[str, Any]] | None = None,
    area_categories: str | None = None,
) -> str:
    """Return comma-separated enabled Area categories present in the active Area, in configured order."""
    all_items = (
        entities
        if entities is not None
        else get_area_entities(
            hass,
            area_id=area_id,
            domain_filter="all",
            local_speaker=local_speaker,
        )
    )
    if not all_items:
        return ""
    configured = parse_area_categories(area_categories) or list(
        parse_area_categories(DEFAULT_AREA_CATEGORIES)
    )
    present_types = {str(it.get("type") or "") for it in all_items}
    present_ids = {str(it.get("id") or "") for it in all_items}
    pinned_ids = get_area_pinned_entity_ids(hass, area_id)
    has_pinned = any(eid in present_ids for eid in pinned_ids)
    ordered: list[str] = []
    for tok in configured:
        if tok == "pinned" and has_pinned:
            ordered.append("pinned")
        elif tok in ("scene", "light", "cover", "fan", "climate") and tok in present_types:
            ordered.append(tok)
        elif tok == "switch" and (
            "switch" in present_types or "input_boolean" in present_types
        ):
            ordered.append("switch")
        elif tok == "media" and "media_player" in present_types:
            ordered.append("media")
    return ",".join(ordered)


def get_area_entities(
    hass: HomeAssistant,
    area_id: str | None,
    domain_filter: str = "all",
    local_speaker: str = "",
) -> list[dict[str, Any]]:
    """Return curated controllable entities for a specific Area via `AreaStateIndex`."""
    is_pinned_filter = domain_filter.strip().lower() == "pinned"
    if is_pinned_filter:
        pinned_ids = get_area_pinned_entity_ids(hass, area_id)
        if not pinned_ids:
            return []
        all_items = get_area_entities(
            hass,
            area_id=area_id,
            domain_filter="all",
            local_speaker=local_speaker,
        )
        by_id = {str(it["id"]): it for it in all_items}
        return [by_id[eid] for eid in pinned_ids if eid in by_id]

    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    idx = get_area_state_index(hass)
    bound_device_ids = latter_bound_esphome_device_ids(hass)
    area_entry = area_reg.async_get_area(area_id) if area_id else None
    area_name = area_entry.name if area_entry else ""

    allowed_domains = _parse_domain_filter(domain_filter)
    if area_id:
        candidate_states = idx.entities_in_area(area_id, allowed_domains)
    else:
        candidate_states = []
        for dom in allowed_domains:
            candidate_states.extend(idx.states_for_domain(dom))

    items: list[dict[str, Any]] = []
    for state_obj in candidate_states:
        if state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            continue
        if not is_curated_area_entity(
            hass,
            state_obj,
            local_speaker,
            ent_reg=ent_reg,
            bound_device_ids=bound_device_ids,
        ):
            continue

        level = get_entity_level(state_obj)
        if state_obj.domain == "climate" and level < 0:
            tgt_val, _ = extract_climate_temps(state_obj)
            if tgt_val is not None:
                level = round(float(tgt_val))
        item: dict[str, Any] = {
            "name": format_entity_slot_name(state_obj, area_name),
            "id": state_obj.entity_id,
            "type": state_obj.domain,
            "active": state_obj.state in _ACTIVE_ENTITY_STATES,
            "level": level,
            "_prio": _DOMAIN_PRIORITY.get(
                state_obj.domain, _DEFAULT_DOMAIN_PRIORITY
            ),
            "_sort_name": base_entity_display_name(state_obj, area_name),
        }
        if state_obj.domain in ("light", "cover", "fan"):
            caps, min_k, max_k = compute_entity_caps(state_obj)
            if caps > 0:
                item["caps"] = caps
            if state_obj.domain == "light" and (caps & LIGHT_CAP_COLOR_TEMP):
                item["min_kelvin"] = min_k
                item["max_kelvin"] = max_k
        if state_obj.domain == "light":
            color_hex, kelvin = get_light_color_state(state_obj)
            if color_hex:
                item["color_hex"] = color_hex
            if kelvin is not None:
                item["kelvin"] = kelvin
        items.append(item)

    items.sort(
        key=lambda x: (
            x["_prio"],
            _natural_sort_key(str(x["_sort_name"])),
            str(x["id"]),
        )
    )
    for it in items:
        it.pop("_sort_name", None)
    return items


def get_single_entity_slot(
    hass: HomeAssistant,
    entity_id: str,
) -> list[dict[str, Any]]:
    """Build a single-item slot payload to hydrate an on-device entity inspector."""
    clean_id = str(entity_id or "").strip().lower()
    if not clean_id:
        return []
    state_obj = hass.states.get(clean_id)
    if (
        state_obj is None
        or state_obj.domain not in _INSPECTABLE_SINGLE_DOMAINS
        or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
    ):
        return []

    domain = state_obj.domain
    if domain == "climate":
        hvac_state = str(state_obj.state or "").strip().lower()
        tgt_val, cur_val = extract_climate_temps(state_obj)
        tgt_int = round(float(tgt_val)) if tgt_val is not None else -1
        cur_int = round(float(cur_val)) if cur_val is not None else -1
        slot: dict[str, Any] = {
            "name": format_entity_slot_name(state_obj),
            "id": state_obj.entity_id,
            "type": "climate",
            "active": hvac_state != "off",
            "caps": compute_climate_caps(state_obj),
            "level": tgt_int,
            "hue": cur_int,
            "sat": _CLIMATE_HVAC_MODE_CODES.get(hvac_state, 0),
            "subtitle": hvac_state,
        }
        if cur_int > 0:
            slot["kelvin"] = cur_int
        return [slot]

    item: dict[str, Any] = {
        "name": format_entity_slot_name(state_obj),
        "id": state_obj.entity_id,
        "type": domain,
        "active": state_obj.state in _ACTIVE_ENTITY_STATES,
        "level": get_entity_level(state_obj),
    }
    if domain in ("light", "cover", "fan"):
        caps, min_k, max_k = compute_entity_caps(state_obj)
        if caps > 0:
            item["caps"] = caps
        if domain == "light" and (caps & LIGHT_CAP_COLOR_TEMP):
            item["min_kelvin"] = min_k
            item["max_kelvin"] = max_k
    if domain == "light":
        color_hex, kelvin = get_light_color_state(state_obj)
        if color_hex:
            item["color_hex"] = color_hex
        if kelvin is not None:
            item["kelvin"] = kelvin
    return [item]
