"""Per-Area Occupancy and per-Device Timer/Alarm Binary Sensors for Latter."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PRESENCE_UNRECORDED_ATTRS
from .coordinator import LatterCoordinator
from .entity import (
    LatterAreaEntityManager,
    LatterAreaPresenceEntity,
    LatterEntity,
    register_subentry_platform_entities,
)
from .hub_registry import get_domain_data
from .presence.area_fusion import get_sensor_presence_area_ids
from .presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
)
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0


def _build_device_binary_sensors(
    coordinator: LatterCoordinator,
) -> list[BinarySensorEntity]:
    if coordinator.is_ble_tag:
        return []
    return [
        LatterTimerActiveBinarySensor(coordinator),
        LatterAlarmRingingBinarySensor(coordinator),
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up per-Device timer/alarm binary sensors and per-Area occupancy binary sensors."""
    register_subentry_platform_entities(
        entry, async_add_entities, _build_device_binary_sensors
    )
    LatterAreaEntityManager(
        hass=hass,
        entry=entry,
        created_areas=get_domain_data(hass).created_area_occupancy_ids,
        async_add_entities=async_add_entities,
        entity_factory=LatterAreaOccupancyBinarySensor,
        remove_task_prefix="latter_remove_area_occ",
        active_areas_resolver=lambda h: (
            get_ble_proxy_area_ids(h)
            | get_ble_signature_area_ids(h)
            | get_sensor_presence_area_ids(h)
        ),
    ).setup()


class LatterAreaOccupancyBinarySensor(LatterAreaPresenceEntity, BinarySensorEntity):
    """Binary sensor representing fused BLE + physical sensor occupancy in a Home Assistant Area."""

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
        super().__init__(
            hass,
            area_id,
            area_name,
            unique_id_prefix="latter_area_occupancy",
        )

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

    def _expected_ha_state(self, occ: dict[str, Any]) -> str:
        return "on" if occ.get("is_occupied") else "off"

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
            "tracker_count": occ.get("tracker_count", 0),
            "occupied_by": occ.get("occupied_by", []),
            "occupant_names": occ.get("occupant_names", []),
            "persons": occ.get("persons", []),
            "closest_device": occ.get("closest_device"),
            "winning_rssi": occ.get("winning_rssi"),
            "closest_distance_m": occ.get("closest_distance_m"),
        }


class _BaseLatterDeviceBinarySensor(LatterEntity, BinarySensorEntity):
    """Base binary sensor subscribed to event-driven `LatterCoordinator` updates."""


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
