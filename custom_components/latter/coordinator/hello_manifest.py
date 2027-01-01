"""Hello manifest evaluation, hardware autodetect, option dirty-domain diffing, and device telemetry/health helpers."""

from __future__ import annotations

from collections.abc import Mapping
import json
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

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
    DEFAULT_DEVICE_GROUP,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_NATIVE_BLE_TRACKING,
    DEFAULT_TOOLS_ITEMS,
    DOMAIN,
    MIN_PROTOCOL_REV,
    SUPPORTED_PROTOCOL_REV,
)
from ..groups.device_groups import active_group_keys, get_device_groups
from ..hub_registry import get_latter_system
from ..identity import get_bound_esphome_device
from ..intercom.call_hub import peek_call_hub
from ..protocol_codec import parse_bool, parse_opt_bool, parse_opt_round_int
from ..protocol_specs import (
    DEVICE_PREF_KEYS,
    normalize_games_items,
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
from .device_sync import reconcile_capability_entities

if TYPE_CHECKING:
    from .core import LatterCoordinator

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


SUBENTRY_VERSION_META_KEYS: Final[frozenset[str]] = frozenset(
    {"device_config_rev", "prefs_seq", "prefs_key_seq"}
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
        if k not in SUBENTRY_VERSION_META_KEYS
        and prev_data.get(k) != new_data.get(k)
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
    now_caps: tuple[bool, bool, bool, bool],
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
        for prev_has, now_has in zip(prev_caps, now_caps, strict=True)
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
