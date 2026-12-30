"""Unified push `LatterCoordinator` orchestrator for one Latter Device or BLE Tag."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from ..areas.curation import find_area_media_entities
from ..areas.registry import resolve_active_area_entry
from ..areas.sync import sync_esphome_device_area
from ..areas.telemetry import (
    bind_coordinator_area_listeners,
    build_area_telemetry_payload,
    build_cameras_catalog_payload,
    build_cameras_live_payload,
    build_device_media_urls_payload,
    build_device_runtime_config_payload,
    build_home_hub_catalog_payload,
    build_home_hub_live_payload,
)
from ..const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_ALARM_ENTITIES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_CLIMATE_CONFIG,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_FUSION_CONFIG,
    CONF_AREA_HANDOFF,
    CONF_AREA_ILLUMINANCE_CONFIG,
    CONF_AREA_PINNED_ENTITIES,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_ATTENUATION,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_AWAY_TIMEOUT_S,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_CATEGORY,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_MAX_RADIUS_M,
    CONF_BLE_MAX_VELOCITY_MPS,
    CONF_BLE_REF_POWER,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BROADCAST_PHRASES,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_BROADCAST_SPEAKERS,
    CONF_CALENDAR_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_CUSTOM_COLORS,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_DEVICE_SLUG,
    CONF_DO_NOT_DISTURB,
    CONF_DOCK_ITEMS,
    CONF_DOORBELL_NOISE_REDUCTION,
    CONF_DOORBELL_REPLY_PHRASES,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GAMES_ITEMS,
    CONF_GARAGE_ENTITIES,
    CONF_HOME_CATEGORIES,
    CONF_IGNORED_DISCOVERED_DEVICES,
    CONF_LOCK_ENTITIES,
    CONF_MA_PLAYER_ENTITY,
    CONF_NATIVE_BLE_TRACKING,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_REMOTE_GROUPS,
    CONF_REMOTES_LIST,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_IDS,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_SITE_ID,
    CONF_SYNC_DEVICE_AREA,
    CONF_SYSTEM_BLE_UUID,
    CONF_THERMOSTAT_ENTITIES,
    CONF_TOOLS_ITEMS,
    CONF_TTS_ENTITY,
    CONF_VACUUM_ENTITIES,
    CONF_VOLUME_OVERRIDES,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_FAVORITES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    CONF_WEATHER_ENTITY,
    CONF_WORLD_CLOCKS,
    DEFAULT_ACTIVITY_CARD,
    DEFAULT_ACTIVITY_SOURCES,
    DEFAULT_AREA_CATEGORIES,
    DEFAULT_AREA_FOLLOW_DWELL_S,
    DEFAULT_AREA_HANDOFF,
    DEFAULT_ART_SIZE,
    DEFAULT_BLE_ATTENUATION,
    DEFAULT_BLE_AUTO_SWITCH,
    DEFAULT_BLE_AWAY_TIMEOUT_S,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_BLE_CATEGORY,
    DEFAULT_BLE_MAX_RADIUS_M,
    DEFAULT_BLE_MAX_VELOCITY_MPS,
    DEFAULT_BROADCAST_PHRASES,
    DEFAULT_CARD_SLOT_COUNT,
    DEFAULT_DEVICE_REMOTE_GROUP,
    DEFAULT_DISPLAY_SHAPE,
    DEFAULT_DOORBELL_NOISE_REDUCTION,
    DEFAULT_DOORBELL_REPLY_PHRASES,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES,
    DEFAULT_LIST_SLOT_COUNT,
    DEFAULT_NATIVE_BLE_TRACKING,
    DEFAULT_SCREENSAVER_CYCLE_MINUTES,
    DEFAULT_SCREENSAVER_PHOTO_COLLECTION,
    DEFAULT_SCREENSAVER_PHOTO_MODE,
    DEFAULT_SCREENSAVER_SHUFFLE,
    DEFAULT_SECURITY_PIN_POLICY,
    DEFAULT_SITE_ID,
    DEFAULT_SYNC_DEVICE_AREA,
    DEFAULT_TOOLS_ITEMS,
    DEFAULT_WALLPAPER_COLLECTION,
    DEFAULT_WALLPAPER_CYCLE_MINUTES,
    DEFAULT_WALLPAPER_MODE,
    DOMAIN,
    EVENT_LATTER,
    GLOBAL_CONFIG_KEYS,
    INTEGRATION_VERSION,
    MIN_PROTOCOL_REV,
    PROTOCOL_CAP_BITS,
    SUBENTRY_BLE_TAG,
    SUPPORTED_PROTOCOL_REV,
    WALLPAPER_MAX_DIM,
    derive_device_beacon_uuid,
    normalize_device_slug,
    normalize_noise_reduction,
)
from ..doorbell import (
    async_reset_doorbell_session,
    bind_coordinator_doorbell_listener,
)
from ..feeds import (
    apply_coordinator_calendar_snapshot,
    apply_coordinator_weather_snapshot,
    async_refresh_coordinator_calendar,
    async_refresh_coordinator_weather,
    build_calendar_agenda_payload,
    init_weather_attributes,
)
from ..groups.device_groups import resolve_effective_device_group
from ..http.signing import UrlSigner
from ..hub_registry import (
    get_area_state_index,
    get_latter_system,
    iter_coordinators,
    peek_domain_data,
    peek_global_config,
)
from ..identity import (
    device_entities,
    esphome_config_entry_for_device,
    esphome_service,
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
    resolve_esphome_noise_psk,
)
from ..media.linking import resolve_esphome_local_speaker, resolve_ma_counterpart_entity
from ..media.playback import (
    bind_coordinator_speaker_listener,
    enforce_local_speaker_if_remote_idle,
    execute_coordinator_media_command,
    set_coordinator_active_speaker,
)
from ..media.state_payload import build_active_media_payload
from ..presence.ble_discovery import classify_ble_target_category
from ..presence.ble_fabric import get_ble_fabric
from ..presence.ble_math import (
    BLE_ATTEN_MAX,
    BLE_ATTEN_MIN,
    BLE_AWAY_MAX_S,
    BLE_AWAY_MIN_S,
    BLE_RADIUS_MAX_M,
    BLE_RADIUS_MIN_M,
    BLE_REF_MAX_DBM,
    BLE_REF_MIN_DBM,
    BLE_VEL_MAX_MPS,
    BLE_VEL_MIN_MPS,
    DWELL_MAX_S,
    DWELL_MIN_S,
    normalize_ble_scanner_offsets,
)
from ..presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
    normalize_uuid_hex,
)
from ..presence.ble_tracker import LatterNativeBleTracker
from ..protocol_codec import (
    BROADCAST_PHRASE_MAX_LEN,
    BROADCAST_PHRASES_MAX_RECORDS,
    CAMERAS_MAX_RECORDS,
    DOORBELL_REPLY_PHRASE_MAX_LEN,
    DOORBELL_REPLY_PHRASES_MAX_RECORDS,
    GARAGES_MAX_RECORDS,
    LOCKS_MAX_RECORDS,
    REMOTE_MAX_RECORDS,
    THERMOSTATS_MAX_RECORDS,
    VACUUMS_MAX_RECORDS,
    DomainPayloadPacker,
)
from ..protocol_policy import (
    PinLockoutTracker,
    derive_pin_session_key,
    effective_security_pin_policy,
    normalize_security_pin_policy,
)
from ..protocol_specs import (
    DEVICE_PREF_KEYS,
    MAX_GRID_COLS,
    MAX_GRID_ROWS,
    PROTOCOL_LIMITS,
    STUDIO_LIMITS,
    normalize_activity_sources,
    normalize_area_categories,
    normalize_dock_items,
    normalize_games_items,
    normalize_home_categories,
    normalize_pinned_items,
    normalize_pinned_page_titles,
    normalize_tools_items,
    resolve_device_pref_value,
    tile_grid_dims_for_screen,
)
from ..remotes import (
    build_remote_catalog_payload,
    build_remote_live_payload,
    resolve_effective_remote_entities,
    resolve_remote_slot_pair,
)
from ..repairs import async_audit_coordinator_health
from ..repairs_keys import (
    parse_firmware_proto_caps,
    parse_firmware_protocol_rev,
)
from .area_follow import LatterAreaFollowController
from .ble_presence import (
    apply_ble_and_area_option_changes as apply_coordinator_ble_and_area_options,
    clear_active_area as clear_coordinator_active_area,
    get_current_area_and_distance as get_coordinator_area_and_distance,
    normalize_ble_area_signatures,
    on_native_ble_area_detected as on_coordinator_ble_area_detected,
    parse_bounded_float,
    parse_bounded_int,
    parse_opt_bounded_float,
    parse_opt_bounded_int,
    set_active_area as set_coordinator_active_area,
    sync_ble_tracker as sync_coordinator_ble_tracker,
)
from .device_sync import (
    capability_fingerprint,
    finalize_ha_device_name_sync,
    find_latter_device_entry,
    heal_renamed_local_speaker,
    on_ha_device_area_updated,
    on_ha_entity_renamed,
    reconcile_capability_entities as reconcile_coordinator_capability_entities,
    resolve_live_esphome_device_name,
    sync_ha_device_areas,
)
from .hello_prefs import (
    apply_device_telemetry_update,
    apply_display_state_update,
    async_handle_device_hello as async_handle_coordinator_device_hello,
    async_handle_set_device_prefs as async_handle_coordinator_set_device_prefs,
    async_update_device_prefs as async_update_coordinator_device_prefs,
    compute_changed_pref_keys,
    merge_hello_device_prefs,
    sync_outdated_firmware_issue,
)
from .protocol_transport import (
    async_push_beacon_uuid as async_push_coordinator_beacon_uuid,
    async_push_calendar_window as async_push_coordinator_calendar_window,
    async_push_dirty_proto_domains as async_push_coordinator_dirty_proto_domains,
    async_push_non_core_icons as async_push_coordinator_non_core_icons,
    build_device_prefs_payload,
    build_shortcuts_payload,
    repack_cached_weather_domain,
)
from .runtime import (
    LatterDeviceRuntime,
    apply_stored_runtime,
    build_persisted_snapshot,
    get_rpc_receiver_factory,
)
from .timer_sync import (
    async_cancel_all_bound_timers,
    async_execute_timer_action,
)
from .visuals import (
    bind_screensaver_cycle_timer as bind_coordinator_screensaver_timer,
    bind_wallpaper_cycle_timer as bind_coordinator_wallpaper_timer,
    build_screensaver_photo_url as build_coordinator_screensaver_photo_url,
    build_wallpaper_url as build_coordinator_wallpaper_url,
    ensure_active_screensaver_photo as ensure_coordinator_screensaver_photo,
    ensure_active_wallpaper_for_rotation as ensure_coordinator_wallpaper,
    reconcile_visuals_on_options_change,
    resolve_active_screensaver_photo_source,
    resolve_active_wallpaper_source,
    resolve_screensaver_photo_pool as resolve_coordinator_screensaver_pool,
    resolve_wallpaper_rotation_pool as resolve_coordinator_wallpaper_pool,
)

_LOGGER = logging.getLogger(__name__)

_UNSET: Any = object()
_MAC_COLON_LEN = 17
_MAC_COLON_COUNT = 5
_HEX_COLOR_LEN = 7
_MIN_MEDIA_DIM = 64
_MAX_MEDIA_DIM = 1920
_MAX_SLOT_CAPACITY = 20
_MIN_ALERT_DURATION_S = PROTOCOL_LIMITS["notify_duration_min_s"]
_MAX_ALERT_DURATION_S = PROTOCOL_LIMITS["notify_duration_max_s"]
_DEFAULT_ALERT_DURATION_S = PROTOCOL_LIMITS["notify_duration_default_s"]
_SYSTEM_CAMERAS_MAX = int(STUDIO_LIMITS["system_cameras_max"])
_SYSTEM_REMOTES_MAX = int(STUDIO_LIMITS["system_remotes_max"])
_REMOTE_GROUPS_MAX = int(STUDIO_LIMITS["remote_groups_max"])
_VOLUME_OVERRIDES_MAX = int(STUDIO_LIMITS["volume_overrides_max"])
_BROADCAST_SPEAKERS_MAX = int(STUDIO_LIMITS["broadcast_speakers_max"])
_SCREENSAVER_GRID_MAX = PROTOCOL_LIMITS["screensaver_camera_grid_max"]
_PERSISTED_MATCHED_BLE_MAX = int(STUDIO_LIMITS["persisted_matched_ble_addresses_max"])
_DISPLAY_SHAPE_MAP: dict[str, str] = {
    "circle": "circle",
    "square": "square",
    "rect": "square",
    "rectangle": "square",
}


def esphome_runtime_entry_data(
    hass: HomeAssistant, esphome_device_id: str | None
) -> tuple[bool | None, Any]:
    """Return `(available, runtime_data)` from the bound ESPHome `ConfigEntry`, or `(None, None)`."""
    if not esphome_device_id:
        return None, None
    ce = esphome_config_entry_for_device(hass, esphome_device_id)
    rt = getattr(ce, "runtime_data", None) if ce is not None else None
    avail = getattr(rt, "available", None) if rt is not None else None
    if isinstance(avail, bool):
        return avail, rt
    return None, None


def _normalize_hmac_secret(raw: bytes | str) -> bytes:
    if isinstance(raw, bytes):
        return raw
    clean = str(raw).strip()
    try:
        return bytes.fromhex(clean)
    except ValueError:
        return clean.encode("utf-8")


class _TaskReentrantLock:
    """Asyncio lock re-entrant within the same `asyncio.Task`, mutually exclusive across tasks."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._owner: asyncio.Task[Any] | None = None
        self._depth: int = 0

    def locked(self) -> bool:
        return self._lock.locked()

    async def acquire(self) -> bool:
        cur_task = asyncio.current_task()
        if cur_task is not None and self._owner is cur_task:
            self._depth += 1
            return True
        await self._lock.acquire()
        self._owner = cur_task
        self._depth = 1
        return True

    def release(self) -> None:
        self._depth -= 1
        if self._depth <= 0:
            self._depth = 0
            self._owner = None
            self._lock.release()

    async def __aenter__(self) -> None:
        await self.acquire()

    async def __aexit__(self, _exc_type: Any, _exc: Any, _tb: Any) -> None:
        self.release()


_PRESENCE_OPTION_KEYS: tuple[str, ...] = (
    CONF_NATIVE_BLE_TRACKING,
    CONF_BLE_AUTO_SWITCH,
    CONF_SYNC_DEVICE_AREA,
    CONF_DEFAULT_AREA,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BLE_CATEGORY,
    CONF_BLE_REF_POWER,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_AREA_FOLLOW_DWELL_S,
)

_PRESENCE_OPTION_KEY_SET: frozenset[str] = frozenset(_PRESENCE_OPTION_KEYS)

_GLOBAL_BLE_SPATIAL_KEYS: frozenset[str] = frozenset(
    {
        CONF_BLE_SCANNER_OFFSETS,
        CONF_BLE_AREA_SIGNATURES,
        CONF_BLE_ATTENUATION,
        CONF_BLE_MAX_RADIUS_M,
        CONF_BLE_MAX_VELOCITY_MPS,
        CONF_BLE_AWAY_TIMEOUT_S,
    }
)
_GLOBAL_SPEAKER_LISTENER_KEYS: frozenset[str] = frozenset({CONF_VOLUME_OVERRIDES})
_GLOBAL_AREA_LISTENER_KEYS: frozenset[str] = frozenset(
    {
        CONF_ALARM_ENTITIES,
        CONF_THERMOSTAT_ENTITIES,
        CONF_LOCK_ENTITIES,
        CONF_GARAGE_ENTITIES,
        CONF_VACUUM_ENTITIES,
        CONF_REMOTES_LIST,
        CONF_REMOTE_GROUPS,
        CONF_VOLUME_OVERRIDES,
        CONF_AREA_ILLUMINANCE_CONFIG,
        CONF_AREA_CLIMATE_CONFIG,
    }
)
_GLOBAL_DOORBELL_LISTENER_KEYS: frozenset[str] = frozenset(
    {CONF_CAMERA_ENTITIES, CONF_CAMERA_CONFIGS, CONF_VOLUME_OVERRIDES}
)
_GLOBAL_REMOTE_DOMAIN_KEYS: frozenset[str] = frozenset(
    {CONF_REMOTES_LIST, CONF_REMOTE_GROUPS, CONF_VOLUME_OVERRIDES}
)
_GLOBAL_AREA_TELEMETRY_KEYS: frozenset[str] = frozenset(
    {
        CONF_AREA_ILLUMINANCE_CONFIG,
        CONF_AREA_CLIMATE_CONFIG,
        CONF_AREA_PINNED_ENTITIES,
    }
)
_GLOBAL_RUNTIME_CONFIG_KEYS: frozenset[str] = frozenset(
    {
        CONF_SECURITY_PIN_HASH,
        CONF_ALARM_ENTITIES,
        CONF_THERMOSTAT_ENTITIES,
        CONF_LOCK_ENTITIES,
        CONF_GARAGE_ENTITIES,
        CONF_VACUUM_ENTITIES,
        CONF_BROADCAST_SPEAKERS,
    }
)
_GLOBAL_HOME_HUB_DOMAIN_KEYS: frozenset[str] = frozenset(
    {
        CONF_ALARM_ENTITIES,
        CONF_THERMOSTAT_ENTITIES,
        CONF_LOCK_ENTITIES,
        CONF_GARAGE_ENTITIES,
        CONF_VACUUM_ENTITIES,
        CONF_BROADCAST_SPEAKERS,
        CONF_BROADCAST_PHRASES,
    }
)
_GLOBAL_CAMERAS_DOMAIN_KEYS: frozenset[str] = frozenset(
    {
        CONF_CAMERA_ENTITIES,
        CONF_CAMERA_CONFIGS,
        CONF_DOORBELL_REPLY_PHRASES,
        CONF_DOORBELL_NOISE_REDUCTION,
        CONF_VOLUME_OVERRIDES,
    }
)
_GLOBAL_PREFS_DOMAIN_KEYS: frozenset[str] = frozenset(
    {CONF_CUSTOM_COLORS, CONF_SECURITY_PIN_HASH}
)
_GLOBAL_NOOP_COORDINATOR_KEYS: frozenset[str] = frozenset(
    {CONF_IGNORED_DISCOVERED_DEVICES, CONF_AREA_FUSION_CONFIG, CONF_TTS_ENTITY}
)

_DEV_WALLPAPER_KEYS: frozenset[str] = frozenset(
    {
        CONF_WALLPAPER_MODE,
        CONF_WALLPAPER_SOURCE,
        CONF_WALLPAPER_COLLECTION,
        CONF_WALLPAPER_FAVORITES,
        CONF_WALLPAPER_CYCLE_MINUTES,
    }
)
_DEV_SCREENSAVER_PHOTO_KEYS: frozenset[str] = frozenset(
    {
        CONF_SCREENSAVER_PHOTO_MODE,
        CONF_SCREENSAVER_PHOTO_SOURCE,
        CONF_SCREENSAVER_PHOTO_COLLECTION,
        CONF_SCREENSAVER_PHOTO_IDS,
        CONF_SCREENSAVER_CYCLE_MINUTES,
        CONF_SCREENSAVER_SHUFFLE,
        "screensaver_mode",
        "screensaver_style",
    }
)
_DEV_SCREENSAVER_CAMERA_KEYS: frozenset[str] = frozenset(
    {
        CONF_SCREENSAVER_CAMERA_ENTITY,
        CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    }
)
_DEV_SCREENSAVER_KEYS: frozenset[str] = (
    _DEV_SCREENSAVER_PHOTO_KEYS | _DEV_SCREENSAVER_CAMERA_KEYS
)
_DEV_SPEAKER_KEYS: frozenset[str] = frozenset(
    {CONF_DEFAULT_SPEAKER, CONF_MA_PLAYER_ENTITY}
)
_DEV_AREA_LISTENER_KEYS: frozenset[str] = frozenset(
    {
        CONF_DEFAULT_AREA,
        CONF_NATIVE_BLE_TRACKING,
        CONF_DOCK_ITEMS,
        CONF_PINNED_ITEMS,
        CONF_DEVICE_REMOTE_GROUP,
    }
)
_DEV_DOORBELL_KEYS: frozenset[str] = frozenset(
    {
        CONF_CAMERA_VISIBLE_ENTITIES,
        CONF_CAMERA_CAROUSEL_ENTITIES,
        CONF_CAMERA_PINNED_ENTITY,
        CONF_DOORBELL_NOISE_REDUCTION,
    }
)
_DEV_TRANSPORT_KEYS: frozenset[str] = frozenset(
    {CONF_ESPHOME_DEVICE_ID, CONF_DEVICE_SLUG}
)
_DEV_SHORTCUTS_DOMAIN_KEYS: frozenset[str] = frozenset(
    {CONF_DOCK_ITEMS, CONF_PINNED_ITEMS, CONF_PINNED_PAGE_TITLES}
)
_DEV_REMOTE_DOMAIN_KEYS: frozenset[str] = frozenset(
    {CONF_DEVICE_REMOTE_GROUP, CONF_DEFAULT_AREA, CONF_NATIVE_BLE_TRACKING}
)
_DEV_MEDIA_DOMAIN_KEYS: frozenset[str] = frozenset(
    {
        CONF_DEFAULT_SPEAKER,
        CONF_MA_PLAYER_ENTITY,
        CONF_AREA_HANDOFF,
        "album_art_style",
        "music_overlay_style",
        "music_auto_open",
        "music_default_tab",
        "volume_step_size",
    }
)
_DEV_AREA_TELEMETRY_KEYS: frozenset[str] = frozenset(
    {
        CONF_DEFAULT_AREA,
        CONF_NATIVE_BLE_TRACKING,
        CONF_AREA_CATEGORIES,
    }
)
_DEV_MEDIA_URL_KEYS: frozenset[str] = _DEV_WALLPAPER_KEYS | _DEV_SCREENSAVER_PHOTO_KEYS
_DEV_RUNTIME_CONFIG_KEYS: frozenset[str] = frozenset(
    {
        CONF_SITE_ID,
        CONF_ACTIVITY_CARD,
        CONF_ACTIVITY_SOURCES,
        CONF_SECURITY_PIN_POLICY,
        CONF_SECURITY_PIN_HASH,
        CONF_HOME_CATEGORIES,
        CONF_BROADCAST_SPEAKER_ENTITIES,
        CONF_WORLD_CLOCKS,
    }
)
_DEV_AREA_DOMAIN_KEYS: frozenset[str] = (
    _DEV_AREA_TELEMETRY_KEYS | _DEV_MEDIA_URL_KEYS | _DEV_RUNTIME_CONFIG_KEYS
)
_DEV_HOME_HUB_DOMAIN_KEYS: frozenset[str] = frozenset(
    {
        CONF_HOME_CATEGORIES,
        CONF_BROADCAST_SPEAKER_ENTITIES,
    }
)
_DEV_CAMERAS_DOMAIN_KEYS: frozenset[str] = (
    _DEV_DOORBELL_KEYS | _DEV_SCREENSAVER_CAMERA_KEYS
)
_DEV_PREFS_DOMAIN_KEYS: frozenset[str] = frozenset(DEVICE_PREF_KEYS) | frozenset(
    {
        CONF_DEVICE_CUSTOM_COLOR,
        CONF_NATIVE_BLE_TRACKING,
        CONF_DEVICE_GROUP,
        CONF_DO_NOT_DISTURB,
    }
)
_DEV_KNOWN_OPTION_KEYS: frozenset[str] = (
    _PRESENCE_OPTION_KEY_SET
    | _DEV_WALLPAPER_KEYS
    | _DEV_SCREENSAVER_KEYS
    | _DEV_SPEAKER_KEYS
    | _DEV_AREA_LISTENER_KEYS
    | _DEV_DOORBELL_KEYS
    | _DEV_TRANSPORT_KEYS
    | _DEV_SHORTCUTS_DOMAIN_KEYS
    | _DEV_REMOTE_DOMAIN_KEYS
    | _DEV_MEDIA_DOMAIN_KEYS
    | _DEV_AREA_DOMAIN_KEYS
    | _DEV_HOME_HUB_DOMAIN_KEYS
    | _DEV_CAMERAS_DOMAIN_KEYS
    | _DEV_PREFS_DOMAIN_KEYS
    | frozenset({CONF_SITE_ID})
)


def _diff_option_data_keys(
    prev_snap: Mapping[str, Any], new_snap: Mapping[str, Any]
) -> set[str] | None:
    """Return changed option keys between `prev_snap` and `new_snap`, or `None` if incomparable."""
    prev_data = prev_snap.get("data")
    new_data = new_snap.get("data")
    if not isinstance(prev_data, Mapping) or not isinstance(new_data, Mapping):
        return None
    return {
        k
        for k in (set(prev_data) | set(new_data))
        if prev_data.get(k) != new_data.get(k)
    }


def _compute_device_dirty_domains(changed_keys: set[str]) -> tuple[str, ...]:
    """Map changed Device subentry option keys to affected Protocol v1 domains."""
    dirty: list[str] = []
    if changed_keys & _DEV_PREFS_DOMAIN_KEYS:
        dirty.append("device_prefs")
    if changed_keys & _DEV_AREA_TELEMETRY_KEYS:
        dirty.append("area_telemetry")
    if changed_keys & _DEV_MEDIA_URL_KEYS:
        dirty.append("device_media_urls")
    if changed_keys & _DEV_RUNTIME_CONFIG_KEYS:
        dirty.append("device_runtime_config")
    if changed_keys & _DEV_HOME_HUB_DOMAIN_KEYS:
        dirty.extend(("home_hub_catalog", "home_hub_live"))
    if changed_keys & _DEV_CAMERAS_DOMAIN_KEYS:
        dirty.extend(("cameras_catalog", "cameras_live"))
    if changed_keys & _DEV_MEDIA_DOMAIN_KEYS:
        dirty.append("active_media")
    if changed_keys & _DEV_REMOTE_DOMAIN_KEYS:
        dirty.extend(("remote_catalog", "remote_live"))
    if changed_keys & _DEV_SHORTCUTS_DOMAIN_KEYS:
        dirty.append("shortcuts")
    return tuple(dict.fromkeys(dirty))


def _compute_global_dirty_domains(changed_keys: set[str]) -> tuple[str, ...]:
    """Map changed System config keys to affected Protocol v1 domains."""
    dirty: list[str] = []
    if changed_keys & _GLOBAL_PREFS_DOMAIN_KEYS:
        dirty.append("device_prefs")
    if changed_keys & _GLOBAL_AREA_TELEMETRY_KEYS:
        dirty.append("area_telemetry")
    if changed_keys & _GLOBAL_RUNTIME_CONFIG_KEYS:
        dirty.append("device_runtime_config")
    if changed_keys & _GLOBAL_HOME_HUB_DOMAIN_KEYS:
        dirty.extend(("home_hub_catalog", "home_hub_live"))
    if changed_keys & _GLOBAL_CAMERAS_DOMAIN_KEYS:
        dirty.extend(("cameras_catalog", "cameras_live"))
    if changed_keys & _GLOBAL_SPEAKER_LISTENER_KEYS:
        dirty.append("active_media")
    if changed_keys & _GLOBAL_REMOTE_DOMAIN_KEYS:
        dirty.extend(("remote_catalog", "remote_live"))
    return tuple(dict.fromkeys(dirty))


def _presence_options_changed(
    prev_snap: Mapping[str, Any], new_snap: Mapping[str, Any]
) -> bool:
    """Return True when title or presence/BLE/Area subentry options changed."""
    if prev_snap.get("title") != new_snap.get("title"):
        return True
    prev_data = prev_snap.get("data")
    new_data = new_snap.get("data")
    if not isinstance(prev_data, Mapping) or not isinstance(new_data, Mapping):
        return True
    return any(prev_data.get(k) != new_data.get(k) for k in _PRESENCE_OPTION_KEYS)


class LatterCoordinator:
    """Pure push coordinator managing Protocol v1 domains, BLE presence, media, and Area state."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        hmac_secret: bytes | str,
        subentry: ConfigSubentry,
    ) -> None:
        """Initialize the push `LatterCoordinator` for one Device or BLE Tag subentry."""
        secret_bytes = _normalize_hmac_secret(hmac_secret)
        self.hass = hass
        self.entry = entry
        self.subentry = subentry
        self.subentry_id = subentry.subentry_id
        self._listeners: dict[Callable[[], None], None] = {}
        self._background_tasks: set[asyncio.Task[Any]] = set()
        self.config_lock = _TaskReentrantLock()
        self._proto_push_lock = asyncio.Lock()
        self._slots_push_lock = asyncio.Lock()
        self._lyrics_push_lock = asyncio.Lock()
        self._cal_view_push_lock = asyncio.Lock()
        self._slots_push_seq: int = 0
        self._lyrics_push_seq: int = 0
        self._cal_view_push_seq: int = 0
        self._acked_boot_id: int = 0
        self._acked_client_seq: int = 0
        self.device_config_rev = 1
        self._runtime = LatterDeviceRuntime(hass, self.subentry_id)
        self._url_signer = UrlSigner(hass, self.subentry_id, secret_bytes)
        self._packer = DomainPayloadPacker()
        self._area_follow = LatterAreaFollowController(hass)
        self._cached_esphome_device_id: str | None = None
        self._bound_entities_cache: dict[str, tuple[er.RegistryEntry, ...]] | None = None
        self._bound_entities_cache_key: tuple[str, int] | None = None
        self._notify_debouncer: Debouncer[Coroutine[Any, Any, None]] = Debouncer(
            hass,
            _LOGGER,
            cooldown=0.2,
            immediate=False,
            function=self._async_debounced_notify,
        )
        rpc_factory = get_rpc_receiver_factory()
        self._rpc_receiver: Any = (
            rpc_factory(hass, self) if rpc_factory is not None else None
        )
        self._init_caches_and_timers()
        self._init_telemetry_and_ble()
        self._init_media_state()
        self._init_feeds_and_alerts()
        self._structural_snapshot = self._capture_structural_snapshot()
        self._applied_options_snapshot = self._capture_options_snapshot()
        self._suppress_update_listener_apply: bool = False
        self._cleaned_up: bool = False

    def _init_caches_and_timers(self) -> None:
        self._cached_media_payload: tuple[float, tuple[str | None, dict[str, Any]]] | None = None
        self._cached_media_anchor: tuple[tuple[Any, ...], float] | None = None
        self._cached_area_telemetry_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._cached_device_media_urls_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._cached_device_runtime_config_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._cached_home_hub_catalog_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._cached_home_hub_live_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._cached_cameras_catalog_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._cached_cameras_live_payload: tuple[float, tuple[str, dict[str, Any]]] | None = None
        self._last_ambient_light: tuple[str, int | None, str] = ("", None, "")
        self._cached_remote_catalog_payload: tuple[float, tuple[str | None, dict[str, Any]]] | None = None
        self._cached_remote_live_payload: tuple[float, tuple[str | None, dict[str, Any]]] | None = None
        self._cached_prefs_payload: tuple[int, dict[str, Any]] | None = None
        self._cached_shortcuts_payload: tuple[int, tuple[str, ...]] | None = None
        self._last_sent_prefs_map: dict[str, str] | None = None
        self._last_sent_prefs_epoch: int = 0
        self._last_sent_prefs_ack: tuple[int, int] = (0, 0)
        self._last_sent_prefs_seq: int = 0
        self.prefs_seq: int = 0
        self.prefs_key_seq: dict[str, int] = {}
        self.timer_running: bool = False
        self.timer_paused: bool = False
        self.timer_remaining_sec: int = 0
        self._timer_anchor_mono: float = 0.0
        self.timer_ends_at_dt: datetime | None = None
        self.timer_ends_at_utc: str = ""
        self.timer_sync_lock: asyncio.Lock = asyncio.Lock()
        self.slot_timer_ids: dict[int, str] = {}
        self.stopwatch_running: bool = False
        self.stopwatch_paused: bool = False
        self.stopwatch_elapsed_sec: int = 0
        self._stopwatch_anchor_mono: float = 0.0
        self.stopwatch_started_at_utc: str = ""
        self.alarm_ringing: bool = False
        self._unsub_speaker_state: Callable[[], None] | None = None
        self._tracked_ma_counterpart: str | None = None
        self._unsub_alarm_state: Callable[[], None] | None = None
        self._unsub_remotes_state: Callable[[], None] | None = None
        self._unsub_shortcuts_state: Callable[[], None] | None = None
        self._unsub_area_entities_state: Callable[[], None] | None = None
        self._unsub_area_debounce: Callable[[], None] | None = None
        self._unsub_wallpaper_timer: Callable[[], None] | None = None
        self._unsub_screensaver_timer: Callable[[], None] | None = None
        self._unsub_doorbell_ring_state: Callable[[], None] | None = None
        self._unsub_reconnect_post_delay: Callable[[], None] | None = None
        self._unsub_media_handoff_dwell: Callable[[], None] | None = None
        self._unsub_transfer_spinup_refresh: Callable[[], None] | None = None
        self._unsub_doorbell_listen_watchdog: Callable[[], None] | None = None
        self._queue_transfer_task: asyncio.Task[Any] | None = None
        self._queue_transfer_gen: int = 0
        self._cached_effective_ble_category: str | None = None
        self._transport_reconnect_sync_mono: float = 0.0
        self._last_reconnect_snapshot: tuple[str | None, str] | None = None
        self._browse_tasks: dict[str, asyncio.Task[Any]] = {}

    def _init_telemetry_and_ble(self) -> None:
        self._entered_hibernate: bool = False
        self._pin_key_id: str = ""
        self._pin_key_bytes: bytes = b""
        self._pin_last_nonce: int = 0
        self.pin_lockout = PinLockoutTracker()
        self._last_pushed_beacon_uuid: tuple[str, str] | None = None
        self._last_pushed_area_slots_sig: tuple[Any, ...] | None = None
        self._deferred_area_slots_dirty: bool = False
        self.display_power_state: int = 0
        self.display_brightness_pct: int = self._initial_brightness_pct()
        self.has_device_telemetry: bool = False
        self.device_telemetry: dict[str, Any] = {
            "link": {},
            "int_ram_free_kb": None,
            "int_ram_min_kb": None,
            "int_ram_largest_kb": None,
            "psram_min_kb": None,
            "ble_active": None,
            "profiler_on": False,
        }
        self._matched_ble_addresses: list[str] = []
        self._doorbell_ring_map: dict[str, str] = {}
        self._doorbell_ring_cooldown_until: dict[str, float] = {}
        self._ble_tracker: LatterNativeBleTracker | None = None
        self._last_pushed_proto: dict[str, str] = {}
        self._pushed_icon_hashes: set[int] = set()
        self.active_speaker: str = (
            str(self.get_opt(CONF_DEFAULT_SPEAKER) or "").strip() or self.local_speaker
        )
        self.last_speaker: str = self.active_speaker
        self.active_area_id: str | None = self.get_opt(CONF_DEFAULT_AREA)
        self.active_remote_slot: int = 1
        self._remote_session_active: bool = False
        self._remote_session_area_id: str = ""
        self._last_populated_remote_area_id: str = ""
        self.last_area_filter: str = "scene"
        self.last_area_page: int = 1
        self.on_area_changed_push_slots: Callable[[Any], Any] | None = None

    def _init_media_state(self) -> None:
        self.last_media_uri: str = ""
        self.last_media_type: str = "music"
        self.last_media_title: str = ""
        self.last_media_artist: str = ""
        self.last_media_album: str = ""
        self.last_media_duration: float = 0.0
        self.last_media_position: float = 0.0
        self._persisted_media_position: float = 0.0
        self._resuming_guard_until: float = 0.0
        self._local_needs_cold_resume: bool = True
        self._browsed_container: tuple[str, str, frozenset[str]] | None = None
        self._lyrics_watch_active: bool = False
        self._lyrics_watch_expires_mono: float = 0.0
        self._last_pushed_lyrics_key: str = ""
        self._media_favorite_overrides: dict[str, tuple[bool, bool | None]] = {}
        self.last_valid_raw_pic: str = ""
        self._last_art_track_key: str = ""
        self._last_art_proxy_url: str = ""
        self._transfer_hold_until: float = 0.0
        self._transfer_hold_spinup_until: float = 0.0
        self._transfer_hold_position: float = 0.0
        self._transfer_hold_title: str = ""
        self._transfer_hold_artist: str = ""
        self._transfer_hold_album: str = ""
        self._transfer_hold_duration: float = 0.0
        self._transfer_hold_track_key: str = ""
        self._transfer_hold_source_speaker: str = ""
        self._transfer_hold_in_flight: bool = False

    def _init_feeds_and_alerts(self) -> None:
        self.forecast_records: list[dict[str, Any]] = []
        self.weather_attributes: dict[str, Any] = init_weather_attributes(
            self.pack_domain_payload
        )
        self.calendar_records: list[dict[str, Any]] = []
        self.calendar_events: list[dict[str, Any]] = []
        self._last_cal_window: tuple[date, date] | None = None
        self.alert_id: int = 0
        self.alert_title: str = ""
        self.alert_message: str = ""
        self.alert_priority: str = "normal"
        self.alert_duration: int = 8
        self.alert_chime: bool = True
        self.alert_camera_url: str = ""
        self.alert_camera_entity: str = ""
        self.active_carousel_camera: str = ""
        self.doorbell_talk_state: str = "idle"
        self.last_device_health: dict[str, Any] | None = None
        self._doorbell_reply_task: asyncio.Task[Any] | None = None
        self._doorbell_reply_resume_listen: bool = False
        self._doorbell_saved_speaker_vol: tuple[str, float] | None = None
        self.doorbell_noise_reduction: str = normalize_noise_reduction(
            self.get_opt(
                CONF_DOORBELL_NOISE_REDUCTION, DEFAULT_DOORBELL_NOISE_REDUCTION
            )
        )
        self._configured_wallpaper_source: str = str(
            self.get_opt(CONF_WALLPAPER_SOURCE, "") or ""
        ).strip()
        self._configured_default_area: str = str(
            self.get_opt(CONF_DEFAULT_AREA, "") or ""
        ).strip()
        self._configured_ble_tracking: bool = self.native_ble_tracking_enabled
        self._configured_default_speaker: str = (
            self._resolved_configured_default_speaker()
        )
        self._last_esp_area: str = ""
        self._last_latter_area: str = ""
        self.current_wallpaper: str = ""
        self.current_screensaver_photo: str = ""
        self._doorbell_talk_lock: asyncio.Lock = asyncio.Lock()

    def resolve_area_fallback_speaker(self) -> str:
        """Return the active Area's primary Music Assistant speaker for speakerless displays."""
        if self.is_ble_tag or not self.active_area_id:
            return ""
        return str(
            find_area_media_entities(
                self.hass, self.active_area_id, self.local_speaker
            ).get("speaker")
            or ""
        ).strip()

    def _resolved_configured_default_speaker(self) -> str:
        target = (
            str(self.get_opt(CONF_DEFAULT_SPEAKER) or "").strip() or self.local_speaker
        )
        if not target:
            target = self.resolve_area_fallback_speaker()
        if self.local_speaker and target and self.is_local_speaker_entity(target):
            return self.local_speaker
        return target

    def _initial_brightness_pct(self) -> int:
        raw_bri = resolve_device_pref_value(
            self._live_subentry().data, "manual_brightness"
        )
        try:
            return max(1, min(100, round(float(raw_bri))))
        except (TypeError, ValueError):
            return 80

    # -----------------------------------------------------------------------
    # Live Subentry, Persistence, Tasks, Listeners & Typed Runtime Properties
    # -----------------------------------------------------------------------

    def _live_subentry(self) -> ConfigSubentry:
        live_sub = self.entry.subentries.get(self.subentry_id)
        if live_sub is not None:
            self.subentry = live_sub
        return self.subentry

    @callback
    def schedule_persist_runtime_state(self) -> None:
        """Schedule change-gated persistence of the Device runtime snapshot."""
        if self._cleaned_up:
            return
        self._runtime.schedule_save(self._build_persisted_snapshot)

    @callback
    def create_background_task(
        self, coro: Coroutine[Any, Any, Any], name: str
    ) -> asyncio.Task[Any]:
        """Spawn a tracked background task cancelled automatically on `async_cleanup()`."""
        task: asyncio.Task[Any] = self.entry.async_create_background_task(
            self.hass, coro, name
        )
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)
        return task

    @callback
    def cancel_background_tasks(self) -> None:
        """Cancel all in-flight coordinator background tasks."""
        for task in list(self._background_tasks):
            if not task.done():
                task.cancel()
        self._background_tasks.clear()

    @callback
    def sync_persisted_media_position(self) -> None:
        """Snapshot the current in-memory media position for `.storage` persistence."""
        self._persisted_media_position = self.last_media_position

    @callback
    def async_update_listeners(self) -> None:
        """Notify all registered push listeners."""
        for cb in list(self._listeners):
            cb()

    @callback
    def async_add_listener(
        self, update_callback: Callable[[], None], context: Any = None
    ) -> Callable[[], None]:
        """Register an entity or Studio push listener and return its unsubscribe callback."""
        _ = context
        self._listeners[update_callback] = None

        @callback
        def _remove() -> None:
            self._listeners.pop(update_callback, None)

        unsub: Callable[[], None] = _remove
        return unsub

    @property
    def ble_tracker(self) -> LatterNativeBleTracker | None:
        """Return the active `LatterNativeBleTracker` instance, if BLE tracking is enabled."""
        return self._ble_tracker

    @property
    def rpc_receiver(self) -> Any:
        """Return the attached `LatterRpcReceiver`, if any."""
        return self._rpc_receiver

    @callback
    def attach_rpc_receiver(self, receiver: Any) -> None:
        """Attach a `LatterRpcReceiver` instance to this coordinator."""
        self._rpc_receiver = receiver

    @property
    def cached_area_telemetry_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_area_telemetry_payload

    @cached_area_telemetry_payload.setter
    def cached_area_telemetry_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_area_telemetry_payload = value

    @property
    def cached_device_media_urls_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_device_media_urls_payload

    @cached_device_media_urls_payload.setter
    def cached_device_media_urls_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_device_media_urls_payload = value

    @property
    def cached_device_runtime_config_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_device_runtime_config_payload

    @cached_device_runtime_config_payload.setter
    def cached_device_runtime_config_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_device_runtime_config_payload = value

    @property
    def cached_home_hub_catalog_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_home_hub_catalog_payload

    @cached_home_hub_catalog_payload.setter
    def cached_home_hub_catalog_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_home_hub_catalog_payload = value

    @property
    def cached_home_hub_live_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_home_hub_live_payload

    @cached_home_hub_live_payload.setter
    def cached_home_hub_live_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_home_hub_live_payload = value

    @property
    def cached_cameras_catalog_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_cameras_catalog_payload

    @cached_cameras_catalog_payload.setter
    def cached_cameras_catalog_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_cameras_catalog_payload = value

    @property
    def cached_cameras_live_payload(
        self,
    ) -> tuple[float, tuple[str, dict[str, Any]]] | None:
        return self._cached_cameras_live_payload

    @cached_cameras_live_payload.setter
    def cached_cameras_live_payload(
        self, value: tuple[float, tuple[str, dict[str, Any]]] | None
    ) -> None:
        self._cached_cameras_live_payload = value

    @property
    def last_ambient_light(self) -> tuple[str, int | None, str]:
        return self._last_ambient_light

    @last_ambient_light.setter
    def last_ambient_light(self, value: tuple[str, int | None, str]) -> None:
        self._last_ambient_light = value

    @callback
    def replace_area_debounce_unsub(
        self, unsub: Callable[[], None] | None
    ) -> None:
        """Cancel any pending Area slot push debounce timer and record `unsub`."""
        prev = self._unsub_area_debounce
        self._unsub_area_debounce = unsub
        if prev is not None and prev is not unsub:
            prev()

    @callback
    def replace_area_listener_unsubs(
        self,
        *,
        area_entities: Any = _UNSET,
        alarm: Any = _UNSET,
        remotes: Any = _UNSET,
        shortcuts: Any = _UNSET,
    ) -> None:
        """Replace one or all Area/Home/Remotes/Shortcuts state listener unsubscribe callbacks."""
        if (
            area_entities is _UNSET
            and alarm is _UNSET
            and remotes is _UNSET
            and shortcuts is _UNSET
        ):
            area_entities = alarm = remotes = shortcuts = None
        for attr, new_unsub in (
            ("_unsub_area_entities_state", area_entities),
            ("_unsub_alarm_state", alarm),
            ("_unsub_remotes_state", remotes),
            ("_unsub_shortcuts_state", shortcuts),
        ):
            if new_unsub is _UNSET:
                continue
            prev = getattr(self, attr, None)
            setattr(self, attr, new_unsub)
            if prev is not None and prev is not new_unsub:
                prev()

    @property
    def cached_remote_catalog_payload(
        self,
    ) -> tuple[float, tuple[str | None, dict[str, Any]]] | None:
        return self._cached_remote_catalog_payload

    @cached_remote_catalog_payload.setter
    def cached_remote_catalog_payload(
        self, value: tuple[float, tuple[str | None, dict[str, Any]]] | None
    ) -> None:
        self._cached_remote_catalog_payload = value

    @property
    def cached_remote_live_payload(
        self,
    ) -> tuple[float, tuple[str | None, dict[str, Any]]] | None:
        return self._cached_remote_live_payload

    @cached_remote_live_payload.setter
    def cached_remote_live_payload(
        self, value: tuple[float, tuple[str | None, dict[str, Any]]] | None
    ) -> None:
        self._cached_remote_live_payload = value

    @property
    def doorbell_talk_lock(self) -> asyncio.Lock:
        return self._doorbell_talk_lock

    @property
    def doorbell_reply_task(self) -> asyncio.Task[Any] | None:
        return self._doorbell_reply_task

    @doorbell_reply_task.setter
    def doorbell_reply_task(self, value: asyncio.Task[Any] | None) -> None:
        self._doorbell_reply_task = value

    @property
    def doorbell_reply_resume_listen(self) -> bool:
        return self._doorbell_reply_resume_listen

    @doorbell_reply_resume_listen.setter
    def doorbell_reply_resume_listen(self, value: bool) -> None:
        self._doorbell_reply_resume_listen = bool(value)

    @property
    def doorbell_saved_speaker_vol(self) -> tuple[str, float] | None:
        return self._doorbell_saved_speaker_vol

    @doorbell_saved_speaker_vol.setter
    def doorbell_saved_speaker_vol(self, value: tuple[str, float] | None) -> None:
        self._doorbell_saved_speaker_vol = value

    @property
    def doorbell_ring_cooldown_until(self) -> dict[str, float]:
        return self._doorbell_ring_cooldown_until

    @property
    def doorbell_ring_map(self) -> dict[str, str]:
        return dict(self._doorbell_ring_map)

    @callback
    def set_doorbell_ring_map(self, ring_map: dict[str, str]) -> None:
        self._doorbell_ring_map = dict(ring_map)

    @callback
    def replace_doorbell_ring_unsub(
        self, unsub: Callable[[], None] | None
    ) -> None:
        prev = self._unsub_doorbell_ring_state
        self._unsub_doorbell_ring_state = unsub
        if prev is not None and prev is not unsub:
            prev()

    @property
    def cached_media_payload(
        self,
    ) -> tuple[float, tuple[str | None, dict[str, Any]]] | None:
        return self._cached_media_payload

    @cached_media_payload.setter
    def cached_media_payload(
        self, value: tuple[float, tuple[str | None, dict[str, Any]]] | None
    ) -> None:
        self._cached_media_payload = value

    @property
    def cached_media_anchor(self) -> tuple[tuple[Any, ...], float] | None:
        return self._cached_media_anchor

    @cached_media_anchor.setter
    def cached_media_anchor(
        self, value: tuple[tuple[Any, ...], float] | None
    ) -> None:
        self._cached_media_anchor = value

    @callback
    def replace_speaker_state_unsub(
        self, unsub: Callable[[], None] | None
    ) -> None:
        prev = self._unsub_speaker_state
        self._unsub_speaker_state = unsub
        if prev is not None and prev is not unsub:
            prev()

    @property
    def tracked_ma_counterpart(self) -> str | None:
        return self._tracked_ma_counterpart

    @tracked_ma_counterpart.setter
    def tracked_ma_counterpart(self, value: str | None) -> None:
        self._tracked_ma_counterpart = value

    _LYRICS_WATCH_TTL_S: float = 1200.0

    @property
    def lyrics_watch_active(self) -> bool:
        if not self._lyrics_watch_active:
            return False
        if (
            self._lyrics_watch_expires_mono > 0.0
            and time.monotonic() >= self._lyrics_watch_expires_mono
        ):
            self._lyrics_watch_active = False
            self._lyrics_watch_expires_mono = 0.0
            return False
        return True

    @lyrics_watch_active.setter
    def lyrics_watch_active(self, value: bool) -> None:
        if value:
            self._lyrics_watch_active = True
            self._lyrics_watch_expires_mono = time.monotonic() + self._LYRICS_WATCH_TTL_S
        else:
            self._lyrics_watch_active = False
            self._lyrics_watch_expires_mono = 0.0

    @property
    def last_pushed_lyrics_key(self) -> str:
        return self._last_pushed_lyrics_key

    @last_pushed_lyrics_key.setter
    def last_pushed_lyrics_key(self, value: str) -> None:
        self._last_pushed_lyrics_key = value

    @property
    def media_favorite_overrides(self) -> dict[str, tuple[bool, bool | None]]:
        return self._media_favorite_overrides

    @property
    def local_needs_cold_resume(self) -> bool:
        return self._local_needs_cold_resume

    @local_needs_cold_resume.setter
    def local_needs_cold_resume(self, value: bool) -> None:
        self._local_needs_cold_resume = bool(value)

    @property
    def resuming_guard_until(self) -> float:
        return self._resuming_guard_until

    @resuming_guard_until.setter
    def resuming_guard_until(self, value: float) -> None:
        self._resuming_guard_until = float(value)

    @property
    def browsed_container(self) -> tuple[str, str, frozenset[str]] | None:
        return self._browsed_container

    @browsed_container.setter
    def browsed_container(self, value: tuple[str, str, frozenset[str]] | None) -> None:
        self._browsed_container = value

    @property
    def last_art_track_key(self) -> str:
        return self._last_art_track_key

    @last_art_track_key.setter
    def last_art_track_key(self, value: str) -> None:
        self._last_art_track_key = value

    @property
    def last_art_proxy_url(self) -> str:
        return self._last_art_proxy_url

    @last_art_proxy_url.setter
    def last_art_proxy_url(self, value: str) -> None:
        self._last_art_proxy_url = value

    @property
    def transfer_hold_until(self) -> float:
        return self._transfer_hold_until

    @transfer_hold_until.setter
    def transfer_hold_until(self, value: float) -> None:
        self._transfer_hold_until = float(value)

    @property
    def transfer_hold_spinup_until(self) -> float:
        return self._transfer_hold_spinup_until

    @transfer_hold_spinup_until.setter
    def transfer_hold_spinup_until(self, value: float) -> None:
        self._transfer_hold_spinup_until = float(value)

    @property
    def transfer_hold_position(self) -> float:
        return self._transfer_hold_position

    @transfer_hold_position.setter
    def transfer_hold_position(self, value: float) -> None:
        self._transfer_hold_position = float(value)

    @property
    def transfer_hold_title(self) -> str:
        return self._transfer_hold_title

    @transfer_hold_title.setter
    def transfer_hold_title(self, value: str) -> None:
        self._transfer_hold_title = value

    @property
    def transfer_hold_artist(self) -> str:
        return self._transfer_hold_artist

    @transfer_hold_artist.setter
    def transfer_hold_artist(self, value: str) -> None:
        self._transfer_hold_artist = value

    @property
    def transfer_hold_album(self) -> str:
        return self._transfer_hold_album

    @transfer_hold_album.setter
    def transfer_hold_album(self, value: str) -> None:
        self._transfer_hold_album = value

    @property
    def transfer_hold_duration(self) -> float:
        return self._transfer_hold_duration

    @transfer_hold_duration.setter
    def transfer_hold_duration(self, value: float) -> None:
        self._transfer_hold_duration = float(value)

    @property
    def transfer_hold_track_key(self) -> str:
        return self._transfer_hold_track_key

    @transfer_hold_track_key.setter
    def transfer_hold_track_key(self, value: str) -> None:
        self._transfer_hold_track_key = value

    @property
    def transfer_hold_source_speaker(self) -> str:
        return self._transfer_hold_source_speaker

    @transfer_hold_source_speaker.setter
    def transfer_hold_source_speaker(self, value: str) -> None:
        self._transfer_hold_source_speaker = value

    @property
    def transfer_hold_in_flight(self) -> bool:
        return self._transfer_hold_in_flight

    @transfer_hold_in_flight.setter
    def transfer_hold_in_flight(self, value: bool) -> None:
        self._transfer_hold_in_flight = bool(value)

    @property
    def pin_session_key_id(self) -> str:
        return self._pin_key_id

    @property
    def pin_session_key_bytes(self) -> bytes:
        return self._pin_key_bytes

    @property
    def pin_last_nonce(self) -> int:
        return self._pin_last_nonce

    @property
    def last_boot_id(self) -> str:
        return str(self._runtime.last_boot_id or "")

    @property
    def is_hibernating(self) -> bool:
        return self._entered_hibernate

    @property
    def last_pushed_beacon_uuid(self) -> tuple[str, str] | None:
        return self._last_pushed_beacon_uuid

    @last_pushed_beacon_uuid.setter
    def last_pushed_beacon_uuid(self, value: tuple[str, str] | None) -> None:
        self._last_pushed_beacon_uuid = value

    @callback
    def clear_last_pushed_beacon_uuid(self) -> None:
        self._last_pushed_beacon_uuid = None

    @property
    def last_pushed_area_slots_sig(self) -> tuple[Any, ...] | None:
        return self._last_pushed_area_slots_sig

    @last_pushed_area_slots_sig.setter
    def last_pushed_area_slots_sig(self, value: tuple[Any, ...] | None) -> None:
        self._last_pushed_area_slots_sig = value

    @callback
    def clear_last_pushed_area_slots_sig(self) -> None:
        self._last_pushed_area_slots_sig = None

    @property
    def deferred_area_slots_dirty(self) -> bool:
        return self._deferred_area_slots_dirty

    @deferred_area_slots_dirty.setter
    def deferred_area_slots_dirty(self, value: bool) -> None:
        self._deferred_area_slots_dirty = bool(value)

    def live_subentry_data(self) -> Mapping[str, Any]:
        return self._live_subentry().data

    def get_prefs_ack_pair(self) -> tuple[int, int]:
        return (self._acked_boot_id, self._acked_client_seq)

    @property
    def last_sent_prefs_map(self) -> dict[str, str] | None:
        return self._last_sent_prefs_map

    @property
    def last_sent_prefs_epoch(self) -> int:
        return self._last_sent_prefs_epoch

    @property
    def last_sent_prefs_ack(self) -> tuple[int, int]:
        return self._last_sent_prefs_ack

    @property
    def last_sent_prefs_seq(self) -> int:
        return self._last_sent_prefs_seq

    @callback
    def record_sent_prefs_state(
        self,
        prefs_map: dict[str, str],
        epoch: int,
        ack_pair: tuple[int, int],
        prefs_seq: int,
    ) -> None:
        self._last_sent_prefs_map = dict(prefs_map)
        self._last_sent_prefs_epoch = int(epoch)
        self._last_sent_prefs_ack = (int(ack_pair[0]), int(ack_pair[1]))
        self._last_sent_prefs_seq = int(prefs_seq)

    @callback
    def clear_sent_prefs_state(self) -> None:
        self._last_sent_prefs_map = None
        self._last_sent_prefs_epoch = 0
        self._last_sent_prefs_ack = (0, 0)
        self._last_sent_prefs_seq = 0

    def is_battery_display_off_deferral_active(self) -> bool:
        """Return True when a battery Device's display is off and non-wake pushes should defer."""
        return (
            not self.is_ble_tag
            and self.has_battery
            and self.display_power_state == 2
        )

    @callback
    def replace_browse_task(
        self, channel: str, coro: Coroutine[Any, Any, Any], name: str
    ) -> asyncio.Task[Any]:
        """Cancel any superseded in-flight browse task for `channel` and spawn `coro`."""
        prev = self._browse_tasks.pop(channel, None)
        if prev is not None and not prev.done():
            prev.cancel()
        task = self.create_background_task(coro, name)
        self._browse_tasks[channel] = task

        def _cleanup(done_task: asyncio.Task[Any]) -> None:
            if self._browse_tasks.get(channel) is done_task:
                self._browse_tasks.pop(channel, None)

        task.add_done_callback(_cleanup)
        return task

    @callback
    def cancel_browse_tasks(self) -> None:
        """Cancel all in-flight per-channel browse tasks."""
        for task in list(self._browse_tasks.values()):
            if not task.done():
                task.cancel()
        self._browse_tasks.clear()

    @callback
    def record_pin_nonce(self, nonce: int) -> None:
        self._pin_last_nonce = max(self._pin_last_nonce, int(nonce))

    @property
    def last_cal_window(self) -> tuple[date, date] | None:
        return self._last_cal_window

    @last_cal_window.setter
    def last_cal_window(self, value: tuple[date, date] | None) -> None:
        self._last_cal_window = value

    # -----------------------------------------------------------------------
    # Device Identity, Hardware Manifest Traits, Option Getters & Signed URLs
    # -----------------------------------------------------------------------

    @property
    def device_data(self) -> dict[str, Any]:
        """Return a shallow copy of the live subentry option dictionary."""
        return dict(self._live_subentry().data)

    def update_device_config(
        self,
        merged_data: dict[str, Any],
        *,
        bump_prefs_seq: bool = True,
        preserve_group: bool = False,
        mark_applied: bool = False,
        defer_apply: bool = False,
    ) -> None:
        """Persist updated subentry data and advance `prefs_seq` / `device_config_rev`."""
        live_sub = self._live_subentry()
        prev = live_sub.data
        if not self.is_ble_tag and not preserve_group:
            eff_grp = resolve_effective_device_group(
                self.hass, self, candidate_data=merged_data
            )
            if merged_data.get(CONF_DEVICE_GROUP) != eff_grp:
                merged_data = {**merged_data, CONF_DEVICE_GROUP: eff_grp}
        if dict(prev) == merged_data:
            return
        if bump_prefs_seq:
            changed_pref_keys = self._compute_changed_pref_keys(prev, merged_data)
            if changed_pref_keys:
                self.prefs_seq = max(1, self.prefs_seq + 1)
                for key in changed_pref_keys:
                    self.prefs_key_seq[key] = self.prefs_seq
                self._cached_prefs_payload = None
                if "world_clocks" in changed_pref_keys:
                    self._cached_device_runtime_config_payload = None
        if mark_applied:
            self._applied_options_snapshot = {
                "title": str(live_sub.title or ""),
                "data": dict(merged_data),
            }
        prev_suppress = self._suppress_update_listener_apply
        if defer_apply:
            # Stay suppressed until the caller's `async_apply_options()` runs so concurrent
            # batch updates on sibling subentries cannot trigger a duplicate listener apply.
            self._suppress_update_listener_apply = True
        try:
            self.hass.config_entries.async_update_subentry(
                self.entry, live_sub, data=merged_data
            )
        except Exception:
            self._suppress_update_listener_apply = prev_suppress
            raise
        if (
            prev.get(CONF_DOCK_ITEMS) != merged_data.get(CONF_DOCK_ITEMS)
            or prev.get(CONF_PINNED_ITEMS) != merged_data.get(CONF_PINNED_ITEMS)
            or prev.get(CONF_PINNED_PAGE_TITLES)
            != merged_data.get(CONF_PINNED_PAGE_TITLES)
        ):
            self._cached_shortcuts_payload = None
        self._cached_effective_ble_category = None
        self._live_subentry()
        self.device_config_rev = max(1, self.device_config_rev + 1)
        self.schedule_persist_runtime_state()

    @callback
    def clear_update_listener_suppression(self) -> None:
        """Reset deferred update-listener suppression latch defensively."""
        self._suppress_update_listener_apply = False

    @callback
    def cancel_media_handoff_dwell(self) -> None:
        """Cancel any pending BLE-driven automatic media handoff dwell timer."""
        if self._unsub_media_handoff_dwell is not None:
            self._unsub_media_handoff_dwell()
            self._unsub_media_handoff_dwell = None

    @callback
    def clear_media_handoff_dwell_ref(self) -> None:
        """Clear fired media handoff dwell handle without invoking it."""
        self._unsub_media_handoff_dwell = None

    @callback
    def schedule_media_handoff_dwell(self, unsub: Callable[[], None]) -> None:
        """Store a new BLE-driven media handoff dwell timer handle."""
        self.cancel_media_handoff_dwell()
        self._unsub_media_handoff_dwell = unsub

    @callback
    def cancel_doorbell_listen_watchdog(self) -> None:
        """Cancel any pending doorbell listen-connect watchdog timer."""
        if self._unsub_doorbell_listen_watchdog is not None:
            self._unsub_doorbell_listen_watchdog()
            self._unsub_doorbell_listen_watchdog = None

    @callback
    def schedule_doorbell_listen_watchdog(self, unsub: Callable[[], None]) -> None:
        """Arm a doorbell listen-connect watchdog timer."""
        self.cancel_doorbell_listen_watchdog()
        self._unsub_doorbell_listen_watchdog = unsub

    @callback
    def next_queue_transfer_gen(self) -> int:
        """Advance the monotonic queue-transfer generation and cancel any prior transfer task."""
        self._queue_transfer_gen += 1
        if self._queue_transfer_task is not None and not self._queue_transfer_task.done():
            self._queue_transfer_task.cancel()
        self._queue_transfer_task = None
        return self._queue_transfer_gen

    @property
    def queue_transfer_gen(self) -> int:
        """Return the current queue-transfer generation token."""
        return self._queue_transfer_gen

    @callback
    def track_queue_transfer_task(self, task: asyncio.Task[Any]) -> None:
        """Track the active queue-transfer task for cancellation on superseding handoff."""
        self._queue_transfer_task = task

    @callback
    def schedule_transfer_spinup_refresh(self, delay_s: float) -> None:
        """Schedule a single listener refresh when synthetic playing spinup expires."""
        if self._unsub_transfer_spinup_refresh is not None:
            self._unsub_transfer_spinup_refresh()
            self._unsub_transfer_spinup_refresh = None
        if self._cleaned_up or delay_s <= 0.0:
            return

        @callback
        def _on_spinup_expired(_now: datetime) -> None:
            self._unsub_transfer_spinup_refresh = None
            if not self._cleaned_up:
                self.async_notify_listeners()

        self._unsub_transfer_spinup_refresh = async_call_later(
            self.hass, delay_s, _on_spinup_expired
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
        """Atomically read, mutate, persist, and optionally apply subentry config under `config_lock`."""
        async with self.config_lock:
            updated = mutator(self.device_data)
            if updated is None:
                return False
            self.update_device_config(
                updated,
                bump_prefs_seq=bump_prefs_seq,
                preserve_group=preserve_group,
                mark_applied=mark_applied,
                defer_apply=apply_options,
            )
            if apply_options:
                try:
                    await self.async_apply_options()
                finally:
                    self._suppress_update_listener_apply = False
            return True

    @callback
    def persist_device_config_fields(
        self,
        updates: Mapping[str, Any],
        *,
        task_name: str,
        bump_prefs_seq: bool = False,
        mark_applied: bool = True,
        on_applied: Callable[[], None] | None = None,
    ) -> None:
        """Persist subentry fields immediately when unlocked, or serialize behind `config_lock`."""
        if self.config_lock.locked():
            patch = dict(updates)

            async def _deferred() -> None:
                await self.async_mutate_device_config(
                    lambda cur: {**cur, **patch},
                    bump_prefs_seq=bump_prefs_seq,
                    mark_applied=mark_applied,
                )
                if on_applied is not None:
                    on_applied()

            self.create_background_task(_deferred(), task_name)
            return
        self.update_device_config(
            {**self.device_data, **updates},
            bump_prefs_seq=bump_prefs_seq,
            mark_applied=mark_applied,
        )
        if on_applied is not None:
            on_applied()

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
        """Canonical single-owner transition for `active_speaker` and dependent media caches."""
        target = str(new_speaker or "").strip()
        prev = self.active_speaker
        changed = target != prev
        if update_last_speaker and changed:
            self.last_speaker = prev
        self.active_speaker = target
        if changed:
            self._cached_media_payload = None
            self._cached_media_anchor = None
            if clear_transfer_hold:
                self._transfer_hold_until = 0.0
                self._transfer_hold_spinup_until = 0.0
                self._transfer_hold_position = 0.0
                self._transfer_hold_title = ""
                self._transfer_hold_artist = ""
                self._transfer_hold_album = ""
                self._transfer_hold_duration = 0.0
                self._transfer_hold_track_key = ""
                self._transfer_hold_source_speaker = ""
                self._transfer_hold_in_flight = False
            if reset_lyrics:
                self._lyrics_watch_active = False
                self._lyrics_watch_expires_mono = 0.0
                self._last_pushed_lyrics_key = ""
            if persist:
                self.schedule_persist_runtime_state()
        return changed

    @staticmethod
    def _compute_changed_pref_keys(
        prev: Mapping[str, Any], merged_data: Mapping[str, Any]
    ) -> list[str]:
        return compute_changed_pref_keys(prev, merged_data)

    def get_opt(self, key: str, default: Any = None) -> Any:
        """Read a System-scoped (`GLOBAL_CONFIG_KEYS`) or Device-scoped option value."""
        if key in GLOBAL_CONFIG_KEYS:
            global_cfg = peek_global_config(self.hass)
            if key in global_cfg and global_cfg[key] is not None:
                return global_cfg[key]
            return default
        sub_data = self._live_subentry().data
        if key in sub_data:
            return sub_data[key]
        return default

    @property
    def device_slug(self) -> str:
        return normalize_device_slug(
            str(self._live_subentry().data.get(CONF_DEVICE_SLUG) or "")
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
            if len(ble_addr) == _MAC_COLON_LEN and ble_addr.count(":") == _MAC_COLON_COUNT
            else None
        )

    @property
    def device_title(self) -> str:
        if not self.is_ble_tag and self.esphome_device_id:
            esp_dev = get_bound_esphome_device(self.hass, self.esphome_device_id)
            if esp_dev is not None:
                live_name = str(esp_dev.name_by_user or esp_dev.name or "").strip()
                if live_name:
                    return live_name
        return (
            self.subentry.title
            if self._live_subentry().title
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
    def url_signer(self) -> UrlSigner:
        return self._url_signer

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
        return resolve_esphome_local_speaker(self.hass, self.esphome_device_id)

    @property
    def local_ma_speaker(self) -> str:
        return resolve_ma_counterpart_entity(self.hass, self.local_speaker) or ""

    def is_local_speaker_entity(self, speaker_entity_id: str | None) -> bool:
        spk = str(speaker_entity_id or "").strip()
        return bool(spk and spk in (self.local_speaker, self.local_ma_speaker))

    @property
    def site_id(self) -> str:
        return str(self.get_opt(CONF_SITE_ID, DEFAULT_SITE_ID) or DEFAULT_SITE_ID).strip()

    @property
    def hardware_manifest(self) -> dict[str, Any]:
        return normalize_hardware_manifest(self._runtime.hello_manifest)

    @property
    def is_ble_tag(self) -> bool:
        return bool(self.subentry.subentry_type == SUBENTRY_BLE_TAG)

    @property
    def has_imu(self) -> bool:
        return not self.is_ble_tag and manifest_has_imu(self.hardware_manifest)

    @property
    def has_battery(self) -> bool:
        return not self.is_ble_tag and manifest_has_battery(self.hardware_manifest)

    @property
    def has_ble_beacon(self) -> bool:
        if self.is_ble_tag:
            return False
        hw = self.hardware_manifest
        if not hw:
            return True
        return (
            isinstance(hw.get("beacon"), dict)
            or self.device_telemetry.get("ble_active") is not None
        )

    @property
    def screensaver_active(self) -> bool:
        """Return True when the Device display is currently in screensaver power state (`1`)."""
        return self.display_power_state == 1

    @property
    def do_not_disturb(self) -> bool:
        """Return True when Do Not Disturb is active on this Device."""
        return bool(self.get_device_pref(CONF_DO_NOT_DISTURB))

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
        return not self.is_ble_tag and manifest_supports_hw_jpeg(self.hardware_manifest)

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

    def get_device_pref(self, key: str) -> Any:
        return resolve_device_pref_value(self._live_subentry().data, key)

    @property
    def current_timer_remaining_sec(self) -> int:
        if not self.timer_running and not self.timer_paused:
            return 0
        if self.timer_paused or not self.timer_running:
            return max(0, int(self.timer_remaining_sec))
        elapsed = max(0.0, time.monotonic() - self._timer_anchor_mono)
        return max(0, round(self.timer_remaining_sec - elapsed))

    @property
    def current_stopwatch_elapsed_sec(self) -> int:
        if not self.stopwatch_running and not self.stopwatch_paused:
            return 0
        base = max(0, int(self.stopwatch_elapsed_sec))
        if not self.stopwatch_running:
            return base
        elapsed = max(0, int(time.monotonic() - self._stopwatch_anchor_mono))
        return base + elapsed

    @property
    def is_wearable(self) -> bool:
        return manifest_is_wearable(self.hardware_manifest)

    @property
    def is_roaming_device(self) -> bool:
        return manifest_is_roaming(self.hardware_manifest)

    @property
    def is_usb_docked(self) -> bool:
        """Return True when a Latter Device is currently on USB power or charging."""
        if self.is_ble_tag:
            return False
        for suffix in ("_usb_power_connected", "_battery_charging"):
            eid = self.device_entity("binary_sensor", suffix)
            if eid and (st := self.hass.states.get(eid)) is not None and st.state == "on":
                return True
        return False

    @property
    def person_carry_rank(self) -> int:
        """Return deterministic carry-priority rank (0..5) for multi-device Person arbitration."""
        if self.is_ble_tag:
            return 4 if self.effective_ble_category == "phone" else 2
        if not self.native_ble_tracking_enabled and not self.is_roaming_device:
            return 0
        if self.is_usb_docked:
            return 1
        return 5 if self.is_wearable else 3

    @property
    def device_group(self) -> str:
        return resolve_effective_device_group(self.hass, self)

    @property
    def core_rev(self) -> str:
        """Return the reported Latter Core revision string from `device_hello`, or `''`."""
        raw = self.hardware_manifest.get("core_rev")
        return str(raw) if raw not in (None, "") else ""

    @property
    def firmware_protocol_rev(self) -> int | None:
        """Return the reported Protocol v1 revision integer from `device_hello`, or `None`."""
        if self.is_ble_tag:
            return None
        return parse_firmware_protocol_rev(self.hardware_manifest)

    @property
    def firmware_proto_caps(self) -> int:
        """Return the reported Protocol v1 capability bitmask from `device_hello`."""
        if self.is_ble_tag:
            return 0
        return parse_firmware_proto_caps(self.hardware_manifest)

    @property
    def supports_icon_cache(self) -> bool:
        """Return True when the bound firmware advertises dynamic MDI icon cache support."""
        if self.is_ble_tag:
            return False
        bit = PROTOCOL_CAP_BITS.get("icon_cache")
        return bit is not None and bool(self.firmware_proto_caps & (1 << bit))

    @property
    def pushed_icon_hashes(self) -> set[int]:
        """Return integer MDI icon hashes already pushed to this Device in the current boot."""
        return self._pushed_icon_hashes

    @callback
    def clear_pushed_icon_hashes(self) -> None:
        """Reset the per-boot dynamic MDI icon cache ledger."""
        self._pushed_icon_hashes.clear()

    @property
    def firmware_outdated(self) -> bool:
        """Return True when the Device reports a `proto_rev` below `MIN_PROTOCOL_REV`."""
        if self.is_ble_tag:
            return False
        rev = self.firmware_protocol_rev
        return rev is not None and rev < MIN_PROTOCOL_REV

    @property
    def firmware_newer_than_integration(self) -> bool:
        """Return True when the Device reports a `proto_rev` newer than `SUPPORTED_PROTOCOL_REV`."""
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

    @property
    def dock_items(self) -> list[Any]:
        return list(
            normalize_dock_items(
                self._live_subentry().data.get(CONF_DOCK_ITEMS), strict=False
            )
        )

    @property
    def pinned_items(self) -> list[Any]:
        return list(
            normalize_pinned_items(
                self._live_subentry().data.get(CONF_PINNED_ITEMS), strict=False
            )
        )

    @property
    def pinned_page_titles(self) -> dict[str, str]:
        return normalize_pinned_page_titles(
            self._live_subentry().data.get(CONF_PINNED_PAGE_TITLES), strict=False
        )

    @property
    def area_categories_csv(self) -> str:
        try:
            return normalize_area_categories(
                self.get_opt(CONF_AREA_CATEGORIES, DEFAULT_AREA_CATEGORIES)
            )
        except ValueError:
            return DEFAULT_AREA_CATEGORIES

    @property
    def home_categories_csv(self) -> str:
        try:
            return normalize_home_categories(
                self.get_opt(CONF_HOME_CATEGORIES, DEFAULT_HOME_CATEGORIES)
            )
        except ValueError:
            return DEFAULT_HOME_CATEGORIES

    @property
    def tools_items_csv(self) -> str:
        try:
            return normalize_tools_items(
                self.get_opt(CONF_TOOLS_ITEMS, DEFAULT_TOOLS_ITEMS)
            )
        except ValueError:
            return DEFAULT_TOOLS_ITEMS

    @property
    def games_items_csv(self) -> str:
        try:
            return normalize_games_items(
                self.get_opt(CONF_GAMES_ITEMS, DEFAULT_GAMES_ITEMS)
            )
        except ValueError:
            return DEFAULT_GAMES_ITEMS

    @property
    def activity_card_enabled(self) -> bool:
        return bool(self.get_opt(CONF_ACTIVITY_CARD, DEFAULT_ACTIVITY_CARD))

    @property
    def activity_sources_csv(self) -> str:
        try:
            return normalize_activity_sources(
                self.get_opt(CONF_ACTIVITY_SOURCES, DEFAULT_ACTIVITY_SOURCES)
            )
        except ValueError:
            return DEFAULT_ACTIVITY_SOURCES

    @property
    def custom_colors(self) -> list[dict[str, str]]:
        val = self.get_opt(CONF_CUSTOM_COLORS, [])
        if not isinstance(val, list):
            return []
        return [
            {
                "name": str(it.get("name") or it["hex"]).strip(),
                "hex": str(it["hex"]).strip().upper(),
            }
            for it in val
            if isinstance(it, dict) and it.get("hex")
        ]

    @property
    def device_custom_color(self) -> str:
        raw = str(self.get_opt(CONF_DEVICE_CUSTOM_COLOR, "") or "").strip().upper()
        if raw.startswith("#") and len(raw) == _HEX_COLOR_LEN:
            return raw
        return self.custom_colors[0]["hex"] if self.custom_colors else "#3898FF"

    @property
    def weather_entity(self) -> str | None:
        val = self.get_opt(CONF_WEATHER_ENTITY)
        return str(val) if val else None

    @property
    def alarm_entities(self) -> list[str]:
        raw_list = self.get_opt(CONF_ALARM_ENTITIES)
        limit = PROTOCOL_LIMITS["alarms_panels_max"]
        if not isinstance(raw_list, (list, tuple)):
            return []
        seen: set[str] = set()
        out: list[str] = []
        for x in raw_list:
            s = str(x or "").strip()
            if s and s not in seen:
                seen.add(s)
                out.append(s)
                if len(out) >= limit:
                    break
        return out

    @property
    def primary_alarm_entity(self) -> str | None:
        alarms = self.alarm_entities
        return alarms[0] if alarms else None

    @property
    def camera_entities(self) -> list[str]:
        raw_list = self.get_opt(CONF_CAMERA_ENTITIES)
        return (
            [str(x).strip() for x in raw_list[:_SYSTEM_CAMERAS_MAX] if str(x or "").strip()]
            if isinstance(raw_list, list)
            else []
        )

    @property
    def camera_configs(self) -> dict[str, dict[str, Any]]:
        """Return sanitized per-camera configuration map (`label`, action toggles, `unlock_entity`)."""
        raw = self.get_opt(CONF_CAMERA_CONFIGS)
        if not isinstance(raw, dict):
            return {}
        out: dict[str, dict[str, Any]] = {}
        for cam_id, entry in raw.items():
            cid = str(cam_id or "").strip()
            if cid.startswith("camera.") and isinstance(entry, dict):
                out[cid] = dict(entry)
        return out

    @staticmethod
    def _dedup_scoped_ids(
        raw: Any, allowed: set[str], limit: int
    ) -> list[str]:
        if not isinstance(raw, (list, tuple)):
            return []
        seen: set[str] = set()
        out: list[str] = []
        for item in raw:
            cid = str(item or "").strip()
            if cid and cid in allowed and cid not in seen:
                seen.add(cid)
                out.append(cid)
        return out[:limit]

    @property
    def configured_camera_visible_entities(self) -> list[str]:
        return self._dedup_scoped_ids(
            self._live_subentry().data.get(CONF_CAMERA_VISIBLE_ENTITIES),
            set(self.camera_entities),
            CAMERAS_MAX_RECORDS,
        )

    @property
    def visible_camera_entities(self) -> list[str]:
        configured = self.configured_camera_visible_entities
        return configured if configured else self.camera_entities[:CAMERAS_MAX_RECORDS]

    @property
    def configured_camera_carousel_entities(self) -> list[str]:
        return self._dedup_scoped_ids(
            self._live_subentry().data.get(CONF_CAMERA_CAROUSEL_ENTITIES),
            set(self.visible_camera_entities),
            CAMERAS_MAX_RECORDS,
        )

    @property
    def carousel_camera_entities(self) -> list[str]:
        configured = self.configured_camera_carousel_entities
        return configured if configured else self.visible_camera_entities

    @property
    def configured_camera_pinned_entity(self) -> str:
        raw = str(
            self._live_subentry().data.get(CONF_CAMERA_PINNED_ENTITY) or ""
        ).strip()
        return raw if raw and raw in self.visible_camera_entities else ""

    @property
    def pinned_camera_entity(self) -> str:
        return self.configured_camera_pinned_entity

    @property
    def configured_screensaver_camera_entity(self) -> str:
        raw = str(
            self._live_subentry().data.get(CONF_SCREENSAVER_CAMERA_ENTITY) or ""
        ).strip()
        return raw if raw and raw in self.visible_camera_entities else ""

    @property
    def configured_screensaver_camera_grid_entities(self) -> list[str]:
        return self._dedup_scoped_ids(
            self._live_subentry().data.get(CONF_SCREENSAVER_CAMERA_GRID_ENTITIES),
            set(self.visible_camera_entities),
            _SCREENSAVER_GRID_MAX,
        )

    def build_screensaver_cameras_wire(self) -> str:
        """Encode optional Camera View screensaver camera picks as '<single>|<grid_csv>'."""
        single = self.configured_screensaver_camera_entity
        grid = self.configured_screensaver_camera_grid_entities
        if not single and not grid:
            return ""
        return f"{single}|{','.join(grid)}"

    @property
    def system_broadcast_speakers(self) -> list[str]:
        return self._clean_entity_list_opt(
            CONF_BROADCAST_SPEAKERS, "media_player.", _BROADCAST_SPEAKERS_MAX
        )

    @property
    def configured_broadcast_speaker_entities(self) -> list[str]:
        return self._dedup_scoped_ids(
            self._live_subentry().data.get(CONF_BROADCAST_SPEAKER_ENTITIES),
            set(self.system_broadcast_speakers),
            _BROADCAST_SPEAKERS_MAX,
        )

    @property
    def effective_broadcast_speakers(self) -> list[str]:
        configured = self.configured_broadcast_speaker_entities
        return configured if configured else self.system_broadcast_speakers

    @property
    def broadcast_phrases(self) -> list[str]:
        global_cfg = peek_global_config(self.hass) if self.hass is not None else {}
        if CONF_BROADCAST_PHRASES not in global_cfg:
            return list(DEFAULT_BROADCAST_PHRASES)
        raw = global_cfg.get(CONF_BROADCAST_PHRASES)
        if not isinstance(raw, (list, tuple)):
            return []
        seen: set[str] = set()
        out: list[str] = []
        for item in raw:
            clean = str(item or "").strip()[:BROADCAST_PHRASE_MAX_LEN]
            if clean and clean not in seen:
                seen.add(clean)
                out.append(clean)
        return out[:BROADCAST_PHRASES_MAX_RECORDS]

    @property
    def doorbell_reply_phrases(self) -> list[str]:
        global_cfg = peek_global_config(self.hass) if self.hass is not None else {}
        if CONF_DOORBELL_REPLY_PHRASES not in global_cfg:
            return list(DEFAULT_DOORBELL_REPLY_PHRASES)
        raw = global_cfg.get(CONF_DOORBELL_REPLY_PHRASES)
        if not isinstance(raw, (list, tuple)):
            return []
        seen: set[str] = set()
        out: list[str] = []
        for item in raw:
            clean = str(item or "").strip()[:DOORBELL_REPLY_PHRASE_MAX_LEN]
            if clean and clean not in seen:
                seen.add(clean)
                out.append(clean)
        return out[:DOORBELL_REPLY_PHRASES_MAX_RECORDS]

    @property
    def camera_entity(self) -> str | None:
        cams = self.visible_camera_entities
        return cams[0] if cams else None

    def _clean_entity_list_opt(self, key: str, prefix: str, limit: int) -> list[str]:
        raw_list = self.get_opt(key)
        if not isinstance(raw_list, (list, tuple)):
            return []
        seen: set[str] = set()
        cleaned: list[str] = []
        for item in raw_list:
            s = str(item or "").strip()
            if s.startswith(prefix) and s not in seen:
                seen.add(s)
                cleaned.append(s)
        return cleaned[:limit]

    @property
    def thermostat_entities(self) -> list[str]:
        return self._clean_entity_list_opt(
            CONF_THERMOSTAT_ENTITIES, "climate.", THERMOSTATS_MAX_RECORDS
        )

    @property
    def lock_entities(self) -> list[str]:
        return self._clean_entity_list_opt(
            CONF_LOCK_ENTITIES, "lock.", LOCKS_MAX_RECORDS
        )

    @property
    def garage_entities(self) -> list[str]:
        return self._clean_entity_list_opt(
            CONF_GARAGE_ENTITIES, "cover.", GARAGES_MAX_RECORDS
        )

    @property
    def vacuum_entities(self) -> list[str]:
        return self._clean_entity_list_opt(
            CONF_VACUUM_ENTITIES, "vacuum.", VACUUMS_MAX_RECORDS
        )

    @property
    def native_ble_tracking_enabled(self) -> bool:
        return bool(self.get_opt(CONF_NATIVE_BLE_TRACKING, DEFAULT_NATIVE_BLE_TRACKING))

    @property
    def derived_ble_beacon_uuid(self) -> str:
        """Return the auto-derived per-Device UUIDv5 from `CONF_SYSTEM_BLE_UUID` (or fallback)."""
        sub = self._live_subentry()
        sys_raw = str(self.get_opt(CONF_SYSTEM_BLE_UUID) or "").strip()
        if sys_raw and not self.is_ble_tag:
            seed = str(sub.unique_id or sub.subentry_id or self.device_slug).strip()
            return derive_device_beacon_uuid(sys_raw, seed)
        return (sys_raw or DEFAULT_BLE_BEACON_UUID).upper()

    @property
    def ble_beacon_uuid(self) -> str:
        sub = self._live_subentry()
        sub_raw = str(sub.data.get(CONF_BLE_BEACON_UUID) or "").strip()
        if sub_raw and normalize_uuid_hex(sub_raw) != normalize_uuid_hex(
            DEFAULT_BLE_BEACON_UUID
        ):
            return sub_raw.upper()
        return self.derived_ble_beacon_uuid

    @property
    def configured_security_pin_policy(self) -> str:
        return normalize_security_pin_policy(
            self.get_opt(CONF_SECURITY_PIN_POLICY, DEFAULT_SECURITY_PIN_POLICY)
        )

    @property
    def security_pin_policy(self) -> str:
        alarm_has_code = any(
            (alarm_st := self.hass.states.get(eid)) is not None
            and bool(alarm_st.attributes.get("code_format"))
            for eid in self.alarm_entities
        )
        return effective_security_pin_policy(
            self.configured_security_pin_policy,
            is_roaming=self.is_roaming_device,
            alarm_has_code=alarm_has_code,
        )

    @property
    def device_security_pin_hash(self) -> str | None:
        return (
            str(self._live_subentry().data.get(CONF_SECURITY_PIN_HASH) or "").strip()
            or None
        )

    @property
    def has_device_security_pin(self) -> bool:
        """Return True when this Device defines its own per-Device Security PIN override."""
        return bool(self.device_security_pin_hash)

    @property
    def security_pin_hash(self) -> str | None:
        if self.device_security_pin_hash:
            return self.device_security_pin_hash
        global_cfg = peek_global_config(self.hass)
        return str(global_cfg.get(CONF_SECURITY_PIN_HASH) or "").strip() or None

    @property
    def has_security_pin(self) -> bool:
        return bool(self.security_pin_hash)

    @callback
    def update_hmac_secret(self, new_secret: bytes) -> None:
        self._url_signer = UrlSigner(self.hass, self.subentry_id, new_secret)
        self._last_art_proxy_url = ""

    @property
    def volume_overrides(self) -> dict[str, str]:
        raw_list = self.get_opt(CONF_VOLUME_OVERRIDES)
        if not isinstance(raw_list, list):
            return {}
        return {
            str(it["speaker"]).strip(): str(it["target"]).strip()
            for it in raw_list[:_VOLUME_OVERRIDES_MAX]
            if isinstance(it, dict)
            and str(it.get("speaker") or "").strip()
            and str(it.get("target") or "").strip()
        }

    def get_volume_target_entity(self, speaker_entity_id: str | None = None) -> str:
        spk = speaker_entity_id or self.active_speaker
        return self.volume_overrides.get(spk, spk)

    @property
    def calendar_entities(self) -> list[str]:
        val = self.get_opt(CONF_CALENDAR_ENTITIES, [])
        return list(val) if isinstance(val, (list, tuple)) else []

    def _scaled_media_dimensions(self) -> tuple[int, int]:
        """Compute bounded panel artwork/wallpaper dimensions."""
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
    def remote_groups(self) -> list[dict[str, Any]]:
        raw = self.get_opt(CONF_REMOTE_GROUPS, [])
        if not isinstance(raw, list):
            return []
        return [
            {
                "id": str(it["id"]).strip(),
                "name": str(it["name"]).strip(),
                "area_id": str(it.get("area_id") or "").strip(),
                "remotes": [
                    str(r).strip()
                    for r in (it.get("remotes") or [])[:REMOTE_MAX_RECORDS]
                    if str(r or "").strip()
                ],
            }
            for it in raw[:_REMOTE_GROUPS_MAX]
            if isinstance(it, dict) and it.get("id") and it.get("name")
        ]

    @property
    def device_remote_group(self) -> str:
        return (
            str(
                self.get_opt(CONF_DEVICE_REMOTE_GROUP, DEFAULT_DEVICE_REMOTE_GROUP)
                or DEFAULT_DEVICE_REMOTE_GROUP
            ).strip()
            or DEFAULT_DEVICE_REMOTE_GROUP
        )

    def get_remote_entities_list(self) -> list[str]:
        raw_list = self.get_opt(CONF_REMOTES_LIST)
        return (
            [str(x).strip() for x in raw_list[:_SYSTEM_REMOTES_MAX] if str(x or "").strip()]
            if isinstance(raw_list, list)
            else []
        )

    def sign_payload_resource(self, resource: str) -> str:
        return self._url_signer.sign_payload_resource(resource)

    def sign_on_demand_resource(self, resource: str) -> str:
        return self._url_signer.sign_on_demand_resource(resource)

    def verify_resource(self, resource: str, sig: str | None = None) -> bool:
        return self._url_signer.verify_resource(resource, sig)

    def get_lan_base_url(self) -> str:
        return self._url_signer.get_lan_base_url()

    def build_camera_snapshot_url(
        self, camera_entity_id: str | None = None, cache_bust: str = ""
    ) -> str:
        width, height = self.wallpaper_dimensions
        return self._url_signer.build_camera_snapshot_url(
            self.device_slug,
            (camera_entity_id or self.camera_entity or "").strip(),
            width,
            height,
            self.display_shape,
            cache_bust=cache_bust,
        )

    def build_camera_allowlist_snapshot_url(
        self, camera_entity_id: str | None = None, cache_bust: str = ""
    ) -> str:
        width, height = self.wallpaper_dimensions
        return self._url_signer.build_camera_allowlist_snapshot_url(
            self.device_slug,
            self.visible_camera_entities,
            (camera_entity_id or self.camera_entity or "").strip(),
            width,
            height,
            self.display_shape,
            cache_bust=cache_bust,
        )

    def build_camera_stream_url(self) -> str:
        max_w, max_h = self.video_max_dims
        return self._url_signer.build_camera_stream_url(
            self.device_slug,
            self.visible_camera_entities,
            max_w,
            max_h,
            self.video_max_fps,
        )

    def build_camera_audio_url(
        self,
        camera_entity_id: str | None = None,
        nr_level: str | None = None,
        fmt: str = "flac",
    ) -> str:
        return self._url_signer.build_camera_audio_url(
            self.device_slug,
            (camera_entity_id or self.camera_entity or "").strip(),
            nr_level or self.doorbell_noise_reduction,
            fmt,
        )

    def build_proxy_art_url(self, cache_bust: str) -> str:
        width, height = self.art_dimensions
        return self._url_signer.build_proxy_art_url(
            self.device_slug, width, height, self.display_shape, cache_bust
        )

    # -----------------------------------------------------------------------
    # Wallpaper & Photo Frame Screensaver Pools & Rotation Timers
    # -----------------------------------------------------------------------

    @property
    def wallpaper_mode(self) -> str:
        raw = str(self.get_opt(CONF_WALLPAPER_MODE, "") or "").strip().lower()
        if raw in ("off", "single", "collection", "custom"):
            return raw
        return DEFAULT_WALLPAPER_MODE

    @property
    def wallpaper_collection(self) -> str:
        return str(
            self.get_opt(CONF_WALLPAPER_COLLECTION, DEFAULT_WALLPAPER_COLLECTION) or ""
        ).strip()

    @property
    def configured_wallpaper_source(self) -> str:
        return str(self.get_opt(CONF_WALLPAPER_SOURCE, "") or "").strip()

    @callback
    def set_configured_wallpaper_source(self, value: str) -> None:
        """Record the last applied configured wallpaper source ID."""
        self._configured_wallpaper_source = str(value or "").strip()

    @property
    def wallpaper_source(self) -> str:
        return resolve_active_wallpaper_source(self)

    @property
    def wallpaper_favorites(self) -> list[str]:
        val = self.get_opt(CONF_WALLPAPER_FAVORITES, [])
        return [str(x) for x in val] if isinstance(val, (list, tuple)) else []

    @property
    def wallpaper_cycle_minutes(self) -> int:
        try:
            return max(
                0,
                int(
                    self.get_opt(
                        CONF_WALLPAPER_CYCLE_MINUTES, DEFAULT_WALLPAPER_CYCLE_MINUTES
                    )
                ),
            )
        except (ValueError, TypeError):
            return 0

    @property
    def screensaver_photo_mode(self) -> str:
        raw = str(self.get_opt(CONF_SCREENSAVER_PHOTO_MODE, "") or "").strip().lower()
        if raw in ("off", "single", "collection", "custom"):
            return raw
        return DEFAULT_SCREENSAVER_PHOTO_MODE

    @property
    def screensaver_photo_collection(self) -> str:
        return str(
            self.get_opt(
                CONF_SCREENSAVER_PHOTO_COLLECTION, DEFAULT_SCREENSAVER_PHOTO_COLLECTION
            )
            or DEFAULT_SCREENSAVER_PHOTO_COLLECTION
        ).strip()

    @property
    def configured_screensaver_photo_source(self) -> str:
        return str(self.get_opt(CONF_SCREENSAVER_PHOTO_SOURCE, "") or "").strip()

    @property
    def screensaver_photo_ids(self) -> list[str]:
        val = self.get_opt(CONF_SCREENSAVER_PHOTO_IDS, [])
        return [str(x) for x in val] if isinstance(val, (list, tuple)) else []

    @property
    def screensaver_cycle_minutes(self) -> int:
        try:
            return max(
                0,
                int(
                    self.get_opt(
                        CONF_SCREENSAVER_CYCLE_MINUTES,
                        DEFAULT_SCREENSAVER_CYCLE_MINUTES,
                    )
                ),
            )
        except (ValueError, TypeError):
            return DEFAULT_SCREENSAVER_CYCLE_MINUTES

    @property
    def screensaver_shuffle(self) -> bool:
        return bool(
            self.get_opt(CONF_SCREENSAVER_SHUFFLE, DEFAULT_SCREENSAVER_SHUFFLE)
        )

    @property
    def screensaver_photo_frame_active(self) -> bool:
        return bool(
            not self.is_ble_tag
            and self.get_device_pref("screensaver_style") == "Photo Frame"
            and self.get_device_pref("screensaver_mode") != "Never"
        )

    @property
    def screensaver_photo_source(self) -> str:
        return resolve_active_screensaver_photo_source(self)

    def build_wallpaper_url(self) -> str:
        return build_coordinator_wallpaper_url(self)

    def build_screensaver_photo_url(self) -> str:
        return build_coordinator_screensaver_photo_url(self)

    def resolve_wallpaper_rotation_pool(self) -> list[str]:
        """Return valid photo IDs in the Device's active Wallpaper pool."""
        return resolve_coordinator_wallpaper_pool(self)

    def resolve_screensaver_photo_pool(self) -> list[str]:
        """Return valid photo IDs in the Device's Photo Frame Screensaver pool (dynamic presets excluded)."""
        return resolve_coordinator_screensaver_pool(self)

    @callback
    def ensure_active_wallpaper_for_rotation(self) -> bool:
        """Seed an active wallpaper from the configured wallpaper pool."""
        return ensure_coordinator_wallpaper(self)

    @callback
    def ensure_active_screensaver_photo(self) -> bool:
        """Seed or prune the active Photo Frame screensaver photo from the configured pool."""
        return ensure_coordinator_screensaver_photo(self)

    @callback
    def bind_wallpaper_cycle_timer(self) -> None:
        """Bind or refresh the periodic Wallpaper rotation interval timer."""
        self._unsub_wallpaper_timer = bind_coordinator_wallpaper_timer(
            self, self._unsub_wallpaper_timer
        )

    @callback
    def bind_screensaver_cycle_timer(self) -> None:
        """Bind or refresh the periodic Photo Frame Screensaver rotation interval timer."""
        self._unsub_screensaver_timer = bind_coordinator_screensaver_timer(
            self, self._unsub_screensaver_timer
        )

    # -----------------------------------------------------------------------
    # BLE Spatial Options, Active Area State & Voice Follows Me Handoff
    # -----------------------------------------------------------------------

    @property
    def ble_target_address(self) -> str:
        return str(self.get_opt(CONF_BLE_TARGET_ADDRESS, "") or "").strip()

    @property
    def configured_ble_category(self) -> str:
        raw = (
            str(
                self.get_opt(CONF_BLE_CATEGORY, DEFAULT_BLE_CATEGORY)
                or DEFAULT_BLE_CATEGORY
            )
            .strip()
            .lower()
        )
        return raw if raw in ("auto", "phone", "ble_tag") else DEFAULT_BLE_CATEGORY

    @property
    def effective_ble_category(self) -> str:
        if not self.is_ble_tag:
            return ""
        if self._cached_effective_ble_category is None:
            self._cached_effective_ble_category = classify_ble_target_category(
                self.hass, self.ble_target_address, self.configured_ble_category
            )
        return self._cached_effective_ble_category

    @property
    def ble_scanner_offsets(self) -> dict[str, float]:
        return normalize_ble_scanner_offsets(self.get_opt(CONF_BLE_SCANNER_OFFSETS, {}))

    @property
    def ble_area_signatures(self) -> dict[str, dict[str, Any]]:
        return normalize_ble_area_signatures(self.get_opt(CONF_BLE_AREA_SIGNATURES, {}))

    @property
    def ble_ref_power(self) -> int | None:
        return parse_opt_bounded_int(
            self._live_subentry().data.get(CONF_BLE_REF_POWER),
            BLE_REF_MIN_DBM,
            BLE_REF_MAX_DBM,
        )

    @property
    def ble_device_attenuation(self) -> float | None:
        return parse_opt_bounded_float(
            self._live_subentry().data.get(CONF_BLE_DEVICE_ATTENUATION),
            BLE_ATTEN_MIN,
            BLE_ATTEN_MAX,
            2,
        )

    @property
    def ble_device_max_radius_m(self) -> float | None:
        return parse_opt_bounded_float(
            self._live_subentry().data.get(CONF_BLE_DEVICE_MAX_RADIUS_M),
            BLE_RADIUS_MIN_M,
            BLE_RADIUS_MAX_M,
            1,
        )

    @property
    def ble_device_away_timeout_s(self) -> int | None:
        return parse_opt_bounded_int(
            self._live_subentry().data.get(CONF_BLE_DEVICE_AWAY_TIMEOUT_S),
            BLE_AWAY_MIN_S,
            BLE_AWAY_MAX_S,
        )

    @property
    def ble_attenuation(self) -> float:
        if (override := self.ble_device_attenuation) is not None:
            return override
        return parse_bounded_float(
            self.get_opt(CONF_BLE_ATTENUATION, DEFAULT_BLE_ATTENUATION),
            DEFAULT_BLE_ATTENUATION,
            BLE_ATTEN_MIN,
            BLE_ATTEN_MAX,
            2,
        )

    @property
    def ble_max_radius_m(self) -> float:
        if (override := self.ble_device_max_radius_m) is not None:
            return override
        return parse_bounded_float(
            self.get_opt(CONF_BLE_MAX_RADIUS_M, DEFAULT_BLE_MAX_RADIUS_M),
            DEFAULT_BLE_MAX_RADIUS_M,
            BLE_RADIUS_MIN_M,
            BLE_RADIUS_MAX_M,
            1,
        )

    @property
    def ble_max_velocity_mps(self) -> float:
        return parse_bounded_float(
            self.get_opt(CONF_BLE_MAX_VELOCITY_MPS, DEFAULT_BLE_MAX_VELOCITY_MPS),
            DEFAULT_BLE_MAX_VELOCITY_MPS,
            BLE_VEL_MIN_MPS,
            BLE_VEL_MAX_MPS,
            1,
        )

    @property
    def ble_away_timeout_s(self) -> int:
        if (override := self.ble_device_away_timeout_s) is not None:
            return override
        return parse_bounded_int(
            self.get_opt(CONF_BLE_AWAY_TIMEOUT_S, DEFAULT_BLE_AWAY_TIMEOUT_S),
            DEFAULT_BLE_AWAY_TIMEOUT_S,
            BLE_AWAY_MIN_S,
            BLE_AWAY_MAX_S,
        )

    @property
    def assigned_person(self) -> str:
        return str(self.get_opt(CONF_ASSIGNED_PERSON, "") or "").strip()

    @property
    def ble_auto_switch_enabled(self) -> bool:
        return bool(self.get_opt(CONF_BLE_AUTO_SWITCH, DEFAULT_BLE_AUTO_SWITCH))

    @property
    def sync_device_area_enabled(self) -> bool:
        return self.is_roaming_device and bool(
            self.get_opt(CONF_SYNC_DEVICE_AREA, DEFAULT_SYNC_DEVICE_AREA)
        )

    @property
    def area_follow_dwell_s(self) -> int:
        return parse_bounded_int(
            self.get_opt(CONF_AREA_FOLLOW_DWELL_S, DEFAULT_AREA_FOLLOW_DWELL_S),
            DEFAULT_AREA_FOLLOW_DWELL_S,
            DWELL_MIN_S,
            DWELL_MAX_S,
        )

    @property
    def area_handoff_enabled(self) -> bool:
        return bool(self.get_opt(CONF_AREA_HANDOFF, DEFAULT_AREA_HANDOFF))

    @property
    def last_area_follow_write(self) -> dict[str, Any] | None:
        return self._area_follow.last_area_follow_write

    @property
    def active_area_name(self) -> str:
        area_entry = resolve_active_area_entry(self)
        return area_entry.name if area_entry else "Unassigned"

    def get_current_area_and_distance(self) -> tuple[str, dict[str, Any]]:
        """Return `(area_state_name, metric_presence_attributes)` for entities & Studio."""
        return get_coordinator_area_and_distance(self)

    @callback
    def _async_on_native_ble_area_detected(
        self, area_id: str, scanner_source: str
    ) -> None:
        on_coordinator_ble_area_detected(
            self, area_id, scanner_source, area_follow=self._area_follow
        )

    @callback
    def _clear_active_area(self) -> None:
        clear_coordinator_active_area(self, area_follow=self._area_follow)

    @callback
    def async_set_active_area(
        self,
        area_id_or_name: str,
        handoff_media: bool | None = None,
        sync_device_registry: bool = False,
        ble_driven: bool = False,
    ) -> None:
        set_coordinator_active_area(
            self,
            area_id_or_name,
            area_follow=self._area_follow,
            handoff_media=handoff_media,
            sync_device_registry=sync_device_registry,
            ble_driven=ble_driven,
        )

    # -----------------------------------------------------------------------
    # Home Assistant Device Registry & Entity Registry Synchronization
    # -----------------------------------------------------------------------

    def _find_latter_device_entry(self) -> dr.DeviceEntry | None:
        return find_latter_device_entry(self)

    @callback
    def async_record_own_area_write(self, device_id: str, area_id: str) -> None:
        """Record an internal Device Registry Area write so external change tracking stays aligned."""
        if device_id == self.esphome_device_id:
            self._last_esp_area = area_id
        else:
            latter_dev = self._find_latter_device_entry()
            if latter_dev is not None and latter_dev.id == device_id:
                self._last_latter_area = area_id

    @callback
    def _refresh_configured_default_speaker(self) -> None:
        self._configured_default_speaker = self._resolved_configured_default_speaker()

    @callback
    def _set_last_device_areas(self, esp_area: str, latter_area: str) -> None:
        self._last_esp_area = esp_area
        self._last_latter_area = latter_area

    @callback
    def _set_configured_default_area(self, area_id: str) -> None:
        self._configured_default_area = area_id

    @callback
    def async_sync_ha_device_name(self) -> bool:
        """Mirror the bound ESPHome Device's live name onto the Latter subentry and child Latter Device."""
        live_name = resolve_live_esphome_device_name(self)
        if not live_name:
            return False
        self.async_heal_renamed_local_speaker()
        title_changed = False
        live_sub = self._live_subentry()
        if live_sub.title != live_name:
            self._applied_options_snapshot = {
                "title": live_name,
                "data": dict(
                    self._applied_options_snapshot.get("data", live_sub.data)
                ),
            }
            self.hass.config_entries.async_update_subentry(
                self.entry, live_sub, title=live_name
            )
            self._live_subentry()
            self.device_config_rev = max(1, self.device_config_rev + 1)
            title_changed = True
        return finalize_ha_device_name_sync(
            self, live_name, title_changed=title_changed
        )

    @callback
    def async_heal_renamed_local_speaker(self) -> bool:
        """Heal stale built-in speaker refs when the bound ESPHome node was renamed before/offline."""
        return heal_renamed_local_speaker(
            self,
            live_subentry=self._live_subentry,
            refresh_default_speaker=self._refresh_configured_default_speaker,
        )

    @callback
    def async_on_ha_entity_renamed(
        self,
        old_entity_id: str,
        new_entity_id: str,
        entity_device_id: str | None = None,
    ) -> bool:
        """Migrate Device speaker/MA references and rebind listeners when an HA entity is renamed."""
        return on_ha_entity_renamed(
            self,
            old_entity_id,
            new_entity_id,
            entity_device_id,
            refresh_default_speaker=self._refresh_configured_default_speaker,
        )

    @callback
    def async_sync_ha_device_areas(self) -> None:
        """Mirror the authoritative Area across the bound ESPHome Device and child Latter Device."""
        synced = sync_ha_device_areas(self)
        if synced is not None:
            self._last_esp_area, self._last_latter_area = synced

    @callback
    def async_on_ha_device_area_updated(
        self, updated_device_id: str, new_area_id: str
    ) -> None:
        """React live when an administrator reassigns the ESPHome or Latter Device Area in Home Assistant."""
        on_ha_device_area_updated(
            self,
            updated_device_id,
            new_area_id,
            last_esp_area=self._last_esp_area,
            last_latter_area=self._last_latter_area,
            set_last_areas=self._set_last_device_areas,
            set_configured_default_area=self._set_configured_default_area,
            clear_active_area=self._clear_active_area,
        )

    # -----------------------------------------------------------------------
    # Connection Predicates, `device_hello`, Prefs Convergence & Commands
    # -----------------------------------------------------------------------

    @property
    def is_cleaned_up(self) -> bool:
        """Return True after coordinator teardown has started."""
        return self._cleaned_up

    def _esphome_runtime_available(self) -> bool | None:
        """Return `runtime_data.available` from the bound ESPHome ConfigEntry, or `None` if absent."""
        rt_avail, _rt = esphome_runtime_entry_data(self.hass, self.esphome_device_id)
        return rt_avail

    def is_transport_unavailable(self) -> bool:
        """Return True when the bound ESPHome API transport reports unavailable."""
        if self._rpc_receiver is not None and hasattr(
            self._rpc_receiver, "is_device_unavailable"
        ):
            return bool(self._rpc_receiver.is_device_unavailable())
        rt_avail = self._esphome_runtime_available()
        if rt_avail is not None:
            return not rt_avail
        return bool(self.esphome_device_id)

    @property
    def is_online(self) -> bool:
        """Single canonical online predicate across ESPHome Devices and BLE Tags."""
        if self.is_ble_tag:
            return not self.is_device_away()
        return self.is_device_online()

    @property
    def radio_connected(self) -> bool:
        """Return True when the bound ESPHome Device has an active online API connection and is not hibernating."""
        return (
            not self.is_ble_tag
            and not self._entered_hibernate
            and self.is_device_online()
        )

    def is_device_online(self) -> bool:
        """Return True when the bound ESPHome Device has an active connection in Home Assistant."""
        if self.is_ble_tag or self.is_transport_unavailable():
            return False
        rt_avail = self._esphome_runtime_available()
        if rt_avail is not None:
            return rt_avail and not self._entered_hibernate
        return not self._entered_hibernate and (
            self.has_device_telemetry or bool(self._runtime.last_boot_id)
        )

    def is_ble_sleep_expected(self) -> bool:
        """Pure query: return True when BLE silence is intentional (light sleep/docked pause or hibernate)."""
        if self.is_ble_tag:
            return False
        if self.is_device_online():
            telem_ble = self.device_telemetry.get("ble_active")
            return isinstance(telem_ble, bool) and not telem_ble
        return bool(
            self._entered_hibernate
            and int(self.hardware_manifest.get("battery", 0) or 0) == 1
        )

    def is_device_away(self) -> bool:
        """Return True when native BLE tracking confirms the Device or BLE Tag is away."""
        if not self.native_ble_tracking_enabled or self._ble_tracker is None:
            return False
        if not self._ble_tracker.is_away:
            return False
        if self.is_ble_tag:
            return True
        if self.is_device_online():
            return False
        return not self.is_ble_sleep_expected()

    async def _async_finish_reconnect_post_delay(self) -> None:
        if self._cleaned_up or self.is_transport_unavailable() or self._entered_hibernate:
            return
        prev_snap = self._last_reconnect_snapshot
        self._last_reconnect_snapshot = None
        enforce_local_speaker_if_remote_idle(self, "device_reconnect_post_delay")
        if (
            self.ble_auto_switch_enabled
            and self._ble_tracker is not None
            and not self._ble_tracker.awaiting_fresh_wake_lock
            and self._ble_tracker.current_area_id
            and self._ble_tracker.current_area_id != self.active_area_id
        ):
            self.async_set_active_area(
                self._ble_tracker.current_area_id,
                handoff_media=False,
                sync_device_registry=True,
                ble_driven=True,
            )
        cur_snap = (self.active_area_id, self.active_speaker)
        changed = prev_snap is None or cur_snap != prev_snap
        if changed:
            self.async_notify_listeners()
        if self.on_area_changed_push_slots is not None and (
            changed or self._last_pushed_area_slots_sig is None
        ):
            await self.on_area_changed_push_slots(self)

    async def _async_handle_reconnect(self) -> None:
        if self._unsub_reconnect_post_delay is not None:
            self._unsub_reconnect_post_delay()
            self._unsub_reconnect_post_delay = None
        enforce_local_speaker_if_remote_idle(self, "device_reconnect")
        if self._ble_tracker is not None:
            self._ble_tracker.reset_for_device_wake()
        self._last_reconnect_snapshot = (self.active_area_id, self.active_speaker)
        self.async_update_listeners()
        if self._ble_tracker is None:
            await self._async_finish_reconnect_post_delay()
            return

        @callback
        def _on_post_delay(_now: datetime) -> None:
            self._unsub_reconnect_post_delay = None
            self.create_background_task(
                self._async_finish_reconnect_post_delay(),
                f"latter_reconnect_post_delay_{self.device_slug}",
            )

        self._unsub_reconnect_post_delay = async_call_later(
            self.hass, 1.5, _on_post_delay
        )

    @callback
    def maybe_finish_reconnect_post_delay_early(self) -> bool:
        """Cancel the 1.5s BLE reconnect grace timer and push fresh area/media state immediately."""
        if self._unsub_reconnect_post_delay is None or self._cleaned_up:
            return False
        self._unsub_reconnect_post_delay()
        self._unsub_reconnect_post_delay = None
        self.create_background_task(
            self._async_finish_reconnect_post_delay(),
            f"latter_reconnect_post_delay_{self.device_slug}",
        )
        return True

    async def async_flush_deferred_display_off_state(self) -> None:
        """Flush domains and area slots deferred while a battery Device's display was off."""
        if (
            self._cleaned_up
            or self.is_ble_tag
            or self.is_transport_unavailable()
            or self.is_battery_display_off_deferral_active()
        ):
            return
        await self.async_push_dirty_proto_domains()
        if (
            self._deferred_area_slots_dirty
            and self.on_area_changed_push_slots is not None
        ):
            self._deferred_area_slots_dirty = False
            await self.on_area_changed_push_slots(self)

    @callback
    def refresh_pin_session_key(self) -> bool:
        """Derive per-boot HMAC PIN session key in RAM from ESPHome Noise PSK + `last_boot_id`."""
        if self.is_ble_tag or self._cleaned_up:
            self._pin_key_id = ""
            self._pin_key_bytes = b""
            return False
        boot_id = self.last_boot_id
        psk = resolve_esphome_noise_psk(self.hass, self.esphome_device_id)
        if not boot_id or psk is None:
            self._pin_key_id = ""
            self._pin_key_bytes = b""
            return False
        key_id, key_bytes = derive_pin_session_key(psk, boot_id)
        if key_id != self._pin_key_id or key_bytes != self._pin_key_bytes:
            self._pin_key_id = key_id
            self._pin_key_bytes = key_bytes
            self._pin_last_nonce = 0
        return True

    @callback
    def _set_entered_hibernate(self, value: bool) -> None:
        self._entered_hibernate = bool(value)

    @callback
    def _mark_options_applied(self) -> None:
        self._applied_options_snapshot = self._capture_options_snapshot()

    @callback
    def _invalidate_prefs_cache(self) -> None:
        self._cached_prefs_payload = None

    @callback
    def _on_prefs_ack_echo(self) -> None:
        self._cached_prefs_payload = None
        self._last_sent_prefs_ack = (-1, -1)

    @callback
    def _take_transport_reconnect_sync_mono(self) -> float:
        prev = self._transport_reconnect_sync_mono
        self._transport_reconnect_sync_mono = 0.0
        return prev

    @callback
    def apply_display_state(
        self,
        power_state: Any,
        brightness_pct: Any,
        screensaver_active: Any = None,
        remote_active: Any = None,
    ) -> None:
        """Apply live `display_state` RPC telemetry (`0`=awake, `1`=screensaver, `2`=off)."""
        apply_display_state_update(
            self,
            power_state,
            brightness_pct,
            screensaver_active,
            remote_active,
        )

    @callback
    def apply_device_telemetry(self, payload: Mapping[str, Any]) -> None:
        """Apply live `device_telemetry` RPC diagnostics and update hibernate/BLE state."""
        apply_device_telemetry_update(
            self,
            payload,
            entered_hibernate=self._entered_hibernate,
            set_entered_hibernate=self._set_entered_hibernate,
        )

    def _merge_hello_device_prefs(
        self, dev_seq: int, incoming_prefs: dict[str, Any]
    ) -> bool:
        return merge_hello_device_prefs(
            self,
            dev_seq,
            incoming_prefs,
            live_subentry_data=lambda: self._live_subentry().data,
            mark_options_applied=self._mark_options_applied,
        )

    @callback
    def _sync_outdated_firmware_issue(self) -> None:
        """Create or auto-clear the non-blocking outdated firmware HA Repair for this Device."""
        sync_outdated_firmware_issue(self)

    def _capability_fingerprint(
        self,
    ) -> tuple[bool, bool, bool, bool]:
        return capability_fingerprint(self)

    @callback
    def reconcile_capability_entities(self) -> list[str]:
        """Prune stale capability-gated Latter entities once `device_hello` reports real capabilities."""
        return reconcile_coordinator_capability_entities(self)

    @callback
    def on_transport_disconnected(self) -> None:
        """Handle bound ESPHome transport transitioning to unavailable (preserving same-boot delta cache)."""
        self._transport_reconnect_sync_mono = 0.0
        self._last_reconnect_snapshot = None
        self._notify_debouncer.async_cancel()
        self.replace_area_debounce_unsub(None)
        self.cancel_browse_tasks()
        if self._unsub_reconnect_post_delay is not None:
            self._unsub_reconnect_post_delay()
            self._unsub_reconnect_post_delay = None
        if self.doorbell_talk_state != "idle":
            self.create_background_task(
                async_reset_doorbell_session(self.hass, self),
                f"latter_doorbell_reset_{self.device_slug}",
            )
        self.async_update_listeners()

    @callback
    def on_transport_reconnected(self) -> None:
        """Handle bound ESPHome transport recovering without a simultaneous `device_hello`."""
        self._transport_reconnect_sync_mono = time.monotonic()
        self.clear_last_pushed_proto()
        self.clear_last_pushed_beacon_uuid()
        self.clear_last_pushed_area_slots_sig()
        self.refresh_pin_session_key()
        self.force_republish_all_domains()
        self.async_update_listeners()

    @property
    def slots_push_lock(self) -> asyncio.Lock:
        """Lock serializing `latter_set_slots` pushes for this Device."""
        return self._slots_push_lock

    @property
    def lyrics_push_lock(self) -> asyncio.Lock:
        """Lock serializing `latter_set_music_lyrics` chunked pushes for this Device."""
        return self._lyrics_push_lock

    @property
    def slots_push_seq(self) -> int:
        return self._slots_push_seq

    @property
    def lyrics_push_seq(self) -> int:
        return self._lyrics_push_seq

    @property
    def cal_view_push_seq(self) -> int:
        return self._cal_view_push_seq

    def next_slots_push_seq(self) -> int:
        self._slots_push_seq += 1
        return self._slots_push_seq

    def next_lyrics_push_seq(self) -> int:
        self._lyrics_push_seq += 1
        return self._lyrics_push_seq

    def next_cal_view_push_seq(self) -> int:
        self._cal_view_push_seq += 1
        return self._cal_view_push_seq

    @callback
    def record_pref_client_ack(self, boot_id: Any, client_seq: Any) -> bool:
        """Advance cumulative `(acked_boot_id, acked_client_seq)` and return True when an ACK echo is warranted."""
        raw_boot = str(boot_id or "").strip()
        parsed_boot = 0
        if raw_boot:
            try:
                parsed_boot = max(0, int(raw_boot, 10)) & 0xFFFFFFFF
            except ValueError:
                parsed_boot = 0
        try:
            parsed_seq = max(0, int(client_seq or 0)) & 0xFFFFFFFF
        except (TypeError, ValueError):
            parsed_seq = 0
        if parsed_boot <= 0:
            return False
        changed = False
        if parsed_boot != self._acked_boot_id:
            self._acked_boot_id = parsed_boot
            self._acked_client_seq = 0
            changed = True
        if parsed_seq > self._acked_client_seq:
            self._acked_client_seq = parsed_seq
            changed = True
        if changed:
            self._cached_prefs_payload = None
        return parsed_seq > 0

    async def async_handle_device_hello(
        self,
        boot_id: str,
        manifest_raw: str,
        prefs_seq: int = 0,
        dirty_prefs: str = "",
        client_seq: int = 0,
    ) -> None:
        """Process firmware `device_hello`, reset boot-scoped timers on reboot, and converge prefs."""
        await async_handle_coordinator_device_hello(
            self,
            runtime=self._runtime,
            boot_id=boot_id,
            manifest_raw=manifest_raw,
            prefs_seq=prefs_seq,
            dirty_prefs=dirty_prefs,
            client_seq=client_seq,
            get_capability_fingerprint=self._capability_fingerprint,
            set_entered_hibernate=self._set_entered_hibernate,
            merge_prefs=self._merge_hello_device_prefs,
            mark_options_applied=self._mark_options_applied,
            invalidate_prefs_cache=self._invalidate_prefs_cache,
            take_transport_reconnect_mono=self._take_transport_reconnect_sync_mono,
            handle_reconnect=self._async_handle_reconnect,
            cancel_notify_debouncer=self._notify_debouncer.async_cancel,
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
        """Validate, persist, and push subentry device preferences (sleep-safe when offline)."""
        return await async_update_coordinator_device_prefs(
            self,
            updates,
            min_next_seq=min_next_seq,
            force_bump=force_bump,
            boot_id=boot_id,
            client_seq=client_seq,
            invalidate_prefs_cache=self._invalidate_prefs_cache,
            on_ack_echo=self._on_prefs_ack_echo,
            mark_options_applied=self._mark_options_applied,
        )

    async def async_handle_set_device_prefs(
        self,
        base_seq: int,
        changes_raw: str,
        *,
        boot_id: str = "",
        client_seq: int = 0,
    ) -> None:
        """Apply live touchscreen preference edits and echo canonical `device_prefs` back to clear `dirty_mask`."""
        await async_handle_coordinator_set_device_prefs(
            self,
            base_seq,
            changes_raw,
            boot_id=boot_id,
            client_seq=client_seq,
        )

    @callback
    def handle_timer_alarm_state(
        self,
        timer_running: bool,
        timer_paused: bool,
        remaining_sec: int,
        ringing: bool,
        stopwatch_running: bool = False,
        stopwatch_paused: bool = False,
        stopwatch_elapsed_sec: int = 0,
    ) -> None:
        """Update event-driven timer, stopwatch, and alarm state without 1 Hz polling."""
        now_mono = time.monotonic()
        now_utc = dt_util.utcnow()
        self.timer_running = bool(timer_running)
        self.timer_paused = bool(timer_paused) and not self.timer_running
        self.timer_remaining_sec = max(0, int(remaining_sec or 0))
        self._timer_anchor_mono = now_mono
        if self.timer_running and self.timer_remaining_sec > 0:
            ends_dt = (now_utc + timedelta(seconds=self.timer_remaining_sec)).replace(
                microsecond=0
            )
            self.timer_ends_at_dt = ends_dt
            self.timer_ends_at_utc = ends_dt.isoformat(timespec="seconds")
        else:
            self.timer_ends_at_dt = None
            self.timer_ends_at_utc = ""
        self.alarm_ringing = bool(ringing)
        self.stopwatch_running = bool(stopwatch_running)
        self.stopwatch_paused = bool(stopwatch_paused) and not self.stopwatch_running
        self.stopwatch_elapsed_sec = max(0, int(stopwatch_elapsed_sec or 0))
        self._stopwatch_anchor_mono = now_mono
        self.stopwatch_started_at_utc = (
            (now_utc - timedelta(seconds=self.stopwatch_elapsed_sec)).isoformat(
                timespec="seconds"
            )
            if self.stopwatch_running
            else ""
        )

        self.async_update_listeners()

    async def async_handle_timer_action(
        self,
        *,
        action: str,
        slot: int,
        timer_id: str,
        duration_sec: int,
        delta_sec: int,
        name: str,
    ) -> None:
        """Mirror a touchscreen timer mutation onto the bound HA `timer_list` entity."""
        await async_execute_timer_action(
            self,
            action=action,
            slot=slot,
            timer_id=timer_id,
            duration_sec=duration_sec,
            delta_sec=delta_sec,
            name=name,
        )

    async def async_set_screen_light(
        self, *, turn_on: bool, brightness_pct: int | None = None
    ) -> None:
        """Control the Device's display power & brightness via `latter_device_command`."""
        if turn_on:
            if brightness_pct is not None and not isinstance(brightness_pct, bool):
                pct = max(1, min(100, round(float(brightness_pct))))
                if not await self.async_send_device_command(f"set_screen_bri:{pct}"):
                    return
                self.display_brightness_pct = pct
            elif not await self.async_send_device_command("wake_screen"):
                return
            self.display_power_state = 0
        else:
            if not await self.async_send_device_command("screen_off"):
                return
            self.display_power_state = 2
            self.lyrics_watch_active = False
        self.async_update_listeners()

    async def async_set_screensaver(self, active: bool) -> None:
        """Activate or deactivate the Device screensaver via `latter_device_command`."""
        if not await self.async_send_device_command(
            "activate_screensaver" if active else "deactivate_screensaver"
        ):
            return
        self.display_power_state = 1 if active else 0
        if active:
            self.lyrics_watch_active = False
        self.async_update_listeners()

    async def async_dismiss_alert(self) -> None:
        """Dismiss any active ringing alarm/timer/alert on the Device."""
        await self.async_send_device_command("dismiss_ringing")

    @callback
    def _apply_device_command_side_effects(self, cmd: str) -> None:
        if cmd == "dismiss_ringing":
            self.alarm_ringing = False
            self.async_update_listeners()
        elif cmd == "cancel_timer":
            self.timer_running = False
            self.timer_paused = False
            self.timer_remaining_sec = 0
            self.timer_ends_at_dt = None
            self.timer_ends_at_utc = ""
            self.async_update_listeners()
        elif cmd == "reset_stopwatch":
            self.stopwatch_running = False
            self.stopwatch_paused = False
            self.stopwatch_elapsed_sec = 0
            self.stopwatch_started_at_utc = ""
            self.async_update_listeners()

    async def async_send_device_command(
        self, command: str, *, raise_if_offline: bool = False
    ) -> bool:
        """Send an immediate action (`restart`, `find_my`, `activate_screensaver`, `trigger_va`, etc.) to the Device."""
        cmd = str(command or "").strip().lower()
        if self.is_ble_tag:
            if raise_if_offline:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="ble_tag_no_commands",
                )
            return False

        wifi_st = self.device_state("sensor", "_wi_fi_signal", "_ip_address")
        wifi_offline = wifi_st is not None and wifi_st.state == STATE_UNAVAILABLE
        svc = esphome_service(
            self.hass, self.esphome_device_id, "latter_device_command"
        )

        if not wifi_offline and not self.is_transport_unavailable():
            if svc:
                try:
                    await self.hass.services.async_call(
                        "esphome", svc, {"command": cmd}, blocking=True
                    )
                    self._apply_device_command_side_effects(cmd)
                    if cmd == "cancel_timer":
                        await async_cancel_all_bound_timers(self)
                    return True
                except Exception as err:
                    if raise_if_offline:
                        raise HomeAssistantError(
                            translation_domain=DOMAIN,
                            translation_key="device_command_failed",
                            translation_placeholders={
                                "command": cmd,
                                "device": self.device_title,
                                "error": str(err),
                            },
                        ) from err
                    return False
            if cmd == "restart" and (
                restart_ent := self.device_entity("button", "_actions_restart_device")
            ):
                rst_st = self.hass.states.get(restart_ent)
                if rst_st is None or rst_st.state != STATE_UNAVAILABLE:
                    await self.hass.services.async_call(
                        "button",
                        "press",
                        {ATTR_ENTITY_ID: restart_ent},
                        blocking=True,
                    )
                    return True

        if raise_if_offline:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="device_offline_or_sleeping",
                translation_placeholders={"device": self.device_title},
            )
        return False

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
        await execute_coordinator_media_command(
            self,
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

    @callback
    def async_set_active_speaker(
        self, speaker_entity_id: str, transfer_queue: bool = True
    ) -> None:
        set_coordinator_active_speaker(
            self, speaker_entity_id, transfer_queue=transfer_queue
        )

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
        self.alert_id += 1
        self.alert_title = title.strip() or "Notification"
        self.alert_message = message.strip()
        self.alert_priority = priority.strip().lower() or "normal"
        self.alert_duration = max(
            _MIN_ALERT_DURATION_S, min(_MAX_ALERT_DURATION_S, int(duration))
        )
        self.alert_chime = bool(chime)
        clean_cam = str(camera_entity or "").strip()
        self.alert_camera_entity = clean_cam
        self.alert_camera_url = (
            self.build_camera_snapshot_url(
                clean_cam, cache_bust=f"{self.alert_id}_{int(time.time())}"
            )
            if clean_cam
            else ""
        )
        self.hass.bus.async_fire(
            EVENT_LATTER,
            {
                "type": "notification_dispatched",
                "device_slug": self.device_slug,
                "title": self.alert_title,
                "message": self.alert_message,
                "priority": self.alert_priority,
                "camera_entity": self.alert_camera_entity,
            },
        )
        self.schedule_persist_runtime_state()

    # -----------------------------------------------------------------------
    # Protocol v1 Domain Packing & Dirty-Domain Push Transport
    # -----------------------------------------------------------------------

    @property
    def epoch(self) -> int:
        return self._packer.epoch

    def pack_domain_payload(self, domain: str, *fields: Any) -> tuple[int, str]:
        """Pack a Protocol v1 domain payload and advance its domain revision."""
        return self._packer.pack(domain, *fields)

    def pack_home_hub_catalog_frames(
        self,
        alarms_meta: Sequence[Mapping[str, Any]],
        thermostats_meta: Sequence[Mapping[str, Any]],
        locks_meta: Sequence[Mapping[str, Any]],
        garages_meta: Sequence[Mapping[str, Any]],
        vacuums_meta: Sequence[Mapping[str, Any]],
        broadcast_phrases: Sequence[str] | None = None,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `home_hub_catalog` frames."""
        return self._packer.pack_home_hub_catalog(
            alarms_meta,
            thermostats_meta,
            locks_meta,
            garages_meta,
            vacuums_meta,
            broadcast_phrases,
        )

    def pack_cameras_catalog_frames(
        self,
        camera_snapshot_url: str,
        camera_stream_url: str,
        cameras_summary: Sequence[Mapping[str, Any]],
        doorbell_reply_phrases: Sequence[str] | None = None,
        screensaver_cameras: str = "",
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `cameras_catalog` frames."""
        return self._packer.pack_cameras_catalog(
            camera_snapshot_url,
            camera_stream_url,
            cameras_summary,
            doorbell_reply_phrases,
            screensaver_cameras,
        )

    def pack_remote_catalog_frames(
        self,
        slots_meta: Sequence[Mapping[str, Any]],
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `remote_catalog` frames."""
        return self._packer.pack_remote_catalog(slots_meta)

    @callback
    def clear_last_pushed_proto(self) -> None:
        """Clear last-pushed Protocol v1 domain digest cache."""
        self._last_pushed_proto.clear()
        self.clear_pushed_icon_hashes()
        self.clear_sent_prefs_state()

    async def async_push_beacon_uuid(self) -> None:
        """Push the configured System/Device BLE Beacon UUID to ESPHome."""
        await async_push_coordinator_beacon_uuid(self)

    async def async_push_non_core_icons(self, slugs: Iterable[str]) -> bool:
        """Push non-core MDI vector bytecodes for `slugs` into the Device's PSRAM LRU cache."""
        if self._cleaned_up:
            return False
        return await async_push_coordinator_non_core_icons(
            self, slugs, packer=self._packer
        )

    async def async_push_dirty_proto_domains(
        self, *, force_domains: set[str] | None = None
    ) -> None:
        """Push dirty Protocol v1 domain frames serialized per Device, aborting on disconnect."""
        await async_push_coordinator_dirty_proto_domains(
            self,
            lock=self._proto_push_lock,
            packer=self._packer,
            last_pushed=self._last_pushed_proto,
            is_cleaned_up=lambda: self._cleaned_up,
            invalidate_prefs_cache=self._invalidate_prefs_cache,
            force_domains=force_domains,
        )

    @callback
    def force_republish_all_domains(self) -> None:
        """Bump packer epoch, invalidate cached frames, and schedule a full Protocol v1 republish."""
        self._notify_debouncer.async_cancel()
        self._packer.force_republish_all_domains()
        self._last_pushed_proto.clear()
        self.clear_pushed_icon_hashes()
        self.clear_sent_prefs_state()
        self._cached_media_payload = None
        self._cached_media_anchor = None
        self._cached_area_telemetry_payload = None
        self._cached_device_media_urls_payload = None
        self._cached_device_runtime_config_payload = None
        self._cached_home_hub_catalog_payload = None
        self._cached_home_hub_live_payload = None
        self._cached_cameras_catalog_payload = None
        self._cached_cameras_live_payload = None
        self._cached_remote_catalog_payload = None
        self._cached_remote_live_payload = None
        self._cached_prefs_payload = None
        self._cached_shortcuts_payload = None
        repack_cached_weather_domain(self)
        self.async_update_listeners()
        if not self.is_ble_tag:
            self.create_background_task(
                self.async_push_dirty_proto_domains(),
                f"latter_push_v1_republish_{self.device_slug}",
            )

    async def _async_debounced_notify(self) -> None:
        self.async_update_listeners()
        await self.async_push_dirty_proto_domains()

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
        for dom in domains:
            if dom == "active_media":
                self._cached_media_payload = None
            elif dom == "area_telemetry":
                self._cached_area_telemetry_payload = None
            elif dom == "device_media_urls":
                self._cached_device_media_urls_payload = None
            elif dom == "device_runtime_config":
                self._cached_device_runtime_config_payload = None
            elif dom == "home_hub_catalog":
                self._cached_home_hub_catalog_payload = None
                self._cached_device_runtime_config_payload = None
            elif dom == "home_hub_live":
                self._cached_home_hub_live_payload = None
            elif dom == "cameras_catalog":
                self._cached_cameras_catalog_payload = None
            elif dom == "cameras_live":
                self._cached_cameras_live_payload = None
            elif dom == "remote_catalog":
                self._cached_remote_catalog_payload = None
            elif dom == "remote_live":
                self._cached_remote_live_payload = None
            elif dom in ("device_prefs", "device_prefs_patch"):
                self._cached_prefs_payload = None
            elif dom == "shortcuts":
                self._cached_shortcuts_payload = None
        if persist:
            self.schedule_persist_runtime_state()
        if immediate:
            if self._cleaned_up:
                return
            self.async_update_listeners()
            if not self.is_ble_tag:
                self.create_background_task(
                    self.async_push_dirty_proto_domains(),
                    f"latter_push_v1_immediate_{self.device_slug}",
                )
            return
        self.schedule_debounced_notify()

    @callback
    def async_notify_listeners(self) -> None:
        """Invalidate domain payload caches, persist runtime state, and schedule debounced push."""
        self._cached_media_payload = None
        self._cached_area_telemetry_payload = None
        self._cached_device_media_urls_payload = None
        self._cached_device_runtime_config_payload = None
        self._cached_home_hub_catalog_payload = None
        self._cached_home_hub_live_payload = None
        self._cached_cameras_catalog_payload = None
        self._cached_cameras_live_payload = None
        self._cached_remote_catalog_payload = None
        self._cached_remote_live_payload = None
        self._cached_prefs_payload = None
        self._cached_shortcuts_payload = None
        self.schedule_persist_runtime_state()
        self.schedule_debounced_notify()

    def get_shortcuts_payload(self) -> tuple[int, tuple[str, ...]]:
        if self._cached_shortcuts_payload is not None:
            return self._cached_shortcuts_payload
        res = build_shortcuts_payload(self, self._packer)
        self._cached_shortcuts_payload = res
        return res

    def get_device_prefs_payload(self) -> tuple[int, dict[str, Any]]:
        if self._cached_prefs_payload is not None:
            return self._cached_prefs_payload
        res = build_device_prefs_payload(
            self,
            raw_subentry_data=self._live_subentry().data,
            acked_boot_id=self._acked_boot_id,
            acked_client_seq=self._acked_client_seq,
        )
        self._cached_prefs_payload = res
        return res

    @property
    def remote_session_active(self) -> bool:
        """Return True while the Device's on-screen Remote app (`PageId::REMOTE`) is active."""
        return self._remote_session_active

    @property
    def remote_session_area_id(self) -> str:
        """Return the Area ID pinned for the active Remote session (or `""` when unpinned)."""
        return self._remote_session_area_id

    @callback
    def restore_remote_session_state(self, active: bool, area_id: str) -> None:
        """Restore persisted active Remote session pinning from `.storage/latter.runtime.*`."""
        self._remote_session_active = bool(active)
        clean_area = str(area_id or "").strip()
        self._remote_session_area_id = clean_area if self._remote_session_active else ""
        if clean_area:
            self._last_populated_remote_area_id = clean_area

    @callback
    def set_remote_session_active(
        self, active: bool, *, notify: bool = True
    ) -> bool:
        """Update active Remote app session state and pin/unpin the last populated Remote Area."""
        next_active = bool(active)
        prev_active = self._remote_session_active
        prev_pin = self._remote_session_area_id
        prev_entities = (
            [] if self.is_ble_tag else self.get_effective_remote_entities_for_device()
        )
        if next_active:
            cur_area = (
                self.active_area_id or str(self.get_opt(CONF_DEFAULT_AREA) or "")
            ).strip()
            direct = resolve_effective_remote_entities(
                self.hass,
                all_inventory=self.get_remote_entities_list(),
                groups=self.remote_groups,
                mode=self.device_remote_group,
                cur_area=cur_area,
            )
            self._remote_session_active = True
            if direct and cur_area:
                self._last_populated_remote_area_id = cur_area
                self._remote_session_area_id = cur_area
            elif not self._remote_session_area_id and self._last_populated_remote_area_id:
                self._remote_session_area_id = self._last_populated_remote_area_id
        else:
            self._remote_session_active = False
            self._remote_session_area_id = ""
        new_entities = (
            [] if self.is_ble_tag else self.get_effective_remote_entities_for_device()
        )
        changed = (
            self._remote_session_active != prev_active
            or self._remote_session_area_id != prev_pin
            or new_entities != prev_entities
        )
        if changed:
            self._cached_remote_catalog_payload = None
            self._cached_remote_live_payload = None
            if new_entities != prev_entities and not self.is_ble_tag:
                bind_coordinator_area_listeners(self)
            self.schedule_persist_runtime_state()
            if notify:
                self.async_notify_listeners()
        return changed

    @callback
    def refresh_remote_session_pinning(self) -> bool:
        """Re-evaluate Remote session pinning after Area, option, or inventory updates."""
        if self.is_ble_tag:
            return False
        all_inv = self.get_remote_entities_list()
        groups = self.remote_groups
        mode = self.device_remote_group
        cur_area = (
            self.active_area_id or str(self.get_opt(CONF_DEFAULT_AREA) or "")
        ).strip()
        prev_last = self._last_populated_remote_area_id
        prev_pin = self._remote_session_area_id
        direct = resolve_effective_remote_entities(
            self.hass,
            all_inventory=all_inv,
            groups=groups,
            mode=mode,
            cur_area=cur_area,
        )
        if direct:
            if cur_area:
                self._last_populated_remote_area_id = cur_area
                if self._remote_session_active:
                    self._remote_session_area_id = cur_area
        elif (
            self._remote_session_active
            and self._remote_session_area_id
            and mode != "all"
            and not mode.startswith("group:")
        ):
            pinned = resolve_effective_remote_entities(
                self.hass,
                all_inventory=all_inv,
                groups=groups,
                mode=mode,
                cur_area=self._remote_session_area_id,
            )
            if not pinned:
                if self._last_populated_remote_area_id == self._remote_session_area_id:
                    self._last_populated_remote_area_id = ""
                self._remote_session_area_id = ""
        changed = (
            self._last_populated_remote_area_id != prev_last
            or self._remote_session_area_id != prev_pin
        )
        if changed:
            self._cached_remote_catalog_payload = None
            self._cached_remote_live_payload = None
            self.schedule_persist_runtime_state()
        return changed

    def get_effective_remote_entities_for_device(self) -> list[str]:
        all_inv = self.get_remote_entities_list()
        groups = self.remote_groups
        mode = self.device_remote_group
        cur_area = (
            self.active_area_id or str(self.get_opt(CONF_DEFAULT_AREA) or "")
        ).strip()
        direct = resolve_effective_remote_entities(
            self.hass,
            all_inventory=all_inv,
            groups=groups,
            mode=mode,
            cur_area=cur_area,
        )
        if direct:
            return direct
        if (
            self._remote_session_active
            and self._remote_session_area_id
            and mode != "all"
            and not mode.startswith("group:")
        ):
            pinned = resolve_effective_remote_entities(
                self.hass,
                all_inventory=all_inv,
                groups=groups,
                mode=mode,
                cur_area=self._remote_session_area_id,
            )
            if pinned:
                return pinned
        return direct

    def get_remote_slots(self) -> list[dict[str, str]]:
        return [
            resolve_remote_slot_pair(self.hass, eid)
            for eid in self.get_effective_remote_entities_for_device()[:REMOTE_MAX_RECORDS]
        ]

    def get_remote_catalog_payload(self) -> tuple[str | None, dict[str, Any]]:
        return build_remote_catalog_payload(self)

    def get_remote_live_payload(self) -> tuple[str | None, dict[str, Any]]:
        return build_remote_live_payload(self)

    def get_area_telemetry_payload(self) -> tuple[str, dict[str, Any]]:
        return build_area_telemetry_payload(self)

    def get_device_media_urls_payload(self) -> tuple[str, dict[str, Any]]:
        return build_device_media_urls_payload(self)

    def get_device_runtime_config_payload(self) -> tuple[str, dict[str, Any]]:
        return build_device_runtime_config_payload(self)

    def get_home_hub_catalog_payload(self) -> tuple[str, dict[str, Any]]:
        return build_home_hub_catalog_payload(self)

    def get_home_hub_live_payload(self) -> tuple[str, dict[str, Any]]:
        return build_home_hub_live_payload(self)

    def get_cameras_catalog_payload(self) -> tuple[str, dict[str, Any]]:
        return build_cameras_catalog_payload(self)

    def get_cameras_live_payload(self) -> tuple[str, dict[str, Any]]:
        return build_cameras_live_payload(self)

    def get_active_media_payload(self) -> tuple[str | None, dict[str, Any]]:
        return build_active_media_payload(self)

    @callback
    def apply_calendar_snapshot(
        self, records: list[dict[str, Any]], raw_rows: list[dict[str, Any]]
    ) -> None:
        apply_coordinator_calendar_snapshot(self, records, raw_rows)

    async def async_refresh_calendar_agenda(
        self, days: int = 30, *, exclude_subentry_id: str | None = None
    ) -> None:
        await async_refresh_coordinator_calendar(
            self, days=days, exclude_subentry_id=exclude_subentry_id
        )

    async def async_push_calendar_window(
        self,
        *,
        req_id: int = 0,
        start_date_raw: str = "",
        end_date_raw: str = "",
        days: int = 30,
        prefetched_events: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        """Fetch a bounded date window of calendar events and push chunks to `latter_set_calendar_view`."""
        await async_push_coordinator_calendar_window(
            self,
            lock=self._cal_view_push_lock,
            is_cleaned_up=lambda: self._cleaned_up,
            req_id=req_id,
            start_date_raw=start_date_raw,
            end_date_raw=end_date_raw,
            days=days,
            prefetched_events=prefetched_events,
        )

    def get_calendar_agenda_payload(self) -> tuple[int, dict[str, Any]]:
        return build_calendar_agenda_payload(self)

    @callback
    def apply_weather_snapshot(
        self, weather_ent: str | None, snap: tuple[list[dict[str, Any]], dict[str, Any]] | None
    ) -> None:
        apply_coordinator_weather_snapshot(self, weather_ent, snap)

    async def async_refresh_weather_forecast(self) -> None:
        await async_refresh_coordinator_weather(self)

    # -----------------------------------------------------------------------
    # Setup, Options Reconciliation, Listeners, BLE Tracker Sync & Cleanup
    # -----------------------------------------------------------------------

    def _capture_structural_snapshot(self) -> dict[str, Any]:
        return {
            CONF_DEVICE_SLUG: self.device_slug,
            CONF_ESPHOME_DEVICE_ID: str(
                self.get_opt(CONF_ESPHOME_DEVICE_ID, "") or ""
            ).strip(),
        }

    def has_structural_changes(self) -> bool:
        return self._capture_structural_snapshot() != self._structural_snapshot

    def _capture_options_snapshot(self) -> dict[str, Any]:
        sub = self._live_subentry()
        return {
            "title": str(sub.title or ""),
            "data": dict(sub.data),
        }

    def has_option_changes(self) -> bool:
        if self._suppress_update_listener_apply:
            return False
        return self._capture_options_snapshot() != self._applied_options_snapshot

    def _build_persisted_snapshot(self) -> dict[str, Any]:
        return build_persisted_snapshot(
            self,
            runtime=self._runtime,
            persisted_media_position=self._persisted_media_position,
            entered_hibernate=self._entered_hibernate,
            matched_ble_addresses=self._matched_ble_addresses,
        )

    def _set_persisted_media_position(self, value: float) -> None:
        self._persisted_media_position = value

    def _set_matched_ble_addresses(self, addrs: list[str]) -> None:
        self._matched_ble_addresses = addrs

    def _apply_stored_runtime(self, stored: dict[str, Any]) -> None:
        apply_stored_runtime(
            self,
            stored,
            runtime=self._runtime,
            set_persisted_media_position=self._set_persisted_media_position,
            set_entered_hibernate=self._set_entered_hibernate,
            set_matched_ble_addresses=self._set_matched_ble_addresses,
        )

    async def async_flush_runtime_state(self) -> None:
        """Flush persisted runtime state immediately (backup / reload / unload)."""
        self.sync_persisted_media_position()
        await self._runtime.async_flush(self._build_persisted_snapshot())

    async def async_flush_runtime_state_if_dirty(self) -> None:
        """Flush persisted runtime state only when a delayed save is pending."""
        if self._runtime.is_dirty:
            self.sync_persisted_media_position()
            await self._runtime.async_flush_if_dirty(self._build_persisted_snapshot())

    def _init_startup_speaker_and_area(self) -> None:
        self.async_heal_renamed_local_speaker()
        self._configured_default_speaker = self._resolved_configured_default_speaker()
        local_spk = self.local_speaker
        if not (
            local_spk
            or esphome_service(self.hass, self.esphome_device_id, "latter_set_slots")
        ):
            self.apply_active_speaker_change(
                "",
                update_last_speaker=False,
                persist=False,
            )
            self.last_speaker = ""
        else:
            if not self.active_speaker:
                self.apply_active_speaker_change(
                    self._configured_default_speaker,
                    update_last_speaker=False,
                    persist=False,
                )
            enforce_local_speaker_if_remote_idle(self, "ha_startup")
            if not self.last_speaker:
                self.last_speaker = self.active_speaker

        prev_stored_active = self.active_area_id
        esp_dev = get_bound_esphome_device(self.hass, self.esphome_device_id)
        esp_area = str(esp_dev.area_id or "").strip() if esp_dev else ""
        conf_area = str(self.get_opt(CONF_DEFAULT_AREA) or "").strip()
        if not self.is_ble_tag and not self.native_ble_tracking_enabled:
            static_area = esp_area or conf_area
            self.active_area_id = static_area or None
            if static_area != conf_area:
                self.update_device_config(
                    {**self.device_data, CONF_DEFAULT_AREA: static_area},
                    bump_prefs_seq=False,
                    mark_applied=True,
                )
            self._configured_default_area = static_area
            self._configured_ble_tracking = False
            if static_area and self.esphome_device_id:
                sync_esphome_device_area(
                    self.hass,
                    self.esphome_device_id,
                    static_area,
                    require_ble_proxy_area=False,
                )
        else:
            proxy_areas = get_ble_proxy_area_ids(self.hass) | get_ble_signature_area_ids(
                self.hass
            )
            if (
                not conf_area
                and self.active_area_id
                and proxy_areas
                and self.active_area_id not in proxy_areas
            ):
                self.active_area_id = None
            if not self.active_area_id:
                self.active_area_id = (conf_area or esp_area) or None
            self._configured_default_area = conf_area
            self._configured_ble_tracking = self.native_ble_tracking_enabled
        if self.active_area_id != prev_stored_active:
            self.schedule_persist_runtime_state()

    async def _async_sync_startup_feeds(self) -> None:
        if (sys_obj := get_latter_system(self.hass)) is not None:
            sys_obj.bind_feed_listeners()
            if sys_obj.weather_loaded:
                self.apply_weather_snapshot(
                    sys_obj.weather_entity, sys_obj.weather_snapshot
                )
            else:
                await self.async_refresh_weather_forecast()
            if sys_obj.calendar_loaded:
                self.apply_calendar_snapshot(
                    sys_obj.calendar_records, sys_obj.calendar_raw_rows
                )
            else:
                await self.async_refresh_calendar_agenda()
            return
        await self.async_refresh_weather_forecast()
        await self.async_refresh_calendar_agenda()

    async def async_setup(self) -> None:
        """Load persisted runtime state, bind listeners, and seed Protocol v1 domains."""
        if self._rpc_receiver is None and (
            rpc_factory := get_rpc_receiver_factory()
        ) is not None:
            self._rpc_receiver = rpc_factory(self.hass, self)

        await self._url_signer.async_prime_lan_base_url()
        self._apply_stored_runtime(await self._runtime.async_load())
        self.refresh_pin_session_key()
        self._sync_outdated_firmware_issue()
        self.reconcile_capability_entities()
        self._structural_snapshot = self._capture_structural_snapshot()
        self._runtime.seed_snapshot(self._build_persisted_snapshot())
        self._init_startup_speaker_and_area()
        self.async_sync_ha_device_areas()
        self.refresh_remote_session_pinning()
        self._bind_all_listeners()
        self.sync_ble_tracker()
        if not self.is_ble_tag:
            if self._rpc_receiver is not None:
                self._rpc_receiver.start()
            await self._async_sync_startup_feeds()
        self._applied_options_snapshot = self._capture_options_snapshot()
        async_audit_coordinator_health(self.hass, self)

    def _apply_ble_and_area_option_changes(self) -> None:
        self._configured_ble_tracking, self._configured_default_area = (
            apply_coordinator_ble_and_area_options(
                self,
                configured_ble_tracking=self._configured_ble_tracking,
                configured_default_area=self._configured_default_area,
                area_follow=self._area_follow,
                set_last_areas=self._set_last_device_areas,
                clear_active_area_cb=self._clear_active_area,
            )
        )

    def _rebind_listeners_for_device_keys(self, changed_keys: set[str] | None) -> None:
        if self.is_ble_tag:
            return
        if changed_keys is None:
            self._bind_all_listeners()
            return
        if changed_keys & _DEV_SPEAKER_KEYS:
            bind_coordinator_speaker_listener(self)
        if changed_keys & _DEV_AREA_LISTENER_KEYS:
            bind_coordinator_area_listeners(self)
        if changed_keys & _DEV_DOORBELL_KEYS:
            bind_coordinator_doorbell_listener(self)
        if changed_keys & _DEV_WALLPAPER_KEYS:
            self.bind_wallpaper_cycle_timer()
        if changed_keys & _DEV_SCREENSAVER_KEYS:
            self.bind_screensaver_cycle_timer()

    def _rebind_listeners_for_global_keys(self, changed_keys: set[str] | None) -> None:
        if self.is_ble_tag:
            return
        if changed_keys is None:
            self._bind_all_listeners()
            return
        if changed_keys & _GLOBAL_SPEAKER_LISTENER_KEYS:
            bind_coordinator_speaker_listener(self)
        if changed_keys & _GLOBAL_AREA_LISTENER_KEYS:
            bind_coordinator_area_listeners(self)
        if changed_keys & _GLOBAL_DOORBELL_LISTENER_KEYS:
            bind_coordinator_doorbell_listener(self)

    def _apply_default_speaker_option_change(self) -> bool:
        target_def_spk = self._resolved_configured_default_speaker()
        def_spk_changed = target_def_spk != self._configured_default_speaker
        self._configured_default_speaker = target_def_spk
        if (
            target_def_spk
            and target_def_spk != self.active_speaker
            and (def_spk_changed or not self.active_speaker)
        ):
            self.apply_active_speaker_change(
                target_def_spk,
                update_last_speaker=True,
                clear_transfer_hold=True,
                reset_lyrics=True,
                persist=True,
            )
            return True
        return False

    async def async_apply_options(self) -> None:
        """Apply updated subentry options in-place, diff-gating listeners, timers, BLE, and domains."""
        if self._cleaned_up:
            return
        try:
            prev_snap = self._applied_options_snapshot
            new_snap = self._capture_options_snapshot()
            self._applied_options_snapshot = new_snap
            self._suppress_update_listener_apply = False
            changed_keys = _diff_option_data_keys(prev_snap, new_snap)
            presence_changed = _presence_options_changed(prev_snap, new_snap)
            if changed_keys is None or CONF_BLE_CATEGORY in changed_keys or CONF_BLE_TARGET_ADDRESS in changed_keys:
                self._cached_effective_ble_category = None
            if changed_keys is None or bool(changed_keys & _DEV_TRANSPORT_KEYS):
                self.invalidate_bound_entity_cache()
            if (
                changed_keys is None
                or not changed_keys
                or bool(changed_keys & (_DEV_WALLPAPER_KEYS | _DEV_SCREENSAVER_KEYS))
            ):
                self._configured_wallpaper_source = reconcile_visuals_on_options_change(
                    self, self._configured_wallpaper_source
                )
            if changed_keys is None or CONF_DOORBELL_NOISE_REDUCTION in changed_keys:
                self.doorbell_noise_reduction = normalize_noise_reduction(
                    self.get_opt(
                        CONF_DOORBELL_NOISE_REDUCTION, DEFAULT_DOORBELL_NOISE_REDUCTION
                    )
                )
            if changed_keys is None or bool(changed_keys & _PRESENCE_OPTION_KEY_SET):
                self.sync_ble_tracker()
                self._apply_ble_and_area_option_changes()
            if changed_keys is None or bool(changed_keys & _DEV_REMOTE_DOMAIN_KEYS):
                self.refresh_remote_session_pinning()
            self._applied_options_snapshot = self._capture_options_snapshot()

            speaker_switched = False
            if changed_keys is None or bool(changed_keys & (_DEV_SPEAKER_KEYS | {CONF_DEFAULT_AREA})):
                speaker_switched = self._apply_default_speaker_option_change()
            self._rebind_listeners_for_device_keys(changed_keys)
            if (changed_keys is None or bool(changed_keys & _DEV_TRANSPORT_KEYS)) and self._rpc_receiver is not None:
                self._rpc_receiver.rebind()
            if changed_keys is None or bool(changed_keys & {CONF_BLE_BEACON_UUID, CONF_NATIVE_BLE_TRACKING}):
                await self.async_push_beacon_uuid()
            if self._cleaned_up:
                return
            if presence_changed:
                get_ble_fabric(self.hass).notify_occupancy_listeners()
            if changed_keys is None or bool(changed_keys - _DEV_KNOWN_OPTION_KEYS):
                self.async_notify_listeners()
            elif not changed_keys:
                if presence_changed or speaker_switched:
                    self.async_update_listeners()
            else:
                dirty_domains = _compute_device_dirty_domains(changed_keys)
                if dirty_domains:
                    self.invalidate_domains(
                        *dirty_domains,
                        persist=bool(presence_changed or speaker_switched),
                    )
                else:
                    self.async_update_listeners()
        finally:
            self._suppress_update_listener_apply = False

    async def async_on_global_config_updated(
        self,
        changed_keys: set[str] | None = None,
        *,
        skip_shared_feed_refresh: bool = False,
    ) -> None:
        """Refresh only BLE, listeners, feeds, and Protocol v1 domains impacted by `changed_keys`."""
        if self._cleaned_up:
            return
        if changed_keys is not None and (not changed_keys or changed_keys <= _GLOBAL_NOOP_COORDINATOR_KEYS):
            return
        if (
            changed_keys is None or CONF_SYSTEM_BLE_UUID in changed_keys
        ) and not self.is_ble_tag:
            self.sync_ble_tracker()
        elif self._ble_tracker is not None and (
            changed_keys is None or bool(changed_keys & _GLOBAL_BLE_SPATIAL_KEYS)
        ):
            self._ble_tracker.configure_spatial_engine(
                scanner_offsets=self.ble_scanner_offsets,
                area_signatures=self.ble_area_signatures,
                ref_power_dbm=self.ble_ref_power,
                attenuation=self.ble_attenuation,
                max_radius_m=self.ble_max_radius_m,
                max_velocity_mps=self.ble_max_velocity_mps,
                away_timeout_s=float(self.ble_away_timeout_s),
            )
        if changed_keys is None or CONF_BLE_AREA_SIGNATURES in changed_keys:
            get_ble_fabric(self.hass).notify_ble_areas_changed()
        if changed_keys is None or CONF_DOORBELL_NOISE_REDUCTION in changed_keys:
            self.doorbell_noise_reduction = normalize_noise_reduction(
                self.get_opt(
                    CONF_DOORBELL_NOISE_REDUCTION, DEFAULT_DOORBELL_NOISE_REDUCTION
                )
            )
        if changed_keys is None or bool(changed_keys & _GLOBAL_REMOTE_DOMAIN_KEYS):
            self.refresh_remote_session_pinning()
        if changed_keys is None or bool(
            changed_keys
            & (
                _GLOBAL_SPEAKER_LISTENER_KEYS
                | _GLOBAL_AREA_LISTENER_KEYS
                | _GLOBAL_DOORBELL_LISTENER_KEYS
            )
        ):
            self._rebind_listeners_for_global_keys(changed_keys)
        if not self.is_ble_tag:
            if changed_keys is None or CONF_SYSTEM_BLE_UUID in changed_keys:
                await self.async_push_beacon_uuid()
            if not skip_shared_feed_refresh:
                sys_obj = get_latter_system(self.hass)
                if changed_keys is None or CONF_WEATHER_ENTITY in changed_keys:
                    await (
                        sys_obj.async_refresh_weather_forecast(coalesce=True)
                        if sys_obj
                        else self.async_refresh_weather_forecast()
                    )
                if changed_keys is None or CONF_CALENDAR_ENTITIES in changed_keys:
                    await (
                        sys_obj.async_refresh_calendar_agenda(coalesce=True)
                        if sys_obj
                        else self.async_refresh_calendar_agenda()
                    )
        if changed_keys is None:
            self.async_notify_listeners()
        else:
            dirty_domains = _compute_global_dirty_domains(changed_keys)
            if dirty_domains:
                self.invalidate_domains(*dirty_domains, persist=False)
            elif CONF_DEVICE_GROUPS in changed_keys or bool(changed_keys & _GLOBAL_BLE_SPATIAL_KEYS):
                self.async_update_listeners()
        if (
            (changed_keys is None or CONF_AREA_PINNED_ENTITIES in changed_keys)
            and not self.is_ble_tag
            and self.on_area_changed_push_slots is not None
        ):
            self.create_background_task(
                self.on_area_changed_push_slots(self),
                f"latter_area_pinned_slots_{self.device_slug}",
            )

    @callback
    def _on_ble_address_matched(self, addr: str) -> None:
        norm = str(addr or "").strip().upper()
        if not norm:
            return
        if self._matched_ble_addresses and self._matched_ble_addresses[0] == norm:
            return
        self._matched_ble_addresses = [
            norm,
            *(a for a in self._matched_ble_addresses if a != norm),
        ][:_PERSISTED_MATCHED_BLE_MAX]
        self.schedule_persist_runtime_state()

    @callback
    def _bind_all_listeners(self) -> None:
        if self.is_ble_tag:
            return
        bind_coordinator_speaker_listener(self)
        bind_coordinator_area_listeners(self)
        bind_coordinator_doorbell_listener(self)
        self.bind_wallpaper_cycle_timer()
        self.bind_screensaver_cycle_timer()

    @callback
    def _clear_matched_ble_addresses(self) -> None:
        if self._matched_ble_addresses:
            self._matched_ble_addresses = []
            self.schedule_persist_runtime_state()

    @callback
    def sync_ble_tracker(self) -> None:
        """Start, stop, or reconfigure the native BLE spatial tracker from current options."""
        self._ble_tracker = sync_coordinator_ble_tracker(
            self,
            self._ble_tracker,
            initial_matched_addresses=self._matched_ble_addresses,
            on_area_detected=self._async_on_native_ble_area_detected,
            on_address_matched=self._on_ble_address_matched,
            clear_matched_addresses=self._clear_matched_ble_addresses,
        )

    @callback
    async def async_remove_runtime_store(self) -> None:
        """Close and delete `.storage/latter.runtime.<subentry_id>` when this subentry is removed."""
        await self._runtime.async_remove()

    def async_cleanup(self) -> None:
        """Cancel all debouncers, background tasks, BLE trackers, and state listeners."""
        self._cleaned_up = True
        self._runtime.close()
        self._notify_debouncer.async_cancel()
        self.cancel_browse_tasks()
        self.cancel_background_tasks()
        self._area_follow.cancel()
        self.invalidate_bound_entity_cache()
        self._doorbell_ring_cooldown_until.clear()
        if (dd := peek_domain_data(self.hass)) is not None:
            dd.slot_push_failures.pop(self.subentry_id, None)
            dd.slot_push_last_warn.pop(self.subentry_id, None)
            if not self.is_ble_tag:
                cam_hub = dd.camera_hub
                revoke_dev = getattr(cam_hub, "revoke_device_streams", None)
                if callable(revoke_dev):
                    revoke_dev(self.subentry_id)
                aud_mgr = dd.camera_audio_manager
                if (
                    aud_mgr is not None
                    and hasattr(aud_mgr, "has_active_stream")
                    and aud_mgr.has_active_stream(self.subentry_id)
                ):
                    self.hass.async_create_task(
                        aud_mgr.async_stop_device(self.subentry_id),
                        f"latter_cleanup_audio_{self.device_slug}",
                    )
        if self._rpc_receiver is not None:
            self._rpc_receiver.stop()
        if self._doorbell_reply_task is not None and not self._doorbell_reply_task.done():
            self._doorbell_reply_task.cancel()
        self._doorbell_reply_task = None
        if self._queue_transfer_task is not None and not self._queue_transfer_task.done():
            self._queue_transfer_task.cancel()
        self._queue_transfer_task = None
        if self._ble_tracker is not None:
            self._ble_tracker.async_stop()
            self._ble_tracker = None
        for attr in (
            "_unsub_speaker_state",
            "_unsub_alarm_state",
            "_unsub_remotes_state",
            "_unsub_shortcuts_state",
            "_unsub_area_entities_state",
            "_unsub_area_debounce",
            "_unsub_wallpaper_timer",
            "_unsub_screensaver_timer",
            "_unsub_doorbell_ring_state",
            "_unsub_reconnect_post_delay",
            "_unsub_media_handoff_dwell",
            "_unsub_transfer_spinup_refresh",
            "_unsub_doorbell_listen_watchdog",
        ):
            if (unsub := getattr(self, attr, None)) is not None:
                unsub()
                setattr(self, attr, None)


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
