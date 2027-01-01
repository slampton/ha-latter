"""Sleep-safe Tier 2 Select entities (`select.<device_slug>_*`) for Latter Devices."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_DEVICE_GROUP,
    CONF_GLASS_STYLE,
    DEFAULT_DEVICE_GROUP,
    DOMAIN,
)
from .coordinator import LatterCoordinator
from .entity import LatterEntity, register_subentry_platform_entities
from .groups.device_groups import (
    async_apply_group_baseline_to_coordinators,
    get_device_groups,
)
from .protocol_specs import (
    DEVICE_PREF_SPEC_MAP,
    START_SCREEN_OPTIONS,
)
from .system_hub import LatterSystemHub

PARALLEL_UPDATES = 0

_DISPLAY_TIER_A_SELECTS: tuple[str, ...] = (
    "wake_word_mode",
    CONF_GLASS_STYLE,
    "screensaver_mode",
    "screensaver_style",
    "auto_brightness_mode",
    "accent_color",
)
_DISPLAY_TIER_B_SELECTS: tuple[str, ...] = (
    "bedtime_display",
    "music_auto_open",
    "screensaver_clock_face",
    "screensaver_camera_layout",
    "clock_face",
)


def _build_device_selects(coordinator: LatterCoordinator) -> list[SelectEntity]:
    if coordinator.is_ble_tag:
        return []
    dev_entities: list[SelectEntity] = [
        LatterDeviceGroupSelect(coordinator),
        *(
            LatterPrefSelect(coordinator, key, enabled_default=True)
            for key in _DISPLAY_TIER_A_SELECTS
        ),
        LatterStartScreenSelect(coordinator),
        *(
            LatterPrefSelect(coordinator, key, enabled_default=False)
            for key in _DISPLAY_TIER_B_SELECTS
        ),
        LatterPrefSelect(coordinator, "tap_to_wake", enabled_default=False),
    ]
    if coordinator.has_imu:
        dev_entities.append(
            LatterPrefSelect(coordinator, "pickup_to_wake", enabled_default=False)
        )
    return dev_entities


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up curated sleep-safe Latter select controls for each Device subentry."""
    _ = hass
    register_subentry_platform_entities(entry, async_add_entities, _build_device_selects)


class _BaseLatterSelect(LatterEntity, SelectEntity):
    """Base sleep-safe select entity backed by the Device subentry and Protocol v1 `device_prefs`."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: LatterCoordinator,
        pref_key: str,
        options: tuple[str, ...],
        *,
        enabled_default: bool = True,
    ) -> None:
        """Initialize the select entity for `pref_key`."""
        super().__init__(coordinator, pref_key, enabled_default=enabled_default)
        self._pref_key = pref_key
        self._attr_options = list(options)

    def _build_state_snapshot(self) -> tuple[Any, ...]:
        return (self.available, self.current_option, tuple(self.options))

    @property
    def current_option(self) -> str | None:
        """Return the active subentry preference option."""
        return str(self.coordinator.get_device_pref(self._pref_key))

    async def async_select_option(self, option: str) -> None:
        """Persist the selected option in the Device subentry (pushes immediately when online)."""
        await self.coordinator.prefs.async_update_device_prefs({self._pref_key: option})


class LatterDeviceGroupSelect(LatterEntity, SelectEntity):
    """Exposes `select.<device_slug>_device_group` across built-in/custom Device Groups and Custom."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Device Group select."""
        super().__init__(coordinator, "device_group")

    def _build_state_snapshot(self) -> tuple[Any, ...]:
        return (self.available, self.current_option, tuple(self.options))

    @property
    def options(self) -> list[str]:
        """Return all configured Device Group names plus `Custom`."""
        groups = get_device_groups(self.coordinator.hass)
        return [*(str(g["name"]) for g in groups), "Custom"]

    @property
    def current_option(self) -> str | None:
        """Return the active Device Group display name or `'Custom'`."""
        gid = self.coordinator.device_group
        if not gid or gid == DEFAULT_DEVICE_GROUP:
            return "Custom"
        for grp in get_device_groups(self.coordinator.hass):
            if grp.get("id") == gid:
                return str(grp["name"])
        return "Custom"

    async def async_select_option(self, option: str) -> None:
        """Apply the chosen Device Group baseline (or switch to Custom)."""
        target = option.strip()
        if target == "Custom" or target.lower() == DEFAULT_DEVICE_GROUP:
            await self.coordinator.prefs.async_mutate_device_config(
                lambda cur: {**cur, CONF_DEVICE_GROUP: DEFAULT_DEVICE_GROUP},
                preserve_group=True,
                apply_options=True,
            )
            self.coordinator.async_update_listeners()
            self.coordinator.async_notify_listeners()
            return
        groups = get_device_groups(self.coordinator.hass)
        matched = next(
            (g for g in groups if g.get("name") == target or g.get("id") == target),
            None,
        )
        if matched is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_option",
                translation_placeholders={"option": option},
            )
        await async_apply_group_baseline_to_coordinators(
            matched, [self.coordinator]
        )


class LatterPrefSelect(_BaseLatterSelect):
    """Exposes a sleep-safe `select.<device_slug>_<pref_key>` backed by Protocol v1 `device_prefs`."""

    def __init__(
        self,
        coordinator: LatterCoordinator,
        pref_key: str,
        *,
        enabled_default: bool = True,
    ) -> None:
        """Initialize a preference-backed select entity from `DEVICE_PREF_SPEC_MAP`."""
        super().__init__(
            coordinator,
            pref_key,
            DEVICE_PREF_SPEC_MAP[pref_key].options,
            enabled_default=enabled_default,
        )


class LatterStartScreenSelect(_BaseLatterSelect):
    """Exposes `select.<device_slug>_start_screen` with dynamic Home filtering."""

    def __init__(self, coordinator: LatterCoordinator) -> None:
        """Initialize Start Screen select."""
        super().__init__(coordinator, "start_screen", START_SCREEN_OPTIONS)

    @property
    def options(self) -> list[str]:
        """Hide `'home'` when Home screen is disabled on this Device."""
        home_on = bool(self.coordinator.get_device_pref("home_screen_enabled"))
        return [o for o in START_SCREEN_OPTIONS if home_on or o != "home"]
