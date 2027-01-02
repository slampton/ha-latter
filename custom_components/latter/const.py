"""Constants and target classifiers for the Latter integration (pure Python stdlib)."""

from __future__ import annotations

from collections.abc import Collection
import hashlib
import re
from typing import Final, Literal
import uuid

from .protocol_specs import (
    DEFAULT_ACTIVITY_SOURCES as DEFAULT_ACTIVITY_SOURCES,
    DEFAULT_AREA_CATEGORIES as DEFAULT_AREA_CATEGORIES,
    DEFAULT_DOCK_ROUTES as DEFAULT_DOCK_ROUTES,
    DEFAULT_GAMES_ITEMS as DEFAULT_GAMES_ITEMS,
    DEFAULT_HOME_CATEGORIES as DEFAULT_HOME_CATEGORIES,
    DEFAULT_TOOLS_ITEMS as DEFAULT_TOOLS_ITEMS,
    PROTOCOL_LIMITS,
    PROTOCOL_V1_DATA,
    STUDIO_CONTRACT,
)
from .setting_specs import GLOBAL_CONFIG_KEYS as GLOBAL_CONFIG_KEYS

DOMAIN: Final = "latter"
INTEGRATION_VERSION: Final = "0.9.0"
STUDIO_REV: Final[int] = 96
if int(STUDIO_CONTRACT["studio_rev"]) != STUDIO_REV:
    raise RuntimeError("const.py STUDIO_REV is out of sync with studio_contract.json")

MIN_PROTOCOL_REV: Final[int] = int(PROTOCOL_V1_DATA["min_protocol_rev"])
SUPPORTED_PROTOCOL_REV: Final[int] = int(PROTOCOL_V1_DATA["protocol_rev"])
PROTOCOL_CAP_BITS: Final[dict[str, int]] = {
    str(k): int(v) for k, v in PROTOCOL_V1_DATA.get("capabilities", {}).items()
}
LATTER_RPC_EVENT_TYPE: Final = "esphome.latter_rpc"
LATTER_RPC_PAYLOAD_KEY: Final = "p"
PLATFORMS: Final[tuple[str, ...]] = (
    "sensor",
    "binary_sensor",
    "device_tracker",
    "select",
    "number",
    "button",
    "switch",
    "light",
)

STORAGE_VERSION: Final = 1
STORAGE_KEY_PREFIX: Final = "latter.runtime"

# Single-owner set of volatile RF and sensor-fusion attributes excluded from SQLite Recorder
PRESENCE_UNRECORDED_ATTRS: Final[frozenset[str]] = frozenset(
    {
        "distance_m",
        "rssi",
        "raw_rssi",
        "winning_rssi",
        "closest_distance_m",
        "confidence_pct",
        "ref_power_dbm",
        "last_seen",
        "area_last_seen",
        "closest_proxy",
        "match_method",
        "active_sensors",
        "unavailable_sensors",
        "closest_device",
        "ble_occupied",
        "sensor_occupied",
        "fusion_mode",
    }
)

# Config subentry types: an ESPHome Latter device, or a Studio-adopted BLE tag (phone, watch, tag)
SUBENTRY_DEVICE: Final = "device"
SUBENTRY_BLE_TAG: Final = "ble_tag"
DEVICE_SUBENTRY_TYPES: Final[tuple[str, ...]] = (SUBENTRY_DEVICE, SUBENTRY_BLE_TAG)

# Config & Options keys
CONF_DEVICE_SLUG: Final = "device_slug"
CONF_ESPHOME_DEVICE_ID: Final = "esphome_device_id"
CONF_WEATHER_ENTITY: Final = "weather_entity"
CONF_ALARM_ENTITIES: Final = "alarm_entities"
CONF_CAMERA_ENTITIES: Final = "camera_entities"
CONF_CAMERA_CONFIGS: Final = "camera_configs"
CONF_THERMOSTAT_ENTITIES: Final = "thermostat_entities"
CONF_LOCK_ENTITIES: Final = "lock_entities"
CONF_GARAGE_ENTITIES: Final = "garage_entities"
CONF_VACUUM_ENTITIES: Final = "vacuum_entities"
CONF_DEFAULT_SPEAKER: Final = "default_speaker"
# The Device's own Music Assistant player (explicit link: MA reports neither its device nor its MAC)
CONF_MA_PLAYER_ENTITY: Final = "ma_player_entity"
CONF_VOLUME_OVERRIDES: Final = "volume_overrides"
CONF_DEFAULT_AREA: Final = "default_area"
CONF_BLE_BEACON_ENABLED: Final = "ble_beacon_enabled"
CONF_BLE_BEACON_UUID: Final = "ble_beacon_uuid"
CONF_BLE_TARGET_ADDRESS: Final = "ble_target_address"
CONF_BLE_CATEGORY: Final = "ble_category"
DEFAULT_BLE_CATEGORY: Final = "auto"
CONF_BLE_SCANNER_OFFSETS: Final = "ble_scanner_offsets"
CONF_BLE_AREA_SIGNATURES: Final = "ble_area_signatures"
CONF_BLE_REF_POWER: Final = "ble_ref_power"
CONF_BLE_DEVICE_ATTENUATION: Final = "ble_device_attenuation"
CONF_BLE_DEVICE_MAX_RADIUS_M: Final = "ble_device_max_radius_m"
CONF_BLE_DEVICE_AWAY_TIMEOUT_S: Final = "ble_device_away_timeout_s"
CONF_BLE_ATTENUATION: Final = "ble_attenuation"
CONF_BLE_MAX_RADIUS_M: Final = "ble_max_radius_m"
CONF_BLE_MAX_VELOCITY_MPS: Final = "ble_max_velocity_mps"
CONF_BLE_AWAY_TIMEOUT_S: Final = "ble_away_timeout_s"
CONF_ASSIGNED_PERSON: Final = "assigned_person"
CONF_BLE_AUTO_SWITCH: Final = "ble_auto_switch"
CONF_SYNC_DEVICE_AREA: Final = "sync_device_area"
CONF_AREA_FOLLOW_DWELL_S: Final = "area_follow_dwell_s"
CONF_AREA_HANDOFF: Final = "area_handoff"
CONF_REMOTES_LIST: Final = "remotes_list"
CONF_REMOTE_GROUPS: Final = "remote_groups"
CONF_DEVICE_REMOTE_GROUP: Final = "device_remote_group"
DEFAULT_DEVICE_REMOTE_GROUP: Final = "area_auto"
CONF_CALENDAR_ENTITIES: Final = "calendar_entities"
CONF_DOCK_ITEMS: Final = "dock_items"
CONF_PINNED_ITEMS: Final = "pinned_items"
CONF_PINNED_PAGE_TITLES: Final = "pinned_page_titles"
CONF_AREA_CATEGORIES: Final = "area_categories"
CONF_HOME_CATEGORIES: Final = "home_categories"
CONF_CAMERA_VISIBLE_ENTITIES: Final = "camera_visible_entities"
CONF_CAMERA_CAROUSEL_ENTITIES: Final = "camera_carousel_entities"
CONF_CAMERA_PINNED_ENTITY: Final = "camera_pinned_entity"
CONF_SCREENSAVER_CAMERA_ENTITY: Final = "screensaver_camera_entity"
CONF_SCREENSAVER_CAMERA_GRID_ENTITIES: Final = "screensaver_camera_grid_entities"
MAX_SCREENSAVER_CAMERA_GRID: Final = PROTOCOL_LIMITS["screensaver_camera_grid_max"]
CONF_BROADCAST_SPEAKERS: Final = "broadcast_speakers"
CONF_TTS_ENTITY: Final = "tts_entity"
CONF_BROADCAST_PHRASES: Final = "broadcast_phrases"
CONF_DOORBELL_REPLY_PHRASES: Final = "doorbell_reply_phrases"
CONF_BROADCAST_SPEAKER_ENTITIES: Final = "broadcast_speaker_entities"
DEFAULT_BROADCAST_PHRASES: Final[tuple[str, ...]] = (
    "Dinner is ready",
    "Come upstairs",
    "Leaving soon",
)
DEFAULT_DOORBELL_REPLY_PHRASES: Final[tuple[str, ...]] = (
    "Be right there.",
    "Leave it at the door.",
    "Not interested, thanks.",
)
CONF_TOOLS_ITEMS: Final = "tools_items"
CONF_GAMES_ITEMS: Final = "games_items"
CONF_ACTIVITY_CARD: Final = "activity_card"
CONF_ACTIVITY_SOURCES: Final = "activity_sources"
CONF_WALLPAPER_MODE: Final = "wallpaper_mode"
CONF_WALLPAPER_SOURCE: Final = "wallpaper_source"
CONF_WALLPAPER_COLLECTION: Final = "wallpaper_collection"
CONF_WALLPAPER_FAVORITES: Final = "wallpaper_favorites"
CONF_WALLPAPER_CYCLE_MINUTES: Final = "wallpaper_cycle_minutes"
CONF_SCREENSAVER_PHOTO_MODE: Final = "screensaver_photo_mode"
CONF_SCREENSAVER_PHOTO_SOURCE: Final = "screensaver_photo_source"
CONF_SCREENSAVER_PHOTO_COLLECTION: Final = "screensaver_photo_collection"
CONF_SCREENSAVER_PHOTO_IDS: Final = "screensaver_photo_ids"
CONF_SCREENSAVER_CYCLE_MINUTES: Final = "screensaver_cycle_minutes"
CONF_SCREENSAVER_SHUFFLE: Final = "screensaver_shuffle"
CONF_CUSTOM_COLORS: Final = "custom_colors"
CONF_THEME_COLOR_HEX: Final = "theme_color_hex"
CONF_DOORBELL_NOISE_REDUCTION: Final = "doorbell_noise_reduction"
CONF_SECURITY_PIN_POLICY: Final = "security_pin_policy"
CONF_SECURITY_PIN_HASH: Final = "security_pin_hash"
CONF_SECURITY_PIN: Final = "security_pin"
CONF_SYSTEM_BLE_UUID: Final = "system_ble_uuid"
CONF_LAN_MEDIA_BASE_URL: Final = "lan_media_base_url"
CONF_STUDIO_ROLE_BINDINGS: Final = "studio_role_bindings"
CONF_IGNORED_DISCOVERED_DEVICES: Final = "ignored_discovered_devices"
CONF_SYSTEM_CONFIG_REV: Final = "system_config_rev"
# Internal transient onboarding markers resolved on the first `device_hello`
CONF_AUTO_GROUP_PENDING: Final = "auto_group_pending"
CONF_AUTO_BLE_PENDING: Final = "auto_ble_pending"

# Active Device Preference Keys imported directly by integration modules
# (full preference catalog lives canonically in `protocol_specs.DEVICE_PREF_KEYS`)
CONF_DO_NOT_DISTURB: Final = "do_not_disturb"
CONF_WORLD_CLOCKS: Final = "world_clocks"
CONF_MUSIC_AUTO_OPEN: Final = "music_auto_open"
CONF_GLASS_STYLE: Final = "glass_style"

# Defaults
DEFAULT_SECURITY_PIN_POLICY: Final = "auto"
DEFAULT_DOORBELL_NOISE_REDUCTION: Final = "light"
DOORBELL_NOISE_REDUCTION_LEVELS: Final[tuple[str, ...]] = ("strong", "light", "off")
# Used only until the Device reports its hardware manifest (screen shape and size live there)
DEFAULT_DISPLAY_SHAPE: Final = "square"
DEFAULT_LIST_SLOT_COUNT: Final = 12
DEFAULT_CARD_SLOT_COUNT: Final = 4
DEFAULT_BLE_BEACON_ENABLED: Final = True
DEFAULT_BLE_BEACON_UUID: Final = "4C415454-4552-434F-5245-000000000220"
DEFAULT_BLE_ATTENUATION: Final = 2.2
DEFAULT_BLE_MAX_RADIUS_M: Final = 12.0
DEFAULT_BLE_MAX_VELOCITY_MPS: Final = 3.5
DEFAULT_BLE_AWAY_TIMEOUT_S: Final = 180
DEFAULT_BLE_AUTO_SWITCH: Final = True
DEFAULT_SYNC_DEVICE_AREA: Final = True
DEFAULT_AREA_FOLLOW_DWELL_S: Final = 10
DEFAULT_AREA_HANDOFF: Final = False
# Home Activity Card: protocol_v1.json defaults.activity_card / defaults.activity_sources (checked by the tests)
DEFAULT_ACTIVITY_CARD: Final = True
DEFAULT_WALLPAPER_MODE: Final = "off"
DEFAULT_WALLPAPER_COLLECTION: Final = ""
DEFAULT_WALLPAPER_CYCLE_MINUTES: Final = 0
DEFAULT_SCREENSAVER_PHOTO_MODE: Final = "collection"
DEFAULT_SCREENSAVER_PHOTO_COLLECTION: Final = "__all__"
DEFAULT_SCREENSAVER_CYCLE_MINUTES: Final = 5
DEFAULT_SCREENSAVER_SHUFFLE: Final = False
DEFAULT_ART_SIZE: Final = 480  # artwork edge until the Device reports its hardware manifest
WALLPAPER_MAX_DIM: Final = 1280  # native wallpaper ceiling for 1280x800 / 1024x600 high-resolution displays
DAY_NIGHT_SKY_PRESET_ID: Final = "preset:day_night_sky"
DAY_NIGHT_SKY_NATIVE_URL: Final = "latter://day_night_sky"

# Public Home Assistant Services (`latter.<service>` — strictly matches services.yaml)
SERVICE_NOTIFY: Final = "notify"
SERVICE_INTERCOM_BROADCAST: Final = "intercom_broadcast"
SERVICE_SET_ACTIVE_AREA: Final = "set_active_area"
SERVICE_SET_ACTIVE_SPEAKER: Final = "set_active_speaker"
SERVICE_RESET_DEVICE: Final = "reset_device"
SERVICE_NAVIGATE: Final = "navigate"
SERVICE_DUMP_BLE_DIAGNOSTICS: Final = "dump_ble_diagnostics"
PUBLIC_SERVICES: Final[tuple[str, ...]] = (
    SERVICE_NOTIFY,
    SERVICE_INTERCOM_BROADCAST,
    SERVICE_SET_ACTIVE_AREA,
    SERVICE_SET_ACTIVE_SPEAKER,
    SERVICE_RESET_DEVICE,
    SERVICE_NAVIGATE,
    SERVICE_DUMP_BLE_DIAGNOSTICS,
)

# Private Bound Firmware Event RPC Methods (`esphome.latter_rpc` -> LatterRpcDispatcher)
RPC_DEVICE_HELLO: Final = "device_hello"
RPC_DEVICE_TELEMETRY: Final = "device_telemetry"
RPC_DISPLAY_STATE: Final = "display_state"
RPC_MUSIC_BROWSE: Final = "music_browse"
RPC_SET_ACTIVE_SPEAKER: Final = "set_active_speaker"
RPC_MEDIA_COMMAND: Final = "media_command"
RPC_MEDIA_VOLUME: Final = "media_volume"
RPC_AREA_BROWSE: Final = "area_browse"
RPC_AREA_ACTION: Final = "area_action"
RPC_SET_ACTIVE_AREA: Final = "set_active_area"
RPC_REMOTE_ACTION: Final = "remote_action"
RPC_CALENDAR_FETCH: Final = "calendar_fetch"
RPC_CALENDAR_CREATE_EVENT: Final = "calendar_create_event"
RPC_CALENDAR_DELETE_EVENT: Final = "calendar_delete_event"
RPC_INTERCOM_BROADCAST: Final = "intercom_broadcast"
RPC_INTERCOM_CALL: Final = "intercom_call"
RPC_SAVE_CUSTOM_COLOR: Final = "save_custom_color"
RPC_SHORTCUT_ACTION: Final = "shortcut_action"
RPC_SET_DEVICE_PREFS: Final = "set_device_prefs"
RPC_TIMER_ALARM_STATE: Final = "timer_alarm_state"
RPC_TIMER_ACTION: Final = "timer_action"
RPC_VERIFY_SETTINGS_PIN: Final = "verify_settings_pin"

ALL_RPC_METHODS: Final[tuple[str, ...]] = (
    RPC_DEVICE_HELLO,
    RPC_DEVICE_TELEMETRY,
    RPC_DISPLAY_STATE,
    RPC_MUSIC_BROWSE,
    RPC_SET_ACTIVE_SPEAKER,
    RPC_MEDIA_COMMAND,
    RPC_MEDIA_VOLUME,
    RPC_AREA_BROWSE,
    RPC_AREA_ACTION,
    RPC_SET_ACTIVE_AREA,
    RPC_REMOTE_ACTION,
    RPC_CALENDAR_FETCH,
    RPC_CALENDAR_CREATE_EVENT,
    RPC_CALENDAR_DELETE_EVENT,
    RPC_INTERCOM_BROADCAST,
    RPC_INTERCOM_CALL,
    RPC_SAVE_CUSTOM_COLOR,
    RPC_SHORTCUT_ACTION,
    RPC_SET_DEVICE_PREFS,
    RPC_TIMER_ALARM_STATE,
    RPC_TIMER_ACTION,
    RPC_VERIFY_SETTINGS_PIN,
)
if set(ALL_RPC_METHODS) != set(PROTOCOL_V1_DATA["rpc_methods"].keys()):
    raise RuntimeError("const.py ALL_RPC_METHODS is out of sync with protocol_v1.json rpc_methods")

# HTTP Endpoints (Artwork, Wallpaper, Wallpaper Upload, Camera Snapshot, Camera Stream/Grid/Audio)
API_ARTWORK_PROXY_PATH: Final = "/api/latter/artwork/{target_device}"
API_WALLPAPER_PROXY_PATH: Final = "/api/latter/wallpaper/{target_device}"
API_WALLPAPER_UPLOAD_PATH: Final = "/api/latter/wallpaper/upload"
API_CAMERA_PROXY_PATH: Final = "/api/latter/camera/{target_device}"
API_CAMERA_STREAM_PATH: Final = "/api/latter/camera_stream/{target_device}"
API_CAMERA_GRID_PATH: Final = "/api/latter/camera_grid/{target_device}"
API_INTERCOM_WS_PATH: Final = "/api/latter/intercom/ws/{target_device}"
API_INTERCOM_DOORBELL_TX_PATH: Final = "/api/latter/intercom/tx/{call_id}"

# Feed refresh intervals
FORECAST_REFRESH_INTERVAL_MINUTES: Final = 30
CALENDAR_REFRESH_INTERVAL_MINUTES: Final = 15

GLOBAL_STORAGE_KEY: Final = "latter.site"

# Multi-Site & Device Groups
CONF_SITE_ID: Final = "site_id"
DEFAULT_SITE_ID: Final = "primary"
CONF_DEVICE_GROUP: Final = "device_group"
DEFAULT_DEVICE_GROUP: Final = "custom"
CONF_DEVICE_GROUPS: Final = "device_groups"

# Area Sensor Fusion, Ambient Light, Pinned Controls & Event Bus
CONF_AREA_FUSION_CONFIG: Final = "area_fusion_config"
CONF_AREA_ILLUMINANCE_CONFIG: Final = "area_illuminance_config"
CONF_AREA_CLIMATE_CONFIG: Final = "area_climate_config"
CONF_AREA_PINNED_ENTITIES: Final = "area_pinned_entities"
DEFAULT_AREA_DARK_LUX: Final = 0.5
DEFAULT_AREA_BRIGHT_LUX: Final = 40.0
AMBIENT_LIGHT_DEADBAND_PCT: Final = 4
EVENT_LATTER: Final = "latter_event"
TRANSFER_HOLD_WINDOW_SECONDS: Final = 6.0

STORED_GLOBAL_CONFIG_KEYS: Final[frozenset[str]] = frozenset(
    (
        *GLOBAL_CONFIG_KEYS,
        "hmac_secret_hex",
        CONF_SECURITY_PIN_HASH,
        CONF_SYSTEM_CONFIG_REV,
    )
)

# Special values for `target_device` in `latter.notify`, `latter.intercom_broadcast`, and `latter.navigate`
TARGET_ALL: Final = "all"
TARGET_OCCUPIED_AREAS: Final = "occupied_areas"

TargetKind = Literal["none", "all", "occupied_areas", "person", "device"]


_BEACON_MAJOR_PRIMARY: Final[int] = 1
_BEACON_MAJOR_MIN_SECONDARY: Final[int] = 2
_BEACON_MAJOR_SPAN_SECONDARY: Final[int] = 65533  # 2..65534 inclusive
_BEACON_MINOR_MIN_DERIVED: Final[int] = 100
_BEACON_MINOR_MAX_U16: Final[int] = 65534
_BEACON_MINOR_SPAN_DERIVED: Final[int] = 65435  # 100..65534 inclusive


def derive_device_beacon_uuid(system_uuid: str, device_seed: str = "") -> str:
    """Return the shared Site-wide 128-bit BLE iBeacon UUID for all Latter Devices in a Site."""
    _ = device_seed
    clean_sys = str(system_uuid or "").strip()
    if not clean_sys:
        return DEFAULT_BLE_BEACON_UUID
    try:
        return str(uuid.UUID(clean_sys)).upper()
    except ValueError:
        return DEFAULT_BLE_BEACON_UUID


def derive_site_beacon_major(site_id: str) -> int:
    """Derive a deterministic u16 iBeacon Major for `site_id` (`1` for `primary`, `2..65534` otherwise)."""
    clean_site = str(site_id or "").strip().lower() or DEFAULT_SITE_ID
    if clean_site == DEFAULT_SITE_ID:
        return _BEACON_MAJOR_PRIMARY
    digest = hashlib.sha256(f"latter-site-major:{clean_site}".encode()).digest()[:4]
    return _BEACON_MAJOR_MIN_SECONDARY + (
        int.from_bytes(digest, "big") % _BEACON_MAJOR_SPAN_SECONDARY
    )


def derive_device_beacon_minor(
    device_seed: str,
    reserved_minors: Collection[int] = (),
) -> int:
    """Derive a deterministic collision-free u16 iBeacon Minor (`100..65534`) avoiding board defaults `1..99`."""
    clean_seed = str(device_seed or "").strip().lower() or "default"
    reserved = {
        int(val)
        for val in reserved_minors
        if _BEACON_MINOR_MIN_DERIVED <= int(val) <= _BEACON_MINOR_MAX_U16
    }
    digest = hashlib.sha256(f"latter-device-minor:{clean_seed}".encode()).digest()[:4]
    base_offset = int.from_bytes(digest, "big") % _BEACON_MINOR_SPAN_DERIVED
    for step in range(_BEACON_MINOR_SPAN_DERIVED):
        candidate = _BEACON_MINOR_MIN_DERIVED + (
            (base_offset + step) % _BEACON_MINOR_SPAN_DERIVED
        )
        if candidate not in reserved:
            return candidate
    raise RuntimeError("Exhausted BLE beacon minor space (100..65534)")


def normalize_device_slug(raw_slug: str) -> str:
    """Normalize an ESPHome device name or slug to lowercase underscore format."""
    norm = re.sub(r"[^a-z0-9]+", "_", raw_slug.strip().lower()).strip("_")
    return norm or "esphome_device"


def normalize_noise_reduction(level: str | None) -> str:
    """Return a valid doorbell noise-reduction level (`strong`, `light`, `off`), else the default."""
    val = str(level or "").strip().lower()
    return val if val in DOORBELL_NOISE_REDUCTION_LEVELS else DEFAULT_DOORBELL_NOISE_REDUCTION


def target_kind(value: object) -> TargetKind:
    """Classify a `target_device` value."""
    text = str(value or "").strip().lower()
    if not text:
        return "none"
    if text == TARGET_ALL:
        return "all"
    if text == TARGET_OCCUPIED_AREAS:
        return "occupied_areas"
    if text.startswith("person."):
        return "person"
    return "device"
