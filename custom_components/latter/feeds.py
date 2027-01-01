"""Site-level Calendar Agenda, Weather Forecast, and Sun/Moon Sky Telemetry Feeds."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime, timedelta
import logging
from typing import Any, Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import DEFAULT_SITE_ID
from .hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_latter_system,
    resolve_entity_display_name,
)
from .protocol_codec import (
    CALENDAR_SOURCES_MAX,
    CALENDAR_WINDOW_MAX_EVENTS,
    FORECAST_MAX_RECORDS,
    bind_proto_truncation_tracker,
    calendar_agenda_records,
    calendar_locations_records,
    calendar_sources_records,
    encode_proto_json,
    forecast_records,
    ha_value,
    normalize_temp_unit,
    pack_weather_forecast_fields,
    parse_opt_float,
    parse_opt_round_int,
)
from .site_runtime import get_site_runtime

_LOGGER = logging.getLogger(__name__)

MAX_AGENDA_EVENTS: Final = 25
DAY_ABBR: Final[tuple[str, ...]] = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
MOON_PHASES: Final[tuple[str, ...]] = (
    "new_moon",
    "waxing_crescent",
    "first_quarter",
    "waxing_gibbous",
    "full_moon",
    "waning_gibbous",
    "last_quarter",
    "waning_crescent",
)
_REF_NEW_MOON_UTC_S: Final = 947182440.0  # 2000-01-06 18:14:00 UTC
_SYNODIC_MONTH_S: Final = 29.53058867 * 86400.0
_MOON_BUCKET_COUNT: Final = 8
_COLOR_PALETTE_MOD: Final = 6
_CAL_CREATE_FLAG: Final = 1
_CAL_DELETE_FLAG: Final = 2
_MAX_CAL_IDX: Final = 7
_MINUTES_PER_HOUR: Final = 60
_MIDNIGHT_END_MIN: Final = 1440
_DEFAULT_AGENDA_DAYS: Final = 30
_MAX_LOOKAHEAD_DAYS: Final = 60


def _round_opt_float(val: Any) -> float | None:
    """Parse an optional finite float rounded to 1 decimal place."""
    parsed = parse_opt_float(val)
    return round(parsed, 1) if parsed is not None else None


def compute_moon_phase(utc_timestamp_s: float) -> str:
    """Compute the canonical 8-bucket Home Assistant moon phase for `utc_timestamp_s`."""
    frac = ((float(utc_timestamp_s) - _REF_NEW_MOON_UTC_S) / _SYNODIC_MONTH_S) % 1.0
    idx = int((frac * float(_MOON_BUCKET_COUNT)) + 0.5) % _MOON_BUCKET_COUNT
    return MOON_PHASES[idx]


def read_sun_and_moon_fields(hass: HomeAssistant) -> dict[str, Any]:
    """Read `sun.sun` and `sensor.moon_phase` (falling back to astronomical computation)."""
    sun_obj = hass.states.get("sun.sun")
    sun_attrs = sun_obj.attributes if sun_obj is not None else {}

    moon_val = ""
    for moon_ent in ("sensor.moon_phase", "sensor.moon"):
        st = hass.states.get(moon_ent)
        if st is not None and (cand := ha_value(st.state)) in MOON_PHASES:
            moon_val = cand
            break
    if not moon_val:
        moon_val = compute_moon_phase(dt_util.utcnow().timestamp())

    return {
        "sun_state": ha_value(sun_obj.state) if sun_obj is not None else "",
        "sun_elevation": parse_opt_round_int(sun_attrs.get("elevation")),
        "sun_azimuth": parse_opt_round_int(sun_attrs.get("azimuth")),
        "sun_next_rising": ha_value(sun_attrs.get("next_rising")),
        "sun_next_setting": ha_value(sun_attrs.get("next_setting")),
        "moon_phase": moon_val,
    }


def discover_calendars(hass: HomeAssistant, configured: list[str]) -> list[str]:
    """Return configured calendar entity_ids or auto-discover indexed calendars."""
    if configured:
        valid = [c for c in configured if hass.states.get(c) is not None]
        if valid:
            return valid
    return [
        state_obj.entity_id
        for state_obj in get_area_state_index(hass).states_for_domain("calendar")
        if state_obj.state not in ("unavailable", "unknown")
    ]


def build_calendar_sources_and_locations(
    hass: HomeAssistant,
    calendar_entities: list[str],
    recent_locations: Iterable[str] = (),
) -> tuple[list[dict[str, Any]], list[str]]:
    """Build Protocol v1 `calendars_meta` and `locations_catalog` records for `calendar_agenda`."""
    targets = discover_calendars(hass, calendar_entities)[:CALENDAR_SOURCES_MAX]
    has_create_svc = hass.services.has_service("calendar", "create_event")
    sources: list[dict[str, Any]] = []
    for idx, cal_id in enumerate(targets):
        st = hass.states.get(cal_id)
        attrs = st.attributes if st is not None else {}
        label = resolve_entity_display_name(
            hass,
            cal_id,
            st,
            fallback=cal_id.split(".", 1)[-1].replace("_", " ").title(),
        )
        if st is not None and "supported_features" in attrs:
            feats = int(attrs.get("supported_features") or 0)
            can_create = (feats & _CAL_CREATE_FLAG) != 0
            can_delete = (feats & _CAL_DELETE_FLAG) != 0
        else:
            can_create = has_create_svc
            can_delete = False
        sources.append(
            {
                "entity_id": cal_id,
                "label": label,
                "color_idx": idx % _COLOR_PALETTE_MOD,
                "can_create": can_create,
                "can_delete": can_delete,
            }
        )

    loc_candidates: list[str] = [
        z_name
        for zone_st in get_area_state_index(hass).states_for_domain("zone")
        if zone_st.state not in ("unavailable", "unknown")
        and (
            z_name := resolve_entity_display_name(
                hass,
                zone_st.entity_id,
                zone_st,
                fallback=zone_st.entity_id.split(".", 1)[-1].replace("_", " ").title(),
            )
        )
    ]
    loc_candidates.extend(str(loc) for loc in recent_locations if loc)
    return calendar_sources_records(sources), calendar_locations_records(loc_candidates)


def _compute_timed_event_end(
    local_start: datetime, start_date: date, start_min: int, end_raw: str
) -> tuple[date, int]:
    parsed_end = dt_util.parse_datetime(end_raw) if end_raw else None
    if parsed_end is None:
        return start_date, min(_MIDNIGHT_END_MIN, start_min + _MINUTES_PER_HOUR)
    local_end = dt_util.as_local(parsed_end)
    if local_end <= local_start:
        return start_date, min(_MIDNIGHT_END_MIN, start_min + _MINUTES_PER_HOUR)
    if (
        local_end.hour == 0
        and local_end.minute == 0
        and local_end.second == 0
        and local_end.date() > start_date
    ):
        return local_end.date() - timedelta(days=1), _MIDNIGHT_END_MIN
    return local_end.date(), local_end.hour * _MINUTES_PER_HOUR + local_end.minute


def _compute_all_day_event_end(start_date: date, end_raw: str) -> date:
    end_d = dt_util.parse_date(end_raw) if end_raw else None
    if end_d is None and end_raw and (parsed_end_dt := dt_util.parse_datetime(end_raw)) is not None:
        end_d = dt_util.as_local(parsed_end_dt).date()
    return max(start_date, end_d - timedelta(days=1)) if end_d else start_date


def _parse_event_dict(
    ev: dict[str, Any], cal_id: str, now_local: datetime, cal_idx: int = 0
) -> dict[str, Any] | None:
    """Parse one event from `calendar.get_events` into a normalized structure."""
    start_raw = ev.get("start")
    if not start_raw:
        return None

    start_str = str(start_raw).strip()
    parsed_date: date | None = (
        start_raw
        if isinstance(start_raw, date) and not isinstance(start_raw, datetime)
        else (
            dt_util.parse_date(start_str)
            if "T" not in start_str and " " not in start_str
            else None
        )
    )
    if parsed_date is not None:
        is_all_day = True
        parsed_start: datetime | None = datetime.combine(
            parsed_date, datetime.min.time(), tzinfo=now_local.tzinfo
        )
    else:
        is_all_day = False
        parsed_start = dt_util.parse_datetime(start_str)
    if parsed_start is None:
        return None

    local_start = dt_util.as_local(parsed_start)
    start_date = local_start.date()
    end_raw = str(ev.get("end") or "")
    if is_all_day:
        start_min, end_min = -1, -1
        inclusive_end = _compute_all_day_event_end(start_date, end_raw)
    else:
        start_min = local_start.hour * _MINUTES_PER_HOUR + local_start.minute
        inclusive_end, end_min = _compute_timed_event_end(local_start, start_date, start_min, end_raw)

    return {
        "summary": str(ev.get("summary") or "Event").strip() or "Event",
        "start_dt": local_start,
        "start_raw": str(start_raw),
        "end_raw": end_raw,
        "start_ymd": start_date.isoformat(),
        "end_ymd": inclusive_end.isoformat(),
        "start_min": start_min,
        "end_min": end_min,
        "location": str(ev.get("location") or "").strip(),
        "description": str(ev.get("description") or "").strip(),
        "uid": str(ev.get("uid") or "").strip(),
        "recurrence_id": str(ev.get("recurrence_id") or "").strip(),
        "calendar_id": cal_id,
        "cal_idx": max(0, min(_MAX_CAL_IDX, int(cal_idx))),
        "all_day": is_all_day,
    }


_WEATHER_FORECAST_DAILY_BIT: Final = 1
_WEATHER_FORECAST_TWICE_DAILY_BIT: Final = 4


class CalendarTransientError(Exception):
    """Raised when every configured calendar source fails during a refresh."""


async def _gather_calendar_events(
    hass: HomeAssistant,
    targets: list[str],
    start_iso: str,
    end_iso: str,
    now_local: datetime,
) -> tuple[list[dict[str, Any]], bool]:
    responses = await asyncio.gather(
        *(
            hass.services.async_call(
                "calendar",
                "get_events",
                {"entity_id": cal_id, "start_date_time": start_iso, "end_date_time": end_iso},
                blocking=True,
                return_response=True,
            )
            for cal_id in targets
        ),
        return_exceptions=True,
    )
    raw_events: list[dict[str, Any]] = []
    failed_count = 0
    for cal_idx, (cal_id, resp) in enumerate(zip(targets, responses, strict=False)):
        if isinstance(resp, BaseException):
            failed_count += 1
            _LOGGER.debug("calendar.get_events failed for %s: %s", cal_id, resp)
            continue
        cal_data = resp.get(cal_id) if isinstance(resp, dict) else None
        raw_ev_list = cal_data.get("events") if isinstance(cal_data, dict) else None
        events_list = raw_ev_list if isinstance(raw_ev_list, list) else []
        raw_events.extend(
            parsed
            for ev in events_list
            if isinstance(ev, dict)
            and (parsed := _parse_event_dict(ev, cal_id, now_local, cal_idx=cal_idx)) is not None
        )
    return raw_events, bool(targets) and failed_count == len(targets)


async def async_fetch_raw_calendar_events(
    hass: HomeAssistant,
    calendar_entities: list[str],
    days: int = _DEFAULT_AGENDA_DAYS,
    max_events: int = MAX_AGENDA_EVENTS,
    *,
    raise_on_all_failed: bool = False,
    site_id: str = DEFAULT_SITE_ID,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch and deduplicate upcoming events once across calendars for the entire Site."""
    targets = discover_calendars(hass, calendar_entities)[:CALENDAR_SOURCES_MAX]
    if not targets:
        return [], []

    now_utc = dt_util.utcnow()
    now_local = dt_util.now()
    lookahead_days = max(1, min(int(days or _DEFAULT_AGENDA_DAYS), _MAX_LOOKAHEAD_DAYS))
    end_utc = now_utc + timedelta(days=lookahead_days)

    raw_events, all_failed = await _gather_calendar_events(
        hass, targets, now_utc.isoformat(), end_utc.isoformat(), now_local
    )
    if all_failed and raise_on_all_failed:
        raise CalendarTransientError("All configured calendar sources failed")
    raw_events.sort(key=lambda x: (x["start_dt"], x["summary"].lower(), x["calendar_id"]))

    seen: set[tuple[str, str]] = set()
    unique_events: list[dict[str, Any]] = []
    for ev in raw_events:
        dedup_key = (ev["summary"].lower(), ev["start_dt"].isoformat())
        if dedup_key not in seen:
            seen.add(dedup_key)
            unique_events.append(ev)
            if len(unique_events) >= max_events:
                break

    today = now_local.date()
    with bind_proto_truncation_tracker(
        get_site_runtime(hass, site_id).proto_truncations
    ):
        records = calendar_agenda_records(unique_events, today)
    raw_rows: list[dict[str, Any]] = [
        {
            "time_label": str(rec.get("t") or ""),
            "title": str(rec.get("ti") or ""),
            "location": str(rec.get("l") or ""),
            "start": ev["start_raw"],
            "end": ev["end_raw"],
        }
        for ev, rec in zip(unique_events, records, strict=True)
    ]
    return records, raw_rows


def build_calendar_browse_items(
    raw_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build device-scoped calendar browse slots from fetched event rows."""
    slot_items: list[dict[str, Any]] = []
    for idx, row in enumerate(raw_rows):
        time_label = str(row["time_label"] or "")
        title = str(row["title"] or "")
        location = str(row["location"] or "")
        encoded_id = encode_proto_json([time_label, title, location])
        slot_items.append(
            {
                "name": f"{time_label}: {title}",
                "id": encoded_id,
                "type": "calendar_event",
                "active": idx == 0,
                "summary": title,
                "start": row["start"],
                "end": row["end"],
                "location": location,
            }
        )
    return slot_items


async def async_fetch_calendar_agenda(
    hass: HomeAssistant,
    calendar_entities: list[str],
    days: int = _DEFAULT_AGENDA_DAYS,
    max_events: int = MAX_AGENDA_EVENTS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch upcoming events across calendars with `calendar.get_events`."""
    records, raw_rows = await async_fetch_raw_calendar_events(
        hass, calendar_entities, days=days, max_events=max_events
    )
    return records, build_calendar_browse_items(raw_rows)


def _resolve_hass_temp_unit(hass: HomeAssistant | None, raw_attr: Any = None) -> str:
    """Resolve `'C'` or `'F'` from a weather entity attribute or Home Assistant unit system."""
    if unit := normalize_temp_unit(raw_attr):
        return unit
    if hass is not None:
        cfg = getattr(hass, "config", None)
        units = getattr(cfg, "units", None) if cfg is not None else None
        if units is not None and (unit := normalize_temp_unit(getattr(units, "temperature_unit", None))):
            return unit
    return ""


def _parse_forecast_days(forecasts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    days: list[dict[str, Any]] = []
    for item in forecasts:
        raw_dt = str(item.get("datetime") or "").strip()
        if (parsed := dt_util.parse_datetime(raw_dt)) is not None:
            weekday_idx = dt_util.as_local(parsed).weekday()
        elif (parsed_d := dt_util.parse_date(raw_dt)) is not None:
            weekday_idx = parsed_d.weekday()
        else:
            continue
        days.append(
            {
                "day": DAY_ABBR[weekday_idx],
                "condition": str(item.get("condition") or ""),
                "high": _round_opt_float(item.get("temperature")),
                "low": _round_opt_float(item.get("templow")),
            }
        )
    return days


def _parse_twice_daily_forecast_days(
    forecasts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_date: dict[str, dict[str, Any]] = {}
    for item in forecasts:
        raw_dt = str(item.get("datetime") or "").strip()
        if (parsed := dt_util.parse_datetime(raw_dt)) is not None:
            local_d = dt_util.as_local(parsed).date()
        elif (parsed_d := dt_util.parse_date(raw_dt)) is not None:
            local_d = parsed_d
        else:
            continue
        key = local_d.isoformat()
        bucket = by_date.setdefault(
            key,
            {
                "day": DAY_ABBR[local_d.weekday()],
                "condition": "",
                "high": None,
                "low": None,
            },
        )
        is_daytime = item.get("is_daytime")
        temp = _round_opt_float(item.get("temperature"))
        templow = _round_opt_float(item.get("templow"))
        cond = str(item.get("condition") or "")
        if is_daytime is False:
            if bucket["low"] is None:
                bucket["low"] = temp if temp is not None else templow
            if not bucket["condition"] and cond:
                bucket["condition"] = cond
        else:
            if bucket["high"] is None and temp is not None:
                bucket["high"] = temp
            if bucket["low"] is None and templow is not None:
                bucket["low"] = templow
            if cond:
                bucket["condition"] = cond
    return list(by_date.values())


def _weather_forecast_types_for_state(state_obj: Any) -> tuple[str, ...]:
    raw_sf = state_obj.attributes.get("supported_features")
    if raw_sf is None or isinstance(raw_sf, bool):
        return ("daily", "twice_daily")
    try:
        sf = int(raw_sf)
    except (TypeError, ValueError):
        return ("daily", "twice_daily")
    types: list[str] = []
    if sf & _WEATHER_FORECAST_DAILY_BIT:
        types.append("daily")
    if sf & _WEATHER_FORECAST_TWICE_DAILY_BIT:
        types.append("twice_daily")
    return tuple(types) if types else ("daily",)


async def _async_query_weather_forecasts(
    hass: HomeAssistant, weather_entity: str, state_obj: Any
) -> tuple[str, list[dict[str, Any]]]:
    for fc_type in _weather_forecast_types_for_state(state_obj):
        try:
            resp = await hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": weather_entity, "type": fc_type},
                blocking=True,
                return_response=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "weather.get_forecasts(%s) failed for %s: %s",
                fc_type,
                weather_entity,
                err,
            )
            continue
        if isinstance(resp, dict):
            entry_data = resp.get(weather_entity)
            raw_fc = entry_data.get("forecast") if isinstance(entry_data, dict) else None
            if isinstance(raw_fc, list):
                items = [f for f in raw_fc if isinstance(f, dict)]
                if items:
                    return fc_type, items
    return "daily", []


async def async_fetch_weather_snapshot(
    hass: HomeAssistant,
    weather_entity: str | None,
    *,
    fetch_forecasts: bool = True,
    prev_forecasts: tuple[list[dict[str, Any]], float | None, float | None] | None = None,
    site_id: str = DEFAULT_SITE_ID,
) -> tuple[list[dict[str, Any]], dict[str, Any]] | None:
    """Fetch the daily/twice-daily forecast with `weather.get_forecasts`; return `(forecast_5d, weather + sky)`."""
    sky = read_sun_and_moon_fields(hass)
    if not weather_entity:
        return [], {
            "condition": "",
            "temperature": None,
            "humidity": None,
            "wind_speed": None,
            "wind_bearing": None,
            "high": None,
            "low": None,
            "temp_unit": _resolve_hass_temp_unit(hass),
            **sky,
        }

    state_obj = hass.states.get(weather_entity)
    if state_obj is None:
        return None

    attrs = state_obj.attributes
    temp_unit = _resolve_hass_temp_unit(hass, attrs.get("temperature_unit"))
    fc_recs: list[dict[str, Any]]
    today_high: float | None
    today_low: float | None
    if not fetch_forecasts and prev_forecasts is not None:
        fc_recs, today_high, today_low = prev_forecasts
    else:
        fc_type, forecasts = await _async_query_weather_forecasts(
            hass, weather_entity, state_obj
        )
        days = (
            _parse_twice_daily_forecast_days(forecasts)
            if fc_type == "twice_daily"
            else _parse_forecast_days(forecasts)
        )
        if days:
            with bind_proto_truncation_tracker(
                get_site_runtime(hass, site_id).proto_truncations
            ):
                fc_recs = forecast_records(days[:FORECAST_MAX_RECORDS])
            today_high = days[0].get("high")
            today_low = days[0].get("low")
        elif prev_forecasts is not None and prev_forecasts[0]:
            fc_recs, today_high, today_low = prev_forecasts
        else:
            fc_recs = []
            today_high = None
            today_low = None

    return fc_recs, {
        "condition": ha_value(state_obj.state),
        "temperature": _round_opt_float(attrs.get("temperature")),
        "humidity": _round_opt_float(attrs.get("humidity")),
        "wind_speed": _round_opt_float(attrs.get("wind_speed")),
        "wind_bearing": _round_opt_float(attrs.get("wind_bearing")),
        "high": today_high,
        "low": today_low,
        "temp_unit": temp_unit,
        **sky,
    }


def init_weather_attributes(pack_fn: Callable[..., tuple[int, str]]) -> dict[str, Any]:
    """Build initial unknown `weather_attributes` dictionary for a fresh coordinator."""
    w_rev, w_payload = pack_fn("weather_forecast", *pack_weather_forecast_fields())
    return {
        "condition": "",
        "temperature": None,
        "humidity": None,
        "wind_speed": None,
        "wind_bearing": None,
        "high": None,
        "low": None,
        "sun_state": "",
        "sun_elevation": None,
        "sun_azimuth": None,
        "sun_next_rising": "",
        "sun_next_setting": "",
        "moon_phase": "",
        "temp_unit": "",
        "rev": w_rev,
        "payload": w_payload,
    }


@callback
def apply_coordinator_calendar_snapshot(
    coordinator: Any, records: list[dict[str, Any]], raw_rows: list[dict[str, Any]]
) -> None:
    """Apply a Site-level calendar agenda snapshot."""
    coordinator.domain_cache.calendar_records = records
    coordinator.domain_cache.calendar_events = build_calendar_browse_items(raw_rows)
    coordinator.domain_cache.invalidate("calendar_agenda")


async def async_refresh_coordinator_calendar(
    coordinator: Any,
    days: int = _DEFAULT_AGENDA_DAYS,
    *,
    exclude_subentry_id: str | None = None,
) -> None:
    """Fetch upcoming calendar events (via shared Site feed for 30-day agendas) and update state."""
    sys_obj = get_latter_system(coordinator.hass)
    if sys_obj is not None and days == _DEFAULT_AGENDA_DAYS:
        records, raw_rows = await sys_obj.async_refresh_calendar_agenda(
            days=_DEFAULT_AGENDA_DAYS,
            exclude_subentry_id=exclude_subentry_id,
        )
        if coordinator.subentry_id not in sys_obj.coordinators:
            apply_coordinator_calendar_snapshot(coordinator, records, raw_rows)
        return
    records, events = await async_fetch_calendar_agenda(
        coordinator.hass, coordinator.cfg.calendar_entities, days=days
    )
    coordinator.domain_cache.calendar_records = records
    coordinator.domain_cache.calendar_events = events
    coordinator.domain_cache.invalidate("calendar_agenda")


async def _async_fetch_calendar_window_uncached(
    hass: HomeAssistant,
    targets: list[str],
    start_date: date,
    end_date: date,
    max_events: int,
) -> list[dict[str, Any]]:
    now_local = dt_util.now()
    tz = now_local.tzinfo
    start_local = datetime.combine(start_date, datetime.min.time(), tzinfo=tz)
    end_local = datetime.combine(
        max(start_date, end_date) + timedelta(days=1), datetime.min.time(), tzinfo=tz
    )

    raw_events, _all_failed = await _gather_calendar_events(
        hass,
        targets,
        start_local.astimezone(UTC).isoformat(),
        end_local.astimezone(UTC).isoformat(),
        now_local,
    )
    raw_events.sort(
        key=lambda x: (
            x["start_ymd"],
            0 if x["all_day"] else 1,
            x["start_min"],
            x["summary"].lower(),
            x["cal_idx"],
        )
    )

    seen: set[tuple[str, str, int]] = set()
    seen_summary_no_uid: set[tuple[str, str]] = set()
    unique_events: list[dict[str, Any]] = []
    for ev in raw_events:
        if ev["uid"]:
            uid_key = (ev["uid"], ev["start_dt"].isoformat(), int(ev["cal_idx"]))
            if uid_key in seen:
                continue
            seen.add(uid_key)
        else:
            sum_key = (ev["summary"].lower(), ev["start_dt"].isoformat())
            if sum_key in seen_summary_no_uid:
                continue
            seen_summary_no_uid.add(sum_key)
        unique_events.append(ev)

    if len(unique_events) <= max_events:
        return unique_events

    anchor_iso = max(start_date, now_local.date()).isoformat()
    future_or_ongoing = [ev for ev in unique_events if ev["end_ymd"] >= anchor_iso]
    past = [ev for ev in unique_events if ev["end_ymd"] < anchor_iso]
    selected = future_or_ongoing[:max_events]
    if len(selected) < max_events:
        rem = max_events - len(selected)
        selected = past[-rem:] + selected
    selected.sort(
        key=lambda x: (
            x["start_ymd"],
            0 if x["all_day"] else 1,
            x["start_min"],
            x["summary"].lower(),
            x["cal_idx"],
        )
    )
    return selected


async def async_fetch_calendar_window(
    hass: HomeAssistant,
    calendar_entities: list[str],
    start_date: date,
    end_date: date,
    max_events: int = CALENDAR_WINDOW_MAX_EVENTS,
) -> list[dict[str, Any]]:
    """Fetch structured calendar events across `[start_date .. end_date]` with in-flight coalescing."""
    targets = discover_calendars(hass, calendar_entities)[:CALENDAR_SOURCES_MAX]
    if not targets:
        return []
    key = (tuple(targets), start_date.isoformat(), end_date.isoformat(), int(max_events))
    inflight = get_domain_data(hass).inflight_calendar_windows
    existing = inflight.get(key)
    if existing is not None and not existing.done():
        return list(await asyncio.shield(existing))
    task: asyncio.Task[list[dict[str, Any]]] = asyncio.create_task(
        _async_fetch_calendar_window_uncached(
            hass, targets, start_date, end_date, max_events
        )
    )
    inflight[key] = task
    try:
        return list(await asyncio.shield(task))
    finally:
        if inflight.get(key) is task:
            inflight.pop(key, None)


def build_calendar_agenda_payload(coordinator: Any) -> tuple[int, dict[str, Any]]:
    """Return upcoming event count and Protocol v1 `calendar_agenda` payload."""
    cache = coordinator.domain_cache
    count = len(cache.calendar_events)
    recent_locs = [
        str(ev.get("location") or "")
        for ev in cache.calendar_events
        if isinstance(ev, dict) and ev.get("location")
    ]
    sources_recs, locations_recs = build_calendar_sources_and_locations(
        coordinator.hass,
        coordinator.cfg.calendar_entities,
        recent_locations=recent_locs,
    )
    cal_rev, cal_payload = coordinator.transport.pack_domain_payload(
        "calendar_agenda",
        cache.calendar_records,
        count,
        sources_recs,
        locations_recs,
    )
    return count, {
        "event_count": count,
        "events": cache.calendar_events,
        "calendars": coordinator.cfg.calendar_entities,
        "rev": cal_rev,
        "payload": cal_payload,
    }


@callback
def apply_coordinator_weather_snapshot(
    coordinator: Any,
    weather_ent: str | None,
    snap: tuple[list[dict[str, Any]], dict[str, Any]] | None,
) -> None:
    """Apply a Site-level weather forecast snapshot and pack `weather_forecast`."""
    cache = coordinator.domain_cache
    if not weather_ent:
        sky = snap[1] if snap is not None and isinstance(snap[1], dict) else {}
        sun_state = str(sky.get("sun_state") or "")
        sun_elev = sky.get("sun_elevation")
        sun_azim = sky.get("sun_azimuth")
        sun_rise = str(sky.get("sun_next_rising") or "")
        sun_set = str(sky.get("sun_next_setting") or "")
        moon_ph = str(sky.get("moon_phase") or "")
        temp_unit = _resolve_hass_temp_unit(getattr(coordinator, "hass", None), sky.get("temp_unit"))
        cache.forecast_records = []
        w_rev, w_payload = coordinator.transport.pack_domain_payload(
            "weather_forecast",
            *pack_weather_forecast_fields(
                "", None, None, None, None, None, None,
                cache.forecast_records,
                sun_state, sun_elev, sun_azim, sun_rise, sun_set, moon_ph, temp_unit,
            ),
        )
        cache.weather_attributes = {
            "condition": "",
            "temperature": None,
            "humidity": None,
            "wind_speed": None,
            "wind_bearing": None,
            "high": None,
            "low": None,
            "sun_state": sun_state,
            "sun_elevation": sun_elev,
            "sun_azimuth": sun_azim,
            "sun_next_rising": sun_rise,
            "sun_next_setting": sun_set,
            "moon_phase": moon_ph,
            "temp_unit": temp_unit,
            "weather_entity": "",
            "rev": w_rev,
            "payload": w_payload,
        }
        coordinator.domain_cache.invalidate("weather_forecast")
        return

    if snap is None:
        return
    records, w_fields = snap
    temp_unit = _resolve_hass_temp_unit(getattr(coordinator, "hass", None), w_fields.get("temp_unit"))
    cache.forecast_records = records
    w_rev, w_payload = coordinator.transport.pack_domain_payload(
        "weather_forecast",
        *pack_weather_forecast_fields(
            w_fields["condition"],
            w_fields["temperature"],
            w_fields["humidity"],
            w_fields["wind_speed"],
            w_fields["wind_bearing"],
            w_fields["high"],
            w_fields["low"],
            cache.forecast_records,
            w_fields.get("sun_state", ""),
            w_fields.get("sun_elevation"),
            w_fields.get("sun_azimuth"),
            w_fields.get("sun_next_rising", ""),
            w_fields.get("sun_next_setting", ""),
            w_fields.get("moon_phase", ""),
            temp_unit,
        ),
    )
    cache.weather_attributes = {
        **w_fields,
        "temp_unit": temp_unit,
        "weather_entity": weather_ent,
        "rev": w_rev,
        "payload": w_payload,
    }
    coordinator.domain_cache.invalidate("weather_forecast")


async def async_refresh_coordinator_weather(coordinator: Any) -> None:
    """Fetch the daily forecast (via shared Site feed) and pack `weather_forecast`."""
    sys_obj = get_latter_system(coordinator.hass)
    if sys_obj is not None:
        await sys_obj.async_refresh_weather_forecast()
        if coordinator.subentry_id not in sys_obj.coordinators:
            apply_coordinator_weather_snapshot(coordinator, sys_obj.weather_entity, sys_obj.weather_snapshot)
        return
    weather_ent = coordinator.cfg.weather_entity
    if not weather_ent:
        apply_coordinator_weather_snapshot(coordinator, None, None)
        return
    snap = await async_fetch_weather_snapshot(coordinator.hass, weather_ent)
    apply_coordinator_weather_snapshot(coordinator, weather_ent, snap)
