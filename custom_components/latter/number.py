"""Sleep-safe Tier 2 Number entities (`number.<device_slug>_*`) for Latter Devices."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import LatterCoordinator
from .hub_registry import LatterSystemHub

PARALLEL_UPDATES = 0
_MIN_ALERT_VOL = 20
_MAX_ALERT_VOL = 100
_STEP_ALERT_VOL = 5
_MIN_BEDTIME_BRI = 5
_MAX_BEDTIME_BRI = 50
_STEP_BEDTIME_BRI = 5


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up curated sleep-safe Latter number controls for each Device subentry."""
    coordinators: list[LatterCoordinator] = list(entry.runtime_data.coordinators.values())

    for coordinator in coordinators:
        if coordinator.is_ble_tag:
            continue
        dev_entities: list[NumberEntity] = []
        if coordinator.has_speaker:
            dev_entities.append(LatterAlertVolumeNumber(coordinator))
        if coordinator.has_display:
            dev_entities.append(LatterBedtimeBrightnessNumber(coordinator))
        if dev_entities:
            async_add_entities(
                dev_entities,
                config_subentry_id=coordinator.subentry_id,
            )


class _BaseLatterPrefNumber(NumberEntity):
    """Base sleep-safe percentage number entity backed by Protocol v3 `device_prefs`."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: LatterCoordinator,
        pref_key: str,
        min_val: int,
        max_val: int,
        step: int,
        *,
        enabled_default: bool = True,
    ) -> None:
        """Initialize the preference-backed number entity."""
        self.coordinator = coordinator
        self._pref_key = pref_key
        self._min_val = min_val
        self._max_val = max_val
        self._step = step
        self._attr_translation_key = pref_key
        self._attr_unique_id = f"{coordinator.subentry_id}_{pref_key}"
        self._attr_native_min_value = float(min_val)
        self._attr_native_max_value = float(max_val)
        self._attr_native_step = float(step)
        self._attr_entity_registry_enabled_default = enabled_default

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
        """Accept in-place entity_id renames without tearing down subscriptions."""
        super().async_entity_id_changed(old_entity_id)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write updated preference state to Home Assistant."""
        self.async_write_ha_state()

    @property
    def native_value(self) -> float:
        """Return the configured preference percentage."""
        return float(self.coordinator.get_device_pref(self._pref_key))

    async def async_set_native_value(self, value: float) -> None:
        """Persist the stepped preference value in the Device subentry."""
        stepped = max(
            self._min_val,
            min(self._max_val, int(round(value / self._step) * self._step)),
        )
        await self.coordinator.async_update_device_prefs({self._pref_key: stepped})


class LatterAlertVolumeNumber(_BaseLatterPrefNumber):
    """Exposes `number.<device_slug>_alert_volume` backed by the Device subentry."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Alert Volume number control."""
        super().__init__(
            coordinator,
            "alert_volume",
            _MIN_ALERT_VOL,
            _MAX_ALERT_VOL,
            _STEP_ALERT_VOL,
            enabled_default=True,
        )


class LatterBedtimeBrightnessNumber(_BaseLatterPrefNumber):
    """Exposes `number.<device_slug>_bedtime_brightness` (disabled by default)."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Bedtime Brightness number control."""
        super().__init__(
            coordinator,
            "bedtime_brightness",
            _MIN_BEDTIME_BRI,
            _MAX_BEDTIME_BRI,
            _STEP_BEDTIME_BRI,
            enabled_default=False,
        )
