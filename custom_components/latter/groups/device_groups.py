"""Device Groups, group baselines, hardware-detecting option defaults, batch apply, and factory/options reset."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
import copy
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr

from ..config_defaults import (
    DEFAULT_DEVICE_GROUPS as DEFAULT_DEVICE_GROUPS,
    ble_tag_option_defaults,
    compute_hardware_defaults,
    merge_device_option_defaults,
)
from ..const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_TARGET_ADDRESS,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_DOCK_ITEMS,
    CONF_GAMES_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_NATIVE_BLE_TRACKING,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN_POLICY,
    CONF_SYNC_DEVICE_AREA,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_ACTIVITY_CARD,
    DEFAULT_ACTIVITY_SOURCES,
    DEFAULT_AREA_CATEGORIES,
    DEFAULT_DEVICE_GROUP,
    DEFAULT_DEVICE_REMOTE_GROUP,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES,
    DEFAULT_SCREENSAVER_CYCLE_MINUTES,
    DEFAULT_SCREENSAVER_PHOTO_COLLECTION,
    DEFAULT_SCREENSAVER_PHOTO_MODE,
    DEFAULT_SCREENSAVER_SHUFFLE,
    DEFAULT_TOOLS_ITEMS,
    DEFAULT_WALLPAPER_COLLECTION,
    DEFAULT_WALLPAPER_CYCLE_MINUTES,
    DEFAULT_WALLPAPER_MODE,
    DOMAIN,
    MAX_SCREENSAVER_CAMERA_GRID,
    MIN_PROTOCOL_REV,
)
from ..hub_registry import (
    get_domain_data,
    get_system_config_rev,
    peek_global_config,
)
from ..identity import (
    esphome_service,
    find_device_entity_by_suffix,
    get_bound_esphome_device,
    normalize_hardware_manifest,
    peek_unbound_hello_manifest,
)
from ..media.linking import discover_ma_player_for_device
from ..presence.ble_math import (
    DWELL_MAX_S as _DWELL_MAX_S,
    DWELL_MIN_S as _DWELL_MIN_S,
)
from ..protocol_codec import parse_bool, parse_int
from ..protocol_policy import SECURITY_PIN_POLICIES
from ..protocol_specs import (
    DEVICE_PREF_KEYS,
    DEVICE_PREF_SPEC_MAP,
    DEVICE_PREF_SPECS,
    GROUP_DRIFT_EXEMPT_KEYS,
    HEX_RGB_RE,
    PROTOCOL_LIMITS,
    STUDIO_LIMITS,
    DevicePrefSpec,
    default_dock_items,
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
from ..studio.settings_cleaners import clean_device_settings

if TYPE_CHECKING:
    from ..coordinator import LatterCoordinator

_LOGGER = logging.getLogger(__name__)

DEVICE_IDENTITY_KEYS: Final[tuple[str, ...]] = (
    "esphome_device_id",
    "mac",
    "device_slug",
    "ma_player_entity",
)

BLE_TAG_IDENTITY_KEYS: Final[tuple[str, ...]] = (
    "device_slug",
    "ble_target_address",
)

FACTORY_RESET_MIN_PROTOCOL_REV: Final = MIN_PROTOCOL_REV

_FLAG_ERRORS: Final[dict[str, str]] = {
    "reset_nothing_selected": "Select what to reset: the device settings, the Latter options, or both.",
    "reset_ble_tag_has_no_device_settings": "A BLE tag has no device settings to reset. Reset only its Latter options.",
}

_MAX_BROADCAST_SPKS: Final[int] = int(STUDIO_LIMITS["broadcast_speakers_max"])
_MAX_CAM_LIST: Final[int] = PROTOCOL_LIMITS["cameras_max_records"]
_FLOAT_EPSILON: Final = 1e-4

_CAPABILITY_ATTRS: Final[dict[str, tuple[tuple[str, bool], ...]]] = {
    "imu": (("has_imu", True),),
    "battery": (("has_battery", True),),
    "hw_jpeg": (("supports_hw_jpeg", False),),
    "beacon_battery": (("has_ble_beacon", True), ("has_battery", True)),
}

GROUP_BEHAVIOR_DEVICE_KEYS: Final[tuple[str, ...]] = tuple(
    s.key for s in DEVICE_PREF_SPECS if s.group_tier == "behavior"
)

GROUP_DISPLAY_DEVICE_KEYS: Final[tuple[str, ...]] = (
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_PHOTO_SOURCE,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_DEVICE_CUSTOM_COLOR,
    *tuple(s.key for s in DEVICE_PREF_SPECS if s.group_tier == "display"),
)

GROUP_INTERFACE_NON_PREF_KEYS: Final[tuple[str, ...]] = (
    CONF_DOCK_ITEMS,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_AREA_CATEGORIES,
    CONF_HOME_CATEGORIES,
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_TOOLS_ITEMS,
    CONF_GAMES_ITEMS,
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_SECURITY_PIN_POLICY,
)

GROUP_INTERFACE_DEVICE_KEYS: Final[tuple[str, ...]] = (
    *GROUP_INTERFACE_NON_PREF_KEYS,
    *tuple(s.key for s in DEVICE_PREF_SPECS if s.group_tier == "interface"),
)

GROUP_ALL_DEVICE_KEYS: Final[tuple[str, ...]] = (
    *GROUP_BEHAVIOR_DEVICE_KEYS,
    *GROUP_DISPLAY_DEVICE_KEYS,
    *GROUP_INTERFACE_DEVICE_KEYS,
)

BATCH_ALL_DEVICE_KEYS: Final[frozenset[str]] = frozenset(
    (
        *GROUP_ALL_DEVICE_KEYS,
        CONF_NATIVE_BLE_TRACKING,
        CONF_BLE_AUTO_SWITCH,
        CONF_SYNC_DEVICE_AREA,
        CONF_AREA_FOLLOW_DWELL_S,
        CONF_AREA_HANDOFF,
        *(
            s.key
            for s in DEVICE_PREF_SPECS
            if s.section != "developer"
            and (s.domain != "text" or s.key == "world_clocks")
        ),
    )
)

_BUILTIN_GROUPS_BY_ID: Final[dict[str, dict[str, Any]]] = {
    g["id"]: g for g in DEFAULT_DEVICE_GROUPS
}


def coordinator_supports_pref(coordinator: Any, spec: DevicePrefSpec) -> bool:
    """Return True when `coordinator`'s hardware supports preference `spec`."""
    if getattr(coordinator, "is_ble_tag", False):
        return False
    checks = _CAPABILITY_ATTRS.get(spec.capability)
    if checks is None:
        return True
    return all(bool(getattr(coordinator, attr, dflt)) for attr, dflt in checks)


def active_group_keys(group: Mapping[str, Any]) -> tuple[str, ...]:
    """Return the baseline keys actively enforced by `group` based on its scope flags."""
    keys: list[str] = list(GROUP_BEHAVIOR_DEVICE_KEYS)
    if bool(group.get("include_display", False)):
        keys.extend(GROUP_DISPLAY_DEVICE_KEYS)
    if bool(group.get("include_interface", False)):
        keys.extend(GROUP_INTERFACE_DEVICE_KEYS)
    return tuple(keys)


def coordinator_supports_group_key(coordinator: Any, key: str) -> bool:
    """Return True when `coordinator`'s hardware supports group/batch setting `key`."""
    if getattr(coordinator, "is_ble_tag", False):
        return False
    if key in (CONF_SYNC_DEVICE_AREA, CONF_AREA_FOLLOW_DWELL_S) and not bool(
        getattr(coordinator, "is_roaming_device", True)
    ):
        return False
    spec = DEVICE_PREF_SPEC_MAP.get(key)
    return coordinator_supports_pref(coordinator, spec) if spec is not None else True


def default_group_baseline_config(
    *, include_display: bool = False, include_interface: bool = False
) -> dict[str, Any]:
    """Return the canonical baseline dictionary for a Device Group."""
    base: dict[str, Any] = {}
    for spec in DEVICE_PREF_SPECS:
        if spec.group_tier == "behavior":
            base[spec.key] = spec.default
    if include_display:
        base.update(
            {
                CONF_WALLPAPER_MODE: DEFAULT_WALLPAPER_MODE,
                CONF_WALLPAPER_SOURCE: "",
                CONF_WALLPAPER_COLLECTION: DEFAULT_WALLPAPER_COLLECTION,
                CONF_WALLPAPER_CYCLE_MINUTES: DEFAULT_WALLPAPER_CYCLE_MINUTES,
                CONF_SCREENSAVER_PHOTO_MODE: DEFAULT_SCREENSAVER_PHOTO_MODE,
                CONF_SCREENSAVER_PHOTO_SOURCE: "",
                CONF_SCREENSAVER_PHOTO_COLLECTION: DEFAULT_SCREENSAVER_PHOTO_COLLECTION,
                CONF_SCREENSAVER_CYCLE_MINUTES: DEFAULT_SCREENSAVER_CYCLE_MINUTES,
                CONF_SCREENSAVER_SHUFFLE: DEFAULT_SCREENSAVER_SHUFFLE,
                CONF_SCREENSAVER_CAMERA_ENTITY: "",
                CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: [],
                CONF_DEVICE_CUSTOM_COLOR: "#3898FF",
            }
        )
        for spec in DEVICE_PREF_SPECS:
            if spec.group_tier == "display":
                base[spec.key] = spec.default
    if include_interface:
        base.update(
            {
                CONF_DOCK_ITEMS: default_dock_items(),
                CONF_PINNED_ITEMS: [],
                CONF_PINNED_PAGE_TITLES: {},
                CONF_AREA_CATEGORIES: DEFAULT_AREA_CATEGORIES,
                CONF_HOME_CATEGORIES: DEFAULT_HOME_CATEGORIES,
                CONF_BROADCAST_SPEAKER_ENTITIES: [],
                CONF_CAMERA_VISIBLE_ENTITIES: [],
                CONF_CAMERA_CAROUSEL_ENTITIES: [],
                CONF_CAMERA_PINNED_ENTITY: "",
                CONF_TOOLS_ITEMS: DEFAULT_TOOLS_ITEMS,
                CONF_GAMES_ITEMS: DEFAULT_GAMES_ITEMS,
                CONF_ACTIVITY_CARD: DEFAULT_ACTIVITY_CARD,
                CONF_ACTIVITY_SOURCES: DEFAULT_ACTIVITY_SOURCES,
                CONF_DEVICE_REMOTE_GROUP: DEFAULT_DEVICE_REMOTE_GROUP,
                CONF_SECURITY_PIN_POLICY: "auto",
            }
        )
        for spec in DEVICE_PREF_SPECS:
            if spec.group_tier == "interface":
                base[spec.key] = spec.default
    return base


def _safe_norm_csv(raw: object, norm_fn: Any, fallback: str) -> str:
    try:
        return str(norm_fn(raw))
    except ValueError:
        return fallback


def _dedup_prefixed_list(raw: object, prefix: str, limit: int) -> list[str]:
    if not isinstance(raw, (list, tuple)):
        return []
    out: list[str] = []
    for item in raw:
        ent = str(item or "").strip()
        if ent.startswith(prefix) and ent not in out:
            out.append(ent)
    return out[:limit]


_PHOTO_POOL_MODES: Final[frozenset[str]] = frozenset(
    {"off", "single", "collection", "custom"}
)

_CSV_KEY_NORMS: Final[dict[str, tuple[Any, str]]] = {
    CONF_AREA_CATEGORIES: (normalize_area_categories, DEFAULT_AREA_CATEGORIES),
    CONF_HOME_CATEGORIES: (normalize_home_categories, DEFAULT_HOME_CATEGORIES),
    CONF_TOOLS_ITEMS: (normalize_tools_items, DEFAULT_TOOLS_ITEMS),
    CONF_GAMES_ITEMS: (normalize_games_items, DEFAULT_GAMES_ITEMS),
    CONF_ACTIVITY_SOURCES: (normalize_activity_sources, DEFAULT_ACTIVITY_SOURCES),
}

_ENTITY_LIST_KEY_SPECS: Final[dict[str, tuple[str, int]]] = {
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: ("camera.", MAX_SCREENSAVER_CAMERA_GRID),
    CONF_BROADCAST_SPEAKER_ENTITIES: ("media_player.", _MAX_BROADCAST_SPKS),
    CONF_CAMERA_VISIBLE_ENTITIES: ("camera.", _MAX_CAM_LIST),
    CONF_CAMERA_CAROUSEL_ENTITIES: ("camera.", _MAX_CAM_LIST),
}

_SINGLE_CAMERA_KEYS: Final[frozenset[str]] = frozenset(
    {CONF_SCREENSAVER_CAMERA_ENTITY, CONF_CAMERA_PINNED_ENTITY}
)

_STR_DEFAULT_KEYS: Final[dict[str, str]] = {
    CONF_WALLPAPER_SOURCE: "",
    CONF_SCREENSAVER_PHOTO_SOURCE: "",
    CONF_WALLPAPER_COLLECTION: DEFAULT_WALLPAPER_COLLECTION,
    CONF_SCREENSAVER_PHOTO_COLLECTION: DEFAULT_SCREENSAVER_PHOTO_COLLECTION,
    CONF_DEVICE_REMOTE_GROUP: DEFAULT_DEVICE_REMOTE_GROUP,
}

_SHORTCUT_NORMALIZERS: Final[dict[str, Any]] = {
    CONF_DOCK_ITEMS: normalize_dock_items,
    CONF_PINNED_ITEMS: normalize_pinned_items,
    CONF_PINNED_PAGE_TITLES: normalize_pinned_page_titles,
}


def resolve_behavior_key_value(data: Mapping[str, Any], key: str) -> Any:
    """Resolve the effective normalized value for any group/batch `key` via `protocol_specs`."""
    if key in DEVICE_PREF_SPEC_MAP:
        return resolve_device_pref_value(data, key)
    if key in _SHORTCUT_NORMALIZERS:
        return _SHORTCUT_NORMALIZERS[key](data.get(key), strict=False)
    if key in _CSV_KEY_NORMS:
        norm_fn, fallback = _CSV_KEY_NORMS[key]
        return _safe_norm_csv(data.get(key, fallback), norm_fn, fallback)
    if key in _ENTITY_LIST_KEY_SPECS:
        prefix, limit = _ENTITY_LIST_KEY_SPECS[key]
        return _dedup_prefixed_list(data.get(key), prefix, limit)
    if key in _SINGLE_CAMERA_KEYS:
        raw_cam = str(data.get(key) or "").strip()
        return raw_cam if raw_cam.startswith("camera.") else ""
    if key in _STR_DEFAULT_KEYS:
        dflt_s = _STR_DEFAULT_KEYS[key]
        return str(data.get(key, dflt_s) or dflt_s).strip()
    if key in (CONF_WALLPAPER_MODE, CONF_SCREENSAVER_PHOTO_MODE):
        dflt_m = (
            DEFAULT_WALLPAPER_MODE
            if key == CONF_WALLPAPER_MODE
            else DEFAULT_SCREENSAVER_PHOTO_MODE
        )
        raw_m = str(data.get(key) or "").strip().lower()
        return raw_m if raw_m in _PHOTO_POOL_MODES else dflt_m
    if key in (CONF_WALLPAPER_CYCLE_MINUTES, CONF_SCREENSAVER_CYCLE_MINUTES):
        is_wp = key == CONF_WALLPAPER_CYCLE_MINUTES
        dflt_c = DEFAULT_WALLPAPER_CYCLE_MINUTES if is_wp else DEFAULT_SCREENSAVER_CYCLE_MINUTES
        fallback_bad = 0 if is_wp else DEFAULT_SCREENSAVER_CYCLE_MINUTES
        return max(0, parse_int(data.get(key, dflt_c), fallback_bad))
    if key in (CONF_SCREENSAVER_SHUFFLE, CONF_ACTIVITY_CARD):
        dflt_b = DEFAULT_SCREENSAVER_SHUFFLE if key == CONF_SCREENSAVER_SHUFFLE else DEFAULT_ACTIVITY_CARD
        return parse_bool(data.get(key, dflt_b), dflt_b)
    if key in (CONF_NATIVE_BLE_TRACKING, CONF_SYNC_DEVICE_AREA, CONF_AREA_HANDOFF):
        return bool(data.get(key, False))
    if key == CONF_BLE_AUTO_SWITCH:
        return bool(data.get(CONF_BLE_AUTO_SWITCH, bool(data.get(CONF_NATIVE_BLE_TRACKING, False))))
    if key == CONF_AREA_FOLLOW_DWELL_S:
        return max(_DWELL_MIN_S, min(_DWELL_MAX_S, parse_int(data.get(key, 10), 10)))
    if key == CONF_DEVICE_CUSTOM_COLOR:
        raw_c = str(data.get(key) or "").strip().upper()
        return raw_c if HEX_RGB_RE.fullmatch(raw_c) else "#3898FF"
    if key == CONF_SECURITY_PIN_POLICY:
        pol = str(data.get(key) or "auto").strip().lower()
        return pol if pol in SECURITY_PIN_POLICIES else "auto"
    return data.get(key)


def _same_control_val(a: Any, b: Any) -> bool:
    """Compare two control values, treating structured lists, numeric strings, and booleans consistently."""
    if isinstance(a, (list, dict)) or isinstance(b, (list, dict)):
        return bool(a == b)
    sa, sb = str(a).strip(), str(b).strip()
    if sa == sb:
        return True
    if sa.lower() in ("on", "true", "1") and sb.lower() in ("on", "true", "1"):
        return True
    if sa.lower() in ("off", "false", "0") and sb.lower() in ("off", "false", "0"):
        return True
    try:
        return abs(float(sa) - float(sb)) < _FLOAT_EPSILON
    except (ValueError, TypeError):
        return False


def _normalize_group_config_value(key: str, val: Any) -> Any:
    """Normalize any stored group `device_config[key]` entry via canonical `resolve_behavior_key_value`."""
    return resolve_behavior_key_value({key: val}, key)


def _normalize_group_entry(raw: Mapping[str, Any] | dict[str, Any]) -> dict[str, Any]:
    """Normalize a single Device Group entry onto a complete baseline dictionary."""
    gid = str(raw.get("id") or "").strip()
    builtin_def = _BUILTIN_GROUPS_BY_ID.get(gid)
    include_display = bool(
        raw.get("include_display", builtin_def.get("include_display", False) if builtin_def else False)
    )
    include_interface = bool(
        raw.get("include_interface", builtin_def.get("include_interface", False) if builtin_def else False)
    )
    base_dev = default_group_baseline_config(
        include_display=include_display, include_interface=include_interface
    )
    if builtin_def and isinstance(builtin_def.get("device_config"), dict):
        base_dev.update(builtin_def["device_config"])
    if isinstance(raw.get("device_config"), dict):
        for k, v in raw["device_config"].items():
            if k in GROUP_ALL_DEVICE_KEYS and v is not None:
                base_dev[k] = _normalize_group_config_value(k, v)
    return {
        "id": gid,
        "name": str((builtin_def["name"] if builtin_def else raw.get("name")) or gid),
        "description": str((builtin_def["description"] if builtin_def else raw.get("description")) or ""),
        "builtin": gid in _BUILTIN_GROUPS_BY_ID,
        "include_display": include_display,
        "include_interface": include_interface,
        "device_config": base_dev,
    }


def reset_builtin_group_entry(group_id: str) -> dict[str, Any] | None:
    """Return a freshly normalized default baseline for built-in `group_id`, or `None` if custom."""
    bdef = _BUILTIN_GROUPS_BY_ID.get(str(group_id or "").strip())
    return _normalize_group_entry(bdef) if bdef is not None else None


_DEFAULT_NORMALIZED_GROUPS: Final[list[dict[str, Any]]] = [
    _normalize_group_entry(g) for g in DEFAULT_DEVICE_GROUPS
]


def get_device_groups_readonly(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return cached normalized Device Groups for read-only callers without `deepcopy`."""
    global_cfg = peek_global_config(hass)
    raw_groups = global_cfg.get(CONF_DEVICE_GROUPS)
    if not isinstance(raw_groups, list) or not raw_groups:
        return _DEFAULT_NORMALIZED_GROUPS

    rev = get_system_config_rev(hass)
    cfg_id = id(global_cfg)
    raw_len = len(raw_groups)
    domain_data = get_domain_data(hass)
    cached = domain_data.device_groups_cache
    if (
        cached is not None
        and cached[0] == cfg_id
        and cached[1] == rev
        and cached[2] is raw_groups
        and cached[3] == raw_len
    ):
        return cached[4]

    by_id: dict[str, dict[str, Any]] = {}
    custom_order: list[str] = []
    for item in raw_groups:
        if not isinstance(item, dict):
            continue
        gid = str(item.get("id") or "").strip()
        if not gid or gid == DEFAULT_DEVICE_GROUP:
            continue
        if item.get("builtin") is True and gid not in _BUILTIN_GROUPS_BY_ID:
            continue
        by_id[gid] = _normalize_group_entry(item)
        if gid not in _BUILTIN_GROUPS_BY_ID and gid not in custom_order:
            custom_order.append(gid)

    out = [
        by_id.get(bdef["id"]) or _normalize_group_entry(bdef)
        for bdef in DEFAULT_DEVICE_GROUPS
    ]
    out.extend(by_id[cid] for cid in custom_order)
    domain_data.device_groups_cache = (cfg_id, rev, raw_groups, raw_len, out)
    return out


def get_device_groups(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return a mutable normalized copy of named Device Groups from Global System Config."""
    return copy.deepcopy(get_device_groups_readonly(hass))


def _matches_enforced_keys(
    coordinator: Any,
    dev_data: Mapping[str, Any],
    base_dev: Mapping[str, Any],
    enforced_keys: Iterable[str],
    *,
    use_runtime_wp: bool,
) -> bool:
    for k in enforced_keys:
        if (
            k in GROUP_DRIFT_EXEMPT_KEYS
            or k not in base_dev
            or base_dev[k] is None
            or not coordinator_supports_group_key(coordinator, k)
        ):
            continue
        want_v = base_dev[k]
        cur_v = resolve_behavior_key_value(dev_data, k)
        if k == CONF_WALLPAPER_SOURCE and use_runtime_wp:
            vis = getattr(coordinator, "visuals", coordinator)
            cur_v = str(getattr(vis, "configured_wallpaper_source", cur_v) or "").strip()
        if isinstance(want_v, bool):
            if bool(cur_v) != want_v:
                return False
        elif not _same_control_val(cur_v, want_v):
            return False
    return True


def device_matches_group_baseline(
    hass: HomeAssistant,
    coordinator: Any,
    groups: list[dict[str, Any]] | None = None,
    *,
    group_id: str | None = None,
    candidate_data: Mapping[str, Any] | None = None,
) -> bool:
    """Return True when `coordinator` (or `candidate_data`) matches all active keys of `group_id`."""
    if getattr(coordinator, "is_ble_tag", False):
        return False
    dev_data: Mapping[str, Any] = (
        candidate_data
        if candidate_data is not None
        else (getattr(coordinator, "device_data", {}) or {})
    )
    grp_id = str(
        group_id
        if group_id is not None
        else (dev_data.get("device_group") or DEFAULT_DEVICE_GROUP)
    ).strip()
    if not grp_id or grp_id == DEFAULT_DEVICE_GROUP:
        return False
    group_list = groups if groups is not None else get_device_groups_readonly(hass)
    grp = next((g for g in group_list if g.get("id") == grp_id), None)
    base_dev = (grp.get("device_config") or {}) if grp is not None else {}
    if not base_dev or grp is None:
        return False
    return _matches_enforced_keys(
        coordinator,
        dev_data,
        base_dev,
        active_group_keys(grp),
        use_runtime_wp=candidate_data is None,
    )


def resolve_effective_device_group(
    hass: HomeAssistant,
    coordinator: Any,
    groups: list[dict[str, Any]] | None = None,
    *,
    candidate_data: Mapping[str, Any] | None = None,
) -> str:
    """Return the Device's effective group ID, switching to `'custom'` if unknown or diverged."""
    if getattr(coordinator, "is_ble_tag", False):
        return ""
    dev_data: Mapping[str, Any] = (
        candidate_data
        if candidate_data is not None
        else (getattr(coordinator, "device_data", {}) or {})
    )
    raw_grp = str(dev_data.get("device_group") or DEFAULT_DEVICE_GROUP).strip()
    if not raw_grp or raw_grp == DEFAULT_DEVICE_GROUP:
        return DEFAULT_DEVICE_GROUP
    group_list = groups if groups is not None else get_device_groups_readonly(hass)
    if not device_matches_group_baseline(
        hass, coordinator, group_list, group_id=raw_grp, candidate_data=dev_data
    ):
        return DEFAULT_DEVICE_GROUP
    return raw_grp


def seed_group_baseline_from_coordinator(
    group: dict[str, Any],
    coordinator: Any,
    *,
    only_keys: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Capture a Device's settings into `group` as its baseline (all supported keys or `only_keys`)."""
    dev_cfg = default_group_baseline_config(
        include_display=bool(group.get("include_display", False)),
        include_interface=bool(group.get("include_interface", False)),
    )
    if isinstance(existing_cfg := group.get("device_config"), dict):
        for k, v in existing_cfg.items():
            if k in GROUP_ALL_DEVICE_KEYS and v is not None:
                dev_cfg[k] = _normalize_group_config_value(k, v)
    dev_data = getattr(coordinator, "device_data", {}) or {}
    keys_to_copy = (
        tuple(k for k in only_keys if k in GROUP_ALL_DEVICE_KEYS)
        if only_keys is not None
        else active_group_keys(group)
    )
    for k in keys_to_copy:
        if not coordinator_supports_group_key(coordinator, k):
            continue
        if k == CONF_WALLPAPER_SOURCE:
            vis = getattr(coordinator, "visuals", coordinator)
            dev_cfg[k] = str(
                getattr(vis, "configured_wallpaper_source", resolve_behavior_key_value(dev_data, k))
                or ""
            ).strip()
        elif k == CONF_DEVICE_CUSTOM_COLOR:
            prefs = getattr(coordinator, "prefs", coordinator)
            dev_cfg[k] = str(
                getattr(prefs, "device_custom_color", resolve_behavior_key_value(dev_data, k))
                or "#3898FF"
            ).strip().upper()
        else:
            dev_cfg[k] = resolve_behavior_key_value(dev_data, k)
    group["device_config"] = dev_cfg
    return group


def _collect_coordinator_group_updates(
    coord: Any,
    cur_data: Mapping[str, Any],
    dev_cfg: Mapping[str, Any],
    enforced_keys: Iterable[str],
) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    for k in enforced_keys:
        if k not in dev_cfg or dev_cfg[k] is None or not coordinator_supports_group_key(coord, k):
            continue
        want_v = dev_cfg[k]
        cur_v = resolve_behavior_key_value(cur_data, k)
        if k == CONF_WALLPAPER_SOURCE:
            vis = getattr(coord, "visuals", coord)
            cur_v = str(getattr(vis, "configured_wallpaper_source", cur_v) or "").strip()
        if not _same_control_val(cur_v, want_v) or k not in cur_data:
            updates[k] = want_v
    return updates


def _apply_wallpaper_override_and_timers(coord: Any, merged: Mapping[str, Any], *, wp_override: bool) -> None:
    if wp_override:
        wp_val = str(merged.get(CONF_WALLPAPER_SOURCE) or "").strip()
        coord.visuals.current_wallpaper = wp_val
        coord.visuals.set_configured_wallpaper_source(wp_val)


async def _async_apply_group_to_single_coord_locked(
    coord: Any,
    grp_id: str,
    dev_cfg: Mapping[str, Any],
    enforced_keys: tuple[str, ...],
) -> int:
    cur_data: dict[str, Any] = dict(coord.device_data)
    updates = _collect_coordinator_group_updates(coord, cur_data, dev_cfg, enforced_keys)
    if updates:
        cleaned = clean_device_settings(
            updates,
            current=cur_data,
            supports_hw_jpeg=bool(getattr(coord, "supports_hw_jpeg", False)),
        )
        if not cleaned:
            raise ValueError("Group baseline contained no valid device settings")
    else:
        cleaned = {}

    merged = {**cur_data, **cleaned}
    if grp_id and grp_id != DEFAULT_DEVICE_GROUP:
        merged["device_group"] = grp_id
    wp_override = CONF_WALLPAPER_SOURCE in cleaned
    applied_count = 0
    if merged != cur_data or wp_override:
        _apply_wallpaper_override_and_timers(coord, merged, wp_override=wp_override)
        coord.update_device_config(merged, preserve_group=True)
        await coord.async_apply_options()
        applied_count = len(cleaned)
        coord.async_update_listeners()
    return applied_count


async def _async_apply_group_to_single_coord(
    coord: Any,
    grp_id: str,
    dev_cfg: Mapping[str, Any],
    enforced_keys: tuple[str, ...],
) -> int:
    lock = getattr(coord, "config_lock", None)
    if lock is not None:
        async with lock:
            return await _async_apply_group_to_single_coord_locked(
                coord, grp_id, dev_cfg, enforced_keys
            )
    return await _async_apply_group_to_single_coord_locked(
        coord, grp_id, dev_cfg, enforced_keys
    )


async def async_apply_group_baseline_to_coordinators(
    group: dict[str, Any],
    targets: list[Any],
) -> dict[str, int]:
    """Apply a Device Group's active baseline concurrently across target coordinators."""
    dev_cfg = group.get("device_config") or {}
    grp_id = str(group.get("id") or "").strip()
    enforced_keys = active_group_keys(group)
    eligible = [c for c in targets if not getattr(c, "is_ble_tag", False)]
    if not eligible:
        return {"updated_devices": 0, "updated_controls": 0}
    if len(eligible) == 1:
        counts = [
            await _async_apply_group_to_single_coord(
                eligible[0], grp_id, dev_cfg, enforced_keys
            )
        ]
    else:
        counts = list(
            await asyncio.gather(
                *(
                    _async_apply_group_to_single_coord(
                        coord, grp_id, dev_cfg, enforced_keys
                    )
                    for coord in eligible
                )
            )
        )
    return {"updated_devices": len(eligible), "updated_controls": sum(counts)}


def detect_hardware_defaults(
    hass: HomeAssistant,
    dev: dr.DeviceEntry | None,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Auto-detect group, area, and roaming BLE capability from the device's hardware manifest."""
    dev_id = dev.id if dev is not None else None
    eff_manifest = (
        normalize_hardware_manifest(manifest)
        if manifest is not None
        else peek_unbound_hello_manifest(hass, dev_id)
    )
    esp_area = str(dev.area_id or "").strip() if dev is not None else ""
    return compute_hardware_defaults(
        eff_manifest,
        esp_area_id=esp_area,
    )


def device_option_defaults(
    hass: HomeAssistant,
    dev: dr.DeviceEntry | None,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the fresh-onboarding option defaults for a bound ESPHome device."""
    dev_id = dev.id if dev is not None else None
    hw_defaults = detect_hardware_defaults(hass, dev, manifest)
    grp_id = str(hw_defaults.get(CONF_DEVICE_GROUP) or DEFAULT_DEVICE_GROUP)
    matched_grp = (
        None
        if grp_id in ("", DEFAULT_DEVICE_GROUP)
        else next(
            (g for g in get_device_groups_readonly(hass) if g.get("id") == grp_id),
            None,
        )
    )
    enforced_keys = active_group_keys(matched_grp) if matched_grp is not None else ()
    default_spk = (
        find_device_entity_by_suffix(
            hass, dev_id, "media_player", ("", "_music", "_media_player")
        )
        or ""
    )
    discovered_ma = discover_ma_player_for_device(hass, dev_id) if dev_id else None
    return merge_device_option_defaults(
        hw_defaults,
        matched_grp,
        enforced_keys,
        default_speaker=default_spk,
        ma_player_entity=discovered_ma,
    )


def reset_flags_error(
    device_settings: bool, latter_options: bool, *, is_ble_tag: bool
) -> str | None:
    """Return the translation key of the reason a reset request is invalid, or `None` if valid."""
    if not device_settings and not latter_options:
        return "reset_nothing_selected"
    if device_settings and is_ble_tag:
        return "reset_ble_tag_has_no_device_settings"
    return None


def reset_subentry_data(
    current: Mapping[str, Any],
    defaults: Mapping[str, Any],
    identity_keys: tuple[str, ...],
) -> dict[str, Any]:
    """Return the subentry data after a reset: defaults plus the identity keys from `current`."""
    out = {k: v for k, v in defaults.items() if k not in identity_keys}
    for key in identity_keys:
        if key in current:
            out[key] = current[key]
    return out


class DeviceResetConflictError(ValueError):
    """Raised when `expected_rev` mismatches the live Device revision under `config_lock`."""


async def async_reset_device(
    hass: HomeAssistant,
    coordinator: LatterCoordinator,
    *,
    device_settings: bool = True,
    latter_options: bool = True,
    expected_rev: int | None = None,
) -> None:
    """Reset a Latter Device's on-device NVS preferences and/or Home Assistant Latter options."""
    error_key = reset_flags_error(
        device_settings, latter_options, is_ble_tag=coordinator.is_ble_tag
    )
    if error_key is not None:
        raise ServiceValidationError(
            _FLAG_ERRORS[error_key],
            translation_domain=DOMAIN,
            translation_key=error_key,
        )

    reset_action: str | None = None
    if device_settings:
        reset_action = esphome_service(
            hass, coordinator.esphome_device_id, "latter_factory_reset"
        )
        if reset_action is None:
            raise ServiceValidationError(
                f"{coordinator.device_title} doesn't offer Reset to defaults. Update its firmware "
                f"to Latter Protocol rev {FACTORY_RESET_MIN_PROTOCOL_REV} or later.",
                translation_domain=DOMAIN,
                translation_key="factory_reset_unsupported",
                translation_placeholders={
                    "device": coordinator.device_title,
                    "proto_rev": str(FACTORY_RESET_MIN_PROTOCOL_REV),
                },
            )

    async with coordinator.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != coordinator.prefs.device_config_rev
        ):
            raise DeviceResetConflictError(
                "Settings changed in another session; refreshed latest state."
            )
        if latter_options:

            def _build_reset_data(current: dict[str, Any]) -> dict[str, Any]:
                if coordinator.is_ble_tag:
                    defaults = ble_tag_option_defaults(
                        coordinator.device_slug,
                        str(current.get(CONF_BLE_TARGET_ADDRESS) or ""),
                    )
                    identity_keys = BLE_TAG_IDENTITY_KEYS
                else:
                    defaults = device_option_defaults(
                        hass,
                        get_bound_esphome_device(hass, coordinator.esphome_device_id),
                        coordinator.hardware_manifest,
                    )
                    identity_keys = DEVICE_IDENTITY_KEYS
                return reset_subentry_data(current, defaults, identity_keys)

            await coordinator.prefs.async_mutate_device_config_locked(
                _build_reset_data, apply_options=True
            )
            _LOGGER.info(
                "Reset the Latter options of '%s' to defaults",
                coordinator.device_slug,
            )
        elif device_settings and not coordinator.is_ble_tag:

            def _strip_device_prefs(
                current: dict[str, Any],
            ) -> dict[str, Any] | None:
                stripped = {
                    k: v for k, v in current.items() if k not in DEVICE_PREF_KEYS
                }
                return stripped if stripped != current else None

            if await coordinator.prefs.async_mutate_device_config_locked(
                _strip_device_prefs
            ):
                coordinator.async_notify_listeners()

    if reset_action is not None:
        try:
            await hass.services.async_call("esphome", reset_action, {}, blocking=True)
        except HomeAssistantError as err:
            raise HomeAssistantError(
                f"{coordinator.device_title} didn't accept Reset to defaults: {err}",
                translation_domain=DOMAIN,
                translation_key="factory_reset_failed",
                translation_placeholders={
                    "device": coordinator.device_title,
                    "error": str(err),
                },
            ) from err
        _LOGGER.info(
            "Sent latter_factory_reset to '%s'; the device erases its saved settings and restarts",
            coordinator.device_slug,
        )
