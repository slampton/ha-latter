"""Per-Area Occupancy and per-Device Timer/Alarm Binary Sensors for Latter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PRESENCE_UNRECORDED_ATTRS
from .coordinator import LatterCoordinator
from .hub_registry import (
    LatterSystemHub,
    get_domain_data,
    get_system_device_info,
)
from .presence.area_fusion import get_sensor_presence_area_ids
from .presence.ble_fabric import get_ble_fabric
from .presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
)

PARALLEL_UPDATES = 0


@dataclass
class _EntryBinaryTracking:
    created_areas: set[str]
    entry_area_ids: set[str] = field(default_factory=set)
    area_entities_by_id: dict[str, LatterAreaOccupancyBinarySensor] = field(
        default_factory=dict
    )

    @callback
    def cleanup(self) -> None:
        self.created_areas.difference_update(self.entry_area_ids)
        self.area_entities_by_id.clear()


@callback
def _handle_area_occupancy_registry_change(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    tracking: _EntryBinaryTracking,
    async_add_entities: AddConfigEntryEntitiesCallback,
    event: Event[Any],
) -> None:
    action = event.data.get("action")
    area_id = str(event.data.get("area_id") or "").strip()
    if not area_id:
        return
    if action == "create":
        if area_id in tracking.created_areas:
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
        tracking.created_areas.add(area_id)
        tracking.entry_area_ids.add(area_id)
        ent = LatterAreaOccupancyBinarySensor(hass, area_entry.id, area_entry.name)
        tracking.area_entities_by_id[area_id] = ent
        async_add_entities([ent])
    elif action == "update":
        existing_ent = tracking.area_entities_by_id.get(area_id)
        area_entry = ar.async_get(hass).async_get_area(area_id)
        if existing_ent is not None and area_entry is not None:
            existing_ent.update_area_metadata(area_entry.name)
    elif action == "remove":
        tracking.created_areas.discard(area_id)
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
                    f"latter_remove_area_occ_{area_id}",
                )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up per-Device timer/alarm binary sensors and per-Area occupancy binary sensors."""
    coordinators = list(entry.runtime_data.coordinators.values())

    for coordinator in coordinators:
        if not coordinator.is_ble_tag:
            async_add_entities(
                [
                    LatterTimerActiveBinarySensor(coordinator),
                    LatterAlarmRingingBinarySensor(coordinator),
                ],
                config_subentry_id=coordinator.subentry_id,
            )

    domain_data = get_domain_data(hass)
    tracking = _EntryBinaryTracking(
        created_areas=domain_data.created_area_occupancy_ids
    )

    area_reg = ar.async_get(hass)
    ble_areas = (
        get_ble_proxy_area_ids(hass)
        | get_ble_signature_area_ids(hass)
        | get_sensor_presence_area_ids(hass)
    )
    candidate_areas = ble_areas or {a.id for a in area_reg.async_list_areas()}

    new_entities: list[LatterAreaOccupancyBinarySensor] = []
    for area_id in sorted(candidate_areas):
        if area_id in tracking.created_areas:
            continue
        area_entry = area_reg.async_get_area(area_id)
        if area_entry is None:
            continue
        tracking.created_areas.add(area_id)
        tracking.entry_area_ids.add(area_id)
        ent = LatterAreaOccupancyBinarySensor(hass, area_entry.id, area_entry.name)
        tracking.area_entities_by_id[area_id] = ent
        new_entities.append(ent)

    @callback
    def _async_on_area_registry_updated(event: Event[Any]) -> None:
        _handle_area_occupancy_registry_change(
            hass, entry, tracking, async_add_entities, event
        )

    @callback
    def _async_on_ble_areas_changed(ble_area_ids: set[str]) -> None:
        added: list[LatterAreaOccupancyBinarySensor] = []
        reg = ar.async_get(hass)
        for area_id in sorted(ble_area_ids):
            if area_id in tracking.created_areas:
                continue
            area_obj = reg.async_get_area(area_id)
            if area_obj is None:
                continue
            tracking.created_areas.add(area_id)
            tracking.entry_area_ids.add(area_id)
            ent = LatterAreaOccupancyBinarySensor(hass, area_obj.id, area_obj.name)
            tracking.area_entities_by_id[area_id] = ent
            added.append(ent)
        if added:
            async_add_entities(added)

    entry.async_on_unload(tracking.cleanup)
    entry.async_on_unload(
        hass.bus.async_listen(
            ar.EVENT_AREA_REGISTRY_UPDATED, _async_on_area_registry_updated
        )
    )
    entry.async_on_unload(
        get_ble_fabric(hass).register_area_discovery_listener(
            _async_on_ble_areas_changed
        )
    )

    if new_entities:
        async_add_entities(new_entities)


class LatterAreaOccupancyBinarySensor(BinarySensorEntity):
    """Binary sensor representing fused BLE + physical sensor occupancy in a Home Assistant Area."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_translation_key = "area_occupancy"
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(
        self,
        hass: HomeAssistant,
        area_id: str,
        area_name: str,
    ) -> None:
        """Initialize the per-area occupancy binary sensor."""
        self.hass = hass
        self._area_id = area_id
        self._area_name = area_name
        self._attr_unique_id = f"latter_area_occupancy_{area_id}"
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
            int(occ.get("tracker_count") or 0),
            tuple(occ.get("occupied_by") or ()),
            tuple(occ.get("occupant_names") or ()),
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
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt into Home Assistant in-place entity_id rename without platform re-add."""
        _ = old_entity_id

    @callback
    def _handle_occupancy_update(self) -> None:
        """Push updated occupancy state to Home Assistant when recorded semantic fields change."""
        occ = get_ble_fabric(self.hass).get_area_occupancy(self._area_id)
        self._cached_occ = occ
        snap = self._build_semantic_snapshot(occ)
        expected_state = "on" if occ.get("is_occupied") else "off"
        cur_st = self.hass.states.get(self.entity_id) if self.entity_id else None
        if (
            snap == self._last_semantic_snapshot
            and cur_st is not None
            and cur_st.state == expected_state
        ):
            return
        self._last_semantic_snapshot = snap
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        """Return True when fused BLE + physical sensor evaluation marks this Area occupied."""
        occ = self._get_occ()
        return bool(occ["is_occupied"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return detailed occupant list, sensor fusion status, and strongest signal telemetry for the Area."""
        occ = self._get_occ()
        return {
            "area_id": self._area_id,
            "area_name": self._area_name,
            "floor_id": occ.get("floor_id"),
            "fusion_mode": occ.get("fusion_mode", "weighted"),
            "confidence_pct": occ.get("confidence_pct", 0),
            "ble_occupied": occ.get("ble_occupied", False),
            "sensor_occupied": occ.get("sensor_occupied", False),
            "active_sensors": occ.get("active_sensors", []),
            "unavailable_sensors": occ.get("unavailable_sensors", []),
            "tracker_count": occ["tracker_count"],
            "occupied_by": occ["occupied_by"],
            "occupant_names": occ.get("occupant_names", []),
            "persons": occ.get("persons", []),
            "closest_device": occ["closest_device"],
            "winning_rssi": occ["winning_rssi"],
            "closest_distance_m": occ.get("closest_distance_m"),
        }


class _BaseLatterDeviceBinarySensor(BinarySensorEntity):
    """Base binary sensor subscribed to event-driven `LatterCoordinator` updates."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: LatterCoordinator, suffix: str) -> None:
        """Initialize the device binary sensor."""
        self.coordinator = coordinator
        self._attr_translation_key = suffix
        self._attr_unique_id = f"{coordinator.subentry_id}_{suffix}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return canonical Latter `DeviceInfo`."""
        return self.coordinator.get_device_info()

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates."""
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt into Home Assistant in-place entity_id rename without platform re-add."""
        _ = old_entity_id

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write updated binary state to Home Assistant."""
        self.async_write_ha_state()


class LatterTimerActiveBinarySensor(_BaseLatterDeviceBinarySensor):
    """Exposes `binary_sensor.<device_slug>_timer_active`."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize timer active binary sensor."""
        super().__init__(coordinator, "timer_active")

    @property
    def is_on(self) -> bool:
        """Return True while the countdown timer is actively ticking."""
        return self.coordinator.prefs.timer_running


class LatterAlarmRingingBinarySensor(_BaseLatterDeviceBinarySensor):
    """Exposes `binary_sensor.<device_slug>_alarm_ringing`."""

    _attr_device_class = BinarySensorDeviceClass.SOUND

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize alarm ringing binary sensor."""
        super().__init__(coordinator, "alarm_ringing")

    @property
    def is_on(self) -> bool:
        """Return True while an alarm or expired timer alert is actively ringing."""
        return self.coordinator.prefs.alarm_ringing
