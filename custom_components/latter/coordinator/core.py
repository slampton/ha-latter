"""Pure push coordinator facade composing 6 stateful collaborators for one Device or BLE Tag."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Mapping, Sequence
import logging
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.device_registry import DeviceInfo

from ..areas.telemetry import bind_coordinator_area_listeners
from ..const import (
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SITE_ID,
    DEFAULT_ART_SIZE,
    DEFAULT_CARD_SLOT_COUNT,
    DEFAULT_DISPLAY_SHAPE,
    DEFAULT_LIST_SLOT_COUNT,
    DEFAULT_SITE_ID,
    DOMAIN,
    GLOBAL_CONFIG_KEYS,
    INTEGRATION_VERSION,
    MIN_PROTOCOL_REV,
    PROTOCOL_CAP_BITS,
    SUBENTRY_BLE_TAG,
    SUPPORTED_PROTOCOL_REV,
    WALLPAPER_MAX_DIM,
    normalize_device_slug,
)
from ..doorbell import bind_coordinator_doorbell_listener
from ..groups.device_groups import resolve_effective_device_group
from ..hub_registry import (
    get_area_state_index,
    get_latter_system,
    iter_coordinators,
    peek_domain_data,
    peek_global_config,
)
from ..identity import (
    device_entities,
    get_bound_esphome_device,
    manifest_flag,
    manifest_has_battery,
    manifest_has_imu,
    manifest_is_roaming,
    manifest_is_round,
    manifest_is_wearable,
    manifest_supports_hw_jpeg,
    manifest_video_caps,
    normalize_hardware_manifest,
    resolve_bound_esphome_device_id,
)
from ..media.linking import (
    resolve_esphome_local_speaker,
    resolve_ma_counterpart_entity,
)
from ..media.playback import bind_coordinator_speaker_listener
from ..protocol_specs import (
    MAX_GRID_COLS,
    MAX_GRID_ROWS,
    PROTOCOL_LIMITS,
    resolve_device_pref_value,
    tile_grid_dims_for_screen,
)
from ..repairs import async_audit_coordinator_health
from ..repairs_keys import (
    parse_firmware_proto_caps,
    parse_firmware_protocol_rev,
)
from .ble_presence import CoordinatorPresence
from .device_sync import (
    init_startup_speaker_and_area,
    on_ha_device_area_updated,
    on_ha_entity_renamed,
    reconcile_capability_entities,
    sync_ha_device_areas,
    sync_ha_device_name,
)
from .domain_cache import DomainCacheStore
from .hello_manifest import (
    SUBENTRY_VERSION_META_KEYS,
    sync_outdated_firmware_issue,
)
from .hello_prefs import CoordinatorPrefs
from .intercom_state import IntercomSession
from .media_state import CoordinatorMedia
from .protocol_transport import CoordinatorTransport, esphome_runtime_entry_data
from .runtime import (
    LatterDeviceRuntime,
    apply_stored_runtime,
    build_persisted_snapshot,
)
from .visuals import CoordinatorVisuals

_LOGGER = logging.getLogger(__name__)

_MAC_COLON_LEN: Final = 17
_MAC_COLON_COUNT: Final = 5
_MIN_MEDIA_DIM: Final = 64
_MAX_MEDIA_DIM: Final = 1920
_MAX_SLOT_CAPACITY: Final = 20
_DEFAULT_ALERT_DURATION_S: Final = PROTOCOL_LIMITS["notify_duration_default_s"]
_DISPLAY_SHAPE_MAP: Final[dict[str, str]] = {
    "circle": "circle",
    "square": "square",
    "rect": "square",
    "rectangle": "square",
}


def _normalize_hmac_secret(raw: bytes | str) -> bytes:
    if isinstance(raw, bytes):
        return raw
    clean = str(raw).strip()
    try:
        return bytes.fromhex(clean)
    except ValueError:
        return clean.encode("utf-8")


class LatterCoordinator:
    """Thin push coordinator composing 6 stateful collaborators for one Device or BLE Tag."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        hmac_secret: bytes | str,
        subentry: ConfigSubentry,
        *,
        rpc_receiver_factory: Callable[[HomeAssistant, Any], Any] | None = None,
    ) -> None:
        """Initialize the push `LatterCoordinator` and its stateful collaborators."""
        secret_bytes = _normalize_hmac_secret(hmac_secret)
        self.hass = hass
        self.entry = entry
        self.subentry = subentry
        self.subentry_id = subentry.subentry_id
        self._listeners: dict[Callable[[], None], None] = {}
        self._background_tasks: set[asyncio.Task[Any]] = set()
        self._cached_esphome_device_id: str | None = None
        self._bound_entities_cache: dict[str, tuple[er.RegistryEntry, ...]] | None = None
        self._bound_entities_cache_key: tuple[str, int] | None = None
        self._cleaned_up: bool = False
        self._notify_debouncer: Debouncer[Coroutine[Any, Any, None]] = Debouncer(
            hass,
            _LOGGER,
            cooldown=0.2,
            immediate=False,
            function=self._async_debounced_notify,
        )

        self.runtime = LatterDeviceRuntime(hass, self.subentry_id)
        self.transport = CoordinatorTransport(
            self, secret_bytes, rpc_receiver_factory=rpc_receiver_factory
        )
        self.domain_cache = DomainCacheStore(self)
        self.prefs = CoordinatorPrefs(self)
        self.config_lock: asyncio.Lock = self.prefs.config_lock
        self.presence = CoordinatorPresence(self)
        self.media = CoordinatorMedia(self)
        self.media.configured_default_speaker = (
            self.media.resolved_configured_default_speaker()
        )
        self.intercom = IntercomSession(self)
        self.visuals = CoordinatorVisuals(self)

        self.prefs.structural_snapshot = self.prefs.capture_structural_snapshot()
        self.prefs.applied_options_snapshot = (
            self.prefs.capture_options_snapshot()
        )
        self.transport.ensure_rpc_receiver()

    # -----------------------------------------------------------------------
    # Live Subentry, Options, Identity & Hardware Manifest Traits
    # -----------------------------------------------------------------------

    def live_subentry(self) -> ConfigSubentry:
        """Return the latest live `ConfigSubentry` from `self.entry`."""
        live_sub = self.entry.subentries.get(self.subentry_id)
        if live_sub is not None:
            self.subentry = live_sub
        return self.subentry

    def live_subentry_data(self) -> Mapping[str, Any]:
        """Return the read-only live subentry data mapping."""
        return self.live_subentry().data

    @property
    def device_data(self) -> dict[str, Any]:
        """Return a shallow copy of the live subentry option dictionary (excluding version metadata)."""
        return {
            k: v
            for k, v in self.live_subentry().data.items()
            if k not in SUBENTRY_VERSION_META_KEYS
        }

    def get_opt(self, key: str, default: Any = None) -> Any:
        """Read a System-scoped (`GLOBAL_CONFIG_KEYS`) or Device-scoped option value."""
        if key in GLOBAL_CONFIG_KEYS:
            global_cfg = peek_global_config(self.hass)
            if key in global_cfg and global_cfg[key] is not None:
                return global_cfg[key]
            return default
        sub_data = self.live_subentry().data
        if key in sub_data:
            return sub_data[key]
        return default

    def get_device_pref(self, key: str) -> Any:
        """Resolve one typed Device preference with schema default fallback."""
        return resolve_device_pref_value(self.live_subentry().data, key)

    @property
    def device_slug(self) -> str:
        return normalize_device_slug(
            str(self.live_subentry().data.get(CONF_DEVICE_SLUG) or "")
        )

    @property
    def device_mac(self) -> str | None:
        stored_mac = str(self.get_opt("mac", "") or "").strip()
        if stored_mac:
            return str(dr.format_mac(stored_mac))
        esp_dev = get_bound_esphome_device(self.hass, self.esphome_device_id)
        if esp_dev is not None:
            for ctype, cval in esp_dev.connections:
                if ctype == dr.CONNECTION_NETWORK_MAC and cval:
                    return str(dr.format_mac(str(cval)))
        ble_addr = str(self.get_opt(CONF_BLE_TARGET_ADDRESS, "") or "").strip()
        return (
            str(dr.format_mac(ble_addr))
            if len(ble_addr) == _MAC_COLON_LEN
            and ble_addr.count(":") == _MAC_COLON_COUNT
            else None
        )

    @property
    def device_title(self) -> str:
        if not self.is_ble_tag and self.esphome_device_id:
            esp_dev = get_bound_esphome_device(self.hass, self.esphome_device_id)
            if esp_dev is not None:
                live_name = str(
                    esp_dev.name_by_user or esp_dev.name or ""
                ).strip()
                if live_name:
                    return live_name
        return (
            self.subentry.title
            if self.live_subentry().title
            else self.device_slug.replace("_", " ").title()
        )

    @property
    def esphome_device_id(self) -> str | None:
        dev_reg = dr.async_get(self.hass)
        if (
            self._cached_esphome_device_id
            and dev_reg.async_get(self._cached_esphome_device_id) is not None
        ):
            return self._cached_esphome_device_id
        stored = str(self.get_opt(CONF_ESPHOME_DEVICE_ID, "") or "").strip() or None
        stored_mac = str(self.get_opt("mac", "") or "").strip() or None
        self._cached_esphome_device_id = resolve_bound_esphome_device_id(
            self.hass, stored, stored_mac
        )
        return self._cached_esphome_device_id

    @callback
    def invalidate_bound_entity_cache(self) -> None:
        """Clear the cached bound ESPHome entity lookup map."""
        self._bound_entities_cache = None
        self._bound_entities_cache_key = None

    def _bound_esphome_entities(self, domain: str) -> tuple[er.RegistryEntry, ...]:
        esp_dev_id = self.esphome_device_id
        if not esp_dev_id:
            return ()
        idx = get_area_state_index(self.hass)
        if idx.started:
            cache_key = (esp_dev_id, idx.registry_rev)
            if (
                self._bound_entities_cache is not None
                and self._bound_entities_cache_key == cache_key
            ):
                return self._bound_entities_cache.get(domain, ())
            by_domain: dict[str, list[er.RegistryEntry]] = {}
            for entry in device_entities(self.hass, esp_dev_id):
                by_domain.setdefault(entry.domain, []).append(entry)
            self._bound_entities_cache = {
                dom: tuple(items) for dom, items in by_domain.items()
            }
            self._bound_entities_cache_key = cache_key
            return self._bound_entities_cache.get(domain, ())
        return tuple(device_entities(self.hass, esp_dev_id, domain=domain))

    def device_entity(
        self,
        domain: str,
        *suffixes: str,
        original_names: tuple[str, ...] = (),
        unique_id_suffixes: tuple[str, ...] = (),
    ) -> str | None:
        entries = self._bound_esphome_entities(domain)
        for sfx in suffixes:
            for entry in entries:
                if not sfx or entry.entity_id.endswith(sfx):
                    return str(entry.entity_id)
        for orig in original_names:
            for entry in entries:
                if (entry.original_name or "") == orig:
                    return str(entry.entity_id)
        for uid_sfx in unique_id_suffixes:
            for entry in entries:
                if uid_sfx and (entry.unique_id or "").endswith(uid_sfx):
                    return str(entry.entity_id)
        return None

    def device_state(self, domain: str, *suffixes: str) -> State | None:
        ent_id = self.device_entity(domain, *suffixes)
        return self.hass.states.get(ent_id) if ent_id else None

    @property
    def device_identifiers(self) -> set[tuple[str, str]]:
        """Return canonical Device Registry identifiers for this bound Latter Device."""
        mac = self.device_mac
        ident_key = dr.format_mac(mac) if mac else self.subentry_id
        return {(DOMAIN, ident_key)}

    def get_device_info(self) -> DeviceInfo:
        esp_dev_id = self.esphome_device_id
        info = DeviceInfo(
            identifiers=self.device_identifiers,
            name=self.device_title,
            manufacturer="Latter",
            model="Latter ESPHome Companion Middleware",
            sw_version=INTEGRATION_VERSION,
            configuration_url=f"homeassistant://latter/devices/{self.subentry_id}",
        )
        if esp_dev_id:
            info.via_device_id = esp_dev_id
        return info

    @property
    def local_speaker(self) -> str:
        return str(
            resolve_esphome_local_speaker(self.hass, self.esphome_device_id)
        )

    @property
    def local_ma_speaker(self) -> str:
        return resolve_ma_counterpart_entity(self.hass, self.local_speaker) or ""

    def is_local_speaker_entity(self, speaker_entity_id: str | None) -> bool:
        spk = str(speaker_entity_id or "").strip()
        return bool(spk and spk in (self.local_speaker, self.local_ma_speaker))

    @property
    def site_id(self) -> str:
        return str(
            self.get_opt(CONF_SITE_ID, DEFAULT_SITE_ID) or DEFAULT_SITE_ID
        ).strip()

    @property
    def last_boot_id(self) -> str:
        return self.runtime.last_boot_id

    @property
    def hardware_manifest(self) -> dict[str, Any]:
        return normalize_hardware_manifest(self.runtime.hello_manifest)

    @property
    def is_ble_tag(self) -> bool:
        return bool(self.subentry.subentry_type == SUBENTRY_BLE_TAG)

    @property
    def has_imu(self) -> bool:
        return not self.is_ble_tag and manifest_has_imu(self.hardware_manifest)

    @property
    def has_battery(self) -> bool:
        return not self.is_ble_tag and manifest_has_battery(
            self.hardware_manifest
        )

    @property
    def has_ble_beacon(self) -> bool:
        if self.is_ble_tag:
            return False
        hw = self.hardware_manifest
        if not hw:
            return True
        return (
            isinstance(hw.get("beacon"), dict)
            or self.prefs.device_telemetry.get("ble_active") is not None
        )

    @property
    def is_round_display(self) -> bool:
        return not self.is_ble_tag and manifest_is_round(self.hardware_manifest)

    @property
    def screen_width(self) -> int:
        if self.is_ble_tag:
            return 0
        val = manifest_flag(self.hardware_manifest, "w")
        return val if val is not None and val > 0 else 0

    @property
    def screen_height(self) -> int:
        if self.is_ble_tag:
            return 0
        val = manifest_flag(self.hardware_manifest, "h")
        return val if val is not None and val > 0 else 0

    @property
    def screen_corner_r(self) -> int:
        if self.is_ble_tag:
            return 0
        hw = self.hardware_manifest
        val = manifest_flag(hw, "corner_r")
        if val is not None and val >= 0:
            return val
        if self.is_round_display:
            w, h = self.screen_width, self.screen_height
            min_dim = min(w, h) if (w > 0 and h > 0) else max(w, h)
            return min_dim // 2 if min_dim > 0 else 0
        return 0

    def _resolved_grid_dims(self) -> tuple[int, int]:
        if self.is_ble_tag:
            return (2, 3)
        hw = self.hardware_manifest
        w, h = self.screen_width, self.screen_height
        fb_cols, fb_rows = (
            tile_grid_dims_for_screen(w, h, is_round=self.is_round_display)
            if (w > 0 and h > 0)
            else (2, 3)
        )
        raw_cols = manifest_flag(hw, "grid_cols")
        raw_rows = manifest_flag(hw, "grid_rows")
        cols = (
            raw_cols
            if raw_cols is not None and 1 <= raw_cols <= MAX_GRID_COLS
            else fb_cols
        )
        rows = (
            raw_rows
            if raw_rows is not None and 1 <= raw_rows <= MAX_GRID_ROWS
            else fb_rows
        )
        return (cols, rows)

    @property
    def grid_cols(self) -> int:
        return self._resolved_grid_dims()[0]

    @property
    def grid_rows(self) -> int:
        return self._resolved_grid_dims()[1]

    @property
    def supports_hw_jpeg(self) -> bool:
        return not self.is_ble_tag and manifest_supports_hw_jpeg(
            self.hardware_manifest
        )

    @property
    def video_max_dims(self) -> tuple[int, int]:
        if self.is_ble_tag:
            return (0, 0)
        caps = manifest_video_caps(self.hardware_manifest)
        return (int(caps["max_w"]), int(caps["max_h"]))

    @property
    def video_max_fps(self) -> int:
        if self.is_ble_tag:
            return 0
        return int(manifest_video_caps(self.hardware_manifest)["max_fps"])

    @property
    def video_grid_fps(self) -> int:
        if self.is_ble_tag:
            return 0
        return int(manifest_video_caps(self.hardware_manifest)["grid_fps"])

    def _scaled_media_dimensions(self) -> tuple[int, int]:
        hw = self.hardware_manifest
        try:
            width, height = int(hw.get("w") or 0), int(hw.get("h") or 0)
        except (ValueError, TypeError):
            return DEFAULT_ART_SIZE, DEFAULT_ART_SIZE
        if width < _MIN_MEDIA_DIM or height < _MIN_MEDIA_DIM:
            return DEFAULT_ART_SIZE, DEFAULT_ART_SIZE
        width = max(_MIN_MEDIA_DIM, min(_MAX_MEDIA_DIM, width))
        height = max(_MIN_MEDIA_DIM, min(_MAX_MEDIA_DIM, height))
        peak = max(width, height)
        if peak <= WALLPAPER_MAX_DIM:
            return width, height
        return (
            max(_MIN_MEDIA_DIM, round(width * float(WALLPAPER_MAX_DIM) / peak)),
            max(_MIN_MEDIA_DIM, round(height * float(WALLPAPER_MAX_DIM) / peak)),
        )

    @property
    def art_dimensions(self) -> tuple[int, int]:
        """Compute bounded square 1:1 album-art dimensions (`art_edge` or `min(w, h)`)."""
        hw = self.hardware_manifest
        try:
            raw_edge = int(hw.get("art_edge") or 0)
        except (ValueError, TypeError):
            raw_edge = 0
        if raw_edge >= _MIN_MEDIA_DIM:
            edge = min(WALLPAPER_MAX_DIM, raw_edge)
            return edge, edge
        width, height = self._scaled_media_dimensions()
        edge = min(width, height)
        return edge, edge

    @property
    def wallpaper_dimensions(self) -> tuple[int, int]:
        return self._scaled_media_dimensions()

    @property
    def is_wearable(self) -> bool:
        return manifest_is_wearable(self.hardware_manifest)

    @property
    def is_roaming_device(self) -> bool:
        return manifest_is_roaming(self.hardware_manifest)

    @property
    def is_usb_docked(self) -> bool:
        if self.is_ble_tag:
            return False
        for suffix in ("_usb_power_connected", "_battery_charging"):
            eid = self.device_entity("binary_sensor", suffix)
            if (
                eid
                and (st := self.hass.states.get(eid)) is not None
                and st.state == "on"
            ):
                return True
        return False

    @property
    def person_carry_rank(self) -> int:
        if self.is_ble_tag:
            return 4 if self.presence.effective_ble_category == "phone" else 2
        if (
            not self.presence.native_ble_tracking_enabled
            and not self.is_roaming_device
        ):
            return 0
        if self.is_usb_docked:
            return 1
        return 5 if self.is_wearable else 3

    @property
    def device_group(self) -> str:
        return resolve_effective_device_group(self.hass, self)

    @property
    def core_rev(self) -> str:
        raw = self.hardware_manifest.get("core_rev")
        return str(raw) if raw not in (None, "") else ""

    @property
    def firmware_protocol_rev(self) -> int | None:
        if self.is_ble_tag:
            return None
        return parse_firmware_protocol_rev(self.hardware_manifest)

    @property
    def firmware_proto_caps(self) -> int:
        if self.is_ble_tag:
            return 0
        return parse_firmware_proto_caps(self.hardware_manifest)

    @property
    def supports_icon_cache(self) -> bool:
        if self.is_ble_tag:
            return False
        bit = PROTOCOL_CAP_BITS.get("icon_cache")
        return bit is not None and bool(self.firmware_proto_caps & (1 << bit))

    @property
    def firmware_outdated(self) -> bool:
        if self.is_ble_tag:
            return False
        rev = self.firmware_protocol_rev
        return rev is not None and rev < MIN_PROTOCOL_REV

    @property
    def firmware_newer_than_integration(self) -> bool:
        if self.is_ble_tag:
            return False
        rev = self.firmware_protocol_rev
        return rev is not None and rev > SUPPORTED_PROTOCOL_REV

    @property
    def display_shape(self) -> str:
        if self.is_ble_tag:
            return ""
        hw_shape = str(self.hardware_manifest.get("shape") or "").strip().lower()
        return _DISPLAY_SHAPE_MAP.get(hw_shape, DEFAULT_DISPLAY_SHAPE)

    @property
    def list_slot_capacity(self) -> int:
        try:
            raw = self.hardware_manifest.get("slot_count")
            val = int(raw) if raw is not None else DEFAULT_LIST_SLOT_COUNT
        except (TypeError, ValueError):
            val = DEFAULT_LIST_SLOT_COUNT
        return max(1, min(_MAX_SLOT_CAPACITY, val))

    @property
    def card_slot_capacity(self) -> int:
        try:
            raw = self.hardware_manifest.get("card_slot_count")
            val = int(raw) if raw is not None else DEFAULT_CARD_SLOT_COUNT
        except (TypeError, ValueError):
            val = DEFAULT_CARD_SLOT_COUNT
        return max(1, min(_MAX_SLOT_CAPACITY, val))

    # -----------------------------------------------------------------------
    # Listeners, Tasks, Runtime Persistence & High-Traffic Orchestration
    # -----------------------------------------------------------------------

    @property
    def is_cleaned_up(self) -> bool:
        return self._cleaned_up

    @callback
    def cancel_notify_debouncer(self) -> None:
        self._notify_debouncer.async_cancel()

    @callback
    def schedule_persist_runtime_state(self, *, urgent: bool = False) -> None:
        """Schedule a change-gated `.storage/latter.runtime.<subentry_id>` write."""
        if self._cleaned_up:
            return
        self.runtime.schedule_save(
            lambda: build_persisted_snapshot(self), urgent=urgent
        )

    @callback
    def create_background_task(
        self, coro: Coroutine[Any, Any, Any], name: str
    ) -> asyncio.Task[Any]:
        """Spawn a tracked coordinator background task cancelled automatically on unload."""
        task = self.hass.async_create_task(coro, name)
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        return task

    @callback
    def cancel_background_tasks(self) -> None:
        """Cancel all tracked coordinator background tasks."""
        for task in list(self._background_tasks):
            if not task.done():
                task.cancel()
        self._background_tasks.clear()

    @callback
    def async_update_listeners(self) -> None:
        """Notify all registered Home Assistant entity & Studio listeners."""
        for update_cb in list(self._listeners):
            update_cb()

    @callback
    def async_add_listener(
        self, update_callback: Callable[[], None], _context: Any = None
    ) -> Callable[[], None]:
        """Register an entity or Studio update callback; returns an unsubscribe callable."""
        self._listeners[update_callback] = None

        @callback
        def _remove_listener() -> None:
            self._listeners.pop(update_callback, None)

        return _remove_listener

    async def _async_debounced_notify(self) -> None:
        self.async_update_listeners()
        await self.transport.async_push_dirty_proto_domains()

    @callback
    def schedule_debounced_notify(self) -> None:
        """Schedule a debounced entity/Studio listener update and dirty-domain push."""
        if self._cleaned_up:
            return
        self._notify_debouncer.async_schedule_call()

    @callback
    def invalidate_domains(
        self,
        *domains: str,
        persist: bool = False,
        immediate: bool = False,
    ) -> None:
        """Invalidate only the specified Protocol v1 domain caches and schedule a push."""
        self.domain_cache.invalidate(
            *domains, persist=persist, immediate=immediate
        )

    @callback
    def async_notify_listeners(self) -> None:
        """Invalidate domain payload caches, persist runtime state, and schedule debounced push."""
        self.domain_cache.clear_all()
        self.schedule_persist_runtime_state()
        self.schedule_debounced_notify()

    @callback
    def force_republish_all_domains(self) -> None:
        """Bump packer epoch, invalidate cached frames, and schedule a full Protocol v1 republish."""
        self.domain_cache.force_republish_all()

    async def async_flush_runtime_state(self) -> None:
        """Immediately persist runtime state to disk."""
        self.media.sync_persisted_media_position()
        await self.runtime.async_flush(build_persisted_snapshot(self))

    async def async_flush_runtime_state_if_dirty(self) -> None:
        """Flush runtime state immediately only if dirty."""
        if self.runtime.is_dirty:
            self.media.sync_persisted_media_position()
            await self.runtime.async_flush_if_dirty(
                build_persisted_snapshot(self)
            )

    @callback
    async def async_remove_runtime_store(self) -> None:
        """Close and delete `.storage/latter.runtime.<subentry_id>` when this subentry is removed."""
        await self.runtime.async_remove()

    # -----------------------------------------------------------------------
    # Concise Top-Level Delegation Entrypoints
    # -----------------------------------------------------------------------

    def update_device_config(
        self,
        merged_data: dict[str, Any],
        *,
        bump_prefs_seq: bool = True,
        preserve_group: bool = False,
        mark_applied: bool = False,
    ) -> None:
        self.prefs.update_device_config(
            merged_data,
            bump_prefs_seq=bump_prefs_seq,
            preserve_group=preserve_group,
            mark_applied=mark_applied,
        )

    async def async_mutate_device_config(
        self,
        mutator: Callable[[dict[str, Any]], dict[str, Any] | None],
        *,
        bump_prefs_seq: bool = True,
        preserve_group: bool = False,
        mark_applied: bool = False,
        apply_options: bool = False,
    ) -> bool:
        return await self.prefs.async_mutate_device_config(
            mutator,
            bump_prefs_seq=bump_prefs_seq,
            preserve_group=preserve_group,
            mark_applied=mark_applied,
            apply_options=apply_options,
        )

    async def async_update_device_prefs(
        self,
        updates: Mapping[str, Any],
        *,
        min_next_seq: int | None = None,
        force_bump: bool = False,
        boot_id: str = "",
        client_seq: int = 0,
    ) -> dict[str, Any]:
        return await self.prefs.async_update_device_prefs(
            updates,
            min_next_seq=min_next_seq,
            force_bump=force_bump,
            boot_id=boot_id,
            client_seq=client_seq,
        )

    async def async_handle_device_hello(
        self,
        boot_id: str,
        manifest_raw: Mapping[str, Any] | None = None,
        prefs_seq: int = 0,
        dirty_prefs: Mapping[str, Any] | None = None,
        client_seq: int = 0,
    ) -> None:
        await self.prefs.async_handle_device_hello(
            boot_id,
            manifest_raw,
            prefs_seq=prefs_seq,
            dirty_prefs=dirty_prefs,
            client_seq=client_seq,
        )

    async def async_handle_set_device_prefs(
        self,
        base_seq: int,
        changes_raw: Mapping[str, Any] | None = None,
        *,
        boot_id: str = "",
        client_seq: int = 0,
    ) -> None:
        await self.prefs.async_handle_set_device_prefs(
            base_seq, changes_raw, boot_id=boot_id, client_seq=client_seq
        )

    def has_structural_changes(self) -> bool:
        return self.prefs.has_structural_changes()

    def has_option_changes(self) -> bool:
        return self.prefs.has_option_changes()

    async def async_apply_options(self) -> None:
        await self.prefs.async_apply_options()

    async def async_on_global_config_updated(
        self,
        changed_keys: set[str] | None = None,
        *,
        skip_shared_feed_refresh: bool = False,
    ) -> None:
        await self.prefs.async_on_global_config_updated(
            changed_keys, skip_shared_feed_refresh=skip_shared_feed_refresh
        )

    @property
    def is_online(self) -> bool:
        return self.transport.is_online

    @property
    def radio_connected(self) -> bool:
        return self.transport.radio_connected

    def is_transport_unavailable(self) -> bool:
        return self.transport.is_transport_unavailable()

    def is_device_online(self) -> bool:
        return self.transport.is_device_online()

    def is_ble_sleep_expected(self) -> bool:
        return self.presence.is_ble_sleep_expected()

    def is_device_away(self) -> bool:
        return self.presence.is_device_away()

    def get_current_area_and_distance(self) -> tuple[str, dict[str, Any]]:
        return self.presence.get_current_area_and_distance()

    @callback
    def sync_ble_tracker(self) -> None:
        self.presence.sync_ble_tracker()

    @callback
    def async_set_active_area(
        self,
        area_id_or_name: str,
        handoff_media: bool | None = None,
        sync_device_registry: bool = False,
        ble_driven: bool = False,
    ) -> None:
        self.presence.set_active_area(
            area_id_or_name,
            handoff_media=handoff_media,
            sync_device_registry=sync_device_registry,
            ble_driven=ble_driven,
        )

    @callback
    def apply_active_speaker_change(
        self,
        new_speaker: str,
        *,
        update_last_speaker: bool = True,
        clear_transfer_hold: bool = True,
        reset_lyrics: bool = True,
        persist: bool = True,
    ) -> bool:
        return self.media.apply_active_speaker_change(
            new_speaker,
            update_last_speaker=update_last_speaker,
            clear_transfer_hold=clear_transfer_hold,
            reset_lyrics=reset_lyrics,
            persist=persist,
        )

    @callback
    def async_set_active_speaker(
        self, speaker_entity_id: str, transfer_queue: bool = True
    ) -> None:
        self.media.async_set_active_speaker(
            speaker_entity_id, transfer_queue=transfer_queue
        )

    @callback
    def rebind_speaker_listener(self) -> None:
        self.media.rebind_speaker_listener()

    async def async_execute_media_command(
        self,
        command: str,
        speaker: str | None = None,
        seek_position: float | None = None,
        media_id: str | None = None,
        media_type: str | None = None,
        enqueue: str | None = None,
        group_members: list[str] | str | None = None,
        *,
        radio_mode: bool = False,
        queue_item_id: str | None = None,
        pos_shift: int | str | None = None,
    ) -> None:
        await self.media.async_execute_media_command(
            command,
            speaker,
            seek_position,
            media_id,
            media_type,
            enqueue,
            group_members,
            radio_mode=radio_mode,
            queue_item_id=queue_item_id,
            pos_shift=pos_shift,
        )

    async def async_send_device_command(
        self, command: str, *, raise_if_offline: bool = False
    ) -> bool:
        return await self.transport.async_send_device_command(
            command, raise_if_offline=raise_if_offline
        )

    async def async_set_screen_light(
        self, *, turn_on: bool, brightness_pct: int | None = None
    ) -> None:
        await self.prefs.async_set_screen_light(
            turn_on=turn_on, brightness_pct=brightness_pct
        )

    async def async_set_screensaver(self, active: bool) -> None:
        await self.prefs.async_set_screensaver(active)

    async def async_dismiss_alert(self) -> None:
        await self.intercom.async_dismiss_alert()

    @callback
    def async_dispatch_notification(
        self,
        title: str,
        message: str,
        priority: str = "normal",
        duration: int = _DEFAULT_ALERT_DURATION_S,
        chime: bool = True,
        camera_entity: str | None = None,
    ) -> None:
        self.intercom.async_dispatch_notification(
            title,
            message,
            priority=priority,
            duration=duration,
            chime=chime,
            camera_entity=camera_entity,
        )

    @callback
    def async_sync_ha_device_name(self) -> bool:
        return sync_ha_device_name(self)

    @callback
    def async_on_ha_entity_renamed(
        self,
        old_entity_id: str,
        new_entity_id: str,
        entity_device_id: str | None = None,
    ) -> bool:
        return on_ha_entity_renamed(
            self, old_entity_id, new_entity_id, entity_device_id
        )

    @callback
    def async_sync_ha_device_areas(self) -> None:
        sync_ha_device_areas(self)

    @callback
    def async_on_ha_device_area_updated(
        self, updated_device_id: str, new_area_id: str
    ) -> None:
        on_ha_device_area_updated(self, updated_device_id, new_area_id)

    @callback
    def apply_calendar_snapshot(
        self, records: list[dict[str, Any]], raw_rows: list[dict[str, Any]]
    ) -> None:
        self.domain_cache.apply_calendar_snapshot(records, raw_rows)

    async def async_refresh_calendar_agenda(
        self, days: int = 30, *, exclude_subentry_id: str | None = None
    ) -> None:
        await self.domain_cache.async_refresh_calendar_agenda(
            days=days, exclude_subentry_id=exclude_subentry_id
        )

    @callback
    def apply_weather_snapshot(
        self,
        weather_ent: str | None,
        snap: tuple[list[dict[str, Any]], dict[str, Any]] | None,
    ) -> None:
        self.domain_cache.apply_weather_snapshot(weather_ent, snap)

    async def async_refresh_weather_forecast(self) -> None:
        await self.domain_cache.async_refresh_weather_forecast()

    # -----------------------------------------------------------------------
    # Startup, Listener Binding & Teardown
    # -----------------------------------------------------------------------

    async def _async_sync_startup_feeds(self) -> None:
        if (sys_obj := get_latter_system(self.hass)) is not None:
            sys_obj.bind_feed_listeners()
            if sys_obj.weather_loaded:
                self.domain_cache.apply_weather_snapshot(
                    sys_obj.weather_entity, sys_obj.weather_snapshot
                )
            else:
                await sys_obj.async_refresh_weather_forecast(coalesce=True)
            if sys_obj.calendar_loaded:
                self.domain_cache.apply_calendar_snapshot(
                    sys_obj.calendar_records, sys_obj.calendar_raw_rows
                )
            else:
                await sys_obj.async_refresh_calendar_agenda(coalesce=True)
            return
        await self.domain_cache.async_refresh_weather_forecast()
        await self.domain_cache.async_refresh_calendar_agenda()

    @callback
    def bind_all_listeners(self) -> None:
        """Bind all speaker, Area, doorbell, wallpaper, and screensaver listeners."""
        if self.is_ble_tag:
            return
        bind_coordinator_speaker_listener(self)
        bind_coordinator_area_listeners(self)
        bind_coordinator_doorbell_listener(self)
        self.visuals.bind_wallpaper_cycle_timer()
        self.visuals.bind_screensaver_cycle_timer()

    async def async_setup(self) -> None:
        """Load persisted runtime state, bind listeners, and seed Protocol v1 domains."""
        self.transport.ensure_rpc_receiver()
        await self.transport.url_signer.async_prime_lan_base_url()
        apply_stored_runtime(self, await self.runtime.async_load())
        self.transport.refresh_pin_session_key()
        sync_outdated_firmware_issue(self)
        reconcile_capability_entities(self)
        self.prefs.structural_snapshot = self.prefs.capture_structural_snapshot()
        self.runtime.seed_snapshot(build_persisted_snapshot(self))
        init_startup_speaker_and_area(self)
        sync_ha_device_areas(self)
        self.media.refresh_remote_session_pinning()
        self.bind_all_listeners()
        self.presence.sync_ble_tracker()
        if not self.is_ble_tag:
            if self.transport.rpc_receiver is not None:
                self.transport.rpc_receiver.start()
            await self._async_sync_startup_feeds()
        self.prefs.applied_options_snapshot = (
            self.prefs.capture_options_snapshot()
        )
        async_audit_coordinator_health(self.hass, self)

    def async_cleanup(self) -> None:
        """Cancel all debouncers, background tasks, and collaborator listeners."""
        self._cleaned_up = True
        self.runtime.close()
        self._notify_debouncer.async_cancel()
        self.cancel_background_tasks()
        self.invalidate_bound_entity_cache()
        if (dd := peek_domain_data(self.hass)) is not None:
            dd.slot_push_failures.pop(self.subentry_id, None)
            dd.slot_push_last_warn.pop(self.subentry_id, None)
            if not self.is_ble_tag:
                cam_hub = dd.camera_hub
                revoke_dev = getattr(cam_hub, "revoke_device_streams", None)
                if callable(revoke_dev):
                    revoke_dev(self.subentry_id)
                site = dd.sites.get(self.site_id)
                call_hub = getattr(site, "call_hub", None)
                if (
                    call_hub is not None
                    and hasattr(call_hub, "has_active_call")
                    and call_hub.has_active_call(self.subentry_id)
                ):
                    self.hass.async_create_task(
                        call_hub.async_handle_device_disconnect(self.subentry_id),
                        f"latter_cleanup_intercom_{self.device_slug}",
                    )
        self.transport.cleanup()
        self.intercom.cleanup()
        self.media.cleanup()
        self.presence.cleanup()
        self.visuals.cleanup()


def match_coordinator_target(
    hass: HomeAssistant,
    coords: Sequence[LatterCoordinator],
    target: str | None,
) -> LatterCoordinator | None:
    """Match a loaded `LatterCoordinator` by `subentry_id`, Latter or ESPHome `device_id`, or exact slug."""
    if not coords:
        return None
    if not target or not str(target).strip():
        return coords[0] if len(coords) == 1 else None
    raw = str(target).strip()
    norm = normalize_device_slug(raw)
    target_dev = dr.async_get(hass).async_get(raw)
    for coord in coords:
        if (
            coord.subentry_id == raw
            or coord.device_slug == norm
            or (coord.esphome_device_id and coord.esphome_device_id == raw)
        ):
            return coord
        if isinstance(target_dev, dr.DeviceEntry):
            mac = coord.device_mac
            if (DOMAIN, coord.subentry_id) in target_dev.identifiers or (
                mac and (DOMAIN, dr.format_mac(mac)) in target_dev.identifiers
            ):
                return coord
            if (
                target_dev.via_device_id
                and coord.esphome_device_id
                and target_dev.via_device_id == coord.esphome_device_id
            ):
                return coord
    return None


def resolve_coordinator(
    hass: HomeAssistant, target: str | None = None
) -> LatterCoordinator | None:
    """Resolve a loaded `LatterCoordinator` by `subentry_id`, `device_id`, or exact slug."""
    coords: list[LatterCoordinator] = list(iter_coordinators(hass))
    return match_coordinator_target(hass, coords, target)


__all__ = [
    "LatterCoordinator",
    "esphome_runtime_entry_data",
    "match_coordinator_target",
    "resolve_coordinator",
]
