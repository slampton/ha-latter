"""Shared `LatterBleFabric` singleton and per-Area presence summary builder."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
import logging
import time
from typing import Any, Final

from homeassistant.components import bluetooth
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
)
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)

from ..areas.registry import (
    area_climate_sensor_choices,
    area_illuminance_sensor_choices,
    latter_bound_esphome_device_ids,
    resolve_area_ambient_light,
    resolve_area_climate_telemetry,
    resolve_person_primary_coordinator,
)
from ..const import CONF_AREA_CLIMATE_CONFIG, CONF_AREA_ILLUMINANCE_CONFIG
from ..hub_registry import (
    get_area_state_index,
    get_domain_data,
    is_irrelevant_registry_update,
    is_own_area_write_event,
    iter_coordinators,
    mark_studio_ble_dirty,
    peek_domain_data,
    peek_global_config,
    resolve_entity_display_name,
)
from .area_fusion import (
    area_fusion_sensor_choices,
    area_fusion_settings,
    evaluate_area_sensor_fusion,
    get_sensor_presence_area_ids,
    get_tracked_fusion_entity_ids,
    invalidate_area_fusion_index,
)
from .ble_math import EDDYSTONE_UUID_PREFIX, safe_rssi_int
from .ble_registry import (
    APPLE_COMPANY_ID,
    AWAY_CHECK_INTERVAL_SECONDS,
    IBEACON_PREFIX,
    SURVEY_RETENTION_SECONDS,
    clear_scanner_area_cache,
    current_ble_scanners,
    extract_adv_ref_power_dbm,
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
    mac_to_int,
    resolve_floor_info,
    set_scanner_area_cache_active,
)
from .ble_scoring import register_ble_fabric_factory
from .ble_tracker import LatterNativeBleTracker

__all__ = [
    "EDDYSTONE_SERVICE_DATA_UUID",
    "LatterBleFabric",
    "build_survey_delta_payload",
    "get_all_areas_presence_summary",
    "get_ble_fabric",
]

_LOGGER = logging.getLogger(__name__)

EDDYSTONE_SERVICE_DATA_UUID: Final = "0000feaa-0000-1000-8000-00805f9b34fb"
_MIN_VALID_RSSI_DBM: Final = -100
_MAC_DISCOVERY_RETRY_S: Final = 30.0
_PAIR_TUPLE_LEN: Final = 2
_DEFAULT_FUSION_THRESHOLD_PCT: Final = 50
_IBEACON_MIN_BYTES: Final = 20
_EDDYSTONE_UID_MIN_BYTES: Final = 18
_EDDYSTONE_FRAME_MASK: Final = 0xF0


def build_survey_delta_payload(
    tracker: Any, *, subentry_id: str = ""
) -> dict[str, Any]:
    """Build an on-demand `ble_survey_delta` payload for a single BLE tracker."""
    resolved_sub = str(
        subentry_id or getattr(tracker, "subentry_id", "") or ""
    ).strip()
    return {
        "type": "ble_survey_delta",
        "subentry_id": resolved_sub,
        "ble_survey_rows": tracker.get_scanner_calibration_telemetry(),
        "ble_packets_seen": int(getattr(tracker, "packets_seen", 0) or 0),
        "ble_closest_proxy": str(getattr(tracker, "closest_scanner", "") or ""),
    }


def _extract_adv_keys(
    address: str,
    mfg_data: Mapping[int, bytes],
    service_data: Mapping[str, bytes],
) -> tuple[int | None, str, str, str]:
    """Parse `(mac_int, ibeacon_uuid_hex, eddystone_uid_hex, eddystone_ns_hex)` once."""
    adv_int = mac_to_int(address) if address else None
    ibeacon_uuid = ""
    apple_bytes = mfg_data.get(APPLE_COMPANY_ID)
    if (
        apple_bytes
        and len(apple_bytes) >= _IBEACON_MIN_BYTES
        and apple_bytes[:2] == IBEACON_PREFIX
    ):
        ibeacon_uuid = apple_bytes[2:18].hex().lower()

    eddystone_uid = ""
    eddystone_ns = ""
    for svc_uuid, svc_bytes in service_data.items():
        u_low = str(svc_uuid).lower()
        if (
            (u_low.startswith(EDDYSTONE_UUID_PREFIX) or u_low == "feaa")
            and isinstance(svc_bytes, (bytes, bytearray))
            and len(svc_bytes) >= _EDDYSTONE_UID_MIN_BYTES
            and (svc_bytes[0] & _EDDYSTONE_FRAME_MASK) == 0x00
        ):
            raw_b = bytes(svc_bytes)
            eddystone_uid = raw_b[2:18].hex().lower()
            eddystone_ns = raw_b[2:12].hex().lower()
            break
    return adv_int, ibeacon_uuid, eddystone_uid, eddystone_ns


def _person_owns_area_attribution(
    hass: HomeAssistant,
    person_entity: str,
    area_id: str,
    all_coords: list[Any],
    cache: dict[str, str],
) -> bool:
    """Return True when `person_entity`'s canonical carried Device resolves to `area_id`."""
    p_low = person_entity.lower()
    if p_low not in cache:
        primary = resolve_person_primary_coordinator(
            hass, person_entity, coordinators=all_coords
        )
        if primary is None or primary.presence.is_device_away():
            cache[p_low] = ""
        else:
            cache[p_low] = str(
                primary.presence.get_current_area_and_distance()[1].get("area_id") or ""
            )
    return cache[p_low] == area_id


def _collect_area_tracker_occupants(
    hass: HomeAssistant,
    trackers: list[LatterNativeBleTracker],
    area_id: str,
    resolved_coords: Mapping[str, Any],
) -> tuple[
    list[str],
    list[str],
    list[str],
    int | None,
    str | None,
    float | None,
    str,
]:
    occupants: list[str] = []
    occupant_names: list[str] = []
    persons: list[str] = []
    best_rssi: int | None = None
    closest_dev: str | None = None
    closest_dist_m: float | None = None
    closest_match_method = ""
    all_coords = list(resolved_coords.values())
    person_area_cache: dict[str, str] = {}

    for tracker in trackers:
        if tracker.is_away or tracker.current_area_id != area_id:
            continue
        slug = tracker.raw_slug
        coord = resolved_coords.get(slug)
        if coord is not None and coord.presence.is_device_away():
            continue
        occupants.append(slug)
        p_ent = (
            str(
                getattr(getattr(coord, "presence", coord), "assigned_person", "")
                or ""
            ).strip()
            if coord
            else ""
        )
        if (
            p_ent
            and p_ent.startswith("person.")
            and _person_owns_area_attribution(
                hass, p_ent, area_id, all_coords, person_area_cache
            )
        ):
            if p_ent not in persons:
                persons.append(p_ent)
            p_st = hass.states.get(p_ent)
            p_name = resolve_entity_display_name(
                hass,
                p_ent,
                p_st,
                fallback=p_ent.split(".", 1)[-1].replace("_", " ").title(),
            )
            if p_name not in occupant_names:
                occupant_names.append(p_name)
        else:
            d_label = slug.replace("_", " ").replace("-", " ").title()
            if d_label not in occupant_names:
                occupant_names.append(d_label)

        if tracker.winning_rssi is not None and (
            best_rssi is None or tracker.winning_rssi > best_rssi
        ):
            best_rssi = tracker.winning_rssi
            closest_dev = slug
            closest_dist_m = tracker.winning_distance_m
            closest_match_method = tracker.match_method or "distance"

    return (
        occupants,
        occupant_names,
        persons,
        best_rssi,
        closest_dev,
        closest_dist_m,
        closest_match_method,
    )


class LatterBleFabric:
    """Domain-level singleton Bluetooth scanner fabric shared across all Latter & BLE Tag trackers."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the shared BLE scanner fabric."""
        self.hass = hass
        self._trackers: list[LatterNativeBleTracker] = []
        self._trackers_by_mac: dict[int, list[LatterNativeBleTracker]] = {}
        self._trackers_by_ibeacon_uuid: dict[str, list[LatterNativeBleTracker]] = {}
        self._trackers_by_eddystone: dict[str, list[LatterNativeBleTracker]] = {}
        self._fallback_trackers: list[LatterNativeBleTracker] = []
        self._occupancy_listeners: list[Callable[[], None]] = []
        self._distance_listeners: list[Callable[[], None]] = []
        self._area_discovery_listeners: list[Callable[[set[str]], None]] = []
        self._survey_listeners: list[tuple[Callable[[Any], None], str | None]] = []
        self._unsub_ble: Callable[[], None] | None = None
        self._unsub_eddystone: Callable[[], None] | None = None
        self._unsub_registry_events: Callable[[], None] | None = None
        self._adv_unsubs: dict[str, Callable[[], None]] = {}
        self._unsub_away_timer: Callable[[], None] | None = None
        self._unsub_sensor_events: Callable[[], None] | None = None
        self._batch_coord_map: dict[str, Any] | None = None
        self._batch_occ_cache: dict[str, dict[str, Any]] | None = None
        self.ble_occupancy_rev: int = 0
        self.ble_distance_rev: int = 0

    def has_tracker(self, tracker: Any) -> bool:
        """Return True if `tracker` is registered on this fabric."""
        return tracker in self._trackers

    @callback
    def _ensure_registry_listeners(self) -> None:
        """Keep Area/Device/Entity/Floor registry cache invalidation active while needed."""
        if self._unsub_registry_events is not None:
            return
        set_scanner_area_cache_active(self.hass, True)
        reg_unsubs = [
            self.hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED, self._invalidate_caches
            ),
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._invalidate_caches
            ),
            self.hass.bus.async_listen(
                ar.EVENT_AREA_REGISTRY_UPDATED, self._invalidate_caches
            ),
            self.hass.bus.async_listen(
                fr.EVENT_FLOOR_REGISTRY_UPDATED, self._invalidate_caches
            ),
        ]

        @callback
        def _unsub_regs() -> None:
            for u in reg_unsubs:
                u()

        self._unsub_registry_events = _unsub_regs

    @callback
    def _maybe_stop_registry_listeners(self) -> None:
        """Stop registry invalidation listeners when no trackers, occupancy, or Area listeners remain."""
        if (
            not self._trackers
            and not self._occupancy_listeners
            and not self._distance_listeners
            and not self._area_discovery_listeners
            and self._unsub_registry_events is not None
        ):
            self._unsub_registry_events()
            self._unsub_registry_events = None
            set_scanner_area_cache_active(self.hass, False)

    @callback
    def _invalidate_caches(self, event: Any = None) -> None:
        """Invalidate scanner-to-Area caches, fusion index, and targeted fusion listeners."""
        if event is not None and (
            is_own_area_write_event(self.hass, event)
            or is_irrelevant_registry_update(
                str(getattr(event, "event_type", "") or ""),
                getattr(event, "data", None),
            )
        ):
            return
        clear_scanner_area_cache(self.hass)
        for tracker in self._trackers:
            tracker.invalidate_scanner_cache()
        self.sync_tracker_addresses()
        invalidate_area_fusion_index(self.hass)
        self.notify_ble_areas_changed()
        if self._occupancy_listeners:
            self.rebind_fusion_sensor_listener()
            self.notify_occupancy_listeners()

    @callback
    def register_area_discovery_listener(
        self, listener: Callable[[set[str]], None]
    ) -> Callable[[], None]:
        """Register a platform callback notified whenever BLE-mapped Area IDs change."""
        if listener not in self._area_discovery_listeners:
            self._area_discovery_listeners.append(listener)
        self._ensure_registry_listeners()

        @callback
        def _unsub() -> None:
            if listener in self._area_discovery_listeners:
                self._area_discovery_listeners.remove(listener)
            self._maybe_stop_registry_listeners()

        unsub: Callable[[], None] = _unsub
        return unsub

    @callback
    def notify_ble_areas_changed(self) -> None:
        """Notify entity platforms so newly BLE-mapped Areas get occupancy/occupants entities immediately."""
        self.ble_occupancy_rev += 1
        mark_studio_ble_dirty(self.hass)
        if not self._area_discovery_listeners:
            return
        active_areas = (
            get_ble_proxy_area_ids(self.hass)
            | get_ble_signature_area_ids(self.hass)
            | get_sensor_presence_area_ids(self.hass)
        )
        for listener in list(self._area_discovery_listeners):
            listener(active_areas)

    @callback
    def rebind_fusion_sensor_listener(self) -> None:
        """Subscribe ONLY to tracked Area fusion `binary_sensors` (never global `state_changed`)."""
        if self._unsub_sensor_events is not None:
            self._unsub_sensor_events()
            self._unsub_sensor_events = None
        if not self._occupancy_listeners:
            return
        tracked_ids = sorted(get_tracked_fusion_entity_ids(self.hass))
        if not tracked_ids:
            return
        self._unsub_sensor_events = async_track_state_change_event(
            self.hass,
            tracked_ids,
            self._async_on_fusion_sensor_changed,
        )

    @callback
    def register_occupancy_listener(
        self, listener: Callable[[], None]
    ) -> Callable[[], None]:
        """Register a listener for real-time per-Area BLE & sensor-fused occupancy changes."""
        if listener not in self._occupancy_listeners:
            self._occupancy_listeners.append(listener)
        self._ensure_registry_listeners()
        if self._unsub_sensor_events is None:
            self.rebind_fusion_sensor_listener()

        @callback
        def _unsub() -> None:
            if listener in self._occupancy_listeners:
                self._occupancy_listeners.remove(listener)
            if not self._occupancy_listeners and self._unsub_sensor_events is not None:
                self._unsub_sensor_events()
                self._unsub_sensor_events = None
            self._maybe_stop_registry_listeners()

        unsub: Callable[[], None] = _unsub
        return unsub

    @callback
    def register_distance_listener(
        self, listener: Callable[[], None]
    ) -> Callable[[], None]:
        """Register a listener for diagnostic RSSI/distance updates without waking occupancy entities."""
        if listener not in self._distance_listeners:
            self._distance_listeners.append(listener)

        @callback
        def _unsub() -> None:
            if listener in self._distance_listeners:
                self._distance_listeners.remove(listener)
            self._maybe_stop_registry_listeners()

        unsub: Callable[[], None] = _unsub
        return unsub

    @callback
    def notify_distance_listeners(self) -> None:
        """Notify diagnostic distance listeners on same-Area RSSI changes without dirtying occupancy."""
        self.ble_distance_rev += 1
        for listener in list(self._distance_listeners):
            listener()

    @callback
    def register_survey_listener(
        self,
        cb: Callable[[Any], None],
        *,
        subentry_id: str | None = None,
    ) -> Callable[[], None]:
        """Register a Studio WebSocket listener for live survey tracker updates."""
        norm_sub = str(subentry_id).strip() if subentry_id else None
        entry = (cb, norm_sub)
        if entry not in self._survey_listeners:
            self._survey_listeners.append(entry)

        @callback
        def _unsub() -> None:
            if entry in self._survey_listeners:
                self._survey_listeners.remove(entry)

        unsub: Callable[[], None] = _unsub
        return unsub

    @callback
    def emit_survey_delta(self, tracker: Any) -> None:
        """Notify active Studio survey listeners matching `tracker` with zero heavy payload work."""
        if not self._survey_listeners:
            return
        tracker_sub = str(getattr(tracker, "subentry_id", "") or "").strip()
        for cb, filter_sub in list(self._survey_listeners):
            if filter_sub is not None and tracker_sub != filter_sub:
                continue
            cb(tracker)

    @callback
    def _async_on_fusion_sensor_changed(
        self, event: Event[EventStateChangedData]
    ) -> None:
        """Trigger occupancy re-evaluation when a tracked Area fusion sensor changes or is removed."""
        new_st = event.data.get("new_state")
        old_st = event.data.get("old_state")
        if new_st is None:
            if old_st is None:
                return
        elif old_st is not None and new_st.state == old_st.state:
            return
        self.notify_occupancy_listeners()

    @callback
    def notify_occupancy_listeners(self) -> None:
        """Notify all registered occupancy listeners with single-pass coordinator/Area batching."""
        self.ble_occupancy_rev += 1
        mark_studio_ble_dirty(self.hass)
        if not self._occupancy_listeners:
            return
        was_outer = self._batch_occ_cache is None
        if was_outer:
            self._batch_coord_map = {
                coord.device_slug: coord
                for coord in iter_coordinators(self.hass)
                if coord.device_slug
            }
            self._batch_occ_cache = {}
        try:
            for listener in list(self._occupancy_listeners):
                listener()
        finally:
            if was_outer:
                self._batch_coord_map = None
                self._batch_occ_cache = None

    @callback
    def get_area_occupancy(
        self,
        area_id: str,
        *,
        coord_by_slug: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Return deterministic & weighted fused BLE + physical sensor occupancy telemetry for an Area."""
        if (
            coord_by_slug is None
            and self._batch_occ_cache is not None
            and area_id in self._batch_occ_cache
        ):
            return self._batch_occ_cache[area_id]

        area_reg = ar.async_get(self.hass)
        area_obj = area_reg.async_get_area(area_id)
        floor_id = area_obj.floor_id if area_obj else None

        resolved_coords: Mapping[str, Any]
        if coord_by_slug is not None:
            resolved_coords = coord_by_slug
        elif self._batch_coord_map is not None:
            resolved_coords = self._batch_coord_map
        else:
            resolved_coords = {
                coord.device_slug: coord
                for coord in iter_coordinators(self.hass)
                if coord.device_slug
            }

        (
            occupants,
            occupant_names,
            persons,
            best_rssi,
            closest_dev,
            closest_dist_m,
            closest_match_method,
        ) = _collect_area_tracker_occupants(
            self.hass, self._trackers, area_id, resolved_coords
        )

        fused = evaluate_area_sensor_fusion(
            self.hass,
            area_id,
            ble_present=len(occupants) > 0,
            best_rssi=best_rssi,
        )
        clean_floor_id, floor_name = resolve_floor_info(self.hass, floor_id)

        result: dict[str, Any] = {
            "is_occupied": fused["is_occupied"],
            "ble_occupied": fused["ble_occupied"],
            "sensor_occupied": fused["sensor_occupied"],
            "fusion_mode": fused["fusion_mode"],
            "confidence_pct": fused["confidence_pct"],
            "tracker_count": len(occupants),
            "occupied_by": occupants,
            "occupant_names": occupant_names,
            "persons": persons,
            "active_sensors": fused["active_sensors"],
            "available_sensors": fused["available_sensors"],
            "unavailable_sensors": fused["unavailable_sensors"],
            "closest_device": closest_dev,
            "winning_rssi": best_rssi,
            "closest_distance_m": closest_dist_m,
            "match_method": closest_match_method,
            "floor_id": floor_id,
            "floor_name": floor_name if clean_floor_id else "",
        }
        if coord_by_slug is None and self._batch_occ_cache is not None:
            self._batch_occ_cache[area_id] = result
        return result

    @callback
    def resolve_nearest_person_for_scanner(
        self,
        panel_bt_mac: str,
        enter_m: float = 1.2,
        exit_m: float = 1.6,
        *,
        current_person_id: str | None = None,
        now: float | None = None,
    ) -> dict[str, Any] | None:
        """Resolve nearest person within `< enter_m` (or `< exit_m` hysteresis) of a stationary panel's BLE scanner."""
        norm_mac = str(panel_bt_mac or "").strip().upper()
        if not norm_mac:
            return None
        eval_now = time.monotonic() if now is None else float(now)
        eff_enter = max(0.05, float(enter_m))
        eff_exit = max(eff_enter, float(exit_m))
        cur_person = str(current_person_id or "").strip()

        coord_by_slug = (
            self._batch_coord_map
            if self._batch_coord_map is not None
            else {
                coord.device_slug: coord
                for coord in iter_coordinators(self.hass)
                if coord.device_slug
            }
        )
        best_by_person: dict[str, tuple[float, str]] = {}
        for tracker in self._trackers:
            if tracker.is_away:
                continue
            coord = coord_by_slug.get(tracker.raw_slug)
            presence = getattr(coord, "presence", coord) if coord is not None else None
            if presence is None or presence.is_device_away():
                continue
            p_ent = str(getattr(presence, "assigned_person", "") or "").strip()
            if not p_ent.startswith("person."):
                continue
            dist_m = tracker.filtered_distance_for_scanner(norm_mac, eval_now)
            if dist_m is None:
                continue
            threshold_m = eff_exit if (cur_person and p_ent == cur_person) else eff_enter
            if dist_m >= threshold_m:
                continue
            prev = best_by_person.get(p_ent)
            if prev is None or dist_m < prev[0]:
                best_by_person[p_ent] = (dist_m, tracker.raw_slug)

        if not best_by_person:
            return None
        winner_person, (winner_dist, winner_slug) = min(
            best_by_person.items(),
            key=lambda item: (round(item[1][0], 3), item[0] != cur_person, item[0]),
        )
        return {
            "person_id": winner_person,
            "distance_m": round(winner_dist, 2),
            "device_slug": winner_slug,
        }

    @callback
    def _rebuild_tracker_index(self) -> None:
        """Rebuild O(1) lookup indices from active trackers."""
        by_mac: dict[int, list[LatterNativeBleTracker]] = {}
        by_uuid: dict[str, list[LatterNativeBleTracker]] = {}
        by_eddy: dict[str, list[LatterNativeBleTracker]] = {}
        fallback: list[LatterNativeBleTracker] = []

        for tracker in self._trackers:
            indexed = False
            for m_int in tracker.indexed_mac_ints():
                by_mac.setdefault(m_int, []).append(tracker)
                indexed = True
            if tracker.target_uuid_hex:
                by_uuid.setdefault(tracker.target_uuid_hex, []).append(tracker)
                indexed = True
                if tracker.wants_eddystone_matcher:
                    by_eddy.setdefault(tracker.target_uuid_hex, []).append(tracker)
            for presync_uuid in getattr(tracker, "presync_uuid_hexes", ()):
                if presync_uuid and presync_uuid != tracker.target_uuid_hex:
                    bucket = by_uuid.setdefault(presync_uuid, [])
                    if tracker not in bucket:
                        bucket.append(tracker)
                    indexed = True
            if tracker.target_eddystone_namespace_hex:
                by_eddy.setdefault(
                    tracker.target_eddystone_namespace_hex, []
                ).append(tracker)
                indexed = True
            if not indexed:
                fallback.append(tracker)

        self._trackers_by_mac = by_mac
        self._trackers_by_ibeacon_uuid = by_uuid
        self._trackers_by_eddystone = by_eddy
        self._fallback_trackers = fallback

    @callback
    def _register_passive_ble_callback(
        self, matcher: bluetooth.BluetoothCallbackMatcher
    ) -> Callable[[], None] | None:
        try:
            return bluetooth.async_register_callback(
                self.hass,
                self._async_on_shared_ble_advertisement,
                matcher,
                bluetooth.BluetoothScanningMode.PASSIVE,
                replay=bluetooth.BluetoothCallbackReplay.DISABLED,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Passive Bluetooth callback registration skipped: %s", err)
            return None

    @callback
    def _sync_eddystone_matcher(self) -> None:
        """Register the Eddystone-UID service-data matcher ONLY while an Eddystone tracker is active."""
        want_eddystone = self._unsub_ble is not None and any(
            t.wants_eddystone_matcher for t in self._trackers
        )
        if not want_eddystone:
            if self._unsub_eddystone is not None:
                self._unsub_eddystone()
                self._unsub_eddystone = None
            return
        if self._unsub_eddystone is not None:
            return
        ed_matcher = bluetooth.BluetoothCallbackMatcher(
            service_data_uuid=EDDYSTONE_SERVICE_DATA_UUID,
            connectable=False,
        )
        self._unsub_eddystone = self._register_passive_ble_callback(ed_matcher)

    @callback
    def _subscribe_missing_macs(self, missing: list[str]) -> None:
        try:
            for addr in missing:
                self._adv_unsubs[addr] = bluetooth.async_register_advertisement_callback(
                    self.hass,
                    self._async_on_raw_ble_advertisement,
                    addr,
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Raw BLE advertisement callback sync skipped: %s", err)

    @callback
    def sync_tracker_addresses(self) -> None:
        """Refresh O(1) tracker indices, Eddystone matcher, and per-MAC advertisement callbacks."""
        self._rebuild_tracker_index()
        self._sync_eddystone_matcher()
        if self._unsub_ble is None:
            return
        wanted: set[str] = {
            mac.upper()
            for tracker in self._trackers
            for mac in (*tracker.target_macs_formatted, *tracker.matched_ble_addresses)
            if mac
        }
        for stale_addr in list(self._adv_unsubs):
            if stale_addr not in wanted and (
                unsub := self._adv_unsubs.pop(stale_addr, None)
            ) is not None:
                unsub()
        missing = sorted(wanted - set(self._adv_unsubs))
        if missing:
            self._subscribe_missing_macs(missing)

    @callback
    def register_tracker(self, tracker: Any) -> None:
        """Register a BLE tracker and start the shared passive callback fabric if needed."""
        if tracker not in self._trackers:
            self._trackers.append(tracker)
        if self._unsub_ble is None:
            self._async_start_fabric()
        self.sync_tracker_addresses()
        self.seed_tracker_from_scanners_once(tracker)
        self.notify_occupancy_listeners()

    @callback
    def unregister_tracker(self, tracker: Any) -> None:
        """Unregister a BLE tracker and stop the shared fabric when empty."""
        if tracker in self._trackers:
            self._trackers.remove(tracker)
        if not self._trackers:
            self._async_stop_fabric()
        else:
            self.sync_tracker_addresses()
        self.notify_occupancy_listeners()

    @callback
    def _async_start_fabric(self) -> None:
        """Start targeted passive Bluetooth callbacks (Apple iBeacon + per-MAC + conditional Eddystone)."""
        self._ensure_registry_listeners()
        set_scanner_area_cache_active(self.hass, True)
        unsubs: list[Callable[[], None]] = []
        matcher = bluetooth.BluetoothCallbackMatcher(
            manufacturer_id=APPLE_COMPANY_ID,
            manufacturer_data_start=[0x02, 0x15],
            connectable=False,
        )
        if (cb_unsub := self._register_passive_ble_callback(matcher)) is not None:
            unsubs.append(cb_unsub)

        @callback
        def _unsub_combined() -> None:
            for u in unsubs:
                u()

        self._unsub_ble = _unsub_combined
        self._sync_eddystone_matcher()
        self._unsub_away_timer = async_track_time_interval(
            self.hass,
            self._async_check_away_timeouts,
            timedelta(seconds=AWAY_CHECK_INTERVAL_SECONDS),
        )

    @callback
    def _async_stop_fabric(self) -> None:
        """Stop the shared Bluetooth callbacks, per-address raw callbacks, and away-timeout timer."""
        clear_scanner_area_cache(self.hass)
        for unsub_adv in list(self._adv_unsubs.values()):
            unsub_adv()
        self._adv_unsubs.clear()
        if self._unsub_eddystone is not None:
            self._unsub_eddystone()
            self._unsub_eddystone = None
        if self._unsub_ble is not None:
            self._unsub_ble()
            self._unsub_ble = None
        if self._unsub_away_timer is not None:
            self._unsub_away_timer()
            self._unsub_away_timer = None
        self._trackers_by_mac.clear()
        self._trackers_by_ibeacon_uuid.clear()
        self._trackers_by_eddystone.clear()
        self._fallback_trackers.clear()
        invalidate_area_fusion_index(self.hass)
        if not self._occupancy_listeners and self._unsub_sensor_events is not None:
            self._unsub_sensor_events()
            self._unsub_sensor_events = None
        self._maybe_stop_registry_listeners()

    def _candidate_trackers_for_keys(
        self,
        adv_int: int | None,
        ibeacon_uuid: str,
        eddystone_uid: str = "",
        eddystone_ns: str = "",
    ) -> list[LatterNativeBleTracker]:
        """Return deduplicated candidate trackers matching the parsed advertisement keys in O(1)."""
        buckets = [
            bucket
            for bucket in (
                self._trackers_by_mac.get(adv_int) if adv_int is not None else None,
                self._trackers_by_ibeacon_uuid.get(ibeacon_uuid) if ibeacon_uuid else None,
                self._trackers_by_eddystone.get(eddystone_uid) if eddystone_uid else None,
                self._trackers_by_eddystone.get(eddystone_ns) if eddystone_ns else None,
                self._fallback_trackers or None,
            )
            if bucket
        ]
        if not buckets:
            return []
        if len(buckets) == 1:
            return list(buckets[0])
        seen: set[int] = set()
        out: list[LatterNativeBleTracker] = []
        for bucket in buckets:
            for trk in bucket:
                if (tid := id(trk)) not in seen:
                    seen.add(tid)
                    out.append(trk)
        return out

    def _bound_mac_owner_ids(
        self,
        adv_int: int | None,
        candidates: Iterable[LatterNativeBleTracker] = (),
    ) -> set[int]:
        """Return object IDs of registered trackers owning `adv_int` via static or dynamic MAC in O(1)."""
        if adv_int is None:
            return set()
        return {
            id(t)
            for t in (*self._trackers_by_mac.get(adv_int, ()), *candidates)
            if t.owns_bound_mac_int(adv_int)
        }

    @staticmethod
    def _allow_fallback_for_tracker(
        tracker: Any, adv_int: int | None, owner_ids: set[int]
    ) -> bool:
        """Allow `(UUID, major, minor)` fallback unless another tracker explicitly owns `adv_int`."""
        return (
            not owner_ids
            or id(tracker) in owner_ids
            or bool(tracker.owns_bound_mac_int(adv_int))
        )

    @callback
    def _async_on_raw_ble_advertisement(self, service_info: object) -> None:
        self._async_on_shared_ble_advertisement(service_info, None)

    @callback
    def _async_on_shared_ble_advertisement(
        self, service_info: object, change: object
    ) -> None:
        adv_addr = str(getattr(service_info, "address", "") or "").strip().upper()
        if change is not None and adv_addr in self._adv_unsubs:
            return
        mfg_data: Mapping[int, bytes] = getattr(service_info, "manufacturer_data", {}) or {}
        svc_data: Mapping[str, bytes] = getattr(service_info, "service_data", {}) or {}
        adv_int, ib_uuid, ed_uid, ed_ns = _extract_adv_keys(adv_addr, mfg_data, svc_data)
        candidates = self._candidate_trackers_for_keys(adv_int, ib_uuid, ed_uid, ed_ns)
        if not candidates:
            return
        owner_ids = self._bound_mac_owner_ids(adv_int, candidates)
        ambiguous_mac = len(owner_ids) > 1
        for tracker in candidates:
            allow_fallback = self._allow_fallback_for_tracker(tracker, adv_int, owner_ids)
            tracker.async_on_ble_advertisement(
                service_info,
                change,
                allow_ibeacon_fallback=allow_fallback,
                ambiguous_bound_mac=ambiguous_mac,
            )

    @callback
    def _async_check_away_timeouts(self, _now_dt: datetime) -> None:
        if not self._trackers:
            return
        now_mono = time.monotonic()
        trackers = list(self._trackers)
        silent_trackers = [
            tracker
            for tracker in trackers
            if tracker.packets_seen == 0 and not tracker.is_away
        ]
        if silent_trackers:
            self._poll_missed_advertisements(silent_trackers, now_mono)
        discovered_any = False
        for tracker in trackers:
            tracker.check_away_timeout(now_mono)
            if tracker.maybe_discover_bound_macs(now_mono, _MAC_DISCOVERY_RETRY_S):
                discovered_any = True
        if discovered_any:
            self.sync_tracker_addresses()

    def _ingest_scanner_pair_for_candidates(
        self,
        candidates: list[LatterNativeBleTracker],
        addr_str: str,
        adv_int: int | None,
        pair: tuple[Any, Any],
        obs_ctx: tuple[str, str, float | None, float],
    ) -> None:
        source, scanner_name, last_ts, now_mono = obs_ctx
        obs_mono = float(last_ts) if last_ts is not None else now_mono
        is_stale = (
            last_ts is not None and (now_mono - obs_mono) > SURVEY_RETENTION_SECONDS
        )
        ble_dev, adv_data = pair
        mfg_data = getattr(adv_data, "manufacturer_data", {}) or {}
        svc_data = getattr(adv_data, "service_data", {}) or {}
        raw_rssi = getattr(adv_data, "rssi", None)
        if raw_rssi is None:
            raw_rssi = getattr(ble_dev, "rssi", None)
        rssi_int = safe_rssi_int(raw_rssi)
        if rssi_int is None or rssi_int <= _MIN_VALID_RSSI_DBM:
            return
        owner_ids = self._bound_mac_owner_ids(adv_int, candidates)
        ambiguous_mac = len(owner_ids) > 1
        det_rp = extract_adv_ref_power_dbm(adv_data, mfg_data, svc_data)
        for tracker in candidates:
            allow_fallback = self._allow_fallback_for_tracker(tracker, adv_int, owner_ids)
            if not tracker.matches_raw_adv(
                addr_str,
                mfg_data,
                svc_data,
                allow_ibeacon_fallback=allow_fallback,
                ambiguous_bound_mac=ambiguous_mac,
            ):
                continue
            tracker.record_matched_ble_address(addr_str, seed_scanners=False)
            if is_stale:
                continue
            if det_rp is not None:
                tracker.detected_ref_power_dbm = det_rp
            tracker.ingest_proxy_observation(
                source,
                rssi_int,
                obs_mono,
                scanner_name,
                from_poll=last_ts is not None,
            )

    @callback
    def _poll_single_address_o1(
        self,
        only_norm: str,
        silent_ids: set[int],
        unregistered: list[LatterNativeBleTracker],
        now_mono: float,
    ) -> bool:
        """Seed a single MAC via HA Bluetooth's O(1) per-address scanner index when available."""
        try:
            scanner_devs = bluetooth.async_scanner_devices_by_address(
                self.hass, only_norm, connectable=False
            )
        except Exception:  # noqa: BLE001
            return False
        if not scanner_devs:
            return False
        for sd in scanner_devs:
            sc = getattr(sd, "scanner", None)
            source = str(getattr(sc, "source", "") or "")
            ble_dev = getattr(sd, "ble_device", None)
            adv_data = getattr(sd, "advertisement", None)
            if not source or ble_dev is None or adv_data is None:
                continue
            scanner_name = str(getattr(sc, "name", "") or source)
            mfg_data = getattr(adv_data, "manufacturer_data", {}) or {}
            svc_data = getattr(adv_data, "service_data", {}) or {}
            adv_int, ib_uuid, ed_uid, ed_ns = _extract_adv_keys(
                only_norm, mfg_data, svc_data
            )
            candidates = [
                t
                for t in self._candidate_trackers_for_keys(
                    adv_int, ib_uuid, ed_uid, ed_ns
                )
                if id(t) in silent_ids
            ]
            if unregistered:
                candidates.extend(t for t in unregistered if t not in candidates)
            if not candidates:
                continue
            ts_map = getattr(sc, "discovered_device_timestamps", None) or {}
            self._ingest_scanner_pair_for_candidates(
                candidates,
                only_norm,
                adv_int,
                (ble_dev, adv_data),
                (source, scanner_name, ts_map.get(only_norm), now_mono),
            )
        return True

    @callback
    def _poll_missed_advertisements(
        self,
        silent_trackers: list[LatterNativeBleTracker],
        now_mono: float,
        *,
        only_address: str = "",
    ) -> None:
        """Scan active Bluetooth scanners in ONE pass, dispatching only to `silent_trackers` in O(1)."""
        if not silent_trackers:
            return
        only_norm = only_address.strip().upper()
        silent_ids = {id(t) for t in silent_trackers}
        unregistered = [t for t in silent_trackers if not self.has_tracker(t)]
        if only_norm and self._poll_single_address_o1(
            only_norm, silent_ids, unregistered, now_mono
        ):
            return
        for scanner in current_ble_scanners(self.hass):
            source = str(getattr(scanner, "source", "") or "")
            if not source:
                continue
            scanner_name = str(getattr(scanner, "name", "") or source)
            timestamps: dict[str, float] = (
                getattr(scanner, "discovered_device_timestamps", None) or {}
            )
            dev_adv_map: dict[str, tuple[Any, Any]] = (
                getattr(scanner, "discovered_devices_and_advertisement_data", None)
                or {}
            )
            for addr, pair in dev_adv_map.items():
                if not isinstance(pair, tuple) or len(pair) != _PAIR_TUPLE_LEN:
                    continue
                addr_str = str(addr)
                if only_norm and addr_str.strip().upper() != only_norm:
                    continue
                _ble_dev, adv_data = pair
                mfg_data = getattr(adv_data, "manufacturer_data", {}) or {}
                svc_data = getattr(adv_data, "service_data", {}) or {}
                adv_int, ib_uuid, ed_uid, ed_ns = _extract_adv_keys(
                    addr_str, mfg_data, svc_data
                )
                candidates = [
                    t
                    for t in self._candidate_trackers_for_keys(
                        adv_int, ib_uuid, ed_uid, ed_ns
                    )
                    if id(t) in silent_ids
                ]
                if unregistered:
                    candidates.extend(t for t in unregistered if t not in candidates)
                if not candidates:
                    continue
                self._ingest_scanner_pair_for_candidates(
                    candidates,
                    addr_str,
                    adv_int,
                    pair,
                    (source, scanner_name, timestamps.get(addr), now_mono),
                )

    @callback
    def seed_tracker_from_scanners_once(
        self, tracker: Any, *, only_address: str = ""
    ) -> None:
        """Seed `tracker` from current Bluetooth scanner state (optionally restricted to `only_address`)."""
        self._poll_missed_advertisements(
            [tracker], time.monotonic(), only_address=only_address
        )


    @callback
    def async_shutdown(self) -> None:
        """Unconditionally tear down all BLE callbacks, listeners, and timers on integration unload/stop."""
        self._trackers.clear()
        self._occupancy_listeners.clear()
        self._distance_listeners.clear()
        self._area_discovery_listeners.clear()
        self._survey_listeners.clear()
        self._async_stop_fabric()
        if self._unsub_sensor_events is not None:
            self._unsub_sensor_events()
            self._unsub_sensor_events = None
        if self._unsub_registry_events is not None:
            self._unsub_registry_events()
            self._unsub_registry_events = None
        set_scanner_area_cache_active(self.hass, False)


def async_stop_ble_fabric(hass: HomeAssistant) -> None:
    """Stop and release the singleton `LatterBleFabric` when Latter unloads or HA stops."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    fabric = domain_data.ble_fabric
    if isinstance(fabric, LatterBleFabric):
        fabric.async_shutdown()
    domain_data.ble_fabric = None


def get_ble_fabric(hass: HomeAssistant) -> LatterBleFabric:
    """Return or initialize the singleton `LatterBleFabric` instance."""
    domain_data = get_domain_data(hass)
    existing = domain_data.ble_fabric
    if isinstance(existing, LatterBleFabric):
        return existing
    fabric = LatterBleFabric(hass)
    domain_data.ble_fabric = fabric
    return fabric


register_ble_fabric_factory(get_ble_fabric)


def get_all_areas_presence_summary(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Build live per-Area presence, occupant names, confidence score, and fusion/lux settings."""
    area_reg = ar.async_get(hass)
    fabric = get_ble_fabric(hass)
    proxy_areas = get_ble_proxy_area_ids(hass)
    sig_areas = get_ble_signature_area_ids(hass)
    coord_by_slug = {
        coord.device_slug: coord
        for coord in iter_coordinators(hass)
        if coord.device_slug
    }
    global_cfg = peek_global_config(hass)
    raw_lux_cfg = global_cfg.get(CONF_AREA_ILLUMINANCE_CONFIG)
    explicit_lux_areas = (
        {str(aid) for aid in raw_lux_cfg}
        if isinstance(raw_lux_cfg, Mapping)
        else set()
    )
    raw_climate_cfg = global_cfg.get(CONF_AREA_CLIMATE_CONFIG)
    explicit_climate_areas = (
        {str(aid) for aid in raw_climate_cfg}
        if isinstance(raw_climate_cfg, Mapping)
        else set()
    )

    idx = get_area_state_index(hass)
    latter_dev_ids = latter_bound_esphome_device_ids(hass)
    rows: list[dict[str, Any]] = []
    for area_entry in sorted(area_reg.async_list_areas(), key=lambda a: a.name.lower()):
        occ = fabric.get_area_occupancy(area_entry.id, coord_by_slug=coord_by_slug)
        has_proxy = area_entry.id in proxy_areas
        has_sig = area_entry.id in sig_areas
        has_sensors = len(occ["available_sensors"]) > 0
        has_lux_cfg = area_entry.id in explicit_lux_areas
        has_climate_cfg = area_entry.id in explicit_climate_areas
        area_sensor_states = idx.entities_in_area(area_entry.id, ("sensor",))
        lux_choices = area_illuminance_sensor_choices(
            hass, area_entry.id, sensor_states=area_sensor_states
        )
        temp_choices, hum_choices = area_climate_sensor_choices(
            hass,
            area_entry.id,
            sensor_states=area_sensor_states,
            latter_dev_ids=latter_dev_ids,
        )
        if (
            not has_proxy
            and not has_sig
            and not has_sensors
            and not lux_choices
            and not has_lux_cfg
            and not temp_choices
            and not hum_choices
            and not has_climate_cfg
            and not occ["is_occupied"]
        ):
            continue
        fusion_cfg = area_fusion_settings(hass, area_entry.id)
        raw_fusion_sensors = fusion_cfg.get("sensors")
        fusion_sensors = [
            str(s) for s in (raw_fusion_sensors or []) if isinstance(s, str)
        ]
        fusion_choices = area_fusion_sensor_choices(
            hass,
            area_entry.id,
            discovered_available=occ["available_sensors"],
            configured_sensors=fusion_sensors,
        )
        ambient = resolve_area_ambient_light(
            hass,
            area_entry.id,
            lux_choices=lux_choices,
        )
        climate_info = resolve_area_climate_telemetry(
            hass,
            area_entry.id,
            sensor_states=area_sensor_states,
            latter_dev_ids=latter_dev_ids,
        )
        rows.append(
            {
                "area_id": area_entry.id,
                "area_name": area_entry.name,
                "floor_id": area_entry.floor_id or "",
                "floor_name": occ["floor_name"],
                "has_ble_proxy": has_proxy,
                "match_method": occ["match_method"],
                "is_occupied": occ["is_occupied"],
                "fusion_mode": occ["fusion_mode"],
                "confidence_pct": occ["confidence_pct"],
                "occupant_names": occ["occupant_names"],
                "active_sensors": occ["active_sensors"],
                "available_sensors": occ["available_sensors"],
                "unavailable_sensors": occ["unavailable_sensors"],
                "winning_rssi": occ["winning_rssi"],
                "closest_distance_m": occ["closest_distance_m"],
                "fusion_threshold_pct": int(
                    fusion_cfg.get("threshold_pct") or _DEFAULT_FUSION_THRESHOLD_PCT
                ),
                "fusion_sensors": fusion_sensors,
                "fusion_sensor_choices": fusion_choices,
                "illuminance_entity": ambient["configured_entity"],
                "illuminance_resolved_entity": ambient["resolved_entity"],
                "illuminance_resolved_name": ambient["resolved_name"],
                "illuminance_lux_display": ambient["lux_display"],
                "illuminance_unit": ambient["unit"],
                "illuminance_ambient_pct": ambient["ambient_pct"],
                "illuminance_dark_lux": ambient["dark_lux"],
                "illuminance_bright_lux": ambient["bright_lux"],
                "illuminance_calibrated": bool(ambient["is_calibrated"]),
                "illuminance_sensor_choices": [
                    {k: v for k, v in item.items() if k != "has_statistics"}
                    for item in lux_choices
                ],
                "climate_temperature_entity": climate_info["temperature_entity"],
                "climate_temperature_resolved_entity": climate_info["temperature_resolved_entity"],
                "climate_temperature_resolved_name": climate_info["temperature_resolved_name"],
                "climate_temperature_display": climate_info["temperature_display"],
                "climate_temperature_ha_default": climate_info["temperature_ha_default"],
                "climate_humidity_entity": climate_info["humidity_entity"],
                "climate_humidity_resolved_entity": climate_info["humidity_resolved_entity"],
                "climate_humidity_resolved_name": climate_info["humidity_resolved_name"],
                "climate_humidity_display": climate_info["humidity_display"],
                "climate_humidity_ha_default": climate_info["humidity_ha_default"],
                "climate_temperature_choices": temp_choices,
                "climate_humidity_choices": hum_choices,
            }
        )
    return rows
