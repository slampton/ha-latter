"""System-level feed listeners, bedtime schedule evaluation, HMAC rotation, and global config broadcast."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
import logging
import time
from typing import Any, Literal

from homeassistant.components.weather.const import (
    DATA_COMPONENT as WEATHER_DATA_COMPONENT,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import (
    CALENDAR_REFRESH_INTERVAL_MINUTES,
    CONF_AREA_FUSION_CONFIG,
    CONF_CALENDAR_ENTITIES,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_WEATHER_ENTITY,
    DOMAIN,
)
from .feeds import (
    CalendarTransientError,
    async_fetch_calendar_window,
    async_fetch_raw_calendar_events,
    async_fetch_weather_snapshot,
    read_sun_and_moon_fields,
)
from .http.signing import UrlSigner
from .hub_registry import (
    HubRuntimeHooks,
    LatterSystemHub,
    async_save_global_config,
    get_domain_data,
    get_latter_system,
    iter_coordinators,
    notify_studio_subscribers,
    peek_domain_data,
)
from .identity import esphome_service, peek_unbound_hello_manifest

_LOGGER = logging.getLogger(__name__)
_UNBOUND_PING_ACTION = "latter_ping"
_UNBOUND_PING_COOLDOWN_S = 30.0

_SKY_TRACKED_ENTITIES: tuple[str, ...] = ("sun.sun", "sensor.moon_phase", "sensor.moon")
_SKY_IMMEDIATE_PUSH_KEYS: tuple[str, ...] = (
    "sun_state",
    "moon_phase",
    "sun_next_rising",
    "sun_next_setting",
)
_HOURS_PER_DAY = 24
_DEFAULT_BEDTIME_START_HOUR = 22
_DEFAULT_BEDTIME_END_HOUR = 7
_DEFAULT_CALENDAR_DAYS = 30
_COALESCE_WINDOW_SECONDS = 0.5
_WEATHER_FORECAST_THROTTLE_S = 900.0
_WEATHER_FORECAST_DAILY_BIT = 1
_WEATHER_FORECAST_TWICE_DAILY_BIT = 4


def _safe_hour(val: Any, default: int) -> int:
    """Coerce a schedule hour preference into `0..23` without raising on corrupted input."""
    if isinstance(val, bool) or val is None:
        return default
    try:
        return int(val) % _HOURS_PER_DAY
    except (TypeError, ValueError):
        return default


def _is_hour_in_bedtime_window(hour: int, start_h: int, end_h: int) -> bool:
    """Return True when `hour` (0..23) falls inside `[start_h, end_h)`."""
    if start_h == end_h:
        return False
    if start_h < end_h:
        return start_h <= hour < end_h
    return hour >= start_h or hour < end_h


_HUB_SYNC_STATE_ATTR = "_hub_sync_state"


class _HubFeedRuntime:
    """Internal listener, timer, and background-task state attached to one `LatterSystemHub`."""

    def __init__(self) -> None:
        self.unsub_weather_state: Callable[[], None] | None = None
        self.unsub_weather_forecast: Callable[[], None] | None = None
        self.unsub_calendar_state: Callable[[], None] | None = None
        self.unsub_sky_state: Callable[[], None] | None = None
        self.unsub_calendar_timer: Callable[[], None] | None = None
        self.unsub_bedtime_timer: Callable[[], None] | None = None
        self.unsub_core_config: Callable[[], None] | None = None
        self.bedtime_sched_trackers: dict[str, tuple[bool, int, int, bool]] = {}
        self.tracked_weather_entity: str | None = None
        self.tracked_calendar_entities: tuple[str, ...] = ()
        self.weather_last_entity: str | None = None
        self.weather_last_fetch_mono: float = 0.0
        self.weather_last_forecast_mono: float = 0.0
        self.weather_cached_forecasts: tuple[list[dict[str, Any]], float | None, float | None] | None = None
        self.calendar_last_fetch_mono: float = 0.0
        self.calendar_last_entities: tuple[str, ...] = ()
        self.background_tasks: set[asyncio.Task[Any]] = set()


def _get_feed_runtime(sys_obj: LatterSystemHub) -> _HubFeedRuntime:
    """Return or initialize the feed runtime state on `sys_obj`."""
    rt = getattr(sys_obj, _HUB_SYNC_STATE_ATTR, None)
    if not isinstance(rt, _HubFeedRuntime):
        rt = _HubFeedRuntime()
        setattr(sys_obj, _HUB_SYNC_STATE_ATTR, rt)
    if getattr(sys_obj, "url_signer", None) is None:
        sys_obj.url_signer = UrlSigner(sys_obj.hass, "system", sys_obj.hmac_secret)
    return rt


@callback
def _spawn_hub_task(sys_obj: LatterSystemHub, coro: Any, name: str) -> None:
    """Schedule a tracked background task on `sys_obj` that is cancelled on feed cleanup."""
    rt = _get_feed_runtime(sys_obj)
    task = sys_obj.hass.async_create_task(coro, name)
    rt.background_tasks.add(task)
    task.add_done_callback(rt.background_tasks.discard)


def _seed_bedtime_schedule_trackers(
    sys_obj: LatterSystemHub, rt: _HubFeedRuntime
) -> None:
    """Seed initial schedule state per coordinator without clobbering manual overrides on restart."""
    cur_hour = int(dt_util.now().hour) % _HOURS_PER_DAY
    for coord in list(sys_obj.coordinators.values()):
        if coord.is_ble_tag:
            continue
        if coord.subentry_id in rt.bedtime_sched_trackers:
            continue
        sched_on = bool(coord.get_device_pref("bedtime_schedule"))
        start_h = _safe_hour(
            coord.get_device_pref("bedtime_start_hour"), _DEFAULT_BEDTIME_START_HOUR
        )
        end_h = _safe_hour(
            coord.get_device_pref("bedtime_end_hour"), _DEFAULT_BEDTIME_END_HOUR
        )
        in_win = _is_hour_in_bedtime_window(cur_hour, start_h, end_h)
        rt.bedtime_sched_trackers[coord.subentry_id] = (
            sched_on,
            start_h,
            end_h,
            in_win,
        )


@callback
def seed_bedtime_schedule_trackers(sys_obj: LatterSystemHub) -> None:
    """Public hook to seed bedtime schedule trackers once coordinators are loaded."""
    _seed_bedtime_schedule_trackers(sys_obj, _get_feed_runtime(sys_obj))


@callback
def _handle_core_config_updated(sys_obj: LatterSystemHub) -> None:
    if sys_obj.url_signer is not None:
        sys_obj.url_signer.invalidate_lan_base_url()
        _spawn_hub_task(
            sys_obj,
            sys_obj.url_signer.async_prime_lan_base_url(),
            "latter_system_lan_url",
        )
    for coord in list(sys_obj.coordinators.values()):
        if getattr(coord, "is_cleaned_up", False):
            continue
        coord.transport.url_signer.invalidate_lan_base_url()
        if not coord.is_ble_tag:
            coord.create_background_task(
                coord.transport.url_signer.async_prime_lan_base_url(),
                f"latter_lan_url_{coord.device_slug}",
            )
            coord.invalidate_domains("device_media_urls", "cameras_catalog", "active_media")


@callback
def _handle_sky_state_change(sys_obj: LatterSystemHub) -> None:
    if sys_obj.weather_snapshot is not None:
        recs, fields = sys_obj.weather_snapshot
        merged = {**fields, **read_sun_and_moon_fields(sys_obj.hass)}
        if merged == fields:
            return
        sys_obj.weather_snapshot = (recs, merged)
        if not any(merged.get(k) != fields.get(k) for k in _SKY_IMMEDIATE_PUSH_KEYS):
            return
        weather_ent = sys_obj.weather_entity
        for coord in list(sys_obj.coordinators.values()):
            if (
                not coord.is_ble_tag
                and not getattr(coord, "is_cleaned_up", False)
            ):
                coord.apply_weather_snapshot(weather_ent, sys_obj.weather_snapshot)
        return
    _spawn_hub_task(
        sys_obj,
        async_refresh_hub_weather(sys_obj, coalesce=True),
        "latter_system_sky_refresh",
    )


def _resolve_weather_forecast_type(
    hass: HomeAssistant, weather_ent: str
) -> Literal["daily", "twice_daily"]:
    st = hass.states.get(weather_ent)
    raw_sf = st.attributes.get("supported_features") if st is not None else None
    if isinstance(raw_sf, int) and not isinstance(raw_sf, bool):
        if raw_sf & _WEATHER_FORECAST_DAILY_BIT:
            return "daily"
        if raw_sf & _WEATHER_FORECAST_TWICE_DAILY_BIT:
            return "twice_daily"
    return "daily"


@callback
def _try_bind_weather_forecast_sub(
    sys_obj: LatterSystemHub, rt: _HubFeedRuntime, weather_ent: str
) -> None:
    if rt.unsub_weather_forecast is not None or not weather_ent:
        return
    comp = sys_obj.hass.data.get(WEATHER_DATA_COMPONENT)
    get_entity = getattr(comp, "get_entity", None)
    entity = get_entity(weather_ent) if callable(get_entity) else None
    sub_fn = getattr(entity, "async_subscribe_forecast", None)
    if not callable(sub_fn):
        return
    fc_type = _resolve_weather_forecast_type(sys_obj.hass, weather_ent)

    @callback
    def _on_forecast_push(_forecasts: Any) -> None:
        _spawn_hub_task(
            sys_obj,
            async_refresh_hub_weather(sys_obj, coalesce=True),
            "latter_system_weather_forecast_push",
        )

    try:
        unsub = sub_fn(fc_type, _on_forecast_push)
        if callable(unsub):
            rt.unsub_weather_forecast = unsub
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug(
            "Weather forecast subscription unavailable for %s: %s",
            weather_ent,
            err,
        )


@callback
def _rebind_weather_listener(sys_obj: LatterSystemHub, rt: _HubFeedRuntime) -> None:
    weather_ent = sys_obj.weather_entity
    if weather_ent == rt.tracked_weather_entity and (
        not weather_ent or rt.unsub_weather_state is not None
    ):
        if weather_ent and rt.unsub_weather_forecast is None:
            _try_bind_weather_forecast_sub(sys_obj, rt, weather_ent)
        return
    if rt.unsub_weather_state is not None:
        rt.unsub_weather_state()
        rt.unsub_weather_state = None
    if rt.unsub_weather_forecast is not None:
        rt.unsub_weather_forecast()
        rt.unsub_weather_forecast = None
    rt.tracked_weather_entity = weather_ent
    if weather_ent:
        _try_bind_weather_forecast_sub(sys_obj, rt, weather_ent)

        @callback
        def _on_weather_state_change(_event: Event[EventStateChangedData]) -> None:
            if rt.unsub_weather_forecast is None:
                _try_bind_weather_forecast_sub(sys_obj, rt, weather_ent)
            _spawn_hub_task(
                sys_obj,
                async_refresh_hub_weather(sys_obj, state_tick_only=True),
                "latter_system_weather_refresh",
            )

        rt.unsub_weather_state = async_track_state_change_event(
            sys_obj.hass, [weather_ent], _on_weather_state_change
        )


@callback
def _rebind_calendar_listener(sys_obj: LatterSystemHub, rt: _HubFeedRuntime) -> None:
    cal_ents = tuple(sys_obj.calendar_entities)
    if cal_ents == rt.tracked_calendar_entities and (
        not cal_ents or rt.unsub_calendar_state is not None
    ):
        return
    if rt.unsub_calendar_state is not None:
        rt.unsub_calendar_state()
        rt.unsub_calendar_state = None
    rt.tracked_calendar_entities = cal_ents
    if cal_ents:

        @callback
        def _on_calendar_state_change(_event: Event[EventStateChangedData]) -> None:
            _spawn_hub_task(
                sys_obj,
                async_refresh_hub_calendar(sys_obj, coalesce=True),
                "latter_system_calendar_state_refresh",
            )

        rt.unsub_calendar_state = async_track_state_change_event(
            sys_obj.hass, list(cal_ents), _on_calendar_state_change
        )


@callback
def bind_hub_feed_listeners(sys_obj: LatterSystemHub) -> None:
    """Bind or rebind System-level weather, calendar, sun/moon, and hourly bedtime listeners."""
    rt = _get_feed_runtime(sys_obj)

    if rt.unsub_core_config is None:

        @callback
        def _on_core_config_updated(_event: Event[Any]) -> None:
            _handle_core_config_updated(sys_obj)

        rt.unsub_core_config = sys_obj.hass.bus.async_listen(
            EVENT_CORE_CONFIG_UPDATE, _on_core_config_updated
        )
    _rebind_weather_listener(sys_obj, rt)
    _rebind_calendar_listener(sys_obj, rt)
    if rt.unsub_sky_state is None:

        @callback
        def _on_sky_state_change(_event: Event[EventStateChangedData]) -> None:
            _handle_sky_state_change(sys_obj)

        rt.unsub_sky_state = async_track_state_change_event(
            sys_obj.hass, list(_SKY_TRACKED_ENTITIES), _on_sky_state_change
        )
    if rt.unsub_calendar_timer is None:

        async def _periodic_calendar(_now: datetime) -> None:
            await async_refresh_hub_calendar(sys_obj)

        rt.unsub_calendar_timer = async_track_time_interval(
            sys_obj.hass,
            _periodic_calendar,
            timedelta(minutes=CALENDAR_REFRESH_INTERVAL_MINUTES),
        )
    if rt.unsub_bedtime_timer is None:

        async def _periodic_bedtime(now: datetime) -> None:
            await async_evaluate_hub_bedtime_schedules(sys_obj, now=now)

        rt.unsub_bedtime_timer = async_track_time_change(
            sys_obj.hass,
            _periodic_bedtime,
            minute=0,
            second=0,
        )
    _seed_bedtime_schedule_trackers(sys_obj, rt)


@callback
def async_cleanup_hub_feeds(sys_obj: LatterSystemHub) -> None:
    """Unsubscribe System-level weather/calendar listeners and cancel tracked tasks on unload."""
    rt = _get_feed_runtime(sys_obj)
    for task in list(rt.background_tasks):
        if not task.done():
            task.cancel()
    rt.background_tasks.clear()
    for unsub in (
        rt.unsub_weather_state,
        rt.unsub_weather_forecast,
        rt.unsub_calendar_state,
        rt.unsub_sky_state,
        rt.unsub_calendar_timer,
        rt.unsub_bedtime_timer,
        rt.unsub_core_config,
    ):
        if unsub is not None:
            unsub()
    rt.unsub_weather_state = None
    rt.unsub_weather_forecast = None
    rt.unsub_calendar_state = None
    rt.unsub_sky_state = None
    rt.unsub_calendar_timer = None
    rt.unsub_bedtime_timer = None
    rt.unsub_core_config = None
    rt.bedtime_sched_trackers.clear()
    rt.tracked_weather_entity = None
    rt.tracked_calendar_entities = ()
    sys_obj.weather_loaded = False
    sys_obj.calendar_loaded = False


async def async_evaluate_hub_bedtime_schedules(
    sys_obj: LatterSystemHub, *, now: datetime | None = None
) -> None:
    """Apply Bedtime Mode schedule boundary transitions while preserving mid-window manual overrides."""
    rt = _get_feed_runtime(sys_obj)
    local_dt = dt_util.as_local(now) if now is not None else dt_util.now()
    cur_hour = int(local_dt.hour) % _HOURS_PER_DAY
    live_ids: set[str] = set()
    for coord in list(sys_obj.coordinators.values()):
        if coord.is_ble_tag:
            continue
        sub_id = coord.subentry_id
        live_ids.add(sub_id)
        sched_on = bool(coord.get_device_pref("bedtime_schedule"))
        start_h = _safe_hour(
            coord.get_device_pref("bedtime_start_hour"), _DEFAULT_BEDTIME_START_HOUR
        )
        end_h = _safe_hour(
            coord.get_device_pref("bedtime_end_hour"), _DEFAULT_BEDTIME_END_HOUR
        )
        in_win = _is_hour_in_bedtime_window(cur_hour, start_h, end_h)
        prev = rt.bedtime_sched_trackers.get(sub_id)
        rt.bedtime_sched_trackers[sub_id] = (sched_on, start_h, end_h, in_win)
        if not sched_on or prev is None:
            continue
        prev_sched_on, prev_start_h, prev_end_h, prev_in_win = prev
        schedule_config_changed = (
            not prev_sched_on or prev_start_h != start_h or prev_end_h != end_h
        )
        window_edge_crossed = prev_in_win != in_win
        if (schedule_config_changed or window_edge_crossed) and (
            bool(coord.get_device_pref("bedtime_active")) != in_win
        ):
            await coord.async_update_device_prefs({"bedtime_active": in_win})
    for stale_id in set(rt.bedtime_sched_trackers) - live_ids:
        rt.bedtime_sched_trackers.pop(stale_id, None)


async def async_refresh_hub_weather(
    sys_obj: LatterSystemHub,
    *,
    coalesce: bool = False,
    state_tick_only: bool = False,
) -> None:
    """Fetch the daily forecast once for the Site and fan out to all display coordinators."""
    rt = _get_feed_runtime(sys_obj)
    bind_hub_feed_listeners(sys_obj)
    now_m = time.monotonic()
    weather_ent = sys_obj.weather_entity
    entity_changed = weather_ent != rt.weather_last_entity
    if entity_changed:
        rt.weather_cached_forecasts = None
        rt.weather_last_forecast_mono = 0.0
    if (
        coalesce
        and not entity_changed
        and sys_obj.weather_loaded
        and (now_m - rt.weather_last_fetch_mono) < _COALESCE_WINDOW_SECONDS
    ):
        return
    rt.weather_last_fetch_mono = now_m
    rt.weather_last_entity = weather_ent
    fetch_forecasts = not (
        state_tick_only
        and not entity_changed
        and rt.weather_cached_forecasts is not None
        and (now_m - rt.weather_last_forecast_mono) < _WEATHER_FORECAST_THROTTLE_S
    )
    snap = await async_fetch_weather_snapshot(
        sys_obj.hass,
        weather_ent,
        fetch_forecasts=fetch_forecasts,
        prev_forecasts=rt.weather_cached_forecasts,
    )
    if snap is None:
        sky_only: tuple[list[dict[str, Any]], dict[str, Any]] = (
            [],
            {
                "condition": "",
                "temperature": None,
                "humidity": None,
                "wind_speed": None,
                "wind_bearing": None,
                "high": None,
                "low": None,
                **read_sun_and_moon_fields(sys_obj.hass),
            },
        )
        sys_obj.weather_snapshot = sky_only
        sys_obj.weather_loaded = True
        for coord in list(sys_obj.coordinators.values()):
            if (
                not coord.is_ble_tag
                and not getattr(coord, "is_cleaned_up", False)
            ):
                coord.apply_weather_snapshot(None, sky_only)
        return

    if fetch_forecasts and snap[0]:
        rt.weather_last_forecast_mono = now_m
        rt.weather_cached_forecasts = (
            snap[0],
            snap[1].get("high"),
            snap[1].get("low"),
        )
    sys_obj.weather_snapshot = snap
    sys_obj.weather_loaded = True
    for coord in list(sys_obj.coordinators.values()):
        if (
            not coord.is_ble_tag
            and not getattr(coord, "is_cleaned_up", False)
        ):
            coord.apply_weather_snapshot(weather_ent, snap)


async def async_refresh_hub_calendar(
    sys_obj: LatterSystemHub,
    days: int = _DEFAULT_CALENDAR_DAYS,
    *,
    coalesce: bool = False,
    exclude_subentry_id: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch and deduplicate upcoming calendar events once for the Site and fan out to all display coordinators."""
    rt = _get_feed_runtime(sys_obj)
    bind_hub_feed_listeners(sys_obj)
    now_m = time.monotonic()
    cur_entities = tuple(sys_obj.calendar_entities)
    entities_changed = cur_entities != rt.calendar_last_entities
    if (
        coalesce
        and not entities_changed
        and days == _DEFAULT_CALENDAR_DAYS
        and (now_m - rt.calendar_last_fetch_mono) < _COALESCE_WINDOW_SECONDS
    ):
        return sys_obj.calendar_records, sys_obj.calendar_raw_rows
    prev_mono = rt.calendar_last_fetch_mono
    prev_entities = rt.calendar_last_entities
    if days == _DEFAULT_CALENDAR_DAYS:
        rt.calendar_last_fetch_mono = now_m
        rt.calendar_last_entities = cur_entities
    preserve_last_good = (
        days == _DEFAULT_CALENDAR_DAYS
        and sys_obj.calendar_loaded
        and not entities_changed
    )
    try:
        records, raw_rows = await async_fetch_raw_calendar_events(
            sys_obj.hass,
            list(cur_entities),
            days=days,
            raise_on_all_failed=preserve_last_good,
        )
    except CalendarTransientError:
        rt.calendar_last_fetch_mono = prev_mono
        rt.calendar_last_entities = prev_entities
        return sys_obj.calendar_records, sys_obj.calendar_raw_rows
    except Exception:
        if days == _DEFAULT_CALENDAR_DAYS:
            rt.calendar_last_fetch_mono = prev_mono
            rt.calendar_last_entities = prev_entities
        raise
    if days == _DEFAULT_CALENDAR_DAYS:
        sys_obj.calendar_records = records
        sys_obj.calendar_raw_rows = raw_rows
        sys_obj.calendar_loaded = True
        live_coords = [
            coord
            for coord in list(sys_obj.coordinators.values())
            if not coord.is_ble_tag and not getattr(coord, "is_cleaned_up", False)
        ]
        for coord in live_coords:
            coord.apply_calendar_snapshot(records, raw_rows)
        eligible: list[tuple[Any, Any, tuple[Any, Any, tuple[str, ...]]]] = []
        unique_windows: dict[tuple[Any, Any, tuple[str, ...]], list[dict[str, Any]]] = {}
        for coord in live_coords:
            if (
                exclude_subentry_id is not None
                and coord.subentry_id == exclude_subentry_id
            ):
                continue
            transport = getattr(coord, "transport", None)
            win = getattr(transport, "last_cal_window", None)
            push_win = getattr(transport, "async_push_calendar_window", None)
            if (
                win is not None
                and callable(push_win)
                and not coord.is_transport_unavailable()
            ):
                prefs = getattr(coord, "prefs", None)
                ents = tuple(
                    str(e)
                    for e in (getattr(prefs, "calendar_entities", cur_entities) or ())
                )
                wkey: tuple[Any, Any, tuple[str, ...]] = (win[0], win[1], ents)
                eligible.append((coord, push_win, wkey))
                unique_windows.setdefault(wkey, [])
        if unique_windows:
            keys_ordered = list(unique_windows.keys())
            fetched_lists = await asyncio.gather(
                *(
                    async_fetch_calendar_window(
                        sys_obj.hass, list(wk[2]), wk[0], wk[1]
                    )
                    for wk in keys_ordered
                ),
                return_exceptions=True,
            )
            fetched_map: dict[
                tuple[Any, Any, tuple[str, ...]], list[dict[str, Any]] | None
            ] = {
                wk: (res if isinstance(res, list) else None)
                for wk, res in zip(keys_ordered, fetched_lists, strict=True)
            }
            push_coros = []
            for _coord, push_win, wk in eligible:
                prefetched = fetched_map.get(wk)
                if prefetched is not None:
                    push_coros.append(
                        push_win(
                            start_date_raw=wk[0].isoformat(),
                            end_date_raw=wk[1].isoformat(),
                            prefetched_events=prefetched,
                        )
                    )
                else:
                    push_coros.append(
                        push_win(
                            start_date_raw=wk[0].isoformat(),
                            end_date_raw=wk[1].isoformat(),
                        )
                    )
            if push_coros:
                await asyncio.gather(*push_coros, return_exceptions=True)
    return records, raw_rows


def build_hub_feed_hooks(
    *,
    rpc_dispatcher_factory: Callable[[Any], Any] | None = None,
) -> HubRuntimeHooks:
    """Build explicit `HubRuntimeHooks` wiring `UrlSigner`, feed sync, and bedtime schedules."""

    async def _eval_bedtime(sys_obj: LatterSystemHub, now: datetime | None) -> None:
        await async_evaluate_hub_bedtime_schedules(sys_obj, now=now)

    async def _refresh_weather(sys_obj: LatterSystemHub, coalesce: bool) -> None:
        await async_refresh_hub_weather(sys_obj, coalesce=coalesce)

    async def _refresh_calendar(
        sys_obj: LatterSystemHub,
        days: int,
        coalesce: bool,
        exclude_subentry_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return await async_refresh_hub_calendar(
            sys_obj,
            days=days,
            coalesce=coalesce,
            exclude_subentry_id=exclude_subentry_id,
        )

    return HubRuntimeHooks(
        url_signer_factory=UrlSigner,
        rpc_dispatcher_factory=rpc_dispatcher_factory,
        bind_feeds=bind_hub_feed_listeners,
        cleanup_feeds=async_cleanup_hub_feeds,
        evaluate_bedtime=_eval_bedtime,
        refresh_weather=_refresh_weather,
        refresh_calendar=_refresh_calendar,
    )


def attach_hub_sync_methods(sys_obj: LatterSystemHub) -> LatterSystemHub:
    """Ensure `hub_sync` hooks and runtime state are explicitly attached on `sys_obj`."""
    feed_hooks = build_hub_feed_hooks(
        rpc_dispatcher_factory=sys_obj.hooks.rpc_dispatcher_factory
    )
    sys_obj.hooks = feed_hooks
    domain_data = get_domain_data(sys_obj.hass)
    if domain_data.hub_hooks is None:
        domain_data.hub_hooks = feed_hooks
    _get_feed_runtime(sys_obj)
    return sys_obj


__all__ = [
    "async_broadcast_global_config",
    "async_save_global_config",
]

_NON_COORDINATOR_GLOBAL_KEYS: frozenset[str] = frozenset(
    {CONF_IGNORED_DISCOVERED_DEVICES, CONF_AREA_FUSION_CONFIG}
)


async def async_broadcast_global_config(
    hass: HomeAssistant, changed_keys: set[str]
) -> None:
    """Fan out System config updates concurrently across affected coordinators."""
    if not changed_keys:
        return
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        if CONF_WEATHER_ENTITY in changed_keys:
            await sys_obj.async_refresh_weather_forecast(coalesce=False)
        if CONF_CALENDAR_ENTITIES in changed_keys:
            await sys_obj.async_refresh_calendar_agenda(coalesce=False)
    if not (changed_keys <= _NON_COORDINATOR_GLOBAL_KEYS):
        coords = [
            coord
            for coord in iter_coordinators(hass)
            if not getattr(coord, "is_cleaned_up", False)
        ]
        if len(coords) == 1:
            await coords[0].async_on_global_config_updated(
                changed_keys, skip_shared_feed_refresh=sys_obj is not None
            )
        elif coords:
            await asyncio.gather(
                *(
                    coord.async_on_global_config_updated(
                        changed_keys, skip_shared_feed_refresh=sys_obj is not None
                    )
                    for coord in coords
                )
            )
    notify_studio_subscribers(hass)


async def _async_ping_unbound_services(
    hass: HomeAssistant, services: list[str]
) -> None:
    async def _call_one(service: str) -> None:
        try:
            await hass.services.async_call("esphome", service, {}, blocking=True)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Unbound esphome.%s probe failed: %s", service, err)

    await asyncio.gather(*(_call_one(svc) for svc in services))


@callback
def schedule_unbound_manifest_probes(
    hass: HomeAssistant, dev_ids: Iterable[str]
) -> list[str]:
    """Schedule a throttled background `latter_ping` for online unbound devices missing a manifest."""
    domain_data = peek_domain_data(hass)
    if domain_data is None or hass.is_stopping:
        return []
    loaded_entry = next(
        (
            e
            for e in hass.config_entries.async_entries(DOMAIN)
            if e.state == ConfigEntryState.LOADED
        ),
        None,
    )
    if loaded_entry is None:
        return []
    now_mono = time.monotonic()
    services: list[str] = []
    seen: set[str] = set()
    for raw_id in dev_ids:
        dev_id = str(raw_id or "").strip()
        if not dev_id or dev_id in seen:
            continue
        seen.add(dev_id)
        if peek_unbound_hello_manifest(hass, dev_id):
            continue
        last_mono = domain_data.unbound_ping_last_mono.get(dev_id, 0.0)
        if last_mono > 0.0 and (now_mono - last_mono) < _UNBOUND_PING_COOLDOWN_S:
            continue
        svc = esphome_service(hass, dev_id, _UNBOUND_PING_ACTION)
        if not svc:
            continue
        domain_data.unbound_ping_last_mono[dev_id] = now_mono
        services.append(svc)
    if not services:
        return []
    loaded_entry.async_create_background_task(
        hass,
        _async_ping_unbound_services(hass, services),
        name="latter_probe_unbound_manifests",
    )
    return services
