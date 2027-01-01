"""Home Hub summaries, split `area_telemetry`/`device_media_urls`/`device_runtime_config`/`home_hub_*`/`cameras_*` Protocol v1 builders, and Area listeners."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
import time
from typing import Any, Final

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

from ..cameras.capabilities import resolve_camera_capabilities
from ..const import (
    CONF_ALARM_ENTITIES,
    CONF_BROADCAST_SPEAKERS,
    CONF_WORLD_CLOCKS,
    DEFAULT_BROADCAST_PHRASES,
    DEFAULT_DOORBELL_REPLY_PHRASES,
)
from ..hub_registry import (
    get_area_state_index,
    is_media_position_only_tick,
    is_volume_or_mute_changed,
    iter_coordinators,
    peek_global_config,
    resolve_entity_display_name,
)
from ..intercom.call_hub import get_call_hub
from ..media.playback import handle_volume_state_change
from ..protocol_codec import (
    AREA_CLIMATES_MAX_RECORDS,
    CAMERAS_MAX_RECORDS,
    GARAGES_MAX_RECORDS,
    LOCKS_MAX_RECORDS,
    THERMOSTATS_MAX_RECORDS,
    VACUUMS_MAX_RECORDS,
    alarm_meta_records,
    alarm_state_records,
    area_climate_records,
    broadcast_phrase_records,
    build_time_zone_payloads,
    camera_records,
    doorbell_reply_phrase_records,
    entry_meta_records,
    entry_state_records,
    ha_value,
    thermostat_meta_records,
    thermostat_state_records,
    vacuum_meta_records,
    vacuum_state_records,
)
from ..protocol_shortcuts import activity_payload
from ..protocol_specs import DEFAULT_HOME_CATEGORIES, parse_home_categories
from .catalogs import get_area_available_domains, get_area_entities
from .curation import (
    AREA_CONTROL_DOMAINS,
    compute_climate_caps,
    compute_vacuum_caps,
    extract_climate_temps,
    get_home_alarms_summary as get_home_alarms_summary,
    is_curated_area_entity,
)
from .registry import (
    apply_ambient_light_deadband,
    area_climate_settings,
    area_illuminance_settings,
    is_illuminance_sensor,
    latter_bound_esphome_device_ids,
    resolve_active_area_entry,
    resolve_area_ambient_light,
    resolve_area_climate_telemetry,
    resolve_area_icon,
    resolve_entity_area_id,
)

__all__ = [
    "bind_coordinator_area_listeners",
    "build_area_telemetry_payload",
    "build_cameras_catalog_payload",
    "build_device_media_urls_payload",
    "build_device_runtime_config_payload",
    "build_home_hub_catalog_payload",
    "build_home_hub_live_payload",
    "build_intercom_call_payload",
    "build_intercom_peers_payload",
    "get_area_climate_telemetry",
    "get_area_climates_summary",
    "get_available_home_categories",
    "get_home_alarms_summary",
    "get_home_hub_summary",
]

_AREA_CACHE_TTL_S: Final = 15.0
_AREA_DEBOUNCE_S: Final = 0.25
_RELEVANT_AREA_SENSOR_CLASSES: Final[frozenset[str]] = frozenset(
    {"temperature", "humidity", "battery"}
)


def _is_relevant_area_sensor(
    hass: HomeAssistant,
    entity_id: str,
    explicit_sensor_ids: frozenset[str],
) -> bool:
    """Return True when `entity_id` is an Area climate/illuminance/battery or explicit configured sensor."""
    if entity_id in explicit_sensor_ids:
        return True
    st = hass.states.get(entity_id)
    if st is None:
        return False
    dev_class = str(st.attributes.get("device_class") or "").strip().lower()
    if dev_class in _RELEVANT_AREA_SENSOR_CLASSES:
        return True
    return is_illuminance_sensor(st, er.async_get(hass).async_get(entity_id))


def _is_area_control_change(changed_eid: str) -> bool:
    """Return True for registry rebuilds (`""`) or entities in `AREA_CONTROL_DOMAINS`."""
    return not changed_eid or changed_eid.split(".", 1)[0] in AREA_CONTROL_DOMAINS


@callback
def _invalidate_area_domain(coordinator: Any) -> None:
    """Invalidate ONLY the cached `area_telemetry` payload and schedule a debounced push."""
    coordinator.domain_cache.clear("area_telemetry")
    coordinator.schedule_debounced_notify()


def get_area_climate_telemetry(
    hass: HomeAssistant, area_id: str | None
) -> dict[str, Any]:
    """Resolve ambient Area temperature and humidity assigned to `area_id`."""
    resolved = resolve_area_climate_telemetry(hass, area_id)
    return {
        "temperature": resolved["temperature"],
        "temperature_unit": resolved["temperature_unit"],
        "humidity": resolved["humidity"],
    }


def _clean_configured_ids(raw: Iterable[str] | None, limit: int) -> list[str]:
    if not raw or isinstance(raw, (str, bytes)):
        return []
    out: list[str] = []
    for item in raw:
        s = str(item or "").strip()
        if s and s not in out:
            out.append(s)
    return out[:limit]


def get_home_hub_summary(
    hass: HomeAssistant,
    thermostat_entities: Iterable[str] | None = None,
    lock_entities: Iterable[str] | None = None,
    garage_entities: Iterable[str] | None = None,
    vacuum_entities: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Resolve explicitly configured multi-entity Home Hub Thermostats, Locks, Garages, and Vacuums."""
    idx = get_area_state_index(hass)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)

    def _area_of(ent_id: str) -> str:
        if idx.started:
            return idx.resolve_entity_area_id(ent_id) or ""
        return (
            resolve_entity_area_id(hass, ent_id, ent_reg=ent_reg, dev_reg=dev_reg) or ""
        )

    thermostats: list[dict[str, Any]] = []
    for ent_id in _clean_configured_ids(thermostat_entities, THERMOSTATS_MAX_RECORDS):
        if (t_st := hass.states.get(ent_id)) is None:
            continue
        tgt_temp, cur_temp = extract_climate_temps(t_st)
        thermostats.append(
            {
                "entity_id": t_st.entity_id,
                "name": resolve_entity_display_name(
                    hass, t_st.entity_id, t_st, ent_reg.async_get(t_st.entity_id)
                ),
                "area_id": _area_of(t_st.entity_id),
                "state": ha_value(t_st.state),
                "target_temp": tgt_temp,
                "current_temp": cur_temp,
                "caps": compute_climate_caps(t_st),
            }
        )

    locks = [
        {
            "entity_id": l_st.entity_id,
            "name": resolve_entity_display_name(
                hass, l_st.entity_id, l_st, ent_reg.async_get(l_st.entity_id)
            ),
            "area_id": _area_of(l_st.entity_id),
            "state": ha_value(l_st.state),
        }
        for ent_id in _clean_configured_ids(lock_entities, LOCKS_MAX_RECORDS)
        if (l_st := hass.states.get(ent_id)) is not None
    ]
    garages = [
        {
            "entity_id": g_st.entity_id,
            "name": resolve_entity_display_name(
                hass, g_st.entity_id, g_st, ent_reg.async_get(g_st.entity_id)
            ),
            "area_id": _area_of(g_st.entity_id),
            "state": ha_value(g_st.state),
        }
        for ent_id in _clean_configured_ids(garage_entities, GARAGES_MAX_RECORDS)
        if (g_st := hass.states.get(ent_id)) is not None
    ]
    vacuums = [
        {
            "entity_id": v_st.entity_id,
            "name": resolve_entity_display_name(
                hass, v_st.entity_id, v_st, ent_reg.async_get(v_st.entity_id)
            ),
            "area_id": _area_of(v_st.entity_id),
            "state": ha_value(v_st.state),
            "caps": compute_vacuum_caps(v_st),
        }
        for ent_id in _clean_configured_ids(vacuum_entities, VACUUMS_MAX_RECORDS)
        if (v_st := hass.states.get(ent_id)) is not None
    ]

    return {
        "thermostats": thermostats,
        "thermostats_meta": thermostat_meta_records(thermostats),
        "thermostats_state": thermostat_state_records(thermostats),
        "locks": locks,
        "locks_meta": entry_meta_records(
            locks, LOCKS_MAX_RECORDS, context="home_hub_catalog.locks"
        ),
        "locks_state": entry_state_records(
            locks, LOCKS_MAX_RECORDS, context="home_hub_live.locks"
        ),
        "garages": garages,
        "garages_meta": entry_meta_records(
            garages, GARAGES_MAX_RECORDS, context="home_hub_catalog.garages"
        ),
        "garages_state": entry_state_records(
            garages, GARAGES_MAX_RECORDS, context="home_hub_live.garages"
        ),
        "vacuums": vacuums,
        "vacuums_meta": vacuum_meta_records(vacuums),
        "vacuums_state": vacuum_state_records(vacuums),
    }


def _is_intercom_available(
    hass: HomeAssistant | None,
    coordinator: Any,
) -> bool:
    if coordinator is not None:
        prefs = getattr(coordinator, "prefs", coordinator)
        eff_speakers = getattr(prefs, "effective_broadcast_speakers", None)
        if isinstance(eff_speakers, (list, tuple)) and eff_speakers:
            return True
    hass_obj = hass or (
        getattr(coordinator, "hass", None) if coordinator is not None else None
    )
    if hass_obj is not None and hasattr(hass_obj, "data"):
        raw_spks = peek_global_config(hass_obj).get(CONF_BROADCAST_SPEAKERS)
        if isinstance(raw_spks, (list, tuple)) and any(
            str(s or "").strip().startswith("media_player.") for s in raw_spks
        ):
            return True
        cur_sub = getattr(coordinator, "subentry_id", None) if coordinator is not None else None
        for other in iter_coordinators(hass_obj):
            if not getattr(other, "is_ble_tag", False) and other.subentry_id != cur_sub:
                return True
    return False


def get_available_home_categories(
    alarms_info: Iterable[Mapping[str, Any]] | Mapping[str, Any],
    hub_info: Mapping[str, Any],
    home_categories: str | None = None,
    *,
    coordinator: Any = None,
    hass: HomeAssistant | None = None,
    has_intercom: bool | None = None,
) -> str:
    """Return comma-separated enabled Home Hub categories that have at least one configured entity."""
    configured = parse_home_categories(home_categories) or list(
        parse_home_categories(DEFAULT_HOME_CATEGORIES)
    )
    intercom_ok = (
        has_intercom
        if has_intercom is not None
        else _is_intercom_available(hass, coordinator)
    )
    has_alarms = (
        bool(alarms_info.get("entity_id"))
        if isinstance(alarms_info, Mapping)
        else any(bool(a.get("entity_id")) for a in alarms_info)
    )
    ordered: list[str] = []
    for tok in configured:
        if tok == "alarm" and has_alarms:
            ordered.append("alarm")
        elif tok == "intercom" and intercom_ok:
            ordered.append("intercom")
        elif tok == "thermostat" and hub_info.get("thermostats"):
            ordered.append("thermostat")
        elif tok == "entry" and (hub_info.get("locks") or hub_info.get("garages")):
            ordered.append("entry")
        elif tok == "vacuum" and hub_info.get("vacuums"):
            ordered.append("vacuum")
    return ",".join(ordered)


def get_area_climates_summary(
    hass: HomeAssistant,
    area_id: str | None,
    local_speaker: str = "",
) -> list[dict[str, Any]]:
    """Return `area_climate_records` for curated `climate.*` entities in `area_id`."""
    if not area_id:
        return area_climate_records(())
    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    idx = get_area_state_index(hass)
    bound_device_ids = latter_bound_esphome_device_ids(hass)
    area_entry = area_reg.async_get_area(area_id)
    area_name = area_entry.name if area_entry else ""

    rows: list[dict[str, Any]] = []
    for state_obj in sorted(
        idx.entities_in_area(area_id, ("climate",)), key=lambda s: s.entity_id
    ):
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
        tgt_temp, cur_temp = extract_climate_temps(state_obj)
        friendly = resolve_entity_display_name(
            hass, state_obj.entity_id, state_obj, ent_reg.async_get(state_obj.entity_id)
        )
        if area_name and friendly.lower().startswith(area_name.lower() + " "):
            friendly = friendly[len(area_name) + 1 :].strip() or friendly
        rows.append(
            {
                "entity_id": state_obj.entity_id,
                "name": friendly,
                "state": ha_value(state_obj.state),
                "target_temp": tgt_temp,
                "current_temp": cur_temp,
                "caps": compute_climate_caps(state_obj),
            }
        )
        if len(rows) >= AREA_CLIMATES_MAX_RECORDS:
            break
    return area_climate_records(rows)


def _build_broadcast_phrases_summary(coordinator: Any) -> list[str]:
    prefs = getattr(coordinator, "prefs", coordinator)
    phrases = getattr(prefs, "broadcast_phrases", None)
    if not isinstance(phrases, (list, tuple)):
        phrases = DEFAULT_BROADCAST_PHRASES
    return broadcast_phrase_records(phrases)


def _build_doorbell_reply_phrases_summary(coordinator: Any) -> list[str]:
    prefs = getattr(coordinator, "prefs", coordinator)
    phrases = getattr(prefs, "doorbell_reply_phrases", None)
    if not isinstance(phrases, (list, tuple)):
        phrases = DEFAULT_DOORBELL_REPLY_PHRASES
    return doorbell_reply_phrase_records(phrases)


def _build_cameras_summary(coordinator: Any) -> list[dict[str, Any]]:
    prefs = coordinator.prefs
    visible_cams = prefs.visible_camera_entities
    carousel_cams = prefs.carousel_camera_entities
    pinned_cam = prefs.pinned_camera_entity
    ring_map = coordinator.intercom.doorbell_ring_map
    vol_overrides = prefs.volume_overrides
    cam_configs = prefs.camera_configs
    rows: list[dict[str, Any]] = []
    for ent_id in visible_cams[:CAMERAS_MAX_RECORDS]:
        meta = resolve_camera_capabilities(
            coordinator.hass,
            ent_id,
            doorbell_ring_map=ring_map,
            carousel_entities=carousel_cams,
            volume_overrides=vol_overrides,
            camera_config=cam_configs.get(ent_id),
            pinned_entity=pinned_cam,
        )
        rows.append(
            {
                "entity_id": meta["entity_id"],
                "name": meta["name"],
                "area_id": meta["area_id"],
                "caps": meta["caps"],
                "unlock_entity": meta["unlock_entity"],
            }
        )
    return camera_records(rows)


def build_home_hub_catalog_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute chunked state and attributes for Protocol v1 `home_hub_catalog`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("home_hub_catalog")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    prefs = coordinator.prefs
    alarms = get_home_alarms_summary(
        coordinator.hass, coordinator.get_opt(CONF_ALARM_ENTITIES)
    )
    hub_info = get_home_hub_summary(
        coordinator.hass,
        thermostat_entities=prefs.thermostat_entities,
        lock_entities=prefs.lock_entities,
        garage_entities=prefs.garage_entities,
        vacuum_entities=prefs.vacuum_entities,
    )
    avail_home_cats = get_available_home_categories(
        alarms,
        hub_info,
        home_categories=prefs.home_categories_csv,
        coordinator=coordinator,
        hass=coordinator.hass,
    )
    alarms_meta = alarm_meta_records(alarms)
    broadcast_phrases = _build_broadcast_phrases_summary(coordinator)
    cat_rev, frames = coordinator.transport.pack_home_hub_catalog_frames(
        alarms_meta,
        hub_info["thermostats_meta"],
        hub_info["locks_meta"],
        hub_info["garages_meta"],
        hub_info["vacuums_meta"],
        broadcast_phrases,
    )
    hh_attrs: dict[str, Any] = {
        "home_categories": avail_home_cats,
        "alarms": alarms,
        "alarms_meta": alarms_meta,
        "thermostats": hub_info["thermostats"],
        "thermostats_meta": hub_info["thermostats_meta"],
        "locks": hub_info["locks"],
        "locks_meta": hub_info["locks_meta"],
        "garages": hub_info["garages"],
        "garages_meta": hub_info["garages_meta"],
        "vacuums": hub_info["vacuums"],
        "vacuums_meta": hub_info["vacuums_meta"],
        "broadcast_phrases": broadcast_phrases,
        "rev": cat_rev,
        "frames": frames,
    }
    res = (avail_home_cats or "unconfigured", hh_attrs)
    coordinator.domain_cache.set_payload(
        "home_hub_catalog", (time.monotonic(), res), rev=cat_rev
    )
    return res


def _live_state_rows_for_ids(
    hass: HomeAssistant, entities: Iterable[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in entities:
        eid = str(item.get("entity_id") or "")
        st = hass.states.get(eid) if eid else None
        out.append({"entity_id": eid, "state": ha_value(st.state) if st is not None else ""})
    return out


def _live_thermostat_rows_for_ids(
    hass: HomeAssistant, thermostats: Iterable[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in thermostats:
        eid = str(item.get("entity_id") or "")
        st = hass.states.get(eid) if eid else None
        if st is None:
            out.append({"entity_id": eid, "state": "", "target_temp": None, "current_temp": None})
        else:
            tgt_temp, cur_temp = extract_climate_temps(st)
            out.append(
                {
                    "entity_id": eid,
                    "state": ha_value(st.state),
                    "target_temp": tgt_temp,
                    "current_temp": cur_temp,
                }
            )
    return out


def build_home_hub_live_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute live state delta aligned 1:1 with the committed `home_hub_catalog`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("home_hub_live")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    cat_state, cat_attrs = coordinator.domain_cache.get_home_hub_catalog_payload()
    cat_rev = int(cat_attrs.get("rev") or 0)
    hass = coordinator.hass
    alarms_live = alarm_state_records(_live_state_rows_for_ids(hass, cat_attrs.get("alarms") or ()))
    thermostats_live = thermostat_state_records(
        _live_thermostat_rows_for_ids(hass, cat_attrs.get("thermostats") or ())
    )
    locks_live = entry_state_records(
        _live_state_rows_for_ids(hass, cat_attrs.get("locks") or ()),
        LOCKS_MAX_RECORDS,
        context="home_hub_live.locks",
    )
    garages_live = entry_state_records(
        _live_state_rows_for_ids(hass, cat_attrs.get("garages") or ()),
        GARAGES_MAX_RECORDS,
        context="home_hub_live.garages",
    )
    vacuums_live = vacuum_state_records(
        _live_state_rows_for_ids(hass, cat_attrs.get("vacuums") or ())
    )
    live_rev, live_payload = coordinator.transport.pack_domain_payload(
        "home_hub_live",
        cat_rev,
        alarms_live,
        thermostats_live,
        locks_live,
        garages_live,
        vacuums_live,
    )
    attrs: dict[str, Any] = {
        "catalog_rev": cat_rev,
        "alarms_state": alarms_live,
        "thermostats_state": thermostats_live,
        "locks_state": locks_live,
        "garages_state": garages_live,
        "vacuums_state": vacuums_live,
        "rev": live_rev,
        "payload": live_payload,
    }
    res = (cat_state, attrs)
    coordinator.domain_cache.set_payload(
        "home_hub_live", (time.monotonic(), res), rev=live_rev
    )
    return res


def build_cameras_catalog_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute chunked state and attributes for Protocol v1 `cameras_catalog`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("cameras_catalog")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    active_cam = (
        coordinator.intercom.active_carousel_camera
        or coordinator.prefs.camera_entity
    )
    camera_snapshot_url = (
        coordinator.transport.build_camera_allowlist_snapshot_url(active_cam)
        if active_cam
        else ""
    )
    camera_stream_url = coordinator.transport.build_camera_stream_url()
    camera_grid_url = coordinator.transport.build_camera_grid_url()
    cameras_summary = _build_cameras_summary(coordinator)
    doorbell_reply_phrases = _build_doorbell_reply_phrases_summary(coordinator)
    screensaver_cameras = coordinator.prefs.build_screensaver_cameras()
    cam_rev, cam_frames = coordinator.transport.pack_cameras_catalog_frames(
        camera_snapshot_url,
        camera_stream_url,
        cameras_summary,
        doorbell_reply_phrases,
        screensaver_cameras,
        camera_grid_url=camera_grid_url,
    )
    cam_attrs: dict[str, Any] = {
        "camera_snapshot_url": camera_snapshot_url,
        "camera_stream_url": camera_stream_url,
        "camera_grid_url": camera_grid_url,
        "cameras_summary": cameras_summary,
        "doorbell_reply_phrases": doorbell_reply_phrases,
        "screensaver_cameras": screensaver_cameras,
        "rev": cam_rev,
        "frames": cam_frames,
    }
    res = (str(len(cameras_summary)), cam_attrs)
    coordinator.domain_cache.set_payload(
        "cameras_catalog", (time.monotonic(), res), rev=cam_rev
    )
    return res


def build_intercom_call_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute live two-way intercom/doorbell call state for Protocol v1 `intercom_call`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("intercom_call")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    hub = get_call_hub(coordinator.hass, coordinator.site_id)
    view = hub.build_device_call_view(coordinator)
    call_rev, call_payload = coordinator.transport.pack_domain_payload(
        "intercom_call", *view.as_domain_tuple()
    )
    attrs: dict[str, Any] = {
        "call_id": view.call_id,
        "state": view.state,
        "kind": view.kind,
        "peer_id": view.peer_id,
        "peer_name": view.peer_name,
        "peer_area": view.peer_area,
        "camera_entity": view.camera_entity,
        "duplex": view.duplex,
        "muted": view.muted,
        "talking": view.talking,
        "started_at": view.started_at,
        "rev": call_rev,
        "payload": call_payload,
    }
    res = (view.state, attrs)
    coordinator.domain_cache.set_payload(
        "intercom_call", (time.monotonic(), res), rev=call_rev
    )
    return res


def build_intercom_peers_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute callable Latter Devices and Areas directory for Protocol v1 `intercom_peers`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("intercom_peers")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    hub = get_call_hub(coordinator.hass, coordinator.site_id)
    peers = hub.build_peers_list(coordinator)
    peers_rev, peers_payload = coordinator.transport.pack_domain_payload(
        "intercom_peers", peers
    )
    attrs: dict[str, Any] = {
        "peers": peers,
        "rev": peers_rev,
        "payload": peers_payload,
    }
    res = (str(len(peers)), attrs)
    coordinator.domain_cache.set_payload(
        "intercom_peers", (time.monotonic(), res), rev=peers_rev
    )
    return res


def build_area_telemetry_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute high-churn Area telemetry for Protocol v1 `area_telemetry`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("area_telemetry")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    pres = coordinator.presence
    area_entry = resolve_active_area_entry(coordinator)
    area_name = area_entry.name if area_entry else "Unassigned"
    area_icon = resolve_area_icon(area_entry)
    eff_area_id = (
        area_entry.id
        if area_entry
        else ("" if coordinator.is_device_away() else (pres.active_area_id or ""))
    )

    if eff_area_id:
        entities = get_area_entities(
            coordinator.hass,
            area_id=eff_area_id,
            domain_filter="all",
            local_speaker=coordinator.local_speaker,
        )
        avail_domains = get_area_available_domains(
            coordinator.hass,
            area_id=eff_area_id,
            local_speaker=coordinator.local_speaker,
            entities=entities,
            area_categories=coordinator.prefs.area_categories_csv,
        )
    else:
        entities = []
        avail_domains = ""
    lights_on = sum(1 for e in entities if e["type"] == "light" and e["active"])
    covers_open = sum(1 for e in entities if e["type"] == "cover" and e["active"])
    climate_telemetry = get_area_climate_telemetry(
        coordinator.hass, eff_area_id or None
    )
    ambient_info = resolve_area_ambient_light(coordinator.hass, eff_area_id or None)
    eff_ambient = apply_ambient_light_deadband(
        coordinator.domain_cache.last_ambient_light,
        eff_area_id,
        ambient_info["ambient_pct"],
        ambient_info["wire"],
    )
    coordinator.domain_cache.last_ambient_light = eff_ambient
    area_ambient_wire = eff_ambient[2]

    area_climates_summary = get_area_climates_summary(
        coordinator.hass, eff_area_id or None, coordinator.local_speaker
    )
    ble_tracker = pres.ble_tracker
    ble_closest = ble_tracker.closest_scanner if ble_tracker else ""
    area_rev, area_payload = coordinator.transport.pack_domain_payload(
        "area_telemetry",
        eff_area_id,
        area_entry.name if area_entry else "",
        ble_closest,
        avail_domains,
        climate_telemetry["temperature"],
        climate_telemetry["humidity"],
        lights_on,
        covers_open,
        area_climates_summary,
        area_icon,
        area_ambient_wire,
    )
    area_attrs: dict[str, Any] = {
        "area_id": eff_area_id,
        "area_name": area_name,
        "area_icon": area_icon,
        "ble_closest_proxy": ble_closest,
        "available_domains": avail_domains,
        "area_temp": climate_telemetry["temperature"],
        "area_humidity": climate_telemetry["humidity"],
        "lights_on": lights_on,
        "covers_open": covers_open,
        "area_climates_summary": area_climates_summary,
        "area_ambient_light": area_ambient_wire,
        "area_lux": ambient_info["lux"],
        "area_lux_display": ambient_info["lux_display"],
        "area_ambient_pct": ambient_info["ambient_pct"],
        "area_illuminance_entity": ambient_info["resolved_entity"],
        "area_illuminance_name": ambient_info["resolved_name"],
        "rev": area_rev,
        "payload": area_payload,
    }
    res = (area_name, area_attrs)
    coordinator.domain_cache.set_payload(
        "area_telemetry", (time.monotonic(), res), rev=area_rev
    )
    return res


def build_device_media_urls_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute signed wallpaper and Photo Frame URLs for Protocol v1 `device_media_urls`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("device_media_urls")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    wallpaper_url = coordinator.visuals.build_wallpaper_url()
    screensaver_photo_url = coordinator.visuals.build_screensaver_photo_url()
    va_asset_url = ""
    rev, payload = coordinator.transport.pack_domain_payload(
        "device_media_urls",
        wallpaper_url,
        screensaver_photo_url,
        va_asset_url,
    )
    attrs: dict[str, Any] = {
        "wallpaper_url": wallpaper_url,
        "screensaver_photo_url": screensaver_photo_url,
        "va_asset_url": va_asset_url,
        "rev": rev,
        "payload": payload,
    }
    res = ("configured" if (wallpaper_url or screensaver_photo_url) else "empty", attrs)
    coordinator.domain_cache.set_payload(
        "device_media_urls", (time.monotonic(), res), rev=rev
    )
    return res


def build_device_runtime_config_payload(coordinator: Any) -> tuple[str, dict[str, Any]]:
    """Compute low-churn site/runtime config for Protocol v1 `device_runtime_config`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("device_runtime_config")
    if cached is not None and (now_m - cached[0]) < _AREA_CACHE_TTL_S:
        cached_payload: tuple[str, dict[str, Any]] = cached[1]
        return cached_payload

    prefs = coordinator.prefs
    eff_pin_policy = prefs.security_pin_policy
    _, hh_cat_attrs = coordinator.domain_cache.get_home_hub_catalog_payload()
    home_categories = str(hh_cat_attrs.get("home_categories") or "")
    local_tz_info, world_clocks_summary = build_time_zone_payloads(
        getattr(coordinator.hass.config, "time_zone", None),
        str(coordinator.get_opt(CONF_WORLD_CLOCKS, "") or ""),
    )
    rev, payload = coordinator.transport.pack_domain_payload(
        "device_runtime_config",
        coordinator.site_id,
        *activity_payload(
            prefs.activity_card_enabled, prefs.activity_sources_csv
        ),
        eff_pin_policy,
        home_categories,
        local_tz_info,
        world_clocks_summary,
    )
    attrs: dict[str, Any] = {
        "site_id": coordinator.site_id,
        "activity_card": prefs.activity_card_enabled,
        "activity_sources": prefs.activity_sources_csv,
        "security_pin_policy": eff_pin_policy,
        "home_categories": home_categories,
        "local_tz_info": local_tz_info,
        "world_clocks_summary": world_clocks_summary,
        "rev": rev,
        "payload": payload,
    }
    res = (coordinator.site_id or "primary", attrs)
    coordinator.domain_cache.set_payload(
        "device_runtime_config", (time.monotonic(), res), rev=rev
    )
    return res


def _build_active_area_listener(
    coordinator: Any,
    schedule_area_push: Callable[[], None],
) -> Callable[[], None] | None:
    idx = get_area_state_index(coordinator.hass)
    unsubs_area: list[Callable[[], None]] = []
    eff_area_entry = resolve_active_area_entry(coordinator)
    listen_area_id = (
        eff_area_entry.id
        if eff_area_entry is not None
        else (coordinator.presence.active_area_id or "")
    )
    if not listen_area_id:
        return None

    @callback
    def _on_lux_or_sensor_event(event: Event[EventStateChangedData]) -> None:
        new_st = event.data.get("new_state")
        old_st = event.data.get("old_state")
        if new_st is None or (old_st is not None and new_st.state == old_st.state):
            return
        _invalidate_area_domain(coordinator)

    lux_ent = str(
        area_illuminance_settings(coordinator.hass, listen_area_id)["entity_id"]
    )
    climate_cfg = area_climate_settings(coordinator.hass, listen_area_id)
    area_entry_for_listen = ar.async_get(coordinator.hass).async_get_area(listen_area_id)
    explicit_sensor_candidates: set[str] = set()
    for cand in (
        lux_ent,
        climate_cfg["temperature_entity"],
        climate_cfg["humidity_entity"],
        str(getattr(area_entry_for_listen, "temperature_entity_id", None) or "").strip()
        if area_entry_for_listen is not None
        else "",
        str(getattr(area_entry_for_listen, "humidity_entity_id", None) or "").strip()
        if area_entry_for_listen is not None
        else "",
    ):
        if cand not in ("", "auto", "average", "disabled") and cand.startswith("sensor."):
            explicit_sensor_candidates.add(cand)
    explicit_sensor_ids = frozenset(explicit_sensor_candidates)

    @callback
    def _on_indexed_area_change(changed_eid: str) -> None:
        if changed_eid.startswith("sensor."):
            if _is_relevant_area_sensor(
                coordinator.hass, changed_eid, explicit_sensor_ids
            ):
                _invalidate_area_domain(coordinator)
            return
        if _is_area_control_change(changed_eid):
            schedule_area_push()

    unsubs_area.append(
        idx.register_area_listener(listen_area_id, _on_indexed_area_change)
    )

    cross_area_sensors = sorted(
        eid
        for eid in explicit_sensor_ids
        if resolve_entity_area_id(coordinator.hass, eid) != listen_area_id
    )
    if cross_area_sensors:
        unsubs_area.append(
            async_track_state_change_event(
                coordinator.hass, cross_area_sensors, _on_lux_or_sensor_event
            )
        )

    @callback
    def _unsub_area_all() -> None:
        for u in unsubs_area:
            u()

    unsub_fn: Callable[[], None] = _unsub_area_all
    return unsub_fn


_SHORTCUT_WATCHED_ATTRS: Final[tuple[str, ...]] = (
    "icon",
    "brightness",
    "current_position",
    "percentage",
    "temperature",
    "current_temperature",
    "target_temp_low",
    "target_temp_high",
    "unit_of_measurement",
    "device_class",
)


def _build_shortcuts_listener(coordinator: Any) -> Callable[[], None] | None:
    tracked_shortcuts: list[str] = []
    for sc_list in (coordinator.prefs.dock_items, coordinator.prefs.pinned_items):
        for sc in sc_list:
            if sc.get("kind") == "entity":
                ent = str(sc.get("target") or "").strip()
                if ent and ent not in tracked_shortcuts:
                    tracked_shortcuts.append(ent)
    if not tracked_shortcuts:
        return None

    @callback
    def _on_shortcut_entity_event(event: Event[EventStateChangedData]) -> None:
        old_st = event.data.get("old_state")
        new_st = event.data.get("new_state")
        if is_media_position_only_tick(old_st, new_st):
            return
        if (
            old_st is not None
            and new_st is not None
            and old_st.state == new_st.state
            and all(
                old_st.attributes.get(attr) == new_st.attributes.get(attr)
                for attr in _SHORTCUT_WATCHED_ATTRS
            )
            and resolve_entity_display_name(None, old_st.entity_id, old_st)
            == resolve_entity_display_name(None, new_st.entity_id, new_st)
        ):
            return
        coordinator.invalidate_domains("shortcuts")

    unsub: Callable[[], None] = async_track_state_change_event(
        coordinator.hass, tracked_shortcuts, _on_shortcut_entity_event
    )
    return unsub


@callback
def bind_coordinator_area_listeners(coordinator: Any) -> None:
    """Bind active Area, Home Hub, Remote Slot, and Shortcut entity listeners on `coordinator`."""
    pres = coordinator.presence
    prefs = coordinator.prefs
    pres.replace_area_listener_unsubs(
        area_entities=None, alarm=None, remotes=None, shortcuts=None
    )

    @callback
    def _schedule_area_push() -> None:
        _invalidate_area_domain(coordinator)

        @callback
        def _push_area_update(_now: datetime) -> None:
            pres.replace_area_debounce_unsub(None)
            if pres.on_area_changed_push_slots is not None:
                coro = pres.on_area_changed_push_slots(coordinator)
                task_name = f"latter_area_slots_{coordinator.device_slug}"
                coordinator.create_background_task(coro, task_name)

        pres.replace_area_debounce_unsub(
            async_call_later(coordinator.hass, _AREA_DEBOUNCE_S, _push_area_update)
        )

    area_unsub = _build_active_area_listener(coordinator, _schedule_area_push)

    tracked_hub: list[str] = []
    for cand in (
        *prefs.alarm_entities,
        *prefs.thermostat_entities,
        *prefs.lock_entities,
        *prefs.garage_entities,
        *prefs.vacuum_entities,
    ):
        if cand and cand not in tracked_hub:
            tracked_hub.append(cand)

    _HUB_META_ATTRS = (
        "friendly_name",
        "supported_features",
        "hvac_modes",
        "code_format",
        "code_arm_required",
    )

    @callback
    def _on_hub_entity_event(event: Event[EventStateChangedData]) -> None:
        old_st = event.data.get("old_state")
        new_st = event.data.get("new_state")
        if (
            old_st is not None
            and new_st is not None
            and all(
                old_st.attributes.get(k) == new_st.attributes.get(k)
                for k in _HUB_META_ATTRS
            )
        ):
            coordinator.invalidate_domains("home_hub_live")
            return
        coordinator.invalidate_domains("home_hub_catalog", "home_hub_live")

    alarm_unsub: Callable[[], None] | None = (
        async_track_state_change_event(
            coordinator.hass,
            tracked_hub,
            _on_hub_entity_event,
        )
        if tracked_hub
        else None
    )

    tracked_rem: list[str] = []
    vol_overrides = prefs.volume_overrides or {}
    for slot in coordinator.media.get_remote_slots():
        mp_ent = slot.get("media_player_entity") or ""
        rem_ent = slot.get("remote_entity") or ""
        ov_ent = vol_overrides.get(mp_ent) or vol_overrides.get(rem_ent) or ""
        for ent in (rem_ent, mp_ent, ov_ent):
            if ent and ent not in tracked_rem:
                tracked_rem.append(ent)
    @callback
    def _on_remote_entity_event(event: Event[EventStateChangedData]) -> None:
        old_st = event.data.get("old_state")
        new_st = event.data.get("new_state")
        if is_media_position_only_tick(old_st, new_st):
            return
        if is_volume_or_mute_changed(old_st, new_st):
            changed_eid = str(event.data.get("entity_id") or "")
            handle_volume_state_change(coordinator, changed_eid, "remote_live")
            return
        coordinator.domain_cache.clear("remote_live")
        coordinator.schedule_debounced_notify()

    remotes_unsub: Callable[[], None] | None = (
        async_track_state_change_event(
            coordinator.hass,
            tracked_rem,
            _on_remote_entity_event,
        )
        if tracked_rem
        else None
    )

    shortcuts_unsub = _build_shortcuts_listener(coordinator)
    pres.replace_area_listener_unsubs(
        area_entities=area_unsub,
        alarm=alarm_unsub,
        remotes=remotes_unsub,
        shortcuts=shortcuts_unsub,
    )
