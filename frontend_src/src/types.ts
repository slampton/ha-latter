/**
 * TypeScript domain & Home Assistant panel types for Latter Studio.
 */

import type { CatalogItem, DevicePrefSpecItem, WorldClockZoneItem } from "./protocol-schema.js";

export type CropPreviewAspect = "square" | "round" | "widescreen";
export interface PhotoCrop { x: number; y: number; zoom: number; }
export type { CatalogItem, DevicePrefSpecItem, WorldClockZoneItem };

export type StudioScope = "device" | "sites" | "system";
export type ScopeKind = "system" | "site" | "device";
export interface ScopeContext { scope: ScopeKind; site_id: string; subentry_id?: string; }

export type StudioPermission =
  | "system.read" | "logs.read" | "backup.manage" | "devices.operate"
  | "system.write" | "devices.write" | "groups.write" | "presence.write"
  | "photos.write" | "intercom.test" | "security.admin" | "privacy.shielded";

export type ActorRole = "msp_admin" | "admin" | "member" | "guest";
export type StudioBindingRole = "msp_admin" | "member" | "guest";
export interface StudioRoleBinding {
  user_id: string;
  role: StudioBindingRole;
  site_scope: string;
  area_scope: string[];
}
export interface HaUserChoice { id: string; name: string; }

export interface StudioSiteInfo { id: string; name: string; is_default?: boolean; device_count?: number; }
export interface StudioSessionInfo { role: ActorRole; permissions: StudioPermission[]; sites: StudioSiteInfo[]; active_site_id: string; }

export type DeviceViewId =
  | "select_device_prompt" | "discovered_devices" | "dashboard" | "display"
  | "interface" | "audio_voice" | "power" | "presence" | "system";
export type SystemViewId =
  | "system_overview" | "shared_entities" | "photos" | "remotes"
  | "system_sync" | "area_tracking" | "system_tools";
export type SitesViewId = "sites_overview";
export type StudioViewId = DeviceViewId | SitesViewId | SystemViewId;

export type SecurityPinPolicy = "auto" | "allow" | "require_pin" | "block";
export type DeviceStatusCode = "online" | "offline" | "update" | "away" | "scanning";
export type ConfigurableAppId =
  | "pinned" | "music" | "home_hub" | "cameras" | "area" | "remote"
  | "weather" | "time" | "calendar" | "tools" | "games" | "clock";
export type PhotoPoolMode = "off" | "single" | "collection" | "custom";
export type PhotoPoolTarget =
  | "wallpaper" | "screensaver" | "group_wallpaper"
  | "group_screensaver" | "batch_wallpaper" | "batch_screensaver";

export interface HassEntityState { entity_id: string; state: string; attributes: Record<string, unknown>; }
export interface HassConnection {
  subscribeMessage<T = unknown>(callback: (event: T) => void, subscribeMessage: Record<string, unknown>): Promise<() => void>;
  addEventListener?: (eventType: string, callback: () => void) => void;
  removeEventListener?: (eventType: string, callback: () => void) => void;
}
interface HassAuth { data?: { access_token?: string }; expired?: boolean; refreshAccessToken?: () => Promise<void>; }

export interface HomeAssistant {
  auth?: HassAuth;
  language?: string;
  dockedSidebar?: "docked" | "auto" | "always_hidden";
  localize?: (key: string, ...args: unknown[]) => string;
  formatEntityState?: (stateObj: HassEntityState, state?: string) => string;
  locale?: {
    language?: string;
    number_format?: "language" | "system" | "comma_decimal" | "decimal_comma" | "space_comma" | "none" | string;
    time_format?: "language" | "system" | "am_pm" | "24" | string;
    date_format?: "language" | "system" | "DMY" | "MDY" | "YMD" | string;
    time_zone?: "local" | "server" | string;
    first_weekday?: "language" | "monday" | "tuesday" | "wednesday" | "thursday" | "friday" | "saturday" | "sunday" | string;
  };
  config?: { unit_system?: { length?: string }; time_zone?: string; version?: string };
  themes?: { darkMode?: boolean };
  states?: Record<string, HassEntityState>;
  connection?: HassConnection;
  callWS<T = unknown>(msg: Record<string, unknown>): Promise<T>;
}

export interface HassRoute { prefix?: string; path?: string; }

export interface CatalogChoice {
  id: string;
  name: string;
  area_name?: string;
  stream_kind?: "rtsp" | "mjpeg" | "snapshot" | string;
  has_audio?: boolean;
  has_talkback?: boolean;
  is_doorbell?: boolean;
}
interface AreaChoice { id: string; name: string; }
export interface AreaEntityChoice { id: string; name: string; domain: string; }

export type ShortcutBadgeStyle = "" | "inverted";
export type ShortcutAccent = "" | "primary" | "gold" | "green" | "red" | "orange" | `#${string}`;

export interface ShortcutItem {
  kind: "route" | "entity" | "page";
  target: string;
  action: string;
  label: string;
  icon: string;
  confirm: boolean;
  badge_style?: ShortcutBadgeStyle;
  accent?: ShortcutAccent;
  page?: number;
  col?: number;
  row?: number;
  col_span?: number;
  row_span?: number;
}

export interface ShortcutEntityOption {
  id: string;
  name: string;
  domain: string;
  device_class?: string;
  icon?: string;
  area_name?: string;
}

interface EntityCatalog {
  areas?: AreaChoice[];
  area_entities?: Record<string, AreaEntityChoice[]>;
  ma_speakers?: CatalogChoice[];
  ma_players?: CatalogChoice[];
  volume_targets?: CatalogChoice[];
  remotes?: CatalogChoice[];
  alarms?: CatalogChoice[];
  cameras?: CatalogChoice[];
  climates?: CatalogChoice[];
  locks?: CatalogChoice[];
  garages?: CatalogChoice[];
  vacuums?: CatalogChoice[];
  weathers?: CatalogChoice[];
  calendars?: CatalogChoice[];
  persons?: CatalogChoice[];
  ha_users?: HaUserChoice[];
  tts_engines?: CatalogChoice[];
  shortcut_entities?: ShortcutEntityOption[];
  illuminance_sensors?: AreaIlluminanceSensorChoice[];
  temperature_sensors?: AreaClimateSensorChoice[];
  humidity_sensors?: AreaClimateSensorChoice[];
}

export interface BleSurveyRow {
  scanner_source?: string;
  scanner_name?: string;
  area_id: string;
  area_name: string;
  raw_rssi: number | null;
  offset_db: number;
  effective_rssi: number | null;
  distance_m?: number | null;
  age_seconds?: number | null;
  packet_count?: number;
  packet_rate_hz?: number | null;
  is_fresh?: boolean;
  is_winner: boolean;
}

export interface BleAreaSignatureSummary {
  area_id: string;
  area_name: string;
  floor_id?: string | null;
  has_ble_proxy: boolean;
  has_signature: boolean;
  spot_count?: number;
  max_spots?: number;
  scanner_count: number;
  sample_count: number;
  captured_at: string;
}

export interface SystemDeviceEntry {
  subentry_id: string;
  site_id?: string;
  device_config_rev?: number;
  device_slug: string;
  title: string;
  model_label: string;
  area_id: string;
  has_assigned_area: boolean;
  area_label: string;
  status_code: DeviceStatusCode;
  status_label: string;
  is_online: boolean;
  kind: "device" | "ble_tag";
  ble_category?: "phone" | "ble_tag" | "" | string;
  has_battery: boolean;
  has_imu?: boolean;
  is_round?: boolean;
  hw_jpeg?: boolean;
  is_roaming: boolean;
  device_group: string;
  device_remote_group: string;
  device_group_name: string;
  assigned_person: string;
  active_area_name: string;
  is_latter_native: boolean;
  battery_level: number | null;
  is_charging: boolean;
  is_usb_connected: boolean;
  wifi_rssi: number | null;
  ip_address: string;
  has_ble: boolean;
  ble_tracked: boolean;
  ble_winning_rssi?: number | null;
  ble_winning_distance_m?: number | null;
  ble_beacon_mode?: string;
  display_power_state?: number | null;
  ble_transmitter_state?: string;
  ble_transmitter_low_power?: boolean;
  ble_survey_rows: BleSurveyRow[];
  ble_packets_seen: number;
  pinned_count?: number;
  prefs?: Record<string, unknown>;
  is_current: boolean;
}

export interface IssueItem {
  kind?: string;
  severity?: "error" | "warning" | "critical" | "info" | string;
  subentry_id?: string;
  device_title?: string;
  detail?: string;
}

export interface DiscoveredLatterDevice {
  esphome_device_id: string;
  node_name: string;
  title: string;
  model_label: string;
  area_name: string;
  default_group: string;
}

export interface DiscoveredBleCandidate {
  target_address: string;
  title: string;
  label?: string;
  kind?: string;
  slug?: string;
  is_tracker: boolean;
  rssi: number | null;
  area_name?: string;
}

export interface VolumeOverride { speaker: string; target: string; }
export interface RemoteGroup { id: string; name: string; area_id: string; remotes: string[]; }
export interface CustomColor { name: string; hex: string; }
export interface CameraConfig { label?: string; show_listen?: boolean; show_talk?: boolean; show_reply?: boolean; unlock_entity?: string; }

export interface SystemConfig {
  weather_entity: string;
  alarm_entities: string[];
  tts_entity?: string;
  thermostat_entities: string[];
  lock_entities: string[];
  garage_entities: string[];
  vacuum_entities: string[];
  broadcast_speakers: string[];
  broadcast_phrases: string[];
  doorbell_reply_phrases?: string[];
  camera_entities: string[];
  camera_configs?: Record<string, CameraConfig>;
  remotes_list: string[];
  remote_groups: RemoteGroup[];
  volume_overrides: VolumeOverride[];
  calendar_entities: string[];
  custom_colors: CustomColor[];
  doorbell_noise_reduction: "strong" | "light" | "off" | string;
  area_pinned_entities?: Record<string, string[]>;
  ble_attenuation?: number;
  ble_max_radius_m?: number;
  ble_max_velocity_mps?: number;
  ble_away_timeout_s?: number;
  lan_media_base_url?: string;
  studio_role_bindings?: StudioRoleBinding[];
}

export interface DeviceConfig {
  device_slug?: string;
  kind?: "device" | "ble_tag";
  is_roaming?: boolean;
  display_shape?: "circle" | "square" | string;
  device_group?: string;
  device_remote_group?: string;
  default_speaker?: string;
  ma_player_entity?: string;
  default_area?: string;
  ble_beacon_enabled?: boolean;
  ble_beacon_uuid?: string;
  ble_target_address?: string;
  ble_category?: "auto" | "phone" | "ble_tag" | string;
  effective_ble_category?: "phone" | "ble_tag" | "" | string;
  ble_ref_power?: number | null;
  ble_device_attenuation?: number | null;
  ble_device_max_radius_m?: number | null;
  ble_device_away_timeout_s?: number | null;
  assigned_person?: string;
  ble_auto_switch?: boolean;
  sync_device_area?: boolean;
  area_follow_dwell_s?: number;
  area_handoff?: boolean;
  theme_color_hex?: string;
  glass_style?: string;
  home_show_date?: boolean;
  home_show_time?: boolean;
  home_show_weather?: boolean;
  home_show_battery?: boolean;
  home_clock_tap_action?: string;
  home_date_tap_action?: string;
  home_weather_tap_action?: string;
  dock_items?: ShortcutItem[];
  pinned_items?: ShortcutItem[];
  pinned_page_titles?: Record<string, string>;
  area_categories?: string;
  home_categories?: string;
  nav_bar_overflow?: string;
  tools_items?: string;
  games_items?: string;
  activity_card?: boolean;
  activity_sources?: string;
  broadcast_speaker_entities?: string[];
  camera_visible_entities?: string[];
  camera_carousel_entities?: string[];
  camera_pinned_entity?: string;
  screensaver_camera_entity?: string;
  screensaver_camera_grid_entities?: string[];
  camera_default_view?: string;
  camera_carousel_interval?: string;
  camera_framing?: string;
  camera_stream_mode?: string;
  camera_doorbell_popup?: string;
  wallpaper_mode?: PhotoPoolMode | string;
  wallpaper_source?: string;
  wallpaper_collection?: string;
  wallpaper_favorites?: string[];
  wallpaper_cycle_minutes?: number;
  screensaver_photo_mode?: PhotoPoolMode | string;
  screensaver_photo_source?: string;
  screensaver_photo_collection?: string;
  screensaver_photo_ids?: string[];
  screensaver_cycle_minutes?: number;
  screensaver_shuffle?: boolean;
  security_pin_policy?: SecurityPinPolicy | string;
  has_security_pin?: boolean;
  has_device_security_pin?: boolean;
  [key: string]: unknown;
}

export interface DeviceCapabilities {
  has_imu?: boolean;
  is_round?: boolean;
  has_battery?: boolean;
  has_ble_beacon?: boolean;
  is_roaming_device?: boolean;
  hw_jpeg?: boolean;
  screen_w?: number;
  screen_h?: number;
  corner_r?: number;
  grid_cols?: number;
  grid_rows?: number;
  ppi?: number;
  view_scale_pct?: number;
  is_stationary?: boolean;
}

export type EspHomeSectionId = "voice" | "music" | "battery" | "network" | "actions" | "other";

export interface EspHomeEntityItem {
  entity_id: string;
  domain: string;
  name: string;
  state: string;
  key?: string;
  device_command?: string;
  unit?: string;
  device_class?: string;
  options?: string[];
  min?: number;
  max?: number;
  step?: number;
}
interface EspHomeSection { id: string; title: string; items: EspHomeEntityItem[]; }
interface EspHomeInspector {
  device?: { node_name?: string; model?: string; sw_version?: string; mac?: string };
  sections?: EspHomeSection[];
}

export interface PhotoCollection { id: string; name: string; count: number; }
export interface PhotoItem {
  id: string;
  name: string;
  thumb_url?: string;
  orig_url?: string;
  deletable?: boolean;
  kind?: "preset" | "dynamic_preset" | "uploaded" | string;
  width?: number;
  height?: number;
  crop?: PhotoCrop;
  collections?: string[];
  source_kind?: "preset" | "dynamic_preset" | "upload" | "media_import" | string;
  media_source_path?: string;
}
export interface PhotoPoolPreviewThumb { id: string; name: string; kind?: string; thumb_url?: string; }
export interface PhotoPoolPreviewSummary {
  mode: PhotoPoolMode | string;
  collection: string;
  collection_name: string;
  total_count: number;
  previews: PhotoPoolPreviewThumb[];
}
export interface DevicePhotoPreviews { wallpaper: PhotoPoolPreviewSummary; screensaver: PhotoPoolPreviewSummary; }
export interface PhotoLibraryPageResult {
  items: PhotoItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  counts: Record<string, number>;
  wallpaper_token: number;
}

export interface MediaBrowseRoot { id: string; name: string; }
export interface MediaBrowseFolder { name: string; subpath: string; }
export interface MediaBrowseImage { name: string; relpath: string; too_large: boolean; already_imported: boolean; thumb_url: string; }
export interface MediaBrowseResult {
  roots: MediaBrowseRoot[];
  root: string;
  subpath: string;
  parent_subpath: string | null;
  folders: MediaBrowseFolder[];
  images: MediaBrowseImage[];
}
export interface MediaImportResult {
  imported: number;
  skipped: number;
  failed: Array<{ path: string; error: string }>;
  collection_id?: string | null;
}
export interface BulkPhotoUpdateResult { updated: number; deleted_ids: string[]; }

interface AreaFusionSensorChoice { entity_id: string; name: string; state?: string; device_class?: string; }
export interface AreaIlluminanceSensorChoice {
  entity_id: string;
  name: string;
  lux?: number | null;
  lux_display?: string;
  available?: boolean;
  unit?: string;
  area_id?: string;
  area_name?: string;
}
export interface AreaClimateSensorChoice {
  entity_id: string;
  name: string;
  value_display?: string;
  available?: boolean;
  unit?: string;
  area_id?: string;
  area_name?: string;
}

export interface AreaPresenceRow {
  area_id: string;
  area_name: string;
  has_ble_proxy?: boolean;
  is_occupied?: boolean;
  confidence_pct?: number;
  occupant_names?: string[];
  winning_rssi?: number | null;
  closest_distance_m?: number | null;
  active_sensors?: string[];
  available_sensors?: string[];
  unavailable_sensors?: string[];
  floor_id?: string | null;
  floor_name?: string | null;
  match_method?: string | null;
  fusion_mode?: string;
  fusion_threshold_pct?: number;
  fusion_sensors?: string[];
  fusion_sensor_choices?: AreaFusionSensorChoice[];
  illuminance_entity?: string;
  illuminance_resolved_entity?: string;
  illuminance_resolved_name?: string;
  illuminance_lux_display?: string;
  illuminance_unit?: string;
  illuminance_ambient_pct?: number | null;
  illuminance_dark_lux?: number;
  illuminance_bright_lux?: number;
  illuminance_calibrated?: boolean;
  illuminance_sensor_choices?: AreaIlluminanceSensorChoice[];
  climate_temperature_entity?: string;
  climate_temperature_resolved_entity?: string;
  climate_temperature_resolved_name?: string;
  climate_temperature_display?: string;
  climate_temperature_ha_default?: string;
  climate_humidity_entity?: string;
  climate_humidity_resolved_entity?: string;
  climate_humidity_resolved_name?: string;
  climate_humidity_display?: string;
  climate_humidity_ha_default?: string;
  climate_temperature_choices?: AreaClimateSensorChoice[];
  climate_humidity_choices?: AreaClimateSensorChoice[];
}

export interface SharedControlTarget {
  device_slug?: string;
  device_group?: string;
  is_online?: boolean;
  is_roaming?: boolean;
  pref_key?: string;
  state: string;
}

export interface SharedControlItem {
  key?: string;
  pref_key?: string;
  section: string;
  section_title: string;
  subgroup?: string;
  name: string;
  domain: string;
  state?: string;
  options?: string[];
  option_labels?: Record<string, string>;
  min?: number | null;
  max?: number | null;
  step?: number | null;
  unit?: string;
  targets: SharedControlTarget[];
}

export interface DevicePrefItem {
  key: string;
  label: string;
  section: string;
  group_tier?: string | null;
  domain: string;
  value: unknown;
  options?: string[];
  min?: number | null;
  max?: number | null;
  step?: number | null;
  unit?: string;
  min_protocol_rev?: number;
  required_cap?: string;
}

export interface DeviceGroup {
  id: string;
  name: string;
  description: string;
  builtin?: boolean;
  include_display?: boolean;
  include_interface?: boolean;
  device_config?: Record<string, unknown>;
}

interface LogEntry { ts?: number | string; level?: string; source?: string; message?: string; }
interface BleTransmitterStatus { state: string; tx_power: string; advertise_mode: string; }

export interface DeviceRuntimeTelemetry {
  link?: Record<string, unknown>;
  int_ram_free_kb?: number | null;
  int_ram_min_kb?: number | null;
  int_ram_largest_kb?: number | null;
  psram_min_kb?: number | null;
  ble_active?: boolean | null;
  profiler_on?: boolean;
}

export interface LiveTimerSlot {
  id?: number | string;
  slot?: number;
  label?: string;
  duration_sec?: number;
  remaining_sec?: number;
  ends_at?: string;
  running?: boolean;
  paused?: boolean;
}

export interface LiveDeviceTelemetry {
  active_area_id?: string;
  active_area_name?: string;
  active_area_lux_display?: string;
  active_area_illuminance_unit?: string;
  active_area_illuminance_name?: string;
  active_area_ambient_pct?: number | null;
  local_speaker?: string;
  ma_link_matched?: boolean;
  resolved_ma_player?: string;
  ma_link_source?: string;
  ble_closest_proxy?: string;
  ble_detected_ref_power?: number | null;
  ble_transmitter_status?: BleTransmitterStatus | null;
  area_presence_grid?: AreaPresenceRow[];
  device_sw_version?: string;
  core_rev?: string;
  proto_rev?: number | null;
  proto_caps?: number;
  firmware_outdated?: boolean;
  firmware_newer_than_integration?: boolean;
  fw_update_entity?: string;
  fw_update_available?: boolean;
  effective_security_pin_policy?: string;
  is_ble_sleep_expected?: boolean;
  screensaver_active?: boolean;
  telemetry?: DeviceRuntimeTelemetry | null;
  timer_slots?: LiveTimerSlot[];
  timer_running?: boolean;
  timer_paused?: boolean;
  timer_remaining_sec?: number;
  timer_ends_at?: string;
  stopwatch_running?: boolean;
  stopwatch_paused?: boolean;
  stopwatch_elapsed_sec?: number;
  stopwatch_started_at?: string;
  alarm_ringing?: boolean;
  active_wallpaper_id?: string;
  active_wallpaper_thumb_url?: string;
  active_screensaver_photo_thumb_url?: string;
}

interface QuickActionPayloadItem {
  key: string;
  device_command: string;
  label: string;
  domain: string;
  state: string;
  device_class?: string;
}
interface DeviceLinks { entry_id?: string; esphome_device_id?: string; latter_device_id?: string; }

export interface SystemInfo {
  ha_version: string;
  integration_version: string;
  min_protocol_rev: number;
  supported_protocol_rev: number;
  studio_rev: number;
}

export interface StudioStatePayload {
  type?: "state";
  subentry_id: string;
  title: string;
  version: string;
  studio_rev?: number;
  system_config_rev: number;
  device_config_rev: number;
  session?: StudioSessionInfo;
  subscribed_resources?: string[];
  system_info?: SystemInfo;
  locale_strings?: Record<string, string>;
  internal_logs: LogEntry[];
  system_devices: SystemDeviceEntry[];
  issues: IssueItem[];
  ble_proxy_count: number;
  ble_area_signatures?: BleAreaSignatureSummary[];
  discovered_latter_devices?: DiscoveredLatterDevice[];
  ignored_latter_devices?: DiscoveredLatterDevice[];
  discovered_ble_devices: DiscoveredBleCandidate[];
  device_groups: DeviceGroup[];
  system_config: SystemConfig;
  has_security_pin?: boolean;
  wallpaper_token?: number;
  photo_collections?: PhotoCollection[];
  photo_library_counts?: Record<string, number>;
  catalog?: EntityCatalog;
  capabilities: DeviceCapabilities;
  config: DeviceConfig;
  device_prefs: DevicePrefItem[];
  device_photo_previews?: DevicePhotoPreviews | null;
  quick_actions?: QuickActionPayloadItem[];
  speaker_volume?: EspHomeEntityItem | null;
  esphome: EspHomeInspector;
  links?: DeviceLinks;
  live: LiveDeviceTelemetry;
  update_check?: { checked: number; available: number };
  collection?: { id: string; name: string };
  photo?: PhotoItem;
  bulk_result?: BulkPhotoUpdateResult;
  import_result?: MediaImportResult;
  adopted_subentry_id?: string;
}

export interface BleSurveyDeltaEvent {
  type: "ble_survey_delta";
  subentry_id?: string;
  ble_packets_seen?: number;
  ble_closest_proxy?: string;
  ble_survey_rows?: BleSurveyRow[];
}
