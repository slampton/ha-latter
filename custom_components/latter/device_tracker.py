"""BLE Device Tracker platform for Latter (`device_tracker.<device_slug>`)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker.const import SourceType
from homeassistant.components.device_tracker.entity import TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PRESENCE_UNRECORDED_ATTRS
from .coordinator import LatterCoordinator
from .entity import LatterEntity, register_subentry_platform_entities
from .presence.ble_fabric import get_ble_fabric
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up `device_tracker.<device_slug>` entities for each Latter device and BLE tag subentry."""
    _ = hass
    register_subentry_platform_entities(
        entry,
        async_add_entities,
        lambda coordinator: [LatterBleDeviceTracker(coordinator)],
    )


class LatterBleDeviceTracker(LatterEntity, TrackerEntity):
    """Exposes `device_tracker.<device_slug>` (`home` / `not_home`) for Home Assistant `person` entities."""

    _attr_name = None
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize the BLE device tracker under its Latter `DeviceEntry`."""
        super().__init__(coordinator, "ble_tracker")

    @property
    def force_update(self) -> bool:
        """Override `TrackerEntity.force_update` (`not should_poll`) to prevent duplicate Recorder rows."""
        return False

    @property
    def source_type(self) -> SourceType:
        """Return Bluetooth LE as the tracker source type."""
        return SourceType.BLUETOOTH_LE

    @property
    def in_zones(self) -> list[str] | None:
        """Return `['zone.home']` when home, `[]` when away, or `None` when disabled/awaiting initial fix."""
        if not self.coordinator.presence.native_ble_tracking_enabled:
            return None
        if (
            not self.coordinator.is_ble_tag
            and self.coordinator.transport.is_device_online()
        ):
            return ["zone.home"]
        if self.coordinator.presence.is_device_away():
            return []
        tracker = self.coordinator.presence.ble_tracker
        if tracker is not None and (tracker.packets_seen > 0 or tracker.current_area_id):
            return ["zone.home"]
        if not self.coordinator.is_ble_tag and self.coordinator.esphome_device_id:
            wifi_ent_id = self.coordinator.device_entity(
                "sensor",
                "_wi_fi_signal",
                "_ip_address",
            )
            wifi_st = (
                self.coordinator.hass.states.get(wifi_ent_id) if wifi_ent_id else None
            )
            if wifi_st is not None and wifi_st.state not in (
                STATE_UNAVAILABLE,
                STATE_UNKNOWN,
                "",
            ):
                return ["zone.home"]
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return current Area, Floor, closest BLE proxy, distance, RSSI, match method, and assigned person."""
        _, attrs = self.coordinator.presence.get_current_area_and_distance()
        return {
            "area_id": attrs["area_id"],
            "area_name": attrs["area_name"],
            "floor_id": attrs["floor_id"],
            "floor_name": attrs["floor_name"],
            "closest_proxy": attrs["closest_proxy"],
            "distance_m": attrs["distance_m"],
            "rssi": attrs["rssi"],
            "match_method": attrs["match_method"],
            "assigned_person": attrs["assigned_person"],
            "last_seen": attrs["last_seen"],
            "area_last_seen": attrs["area_last_seen"],
        }

    @callback
    def _on_added_to_hass(self) -> None:
        """Subscribe to shared BLE fabric occupancy updates alongside coordinator updates."""
        self.async_on_remove(
            get_ble_fabric(self.hass).register_occupancy_listener(
                self._handle_coordinator_update
            )
        )

    def _build_state_snapshot(self) -> tuple[Any, ...]:
        """Return a semantic snapshot of recorded tracker zones and attributes to skip volatile churn."""
        zones = self.in_zones
        _, attrs = self.coordinator.presence.get_current_area_and_distance()
        return (
            tuple(zones) if zones is not None else None,
            attrs["area_id"],
            attrs["area_name"],
            attrs["floor_id"],
            attrs["floor_name"],
            attrs["assigned_person"],
        )
