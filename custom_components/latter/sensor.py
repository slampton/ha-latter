"""Sensor platform for Latter exposing device-scoped (`sensor.<device_slug>_*`) and System-scoped entities."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfLength
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    entity_registry as er,
    floor_registry as fr,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .areas.registry import resolve_person_area_and_distance
from .const import DOMAIN, PRESENCE_UNRECORDED_ATTRS, normalize_device_slug
from .coordinator import LatterCoordinator
from .hub_registry import (
    LatterSystemHub,
    get_domain_data,
    get_system_device_info,
    iter_coordinators,
    resolve_entity_display_name,
)
from .presence.area_fusion import get_sensor_presence_area_ids
from .presence.ble_fabric import get_ble_fabric
from .presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
    has_configured_floors,
)

PARALLEL_UPDATES = 0
EVENT_FLOOR_REGISTRY_UPDATED = fr.EVENT_FLOOR_REGISTRY_UPDATED
MAX_OCCUPANTS_STATE_CHARS = 250
_PRESENCE_UNRECORDED_ATTRS: Final[frozenset[str]] = PRESENCE_UNRECORDED_ATTRS
_FLOOR_UNRECORDED_ATTRS: Final[frozenset[str]] = PRESENCE_UNRECORDED_ATTRS | frozenset(
    {"area_id", "area_name", "source_device"}
)


@dataclass
class _EntrySensorTracking:
    """Per-entry dynamic entity tracking sets cleaned up on unload."""

    registered_persons: set[str]
    registered_subentry_floors: set[str]
    registered_person_floors: set[str]
    created_area_occupants: set[str]
    entry_area_ids: set[str] = field(default_factory=set)
    entry_persons: set[str] = field(default_factory=set)
    entry_subentry_floors: set[str] = field(default_factory=set)
    entry_person_floors: set[str] = field(default_factory=set)
    area_entities_by_id: dict[str, LatterAreaOccupantsSensor] = field(
        default_factory=dict
    )
    person_entities_by_person: dict[str, list[_BaseLatterPersonSensor]] = field(
        default_factory=dict
    )
    floor_entities: list[SensorEntity] = field(default_factory=list)
    last_person_assignments: dict[str, str] = field(default_factory=dict)
    last_floors_enabled: bool | None = None

    @callback
    def cleanup(self) -> None:
        self.created_area_occupants.difference_update(self.entry_area_ids)
        self.registered_persons.difference_update(self.entry_persons)
        self.registered_subentry_floors.difference_update(self.entry_subentry_floors)
        self.registered_person_floors.difference_update(self.entry_person_floors)
        self.area_entities_by_id.clear()
        self.person_entities_by_person.clear()
        self.floor_entities.clear()
        self.last_person_assignments.clear()
        self.last_floors_enabled = None


def _setup_device_sensors(
    coordinators: list[LatterCoordinator],
    tracking: _EntrySensorTracking,
    *,
    floors_initially_enabled: bool,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for coordinator in coordinators:
        dev_entities: list[SensorEntity] = [
            LatterCurrentAreaSensor(coordinator),
            LatterBleDistanceSensor(coordinator),
        ]
        if not coordinator.is_ble_tag:
            dev_entities.append(LatterTimerEndsSensor(coordinator))
        if (
            floors_initially_enabled
            and coordinator.subentry_id not in tracking.registered_subentry_floors
        ):
            tracking.registered_subentry_floors.add(coordinator.subentry_id)
            tracking.entry_subentry_floors.add(coordinator.subentry_id)
            floor_ent = LatterCurrentFloorSensor(coordinator)
            tracking.floor_entities.append(floor_ent)
            dev_entities.append(floor_ent)
        async_add_entities(dev_entities, config_subentry_id=coordinator.subentry_id)


def _create_initial_area_occupant_sensors(
    hass: HomeAssistant, tracking: _EntrySensorTracking
) -> list[SensorEntity]:
    area_reg = ar.async_get(hass)
    ble_areas = (
        get_ble_proxy_area_ids(hass)
        | get_ble_signature_area_ids(hass)
        | get_sensor_presence_area_ids(hass)
    )
    candidate_areas = ble_areas or {a.id for a in area_reg.async_list_areas()}
    system_entities: list[SensorEntity] = []
    for area_id in sorted(candidate_areas):
        if area_id in tracking.created_area_occupants:
            continue
        area_entry = area_reg.async_get_area(area_id)
        if area_entry is None:
            continue
        tracking.created_area_occupants.add(area_id)
        tracking.entry_area_ids.add(area_id)
        ent = LatterAreaOccupantsSensor(hass, area_entry.id, area_entry.name)
        tracking.area_entities_by_id[area_id] = ent
        system_entities.append(ent)
    return system_entities


@callback
def _handle_area_occupants_registry_change(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    tracking: _EntrySensorTracking,
    async_add_entities: AddConfigEntryEntitiesCallback,
    event: Event[Any],
) -> None:
    area_id = str(event.data.get("area_id") or "").strip()
    if not area_id:
        return
    action = event.data.get("action")
    if action == "create":
        if area_id in tracking.created_area_occupants:
            return
        active_areas = (
            get_ble_proxy_area_ids(hass)
            | get_ble_signature_area_ids(hass)
            | get_sensor_presence_area_ids(hass)
        )
        if active_areas and area_id not in active_areas:
            return
        area_entry = ar.async_get(hass).async_get_area(area_id)
        if area_entry is None:
            return
        tracking.created_area_occupants.add(area_id)
        tracking.entry_area_ids.add(area_id)
        ent = LatterAreaOccupantsSensor(hass, area_entry.id, area_entry.name)
        tracking.area_entities_by_id[area_id] = ent
        async_add_entities([ent])
    elif action == "update":
        existing_ent = tracking.area_entities_by_id.get(area_id)
        area_entry = ar.async_get(hass).async_get_area(area_id)
        if existing_ent is not None and area_entry is not None:
            existing_ent.update_area_metadata(area_entry.name)
    elif action == "remove":
        tracking.created_area_occupants.discard(area_id)
        tracking.entry_area_ids.discard(area_id)
        removed_ent = tracking.area_entities_by_id.pop(area_id, None)
        if removed_ent is not None:
            reg = er.async_get(hass)
            if reg.async_get(removed_ent.entity_id) is not None:
                reg.async_remove(removed_ent.entity_id)
            if removed_ent.hass is not None:
                entry.async_create_background_task(
                    hass,
                    removed_ent.async_remove(),
                    f"latter_remove_area_occupants_{area_id}",
                )


@callback
def _prune_orphaned_person_sensors(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    tracking: _EntrySensorTracking,
    active_persons: set[str],
) -> None:
    stale_persons = list(tracking.entry_persons - active_persons)
    if not stale_persons:
        return
    reg = er.async_get(hass)
    for stale_person in stale_persons:
        tracking.registered_persons.discard(stale_person)
        tracking.entry_persons.discard(stale_person)
        tracking.registered_person_floors.discard(stale_person)
        tracking.entry_person_floors.discard(stale_person)
        for ent in tracking.person_entities_by_person.pop(stale_person, ()):
            ent.detach_listeners()
            if ent in tracking.floor_entities:
                tracking.floor_entities.remove(ent)
            if ent.entity_id and reg.async_get(ent.entity_id) is not None:
                reg.async_remove(ent.entity_id)
            if ent.hass is not None:
                entry.async_create_background_task(
                    hass,
                    ent.async_remove(),
                    f"latter_remove_person_{ent.translation_key}_{stale_person}",
                )


@callback
def _ensure_person_sensors(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    coordinators: list[LatterCoordinator],
    tracking: _EntrySensorTracking,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    floors_enabled = has_configured_floors(hass)
    cur_assignments = {
        coord.subentry_id: (
            coord.presence.assigned_person
            if coord.presence.assigned_person
            and coord.presence.assigned_person.startswith("person.")
            else ""
        )
        for coord in coordinators
    }
    if (
        cur_assignments == tracking.last_person_assignments
        and floors_enabled == tracking.last_floors_enabled
    ):
        return
    tracking.last_person_assignments = cur_assignments
    tracking.last_floors_enabled = floors_enabled

    active_persons = {p for p in cur_assignments.values() if p}
    _prune_orphaned_person_sensors(hass, entry, tracking, active_persons)

    new_person_entities: list[SensorEntity] = []
    for person_ent in sorted(active_persons):
        bucket = tracking.person_entities_by_person.setdefault(person_ent, [])
        if person_ent not in tracking.registered_persons:
            tracking.registered_persons.add(person_ent)
            tracking.entry_persons.add(person_ent)
            created: list[_BaseLatterPersonSensor] = [
                LatterPersonCurrentAreaSensor(hass, person_ent),
                LatterPersonBleDistanceSensor(hass, person_ent),
            ]
            bucket.extend(created)
            new_person_entities.extend(created)
        if floors_enabled and person_ent not in tracking.registered_person_floors:
            tracking.registered_person_floors.add(person_ent)
            tracking.entry_person_floors.add(person_ent)
            person_floor_ent = LatterPersonCurrentFloorSensor(hass, person_ent)
            tracking.floor_entities.append(person_floor_ent)
            bucket.append(person_floor_ent)
            new_person_entities.append(person_floor_ent)
    if new_person_entities:
        async_add_entities(new_person_entities)

    for ent_list in tracking.person_entities_by_person.values():
        for ent in ent_list:
            ent.sync_coordinator_listeners(coordinators)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Latter sensors for all device subentries and System-level Area/Person entities."""
    coordinators = list(entry.runtime_data.coordinators.values())
    domain_data = get_domain_data(hass)
    tracking = _EntrySensorTracking(
        registered_persons=domain_data.registered_person_sensors,
        registered_subentry_floors=domain_data.registered_subentry_floors,
        registered_person_floors=domain_data.registered_person_floors,
        created_area_occupants=domain_data.created_area_occupants_ids,
    )

    _setup_device_sensors(
        coordinators,
        tracking,
        floors_initially_enabled=has_configured_floors(hass),
        async_add_entities=async_add_entities,
    )

    system_entities = _create_initial_area_occupant_sensors(hass, tracking)
    if system_entities:
        async_add_entities(system_entities)

    @callback
    def _async_ensure_person_sensors() -> None:
        _ensure_person_sensors(hass, entry, coordinators, tracking, async_add_entities)

    @callback
    def _async_ensure_floor_sensors() -> None:
        if has_configured_floors(hass):
            for coord in coordinators:
                if coord.subentry_id not in tracking.registered_subentry_floors:
                    tracking.registered_subentry_floors.add(coord.subentry_id)
                    tracking.entry_subentry_floors.add(coord.subentry_id)
                    floor_ent = LatterCurrentFloorSensor(coord)
                    tracking.floor_entities.append(floor_ent)
                    async_add_entities(
                        [floor_ent], config_subentry_id=coord.subentry_id
                    )
            _async_ensure_person_sensors()
        for f_ent in tracking.floor_entities:
            if isinstance(f_ent, _BaseLatterPersonSensor):
                f_ent.invalidate_person_cache()
            if getattr(f_ent, "_added_to_hass", False) and f_ent.enabled:
                f_ent.async_write_ha_state()

    @callback
    def _async_on_area_registry_updated(event: Event[Any]) -> None:
        _handle_area_occupants_registry_change(
            hass, entry, tracking, async_add_entities, event
        )
        _async_ensure_floor_sensors()

    @callback
    def _async_on_floor_registry_updated(_event: Event[Any]) -> None:
        _async_ensure_floor_sensors()

    @callback
    def _async_on_ble_areas_changed(ble_area_ids: set[str]) -> None:
        added: list[SensorEntity] = []
        reg = ar.async_get(hass)
        for area_id in sorted(ble_area_ids):
            if area_id in tracking.created_area_occupants:
                continue
            area_obj = reg.async_get_area(area_id)
            if area_obj is None:
                continue
            tracking.created_area_occupants.add(area_id)
            tracking.entry_area_ids.add(area_id)
            ent = LatterAreaOccupantsSensor(hass, area_obj.id, area_obj.name)
            tracking.area_entities_by_id[area_id] = ent
            added.append(ent)
        if added:
            async_add_entities(added)

    _async_ensure_person_sensors()
    entry.async_on_unload(tracking.cleanup)
    entry.async_on_unload(
        hass.bus.async_listen(
            ar.EVENT_AREA_REGISTRY_UPDATED, _async_on_area_registry_updated
        )
    )
    entry.async_on_unload(
        hass.bus.async_listen(
            EVENT_FLOOR_REGISTRY_UPDATED, _async_on_floor_registry_updated
        )
    )
    entry.async_on_unload(
        get_ble_fabric(hass).register_area_discovery_listener(
            _async_on_ble_areas_changed
        )
    )
    for coordinator in coordinators:
        entry.async_on_unload(
            coordinator.async_add_listener(_async_ensure_person_sensors)
        )


class _BaseLatterSensor(SensorEntity):
    """Base sensor subscribed to `LatterCoordinator` updates."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: LatterCoordinator, suffix: str) -> None:
        """Initialize base sensor under its Latter `DeviceEntry`."""
        self.coordinator = coordinator
        self._attr_translation_key = suffix
        self._attr_unique_id = f"{coordinator.subentry_id}_{suffix}"
        self._added_to_hass: bool = False

    @property
    def device_info(self) -> DeviceInfo:
        """Return canonical Latter `DeviceInfo`."""
        return self.coordinator.get_device_info()

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates."""
        self._added_to_hass = True

        @callback
        def _mark_removed() -> None:
            self._added_to_hass = False

        self.async_on_remove(_mark_removed)
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )
        self._on_added_to_hass()

    @callback
    def _on_added_to_hass(self) -> None:
        """Subclass hook invoked after registration without overriding `async_added_to_hass`."""

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt into Home Assistant in-place entity_id rename without platform re-add."""
        _ = old_entity_id

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write updated state to Home Assistant."""
        self.async_write_ha_state()


class LatterTimerEndsSensor(_BaseLatterSensor):
    """Exposes `sensor.<device_slug>_timer_ends` as a UTC timestamp while a countdown timer runs."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize timer ends timestamp sensor."""
        super().__init__(coordinator, "timer_ends")

    @property
    def native_value(self) -> datetime | None:
        """Return timezone-aware UTC end timestamp while running, or `None` when paused/idle."""
        return self.coordinator.prefs.timer_ends_at_dt

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return timer lifecycle state and paused remaining seconds."""
        running = self.coordinator.prefs.timer_running
        paused = self.coordinator.prefs.timer_paused
        state = "running" if running else ("paused" if paused else "idle")
        remaining = (
            self.coordinator.prefs.current_timer_remaining_sec if paused else 0
        )
        return {
            "state": state,
            "paused_remaining_s": remaining,
        }


class LatterCurrentAreaSensor(_BaseLatterSensor):
    """Exposes `sensor.<device_slug>_current_area` with live Area name or `'Away'`."""

    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize current area sensor."""
        super().__init__(coordinator, "current_area")
        self._last_semantic_snapshot: tuple[Any, ...] | None = None

    def _build_semantic_snapshot(self) -> tuple[Any, ...]:
        state, attrs = self.coordinator.get_current_area_and_distance()
        return (
            state,
            attrs.get("area_id"),
            attrs.get("area_name"),
            attrs.get("floor_id"),
            attrs.get("floor_name"),
            attrs.get("is_home"),
            attrs.get("assigned_person"),
        )

    @callback
    def _on_added_to_hass(self) -> None:
        """Seed initial semantic snapshot on registration."""
        self._last_semantic_snapshot = self._build_semantic_snapshot()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write state only when semantic Area/Floor/assignment values change."""
        snap = self._build_semantic_snapshot()
        cur_st = self.hass.states.get(self.entity_id) if self.entity_id else None
        if (
            snap == self._last_semantic_snapshot
            and cur_st is not None
            and cur_st.state == snap[0]
        ):
            return
        self._last_semantic_snapshot = snap
        self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        """Return active Area name or `'Away'`."""
        state, _ = self.coordinator.get_current_area_and_distance()
        return state

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return BLE distance in meters, closest proxy, and person assignment."""
        _, attrs = self.coordinator.get_current_area_and_distance()
        return dict(attrs)


class LatterCurrentFloorSensor(_BaseLatterSensor):
    """Exposes `sensor.<device_slug>_current_floor` with live Floor name, `'Unassigned'`, or `'Away'`."""

    _unrecorded_attributes = _FLOOR_UNRECORDED_ATTRS

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize current floor sensor."""
        super().__init__(coordinator, "current_floor")
        self._last_semantic_snapshot: tuple[Any, ...] | None = None

    def _build_semantic_snapshot(self) -> tuple[Any, ...]:
        _, attrs = self.coordinator.get_current_area_and_distance()
        return (
            str(attrs["floor_name"]),
            attrs.get("floor_id"),
            attrs.get("is_home"),
            attrs.get("assigned_person"),
        )

    @callback
    def _on_added_to_hass(self) -> None:
        """Seed initial semantic snapshot on registration."""
        self._last_semantic_snapshot = self._build_semantic_snapshot()

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write state only when recorded Floor attributes change."""
        snap = self._build_semantic_snapshot()
        cur_st = self.hass.states.get(self.entity_id) if self.entity_id else None
        if (
            snap == self._last_semantic_snapshot
            and cur_st is not None
            and cur_st.state == snap[0]
        ):
            return
        self._last_semantic_snapshot = snap
        self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        """Return active Floor name, `'Unassigned'`, or `'Away'`."""
        _, attrs = self.coordinator.get_current_area_and_distance()
        return str(attrs["floor_name"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return Floor, Area, home status, and person assignment attributes."""
        _, attrs = self.coordinator.get_current_area_and_distance()
        return {
            "floor_id": attrs["floor_id"],
            "area_id": attrs["area_id"],
            "area_name": attrs["area_name"],
            "is_home": attrs["is_home"],
            "assigned_person": attrs["assigned_person"],
        }


class LatterBleDistanceSensor(_BaseLatterSensor):
    """Exposes `sensor.<device_slug>_ble_distance` in canonical Home Assistant meters."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize BLE distance sensor."""
        super().__init__(coordinator, "ble_distance")

    @callback
    def _on_added_to_hass(self) -> None:
        """Subscribe to dedicated RSSI/distance updates when enabled."""
        self.async_on_remove(
            get_ble_fabric(self.hass).register_distance_listener(
                self._handle_coordinator_update
            )
        )

    @property
    def native_value(self) -> float | None:
        """Return estimated distance in meters to the closest Area proxy."""
        _, attrs = self.coordinator.get_current_area_and_distance()
        dist_m = attrs.get("distance_m")
        return round(float(dist_m), 2) if dist_m is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return distance in meters, RSSI, and closest proxy."""
        _, attrs = self.coordinator.get_current_area_and_distance()
        return dict(attrs)


class _BaseLatterPersonSensor(SensorEntity):
    """Base sensor for a person's fused BLE Area and distance across all devices assigned to them."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, person_entity: str) -> None:
        """Initialize the person sensor under the Latter System service device."""
        self.hass = hass
        self._person_entity = person_entity
        self._person_slug = normalize_device_slug(person_entity.split(".", 1)[-1])
        p_st = hass.states.get(person_entity)
        self._person_friendly = resolve_entity_display_name(
            hass,
            person_entity,
            p_st,
            fallback=self._person_slug.replace("_", " ").title(),
        )
        self._attr_translation_placeholders = {"person_name": self._person_friendly}
        self._cached_person: tuple[str, dict[str, Any]] | None = None
        self._coord_unsubs: dict[str, Callable[[], None]] = {}
        self._fabric_unsub: Callable[[], None] | None = None
        self._distance_unsub: Callable[[], None] | None = None
        self._added_to_hass: bool = False
        self._last_semantic_snapshot: tuple[Any, ...] | None = None

    def _build_person_semantic_snapshot(
        self, area_name: str, attrs: dict[str, Any]
    ) -> tuple[Any, ...] | None:
        return (
            area_name,
            attrs.get("area_id"),
            attrs.get("area_name"),
            attrs.get("floor_id"),
            attrs.get("floor_name"),
            attrs.get("is_home"),
            attrs.get("source_device"),
        )

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt into Home Assistant in-place entity_id rename without platform re-add."""
        _ = old_entity_id

    @callback
    def detach_listeners(self) -> None:
        """Unsubscribe from BLE fabric and all coordinator listeners."""
        self._added_to_hass = False
        if self._fabric_unsub is not None:
            self._fabric_unsub()
            self._fabric_unsub = None
        if self._distance_unsub is not None:
            self._distance_unsub()
            self._distance_unsub = None
        for unsub in list(self._coord_unsubs.values()):
            unsub()
        self._coord_unsubs.clear()

    @callback
    def sync_coordinator_listeners(
        self,
        coordinators: Iterable[LatterCoordinator],
        *,
        notify: bool = True,
    ) -> None:
        """Keep coordinator subscriptions aligned to devices currently assigned to this person."""
        if not self._added_to_hass or not self.enabled:
            return
        target_low = self._person_entity.lower()
        desired = {
            coord.subentry_id: coord
            for coord in coordinators
            if coord.presence.assigned_person.lower() == target_low
        }
        changed = False
        for stale_id in list(self._coord_unsubs):
            if stale_id not in desired:
                unsub = self._coord_unsubs.pop(stale_id, None)
                if unsub is not None:
                    unsub()
                changed = True
        for sub_id, coord in desired.items():
            if sub_id not in self._coord_unsubs:
                self._coord_unsubs[sub_id] = coord.async_add_listener(
                    self._handle_person_update
                )
                changed = True
        if changed and notify:
            self._handle_person_update()

    @callback
    def invalidate_person_cache(self) -> None:
        """Clear cached person state snapshot so floor/area re-reads cleanly."""
        self._cached_person = None

    def _get_person_state(self) -> tuple[str, dict[str, Any]]:
        """Return cached or freshly evaluated person Area and distance snapshot."""
        if self._cached_person is None:
            self._cached_person = resolve_person_area_and_distance(
                self.hass, self._person_entity
            )
        return self._cached_person

    @property
    def device_info(self) -> DeviceInfo:
        """Attach person sensors to the System-level Latter service device."""
        return get_system_device_info()

    async def async_added_to_hass(self) -> None:
        """Subscribe to real-time updates from the shared BLE Fabric and assigned coordinators."""
        await super().async_added_to_hass()
        self._added_to_hass = True
        fabric = get_ble_fabric(self.hass)
        self._cached_person = resolve_person_area_and_distance(
            self.hass, self._person_entity
        )
        self._last_semantic_snapshot = self._build_person_semantic_snapshot(
            self._cached_person[0], self._cached_person[1]
        )
        self._fabric_unsub = fabric.register_occupancy_listener(self._handle_person_update)
        self.async_on_remove(self.detach_listeners)
        self.sync_coordinator_listeners(iter_coordinators(self.hass), notify=False)
        self._on_added_to_hass()

    @callback
    def _on_added_to_hass(self) -> None:
        """Subclass hook invoked after registration without overriding `async_added_to_hass`."""

    @callback
    def _handle_person_update(self) -> None:
        """Write updated person location/distance state to Home Assistant when semantic fields change."""
        res = resolve_person_area_and_distance(self.hass, self._person_entity)
        self._cached_person = res
        snap = self._build_person_semantic_snapshot(res[0], res[1])
        cur_st = self.hass.states.get(self.entity_id) if self.entity_id else None
        if (
            snap is not None
            and snap == self._last_semantic_snapshot
            and cur_st is not None
            and cur_st.state == snap[0]
        ):
            return
        self._last_semantic_snapshot = snap
        self.async_write_ha_state()


class LatterPersonCurrentAreaSensor(_BaseLatterPersonSensor):
    """Exposes `sensor.latter_system_<person>_current_area` under the Latter System service device."""

    _attr_translation_key = "person_current_area"
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(self, hass: HomeAssistant, person_entity: str) -> None:
        """Initialize person current area sensor."""
        super().__init__(hass, person_entity)
        self._attr_unique_id = f"{DOMAIN}_person_{self._person_slug}_current_area"

    @property
    def native_value(self) -> str:
        """Return freshest Area name across all devices carried by this person."""
        area_name, _ = self._get_person_state()
        return area_name

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return person BLE Area tracking attributes."""
        _, attrs = self._get_person_state()
        return dict(attrs)


class LatterPersonCurrentFloorSensor(_BaseLatterPersonSensor):
    """Exposes `sensor.latter_system_<person>_current_floor` under the Latter System service device."""

    _attr_translation_key = "person_current_floor"
    _unrecorded_attributes = _FLOOR_UNRECORDED_ATTRS

    def __init__(self, hass: HomeAssistant, person_entity: str) -> None:
        """Initialize person current floor sensor."""
        super().__init__(hass, person_entity)
        self._attr_unique_id = f"{DOMAIN}_person_{self._person_slug}_current_floor"

    def _build_person_semantic_snapshot(
        self, _area_name: str, attrs: dict[str, Any]
    ) -> tuple[Any, ...] | None:
        return (
            str(attrs["floor_name"]),
            attrs.get("floor_id"),
            attrs.get("is_home"),
        )

    @property
    def native_value(self) -> str:
        """Return freshest Floor name across all devices carried by this person."""
        _, attrs = self._get_person_state()
        return str(attrs["floor_name"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return person BLE floor and Area tracking attributes."""
        _, attrs = self._get_person_state()
        return {k: v for k, v in attrs.items() if k != "distance_m"}


class LatterPersonBleDistanceSensor(_BaseLatterPersonSensor):
    """Exposes `sensor.latter_system_<person>_ble_distance` under the Latter System service device."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "person_ble_distance"
    _attr_native_unit_of_measurement = UnitOfLength.METERS
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(self, hass: HomeAssistant, person_entity: str) -> None:
        """Initialize person BLE distance sensor."""
        super().__init__(hass, person_entity)
        self._attr_unique_id = f"{DOMAIN}_person_{self._person_slug}_ble_distance"

    def _build_person_semantic_snapshot(
        self, _area_name: str, _attrs: dict[str, Any]
    ) -> tuple[Any, ...] | None:
        return None

    @callback
    def _on_added_to_hass(self) -> None:
        """Subscribe to dedicated RSSI/distance updates when enabled."""
        self._distance_unsub = get_ble_fabric(self.hass).register_distance_listener(
            self._handle_person_update
        )

    @property
    def native_value(self) -> float | None:
        """Return estimated distance in meters for this person."""
        _, attrs = self._get_person_state()
        dist_m = attrs.get("distance_m")
        return round(float(dist_m), 2) if dist_m is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return person BLE distance attributes."""
        _, attrs = self._get_person_state()
        return dict(attrs)


def format_bounded_occupant_names(
    names: list[str], max_chars: int = MAX_OCCUPANTS_STATE_CHARS
) -> str:
    """Format occupant names cleanly under HA's 255-character state limit."""
    clean = [str(n).strip() for n in names if str(n).strip()]
    if not clean:
        return ""
    joined = ", ".join(clean)
    if len(joined) <= max_chars:
        return joined

    included: list[str] = []
    for idx, name in enumerate(clean):
        remaining = len(clean) - idx
        suffix = f" (+{remaining})"
        candidate_list = [*included, name]
        next_remaining = remaining - 1
        next_suffix = f" (+{next_remaining})" if next_remaining > 0 else ""
        candidate = ", ".join(candidate_list) + next_suffix
        if len(candidate) <= max_chars:
            included.append(name)
        else:
            if not included:
                return f"{name[: max_chars - len(suffix) - 1]}…{suffix}"
            return f"{', '.join(included)} (+{remaining})"
    return ", ".join(included)[:max_chars]


class LatterAreaOccupantsSensor(SensorEntity):
    """Exposes `sensor.latter_system_<area>_occupants` with bounded state (`<255` chars) and full `occupant_names` attribute."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "area_occupants"
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(
        self,
        hass: HomeAssistant,
        area_id: str,
        area_name: str,
    ) -> None:
        """Initialize the per-area occupants sensor."""
        self.hass = hass
        self._area_id = area_id
        self._area_name = area_name
        self._attr_unique_id = f"latter_area_occupants_{area_id}"
        self._attr_suggested_area = area_name
        self._attr_translation_placeholders = {"area_name": area_name}
        self._cached_occ: dict[str, Any] | None = None
        self._added_to_hass: bool = False
        self._last_semantic_snapshot: tuple[Any, ...] | None = None

    def _build_semantic_snapshot(self, occ: dict[str, Any]) -> tuple[Any, ...]:
        return (
            bool(occ.get("is_occupied")),
            self._area_name,
            occ.get("floor_id"),
            tuple(occ.get("occupant_names") or ()),
            tuple(occ.get("occupied_by") or ()),
            tuple(occ.get("persons") or ()),
        )

    @callback
    def update_area_metadata(self, area_name: str) -> None:
        """Refresh the Area name when the Area registry entry is renamed."""
        self._area_name = area_name
        self._attr_suggested_area = area_name
        self._attr_translation_placeholders = {"area_name": area_name}
        if self._added_to_hass and self.enabled:
            self._last_semantic_snapshot = self._build_semantic_snapshot(self._get_occ())
            self.async_write_ha_state()

    def _get_occ(self) -> dict[str, Any]:
        """Return cached or freshly evaluated occupancy snapshot for this Area."""
        if self._cached_occ is None:
            self._cached_occ = get_ble_fabric(self.hass).get_area_occupancy(
                self._area_id
            )
        return self._cached_occ

    @property
    def device_info(self) -> DeviceInfo:
        """Attach Area occupancy sensors to the System-level Latter service device."""
        return get_system_device_info()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt into Home Assistant in-place entity_id rename without platform re-add."""
        _ = old_entity_id

    async def async_added_to_hass(self) -> None:
        """Subscribe to real-time updates from the shared Latter BLE Fabric."""
        await super().async_added_to_hass()
        self._added_to_hass = True

        @callback
        def _mark_removed() -> None:
            self._added_to_hass = False

        self.async_on_remove(_mark_removed)
        fabric = get_ble_fabric(self.hass)
        self._cached_occ = fabric.get_area_occupancy(self._area_id)
        self._last_semantic_snapshot = self._build_semantic_snapshot(self._cached_occ)
        self.async_on_remove(
            fabric.register_occupancy_listener(self._handle_occupancy_update)
        )

    @callback
    def _handle_occupancy_update(self) -> None:
        """Push updated occupant state to Home Assistant when recorded semantic fields change."""
        occ = get_ble_fabric(self.hass).get_area_occupancy(self._area_id)
        self._cached_occ = occ
        snap = self._build_semantic_snapshot(occ)
        cur_st = self.hass.states.get(self.entity_id) if self.entity_id else None
        if (
            snap == self._last_semantic_snapshot
            and cur_st is not None
            and cur_st.state == self.native_value
        ):
            return
        self._last_semantic_snapshot = snap
        self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        """Return comma-separated occupant names (`<255` chars), `'Occupied (Sensor)'`, or `'Empty'`."""
        occ = self._get_occ()
        names = list(occ.get("occupant_names") or [])
        if names:
            return format_bounded_occupant_names(names)
        if occ.get("is_occupied"):
            return "Occupied (Sensor)"
        return "Empty"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return detailed occupant list, sensor fusion status, and signal attributes."""
        occ = self._get_occ()
        return {
            "area_id": self._area_id,
            "area_name": self._area_name,
            "floor_id": occ.get("floor_id"),
            "is_occupied": occ.get("is_occupied", False),
            "occupant_count": len(occ.get("occupant_names") or []),
            "occupant_names": list(occ.get("occupant_names") or []),
            "persons": occ.get("persons", []),
            "occupied_by": occ.get("occupied_by", []),
            "fusion_mode": occ.get("fusion_mode", "weighted"),
            "confidence_pct": occ.get("confidence_pct", 0),
            "ble_occupied": occ.get("ble_occupied", False),
            "sensor_occupied": occ.get("sensor_occupied", False),
            "active_sensors": occ.get("active_sensors", []),
            "unavailable_sensors": occ.get("unavailable_sensors", []),
            "closest_device": occ.get("closest_device"),
            "winning_rssi": occ.get("winning_rssi"),
            "closest_distance_m": occ.get("closest_distance_m"),
        }
