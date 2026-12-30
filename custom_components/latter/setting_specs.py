"""Unified declarative `SettingSpec` registry for Latter System and Device settings (pure stdlib)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

from .protocol_specs import DEVICE_PREF_SPECS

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


_SYSTEM_SETTING_SPECS: Final[tuple[SettingSpec, ...]] = (
    # System entity references
    SettingSpec("weather_entity", "system", "entity"),
    SettingSpec("tts_entity", "system", "entity"),
    # Core System settings (editable via save_system_config and exported in backups)
    SettingSpec("alarm_entities", "system", "system_setting"),
    SettingSpec("camera_entities", "system", "system_setting"),
    SettingSpec("camera_configs", "system", "system_setting"),
    SettingSpec("thermostat_entities", "system", "system_setting"),
    SettingSpec("lock_entities", "system", "system_setting"),
    SettingSpec("garage_entities", "system", "system_setting"),
    SettingSpec("vacuum_entities", "system", "system_setting"),
    SettingSpec("broadcast_speakers", "system", "system_setting"),
    SettingSpec("broadcast_phrases", "system", "system_setting"),
    SettingSpec("doorbell_reply_phrases", "system", "system_setting"),
    SettingSpec("volume_overrides", "system", "system_setting"),
    SettingSpec("ble_attenuation", "system", "system_setting"),
    SettingSpec("ble_max_radius_m", "system", "system_setting"),
    SettingSpec("ble_max_velocity_mps", "system", "system_setting"),
    SettingSpec("ble_away_timeout_s", "system", "system_setting"),
    SettingSpec("remotes_list", "system", "system_setting"),
    SettingSpec("remote_groups", "system", "system_setting"),
    SettingSpec("calendar_entities", "system", "system_setting"),
    SettingSpec("custom_colors", "system", "system_setting"),
    SettingSpec("doorbell_noise_reduction", "system", "system_setting"),
    SettingSpec("area_pinned_entities", "system", "system_setting"),
    # Backup-exported System state edited by dedicated domain commands
    SettingSpec("ble_scanner_offsets", "system", "backup_extra", backup_extra=True),
    SettingSpec("ble_area_signatures", "system", "backup_extra", backup_extra=True),
    SettingSpec("device_groups", "system", "backup_extra", backup_extra=True),
    SettingSpec("area_fusion_config", "system", "backup_extra", backup_extra=True),
    SettingSpec("area_illuminance_config", "system", "backup_extra", backup_extra=True),
    SettingSpec("area_climate_config", "system", "backup_extra", backup_extra=True),
    SettingSpec("system_ble_uuid", "system", "backup_extra", backup_extra=True),
    SettingSpec("ignored_discovered_devices", "system", "backup_extra", backup_extra=True),
)

_DEVICE_SETTING_SPECS: Final[tuple[SettingSpec, ...]] = (
    # Non-editable Device metadata still included in portable backup bundles
    SettingSpec("device_slug", "device", "device_meta", editable=False, exportable=True),
    SettingSpec("site_id", "device", "device_meta", editable=False, exportable=True),
    # Device text settings
    SettingSpec("device_group", "device", "device_text", text_setting=True),
    SettingSpec("device_remote_group", "device", "device_text", text_setting=True),
    SettingSpec("default_speaker", "device", "device_text", text_setting=True),
    SettingSpec("ma_player_entity", "device", "device_text", text_setting=True),
    SettingSpec("default_area", "device", "device_text", text_setting=True),
    SettingSpec("ble_beacon_uuid", "device", "device_text", text_setting=True),
    SettingSpec("ble_target_address", "device", "device_text", text_setting=True),
    SettingSpec("ble_category", "device", "device_text", text_setting=True),
    SettingSpec("assigned_person", "device", "device_text", text_setting=True),
    SettingSpec("area_categories", "device", "device_text", text_setting=True),
    SettingSpec("home_categories", "device", "device_text", text_setting=True),
    SettingSpec("tools_items", "device", "device_text", text_setting=True),
    SettingSpec("games_items", "device", "device_text", text_setting=True),
    SettingSpec("activity_sources", "device", "device_text", text_setting=True),
    SettingSpec("wallpaper_mode", "device", "device_text", text_setting=True),
    SettingSpec("wallpaper_source", "device", "device_text", text_setting=True),
    SettingSpec("wallpaper_collection", "device", "device_text", text_setting=True),
    SettingSpec("screensaver_photo_mode", "device", "device_text", text_setting=True),
    SettingSpec("screensaver_photo_source", "device", "device_text", text_setting=True),
    SettingSpec("screensaver_photo_collection", "device", "device_text", text_setting=True),
    SettingSpec(
        "security_pin_policy",
        "device",
        "device_text",
        text_setting=True,
        sensitive_perimeter=True,
    ),
    # Device boolean settings
    SettingSpec("native_ble_tracking", "device", "device_bool", bool_setting=True),
    SettingSpec("ble_auto_switch", "device", "device_bool", bool_setting=True),
    SettingSpec("sync_device_area", "device", "device_bool", bool_setting=True),
    SettingSpec("area_handoff", "device", "device_bool", bool_setting=True),
    SettingSpec("activity_card", "device", "device_bool", bool_setting=True),
    SettingSpec("screensaver_shuffle", "device", "device_bool", bool_setting=True),
    # Structured / numeric Device settings
    SettingSpec("dock_items", "device", "device_setting"),
    SettingSpec("pinned_items", "device", "device_setting"),
    SettingSpec("pinned_page_titles", "device", "device_setting"),
    SettingSpec("broadcast_speaker_entities", "device", "device_setting"),
    SettingSpec("camera_visible_entities", "device", "device_setting"),
    SettingSpec("camera_carousel_entities", "device", "device_setting"),
    SettingSpec("camera_pinned_entity", "device", "device_setting"),
    SettingSpec("screensaver_camera_entity", "device", "device_setting"),
    SettingSpec("screensaver_camera_grid_entities", "device", "device_setting"),
    SettingSpec("wallpaper_favorites", "device", "device_setting"),
    SettingSpec("wallpaper_cycle_minutes", "device", "device_setting"),
    SettingSpec("screensaver_photo_ids", "device", "device_setting"),
    SettingSpec("screensaver_cycle_minutes", "device", "device_setting"),
    SettingSpec("device_custom_color", "device", "device_setting"),
    SettingSpec("area_follow_dwell_s", "device", "device_setting"),
    SettingSpec("ble_ref_power", "device", "device_setting"),
    SettingSpec("ble_device_attenuation", "device", "device_setting"),
    SettingSpec("ble_device_max_radius_m", "device", "device_setting"),
    SettingSpec("ble_device_away_timeout_s", "device", "device_setting"),
    # Protocol v1 per-Device preferences (weather_sim_condition is ephemeral debug-only)
    *tuple(
        SettingSpec(
            spec.key,
            "device",
            "device_pref",
            exportable=(spec.key != "weather_sim_condition"),
            sensitive_perimeter=(spec.key == "settings_access_policy"),
        )
        for spec in DEVICE_PREF_SPECS
    ),
    # Non-exportable secret keys guarded by perimeter security checks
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
    ),
)

SETTING_SPECS: Final[tuple[SettingSpec, ...]] = (
    *_SYSTEM_SETTING_SPECS,
    *_DEVICE_SETTING_SPECS,
)
SETTING_SPEC_MAP: Final[dict[str, SettingSpec]] = {
    spec.key: spec for spec in SETTING_SPECS
}

# Canonical derived key sets (single source of truth across const.py, settings_cleaners.py, backup.py, state_gates.py)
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
