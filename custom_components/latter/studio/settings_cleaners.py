"""Pure-stdlib Studio System & Device settings cleaners, view builders, and TypedDicts."""

from __future__ import annotations

from collections.abc import Mapping
import math
import re
from typing import Any, Final, TypedDict
import uuid

from ..presence.ble_math import extract_signature_spots
from ..protocol_specs import (
    ACTIVITY_SOURCE_KEYS as ACTIVITY_SOURCE_KEYS,
    ACTIVITY_SOURCES_CATALOG as ACTIVITY_SOURCES_CATALOG,
    AREA_CATEGORIES_CATALOG as AREA_CATEGORIES_CATALOG,
    AREA_CATEGORY_TOKENS as AREA_CATEGORY_TOKENS,
    DEFAULT_ACTIVITY_SOURCES as DEFAULT_ACTIVITY_SOURCES,
    DEFAULT_ALARMS_SUMMARY as DEFAULT_ALARMS_SUMMARY,
    DEFAULT_AREA_CATEGORIES as DEFAULT_AREA_CATEGORIES,
    DEFAULT_DOCK_ROUTES as DEFAULT_DOCK_ROUTES,
    DEFAULT_GAMES_ITEMS as DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES as DEFAULT_HOME_CATEGORIES,
    DEFAULT_TOOLS_ITEMS as DEFAULT_TOOLS_ITEMS,
    DEVICE_PREF_KEYS as DEVICE_PREF_KEYS,
    DEVICE_PREF_SPEC_MAP as DEVICE_PREF_SPEC_MAP,
    DEVICE_PREF_SPECS as DEVICE_PREF_SPECS,
    GAMES_ITEM_TOKENS as GAMES_ITEM_TOKENS,
    GAMES_ITEMS_CATALOG as GAMES_ITEMS_CATALOG,
    GLASS_STYLE_OPTIONS as GLASS_STYLE_OPTIONS,
    HOME_CATEGORIES_CATALOG as HOME_CATEGORIES_CATALOG,
    HOME_CATEGORY_TOKENS as HOME_CATEGORY_TOKENS,
    MAX_DOCK_ITEMS as MAX_DOCK_ITEMS,
    MAX_GRID_COLS as MAX_GRID_COLS,
    MAX_GRID_PAGES as MAX_GRID_PAGES,
    MAX_GRID_ROWS as MAX_GRID_ROWS,
    MAX_PINNED_ITEMS as MAX_PINNED_ITEMS,
    MAX_PINNED_PAGE_TITLES as MAX_PINNED_PAGE_TITLES,
    MAX_WORLD_CLOCKS as MAX_WORLD_CLOCKS,
    PINNED_PAGE_TITLE_MAX as PINNED_PAGE_TITLE_MAX,
    RETURN_TO_HOME_TIMEOUT_OPTIONS as RETURN_TO_HOME_TIMEOUT_OPTIONS,
    SHORTCUT_ACCENT_TOKENS as SHORTCUT_ACCENT_TOKENS,
    SHORTCUT_ACCENTS_CATALOG as SHORTCUT_ACCENTS_CATALOG,
    SHORTCUT_BADGE_STYLE_TOKENS as SHORTCUT_BADGE_STYLE_TOKENS,
    SHORTCUT_BADGE_STYLES_CATALOG as SHORTCUT_BADGE_STYLES_CATALOG,
    SHORTCUT_DOMAIN_ACTION_SETS as SHORTCUT_DOMAIN_ACTION_SETS,
    SHORTCUT_DOMAIN_ACTIONS as SHORTCUT_DOMAIN_ACTIONS,
    SHORTCUT_LABEL_MAX as SHORTCUT_LABEL_MAX,
    SHORTCUT_ROUTE_MAP as SHORTCUT_ROUTE_MAP,
    SHORTCUT_ROUTE_TOKENS as SHORTCUT_ROUTE_TOKENS,
    SHORTCUT_ROUTES_CATALOG as SHORTCUT_ROUTES_CATALOG,
    SHORTCUT_SUPPORTED_DOMAINS as SHORTCUT_SUPPORTED_DOMAINS,
    START_SCREEN_OPTIONS as START_SCREEN_OPTIONS,
    TOOLS_ITEM_TOKENS as TOOLS_ITEM_TOKENS,
    TOOLS_ITEMS_CATALOG as TOOLS_ITEMS_CATALOG,
    WAKE_WORD_MODE_OPTIONS as WAKE_WORD_MODE_OPTIONS,
    WORLD_CLOCK_CATALOG as WORLD_CLOCK_CATALOG,
    WORLD_CLOCK_CATALOG_MAP as WORLD_CLOCK_CATALOG_MAP,
    WORLD_CLOCK_ZONES as WORLD_CLOCK_ZONES,
    DevicePrefSpec as DevicePrefSpec,
    ShortcutItemDict as ShortcutItemDict,
    default_city_for_iana as default_city_for_iana,
    default_dock_items as default_dock_items,
    get_cached_zoneinfo as get_cached_zoneinfo,
    humanize_device_model_label as humanize_device_model_label,
    is_valid_iana_zone as is_valid_iana_zone,
    normalize_activity_sources as normalize_activity_sources,
    normalize_alarms_summary as normalize_alarms_summary,
    normalize_area_categories as normalize_area_categories,
    normalize_dock_items as normalize_dock_items,
    normalize_games_items as normalize_games_items,
    normalize_home_categories as normalize_home_categories,
    normalize_mdi_icon as normalize_mdi_icon,
    normalize_pinned_items as normalize_pinned_items,
    normalize_pinned_page_titles as normalize_pinned_page_titles,
    normalize_screensaver_brightness as normalize_screensaver_brightness,
    normalize_shortcut_accent as normalize_shortcut_accent,
    normalize_shortcut_badge_style as normalize_shortcut_badge_style,
    normalize_shortcut_item as normalize_shortcut_item,
    normalize_tools_items as normalize_tools_items,
    normalize_world_clocks_spec as normalize_world_clocks_spec,
    parse_area_categories as parse_area_categories,
    parse_games_items as parse_games_items,
    parse_home_categories as parse_home_categories,
    parse_tools_items as parse_tools_items,
    parse_world_clocks_spec as parse_world_clocks_spec,
    resolve_device_pref_value as resolve_device_pref_value,
    sanitize_clock_label as sanitize_clock_label,
    sanitize_shortcut_label as sanitize_shortcut_label,
    snap_calendar_lookahead_days as snap_calendar_lookahead_days,
    tile_grid_dims_for_screen as tile_grid_dims_for_screen,
    warm_timezone_cache as warm_timezone_cache,
)

# ---------------------------------------------------------------------------
# Concrete TypedDicts for Studio Settings
# ---------------------------------------------------------------------------


class CameraConfigEntryDict(TypedDict, total=False):
    label: str
    show_listen: bool
    show_talk: bool
    show_reply: bool
    unlock_entity: str


class VolumeOverrideDict(TypedDict):
    speaker: str
    target: str


class RemoteGroupDict(TypedDict):
    id: str
    name: str
    area_id: str
    remotes: list[str]


class CustomPaletteDict(TypedDict):
    name: str
    hex: str


class AreaFusionConfigDict(TypedDict, total=False):
    mode: str
    threshold_pct: int
    sensors: list[str]


class AreaIlluminanceConfigDict(TypedDict, total=False):
    entity_id: str
    dark_lux: float
    bright_lux: float
    calibrated_entity_id: str
    sensor_bounds: dict[str, dict[str, float]]


class SystemSettingsViewDict(TypedDict):
    weather_entity: str
    alarm_entity: str
    thermostat_entities: list[str]
    lock_entities: list[str]
    garage_entities: list[str]
    vacuum_entities: list[str]
    broadcast_speakers: list[str]
    broadcast_phrases: list[str]
    doorbell_reply_phrases: list[str]
    camera_entities: list[str]
    camera_configs: dict[str, CameraConfigEntryDict]
    remotes_list: list[str]
    remote_groups: list[RemoteGroupDict]
    volume_overrides: list[VolumeOverrideDict]
    calendar_entities: list[str]
    custom_palettes: list[CustomPaletteDict]
    doorbell_noise_reduction: str
    ble_attenuation: float
    ble_max_radius_m: float
    ble_max_velocity_mps: float
    ble_away_timeout_s: int
    ignored_discovered_devices: list[str]
    area_pinned_entities: dict[str, list[str]]


class AnnouncementDispatchDict(TypedDict):
    service: str
    data: dict[str, str | bool]
    include_camera: bool


type SettingValue = (
    bool | int | float | str | list[str] | list[ShortcutItemDict] | list[VolumeOverrideDict]
    | list[RemoteGroupDict] | list[CustomPaletteDict] | dict[str, CameraConfigEntryDict]
    | dict[str, list[str]] | dict[str, str] | None
)

# ---------------------------------------------------------------------------
# System & Device Settings Scopes & Constants
# ---------------------------------------------------------------------------

SYSTEM_ENTITY_KEYS: Final[tuple[str, ...]] = ("weather_entity", "alarm_entity")
SYSTEM_SETTING_KEYS: Final[tuple[str, ...]] = (
    *SYSTEM_ENTITY_KEYS,
    "thermostat_entities", "lock_entities", "garage_entities", "vacuum_entities",
    "broadcast_speakers", "broadcast_phrases", "doorbell_reply_phrases",
    "camera_entities", "camera_configs",
    "remotes_list", "remote_groups", "volume_overrides", "calendar_entities",
    "custom_palettes", "doorbell_noise_reduction", "ble_attenuation",
    "ble_max_radius_m", "ble_max_velocity_mps", "ble_away_timeout_s", "ignored_discovered_devices",
    "area_pinned_entities",
)
BACKUP_EXTRA_SYSTEM_KEYS: Final[tuple[str, ...]] = (
    "ble_scanner_offsets",
    "ble_area_signatures",
    "device_groups",
    "area_fusion_config",
    "area_illuminance_config",
    "system_ble_uuid",
)

DEVICE_TEXT_KEYS: Final[tuple[str, ...]] = (
    "device_group", "device_remote_group", "default_speaker", "ma_player_entity",
    "default_area", "ble_beacon_uuid", "ble_target_address", "ble_category",
    "assigned_person", "area_categories", "home_categories", "tools_items",
    "games_items", "activity_sources", "wallpaper_mode", "wallpaper_source",
    "wallpaper_collection", "screensaver_photo_mode", "screensaver_photo_source",
    "screensaver_photo_collection", "security_pin_policy",
)
DEVICE_BOOL_KEYS: Final[tuple[str, ...]] = (
    "native_ble_tracking", "ble_auto_switch", "sync_device_area",
    "area_handoff", "activity_card", "screensaver_shuffle",
)
DEVICE_SETTING_KEYS: Final[tuple[str, ...]] = (
    *DEVICE_TEXT_KEYS,
    *DEVICE_BOOL_KEYS,
    "dock_items", "pinned_items", "pinned_page_titles", "broadcast_speaker_entities",
    "camera_visible_entities", "camera_carousel_entities", "camera_pinned_entity",
    "screensaver_camera_entity", "screensaver_camera_grid_entities",
    "wallpaper_favorites", "wallpaper_cycle_minutes",
    "screensaver_photo_ids", "screensaver_cycle_minutes",
    "device_custom_color", "area_follow_dwell_s", "ble_ref_power",
    "ble_device_attenuation", "ble_device_max_radius_m", "ble_device_away_timeout_s",
    *DEVICE_PREF_KEYS,
)

PHOTO_POOL_MODES: Final[tuple[str, ...]] = ("off", "single", "collection", "custom")
MAX_PHOTO_POOL_IDS: Final = 200
MAX_LIST_ITEMS: Final = 10
MAX_THERMOSTATS: Final = 8
MAX_LOCKS: Final = 8
MAX_GARAGES: Final = 6
MAX_VACUUMS: Final = 6
MAX_BROADCAST_SPEAKERS: Final = 32
MAX_BROADCAST_PHRASES: Final = 12
MAX_AREA_PINNED_ENTITIES: Final = 24
_AREA_PINNED_PREFIXES: Final[tuple[str, ...]] = (
    "scene.",
    "light.",
    "cover.",
    "fan.",
    "switch.",
    "input_boolean.",
    "climate.",
    "media_player.",
)
MAX_BROADCAST_PHRASE_LEN: Final = 64
DEFAULT_STUDIO_BROADCAST_PHRASES: Final[tuple[str, ...]] = (
    "Dinner is ready", "Come upstairs", "Leaving soon",
)
MAX_DOORBELL_REPLY_PHRASES: Final = 6
MAX_DOORBELL_REPLY_PHRASE_LEN: Final = 64
DEFAULT_STUDIO_DOORBELL_REPLY_PHRASES: Final[tuple[str, ...]] = (
    "Be right there.", "Leave it at the door.", "Not interested, thanks.",
)
MAX_CALENDARS: Final = 8
MAX_CUSTOM_PALETTES: Final = 24
MAX_REMOTE_GROUPS: Final = 20
MAX_REMOTE_GROUP_NAME_LEN: Final = 64
MAX_PALETTE_NAME_LEN: Final = 48
MAX_ANNOUNCE_TITLE_LEN: Final = 64
MAX_ANNOUNCE_MESSAGE_LEN: Final = 500
MAX_IGNORED_DISCOVERED: Final = 100
DWELL_MIN_S: Final = 3
DWELL_MAX_S: Final = 60
DEFAULT_BLE_ATTENUATION: Final = 2.2
BLE_ATTENUATION_MIN: Final = 1.5
BLE_ATTENUATION_MAX: Final = 4.5
DEFAULT_BLE_MAX_RADIUS_M: Final = 12.0
BLE_MAX_RADIUS_MIN_M: Final = 2.0
BLE_MAX_RADIUS_MAX_M: Final = 50.0
DEFAULT_BLE_MAX_VELOCITY_MPS: Final = 3.5
BLE_MAX_VELOCITY_MIN_MPS: Final = 0.5
BLE_MAX_VELOCITY_MAX_MPS: Final = 15.0
DEFAULT_BLE_AWAY_TIMEOUT_S: Final = 180
BLE_AWAY_TIMEOUT_MIN_S: Final = 30
BLE_AWAY_TIMEOUT_MAX_S: Final = 900
BLE_REF_POWER_MIN_DBM: Final = -90
BLE_REF_POWER_MAX_DBM: Final = -30
NOISE_REDUCTION_LEVELS: Final[tuple[str, ...]] = ("strong", "light", "off")
DEFAULT_NOISE_REDUCTION: Final = "strong"
SECURITY_PIN_POLICIES: Final[tuple[str, ...]] = ("auto", "allow", "require_pin", "block")
BLE_CATEGORIES: Final[tuple[str, ...]] = ("auto", "phone", "ble_tag")
FUSION_MODES: Final[tuple[str, ...]] = ("weighted", "any_or", "ble_only", "ble_and_sensor", "sensor_only")
FUSION_THRESHOLD_MIN: Final = 20
FUSION_THRESHOLD_MAX: Final = 95
DEFAULT_ILLUMINANCE_DARK_LUX: Final = 0.5
DEFAULT_ILLUMINANCE_BRIGHT_LUX: Final = 40.0
ILLUMINANCE_DARK_LUX_MIN: Final = 0.0
ILLUMINANCE_DARK_LUX_MAX: Final = 500.0
ILLUMINANCE_BRIGHT_LUX_MIN: Final = 1.0
ILLUMINANCE_BRIGHT_LUX_MAX: Final = 100000.0
ANNOUNCE_PRIORITIES: Final[tuple[str, ...]] = ("normal", "warning", "critical")
NOTIFY_SPECIAL_TARGETS: Final[tuple[str, ...]] = ("all", "occupied_areas")
BROADCAST_TARGETS: Final[tuple[str, ...]] = ("all", "occupied_areas")

_HEX_COLOR: Final = re.compile(r"^#[0-9A-F]{6}$")
_REMOTE_GROUP_ID_RE: Final = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
_REMOTE_GROUP_REF: Final = re.compile(r"^group:[A-Za-z0-9_-]{1,48}$")
_MAX_ENTITY_ID_LEN: Final = 128
_MAX_CAM_LABEL_LEN: Final = 32
_MAX_AREA_ID_LEN: Final = 64
_MAX_DEVICE_TEXT_LEN: Final = 256


class SettingsScopeError(ValueError):
    """A save named keys outside its scope, or a value that isn't valid."""


def _check_scope(incoming: Mapping[str, object], allowed: tuple[str, ...], scope: str) -> None:
    unknown = sorted(str(k) for k in incoming if k not in allowed)
    if unknown:
        raise SettingsScopeError(f"{scope} settings don't include: {', '.join(unknown)}")


def _text(val: object) -> str:
    return str(val or "").strip()


def _coerce_bool(val: object) -> bool:
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "on", "yes")
    return bool(val)


def _entity_list(val: object, limit: int = MAX_LIST_ITEMS) -> list[str]:
    if not isinstance(val, (list, tuple)):
        return []
    out: list[str] = []
    for item in val:
        ent = _text(item)
        if ent and ent not in out:
            out.append(ent)
    return out[:limit]


def _broadcast_phrases(val: object, *, strict: bool = False) -> list[str]:
    if val is None:
        return []
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("broadcast_phrases must be a list of strings")
        return []
    out: list[str] = []
    for item in val:
        phrase = _text(item)[:MAX_BROADCAST_PHRASE_LEN]
        if phrase and phrase not in out:
            out.append(phrase)
    return out[:MAX_BROADCAST_PHRASES]


def _doorbell_reply_phrases(val: object, *, strict: bool = False) -> list[str]:
    if val is None:
        return []
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("doorbell_reply_phrases must be a list of strings")
        return []
    out: list[str] = []
    for item in val:
        phrase = _text(item)[:MAX_DOORBELL_REPLY_PHRASE_LEN]
        if phrase and phrase not in out:
            out.append(phrase)
    return out[:MAX_DOORBELL_REPLY_PHRASES]


def _clean_single_camera_config(
    cam_id: str, raw_entry: Mapping[str, object], *, strict: bool
) -> CameraConfigEntryDict:
    clean_label = (
        _text(raw_entry.get("label"))
        .replace("|", " ").replace("\x1e", " ").replace("\x1f", " ").replace("\r", " ").replace("\n", " ")
        .strip()[:_MAX_CAM_LABEL_LEN]
    )
    unlock_ent = _text(raw_entry.get("unlock_entity"))[:_MAX_ENTITY_ID_LEN]
    if unlock_ent and not unlock_ent.startswith(("lock.", "cover.")):
        if strict:
            raise SettingsScopeError(
                f"Expected a lock.* or cover.* entity for camera_configs[{cam_id}].unlock_entity, got {unlock_ent}"
            )
        unlock_ent = ""
    entry: CameraConfigEntryDict = {}
    if clean_label:
        entry["label"] = clean_label
    for flag_key in ("show_listen", "show_talk", "show_reply"):
        raw_flag = raw_entry.get(flag_key)
        if isinstance(raw_flag, bool):
            if flag_key == "show_listen":
                entry["show_listen"] = raw_flag
            elif flag_key == "show_talk":
                entry["show_talk"] = raw_flag
            else:
                entry["show_reply"] = raw_flag
        elif raw_flag is not None and strict:
            raise SettingsScopeError(f"camera_configs[{cam_id}].{flag_key} must be a boolean or null")
    if unlock_ent:
        entry["unlock_entity"] = unlock_ent
    return entry


def _camera_configs(val: object, *, strict: bool = False) -> dict[str, CameraConfigEntryDict]:
    """Validate and normalize per-camera display labels, action toggles, and unlock entity bindings."""
    if val is None:
        return {}
    if not isinstance(val, Mapping):
        if strict:
            raise SettingsScopeError("camera_configs must be a mapping keyed by camera entity ID")
        return {}
    out: dict[str, CameraConfigEntryDict] = {}
    for raw_key, raw_entry in list(val.items())[:MAX_LIST_ITEMS]:
        cam_id = _text(raw_key)[:_MAX_ENTITY_ID_LEN]
        if not cam_id.startswith("camera."):
            if strict:
                raise SettingsScopeError(f"Expected a camera.* key in camera_configs, got {cam_id}")
            continue
        if not isinstance(raw_entry, Mapping):
            if strict:
                raise SettingsScopeError(f"camera_configs[{cam_id}] must be an object")
            continue
        if entry := _clean_single_camera_config(cam_id, raw_entry, strict=strict):
            out[cam_id] = entry
    return out


def _remotes_list(val: object, *, strict: bool = False) -> list[str]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("remotes_list must be a list of entity IDs")
        return []
    out: list[str] = []
    for item in val:
        ent = _text(item)[:_MAX_ENTITY_ID_LEN]
        if not ent:
            continue
        if not ent.startswith(("media_player.", "remote.")):
            if strict:
                raise SettingsScopeError(
                    f"Expected a media_player.* or remote.* entity for remotes_list, got {ent}"
                )
            continue
        if ent not in out:
            out.append(ent)
    return out[:MAX_LIST_ITEMS]


def _volume_overrides(val: object, *, strict: bool = False) -> list[VolumeOverrideDict]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("volume_overrides must be a list")
        return []
    out: list[VolumeOverrideDict] = []
    for item in val:
        if isinstance(item, Mapping):
            spk = _text(item.get("speaker"))[:_MAX_ENTITY_ID_LEN]
            tgt = _text(item.get("target"))[:_MAX_ENTITY_ID_LEN]
            if spk and tgt:
                out.append({"speaker": spk, "target": tgt})
    return out[:MAX_LIST_ITEMS]


def _remote_groups(val: object, *, strict: bool = False) -> list[RemoteGroupDict]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("remote_groups must be a list")
        return []
    if strict and len(val) > MAX_REMOTE_GROUPS:
        raise SettingsScopeError(f"remote_groups supports at most {MAX_REMOTE_GROUPS} groups")
    out: list[RemoteGroupDict] = []
    seen_ids: set[str] = set()
    for item in val:
        if not isinstance(item, Mapping):
            if strict:
                raise SettingsScopeError("Each remote group must be an object")
            continue
        gid = _text(item.get("id"))
        if not gid:
            continue
        if not _REMOTE_GROUP_ID_RE.fullmatch(gid):
            if strict:
                raise SettingsScopeError(
                    f"Invalid remote group id '{gid}' (use 1-48 letters, digits, '_' or '-')"
                )
            continue
        if gid in seen_ids:
            if strict:
                raise SettingsScopeError(f"Duplicate remote group id '{gid}'")
            continue
        seen_ids.add(gid)
        out.append(
            {
                "id": gid,
                "name": _text(item.get("name"))[:MAX_REMOTE_GROUP_NAME_LEN] or gid,
                "area_id": _text(item.get("area_id"))[:_MAX_AREA_ID_LEN],
                "remotes": _entity_list(item.get("remotes")),
            }
        )
        if len(out) >= MAX_REMOTE_GROUPS:
            break
    return out


def _custom_palettes(val: object) -> list[CustomPaletteDict]:
    if not isinstance(val, (list, tuple)):
        return []
    out: list[CustomPaletteDict] = []
    for item in val:
        if not isinstance(item, Mapping):
            continue
        hex_val = _text(item.get("hex")).upper()
        if _HEX_COLOR.match(hex_val) and all(p["hex"] != hex_val for p in out):
            out.append({"name": _text(item.get("name"))[:MAX_PALETTE_NAME_LEN] or hex_val, "hex": hex_val})
    return out[:MAX_CUSTOM_PALETTES]


def _ignored_device_ids(val: object, *, strict: bool = False) -> list[str]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("ignored_discovered_devices must be a list")
        return []
    out: list[str] = []
    for item in val:
        if not isinstance(item, str):
            continue
        dev_id = item.strip()[:_MAX_ENTITY_ID_LEN]
        if dev_id and dev_id not in out:
            out.append(dev_id)
        if len(out) >= MAX_IGNORED_DISCOVERED:
            break
    return out


def _noise_reduction(val: object) -> str:
    level = _text(val).lower()
    return level if level in NOISE_REDUCTION_LEVELS else DEFAULT_NOISE_REDUCTION


def _ble_float(
    val: object, default: float, lo: float, hi: float, ndigits: int, *, strict: bool = False
) -> float:
    if val is None or (isinstance(val, str) and not val.strip()):
        return default
    if isinstance(val, bool) or not isinstance(val, (int, float, str)):
        if strict:
            msg = "Expected a number, not a boolean" if isinstance(val, bool) else f"Not a number: {val!r}"
            raise SettingsScopeError(msg)
        return default
    try:
        fval = float(val)
    except (TypeError, ValueError) as err:
        if strict:
            raise SettingsScopeError(f"Not a number: {err}") from None
        return default
    if not math.isfinite(fval):
        if strict:
            raise SettingsScopeError("Expected a finite number")
        return default
    return round(max(lo, min(hi, fval)), ndigits)


def _ble_int(val: object, default: int, lo: int, hi: int, *, strict: bool = False) -> int:
    if val is None or (isinstance(val, str) and not val.strip()):
        return default
    if isinstance(val, bool) or not isinstance(val, (int, float, str)):
        if strict:
            msg = "Expected a whole number, not a boolean" if isinstance(val, bool) else f"Not a whole number: {val!r}"
            raise SettingsScopeError(msg)
        return default
    try:
        fval = float(val)
    except (TypeError, ValueError) as err:
        if strict:
            raise SettingsScopeError(f"Not a whole number: {err}") from None
        return default
    if not math.isfinite(fval):
        if strict:
            raise SettingsScopeError("Expected a finite whole number")
        return default
    return max(lo, min(hi, round(fval)))


def _seed_area_fusion_current(current: Mapping[str, object]) -> AreaFusionConfigDict:
    out: AreaFusionConfigDict = {}
    if isinstance(raw_mode := current.get("mode"), str):
        out["mode"] = raw_mode
    raw_pct = current.get("threshold_pct")
    if isinstance(raw_pct, int) and not isinstance(raw_pct, bool):
        out["threshold_pct"] = int(raw_pct)
    if isinstance(raw_sensors := current.get("sensors"), list):
        out["sensors"] = [str(s) for s in raw_sensors if isinstance(s, str)]
    return out


def clean_area_fusion(
    current: Mapping[str, object], update: Mapping[str, object], allowed_sensors: set[str]
) -> AreaFusionConfigDict:
    """Return one Area's fusion settings after a Studio change (`area_fusion_config[<area_id>]`)."""
    out = _seed_area_fusion_current(current)
    if "mode" in update:
        mode = _text(update["mode"]).lower()
        if mode not in FUSION_MODES:
            raise SettingsScopeError(f"Unknown fusion mode: {mode or '(empty)'}")
        out["mode"] = mode
    if "threshold_pct" in update:
        raw_pct = update["threshold_pct"]
        if isinstance(raw_pct, bool) or not isinstance(raw_pct, (int, float, str)):
            raise SettingsScopeError("The occupancy threshold must be a whole percent")
        try:
            pct = int(raw_pct)
        except (TypeError, ValueError):
            raise SettingsScopeError("The occupancy threshold must be a whole percent") from None
        out["threshold_pct"] = max(FUSION_THRESHOLD_MIN, min(FUSION_THRESHOLD_MAX, pct))
    if "sensors" in update:
        raw_sensors = update["sensors"]
        if not isinstance(raw_sensors, (list, tuple)):
            raise SettingsScopeError("sensors must be a list of entity IDs")
        sensors: list[str] = []
        for item in raw_sensors:
            ent = _text(item)
            if ent and ent not in sensors:
                sensors.append(ent)
        if unknown := [s for s in sensors if s not in allowed_sensors]:
            raise SettingsScopeError(f"Not a sensor of this Area: {', '.join(unknown)}")
        out["sensors"] = sensors
    return out


def _seed_existing_lux(raw: object, lo: float, hi: float) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return max(lo, min(hi, val)) if math.isfinite(val) else None


def _parse_updated_lux(
    raw: object, *, label: str, bounds: tuple[float, float], range_msg: str, ndigits: int
) -> float:
    lo, hi = bounds
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise SettingsScopeError(f"{label} must be a number")
    try:
        val = float(raw)
    except (TypeError, ValueError):
        raise SettingsScopeError(f"{label} must be a number") from None
    if not math.isfinite(val):
        raise SettingsScopeError(f"{label} must be a finite number")
    if val < lo or val > hi:
        raise SettingsScopeError(range_msg)
    return round(val, ndigits)


def _seed_sensor_bounds(raw: object) -> dict[str, dict[str, float]]:
    if not isinstance(raw, Mapping):
        return {}
    bounds: dict[str, dict[str, float]] = {}
    for raw_eid, raw_pair in raw.items():
        eid = _text(raw_eid)[:_MAX_ENTITY_ID_LEN]
        if not eid.startswith("sensor.") or not isinstance(raw_pair, Mapping):
            continue
        d_val = _seed_existing_lux(
            raw_pair.get("dark_lux"), ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX
        )
        b_val = _seed_existing_lux(
            raw_pair.get("bright_lux"), ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX
        )
        if d_val is None or b_val is None:
            continue
        bounds[eid] = {
            "dark_lux": round(d_val, 2),
            "bright_lux": round(max(d_val + 1.0, b_val), 1),
        }
    return bounds


def _seed_area_illuminance_current(
    current: Mapping[str, object],
) -> tuple[AreaIlluminanceConfigDict, str, dict[str, dict[str, float]]]:
    out: AreaIlluminanceConfigDict = {}
    prev_ent = ""
    if isinstance(current.get("entity_id"), str):
        prev_ent = _text(current["entity_id"])
        out["entity_id"] = prev_ent
    if (cur_d := _seed_existing_lux(current.get("dark_lux"), ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX)) is not None:
        out["dark_lux"] = cur_d
    if (cur_b := _seed_existing_lux(current.get("bright_lux"), ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX)) is not None:
        out["bright_lux"] = cur_b
    if isinstance(current.get("calibrated_entity_id"), str):
        cal_eid = _text(current["calibrated_entity_id"])[:_MAX_ENTITY_ID_LEN]
        if cal_eid.startswith("sensor."):
            out["calibrated_entity_id"] = cal_eid
    sensor_bounds = _seed_sensor_bounds(current.get("sensor_bounds"))
    if sensor_bounds:
        out["sensor_bounds"] = sensor_bounds
    return out, prev_ent, sensor_bounds


def clean_area_illuminance(
    current: Mapping[str, object], update: Mapping[str, object], allowed_sensors: set[str]
) -> AreaIlluminanceConfigDict:
    """Return one Area's ambient light calibration after a Studio change (`area_illuminance_config[<area_id>]`)."""
    out, prev_ent, sensor_bounds = _seed_area_illuminance_current(current)
    has_manual_bounds = "dark_lux" in update or "bright_lux" in update

    if "entity_id" in update:
        ent = _text(update["entity_id"])
        if ent in ("", "auto"):
            out["entity_id"] = "auto"
        elif ent in ("average", "disabled") or ent in allowed_sensors:
            out["entity_id"] = ent
        else:
            raise SettingsScopeError(f"Not an illuminance sensor: {ent}")
        new_ent = out["entity_id"]
        if (
            not has_manual_bounds
            and new_ent.startswith("sensor.")
            and new_ent != prev_ent
        ):
            if new_ent in sensor_bounds:
                out["dark_lux"] = sensor_bounds[new_ent]["dark_lux"]
                out["bright_lux"] = sensor_bounds[new_ent]["bright_lux"]
                out["calibrated_entity_id"] = new_ent
            else:
                out["dark_lux"] = DEFAULT_ILLUMINANCE_DARK_LUX
                out["bright_lux"] = DEFAULT_ILLUMINANCE_BRIGHT_LUX
                out["calibrated_entity_id"] = ""

    if "dark_lux" in update:
        out["dark_lux"] = _parse_updated_lux(
            update["dark_lux"],
            label="Dark lux",
            bounds=(ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX),
            range_msg="Dark lux must be between 0 and 500 lx",
            ndigits=2,
        )
    if "bright_lux" in update:
        out["bright_lux"] = _parse_updated_lux(
            update["bright_lux"],
            label="Bright lux",
            bounds=(ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX),
            range_msg="Bright lux must be between 1 and 100000 lx",
            ndigits=1,
        )

    dark_eff = float(out.get("dark_lux", DEFAULT_ILLUMINANCE_DARK_LUX))
    bright_eff = float(out.get("bright_lux", DEFAULT_ILLUMINANCE_BRIGHT_LUX))
    if has_manual_bounds and bright_eff <= dark_eff:
        raise SettingsScopeError("Bright lux must be greater than dark lux")
    if bright_eff < dark_eff + 1.0:
        bright_eff = round(min(ILLUMINANCE_BRIGHT_LUX_MAX, dark_eff + 1.0), 1)
        out["bright_lux"] = bright_eff

    eff_ent = str(out.get("entity_id") or "")
    if has_manual_bounds:
        target_bound_eid = (
            eff_ent
            if eff_ent.startswith("sensor.")
            else (
                str(out.get("calibrated_entity_id") or "")
                if eff_ent in ("", "auto")
                else ""
            )
        )
        if target_bound_eid.startswith("sensor."):
            sensor_bounds[target_bound_eid] = {
                "dark_lux": round(dark_eff, 2),
                "bright_lux": round(bright_eff, 1),
            }
            out["sensor_bounds"] = sensor_bounds
            out["calibrated_entity_id"] = target_bound_eid
    return out


def _domain_entity_list(val: object, prefix: str, limit: int, label: str) -> list[str]:
    if not isinstance(val, (list, tuple)):
        raise SettingsScopeError(f"{label} must be a list of entity IDs")
    out: list[str] = []
    for item in val:
        ent = _text(item)
        if not ent:
            continue
        if not ent.startswith(prefix):
            raise SettingsScopeError(f"Expected a {prefix}* entity for {label}, got {ent}")
        if ent not in out:
            out.append(ent)
    return out[:limit]


def _safe_domain_entity_list(val: object, prefix: str, limit: int) -> list[str]:
    if not isinstance(val, (list, tuple)):
        return []
    out: list[str] = []
    for item in val:
        ent = _text(item)
        if ent and ent.startswith(prefix) and ent not in out:
            out.append(ent)
    return out[:limit]


_SYSTEM_DOMAIN_LIST_SPECS: Final[tuple[tuple[str, str, int], ...]] = (
    ("thermostat_entities", "climate.", MAX_THERMOSTATS),
    ("lock_entities", "lock.", MAX_LOCKS),
    ("garage_entities", "cover.", MAX_GARAGES),
    ("vacuum_entities", "vacuum.", MAX_VACUUMS),
    ("broadcast_speakers", "media_player.", MAX_BROADCAST_SPEAKERS),
    ("camera_entities", "camera.", MAX_LIST_ITEMS),
    ("calendar_entities", "calendar.", MAX_CALENDARS),
)

_SYSTEM_BLE_FLOAT_SPECS: Final[tuple[tuple[str, float, float, float, int], ...]] = (
    ("ble_attenuation", DEFAULT_BLE_ATTENUATION, BLE_ATTENUATION_MIN, BLE_ATTENUATION_MAX, 2),
    ("ble_max_radius_m", DEFAULT_BLE_MAX_RADIUS_M, BLE_MAX_RADIUS_MIN_M, BLE_MAX_RADIUS_MAX_M, 1),
    ("ble_max_velocity_mps", DEFAULT_BLE_MAX_VELOCITY_MPS, BLE_MAX_VELOCITY_MIN_MPS, BLE_MAX_VELOCITY_MAX_MPS, 1),
)


def _clean_system_single_entities(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    for key in SYSTEM_ENTITY_KEYS:
        if key not in incoming:
            continue
        ent = _text(incoming[key])[:_MAX_ENTITY_ID_LEN]
        if ent:
            expected = "weather." if key == "weather_entity" else "alarm_control_panel."
            if not ent.startswith(expected):
                raise SettingsScopeError(f"Expected a {expected}* entity for {key}, got {ent}")
        out[key] = ent


def _clean_area_pinned_entities(
    raw: object, *, strict: bool = False
) -> dict[str, list[str]]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("area_pinned_entities must be a mapping")
        return {}
    out: dict[str, list[str]] = {}
    for raw_area, raw_ents in list(raw.items())[:_MAX_BACKUP_AREAS]:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id:
            continue
        if not isinstance(raw_ents, (list, tuple)):
            if strict:
                raise SettingsScopeError(
                    f"area_pinned_entities[{area_id}] must be a list of entity IDs"
                )
            continue
        cleaned: list[str] = []
        for item in raw_ents:
            ent = _text(item)[:_MAX_ENTITY_ID_LEN]
            if not ent:
                continue
            if not ent.startswith(_AREA_PINNED_PREFIXES):
                if strict:
                    raise SettingsScopeError(
                        f"Unsupported entity domain for area_pinned_entities[{area_id}]: {ent}"
                    )
                continue
            if ent not in cleaned:
                cleaned.append(ent)
            if len(cleaned) >= MAX_AREA_PINNED_ENTITIES:
                break
        if cleaned:
            out[area_id] = cleaned
    return out


def _clean_system_ble_and_misc(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    for key, dflt, lo, hi, ndigits in _SYSTEM_BLE_FLOAT_SPECS:
        if key in incoming:
            out[key] = _ble_float(incoming[key], dflt, lo, hi, ndigits, strict=True)
    if "ble_away_timeout_s" in incoming:
        out["ble_away_timeout_s"] = _ble_int(
            incoming["ble_away_timeout_s"],
            DEFAULT_BLE_AWAY_TIMEOUT_S,
            BLE_AWAY_TIMEOUT_MIN_S,
            BLE_AWAY_TIMEOUT_MAX_S,
            strict=True,
        )
    if "ignored_discovered_devices" in incoming:
        out["ignored_discovered_devices"] = _ignored_device_ids(incoming["ignored_discovered_devices"], strict=True)
    if "area_pinned_entities" in incoming:
        out["area_pinned_entities"] = _clean_area_pinned_entities(
            incoming["area_pinned_entities"], strict=True
        )


def clean_system_settings(incoming: Mapping[str, object]) -> dict[str, SettingValue]:
    """Validate and normalize a System save (`camera_entities` is the sole canonical camera list)."""
    _check_scope(incoming, SYSTEM_SETTING_KEYS, "System")
    out: dict[str, SettingValue] = {}
    _clean_system_single_entities(incoming, out)
    for key, prefix, limit in _SYSTEM_DOMAIN_LIST_SPECS:
        if key in incoming:
            out[key] = _domain_entity_list(incoming[key], prefix, limit, key)
    if "broadcast_phrases" in incoming:
        out["broadcast_phrases"] = _broadcast_phrases(incoming["broadcast_phrases"], strict=True)
    if "doorbell_reply_phrases" in incoming:
        out["doorbell_reply_phrases"] = _doorbell_reply_phrases(
            incoming["doorbell_reply_phrases"], strict=True
        )
    cleaned_cam_configs: dict[str, CameraConfigEntryDict] | None = None
    if "camera_configs" in incoming:
        cleaned_cam_configs = _camera_configs(incoming["camera_configs"], strict=True)
        out["camera_configs"] = cleaned_cam_configs
    if "remotes_list" in incoming:
        out["remotes_list"] = _remotes_list(incoming["remotes_list"], strict=True)
    if "remote_groups" in incoming:
        out["remote_groups"] = _remote_groups(incoming["remote_groups"], strict=True)
    if "volume_overrides" in incoming:
        out["volume_overrides"] = _volume_overrides(incoming["volume_overrides"], strict=True)
    if "custom_palettes" in incoming:
        out["custom_palettes"] = _custom_palettes(incoming["custom_palettes"])
    if "doorbell_noise_reduction" in incoming:
        out["doorbell_noise_reduction"] = _noise_reduction(incoming["doorbell_noise_reduction"])
    _clean_system_ble_and_misc(incoming, out)
    cam_entities = out.get("camera_entities")
    if isinstance(cam_entities, list) and cleaned_cam_configs is not None:
        valid_cams = set(cam_entities)
        out["camera_configs"] = {
            cid: cfg for cid, cfg in cleaned_cam_configs.items() if cid in valid_cams
        }
    return out


_MAX_SCANNER_OFFSETS: Final = 64
_SCANNER_OFFSET_ABS_MAX: Final = 25.0
_MAX_BACKUP_AREAS: Final = 128
_MAX_BACKUP_DEVICE_GROUPS: Final = 32
_GROUP_ID_RE: Final = re.compile(r"^[a-z0-9_-]{1,48}$")


def _clean_ble_scanner_offsets(raw: object) -> dict[str, float]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("ble_scanner_offsets must be a mapping")
    out: dict[str, float] = {}
    for raw_src, raw_off in list(raw.items())[:_MAX_SCANNER_OFFSETS]:
        src = _text(raw_src).upper()[:_MAX_ENTITY_ID_LEN]
        if not src:
            continue
        if isinstance(raw_off, bool) or not isinstance(raw_off, (int, float, str)):
            raise SettingsScopeError(f"ble_scanner_offsets[{src}] must be a number")
        try:
            val = float(raw_off)
        except (TypeError, ValueError):
            raise SettingsScopeError(f"ble_scanner_offsets[{src}] must be a number") from None
        if not math.isfinite(val):
            raise SettingsScopeError(f"ble_scanner_offsets[{src}] must be finite")
        clamped = round(max(-_SCANNER_OFFSET_ABS_MAX, min(_SCANNER_OFFSET_ABS_MAX, val)), 1)
        if abs(clamped) >= 0.1:
            out[src] = clamped
    return out


def _clean_ble_area_signatures(raw: object) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("ble_area_signatures must be a mapping")
    out: dict[str, dict[str, Any]] = {}
    for raw_area, raw_sig in list(raw.items())[:_MAX_BACKUP_AREAS]:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_sig, Mapping):
            continue
        spots = extract_signature_spots(raw_sig)
        if not spots:
            continue
        sample_total = sum(
            cnt
            for sp in spots
            if isinstance((cnt := sp.get("sample_count")), int) and not isinstance(cnt, bool)
        )
        out[area_id] = {
            "spots": spots,
            "captured_at": _text(raw_sig.get("captured_at") or spots[-1].get("captured_at"))[:64],
            "sample_count": sample_total,
        }
    return out


def _clean_backup_device_groups(raw: object) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise SettingsScopeError("device_groups must be a list")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw[:_MAX_BACKUP_DEVICE_GROUPS]:
        if not isinstance(item, Mapping):
            raise SettingsScopeError("Each device_groups entry must be an object")
        gid = _text(item.get("id")).lower()[:48]
        gname = _text(item.get("name"))[:64]
        if not gid or not _GROUP_ID_RE.match(gid) or not gname or gid in seen:
            raise SettingsScopeError(f"Invalid device group entry '{gid or gname}'")
        seen.add(gid)
        raw_cfg = item.get("device_config")
        cleaned_cfg: dict[str, Any] = {}
        if isinstance(raw_cfg, Mapping):
            allowed_sub = {
                k: v for k, v in raw_cfg.items() if k in DEVICE_SETTING_KEYS and v is not None
            }
            if allowed_sub:
                cleaned_cfg = dict(clean_device_settings(allowed_sub))
        out.append(
            {
                "id": gid,
                "name": gname,
                "description": _text(item.get("description"))[:200],
                "builtin": bool(item.get("builtin", False)),
                "include_display": bool(item.get("include_display", False)),
                "include_interface": bool(item.get("include_interface", False)),
                "device_config": cleaned_cfg,
            }
        )
    return out


def _clean_backup_area_fusion_config(raw: object) -> dict[str, AreaFusionConfigDict]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("area_fusion_config must be a mapping")
    out: dict[str, AreaFusionConfigDict] = {}
    for raw_area, raw_cfg in list(raw.items())[:_MAX_BACKUP_AREAS]:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        raw_sensors = raw_cfg.get("sensors")
        sensor_list = (
            [_text(s)[:_MAX_ENTITY_ID_LEN] for s in raw_sensors if _text(s)]
            if isinstance(raw_sensors, list)
            else []
        )
        out[area_id] = clean_area_fusion(
            {},
            {
                k: raw_cfg[k]
                for k in ("mode", "threshold_pct", "sensors")
                if k in raw_cfg
            },
            set(sensor_list),
        )
    return out


def _clean_backup_area_illuminance_config(
    raw: object,
) -> dict[str, AreaIlluminanceConfigDict]:
    if not isinstance(raw, Mapping):
        raise SettingsScopeError("area_illuminance_config must be a mapping")
    out: dict[str, AreaIlluminanceConfigDict] = {}
    for raw_area, raw_cfg in list(raw.items())[:_MAX_BACKUP_AREAS]:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        ent = _text(raw_cfg.get("entity_id"))[:_MAX_ENTITY_ID_LEN]
        allowed = (
            {ent} if ent and ent not in ("auto", "average", "disabled") else set()
        )
        seed: dict[str, object] = {}
        if "calibrated_entity_id" in raw_cfg:
            seed["calibrated_entity_id"] = raw_cfg["calibrated_entity_id"]
        if "sensor_bounds" in raw_cfg:
            seed["sensor_bounds"] = raw_cfg["sensor_bounds"]
        out[area_id] = clean_area_illuminance(
            seed,
            {k: raw_cfg[k] for k in ("entity_id", "dark_lux", "bright_lux") if k in raw_cfg},
            allowed,
        )
    return out


def _clean_system_ble_uuid(raw: object) -> str:
    raw_str = _text(raw)
    if not raw_str:
        return ""
    try:
        return str(uuid.UUID(raw_str)).upper()
    except ValueError as err:
        raise SettingsScopeError(f"Invalid system_ble_uuid: {err}") from None


def clean_system_backup_settings(incoming: Mapping[str, object]) -> dict[str, Any]:
    """Validate and normalize all System-level keys in a backup bundle (including BLE/groups/fusion)."""
    allowed_all = (*SYSTEM_SETTING_KEYS, *BACKUP_EXTRA_SYSTEM_KEYS)
    _check_scope(incoming, allowed_all, "System backup")
    base_in = {k: v for k, v in incoming.items() if k in SYSTEM_SETTING_KEYS}
    out: dict[str, Any] = dict(clean_system_settings(base_in)) if base_in else {}
    if "ble_scanner_offsets" in incoming:
        out["ble_scanner_offsets"] = _clean_ble_scanner_offsets(incoming["ble_scanner_offsets"])
    if "ble_area_signatures" in incoming:
        out["ble_area_signatures"] = _clean_ble_area_signatures(incoming["ble_area_signatures"])
    if "device_groups" in incoming:
        out["device_groups"] = _clean_backup_device_groups(incoming["device_groups"])
    if "area_fusion_config" in incoming:
        out["area_fusion_config"] = _clean_backup_area_fusion_config(incoming["area_fusion_config"])
    if "area_illuminance_config" in incoming:
        out["area_illuminance_config"] = _clean_backup_area_illuminance_config(
            incoming["area_illuminance_config"]
        )
    if "system_ble_uuid" in incoming:
        clean_uuid = _clean_system_ble_uuid(incoming["system_ble_uuid"])
        if clean_uuid:
            out["system_ble_uuid"] = clean_uuid
    return out


def _require_int(raw: object, key: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        msg = (
            f"Expected a whole number for {key}, not a boolean"
            if isinstance(raw, bool)
            else f"Not a whole number: {raw!r}"
        )
        raise SettingsScopeError(msg)
    try:
        return int(raw)
    except (TypeError, ValueError) as err:
        raise SettingsScopeError(f"Not a whole number: {err}") from None


def _clean_device_scalars(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    for key in DEVICE_TEXT_KEYS:
        if key in incoming:
            out[key] = _text(incoming[key])[:_MAX_DEVICE_TEXT_LEN]
    for key in DEVICE_BOOL_KEYS:
        if key in incoming:
            out[key] = _coerce_bool(incoming[key])
    for cycle_key in ("wallpaper_cycle_minutes", "screensaver_cycle_minutes"):
        if cycle_key in incoming:
            out[cycle_key] = max(0, _require_int(incoming[cycle_key], cycle_key))
    if "area_follow_dwell_s" in incoming:
        dwell = _require_int(incoming["area_follow_dwell_s"], "area_follow_dwell_s")
        out["area_follow_dwell_s"] = max(DWELL_MIN_S, min(DWELL_MAX_S, dwell))


def _clean_device_ble_ref_power(raw_ref: object) -> int | None:
    if raw_ref is None or (isinstance(raw_ref, str) and not raw_ref.strip()):
        return None
    if isinstance(raw_ref, bool) or not isinstance(raw_ref, (int, float, str)):
        raise SettingsScopeError("ble_ref_power must be an integer in -90..-30 dBm")
    try:
        ref_f = float(raw_ref)
    except (TypeError, ValueError) as err:
        raise SettingsScopeError(f"Invalid ble_ref_power: {err}") from None
    if not math.isfinite(ref_f):
        raise SettingsScopeError("ble_ref_power must be a finite number")
    return max(BLE_REF_POWER_MIN_DBM, min(BLE_REF_POWER_MAX_DBM, round(ref_f)))


def _clean_nullable_device_float(
    raw: object, key: str, lo: float, hi: float, ndigits: int
) -> float | None:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise SettingsScopeError(f"{key} must be a number in {lo}..{hi}")
    try:
        fval = float(raw)
    except (TypeError, ValueError) as err:
        raise SettingsScopeError(f"Invalid {key}: {err}") from None
    if not math.isfinite(fval):
        raise SettingsScopeError(f"{key} must be a finite number")
    return round(max(lo, min(hi, fval)), ndigits)


def _clean_nullable_device_int(
    raw: object, key: str, lo: int, hi: int
) -> int | None:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise SettingsScopeError(f"{key} must be an integer in {lo}..{hi}")
    try:
        fval = float(raw)
    except (TypeError, ValueError) as err:
        raise SettingsScopeError(f"Invalid {key}: {err}") from None
    if not math.isfinite(fval):
        raise SettingsScopeError(f"{key} must be a finite number")
    return max(lo, min(hi, round(fval)))


def _clean_device_pools_and_ble(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    for pool_mode_key in ("wallpaper_mode", "screensaver_photo_mode"):
        if pool_mode_key in out:
            pm = str(out[pool_mode_key] or "").lower()
            if pm not in PHOTO_POOL_MODES:
                raise SettingsScopeError(f"Unknown {pool_mode_key}: {pm or '(empty)'}")
            out[pool_mode_key] = pm

    for pool_ids_key in ("wallpaper_favorites", "screensaver_photo_ids"):
        if pool_ids_key not in incoming:
            continue
        raw_pids = incoming[pool_ids_key]
        if not isinstance(raw_pids, (list, tuple)):
            raise SettingsScopeError(f"{pool_ids_key} must be a list of photo IDs")
        cleaned_pids: list[str] = []
        for item in raw_pids:
            pid = _text(item)[:_MAX_ENTITY_ID_LEN]
            if pid and pid not in cleaned_pids:
                cleaned_pids.append(pid)
            if len(cleaned_pids) >= MAX_PHOTO_POOL_IDS:
                break
        out[pool_ids_key] = cleaned_pids

    if "ble_ref_power" in incoming:
        out["ble_ref_power"] = _clean_device_ble_ref_power(incoming["ble_ref_power"])
    if "ble_device_attenuation" in incoming:
        out["ble_device_attenuation"] = _clean_nullable_device_float(
            incoming["ble_device_attenuation"],
            "ble_device_attenuation",
            BLE_ATTENUATION_MIN,
            BLE_ATTENUATION_MAX,
            2,
        )
    if "ble_device_max_radius_m" in incoming:
        out["ble_device_max_radius_m"] = _clean_nullable_device_float(
            incoming["ble_device_max_radius_m"],
            "ble_device_max_radius_m",
            BLE_MAX_RADIUS_MIN_M,
            BLE_MAX_RADIUS_MAX_M,
            1,
        )
    if "ble_device_away_timeout_s" in incoming:
        out["ble_device_away_timeout_s"] = _clean_nullable_device_int(
            incoming["ble_device_away_timeout_s"],
            "ble_device_away_timeout_s",
            BLE_AWAY_TIMEOUT_MIN_S,
            BLE_AWAY_TIMEOUT_MAX_S,
        )


def _clean_device_lists_and_shortcuts(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    try:
        if "area_categories" in out:
            out["area_categories"] = normalize_area_categories(str(out["area_categories"]))
        if "home_categories" in out:
            out["home_categories"] = normalize_home_categories(str(out["home_categories"]))
        if "tools_items" in incoming:
            out["tools_items"] = normalize_tools_items(incoming["tools_items"])
        if "games_items" in incoming:
            out["games_items"] = normalize_games_items(incoming["games_items"])
        if "activity_sources" in incoming:
            out["activity_sources"] = normalize_activity_sources(incoming["activity_sources"])
        if "dock_items" in incoming:
            out["dock_items"] = normalize_dock_items(incoming["dock_items"], strict=True)
        if "pinned_items" in incoming:
            out["pinned_items"] = normalize_pinned_items(incoming["pinned_items"], strict=True)
        if "pinned_page_titles" in incoming:
            out["pinned_page_titles"] = normalize_pinned_page_titles(
                incoming["pinned_page_titles"], strict=True
            )
    except ValueError as err:
        raise SettingsScopeError(str(err)) from None

    for key, prefix, limit in (
        ("broadcast_speaker_entities", "media_player.", MAX_BROADCAST_SPEAKERS),
        ("camera_visible_entities", "camera.", MAX_LIST_ITEMS),
        ("camera_carousel_entities", "camera.", MAX_LIST_ITEMS),
        ("screensaver_camera_grid_entities", "camera.", 4),
    ):
        if key in incoming:
            out[key] = _domain_entity_list(incoming[key], prefix, limit, key)
    for cam_key in ("camera_pinned_entity", "screensaver_camera_entity"):
        if cam_key in incoming:
            cam_ent = _text(incoming[cam_key])[:_MAX_ENTITY_ID_LEN]
            if cam_ent and not cam_ent.startswith("camera."):
                raise SettingsScopeError(
                    f"Expected a camera.* entity for {cam_key}, got {cam_ent}"
                )
            out[cam_key] = cam_ent


def _clean_text_pref_spec(key: str, raw_v: object) -> str:
    try:
        if key == "world_clocks":
            return normalize_world_clocks_spec(raw_v, strict=True)
        if key == "local_clock_label":
            return sanitize_clock_label(raw_v)
        if key == "alarms_summary":
            return normalize_alarms_summary(raw_v, strict=True)
        return _text(raw_v)
    except ValueError as err:
        raise SettingsScopeError(str(err)) from None


def _clean_single_pref_spec(spec: DevicePrefSpec, raw_v: object) -> bool | int | str:
    if spec.domain == "switch":
        return _coerce_bool(raw_v)
    if spec.domain == "select":
        opt_v = _text(raw_v)
        if opt_v not in spec.options:
            raise SettingsScopeError(f"Unknown option for {spec.key}: {opt_v or '(empty)'}")
        return opt_v
    if spec.domain == "text":
        return _clean_text_pref_spec(spec.key, raw_v)
    num_v = _require_int(raw_v, spec.key)
    if spec.key == "calendar_lookahead_days":
        return snap_calendar_lookahead_days(num_v)
    if spec.key == "screensaver_brightness":
        return normalize_screensaver_brightness(num_v)
    if spec.min_val is not None:
        num_v = max(spec.min_val, num_v)
    if spec.max_val is not None:
        num_v = min(spec.max_val, num_v)
    return num_v


def _validate_device_identity_fields(out: dict[str, SettingValue]) -> None:
    if "ble_beacon_uuid" in out:
        raw_uuid = str(out["ble_beacon_uuid"] or "").strip()
        if raw_uuid:
            try:
                out["ble_beacon_uuid"] = str(uuid.UUID(raw_uuid)).upper()
            except ValueError as err:
                raise SettingsScopeError(f"Invalid ble_beacon_uuid: {err}") from None
    for key, prefix in (
        ("default_speaker", "media_player."),
        ("ma_player_entity", "media_player."),
        ("assigned_person", "person."),
    ):
        if key not in out:
            continue
        ent = str(out[key] or "").strip()[:_MAX_ENTITY_ID_LEN]
        if ent and not ent.startswith(prefix):
            raise SettingsScopeError(f"Expected a {prefix}* entity for {key}, got {ent}")
        out[key] = ent


def _validate_device_enum_strings(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    _validate_device_identity_fields(out)
    if "device_custom_color" in incoming:
        color = _text(incoming["device_custom_color"]).upper()
        if not _HEX_COLOR.match(color):
            raise SettingsScopeError(f"Not a #RRGGBB color: {color or '(empty)'}")
        out["device_custom_color"] = color
    if "security_pin_policy" in out:
        pol = str(out["security_pin_policy"] or "").lower()
        if pol not in SECURITY_PIN_POLICIES:
            raise SettingsScopeError(f"Unknown security PIN policy: {pol or '(empty)'}")
        out["security_pin_policy"] = pol
    if "device_remote_group" in out:
        rem_grp = str(out["device_remote_group"] or "") or "area_auto"
        if rem_grp not in ("area_auto", "all") and not _REMOTE_GROUP_REF.match(rem_grp):
            raise SettingsScopeError(f"Unknown remote group mode: {rem_grp}")
        out["device_remote_group"] = rem_grp
    if "ble_category" in out:
        ble_cat = (str(out["ble_category"] or "") or "auto").lower()
        if ble_cat not in BLE_CATEGORIES:
            raise SettingsScopeError(f"Unknown BLE category: {ble_cat}")
        out["ble_category"] = ble_cat


def _apply_device_enums_and_traits(
    incoming: Mapping[str, object],
    current: Mapping[str, object] | None,
    out: dict[str, SettingValue],
    *,
    is_round_display: bool | None,
    supports_hw_jpeg: bool | None,
    strict_traits: bool,
) -> None:
    eff_home_enabled = (
        out["home_screen_enabled"]
        if "home_screen_enabled" in out
        else resolve_device_pref_value(current or {}, "home_screen_enabled")
    )
    eff_start = (
        out["start_screen"]
        if "start_screen" in out
        else resolve_device_pref_value(current or {}, "start_screen")
    )
    if not eff_home_enabled and eff_start == "Home":
        out["start_screen"] = "Time App"

    _ = is_round_display  # D-090 lifted: all 8 clock faces are supported on every display shape

    if supports_hw_jpeg is False and out.get("camera_doorbell_popup") == "Live Video":
        if strict_traits:
            raise SettingsScopeError("Live Video doorbell popup requires hardware JPEG decoding")
        out["camera_doorbell_popup"] = "Snapshot"

    if (
        out.get("native_ble_tracking") is True
        and "ble_auto_switch" not in incoming
        and current is not None
        and not bool(current.get("native_ble_tracking", True))
    ):
        out["ble_auto_switch"] = True

    _validate_device_enum_strings(incoming, out)


def clean_device_settings(
    incoming: Mapping[str, object],
    current: Mapping[str, object] | None = None,
    *,
    is_round_display: bool | None = None,
    supports_hw_jpeg: bool | None = None,
    strict_traits: bool = False,
) -> dict[str, SettingValue]:
    """Validate and normalize a Device save."""
    _check_scope(incoming, DEVICE_SETTING_KEYS, "Device")
    out: dict[str, SettingValue] = {}
    _clean_device_scalars(incoming, out)
    _clean_device_pools_and_ble(incoming, out)
    _clean_device_lists_and_shortcuts(incoming, out)
    for spec in DEVICE_PREF_SPECS:
        if spec.key in incoming:
            out[spec.key] = _clean_single_pref_spec(spec, incoming[spec.key])
    _apply_device_enums_and_traits(
        incoming,
        current,
        out,
        is_round_display=is_round_display,
        supports_hw_jpeg=supports_hw_jpeg,
        strict_traits=strict_traits,
    )
    return out


def system_settings_view(global_cfg: Mapping[str, object]) -> SystemSettingsViewDict:
    """Return the System settings as Studio shows them, read straight from `.storage/latter.site`."""
    return {
        "weather_entity": _text(global_cfg.get("weather_entity")),
        "alarm_entity": _text(global_cfg.get("alarm_entity")),
        "thermostat_entities": _safe_domain_entity_list(global_cfg.get("thermostat_entities"), "climate.", MAX_THERMOSTATS),
        "lock_entities": _safe_domain_entity_list(global_cfg.get("lock_entities"), "lock.", MAX_LOCKS),
        "garage_entities": _safe_domain_entity_list(global_cfg.get("garage_entities"), "cover.", MAX_GARAGES),
        "vacuum_entities": _safe_domain_entity_list(global_cfg.get("vacuum_entities"), "vacuum.", MAX_VACUUMS),
        "broadcast_speakers": _safe_domain_entity_list(global_cfg.get("broadcast_speakers"), "media_player.", MAX_BROADCAST_SPEAKERS),
        "broadcast_phrases": (
            _broadcast_phrases(global_cfg.get("broadcast_phrases"))
            if "broadcast_phrases" in global_cfg
            else list(DEFAULT_STUDIO_BROADCAST_PHRASES)
        ),
        "doorbell_reply_phrases": (
            _doorbell_reply_phrases(global_cfg.get("doorbell_reply_phrases"))
            if "doorbell_reply_phrases" in global_cfg
            else list(DEFAULT_STUDIO_DOORBELL_REPLY_PHRASES)
        ),
        "camera_entities": _safe_domain_entity_list(global_cfg.get("camera_entities"), "camera.", MAX_LIST_ITEMS),
        "camera_configs": _camera_configs(global_cfg.get("camera_configs")),
        "remotes_list": _remotes_list(global_cfg.get("remotes_list")),
        "remote_groups": _remote_groups(global_cfg.get("remote_groups")),
        "volume_overrides": _volume_overrides(global_cfg.get("volume_overrides")),
        "calendar_entities": _safe_domain_entity_list(global_cfg.get("calendar_entities"), "calendar.", MAX_CALENDARS),
        "custom_palettes": _custom_palettes(global_cfg.get("custom_palettes")),
        "doorbell_noise_reduction": _noise_reduction(global_cfg.get("doorbell_noise_reduction")),
        "ble_attenuation": _ble_float(global_cfg.get("ble_attenuation"), DEFAULT_BLE_ATTENUATION, BLE_ATTENUATION_MIN, BLE_ATTENUATION_MAX, 2),
        "ble_max_radius_m": _ble_float(global_cfg.get("ble_max_radius_m"), DEFAULT_BLE_MAX_RADIUS_M, BLE_MAX_RADIUS_MIN_M, BLE_MAX_RADIUS_MAX_M, 1),
        "ble_max_velocity_mps": _ble_float(global_cfg.get("ble_max_velocity_mps"), DEFAULT_BLE_MAX_VELOCITY_MPS, BLE_MAX_VELOCITY_MIN_MPS, BLE_MAX_VELOCITY_MAX_MPS, 1),
        "ble_away_timeout_s": _ble_int(global_cfg.get("ble_away_timeout_s"), DEFAULT_BLE_AWAY_TIMEOUT_S, BLE_AWAY_TIMEOUT_MIN_S, BLE_AWAY_TIMEOUT_MAX_S),
        "ignored_discovered_devices": _ignored_device_ids(global_cfg.get("ignored_discovered_devices")),
        "area_pinned_entities": _clean_area_pinned_entities(global_cfg.get("area_pinned_entities")),
    }


def clean_announcement(body: Mapping[str, object], device_slugs: set[str]) -> AnnouncementDispatchDict:
    """Validate a Studio announcement and return `{"service", "data", "include_camera"}`."""
    mode = _text(body.get("mode")).lower()
    target = _text(body.get("target_device"))
    message = _text(body.get("message"))
    if not message:
        raise SettingsScopeError("Enter a message")
    if len(message) > MAX_ANNOUNCE_MESSAGE_LEN:
        raise SettingsScopeError(f"Announcement message must be at most {MAX_ANNOUNCE_MESSAGE_LEN} characters")
    if mode == "notify":
        if target not in device_slugs and target not in NOTIFY_SPECIAL_TARGETS:
            raise SettingsScopeError(f"Not a Latter Device or notify target: {target or '(empty)'}")
        title = _text(body.get("title"))
        if not title:
            raise SettingsScopeError("Enter a title")
        if len(title) > MAX_ANNOUNCE_TITLE_LEN:
            raise SettingsScopeError(f"Announcement title must be at most {MAX_ANNOUNCE_TITLE_LEN} characters")
        priority = _text(body.get("priority")).lower() or "normal"
        if priority not in ANNOUNCE_PRIORITIES:
            raise SettingsScopeError(f"Unknown priority: {priority}")
        return {
            "service": "notify",
            "data": {"target_device": target, "title": title, "message": message, "priority": priority, "chime": True},
            "include_camera": bool(body.get("include_camera")),
        }
    if mode == "broadcast":
        if target not in BROADCAST_TARGETS:
            raise SettingsScopeError(
                f"Broadcast goes to every speaker or to occupied Areas, not {target or '(empty)'}"
            )
        data: dict[str, str | bool] = {"message": message}
        if target == "occupied_areas":
            data["target_device"] = "occupied_areas"
        return {"service": "intercom_broadcast", "data": data, "include_camera": False}
    raise SettingsScopeError(f"Unknown announcement mode: {mode or '(empty)'}")
