"""Device configuration, preference convergence, option diffing, telemetry/timers, and `device_hello`."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import contextlib
import copy
from datetime import datetime, timedelta
import json
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from ..areas.telemetry import bind_coordinator_area_listeners
from ..config_defaults import compute_hardware_defaults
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
    CONF_AUTO_BLE_PENDING,
    CONF_AUTO_GROUP_PENDING,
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
    DEFAULT_BROADCAST_PHRASES,
    DEFAULT_DEVICE_GROUP,
    DEFAULT_DEVICE_REMOTE_GROUP,
    DEFAULT_DOORBELL_REPLY_PHRASES,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES,
    DEFAULT_NATIVE_BLE_TRACKING,
    DEFAULT_SECURITY_PIN_POLICY,
    DEFAULT_TOOLS_ITEMS,
    DOMAIN,
    MIN_PROTOCOL_REV,
    SUPPORTED_PROTOCOL_REV,
)
from ..doorbell import bind_coordinator_doorbell_listener
from ..groups.device_groups import (
    active_group_keys,
    get_device_groups,
    resolve_effective_device_group,
)
from ..hub_registry import (
    get_latter_system,
    peek_domain_data,
    peek_global_config,
)
from ..identity import get_bound_esphome_device
from ..intercom.call_hub import peek_call_hub
from ..media.playback import bind_coordinator_speaker_listener
from ..presence.ble_fabric import get_ble_fabric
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
    parse_bool,
    parse_dirty_prefs_records,
    parse_opt_bool,
    parse_opt_round_int,
)
from ..protocol_policy import (
    PinLockoutTracker,
    effective_security_pin_policy,
    normalize_security_pin_policy,
)
from ..protocol_specs import (
    DEVICE_PREF_KEYS,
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
)
from ..repairs_keys import (
    ISSUE_INTEGRATION_UPDATE_RECOMMENDED,
    ISSUE_OUTDATED_FIRMWARE,
    ISSUE_ROLLED_BACK,
    device_health_issue_id,
    evaluate_device_health,
    integration_update_recommended_issue_id,
    outdated_firmware_issue_id,
    parse_device_health,
    parse_firmware_protocol_rev,
)
from ..studio.settings_cleaners import clean_device_settings
from .device_sync import capability_fingerprint, reconcile_capability_entities
from .timer_sync import async_execute_timer_action

if TYPE_CHECKING:
    from .core import LatterCoordinator

RECONNECT_SYNC_DEDUP_S: Final = 5.0
_HEX_COLOR_LEN: Final = 7
_SYSTEM_CAMERAS_MAX: Final = int(STUDIO_LIMITS["system_cameras_max"])
_SYSTEM_REMOTES_MAX: Final = int(STUDIO_LIMITS["system_remotes_max"])
_REMOTE_GROUPS_MAX: Final = int(STUDIO_LIMITS["remote_groups_max"])
_VOLUME_OVERRIDES_MAX: Final = int(STUDIO_LIMITS["volume_overrides_max"])
_BROADCAST_SPEAKERS_MAX: Final = int(STUDIO_LIMITS["broadcast_speakers_max"])
_SCREENSAVER_GRID_MAX: Final = PROTOCOL_LIMITS["screensaver_camera_grid_max"]

_PRESENCE_OPTION_KEYS: Final[tuple[str, ...]] = (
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
_PRESENCE_OPTION_KEY_SET: Final[frozenset[str]] = frozenset(_PRESENCE_OPTION_KEYS)

_GLOBAL_BLE_SPATIAL_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_BLE_SCANNER_OFFSETS,
        CONF_BLE_AREA_SIGNATURES,
        CONF_BLE_ATTENUATION,
        CONF_BLE_MAX_RADIUS_M,
        CONF_BLE_MAX_VELOCITY_MPS,
        CONF_BLE_AWAY_TIMEOUT_S,
    }
)
_GLOBAL_SPEAKER_LISTENER_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_VOLUME_OVERRIDES}
)
_GLOBAL_AREA_LISTENER_KEYS: Final[frozenset[str]] = frozenset(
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
_GLOBAL_DOORBELL_LISTENER_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_CAMERA_ENTITIES, CONF_CAMERA_CONFIGS, CONF_VOLUME_OVERRIDES}
)
_GLOBAL_REMOTE_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_REMOTES_LIST, CONF_REMOTE_GROUPS, CONF_VOLUME_OVERRIDES}
)
_GLOBAL_AREA_TELEMETRY_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_AREA_ILLUMINANCE_CONFIG,
        CONF_AREA_CLIMATE_CONFIG,
        CONF_AREA_PINNED_ENTITIES,
    }
)
_GLOBAL_RUNTIME_CONFIG_KEYS: Final[frozenset[str]] = frozenset(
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
_GLOBAL_HOME_HUB_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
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
_GLOBAL_CAMERAS_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_CAMERA_ENTITIES,
        CONF_CAMERA_CONFIGS,
        CONF_DOORBELL_REPLY_PHRASES,
        CONF_DOORBELL_NOISE_REDUCTION,
        CONF_VOLUME_OVERRIDES,
    }
)
_GLOBAL_PREFS_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_CUSTOM_COLORS, CONF_SECURITY_PIN_HASH}
)
_GLOBAL_NOOP_COORDINATOR_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_IGNORED_DISCOVERED_DEVICES, CONF_AREA_FUSION_CONFIG, CONF_TTS_ENTITY}
)

_DEV_WALLPAPER_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_WALLPAPER_MODE,
        CONF_WALLPAPER_SOURCE,
        CONF_WALLPAPER_COLLECTION,
        CONF_WALLPAPER_FAVORITES,
        CONF_WALLPAPER_CYCLE_MINUTES,
    }
)
_DEV_SCREENSAVER_PHOTO_KEYS: Final[frozenset[str]] = frozenset(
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
_DEV_SCREENSAVER_CAMERA_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_SCREENSAVER_CAMERA_ENTITY,
        CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    }
)
_DEV_SCREENSAVER_KEYS: Final[frozenset[str]] = (
    _DEV_SCREENSAVER_PHOTO_KEYS | _DEV_SCREENSAVER_CAMERA_KEYS
)
_DEV_SPEAKER_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_DEFAULT_SPEAKER, CONF_MA_PLAYER_ENTITY}
)
_DEV_AREA_LISTENER_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_DEFAULT_AREA,
        CONF_NATIVE_BLE_TRACKING,
        CONF_DOCK_ITEMS,
        CONF_PINNED_ITEMS,
        CONF_DEVICE_REMOTE_GROUP,
    }
)
_DEV_DOORBELL_KEYS: Final[frozenset[str]] = frozenset(
    {
        CONF_CAMERA_VISIBLE_ENTITIES,
        CONF_CAMERA_CAROUSEL_ENTITIES,
        CONF_CAMERA_PINNED_ENTITY,
        CONF_DOORBELL_NOISE_REDUCTION,
    }
)
_DEV_TRANSPORT_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_ESPHOME_DEVICE_ID, CONF_DEVICE_SLUG}
)
_DEV_SHORTCUTS_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_DOCK_ITEMS, CONF_PINNED_ITEMS, CONF_PINNED_PAGE_TITLES}
)
_DEV_REMOTE_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_DEVICE_REMOTE_GROUP, CONF_DEFAULT_AREA, CONF_NATIVE_BLE_TRACKING}
)
_DEV_MEDIA_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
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
_DEV_AREA_TELEMETRY_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_DEFAULT_AREA, CONF_NATIVE_BLE_TRACKING, CONF_AREA_CATEGORIES}
)
_DEV_MEDIA_URL_KEYS: Final[frozenset[str]] = (
    _DEV_WALLPAPER_KEYS | _DEV_SCREENSAVER_PHOTO_KEYS
)
_DEV_RUNTIME_CONFIG_KEYS: Final[frozenset[str]] = frozenset(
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
_DEV_AREA_DOMAIN_KEYS: Final[frozenset[str]] = (
    _DEV_AREA_TELEMETRY_KEYS | _DEV_MEDIA_URL_KEYS | _DEV_RUNTIME_CONFIG_KEYS
)
_DEV_HOME_HUB_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_HOME_CATEGORIES, CONF_BROADCAST_SPEAKER_ENTITIES}
)
_DEV_CAMERAS_DOMAIN_KEYS: Final[frozenset[str]] = (
    _DEV_DOORBELL_KEYS | _DEV_SCREENSAVER_CAMERA_KEYS
)
_DEV_PREFS_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    DEVICE_PREF_KEYS
) | frozenset(
    {
        CONF_DEVICE_CUSTOM_COLOR,
        CONF_NATIVE_BLE_TRACKING,
        CONF_DEVICE_GROUP,
        CONF_DO_NOT_DISTURB,
        CONF_TOOLS_ITEMS,
        CONF_GAMES_ITEMS,
    }
)
_DEV_KNOWN_OPTION_KEYS: Final[frozenset[str]] = (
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


def _parse_nonneg_kb(val: Any) -> int | None:
    parsed = parse_opt_round_int(val)
    return parsed if parsed is not None and parsed >= 0 else None


def _diff_option_data_keys(
    prev_snap: Mapping[str, Any], new_snap: Mapping[str, Any]
) -> set[str] | None:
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
        dirty.extend(("cameras_catalog", "intercom_call"))
    if changed_keys & _DEV_MEDIA_DOMAIN_KEYS:
        dirty.append("active_media")
    if changed_keys & _DEV_REMOTE_DOMAIN_KEYS:
        dirty.extend(("remote_catalog", "remote_live"))
    if changed_keys & _DEV_SHORTCUTS_DOMAIN_KEYS:
        dirty.append("shortcuts")
    return tuple(dict.fromkeys(dirty))


def _compute_global_dirty_domains(changed_keys: set[str]) -> tuple[str, ...]:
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
        dirty.extend(("cameras_catalog", "intercom_call"))
    if changed_keys & _GLOBAL_SPEAKER_LISTENER_KEYS:
        dirty.append("active_media")
    if changed_keys & _GLOBAL_REMOTE_DOMAIN_KEYS:
        dirty.extend(("remote_catalog", "remote_live"))
    return tuple(dict.fromkeys(dirty))


def _presence_options_changed(
    prev_snap: Mapping[str, Any], new_snap: Mapping[str, Any]
) -> bool:
    if prev_snap.get("title") != new_snap.get("title"):
        return True
    prev_data = prev_snap.get("data")
    new_data = new_snap.get("data")
    if not isinstance(prev_data, Mapping) or not isinstance(new_data, Mapping):
        return True
    return any(prev_data.get(k) != new_data.get(k) for k in _PRESENCE_OPTION_KEYS)


def compute_changed_pref_keys(
    prev: Mapping[str, Any], merged_data: Mapping[str, Any]
) -> list[str]:
    """Return the preference keys whose semantic values differ between `prev` and `merged_data`."""
    changed: list[str] = [
        key
        for key in DEVICE_PREF_KEYS
        if resolve_device_pref_value(merged_data, key)
        != resolve_device_pref_value(prev, key)
    ]
    if bool(
        merged_data.get(CONF_NATIVE_BLE_TRACKING, DEFAULT_NATIVE_BLE_TRACKING)
    ) != bool(prev.get(CONF_NATIVE_BLE_TRACKING, DEFAULT_NATIVE_BLE_TRACKING)):
        changed.append(CONF_NATIVE_BLE_TRACKING)
    if (
        str(merged_data.get(CONF_DEVICE_CUSTOM_COLOR) or "").strip().upper()
        != str(prev.get(CONF_DEVICE_CUSTOM_COLOR) or "").strip().upper()
    ):
        changed.append(CONF_DEVICE_CUSTOM_COLOR)
    for csv_key, csv_default, csv_norm in (
        (CONF_TOOLS_ITEMS, DEFAULT_TOOLS_ITEMS, normalize_tools_items),
        (CONF_GAMES_ITEMS, DEFAULT_GAMES_ITEMS, normalize_games_items),
    ):
        try:
            new_csv = csv_norm(merged_data.get(csv_key, csv_default))
        except ValueError:
            new_csv = csv_default
        try:
            old_csv = csv_norm(prev.get(csv_key, csv_default))
        except ValueError:
            old_csv = csv_default
        if new_csv != old_csv:
            changed.append(csv_key)
    return changed


def resolve_next_display_power(
    current_power_state: int, power_state: Any, screensaver_active: Any
) -> int:
    """Compute the next canonical display power state (`0`=awake, `1`=screensaver, `2`=off)."""
    next_power = current_power_state
    if power_state is not None and not isinstance(power_state, bool):
        try:
            parsed_p = int(float(power_state))
            if parsed_p in (0, 1, 2):
                next_power = parsed_p
        except (TypeError, ValueError):
            pass
    elif screensaver_active is not None:
        next_power = 1 if parse_bool(screensaver_active) else 0
    if (
        screensaver_active is not None
        and next_power == 0
        and parse_bool(screensaver_active)
    ):
        next_power = 1
    return next_power


def apply_device_telemetry_update(
    coord: LatterCoordinator, payload: Mapping[str, Any]
) -> None:
    """Apply live `device_telemetry` RPC diagnostics and update hibernate/BLE state."""
    raw_link = payload.get("link_json")
    link_dict: dict[str, Any] = {}
    if isinstance(raw_link, Mapping):
        link_dict = dict(raw_link)
    elif isinstance(raw_link, str) and raw_link.strip().startswith("{"):
        try:
            parsed_link = json.loads(raw_link)
            if isinstance(parsed_link, dict):
                link_dict = parsed_link
        except (TypeError, ValueError):
            link_dict = {}

    link_state = str(link_dict.get("state") or "").strip().lower()
    hib_changed = False
    if link_state == "hibernating":
        if not coord.transport.entered_hibernate:
            coord.transport.entered_hibernate = True
            hib_changed = True
            coord.schedule_persist_runtime_state()
    elif link_dict and coord.transport.entered_hibernate:
        coord.transport.entered_hibernate = False
        hib_changed = True
        coord.schedule_persist_runtime_state()
    if hib_changed and (hub := peek_call_hub(coord.hass, coord.site_id)) is not None:
        hub.invalidate_site_peers()

    prev_ble = coord.prefs.device_telemetry.get("ble_active")
    ble_active = parse_opt_bool(payload.get("ble_active"))
    ble_tracker = coord.presence.ble_tracker
    if prev_ble is not True and ble_active is True and ble_tracker is not None:
        ble_tracker.note_ble_radio_active(time.monotonic())

    coord.prefs.device_telemetry = {
        "link": link_dict,
        "int_ram_free_kb": _parse_nonneg_kb(payload.get("int_ram_free_kb")),
        "int_ram_min_kb": _parse_nonneg_kb(payload.get("int_ram_min_kb")),
        "int_ram_largest_kb": _parse_nonneg_kb(
            payload.get("int_ram_largest_kb")
        ),
        "psram_min_kb": _parse_nonneg_kb(payload.get("psram_min_kb")),
        "ble_active": ble_active,
        "profiler_on": bool(parse_opt_bool(payload.get("profiler_on"))),
    }
    coord.prefs.has_device_telemetry = True
    coord.async_update_listeners()


def apply_device_health_update(
    coord: LatterCoordinator, manifest: dict[str, Any], boot_id: str
) -> None:
    """Evaluate `device_hello` reset/crash/rollback metadata and sync HA Repairs."""
    if (
        boot_id
        and coord.prefs.last_device_health is not None
        and coord.prefs.last_device_health.get("boot_id") == boot_id
    ):
        return
    health = parse_device_health(manifest)
    reported_at = dt_util.now().isoformat(timespec="seconds")
    coord.prefs.last_device_health = {
        "boot_id": boot_id,
        "core_rev": health.core_rev,
        "reset": health.reset,
        "crash": health.crash,
        "rollback": health.rollback,
        "reported_at": reported_at,
    }
    coord.schedule_persist_runtime_state()
    actions = evaluate_device_health(health)
    for kind in actions.delete_issues:
        ir.async_delete_issue(
            coord.hass,
            DOMAIN,
            device_health_issue_id(kind, coord.subentry_id),
        )
    entry_id = getattr(getattr(coord, "entry", None), "entry_id", None)
    config_entry_id = entry_id if isinstance(entry_id, str) and entry_id else None
    for kind, extra in actions.raise_issues.items():
        ir.async_create_issue(
            coord.hass,
            DOMAIN,
            device_health_issue_id(kind, coord.subentry_id),
            config_entry_id=config_entry_id,
            is_fixable=True,
            severity=(
                ir.IssueSeverity.ERROR
                if kind == ISSUE_ROLLED_BACK
                else ir.IssueSeverity.WARNING
            ),
            translation_key=kind,
            translation_placeholders={
                "device": coord.device_title,
                "time": reported_at,
                **extra,
            },
        )


def sync_outdated_firmware_issue(coord: LatterCoordinator) -> None:
    """Create or auto-clear protocol compatibility HA Repairs for this Device."""
    if coord.is_ble_tag:
        return
    entry_id = getattr(getattr(coord, "entry", None), "entry_id", None)
    config_entry_id = entry_id if isinstance(entry_id, str) and entry_id else None
    outdated_id = outdated_firmware_issue_id(coord.subentry_id)
    newer_id = integration_update_recommended_issue_id(coord.subentry_id)
    proto_rev = parse_firmware_protocol_rev(coord.hardware_manifest)
    if proto_rev is not None and proto_rev < MIN_PROTOCOL_REV:
        ir.async_create_issue(
            coord.hass,
            DOMAIN,
            outdated_id,
            config_entry_id=config_entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_OUTDATED_FIRMWARE,
            translation_placeholders={
                "device": coord.device_title,
                "proto_rev": str(proto_rev),
                "min_proto_rev": str(MIN_PROTOCOL_REV),
            },
        )
    else:
        ir.async_delete_issue(coord.hass, DOMAIN, outdated_id)

    if proto_rev is not None and proto_rev > SUPPORTED_PROTOCOL_REV:
        ir.async_create_issue(
            coord.hass,
            DOMAIN,
            newer_id,
            config_entry_id=config_entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_INTEGRATION_UPDATE_RECOMMENDED,
            translation_placeholders={
                "device": coord.device_title,
                "proto_rev": str(proto_rev),
                "supported_proto_rev": str(SUPPORTED_PROTOCOL_REV),
            },
        )
    else:
        ir.async_delete_issue(coord.hass, DOMAIN, newer_id)


async def _async_apply_hello_manifest(
    coord: LatterCoordinator,
    boot_id: str,
    parsed: dict[str, Any],
    prev_caps: tuple[bool, bool, bool, bool],
) -> None:
    ble_tracker = coord.presence.ble_tracker
    if ble_tracker is not None:
        manifest_beacon = parsed.get("beacon")
        ble_tracker.update_manifest_beacon(
            manifest_beacon if isinstance(manifest_beacon, dict) else None
        )
    apply_device_health_update(coord, parsed, str(boot_id or "").strip())
    sync_outdated_firmware_issue(coord)
    reconcile_capability_entities(coord)
    if any(
        now_has and not prev_has
        for prev_has, now_has in zip(
            prev_caps, capability_fingerprint(coord), strict=True
        )
    ):
        await coord.async_flush_runtime_state()
        coord.hass.config_entries.async_schedule_reload(coord.entry.entry_id)


def _apply_pending_hardware_autodetect(
    coord: LatterCoordinator,
    parsed: Mapping[str, Any],
    incoming_prefs: Mapping[str, Any],
) -> bool:
    cur_data = coord.device_data
    auto_group_pending = bool(cur_data.get(CONF_AUTO_GROUP_PENDING))
    auto_ble_pending = bool(cur_data.get(CONF_AUTO_BLE_PENDING))
    if not auto_group_pending and not auto_ble_pending:
        return False

    esp_dev = get_bound_esphome_device(coord.hass, coord.esphome_device_id)
    esp_area = str(esp_dev.area_id or "").strip() if esp_dev is not None else ""
    hw_defs = compute_hardware_defaults(parsed, esp_area_id=esp_area)
    next_data: dict[str, Any] = dict(cur_data)
    next_data.pop(CONF_AUTO_GROUP_PENDING, None)
    next_data.pop(CONF_AUTO_BLE_PENDING, None)

    if auto_group_pending:
        grp_id = str(hw_defs.get(CONF_DEVICE_GROUP) or DEFAULT_DEVICE_GROUP)
        matched_grp = next(
            (g for g in get_device_groups(coord.hass) if g.get("id") == grp_id),
            None,
        )
        next_data[CONF_DEVICE_GROUP] = (
            str(matched_grp["id"])
            if matched_grp is not None
            else DEFAULT_DEVICE_GROUP
        )
        if matched_grp is not None and isinstance(
            grp_cfg := matched_grp.get("device_config"), Mapping
        ):
            for key in active_group_keys(matched_grp):
                if key in incoming_prefs:
                    continue
                if key in grp_cfg and grp_cfg[key] is not None:
                    next_data[key] = grp_cfg[key]

    if auto_ble_pending:
        has_beacon = "beacon" not in parsed or isinstance(
            parsed.get("beacon"), Mapping
        )
        is_roaming = (
            bool(hw_defs.get(CONF_NATIVE_BLE_TRACKING, False)) and has_beacon
        )
        next_data[CONF_NATIVE_BLE_TRACKING] = is_roaming
        next_data[CONF_BLE_AUTO_SWITCH] = is_roaming
        next_data[CONF_SYNC_DEVICE_AREA] = bool(
            hw_defs.get(CONF_SYNC_DEVICE_AREA, False) and has_beacon
        )
        if not next_data.get(CONF_DEFAULT_AREA) and not is_roaming:
            next_data[CONF_DEFAULT_AREA] = esp_area

    coord.prefs.update_device_config(
        next_data,
        preserve_group=True,
        bump_prefs_seq=False,
        mark_applied=False,
    )
    return True


async def _async_refresh_global_feeds(
    coord: LatterCoordinator,
    changed_keys: set[str] | None,
    *,
    skip_shared_feed_refresh: bool,
) -> None:
    if coord.is_ble_tag:
        return
    if changed_keys is None or CONF_SYSTEM_BLE_UUID in changed_keys:
        await coord.transport.async_push_beacon_uuid()
    if skip_shared_feed_refresh:
        return
    sys_obj = get_latter_system(coord.hass)
    if changed_keys is None or CONF_WEATHER_ENTITY in changed_keys:
        await (
            sys_obj.async_refresh_weather_forecast(coalesce=True)
            if sys_obj
            else coord.domain_cache.async_refresh_weather_forecast()
        )
    if changed_keys is None or CONF_CALENDAR_ENTITIES in changed_keys:
        await (
            sys_obj.async_refresh_calendar_agenda(coalesce=True)
            if sys_obj
            else coord.domain_cache.async_refresh_calendar_agenda()
        )


def _dedup_scoped_ids(raw: Any, allowed: set[str], limit: int) -> list[str]:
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


class CoordinatorPrefs:
    """Owns config serialization lock, prefs seq/convergence, option diffing, telemetry, timers, and option accessors."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize config lock, preference tracking, telemetry, timers, and snapshots."""
        self._coord = coord
        self.config_lock: asyncio.Lock = asyncio.Lock()
        self.device_config_rev: int = 1
        self.prefs_seq: int = 0
        self.prefs_key_seq: dict[str, int] = {}
        self.acked_boot_id: int = 0
        self.acked_client_seq: int = 0
        self.last_sent_prefs_map: dict[str, str] | None = None
        self.last_sent_prefs_epoch: int = 0
        self.last_sent_prefs_ack: tuple[int, int] = (0, 0)
        self.last_sent_prefs_seq: int = 0
        self.pin_lockout = PinLockoutTracker()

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
        self.last_device_health: dict[str, Any] | None = None

        self.timer_running: bool = False
        self.timer_paused: bool = False
        self.timer_remaining_sec: int = 0
        self.timer_anchor_mono: float = 0.0
        self.timer_ends_at_dt: datetime | None = None
        self.timer_ends_at_utc: str = ""
        self.timer_sync_lock: asyncio.Lock = asyncio.Lock()
        self.slot_timer_ids: dict[int, str] = {}
        self.stopwatch_running: bool = False
        self.stopwatch_paused: bool = False
        self.stopwatch_elapsed_sec: int = 0
        self.stopwatch_anchor_mono: float = 0.0
        self.stopwatch_started_at_utc: str = ""
        self.alarm_ringing: bool = False

        self.structural_snapshot: dict[str, Any] = {}
        self.applied_options_snapshot: dict[str, Any] = {}
        self._last_visible_cameras: frozenset[str] = frozenset(
            self.visible_camera_entities
        )

    async def _async_revoke_removed_camera_access(self) -> None:
        """Revoke active streams and doorbell calls only for cameras removed from this Device."""
        current_visible = frozenset(self.visible_camera_entities)
        removed = self._last_visible_cameras - current_visible
        self._last_visible_cameras = current_visible
        if not removed or self._coord.is_ble_tag:
            return
        if (dd := peek_domain_data(self._coord.hass)) is not None:
            revoke_dev = getattr(dd.camera_hub, "revoke_device_streams", None)
            if callable(revoke_dev):
                revoke_dev(self._coord.subentry_id, removed_cameras=removed)
        if (
            hub := peek_call_hub(self._coord.hass, self._coord.site_id)
        ) is not None:
            revoke_calls = getattr(
                hub, "async_revoke_doorbell_calls_for_cameras", None
            )
            if callable(revoke_calls):
                await revoke_calls(removed, subentry_id=self._coord.subentry_id)

    def _initial_brightness_pct(self) -> int:
        raw_bri = resolve_device_pref_value(
            self._coord.live_subentry_data(), "manual_brightness"
        )
        try:
            return max(1, min(100, round(float(raw_bri))))
        except (TypeError, ValueError):
            return 80

    # -----------------------------------------------------------------------
    # Snapshots, Prefs ACK & Telemetry/Timer State
    # -----------------------------------------------------------------------

    def capture_structural_snapshot(self) -> dict[str, Any]:
        return {
            CONF_DEVICE_SLUG: self._coord.device_slug,
            CONF_ESPHOME_DEVICE_ID: str(
                self._coord.get_opt(CONF_ESPHOME_DEVICE_ID, "") or ""
            ).strip(),
        }

    def has_structural_changes(self) -> bool:
        return self.capture_structural_snapshot() != self.structural_snapshot

    def capture_options_snapshot(self) -> dict[str, Any]:
        live_sub = self._coord.live_subentry()
        return {
            "title": str(live_sub.title or ""),
            "data": dict(live_sub.data),
        }

    def has_option_changes(self) -> bool:
        return self.capture_options_snapshot() != self.applied_options_snapshot

    @callback
    def mark_options_applied(self) -> None:
        self.applied_options_snapshot = self.capture_options_snapshot()

    def get_prefs_ack_pair(self) -> tuple[int, int]:
        return (self.acked_boot_id, self.acked_client_seq)

    @callback
    def record_sent_prefs_state(
        self,
        prefs_map: dict[str, str],
        epoch: int,
        ack_pair: tuple[int, int],
        seq: int,
    ) -> None:
        self.last_sent_prefs_map = dict(prefs_map)
        self.last_sent_prefs_epoch = int(epoch)
        self.last_sent_prefs_ack = (int(ack_pair[0]), int(ack_pair[1]))
        self.last_sent_prefs_seq = int(seq)

    @callback
    def clear_sent_prefs_state(self) -> None:
        self.last_sent_prefs_map = None
        self.last_sent_prefs_epoch = 0
        self.last_sent_prefs_ack = (0, 0)
        self.last_sent_prefs_seq = 0

    @callback
    def record_pref_client_ack(self, boot_id: Any, client_seq: Any) -> bool:
        """Advance cumulative `(acked_boot_id, acked_client_seq)` and return True when ACK echo warranted."""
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
        if parsed_boot != self.acked_boot_id:
            self.acked_boot_id = parsed_boot
            self.acked_client_seq = 0
            changed = True
        if parsed_seq > self.acked_client_seq:
            self.acked_client_seq = parsed_seq
            changed = True
        if changed:
            self._coord.domain_cache.clear("device_prefs")
        return parsed_seq > 0

    def is_battery_display_off_deferral_active(self) -> bool:
        """Return True while a battery-powered Device is awake on Wi-Fi with display off (`2`)."""
        return bool(
            not self._coord.is_ble_tag
            and self._coord.has_battery
            and self.display_power_state == 2
        )

    @property
    def screensaver_active(self) -> bool:
        return self.display_power_state == 1

    @property
    def do_not_disturb(self) -> bool:
        return bool(self._coord.get_device_pref(CONF_DO_NOT_DISTURB))

    @property
    def current_timer_remaining_sec(self) -> int:
        if not self.timer_running and not self.timer_paused:
            return 0
        if self.timer_paused or not self.timer_running:
            return max(0, int(self.timer_remaining_sec))
        elapsed = max(0.0, time.monotonic() - self.timer_anchor_mono)
        return max(0, round(self.timer_remaining_sec - elapsed))

    @property
    def current_stopwatch_elapsed_sec(self) -> int:
        if not self.stopwatch_running and not self.stopwatch_paused:
            return 0
        base = max(0, int(self.stopwatch_elapsed_sec))
        if not self.stopwatch_running:
            return base
        elapsed = max(0, int(time.monotonic() - self.stopwatch_anchor_mono))
        return base + elapsed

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
        self.timer_anchor_mono = now_mono
        if self.timer_running and self.timer_remaining_sec > 0:
            ends_dt = (
                now_utc + timedelta(seconds=self.timer_remaining_sec)
            ).replace(microsecond=0)
            self.timer_ends_at_dt = ends_dt
            self.timer_ends_at_utc = ends_dt.isoformat(timespec="seconds")
        else:
            self.timer_ends_at_dt = None
            self.timer_ends_at_utc = ""
        self.alarm_ringing = bool(ringing)
        self.stopwatch_running = bool(stopwatch_running)
        self.stopwatch_paused = (
            bool(stopwatch_paused) and not self.stopwatch_running
        )
        self.stopwatch_elapsed_sec = max(0, int(stopwatch_elapsed_sec or 0))
        self.stopwatch_anchor_mono = now_mono
        self.stopwatch_started_at_utc = (
            (now_utc - timedelta(seconds=self.stopwatch_elapsed_sec)).isoformat(
                timespec="seconds"
            )
            if self.stopwatch_running
            else ""
        )
        self._coord.async_update_listeners()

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
            self._coord,
            action=action,
            slot=slot,
            timer_id=timer_id,
            duration_sec=duration_sec,
            delta_sec=delta_sec,
            name=name,
        )

    @callback
    def apply_device_command_side_effects(self, cmd: str) -> None:
        if cmd == "dismiss_ringing":
            self.alarm_ringing = False
            self._coord.async_update_listeners()
        elif cmd == "cancel_timer":
            self.timer_running = False
            self.timer_paused = False
            self.timer_remaining_sec = 0
            self.timer_ends_at_dt = None
            self.timer_ends_at_utc = ""
            self._coord.async_update_listeners()
        elif cmd == "reset_stopwatch":
            self.stopwatch_running = False
            self.stopwatch_paused = False
            self.stopwatch_elapsed_sec = 0
            self.stopwatch_started_at_utc = ""
            self._coord.async_update_listeners()

    @callback
    def apply_display_state(
        self,
        power_state: Any,
        brightness_pct: Any,
        screensaver_active: Any = None,
        remote_active: Any = None,
    ) -> None:
        """Apply live `display_state` RPC telemetry (`0`=awake, `1`=screensaver, `2`=off)."""
        next_power = resolve_next_display_power(
            self.display_power_state, power_state, screensaver_active
        )
        next_bri = self.display_brightness_pct
        if brightness_pct is not None and not isinstance(brightness_pct, bool):
            try:
                parsed_b = round(float(brightness_pct))
                if parsed_b > 0:
                    next_bri = max(1, min(100, parsed_b))
            except (TypeError, ValueError):
                pass

        prev_power = self.display_power_state
        self.display_power_state = next_power
        if next_power != 0:
            self._coord.media.lyrics_watch_active = False
        self.display_brightness_pct = next_bri
        will_wake_flush = (
            prev_power == 2
            and next_power in (0, 1)
            and not self._coord.is_ble_tag
        )
        parsed_remote_active = parse_opt_bool(remote_active)
        if parsed_remote_active is not None:
            self._coord.media.set_remote_session_active(
                parsed_remote_active,
                notify=not will_wake_flush,
            )
        self._coord.async_update_listeners()
        if will_wake_flush:
            self._coord.create_background_task(
                self._coord.transport.async_flush_deferred_display_off_state(),
                f"latter_display_wake_flush_{self._coord.device_slug}",
            )

    @callback
    def apply_device_telemetry(self, payload: Mapping[str, Any]) -> None:
        """Apply live `device_telemetry` RPC diagnostics and update hibernate/BLE state."""
        apply_device_telemetry_update(self._coord, payload)

    async def async_set_screen_light(
        self, *, turn_on: bool, brightness_pct: int | None = None
    ) -> None:
        """Control the Device's display power & brightness via `latter_device_command`."""
        if turn_on:
            if brightness_pct is not None and not isinstance(
                brightness_pct, bool
            ):
                pct = max(1, min(100, round(float(brightness_pct))))
                if not await self._coord.async_send_device_command(
                    f"set_screen_bri:{pct}"
                ):
                    return
                self.display_brightness_pct = pct
            elif not await self._coord.async_send_device_command("wake_screen"):
                return
            self.display_power_state = 0
        else:
            if not await self._coord.async_send_device_command("screen_off"):
                return
            self.display_power_state = 2
            self._coord.media.lyrics_watch_active = False
        self._coord.async_update_listeners()

    async def async_set_screensaver(self, active: bool) -> None:
        """Activate or deactivate the Device screensaver via `latter_device_command`."""
        if not await self._coord.async_send_device_command(
            "activate_screensaver" if active else "deactivate_screensaver"
        ):
            return
        self.display_power_state = 1 if active else 0
        if active:
            self._coord.media.lyrics_watch_active = False
        self._coord.async_update_listeners()

    # -----------------------------------------------------------------------
    # Subentry Mutation, `device_hello`, Prefs Convergence & Option Application
    # -----------------------------------------------------------------------

    def update_device_config(
        self,
        merged_data: dict[str, Any],
        *,
        bump_prefs_seq: bool = True,
        preserve_group: bool = False,
        mark_applied: bool = False,
    ) -> None:
        """Persist updated subentry data and advance `prefs_seq` / `device_config_rev`."""
        live_sub = self._coord.live_subentry()
        prev = live_sub.data
        if not self._coord.is_ble_tag and not preserve_group:
            eff_grp = resolve_effective_device_group(
                self._coord.hass, self._coord, candidate_data=merged_data
            )
            if merged_data.get(CONF_DEVICE_GROUP) != eff_grp:
                merged_data = {**merged_data, CONF_DEVICE_GROUP: eff_grp}
        if dict(prev) == merged_data:
            return
        if bump_prefs_seq:
            changed_pref_keys = compute_changed_pref_keys(prev, merged_data)
            if changed_pref_keys:
                self.prefs_seq = max(1, self.prefs_seq + 1)
                for key in changed_pref_keys:
                    self.prefs_key_seq[key] = self.prefs_seq
                self._coord.domain_cache.clear("device_prefs")
                if "world_clocks" in changed_pref_keys:
                    self._coord.domain_cache.clear("device_runtime_config")
        if mark_applied:
            self.applied_options_snapshot = {
                "title": str(live_sub.title or ""),
                "data": dict(merged_data),
            }
        self._coord.hass.config_entries.async_update_subentry(
            self._coord.entry, live_sub, data=merged_data
        )
        if (
            prev.get(CONF_DOCK_ITEMS) != merged_data.get(CONF_DOCK_ITEMS)
            or prev.get(CONF_PINNED_ITEMS) != merged_data.get(CONF_PINNED_ITEMS)
            or prev.get(CONF_PINNED_PAGE_TITLES)
            != merged_data.get(CONF_PINNED_PAGE_TITLES)
        ):
            self._coord.domain_cache.clear("shortcuts")
        self._coord.presence.cached_effective_ble_category = None
        self._coord.live_subentry()
        self.device_config_rev = max(1, self.device_config_rev + 1)
        self._coord.schedule_persist_runtime_state()

    async def async_mutate_device_config_locked(
        self,
        mutator: Callable[[dict[str, Any]], dict[str, Any] | None],
        *,
        bump_prefs_seq: bool = True,
        preserve_group: bool = False,
        mark_applied: bool = False,
        apply_options: bool = False,
    ) -> bool:
        """Apply a config mutation assuming caller already holds `self.config_lock`."""
        updated = mutator(self._coord.device_data)
        if updated is None:
            return False
        self.update_device_config(
            updated,
            bump_prefs_seq=bump_prefs_seq,
            preserve_group=preserve_group,
            mark_applied=mark_applied,
        )
        if apply_options:
            await self._coord.async_apply_options()
        return True

    def capture_rollback_snapshot(self) -> dict[str, Any]:
        """Capture pre-commit config, revision, wallpaper, and runtime state for atomic rollback."""
        return {
            "device_data": copy.deepcopy(self._coord.device_data),
            "device_config_rev": self.device_config_rev,
            "prefs_seq": self.prefs_seq,
            "prefs_key_seq": dict(self.prefs_key_seq),
            "applied_options_snapshot": copy.deepcopy(self.applied_options_snapshot),
            "current_wallpaper": self._coord.visuals.current_wallpaper,
            "configured_wallpaper_source": self._coord.visuals.configured_wallpaper_source,
            "active_area_id": self._coord.presence.active_area_id,
            "active_remote_slot": self._coord.media.active_remote_slot,
        }

    async def async_restore_rollback_snapshot_locked(
        self,
        snap: Mapping[str, Any],
        *,
        sync_ble: bool = False,
    ) -> None:
        """Restore coordinator state back to `snap` assuming caller holds `self.config_lock`."""
        self._coord.visuals.current_wallpaper = str(snap["current_wallpaper"])
        self._coord.visuals.set_configured_wallpaper_source(
            str(snap["configured_wallpaper_source"])
        )
        await self.async_mutate_device_config_locked(
            lambda _cur: copy.deepcopy(snap["device_data"]),
            bump_prefs_seq=False,
            preserve_group=True,
            mark_applied=False,
        )
        self.device_config_rev = int(snap["device_config_rev"])
        self.prefs_seq = int(snap["prefs_seq"])
        self.prefs_key_seq = dict(snap["prefs_key_seq"])
        self._coord.presence.active_area_id = snap["active_area_id"]
        self._coord.media.active_remote_slot = int(snap["active_remote_slot"])
        try:
            with contextlib.suppress(Exception):
                await self._coord.async_apply_options()
            if sync_ble:
                with contextlib.suppress(Exception):
                    self._coord.sync_ble_tracker()
        finally:
            self.applied_options_snapshot = copy.deepcopy(
                snap["applied_options_snapshot"]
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
            return await self.async_mutate_device_config_locked(
                mutator,
                bump_prefs_seq=bump_prefs_seq,
                preserve_group=preserve_group,
                mark_applied=mark_applied,
                apply_options=apply_options,
            )

    @callback
    def schedule_device_config_mutation(
        self,
        updates: Mapping[str, Any],
        *,
        task_name: str,
        bump_prefs_seq: bool = False,
        mark_applied: bool = True,
        on_applied: Callable[[], None] | None = None,
    ) -> asyncio.Task[Any]:
        """Serialize a subentry patch behind `config_lock` via a single canonical background task."""
        patch = dict(updates)

        async def _run() -> None:
            await self.async_mutate_device_config(
                lambda cur: {**cur, **patch},
                bump_prefs_seq=bump_prefs_seq,
                mark_applied=mark_applied,
            )
            if on_applied is not None:
                on_applied()

        return self._coord.create_background_task(_run(), task_name)

    def merge_hello_device_prefs(
        self, dev_seq: int, incoming_prefs: dict[str, Any]
    ) -> bool:
        """Merge firmware `device_hello` `dirty_prefs` into subentry config; return True if BLE changed."""
        ble_tracking_changed = False
        if self.prefs_seq == 0:
            raw_sub = self._coord.live_subentry_data()
            seeded = {k: v for k, v in incoming_prefs.items() if k not in raw_sub}
            if seeded:
                cleaned = clean_device_settings(
                    seeded,
                    current=self._coord.device_data,
                    supports_hw_jpeg=self._coord.supports_hw_jpeg,
                )
                if cleaned:
                    self.update_device_config(
                        {**self._coord.device_data, **cleaned},
                        bump_prefs_seq=False,
                        mark_applied=True,
                    )
                    ble_tracking_changed = CONF_NATIVE_BLE_TRACKING in cleaned
                    if not ble_tracking_changed:
                        self.mark_options_applied()
            self.prefs_seq = max(
                1, dev_seq + (1 if incoming_prefs and dev_seq > 0 else 0)
            )
            cur_sub = self._coord.live_subentry_data()
            for key in (
                *DEVICE_PREF_KEYS,
                CONF_NATIVE_BLE_TRACKING,
                CONF_DEVICE_CUSTOM_COLOR,
                CONF_TOOLS_ITEMS,
                CONF_GAMES_ITEMS,
            ):
                if key in cur_sub:
                    self.prefs_key_seq.setdefault(key, self.prefs_seq)
            return ble_tracking_changed

        if dev_seq <= 0 and not incoming_prefs:
            return False
        if not incoming_prefs:
            self.prefs_seq = max(self.prefs_seq, dev_seq)
            return False

        accepted = {
            k: v
            for k, v in incoming_prefs.items()
            if self.prefs_key_seq.get(k, 0) <= dev_seq
        }
        if not accepted and dev_seq <= 0:
            return False
        new_seq = max(self.prefs_seq, dev_seq) + 1
        if accepted:
            cleaned = clean_device_settings(
                accepted,
                current=self._coord.device_data,
                supports_hw_jpeg=self._coord.supports_hw_jpeg,
            )
            if cleaned:
                self.update_device_config(
                    {**self._coord.device_data, **cleaned},
                    bump_prefs_seq=False,
                    mark_applied=True,
                )
                for key in cleaned:
                    self.prefs_key_seq[key] = new_seq
                ble_tracking_changed = CONF_NATIVE_BLE_TRACKING in cleaned
                if not ble_tracking_changed:
                    self.mark_options_applied()
        self.prefs_seq = new_seq
        return ble_tracking_changed

    async def async_handle_device_hello(
        self,
        boot_id: str,
        manifest_raw: str,
        prefs_seq: int = 0,
        dirty_prefs: str = "",
        client_seq: int = 0,
    ) -> None:
        """Process firmware `device_hello`, reset boot-scoped timers on reboot, and converge prefs."""
        async with self.config_lock:
            self._coord.transport.entered_hibernate = False
            prev_caps = capability_fingerprint(self._coord)
            is_new_boot, parsed = self._coord.runtime.apply_device_hello(
                boot_id, manifest_raw
            )
            self._coord.transport.refresh_pin_session_key()
            ack_echo = self.record_pref_client_ack(boot_id, client_seq)
            if parsed is not None:
                await _async_apply_hello_manifest(
                    self._coord, boot_id, parsed, prev_caps
                )
            if is_new_boot:
                self._coord.media.local_needs_cold_resume = True
                self._coord.media.set_remote_session_active(False, notify=False)
                async with self.timer_sync_lock:
                    self.slot_timer_ids.clear()
                self.handle_timer_alarm_state(False, False, 0, False)
            hub = peek_call_hub(self._coord.hass, self._coord.site_id)
            if hub is not None:
                if is_new_boot or hub.has_active_call(self._coord.subentry_id):
                    await hub.async_handle_device_disconnect(
                        self._coord.subentry_id
                    )
                hub.invalidate_site_peers()

            dev_seq = max(0, int(prefs_seq or 0))
            incoming_prefs = parse_dirty_prefs_records(dirty_prefs)
            autodetect_applied = (
                _apply_pending_hardware_autodetect(
                    self._coord, parsed, incoming_prefs
                )
                if parsed is not None
                else False
            )
            prefs_merged = self.merge_hello_device_prefs(dev_seq, incoming_prefs)
            if autodetect_applied:
                await self.async_apply_options()
                if prefs_merged:
                    get_ble_fabric(self._coord.hass).notify_occupancy_listeners()
            elif prefs_merged:
                self._coord.presence.sync_ble_tracker()
                self.mark_options_applied()
                get_ble_fabric(self._coord.hass).notify_occupancy_listeners()

            self._coord.domain_cache.clear("device_prefs")
            self._coord.schedule_persist_runtime_state()
            prev_sync_mono = self._coord.transport.take_reconnect_sync_mono()
            transport_just_synced = (
                not is_new_boot
                and not incoming_prefs
                and not ack_echo
                and prev_sync_mono > 0.0
                and (time.monotonic() - prev_sync_mono) < RECONNECT_SYNC_DEDUP_S
            )
            await self._coord.transport.async_handle_reconnect()
            if is_new_boot:
                self._coord.cancel_notify_debouncer()
                self._coord.transport.clear_last_pushed_proto()
                self._coord.transport.clear_last_pushed_beacon_uuid()
                self._coord.transport.clear_last_pushed_area_slots_sig()
                self._coord.domain_cache.force_republish_all()
            elif not transport_just_synced:
                self._coord.cancel_notify_debouncer()
                force_doms = (
                    {"device_prefs"}
                    if (ack_echo or prefs_merged or autodetect_applied)
                    else None
                )
                await self._coord.transport.async_push_dirty_proto_domains(
                    force_domains=force_doms
                )
            await self._coord.transport.async_push_beacon_uuid()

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
        async with self.config_lock:
            ack_echo = self.record_pref_client_ack(boot_id, client_seq)
            cleaned = clean_device_settings(
                dict(updates),
                current=self._coord.device_data,
                supports_hw_jpeg=self._coord.supports_hw_jpeg,
            )
            if not cleaned and not force_bump and not ack_echo:
                return {}
            prev_seq = self.prefs_seq
            needs_apply = False
            if cleaned:
                needs_apply = CONF_NATIVE_BLE_TRACKING in cleaned
                self.update_device_config(
                    {**self._coord.device_data, **cleaned},
                    bump_prefs_seq=True,
                    mark_applied=not needs_apply,
                )
            if (force_bump and self.prefs_seq == prev_seq) or (
                min_next_seq is not None and self.prefs_seq < min_next_seq
            ):
                target_seq = max(
                    self.prefs_seq + (1 if self.prefs_seq == prev_seq else 0),
                    min_next_seq or 1,
                )
                self.prefs_seq = max(1, target_seq)
                for key in cleaned:
                    self.prefs_key_seq[key] = self.prefs_seq
                self._coord.domain_cache.clear("device_prefs")
                self._coord.schedule_persist_runtime_state()
            self._coord.domain_cache.clear("device_prefs")
            if ack_echo:
                self.last_sent_prefs_ack = (-1, -1)
            if "screensaver_mode" in cleaned or "screensaver_style" in cleaned:
                self._coord.visuals.bind_screensaver_cycle_timer()
            if (
                CONF_DO_NOT_DISTURB in cleaned or "bedtime_active" in cleaned
            ) and (
                hub := peek_call_hub(self._coord.hass, self._coord.site_id)
            ) is not None:
                hub.invalidate_site_peers()
            if needs_apply:
                await self.async_apply_options()
                self._coord.async_update_listeners()
            else:
                self.mark_options_applied()
                self._coord.async_update_listeners()
                dirty_domains = (
                    _compute_device_dirty_domains(set(cleaned))
                    if cleaned
                    else ("device_prefs",)
                )
                if "device_prefs" not in dirty_domains:
                    dirty_domains = ("device_prefs", *dirty_domains)
                self._coord.invalidate_domains(*dirty_domains, persist=False)
            return cleaned

    async def async_handle_set_device_prefs(
        self,
        base_seq: int,
        changes_raw: str,
        *,
        boot_id: str = "",
        client_seq: int = 0,
    ) -> None:
        """Apply live touchscreen preference edits and echo canonical `device_prefs` back."""
        incoming = parse_dirty_prefs_records(changes_raw)
        if not incoming and not (
            str(boot_id or "").strip() and int(client_seq or 0) > 0
        ):
            return
        await self.async_update_device_prefs(
            incoming,
            min_next_seq=(
                max(self.prefs_seq, max(0, int(base_seq or 0))) + 1
                if incoming
                else None
            ),
            force_bump=bool(incoming),
            boot_id=boot_id,
            client_seq=client_seq,
        )

    def _rebind_listeners_for_device_keys(
        self, changed_keys: set[str] | None
    ) -> None:
        if self._coord.is_ble_tag:
            return
        if changed_keys is None:
            self._coord.bind_all_listeners()
            return
        if changed_keys & _DEV_SPEAKER_KEYS:
            bind_coordinator_speaker_listener(self._coord)
        if changed_keys & _DEV_AREA_LISTENER_KEYS:
            bind_coordinator_area_listeners(self._coord)
        if changed_keys & _DEV_DOORBELL_KEYS:
            bind_coordinator_doorbell_listener(self._coord)
        if changed_keys & _DEV_WALLPAPER_KEYS:
            self._coord.visuals.bind_wallpaper_cycle_timer()
        if changed_keys & _DEV_SCREENSAVER_KEYS:
            self._coord.visuals.bind_screensaver_cycle_timer()

    def _rebind_listeners_for_global_keys(
        self, changed_keys: set[str] | None
    ) -> None:
        if self._coord.is_ble_tag:
            return
        if changed_keys is None:
            self._coord.bind_all_listeners()
            return
        if changed_keys & _GLOBAL_SPEAKER_LISTENER_KEYS:
            bind_coordinator_speaker_listener(self._coord)
        if changed_keys & _GLOBAL_AREA_LISTENER_KEYS:
            bind_coordinator_area_listeners(self._coord)
        if changed_keys & _GLOBAL_DOORBELL_LISTENER_KEYS:
            bind_coordinator_doorbell_listener(self._coord)

    async def async_apply_options(self) -> None:
        """Apply updated subentry options in-place, diff-gating listeners, timers, BLE, and domains."""
        if self._coord.is_cleaned_up:
            return
        prev_snap = self.applied_options_snapshot
        new_snap = self.capture_options_snapshot()
        self.applied_options_snapshot = new_snap
        changed_keys = _diff_option_data_keys(prev_snap, new_snap)
        presence_changed = _presence_options_changed(prev_snap, new_snap)
        if (
            changed_keys is None
            or CONF_BLE_CATEGORY in changed_keys
            or CONF_BLE_TARGET_ADDRESS in changed_keys
        ):
            self._coord.presence.cached_effective_ble_category = None
        if changed_keys is None or bool(changed_keys & _DEV_TRANSPORT_KEYS):
            self._coord.invalidate_bound_entity_cache()
        if (
            changed_keys is None
            or not changed_keys
            or bool(changed_keys & (_DEV_WALLPAPER_KEYS | _DEV_SCREENSAVER_KEYS))
        ):
            self._coord.visuals.reconcile_on_options_change()
        if changed_keys is None or CONF_DOORBELL_NOISE_REDUCTION in changed_keys:
            self._coord.intercom.refresh_noise_reduction()
        if changed_keys is None or bool(changed_keys & _PRESENCE_OPTION_KEY_SET):
            self._coord.presence.sync_ble_tracker()
            self._coord.presence.apply_ble_and_area_option_changes()
        if changed_keys is None or bool(changed_keys & _DEV_REMOTE_DOMAIN_KEYS):
            self._coord.media.refresh_remote_session_pinning()
        self.applied_options_snapshot = self.capture_options_snapshot()

        speaker_switched = False
        if changed_keys is None or bool(
            changed_keys & (_DEV_SPEAKER_KEYS | {CONF_DEFAULT_AREA})
        ):
            speaker_switched = (
                self._coord.media.apply_default_speaker_option_change()
            )
        self._rebind_listeners_for_device_keys(changed_keys)
        if (
            changed_keys is None or bool(changed_keys & _DEV_TRANSPORT_KEYS)
        ) and self._coord.transport.rpc_receiver is not None:
            self._coord.transport.rpc_receiver.rebind()
        if changed_keys is None or bool(
            changed_keys & {CONF_BLE_BEACON_UUID, CONF_NATIVE_BLE_TRACKING}
        ):
            await self._coord.transport.async_push_beacon_uuid()
        if self._coord.is_cleaned_up:
            return
        await self._async_revoke_removed_camera_access()
        if presence_changed:
            get_ble_fabric(self._coord.hass).notify_occupancy_listeners()
        if (
            changed_keys is None
            or bool(changed_keys & {CONF_DO_NOT_DISTURB, "bedtime_active", CONF_DEFAULT_AREA})
        ) and (
            hub := peek_call_hub(self._coord.hass, self._coord.site_id)
        ) is not None:
            hub.invalidate_site_peers()
        if changed_keys is None or bool(changed_keys - _DEV_KNOWN_OPTION_KEYS):
            self._coord.async_notify_listeners()
        elif not changed_keys:
            if presence_changed or speaker_switched:
                self._coord.async_update_listeners()
        else:
            dirty_domains = _compute_device_dirty_domains(changed_keys)
            if dirty_domains:
                self._coord.invalidate_domains(
                    *dirty_domains,
                    persist=bool(presence_changed or speaker_switched),
                )
            else:
                self._coord.async_update_listeners()

    async def async_on_global_config_updated(
        self,
        changed_keys: set[str] | None = None,
        *,
        skip_shared_feed_refresh: bool = False,
    ) -> None:
        """Refresh only BLE, listeners, feeds, and Protocol v1 domains impacted by `changed_keys`."""
        if self._coord.is_cleaned_up:
            return
        if changed_keys is not None and (
            not changed_keys or changed_keys <= _GLOBAL_NOOP_COORDINATOR_KEYS
        ):
            return
        if changed_keys is None or CONF_CAMERA_ENTITIES in changed_keys:
            revoke_fn = getattr(self, "_async_revoke_removed_camera_access", None)
            if callable(revoke_fn):
                await revoke_fn()
        pres = self._coord.presence
        if (
            changed_keys is None or CONF_SYSTEM_BLE_UUID in changed_keys
        ) and not self._coord.is_ble_tag:
            pres.sync_ble_tracker()
        elif pres.ble_tracker is not None and (
            changed_keys is None or bool(changed_keys & _GLOBAL_BLE_SPATIAL_KEYS)
        ):
            pres.ble_tracker.configure_spatial_engine(
                scanner_offsets=pres.ble_scanner_offsets,
                area_signatures=pres.ble_area_signatures,
                ref_power_dbm=pres.ble_ref_power,
                attenuation=pres.ble_attenuation,
                max_radius_m=pres.ble_max_radius_m,
                max_velocity_mps=pres.ble_max_velocity_mps,
                away_timeout_s=float(pres.ble_away_timeout_s),
            )
        if changed_keys is None or CONF_BLE_AREA_SIGNATURES in changed_keys:
            get_ble_fabric(self._coord.hass).notify_ble_areas_changed()
        if changed_keys is None or CONF_DOORBELL_NOISE_REDUCTION in changed_keys:
            self._coord.intercom.refresh_noise_reduction()
        if changed_keys is None or bool(
            changed_keys & _GLOBAL_REMOTE_DOMAIN_KEYS
        ):
            self._coord.media.refresh_remote_session_pinning()
        if changed_keys is None or bool(
            changed_keys
            & (
                _GLOBAL_SPEAKER_LISTENER_KEYS
                | _GLOBAL_AREA_LISTENER_KEYS
                | _GLOBAL_DOORBELL_LISTENER_KEYS
            )
        ):
            self._rebind_listeners_for_global_keys(changed_keys)
        await _async_refresh_global_feeds(
            self._coord,
            changed_keys,
            skip_shared_feed_refresh=skip_shared_feed_refresh,
        )
        if changed_keys is None:
            self._coord.async_notify_listeners()
        else:
            dirty_domains = _compute_global_dirty_domains(changed_keys)
            if dirty_domains:
                self._coord.invalidate_domains(*dirty_domains, persist=False)
            elif CONF_DEVICE_GROUPS in changed_keys or bool(
                changed_keys & _GLOBAL_BLE_SPATIAL_KEYS
            ):
                self._coord.async_update_listeners()
        if (
            (changed_keys is None or CONF_AREA_PINNED_ENTITIES in changed_keys)
            and not self._coord.is_ble_tag
            and pres.on_area_changed_push_slots is not None
        ):
            self._coord.create_background_task(
                pres.on_area_changed_push_slots(self._coord),
                f"latter_area_pinned_slots_{self._coord.device_slug}",
            )

    # -----------------------------------------------------------------------
    # Typed Device & System Configuration Option Accessors
    # -----------------------------------------------------------------------

    @property
    def dock_items(self) -> list[Any]:
        return list(
            normalize_dock_items(
                self._coord.live_subentry_data().get(CONF_DOCK_ITEMS),
                strict=False,
            )
        )

    @property
    def pinned_items(self) -> list[Any]:
        return list(
            normalize_pinned_items(
                self._coord.live_subentry_data().get(CONF_PINNED_ITEMS),
                strict=False,
            )
        )

    @property
    def pinned_page_titles(self) -> dict[str, str]:
        return normalize_pinned_page_titles(
            self._coord.live_subentry_data().get(CONF_PINNED_PAGE_TITLES),
            strict=False,
        )

    @property
    def area_categories_csv(self) -> str:
        try:
            return normalize_area_categories(
                self._coord.get_opt(
                    CONF_AREA_CATEGORIES, DEFAULT_AREA_CATEGORIES
                )
            )
        except ValueError:
            return DEFAULT_AREA_CATEGORIES

    @property
    def home_categories_csv(self) -> str:
        try:
            return normalize_home_categories(
                self._coord.get_opt(
                    CONF_HOME_CATEGORIES, DEFAULT_HOME_CATEGORIES
                )
            )
        except ValueError:
            return DEFAULT_HOME_CATEGORIES

    @property
    def tools_items_csv(self) -> str:
        try:
            return normalize_tools_items(
                self._coord.get_opt(CONF_TOOLS_ITEMS, DEFAULT_TOOLS_ITEMS)
            )
        except ValueError:
            return DEFAULT_TOOLS_ITEMS

    @property
    def games_items_csv(self) -> str:
        try:
            return normalize_games_items(
                self._coord.get_opt(CONF_GAMES_ITEMS, DEFAULT_GAMES_ITEMS)
            )
        except ValueError:
            return DEFAULT_GAMES_ITEMS

    @property
    def activity_card_enabled(self) -> bool:
        return bool(
            self._coord.get_opt(CONF_ACTIVITY_CARD, DEFAULT_ACTIVITY_CARD)
        )

    @property
    def activity_sources_csv(self) -> str:
        try:
            return normalize_activity_sources(
                self._coord.get_opt(
                    CONF_ACTIVITY_SOURCES, DEFAULT_ACTIVITY_SOURCES
                )
            )
        except ValueError:
            return DEFAULT_ACTIVITY_SOURCES

    @property
    def custom_colors(self) -> list[dict[str, str]]:
        val = self._coord.get_opt(CONF_CUSTOM_COLORS, [])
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
        raw = (
            str(self._coord.get_opt(CONF_DEVICE_CUSTOM_COLOR, "") or "")
            .strip()
            .upper()
        )
        if raw.startswith("#") and len(raw) == _HEX_COLOR_LEN:
            return raw
        return self.custom_colors[0]["hex"] if self.custom_colors else "#3898FF"

    @property
    def weather_entity(self) -> str | None:
        val = self._coord.get_opt(CONF_WEATHER_ENTITY)
        return str(val) if val else None

    @property
    def alarm_entities(self) -> list[str]:
        raw_list = self._coord.get_opt(CONF_ALARM_ENTITIES)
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
        raw_list = self._coord.get_opt(CONF_CAMERA_ENTITIES)
        return (
            [
                str(x).strip()
                for x in raw_list[:_SYSTEM_CAMERAS_MAX]
                if str(x or "").strip()
            ]
            if isinstance(raw_list, list)
            else []
        )

    @property
    def camera_configs(self) -> dict[str, dict[str, Any]]:
        raw = self._coord.get_opt(CONF_CAMERA_CONFIGS)
        if not isinstance(raw, dict):
            return {}
        out: dict[str, dict[str, Any]] = {}
        for cam_id, entry in raw.items():
            cid = str(cam_id or "").strip()
            if cid.startswith("camera.") and isinstance(entry, dict):
                out[cid] = dict(entry)
        return out

    @property
    def configured_camera_visible_entities(self) -> list[str]:
        return _dedup_scoped_ids(
            self._coord.live_subentry_data().get(CONF_CAMERA_VISIBLE_ENTITIES),
            set(self.camera_entities),
            CAMERAS_MAX_RECORDS,
        )

    @property
    def visible_camera_entities(self) -> list[str]:
        configured = self.configured_camera_visible_entities
        return (
            configured
            if configured
            else self.camera_entities[:CAMERAS_MAX_RECORDS]
        )

    @property
    def configured_camera_carousel_entities(self) -> list[str]:
        return _dedup_scoped_ids(
            self._coord.live_subentry_data().get(CONF_CAMERA_CAROUSEL_ENTITIES),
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
            self._coord.live_subentry_data().get(CONF_CAMERA_PINNED_ENTITY)
            or ""
        ).strip()
        return raw if raw and raw in self.visible_camera_entities else ""

    @property
    def pinned_camera_entity(self) -> str:
        return self.configured_camera_pinned_entity

    @property
    def configured_screensaver_camera_entity(self) -> str:
        raw = str(
            self._coord.live_subentry_data().get(CONF_SCREENSAVER_CAMERA_ENTITY)
            or ""
        ).strip()
        return raw if raw and raw in self.visible_camera_entities else ""

    @property
    def configured_screensaver_camera_grid_entities(self) -> list[str]:
        return _dedup_scoped_ids(
            self._coord.live_subentry_data().get(
                CONF_SCREENSAVER_CAMERA_GRID_ENTITIES
            ),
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

    def _clean_entity_list_opt(
        self, key: str, prefix: str, limit: int
    ) -> list[str]:
        raw_list = self._coord.get_opt(key)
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
    def system_broadcast_speakers(self) -> list[str]:
        return self._clean_entity_list_opt(
            CONF_BROADCAST_SPEAKERS, "media_player.", _BROADCAST_SPEAKERS_MAX
        )

    @property
    def configured_broadcast_speaker_entities(self) -> list[str]:
        return _dedup_scoped_ids(
            self._coord.live_subentry_data().get(
                CONF_BROADCAST_SPEAKER_ENTITIES
            ),
            set(self.system_broadcast_speakers),
            _BROADCAST_SPEAKERS_MAX,
        )

    @property
    def effective_broadcast_speakers(self) -> list[str]:
        configured = self.configured_broadcast_speaker_entities
        return configured if configured else self.system_broadcast_speakers

    @property
    def broadcast_phrases(self) -> list[str]:
        global_cfg = (
            peek_global_config(self._coord.hass)
            if self._coord.hass is not None
            else {}
        )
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
        global_cfg = (
            peek_global_config(self._coord.hass)
            if self._coord.hass is not None
            else {}
        )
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
    def configured_security_pin_policy(self) -> str:
        return normalize_security_pin_policy(
            self._coord.get_opt(
                CONF_SECURITY_PIN_POLICY, DEFAULT_SECURITY_PIN_POLICY
            )
        )

    @property
    def security_pin_policy(self) -> str:
        alarm_has_code = any(
            (alarm_st := self._coord.hass.states.get(eid)) is not None
            and bool(alarm_st.attributes.get("code_format"))
            for eid in self.alarm_entities
        )
        return effective_security_pin_policy(
            self.configured_security_pin_policy,
            is_roaming=self._coord.is_roaming_device,
            alarm_has_code=alarm_has_code,
        )

    @property
    def device_security_pin_hash(self) -> str | None:
        return (
            str(
                self._coord.live_subentry_data().get(CONF_SECURITY_PIN_HASH)
                or ""
            ).strip()
            or None
        )

    @property
    def has_device_security_pin(self) -> bool:
        return bool(self.device_security_pin_hash)

    @property
    def security_pin_hash(self) -> str | None:
        if self.device_security_pin_hash:
            return self.device_security_pin_hash
        global_cfg = peek_global_config(self._coord.hass)
        return str(global_cfg.get(CONF_SECURITY_PIN_HASH) or "").strip() or None

    @property
    def has_security_pin(self) -> bool:
        return bool(self.security_pin_hash)

    @property
    def volume_overrides(self) -> dict[str, str]:
        raw_list = self._coord.get_opt(CONF_VOLUME_OVERRIDES)
        if not isinstance(raw_list, list):
            return {}
        return {
            str(it["speaker"]).strip(): str(it["target"]).strip()
            for it in raw_list[:_VOLUME_OVERRIDES_MAX]
            if isinstance(it, dict)
            and str(it.get("speaker") or "").strip()
            and str(it.get("target") or "").strip()
        }

    def get_volume_target_entity(
        self, speaker_entity_id: str | None = None
    ) -> str:
        spk = speaker_entity_id or self._coord.media.active_speaker
        return self.volume_overrides.get(spk, spk)

    @property
    def calendar_entities(self) -> list[str]:
        val = self._coord.get_opt(CONF_CALENDAR_ENTITIES, [])
        return list(val) if isinstance(val, (list, tuple)) else []

    @property
    def remote_groups(self) -> list[dict[str, Any]]:
        raw = self._coord.get_opt(CONF_REMOTE_GROUPS, [])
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
                self._coord.get_opt(
                    CONF_DEVICE_REMOTE_GROUP, DEFAULT_DEVICE_REMOTE_GROUP
                )
                or DEFAULT_DEVICE_REMOTE_GROUP
            ).strip()
            or DEFAULT_DEVICE_REMOTE_GROUP
        )

    def get_remote_entities_list(self) -> list[str]:
        raw_list = self._coord.get_opt(CONF_REMOTES_LIST)
        return (
            [
                str(x).strip()
                for x in raw_list[:_SYSTEM_REMOTES_MAX]
                if str(x or "").strip()
            ]
            if isinstance(raw_list, list)
            else []
        )
