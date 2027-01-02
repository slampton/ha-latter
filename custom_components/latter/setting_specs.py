"""Unified declarative `SettingSpec` registry for Latter System and Device settings (pure stdlib)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final, Literal

from .protocol_policy import SECURITY_PIN_POLICIES
from .protocol_specs import (
    DEVICE_PREF_SPECS,
    PROTOCOL_LIMITS,
    STUDIO_LIMITS,
)

BLE_REF_MIN_DBM: Final[int] = int(STUDIO_LIMITS["ble_ref_power_min_dbm"])
BLE_REF_MAX_DBM: Final[int] = int(STUDIO_LIMITS["ble_ref_power_max_dbm"])
BLE_ATTEN_MIN: Final[float] = float(STUDIO_LIMITS["ble_attenuation_min"])
BLE_ATTEN_MAX: Final[float] = float(STUDIO_LIMITS["ble_attenuation_max"])
BLE_RADIUS_MIN_M: Final[float] = float(STUDIO_LIMITS["ble_max_radius_min_m"])
BLE_RADIUS_MAX_M: Final[float] = float(STUDIO_LIMITS["ble_max_radius_max_m"])
BLE_VEL_MIN_MPS: Final[float] = float(STUDIO_LIMITS["ble_max_velocity_min_mps"])
BLE_VEL_MAX_MPS: Final[float] = float(STUDIO_LIMITS["ble_max_velocity_max_mps"])
BLE_AWAY_MIN_S: Final[int] = int(STUDIO_LIMITS["ble_away_timeout_min_s"])
BLE_AWAY_MAX_S: Final[int] = int(STUDIO_LIMITS["ble_away_timeout_max_s"])
DWELL_MIN_S: Final[int] = int(STUDIO_LIMITS["area_follow_dwell_min_s"])
DWELL_MAX_S: Final[int] = int(STUDIO_LIMITS["area_follow_dwell_max_s"])

SettingScope = Literal["system", "device"]
SettingCategory = Literal[
    "entity",
    "system_setting",
    "backup_extra",
    "device_text",
    "device_bool",
    "device_setting",
    "device_pref",
    "device_meta",
    "secret",
]

CleanerKind = Literal[
    "",
    "entity_id",
    "entity_list",
    "phrase_list",
    "float_range",
    "int_range",
    "nullable_float",
    "nullable_int",
    "nonneg_int",
    "bool",
    "text",
    "enum",
    "uuid",
    "lan_media_base_url",
    "token_csv",
    "photo_id_list",
    "remote_group_ref",
    "pref_spec",
    "doorbell_noise_reduction",
    "camera_configs",
    "remote_groups",
    "volume_overrides",
    "custom_colors",
    "area_pinned_entities",
    "studio_role_bindings",
    "ble_scanner_offsets",
    "ble_area_signatures",
    "device_groups",
    "area_fusion_config",
    "area_illuminance_config",
    "area_climate_config",
    "ignored_discovered_devices",
    "dock_items",
    "pinned_items",
    "pinned_page_titles",
]

RebindKind = Literal["speaker", "area", "doorbell", "wallpaper", "screensaver"]

DIRTY_DOMAIN_ORDER: Final[tuple[str, ...]] = (
    "device_prefs",
    "area_telemetry",
    "device_media_urls",
    "device_runtime_config",
    "home_hub_catalog",
    "home_hub_live",
    "cameras_catalog",
    "intercom_call",
    "active_media",
    "remote_catalog",
    "remote_live",
    "shortcuts",
)

_PHOTO_POOL_MODES: Final[tuple[str, ...]] = ("off", "single", "collection", "custom")
_BLE_CATEGORIES: Final[tuple[str, ...]] = ("auto", "phone", "ble_tag")
_MAX_DEVICE_TEXT_LEN: Final[int] = int(STUDIO_LIMITS["device_text_max_len"])
_MAX_LAN_MEDIA_BASE_URL_LEN: Final[int] = int(STUDIO_LIMITS["lan_media_base_url_max_len"])
_MAX_PHOTO_POOL_IDS: Final[int] = int(STUDIO_LIMITS["photo_pool_ids_max"])
_MAX_SYSTEM_CAMERAS: Final[int] = int(STUDIO_LIMITS["system_cameras_max"])
_MAX_SYSTEM_REMOTES: Final[int] = int(STUDIO_LIMITS["system_remotes_max"])
_MAX_BROADCAST_SPEAKERS: Final[int] = int(STUDIO_LIMITS["broadcast_speakers_max"])

_PREF_EXTRA_DIRTY_DOMAINS: Final[dict[str, frozenset[str]]] = {
    "ble_beacon_enabled": frozenset({"area_telemetry", "remote_catalog", "remote_live"}),
    "screensaver_mode": frozenset({"device_media_urls"}),
    "screensaver_style": frozenset({"device_media_urls"}),
    "va_visual_profile": frozenset({"device_media_urls"}),
    "album_art_style": frozenset({"active_media"}),
    "music_overlay_style": frozenset({"active_media"}),
    "music_auto_open": frozenset({"active_media"}),
    "music_default_tab": frozenset({"active_media"}),
    "volume_step_size": frozenset({"active_media"}),
    "world_clocks": frozenset({"device_runtime_config"}),
}
_PREF_EXTRA_REBINDS: Final[dict[str, tuple[RebindKind, ...]]] = {
    "ble_beacon_enabled": ("area",),
    "screensaver_mode": ("screensaver",),
    "screensaver_style": ("screensaver",),
}

_DOM_PREFS: Final[frozenset[str]] = frozenset({"device_prefs"})
_DOM_AREA_TELEM: Final[frozenset[str]] = frozenset({"area_telemetry"})
_DOM_MEDIA_URLS: Final[frozenset[str]] = frozenset({"device_media_urls"})
_DOM_RUNTIME_CFG: Final[frozenset[str]] = frozenset({"device_runtime_config"})
_DOM_HOME_HUB_ONLY: Final[frozenset[str]] = frozenset({"home_hub_catalog", "home_hub_live"})
_DOM_HOME_HUB_AND_RT: Final[frozenset[str]] = frozenset(
    {"device_runtime_config", "home_hub_catalog", "home_hub_live"}
)
_DOM_CAMERAS: Final[frozenset[str]] = frozenset({"cameras_catalog", "intercom_call"})
_DOM_ACTIVE_MEDIA: Final[frozenset[str]] = frozenset({"active_media"})
_DOM_REMOTES: Final[frozenset[str]] = frozenset({"remote_catalog", "remote_live"})
_DOM_SHORTCUTS: Final[frozenset[str]] = frozenset({"shortcuts"})


@dataclass(frozen=True, slots=True)
class SettingSpec:
    """Declarative specification for one System or Device configuration key."""

    key: str
    scope: SettingScope
    category: SettingCategory
    editable: bool = True
    exportable: bool = True
    backup_extra: bool = False
    sensitive_perimeter: bool = False
    text_setting: bool = False
    bool_setting: bool = False
    cleaner: CleanerKind = ""
    entity_domains: tuple[str, ...] = ()
    options: tuple[str, ...] = ()
    min_val: int | float | None = None
    max_val: int | float | None = None
    ndigits: int | None = None
    max_items: int | None = None
    max_len: int | None = None
    default: Any = None
    omit_if_empty: bool = False
    dirty_domains: frozenset[str] = frozenset()
    global_dirty_domains: frozenset[str] = frozenset()
    triggers_presence: bool = False
    rebinds: tuple[RebindKind, ...] = ()
    noop_coordinator: bool = False


_SYSTEM_SETTING_SPECS: Final[tuple[SettingSpec, ...]] = (
    SettingSpec(
        "weather_entity",
        "system",
        "entity",
        cleaner="entity_id",
        entity_domains=("weather",),
        default="",
    ),
    SettingSpec(
        "tts_entity",
        "system",
        "entity",
        cleaner="entity_id",
        entity_domains=("tts",),
        default="",
        noop_coordinator=True,
    ),
    SettingSpec(
        "alarm_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("alarm_control_panel",),
        max_items=PROTOCOL_LIMITS["alarms_panels_max"],
        dirty_domains=_DOM_HOME_HUB_AND_RT,
        rebinds=("area",),
    ),
    SettingSpec(
        "camera_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("camera",),
        max_items=_MAX_SYSTEM_CAMERAS,
        dirty_domains=_DOM_CAMERAS,
        rebinds=("doorbell",),
    ),
    SettingSpec(
        "camera_configs",
        "system",
        "system_setting",
        cleaner="camera_configs",
        dirty_domains=_DOM_CAMERAS,
        rebinds=("doorbell",),
    ),
    SettingSpec(
        "thermostat_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("climate",),
        max_items=PROTOCOL_LIMITS["thermostats_max_records"],
        dirty_domains=_DOM_HOME_HUB_AND_RT,
        rebinds=("area",),
    ),
    SettingSpec(
        "lock_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("lock",),
        max_items=PROTOCOL_LIMITS["locks_max_records"],
        dirty_domains=_DOM_HOME_HUB_AND_RT,
        rebinds=("area",),
    ),
    SettingSpec(
        "garage_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("cover",),
        max_items=PROTOCOL_LIMITS["garages_max_records"],
        dirty_domains=_DOM_HOME_HUB_AND_RT,
        rebinds=("area",),
    ),
    SettingSpec(
        "vacuum_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("vacuum",),
        max_items=PROTOCOL_LIMITS["vacuums_max_records"],
        dirty_domains=_DOM_HOME_HUB_AND_RT,
        rebinds=("area",),
    ),
    SettingSpec(
        "broadcast_speakers",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("media_player",),
        max_items=_MAX_BROADCAST_SPEAKERS,
        dirty_domains=_DOM_HOME_HUB_AND_RT,
    ),
    SettingSpec(
        "broadcast_phrases",
        "system",
        "system_setting",
        cleaner="phrase_list",
        max_len=PROTOCOL_LIMITS["broadcast_phrase_max_bytes"],
        max_items=PROTOCOL_LIMITS["broadcast_phrases_max_records"],
        dirty_domains=_DOM_HOME_HUB_ONLY,
    ),
    SettingSpec(
        "doorbell_reply_phrases",
        "system",
        "system_setting",
        cleaner="phrase_list",
        max_len=PROTOCOL_LIMITS["doorbell_reply_phrase_max_bytes"],
        max_items=PROTOCOL_LIMITS["doorbell_reply_phrases_max_records"],
        dirty_domains=_DOM_CAMERAS,
    ),
    SettingSpec(
        "volume_overrides",
        "system",
        "system_setting",
        cleaner="volume_overrides",
        dirty_domains=_DOM_CAMERAS | _DOM_ACTIVE_MEDIA | _DOM_REMOTES,
        rebinds=("speaker", "area", "doorbell"),
    ),
    SettingSpec(
        "ble_attenuation",
        "system",
        "system_setting",
        cleaner="float_range",
        default=2.2,
        min_val=BLE_ATTEN_MIN,
        max_val=BLE_ATTEN_MAX,
        ndigits=2,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_max_radius_m",
        "system",
        "system_setting",
        cleaner="float_range",
        default=12.0,
        min_val=BLE_RADIUS_MIN_M,
        max_val=BLE_RADIUS_MAX_M,
        ndigits=1,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_max_velocity_mps",
        "system",
        "system_setting",
        cleaner="float_range",
        default=3.5,
        min_val=BLE_VEL_MIN_MPS,
        max_val=BLE_VEL_MAX_MPS,
        ndigits=1,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_away_timeout_s",
        "system",
        "system_setting",
        cleaner="int_range",
        default=180,
        min_val=BLE_AWAY_MIN_S,
        max_val=BLE_AWAY_MAX_S,
        triggers_presence=True,
    ),
    SettingSpec(
        "remotes_list",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("media_player", "remote"),
        max_items=_MAX_SYSTEM_REMOTES,
        dirty_domains=_DOM_REMOTES,
        rebinds=("area",),
    ),
    SettingSpec(
        "remote_groups",
        "system",
        "system_setting",
        cleaner="remote_groups",
        dirty_domains=_DOM_REMOTES,
        rebinds=("area",),
    ),
    SettingSpec(
        "calendar_entities",
        "system",
        "system_setting",
        cleaner="entity_list",
        entity_domains=("calendar",),
        max_items=PROTOCOL_LIMITS["calendar_sources_max_records"],
    ),
    SettingSpec(
        "custom_colors",
        "system",
        "system_setting",
        cleaner="custom_colors",
        dirty_domains=_DOM_PREFS,
    ),
    SettingSpec(
        "doorbell_noise_reduction",
        "system",
        "system_setting",
        cleaner="doorbell_noise_reduction",
        dirty_domains=_DOM_CAMERAS,
    ),
    SettingSpec(
        "area_pinned_entities",
        "system",
        "system_setting",
        cleaner="area_pinned_entities",
        dirty_domains=_DOM_AREA_TELEM,
    ),
    SettingSpec(
        "lan_media_base_url",
        "system",
        "system_setting",
        sensitive_perimeter=True,
        cleaner="lan_media_base_url",
        max_len=_MAX_LAN_MEDIA_BASE_URL_LEN,
        default="",
        dirty_domains=_DOM_MEDIA_URLS | _DOM_CAMERAS | _DOM_ACTIVE_MEDIA,
    ),
    SettingSpec(
        "studio_role_bindings",
        "system",
        "system_setting",
        sensitive_perimeter=True,
        cleaner="studio_role_bindings",
        default=(),
        noop_coordinator=True,
    ),
    SettingSpec(
        "ble_scanner_offsets",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="ble_scanner_offsets",
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_area_signatures",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="ble_area_signatures",
        triggers_presence=True,
    ),
    SettingSpec(
        "device_groups",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="device_groups",
    ),
    SettingSpec(
        "area_fusion_config",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="area_fusion_config",
        noop_coordinator=True,
    ),
    SettingSpec(
        "area_illuminance_config",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="area_illuminance_config",
        dirty_domains=_DOM_AREA_TELEM,
        rebinds=("area",),
    ),
    SettingSpec(
        "area_climate_config",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="area_climate_config",
        dirty_domains=_DOM_AREA_TELEM,
        rebinds=("area",),
    ),
    SettingSpec(
        "system_ble_uuid",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="uuid",
        omit_if_empty=True,
    ),
    SettingSpec(
        "ignored_discovered_devices",
        "system",
        "backup_extra",
        backup_extra=True,
        cleaner="ignored_discovered_devices",
        noop_coordinator=True,
    ),
)

_DEVICE_SETTING_SPECS: Final[tuple[SettingSpec, ...]] = (
    SettingSpec("device_slug", "device", "device_meta", editable=False, exportable=True),
    SettingSpec(
        "site_id",
        "device",
        "device_meta",
        editable=False,
        exportable=True,
        dirty_domains=_DOM_RUNTIME_CFG,
    ),
    SettingSpec(
        "device_group",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_PREFS,
    ),
    SettingSpec(
        "device_remote_group",
        "device",
        "device_text",
        text_setting=True,
        cleaner="remote_group_ref",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_REMOTES,
        rebinds=("area",),
    ),
    SettingSpec(
        "default_speaker",
        "device",
        "device_text",
        text_setting=True,
        cleaner="entity_id",
        entity_domains=("media_player",),
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_ACTIVE_MEDIA,
        rebinds=("speaker",),
    ),
    SettingSpec(
        "ma_player_entity",
        "device",
        "device_text",
        text_setting=True,
        cleaner="entity_id",
        entity_domains=("media_player",),
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_ACTIVE_MEDIA,
        rebinds=("speaker",),
    ),
    SettingSpec(
        "default_area",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_AREA_TELEM | _DOM_REMOTES,
        triggers_presence=True,
        rebinds=("area",),
    ),
    SettingSpec(
        "ble_beacon_uuid",
        "device",
        "device_text",
        text_setting=True,
        cleaner="uuid",
        max_len=_MAX_DEVICE_TEXT_LEN,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_target_address",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_category",
        "device",
        "device_text",
        text_setting=True,
        cleaner="enum",
        options=_BLE_CATEGORIES,
        default="auto",
        max_len=_MAX_DEVICE_TEXT_LEN,
        triggers_presence=True,
    ),
    SettingSpec(
        "assigned_person",
        "device",
        "device_text",
        text_setting=True,
        cleaner="entity_id",
        entity_domains=("person",),
        max_len=_MAX_DEVICE_TEXT_LEN,
        triggers_presence=True,
    ),
    SettingSpec(
        "area_categories",
        "device",
        "device_text",
        text_setting=True,
        cleaner="token_csv",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_AREA_TELEM,
    ),
    SettingSpec(
        "home_categories",
        "device",
        "device_text",
        text_setting=True,
        cleaner="token_csv",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_HOME_HUB_AND_RT,
    ),
    SettingSpec(
        "activity_sources",
        "device",
        "device_text",
        text_setting=True,
        cleaner="token_csv",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_RUNTIME_CFG,
    ),
    SettingSpec(
        "wallpaper_mode",
        "device",
        "device_text",
        text_setting=True,
        cleaner="enum",
        options=_PHOTO_POOL_MODES,
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("wallpaper",),
    ),
    SettingSpec(
        "wallpaper_source",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("wallpaper",),
    ),
    SettingSpec(
        "wallpaper_collection",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("wallpaper",),
    ),
    SettingSpec(
        "screensaver_photo_mode",
        "device",
        "device_text",
        text_setting=True,
        cleaner="enum",
        options=_PHOTO_POOL_MODES,
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "screensaver_photo_source",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "screensaver_photo_collection",
        "device",
        "device_text",
        text_setting=True,
        cleaner="text",
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "security_pin_policy",
        "device",
        "device_text",
        text_setting=True,
        sensitive_perimeter=True,
        cleaner="enum",
        options=SECURITY_PIN_POLICIES,
        max_len=_MAX_DEVICE_TEXT_LEN,
        dirty_domains=_DOM_RUNTIME_CFG,
    ),
    SettingSpec(
        "ble_auto_switch",
        "device",
        "device_bool",
        bool_setting=True,
        cleaner="bool",
        triggers_presence=True,
    ),
    SettingSpec(
        "sync_device_area",
        "device",
        "device_bool",
        bool_setting=True,
        cleaner="bool",
        triggers_presence=True,
    ),
    SettingSpec(
        "area_handoff",
        "device",
        "device_bool",
        bool_setting=True,
        cleaner="bool",
        dirty_domains=_DOM_ACTIVE_MEDIA,
    ),
    SettingSpec(
        "activity_card",
        "device",
        "device_bool",
        bool_setting=True,
        cleaner="bool",
        dirty_domains=_DOM_RUNTIME_CFG,
    ),
    SettingSpec(
        "screensaver_shuffle",
        "device",
        "device_bool",
        bool_setting=True,
        cleaner="bool",
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "dock_items",
        "device",
        "device_setting",
        cleaner="dock_items",
        dirty_domains=_DOM_SHORTCUTS,
        rebinds=("area",),
    ),
    SettingSpec(
        "pinned_items",
        "device",
        "device_setting",
        cleaner="pinned_items",
        dirty_domains=_DOM_SHORTCUTS,
        rebinds=("area",),
    ),
    SettingSpec(
        "pinned_page_titles",
        "device",
        "device_setting",
        cleaner="pinned_page_titles",
        dirty_domains=_DOM_SHORTCUTS,
    ),
    SettingSpec(
        "broadcast_speaker_entities",
        "device",
        "device_setting",
        cleaner="entity_list",
        entity_domains=("media_player",),
        max_items=_MAX_BROADCAST_SPEAKERS,
        dirty_domains=_DOM_HOME_HUB_AND_RT,
    ),
    SettingSpec(
        "camera_visible_entities",
        "device",
        "device_setting",
        cleaner="entity_list",
        entity_domains=("camera",),
        max_items=PROTOCOL_LIMITS["cameras_max_records"],
        dirty_domains=_DOM_CAMERAS,
        rebinds=("doorbell",),
    ),
    SettingSpec(
        "camera_carousel_entities",
        "device",
        "device_setting",
        cleaner="entity_list",
        entity_domains=("camera",),
        max_items=PROTOCOL_LIMITS["cameras_max_records"],
        dirty_domains=_DOM_CAMERAS,
        rebinds=("doorbell",),
    ),
    SettingSpec(
        "camera_pinned_entity",
        "device",
        "device_setting",
        cleaner="entity_id",
        entity_domains=("camera",),
        dirty_domains=_DOM_CAMERAS,
        rebinds=("doorbell",),
    ),
    SettingSpec(
        "screensaver_camera_entity",
        "device",
        "device_setting",
        cleaner="entity_id",
        entity_domains=("camera",),
        dirty_domains=_DOM_CAMERAS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "screensaver_camera_grid_entities",
        "device",
        "device_setting",
        cleaner="entity_list",
        entity_domains=("camera",),
        max_items=PROTOCOL_LIMITS["screensaver_camera_grid_max"],
        dirty_domains=_DOM_CAMERAS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "wallpaper_favorites",
        "device",
        "device_setting",
        cleaner="photo_id_list",
        max_items=_MAX_PHOTO_POOL_IDS,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("wallpaper",),
    ),
    SettingSpec(
        "wallpaper_cycle_minutes",
        "device",
        "device_setting",
        cleaner="nonneg_int",
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("wallpaper",),
    ),
    SettingSpec(
        "screensaver_photo_ids",
        "device",
        "device_setting",
        cleaner="photo_id_list",
        max_items=_MAX_PHOTO_POOL_IDS,
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "screensaver_cycle_minutes",
        "device",
        "device_setting",
        cleaner="nonneg_int",
        dirty_domains=_DOM_MEDIA_URLS,
        rebinds=("screensaver",),
    ),
    SettingSpec(
        "area_follow_dwell_s",
        "device",
        "device_setting",
        cleaner="int_range",
        default=10,
        min_val=DWELL_MIN_S,
        max_val=DWELL_MAX_S,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_ref_power",
        "device",
        "device_setting",
        cleaner="nullable_int",
        min_val=BLE_REF_MIN_DBM,
        max_val=BLE_REF_MAX_DBM,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_device_attenuation",
        "device",
        "device_setting",
        cleaner="nullable_float",
        min_val=BLE_ATTEN_MIN,
        max_val=BLE_ATTEN_MAX,
        ndigits=2,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_device_max_radius_m",
        "device",
        "device_setting",
        cleaner="nullable_float",
        min_val=BLE_RADIUS_MIN_M,
        max_val=BLE_RADIUS_MAX_M,
        ndigits=1,
        triggers_presence=True,
    ),
    SettingSpec(
        "ble_device_away_timeout_s",
        "device",
        "device_setting",
        cleaner="nullable_int",
        min_val=BLE_AWAY_MIN_S,
        max_val=BLE_AWAY_MAX_S,
        triggers_presence=True,
    ),
    *tuple(
        SettingSpec(
            spec.key,
            "device",
            "device_pref",
            exportable=(spec.key != "weather_sim_condition"),
            sensitive_perimeter=(spec.key == "settings_access_policy"),
            cleaner="pref_spec",
            dirty_domains=_DOM_PREFS | _PREF_EXTRA_DIRTY_DOMAINS.get(spec.key, frozenset()),
            triggers_presence=(spec.key == "ble_beacon_enabled"),
            rebinds=_PREF_EXTRA_REBINDS.get(spec.key, ()),
        )
        for spec in DEVICE_PREF_SPECS
    ),
    SettingSpec(
        "security_pin",
        "device",
        "secret",
        editable=False,
        exportable=False,
        sensitive_perimeter=True,
    ),
    SettingSpec(
        "security_pin_hash",
        "device",
        "secret",
        editable=False,
        exportable=False,
        sensitive_perimeter=True,
        dirty_domains=_DOM_RUNTIME_CFG,
        global_dirty_domains=_DOM_PREFS | _DOM_RUNTIME_CFG,
    ),
)

SETTING_SPECS: Final[tuple[SettingSpec, ...]] = (
    *_SYSTEM_SETTING_SPECS,
    *_DEVICE_SETTING_SPECS,
)
SETTING_SPEC_MAP: Final[dict[str, SettingSpec]] = {
    spec.key: spec for spec in SETTING_SPECS
}

GLOBAL_CONFIG_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "system" and spec.exportable
)
SYSTEM_ENTITY_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "system" and spec.category == "entity"
)
SYSTEM_SETTING_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key
    for spec in SETTING_SPECS
    if spec.scope == "system" and spec.exportable and not spec.backup_extra
)
BACKUP_EXTRA_SYSTEM_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "system" and spec.backup_extra
)
DEVICE_TEXT_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "device" and spec.text_setting
)
DEVICE_BOOL_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "device" and spec.bool_setting
)
DEVICE_SETTING_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "device" and spec.editable
)
DEVICE_CONFIG_EXPORT_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "device" and spec.exportable
)
SENSITIVE_PERIMETER_CONFIG_KEYS: Final[frozenset[str]] = frozenset(
    spec.key for spec in SETTING_SPECS if spec.sensitive_perimeter
)

DEVICE_PRESENCE_TRIGGER_KEYS: Final[tuple[str, ...]] = tuple(
    spec.key for spec in SETTING_SPECS if spec.scope == "device" and spec.triggers_presence
)
DEVICE_PRESENCE_TRIGGER_KEY_SET: Final[frozenset[str]] = frozenset(DEVICE_PRESENCE_TRIGGER_KEYS)
SYSTEM_PRESENCE_TRIGGER_KEYS: Final[frozenset[str]] = frozenset(
    spec.key for spec in SETTING_SPECS if spec.scope == "system" and spec.triggers_presence
)
DEVICE_DIRTY_DOMAINS_BY_KEY: Final[dict[str, frozenset[str]]] = {
    **{
        spec.key: spec.dirty_domains
        for spec in SETTING_SPECS
        if spec.scope == "device" and spec.dirty_domains
    },
    "doorbell_noise_reduction": _DOM_CAMERAS,
}
SYSTEM_DIRTY_DOMAINS_BY_KEY: Final[dict[str, frozenset[str]]] = {
    **{
        spec.key: spec.dirty_domains
        for spec in SETTING_SPECS
        if spec.scope == "system" and spec.dirty_domains
    },
    **{
        spec.key: spec.global_dirty_domains
        for spec in SETTING_SPECS
        if spec.global_dirty_domains
    },
}
SYSTEM_NOOP_COORDINATOR_KEYS: Final[frozenset[str]] = frozenset(
    spec.key for spec in SETTING_SPECS if spec.scope == "system" and spec.noop_coordinator
)
SYSTEM_REMOTE_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    key for key, doms in SYSTEM_DIRTY_DOMAINS_BY_KEY.items() if "remote_catalog" in doms
)
DEVICE_REMOTE_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    key for key, doms in DEVICE_DIRTY_DOMAINS_BY_KEY.items() if "remote_catalog" in doms
)
DEVICE_PREFS_DOMAIN_KEYS: Final[frozenset[str]] = frozenset(
    key for key, doms in DEVICE_DIRTY_DOMAINS_BY_KEY.items() if "device_prefs" in doms
)
SYSTEM_REBIND_KEYS: Final[dict[str, frozenset[str]]] = {
    kind: frozenset(
        spec.key for spec in SETTING_SPECS if spec.scope == "system" and kind in spec.rebinds
    )
    for kind in ("speaker", "area", "doorbell")
}
SYSTEM_ALL_REBIND_KEYS: Final[frozenset[str]] = frozenset().union(*SYSTEM_REBIND_KEYS.values())
DEVICE_REBIND_KEYS: Final[dict[str, frozenset[str]]] = {
    kind: frozenset(
        spec.key for spec in SETTING_SPECS if spec.scope == "device" and kind in spec.rebinds
    )
    | (frozenset({"doorbell_noise_reduction"}) if kind == "doorbell" else frozenset())
    for kind in ("speaker", "area", "doorbell", "wallpaper", "screensaver")
}
DEVICE_VISUAL_KEYS: Final[frozenset[str]] = (
    DEVICE_REBIND_KEYS["wallpaper"] | DEVICE_REBIND_KEYS["screensaver"]
)
DEVICE_TRANSPORT_KEYS: Final[frozenset[str]] = frozenset({"esphome_device_id", "device_slug"})
DEVICE_KNOWN_OPTION_KEYS: Final[frozenset[str]] = (
    frozenset(spec.key for spec in SETTING_SPECS if spec.scope == "device")
    | DEVICE_TRANSPORT_KEYS
    | frozenset({"doorbell_noise_reduction"})
)


def compute_dirty_domains_for_keys(
    changed_keys: set[str], domain_map: dict[str, frozenset[str]]
) -> tuple[str, ...]:
    """Return ordered dirty Protocol v1 domains impacted by `changed_keys`."""
    hit: set[str] = set()
    for key in changed_keys:
        if doms := domain_map.get(key):
            hit.update(doms)
    return tuple(dom for dom in DIRTY_DOMAIN_ORDER if dom in hit)
