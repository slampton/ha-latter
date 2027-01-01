"""Weighted Area BLE + physical binary_sensor fusion engine."""

from __future__ import annotations

from typing import Any, Final

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util

from ..const import CONF_AREA_FUSION_CONFIG, DOMAIN
from ..hub_registry import (
    get_domain_data,
    peek_domain_data,
    peek_global_config,
    resolve_entity_display_name,
)
from ..protocol_specs import STUDIO_LIMITS

FUSION_DEVICE_CLASSES: Final[frozenset[str]] = frozenset(
    {"occupancy", "presence", "motion", "moving", "door", "opening"}
)

_UNAVAIL_STATES: Final[frozenset[str]] = frozenset({"unavailable", "unknown"})
_VALID_FUSION_MODES: Final[frozenset[str]] = frozenset(
    {"weighted", "any_or", "ble_only", "ble_and_sensor", "sensor_only"}
)
_MIN_THRESHOLD_PCT: Final[int] = int(STUDIO_LIMITS["fusion_threshold_min_pct"])
_MAX_THRESHOLD_PCT: Final[int] = int(STUDIO_LIMITS["fusion_threshold_max_pct"])
_DEFAULT_THRESHOLD_PCT: Final = 50
_RSSI_STRONG_DBM: Final = -68
_RSSI_MEDIUM_DBM: Final = -80
_RSSI_WEAK_OCC_PENALTY_DBM: Final = -78
_BLE_ONLY_MIN_CONFIDENCE: Final = 85
_ANY_OR_LOW_CONFIDENCE: Final = 60
_ANY_OR_BOOSTED_CONFIDENCE: Final = 75
_PERCENT_SCALE: Final = 100
_RECENT_DOOR_CLOSED_WINDOW_S: Final = 900.0


def invalidate_area_fusion_index(hass: HomeAssistant) -> None:
    """Invalidate the cached `area_id -> binary_sensor entity_id` index on registry updates."""
    domain_data = peek_domain_data(hass)
    if domain_data is not None:
        domain_data.fusion_index.clear()


def _is_latter_own_area_sensor(
    entry: er.RegistryEntry | None,
    state_obj: State | None = None,
) -> bool:
    """Return True when `entry`/`state_obj` belongs to Latter itself (never feed back into Area fusion)."""
    if entry is not None:
        return entry.platform == DOMAIN or bool(
            (entry.unique_id or "").startswith("latter_area_")
        )
    return bool(state_obj is not None and "fusion_mode" in state_obj.attributes)


def _is_eligible_area_binary_sensor(
    entry: er.RegistryEntry, seen_set: set[str]
) -> bool:
    return (
        not entry.disabled_by
        and entry.domain == "binary_sensor"
        and entry.platform != DOMAIN
        and not (entry.unique_id or "").startswith("latter_area_")
        and entry.entity_id not in seen_set
    )


def _area_candidate_binary_sensors(hass: HomeAssistant, area_id: str) -> list[str]:
    """Return cached physical `binary_sensor` `entity_ids` assigned to `area_id`."""
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    idx = get_domain_data(hass).fusion_index

    if area_id not in idx:
        seen_area_eids: list[str] = []
        seen_set: set[str] = set()
        for entry in er.async_entries_for_area(ent_reg, area_id):
            if _is_eligible_area_binary_sensor(entry, seen_set):
                seen_set.add(entry.entity_id)
                seen_area_eids.append(entry.entity_id)

        for dev in dr.async_entries_for_area(dev_reg, area_id):
            for entry in er.async_entries_for_device(ent_reg, dev.id):
                if not entry.area_id and _is_eligible_area_binary_sensor(entry, seen_set):
                    seen_set.add(entry.entity_id)
                    seen_area_eids.append(entry.entity_id)
        idx[area_id] = seen_area_eids

    return idx[area_id]


def _resolve_sensor_device_class(
    entry: er.RegistryEntry | None, st: State | None
) -> str:
    return str(
        (st.attributes.get("device_class") if st else "")
        or (entry.device_class if entry else "")
        or (entry.original_device_class if entry else "")
        or ""
    ).lower()


def get_sensor_presence_area_ids(hass: HomeAssistant) -> set[str]:
    """Return HA `area_id`s with >= 1 eligible presence `binary_sensor` or explicit fusion sensors."""
    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    area_ids: set[str] = set()

    global_cfg = peek_global_config(hass)
    fusion_map = global_cfg.get(CONF_AREA_FUSION_CONFIG, {})
    if isinstance(fusion_map, dict):
        for aid, cfg in fusion_map.items():
            if not isinstance(cfg, dict) or not isinstance(cfg.get("sensors"), list):
                continue
            if (
                any(
                    str(raw_s or "").strip().startswith("binary_sensor.")
                    for raw_s in cfg["sensors"]
                )
                and area_reg.async_get_area(str(aid)) is not None
            ):
                area_ids.add(str(aid))

    for area in area_reg.async_list_areas():
        if area.id in area_ids:
            continue
        for eid in _area_candidate_binary_sensors(hass, area.id):
            entry = ent_reg.async_get(eid)
            st = hass.states.get(eid)
            if _is_latter_own_area_sensor(entry, st):
                continue
            if _resolve_sensor_device_class(entry, st) in FUSION_DEVICE_CLASSES:
                area_ids.add(area.id)
                break
    return area_ids


def get_tracked_fusion_entity_ids(hass: HomeAssistant) -> set[str]:
    """Return the exact set of physical `binary_sensor` `entity_ids` used across all Area fusion configs."""
    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    tracked: set[str] = set()

    global_cfg = peek_global_config(hass)
    fusion_map = global_cfg.get(CONF_AREA_FUSION_CONFIG, {})
    ble_only_areas: set[str] = set()
    explicit_areas: set[str] = set()

    if isinstance(fusion_map, dict):
        for aid, cfg in fusion_map.items():
            if not isinstance(cfg, dict):
                continue
            mode = str(cfg.get("mode") or "").strip().lower()
            if mode == "ble_only":
                ble_only_areas.add(str(aid))
                continue
            raw_sensors = cfg.get("sensors")
            if isinstance(raw_sensors, list) and raw_sensors:
                explicit_areas.add(str(aid))
                for raw_s in raw_sensors:
                    eid = str(raw_s or "").strip()
                    if not eid.startswith("binary_sensor."):
                        continue
                    entry = ent_reg.async_get(eid)
                    st = hass.states.get(eid)
                    if not _is_latter_own_area_sensor(entry, st):
                        tracked.add(eid)

    for area in area_reg.async_list_areas():
        if area.id in ble_only_areas or area.id in explicit_areas:
            continue
        for eid in _area_candidate_binary_sensors(hass, area.id):
            entry = ent_reg.async_get(eid)
            st = hass.states.get(eid)
            if _is_latter_own_area_sensor(entry, st):
                continue
            if _resolve_sensor_device_class(entry, st) in FUSION_DEVICE_CLASSES:
                tracked.add(eid)

    return tracked


def _is_recent_door_close(st: State | None, now_utc: Any) -> bool:
    """Return True when `st.last_changed` transitioned within `_RECENT_DOOR_CLOSED_WINDOW_S` (15 min)."""
    if st is None:
        return False
    last_changed = getattr(st, "last_changed", None)
    if last_changed is None:
        return False
    try:
        age_s = float((now_utc - last_changed).total_seconds())
    except (TypeError, ValueError):
        return False
    return 0.0 <= age_s <= _RECENT_DOOR_CLOSED_WINDOW_S


def _classify_active_fusion_sensor(
    eid: str,
    dclass: str,
    state_str: str,
    st: State | None,
    explicit_set: set[str],
    now_utc: Any,
    buckets: tuple[list[str], list[str], list[str], list[str]],
) -> None:
    occ_on, occ_off, motion_on, door_closed = buckets
    if dclass in ("occupancy", "presence") or (
        eid in explicit_set and dclass not in ("motion", "moving", "door", "opening")
    ):
        if state_str == "on":
            occ_on.append(eid)
        elif state_str == "off":
            occ_off.append(eid)
    elif dclass in ("motion", "moving"):
        if state_str == "on":
            motion_on.append(eid)
    elif (
        dclass in ("door", "opening")
        and state_str == "off"
        and (eid in explicit_set or _is_recent_door_close(st, now_utc))
    ):
        door_closed.append(eid)


def discover_area_fusion_sensors(
    hass: HomeAssistant,
    area_id: str,
    configured_sensors: list[str] | None = None,
) -> tuple[list[str], list[str], list[str], list[str], list[dict[str, str]]]:
    """Return `(occ_on, occ_off, motion_on, door_closed, available_sensors)` for a Home Assistant Area."""
    ent_reg = er.async_get(hass)
    explicit_list = [
        str(s).strip()
        for s in (configured_sensors or [])
        if str(s or "").strip().startswith("binary_sensor.")
    ]
    explicit_set = set(explicit_list)

    candidate_eids = list(_area_candidate_binary_sensors(hass, area_id))
    for eid in explicit_list:
        if eid not in candidate_eids:
            candidate_eids.append(eid)

    occ_on: list[str] = []
    occ_off: list[str] = []
    motion_on: list[str] = []
    door_closed: list[str] = []
    available: list[dict[str, str]] = []
    buckets = (occ_on, occ_off, motion_on, door_closed)
    now_utc = dt_util.utcnow()

    for eid in candidate_eids:
        entry = ent_reg.async_get(eid)
        st = hass.states.get(eid)
        if _is_latter_own_area_sensor(entry, st):
            continue
        if entry is not None and (entry.disabled_by or entry.domain != "binary_sensor"):
            continue
        dclass = _resolve_sensor_device_class(entry, st)
        if dclass not in FUSION_DEVICE_CLASSES and eid not in explicit_set:
            continue

        state_str = str(st.state if st else "unknown").lower()
        friendly = resolve_entity_display_name(hass, eid, st, entry)
        available.append(
            {
                "entity_id": eid,
                "name": friendly,
                "device_class": dclass or "occupancy",
                "state": state_str,
            }
        )
        if explicit_set and eid not in explicit_set:
            continue
        _classify_active_fusion_sensor(
            eid, dclass, state_str, st, explicit_set, now_utc, buckets
        )

    return occ_on, occ_off, motion_on, door_closed, available


def area_fusion_sensor_choices(
    hass: HomeAssistant,
    area_id: str,
    *,
    discovered_available: list[dict[str, str]] | None = None,
    configured_sensors: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Return occupancy, motion, door, and opt-in untyped `binary_sensor`s assigned to `area_id`."""
    ent_reg = er.async_get(hass)
    area_candidates = _area_candidate_binary_sensors(hass, area_id)
    if discovered_available is None:
        choices: list[dict[str, Any]] = list(
            discover_area_fusion_sensors(hass, area_id)[4]
        )
    elif configured_sensors:
        candidate_set = set(area_candidates)
        explicit_set = {
            str(s).strip()
            for s in configured_sensors
            if str(s or "").strip().startswith("binary_sensor.")
        }
        choices = [
            dict(item)
            for item in discovered_available
            if item["entity_id"] in candidate_set
            and (
                item["entity_id"] not in explicit_set
                or _resolve_sensor_device_class(
                    ent_reg.async_get(item["entity_id"]),
                    hass.states.get(item["entity_id"]),
                )
                in FUSION_DEVICE_CLASSES
            )
        ]
    else:
        choices = [dict(item) for item in discovered_available]

    seen = {str(item["entity_id"]) for item in choices}
    for eid in area_candidates:
        if eid in seen:
            continue
        entry = ent_reg.async_get(eid)
        st = hass.states.get(eid)
        if _is_latter_own_area_sensor(entry, st):
            continue
        if entry is not None and (
            entry.disabled_by
            or entry.hidden_by
            or entry.entity_category is not None
            or entry.domain != "binary_sensor"
        ):
            continue
        if _resolve_sensor_device_class(entry, st) != "":
            continue
        state_str = str(st.state if st else "unknown").lower()
        friendly = resolve_entity_display_name(hass, eid, st, entry)
        seen.add(eid)
        choices.append(
            {
                "entity_id": eid,
                "name": friendly,
                "device_class": "",
                "state": state_str,
            }
        )
    return choices


def area_fusion_settings(hass: HomeAssistant, area_id: str) -> dict[str, Any]:
    """Return one Area's stored fusion settings (`area_fusion_config[<area_id>]`), or `{}`."""
    global_cfg = peek_global_config(hass)
    fusion_map = global_cfg.get(CONF_AREA_FUSION_CONFIG, {})
    area_cfg = fusion_map.get(area_id, {}) if isinstance(fusion_map, dict) else {}
    return area_cfg if isinstance(area_cfg, dict) else {}


def _collect_unavailable_fusion_sensors(
    hass: HomeAssistant,
    explicit_eids: list[str],
    available_sensors: list[dict[str, str]],
) -> list[str]:
    ent_reg = er.async_get(hass)
    unavailable: list[str] = []
    if explicit_eids:
        for eid in explicit_eids:
            entry = ent_reg.async_get(eid)
            st = hass.states.get(eid)
            if _is_latter_own_area_sensor(entry, st):
                continue
            if (
                st is None
                or (entry is not None and bool(entry.disabled_by))
                or str(st.state).lower() in _UNAVAIL_STATES
            ) and eid not in unavailable:
                unavailable.append(eid)
        return unavailable

    for item in available_sensors:
        eid = str(item.get("entity_id") or "")
        if (
            eid
            and str(item.get("state") or "").lower() in _UNAVAIL_STATES
            and eid not in unavailable
        ):
            unavailable.append(eid)
    return unavailable


def _compute_fusion_confidence_pct(
    *,
    ble_present: bool,
    best_rssi: int | None,
    buckets: tuple[list[str], list[str], list[str], list[str]],
) -> int:
    occ_on, occ_off, motion_on, door_closed = buckets
    sensor_present = bool(occ_on or motion_on)
    score = 0.0
    if ble_present:
        if best_rssi is not None and best_rssi >= _RSSI_STRONG_DBM:
            score += 0.85
        elif best_rssi is not None and best_rssi >= _RSSI_MEDIUM_DBM:
            score += 0.70
        else:
            score += 0.54

    if occ_on:
        score = max(score, 0.78) + (0.18 if ble_present else 0.08)
    elif (
        occ_off
        and not motion_on
        and ble_present
        and (best_rssi is not None and best_rssi < _RSSI_WEAK_OCC_PENALTY_DBM)
    ):
        score = max(0.0, score - 0.18)

    if motion_on:
        score = max(score, 0.68) + (0.15 if (ble_present or occ_on) else 0.05)

    if door_closed and (ble_present or sensor_present):
        score += 0.08

    return round(max(0.0, min(1.0, score)) * _PERCENT_SCALE)


def evaluate_area_sensor_fusion(
    hass: HomeAssistant,
    area_id: str,
    *,
    ble_present: bool,
    best_rssi: int | None,
) -> dict[str, Any]:
    """Evaluate honest weighted BLE + physical sensor fusion for a Home Assistant Area."""
    area_cfg = area_fusion_settings(hass, area_id)
    raw_mode = str(area_cfg.get("mode") or "weighted").strip().lower()
    fusion_mode = raw_mode if raw_mode in _VALID_FUSION_MODES else "weighted"
    threshold_pct = max(
        _MIN_THRESHOLD_PCT,
        min(_MAX_THRESHOLD_PCT, int(area_cfg.get("threshold_pct") or _DEFAULT_THRESHOLD_PCT)),
    )
    configured_sensors: list[str] | None = (
        area_cfg["sensors"] if isinstance(area_cfg.get("sensors"), list) else None
    )

    occ_on, occ_off, motion_on, door_closed, available_sensors = (
        discover_area_fusion_sensors(hass, area_id, configured_sensors)
    )
    active_sensors = occ_on + motion_on
    sensor_present = len(active_sensors) > 0

    explicit_eids = [
        str(s).strip()
        for s in (configured_sensors or [])
        if str(s or "").strip().startswith("binary_sensor.")
    ]
    unavailable_sensors = _collect_unavailable_fusion_sensors(
        hass, explicit_eids, available_sensors
    )
    confidence_pct = _compute_fusion_confidence_pct(
        ble_present=ble_present,
        best_rssi=best_rssi,
        buckets=(occ_on, occ_off, motion_on, door_closed),
    )

    if fusion_mode == "ble_only":
        is_occupied = ble_present
        confidence_pct = (
            max(confidence_pct, _BLE_ONLY_MIN_CONFIDENCE) if ble_present else 0
        )
    elif fusion_mode == "sensor_only":
        is_occupied = sensor_present
        confidence_pct = (
            _compute_fusion_confidence_pct(
                ble_present=False,
                best_rssi=None,
                buckets=(occ_on, occ_off, motion_on, door_closed),
            )
            if sensor_present
            else 0
        )
    elif fusion_mode == "any_or":
        is_occupied = ble_present or sensor_present
        if is_occupied and confidence_pct < _ANY_OR_LOW_CONFIDENCE:
            confidence_pct = _ANY_OR_BOOSTED_CONFIDENCE
    elif fusion_mode == "ble_and_sensor":
        if explicit_eids and unavailable_sensors:
            is_occupied = False
            confidence_pct = 0
        elif ble_present and sensor_present:
            is_occupied = True
        else:
            is_occupied = False
            confidence_pct = 0
    else:
        is_occupied = confidence_pct >= threshold_pct

    return {
        "is_occupied": is_occupied,
        "ble_occupied": ble_present,
        "sensor_occupied": sensor_present,
        "fusion_mode": fusion_mode,
        "confidence_pct": confidence_pct,
        "active_sensors": active_sensors,
        "available_sensors": available_sensors,
        "unavailable_sensors": unavailable_sensors,
    }
