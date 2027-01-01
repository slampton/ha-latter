"""On-device Screen Light entity (`light.<device_slug>_screen`) for Latter Displays."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import LightEntity
from homeassistant.components.light.const import ATTR_BRIGHTNESS, ColorMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import LatterCoordinator
from .entity import LatterEntity, register_subentry_platform_entities
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0
_MAX_HA_BRIGHTNESS = 255
_MAX_BRIGHTNESS_PCT = 100


def _build_device_lights(coordinator: LatterCoordinator) -> list[LightEntity]:
    if coordinator.is_ble_tag:
        return []
    return [LatterScreenLight(coordinator)]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up `light.<device_slug>_screen` for each display Device subentry."""
    _ = hass
    register_subentry_platform_entities(entry, async_add_entities, _build_device_lights)


class LatterScreenLight(LatterEntity, LightEntity):
    """Exposes `light.<device_slug>_screen` with `1..100%` brightness and radio-honest availability."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize the Screen light entity."""
        super().__init__(coordinator, "screen")
        self._attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def _build_state_snapshot(self) -> tuple[Any, ...]:
        return (self.available, self.is_on, self.brightness)

    @property
    def available(self) -> bool:
        """Return True while the bound ESPHome device has a live radio connection."""
        return self.coordinator.transport.radio_connected

    @property
    def is_on(self) -> bool:
        """Return True while the screen is actively awake (`display_power_state == 0`)."""
        return self.coordinator.prefs.display_power_state == 0

    @property
    def brightness(self) -> int:
        """Return screen brightness scaled to Home Assistant's `0..255` range."""
        return max(
            1,
            min(
                _MAX_HA_BRIGHTNESS,
                round(
                    self.coordinator.prefs.display_brightness_pct
                    * _MAX_HA_BRIGHTNESS
                    / _MAX_BRIGHTNESS_PCT
                ),
            ),
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Wake the screen and optionally update display brightness."""
        pct: int | None = None
        if ATTR_BRIGHTNESS in kwargs and kwargs[ATTR_BRIGHTNESS] is not None:
            pct = max(
                1,
                min(
                    _MAX_BRIGHTNESS_PCT,
                    round(
                        int(kwargs[ATTR_BRIGHTNESS])
                        * _MAX_BRIGHTNESS_PCT
                        / _MAX_HA_BRIGHTNESS
                    ),
                ),
            )
        await self.coordinator.prefs.async_set_screen_light(
            turn_on=True, brightness_pct=pct
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the display backlight."""
        _ = kwargs
        await self.coordinator.prefs.async_set_screen_light(turn_on=False)
