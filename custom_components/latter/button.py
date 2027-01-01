"""Tier 2 Action Button entities (`button.<device_slug>_*`) for Latter Devices."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.components.button.const import ButtonDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import LatterCoordinator
from .entity import LatterEntity, register_subentry_platform_entities
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0


def _build_device_buttons(coordinator: LatterCoordinator) -> list[ButtonEntity]:
    if coordinator.is_ble_tag:
        return []
    return [
        LatterFindMyDeviceButton(coordinator),
        LatterDismissAlertButton(coordinator),
    ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up curated Latter action buttons for each Device subentry."""
    _ = hass
    register_subentry_platform_entities(entry, async_add_entities, _build_device_buttons)


class _BaseLatterButton(LatterEntity, ButtonEntity):
    """Base radio-honest action button subscribed to `LatterCoordinator` updates."""

    @property
    def available(self) -> bool:
        """Return True while the bound ESPHome device has a live radio connection."""
        return self.coordinator.transport.radio_connected


class LatterFindMyDeviceButton(_BaseLatterButton):
    """Exposes `button.<device_slug>_find_my_device`."""

    _attr_device_class = ButtonDeviceClass.IDENTIFY
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Find My Device button."""
        super().__init__(coordinator, "find_my_device")

    async def async_press(self) -> None:
        """Play the Find My Device locator chime over ESPHome."""
        await self.coordinator.transport.async_send_device_command(
            "find_my", raise_if_offline=True
        )


class LatterDismissAlertButton(_BaseLatterButton):
    """Exposes `button.<device_slug>_dismiss_alert`."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Dismiss Alert button."""
        super().__init__(coordinator, "dismiss_alert")

    async def async_press(self) -> None:
        """Dismiss any active notification banner or ringing timer/alarm alert."""
        await self.coordinator.intercom.async_dismiss_alert()
