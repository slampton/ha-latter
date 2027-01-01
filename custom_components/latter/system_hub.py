"""Orchestration-tier `LatterSystemHub`, feed subscriptions, bedtime schedules, HMAC rotation, and config fan-out."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
import logging
import secrets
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
from homeassistant.helpers.storage import Store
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
    async_save_global_config,
    get_domain_data,
    get_latter_system,
    get_system_config_lock,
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
_NON_COORDINATOR_GLOBAL_KEYS: frozenset[str] = frozenset(
    {CONF_IGNORED_DISCOVERED_DEVICES, CONF_AREA_FUSION_CONFIG}
)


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


class LatterSystemHub:
    """Orchestration-tier System hub owning coordinators, feed listeners, bedtime timers, and HMAC rotation."""

    def __init__(
        self,
        hass: HomeAssistant,
        store: Store[dict[str, Any]],
        config: dict[str, Any],
        hmac_secret: bytes,
        *,
        rpc_dispatcher_factory: Callable[[HomeAssistant], Any] | None = None,
    ) -> None:
        """Initialize the shared `LatterSystemHub` instance directly (no hook indirection)."""
        self.hass = hass
        self.store = store
        self.config = config
        self.hmac_secret = hmac_secret
        self._url_signer: UrlSigner | None = UrlSigner(hass, "system", hmac_secret)
        self._rpc_dispatcher_factory: Callable[[HomeAssistant], Any] | None = (
            rpc_dispatcher_factory
        )
        self._rpc_dispatcher: Any = (
            rpc_dispatcher_factory(hass)
            if callable(rpc_dispatcher_factory)
            else None
        )
        self.coordinators: dict[str, Any] = {}
        self.subentry_entity_adders: list[Callable[[Any], None]] = []
        self.subentry_detach_callbacks: list[Callable[[str], None]] = []
        self.subentry_entities: dict[str, list[Any]] = {}

        self.weather_snapshot: tuple[list[dict[str, Any]], dict[str, Any]] | None = None
        self.weather_loaded: bool = False
        self.calendar_records: list[dict[str, Any]] = []
        self.calendar_raw_rows: list[dict[str, Any]] = []
        self.calendar_loaded: bool = False

        self._unsub_weather_state: Callable[[], None] | None = None
        self._unsub_weather_forecast: Callable[[], None] | None = None
        self._unsub_calendar_state: Callable[[], None] | None = None
        self._unsub_sky_state: Callable[[], None] | None = None
        self._unsub_calendar_timer: Callable[[], None] | None = None
        self._unsub_bedtime_timer: Callable[[], None] | None = None
        self._unsub_core_config: Callable[[], None] | None = None
        self._bedtime_sched_trackers: dict[str, tuple[bool, int, int, bool]] = {}
        self._tracked_weather_entity: str | None = None
        self._tracked_calendar_entities: tuple[str, ...] = ()
        self._weather_last_entity: str | None = None
        self._weather_last_fetch_mono: float = 0.0
        self._weather_last_forecast_mono: float = 0.0
        self._weather_cached_forecasts: (
            tuple[list[dict[str, Any]], float | None, float | None] | None
        ) = None
        self._calendar_last_fetch_mono: float = 0.0
        self._calendar_last_entities: tuple[str, ...] = ()
        self._background_tasks: set[asyncio.Task[Any]] = set()

    @property
    def url_signer(self) -> UrlSigner:
        """Return the system-scoped `UrlSigner` instance."""
        if self._url_signer is None:
            self._url_signer = UrlSigner(self.hass, "system", self.hmac_secret)
        return self._url_signer

    @url_signer.setter
    def url_signer(self, value: UrlSigner | None) -> None:
        self._url_signer = value

    @property
    def rpc_dispatcher(self) -> Any:
        """Return (or lazily instantiate) the bound-device `LatterRpcDispatcher`."""
        if self._rpc_dispatcher is None and callable(self._rpc_dispatcher_factory):
            self._rpc_dispatcher = self._rpc_dispatcher_factory(self.hass)
        return self._rpc_dispatcher

    @rpc_dispatcher.setter
    def rpc_dispatcher(self, value: Any) -> None:
        self._rpc_dispatcher = value

    def live_global_config(self) -> dict[str, Any]:
        """Return the live System-Wide configuration dict."""
        domain_data = peek_domain_data(self.hass)
        if domain_data is not None:
            self.config = domain_data.global_config
        return self.config

    @property
    def weather_entity(self) -> str | None:
        """Return the configured System-Wide weather `entity_id`."""
        val = self.live_global_config().get(CONF_WEATHER_ENTITY)
        return str(val).strip() if val and str(val).strip() else None

    @property
    def calendar_entities(self) -> list[str]:
        """Return the configured System-Wide calendar `entity_ids`."""
        val = self.live_global_config().get(CONF_CALENDAR_ENTITIES, [])
        return (
            [str(x).strip() for x in val if str(x or "").strip()]
            if isinstance(val, (list, tuple))
            else []
        )

    @callback
    def _spawn_task(self, coro: Any, name: str) -> None:
        task = self.hass.async_create_task(coro, name)
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    @callback
    def seed_bedtime_schedule_trackers(self) -> None:
        """Seed initial schedule state per coordinator without clobbering manual overrides on restart."""
        cur_hour = int(dt_util.now().hour) % _HOURS_PER_DAY
        for coord in list(self.coordinators.values()):
            if coord.is_ble_tag or coord.subentry_id in self._bedtime_sched_trackers:
                continue
            sched_on = bool(coord.get_device_pref("bedtime_schedule"))
            start_h = _safe_hour(
                coord.get_device_pref("bedtime_start_hour"),
                _DEFAULT_BEDTIME_START_HOUR,
            )
            end_h = _safe_hour(
                coord.get_device_pref("bedtime_end_hour"),
                _DEFAULT_BEDTIME_END_HOUR,
            )
            self._bedtime_sched_trackers[coord.subentry_id] = (
                sched_on,
                start_h,
                end_h,
                _is_hour_in_bedtime_window(cur_hour, start_h, end_h),
            )

    @callback
    def _handle_core_config_updated(self) -> None:
        self.url_signer.invalidate_lan_base_url()
        self._spawn_task(
            self.url_signer.async_prime_lan_base_url(),
            "latter_system_lan_url",
        )
        for coord in list(self.coordinators.values()):
            if getattr(coord, "is_cleaned_up", False):
                continue
            coord.transport.url_signer.invalidate_lan_base_url()
            if not coord.is_ble_tag:
                coord.create_background_task(
                    coord.transport.url_signer.async_prime_lan_base_url(),
                    f"latter_lan_url_{coord.device_slug}",
                )
                coord.domain_cache.invalidate(
                    "device_media_urls", "cameras_catalog", "active_media"
                )

    @callback
    def _handle_sky_state_change(self) -> None:
        if self.weather_snapshot is not None:
            recs, fields = self.weather_snapshot
            merged = {**fields, **read_sun_and_moon_fields(self.hass)}
            if merged == fields:
                return
            self.weather_snapshot = (recs, merged)
            if not any(
                merged.get(k) != fields.get(k) for k in _SKY_IMMEDIATE_PUSH_KEYS
            ):
                return
            weather_ent = self.weather_entity
            for coord in list(self.coordinators.values()):
                if (
                    not coord.is_ble_tag
                    and not getattr(coord, "is_cleaned_up", False)
                ):
                    coord.domain_cache.apply_weather_snapshot(
                        weather_ent, self.weather_snapshot
                    )
            return
        self._spawn_task(
            self.async_refresh_weather_forecast(coalesce=True),
            "latter_system_sky_refresh",
        )

    @callback
    def _try_bind_weather_forecast_sub(self, weather_ent: str) -> None:
        if self._unsub_weather_forecast is not None or not weather_ent:
            return
        comp = self.hass.data.get(WEATHER_DATA_COMPONENT)
        get_entity = getattr(comp, "get_entity", None)
        entity = get_entity(weather_ent) if callable(get_entity) else None
        sub_fn = getattr(entity, "async_subscribe_forecast", None)
        if not callable(sub_fn):
            return
        fc_type = _resolve_weather_forecast_type(self.hass, weather_ent)

        @callback
        def _on_forecast_push(_forecasts: Any) -> None:
            self._spawn_task(
                self.async_refresh_weather_forecast(coalesce=True),
                "latter_system_weather_forecast_push",
            )

        try:
            unsub = sub_fn(fc_type, _on_forecast_push)
            if callable(unsub):
                self._unsub_weather_forecast = unsub
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Weather forecast subscription unavailable for %s: %s",
                weather_ent,
                err,
            )

    @callback
    def _rebind_weather_listener(self) -> None:
        weather_ent = self.weather_entity
        if weather_ent == self._tracked_weather_entity and (
            not weather_ent or self._unsub_weather_state is not None
        ):
            if weather_ent and self._unsub_weather_forecast is None:
                self._try_bind_weather_forecast_sub(weather_ent)
            return
        if self._unsub_weather_state is not None:
            self._unsub_weather_state()
            self._unsub_weather_state = None
        if self._unsub_weather_forecast is not None:
            self._unsub_weather_forecast()
            self._unsub_weather_forecast = None
        self._tracked_weather_entity = weather_ent
        if weather_ent:
            self._try_bind_weather_forecast_sub(weather_ent)

            @callback
            def _on_weather_state_change(
                _event: Event[EventStateChangedData],
            ) -> None:
                if self._unsub_weather_forecast is None:
                    self._try_bind_weather_forecast_sub(weather_ent)
                self._spawn_task(
                    self.async_refresh_weather_forecast(state_tick_only=True),
                    "latter_system_weather_refresh",
                )

            self._unsub_weather_state = async_track_state_change_event(
                self.hass, [weather_ent], _on_weather_state_change
            )

    @callback
    def _rebind_calendar_listener(self) -> None:
        cal_ents = tuple(self.calendar_entities)
        if cal_ents == self._tracked_calendar_entities and (
            not cal_ents or self._unsub_calendar_state is not None
        ):
            return
        if self._unsub_calendar_state is not None:
            self._unsub_calendar_state()
            self._unsub_calendar_state = None
        self._tracked_calendar_entities = cal_ents
        if cal_ents:

            @callback
            def _on_calendar_state_change(
                _event: Event[EventStateChangedData],
            ) -> None:
                self._spawn_task(
                    self.async_refresh_calendar_agenda(coalesce=True),
                    "latter_system_calendar_state_refresh",
                )

            self._unsub_calendar_state = async_track_state_change_event(
                self.hass, list(cal_ents), _on_calendar_state_change
            )

    @callback
    def bind_feed_listeners(self) -> None:
        """Bind or rebind System-level weather, calendar, sun/moon, and hourly bedtime listeners."""
        if self._unsub_core_config is None:

            @callback
            def _on_core_config_updated(_event: Event[Any]) -> None:
                self._handle_core_config_updated()

            self._unsub_core_config = self.hass.bus.async_listen(
                EVENT_CORE_CONFIG_UPDATE, _on_core_config_updated
            )
        self._rebind_weather_listener()
        self._rebind_calendar_listener()
        if self._unsub_sky_state is None:

            @callback
            def _on_sky_state_change(
                _event: Event[EventStateChangedData],
            ) -> None:
                self._handle_sky_state_change()

            self._unsub_sky_state = async_track_state_change_event(
                self.hass, list(_SKY_TRACKED_ENTITIES), _on_sky_state_change
            )
        if self._unsub_calendar_timer is None:

            async def _periodic_calendar(_now: datetime) -> None:
                await self.async_refresh_calendar_agenda()

            self._unsub_calendar_timer = async_track_time_interval(
                self.hass,
                _periodic_calendar,
                timedelta(minutes=CALENDAR_REFRESH_INTERVAL_MINUTES),
            )
        if self._unsub_bedtime_timer is None:

            async def _periodic_bedtime(now: datetime) -> None:
                await self.async_evaluate_bedtime_schedules(now=now)

            self._unsub_bedtime_timer = async_track_time_change(
                self.hass,
                _periodic_bedtime,
                minute=0,
                second=0,
            )
        self.seed_bedtime_schedule_trackers()

    @callback
    def async_cleanup_feeds(self) -> None:
        """Unsubscribe System-level weather/calendar listeners and cancel tracked tasks on unload."""
        for task in list(self._background_tasks):
            if not task.done():
                task.cancel()
        self._background_tasks.clear()
        for unsub in (
            self._unsub_weather_state,
            self._unsub_weather_forecast,
            self._unsub_calendar_state,
            self._unsub_sky_state,
            self._unsub_calendar_timer,
            self._unsub_bedtime_timer,
            self._unsub_core_config,
        ):
            if unsub is not None:
                unsub()
        self._unsub_weather_state = None
        self._unsub_weather_forecast = None
        self._unsub_calendar_state = None
        self._unsub_sky_state = None
        self._unsub_calendar_timer = None
        self._unsub_bedtime_timer = None
        self._unsub_core_config = None
        self._bedtime_sched_trackers.clear()
        self._tracked_weather_entity = None
        self._tracked_calendar_entities = ()
        self.weather_loaded = False
        self.calendar_loaded = False

    async def async_evaluate_bedtime_schedules(
        self, *, now: datetime | None = None
    ) -> None:
        """Apply Bedtime Mode schedule boundary transitions while preserving mid-window manual overrides."""
        local_dt = dt_util.as_local(now) if now is not None else dt_util.now()
        cur_hour = int(local_dt.hour) % _HOURS_PER_DAY
        live_ids: set[str] = set()
        for coord in list(self.coordinators.values()):
            if coord.is_ble_tag:
                continue
            sub_id = coord.subentry_id
            live_ids.add(sub_id)
            sched_on = bool(coord.get_device_pref("bedtime_schedule"))
            start_h = _safe_hour(
                coord.get_device_pref("bedtime_start_hour"),
                _DEFAULT_BEDTIME_START_HOUR,
            )
            end_h = _safe_hour(
                coord.get_device_pref("bedtime_end_hour"),
                _DEFAULT_BEDTIME_END_HOUR,
            )
            in_win = _is_hour_in_bedtime_window(cur_hour, start_h, end_h)
            prev = self._bedtime_sched_trackers.get(sub_id)
            self._bedtime_sched_trackers[sub_id] = (
                sched_on,
                start_h,
                end_h,
                in_win,
            )
            if not sched_on or prev is None:
                continue
            prev_sched_on, prev_start_h, prev_end_h, prev_in_win = prev
            schedule_config_changed = (
                not prev_sched_on
                or prev_start_h != start_h
                or prev_end_h != end_h
            )
            window_edge_crossed = prev_in_win != in_win
            if (schedule_config_changed or window_edge_crossed) and (
                bool(coord.get_device_pref("bedtime_active")) != in_win
            ):
                await coord.prefs.async_update_device_prefs(
                    {"bedtime_active": in_win}
                )
        for stale_id in set(self._bedtime_sched_trackers) - live_ids:
            self._bedtime_sched_trackers.pop(stale_id, None)

    async def async_refresh_weather_forecast(
        self,
        *,
        coalesce: bool = False,
        state_tick_only: bool = False,
    ) -> None:
        """Fetch the daily forecast once for the Site and fan out to all display coordinators."""
        self.bind_feed_listeners()
        now_m = time.monotonic()
        weather_ent = self.weather_entity
        entity_changed = weather_ent != self._weather_last_entity
        if entity_changed:
            self._weather_cached_forecasts = None
            self._weather_last_forecast_mono = 0.0
        if (
            coalesce
            and not entity_changed
            and self.weather_loaded
            and (now_m - self._weather_last_fetch_mono) < _COALESCE_WINDOW_SECONDS
        ):
            return
        self._weather_last_fetch_mono = now_m
        self._weather_last_entity = weather_ent
        fetch_forecasts = not (
            state_tick_only
            and not entity_changed
            and self._weather_cached_forecasts is not None
            and (now_m - self._weather_last_forecast_mono)
            < _WEATHER_FORECAST_THROTTLE_S
        )
        snap = await async_fetch_weather_snapshot(
            self.hass,
            weather_ent,
            fetch_forecasts=fetch_forecasts,
            prev_forecasts=self._weather_cached_forecasts,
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
                    **read_sun_and_moon_fields(self.hass),
                },
            )
            self.weather_snapshot = sky_only
            self.weather_loaded = True
            for coord in list(self.coordinators.values()):
                if (
                    not coord.is_ble_tag
                    and not getattr(coord, "is_cleaned_up", False)
                ):
                    coord.domain_cache.apply_weather_snapshot(None, sky_only)
            return

        if fetch_forecasts and snap[0]:
            self._weather_last_forecast_mono = now_m
            self._weather_cached_forecasts = (
                snap[0],
                snap[1].get("high"),
                snap[1].get("low"),
            )
        self.weather_snapshot = snap
        self.weather_loaded = True
        for coord in list(self.coordinators.values()):
            if (
                not coord.is_ble_tag
                and not getattr(coord, "is_cleaned_up", False)
            ):
                coord.domain_cache.apply_weather_snapshot(weather_ent, snap)

    async def async_refresh_calendar_agenda(
        self,
        days: int = _DEFAULT_CALENDAR_DAYS,
        *,
        coalesce: bool = False,
        exclude_subentry_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Fetch and deduplicate upcoming calendar events once for the Site and fan out."""
        self.bind_feed_listeners()
        now_m = time.monotonic()
        cur_entities = tuple(self.calendar_entities)
        entities_changed = cur_entities != self._calendar_last_entities
        if (
            coalesce
            and not entities_changed
            and days == _DEFAULT_CALENDAR_DAYS
            and (now_m - self._calendar_last_fetch_mono)
            < _COALESCE_WINDOW_SECONDS
        ):
            return self.calendar_records, self.calendar_raw_rows
        prev_mono = self._calendar_last_fetch_mono
        prev_entities = self._calendar_last_entities
        if days == _DEFAULT_CALENDAR_DAYS:
            self._calendar_last_fetch_mono = now_m
            self._calendar_last_entities = cur_entities
        preserve_last_good = (
            days == _DEFAULT_CALENDAR_DAYS
            and self.calendar_loaded
            and not entities_changed
        )
        try:
            records, raw_rows = await async_fetch_raw_calendar_events(
                self.hass,
                list(cur_entities),
                days=days,
                raise_on_all_failed=preserve_last_good,
            )
        except CalendarTransientError:
            self._calendar_last_fetch_mono = prev_mono
            self._calendar_last_entities = prev_entities
            return self.calendar_records, self.calendar_raw_rows
        except Exception:
            if days == _DEFAULT_CALENDAR_DAYS:
                self._calendar_last_fetch_mono = prev_mono
                self._calendar_last_entities = prev_entities
            raise
        if days == _DEFAULT_CALENDAR_DAYS:
            self.calendar_records = records
            self.calendar_raw_rows = raw_rows
            self.calendar_loaded = True
            live_coords = [
                coord
                for coord in list(self.coordinators.values())
                if not coord.is_ble_tag
                and not getattr(coord, "is_cleaned_up", False)
            ]
            for coord in live_coords:
                coord.domain_cache.apply_calendar_snapshot(records, raw_rows)
            await self._async_fanout_open_calendar_windows(
                live_coords, cur_entities, exclude_subentry_id
            )
        return records, raw_rows

    async def _async_fanout_open_calendar_windows(
        self,
        live_coords: list[Any],
        cur_entities: tuple[str, ...],
        exclude_subentry_id: str | None,
    ) -> None:
        eligible: list[tuple[Any, Any, tuple[Any, Any, tuple[str, ...]]]] = []
        unique_windows: dict[tuple[Any, Any, tuple[str, ...]], None] = {}
        for coord in live_coords:
            if (
                exclude_subentry_id is not None
                and coord.subentry_id == exclude_subentry_id
            ):
                continue
            transport = getattr(coord, "transport", None)
            win = getattr(transport, "last_cal_window", None)
            push_win = getattr(transport, "async_push_calendar_window", None)
            unavail_fn = getattr(transport, "is_transport_unavailable", None)
            is_unavail = bool(unavail_fn()) if callable(unavail_fn) else False
            if win is not None and callable(push_win) and not is_unavail:
                cfg_obj = getattr(coord, "cfg", None) or getattr(coord, "prefs", None)
                ents = tuple(
                    str(e)
                    for e in (getattr(cfg_obj, "calendar_entities", cur_entities) or ())
                )
                wkey: tuple[Any, Any, tuple[str, ...]] = (win[0], win[1], ents)
                eligible.append((coord, push_win, wkey))
                unique_windows[wkey] = None
        if not unique_windows:
            return
        keys_ordered = list(unique_windows.keys())
        fetched_lists = await asyncio.gather(
            *(
                async_fetch_calendar_window(self.hass, list(wk[2]), wk[0], wk[1])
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
        push_coros = [
            (
                push_win(
                    start_date_raw=wk[0].isoformat(),
                    end_date_raw=wk[1].isoformat(),
                    prefetched_events=prefetched,
                )
                if (prefetched := fetched_map.get(wk)) is not None
                else push_win(
                    start_date_raw=wk[0].isoformat(),
                    end_date_raw=wk[1].isoformat(),
                )
            )
            for _coord, push_win, wk in eligible
        ]
        if push_coros:
            await asyncio.gather(*push_coros, return_exceptions=True)

    async def async_rotate_hmac_secret(
        self,
        *,
        on_locked_check: Callable[[], None] | None = None,
    ) -> None:
        """Mint a fresh 256-bit HMAC signing secret, revoke active streams, and rotate session keys."""
        new_hex = secrets.token_hex(32)
        new_secret = bytes.fromhex(new_hex)
        async with get_system_config_lock(self.hass):
            if on_locked_check is not None:
                on_locked_check()
            self.hmac_secret = new_secret
            self._url_signer = UrlSigner(self.hass, "system", new_secret)
            await self._url_signer.async_prime_lan_base_url()
            domain_data = get_domain_data(self.hass)
            domain_data.hmac_secret = new_secret
            domain_data.privacy_subkey_epoch += 1
            await async_save_global_config(
                self.hass,
                {
                    "hmac_secret_hex": new_hex,
                    "privacy_subkey_epoch": domain_data.privacy_subkey_epoch,
                },
                store_override=self.store,
            )
        cam_hub = domain_data.camera_hub
        revoke_video = getattr(cam_hub, "async_revoke_all_streams", None)
        if callable(revoke_video):
            await revoke_video()
        for site in list(domain_data.sites.values()):
            call_hub = getattr(site, "call_hub", None)
            shutdown_calls = getattr(call_hub, "async_shutdown", None)
            if callable(shutdown_calls):
                await shutdown_calls()
        for coord in list(self.coordinators.values()):
            coord.transport.update_hmac_secret(new_secret)
            coord.domain_cache.force_republish_all()
            if not getattr(coord, "is_ble_tag", False):
                coord.transport.refresh_pin_session_key()
        notify_studio_subscribers(self.hass)


def ensure_latter_system(
    hass: HomeAssistant,
    *,
    rpc_dispatcher_factory: Callable[[HomeAssistant], Any] | None = None,
) -> LatterSystemHub | None:
    """Return the active `LatterSystemHub`, creating it once `global_store` and `hmac_secret` exist."""
    existing = get_latter_system(hass)
    if isinstance(existing, LatterSystemHub):
        if rpc_dispatcher_factory is not None and existing._rpc_dispatcher_factory is None:
            existing._rpc_dispatcher_factory = rpc_dispatcher_factory
        return existing
    domain_data = peek_domain_data(hass)
    if (
        domain_data is not None
        and domain_data.global_store is not None
        and domain_data.hmac_secret
    ):
        sys_obj = LatterSystemHub(
            hass,
            domain_data.global_store,
            domain_data.global_config,
            domain_data.hmac_secret,
            rpc_dispatcher_factory=rpc_dispatcher_factory,
        )
        domain_data.system_hub = sys_obj
        return sys_obj
    return None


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
            await coords[0].prefs.async_on_global_config_updated(
                changed_keys, skip_shared_feed_refresh=sys_obj is not None
            )
        elif coords:
            await asyncio.gather(
                *(
                    coord.prefs.async_on_global_config_updated(
                        changed_keys,
                        skip_shared_feed_refresh=sys_obj is not None,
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


__all__ = [
    "LatterSystemHub",
    "async_broadcast_global_config",
    "ensure_latter_system",
    "schedule_unbound_manifest_probes",
]
