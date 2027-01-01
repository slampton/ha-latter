"""Shared entity base classes, subentry registration, and Area presence lifecycle helpers."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PRESENCE_UNRECORDED_ATTRS
from .coordinator import LatterCoordinator
from .hub_registry import get_system_device_info
from .presence.area_fusion import get_sensor_presence_area_ids
from .presence.ble_fabric import get_ble_fabric
from .presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
)
from .system_hub import LatterSystemHub


def freeze_snapshot_value(value: Any) -> Any:
    """Convert nested mutable containers into hashable tuples for fast equality checks."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, Mapping):
        return tuple((str(k), freeze_snapshot_value(value[k])) for k in sorted(value))
    if isinstance(value, (list, tuple)):
        return tuple(freeze_snapshot_value(v) for v in value)
    if isinstance(value, (set, frozenset)):
        return tuple(sorted((freeze_snapshot_value(v) for v in value), key=repr))
    return value


class LatterEntity(Entity):
    """Shared base entity for coordinator-backed Latter Device and BLE tag entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: LatterCoordinator,
        suffix: str,
        *,
        translation_key: str | None = None,
        enabled_default: bool | None = None,
    ) -> None:
        """Initialize coordinator binding, unique_id, translation_key, and state snapshot cache."""
        super().__init__()
        self.coordinator = coordinator
        self._attr_unique_id = f"{coordinator.subentry_id}_{suffix}"
        if translation_key is not None:
            self._attr_translation_key = translation_key
        elif getattr(self, "_attr_translation_key", None) is None:
            self._attr_translation_key = suffix
        if enabled_default is not None:
            self._attr_entity_registry_enabled_default = enabled_default
        self._added_to_hass: bool = False
        self._last_written_snapshot: tuple[Any, ...] | None = None

    @property
    def device_info(self) -> DeviceInfo:
        """Return canonical Latter `DeviceInfo`."""
        return self.coordinator.get_device_info()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt into Home Assistant in-place entity_id rename without platform re-add."""
        _ = old_entity_id

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates and invoke subclass registration hook."""
        await super().async_added_to_hass()
        self._added_to_hass = True
        if self.platform is not None:
            self._last_written_snapshot = self._build_state_snapshot()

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
        """Subclass hook invoked after coordinator subscription without overriding `async_added_to_hass`."""

    def _build_state_snapshot(self) -> tuple[Any, ...] | None:
        """Return a semantic snapshot of availability, primary value, and recorded attributes."""
        if hasattr(self, "native_value"):
            primary: Any = self.native_value
        elif hasattr(self, "is_on"):
            primary = self.is_on
        else:
            primary = None
        raw_extra = self.extra_state_attributes
        unrecorded = getattr(self, "_unrecorded_attributes", None)
        if isinstance(raw_extra, Mapping) and raw_extra:
            attrs: tuple[tuple[str, Any], ...] | None = tuple(
                (str(k), freeze_snapshot_value(raw_extra[k]))
                for k in sorted(raw_extra)
                if not unrecorded or k not in unrecorded
            )
        else:
            attrs = None
        return (self.available, freeze_snapshot_value(primary), attrs)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write updated state to Home Assistant only when state or recorded attributes changed."""
        snap = self._build_state_snapshot()
        if snap is not None and snap == self._last_written_snapshot:
            return
        self._last_written_snapshot = snap
        self.async_write_ha_state()


def register_subentry_platform_entities(
    entry: ConfigEntry[LatterSystemHub],
    async_add_entities: AddConfigEntryEntitiesCallback,
    builder: Callable[[LatterCoordinator], Sequence[Entity]],
) -> None:
    """Create per-subentry entities for loaded coordinators and subscribe for incremental attach."""
    sys_obj = entry.runtime_data

    @callback
    def _add_for_coordinator(coordinator: LatterCoordinator) -> None:
        entities = list(builder(coordinator))
        if not entities:
            return
        sys_obj.subentry_entities.setdefault(coordinator.subentry_id, []).extend(
            entities
        )
        async_add_entities(entities, config_subentry_id=coordinator.subentry_id)

    for coordinator in list(sys_obj.coordinators.values()):
        _add_for_coordinator(coordinator)

    sys_obj.subentry_entity_adders.append(_add_for_coordinator)

    @callback
    def _unsub_adder() -> None:
        if _add_for_coordinator in sys_obj.subentry_entity_adders:
            sys_obj.subentry_entity_adders.remove(_add_for_coordinator)

    entry.async_on_unload(_unsub_adder)


class LatterAreaPresenceEntity(Entity):
    """Shared base entity for System-scoped per-Area fused BLE + physical sensor presence entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _unrecorded_attributes = PRESENCE_UNRECORDED_ATTRS

    def __init__(
        self,
        hass: HomeAssistant,
        area_id: str,
        area_name: str,
        *,
        unique_id_prefix: str,
    ) -> None:
        """Initialize the per-Area presence entity attached to the Latter System service device."""
        super().__init__()
        self.hass = hass
        self._area_id = area_id
        self._area_name = area_name
        self._attr_unique_id = f"{unique_id_prefix}_{area_id}"
        self._attr_suggested_area = area_name
        self._attr_translation_placeholders = {"area_name": area_name}
        self._cached_occ: dict[str, Any] | None = None
        self._added_to_hass: bool = False
        self._last_semantic_snapshot: tuple[Any, ...] | None = None

    def _build_semantic_snapshot(self, occ: dict[str, Any]) -> tuple[Any, ...]:
        """Return a hashable snapshot of recorded semantic Area occupancy fields."""
        raise NotImplementedError

    def _expected_ha_state(self, occ: dict[str, Any]) -> str:
        """Return the expected HA state string for `occ`."""
        raise NotImplementedError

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
        """Attach Area presence entities to the System-level Latter service device."""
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
        """Push updated Area presence state to Home Assistant when semantic fields change."""
        occ = get_ble_fabric(self.hass).get_area_occupancy(self._area_id)
        self._cached_occ = occ
        snap = self._build_semantic_snapshot(occ)
        cur_st = self.hass.states.get(self.entity_id) if self.entity_id else None
        if (
            snap == self._last_semantic_snapshot
            and cur_st is not None
            and cur_st.state == self._expected_ha_state(occ)
        ):
            return
        self._last_semantic_snapshot = snap
        self.async_write_ha_state()


@dataclass
class LatterAreaEntityManager[AreaEntT: LatterAreaPresenceEntity]:
    """Manages dynamic creation, rename, and removal of System-scoped per-Area presence entities."""

    hass: HomeAssistant
    entry: ConfigEntry[LatterSystemHub] | None
    created_areas: set[str]
    async_add_entities: AddConfigEntryEntitiesCallback | None
    entity_factory: Callable[[HomeAssistant, str, str], AreaEntT]
    remove_task_prefix: str
    on_area_registry_updated: Callable[[Event[Any]], None] | None = None
    active_areas_resolver: Callable[[HomeAssistant], set[str]] | None = None
    entry_area_ids: set[str] = field(default_factory=set)
    area_entities_by_id: dict[str, AreaEntT] = field(default_factory=dict)

    @callback
    def cleanup(self) -> None:
        """Release per-entry Area tracking sets on config entry unload."""
        self.created_areas.difference_update(self.entry_area_ids)
        self.entry_area_ids.clear()
        self.area_entities_by_id.clear()

    def _active_presence_area_ids(self) -> set[str]:
        if self.active_areas_resolver is not None:
            return self.active_areas_resolver(self.hass)
        return (
            get_ble_proxy_area_ids(self.hass)
            | get_ble_signature_area_ids(self.hass)
            | get_sensor_presence_area_ids(self.hass)
        )

    @callback
    def create_initial_entities(self) -> list[AreaEntT]:
        """Build and track initial per-Area presence entities."""
        area_reg = ar.async_get(self.hass)
        active_areas = self._active_presence_area_ids()
        candidate_areas = active_areas or {a.id for a in area_reg.async_list_areas()}

        initial_entities: list[AreaEntT] = []
        for area_id in sorted(candidate_areas):
            ent = self._create_for_area(area_reg, area_id)
            if ent is not None:
                initial_entities.append(ent)
        return initial_entities

    @callback
    def setup(self) -> None:
        """Create initial Area entities and subscribe to Area registry and BLE fabric discovery."""
        initial_entities: list[Entity] = list(self.create_initial_entities())

        if self.entry is not None:
            self.entry.async_on_unload(self.cleanup)
            self.entry.async_on_unload(
                self.hass.bus.async_listen(
                    ar.EVENT_AREA_REGISTRY_UPDATED, self._handle_area_registry_event
                )
            )
            self.entry.async_on_unload(
                get_ble_fabric(self.hass).register_area_discovery_listener(
                    self._handle_ble_areas_changed
                )
            )

        if initial_entities and self.async_add_entities is not None:
            self.async_add_entities(initial_entities)

    @callback
    def _create_for_area(
        self, area_reg: ar.AreaRegistry, area_id: str
    ) -> AreaEntT | None:
        if area_id in self.created_areas:
            return None
        area_entry = area_reg.async_get_area(area_id)
        if area_entry is None:
            return None
        self.created_areas.add(area_id)
        self.entry_area_ids.add(area_id)
        ent = self.entity_factory(self.hass, area_entry.id, area_entry.name)
        self.area_entities_by_id[area_id] = ent
        return ent

    @callback
    def _handle_ble_areas_changed(self, ble_area_ids: set[str]) -> None:
        added: list[Entity] = []
        area_reg = ar.async_get(self.hass)
        for area_id in sorted(ble_area_ids):
            ent = self._create_for_area(area_reg, area_id)
            if ent is not None:
                added.append(ent)
        if added and self.async_add_entities is not None:
            self.async_add_entities(added)

    @callback
    def _handle_area_registry_event(self, event: Event[Any]) -> None:
        area_id = str(event.data.get("area_id") or "").strip()
        action = event.data.get("action")
        if area_id:
            if action == "create":
                active_areas = self._active_presence_area_ids()
                if not active_areas or area_id in active_areas:
                    ent = self._create_for_area(ar.async_get(self.hass), area_id)
                    if ent is not None and self.async_add_entities is not None:
                        self.async_add_entities([ent])
            elif action == "update":
                existing_ent = self.area_entities_by_id.get(area_id)
                area_entry = ar.async_get(self.hass).async_get_area(area_id)
                if existing_ent is not None and area_entry is not None:
                    existing_ent.update_area_metadata(area_entry.name)
            elif action == "remove":
                self.created_areas.discard(area_id)
                self.entry_area_ids.discard(area_id)
                removed_ent = self.area_entities_by_id.pop(area_id, None)
                if removed_ent is not None:
                    reg = er.async_get(self.hass)
                    if removed_ent.entity_id and reg.async_get(removed_ent.entity_id) is not None:
                        reg.async_remove(removed_ent.entity_id)
                    if removed_ent.hass is not None and self.entry is not None:
                        self.entry.async_create_background_task(
                            self.hass,
                            removed_ent.async_remove(),
                            f"{self.remove_task_prefix}_{area_id}",
                        )
        if self.on_area_registry_updated is not None:
            self.on_area_registry_updated(event)
