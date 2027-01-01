"""Studio `presence` domain: BLE discovery/calibration, Area fusion/illuminance/climate, and BLE tags."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
import logging
import math
import re
import time
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util
import probatio as vol

from ...areas.registry import (
    all_climate_sensor_choices,
    all_illuminance_sensor_choices,
    area_illuminance_sensor_choices,
    resolve_area_ambient_light,
)
from ...areas.telemetry import bind_coordinator_area_listeners
from ...const import (
    CONF_AREA_CLIMATE_CONFIG,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_CATEGORY,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEVICE_SLUG,
    CONF_SYSTEM_BLE_UUID,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_BLE_CATEGORY,
    DOMAIN,
    SUBENTRY_BLE_TAG,
    normalize_device_slug,
)
from ...coordinator import LatterCoordinator
from ...hub_registry import (
    async_persist_global_config_snapshot,
    async_save_global_config,
    get_global_config,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
    mark_studio_ble_dirty,
    peek_global_config,
)
from ...presence.area_fusion import area_fusion_sensor_choices
from ...presence.ble_discovery import (
    classify_ble_target_category,
    describe_ble_target_model,
    get_discovered_ble_candidates,
    inspect_companion_ble_transmitter,
)
from ...presence.ble_fabric import get_ble_fabric
from ...presence.ble_math import (
    BLE_OFFSET_MAX_DB,
    BLE_OFFSET_ZERO_EPS,
    MAX_SIGNATURE_SPOTS,
    extract_signature_spots,
    normalize_ble_scanner_offsets,
)
from ...protocol_specs import resolve_device_pref_value
from ...system_hub import async_broadcast_global_config
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    non_bool_number as _non_bool_number,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..settings_cleaners import (
    ILLUMINANCE_BRIGHT_LUX_MAX,
    ILLUMINANCE_DARK_LUX_MAX,
    clean_area_climate,
    clean_area_fusion,
    clean_area_illuminance,
    clean_entity_id,
)
from ..state_gates import (
    DEFAULT_STUDIO_ACTOR,
    ActorContext,
    find_by_subentry_id,
)
from .common import (
    CommandHandler,
    StudioCommandError,
    check_expected_system_rev_locked,
    log_studio_event,
)

_LOGGER = logging.getLogger(__name__)

_UPDATE_ENTITY_TIMEOUT_S: Final = 30.0
_RECORDER_CALIBRATION_DAYS: Final = 7
_RECORDER_HISTORY_FALLBACK_DAYS: Final = 3
_DARK_LUX_MAX: Final[float] = ILLUMINANCE_DARK_LUX_MAX
_BRIGHT_LUX_MAX: Final[float] = ILLUMINANCE_BRIGHT_LUX_MAX
_BRIGHT_LUX_MIN_DELTA: Final = 5.0
_LUX_DECIMAL_CUTOFF: Final = 10.0
_SPARSE_POS_MEAN_CUTOFF: Final = 12
_MIN_POS_MEAN_SAMPLES: Final = 4
_IBEACON_PREFIX: Final = "ibeacon:"

_BLE_MODEL_TTL_CONCRETE_S: Final = 60.0
_BLE_MODEL_TTL_FALLBACK_S: Final = 5.0
_BLE_GENERIC_MODEL_LABELS: Final[frozenset[str]] = frozenset(
    {"BLE beacon or tag", "Private BLE (phone or watch)"}
)


# ---------------------------------------------------------------------------
# BLE Discovery & Tag Presentation Builders (used by devices/system builders)
# ---------------------------------------------------------------------------


def _cached_ble_target_model(
    hass: HomeAssistant, coord: LatterCoordinator, target_addr: str
) -> str:
    """Return cached BLE tag model label on `coord.presence`, avoiding redundant BT scans."""
    cur_mac = ""
    if "." in target_addr:
        st = hass.states.get(target_addr)
        if st is not None:
            cur_mac = str(st.attributes.get("current_address") or "").strip().upper()
    now_mono = time.monotonic()
    cached = coord.presence.cached_ble_model
    if (
        cached is not None
        and cached[0] == target_addr
        and cached[1] == cur_mac
        and now_mono < cached[2]
    ):
        return cached[3]
    label = describe_ble_target_model(hass, target_addr)
    ttl = (
        _BLE_MODEL_TTL_FALLBACK_S
        if label in _BLE_GENERIC_MODEL_LABELS
        else _BLE_MODEL_TTL_CONCRETE_S
    )
    coord.presence.cached_ble_model = (target_addr, cur_mac, now_mono + ttl, label)
    return label


def resolve_ble_tag_model_and_category(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    ent_reg: er.EntityRegistry,
) -> tuple[str, str]:
    """Resolve `(model_label, effective_ble_category)` for a BLE tag with a single cached lookup."""
    addr = coord.presence.ble_target_address
    model_label = _cached_ble_target_model(hass, coord, addr)
    category = classify_ble_target_category(
        hass,
        addr,
        coord.presence.configured_ble_category,
        ent_reg=ent_reg,
        model_label=model_label,
    )
    return model_label, category


def resolve_system_device_ble_hint_fields(
    hass: HomeAssistant, coord: LatterCoordinator, *, is_online: bool
) -> dict[str, Any]:
    """Emit real per-Device beacon/display/transmitter fields for Walk-around BLE calibration hints."""
    if coord.is_ble_tag:
        tx = inspect_companion_ble_transmitter(hass, coord.presence.ble_target_address)
        if tx is None:
            return {
                "ble_beacon_mode": "",
                "display_power_state": None,
                "ble_transmitter_state": "",
                "ble_transmitter_low_power": False,
            }
        tx_state = str(tx.get("state") or "").strip()
        tx_power_norm = "".join(
            ch for ch in str(tx.get("tx_power") or "").lower() if ch.isalpha()
        )
        adv_mode_norm = "".join(
            ch for ch in str(tx.get("advertise_mode") or "").lower() if ch.isalpha()
        )
        return {
            "ble_beacon_mode": "",
            "display_power_state": None,
            "ble_transmitter_state": tx_state,
            "ble_transmitter_low_power": (
                tx_power_norm in ("ultralow", "low") or adv_mode_norm == "lowpower"
            ),
        }

    beacon_mode = (
        str(resolve_device_pref_value(coord.device_data, "ble_beacon_mode") or "")
        if (coord.has_battery and coord.is_roaming_device)
        else ""
    )
    disp_pwr = int(coord.prefs.display_power_state) if (is_online and not coord.is_ble_tag) else None
    return {
        "ble_beacon_mode": beacon_mode,
        "display_power_state": disp_pwr,
        "ble_transmitter_state": "",
        "ble_transmitter_low_power": False,
    }


def build_discovered_ble_devices(
    hass: HomeAssistant,
    coords: list[LatterCoordinator],
    raw_global_cfg: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return discovered BLE candidate rows excluding already-onboarded Devices and System UUIDs."""
    global_cfg = raw_global_cfg if raw_global_cfg is not None else peek_global_config(hass)
    onboarded_slugs = {c.device_slug for c in coords}
    onboarded_ble_addrs = (
        {c.presence.ble_target_address for c in coords if c.presence.ble_target_address}
        | {
            c.presence.ble_beacon_uuid
            for c in coords
            if not c.is_ble_tag and c.presence.ble_beacon_uuid
        }
        | {DEFAULT_BLE_BEACON_UUID}
    )
    if sys_ble_uuid := str(global_cfg.get(CONF_SYSTEM_BLE_UUID) or "").strip():
        onboarded_ble_addrs.add(sys_ble_uuid)
    return get_discovered_ble_candidates(
        hass,
        onboarded_slugs,
        onboarded_ble_addrs,
    )


# ---------------------------------------------------------------------------
# Presence, Illuminance Calibration & BLE Signature Command Handlers
# ---------------------------------------------------------------------------


async def _cmd_set_ble_scanner_offset(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    scanner_source = str(body.get("scanner_source") or "").strip().upper()
    if not scanner_source:
        raise StudioCommandError("invalid_format", "scanner_source is required")
    raw_offset = body.get("offset_db", 0.0)
    if isinstance(raw_offset, bool):
        raise StudioCommandError("invalid_format", "offset_db must be a number")
    try:
        offset_val = float(raw_offset if raw_offset is not None else 0.0)
    except (TypeError, ValueError) as err:
        raise StudioCommandError("invalid_format", f"Invalid offset_db: {err}") from None
    if not math.isfinite(offset_val):
        raise StudioCommandError("invalid_format", "offset_db must be a finite number")

    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        offsets = normalize_ble_scanner_offsets(live_cfg.get(CONF_BLE_SCANNER_OFFSETS))
        if abs(offset_val) < BLE_OFFSET_ZERO_EPS:
            offsets.pop(scanner_source, None)
        else:
            clamped_new = max(-BLE_OFFSET_MAX_DB, min(BLE_OFFSET_MAX_DB, offset_val))
            offsets[scanner_source] = round(clamped_new, 1)
        _, changed_keys = await async_save_global_config(
            hass, {CONF_BLE_SCANNER_OFFSETS: offsets}
        )
    if changed_keys:
        mark_studio_ble_dirty(hass)
        await async_broadcast_global_config(hass, changed_keys)


async def _cmd_set_area_fusion(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    area_id = str(body.get("area_id") or "").strip()
    if not area_id or ar.async_get(hass).async_get_area(area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{area_id}'")
    allowed_sensors = {s["entity_id"] for s in area_fusion_sensor_choices(hass, area_id)}
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_fusion = live_cfg.get(CONF_AREA_FUSION_CONFIG) or {}
        fusion_cfg = dict(raw_fusion) if isinstance(raw_fusion, dict) else {}
        current_area = fusion_cfg.get(area_id)
        fusion_cfg[area_id] = clean_area_fusion(
            current_area if isinstance(current_area, dict) else {},
            {k: body[k] for k in ("mode", "threshold_pct", "sensors") if k in body},
            allowed_sensors,
        )
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_FUSION_CONFIG: fusion_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        fabric = get_ble_fabric(hass)
        fabric.rebind_fusion_sensor_listener()
        fabric.notify_ble_areas_changed()
        fabric.notify_occupancy_listeners()


def _percentile(sorted_vals: list[float], q: float) -> float:
    """Linearly interpolated percentile (`q` in `0..1`) over a non-empty sorted list."""
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = max(0.0, min(1.0, q)) * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = min(len(sorted_vals) - 1, lo + 1)
    return sorted_vals[lo] + (pos - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _append_non_negative_float(dest: list[float], raw: Any) -> None:
    if raw is None or isinstance(raw, bool):
        return
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return
    if math.isfinite(val) and val >= 0.0:
        dest.append(val)


def compute_illuminance_calibration_from_stats(
    rows: list[Mapping[str, Any]],
) -> tuple[float, float] | None:
    """Derive `(dark_lux, bright_lux)` from hourly HA recorder statistics or history buckets."""
    mins: list[float] = []
    means: list[float] = []
    maxes: list[float] = []
    for row in rows:
        _append_non_negative_float(mins, row.get("min"))
        _append_non_negative_float(means, row.get("mean"))
        _append_non_negative_float(maxes, row.get("max"))
    if not means:
        return None
    mins_sorted = sorted(mins or means)
    means_sorted = sorted(means)
    maxes_sorted = sorted(maxes)
    dark_raw = max(0.0, min(_DARK_LUX_MAX, _percentile(mins_sorted, 0.10)))
    dark_lux = round(dark_raw, 1) if dark_raw < _LUX_DECIMAL_CUTOFF else float(round(dark_raw))

    pos_means = [v for v in means_sorted if v > dark_lux + 0.1]
    pos_maxes = [v for v in maxes_sorted if v > dark_lux + 0.1]
    if len(pos_means) >= _SPARSE_POS_MEAN_CUTOFF:
        bright_raw = _percentile(pos_means, 0.90)
    elif pos_means:
        p90_mean = _percentile(pos_means, 0.90)
        if pos_maxes:
            bright_raw = max(p90_mean, _percentile(pos_maxes, 0.75))
        else:
            bright_raw = (
                p90_mean if len(pos_means) >= _MIN_POS_MEAN_SAMPLES else max(pos_means)
            )
    elif pos_maxes:
        bright_raw = _percentile(pos_maxes, 0.75)
    else:
        bright_raw = _percentile(means_sorted, 0.90)
    bright_raw = max(dark_lux + _BRIGHT_LUX_MIN_DELTA, min(_BRIGHT_LUX_MAX, bright_raw))
    bright_lux = (
        round(bright_raw, 1) if bright_raw < _LUX_DECIMAL_CUTOFF else float(round(bright_raw))
    )
    return (dark_lux, bright_lux)


def _refresh_coordinators_ambient_light(
    hass: HomeAssistant, *, rebind_listeners: bool = False
) -> None:
    """Clear ambient-light deadband caches, optionally rebind Area listeners, and notify coordinators."""
    for coord in iter_coordinators(hass):
        coord.domain_cache.last_ambient_light = ("", None, None)
        if rebind_listeners and not coord.is_ble_tag:
            bind_coordinator_area_listeners(coord)
        coord.domain_cache.invalidate("area_telemetry")


async def _cmd_set_area_illuminance(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    area_id = str(body.get("area_id") or "").strip()
    if not area_id or ar.async_get(hass).async_get_area(area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{area_id}'")
    allowed_sensors = {
        str(s["entity_id"]) for s in all_illuminance_sensor_choices(hass)
    }
    entity_changed = False
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_lux = live_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG) or {}
        lux_cfg = dict(raw_lux) if isinstance(raw_lux, dict) else {}
        current_area = lux_cfg.get(area_id)
        prev_ent = (
            str(current_area.get("entity_id") or "auto")
            if isinstance(current_area, dict)
            else "auto"
        )
        cleaned = clean_area_illuminance(
            current_area if isinstance(current_area, dict) else {},
            {k: body[k] for k in ("entity_id", "dark_lux", "bright_lux") if k in body},
            allowed_sensors,
        )
        entity_changed = str(cleaned.get("entity_id") or "auto") != prev_ent
        lux_cfg[area_id] = cleaned
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_ILLUMINANCE_CONFIG: lux_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        _refresh_coordinators_ambient_light(hass, rebind_listeners=entity_changed)


async def _cmd_set_area_climate(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    area_id = str(body.get("area_id") or "").strip()
    if not area_id or ar.async_get(hass).async_get_area(area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{area_id}'")
    temp_choices, hum_choices = all_climate_sensor_choices(hass)
    allowed_temp = {str(s["entity_id"]) for s in temp_choices}
    allowed_hum = {str(s["entity_id"]) for s in hum_choices}
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_climate = live_cfg.get(CONF_AREA_CLIMATE_CONFIG) or {}
        climate_cfg = dict(raw_climate) if isinstance(raw_climate, dict) else {}
        current_area = climate_cfg.get(area_id)
        cleaned = clean_area_climate(
            current_area if isinstance(current_area, dict) else {},
            {
                k: body[k]
                for k in ("temperature_entity", "humidity_entity")
                if k in body
            },
            allowed_temp,
            allowed_hum,
        )
        if (
            cleaned.get("temperature_entity") == "auto"
            and cleaned.get("humidity_entity") == "auto"
        ):
            climate_cfg.pop(area_id, None)
        else:
            climate_cfg[area_id] = cleaned
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_CLIMATE_CONFIG: climate_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


def _collect_illuminance_targets(
    hass: HomeAssistant, target_area_id: str
) -> tuple[list[tuple[str, str, str, list[str]]], list[str]]:
    area_reg = ar.async_get(hass)
    if target_area_id:
        area_entry = area_reg.async_get_area(target_area_id)
        if area_entry is None:
            raise StudioCommandError("not_found", f"Unknown Area '{target_area_id}'")
        target_areas = [area_entry]
    else:
        target_areas = list(area_reg.async_list_areas())

    area_targets: list[tuple[str, str, str, list[str]]] = []
    skipped: list[str] = []
    for area_entry in target_areas:
        ambient = resolve_area_ambient_light(hass, area_entry.id)
        configured_ent = str(ambient["configured_entity"] or "auto")
        if configured_ent == "disabled":
            skipped.append(area_entry.name)
            continue
        primary_eid = str(ambient["resolved_entity"] or "")
        if configured_ent in ("auto", "average"):
            sensor_eids = [
                str(c["entity_id"])
                for c in area_illuminance_sensor_choices(hass, area_entry.id)
                if c.get("entity_id")
            ]
            if primary_eid and primary_eid not in sensor_eids:
                sensor_eids.insert(0, primary_eid)
            if not primary_eid and sensor_eids:
                primary_eid = sensor_eids[0]
        else:
            eff = primary_eid or clean_entity_id(
                configured_ent,
                ("sensor",),
                strict=False,
                label="entity_id",
            )
            sensor_eids = [eff] if eff else []
            primary_eid = eff

        if not sensor_eids:
            if target_area_id:
                raise StudioCommandError(
                    "invalid_format", f"No illuminance sensor found in {area_entry.name}"
                )
            continue
        area_targets.append((area_entry.id, area_entry.name, primary_eid, sensor_eids))

    if not area_targets:
        raise StudioCommandError("invalid_format", "No illuminance sensors found to calibrate")
    return area_targets, skipped


async def _async_fetch_illuminance_stats(
    hass: HomeAssistant, statistic_ids: list[str]
) -> Mapping[str, Sequence[Mapping[str, Any]]]:
    try:
        from homeassistant.components.recorder.statistics import statistics_during_period
        from homeassistant.helpers.recorder import get_instance

        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=_RECORDER_CALIBRATION_DAYS)
        rec = get_instance(hass)
        return await rec.async_add_executor_job(
            statistics_during_period,
            hass,
            start_dt,
            end_dt,
            set(statistic_ids),
            "hour",
            None,
            {"min", "mean", "max"},
        )
    except Exception as err:
        _LOGGER.debug("Recorder statistics unavailable for illuminance calibration: %s", err)
        raise StudioCommandError(
            "command_failed",
            "Recorder hourly statistics are unavailable for ambient light calibration",
        ) from err


def _extract_history_state_sample(item: Any) -> tuple[datetime, float] | None:
    if isinstance(item, Mapping):
        raw_val = item.get("state")
        raw_ts = item.get("last_updated") or item.get("last_changed")
    else:
        raw_val = getattr(item, "state", None)
        raw_ts = getattr(item, "last_updated", None) or getattr(
            item, "last_changed", None
        )
    if raw_val is None or isinstance(raw_val, bool):
        return None
    try:
        val = float(raw_val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0.0:
        return None
    ts = dt_util.parse_datetime(raw_ts) if isinstance(raw_ts, str) else raw_ts
    if not isinstance(ts, datetime):
        return None
    return dt_util.as_utc(ts).replace(minute=0, second=0, microsecond=0), val


def _bucket_history_states_by_hour(
    states: Sequence[Any],
) -> list[dict[str, float]]:
    buckets: dict[datetime, list[float]] = {}
    for item in states:
        sample = _extract_history_state_sample(item)
        if sample is not None:
            buckets.setdefault(sample[0], []).append(sample[1])
    return [
        {
            "min": min(vals),
            "mean": sum(vals) / len(vals),
            "max": max(vals),
        }
        for _hour, vals in sorted(buckets.items())
        if vals
    ]


async def _async_fetch_illuminance_history_buckets(
    hass: HomeAssistant, entity_ids: list[str]
) -> dict[str, list[dict[str, float]]]:
    """Fallback to 3-day raw recorder history bucketed by UTC hour when statistics are empty."""
    if not entity_ids:
        return {}
    try:
        from homeassistant.components.recorder.history import get_significant_states
        from homeassistant.helpers.recorder import get_instance

        end_dt = dt_util.utcnow()
        start_dt = end_dt - timedelta(days=_RECORDER_HISTORY_FALLBACK_DAYS)
        rec = get_instance(hass)
        raw_history = await rec.async_add_executor_job(
            get_significant_states,
            hass,
            start_dt,
            end_dt,
            list(entity_ids),
            None,
            True,
            False,
            False,
            True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Recorder history fallback unavailable for illuminance calibration: %s", err)
        return {}
    if not isinstance(raw_history, Mapping):
        return {}
    out: dict[str, list[dict[str, float]]] = {}
    for eid in entity_ids:
        rows = _bucket_history_states_by_hour(raw_history.get(eid) or ())
        if rows:
            out[eid] = rows
    return out


def _apply_area_calibration_bounds(
    hass: HomeAssistant,
    lux_cfg: dict[str, Any],
    target: tuple[str, str, str, list[str]],
    stats_by_eid: Mapping[str, Sequence[Mapping[str, Any]]],
) -> dict[str, Any] | None:
    aid, aname, primary_eid, sensor_eids = target
    per_sensor: dict[str, tuple[float, float, int]] = {}
    for eid in sensor_eids:
        rows = list(stats_by_eid.get(eid) or [])
        cal = compute_illuminance_calibration_from_stats(rows)
        if cal is not None:
            per_sensor[eid] = (cal[0], cal[1], len(rows))
    if not per_sensor:
        return None
    eff_primary = primary_eid if primary_eid in per_sensor else next(iter(per_sensor))
    dark_lux, bright_lux, sample_count = per_sensor[eff_primary]
    cur = dict(lux_cfg.get(aid) or {}) if isinstance(lux_cfg.get(aid), dict) else {}
    raw_bounds = cur.get("sensor_bounds")
    bounds: dict[str, dict[str, float]] = (
        dict(raw_bounds) if isinstance(raw_bounds, Mapping) else {}
    )
    for eid, (d_lux, b_lux, _cnt) in per_sensor.items():
        bounds[eid] = {"dark_lux": d_lux, "bright_lux": b_lux}
    cur["dark_lux"] = dark_lux
    cur["bright_lux"] = bright_lux
    cur["calibrated_entity_id"] = eff_primary
    cur["sensor_bounds"] = bounds
    lux_cfg[aid] = cur
    st = hass.states.get(eff_primary)
    unit = (
        str(st.attributes.get("unit_of_measurement") or "lx").strip() or "lx"
        if st is not None
        else "lx"
    )
    return {
        "area_id": aid,
        "area_name": aname,
        "entity_id": eff_primary,
        "dark_lux": dark_lux,
        "bright_lux": bright_lux,
        "unit": unit,
        "samples": sample_count,
    }


async def _cmd_calibrate_area_illuminance(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if "recorder" not in hass.config.components:
        raise StudioCommandError(
            "not_supported",
            "Home Assistant recorder component is not enabled for ambient light calibration",
        )
    target_area_id = str(body.get("area_id") or "").strip()
    area_targets, skipped = _collect_illuminance_targets(hass, target_area_id)
    all_eids = sorted({eid for _, _, _, eids in area_targets for eid in eids})
    try:
        async with asyncio.timeout(_UPDATE_ENTITY_TIMEOUT_S):
            stats_by_eid: dict[str, Sequence[Mapping[str, Any]]] = dict(
                await _async_fetch_illuminance_stats(hass, all_eids)
            )
            missing_eids = [eid for eid in all_eids if not stats_by_eid.get(eid)]
            if missing_eids:
                hist_buckets = await _async_fetch_illuminance_history_buckets(
                    hass, missing_eids
                )
                stats_by_eid.update(hist_buckets)
    except TimeoutError:
        raise StudioCommandError(
            "command_failed", "Illuminance calibration timed out"
        ) from None

    calibrated: list[dict[str, Any]] = []
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_lux = live_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG) or {}
        lux_cfg = dict(raw_lux) if isinstance(raw_lux, dict) else {}
        for target in area_targets:
            result = _apply_area_calibration_bounds(hass, lux_cfg, target, stats_by_eid)
            if result is None:
                skipped.append(target[1])
            else:
                calibrated.append(result)
        if not calibrated:
            raise StudioCommandError(
                "invalid_format",
                "Not enough recorded illuminance history yet (wait for hourly statistics)",
            )
        _, changed_keys = await async_save_global_config(
            hass, {CONF_AREA_ILLUMINANCE_CONFIG: lux_cfg}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        _refresh_coordinators_ambient_light(hass)

    extra["calibrated"] = calibrated
    extra["skipped"] = skipped
    log_studio_event(
        hass, "INFO", "system", f"Auto-calibrated ambient light for {len(calibrated)} Area(s)"
    )


async def _cmd_capture_ble_area_signature(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    target_area_id = str(body.get("area_id") or "").strip()
    survey_id = str(body.get("survey_subentry_id") or "").strip()
    if not target_area_id:
        raise StudioCommandError("invalid_format", "area_id is required")
    if ar.async_get(hass).async_get_area(target_area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{target_area_id}'")
    if not survey_id:
        raise StudioCommandError(
            "invalid_format", "survey_subentry_id is required: select the BLE survey Device"
        )
    survey_coord = find_by_subentry_id(iter_coordinators(hass), survey_id)
    if survey_coord is None:
        raise StudioCommandError("not_found", f"No Latter Device with subentry_id '{survey_id}'")
    tracker = survey_coord.presence.ble_tracker
    if tracker is None:
        raise StudioCommandError(
            "not_supported",
            f"{survey_coord.device_title} has no BLE tracker: enable Track the Area with BLE proxies for it first",
        )

    scanners_sig = tracker.capture_area_signature()
    if not scanners_sig:
        raise StudioCommandError(
            "not_ready",
            "No fresh Bluetooth proxy readings yet for this Device — wait a few seconds and try again",
        )

    mode = str(body.get("mode") or "add").strip().lower()
    if mode not in ("add", "replace"):
        raise StudioCommandError("invalid_format", f"Unknown signature capture mode '{mode}'")

    captured_at = dt_util.utcnow().isoformat(timespec="seconds")
    new_spot = {
        "scanners": scanners_sig,
        "captured_at": captured_at,
        "sample_count": sum(int(v.get("n", 1)) for v in scanners_sig.values()),
    }

    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_sigs = live_cfg.get(CONF_BLE_AREA_SIGNATURES)
        signatures = dict(raw_sigs) if isinstance(raw_sigs, dict) else {}
        existing_spots = (
            []
            if mode == "replace"
            else extract_signature_spots(signatures.get(target_area_id))
        )
        next_spots = [*existing_spots, new_spot][-MAX_SIGNATURE_SPOTS:]
        signatures[target_area_id] = {
            "spots": next_spots,
            "captured_at": captured_at,
            "sample_count": sum(
                int(sp["sample_count"])
                for sp in next_spots
                if isinstance(sp.get("sample_count"), int)
            ),
        }
        _, changed_keys = await async_save_global_config(
            hass, {CONF_BLE_AREA_SIGNATURES: signatures}
        )
    if changed_keys:
        mark_studio_ble_dirty(hass)
        await async_broadcast_global_config(hass, changed_keys)
    get_ble_fabric(hass).notify_ble_areas_changed()
    survey_coord.presence.set_active_area(
        target_area_id, handoff_media=False, sync_device_registry=True
    )


async def _cmd_clear_ble_area_signature(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    target_area_id = str(body.get("area_id") or "").strip()
    if not target_area_id:
        raise StudioCommandError("invalid_format", "area_id is required")
    if ar.async_get(hass).async_get_area(target_area_id) is None:
        raise StudioCommandError("not_found", f"Unknown Area '{target_area_id}'")
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        raw_sigs = live_cfg.get(CONF_BLE_AREA_SIGNATURES)
        signatures = dict(raw_sigs) if isinstance(raw_sigs, dict) else {}
        signatures.pop(target_area_id, None)
        _, changed_keys = await async_save_global_config(
            hass, {CONF_BLE_AREA_SIGNATURES: signatures}
        )
    if changed_keys:
        mark_studio_ble_dirty(hass)
        await async_broadcast_global_config(hass, changed_keys)


def _normalize_ble_target_key(raw: str) -> str:
    s = str(raw or "").strip()
    if not s:
        return ""
    if re.fullmatch(r"(?:[0-9a-fA-F]{2}[:\-]){5}[0-9a-fA-F]{2}|[0-9a-fA-F]{12}", s):
        return str(dr.format_mac(s)).upper()
    low = s.lower()
    return low[len(_IBEACON_PREFIX) :].strip() if low.startswith(_IBEACON_PREFIX) else low


def _ensure_ble_target_unique(
    hass: HomeAssistant, system_entry: Any, target_slug: str, target_addr: str
) -> None:
    norm_key = _normalize_ble_target_key(target_addr)
    for existing in iter_coordinators(hass):
        if existing.device_slug == target_slug:
            raise StudioCommandError(
                "already_configured", f"A Device named '{target_slug}' already exists"
            )
        existing_addr = str(existing.presence.ble_target_address or "").strip()
        if norm_key and existing_addr and _normalize_ble_target_key(existing_addr) == norm_key:
            raise StudioCommandError(
                "already_configured",
                f"Target '{target_addr}' is already tracked by '{existing.device_slug}'",
            )
    for sub in system_entry.subentries.values():
        sub_addr = str(sub.data.get(CONF_BLE_TARGET_ADDRESS) or "").strip()
        if norm_key and sub_addr and _normalize_ble_target_key(sub_addr) == norm_key:
            raise StudioCommandError(
                "already_configured", f"Target '{target_addr}' is already configured in Latter"
            )


async def _cmd_add_ble_device(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        prev_rev = get_system_config_rev(hass)
        system_entries = hass.config_entries.async_entries(DOMAIN)
        if not system_entries:
            raise StudioCommandError("not_found", "Latter System entry is not set up")
        raw_name = str(body.get("name") or "").strip()
        target_addr = str(body.get("target_address") or "").strip()
        raw_person = str(body.get("assigned_person") or "").strip()
        assigned_person = (
            clean_entity_id(raw_person, ("person",), strict=False, label="assigned_person")
            if raw_person
            else ""
        )
        if raw_person and not assigned_person:
            raise StudioCommandError(
                "invalid_format",
                f"Expected a person.* entity for assigned_person, got '{raw_person}'",
            )
        if (
            assigned_person
            and hass.states.get(assigned_person) is None
            and er.async_get(hass).async_get(assigned_person) is None
        ):
            raise StudioCommandError(
                "invalid_format",
                f"Unknown person entity '{assigned_person}'",
            )
        raw_cat = str(body.get(CONF_BLE_CATEGORY) or DEFAULT_BLE_CATEGORY).strip().lower()
        if raw_cat not in ("auto", "phone", "ble_tag"):
            raise StudioCommandError("invalid_format", f"Unknown BLE category '{raw_cat}'")
        target_slug = normalize_device_slug(raw_name) if raw_name else ""
        if not target_slug or target_slug == "esphome_device" or not target_addr:
            raise StudioCommandError("invalid_format", "A BLE tag needs a name and a target address")
        _ensure_ble_target_unique(hass, system_entries[0], target_slug, target_addr)
    flow_res = await hass.config_entries.subentries.async_init(
        (system_entries[0].entry_id, SUBENTRY_BLE_TAG),
        context={"source": "user"},
        data={
            "name": raw_name,
            CONF_BLE_TARGET_ADDRESS: target_addr,
            CONF_BLE_CATEGORY: raw_cat,
            CONF_ASSIGNED_PERSON: assigned_person,
        },
    )
    if isinstance(flow_res, Mapping) and flow_res.get("type") != "create_entry":
        reason = str(
            flow_res.get("reason")
            or next(iter((flow_res.get("errors") or {}).values()), "")
            or "invalid_format"
        )
        raise StudioCommandError(reason, f"Could not add BLE tag '{raw_name}' ({reason})")
    async with get_system_config_lock(hass):
        if get_system_config_rev(hass) <= prev_rev:
            await async_persist_global_config_snapshot(hass, bump_rev=True)
        extra["_rev_mutated"] = True
    adopted_ble = next(
        (c for c in iter_coordinators(hass) if c.device_slug == target_slug), None
    )
    matched_sub = (
        adopted_ble.subentry_id
        if adopted_ble is not None
        else next(
            (
                sub.subentry_id
                for sub in system_entries[0].subentries.values()
                if sub.subentry_type == SUBENTRY_BLE_TAG
                and str(sub.data.get(CONF_DEVICE_SLUG) or "") == target_slug
            ),
            "",
        )
    )
    if matched_sub:
        extra["adopted_subentry_id"] = matched_sub
    mark_studio_ble_dirty(hass)


PRESENCE_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "set_ble_scanner_offset": _schema({
        vol.Required("scanner_source"): _str_cap(128),
        vol.Optional("offset_db"): vol.Any(_non_bool_number, None),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_area_fusion": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("mode"): _str_cap(32),
        vol.Optional("threshold_pct"): vol.Any(_non_bool_number, str),
        vol.Optional("sensors"): [_str_cap(128)],
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_area_illuminance": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("entity_id"): _str_cap(128),
        vol.Optional("dark_lux"): vol.Any(_non_bool_number, str),
        vol.Optional("bright_lux"): vol.Any(_non_bool_number, str),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_area_climate": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("temperature_entity"): _str_cap(128),
        vol.Optional("humidity_entity"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "calibrate_area_illuminance": _schema({
        vol.Optional("area_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "capture_ble_area_signature": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("survey_subentry_id"): _str_cap(128),
        vol.Optional("mode"): _str_cap(16),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "clear_ble_area_signature": _schema({
        vol.Required("area_id"): _str_cap(128),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "add_ble_device": _schema({
        vol.Required("name"): _str_cap(64),
        vol.Required("target_address"): _str_cap(128),
        vol.Optional("assigned_person"): _str_cap(128),
        vol.Optional(CONF_BLE_CATEGORY): _str_cap(32),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

PRESENCE_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "set_ble_scanner_offset": _cmd_set_ble_scanner_offset,
    "set_area_fusion": _cmd_set_area_fusion,
    "set_area_illuminance": _cmd_set_area_illuminance,
    "set_area_climate": _cmd_set_area_climate,
    "calibrate_area_illuminance": _cmd_calibrate_area_illuminance,
    "capture_ble_area_signature": _cmd_capture_ble_area_signature,
    "clear_ble_area_signature": _cmd_clear_ble_area_signature,
    "add_ble_device": _cmd_add_ble_device,
}
