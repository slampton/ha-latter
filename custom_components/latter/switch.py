"""Curated Switch entities (`switch.<device_slug>_*`) for Latter Devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_AREA_HANDOFF,
    CONF_BLE_AUTO_SWITCH,
    CONF_SYNC_DEVICE_AREA,
)
from .coordinator import LatterCoordinator
from .entity import LatterEntity, register_subentry_platform_entities
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0


def _build_device_switches(coordinator: LatterCoordinator) -> list[SwitchEntity]:
    if coordinator.is_ble_tag:
        return []
    dev_entities: list[SwitchEntity] = [
        LatterPrefSwitch(
            coordinator,
            "bedtime_mode",
            "bedtime_active",
            enabled_default=True,
        ),
        LatterScreensaverSwitch(coordinator),
        LatterPrefSwitch(
            coordinator,
            "home_screen",
            "home_screen_enabled",
            enabled_default=True,
        ),
        LatterPrefSwitch(
            coordinator,
            "wake_screen_on_assist",
            "wake_screen_on_assist",
            enabled_default=True,
        ),
        LatterPrefSwitch(
            coordinator,
            "do_not_disturb",
            "do_not_disturb",
            enabled_default=True,
        ),
        LatterOptionSwitch(
            coordinator,
            "media_handoff",
            CONF_AREA_HANDOFF,
            "area_handoff_enabled",
            enabled_default=True,
        ),
    ]
    if coordinator.has_ble_beacon and coordinator.is_roaming_device:
        dev_entities.append(
            LatterOptionSwitch(
                coordinator,
                "ble_auto_switch",
                CONF_BLE_AUTO_SWITCH,
                "ble_auto_switch_enabled",
                enabled_default=False,
            )
        )
    if coordinator.is_roaming_device:
        dev_entities.append(
            LatterOptionSwitch(
                coordinator,
                "voice_follows_me",
                CONF_SYNC_DEVICE_AREA,
                "sync_device_area_enabled",
                enabled_default=False,
            )
        )
    return dev_entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up curated Latter switch controls for each Device subentry."""
    _ = hass
    register_subentry_platform_entities(entry, async_add_entities, _build_device_switches)


class _BaseLatterSwitch(LatterEntity, SwitchEntity):
    """Base switch subscribed to `LatterCoordinator` updates."""

    _attr_entity_category = EntityCategory.CONFIG


class LatterScreensaverSwitch(_BaseLatterSwitch):
    """Exposes live `switch.<device_slug>_screensaver` reflecting ambient screensaver state."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Screensaver switch control."""
        super().__init__(coordinator, "screensaver", enabled_default=True)

    @property
    def available(self) -> bool:
        """Return True while the bound ESPHome device has a live radio connection."""
        return self.coordinator.transport.radio_connected

    @property
    def is_on(self) -> bool:
        """Return True while the ambient screensaver is actively displayed."""
        return self.coordinator.prefs.screensaver_active

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Activate the ambient screensaver immediately."""
        _ = kwargs
        await self.coordinator.prefs.async_set_screensaver(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Exit the ambient screensaver and wake the screen."""
        _ = kwargs
        await self.coordinator.prefs.async_set_screensaver(False)


class LatterPrefSwitch(_BaseLatterSwitch):
    """Sleep-safe switch backed directly by a Protocol v1 `device_prefs` boolean key."""

    def __init__(
        self,
        coordinator: LatterCoordinator,
        suffix: str,
        pref_key: str,
        *,
        enabled_default: bool = True,
    ) -> None:
        """Initialize a preference-backed switch entity."""
        super().__init__(coordinator, suffix, enabled_default=enabled_default)
        self._pref_key = pref_key

    @property
    def available(self) -> bool:
        """Remain available across deep sleep so preference changes queue cleanly."""
        return True

    @property
    def is_on(self) -> bool:
        """Return the active boolean preference state."""
        return bool(self.coordinator.get_device_pref(self._pref_key))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the preference on the Device subentry."""
        _ = kwargs
        await self.coordinator.prefs.async_update_device_prefs({self._pref_key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the preference on the Device subentry."""
        _ = kwargs
        await self.coordinator.prefs.async_update_device_prefs({self._pref_key: False})


class LatterOptionSwitch(_BaseLatterSwitch):
    """Sleep-safe switch backed by a Device subentry boolean option (`area_handoff`, `ble_auto_switch`, `sync_device_area`)."""

    def __init__(
        self,
        coordinator: LatterCoordinator,
        suffix: str,
        option_key: str,
        coord_attr: str,
        *,
        enabled_default: bool = True,
    ) -> None:
        """Initialize an option-backed switch entity."""
        super().__init__(coordinator, suffix, enabled_default=enabled_default)
        self._option_key = option_key
        self._coord_attr = coord_attr

    @property
    def available(self) -> bool:
        """Remain available across deep sleep so Device option changes persist cleanly."""
        return True

    @property
    def is_on(self) -> bool:
        """Return the current coordinator option flag."""
        return bool(getattr(self.coordinator.presence, self._coord_attr))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the Device option via the canonical Device settings path."""
        _ = kwargs
        await self.coordinator.prefs.async_update_device_prefs({self._option_key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the Device option via the canonical Device settings path."""
        _ = kwargs
        await self.coordinator.prefs.async_update_device_prefs({self._option_key: False})
