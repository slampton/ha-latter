"""Pure-stdlib Studio System settings cleaners, backup cleaners, view builders, and announcements."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from ..const import (
    DEFAULT_BLE_ATTENUATION,
    DEFAULT_BLE_AWAY_TIMEOUT_S,
    DEFAULT_BLE_MAX_RADIUS_M,
    DEFAULT_BLE_MAX_VELOCITY_MPS,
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
)
from ..protocol_specs import HEX_RGB_RE
from ..setting_specs import (
    BACKUP_EXTRA_SYSTEM_KEYS as BACKUP_EXTRA_SYSTEM_KEYS,
    DEVICE_BOOL_KEYS as DEVICE_BOOL_KEYS,
    DEVICE_SETTING_KEYS as DEVICE_SETTING_KEYS,
    DEVICE_TEXT_KEYS as DEVICE_TEXT_KEYS,
    SYSTEM_ENTITY_KEYS as SYSTEM_ENTITY_KEYS,
    SYSTEM_SETTING_KEYS as SYSTEM_SETTING_KEYS,
)
from .area_settings_cleaners import (
    _clean_area_pinned_entities as _clean_area_pinned_entities,
    _clean_backup_area_climate_config,
    _clean_backup_area_fusion_config,
    _clean_backup_area_illuminance_config,
    _clean_ble_area_signatures,
    _clean_ble_scanner_offsets,
    _clean_system_ble_uuid,
    clean_area_climate as clean_area_climate,
    clean_area_fusion as clean_area_fusion,
    clean_area_illuminance as clean_area_illuminance,
    sanitize_sensor_bounds as sanitize_sensor_bounds,
)
from .cleaner_types import (
    _MAX_AREA_ID_LEN,
    _MAX_CAM_LABEL_LEN,
    _MAX_ENTITY_ID_LEN,
    _REMOTE_GROUP_ID_RE,
    ANNOUNCE_PRIORITIES as ANNOUNCE_PRIORITIES,
    BLE_CATEGORIES as BLE_CATEGORIES,
    BROADCAST_TARGETS as BROADCAST_TARGETS,
    FUSION_MODES as FUSION_MODES,
    FUSION_THRESHOLD_MAX as FUSION_THRESHOLD_MAX,
    FUSION_THRESHOLD_MIN as FUSION_THRESHOLD_MIN,
    ILLUMINANCE_BRIGHT_LUX_MAX as ILLUMINANCE_BRIGHT_LUX_MAX,
    ILLUMINANCE_BRIGHT_LUX_MIN as ILLUMINANCE_BRIGHT_LUX_MIN,
    ILLUMINANCE_DARK_LUX_MAX as ILLUMINANCE_DARK_LUX_MAX,
    ILLUMINANCE_DARK_LUX_MIN as ILLUMINANCE_DARK_LUX_MIN,
    MAX_ALARM_PANELS as MAX_ALARM_PANELS,
    MAX_ANNOUNCE_MESSAGE_LEN as MAX_ANNOUNCE_MESSAGE_LEN,
    MAX_ANNOUNCE_TITLE_LEN as MAX_ANNOUNCE_TITLE_LEN,
    MAX_AREA_PINNED_ENTITIES as MAX_AREA_PINNED_ENTITIES,
    MAX_BROADCAST_PHRASE_LEN as MAX_BROADCAST_PHRASE_LEN,
    MAX_BROADCAST_PHRASES as MAX_BROADCAST_PHRASES,
    MAX_BROADCAST_SPEAKERS as MAX_BROADCAST_SPEAKERS,
    MAX_CALENDARS as MAX_CALENDARS,
    MAX_CAMERAS as MAX_CAMERAS,
    MAX_CUSTOM_COLOR_NAME_LEN as MAX_CUSTOM_COLOR_NAME_LEN,
    MAX_CUSTOM_COLORS as MAX_CUSTOM_COLORS,
    MAX_DEVICE_VISIBLE_CAMERAS as MAX_DEVICE_VISIBLE_CAMERAS,
    MAX_DOORBELL_REPLY_PHRASE_LEN as MAX_DOORBELL_REPLY_PHRASE_LEN,
    MAX_DOORBELL_REPLY_PHRASES as MAX_DOORBELL_REPLY_PHRASES,
    MAX_GARAGES as MAX_GARAGES,
    MAX_IGNORED_DISCOVERED as MAX_IGNORED_DISCOVERED,
    MAX_LOCKS as MAX_LOCKS,
    MAX_PHOTO_POOL_IDS as MAX_PHOTO_POOL_IDS,
    MAX_REMOTE_GROUP_NAME_LEN as MAX_REMOTE_GROUP_NAME_LEN,
    MAX_REMOTE_GROUP_REMOTES as MAX_REMOTE_GROUP_REMOTES,
    MAX_REMOTE_GROUPS as MAX_REMOTE_GROUPS,
    MAX_REMOTES as MAX_REMOTES,
    MAX_THERMOSTATS as MAX_THERMOSTATS,
    MAX_VACUUMS as MAX_VACUUMS,
    MAX_VOLUME_OVERRIDES as MAX_VOLUME_OVERRIDES,
    NOTIFY_SPECIAL_TARGETS as NOTIFY_SPECIAL_TARGETS,
    PHOTO_POOL_MODES as PHOTO_POOL_MODES,
    AnnouncementDispatchDict as AnnouncementDispatchDict,
    AreaClimateConfigDict as AreaClimateConfigDict,
    AreaFusionConfigDict as AreaFusionConfigDict,
    AreaIlluminanceConfigDict as AreaIlluminanceConfigDict,
    CameraConfigEntryDict as CameraConfigEntryDict,
    CustomColorDict as CustomColorDict,
    RemoteGroupDict as RemoteGroupDict,
    SettingsScopeError as SettingsScopeError,
    SettingValue as SettingValue,
    SystemSettingsViewDict as SystemSettingsViewDict,
    VolumeOverrideDict as VolumeOverrideDict,
    _ble_float,
    _ble_int,
    _check_scope,
    _clean_entity_id_list,
    _domain_entity_list,
    _safe_domain_entity_list,
    _text,
    clean_entity_id as clean_entity_id,
)
from .device_settings_cleaners import (
    _clean_backup_device_groups,
    clean_device_settings as clean_device_settings,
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
    "clean_system_backup_settings",
    "clean_system_settings",
    "sanitize_sensor_bounds",
    "system_settings_view",
]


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
    if len(out) > MAX_BROADCAST_PHRASES:
        if strict:
            raise SettingsScopeError(
                f"broadcast_phrases supports at most {MAX_BROADCAST_PHRASES} phrases"
            )
        return out[:MAX_BROADCAST_PHRASES]
    return out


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
    if len(out) > MAX_DOORBELL_REPLY_PHRASES:
        if strict:
            raise SettingsScopeError(
                f"doorbell_reply_phrases supports at most {MAX_DOORBELL_REPLY_PHRASES} phrases"
            )
        return out[:MAX_DOORBELL_REPLY_PHRASES]
    return out


def _clean_single_camera_config(
    cam_id: str, raw_entry: Mapping[str, object], *, strict: bool
) -> CameraConfigEntryDict:
    clean_label = (
        _text(raw_entry.get("label"))
        .replace("|", " ").replace("\x1e", " ").replace("\x1f", " ").replace("\r", " ").replace("\n", " ")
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
                "remotes": _clean_entity_id_list(
                    item.get("remotes") if "remotes" in item else [],
                    ("media_player", "remote"),
                    MAX_REMOTE_GROUP_REMOTES,
                    strict=strict,
                    label=f"remote_groups[{gid}].remotes",
                ),
            }
        )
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
            out.append({"name": _text(item.get("name"))[:MAX_CUSTOM_COLOR_NAME_LEN] or hex_val, "hex": hex_val})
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


_SYSTEM_DOMAIN_LIST_SPECS: Final[tuple[tuple[str, str, int], ...]] = (
    ("alarm_entities", "alarm_control_panel", MAX_ALARM_PANELS),
    ("thermostat_entities", "climate", MAX_THERMOSTATS),
    ("lock_entities", "lock", MAX_LOCKS),
    ("garage_entities", "cover", MAX_GARAGES),
    ("vacuum_entities", "vacuum", MAX_VACUUMS),
    ("broadcast_speakers", "media_player", MAX_BROADCAST_SPEAKERS),
    ("camera_entities", "camera", MAX_CAMERAS),
    ("calendar_entities", "calendar", MAX_CALENDARS),
)

_SYSTEM_BLE_FLOAT_SPECS: Final[tuple[tuple[str, float, float, float, int], ...]] = (
    ("ble_attenuation", DEFAULT_BLE_ATTENUATION, BLE_ATTENUATION_MIN, BLE_ATTENUATION_MAX, 2),
    ("ble_max_radius_m", DEFAULT_BLE_MAX_RADIUS_M, BLE_MAX_RADIUS_MIN_M, BLE_MAX_RADIUS_MAX_M, 1),
    ("ble_max_velocity_mps", DEFAULT_BLE_MAX_VELOCITY_MPS, BLE_MAX_VELOCITY_MIN_MPS, BLE_MAX_VELOCITY_MAX_MPS, 1),
)

_SYSTEM_ENTITY_DOMAINS: Final[dict[str, str]] = {
    "weather_entity": "weather",
    "tts_entity": "tts",
}


def _clean_system_single_entities(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    for key in SYSTEM_ENTITY_KEYS:
        if key not in incoming:
            continue
        out[key] = clean_entity_id(
            incoming[key],
            (_SYSTEM_ENTITY_DOMAINS[key],),
            strict=True,
            label=key,
            allow_empty=True,
        )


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
    if "custom_colors" in incoming:
        out["custom_colors"] = _custom_colors(incoming["custom_colors"], strict=True)
    if "doorbell_noise_reduction" in incoming:
        out["doorbell_noise_reduction"] = normalize_noise_reduction(
            str(incoming["doorbell_noise_reduction"] or "")
        )
    _clean_system_ble_and_misc(incoming, out)
    cam_entities = out.get("camera_entities")
    if isinstance(cam_entities, list) and cleaned_cam_configs is not None:
        valid_cams = set(cam_entities)
        out["camera_configs"] = {
            cid: cfg for cid, cfg in cleaned_cam_configs.items() if cid in valid_cams
        }
    return out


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
    if "area_climate_config" in incoming:
        out["area_climate_config"] = _clean_backup_area_climate_config(
            incoming["area_climate_config"]
        )
    if "system_ble_uuid" in incoming:
        clean_uuid = _clean_system_ble_uuid(incoming["system_ble_uuid"])
        if clean_uuid:
            out["system_ble_uuid"] = clean_uuid
    if "ignored_discovered_devices" in incoming:
        out["ignored_discovered_devices"] = _ignored_device_ids(
            incoming["ignored_discovered_devices"], strict=True
        )
    return out


def system_settings_view(global_cfg: Mapping[str, object]) -> SystemSettingsViewDict:
    """Return the System settings as Studio shows them, read straight from `.storage/latter.site`."""
    return {
        "weather_entity": clean_entity_id(global_cfg.get("weather_entity"), ("weather",), strict=False, label="weather_entity", allow_empty=True),
        "alarm_entities": _safe_domain_entity_list(global_cfg.get("alarm_entities"), "alarm_control_panel", MAX_ALARM_PANELS),
        "tts_entity": clean_entity_id(global_cfg.get("tts_entity"), ("tts",), strict=False, label="tts_entity", allow_empty=True),
        "thermostat_entities": _safe_domain_entity_list(global_cfg.get("thermostat_entities"), "climate", MAX_THERMOSTATS),
        "lock_entities": _safe_domain_entity_list(global_cfg.get("lock_entities"), "lock", MAX_LOCKS),
        "garage_entities": _safe_domain_entity_list(global_cfg.get("garage_entities"), "cover", MAX_GARAGES),
        "vacuum_entities": _safe_domain_entity_list(global_cfg.get("vacuum_entities"), "vacuum", MAX_VACUUMS),
        "broadcast_speakers": _safe_domain_entity_list(global_cfg.get("broadcast_speakers"), "media_player", MAX_BROADCAST_SPEAKERS),
        "broadcast_phrases": (
            _broadcast_phrases(global_cfg.get("broadcast_phrases"))
            if "broadcast_phrases" in global_cfg
            else list(DEFAULT_BROADCAST_PHRASES)
        ),
        "doorbell_reply_phrases": (
            _doorbell_reply_phrases(global_cfg.get("doorbell_reply_phrases"))
            if "doorbell_reply_phrases" in global_cfg
            else list(DEFAULT_DOORBELL_REPLY_PHRASES)
        ),
        "camera_entities": _safe_domain_entity_list(global_cfg.get("camera_entities"), "camera", MAX_CAMERAS),
        "camera_configs": _camera_configs(global_cfg.get("camera_configs")),
        "remotes_list": _remotes_list(global_cfg.get("remotes_list")),
        "remote_groups": _remote_groups(global_cfg.get("remote_groups")),
        "volume_overrides": _volume_overrides(global_cfg.get("volume_overrides")),
        "calendar_entities": _safe_domain_entity_list(global_cfg.get("calendar_entities"), "calendar", MAX_CALENDARS),
        "custom_colors": _custom_colors(global_cfg.get("custom_colors")),
        "doorbell_noise_reduction": normalize_noise_reduction(
            str(global_cfg.get("doorbell_noise_reduction") or "")
        ),
        "ble_attenuation": _ble_float(global_cfg.get("ble_attenuation"), DEFAULT_BLE_ATTENUATION, BLE_ATTENUATION_MIN, BLE_ATTENUATION_MAX, 2),
        "ble_max_radius_m": _ble_float(global_cfg.get("ble_max_radius_m"), DEFAULT_BLE_MAX_RADIUS_M, BLE_MAX_RADIUS_MIN_M, BLE_MAX_RADIUS_MAX_M, 1),
        "ble_max_velocity_mps": _ble_float(global_cfg.get("ble_max_velocity_mps"), DEFAULT_BLE_MAX_VELOCITY_MPS, BLE_MAX_VELOCITY_MIN_MPS, BLE_MAX_VELOCITY_MAX_MPS, 1),
        "ble_away_timeout_s": _ble_int(global_cfg.get("ble_away_timeout_s"), DEFAULT_BLE_AWAY_TIMEOUT_S, BLE_AWAY_TIMEOUT_MIN_S, BLE_AWAY_TIMEOUT_MAX_S),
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
