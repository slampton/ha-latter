"""Sleep-safe Tier 2 Number entities (`number.<device_slug>_*`) for Latter Devices."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import LatterCoordinator
from .entity import LatterEntity, register_subentry_platform_entities
from .protocol_specs import DEVICE_PREF_SPEC_MAP
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0


def _build_device_numbers(coordinator: LatterCoordinator) -> list[NumberEntity]:
    if coordinator.is_ble_tag:
        return []
    return [
        LatterAlertVolumeNumber(coordinator),
        LatterBedtimeBrightnessNumber(coordinator),
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up curated sleep-safe Latter number controls for each Device subentry."""
    _ = hass
    register_subentry_platform_entities(entry, async_add_entities, _build_device_numbers)


class _BaseLatterPrefNumber(LatterEntity, NumberEntity):
    """Base sleep-safe percentage number entity backed by Protocol v1 `device_prefs`."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: LatterCoordinator,
        pref_key: str,
        *,
        enabled_default: bool = True,
    ) -> None:
        """Initialize the preference-backed number entity."""
        spec = DEVICE_PREF_SPEC_MAP[pref_key]
        if spec.min_val is None or spec.max_val is None or spec.step is None:
            raise ValueError(f"Number pref {pref_key!r} is missing numeric bounds")
        super().__init__(coordinator, pref_key, enabled_default=enabled_default)
        self._pref_key = pref_key
        self._min_val = spec.min_val
        self._max_val = spec.max_val
        self._step = spec.step
        self._attr_native_min_value = float(self._min_val)
        self._attr_native_max_value = float(self._max_val)
        self._attr_native_step = float(self._step)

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
        await self.coordinator.prefs.async_update_device_prefs({self._pref_key: stepped})


class LatterAlertVolumeNumber(_BaseLatterPrefNumber):
    """Exposes `number.<device_slug>_alert_volume` backed by the Device subentry."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Alert Volume number control."""
        super().__init__(coordinator, "alert_volume", enabled_default=True)


class LatterBedtimeBrightnessNumber(_BaseLatterPrefNumber):
    """Exposes `number.<device_slug>_bedtime_brightness` (disabled by default)."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Bedtime Brightness number control."""
        super().__init__(coordinator, "bedtime_brightness", enabled_default=False)
