"""Typed Device & System configuration option resolution helpers for `CoordinatorPrefs`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from ..const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_ALARM_ENTITIES,
    CONF_AREA_CATEGORIES,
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
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_DOCK_ITEMS,
    CONF_DOORBELL_REPLY_PHRASES,
    CONF_GAMES_ITEMS,
    CONF_GARAGE_ENTITIES,
    CONF_HOME_CATEGORIES,
    CONF_LOCK_ENTITIES,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_REMOTE_GROUPS,
    CONF_REMOTES_LIST,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_THERMOSTAT_ENTITIES,
    CONF_TOOLS_ITEMS,
    CONF_VACUUM_ENTITIES,
    CONF_VOLUME_OVERRIDES,
    CONF_WEATHER_ENTITY,
    DEFAULT_ACTIVITY_CARD,
    DEFAULT_ACTIVITY_SOURCES,
    DEFAULT_AREA_CATEGORIES,
    DEFAULT_BROADCAST_PHRASES,
    DEFAULT_DEVICE_REMOTE_GROUP,
    DEFAULT_DOORBELL_REPLY_PHRASES,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES,
    DEFAULT_SECURITY_PIN_POLICY,
    DEFAULT_TOOLS_ITEMS,
)
from ..hub_registry import peek_global_config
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
)
from ..protocol_policy import (
    effective_security_pin_policy,
    normalize_security_pin_policy,
)
from ..protocol_specs import (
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
)
from .hello_manifest import _dedup_scoped_ids

if TYPE_CHECKING:
    from .core import LatterCoordinator

_HEX_COLOR_LEN: Final = 7
_SYSTEM_CAMERAS_MAX: Final = int(STUDIO_LIMITS["system_cameras_max"])
_SYSTEM_REMOTES_MAX: Final = int(STUDIO_LIMITS["system_remotes_max"])
_REMOTE_GROUPS_MAX: Final = int(STUDIO_LIMITS["remote_groups_max"])
_VOLUME_OVERRIDES_MAX: Final = int(STUDIO_LIMITS["volume_overrides_max"])
_BROADCAST_SPEAKERS_MAX: Final = int(STUDIO_LIMITS["broadcast_speakers_max"])
_SCREENSAVER_GRID_MAX: Final = PROTOCOL_LIMITS["screensaver_camera_grid_max"]


def resolve_dock_items(coord: LatterCoordinator) -> list[Any]:
    return list(
        normalize_dock_items(
            coord.live_subentry_data().get(CONF_DOCK_ITEMS), strict=False
        )
    )


def resolve_pinned_items(coord: LatterCoordinator) -> list[Any]:
    return list(
        normalize_pinned_items(
            coord.live_subentry_data().get(CONF_PINNED_ITEMS), strict=False
        )
    )


def resolve_pinned_page_titles(coord: LatterCoordinator) -> dict[str, str]:
    return normalize_pinned_page_titles(
        coord.live_subentry_data().get(CONF_PINNED_PAGE_TITLES), strict=False
    )


def resolve_area_categories_csv(coord: LatterCoordinator) -> str:
    try:
        return normalize_area_categories(
            coord.get_opt(CONF_AREA_CATEGORIES, DEFAULT_AREA_CATEGORIES)
        )
    except ValueError:
        return DEFAULT_AREA_CATEGORIES


def resolve_home_categories_csv(coord: LatterCoordinator) -> str:
    try:
        return normalize_home_categories(
            coord.get_opt(CONF_HOME_CATEGORIES, DEFAULT_HOME_CATEGORIES)
        )
    except ValueError:
        return DEFAULT_HOME_CATEGORIES


def resolve_tools_items_csv(coord: LatterCoordinator) -> str:
    try:
        return normalize_tools_items(
            coord.get_opt(CONF_TOOLS_ITEMS, DEFAULT_TOOLS_ITEMS)
        )
    except ValueError:
        return DEFAULT_TOOLS_ITEMS


def resolve_games_items_csv(coord: LatterCoordinator) -> str:
    try:
        return normalize_games_items(
            coord.get_opt(CONF_GAMES_ITEMS, DEFAULT_GAMES_ITEMS)
        )
    except ValueError:
        return DEFAULT_GAMES_ITEMS


def resolve_activity_card_enabled(coord: LatterCoordinator) -> bool:
    return bool(coord.get_opt(CONF_ACTIVITY_CARD, DEFAULT_ACTIVITY_CARD))


def resolve_activity_sources_csv(coord: LatterCoordinator) -> str:
    try:
        return normalize_activity_sources(
            coord.get_opt(CONF_ACTIVITY_SOURCES, DEFAULT_ACTIVITY_SOURCES)
        )
    except ValueError:
        return DEFAULT_ACTIVITY_SOURCES


def resolve_custom_colors(coord: LatterCoordinator) -> list[dict[str, str]]:
    val = coord.get_opt(CONF_CUSTOM_COLORS, [])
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


def resolve_device_custom_color(coord: LatterCoordinator) -> str:
    raw = str(coord.get_opt(CONF_DEVICE_CUSTOM_COLOR, "") or "").strip().upper()
    if raw.startswith("#") and len(raw) == _HEX_COLOR_LEN:
        return raw
    colors = resolve_custom_colors(coord)
    return colors[0]["hex"] if colors else "#3898FF"


def resolve_weather_entity(coord: LatterCoordinator) -> str | None:
    val = coord.get_opt(CONF_WEATHER_ENTITY)
    return str(val) if val else None


def resolve_alarm_entities(coord: LatterCoordinator) -> list[str]:
    raw_list = coord.get_opt(CONF_ALARM_ENTITIES)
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


def resolve_camera_entities(coord: LatterCoordinator) -> list[str]:
    raw_list = coord.get_opt(CONF_CAMERA_ENTITIES)
    return (
        [
            str(x).strip()
            for x in raw_list[:_SYSTEM_CAMERAS_MAX]
            if str(x or "").strip()
        ]
        if isinstance(raw_list, list)
        else []
    )


def resolve_camera_configs(coord: LatterCoordinator) -> dict[str, dict[str, Any]]:
    raw = coord.get_opt(CONF_CAMERA_CONFIGS)
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for cam_id, entry in raw.items():
        cid = str(cam_id or "").strip()
        if cid.startswith("camera.") and isinstance(entry, dict):
            out[cid] = dict(entry)
    return out


def resolve_configured_camera_visible_entities(coord: LatterCoordinator) -> list[str]:
    return _dedup_scoped_ids(
        coord.live_subentry_data().get(CONF_CAMERA_VISIBLE_ENTITIES),
        set(resolve_camera_entities(coord)),
        CAMERAS_MAX_RECORDS,
    )


def resolve_visible_camera_entities(coord: LatterCoordinator) -> list[str]:
    configured = resolve_configured_camera_visible_entities(coord)
    return (
        configured
        if configured
        else resolve_camera_entities(coord)[:CAMERAS_MAX_RECORDS]
    )


def resolve_configured_camera_carousel_entities(coord: LatterCoordinator) -> list[str]:
    return _dedup_scoped_ids(
        coord.live_subentry_data().get(CONF_CAMERA_CAROUSEL_ENTITIES),
        set(resolve_visible_camera_entities(coord)),
        CAMERAS_MAX_RECORDS,
    )


def resolve_configured_camera_pinned_entity(coord: LatterCoordinator) -> str:
    raw = str(
        coord.live_subentry_data().get(CONF_CAMERA_PINNED_ENTITY) or ""
    ).strip()
    return raw if raw and raw in resolve_visible_camera_entities(coord) else ""


def resolve_configured_screensaver_camera_entity(coord: LatterCoordinator) -> str:
    raw = str(
        coord.live_subentry_data().get(CONF_SCREENSAVER_CAMERA_ENTITY) or ""
    ).strip()
    return raw if raw and raw in resolve_visible_camera_entities(coord) else ""


def resolve_configured_screensaver_camera_grid_entities(
    coord: LatterCoordinator,
) -> list[str]:
    return _dedup_scoped_ids(
        coord.live_subentry_data().get(CONF_SCREENSAVER_CAMERA_GRID_ENTITIES),
        set(resolve_visible_camera_entities(coord)),
        _SCREENSAVER_GRID_MAX,
    )


def resolve_screensaver_cameras_wire(coord: LatterCoordinator) -> str:
    """Encode optional Camera View screensaver camera picks as '<single>|<grid_csv>'."""
    single = resolve_configured_screensaver_camera_entity(coord)
    grid = resolve_configured_screensaver_camera_grid_entities(coord)
    if not single and not grid:
        return ""
    return f"{single}|{','.join(grid)}"


def resolve_clean_entity_list_opt(
    coord: LatterCoordinator, key: str, prefix: str, limit: int
) -> list[str]:
    raw_list = coord.get_opt(key)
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


def resolve_system_broadcast_speakers(coord: LatterCoordinator) -> list[str]:
    return resolve_clean_entity_list_opt(
        coord, CONF_BROADCAST_SPEAKERS, "media_player.", _BROADCAST_SPEAKERS_MAX
    )


def resolve_configured_broadcast_speaker_entities(
    coord: LatterCoordinator,
) -> list[str]:
    return _dedup_scoped_ids(
        coord.live_subentry_data().get(CONF_BROADCAST_SPEAKER_ENTITIES),
        set(resolve_system_broadcast_speakers(coord)),
        _BROADCAST_SPEAKERS_MAX,
    )


def _resolve_global_phrase_list(
    coord: LatterCoordinator,
    conf_key: str,
    defaults: tuple[str, ...],
    max_len: int,
    max_records: int,
) -> list[str]:
    global_cfg = (
        peek_global_config(coord.hass) if coord.hass is not None else {}
    )
    if conf_key not in global_cfg:
        return list(defaults)
    raw = global_cfg.get(conf_key)
    if not isinstance(raw, (list, tuple)):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        clean = str(item or "").strip()[:max_len]
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out[:max_records]


def resolve_broadcast_phrases(coord: LatterCoordinator) -> list[str]:
    return _resolve_global_phrase_list(
        coord,
        CONF_BROADCAST_PHRASES,
        DEFAULT_BROADCAST_PHRASES,
        BROADCAST_PHRASE_MAX_LEN,
        BROADCAST_PHRASES_MAX_RECORDS,
    )


def resolve_doorbell_reply_phrases(coord: LatterCoordinator) -> list[str]:
    return _resolve_global_phrase_list(
        coord,
        CONF_DOORBELL_REPLY_PHRASES,
        DEFAULT_DOORBELL_REPLY_PHRASES,
        DOORBELL_REPLY_PHRASE_MAX_LEN,
        DOORBELL_REPLY_PHRASES_MAX_RECORDS,
    )


def resolve_thermostat_entities(coord: LatterCoordinator) -> list[str]:
    return resolve_clean_entity_list_opt(
        coord, CONF_THERMOSTAT_ENTITIES, "climate.", THERMOSTATS_MAX_RECORDS
    )


def resolve_lock_entities(coord: LatterCoordinator) -> list[str]:
    return resolve_clean_entity_list_opt(
        coord, CONF_LOCK_ENTITIES, "lock.", LOCKS_MAX_RECORDS
    )


def resolve_garage_entities(coord: LatterCoordinator) -> list[str]:
    return resolve_clean_entity_list_opt(
        coord, CONF_GARAGE_ENTITIES, "cover.", GARAGES_MAX_RECORDS
    )


def resolve_vacuum_entities(coord: LatterCoordinator) -> list[str]:
    return resolve_clean_entity_list_opt(
        coord, CONF_VACUUM_ENTITIES, "vacuum.", VACUUMS_MAX_RECORDS
    )


def resolve_configured_security_pin_policy(coord: LatterCoordinator) -> str:
    return normalize_security_pin_policy(
        coord.get_opt(CONF_SECURITY_PIN_POLICY, DEFAULT_SECURITY_PIN_POLICY)
    )


def resolve_effective_security_pin_policy(coord: LatterCoordinator) -> str:
    alarm_has_code = any(
        (alarm_st := coord.hass.states.get(eid)) is not None
        and bool(alarm_st.attributes.get("code_format"))
        for eid in resolve_alarm_entities(coord)
    )
    return effective_security_pin_policy(
        resolve_configured_security_pin_policy(coord),
        is_roaming=coord.is_roaming_device,
        alarm_has_code=alarm_has_code,
    )


def resolve_device_security_pin_hash(coord: LatterCoordinator) -> str | None:
    return (
        str(coord.live_subentry_data().get(CONF_SECURITY_PIN_HASH) or "").strip()
        or None
    )


def resolve_security_pin_hash(coord: LatterCoordinator) -> str | None:
    dev_hash = resolve_device_security_pin_hash(coord)
    if dev_hash:
        return dev_hash
    global_cfg = peek_global_config(coord.hass)
    return str(global_cfg.get(CONF_SECURITY_PIN_HASH) or "").strip() or None


def resolve_volume_overrides(coord: LatterCoordinator) -> dict[str, str]:
    raw_list = coord.get_opt(CONF_VOLUME_OVERRIDES)
    if not isinstance(raw_list, list):
        return {}
    return {
        str(it["speaker"]).strip(): str(it["target"]).strip()
        for it in raw_list[:_VOLUME_OVERRIDES_MAX]
        if isinstance(it, dict)
        and str(it.get("speaker") or "").strip()
        and str(it.get("target") or "").strip()
    }


def resolve_calendar_entities(coord: LatterCoordinator) -> list[str]:
    val = coord.get_opt(CONF_CALENDAR_ENTITIES, [])
    return list(val) if isinstance(val, (list, tuple)) else []


def resolve_remote_groups(coord: LatterCoordinator) -> list[dict[str, Any]]:
    raw = coord.get_opt(CONF_REMOTE_GROUPS, [])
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


def resolve_device_remote_group(coord: LatterCoordinator) -> str:
    return (
        str(
            coord.get_opt(
                CONF_DEVICE_REMOTE_GROUP, DEFAULT_DEVICE_REMOTE_GROUP
            )
            or DEFAULT_DEVICE_REMOTE_GROUP
        ).strip()
        or DEFAULT_DEVICE_REMOTE_GROUP
    )


def resolve_remote_entities_list(coord: LatterCoordinator) -> list[str]:
    raw_list = coord.get_opt(CONF_REMOTES_LIST)
    return (
        [
            str(x).strip()
            for x in raw_list[:_SYSTEM_REMOTES_MAX]
            if str(x or "").strip()
        ]
        if isinstance(raw_list, list)
        else []
    )
