"""Device configuration, preference convergence, option diffing, telemetry/timers, and `device_hello`."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import contextlib
import copy
from dataclasses import dataclass
from datetime import datetime, timedelta
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from ..areas.telemetry import bind_coordinator_area_listeners
from ..const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_ALARM_ENTITIES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_PINNED_ENTITIES,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_CATEGORY,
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
    CONF_LOCK_ENTITIES,
    CONF_PINNED_ITEMS,
    CONF_PINNED_PAGE_TITLES,
    CONF_REMOTE_GROUPS,
    CONF_REMOTES_LIST,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    CONF_SYSTEM_BLE_UUID,
    CONF_SYSTEM_CONFIG_REV,
    CONF_THEME_COLOR_HEX,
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
    DEFAULT_HOME_CATEGORIES,
    DEFAULT_SECURITY_PIN_POLICY,
)
from ..doorbell import bind_coordinator_doorbell_listener
from ..groups.device_groups import resolve_effective_device_group
from ..hub_registry import peek_domain_data, peek_global_config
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
    parse_dirty_prefs_records,
    parse_opt_bool,
)
from ..protocol_policy import (
    PinLockoutTracker,
    effective_security_pin_policy,
    normalize_security_pin_policy,
)
from ..protocol_specs import (
    DEVICE_PREF_KEYS,
    HEX_RGB_RE,
    PROTOCOL_LIMITS,
    STUDIO_LIMITS,
    normalize_activity_sources,
    normalize_area_categories,
    normalize_dock_items,
    normalize_home_categories,
    normalize_pinned_items,
    normalize_pinned_page_titles,
    resolve_device_pref_value,
)
from ..studio.settings_cleaners import clean_device_settings
from .device_sync import capability_fingerprint
from .hello_manifest import (
    _DEV_AREA_LISTENER_KEYS,
    _DEV_DOORBELL_KEYS,
    _DEV_KNOWN_OPTION_KEYS,
    _DEV_PREFS_DOMAIN_KEYS as _DEV_PREFS_DOMAIN_KEYS,
    _DEV_REMOTE_DOMAIN_KEYS,
    _DEV_SCREENSAVER_KEYS,
    _DEV_SPEAKER_KEYS,
    _DEV_TRANSPORT_KEYS,
    _DEV_WALLPAPER_KEYS,
    _GLOBAL_AREA_LISTENER_KEYS,
    _GLOBAL_BLE_SPATIAL_KEYS,
    _GLOBAL_DOORBELL_LISTENER_KEYS,
    _GLOBAL_NOOP_COORDINATOR_KEYS,
    _GLOBAL_REMOTE_DOMAIN_KEYS,
    _GLOBAL_SPEAKER_LISTENER_KEYS,
    _PRESENCE_OPTION_KEY_SET,
    SUBENTRY_VERSION_META_KEYS,
    _apply_pending_hardware_autodetect,
    _async_apply_hello_manifest,
    _async_refresh_global_feeds,
    _compute_device_dirty_domains,
    _compute_global_dirty_domains,
    _dedup_scoped_ids,
    _diff_option_data_keys,
    _presence_options_changed,
    apply_device_telemetry_update,
    compute_changed_pref_keys,
    resolve_next_display_power,
)
from .timer_sync import async_execute_timer_action

if TYPE_CHECKING:
    from .core import LatterCoordinator

RECONNECT_SYNC_DEDUP_S: Final = 5.0
_SYSTEM_CAMERAS_MAX: Final = int(STUDIO_LIMITS["system_cameras_max"])
_SYSTEM_REMOTES_MAX: Final = int(STUDIO_LIMITS["system_remotes_max"])
_REMOTE_GROUPS_MAX: Final = int(STUDIO_LIMITS["remote_groups_max"])
_VOLUME_OVERRIDES_MAX: Final = int(STUDIO_LIMITS["volume_overrides_max"])
_BROADCAST_SPEAKERS_MAX: Final = int(STUDIO_LIMITS["broadcast_speakers_max"])
_SCREENSAVER_GRID_MAX: Final = PROTOCOL_LIMITS["screensaver_camera_grid_max"]


def _clean_prefixed_list(raw: object, prefix: str, limit: int) -> list[str]:
    if not isinstance(raw, (list, tuple)):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        s = str(item or "").strip()
        if (not prefix or s.startswith(prefix)) and s and s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= limit:
                break
    return out


def _clean_phrase_list(
    global_cfg: Mapping[str, Any],
    key: str,
    defaults: tuple[str, ...],
    max_len: int,
    max_records: int,
) -> list[str]:
    if key not in global_cfg:
        return list(defaults)
    raw = global_cfg.get(key)
    if not isinstance(raw, (list, tuple)):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        clean = str(item or "").strip()[:max_len]
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
            if len(out) >= max_records:
                break
    return out


def _safe_csv(fn: Callable[[Any], str], val: Any, default: str) -> str:
    try:
        return fn(val)
    except ValueError:
        return default


@dataclass(frozen=True, slots=True)
class DeviceConfigSnapshot:
    """Immutable pre-cleaned Device & System option snapshot (`coord.cfg`)."""

    dock_items: list[Any]
    pinned_items: list[Any]
    pinned_page_titles: dict[str, str]
    area_categories_csv: str
    home_categories_csv: str
    tools_items_csv: str
    games_items_csv: str
    activity_card_enabled: bool
    activity_sources_csv: str
    custom_colors: list[dict[str, str]]
    device_custom_color: str
    weather_entity: str | None
    alarm_entities: list[str]
    primary_alarm_entity: str | None
    camera_entities: list[str]
    camera_configs: dict[str, dict[str, Any]]
    configured_camera_visible_entities: list[str]
    visible_camera_entities: list[str]
    configured_camera_carousel_entities: list[str]
    carousel_camera_entities: list[str]
    configured_camera_pinned_entity: str
    pinned_camera_entity: str
    camera_entity: str | None
    configured_screensaver_camera_entity: str
    configured_screensaver_camera_grid_entities: list[str]
    screensaver_cameras: dict[str, Any]
    system_broadcast_speakers: list[str]
    configured_broadcast_speaker_entities: list[str]
    effective_broadcast_speakers: list[str]
    broadcast_phrases: list[str]
    doorbell_reply_phrases: list[str]
    thermostat_entities: list[str]
    lock_entities: list[str]
    garage_entities: list[str]
    vacuum_entities: list[str]
    configured_security_pin_policy: str
    device_security_pin_hash: str | None
    has_device_security_pin: bool
    security_pin_hash: str | None
    has_security_pin: bool
    volume_overrides: dict[str, str]
    calendar_entities: list[str]
    remote_groups: list[dict[str, Any]]
    device_remote_group: str
    remotes_list: list[str]


_SNAPSHOT_FIELD_NAMES: Final[frozenset[str]] = frozenset(
    DeviceConfigSnapshot.__dataclass_fields__.keys()
)
_TRACKED_GLOBAL_ID_KEYS: Final[tuple[str, ...]] = (
    CONF_CUSTOM_COLORS,
    CONF_WEATHER_ENTITY,
    CONF_ALARM_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_CAMERA_CONFIGS,
    CONF_BROADCAST_SPEAKERS,
    CONF_BROADCAST_PHRASES,
    CONF_DOORBELL_REPLY_PHRASES,
    CONF_THERMOSTAT_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_GARAGE_ENTITIES,
    CONF_VACUUM_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    CONF_VOLUME_OVERRIDES,
    CONF_CALENDAR_ENTITIES,
    CONF_REMOTE_GROUPS,
    CONF_REMOTES_LIST,
)


def _snapshot_cache_token(
    sub_data: Mapping[str, Any], global_cfg: Mapping[str, Any]
) -> tuple[int, ...]:
    return (
        id(sub_data),
        int(global_cfg.get(CONF_SYSTEM_CONFIG_REV) or 0)
        if isinstance(global_cfg.get(CONF_SYSTEM_CONFIG_REV), int)
        else 0,
        len(global_cfg),
        *(id(global_cfg.get(k)) for k in _TRACKED_GLOBAL_ID_KEYS),
    )


def build_device_config_snapshot(
    coord: LatterCoordinator,
    sub_data: Mapping[str, Any] | None = None,
    global_cfg: Mapping[str, Any] | None = None,
) -> DeviceConfigSnapshot:
    """Build a fresh immutable `DeviceConfigSnapshot` for `coord` in one single pass."""
    sub = sub_data if sub_data is not None else coord.live_subentry_data()
    gcfg = (
        global_cfg
        if global_cfg is not None
        else (peek_global_config(coord.hass) if coord.hass is not None else {})
    )
    raw_colors = gcfg.get(CONF_CUSTOM_COLORS)
    custom_colors = (
        [
            {
                "name": str(it.get("name") or it["hex"]).strip(),
                "hex": str(it["hex"]).strip().upper(),
            }
            for it in raw_colors
            if isinstance(it, dict) and it.get("hex")
        ]
        if isinstance(raw_colors, list)
        else []
    )
    raw_hex = str(sub.get(CONF_THEME_COLOR_HEX) or "").strip().upper()
    dev_color = (
        raw_hex
        if HEX_RGB_RE.fullmatch(raw_hex)
        else (custom_colors[0]["hex"] if custom_colors else "#3898FF")
    )
    alarms = _clean_prefixed_list(
        gcfg.get(CONF_ALARM_ENTITIES), "", PROTOCOL_LIMITS["alarms_panels_max"]
    )
    raw_cams = gcfg.get(CONF_CAMERA_ENTITIES)
    cam_entities = (
        [
            str(x).strip()
            for x in raw_cams[:_SYSTEM_CAMERAS_MAX]
            if str(x or "").strip()
        ]
        if isinstance(raw_cams, list)
        else []
    )
    cam_set = set(cam_entities)
    raw_cam_cfgs = gcfg.get(CONF_CAMERA_CONFIGS)
    cam_configs = (
        {
            cid: dict(entry)
            for cam_id, entry in raw_cam_cfgs.items()
            if (cid := str(cam_id or "").strip()).startswith("camera.")
            and isinstance(entry, dict)
        }
        if isinstance(raw_cam_cfgs, dict)
        else {}
    )
    cfg_vis_cams = _dedup_scoped_ids(
        sub.get(CONF_CAMERA_VISIBLE_ENTITIES), cam_set, CAMERAS_MAX_RECORDS
    )
    vis_cams = cfg_vis_cams if cfg_vis_cams else cam_entities[:CAMERAS_MAX_RECORDS]
    vis_set = set(vis_cams)
    cfg_car_cams = _dedup_scoped_ids(
        sub.get(CONF_CAMERA_CAROUSEL_ENTITIES), vis_set, CAMERAS_MAX_RECORDS
    )
    car_cams = cfg_car_cams if cfg_car_cams else list(vis_cams)
    raw_pin_cam = str(sub.get(CONF_CAMERA_PINNED_ENTITY) or "").strip()
    pinned_cam = raw_pin_cam if raw_pin_cam in vis_set else ""
    raw_ss_cam = str(sub.get(CONF_SCREENSAVER_CAMERA_ENTITY) or "").strip()
    ss_single = raw_ss_cam if raw_ss_cam in vis_set else ""
    ss_grid = _dedup_scoped_ids(
        sub.get(CONF_SCREENSAVER_CAMERA_GRID_ENTITIES),
        vis_set,
        _SCREENSAVER_GRID_MAX,
    )
    ss_cameras: dict[str, Any] = (
        {"single": ss_single, "grid": ss_grid} if (ss_single or ss_grid) else {}
    )
    sys_bcast = _clean_prefixed_list(
        gcfg.get(CONF_BROADCAST_SPEAKERS),
        "media_player.",
        _BROADCAST_SPEAKERS_MAX,
    )
    cfg_bcast = _dedup_scoped_ids(
        sub.get(CONF_BROADCAST_SPEAKER_ENTITIES),
        set(sys_bcast),
        _BROADCAST_SPEAKERS_MAX,
    )
    dev_pin_hash = str(sub.get(CONF_SECURITY_PIN_HASH) or "").strip() or None
    eff_pin_hash = dev_pin_hash or (
        str(gcfg.get(CONF_SECURITY_PIN_HASH) or "").strip() or None
    )
    raw_vol = gcfg.get(CONF_VOLUME_OVERRIDES)
    vol_overrides = (
        {
            str(it["speaker"]).strip(): str(it["target"]).strip()
            for it in raw_vol[:_VOLUME_OVERRIDES_MAX]
            if isinstance(it, dict)
            and str(it.get("speaker") or "").strip()
            and str(it.get("target") or "").strip()
        }
        if isinstance(raw_vol, list)
        else {}
    )
    raw_cals = gcfg.get(CONF_CALENDAR_ENTITIES)
    cal_entities = list(raw_cals) if isinstance(raw_cals, (list, tuple)) else []
    raw_rg = gcfg.get(CONF_REMOTE_GROUPS)
    remote_groups = (
        [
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
            for it in raw_rg[:_REMOTE_GROUPS_MAX]
            if isinstance(it, dict) and it.get("id") and it.get("name")
        ]
        if isinstance(raw_rg, list)
        else []
    )
    raw_rem = gcfg.get(CONF_REMOTES_LIST)
    remotes_list = (
        [
            str(x).strip()
            for x in raw_rem[:_SYSTEM_REMOTES_MAX]
            if str(x or "").strip()
        ]
        if isinstance(raw_rem, list)
        else []
    )
    raw_weather = gcfg.get(CONF_WEATHER_ENTITY)
    return DeviceConfigSnapshot(
        dock_items=list(normalize_dock_items(sub.get(CONF_DOCK_ITEMS), strict=False)),
        pinned_items=list(
            normalize_pinned_items(sub.get(CONF_PINNED_ITEMS), strict=False)
        ),
        pinned_page_titles=normalize_pinned_page_titles(
            sub.get(CONF_PINNED_PAGE_TITLES), strict=False
        ),
        area_categories_csv=_safe_csv(
            normalize_area_categories,
            sub.get(CONF_AREA_CATEGORIES, DEFAULT_AREA_CATEGORIES),
            DEFAULT_AREA_CATEGORIES,
        ),
        home_categories_csv=_safe_csv(
            normalize_home_categories,
            sub.get(CONF_HOME_CATEGORIES, DEFAULT_HOME_CATEGORIES),
            DEFAULT_HOME_CATEGORIES,
        ),
        tools_items_csv=str(resolve_device_pref_value(sub, CONF_TOOLS_ITEMS)),
        games_items_csv=str(resolve_device_pref_value(sub, CONF_GAMES_ITEMS)),
        activity_card_enabled=bool(
            sub.get(CONF_ACTIVITY_CARD, DEFAULT_ACTIVITY_CARD)
        ),
        activity_sources_csv=_safe_csv(
            normalize_activity_sources,
            sub.get(CONF_ACTIVITY_SOURCES, DEFAULT_ACTIVITY_SOURCES),
            DEFAULT_ACTIVITY_SOURCES,
        ),
        custom_colors=custom_colors,
        device_custom_color=dev_color,
        weather_entity=str(raw_weather) if raw_weather else None,
        alarm_entities=alarms,
        primary_alarm_entity=alarms[0] if alarms else None,
        camera_entities=cam_entities,
        camera_configs=cam_configs,
        configured_camera_visible_entities=cfg_vis_cams,
        visible_camera_entities=vis_cams,
        configured_camera_carousel_entities=cfg_car_cams,
        carousel_camera_entities=car_cams,
        configured_camera_pinned_entity=pinned_cam,
        pinned_camera_entity=pinned_cam,
        camera_entity=vis_cams[0] if vis_cams else None,
        configured_screensaver_camera_entity=ss_single,
        configured_screensaver_camera_grid_entities=ss_grid,
        screensaver_cameras=ss_cameras,
        system_broadcast_speakers=sys_bcast,
        configured_broadcast_speaker_entities=cfg_bcast,
        effective_broadcast_speakers=cfg_bcast if cfg_bcast else sys_bcast,
        broadcast_phrases=_clean_phrase_list(
            gcfg,
            CONF_BROADCAST_PHRASES,
            DEFAULT_BROADCAST_PHRASES,
            BROADCAST_PHRASE_MAX_LEN,
            BROADCAST_PHRASES_MAX_RECORDS,
        ),
        doorbell_reply_phrases=_clean_phrase_list(
            gcfg,
            CONF_DOORBELL_REPLY_PHRASES,
            DEFAULT_DOORBELL_REPLY_PHRASES,
            DOORBELL_REPLY_PHRASE_MAX_LEN,
            DOORBELL_REPLY_PHRASES_MAX_RECORDS,
        ),
        thermostat_entities=_clean_prefixed_list(
            gcfg.get(CONF_THERMOSTAT_ENTITIES),
            "climate.",
            THERMOSTATS_MAX_RECORDS,
        ),
        lock_entities=_clean_prefixed_list(
            gcfg.get(CONF_LOCK_ENTITIES), "lock.", LOCKS_MAX_RECORDS
        ),
        garage_entities=_clean_prefixed_list(
            gcfg.get(CONF_GARAGE_ENTITIES), "cover.", GARAGES_MAX_RECORDS
        ),
        vacuum_entities=_clean_prefixed_list(
            gcfg.get(CONF_VACUUM_ENTITIES), "vacuum.", VACUUMS_MAX_RECORDS
        ),
        configured_security_pin_policy=normalize_security_pin_policy(
            sub.get(CONF_SECURITY_PIN_POLICY, DEFAULT_SECURITY_PIN_POLICY)
        ),
        device_security_pin_hash=dev_pin_hash,
        has_device_security_pin=bool(dev_pin_hash),
        security_pin_hash=eff_pin_hash,
        has_security_pin=bool(eff_pin_hash),
        volume_overrides=vol_overrides,
        calendar_entities=cal_entities,
        remote_groups=remote_groups,
        device_remote_group=(
            str(
                sub.get(CONF_DEVICE_REMOTE_GROUP, DEFAULT_DEVICE_REMOTE_GROUP)
                or DEFAULT_DEVICE_REMOTE_GROUP
            ).strip()
            or DEFAULT_DEVICE_REMOTE_GROUP
        ),
        remotes_list=remotes_list,
    )


class CoordinatorPrefs:
    """Owns config serialization lock, prefs seq/convergence, option diffing, telemetry, timers, and option accessors."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize config lock, preference tracking, telemetry, timers, and snapshots."""
        self._coord = coord
        self.config_lock: asyncio.Lock = asyncio.Lock()
        initial_sub = coord.live_subentry_data()
        raw_rev = initial_sub.get("device_config_rev")
        self.device_config_rev: int = (
            max(1, int(raw_rev))
            if isinstance(raw_rev, (int, float)) and not isinstance(raw_rev, bool)
            else 1
        )
        raw_seq = initial_sub.get("prefs_seq")
        self.prefs_seq: int = (
            max(0, int(raw_seq))
            if isinstance(raw_seq, (int, float)) and not isinstance(raw_seq, bool)
            else 0
        )
        raw_kseq = initial_sub.get("prefs_key_seq")
        self.prefs_key_seq: dict[str, int] = (
            {
                str(k): max(0, int(v))
                for k, v in raw_kseq.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool)
            }
            if isinstance(raw_kseq, Mapping)
            else {}
        )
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
        self._cfg_token: tuple[int, ...] = ()
        self._cfg_snapshot: DeviceConfigSnapshot = self.rebuild_config_snapshot()
        self._last_visible_cameras: frozenset[str] = frozenset(
            self._cfg_snapshot.visible_camera_entities
        )

    def rebuild_config_snapshot(self) -> DeviceConfigSnapshot:
        """Rebuild and cache the immutable `DeviceConfigSnapshot` (`coord.cfg`)."""
        sub_data = self._coord.live_subentry_data()
        gcfg = (
            peek_global_config(self._coord.hass)
            if self._coord.hass is not None
            else {}
        )
        self._cfg_snapshot = build_device_config_snapshot(
            self._coord, sub_data, gcfg
        )
        self._cfg_token = _snapshot_cache_token(sub_data, gcfg)
        return self._cfg_snapshot

    @property
    def cfg(self) -> DeviceConfigSnapshot:
        """Return the cached immutable `DeviceConfigSnapshot` (auto-refreshing on direct subentry/global swaps)."""
        sub_data = self._coord.live_subentry_data()
        gcfg = (
            peek_global_config(self._coord.hass)
            if self._coord.hass is not None
            else {}
        )
        tok = _snapshot_cache_token(sub_data, gcfg)
        if tok != self._cfg_token:
            self._cfg_snapshot = build_device_config_snapshot(
                self._coord, sub_data, gcfg
            )
            self._cfg_token = tok
        return self._cfg_snapshot

    def __getattr__(self, name: str) -> Any:
        """Expose pre-cleaned `DeviceConfigSnapshot` fields on `coord.prefs` without 45 wrapper properties."""
        if name in _SNAPSHOT_FIELD_NAMES:
            return getattr(self.cfg, name)
        raise AttributeError(
            f"'{type(self).__name__}' object has no attribute '{name}'"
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
            "data": {
                k: v
                for k, v in live_sub.data.items()
                if k not in SUBENTRY_VERSION_META_KEYS
            },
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
        remote_active: Any = None,
    ) -> None:
        """Apply live `display_state` RPC telemetry (`0`=awake, `1`=screensaver, `2`=off)."""
        next_power = resolve_next_display_power(
            self.display_power_state, power_state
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

    def _build_persisted_subentry_data(
        self, clean_data: Mapping[str, Any]
    ) -> dict[str, Any]:
        return {
            **{
                k: v
                for k, v in clean_data.items()
                if k not in SUBENTRY_VERSION_META_KEYS
            },
            "device_config_rev": self.device_config_rev,
            "prefs_seq": self.prefs_seq,
            "prefs_key_seq": dict(self.prefs_key_seq),
        }

    def _persist_subentry_version_metadata(self) -> None:
        """Atomically persist `device_config_rev`, `prefs_seq`, and `prefs_key_seq` in `ConfigSubentry.data`."""
        self.update_device_config({}, sync_version_meta_only=True)

    def bump_device_config_rev_locked(self) -> int:
        """Advance and persist `device_config_rev` assuming caller holds `self.config_lock`."""
        self.device_config_rev = max(1, self.device_config_rev + 1)
        self._persist_subentry_version_metadata()
        return self.device_config_rev

    def update_device_config(
        self,
        merged_data: dict[str, Any],
        *,
        bump_prefs_seq: bool = True,
        preserve_group: bool = False,
        mark_applied: bool = False,
        sync_version_meta_only: bool = False,
    ) -> None:
        """Persist updated subentry data and advance `prefs_seq` / `device_config_rev` atomically."""
        live_sub = self._coord.live_subentry()
        if sync_version_meta_only:
            persisted_meta = self._build_persisted_subentry_data(live_sub.data)
            if dict(live_sub.data) != persisted_meta:
                self._coord.hass.config_entries.async_update_subentry(
                    self._coord.entry, live_sub, data=persisted_meta
                )
                self._coord.live_subentry()
            return
        prev_clean = {
            k: v
            for k, v in live_sub.data.items()
            if k not in SUBENTRY_VERSION_META_KEYS
        }
        clean_merged = {
            k: v
            for k, v in merged_data.items()
            if k not in SUBENTRY_VERSION_META_KEYS
        }
        if not self._coord.is_ble_tag and not preserve_group:
            eff_grp = resolve_effective_device_group(
                self._coord.hass, self._coord, candidate_data=clean_merged
            )
            if clean_merged.get(CONF_DEVICE_GROUP) != eff_grp:
                clean_merged = {**clean_merged, CONF_DEVICE_GROUP: eff_grp}
        if prev_clean == clean_merged:
            return
        if bump_prefs_seq:
            changed_pref_keys = compute_changed_pref_keys(prev_clean, clean_merged)
            if changed_pref_keys:
                self.prefs_seq = max(1, self.prefs_seq + 1)
                for key in changed_pref_keys:
                    self.prefs_key_seq[key] = self.prefs_seq
                self._coord.domain_cache.clear("device_prefs")
                if "world_clocks" in changed_pref_keys:
                    self._coord.domain_cache.clear("device_runtime_config")
        self.device_config_rev = max(1, self.device_config_rev + 1)
        if mark_applied:
            self.applied_options_snapshot = {
                "title": str(live_sub.title or ""),
                "data": dict(clean_merged),
            }
        self._coord.hass.config_entries.async_update_subentry(
            self._coord.entry,
            live_sub,
            data=self._build_persisted_subentry_data(clean_merged),
        )
        if (
            prev_clean.get(CONF_DOCK_ITEMS) != clean_merged.get(CONF_DOCK_ITEMS)
            or prev_clean.get(CONF_PINNED_ITEMS)
            != clean_merged.get(CONF_PINNED_ITEMS)
            or prev_clean.get(CONF_PINNED_PAGE_TITLES)
            != clean_merged.get(CONF_PINNED_PAGE_TITLES)
        ):
            self._coord.domain_cache.clear("shortcuts")
        self._coord.presence.cached_effective_ble_category = None
        self._coord.live_subentry()
        self.rebuild_config_snapshot()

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
        self._persist_subentry_version_metadata()
        self._coord.presence.active_area_id = snap["active_area_id"]
        self._coord.media.active_remote_slot = int(snap["active_remote_slot"])
        try:
            with contextlib.suppress(Exception):
                await self.async_apply_options()
            if sync_ble:
                with contextlib.suppress(Exception):
                    self._coord.presence.sync_ble_tracker()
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
                    ble_tracking_changed = CONF_BLE_BEACON_ENABLED in cleaned
                    if not ble_tracking_changed:
                        self.mark_options_applied()
            self.prefs_seq = max(
                1, dev_seq + (1 if incoming_prefs and dev_seq > 0 else 0)
            )
            cur_sub = self._coord.live_subentry_data()
            for key in DEVICE_PREF_KEYS:
                if key in cur_sub:
                    self.prefs_key_seq.setdefault(key, self.prefs_seq)
            self._persist_subentry_version_metadata()
            return ble_tracking_changed

        if dev_seq <= 0 and not incoming_prefs:
            return False
        if not incoming_prefs:
            if dev_seq > self.prefs_seq:
                self.prefs_seq = dev_seq
                self._persist_subentry_version_metadata()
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
                for key in cleaned:
                    self.prefs_key_seq[key] = new_seq
                self.prefs_seq = new_seq
                self.update_device_config(
                    {**self._coord.device_data, **cleaned},
                    bump_prefs_seq=False,
                    mark_applied=True,
                )
                ble_tracking_changed = CONF_BLE_BEACON_ENABLED in cleaned
                if not ble_tracking_changed:
                    self.mark_options_applied()
        if self.prefs_seq != new_seq:
            self.prefs_seq = new_seq
            self._persist_subentry_version_metadata()
        return ble_tracking_changed

    async def async_handle_device_hello(
        self,
        boot_id: str,
        manifest_raw: Mapping[str, Any] | None = None,
        prefs_seq: int = 0,
        dirty_prefs: Mapping[str, Any] | None = None,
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
                    self._coord,
                    boot_id,
                    parsed,
                    prev_caps,
                    capability_fingerprint(self._coord),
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
                needs_apply = CONF_BLE_BEACON_ENABLED in cleaned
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
                self._persist_subentry_version_metadata()
                self._coord.domain_cache.clear("device_prefs")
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
        changes_raw: Mapping[str, Any] | None = None,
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
            changed_keys & {CONF_BLE_BEACON_UUID, CONF_BLE_BEACON_ENABLED}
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
        self.rebuild_config_snapshot()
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
    # Dynamic Security Policy & Convenience Lookups Backed by `self.cfg`
    # -----------------------------------------------------------------------

    @property
    def security_pin_policy(self) -> str:
        snap = self.cfg
        alarm_has_code = any(
            (alarm_st := self._coord.hass.states.get(eid)) is not None
            and bool(alarm_st.attributes.get("code_format"))
            for eid in snap.alarm_entities
        )
        return effective_security_pin_policy(
            snap.configured_security_pin_policy,
            is_roaming=self._coord.is_roaming_device,
            alarm_has_code=alarm_has_code,
        )

    def build_screensaver_cameras(self) -> dict[str, Any]:
        """Return optional Camera View screensaver camera picks as `{"single": str, "grid": list[str]}`."""
        return dict(self.cfg.screensaver_cameras)

    def get_volume_target_entity(
        self, speaker_entity_id: str | None = None
    ) -> str:
        spk = speaker_entity_id or self._coord.media.active_speaker
        return self.cfg.volume_overrides.get(spk, spk)

    def get_remote_entities_list(self) -> list[str]:
        return list(self.cfg.remotes_list)
