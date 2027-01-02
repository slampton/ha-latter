// AUTO-GENERATED FROM protocol_v1.json + studio_contract.json BY tools/gen_studio_schema.py — DO NOT EDIT MANUALLY.

export const STUDIO_REV = 96;
export const PROTOCOL_REV = 4;
export const MIN_PROTOCOL_REV = 4;

export const PROTOCOL_CAP_BITS = {
  "icon_cache": 0,
  "two_way_audio": 1,
  "games": 2,
} as const;

export const PROTOCOL_LIMITS = {
  rpc_max_payload_bytes: 16384,
  pin_min_digits: 4,
  pin_max_digits: 12,
  pin_session_key_bytes: 32,
  alarms_panels_max: 8,
  thermostats_max_records: 32,
  locks_max_records: 32,
  garages_max_records: 16,
  vacuums_max_records: 16,
  area_climates_max_records: 16,
  home_hub_chunk_size: 16,
  home_hub_max_chunks: 12,
  hub_entity_name_max_bytes: 32,
  hub_entity_state_max_bytes: 24,
  broadcast_phrases_max_records: 32,
  broadcast_phrase_max_bytes: 64,
  cameras_max_records: 64,
  cameras_chunk_size: 12,
  cameras_max_chunks: 8,
  camera_name_max_bytes: 32,
  doorbell_reply_phrases_max_records: 32,
  doorbell_reply_phrase_max_bytes: 64,
  screensaver_camera_grid_max: 4,
  remotes_max_records: 64,
  remote_chunk_size: 16,
  remote_max_chunks: 8,
  remote_label_max_bytes: 32,
  remote_text_max_bytes: 120,
  forecast_max_records: 5,
  forecast_cond_max_bytes: 24,
  calendar_summary_max_records: 5,
  calendar_summary_time_max_bytes: 16,
  calendar_summary_title_max_bytes: 48,
  calendar_summary_location_max_bytes: 64,
  calendar_sources_max_records: 8,
  calendar_source_label_max_bytes: 32,
  calendar_locations_max_records: 12,
  calendar_location_max_bytes: 64,
  calendar_window_max_events: 128,
  calendar_window_chunk_size: 10,
  calendar_window_max_chunks: 16,
  calendar_window_uid_max_bytes: 96,
  calendar_window_title_max_bytes: 64,
  calendar_window_location_max_bytes: 64,
  calendar_window_desc_max_bytes: 160,
  calendar_entity_id_max_bytes: 128,
  world_clocks_max: 4,
  clock_label_max_bytes: 32,
  iana_zone_max_bytes: 48,
  alarms_max: 6,
  timers_max: 6,
  dock_items_max: 24,
  pinned_items_max: 256,
  shortcuts_chunk_size: 16,
  shortcuts_max_chunks: 32,
  shortcut_label_max_chars: 24,
  shortcut_value_text_max_bytes: 24,
  pinned_page_title_max_chars: 24,
  pinned_page_titles_max: 32,
  pinned_grid_max_pages: 32,
  pinned_grid_max_cols: 4,
  pinned_grid_max_rows: 3,
  lyrics_max_lines: 128,
  lyrics_chunk_size: 32,
  lyrics_max_chunks: 16,
  lyrics_track_title_max_bytes: 96,
  lyrics_track_artist_max_bytes: 64,
  lyrics_line_max_bytes: 200,
  alert_queue_max: 8,
  notify_duration_min_s: 2,
  notify_duration_max_s: 60,
  notify_duration_default_s: 8,
  notify_title_max_bytes: 64,
  notify_message_max_bytes: 160,
  icon_pack_chunk_size: 16,
  icon_pack_max_bytes: 1024,
  intercom_peers_max: 32,
  intercom_peer_name_max_bytes: 32,
} as const;

export const STUDIO_LIMITS = {
  entity_id_max_len: 128,
  area_id_max_len: 64,
  device_text_max_len: 256,
  system_cameras_max: 128,
  system_remotes_max: 128,
  remote_groups_max: 128,
  remote_group_remotes_max: 64,
  remote_group_name_max_len: 64,
  volume_overrides_max: 128,
  broadcast_speakers_max: 128,
  area_pinned_entities_max: 24,
  custom_colors_max: 24,
  custom_color_name_max_len: 48,
  ignored_discovered_max: 100,
  backup_scanner_offsets_max: 256,
  backup_areas_max: 256,
  backup_device_groups_max: 128,
  device_group_id_max_len: 48,
  device_group_name_max_len: 64,
  device_group_desc_max_len: 200,
  photo_library_max: 500,
  photo_pool_ids_max: 500,
  photo_collections_max: 64,
  photo_collection_name_max_len: 48,
  photo_name_max_len: 64,
  wallpaper_upload_max_bytes: 15728640,
  media_import_batch_max: 100,
  wallpaper_original_max_edge: 2560,
  announce_title_max_len: 64,
  announce_message_max_len: 500,
  doorbell_test_reply_max_len: 160,
  ble_signature_spots_max: 6,
  ble_offset_max_db: 25,
  ble_ref_power_min_dbm: -90,
  ble_ref_power_max_dbm: -30,
  ble_attenuation_min: 1.5,
  ble_attenuation_max: 4.5,
  ble_max_radius_min_m: 2.0,
  ble_max_radius_max_m: 50.0,
  ble_max_velocity_min_mps: 0.5,
  ble_max_velocity_max_mps: 15.0,
  ble_away_timeout_min_s: 30,
  ble_away_timeout_max_s: 900,
  area_follow_dwell_min_s: 3,
  area_follow_dwell_max_s: 60,
  fusion_threshold_min_pct: 20,
  fusion_threshold_max_pct: 95,
  illuminance_dark_lux_min: 0.0,
  illuminance_dark_lux_max: 500.0,
  illuminance_bright_lux_min: 1.0,
  illuminance_bright_lux_max: 100000.0,
  half_step_volume_entities_max: 128,
  persisted_matched_ble_addresses_max: 8,
  intercom_calls_max: 4,
  intercom_ring_timeout_s: 30,
  intercom_max_duration_s: 300,
  camera_stream_subscribers_max: 32,
  camera_stream_subscribers_per_device_max: 4,
  photo_library_page_size_max: 72,
  lan_media_base_url_max_len: 256,
  studio_role_bindings_max: 64,
  studio_user_id_max_len: 128,
} as const;

export interface WakeWordPresetSpec {
  readonly id: string;
  readonly name: string;
  readonly sensKey: string;
  readonly cutoffKey: string;
  readonly presets: Readonly<{
    slightly_sensitive: number;
    moderately_sensitive: number;
    very_sensitive: number;
  }>;
  readonly verifiedPresets: Readonly<{
    slightly_sensitive: number;
    moderately_sensitive: number;
    very_sensitive: number;
  }>;
}

export const WAKE_WORD_PRESETS_CATALOG: ReadonlyArray<WakeWordPresetSpec> = [
  {id: "okay_nabu", name: "Okay Nabu", sensKey: "ww_sens_okay_nabu", cutoffKey: "ww_cutoff_okay_nabu", presets: {"slightly_sensitive": 217, "moderately_sensitive": 176, "very_sensitive": 143}, verifiedPresets: {"slightly_sensitive": 128, "moderately_sensitive": 102, "very_sensitive": 77}},
  {id: "hey_jarvis", name: "Hey Jarvis", sensKey: "ww_sens_hey_jarvis", cutoffKey: "ww_cutoff_hey_jarvis", presets: {"slightly_sensitive": 247, "moderately_sensitive": 235, "very_sensitive": 212}, verifiedPresets: {"slightly_sensitive": 128, "moderately_sensitive": 102, "very_sensitive": 77}},
  {id: "hey_mycroft", name: "Hey Mycroft", sensKey: "ww_sens_hey_mycroft", cutoffKey: "ww_cutoff_hey_mycroft", presets: {"slightly_sensitive": 253, "moderately_sensitive": 242, "very_sensitive": 237}, verifiedPresets: {"slightly_sensitive": 128, "moderately_sensitive": 102, "very_sensitive": 77}},
];

export const ALLOWED_DEVICE_ACTIONS: ReadonlyArray<string> = [
  "restart",
  "find_my",
  "activate_screensaver",
  "deactivate_screensaver",
  "set_profiler_on",
  "set_profiler_off",
  "request_telemetry",
  "trigger_va",
  "dismiss_ringing",
  "cancel_timer",
  "reset_stopwatch",
];

const SYSTEM_WS_COMMAND_LIST = [
  "set_ble_scanner_offset",
  "set_area_fusion",
  "set_area_illuminance",
  "set_area_climate",
  "calibrate_area_illuminance",
  "capture_ble_area_signature",
  "clear_ble_area_signature",
  "send_announcement",
  "check_system_updates",
  "clear_internal_logs",
  "remove_device",
  "add_latter_device",
  "ignore_discovered_device",
  "unignore_discovered_device",
  "add_ble_device",
  "create_device_group",
  "delete_device_group",
  "update_group_baseline",
  "apply_batch_device_setting",
  "test_doorbell_speaker",
  "mint_camera_preview_url",
  "delete_photo",
  "create_photo_collection",
  "rename_photo_collection",
  "delete_photo_collection",
  "update_photo_metadata",
  "bulk_update_photos",
  "browse_photo_library",
  "browse_media_folder",
  "import_media_photos",
  "save_system_config",
  "rotate_signing_key",
  "set_security_pin",
  "export_system_backup",
  "import_system_backup",
] as const;

export type SystemWsCommand = (typeof SYSTEM_WS_COMMAND_LIST)[number];

export const SYSTEM_WS_COMMANDS: ReadonlySet<string> = new Set(SYSTEM_WS_COMMAND_LIST);

const DEVICE_WS_COMMAND_LIST = [
  "esphome_entity_action",
  "device_action",
  "set_device_photo_pool",
  "save_device_config",
  "copy_pinned_from_device",
  "export_device_backup",
  "import_device_backup",
  "reset_device",
] as const;

export type DeviceWsCommand = (typeof DEVICE_WS_COMMAND_LIST)[number];

export const DEVICE_WS_COMMANDS: ReadonlySet<string> = new Set(DEVICE_WS_COMMAND_LIST);

export const GROUP_DRIFT_EXEMPT_KEYS: ReadonlySet<string> = new Set([
  "screensaver_brightness",
]);

export interface CatalogItem {
  token: string;
  label: string;
  group?: string;
  dockOnly?: boolean;
  capability?: string;
}

export const SHORTCUT_ROUTES_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "app:pinned", label: "Pinned", group: "Apps", dockOnly: true},
  {token: "app:music", label: "Music", group: "Apps"},
  {token: "app:home_hub", label: "Home Hub", group: "Apps"},
  {token: "app:cameras", label: "Cameras", group: "Apps"},
  {token: "app:area", label: "Area Control", group: "Apps"},
  {token: "app:remote", label: "Remote", group: "Apps"},
  {token: "app:weather", label: "Sky & Weather", group: "Apps"},
  {token: "app:time", label: "Time", group: "Apps"},
  {token: "app:calendar", label: "Calendar", group: "Apps"},
  {token: "app:tools", label: "Tools", group: "Apps"},
  {token: "app:games", label: "Games", group: "Apps"},
  {token: "app:clock", label: "Clock Face", group: "Apps"},
  {token: "home_hub:alarm", label: "Security Alarm", group: "Home hub"},
  {token: "home_hub:intercom", label: "Broadcast", group: "Home hub"},
  {token: "home_hub:thermostat", label: "Thermostat", group: "Home hub"},
  {token: "home_hub:entry", label: "Entry & Garage", group: "Home hub"},
  {token: "home_hub:vacuum", label: "Robot Vacuum", group: "Home hub"},
  {token: "cameras:grid", label: "Cameras: Grid", group: "Cameras"},
  {token: "cameras:single", label: "Cameras: Live", group: "Cameras"},
  {token: "cameras:carousel", label: "Cameras: Carousel", group: "Cameras"},
  {token: "cameras:pinned", label: "Cameras: Pinned", group: "Cameras"},
  {token: "area:picker", label: "Switch Area", group: "Area control"},
  {token: "area:pinned", label: "Area: Pinned", group: "Area control"},
  {token: "area:scene", label: "Area: Scenes", group: "Area control"},
  {token: "area:light", label: "Area: Lights", group: "Area control"},
  {token: "area:cover", label: "Area: Blinds & Curtains", group: "Area control"},
  {token: "area:fan", label: "Area: Fans", group: "Area control"},
  {token: "area:switch", label: "Area: Switches", group: "Area control"},
  {token: "area:climate", label: "Area: Climate", group: "Area control"},
  {token: "area:media", label: "Area: Media", group: "Area control"},
  {token: "weather:current", label: "Current Weather", group: "Sky & weather"},
  {token: "weather:forecast", label: "5-Day Forecast", group: "Sky & weather"},
  {token: "weather:sun", label: "Sun Path", group: "Sky & weather"},
  {token: "weather:moon", label: "Moon Phase", group: "Sky & weather"},
  {token: "time:clock", label: "World Clocks", group: "Time"},
  {token: "time:timers", label: "Timers", group: "Time"},
  {token: "time:alarms", label: "Alarms", group: "Time"},
  {token: "time:stopwatch", label: "Stopwatch", group: "Time"},
  {token: "calendar:overview", label: "Upcoming Events", group: "Calendar"},
  {token: "calendar:day", label: "Day View", group: "Calendar"},
  {token: "calendar:week", label: "Week View", group: "Calendar"},
  {token: "calendar:month", label: "Month View", group: "Calendar"},
  {token: "music:speakers", label: "Speakers", group: "Music"},
  {token: "music:library", label: "Music Library", group: "Music"},
  {token: "music:favorites", label: "Favorites", group: "Music"},
  {token: "music:playlists", label: "Playlists", group: "Music"},
  {token: "music:queue", label: "Playback Queue", group: "Music"},
  {token: "music:album_tracks", label: "Album Tracks", group: "Music"},
  {token: "music:lyrics", label: "Music Lyrics", group: "Music"},
  {token: "music:info", label: "Track Info", group: "Music"},
  {token: "remote:devices", label: "Remote Devices", group: "Remote"},
  {token: "tools:stopwatch", label: "Chronograph", group: "Tools", capability: "round"},
  {token: "tools:level", label: "Bubble Level", group: "Tools", capability: "imu"},
  {token: "tools:flashlight", label: "Flashlight", group: "Tools"},
  {token: "tools:calculator", label: "Calculator", group: "Tools"},
  {token: "tools:dice", label: "Dice Roll", group: "Tools"},
  {token: "tools:coin_flip", label: "Coin Flip", group: "Tools"},
  {token: "games:marbles", label: "Marbles", group: "Games", capability: "imu"},
  {token: "games:archery", label: "Archery", group: "Games", capability: "imu"},
  {token: "games:bricks", label: "Bricks", group: "Games"},
  {token: "games:blocks", label: "Blocks", group: "Games", capability: "no_imu"},
  {token: "games:drop_four", label: "Drop Four", group: "Games", capability: "no_imu"},
  {token: "settings:display", label: "Display", group: "Settings"},
  {token: "settings:interface", label: "Interface", group: "Settings"},
  {token: "settings:audio", label: "Audio", group: "Settings"},
  {token: "settings:power", label: "Power", group: "Settings"},
  {token: "settings:presence", label: "Presence", group: "Settings"},
  {token: "settings:system", label: "System", group: "Settings"},
  {token: "settings:update", label: "Software Update", group: "Settings"},
  {token: "settings:info", label: "Device Info", group: "Settings"},
];

export const ACTIVITY_SOURCES_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "calendar", label: "Calendar"},
  {token: "music_queue", label: "Music queue"},
  {token: "stopwatch", label: "Stopwatch"},
  {token: "alarms", label: "Alarms"},
  {token: "timers", label: "Timers"},
];

export const AREA_CATEGORIES_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "pinned", label: "Pinned"},
  {token: "scene", label: "Scenes"},
  {token: "light", label: "Lights"},
  {token: "cover", label: "Blinds & curtains"},
  {token: "fan", label: "Fans"},
  {token: "switch", label: "Switches"},
  {token: "climate", label: "Climate"},
  {token: "media", label: "Media"},
];

export const HOME_CATEGORIES_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "alarm", label: "Security alarm"},
  {token: "intercom", label: "Broadcast"},
  {token: "thermostat", label: "Thermostat"},
  {token: "entry", label: "Entry & garage"},
  {token: "vacuum", label: "Robot vacuum"},
];

export const TOOLS_ITEMS_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "stopwatch", label: "Chronograph", capability: "round"},
  {token: "level", label: "Bubble level", capability: "imu"},
  {token: "flashlight", label: "Flashlight"},
  {token: "calculator", label: "Calculator"},
  {token: "dice", label: "Dice roll"},
  {token: "coin_flip", label: "Coin flip"},
];

export const GAMES_ITEMS_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "blocks", label: "Blocks", capability: "no_imu"},
  {token: "drop_four", label: "Drop Four", capability: "no_imu"},
  {token: "marbles", label: "Marbles", capability: "imu"},
  {token: "archery", label: "Archery", capability: "imu"},
  {token: "bricks", label: "Bricks"},
];

export const SHORTCUT_BADGE_STYLES_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "glass", label: "Frosted glass"},
  {token: "inverted", label: "Inverted badge"},
];

export const SHORTCUT_ACCENTS_CATALOG: ReadonlyArray<CatalogItem> = [
  {token: "default", label: "Default"},
  {token: "primary", label: "Theme"},
  {token: "gold", label: "Amber"},
  {token: "green", label: "Green"},
  {token: "red", label: "Red"},
  {token: "orange", label: "Orange"},
];

export const SHORTCUT_DOMAIN_ACTIONS: Readonly<Record<string, ReadonlyArray<string>>> = {
  "light": ["toggle", "inspect", "turn_on", "turn_off"],
  "switch": ["toggle", "inspect", "turn_on", "turn_off"],
  "input_boolean": ["toggle", "inspect", "turn_on", "turn_off"],
  "fan": ["toggle", "inspect", "turn_on", "turn_off"],
  "cover": ["toggle", "inspect", "open_cover", "close_cover", "stop_cover"],
  "valve": ["toggle", "open_valve", "close_valve", "stop_valve"],
  "scene": ["turn_on"],
  "script": ["turn_on", "turn_off"],
  "automation": ["trigger", "toggle", "turn_on", "turn_off"],
  "button": ["press"],
  "input_button": ["press"],
  "lock": ["lock", "unlock", "open"],
  "alarm_control_panel": ["disarm", "arm_home", "arm_away", "arm_night", "arm_vacation"],
  "vacuum": ["start", "pause", "return_to_base", "stop", "clean_spot", "locate"],
  "lawn_mower": ["start_mowing", "pause", "dock"],
  "media_player": ["media_play_pause", "turn_on", "turn_off", "media_next_track"],
  "climate": ["inspect", "turn_on", "turn_off"],
  "humidifier": ["toggle", "turn_on", "turn_off"],
  "siren": ["turn_on", "turn_off"],
  "water_heater": ["turn_on", "turn_off"],
  "select": ["select_next", "select_previous"],
  "input_select": ["select_next", "select_previous"],
  "sensor": ["none"],
  "binary_sensor": ["none"],
  "person": ["none"],
  "weather": ["none"],
  "device_tracker": ["none"],
  "counter": ["none"],
  "number": ["none"],
  "input_number": ["none"],
};

export interface GroupArchetypeCapabilitySpec {
  readonly is_round?: boolean | null;
  readonly has_imu?: boolean | null;
  readonly has_battery?: boolean | null;
  readonly has_ble_beacon?: boolean | null;
  readonly is_roaming_device?: boolean | null;
  readonly hw_jpeg?: boolean | null;
  readonly default_hw_jpeg?: boolean;
  readonly grid_cols?: number;
  readonly grid_rows?: number;
}

export const GROUP_ARCHETYPE_CAPABILITIES: Readonly<Record<string, GroupArchetypeCapabilitySpec>> = {
  "pocket_carry": {"is_round": true, "has_imu": true, "has_battery": true, "has_ble_beacon": true, "is_roaming_device": true, "hw_jpeg": false, "grid_cols": 2, "grid_rows": 3},
  "handhelds": {"is_round": false, "has_imu": null, "has_battery": true, "has_ble_beacon": true, "is_roaming_device": true, "hw_jpeg": null, "default_hw_jpeg": true, "grid_cols": 2, "grid_rows": 3},
  "wearables": {"is_round": false, "has_imu": true, "has_battery": true, "has_ble_beacon": true, "is_roaming_device": true, "hw_jpeg": false, "grid_cols": 2, "grid_rows": 3},
  "wall_panels": {"is_round": false, "has_imu": false, "has_battery": false, "has_ble_beacon": true, "is_roaming_device": false, "hw_jpeg": true, "grid_cols": 3, "grid_rows": 3},
};

export interface WorldClockZoneItem {
  iana: string;
  label: string;
}

export const WORLD_CLOCK_ZONES_CATALOG: ReadonlyArray<WorldClockZoneItem> = [
  {iana: "Etc/GMT+12", label: "UTC-12:00 — International Date Line West"},
  {iana: "Pacific/Pago_Pago", label: "UTC-11:00 — Samoa Standard Time (SST)"},
  {iana: "Pacific/Honolulu", label: "UTC-10:00 — Hawaii-Aleutian Standard Time (HST)"},
  {iana: "Pacific/Marquesas", label: "UTC-09:30 — Marquesas Time (MART)"},
  {iana: "America/Anchorage", label: "UTC-09:00 — Alaska Time (AKST/AKDT)"},
  {iana: "America/Los_Angeles", label: "UTC-08:00 — Pacific Time (PST/PDT)"},
  {iana: "Etc/GMT+8", label: "UTC-08:00 — Coordinated Universal Time-08 (No DST)"},
  {iana: "America/Denver", label: "UTC-07:00 — Mountain Time (MST/MDT)"},
  {iana: "America/Phoenix", label: "UTC-07:00 — Mountain Standard Time (MST, No DST)"},
  {iana: "America/Chicago", label: "UTC-06:00 — Central Time (CST/CDT)"},
  {iana: "America/Regina", label: "UTC-06:00 — Central Standard Time (CST, No DST)"},
  {iana: "America/New_York", label: "UTC-05:00 — Eastern Time (EST/EDT)"},
  {iana: "America/Lima", label: "UTC-05:00 — Eastern Standard Time (EST, No DST)"},
  {iana: "America/Halifax", label: "UTC-04:00 — Atlantic Time (AST/ADT)"},
  {iana: "America/Puerto_Rico", label: "UTC-04:00 — Atlantic Standard Time (AST, No DST)"},
  {iana: "America/St_Johns", label: "UTC-03:30 — Newfoundland Time (NST/NDT)"},
  {iana: "America/Sao_Paulo", label: "UTC-03:00 — South America Eastern Time (BRT/ART)"},
  {iana: "Etc/GMT+2", label: "UTC-02:00 — Coordinated Universal Time-02"},
  {iana: "Atlantic/Azores", label: "UTC-01:00 — Azores Time (AZOT/AZOST)"},
  {iana: "Atlantic/Cape_Verde", label: "UTC-01:00 — Cape Verde Time (CVT, No DST)"},
  {iana: "Atlantic/Reykjavik", label: "UTC+00:00 — Greenwich Mean Time (GMT, No DST)"},
  {iana: "Europe/London", label: "UTC+00:00 — Western European Time (GMT/BST)"},
  {iana: "Europe/Berlin", label: "UTC+01:00 — Central European Time (CET/CEST)"},
  {iana: "Africa/Lagos", label: "UTC+01:00 — West Africa Time (WAT, No DST)"},
  {iana: "Europe/Athens", label: "UTC+02:00 — Eastern European Time (EET/EEST)"},
  {iana: "Africa/Johannesburg", label: "UTC+02:00 — Central / South Africa Time (CAT/SAST)"},
  {iana: "Asia/Riyadh", label: "UTC+03:00 — Arabia / East Africa Time (AST/EAT)"},
  {iana: "Asia/Tehran", label: "UTC+03:30 — Iran Standard Time (IRST)"},
  {iana: "Asia/Dubai", label: "UTC+04:00 — Gulf Standard Time (GST)"},
  {iana: "Asia/Kabul", label: "UTC+04:30 — Afghanistan Time (AFT)"},
  {iana: "Asia/Karachi", label: "UTC+05:00 — Pakistan / West Asia Time (PKT)"},
  {iana: "Asia/Kolkata", label: "UTC+05:30 — India / Sri Lanka Standard Time (IST)"},
  {iana: "Asia/Kathmandu", label: "UTC+05:45 — Nepal Time (NPT)"},
  {iana: "Asia/Dhaka", label: "UTC+06:00 — Bangladesh / Central Asia Time (BST)"},
  {iana: "Asia/Yangon", label: "UTC+06:30 — Myanmar Time (MMT)"},
  {iana: "Asia/Bangkok", label: "UTC+07:00 — Indochina Time (ICT)"},
  {iana: "Asia/Singapore", label: "UTC+08:00 — China / Singapore / AWST (CST/SGT/AWST)"},
  {iana: "Australia/Eucla", label: "UTC+08:45 — Australian Central Western Time (ACWST)"},
  {iana: "Asia/Tokyo", label: "UTC+09:00 — Japan / Korea Standard Time (JST/KST)"},
  {iana: "Australia/Adelaide", label: "UTC+09:30 — Australian Central Time (ACST/ACDT)"},
  {iana: "Australia/Darwin", label: "UTC+09:30 — Australian Central Standard Time (ACST, No DST)"},
  {iana: "Australia/Sydney", label: "UTC+10:00 — Australian Eastern Time (AEST/AEDT)"},
  {iana: "Australia/Brisbane", label: "UTC+10:00 — Australian Eastern Standard Time (AEST, No DST)"},
  {iana: "Australia/Lord_Howe", label: "UTC+10:30 — Lord Howe Time (LHST/LHDT)"},
  {iana: "Pacific/Guadalcanal", label: "UTC+11:00 — Solomon Islands / New Caledonia Time (SBT)"},
  {iana: "Pacific/Auckland", label: "UTC+12:00 — New Zealand Time (NZST/NZDT)"},
  {iana: "Etc/GMT-12", label: "UTC+12:00 — Coordinated Universal Time+12 (No DST)"},
  {iana: "Pacific/Chatham", label: "UTC+12:45 — Chatham Islands Time (CHAST/CHADT)"},
  {iana: "Pacific/Tongatapu", label: "UTC+13:00 — Tonga / Phoenix Islands Time (TOT)"},
  {iana: "Pacific/Kiritimati", label: "UTC+14:00 — Line Islands Time (LINT)"},
];

export interface DevicePrefSpecItem {
  key: string;
  label: string;
  domain: "select" | "switch" | "number" | "text";
  default: boolean | number | string;
  section: string;
  group_tier: "behavior" | "display" | "interface" | null;
  options: ReadonlyArray<string>;
  min: number | null;
  max: number | null;
  step: number | null;
  unit: string;
  capability: string;
  min_protocol_rev?: number;
  required_cap?: string;
}

export const DEVICE_PREF_SPECS_CATALOG: ReadonlyArray<DevicePrefSpecItem> = [
  {key: "wake_word_mode", label: "Wake word mode", domain: "select", default: "docked_only", section: "audio", group_tier: "behavior", options: ["docked_only", "always_on", "disabled"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "tap_to_wake", label: "Tap to wake", domain: "select", default: "docked_only", section: "power", group_tier: "behavior", options: ["single_tap", "double_tap", "docked_only", "disabled"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "pickup_to_wake", label: "Pickup to wake", domain: "select", default: "docked_only", section: "power", group_tier: "behavior", options: ["always_on", "docked_only", "disabled"], min: null, max: null, step: null, unit: "", capability: "imu" },
  {key: "battery_screen_timeout", label: "Battery screen timeout", domain: "select", default: "30s", section: "power", group_tier: "behavior", options: ["10s", "15s", "30s", "1_min", "2_min", "never"], min: null, max: null, step: null, unit: "", capability: "battery" },
  {key: "docked_screen_timeout", label: "Docked screen timeout", domain: "select", default: "never", section: "power", group_tier: "behavior", options: ["30s", "1_min", "2_min", "5_min", "10_min", "15_min", "30_min", "never"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "battery_hibernate_timeout", label: "Battery hibernate timeout", domain: "select", default: "15_min", section: "power", group_tier: "behavior", options: ["5_min", "10_min", "15_min", "30_min", "disabled"], min: null, max: null, step: null, unit: "", capability: "battery" },
  {key: "screensaver_mode", label: "Screensaver mode", domain: "select", default: "docked_only", section: "display", group_tier: "behavior", options: ["docked_only", "always", "never"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "screensaver_timeout", label: "Screensaver timeout", domain: "select", default: "1_min", section: "display", group_tier: "display", options: ["10s", "15s", "30s", "1_min", "2_min", "5_min", "10_min", "15_min"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "screensaver_style", label: "Screensaver style", domain: "select", default: "clock_face", section: "display", group_tier: "display", options: ["clock_face", "photo_frame", "camera_view", "aurora", "starfield", "digital_rain", "fireworks", "bioluminescent_reef", "orbital_orrery", "prism_silk", "rain_on_glass"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "auto_brightness_mode", label: "Auto brightness mode", domain: "select", default: "sun_synchronized", section: "display", group_tier: null, options: ["disabled", "sun_synchronized", "time_schedule", "ambient_light"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "manual_brightness", label: "Manual brightness", domain: "number", default: 70, section: "display", group_tier: null, options: [], min: 1, max: 100, step: 1, unit: "%", capability: "always" },
  {key: "day_brightness", label: "Day brightness", domain: "number", default: 80, section: "display", group_tier: null, options: [], min: 1, max: 100, step: 1, unit: "%", capability: "always" },
  {key: "night_brightness", label: "Night brightness", domain: "number", default: 20, section: "display", group_tier: null, options: [], min: 1, max: 100, step: 1, unit: "%", capability: "always" },
  {key: "day_start_hour", label: "Day start hour", domain: "number", default: 7, section: "display", group_tier: null, options: [], min: 0, max: 23, step: 1, unit: ":00", capability: "always" },
  {key: "night_start_hour", label: "Night start hour", domain: "number", default: 20, section: "display", group_tier: null, options: [], min: 0, max: 23, step: 1, unit: ":00", capability: "always" },
  {key: "accent_color", label: "Accent color", domain: "select", default: "steel_blue", section: "display", group_tier: "display", options: ["steel_blue", "pink", "blue", "green", "custom"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "va_visual_profile", label: "Visual profile", domain: "select", default: "nebula", section: "display", group_tier: "display", options: ["nebula", "solaris", "reticle", "filament", "mirage", "ridge", "bloom", "rim_aura", "jazzy"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "start_screen", label: "Start screen", domain: "select", default: "home", section: "interface", group_tier: "interface", options: ["home", "pinned", "time_app", "calendar", "clock_face", "media", "home_hub", "area_controls", "remote", "weather", "cameras", "games", "tools"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "clock_face", label: "Clock face", domain: "select", default: "minimal_digital", section: "interface", group_tier: "interface", options: ["minimal_digital", "split_flap", "hybrid_ring", "chronograph", "poster_stack", "nixie_tube", "word_clock", "live_weather"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "time_format", label: "Time format", domain: "select", default: "12h", section: "interface", group_tier: "interface", options: ["12h", "24h"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "weather_background", label: "Live weather background on Home", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_sun", label: "Sun", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_moon", label: "Moon", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "wake_greeting", label: "Wake greeting", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "album_art_style", label: "Album art style", domain: "select", default: "full_screen", section: "interface", group_tier: "interface", options: ["full_screen", "letterbox", "standard", "none"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "music_overlay_style", label: "Overlay style", domain: "select", default: "art_and_metadata", section: "interface", group_tier: "interface", options: ["art_only", "art_and_metadata", "always_visible"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "album_sort_order", label: "Album sort order", domain: "select", default: "alphabetical", section: "interface", group_tier: "interface", options: ["alphabetical", "newest_on_top", "oldest_on_top"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "artist_album_sort_order", label: "Artist album sort order", domain: "select", default: "oldest_on_top", section: "interface", group_tier: "interface", options: ["oldest_on_top", "newest_on_top", "alphabetical"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "podcast_sort_order", label: "Podcast sort order", domain: "select", default: "newest_on_top", section: "interface", group_tier: "interface", options: ["newest_on_top", "oldest_on_top"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "ww_sens_okay_nabu", label: "Okay Nabu sensitivity", domain: "select", default: "slightly_sensitive", section: "audio", group_tier: null, options: ["slightly_sensitive", "moderately_sensitive", "very_sensitive", "custom"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "ww_sens_hey_jarvis", label: "Hey Jarvis sensitivity", domain: "select", default: "slightly_sensitive", section: "audio", group_tier: null, options: ["slightly_sensitive", "moderately_sensitive", "very_sensitive", "custom"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "ww_sens_hey_mycroft", label: "Hey Mycroft sensitivity", domain: "select", default: "slightly_sensitive", section: "audio", group_tier: null, options: ["slightly_sensitive", "moderately_sensitive", "very_sensitive", "custom"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "wake_screen_on_assist", label: "Wake screen on Assist", domain: "switch", default: true, section: "audio", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "alert_volume", label: "Alert volume", domain: "number", default: 80, section: "audio", group_tier: null, options: [], min: 20, max: 100, step: 5, unit: "%", capability: "always" },
  {key: "volume_step_size", label: "Local volume step", domain: "number", default: 5, section: "audio", group_tier: null, options: [], min: 1, max: 10, step: 1, unit: "%", capability: "always" },
  {key: "game_sound_effects", label: "Game sound effects", domain: "switch", default: true, section: "audio", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always", required_cap: "games" },
  {key: "ble_beacon_enabled", label: "Track Area with BLE proxies", domain: "switch", default: true, section: "presence", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "ble_beacon_mode", label: "BLE beacon mode", domain: "select", default: "handheld_only", section: "presence", group_tier: "behavior", options: ["handheld_only", "handheld_screen_off", "always"], min: null, max: null, step: null, unit: "", capability: "beacon_battery" },
  {key: "home_screen_enabled", label: "Enable Home screen", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "return_to_home_timeout", label: "Return to Home timeout", domain: "select", default: "30s", section: "interface", group_tier: "interface", options: ["15s", "30s", "1_min", "2_min", "5_min", "10_min", "never"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_clock_tap_action", label: "Home time tap", domain: "select", default: "time_app", section: "interface", group_tier: "interface", options: ["time_app", "clock_face", "none"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "show_utc_clock", label: "Show UTC clock", domain: "switch", default: false, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "world_clocks", label: "World clocks", domain: "text", default: "", section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "alarms_summary", label: "Alarms", domain: "text", default: "07:00|0|1;08:30|0|2", section: "overview", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "local_clock_label", label: "Local clock label", domain: "text", default: "", section: "interface", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "tools_items", label: "Enabled tools", domain: "text", default: "stopwatch,level,flashlight,calculator,dice,coin_flip", section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "games_items", label: "Enabled games", domain: "text", default: "blocks,drop_four,marbles,archery,bricks", section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always", required_cap: "games" },
  {key: "home_date_tap_action", label: "Home date tap", domain: "select", default: "overview", section: "interface", group_tier: "interface", options: ["day_view", "overview", "none"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "calendar_lookahead_days", label: "Overview lookahead", domain: "select", default: "14", section: "interface", group_tier: "interface", options: ["7", "14", "30", "60"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "calendar_week_start", label: "Start week on", domain: "select", default: "sunday", section: "interface", group_tier: "interface", options: ["sunday", "monday"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "bedtime_active", label: "Bedtime mode", domain: "switch", default: false, section: "power", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "bedtime_display", label: "Idle display in bedtime", domain: "select", default: "ambient_clock", section: "power", group_tier: null, options: ["screen_off", "ambient_clock"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "bedtime_schedule", label: "Bedtime schedule", domain: "switch", default: false, section: "power", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "bedtime_start_hour", label: "Bedtime starts", domain: "number", default: 22, section: "power", group_tier: null, options: [], min: 0, max: 23, step: 1, unit: ":00", capability: "always" },
  {key: "bedtime_end_hour", label: "Bedtime ends", domain: "number", default: 7, section: "power", group_tier: null, options: [], min: 0, max: 23, step: 1, unit: ":00", capability: "always" },
  {key: "bedtime_brightness", label: "Bedtime brightness", domain: "number", default: 5, section: "power", group_tier: null, options: [], min: 1, max: 100, step: 1, unit: "%", capability: "always" },
  {key: "camera_default_view", label: "Default view", domain: "select", default: "grid", section: "interface", group_tier: "interface", options: ["grid", "single", "carousel", "pinned"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "camera_carousel_interval", label: "Carousel interval", domain: "select", default: "15s", section: "interface", group_tier: "interface", options: ["10s", "15s", "30s", "60s"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "camera_framing", label: "Video framing", domain: "select", default: "uncropped", section: "interface", group_tier: "interface", options: ["uncropped", "fill"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "camera_stream_mode", label: "Stream mode", domain: "select", default: "auto", section: "interface", group_tier: "interface", options: ["auto", "low_bandwidth", "snapshots"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "camera_doorbell_popup", label: "Doorbell ring popup", domain: "select", default: "snapshot", section: "interface", group_tier: "interface", options: ["snapshot", "live_video"], min: null, max: null, step: null, unit: "", capability: "hw_jpeg" },
  {key: "screensaver_photo_clock", label: "Show subtle clock", domain: "switch", default: false, section: "display", group_tier: "display", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "weather_app_background", label: "Live weather background", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "do_not_disturb", label: "Do not disturb", domain: "switch", default: false, section: "power", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "music_auto_open", label: "Auto-open on play", domain: "select", default: "now_playing", section: "interface", group_tier: "interface", options: ["now_playing", "lyrics", "off"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "glass_style", label: "Glass style", domain: "select", default: "auto", section: "display", group_tier: "display", options: ["auto", "clear", "dark"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_show_date", label: "Show date", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_show_time", label: "Show time", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_show_weather", label: "Show weather", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_weather_tap_action", label: "Home weather tap", domain: "select", default: "current_weather", section: "interface", group_tier: "interface", options: ["current_weather", "forecast_5d", "none"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "home_show_battery", label: "Show battery", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "battery" },
  {key: "settings_access_policy", label: "On-device settings access", domain: "select", default: "open", section: "system", group_tier: "interface", options: ["open", "require_pin", "studio_only"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "bedtime_mute_wake_word", label: "Mute wake word in bedtime", domain: "switch", default: false, section: "power", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "notify_wake_policy", label: "Wake screen on notifications", domain: "select", default: "always", section: "power", group_tier: null, options: ["always", "warning_and_critical", "critical_only", "never"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "dnd_allow_critical", label: "Allow critical alerts in Do not disturb", domain: "switch", default: true, section: "power", group_tier: null, options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "screensaver_brightness", label: "Screensaver brightness", domain: "number", default: 0, section: "display", group_tier: "display", options: [], min: 0, max: 100, step: 1, unit: "%", capability: "always" },
  {key: "wallpaper_scrim", label: "Wallpaper dimming", domain: "select", default: "medium", section: "display", group_tier: "display", options: ["light", "medium", "dark"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "calendar_default_tab", label: "Default calendar view", domain: "select", default: "overview", section: "interface", group_tier: "interface", options: ["overview", "day", "week", "month"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "music_default_tab", label: "Default music view", domain: "select", default: "now_playing", section: "interface", group_tier: "interface", options: ["now_playing", "library", "queue"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "camera_hud_timeout", label: "Overlay auto-hide", domain: "select", default: "6s", section: "interface", group_tier: "interface", options: ["3s", "6s", "10s", "always_on"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "show_clock_seconds", label: "Show seconds", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "theme_color_hex", label: "Custom color", domain: "text", default: "#3898FF", section: "display", group_tier: "display", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "ww_cutoff_okay_nabu", label: "Okay Nabu custom cutoff", domain: "number", default: 230, section: "audio", group_tier: null, options: [], min: 77, max: 254, step: 1, unit: "", capability: "always" },
  {key: "ww_cutoff_hey_jarvis", label: "Hey Jarvis custom cutoff", domain: "number", default: 251, section: "audio", group_tier: null, options: [], min: 77, max: 254, step: 1, unit: "", capability: "always" },
  {key: "ww_cutoff_hey_mycroft", label: "Hey Mycroft custom cutoff", domain: "number", default: 254, section: "audio", group_tier: null, options: [], min: 77, max: 254, step: 1, unit: "", capability: "always" },
  {key: "screensaver_clock_face", label: "Screensaver clock face", domain: "select", default: "match_clock_face", section: "display", group_tier: "display", options: ["match_clock_face", "minimal_digital", "split_flap", "hybrid_ring", "chronograph", "poster_stack", "nixie_tube", "word_clock", "live_weather"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "clock_show_weather", label: "Show weather on clock", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "clock_show_alarm", label: "Show next alarm on clock", domain: "switch", default: true, section: "interface", group_tier: "interface", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "nav_bar_overflow", label: "Overflow menu style", domain: "select", default: "scrollable", section: "interface", group_tier: "interface", options: ["scrollable", "more_menu"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "screensaver_camera_layout", label: "Camera layout", domain: "select", default: "grid", section: "display", group_tier: "display", options: ["grid", "single"], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "screensaver_camera_clock", label: "Show subtle clock", domain: "switch", default: false, section: "display", group_tier: "display", options: [], min: null, max: null, step: null, unit: "", capability: "always" },
  {key: "weather_sim_condition", label: "Weather simulation", domain: "select", default: "live", section: "developer", group_tier: null, options: ["live", "clear_night", "sunny_day", "partly_cloudy_day", "partly_cloudy_night", "cloudy_day", "cloudy_night", "fog_day", "fog_night", "rainy_day", "rainy_night", "pouring_day", "pouring_night", "snow_day", "snow_night", "thunderstorm_day", "thunderstorm_night", "windy_day", "windy_night"], min: null, max: null, step: null, unit: "", capability: "always" },
];

export const DEVICE_PREF_SPECS_MAP: Readonly<Record<string, DevicePrefSpecItem>> = Object.fromEntries(DEVICE_PREF_SPECS_CATALOG.map((s) => [s.key, s]));

export const DEFAULT_DOCK_ROUTES = "app:pinned,app:music,app:home_hub,app:cameras,app:area,app:remote,app:games,app:tools";
export const DEFAULT_DOCK_ROUTES_TOKENS: ReadonlyArray<string> = [
  "app:pinned",
  "app:music",
  "app:home_hub",
  "app:cameras",
  "app:area",
  "app:remote",
  "app:games",
  "app:tools",
];

export const DEFAULT_ACTIVITY_SOURCES = "calendar,music_queue,stopwatch,alarms,timers";
export const DEFAULT_ACTIVITY_SOURCES_TOKENS: ReadonlyArray<string> = [
  "calendar",
  "music_queue",
  "stopwatch",
  "alarms",
  "timers",
];

export const DEFAULT_AREA_CATEGORIES = "pinned,scene,light,cover,fan,switch,climate,media";
export const DEFAULT_AREA_CATEGORIES_TOKENS: ReadonlyArray<string> = [
  "pinned",
  "scene",
  "light",
  "cover",
  "fan",
  "switch",
  "climate",
  "media",
];

export const DEFAULT_HOME_CATEGORIES = "alarm,intercom,thermostat,entry,vacuum";
export const DEFAULT_HOME_CATEGORIES_TOKENS: ReadonlyArray<string> = [
  "alarm",
  "intercom",
  "thermostat",
  "entry",
  "vacuum",
];

export const DEFAULT_TOOLS_ITEMS = "stopwatch,level,flashlight,calculator,dice,coin_flip";
export const DEFAULT_TOOLS_ITEMS_TOKENS: ReadonlyArray<string> = [
  "stopwatch",
  "level",
  "flashlight",
  "calculator",
  "dice",
  "coin_flip",
];

export const DEFAULT_GAMES_ITEMS = "blocks,drop_four,marbles,archery,bricks";
export const DEFAULT_GAMES_ITEMS_TOKENS: ReadonlyArray<string> = [
  "blocks",
  "drop_four",
  "marbles",
  "archery",
  "bricks",
];
