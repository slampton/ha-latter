"""Declarative table-driven Studio settings, Area, and backup cleaner engine (pure stdlib)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import re
from typing import Any, Final, Literal, TypedDict, cast
from urllib.parse import urlsplit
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
    normalize_ble_area_signatures,
    normalize_ble_scanner_offsets,
)
from ..protocol_codec import parse_bool, parse_opt_float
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


StudioBindingRole = Literal["msp_admin", "member", "guest"]


class StudioRoleBindingDict(TypedDict):
    user_id: str
    role: StudioBindingRole
    site_scope: str
    area_scope: list[str]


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
    lan_media_base_url: str
    studio_role_bindings: list[StudioRoleBindingDict]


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
    | list[StudioRoleBindingDict]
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

MAX_PHOTO_POOL_IDS: Final[int] = int(STUDIO_LIMITS["photo_pool_ids_max"])
MAX_CAMERAS: Final[int] = int(STUDIO_LIMITS["system_cameras_max"])
MAX_REMOTE_GROUPS: Final[int] = int(STUDIO_LIMITS["remote_groups_max"])
MAX_REMOTE_GROUP_REMOTES: Final[int] = int(STUDIO_LIMITS["remote_group_remotes_max"])
MAX_VOLUME_OVERRIDES: Final[int] = int(STUDIO_LIMITS["volume_overrides_max"])
MAX_AREA_PINNED_ENTITIES: Final[int] = int(STUDIO_LIMITS["area_pinned_entities_max"])
MAX_CUSTOM_COLORS: Final[int] = int(STUDIO_LIMITS["custom_colors_max"])
MAX_REMOTE_GROUP_NAME_LEN: Final[int] = int(STUDIO_LIMITS["remote_group_name_max_len"])
MAX_CUSTOM_COLOR_NAME_LEN: Final[int] = int(STUDIO_LIMITS["custom_color_name_max_len"])
MAX_ANNOUNCE_TITLE_LEN: Final[int] = int(STUDIO_LIMITS["announce_title_max_len"])
MAX_ANNOUNCE_MESSAGE_LEN: Final[int] = int(STUDIO_LIMITS["announce_message_max_len"])
MAX_IGNORED_DISCOVERED: Final[int] = int(STUDIO_LIMITS["ignored_discovered_max"])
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
_ENTITY_ID_RE: Final = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
_REMOTE_GROUP_ID_RE: Final = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
_REMOTE_GROUP_REF: Final = re.compile(r"^group:[A-Za-z0-9_-]{1,48}$")
_GROUP_ID_RE: Final = re.compile(r"^[a-z0-9_-]{1,48}$")
_CAM_LABEL_CLEAN_RE: Final = re.compile(r"[|\x1e\x1f\r\n]")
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
_MAX_LAN_MEDIA_BASE_URL_LEN: Final[int] = int(STUDIO_LIMITS["lan_media_base_url_max_len"])
_MAX_STUDIO_ROLE_BINDINGS: Final[int] = int(STUDIO_LIMITS["studio_role_bindings_max"])
_MAX_STUDIO_USER_ID_LEN: Final[int] = int(STUDIO_LIMITS["studio_user_id_max_len"])
_STUDIO_BINDING_ROLES: Final[tuple[StudioBindingRole, ...]] = ("msp_admin", "member", "guest")
_STUDIO_USER_ID_RE: Final = re.compile(r"^[A-Za-z0-9_-]+$")
_STUDIO_SITE_SCOPE_RE: Final = re.compile(r"^(?:\*|[a-z0-9_-]{1,64})$")
_STUDIO_AREA_ID_RE: Final = re.compile(r"^[^\s\x00-\x1f\x7f]+$")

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


class SettingsScopeError(ValueError):
    """A save named keys outside its scope, or a value that isn't valid."""


def _text(val: object) -> str:
    return str(val or "").strip()


def _require_int(raw: object, key: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise SettingsScopeError(f"Not a whole number for {key}: {raw!r}")
    try:
        return int(raw)
    except (TypeError, ValueError) as err:
        raise SettingsScopeError(f"Not a whole number: {err}") from None


def _clean_bounded_num(
    raw: object,
    *,
    lo: float,
    hi: float,
    ndigits: int | None,
    default: int | float | None,
    strict: bool,
    label: str,
    empty_ok: bool = True,
    clamp: bool = True,
    range_msg: str = "",
) -> int | float | None:
    if empty_ok and (raw is None or (isinstance(raw, str) and not raw.strip())):
        return default
    fval = parse_opt_float(raw)
    if fval is None:
        if strict:
            raise SettingsScopeError(f"Invalid {label}: {raw!r}")
        return default
    if not clamp and (fval < lo or fval > hi):
        raise SettingsScopeError(range_msg or f"{label} must be in {lo}..{hi}")
    clamped = max(lo, min(hi, fval))
    return round(clamped) if ndigits is None else round(clamped, ndigits)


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


def _clean_bounded_list[T](
    raw: object,
    *,
    key: str,
    limit: int,
    item_fn: Callable[[object], T | None],
    strict: bool,
    none_is_empty: bool = False,
    dedup: bool = False,
) -> list[T]:
    if raw is None and none_is_empty:
        return []
    if not isinstance(raw, (list, tuple)):
        if strict:
            raise SettingsScopeError(f"{key} must be a list")
        return []
    out: list[T] = []
    for item in raw:
        cleaned = item_fn(item)
        if cleaned is not None and (not dedup or cleaned not in out):
            out.append(cleaned)
    if len(out) > limit:
        if strict:
            raise SettingsScopeError(f"{key} supports at most {limit} entries")
        return out[:limit]
    return out


def _clean_entity_id_list(
    val: object,
    allowed_domains: tuple[str, ...],
    limit: int,
    *,
    strict: bool,
    label: str,
) -> list[str]:
    return _clean_bounded_list(
        val,
        key=label,
        limit=limit,
        item_fn=lambda it: (
            clean_entity_id(it, allowed_domains, strict=strict, label=label) or None
            if _text(it)
            else None
        ),
        strict=strict,
        dedup=True,
    )


def _clean_phrase_list(spec: SettingSpec, val: object, *, strict: bool = False) -> list[str]:
    max_len = int(spec.max_len or 0)
    return _clean_bounded_list(
        val,
        key=spec.key,
        limit=int(spec.max_items or 0),
        item_fn=lambda it: (_text(it)[:max_len] or None),
        strict=strict,
        none_is_empty=True,
        dedup=True,
    )


def _clean_single_camera_config(
    cam_id: str, raw_entry: Mapping[str, object], *, strict: bool
) -> CameraConfigEntryDict:
    clean_label = _CAM_LABEL_CLEAN_RE.sub(" ", _text(raw_entry.get("label"))).strip()[
        :_MAX_CAM_LABEL_LEN
    ]
    unlock_ent = clean_entity_id(
        raw_entry.get("unlock_entity"),
        ("lock", "cover"),
        strict=strict,
        label=f"camera_configs[{cam_id}].unlock_entity",
        allow_empty=True,
    )
    entry: dict[str, Any] = {}
    if clean_label:
        entry["label"] = clean_label
    for flag_key in ("show_listen", "show_talk", "show_reply"):
        raw_flag = raw_entry.get(flag_key)
        if isinstance(raw_flag, bool):
            entry[flag_key] = raw_flag
        elif raw_flag is not None and strict:
            raise SettingsScopeError(
                f"camera_configs[{cam_id}].{flag_key} must be a boolean or null"
            )
    if unlock_ent:
        entry["unlock_entity"] = unlock_ent
    return cast("CameraConfigEntryDict", entry)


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


def _volume_overrides(val: object, *, strict: bool = False) -> list[VolumeOverrideDict]:
    def _one(item: object) -> VolumeOverrideDict | None:
        if not isinstance(item, Mapping):
            return None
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
        return {"speaker": spk, "target": tgt} if (spk and tgt) else None

    return _clean_bounded_list(
        val, key="volume_overrides", limit=MAX_VOLUME_OVERRIDES, item_fn=_one, strict=strict
    )


def _remote_groups(val: object, *, strict: bool = False) -> list[RemoteGroupDict]:
    seen_ids: set[str] = set()

    def _one(item: object) -> RemoteGroupDict | None:
        if not isinstance(item, Mapping):
            if strict:
                raise SettingsScopeError("Each remote group must be an object")
            return None
        gid = _text(item.get("id"))
        if not gid:
            return None
        if not _REMOTE_GROUP_ID_RE.fullmatch(gid) or gid in seen_ids:
            if strict:
                raise SettingsScopeError(f"Invalid or duplicate remote group id '{gid}'")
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

    return _clean_bounded_list(
        val, key="remote_groups", limit=MAX_REMOTE_GROUPS, item_fn=_one, strict=strict
    )


def _custom_colors(val: object, *, strict: bool = False) -> list[CustomColorDict]:
    seen_hex: set[str] = set()

    def _one(item: object) -> CustomColorDict | None:
        if not isinstance(item, Mapping):
            if strict:
                raise SettingsScopeError("custom_colors entries must be objects")
            return None
        hex_val = _text(item.get("hex")).upper()
        if not HEX_RGB_RE.fullmatch(hex_val):
            if strict:
                raise SettingsScopeError(f"Invalid custom_colors hex value: {hex_val!r}")
            return None
        if hex_val in seen_hex:
            return None
        seen_hex.add(hex_val)
        return {
            "name": _text(item.get("name"))[:MAX_CUSTOM_COLOR_NAME_LEN] or hex_val,
            "hex": hex_val,
        }

    return _clean_bounded_list(
        val, key="custom_colors", limit=MAX_CUSTOM_COLORS, item_fn=_one, strict=strict
    )


def _ignored_device_ids(val: object, *, strict: bool = False) -> list[str]:
    def _one(item: object) -> str | None:
        if not isinstance(item, str):
            if strict:
                raise SettingsScopeError("ignored_discovered_devices entries must be strings")
            return None
        dev_id = item.strip()[:_MAX_ENTITY_ID_LEN]
        if not dev_id and strict:
            raise SettingsScopeError("ignored_discovered_devices entries cannot be empty")
        return dev_id or None

    return _clean_bounded_list(
        val,
        key="ignored_discovered_devices",
        limit=MAX_IGNORED_DISCOVERED,
        item_fn=_one,
        strict=strict,
        dedup=True,
    )


def _clean_photo_id_list(raw: object, limit: int, key: str, *, strict: bool = True) -> list[str]:
    return _clean_bounded_list(
        raw,
        key=key,
        limit=limit,
        item_fn=lambda it: (_text(it)[:_MAX_ENTITY_ID_LEN] or None),
        strict=strict,
        dedup=True,
    )


def _clean_uuid_value(raw: object, key: str) -> str:
    raw_str = _text(raw)
    if not raw_str:
        return ""
    try:
        return str(uuid.UUID(raw_str)).upper()
    except ValueError as err:
        raise SettingsScopeError(f"Invalid {key}: {err}") from None


def _invalid_lan_base_url(*, strict: bool, detail: str) -> str:
    if strict:
        raise SettingsScopeError(f"Invalid lan_media_base_url: {detail}")
    return ""


def clean_lan_media_base_url(raw: object, *, strict: bool = False) -> str:
    """Validate and normalize an optional HTTP/HTTPS LAN media base origin without path or query."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        return _invalid_lan_base_url(strict=strict, detail="must be a string")
    val = raw.strip()
    if not val:
        return ""
    if len(val) > _MAX_LAN_MEDIA_BASE_URL_LEN:
        return _invalid_lan_base_url(
            strict=strict,
            detail=f"must be at most {_MAX_LAN_MEDIA_BASE_URL_LEN} characters",
        )
    if any(ch.isspace() or ord(ch) < 32 for ch in val):
        return _invalid_lan_base_url(strict=strict, detail="contains whitespace or control characters")
    parsed = urlsplit(val)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        return _invalid_lan_base_url(strict=strict, detail="scheme must be http or https")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        return _invalid_lan_base_url(strict=strict, detail="credentials are not allowed")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return _invalid_lan_base_url(
            strict=strict,
            detail="path, query, and fragment components are not allowed",
        )
    try:
        port = parsed.port
    except ValueError:
        return _invalid_lan_base_url(strict=strict, detail="invalid port")
    host = (parsed.hostname or "").strip().lower()
    if not host or (port is not None and not (1 <= port <= 65535)):
        return _invalid_lan_base_url(strict=strict, detail="missing host or invalid port")
    host_fmt = f"[{host}]" if ":" in host else host
    is_default_port = (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    port_suffix = f":{port}" if (port and not is_default_port) else ""
    return f"{scheme}://{host_fmt}{port_suffix}"


def _clean_role_binding_areas(raw_areas: object, *, strict: bool) -> list[str]:
    def _one_area(item: object) -> str | None:
        if not isinstance(item, str):
            if strict:
                raise SettingsScopeError("studio_role_bindings area_scope entries must be strings")
            return None
        aid = item.strip()
        if not aid or len(aid) > _MAX_AREA_ID_LEN or not _STUDIO_AREA_ID_RE.fullmatch(aid):
            if strict:
                raise SettingsScopeError(f"Invalid studio_role_bindings area_scope entry: {aid[:64]!r}")
            return None
        return aid

    return _clean_bounded_list(
        raw_areas,
        key="studio_role_bindings.area_scope",
        limit=_MAX_BACKUP_AREAS,
        item_fn=_one_area,
        strict=strict,
        none_is_empty=True,
        dedup=True,
    )


def _clean_single_studio_role_binding(
    item: object,
    seen_users: set[str],
    *,
    strict: bool,
) -> StudioRoleBindingDict | None:
    if not isinstance(item, Mapping):
        if strict:
            raise SettingsScopeError("Each studio_role_bindings entry must be an object")
        return None
    raw_uid = item.get("user_id")
    uid = raw_uid.strip() if isinstance(raw_uid, str) else ""
    if (
        not uid
        or len(uid) > _MAX_STUDIO_USER_ID_LEN
        or not _STUDIO_USER_ID_RE.fullmatch(uid)
        or uid in seen_users
    ):
        if strict:
            raise SettingsScopeError(f"Invalid or duplicate studio_role_bindings user_id '{uid[:64]}'")
        return None
    role_raw = _text(item.get("role")).lower()
    if role_raw not in _STUDIO_BINDING_ROLES:
        if strict:
            raise SettingsScopeError(f"Invalid studio_role_bindings role '{role_raw or '(empty)'}'")
        return None
    raw_site = item.get("site_scope")
    if raw_site is not None and not isinstance(raw_site, str):
        if strict:
            raise SettingsScopeError("studio_role_bindings site_scope must be a string")
        site_scope = "primary"
    else:
        site_scope = _text(raw_site).lower() or "primary"
    if not _STUDIO_SITE_SCOPE_RE.fullmatch(site_scope):
        if strict:
            raise SettingsScopeError(f"Invalid studio_role_bindings site_scope '{site_scope[:64]}'")
        site_scope = "primary"
    area_scope = _clean_role_binding_areas(item.get("area_scope"), strict=strict)
    seen_users.add(uid)
    binding: StudioRoleBindingDict = {
        "user_id": uid,
        "role": role_raw,
        "site_scope": site_scope,
        "area_scope": area_scope,
    }
    return binding


def _clean_studio_role_bindings(
    raw: object, *, strict: bool = False
) -> list[StudioRoleBindingDict]:
    seen_users: set[str] = set()
    return _clean_bounded_list(
        raw,
        key="studio_role_bindings",
        limit=_MAX_STUDIO_ROLE_BINDINGS,
        item_fn=lambda it: _clean_single_studio_role_binding(it, seen_users, strict=strict),
        strict=strict,
        none_is_empty=not strict,
    )


def _clean_enum_value(spec: SettingSpec, raw: object) -> str:
    trimmed = _text(raw)[: spec.max_len] if spec.max_len else _text(raw)
    val = (trimmed or str(spec.default or "")).lower()
    if val not in spec.options:
        label = (
            "security PIN policy"
            if spec.key == "security_pin_policy"
            else ("BLE category" if spec.key == "ble_category" else spec.key)
        )
        raise SettingsScopeError(f"Unknown {label}: {val or '(empty)'}")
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
        return parse_bool(raw_v)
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


def clean_area_fusion(
    current: Mapping[str, object], update: Mapping[str, object], allowed_sensors: set[str]
) -> AreaFusionConfigDict:
    """Return one Area's fusion settings after a Studio change (`area_fusion_config[<area_id>]`)."""
    out: AreaFusionConfigDict = {}
    if isinstance(raw_mode := current.get("mode"), str):
        out["mode"] = raw_mode
    if isinstance(raw_pct := current.get("threshold_pct"), int) and not isinstance(raw_pct, bool):
        out["threshold_pct"] = int(raw_pct)
    if isinstance(raw_sensors := current.get("sensors"), list):
        out["sensors"] = [str(s) for s in raw_sensors if isinstance(s, str)]
    if "mode" in update:
        mode = _text(update["mode"]).lower()
        if mode not in FUSION_MODES:
            raise SettingsScopeError(f"Unknown fusion mode: {mode or '(empty)'}")
        out["mode"] = mode
    if "threshold_pct" in update:
        try:
            pct = _require_int(update["threshold_pct"], "threshold_pct")
        except SettingsScopeError:
            raise SettingsScopeError("The occupancy threshold must be a whole percent") from None
        out["threshold_pct"] = max(FUSION_THRESHOLD_MIN, min(FUSION_THRESHOLD_MAX, pct))
    if "sensors" in update:
        raw_s = update["sensors"]
        if not isinstance(raw_s, (list, tuple)):
            raise SettingsScopeError("sensors must be a list of entity IDs")
        sensors = list(dict.fromkeys(ent for item in raw_s if (ent := _text(item))))
        if unknown := [s for s in sensors if s not in allowed_sensors]:
            raise SettingsScopeError(f"Not a sensor of this Area: {', '.join(unknown)}")
        out["sensors"] = sensors
    return out


def _seed_existing_lux(raw: object, lo: float, hi: float) -> float | None:
    parsed = parse_opt_float(raw)
    return max(lo, min(hi, parsed)) if parsed is not None else None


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
        if d_val is not None and b_val is not None:
            bounds[eid] = {
                "dark_lux": round(d_val, 2),
                "bright_lux": round(max(d_val + 1.0, b_val), 1),
            }
    return bounds


def _seed_area_illuminance_current(
    current: Mapping[str, object],
) -> tuple[AreaIlluminanceConfigDict, str, dict[str, dict[str, float]]]:
    out: AreaIlluminanceConfigDict = {}
    prev_ent = _text(current["entity_id"]) if isinstance(current.get("entity_id"), str) else ""
    if isinstance(current.get("entity_id"), str):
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
    if isinstance(current.get("calibrated_entity_id"), str) and (
        cal_eid := clean_entity_id(
            current["calibrated_entity_id"], ("sensor",), strict=False, label="calibrated_entity_id"
        )
    ):
        out["calibrated_entity_id"] = cal_eid
    if sensor_bounds := sanitize_sensor_bounds(current.get("sensor_bounds")):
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
        out["dark_lux"] = float(
            _clean_bounded_num(
                update["dark_lux"],
                lo=ILLUMINANCE_DARK_LUX_MIN,
                hi=ILLUMINANCE_DARK_LUX_MAX,
                ndigits=2,
                default=None,
                strict=True,
                label="Dark lux",
                empty_ok=False,
                clamp=False,
                range_msg="Dark lux must be between 0 and 500 lx",
            )
            or 0.0
        )
    if "bright_lux" in update:
        out["bright_lux"] = float(
            _clean_bounded_num(
                update["bright_lux"],
                lo=ILLUMINANCE_BRIGHT_LUX_MIN,
                hi=ILLUMINANCE_BRIGHT_LUX_MAX,
                ndigits=1,
                default=None,
                strict=True,
                label="Bright lux",
                empty_ok=False,
                clamp=False,
                range_msg="Bright lux must be between 1 and 100000 lx",
            )
            or 0.0
        )

    dark_eff = float(out.get("dark_lux", DEFAULT_AREA_DARK_LUX))
    bright_eff = float(out.get("bright_lux", DEFAULT_AREA_BRIGHT_LUX))
    if has_manual_bounds and bright_eff <= dark_eff:
        raise SettingsScopeError("Bright lux must be greater than dark lux")
    if bright_eff < dark_eff + 1.0:
        bright_eff = round(min(ILLUMINANCE_BRIGHT_LUX_MAX, dark_eff + 1.0), 1)
        out["bright_lux"] = bright_eff
    if has_manual_bounds:
        eff_ent = str(out.get("entity_id") or "")
        eff_sensor = clean_entity_id(eff_ent, ("sensor",), strict=False, label="entity_id")
        target_bound_eid = eff_sensor or (
            clean_entity_id(
                out.get("calibrated_entity_id"),
                ("sensor",),
                strict=False,
                label="calibrated_entity_id",
            )
            if eff_ent in ("", "auto")
            else ""
        )
        if target_bound_eid:
            sensor_bounds[target_bound_eid] = {
                "dark_lux": round(dark_eff, 2),
                "bright_lux": round(bright_eff, 1),
            }
            out["sensor_bounds"] = sensor_bounds
            out["calibrated_entity_id"] = target_bound_eid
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


def _clean_area_map[T](
    raw: object,
    *,
    key: str,
    entry_fn: Callable[[str, object], T | None],
    strict: bool,
) -> dict[str, T]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError(f"{key} must be a mapping")
        return {}
    if strict and len(raw) > _MAX_BACKUP_AREAS:
        raise SettingsScopeError(f"{key} supports at most {_MAX_BACKUP_AREAS} Areas")
    out: dict[str, T] = {}
    items = raw.items() if strict else list(raw.items())[:_MAX_BACKUP_AREAS]
    for raw_area, raw_val in items:
        area_id = _text(raw_area)[:_MAX_AREA_ID_LEN]
        if area_id and (cleaned := entry_fn(area_id, raw_val)) is not None:
            out[area_id] = cleaned
    return out


def _clean_area_pinned_entities(raw: object, *, strict: bool = False) -> dict[str, list[str]]:
    return _clean_area_map(
        raw,
        key="area_pinned_entities",
        entry_fn=lambda area_id, raw_ents: (
            _clean_entity_id_list(
                raw_ents,
                _AREA_PINNED_DOMAINS,
                MAX_AREA_PINNED_ENTITIES,
                strict=strict,
                label=f"area_pinned_entities[{area_id}]",
            )
            or None
        ),
        strict=strict,
    )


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


def _clean_ble_area_signatures(raw: object, *, strict: bool = True) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, Mapping):
        if strict:
            raise SettingsScopeError("ble_area_signatures must be a mapping")
        return {}
    return normalize_ble_area_signatures(
        raw, max_areas=_MAX_BACKUP_AREAS, max_area_id_len=_MAX_AREA_ID_LEN
    )


def _clean_backup_area_fusion_config(
    raw: object, *, strict: bool = True
) -> dict[str, AreaFusionConfigDict]:
    def _one(_area_id: str, raw_cfg: object) -> AreaFusionConfigDict | None:
        if not isinstance(raw_cfg, Mapping):
            return None
        raw_sensors = raw_cfg.get("sensors")
        allowed = (
            {_text(s)[:_MAX_ENTITY_ID_LEN] for s in raw_sensors if _text(s)}
            if isinstance(raw_sensors, list)
            else set()
        )
        return clean_area_fusion(
            {},
            {k: raw_cfg[k] for k in ("mode", "threshold_pct", "sensors") if k in raw_cfg},
            allowed,
        )

    return _clean_area_map(raw, key="area_fusion_config", entry_fn=_one, strict=strict)


def _clean_backup_area_illuminance_config(
    raw: object, *, strict: bool = True
) -> dict[str, AreaIlluminanceConfigDict]:
    def _one(_area_id: str, raw_cfg: object) -> AreaIlluminanceConfigDict | None:
        if not isinstance(raw_cfg, Mapping):
            return None
        ent = _text(raw_cfg.get("entity_id"))[:_MAX_ENTITY_ID_LEN]
        allowed = {ent} if ent and ent not in ("auto", "average", "disabled") else set()
        seed = {k: raw_cfg[k] for k in ("calibrated_entity_id", "sensor_bounds") if k in raw_cfg}
        return clean_area_illuminance(
            seed,
            {k: raw_cfg[k] for k in ("entity_id", "dark_lux", "bright_lux") if k in raw_cfg},
            allowed,
        )

    return _clean_area_map(raw, key="area_illuminance_config", entry_fn=_one, strict=strict)


def _clean_backup_area_climate_config(
    raw: object, *, strict: bool = True
) -> dict[str, AreaClimateConfigDict]:
    def _allowed_sensor(raw_ent: object) -> set[str]:
        ent = _text(raw_ent)[:_MAX_ENTITY_ID_LEN]
        return (
            {ent}
            if ent
            and ent not in ("auto", "disabled")
            and clean_entity_id(ent, ("sensor",), strict=False, label="climate_sensor")
            else set()
        )

    def _one(_area_id: str, raw_cfg: object) -> AreaClimateConfigDict | None:
        if not isinstance(raw_cfg, Mapping):
            return None
        return clean_area_climate(
            {},
            {k: raw_cfg[k] for k in ("temperature_entity", "humidity_entity") if k in raw_cfg},
            _allowed_sensor(raw_cfg.get("temperature_entity")),
            _allowed_sensor(raw_cfg.get("humidity_entity")),
        )

    return _clean_area_map(raw, key="area_climate_config", entry_fn=_one, strict=strict)


def _clean_backup_device_groups(raw: object, *, strict: bool = True) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        if strict:
            raise SettingsScopeError("device_groups must be a list")
        return []
    seen: set[str] = set()

    def _one(item: object) -> dict[str, Any]:
        if not isinstance(item, Mapping):
            raise SettingsScopeError("Each device_groups entry must be an object")
        gid = _text(item.get("id")).lower()[:_GROUP_ID_MAX_LEN]
        gname = _text(item.get("name"))[:_GROUP_NAME_MAX_LEN]
        if not gid or not _GROUP_ID_RE.match(gid) or not gname or gid in seen:
            raise SettingsScopeError(f"Invalid device group entry '{gid or gname}'")
        seen.add(gid)
        raw_cfg = item.get("device_config")
        allowed_sub = (
            {k: v for k, v in raw_cfg.items() if k in DEVICE_SETTING_KEYS and v is not None}
            if isinstance(raw_cfg, Mapping)
            else {}
        )
        return {
            "id": gid,
            "name": gname,
            "description": _text(item.get("description"))[:_GROUP_DESC_MAX_LEN],
            "builtin": bool(item.get("builtin", False)),
            "include_display": bool(item.get("include_display", False)),
            "include_interface": bool(item.get("include_interface", False)),
            "device_config": dict(clean_device_settings(allowed_sub)) if allowed_sub else {},
        }

    return _clean_bounded_list(
        raw,
        key="device_groups",
        limit=_MAX_BACKUP_DEVICE_GROUPS,
        item_fn=_one,
        strict=strict,
    )


# ---------------------------------------------------------------------------
# Declarative Table-Driven Cleaner Engine
# ---------------------------------------------------------------------------

type _ComplexCleanerFn = Callable[..., SettingValue]

_COMPLEX_CLEANERS: Final[dict[str, _ComplexCleanerFn]] = {
    "camera_configs": _camera_configs,
    "remote_groups": _remote_groups,
    "volume_overrides": _volume_overrides,
    "custom_colors": _custom_colors,
    "area_pinned_entities": _clean_area_pinned_entities,
    "studio_role_bindings": _clean_studio_role_bindings,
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
    if kind == "nonneg_int":
        if not strict:
            parsed = parse_opt_float(raw)
            return max(0, int(parsed)) if parsed is not None else int(spec.default or 0)
        return max(0, _require_int(raw, spec.key))
    lo = float(spec.min_val or 0.0)
    hi = float(spec.max_val or 0.0)
    if kind == "int_range" and spec.scope == "device" and strict:
        return max(int(lo), min(int(hi), _require_int(raw, spec.key)))
    is_float = kind in ("float_range", "nullable_float")
    is_nullable = kind in ("nullable_float", "nullable_int")
    return _clean_bounded_num(
        raw,
        lo=lo,
        hi=hi,
        ndigits=int(spec.ndigits or 2) if is_float else None,
        default=None if is_nullable else (float(spec.default) if is_float else int(spec.default)),
        strict=strict,
        label=spec.key,
    )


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
    if kind == "phrase_list":
        return _clean_phrase_list(spec, raw, strict=strict)
    if kind == "bool":
        return parse_bool(raw)
    if kind == "text":
        return _text(raw)[: spec.max_len] if spec.max_len else _text(raw)
    if kind == "enum":
        return _clean_enum_value(spec, raw)
    if kind == "uuid":
        return _clean_uuid_value(raw, spec.key)
    if kind == "lan_media_base_url":
        return clean_lan_media_base_url(raw, strict=strict)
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


def clean_setting_value(key: str, raw: object, *, strict: bool = False) -> Any:
    """Clean one System or Device setting value by its declarative `SettingSpec`."""
    return _clean_field_by_spec(SETTING_SPEC_MAP[key], raw, strict=strict)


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
    unknown = sorted(str(k) for k in incoming if k not in allowed)
    if unknown:
        raise SettingsScopeError(f"{scope_label} settings don't include: {', '.join(unknown)}")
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
