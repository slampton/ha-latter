"""The Latter integration: Home Assistant middleware for Latter displays."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
import logging
from pathlib import Path
import secrets
import shutil
import time
from typing import Any
import uuid

from homeassistant.config_entries import (
    SOURCE_INTEGRATION_DISCOVERY,
    ConfigEntry,
    ConfigSubentry,
)
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STARTED,
    EVENT_HOMEASSISTANT_STOP,
    EVENT_SERVICE_REGISTERED,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    config_validation as cv,
    device_registry as dr,
    discovery_flow,
    entity_registry as er,
)
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .audit_log import (
    AUDIT_STORAGE_KEY_PREFIX,
    AUDIT_STORAGE_VERSION,
    audit_storage_key_for_site,
    get_audit_store,
)
from .const import (
    CONF_AREA_CLIMATE_CONFIG,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_AREA_PINNED_ENTITIES,
    CONF_BLE_AREA_SIGNATURES,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SITE_ID,
    CONF_SYSTEM_BLE_UUID,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_SITE_ID,
    DEVICE_SUBENTRY_TYPES,
    DOMAIN,
    GLOBAL_STORAGE_KEY,
    INTEGRATION_VERSION,
    PLATFORMS,
    STORAGE_KEY_PREFIX,
    STORAGE_VERSION,
    STORED_GLOBAL_CONFIG_KEYS,
)
from .coordinator import LatterCoordinator
from .doorbell import bind_coordinator_doorbell_listener
from .http.camera_views import (
    LatterCameraGridView,
    LatterCameraSnapshotView,
    LatterCameraStreamView,
    async_shutdown_camera_feeds,
)
from .http.intercom_views import (
    LatterIntercomDoorbellTxView,
    LatterIntercomWsView,
)
from .http.proxy_views import LatterArtworkTranscoderView
from .http.wallpaper_views import LatterWallpaperProxyView, LatterWallpaperUploadView
from .hub_registry import (
    HubRuntimeHooks,
    LatterDomainData,
    LatterSystemHub,
    async_persist_global_config_snapshot,
    async_save_global_config,
    async_stop_area_state_index,
    get_area_state_index,
    get_domain_data,
    get_latter_system,
    get_system_config_lock,
    is_own_area_write_event,
    iter_coordinators,
    notify_studio_subscribers,
    peek_domain_data,
    reset_domain_runtime_caches,
)
from .hub_sync import (
    async_broadcast_global_config,
    attach_hub_sync_methods,
    build_hub_feed_hooks,
    seed_bedtime_schedule_trackers,
)
from .identity import (
    LATTER_CONTRACT_ACTION_SUFFIXES,
    cache_unbound_hello_manifest,
    device_unique_id,
    esphome_service,
    get_ignored_discovered_device_ids,
    is_esphome_device,
    is_latter_compatible_esphome_device,
    iter_devices,
    iter_unbound_latter_devices,
    peek_unbound_hello_manifest,
)
from .intercom import async_shutdown_call_hubs
from .mdi_pack import warm_mdi_catalog
from .media.browse import clear_browse_cache
from .media.linking import async_heal_coordinator_ma_links, clear_ma_counterpart_cache
from .media.ma_backend import probe_ma_capabilities
from .presence.ble_fabric import async_stop_ble_fabric, get_ble_fabric
from .protocol_specs import STUDIO_LIMITS, warm_timezone_cache
from .repairs import (
    async_audit_all_health,
    async_audit_system_health,
    async_delete_device_issues,
)
from .services.public_actions import async_setup_services, async_unload_services
from .services.rpc_dispatcher import LatterRpcDispatcher
from .services.rpc_receiver import (
    LatterRpcReceiver,
    async_stop_rpc_event_router,
    ensure_rpc_event_excluded_from_recorder,
    ensure_rpc_event_router,
)
from .services.rpc_slots import async_push_active_area_entities
from .site_runtime import (
    clear_site_http_caches,
    iter_site_runtimes,
    normalize_site_id,
)
from .studio.bus import CommandBus, QueryBus, create_studio_buses
from .studio.panel import (
    async_register_studio_icon_module,
    async_register_studio_panel,
    async_unregister_studio_panel,
)
from .wallpapers.models import PRIVATE_DIR_PARTS
from .wallpapers.store import async_refresh_wallpaper_cache

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type LatterRuntimeData = LatterSystemHub
type LatterConfigEntry = ConfigEntry[LatterRuntimeData]

PING_ACTION = "latter_ping"
_SECRET_HEX_LEN = 64
_MAX_HALF_STEP_ENTITIES = int(STUDIO_LIMITS["half_step_volume_entities_max"])
_EXTRA_STORED_GLOBAL_KEYS = frozenset(
    {"privacy_subkey_epoch", "half_step_volume_entities"}
)


@dataclass(slots=True)
class LatterAppContainer:
    """Explicit composition root wiring cross-tier factories without process-global registries."""

    hass: HomeAssistant
    hub_hooks: HubRuntimeHooks
    rpc_receiver_factory: Callable[[HomeAssistant, Any], Any]
    command_bus: CommandBus
    query_bus: QueryBus

    @classmethod
    def ensure(cls, hass: HomeAssistant) -> LatterAppContainer:
        """Build (or reuse) the explicit composition root on `LatterDomainData`."""
        domain_data = get_domain_data(hass)
        existing = domain_data.app_container
        if isinstance(existing, cls):
            return existing
        hub_hooks = build_hub_feed_hooks(rpc_dispatcher_factory=LatterRpcDispatcher)
        cmd_bus, qry_bus = create_studio_buses(hass)
        container = cls(
            hass=hass,
            hub_hooks=hub_hooks,
            rpc_receiver_factory=LatterRpcReceiver,
            command_bus=cmd_bus,
            query_bus=qry_bus,
        )
        domain_data.app_container = container
        domain_data.hub_hooks = hub_hooks
        domain_data.rpc_receiver_factory = container.rpc_receiver_factory
        domain_data.command_bus = cmd_bus
        domain_data.query_bus = qry_bus
        return container

    def create_coordinator(
        self,
        entry: LatterConfigEntry,
        subentry: ConfigSubentry,
        hmac_secret: bytes,
    ) -> LatterCoordinator:
        """Construct a `LatterCoordinator` with explicit dependency injection."""
        domain_data = get_domain_data(self.hass)
        rpc_factory = domain_data.rpc_receiver_factory
        coordinator = LatterCoordinator(
            hass=self.hass,
            entry=entry,
            hmac_secret=hmac_secret,
            subentry=subentry,
            rpc_receiver_factory=rpc_factory,
        )
        if coordinator.transport.rpc_receiver is None and not coordinator.is_ble_tag:
            LatterRpcReceiver(self.hass, coordinator)
        coordinator.presence.on_area_changed_push_slots = (
            lambda c: async_push_active_area_entities(self.hass, c)
        )
        return coordinator


@callback
def async_register_http_views(hass: HomeAssistant) -> None:
    """Register all local-only signed/admin HTTP and WebSocket views once on `hass.http`."""
    domain_data = get_domain_data(hass)
    if domain_data.views_registered:
        return
    domain_data.views_registered = True
    hass.http.register_view(LatterArtworkTranscoderView(hass))
    hass.http.register_view(LatterWallpaperProxyView(hass))
    hass.http.register_view(LatterWallpaperUploadView(hass))
    hass.http.register_view(LatterCameraSnapshotView(hass))
    hass.http.register_view(LatterCameraStreamView(hass))
    hass.http.register_view(LatterCameraGridView(hass))
    hass.http.register_view(LatterIntercomWsView(hass))
    hass.http.register_view(LatterIntercomDoorbellTxView(hass))


async def async_ping_bound_devices(
    esphome_device_ids: Iterable[str | None],
    resolve_service: Callable[[str, str], str | None],
    call_service: Callable[[str], Awaitable[None]],
    on_error: Callable[[str, Exception], None] | None = None,
) -> list[str]:
    """Call `latter_ping` concurrently on every bound Device whose ESPHome action is registered."""
    services: list[str] = []
    seen: set[str] = set()
    for dev_id in esphome_device_ids:
        if not dev_id or dev_id in seen:
            continue
        seen.add(dev_id)
        service = resolve_service(dev_id, PING_ACTION)
        if service:
            services.append(service)
    if not services:
        return []

    async def _ping_one(service: str) -> str | None:
        try:
            await call_service(service)
        except Exception as err:  # noqa: BLE001
            if on_error is not None:
                on_error(service, err)
            return None
        return service

    results = await asyncio.gather(*(_ping_one(svc) for svc in services))
    return [svc for svc in results if svc is not None]


async def _async_ensure_global_store(hass: HomeAssistant) -> dict[str, Any]:
    """Load or initialize the shared Site configuration store (`.storage/latter.site`)."""
    async with get_system_config_lock(hass):
        domain_data = get_domain_data(hass)
        changed = False
        if domain_data.global_store is None:
            store: Store[dict[str, Any]] = Store(
                hass, STORAGE_VERSION, GLOBAL_STORAGE_KEY
            )
            domain_data.global_store = store
            loaded = await store.async_load()
            domain_data.global_config.clear()
            if isinstance(loaded, dict):
                pruned = {
                    k: v
                    for k, v in loaded.items()
                    if k in STORED_GLOBAL_CONFIG_KEYS or k in _EXTRA_STORED_GLOBAL_KEYS
                }
                if len(pruned) != len(loaded):
                    _LOGGER.debug(
                        "Pruned %d unrecognized key(s) from %s",
                        len(loaded) - len(pruned),
                        GLOBAL_STORAGE_KEY,
                    )
                    changed = True
                domain_data.global_config.update(pruned)

        global_cfg = domain_data.global_config
        raw_epoch = global_cfg.get("privacy_subkey_epoch")
        if isinstance(raw_epoch, int) and not isinstance(raw_epoch, bool) and raw_epoch >= 1:
            domain_data.privacy_subkey_epoch = raw_epoch
        else:
            domain_data.privacy_subkey_epoch = 1
            global_cfg["privacy_subkey_epoch"] = 1
            changed = True

        raw_half_step = global_cfg.get("half_step_volume_entities")
        if isinstance(raw_half_step, list):
            for ent in raw_half_step[:_MAX_HALF_STEP_ENTITIES]:
                clean_ent = str(ent or "").strip()
                if (
                    clean_ent
                    and "." in clean_ent
                    and len(domain_data.half_step_volume_entities) < _MAX_HALF_STEP_ENTITIES
                ):
                    domain_data.half_step_volume_entities.add(clean_ent)

        secret_hex = str(global_cfg.get("hmac_secret_hex") or "").strip()
        if len(secret_hex) != _SECRET_HEX_LEN:
            secret_hex = secrets.token_hex(32)
            global_cfg["hmac_secret_hex"] = secret_hex
            changed = True
        try:
            domain_data.hmac_secret = bytes.fromhex(secret_hex)
        except ValueError:
            secret_hex = secrets.token_hex(32)
            global_cfg["hmac_secret_hex"] = secret_hex
            domain_data.hmac_secret = bytes.fromhex(secret_hex)
            changed = True

        sys_ble_uuid = str(global_cfg.get(CONF_SYSTEM_BLE_UUID) or "").strip().upper()
        try:
            parsed_uuid = uuid.UUID(sys_ble_uuid) if sys_ble_uuid else None
        except ValueError:
            parsed_uuid = None
        if parsed_uuid is None or str(parsed_uuid).upper() == DEFAULT_BLE_BEACON_UUID:
            sys_ble_uuid = str(uuid.UUID(bytes=secrets.token_bytes(16), version=4)).upper()
            global_cfg[CONF_SYSTEM_BLE_UUID] = sys_ble_uuid
            changed = True

        if changed:
            await async_persist_global_config_snapshot(hass)

    LatterAppContainer.ensure(hass)
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        attach_hub_sync_methods(sys_obj)
    return global_cfg


@callback
def _async_scan_all_esphome_devices_for_discovery(hass: HomeAssistant) -> None:
    """Self-heal crashed flows, abort stale discovery flows, and discover Latter-compatible ESPHome devices."""
    dev_reg = dr.async_get(hass)
    esphome_devices = [d for d in iter_devices(dev_reg) if is_esphome_device(hass, d)]
    devices_by_uid = {device_unique_id(d): d for d in esphome_devices}

    for flow in list(hass.config_entries.flow.async_progress_by_handler(DOMAIN)):
        fid = flow.get("flow_id")
        if not fid:
            continue
        if flow.get("step_id") is None:
            hass.config_entries.flow.async_abort(fid)
            continue
        ctx = flow.get("context", {})
        if ctx.get("source") != SOURCE_INTEGRATION_DISCOVERY:
            continue
        dev = devices_by_uid.get(str(ctx.get("unique_id") or ""))
        if dev is None or not is_latter_compatible_esphome_device(hass, dev):
            hass.config_entries.flow.async_abort(fid)

    for dev in esphome_devices:
        _async_check_esphome_device_for_discovery(hass, dev)


@callback
def _async_check_esphome_device_for_discovery(
    hass: HomeAssistant, device: dr.DeviceEntry
) -> None:
    """Trigger a Latter discovery flow ONLY if no Latter hub entry exists yet and the ESPHome device implements the Latter contract."""
    if hass.config_entries.async_entries(DOMAIN):
        return
    if device.id in get_ignored_discovered_device_ids(hass):
        return
    if not is_esphome_device(hass, device):
        return
    if not is_latter_compatible_esphome_device(hass, device):
        return
    discovery_flow.async_create_flow(
        hass,
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={CONF_ESPHOME_DEVICE_ID: device.id},
    )


@callback
def _handle_device_registry_update_for_coordinators(
    hass: HomeAssistant, dev: dr.DeviceEntry, event_data: Any
) -> None:
    changes = event_data.get("changes")
    area_changed = not isinstance(changes, dict) or "area_id" in changes
    name_changed = (
        not isinstance(changes, dict)
        or "name" in changes
        or "name_by_user" in changes
    )
    if not area_changed and not name_changed:
        return
    new_area = str(dev.area_id or "").strip()
    for coord in iter_coordinators(hass):
        if coord.is_ble_tag:
            continue
        if name_changed and dev.id == coord.esphome_device_id:
            coord.async_sync_ha_device_name()
        if area_changed and (
            dev.id == coord.esphome_device_id
            or bool(dev.identifiers & coord.device_identifiers)
            or (
                coord.esphome_device_id
                and dev.via_device_id == coord.esphome_device_id
            )
        ):
            coord.async_on_ha_device_area_updated(dev.id, new_area)


@callback
def _handle_entity_registry_updated(hass: HomeAssistant, event: Event[Any]) -> None:
    action = event.data.get("action")
    new_entity_id = str(event.data.get("entity_id") or "").strip()
    if action == "update":
        old_entity_id = str(event.data.get("old_entity_id") or "").strip()
        if old_entity_id and new_entity_id and old_entity_id != new_entity_id:
            ent_entry = er.async_get(hass).async_get(new_entity_id)
            ent_dev_id = ent_entry.device_id if ent_entry is not None else None
            for coord in iter_coordinators(hass):
                coord.async_on_ha_entity_renamed(
                    old_entity_id, new_entity_id, ent_dev_id
                )
    if action in ("create", "update", "remove") and new_entity_id.startswith(
        ("binary_sensor.", "event.", "camera.")
    ):
        for coord in iter_coordinators(hass):
            if not coord.is_ble_tag:
                bind_coordinator_doorbell_listener(coord)
    if action == "remove":
        async_audit_all_health(hass)


@callback
def _register_domain_bus_listeners(
    hass: HomeAssistant,
    domain_data: LatterDomainData,
    schedule_scan: Callable[[float], None],
) -> None:
    if domain_data.discovery_unsubs is not None:
        return

    @callback
    def _on_device_registry_updated(event: Event[Any]) -> None:
        action = event.data.get("action")
        dev_id = event.data.get("device_id")
        if action not in ("create", "update") or not dev_id:
            return
        got_dev = dr.async_get(hass).async_get(dev_id)
        dev = got_dev if isinstance(got_dev, dr.DeviceEntry) else None
        if is_own_area_write_event(hass, event):
            cur_area = str(dev.area_id or "").strip() if dev is not None else ""
            for coord in iter_coordinators(hass):
                coord.presence.async_record_own_area_write(dev_id, cur_area)
            return
        if dev is None:
            return
        _async_check_esphome_device_for_discovery(hass, dev)
        schedule_scan(5.0)
        if action == "update":
            _handle_device_registry_update_for_coordinators(hass, dev, event.data)

    @callback
    def _on_entity_registry_updated(event: Event[Any]) -> None:
        _handle_entity_registry_updated(hass, event)

    @callback
    def _on_service_registered(event: Event[Any]) -> None:
        if event.data.get("domain") != "esphome":
            return
        svc = str(event.data.get("service") or "")
        if any(svc.endswith(sfx) for sfx in LATTER_CONTRACT_ACTION_SUFFIXES):
            schedule_scan(1.0)

    @callback
    def _on_area_registry_removed(event: Event[Any]) -> None:
        if event.data.get("action") != "remove":
            return
        removed_area = str(event.data.get("area_id") or "").strip()
        if not removed_area:
            return
        hass.async_create_task(
            _async_prune_deleted_area_from_site_config(hass, removed_area),
            f"latter_prune_area_{removed_area}",
        )

    domain_data.discovery_unsubs = (
        hass.bus.async_listen(
            dr.EVENT_DEVICE_REGISTRY_UPDATED, _on_device_registry_updated
        ),
        hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, _on_entity_registry_updated
        ),
        hass.bus.async_listen(EVENT_SERVICE_REGISTERED, _on_service_registered),
        hass.bus.async_listen(
            ar.EVENT_AREA_REGISTRY_UPDATED, _on_area_registry_removed
        ),
    )


async def _async_prune_deleted_area_from_site_config(
    hass: HomeAssistant, area_id: str
) -> None:
    """Prune deleted Home Assistant `area_id` keys from `.storage/latter.site`."""
    domain_data = peek_domain_data(hass)
    if domain_data is None or domain_data.global_store is None:
        return
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        cfg = domain_data.global_config
        updates: dict[str, Any] = {}
        for map_key in (
            CONF_AREA_FUSION_CONFIG,
            CONF_AREA_ILLUMINANCE_CONFIG,
            CONF_AREA_CLIMATE_CONFIG,
            CONF_AREA_PINNED_ENTITIES,
            CONF_BLE_AREA_SIGNATURES,
        ):
            mapping = cfg.get(map_key)
            if isinstance(mapping, dict) and area_id in mapping:
                pruned = dict(mapping)
                pruned.pop(area_id, None)
                updates[map_key] = pruned
        if updates:
            _, changed_keys = await async_save_global_config(hass, updates)
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)


@callback
def _cancel_delayed_discovery_scan(domain_data: LatterDomainData) -> None:
    """Cancel any pending debounced ESPHome discovery scan timer."""
    prev_timer = domain_data.unsub_delayed_scan
    domain_data.unsub_delayed_scan = None
    if callable(prev_timer):
        prev_timer()


async def _async_flush_all_audit_stores(
    hass: HomeAssistant, *, close: bool = False
) -> None:
    """Flush and optionally close all site-scoped `SecurityAuditStore` instances."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    for site in list(domain_data.sites.values()):
        audit_store = getattr(site, "audit_store", None)
        flush_fn = getattr(audit_store, "async_flush", None)
        if callable(flush_fn):
            await flush_fn(close=close)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Latter domain, register services, and scan for Latter-compatible ESPHome devices."""
    _ = config
    LatterAppContainer.ensure(hass)
    domain_data = get_domain_data(hass)
    await async_register_studio_icon_module(hass)
    await hass.async_add_executor_job(
        warm_timezone_cache,
        [str(getattr(getattr(hass, "config", None), "time_zone", "") or "")],
    )
    await hass.async_add_executor_job(warm_mdi_catalog)
    await _async_ensure_global_store(hass)
    await get_area_state_index(hass).async_start()
    ensure_rpc_event_router(hass)
    await async_setup_services(hass)

    @callback
    def _schedule_debounced_discovery_scan(delay_s: float = 2.0) -> None:
        _cancel_delayed_discovery_scan(domain_data)
        if hass.is_stopping:
            return

        @callback
        def _delayed_scan(_now: Any) -> None:
            domain_data.unsub_delayed_scan = None
            if not hass.is_stopping:
                _async_scan_all_esphome_devices_for_discovery(hass)

        domain_data.unsub_delayed_scan = async_call_later(
            hass, delay_s, _delayed_scan
        )

    _register_domain_bus_listeners(
        hass, domain_data, _schedule_debounced_discovery_scan
    )

    if domain_data.unsub_stop_cleanup is None:

        async def _on_ha_stop(_ev: Event[Any]) -> None:
            domain_data.unsub_stop_cleanup = None
            started_unsub = domain_data.unsub_started_scan
            domain_data.unsub_started_scan = None
            if callable(started_unsub):
                started_unsub()
            _cancel_delayed_discovery_scan(domain_data)
            unsubs = domain_data.discovery_unsubs
            domain_data.discovery_unsubs = None
            if unsubs is not None:
                for unsub in unsubs:
                    unsub()
            await async_shutdown_camera_feeds(hass)
            await async_shutdown_call_hubs(hass)
            await _async_flush_all_audit_stores(hass, close=True)
            clear_browse_cache(hass)
            clear_ma_counterpart_cache(hass)
            clear_site_http_caches(hass)
            async_stop_rpc_event_router(hass)
            async_stop_ble_fabric(hass)
            async_stop_area_state_index(hass)
            reset_domain_runtime_caches(hass)

        domain_data.unsub_stop_cleanup = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STOP, _on_ha_stop
        )

    @callback
    def _on_ha_started(_ev: Event[Any]) -> None:
        domain_data.unsub_started_scan = None
        ensure_rpc_event_excluded_from_recorder(hass)
        _async_scan_all_esphome_devices_for_discovery(hass)
        for coord in iter_coordinators(hass):
            if not coord.is_ble_tag:
                bind_coordinator_doorbell_listener(coord)

    if hass.is_running:
        _async_scan_all_esphome_devices_for_discovery(hass)
    elif domain_data.unsub_started_scan is None:
        domain_data.unsub_started_scan = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED, _on_ha_started
        )
    return True


async def _async_init_entry_coordinators(
    hass: HomeAssistant,
    entry: LatterConfigEntry,
    sys_obj: LatterSystemHub,
    hmac_secret: bytes,
) -> None:
    device_subentries = [
        sub
        for sub in entry.subentries.values()
        if sub.subentry_type in DEVICE_SUBENTRY_TYPES
    ]
    container = LatterAppContainer.ensure(hass)
    initialized_coords: list[LatterCoordinator] = []
    try:
        for sub in device_subentries:
            coordinator = container.create_coordinator(entry, sub, hmac_secret)
            sys_obj.coordinators[coordinator.subentry_id] = coordinator
            try:
                await coordinator.async_setup()
            except Exception:
                coordinator.async_cleanup()
                sys_obj.coordinators.pop(coordinator.subentry_id, None)
                raise
            initialized_coords.append(coordinator)
            _LOGGER.info(
                "Latter v%s initialized device subentry '%s' (%s, active_speaker: %s)",
                INTEGRATION_VERSION,
                coordinator.device_slug,
                coordinator.subentry_id,
                coordinator.media.active_speaker,
            )
    except Exception:
        for prev_coord in initialized_coords:
            prev_coord.async_cleanup()
            sys_obj.coordinators.pop(prev_coord.subentry_id, None)
        sys_obj.async_cleanup_feeds()
        raise


async def async_setup_entry(hass: HomeAssistant, entry: LatterConfigEntry) -> bool:
    """Set up the Latter System hub entry and all configured Device subentries."""
    LatterAppContainer.ensure(hass)
    domain_data = get_domain_data(hass)
    domain_data.bound_esphome_ids_cache = None
    await hass.async_add_executor_job(
        warm_timezone_cache,
        [str(getattr(getattr(hass, "config", None), "time_zone", "") or "")],
    )
    await hass.async_add_executor_job(warm_mdi_catalog)
    await _async_ensure_global_store(hass)
    await get_audit_store(hass).async_load()
    await get_area_state_index(hass).async_start()
    ensure_rpc_event_router(hass)
    await async_setup_services(hass)
    sys_obj = get_latter_system(hass)
    if sys_obj is None:
        return False
    attach_hub_sync_methods(sys_obj)

    if sys_obj.url_signer is not None:
        await sys_obj.url_signer.async_prime_lan_base_url()
    await async_refresh_wallpaper_cache(hass)
    async_register_http_views(hass)
    await async_register_studio_panel(hass)

    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "system")},
        entry_type=dr.DeviceEntryType.SERVICE,
        name="Latter System",
        manufacturer="Latter",
        model="Latter Site & BLE Fabric Engine",
        sw_version=INTEGRATION_VERSION,
        configuration_url="homeassistant://latter",
    )

    entry.runtime_data = sys_obj
    try:
        sys_obj.bind_feed_listeners()

        await _async_init_entry_coordinators(
            hass, entry, sys_obj, domain_data.hmac_secret
        )
        for coord in list(sys_obj.coordinators.values()):
            site_audit = get_audit_store(hass, coord.site_id)
            if not site_audit.loaded:
                await site_audit.async_load()
        seed_bedtime_schedule_trackers(sys_obj)

        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

        async_audit_system_health(hass)
        probe_ma_capabilities(hass)
        async_heal_coordinator_ma_links(hass)
        for coordinator in list(sys_obj.coordinators.values()):
            coordinator.async_sync_ha_device_name()
            coordinator.async_sync_ha_device_areas()
            coordinator.async_notify_listeners()
        notify_studio_subscribers(hass)

        entry.async_create_background_task(
            hass,
            _async_ping_bound_devices(hass, sys_obj),
            name="latter_ping_bound_devices",
        )

        entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    except Exception:
        sys_obj.async_cleanup_feeds()
        for sub_id, coord in list(sys_obj.coordinators.items()):
            if coord.entry.entry_id == entry.entry_id:
                sys_obj.coordinators.pop(sub_id, None)
                coord.async_cleanup()
        if domain_data.system_hub is sys_obj:
            domain_data.system_hub = None
        async_unregister_studio_panel(hass)
        raise
    return True


async def _async_ping_bound_devices(
    hass: HomeAssistant, sys_obj: LatterSystemHub
) -> None:
    """Call each bound (and missing-manifest unbound) Device's `latter_ping` action; firmware answers with `latter.device_hello`."""

    async def _call(service: str) -> None:
        await hass.services.async_call("esphome", service, {}, blocking=True)

    bound_ids = [
        coord.esphome_device_id for coord in list(sys_obj.coordinators.values())
    ]
    unbound_missing_ids = [
        dev.id
        for dev in iter_unbound_latter_devices(hass)
        if not peek_unbound_hello_manifest(hass, dev.id)
    ]
    if unbound_missing_ids and (domain_data := peek_domain_data(hass)) is not None:
        now_mono = time.monotonic()
        for dev_id in unbound_missing_ids:
            domain_data.unbound_ping_last_mono[dev_id] = now_mono

    pinged = await async_ping_bound_devices(
        [*bound_ids, *unbound_missing_ids],
        lambda dev_id, action: esphome_service(hass, dev_id, action),
        _call,
        lambda service, err: _LOGGER.debug("esphome.%s failed: %s", service, err),
    )
    if pinged:
        _LOGGER.debug("Asked %d Device(s) to resend latter.device_hello", len(pinged))


async def _async_detach_removed_subentries(
    hass: HomeAssistant, sys_obj: LatterSystemHub, removed_ids: set[str]
) -> None:
    """Tear down removed subentry coordinators, entities, and runtime stores incrementally."""
    domain_data = get_domain_data(hass)
    domain_data.bound_esphome_ids_cache = None
    for removed_id in sorted(removed_ids):
        async_delete_device_issues(hass, removed_id)
        for detach_cb in list(sys_obj.subentry_detach_callbacks):
            detach_cb(removed_id)
        for ent in sys_obj.subentry_entities.pop(removed_id, ()):
            if getattr(ent, "hass", None) is not None:
                await ent.async_remove()
        removed_coord = sys_obj.coordinators.pop(removed_id, None)
        if removed_coord is not None:
            if removed_coord.esphome_device_id and removed_coord.hardware_manifest:
                cache_unbound_hello_manifest(
                    hass,
                    removed_coord.esphome_device_id,
                    removed_coord.hardware_manifest,
                )
            removed_coord.async_cleanup()
            await removed_coord.async_remove_runtime_store()
        else:
            await Store[dict[str, Any]](
                hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{removed_id}"
            ).async_remove()
    get_ble_fabric(hass).notify_occupancy_listeners()
    notify_studio_subscribers(hass)


async def _async_attach_added_subentries(
    hass: HomeAssistant,
    entry: LatterConfigEntry,
    sys_obj: LatterSystemHub,
    added_ids: set[str],
) -> None:
    """Initialize newly added subentries and register their platform entities incrementally."""
    domain_data = get_domain_data(hass)
    domain_data.bound_esphome_ids_cache = None
    container = LatterAppContainer.ensure(hass)
    added_coords: list[LatterCoordinator] = []
    for added_id in sorted(added_ids):
        sub = entry.subentries.get(added_id)
        if sub is None or sub.subentry_type not in DEVICE_SUBENTRY_TYPES:
            continue
        coordinator = container.create_coordinator(
            entry, sub, domain_data.hmac_secret
        )
        sys_obj.coordinators[coordinator.subentry_id] = coordinator
        try:
            await coordinator.async_setup()
        except Exception:
            coordinator.async_cleanup()
            sys_obj.coordinators.pop(coordinator.subentry_id, None)
            raise
        site_audit = get_audit_store(hass, coordinator.site_id)
        if not site_audit.loaded:
            await site_audit.async_load()
        for adder in list(sys_obj.subentry_entity_adders):
            adder(coordinator)
        added_coords.append(coordinator)
        _LOGGER.info(
            "Latter v%s attached device subentry '%s' (%s, active_speaker: %s)",
            INTEGRATION_VERSION,
            coordinator.device_slug,
            coordinator.subentry_id,
            coordinator.media.active_speaker,
        )
    if not added_coords:
        return
    seed_bedtime_schedule_trackers(sys_obj)
    async_heal_coordinator_ma_links(hass)
    for coordinator in added_coords:
        coordinator.async_sync_ha_device_name()
        coordinator.async_sync_ha_device_areas()
        coordinator.async_notify_listeners()
    get_ble_fabric(hass).notify_occupancy_listeners()
    notify_studio_subscribers(hass)
    esp_ids = [c.esphome_device_id for c in added_coords if c.esphome_device_id]
    if esp_ids:
        async def _call_ping(service: str) -> None:
            await hass.services.async_call("esphome", service, {}, blocking=True)

        entry.async_create_background_task(
            hass,
            async_ping_bound_devices(
                esp_ids,
                lambda dev_id, action: esphome_service(hass, dev_id, action),
                _call_ping,
                lambda service, err: _LOGGER.debug(
                    "esphome.%s failed: %s", service, err
                ),
            ),
            name="latter_ping_added_subentries",
        )


async def _async_update_listener(hass: HomeAssistant, entry: LatterConfigEntry) -> None:
    """Attach/detach device subentries incrementally; reload only on structural slug/device_id rewrites."""
    sys_obj: LatterSystemHub = entry.runtime_data
    current_sub_ids = {
        sub.subentry_id
        for sub in entry.subentries.values()
        if sub.subentry_type in DEVICE_SUBENTRY_TYPES
    }
    loaded_sub_ids = set(sys_obj.coordinators.keys())
    removed_ids = loaded_sub_ids - current_sub_ids
    added_ids = current_sub_ids - loaded_sub_ids
    if removed_ids:
        await _async_detach_removed_subentries(hass, sys_obj, removed_ids)
    if added_ids:
        await _async_attach_added_subentries(hass, entry, sys_obj, added_ids)

    for coord in list(sys_obj.coordinators.values()):
        live_sub = entry.subentries.get(coord.subentry_id)
        if live_sub is not None:
            coord.subentry = live_sub
        if coord.has_structural_changes():
            hass.config_entries.async_schedule_reload(entry.entry_id)
            return

    for coord in list(sys_obj.coordinators.values()):
        async with coord.config_lock:
            if coord.subentry_id not in sys_obj.coordinators:
                continue
            if coord.has_option_changes():
                await coord.async_apply_options()


async def async_unload_entry(hass: HomeAssistant, entry: LatterConfigEntry) -> bool:
    """Unload the Latter System hub entry and all its device subentry coordinators."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        domain_data = peek_domain_data(hass)
        if domain_data is not None:
            _cancel_delayed_discovery_scan(domain_data)
            domain_data.bound_esphome_ids_cache = None
        runtime = getattr(entry, "runtime_data", None)
        sys_obj = runtime if isinstance(runtime, LatterSystemHub) else get_latter_system(hass)
        if sys_obj is not None:
            sys_obj.subentry_entity_adders.clear()
            sys_obj.subentry_detach_callbacks.clear()
            sys_obj.subentry_entities.clear()
            sys_obj.async_cleanup_feeds()
            entry_coords = [
                (sub_id, coord)
                for sub_id, coord in list(sys_obj.coordinators.items())
                if coord.entry.entry_id == entry.entry_id
            ]
            if entry_coords:
                await asyncio.gather(
                    *(
                        coord.async_flush_runtime_state_if_dirty()
                        for _sub_id, coord in entry_coords
                    ),
                    return_exceptions=True,
                )
            for sub_id, coord in entry_coords:
                sys_obj.coordinators.pop(sub_id, None)
                coord.async_cleanup()
        other_loaded = any(
            other.entry_id != entry.entry_id
            and isinstance(getattr(other, "runtime_data", None), LatterSystemHub)
            for other in hass.config_entries.async_entries(DOMAIN)
        )
        if not other_loaded:
            await async_shutdown_camera_feeds(hass)
            await async_shutdown_call_hubs(hass)
            await _async_flush_all_audit_stores(hass, close=True)
            clear_browse_cache(hass)
            clear_ma_counterpart_cache(hass)
            clear_site_http_caches(hass)
            async_stop_area_state_index(hass)
            async_stop_ble_fabric(hass)
            async_unregister_studio_panel(hass)
            async_stop_rpc_event_router(hass)
            reset_domain_runtime_caches(hass)
            if domain_data is not None:
                domain_data.system_hub = None
        elif domain_data is not None and domain_data.system_hub is sys_obj:
            domain_data.system_hub = None
    return bool(unload_ok)


def _discover_persisted_audit_storage_keys(storage_dir: Path) -> set[str]:
    """Return any persisted site-scoped `latter.audit_log.*` filenames in `.storage`."""
    prefix = f"{AUDIT_STORAGE_KEY_PREFIX}."
    if not storage_dir.is_dir():
        return set()
    try:
        return {
            p.name
            for p in storage_dir.iterdir()
            if p.is_file() and p.name.startswith(prefix)
        }
    except OSError:
        return set()


async def async_remove_entry(hass: HomeAssistant, entry: LatterConfigEntry) -> None:
    """Clean up runtime stores, Site config, Photo Library, Studio panel, repairs, and services on uninstall."""
    for sub_id in entry.subentries:
        async_delete_device_issues(hass, sub_id)
        await Store[dict[str, Any]](
            hass, STORAGE_VERSION, f"{STORAGE_KEY_PREFIX}.{sub_id}"
        ).async_remove()
    async_unregister_studio_panel(hass, remove_icon_module=True)
    if not hass.config_entries.async_entries(DOMAIN):
        await async_unload_services(hass)
        domain_data = peek_domain_data(hass)
        site_ids: set[str] = {DEFAULT_SITE_ID}
        for sub in entry.subentries.values():
            raw_site = sub.data.get(CONF_SITE_ID)
            if raw_site:
                site_ids.add(normalize_site_id(str(raw_site)))
        for site in iter_site_runtimes(hass):
            site_ids.add(normalize_site_id(site.site_id))
        audit_keys: set[str] = {
            audit_storage_key_for_site(site_id) for site_id in site_ids
        }
        audit_keys.update(
            await hass.async_add_executor_job(
                _discover_persisted_audit_storage_keys,
                Path(hass.config.path(".storage")),
            )
        )
        async with get_system_config_lock(hass):
            await Store[dict[str, Any]](
                hass, STORAGE_VERSION, GLOBAL_STORAGE_KEY
            ).async_remove()
            for storage_key in sorted(audit_keys):
                await Store[dict[str, Any]](
                    hass, AUDIT_STORAGE_VERSION, storage_key
                ).async_remove()
            if domain_data is not None:
                domain_data.global_store = None
                domain_data.global_config.clear()
                domain_data.sites.clear()
                domain_data.unbound_hello_manifests.clear()
                domain_data.unbound_ping_last_mono.clear()
        wallpaper_root = Path(hass.config.path(*PRIVATE_DIR_PARTS))
        await hass.async_add_executor_job(shutil.rmtree, wallpaper_root, True)
    _async_scan_all_esphome_devices_for_discovery(hass)


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: LatterConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Allow removing only genuinely stale/orphaned device entries, never the System hub or an active subentry."""
    if (DOMAIN, "system") in device_entry.identifiers:
        return False

    active_identifiers: set[tuple[str, str]] = set()
    for sub in config_entry.subentries.values():
        if sub.subentry_type not in DEVICE_SUBENTRY_TYPES:
            continue
        active_identifiers.add((DOMAIN, sub.subentry_id))
        mac = str(sub.data.get("mac") or "").strip()
        if mac:
            active_identifiers.add((DOMAIN, dr.format_mac(mac)))
        esp_dev_id = str(sub.data.get(CONF_ESPHOME_DEVICE_ID) or "").strip()
        if esp_dev_id:
            esp_dev = dr.async_get(hass).async_get(esp_dev_id)
            if isinstance(esp_dev, dr.DeviceEntry):
                for ctype, cval in esp_dev.connections:
                    if ctype == dr.CONNECTION_NETWORK_MAC and cval:
                        active_identifiers.add((DOMAIN, dr.format_mac(str(cval))))

    sys_obj = getattr(config_entry, "runtime_data", None)
    if isinstance(sys_obj, LatterSystemHub):
        for coord in sys_obj.coordinators.values():
            active_identifiers.update(coord.device_identifiers)

    return not bool(device_entry.identifiers & active_identifiers)
