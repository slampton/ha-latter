"""Reactive O(1) `AreaStateIndex`, domain runtime data, and coordinator/config locks."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
import ipaddress
import logging
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .const import (
    CONF_SYSTEM_CONFIG_REV,
    DOMAIN,
    INTEGRATION_VERSION,
)

if TYPE_CHECKING:
    from .system_hub import LatterSystemHub

_LOGGER = logging.getLogger(__name__)
_OWN_AREA_WRITE_TTL_S: Final = 30.0

# ---------------------------------------------------------------------------
# Reactive O(1) Per-Area & Per-Domain Entity State Index
# ---------------------------------------------------------------------------

INDEXED_DOMAINS: Final[frozenset[str]] = frozenset(
    {
        "alarm_control_panel",
        "automation",
        "binary_sensor",
        "button",
        "calendar",
        "camera",
        "climate",
        "cover",
        "device_tracker",
        "event",
        "fan",
        "humidifier",
        "input_boolean",
        "input_button",
        "input_number",
        "input_select",
        "lawn_mower",
        "light",
        "lock",
        "media_player",
        "number",
        "person",
        "remote",
        "scene",
        "script",
        "select",
        "sensor",
        "siren",
        "sun",
        "switch",
        "tts",
        "update",
        "vacuum",
        "valve",
        "water_heater",
        "weather",
        "zone",
    }
)

_IGNORED_MEDIA_TICK_ATTRS: Final[frozenset[str]] = frozenset(
    {"media_position", "media_position_updated_at"}
)
_EMPTY_MAPPING: Final[Mapping[str, Any]] = {}
_RELEVANT_ENTITY_REG_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "area_id",
        "device_id",
        "disabled_by",
        "entity_id",
        "name",
        "name_by_user",
        "hidden_by",
        "device_class",
        "original_device_class",
    }
)
_RELEVANT_DEVICE_REG_FIELDS: Final[frozenset[str]] = frozenset(
    {"area_id", "disabled_by", "name", "name_by_user"}
)


def is_media_position_only_tick(
    old_state: State | None, new_state: State | None
) -> bool:
    """Return True when a `media_player` update only advances `media_position` / timestamp."""
    if old_state is None or new_state is None:
        return False
    if old_state.domain != "media_player" or new_state.domain != "media_player":
        return False
    if old_state.state != new_state.state:
        return False
    old_attrs = (
        old_state.attributes
        if isinstance(old_state.attributes, Mapping)
        else _EMPTY_MAPPING
    )
    new_attrs = (
        new_state.attributes
        if isinstance(new_state.attributes, Mapping)
        else _EMPTY_MAPPING
    )
    for key, old_val in old_attrs.items():
        if key in _IGNORED_MEDIA_TICK_ATTRS:
            continue
        if key not in new_attrs or new_attrs[key] != old_val:
            return False
    return all(
        key in _IGNORED_MEDIA_TICK_ATTRS or key in old_attrs
        for key in new_attrs
    )


def is_volume_or_mute_changed(
    old_state: State | None, new_state: State | None
) -> bool:
    """Return True when a volume target's level or mute state changed between `old_state` and `new_state`."""
    if old_state is None or new_state is None:
        return False
    if new_state.domain in ("number", "input_number"):
        return old_state.state != new_state.state
    if new_state.domain != "media_player":
        return False
    old_attrs = (
        old_state.attributes
        if isinstance(old_state.attributes, Mapping)
        else _EMPTY_MAPPING
    )
    new_attrs = (
        new_state.attributes
        if isinstance(new_state.attributes, Mapping)
        else _EMPTY_MAPPING
    )
    return (
        old_attrs.get("volume_level") != new_attrs.get("volume_level")
        or old_attrs.get("is_volume_muted") != new_attrs.get("is_volume_muted")
    )


def resolve_entity_display_name(
    hass: HomeAssistant | None,
    entity_id: str,
    state: State | Any | None = None,
    reg_entry: er.RegistryEntry | None = None,
    *,
    fallback: str | None = None,
) -> str:
    """Resolve a human-readable display name for an entity using HA 2026.12 state + registry conventions.

    Checks explicit `friendly_name` / non-entity-id `state.name` first, then falls back to
    `EntityRegistry` (`name` / `original_name`) before falling back to `fallback` or `entity_id`.
    """
    st_obj = state if state is not None else (hass.states.get(entity_id) if hass is not None else None)
    if st_obj is not None:
        attrs = getattr(st_obj, "attributes", None)
        if isinstance(attrs, Mapping):
            raw_fn = attrs.get("friendly_name")
            if isinstance(raw_fn, str) and raw_fn.strip():
                return raw_fn.strip()
        raw_name = getattr(st_obj, "name", None)
        if isinstance(raw_name, str) and raw_name.strip() and raw_name.strip() != entity_id:
            return raw_name.strip()
    entry = reg_entry
    if entry is None and hass is not None:
        try:
            entry = er.async_get(hass).async_get(entity_id)
        except (KeyError, AttributeError, TypeError):
            entry = None
    if entry is not None:
        reg_lbl = str(entry.name or entry.original_name or "").strip()
        if reg_lbl:
            return reg_lbl
    return fallback if fallback is not None else entity_id


def is_irrelevant_registry_update(event_type: str, data: object) -> bool:
    if not isinstance(data, Mapping) or data.get("action") != "update":
        return False
    changes = data.get("changes")
    if not isinstance(changes, Mapping):
        return False
    if event_type == er.EVENT_ENTITY_REGISTRY_UPDATED:
        return _RELEVANT_ENTITY_REG_FIELDS.isdisjoint(changes)
    if event_type == dr.EVENT_DEVICE_REGISTRY_UPDATED:
        return _RELEVANT_DEVICE_REG_FIELDS.isdisjoint(changes)
    return False


class AreaStateIndex:
    """Maintains O(1) per-Area and per-domain entity sets without full StateMachine scans."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the reactive Area state index."""
        self.hass = hass
        self._started = False
        self._dirty_registry = True
        self._registry_rev: int = 0
        self._entity_area: dict[str, str] = {}
        self._area_entities: dict[str, set[str]] = {}
        self._area_domain_entities: dict[tuple[str, str], set[str]] = {}
        self._domain_entities: dict[str, set[str]] = {}
        self._area_listeners: dict[str, list[Callable[[str], None]]] = {}
        self._unsubs: list[Callable[[], None]] = []
        self._pending_rebuild_handle: asyncio.Handle | None = None
        self._pending_prev_area_entities: dict[str, set[str]] | None = None
        self._pending_registry_events: list[tuple[str, object]] = []

    @property
    def started(self) -> bool:
        """Return True when bus listeners are active."""
        return self._started

    @property
    def registry_rev(self) -> int:
        """Return monotonic registry revision counter incremented on registry mutations."""
        return self._registry_rev

    @callback
    def start(self) -> None:
        """Subscribe once to registry and `state_changed` events and build initial index."""
        if self._started:
            if self._dirty_registry:
                self.rebuild()
            return
        self._started = True
        self.rebuild()
        self._unsubs = [
            self.hass.bus.async_listen(
                ar.EVENT_AREA_REGISTRY_UPDATED, self._on_registry_updated
            ),
            self.hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_registry_updated
            ),
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_registry_updated
            ),
            self.hass.bus.async_listen(EVENT_STATE_CHANGED, self._on_state_changed),
        ]

    async def async_start(self) -> None:
        """Async wrapper around `start()` for setup entrypoints."""
        self.start()

    @callback
    def stop(self) -> None:
        """Unsubscribe all bus listeners and clear dynamic listeners."""
        if self._pending_rebuild_handle is not None:
            self._pending_rebuild_handle.cancel()
            self._pending_rebuild_handle = None
        self._pending_prev_area_entities = None
        self._pending_registry_events.clear()
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._area_listeners.clear()
        self._started = False
        self._dirty_registry = True

    def _resolve_entry_area(
        self, entry: er.RegistryEntry, dev_reg: dr.DeviceRegistry
    ) -> str:
        if entry.area_id:
            return str(entry.area_id)
        if entry.device_id:
            dev = dev_reg.async_get(entry.device_id)
            if dev and dev.area_id:
                return str(dev.area_id)
        return ""

    @callback
    def rebuild(self) -> None:
        """Rebuild Area <-> Entity and Domain -> Entity maps from registries + state IDs."""
        ent_reg = er.async_get(self.hass)
        dev_reg = dr.async_get(self.hass)

        entity_area: dict[str, str] = {}
        area_entities: dict[str, set[str]] = {}
        area_domain_entities: dict[tuple[str, str], set[str]] = {}
        domain_entities: dict[str, set[str]] = {}

        for entry in ent_reg.entities.values():
            eid = entry.entity_id
            domain = entry.domain or eid.split(".", 1)[0]
            if domain in INDEXED_DOMAINS:
                domain_entities.setdefault(domain, set()).add(eid)
            if entry.disabled_by:
                continue
            area_id = self._resolve_entry_area(entry, dev_reg)
            if area_id:
                entity_area[eid] = area_id
                area_entities.setdefault(area_id, set()).add(eid)
                area_domain_entities.setdefault((area_id, domain), set()).add(eid)

        for eid in self.hass.states.async_entity_ids():
            domain = eid.split(".", 1)[0]
            if domain in INDEXED_DOMAINS:
                domain_entities.setdefault(domain, set()).add(eid)

        self._entity_area = entity_area
        self._area_entities = area_entities
        self._area_domain_entities = area_domain_entities
        self._domain_entities = domain_entities
        self._dirty_registry = False
        self._registry_rev += 1
        domain_data = peek_domain_data(self.hass)
        if domain_data is not None:
            domain_data.bound_esphome_ids_cache = None
            domain_data.ble_scanner_cache.clear()

    def _ensure_ready(self) -> None:
        if self._dirty_registry:
            self.rebuild()

    def _affected_areas_for_metadata_event(
        self,
        event_type: str,
        data: object,
        prev_entity_area: Mapping[str, str],
    ) -> set[str]:
        if not isinstance(data, Mapping):
            return set()
        if event_type == ar.EVENT_AREA_REGISTRY_UPDATED:
            changed_area = str(data.get("area_id") or "")
            if changed_area:
                return {changed_area}
            return (
                set(self._area_entities.keys())
                | set(self._area_listeners.keys())
            )
        if event_type == er.EVENT_ENTITY_REGISTRY_UPDATED:
            eid = str(data.get("entity_id") or "").strip()
            old_eid = str(data.get("old_entity_id") or "").strip()
            out: set[str] = set()
            for cand in (eid, old_eid):
                if not cand:
                    continue
                if prev_aid := prev_entity_area.get(cand):
                    out.add(prev_aid)
                if cur_aid := self._entity_area.get(cand):
                    out.add(cur_aid)
            return out
        if event_type == dr.EVENT_DEVICE_REGISTRY_UPDATED:
            dev_id = str(data.get("device_id") or "").strip()
            if not dev_id:
                return set()
            dev = dr.async_get(self.hass).async_get(dev_id)
            if dev is not None and dev.area_id:
                return {str(dev.area_id)}
        return set()

    @callback
    def _flush_registry_rebuild(self) -> None:
        """Execute a single coalesced rebuild and notify Areas whose membership or metadata changed."""
        self._pending_rebuild_handle = None
        pending_events = list(self._pending_registry_events)
        self._pending_registry_events.clear()
        prev_area_entities = (
            self._pending_prev_area_entities
            if self._pending_prev_area_entities is not None
            else {k: set(v) for k, v in self._area_entities.items()}
        )
        self._pending_prev_area_entities = None
        prev_entity_area = dict(self._entity_area)
        if not pending_events:
            return
        if self._dirty_registry:
            self.rebuild()
        all_areas = set(prev_area_entities.keys()) | set(self._area_entities.keys())
        affected: set[str] = {
            aid
            for aid in all_areas
            if prev_area_entities.get(aid) != self._area_entities.get(aid)
        }
        for event_type, data in pending_events:
            affected.update(
                self._affected_areas_for_metadata_event(
                    event_type, data, prev_entity_area
                )
            )
        for area_id in affected:
            for cb in list(self._area_listeners.get(area_id, ())):
                cb("")

    @callback
    def _on_registry_updated(self, event: Event[Any] | Any = None) -> None:
        """Mark index dirty, invalidate bound-device cache, prune removed entity caches, and coalesce rebuild."""
        data = getattr(event, "data", None)
        event_type = str(getattr(event, "event_type", "") or "")
        if event_type == er.EVENT_ENTITY_REGISTRY_UPDATED and isinstance(data, Mapping):
            action = str(data.get("action") or "")
            if action == "remove" and (rem_eid := str(data.get("entity_id") or "").strip()):
                prune_removed_entity_runtime_state(self.hass, rem_eid)
            if old_eid := str(data.get("old_entity_id") or "").strip():
                prune_removed_entity_runtime_state(self.hass, old_eid)
        if is_irrelevant_registry_update(event_type, data):
            return
        self._registry_rev += 1
        domain_data = peek_domain_data(self.hass)
        if domain_data is not None:
            domain_data.bound_esphome_ids_cache = None
            domain_data.ble_scanner_cache.clear()
        if self._pending_prev_area_entities is None:
            self._pending_prev_area_entities = {
                k: set(v) for k, v in self._area_entities.items()
            }
        self._pending_registry_events.append((event_type, data))
        self._dirty_registry = True
        if self._pending_rebuild_handle is None:
            loop = getattr(self.hass, "loop", None)
            if loop is not None:
                self._pending_rebuild_handle = loop.call_soon(
                    self._flush_registry_rebuild
                )
            else:
                self._flush_registry_rebuild()

    @callback
    def _on_state_changed(self, event: Event[Any] | Any) -> None:
        """Update domain entity sets and notify Area listeners (ignoring `media_position` ticks)."""
        data = getattr(event, "data", None)
        if not isinstance(data, Mapping):
            return
        entity_id = str(data.get("entity_id") or "")
        if not entity_id or "." not in entity_id:
            return
        domain = entity_id.split(".", 1)[0]
        if domain not in INDEXED_DOMAINS:
            return

        old_state: State | None = data.get("old_state")
        new_state: State | None = data.get("new_state")

        if new_state is not None:
            dom_set = self._domain_entities.get(domain)
            if dom_set is None:
                self._domain_entities[domain] = {entity_id}
            else:
                dom_set.add(entity_id)
        elif entity_id not in self._entity_area:
            ent_reg = er.async_get(self.hass)
            if ent_reg.async_get(entity_id) is None:
                dom_set = self._domain_entities.get(domain)
                if dom_set is not None:
                    dom_set.discard(entity_id)

        area_id = self._entity_area.get(entity_id)
        if not area_id:
            return
        listeners = self._area_listeners.get(area_id)
        if not listeners or is_media_position_only_tick(old_state, new_state):
            return
        for cb in list(listeners):
            cb(entity_id)

    @callback
    def register_area_listener(
        self, area_id: str, listener: Callable[[str], None]
    ) -> Callable[[], None]:
        """Subscribe to state/registry changes affecting a single Home Assistant Area."""
        self._ensure_ready()
        bucket = self._area_listeners.setdefault(area_id, [])
        if listener not in bucket:
            bucket.append(listener)

        @callback
        def _unsub() -> None:
            cur = self._area_listeners.get(area_id)
            if cur and listener in cur:
                cur.remove(listener)
                if not cur:
                    self._area_listeners.pop(area_id, None)

        unsub: Callable[[], None] = _unsub
        return unsub

    def resolve_entity_area_id(self, entity_id: str) -> str | None:
        """Return the indexed Area ID for `entity_id` (falling back to registry lookup if unindexed)."""
        self._ensure_ready()
        cached = self._entity_area.get(entity_id)
        if cached:
            return cached
        entry = er.async_get(self.hass).async_get(entity_id)
        if entry is None:
            return None
        resolved = self._resolve_entry_area(entry, dr.async_get(self.hass))
        return resolved or None

    def entities_in_area(
        self, area_id: str, domains: Iterable[str] | None = None
    ) -> list[State]:
        """Return live `State` objects for entities in `area_id` without scanning other Areas."""
        if not area_id:
            return []
        self._ensure_ready()
        if domains is None:
            eids: Iterable[str] = self._area_entities.get(area_id, ())
        else:
            combined: list[str] = []
            for dom in domains:
                combined.extend(self._area_domain_entities.get((area_id, dom), ()))
            eids = combined
        return [
            st
            for eid in eids
            if (st := self.hass.states.get(eid)) is not None
        ]

    def entity_ids_for_domain(self, domain: str) -> set[str]:
        """Return tracked `entity_ids` for a single Home Assistant domain."""
        self._ensure_ready()
        known = set(self._domain_entities.get(domain, ()))
        if not self._started:
            known.update(self.hass.states.async_entity_ids(domain))
        return known

    def states_for_domain(self, domain: str) -> list[State]:
        """Return live `State` objects for `domain` via indexed `entity_ids` (never `async_all`)."""
        return [
            st
            for eid in sorted(self.entity_ids_for_domain(domain))
            if (st := self.hass.states.get(eid)) is not None
        ]


def get_area_state_index(hass: HomeAssistant) -> AreaStateIndex:
    """Return or create the domain-level `AreaStateIndex` singleton."""
    domain_data = get_domain_data(hass)
    if domain_data.area_state_index is None:
        domain_data.area_state_index = AreaStateIndex(hass)
    return domain_data.area_state_index


@callback
def async_stop_area_state_index(hass: HomeAssistant) -> None:
    """Stop and remove the domain-level `AreaStateIndex` singleton on unload."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    idx = domain_data.area_state_index
    domain_data.area_state_index = None
    if idx is not None:
        idx.stop()


# ---------------------------------------------------------------------------
# Domain Data (`LatterDomainData`) & Global Config Locks
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class LatterDomainData:
    """Strongly typed domain-level state stored on `hass.data[DOMAIN_DATA_KEY]`."""

    global_store: Store[dict[str, Any]] | None = None
    global_config: dict[str, Any] = field(default_factory=dict)
    hmac_secret: bytes = b""
    privacy_subkey_epoch: int = 1
    system_config_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    system_hub: LatterSystemHub | None = None

    views_registered: bool = False
    va_asset_cache: dict[str, bytes] = field(default_factory=dict)
    discovery_unsubs: tuple[Callable[[], None], ...] | None = None
    unsub_delayed_scan: Callable[[], None] | None = None
    unsub_stop_cleanup: Callable[[], None] | None = None
    unsub_started_scan: Callable[[], None] | None = None
    rpc_event_unsub: Callable[[], None] | None = None
    rpc_receivers_by_esphome_id: dict[str, Any] = field(default_factory=dict)
    unbound_hello_manifests: dict[str, dict[str, Any]] = field(default_factory=dict)
    unbound_ping_last_mono: dict[str, float] = field(default_factory=dict)
    rpc_recorder_excluded: bool = False
    own_area_writes: dict[str, tuple[str, float]] = field(default_factory=dict)

    area_state_index: AreaStateIndex | None = None
    camera_hub: Any = None
    ffmpeg_bin_checked: bool = False
    cached_ffmpeg_bin: str | None = None
    sites: dict[str, Any] = field(default_factory=dict)
    inflight_calendar_windows: dict[
        tuple[tuple[str, ...], str, str, int], asyncio.Task[list[dict[str, Any]]]
    ] = field(default_factory=dict)
    ble_fabric: Any = None
    rpc_dispatcher: Any = None
    probed_lan_ip: str = ""
    lan_ipv4_interfaces: list[ipaddress.IPv4Interface] = field(default_factory=list)
    ha_operator_users: list[dict[str, str]] = field(default_factory=list)
    half_step_volume_entities: set[str] = field(default_factory=set)
    volume_target_locks: dict[str, asyncio.Lock] = field(default_factory=dict)
    volume_target_queued: dict[str, int] = field(default_factory=dict)

    studio_ws_registered_version: str = ""
    studio_static_prefixes: set[str] = field(default_factory=set)
    studio_icon_js_url: str | None = None
    registered_panel_url: str | None = None
    command_bus: Any = None
    query_bus: Any = None
    site_backends: dict[str, Any] = field(default_factory=dict)
    studio_locale_overlays: dict[str, dict[str, str]] = field(default_factory=dict)
    studio_locales_loaded: bool = False
    studio_locales_preload_scheduled: bool = False
    studio_locales_preload_tasks: set[asyncio.Task[None]] = field(default_factory=set)
    internal_logs: list[dict[str, str]] = field(default_factory=list)
    studio_subscribers: list[Callable[[], None]] = field(default_factory=list)
    studio_ble_dirty_rev: int = 0
    bound_esphome_ids_cache: set[str] | None = None
    bound_esphome_ids_cache_rev: int = -1
    device_groups_cache: tuple[int, int, Any, int, list[dict[str, Any]]] | None = None

    created_area_occupancy_ids: set[str] = field(default_factory=set)
    created_area_occupants_ids: set[str] = field(default_factory=set)
    registered_person_sensors: set[str] = field(default_factory=set)
    registered_subentry_floors: set[str] = field(default_factory=set)
    registered_person_floors: set[str] = field(default_factory=set)

    ma_queue_counts: dict[str, int] = field(default_factory=dict)
    ma_known_macs: dict[str, set[str]] = field(default_factory=dict)
    ma_known_protocols: dict[str, set[str]] = field(default_factory=dict)
    ma_reconnect_until: dict[str, float] = field(default_factory=dict)
    ma_reconnect_timer: Callable[[], None] | None = None
    ma_cache_unsubs: tuple[Callable[[], None], ...] | None = None
    ma_state_unsub: Callable[[], None] | None = None
    ma_tracked_state_entities: frozenset[str] = field(default_factory=frozenset)
    ma_counterpart_cache: dict[str, tuple[str | None, str, bool, float]] = field(
        default_factory=dict
    )
    ma_browse_cache: dict[tuple[str, ...], tuple[float, list[dict[str, Any]]]] = field(
        default_factory=dict
    )
    healing_ma_links: bool = False

    fusion_index: dict[str, list[str]] = field(default_factory=dict)
    ble_scanner_cache_active: bool = False
    ble_scanner_cache: dict[str, str] = field(default_factory=dict)

    slot_push_failures: dict[str, int] = field(default_factory=dict)
    slot_push_last_warn: dict[str, float] = field(default_factory=dict)


DOMAIN_DATA_KEY: Final[HassKey[LatterDomainData]] = HassKey(DOMAIN)


def get_domain_data(hass: HomeAssistant) -> LatterDomainData:
    """Return (or lazily create) the strongly typed `LatterDomainData` for `DOMAIN`."""
    existing = hass.data.get(DOMAIN_DATA_KEY)
    if existing is None:
        existing = LatterDomainData()
        hass.data[DOMAIN_DATA_KEY] = existing
    return existing


def peek_domain_data(hass: HomeAssistant) -> LatterDomainData | None:
    """Return `LatterDomainData` if initialized for `DOMAIN`, else `None`."""
    return hass.data.get(DOMAIN_DATA_KEY)


def prune_removed_entity_runtime_state(
    hass: HomeAssistant, entity_id: str
) -> None:
    """Prune per-entity Music Assistant runtime tracking dicts when an entity is removed or renamed."""
    clean_eid = str(entity_id or "").strip()
    if not clean_eid:
        return
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    domain_data.ma_queue_counts.pop(clean_eid, None)
    domain_data.ma_known_macs.pop(clean_eid, None)
    domain_data.ma_known_protocols.pop(clean_eid, None)
    domain_data.ma_reconnect_until.pop(clean_eid, None)


def reset_domain_runtime_caches(hass: HomeAssistant) -> None:
    """Reset all transient `LatterDomainData` caches and lock tables on full unload/HA stop."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    domain_data.own_area_writes.clear()
    domain_data.va_asset_cache.clear()
    domain_data.site_backends.clear()
    domain_data.ffmpeg_bin_checked = False
    domain_data.cached_ffmpeg_bin = None
    for site in domain_data.sites.values():
        reset_fn = getattr(site, "reset", None)
        if callable(reset_fn):
            reset_fn()
    domain_data.probed_lan_ip = ""
    domain_data.lan_ipv4_interfaces.clear()
    domain_data.ha_operator_users.clear()
    domain_data.half_step_volume_entities.clear()
    domain_data.volume_target_locks.clear()
    domain_data.volume_target_queued.clear()
    domain_data.bound_esphome_ids_cache = None
    domain_data.bound_esphome_ids_cache_rev = -1
    domain_data.device_groups_cache = None
    for task in list(domain_data.studio_locales_preload_tasks):
        if not task.done():
            task.cancel()
    domain_data.studio_locales_preload_tasks.clear()
    domain_data.studio_locale_overlays.clear()
    domain_data.studio_locales_loaded = False
    domain_data.studio_locales_preload_scheduled = False
    domain_data.ma_queue_counts.clear()
    domain_data.fusion_index.clear()
    domain_data.ble_scanner_cache_active = False
    domain_data.ble_scanner_cache.clear()
    domain_data.slot_push_failures.clear()
    domain_data.slot_push_last_warn.clear()
    domain_data.unbound_ping_last_mono.clear()
    for cal_task in list(domain_data.inflight_calendar_windows.values()):
        done_fn = getattr(cal_task, "done", None)
        cancel_fn = getattr(cal_task, "cancel", None)
        if callable(done_fn) and callable(cancel_fn) and not done_fn():
            cancel_fn()
    domain_data.inflight_calendar_windows.clear()


def _sync_persisted_runtime_globals(
    domain_data: LatterDomainData, global_cfg: dict[str, Any]
) -> None:
    global_cfg["privacy_subkey_epoch"] = max(1, int(domain_data.privacy_subkey_epoch))
    if domain_data.half_step_volume_entities:
        global_cfg["half_step_volume_entities"] = sorted(
            domain_data.half_step_volume_entities
        )
    elif "half_step_volume_entities" in global_cfg:
        global_cfg["half_step_volume_entities"] = []


async def async_persist_global_config_snapshot(
    hass: HomeAssistant, *, bump_rev: bool = False
) -> dict[str, Any]:
    """Persist the current in-memory `global_config` snapshot under `get_system_config_lock()`."""
    domain_data = get_domain_data(hass)
    global_cfg = domain_data.global_config
    _sync_persisted_runtime_globals(domain_data, global_cfg)
    if bump_rev:
        global_cfg[CONF_SYSTEM_CONFIG_REV] = get_system_config_rev(hass) + 1
    if (sys_obj := get_latter_system(hass)) is not None:
        sys_obj.config = global_cfg
    if domain_data.global_store is not None:
        await domain_data.global_store.async_save(global_cfg)
    return global_cfg


async def async_save_global_config(
    hass: HomeAssistant,
    updates: Mapping[str, Any],
    *,
    store_override: Store[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], set[str]]:
    """Persist changed System config keys to `.storage/latter.site` and return `(global_cfg, changed_keys)`."""
    domain_data = get_domain_data(hass)
    global_cfg = get_global_config(hass)
    if not updates:
        return global_cfg, set()
    changed_keys = {k for k, v in updates.items() if global_cfg.get(k) != v}
    if not changed_keys:
        return global_cfg, set()
    global_cfg.update(updates)
    _sync_persisted_runtime_globals(domain_data, global_cfg)
    cur_rev = get_system_config_rev(hass)
    global_cfg[CONF_SYSTEM_CONFIG_REV] = cur_rev + 1
    store = store_override if store_override is not None else domain_data.global_store
    if store is not None:
        await store.async_save(global_cfg)
    return global_cfg, changed_keys


def get_global_config(hass: HomeAssistant) -> dict[str, Any]:
    """Return the live mutable System-Wide configuration dict."""
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        return sys_obj.config
    return get_domain_data(hass).global_config


def peek_global_config(hass: HomeAssistant) -> dict[str, Any]:
    """Return the live System-Wide configuration dict, or `{}` if not initialized."""
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        return sys_obj.config
    domain_data = peek_domain_data(hass)
    return domain_data.global_config if domain_data is not None else {}


def get_latter_system(hass: HomeAssistant) -> LatterSystemHub | None:
    """Return the initialized `LatterSystemHub` from `entry.runtime_data` or `DOMAIN_DATA_KEY`."""
    entries_fn = getattr(getattr(hass, "config_entries", None), "async_entries", None)
    if callable(entries_fn):
        for entry in entries_fn(DOMAIN):
            runtime = getattr(entry, "runtime_data", None)
            if runtime is not None and hasattr(runtime, "coordinators"):
                return runtime  # type: ignore[no-any-return]

    domain_data = peek_domain_data(hass)
    return domain_data.system_hub if domain_data is not None else None


def _is_coordinator_instance(val: object) -> bool:
    return bool(
        hasattr(val, "device_slug")
        and hasattr(val, "subentry_id")
        and callable(getattr(val, "get_opt", None))
    )


def iter_coordinators(hass: HomeAssistant) -> list[Any]:
    """Return all active `LatterCoordinator` instances sorted deterministically by `device_slug`."""
    sys_obj = get_latter_system(hass)
    if sys_obj is None:
        return []
    coords = [
        coord
        for coord in sys_obj.coordinators.values()
        if _is_coordinator_instance(coord)
    ]
    return sorted(coords, key=lambda c: str(c.device_slug))


def get_system_config_lock(hass: HomeAssistant) -> asyncio.Lock:
    """Return the domain-level `asyncio.Lock` guarding System config read-modify-write."""
    return get_domain_data(hass).system_config_lock


def get_system_config_rev(hass: HomeAssistant) -> int:
    """Return the monotonic System config revision (`>= 1`)."""
    raw_rev = peek_global_config(hass).get(CONF_SYSTEM_CONFIG_REV)
    if isinstance(raw_rev, bool) or not isinstance(raw_rev, (int, float, str)):
        return 1
    try:
        return max(1, int(raw_rev) or 1)
    except (TypeError, ValueError):
        return 1


def get_system_device_info() -> DeviceInfo:
    """Return canonical `DeviceInfo` for the System-level Latter service device."""
    return DeviceInfo(
        identifiers={(DOMAIN, "system")},
        entry_type=dr.DeviceEntryType.SERVICE,
        name="Latter System",
        manufacturer="Latter",
        model="Latter Site & BLE Fabric Engine",
        sw_version=INTEGRATION_VERSION,
        configuration_url="homeassistant://latter",
    )


def prune_own_area_writes(
    own_writes: dict[str, tuple[str, float]],
    *,
    now_mono: float | None = None,
    max_age_s: float = _OWN_AREA_WRITE_TTL_S,
) -> None:
    """Prune stale Voice Follows Me suppression records older than `max_age_s`."""
    if not own_writes:
        return
    now = time.monotonic() if now_mono is None else now_mono
    expired = [
        dev_id
        for dev_id, (_area, write_ts) in own_writes.items()
        if (now - float(write_ts)) > max_age_s
    ]
    for dev_id in expired:
        own_writes.pop(dev_id, None)


_OWN_AREA_WRITE_SUPPRESS_S = 2.0


def is_own_area_write_event(hass: HomeAssistant, event: Event[Any]) -> bool:
    """Return True when `event` is Latter's own area-only Device Registry update within TTL."""
    data = event.data
    if not isinstance(data, Mapping) or data.get("action") != "update":
        return False
    dev_id = str(data.get("device_id") or "").strip()
    if not dev_id:
        return False
    changes = data.get("changes")
    if isinstance(changes, Mapping) and changes and not (set(changes.keys()) <= {"area_id"}):
        return False
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return False
    own_writes = domain_data.own_area_writes
    prune_own_area_writes(own_writes)
    entry = own_writes.get(dev_id)
    if entry is None:
        return False
    expected_area, write_ts = entry
    if (time.monotonic() - float(write_ts)) >= _OWN_AREA_WRITE_SUPPRESS_S:
        return False
    dev = dr.async_get(hass).async_get(dev_id)
    if dev is None:
        return False
    return str(dev.area_id or "").strip() == str(expected_area or "").strip()


@callback
def mark_studio_ble_dirty(hass: HomeAssistant) -> None:
    """Bump the BLE discovery/signature dirty revision read by Studio caches."""
    domain_data = peek_domain_data(hass)
    if domain_data is not None:
        domain_data.studio_ble_dirty_rev += 1


@callback
def register_studio_subscriber(
    hass: HomeAssistant, callback_fn: Callable[[], None]
) -> Callable[[], None]:
    """Register a Studio live push callback and return an unsubscribe callable."""
    domain_data = get_domain_data(hass)
    if callback_fn not in domain_data.studio_subscribers:
        domain_data.studio_subscribers.append(callback_fn)

    @callback
    def _unsub() -> None:
        cur = peek_domain_data(hass)
        if cur is not None and callback_fn in cur.studio_subscribers:
            cur.studio_subscribers.remove(callback_fn)

    unsub: Callable[[], None] = _unsub
    return unsub


@callback
def notify_studio_subscribers(hass: HomeAssistant) -> None:
    """Invoke all registered Studio live push subscribers safely."""
    domain_data = peek_domain_data(hass)
    if domain_data is None or not domain_data.studio_subscribers:
        return
    for cb in list(domain_data.studio_subscribers):
        try:
            cb()
        except Exception:
            _LOGGER.warning("Studio subscriber callback failed", exc_info=True)
