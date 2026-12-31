"""Pure-stdlib shared types, limits, and primitive field cleaners for Studio settings validation."""

from __future__ import annotations

from collections.abc import Mapping
import math
import re
from typing import Final, TypedDict

from ..protocol_specs import (
    PROTOCOL_LIMITS,
    STUDIO_LIMITS,
    ShortcutItemDict,
)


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
    bool | int | float | str | list[str] | list[ShortcutItemDict] | list[VolumeOverrideDict]
    | list[RemoteGroupDict] | list[CustomColorDict] | dict[str, CameraConfigEntryDict]
    | dict[str, list[str]] | dict[str, str] | None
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
FUSION_MODES: Final[tuple[str, ...]] = ("weighted", "any_or", "ble_only", "ble_and_sensor", "sensor_only")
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


def _domain_entity_list(val: object, domain: str, limit: int, label: str) -> list[str]:
    return _clean_entity_id_list(val, (domain,), limit, strict=True, label=label)


def _safe_domain_entity_list(val: object, domain: str, limit: int) -> list[str]:
    return _clean_entity_id_list(val, (domain,), limit, strict=False, label=domain)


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
