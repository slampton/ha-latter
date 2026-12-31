"""Pure-stdlib Device settings & backup device-group cleaners."""

from __future__ import annotations

from collections.abc import Mapping
import math
from typing import Any
import uuid

from ..const import MAX_SCREENSAVER_CAMERA_GRID
from ..presence.ble_math import (
    BLE_ATTEN_MAX as BLE_ATTENUATION_MAX,
    BLE_ATTEN_MIN as BLE_ATTENUATION_MIN,
    BLE_AWAY_MAX_S as BLE_AWAY_TIMEOUT_MAX_S,
    BLE_AWAY_MIN_S as BLE_AWAY_TIMEOUT_MIN_S,
    BLE_RADIUS_MAX_M as BLE_MAX_RADIUS_MAX_M,
    BLE_RADIUS_MIN_M as BLE_MAX_RADIUS_MIN_M,
    BLE_REF_MAX_DBM as BLE_REF_POWER_MAX_DBM,
    BLE_REF_MIN_DBM as BLE_REF_POWER_MIN_DBM,
    DWELL_MAX_S,
    DWELL_MIN_S,
)
from ..protocol_policy import SECURITY_PIN_POLICIES
from ..protocol_specs import (
    DEVICE_PREF_SPECS,
    HEX_RGB_RE,
    DevicePrefSpec,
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
    snap_calendar_lookahead_days,
)
from ..setting_specs import (
    DEVICE_BOOL_KEYS,
    DEVICE_SETTING_KEYS,
    DEVICE_TEXT_KEYS,
)
from .cleaner_types import (
    _GROUP_DESC_MAX_LEN,
    _GROUP_ID_MAX_LEN,
    _GROUP_ID_RE,
    _GROUP_NAME_MAX_LEN,
    _MAX_BACKUP_DEVICE_GROUPS,
    _MAX_DEVICE_TEXT_LEN,
    _MAX_ENTITY_ID_LEN,
    _REMOTE_GROUP_REF,
    BLE_CATEGORIES,
    MAX_BROADCAST_SPEAKERS,
    MAX_DEVICE_VISIBLE_CAMERAS,
    MAX_PHOTO_POOL_IDS,
    PHOTO_POOL_MODES,
    SettingsScopeError,
    SettingValue,
    _check_scope,
    _coerce_bool,
    _domain_entity_list,
    _text,
    clean_entity_id,
)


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
        if len(cleaned_pids) > MAX_PHOTO_POOL_IDS:
            raise SettingsScopeError(
                f"{pool_ids_key} supports at most {MAX_PHOTO_POOL_IDS} photos"
            )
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

    for key, domain, limit in (
        ("broadcast_speaker_entities", "media_player", MAX_BROADCAST_SPEAKERS),
        ("camera_visible_entities", "camera", MAX_DEVICE_VISIBLE_CAMERAS),
        ("camera_carousel_entities", "camera", MAX_DEVICE_VISIBLE_CAMERAS),
        ("screensaver_camera_grid_entities", "camera", MAX_SCREENSAVER_CAMERA_GRID),
    ):
        if key in incoming:
            out[key] = _domain_entity_list(incoming[key], domain, limit, key)
    for cam_key in ("camera_pinned_entity", "screensaver_camera_entity"):
        if cam_key in incoming:
            out[cam_key] = clean_entity_id(
                incoming[cam_key],
                ("camera",),
                strict=True,
                label=cam_key,
                allow_empty=True,
            )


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
    for key, domain in (
        ("default_speaker", "media_player"),
        ("ma_player_entity", "media_player"),
        ("assigned_person", "person"),
    ):
        if key not in out:
            continue
        out[key] = clean_entity_id(
            out[key],
            (domain,),
            strict=True,
            label=key,
            allow_empty=True,
        )


def _validate_device_enum_strings(incoming: Mapping[str, object], out: dict[str, SettingValue]) -> None:
    _validate_device_identity_fields(out)
    if "device_custom_color" in incoming:
        color = _text(incoming["device_custom_color"]).upper()
        if not HEX_RGB_RE.fullmatch(color):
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
        supports_hw_jpeg=supports_hw_jpeg,
        strict_traits=strict_traits,
    )
    return out


def _clean_backup_device_groups(raw: object) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise SettingsScopeError("device_groups must be a list")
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
