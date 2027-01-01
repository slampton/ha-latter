"""Declarative table-driven Studio settings, Area, and backup cleaner engine (pure stdlib)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import math
import re
from typing import Any, Final, Literal, TypedDict, cast
import uuid

from ..const import (
    DEFAULT_AREA_BRIGHT_LUX,
    DEFAULT_AREA_DARK_LUX,
    DEFAULT_BLE_ATTENUATION as DEFAULT_BLE_ATTENUATION,
    DEFAULT_BLE_AWAY_TIMEOUT_S as DEFAULT_BLE_AWAY_TIMEOUT_S,
    DEFAULT_BLE_MAX_RADIUS_M as DEFAULT_BLE_MAX_RADIUS_M,
    DEFAULT_BLE_MAX_VELOCITY_MPS as DEFAULT_BLE_MAX_VELOCITY_MPS,
    DEFAULT_BROADCAST_PHRASES,
    DEFAULT_DOORBELL_REPLY_PHRASES,
    normalize_noise_reduction,
)
from ..presence.ble_math import (
    BLE_ATTEN_MAX as BLE_ATTENUATION_MAX,
    BLE_ATTEN_MIN as BLE_ATTENUATION_MIN,
    BLE_AWAY_MAX_S as BLE_AWAY_TIMEOUT_MAX_S,
    BLE_AWAY_MIN_S as BLE_AWAY_TIMEOUT_MIN_S,
    BLE_RADIUS_MAX_M as BLE_MAX_RADIUS_MAX_M,
    BLE_RADIUS_MIN_M as BLE_MAX_RADIUS_MIN_M,
    BLE_REF_MAX_DBM as BLE_REF_POWER_MAX_DBM,
    BLE_REF_MIN_DBM as BLE_REF_POWER_MIN_DBM,
    BLE_VEL_MAX_MPS as BLE_MAX_VELOCITY_MAX_MPS,
    BLE_VEL_MIN_MPS as BLE_MAX_VELOCITY_MIN_MPS,
    normalize_ble_area_signatures,
    normalize_ble_scanner_offsets,
)
from ..protocol_specs import (
    DEVICE_PREF_SPEC_MAP,
    HEX_RGB_RE,
    PROTOCOL_LIMITS,
    STUDIO_LIMITS,
    DevicePrefSpec,
    ShortcutItemDict,
    normalize_activity_sources,
    normalize_alarms_summary,
    normalize_area_categories,
    normalize_dock_items,
    normalize_games_items,
    normalize_home_categories,
    normalize_pinned_items,
    normalize_pinned_page_titles,
    normalize_screensaver_brightness,
    normalize_tools_items,
    normalize_world_clocks_spec,
    resolve_device_pref_value,
    sanitize_clock_label,
)
from ..setting_specs import (
    BACKUP_EXTRA_SYSTEM_KEYS as BACKUP_EXTRA_SYSTEM_KEYS,
    DEVICE_BOOL_KEYS as DEVICE_BOOL_KEYS,
    DEVICE_SETTING_KEYS as DEVICE_SETTING_KEYS,
    DEVICE_TEXT_KEYS as DEVICE_TEXT_KEYS,
    SETTING_SPEC_MAP,
    SETTING_SPECS,
    SYSTEM_ENTITY_KEYS as SYSTEM_ENTITY_KEYS,
    SYSTEM_SETTING_KEYS as SYSTEM_SETTING_KEYS,
    SettingSpec,
)

CleanScope = Literal["system", "system_backup", "device"]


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


class CustomColorDict(TypedDict):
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


class AreaClimateConfigDict(TypedDict, total=False):
    temperature_entity: str
    humidity_entity: str


class SystemSettingsViewDict(TypedDict):
    weather_entity: str
    alarm_entities: list[str]
    tts_entity: str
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
    custom_colors: list[CustomColorDict]
    doorbell_noise_reduction: str
    ble_attenuation: float
    ble_max_radius_m: float
    ble_max_velocity_mps: float
    ble_away_timeout_s: int
    area_pinned_entities: dict[str, list[str]]


class AnnouncementDispatchDict(TypedDict):
    service: str
    data: dict[str, str | bool]
    include_camera: bool


type SettingValue = (
    bool
    | int
    | float
    | str
    | list[str]
    | list[ShortcutItemDict]
    | list[VolumeOverrideDict]
    | list[RemoteGroupDict]
    | list[CustomColorDict]
    | list[dict[str, Any]]
    | dict[str, CameraConfigEntryDict]
    | dict[str, list[str]]
    | dict[str, str]
    | dict[str, float]
    | dict[str, dict[str, Any]]
    | dict[str, AreaFusionConfigDict]
    | dict[str, AreaIlluminanceConfigDict]
    | dict[str, AreaClimateConfigDict]
    | None
)

PHOTO_POOL_MODES: Final[tuple[str, ...]] = ("off", "single", "collection", "custom")
MAX_PHOTO_POOL_IDS: Final[int] = int(STUDIO_LIMITS["photo_pool_ids_max"])
MAX_CAMERAS: Final[int] = int(STUDIO_LIMITS["system_cameras_max"])
MAX_DEVICE_VISIBLE_CAMERAS: Final[int] = PROTOCOL_LIMITS["cameras_max_records"]
MAX_REMOTES: Final[int] = int(STUDIO_LIMITS["system_remotes_max"])
MAX_REMOTE_GROUPS: Final[int] = int(STUDIO_LIMITS["remote_groups_max"])
MAX_REMOTE_GROUP_REMOTES: Final[int] = int(STUDIO_LIMITS["remote_group_remotes_max"])
MAX_VOLUME_OVERRIDES: Final[int] = int(STUDIO_LIMITS["volume_overrides_max"])
MAX_ALARM_PANELS: Final[int] = PROTOCOL_LIMITS["alarms_panels_max"]
MAX_THERMOSTATS: Final[int] = PROTOCOL_LIMITS["thermostats_max_records"]
MAX_LOCKS: Final[int] = PROTOCOL_LIMITS["locks_max_records"]
MAX_GARAGES: Final[int] = PROTOCOL_LIMITS["garages_max_records"]
MAX_VACUUMS: Final[int] = PROTOCOL_LIMITS["vacuums_max_records"]
MAX_BROADCAST_SPEAKERS: Final[int] = int(STUDIO_LIMITS["broadcast_speakers_max"])
MAX_BROADCAST_PHRASES: Final[int] = PROTOCOL_LIMITS["broadcast_phrases_max_records"]
MAX_AREA_PINNED_ENTITIES: Final[int] = int(STUDIO_LIMITS["area_pinned_entities_max"])
_AREA_PINNED_DOMAINS: Final[tuple[str, ...]] = (
    "scene",
    "light",
    "cover",
    "fan",
    "switch",
    "input_boolean",
    "climate",
    "media_player",
)
MAX_BROADCAST_PHRASE_LEN: Final[int] = PROTOCOL_LIMITS["broadcast_phrase_max_bytes"]
MAX_DOORBELL_REPLY_PHRASES: Final[int] = PROTOCOL_LIMITS["doorbell_reply_phrases_max_records"]
MAX_DOORBELL_REPLY_PHRASE_LEN: Final[int] = PROTOCOL_LIMITS["doorbell_reply_phrase_max_bytes"]
MAX_CALENDARS: Final[int] = PROTOCOL_LIMITS["calendar_sources_max_records"]
MAX_CUSTOM_COLORS: Final[int] = int(STUDIO_LIMITS["custom_colors_max"])
MAX_REMOTE_GROUP_NAME_LEN: Final[int] = int(STUDIO_LIMITS["remote_group_name_max_len"])
MAX_CUSTOM_COLOR_NAME_LEN: Final[int] = int(STUDIO_LIMITS["custom_color_name_max_len"])
MAX_ANNOUNCE_TITLE_LEN: Final[int] = int(STUDIO_LIMITS["announce_title_max_len"])
MAX_ANNOUNCE_MESSAGE_LEN: Final[int] = int(STUDIO_LIMITS["announce_message_max_len"])
MAX_IGNORED_DISCOVERED: Final[int] = int(STUDIO_LIMITS["ignored_discovered_max"])
BLE_CATEGORIES: Final[tuple[str, ...]] = ("auto", "phone", "ble_tag")
FUSION_MODES: Final[tuple[str, ...]] = (
    "weighted",
    "any_or",
    "ble_only",
    "ble_and_sensor",
    "sensor_only",
)
FUSION_THRESHOLD_MIN: Final[int] = int(STUDIO_LIMITS["fusion_threshold_min_pct"])
FUSION_THRESHOLD_MAX: Final[int] = int(STUDIO_LIMITS["fusion_threshold_max_pct"])
ILLUMINANCE_DARK_LUX_MIN: Final[float] = float(STUDIO_LIMITS["illuminance_dark_lux_min"])
ILLUMINANCE_DARK_LUX_MAX: Final[float] = float(STUDIO_LIMITS["illuminance_dark_lux_max"])
ILLUMINANCE_BRIGHT_LUX_MIN: Final[float] = float(STUDIO_LIMITS["illuminance_bright_lux_min"])
ILLUMINANCE_BRIGHT_LUX_MAX: Final[float] = float(STUDIO_LIMITS["illuminance_bright_lux_max"])
ANNOUNCE_PRIORITIES: Final[tuple[str, ...]] = ("normal", "warning", "critical")
NOTIFY_SPECIAL_TARGETS: Final[tuple[str, ...]] = ("all", "occupied_areas")
BROADCAST_TARGETS: Final[tuple[str, ...]] = ("all", "occupied_areas")

_ENTITY_ID_RE: Final = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
_REMOTE_GROUP_ID_RE: Final = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
_REMOTE_GROUP_REF: Final = re.compile(r"^group:[A-Za-z0-9_-]{1,48}$")
_MAX_ENTITY_ID_LEN: Final[int] = int(STUDIO_LIMITS["entity_id_max_len"])
_MAX_CAM_LABEL_LEN: Final[int] = PROTOCOL_LIMITS["camera_name_max_bytes"]
_MAX_AREA_ID_LEN: Final[int] = int(STUDIO_LIMITS["area_id_max_len"])
_MAX_DEVICE_TEXT_LEN: Final[int] = int(STUDIO_LIMITS["device_text_max_len"])
_GROUP_ID_MAX_LEN: Final[int] = int(STUDIO_LIMITS["device_group_id_max_len"])
_GROUP_NAME_MAX_LEN: Final[int] = int(STUDIO_LIMITS["device_group_name_max_len"])
_GROUP_DESC_MAX_LEN: Final[int] = int(STUDIO_LIMITS["device_group_desc_max_len"])
_MAX_SCANNER_OFFSETS: Final[int] = int(STUDIO_LIMITS["backup_scanner_offsets_max"])
_MAX_BACKUP_AREAS: Final[int] = int(STUDIO_LIMITS["backup_areas_max"])
_MAX_BACKUP_DEVICE_GROUPS: Final[int] = int(STUDIO_LIMITS["backup_device_groups_max"])
_GROUP_ID_RE: Final = re.compile(r"^[a-z0-9_-]{1,48}$")

_SYSTEM_BACKUP_ALLOWED_KEYS: Final[tuple[str, ...]] = (
    *SYSTEM_SETTING_KEYS,
    *BACKUP_EXTRA_SYSTEM_KEYS,
)
_SCOPE_METADATA: Final[dict[CleanScope, tuple[tuple[str, ...], str]]] = {
    "system": (SYSTEM_SETTING_KEYS, "System"),
    "system_backup": (_SYSTEM_BACKUP_ALLOWED_KEYS, "System backup"),
    "device": (DEVICE_SETTING_KEYS, "Device"),
}
_SYSTEM_VIEW_SPECS: Final[tuple[SettingSpec, ...]] = tuple(
    spec
    for spec in SETTING_SPECS
    if spec.scope == "system" and spec.exportable and not spec.backup_extra
)

__all__ = [
    "ANNOUNCE_PRIORITIES",
    "BACKUP_EXTRA_SYSTEM_KEYS",
    "BLE_ATTENUATION_MAX",
    "BLE_ATTENUATION_MIN",
    "BLE_AWAY_TIMEOUT_MAX_S",
    "BLE_AWAY_TIMEOUT_MIN_S",
    "BLE_CATEGORIES",
    "BLE_MAX_RADIUS_MAX_M",
    "BLE_MAX_RADIUS_MIN_M",
    "BLE_MAX_VELOCITY_MAX_MPS",
    "BLE_MAX_VELOCITY_MIN_MPS",
    "BLE_REF_POWER_MAX_DBM",
    "BLE_REF_POWER_MIN_DBM",
    "BROADCAST_TARGETS",
    "DEVICE_BOOL_KEYS",
    "DEVICE_SETTING_KEYS",
    "DEVICE_TEXT_KEYS",
    "FUSION_MODES",
    "FUSION_THRESHOLD_MAX",
    "FUSION_THRESHOLD_MIN",
    "ILLUMINANCE_BRIGHT_LUX_MAX",
    "ILLUMINANCE_BRIGHT_LUX_MIN",
    "ILLUMINANCE_DARK_LUX_MAX",
    "ILLUMINANCE_DARK_LUX_MIN",
    "MAX_ALARM_PANELS",
    "MAX_ANNOUNCE_MESSAGE_LEN",
    "MAX_ANNOUNCE_TITLE_LEN",
    "MAX_AREA_PINNED_ENTITIES",
    "MAX_BROADCAST_PHRASES",
    "MAX_BROADCAST_PHRASE_LEN",
    "MAX_BROADCAST_SPEAKERS",
    "MAX_CALENDARS",
    "MAX_CAMERAS",
    "MAX_CUSTOM_COLORS",
    "MAX_CUSTOM_COLOR_NAME_LEN",
    "MAX_DEVICE_VISIBLE_CAMERAS",
    "MAX_DOORBELL_REPLY_PHRASES",
    "MAX_DOORBELL_REPLY_PHRASE_LEN",
    "MAX_GARAGES",
    "MAX_IGNORED_DISCOVERED",
    "MAX_LOCKS",
    "MAX_PHOTO_POOL_IDS",
    "MAX_REMOTES",
    "MAX_REMOTE_GROUPS",
    "MAX_REMOTE_GROUP_NAME_LEN",
    "MAX_REMOTE_GROUP_REMOTES",
    "MAX_THERMOSTATS",
    "MAX_VACUUMS",
    "MAX_VOLUME_OVERRIDES",
    "NOTIFY_SPECIAL_TARGETS",
    "PHOTO_POOL_MODES",
    "SYSTEM_ENTITY_KEYS",
    "SYSTEM_SETTING_KEYS",
    "AnnouncementDispatchDict",
    "AreaClimateConfigDict",
    "AreaFusionConfigDict",
    "AreaIlluminanceConfigDict",
    "CameraConfigEntryDict",
    "CleanScope",
    "CustomColorDict",
    "RemoteGroupDict",
    "SettingValue",
    "SettingsScopeError",
    "SystemSettingsViewDict",
    "VolumeOverrideDict",
    "clean_announcement",
    "clean_area_climate",
    "clean_area_fusion",
    "clean_area_illuminance",
    "clean_device_settings",
    "clean_entity_id",
    "clean_settings",
    "clean_system_backup_settings",
    "clean_system_settings",
    "sanitize_sensor_bounds",
    "system_settings_view",
]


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


def clean_entity_id(
    raw: object,
    allowed_domains: tuple[str, ...],
    *,
    strict: bool,
    label: str,
    allow_empty: bool = False,
) -> str:
    """Validate and normalize a single Home Assistant entity_id against grammar, length, and domain."""
    ent = _text(raw)
    if not ent:
        if allow_empty or not strict:
            return ""
        raise SettingsScopeError(f"Empty entity_id for {label}")
    if len(ent) > _MAX_ENTITY_ID_LEN or not _ENTITY_ID_RE.fullmatch(ent):
        if strict:
            raise SettingsScopeError(f"Invalid entity_id for {label}: {ent[:64]}")
        return ""
    domain = ent.partition(".")[0]
    if allowed_domains and domain not in allowed_domains:
        if strict:
            expected = " or ".join(f"{d}.*" for d in allowed_domains)
            raise SettingsScopeError(f"Expected a {expected} entity for {label}, got {ent}")
        return ""
    return ent


def _clean_entity_id_list(
    val: object,
    allowed_domains: tuple[str, ...],
    limit: int,
    *,
    strict: bool,
    label: str,
) -> list[str]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError(f"{label} must be a list of entity IDs")
        return []
    out: list[str] = []
    for item in val:
        if not _text(item):
            continue
        ent = clean_entity_id(item, allowed_domains, strict=strict, label=label)
        if ent and ent not in out:
            out.append(ent)
    if len(out) > limit:
        if strict:
            raise SettingsScopeError(f"{label} supports at most {limit} entries")
        return out[:limit]
    return out


def _ble_float(
    val: object, default: float, lo: float, hi: float, ndigits: int, *, strict: bool = False
) -> float:
    if val is None or (isinstance(val, str) and not val.strip()):
        return default
    if isinstance(val, bool) or not isinstance(val, (int, float, str)):
        if strict:
            msg = (
                "Expected a number, not a boolean"
                if isinstance(val, bool)
                else f"Not a number: {val!r}"
            )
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
            msg = (
                "Expected a whole number, not a boolean"
                if isinstance(val, bool)
                else f"Not a whole number: {val!r}"
            )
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


def _clean_nullable_float(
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


def _clean_nullable_int(raw: object, key: str, lo: int, hi: int) -> int | None:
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


def _clean_phrase_list(
    val: object,
    *,
    key: str,
    max_len: int,
    max_items: int,
    strict: bool = False,
) -> list[str]:
    if val is None:
        return []
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError(f"{key} must be a list of strings")
        return []
    out: list[str] = []
    for item in val:
        phrase = _text(item)[:max_len]
        if phrase and phrase not in out:
            out.append(phrase)
    if len(out) > max_items:
        if strict:
            raise SettingsScopeError(f"{key} supports at most {max_items} phrases")
        return out[:max_items]
    return out


def _broadcast_phrases(val: object, *, strict: bool = False) -> list[str]:
    return _clean_phrase_list(
        val,
        key="broadcast_phrases",
        max_len=MAX_BROADCAST_PHRASE_LEN,
        max_items=MAX_BROADCAST_PHRASES,
        strict=strict,
    )


def _doorbell_reply_phrases(val: object, *, strict: bool = False) -> list[str]:
    return _clean_phrase_list(
        val,
        key="doorbell_reply_phrases",
        max_len=MAX_DOORBELL_REPLY_PHRASE_LEN,
        max_items=MAX_DOORBELL_REPLY_PHRASES,
        strict=strict,
    )


def _clean_single_camera_config(
    cam_id: str, raw_entry: Mapping[str, object], *, strict: bool
) -> CameraConfigEntryDict:
    clean_label = (
        _text(raw_entry.get("label"))
        .replace("|", " ")
        .replace("\x1e", " ")
        .replace("\x1f", " ")
        .replace("\r", " ")
        .replace("\n", " ")
        .strip()[:_MAX_CAM_LABEL_LEN]
    )
    unlock_ent = clean_entity_id(
        raw_entry.get("unlock_entity"),
        ("lock", "cover"),
        strict=strict,
        label=f"camera_configs[{cam_id}].unlock_entity",
        allow_empty=True,
    )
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
            raise SettingsScopeError(
                f"camera_configs[{cam_id}].{flag_key} must be a boolean or null"
            )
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
    if strict and len(val) > MAX_CAMERAS:
        raise SettingsScopeError(f"camera_configs supports at most {MAX_CAMERAS} cameras")
    out: dict[str, CameraConfigEntryDict] = {}
    items = val.items() if strict else list(val.items())[:MAX_CAMERAS]
    for raw_key, raw_entry in items:
        cam_id = clean_entity_id(raw_key, ("camera",), strict=strict, label="camera_configs")
        if not cam_id:
            continue
        if not isinstance(raw_entry, Mapping):
            if strict:
                raise SettingsScopeError(f"camera_configs[{cam_id}] must be an object")
            continue
        if entry := _clean_single_camera_config(cam_id, raw_entry, strict=strict):
            out[cam_id] = entry
    return out


def _remotes_list(val: object, *, strict: bool = False) -> list[str]:
    return _clean_entity_id_list(
        val,
        ("media_player", "remote"),
        MAX_REMOTES,
        strict=strict,
        label="remotes_list",
    )


def _volume_overrides(val: object, *, strict: bool = False) -> list[VolumeOverrideDict]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("volume_overrides must be a list")
        return []
    out: list[VolumeOverrideDict] = []
    for item in val:
        if isinstance(item, Mapping):
            spk = clean_entity_id(
                item.get("speaker"),
                ("media_player",),
                strict=strict,
                label="volume_overrides.speaker",
                allow_empty=True,
            )
            tgt = clean_entity_id(
                item.get("target"),
                ("media_player", "remote", "number", "input_number"),
                strict=strict,
                label="volume_overrides.target",
                allow_empty=True,
            )
            if spk and tgt:
                out.append({"speaker": spk, "target": tgt})
    if len(out) > MAX_VOLUME_OVERRIDES:
        if strict:
            raise SettingsScopeError(
                f"volume_overrides supports at most {MAX_VOLUME_OVERRIDES} overrides"
            )
        return out[:MAX_VOLUME_OVERRIDES]
    return out


def _clean_single_remote_group(
    item: object, seen_ids: set[str], *, strict: bool
) -> RemoteGroupDict | None:
    if not isinstance(item, Mapping):
        if strict:
            raise SettingsScopeError("Each remote group must be an object")
        return None
    gid = _text(item.get("id"))
    if not gid:
        return None
    if not _REMOTE_GROUP_ID_RE.fullmatch(gid):
        if strict:
            raise SettingsScopeError(
                f"Invalid remote group id '{gid}' (use 1-48 letters, digits, '_' or '-')"
            )
        return None
    if gid in seen_ids:
        if strict:
            raise SettingsScopeError(f"Duplicate remote group id '{gid}'")
        return None
    seen_ids.add(gid)
    return {
        "id": gid,
        "name": _text(item.get("name"))[:MAX_REMOTE_GROUP_NAME_LEN] or gid,
        "area_id": _text(item.get("area_id"))[:_MAX_AREA_ID_LEN],
        "remotes": _clean_entity_id_list(
            item.get("remotes") if "remotes" in item else [],
            ("media_player", "remote"),
            MAX_REMOTE_GROUP_REMOTES,
            strict=strict,
            label=f"remote_groups[{gid}].remotes",
        ),
    }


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
        if entry := _clean_single_remote_group(item, seen_ids, strict=strict):
            out.append(entry)
            if len(out) >= MAX_REMOTE_GROUPS:
                break
    return out


def _custom_colors(val: object, *, strict: bool = False) -> list[CustomColorDict]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("custom_colors must be a list")
        return []
    out: list[CustomColorDict] = []
    for item in val:
        if not isinstance(item, Mapping):
            if strict:
                raise SettingsScopeError("custom_colors entries must be objects")
            continue
        hex_val = _text(item.get("hex")).upper()
        if not HEX_RGB_RE.fullmatch(hex_val):
            if strict:
                raise SettingsScopeError(f"Invalid custom_colors hex value: {hex_val!r}")
            continue
        if all(p["hex"] != hex_val for p in out):
            out.append(
                {
                    "name": _text(item.get("name"))[:MAX_CUSTOM_COLOR_NAME_LEN] or hex_val,
                    "hex": hex_val,
                }
            )
    if len(out) > MAX_CUSTOM_COLORS:
        if strict:
            raise SettingsScopeError(
                f"custom_colors supports at most {MAX_CUSTOM_COLORS} swatches"
            )
        return out[:MAX_CUSTOM_COLORS]
    return out


def _ignored_device_ids(val: object, *, strict: bool = False) -> list[str]:
    if not isinstance(val, (list, tuple)):
        if strict:
            raise SettingsScopeError("ignored_discovered_devices must be a list")
        return []
    out: list[str] = []
    for item in val:
        if not isinstance(item, str):
            if strict:
                raise SettingsScopeError("ignored_discovered_devices entries must be strings")
            continue
        dev_id = item.strip()[:_MAX_ENTITY_ID_LEN]
        if not dev_id:
            if strict:
                raise SettingsScopeError("ignored_discovered_devices entries cannot be empty")
            continue
        if dev_id not in out:
            out.append(dev_id)
    if len(out) > MAX_IGNORED_DISCOVERED:
        if strict:
            raise SettingsScopeError(
                f"ignored_discovered_devices supports at most {MAX_IGNORED_DISCOVERED} entries"
            )
        return out[:MAX_IGNORED_DISCOVERED]
    return out


def _clean_photo_id_list(raw: object, limit: int, key: str, *, strict: bool = True) -> list[str]:
    if not isinstance(raw, (list, tuple)):
        if strict:
            raise SettingsScopeError(f"{key} must be a list of photo IDs")
        return []
    out: list[str] = []
    for item in raw:
        pid = _text(item)[:_MAX_ENTITY_ID_LEN]
        if pid and pid not in out:
            out.append(pid)
    if len(out) > limit:
        if strict:
            raise SettingsScopeError(f"{key} supports at most {limit} photos")
        return out[:limit]
    return out


def _clean_uuid_value(raw: object, key: str) -> str:
    raw_str = _text(raw)
    if not raw_str:
        return ""
    try:
        return str(uuid.UUID(raw_str)).upper()
    except ValueError as err:
        raise SettingsScopeError(f"Invalid {key}: {err}") from None


def _clean_enum_value(spec: SettingSpec, raw: object) -> str:
    trimmed = _text(raw)[: spec.max_len] if spec.max_len else _text(raw)
    val = (trimmed or str(spec.default or "")).lower()
    if val not in spec.options:
        if spec.key == "security_pin_policy":
            raise SettingsScopeError(f"Unknown security PIN policy: {val or '(empty)'}")
        if spec.key == "ble_category":
            raise SettingsScopeError(f"Unknown BLE category: {val}")
        raise SettingsScopeError(f"Unknown {spec.key}: {val or '(empty)'}")
    return val


def _clean_remote_group_ref(raw: object) -> str:
    rem_grp = _text(raw)[:_MAX_DEVICE_TEXT_LEN] or "area_auto"
    if rem_grp not in ("area_auto", "all") and not _REMOTE_GROUP_REF.match(rem_grp):
        raise SettingsScopeError(f"Unknown remote group mode: {rem_grp}")
    return rem_grp


def _clean_token_csv_field(key: str, raw: object) -> str:
    arg: object = raw if isinstance(raw, (list, tuple)) else _text(raw)[:_MAX_DEVICE_TEXT_LEN]
    try:
        if key == "area_categories":
            return normalize_area_categories(str(arg) if not isinstance(arg, str) else arg)
        if key == "home_categories":
            return normalize_home_categories(str(arg) if not isinstance(arg, str) else arg)
        return normalize_activity_sources(raw)
    except ValueError as err:
        raise SettingsScopeError(str(err)) from None


def _clean_shortcut_field(kind: str, raw: object) -> SettingValue:
    try:
        if kind == "dock_items":
            return normalize_dock_items(raw, strict=True)
        if kind == "pinned_items":
            return normalize_pinned_items(raw, strict=True)
        return normalize_pinned_page_titles(raw, strict=True)
    except ValueError as err:
        raise SettingsScopeError(str(err)) from None


def _clean_text_pref_spec(key: str, raw_v: object) -> str:
    try:
        if key == "world_clocks":
            return normalize_world_clocks_spec(raw_v, strict=True)
        if key == "local_clock_label":
            return sanitize_clock_label(raw_v)
        if key == "alarms_summary":
            return normalize_alarms_summary(raw_v, strict=True)
        if key == "tools_items":
            return normalize_tools_items(raw_v)
        if key == "games_items":
            return normalize_games_items(raw_v)
        if key == "theme_color_hex":
            color = _text(raw_v).upper()
            if not HEX_RGB_RE.fullmatch(color):
                raise SettingsScopeError(f"Not a #RRGGBB color: {color or '(empty)'}")
            return color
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
    if spec.key == "screensaver_brightness":
        return normalize_screensaver_brightness(num_v)
    if spec.min_val is not None:
        num_v = max(spec.min_val, num_v)
    if spec.max_val is not None:
        num_v = min(spec.max_val, num_v)
    return num_v


# ---------------------------------------------------------------------------
# Area Fusion, Illuminance, Climate, and Backup Cleaners
# ---------------------------------------------------------------------------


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


def sanitize_sensor_bounds(raw: object) -> dict[str, dict[str, float]]:
    """Sanitize a per-entity `{dark_lux, bright_lux}` ambient light calibration map."""
    if not isinstance(raw, Mapping):
        return {}
    bounds: dict[str, dict[str, float]] = {}
    for raw_eid, raw_pair in raw.items():
        eid = clean_entity_id(raw_eid, ("sensor",), strict=False, label="sensor_bounds")
        if not eid or not isinstance(raw_pair, Mapping):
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
    if (
        cur_d := _seed_existing_lux(
            current.get("dark_lux"), ILLUMINANCE_DARK_LUX_MIN, ILLUMINANCE_DARK_LUX_MAX
        )
    ) is not None:
        out["dark_lux"] = cur_d
    if (
        cur_b := _seed_existing_lux(
            current.get("bright_lux"), ILLUMINANCE_BRIGHT_LUX_MIN, ILLUMINANCE_BRIGHT_LUX_MAX
        )
    ) is not None:
        out["bright_lux"] = cur_b
    if isinstance(current.get("calibrated_entity_id"), str):
        cal_eid = clean_entity_id(
            current["calibrated_entity_id"],
            ("sensor",),
            strict=False,
            label="calibrated_entity_id",
        )
        if cal_eid:
            out["calibrated_entity_id"] = cal_eid
    sensor_bounds = sanitize_sensor_bounds(current.get("sensor_bounds"))
    if sensor_bounds:
        out["sensor_bounds"] = sensor_bounds
    return out, prev_ent, sensor_bounds


def _apply_illuminance_entity_change(
    out: AreaIlluminanceConfigDict,
    raw_ent: object,
    prev_ent: str,
    allowed_sensors: set[str],
    sensor_bounds: dict[str, dict[str, float]],
    *,
    has_manual_bounds: bool,
) -> None:
    ent = _text(raw_ent)
    if ent in ("", "auto"):
        out["entity_id"] = "auto"
    elif ent in ("average", "disabled") or ent in allowed_sensors:
        out["entity_id"] = ent
    else:
        raise SettingsScopeError(f"Not an illuminance sensor: {ent}")
    new_ent = out["entity_id"]
    if (
        not has_manual_bounds
        and bool(clean_entity_id(new_ent, ("sensor",), strict=False, label="entity_id"))
        and new_ent != prev_ent
    ):
        if new_ent in sensor_bounds:
            out["dark_lux"] = sensor_bounds[new_ent]["dark_lux"]
            out["bright_lux"] = sensor_bounds[new_ent]["bright_lux"]
            out["calibrated_entity_id"] = new_ent
        else:
            out["dark_lux"] = DEFAULT_AREA_DARK_LUX
            out["bright_lux"] = DEFAULT_AREA_BRIGHT_LUX
            out["calibrated_entity_id"] = ""


def _record_illuminance_manual_bounds(
    out: AreaIlluminanceConfigDict,
    sensor_bounds: dict[str, dict[str, float]],
    dark_eff: float,
    bright_eff: float,
) -> None:
    eff_ent = str(out.get("entity_id") or "")
    eff_sensor = clean_entity_id(eff_ent, ("sensor",), strict=False, label="entity_id")
    target_bound_eid = (
        eff_sensor
        if eff_sensor
        else (
            clean_entity_id(
                out.get("calibrated_entity_id"),
                ("sensor",),
                strict=False,
                label="calibrated_entity_id",
            )
            if eff_ent in ("", "auto")
            else ""
        )
    )
    if target_bound_eid:
        sensor_bounds[target_bound_eid] = {
            "dark_lux": round(dark_eff, 2),
            "bright_lux": round(bright_eff, 1),
        }
        out["sensor_bounds"] = sensor_bounds
        out["calibrated_entity_id"] = target_bound_eid


def clean_area_illuminance(
    current: Mapping[str, object], update: Mapping[str, object], allowed_sensors: set[str]
) -> AreaIlluminanceConfigDict:
    """Return one Area's ambient light calibration after a Studio change (`area_illuminance_config[<area_id>]`)."""
    out, prev_ent, sensor_bounds = _seed_area_illuminance_current(current)
    has_manual_bounds = "dark_lux" in update or "bright_lux" in update

    if "entity_id" in update:
        _apply_illuminance_entity_change(
            out,
            update["entity_id"],
            prev_ent,
            allowed_sensors,
            sensor_bounds,
            has_manual_bounds=has_manual_bounds,
        )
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

    dark_eff = float(out.get("dark_lux", DEFAULT_AREA_DARK_LUX))
    bright_eff = float(out.get("bright_lux", DEFAULT_AREA_BRIGHT_LUX))
    if has_manual_bounds and bright_eff <= dark_eff:
        raise SettingsScopeError("Bright lux must be greater than dark lux")
    if bright_eff < dark_eff + 1.0:
        bright_eff = round(min(ILLUMINANCE_BRIGHT_LUX_MAX, dark_eff + 1.0), 1)
        out["bright_lux"] = bright_eff
    if has_manual_bounds:
        _record_illuminance_manual_bounds(out, sensor_bounds, dark_eff, bright_eff)
    return out


def clean_area_climate(
    current: Mapping[str, object],
    update: Mapping[str, object],
    allowed_temperature_sensors: set[str],
    allowed_humidity_sensors: set[str],
) -> AreaClimateConfigDict:
    """Return one Area's temperature/humidity sensor override after a Studio change."""
    out: AreaClimateConfigDict = {
        "temperature_entity": _text(current.get("temperature_entity")) or "auto",
        "humidity_entity": _text(current.get("humidity_entity")) or "auto",
    }
    for key, allowed, label in (
        ("temperature_entity", allowed_temperature_sensors, "temperature sensor"),
        ("humidity_entity", allowed_humidity_sensors, "humidity sensor"),
    ):
        if key not in update:
            continue
        ent = _text(update[key])[:_MAX_ENTITY_ID_LEN]
        if ent in ("", "auto"):
            out[key] = "auto"  # type: ignore[literal-required]
        elif ent == "disabled" or ent in allowed:
            out[key] = ent  # type: ignore[literal-required]
        else:
            raise SettingsScopeError(f"Not a {label}: {ent}")
    return out


def _clean_area_pinned_entities(
    raw: object, *, strict: bool = False
) -> dict[str, list[str]]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("area_pinned_entities must be a mapping")
        return {}
    if strict and len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_pinned_entities supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, list[str]] = {}
    items = raw.items() if strict else list(raw.items())[:_MAX_BACKUP_AREAS]
    for raw_area, raw_ents in items:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id:
            continue
        cleaned = _clean_entity_id_list(
            raw_ents,
            _AREA_PINNED_DOMAINS,
            MAX_AREA_PINNED_ENTITIES,
            strict=strict,
            label=f"area_pinned_entities[{area_id}]",
        )
        if cleaned:
            out[area_id] = cleaned
    return out


def _clean_ble_scanner_offsets(raw: object, *, strict: bool = True) -> dict[str, float]:
    try:
        return normalize_ble_scanner_offsets(
            raw,
            max_entries=_MAX_SCANNER_OFFSETS,
            max_key_len=_MAX_ENTITY_ID_LEN,
            strict=strict,
        )
    except ValueError as err:
        raise SettingsScopeError(str(err)) from None


def _clean_ble_area_signatures(
    raw: object, *, strict: bool = True
) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("ble_area_signatures must be a mapping")
        return {}
    return normalize_ble_area_signatures(
        raw,
        max_areas=_MAX_BACKUP_AREAS,
        max_area_id_len=_MAX_AREA_ID_LEN,
    )


def _clean_backup_area_fusion_config(
    raw: object, *, strict: bool = True
) -> dict[str, AreaFusionConfigDict]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("area_fusion_config must be a mapping")
        return {}
    if len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_fusion_config supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, AreaFusionConfigDict] = {}
    for raw_area, raw_cfg in raw.items():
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
            {k: raw_cfg[k] for k in ("mode", "threshold_pct", "sensors") if k in raw_cfg},
            set(sensor_list),
        )
    return out


def _clean_backup_area_illuminance_config(
    raw: object, *, strict: bool = True
) -> dict[str, AreaIlluminanceConfigDict]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("area_illuminance_config must be a mapping")
        return {}
    if len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_illuminance_config supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, AreaIlluminanceConfigDict] = {}
    for raw_area, raw_cfg in raw.items():
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        ent = _text(raw_cfg.get("entity_id"))[:_MAX_ENTITY_ID_LEN]
        allowed = {ent} if ent and ent not in ("auto", "average", "disabled") else set()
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


def _clean_backup_area_climate_config(
    raw: object, *, strict: bool = True
) -> dict[str, AreaClimateConfigDict]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("area_climate_config must be a mapping")
        return {}
    if len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(
            f"area_climate_config supports at most {_MAX_BACKUP_AREAS} Areas"
        )
    out: dict[str, AreaClimateConfigDict] = {}
    for raw_area, raw_cfg in raw.items():
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if not area_id or not isinstance(raw_cfg, Mapping):
            continue
        t_ent = _text(raw_cfg.get("temperature_entity"))[:_MAX_ENTITY_ID_LEN]
        h_ent = _text(raw_cfg.get("humidity_entity"))[:_MAX_ENTITY_ID_LEN]
        allowed_t = (
            {t_ent}
            if t_ent
            and t_ent not in ("auto", "disabled")
            and clean_entity_id(t_ent, ("sensor",), strict=False, label="temperature_entity")
            else set()
        )
        allowed_h = (
            {h_ent}
            if h_ent
            and h_ent not in ("auto", "disabled")
            and clean_entity_id(h_ent, ("sensor",), strict=False, label="humidity_entity")
            else set()
        )
        out[area_id] = clean_area_climate(
            {},
            {
                k: raw_cfg[k]
                for k in ("temperature_entity", "humidity_entity")
                if k in raw_cfg
            },
            allowed_t,
            allowed_h,
        )
    return out


def _clean_backup_device_groups(
    raw: object, *, strict: bool = True
) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        if strict:
            raise SettingsScopeError("device_groups must be a list")
        return []
    if len(raw) > _MAX_BACKUP_DEVICE_GROUPS:
        raise SettingsScopeError(
            f"device_groups supports at most {_MAX_BACKUP_DEVICE_GROUPS} groups"
        )
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, Mapping):
            raise SettingsScopeError("Each device_groups entry must be an object")
        gid = _text(item.get("id")).lower()[:_GROUP_ID_MAX_LEN]
        gname = _text(item.get("name"))[:_GROUP_NAME_MAX_LEN]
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
                "description": _text(item.get("description"))[:_GROUP_DESC_MAX_LEN],
                "builtin": bool(item.get("builtin", False)),
                "include_display": bool(item.get("include_display", False)),
                "include_interface": bool(item.get("include_interface", False)),
                "device_config": cleaned_cfg,
            }
        )
    return out


# ---------------------------------------------------------------------------
# Declarative Table-Driven Cleaner Engine
# ---------------------------------------------------------------------------

type _ComplexCleanerFn = Callable[..., SettingValue]

_COMPLEX_CLEANERS: Final[dict[str, _ComplexCleanerFn]] = {
    "broadcast_phrases": _broadcast_phrases,
    "doorbell_reply_phrases": _doorbell_reply_phrases,
    "camera_configs": _camera_configs,
    "remotes_list": _remotes_list,
    "remote_groups": _remote_groups,
    "volume_overrides": _volume_overrides,
    "custom_colors": _custom_colors,
    "area_pinned_entities": _clean_area_pinned_entities,
    "ble_scanner_offsets": _clean_ble_scanner_offsets,
    "ble_area_signatures": _clean_ble_area_signatures,
    "device_groups": _clean_backup_device_groups,
    "area_fusion_config": _clean_backup_area_fusion_config,
    "area_illuminance_config": _clean_backup_area_illuminance_config,
    "area_climate_config": _clean_backup_area_climate_config,
    "ignored_discovered_devices": _ignored_device_ids,
}


def _clean_numeric_by_spec(spec: SettingSpec, raw: object, *, strict: bool) -> SettingValue:
    kind = spec.cleaner
    if kind == "float_range":
        return _ble_float(
            raw,
            float(spec.default),
            float(spec.min_val or 0.0),
            float(spec.max_val or 0.0),
            int(spec.ndigits or 2),
            strict=strict,
        )
    if kind == "int_range":
        lo = int(spec.min_val or 0)
        hi = int(spec.max_val or 0)
        if spec.scope == "device":
            return max(lo, min(hi, _require_int(raw, spec.key)))
        return _ble_int(raw, int(spec.default), lo, hi, strict=strict)
    if kind == "nullable_float":
        return _clean_nullable_float(
            raw,
            spec.key,
            float(spec.min_val or 0.0),
            float(spec.max_val or 0.0),
            int(spec.ndigits or 2),
        )
    if kind == "nullable_int":
        return _clean_nullable_int(
            raw,
            spec.key,
            int(spec.min_val or 0),
            int(spec.max_val or 0),
        )
    return max(0, _require_int(raw, spec.key))


def _clean_scalar_by_spec(spec: SettingSpec, raw: object, *, strict: bool) -> SettingValue:
    kind = spec.cleaner
    if kind == "entity_id":
        return clean_entity_id(
            raw, spec.entity_domains, strict=strict, label=spec.key, allow_empty=True
        )
    if kind == "entity_list":
        return _clean_entity_id_list(
            raw, spec.entity_domains, int(spec.max_items or 0), strict=strict, label=spec.key
        )
    if kind == "bool":
        return _coerce_bool(raw)
    if kind == "text":
        return _text(raw)[: spec.max_len] if spec.max_len else _text(raw)
    if kind == "enum":
        return _clean_enum_value(spec, raw)
    if kind == "uuid":
        return _clean_uuid_value(raw, spec.key)
    if kind == "remote_group_ref":
        return _clean_remote_group_ref(raw)
    if kind == "doorbell_noise_reduction":
        return normalize_noise_reduction(str(raw or ""))
    return _clean_photo_id_list(raw, int(spec.max_items or 0), spec.key, strict=strict)


def _clean_field_by_spec(spec: SettingSpec, raw: object, *, strict: bool) -> SettingValue:
    kind = spec.cleaner
    if kind in _COMPLEX_CLEANERS:
        return _COMPLEX_CLEANERS[kind](raw, strict=strict)
    if kind == "pref_spec":
        return _clean_single_pref_spec(DEVICE_PREF_SPEC_MAP[spec.key], raw)
    if kind == "token_csv":
        return _clean_token_csv_field(spec.key, raw)
    if kind in ("dock_items", "pinned_items", "pinned_page_titles"):
        return _clean_shortcut_field(kind, raw)
    if kind in ("float_range", "int_range", "nullable_float", "nullable_int", "nonneg_int"):
        return _clean_numeric_by_spec(spec, raw, strict=strict)
    return _clean_scalar_by_spec(spec, raw, strict=strict)


def _apply_system_post_rules(out: dict[str, SettingValue]) -> None:
    cam_entities = out.get("camera_entities")
    cam_configs = out.get("camera_configs")
    if isinstance(cam_entities, list) and isinstance(cam_configs, dict):
        valid_cams = set(cam_entities)
        out["camera_configs"] = cast(
            "dict[str, CameraConfigEntryDict]",
            {cid: cfg for cid, cfg in cam_configs.items() if cid in valid_cams},
        )


def _apply_device_post_rules(
    incoming: Mapping[str, object],
    current: Mapping[str, object] | None,
    out: dict[str, SettingValue],
    *,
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
    if not eff_home_enabled and eff_start == "home":
        out["start_screen"] = "time_app"

    if supports_hw_jpeg is False and out.get("camera_doorbell_popup") == "live_video":
        if strict_traits:
            raise SettingsScopeError("Live Video doorbell popup requires hardware JPEG decoding")
        out["camera_doorbell_popup"] = "snapshot"

    if (
        out.get("ble_beacon_enabled") is True
        and "ble_auto_switch" not in incoming
        and current is not None
        and not bool(current.get("ble_beacon_enabled", True))
    ):
        out["ble_auto_switch"] = True


def clean_settings(
    incoming: Mapping[str, object],
    scope: CleanScope,
    *,
    strict: bool = True,
    current: Mapping[str, object] | None = None,
    supports_hw_jpeg: bool | None = None,
    strict_traits: bool = False,
) -> dict[str, SettingValue]:
    """Declarative table-driven cleaner engine for System, System backup, and Device saves."""
    allowed, scope_label = _SCOPE_METADATA[scope]
    _check_scope(incoming, allowed, scope_label)
    out: dict[str, SettingValue] = {}
    for key in allowed:
        if key not in incoming:
            continue
        spec = SETTING_SPEC_MAP[key]
        cleaned = _clean_field_by_spec(spec, incoming[key], strict=strict)
        if spec.omit_if_empty and cleaned == "":
            continue
        out[key] = cleaned
    if scope in ("system", "system_backup"):
        _apply_system_post_rules(out)
    else:
        _apply_device_post_rules(
            incoming,
            current,
            out,
            supports_hw_jpeg=supports_hw_jpeg,
            strict_traits=strict_traits,
        )
    return out


def clean_system_settings(incoming: Mapping[str, object]) -> dict[str, SettingValue]:
    """Validate and normalize a System save (`camera_entities` is the sole canonical camera list)."""
    return clean_settings(incoming, "system", strict=True)


def clean_system_backup_settings(incoming: Mapping[str, object]) -> dict[str, Any]:
    """Validate and normalize all System-level keys in a backup bundle (including BLE/groups/fusion)."""
    return dict(clean_settings(incoming, "system_backup", strict=True))


def clean_device_settings(
    incoming: Mapping[str, object],
    current: Mapping[str, object] | None = None,
    *,
    supports_hw_jpeg: bool | None = None,
    strict_traits: bool = False,
) -> dict[str, SettingValue]:
    """Validate and normalize a Device save."""
    return clean_settings(
        incoming,
        "device",
        strict=True,
        current=current,
        supports_hw_jpeg=supports_hw_jpeg,
        strict_traits=strict_traits,
    )


def system_settings_view(global_cfg: Mapping[str, object]) -> SystemSettingsViewDict:
    """Return the System settings as Studio shows them, read straight from `.storage/latter.site`."""
    view: dict[str, Any] = {
        spec.key: _clean_field_by_spec(spec, global_cfg.get(spec.key), strict=False)
        for spec in _SYSTEM_VIEW_SPECS
    }
    if "broadcast_phrases" not in global_cfg:
        view["broadcast_phrases"] = list(DEFAULT_BROADCAST_PHRASES)
    if "doorbell_reply_phrases" not in global_cfg:
        view["doorbell_reply_phrases"] = list(DEFAULT_DOORBELL_REPLY_PHRASES)
    return cast("SystemSettingsViewDict", view)


def clean_announcement(
    body: Mapping[str, object], device_slugs: set[str]
) -> AnnouncementDispatchDict:
    """Validate a Studio announcement and return `{"service", "data", "include_camera"}`."""
    mode = _text(body.get("mode")).lower()
    target = _text(body.get("target_device"))
    message = _text(body.get("message"))
    if not message:
        raise SettingsScopeError("Enter a message")
    if len(message) > MAX_ANNOUNCE_MESSAGE_LEN:
        raise SettingsScopeError(
            f"Announcement message must be at most {MAX_ANNOUNCE_MESSAGE_LEN} characters"
        )
    if mode == "notify":
        if target not in device_slugs and target not in NOTIFY_SPECIAL_TARGETS:
            raise SettingsScopeError(f"Not a Latter Device or notify target: {target or '(empty)'}")
        title = _text(body.get("title"))
        if not title:
            raise SettingsScopeError("Enter a title")
        if len(title) > MAX_ANNOUNCE_TITLE_LEN:
            raise SettingsScopeError(
                f"Announcement title must be at most {MAX_ANNOUNCE_TITLE_LEN} characters"
            )
        priority = _text(body.get("priority")).lower() or "normal"
        if priority not in ANNOUNCE_PRIORITIES:
            raise SettingsScopeError(f"Unknown priority: {priority}")
        return {
            "service": "notify",
            "data": {
                "target_device": target,
                "title": title,
                "message": message,
                "priority": priority,
                "chime": True,
            },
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
