/**
 * Canonical constants, route maps, and acronym dictionaries for Latter Studio (`D-061`, `D-063`).
 * Re-exports single-source-of-truth catalogs & contract constants from `protocol-schema.ts`.
 */

import {
  ACTIVITY_SOURCES_CATALOG,
  ALLOWED_DEVICE_ACTIONS,
  AREA_CATEGORIES_CATALOG,
  type CatalogItem,
  DEFAULT_ACTIVITY_SOURCES,
  DEFAULT_ACTIVITY_SOURCES_TOKENS,
  DEFAULT_AREA_CATEGORIES,
  DEFAULT_AREA_CATEGORIES_TOKENS,
  DEFAULT_DOCK_ROUTES,
  DEFAULT_DOCK_ROUTES_TOKENS,
  DEFAULT_GAMES_ITEMS,
  DEFAULT_GAMES_ITEMS_TOKENS,
  DEFAULT_HOME_CATEGORIES,
  DEFAULT_HOME_CATEGORIES_TOKENS,
  DEFAULT_TOOLS_ITEMS,
  DEFAULT_TOOLS_ITEMS_TOKENS,
  DEVICE_PREF_SPECS_CATALOG,
  DEVICE_PREF_SPECS_MAP,
  type DevicePrefSpecItem,
  DEVICE_WS_COMMANDS,
  GAMES_ITEMS_CATALOG,
  GROUP_ARCHETYPE_CAPABILITIES,
  type GroupArchetypeCapabilitySpec,
  GROUP_DRIFT_EXEMPT_KEYS,
  HOME_CATEGORIES_CATALOG,
  MIN_PROTOCOL_REV,
  PROTOCOL_CAP_BITS,
  PROTOCOL_LIMITS,
  PROTOCOL_REV,
  SHORTCUT_ACCENTS_CATALOG,
  SHORTCUT_BADGE_STYLES_CATALOG,
  SHORTCUT_ROUTES_CATALOG,
  STUDIO_LIMITS,
  STUDIO_REV,
  SYSTEM_WS_COMMANDS,
  TOOLS_ITEMS_CATALOG,
  WAKE_WORD_PRESETS_CATALOG,
  type WakeWordPresetSpec,
  WORLD_CLOCK_ZONES_CATALOG,
  type WorldClockZoneItem,
} from "./protocol-schema.js";
import type { StudioTranslationKey } from "./i18n/index.js";
import type {
  ConfigurableAppId,
  DeviceViewId,
  SystemViewId,
} from "./types.js";

export {
  ACTIVITY_SOURCES_CATALOG,
  ALLOWED_DEVICE_ACTIONS,
  AREA_CATEGORIES_CATALOG,
  type CatalogItem,
  DEFAULT_ACTIVITY_SOURCES,
  DEFAULT_ACTIVITY_SOURCES_TOKENS,
  DEFAULT_AREA_CATEGORIES,
  DEFAULT_AREA_CATEGORIES_TOKENS,
  DEFAULT_DOCK_ROUTES,
  DEFAULT_DOCK_ROUTES_TOKENS,
  DEFAULT_GAMES_ITEMS,
  DEFAULT_GAMES_ITEMS_TOKENS,
  DEFAULT_HOME_CATEGORIES,
  DEFAULT_HOME_CATEGORIES_TOKENS,
  DEFAULT_TOOLS_ITEMS,
  DEFAULT_TOOLS_ITEMS_TOKENS,
  DEVICE_PREF_SPECS_CATALOG,
  DEVICE_PREF_SPECS_MAP,
  type DevicePrefSpecItem,
  DEVICE_WS_COMMANDS,
  GAMES_ITEMS_CATALOG,
  GROUP_ARCHETYPE_CAPABILITIES,
  type GroupArchetypeCapabilitySpec,
  GROUP_DRIFT_EXEMPT_KEYS,
  HOME_CATEGORIES_CATALOG,
  MIN_PROTOCOL_REV,
  PROTOCOL_CAP_BITS,
  PROTOCOL_LIMITS,
  PROTOCOL_REV,
  SHORTCUT_ACCENTS_CATALOG,
  SHORTCUT_BADGE_STYLES_CATALOG,
  SHORTCUT_ROUTES_CATALOG,
  STUDIO_LIMITS,
  STUDIO_REV,
  SYSTEM_WS_COMMANDS,
  TOOLS_ITEMS_CATALOG,
  WAKE_WORD_PRESETS_CATALOG,
  type WakeWordPresetSpec,
  WORLD_CLOCK_ZONES_CATALOG,
  type WorldClockZoneItem,
};

export const MAX_DOCK_ITEMS = PROTOCOL_LIMITS.dock_items_max;
export const MAX_PINNED_ITEMS = PROTOCOL_LIMITS.pinned_items_max;
export const SHORTCUT_LABEL_MAX = PROTOCOL_LIMITS.shortcut_label_max_chars;
export const PINNED_PAGE_TITLE_MAX = PROTOCOL_LIMITS.pinned_page_title_max_chars;
export const MAX_PINNED_GRID_PAGES = PROTOCOL_LIMITS.pinned_grid_max_pages;
export const PINNED_GRID_MAX_COLS = PROTOCOL_LIMITS.pinned_grid_max_cols;
export const PINNED_GRID_MAX_ROWS = PROTOCOL_LIMITS.pinned_grid_max_rows;

export interface NativeAppRegistryEntry {
  readonly id: ConfigurableAppId;
  readonly dockToken: `app:${string}`;
  readonly startScreenLabel: string;
  readonly modalTitleKey: StudioTranslationKey;
}

export const NATIVE_APP_REGISTRY: ReadonlyArray<NativeAppRegistryEntry> = [
  { id: "pinned", dockToken: "app:pinned", startScreenLabel: "Pinned", modalTitleKey: "dialogs.app_pinned" },
  { id: "music", dockToken: "app:music", startScreenLabel: "Media", modalTitleKey: "dialogs.app_music" },
  { id: "home_hub", dockToken: "app:home_hub", startScreenLabel: "Home Hub", modalTitleKey: "dialogs.app_home_hub" },
  { id: "cameras", dockToken: "app:cameras", startScreenLabel: "Cameras", modalTitleKey: "dialogs.app_cameras" },
  { id: "area", dockToken: "app:area", startScreenLabel: "Area Controls", modalTitleKey: "dialogs.app_area" },
  { id: "remote", dockToken: "app:remote", startScreenLabel: "Remote", modalTitleKey: "dialogs.app_remote" },
  { id: "weather", dockToken: "app:weather", startScreenLabel: "Weather", modalTitleKey: "dialogs.app_weather" },
  { id: "time", dockToken: "app:time", startScreenLabel: "Time App", modalTitleKey: "dialogs.app_time" },
  { id: "calendar", dockToken: "app:calendar", startScreenLabel: "Calendar", modalTitleKey: "dialogs.app_calendar" },
  { id: "clock", dockToken: "app:clock", startScreenLabel: "Clock Face", modalTitleKey: "dialogs.app_clock" },
  { id: "tools", dockToken: "app:tools", startScreenLabel: "Tools", modalTitleKey: "dialogs.app_tools" },
  { id: "games", dockToken: "app:games", startScreenLabel: "Games", modalTitleKey: "dialogs.app_games" },
];

export const NATIVE_DOCK_APP_TOKENS: ReadonlyArray<string> = NATIVE_APP_REGISTRY.map(
  (entry) => entry.dockToken,
);

export const NATIVE_DOCK_CONFIG_APP_MAP: Readonly<Partial<Record<string, ConfigurableAppId>>> =
  Object.fromEntries(NATIVE_APP_REGISTRY.map((entry) => [entry.dockToken, entry.id]));

export const START_SCREEN_CONFIG_APP_MAP: Readonly<Partial<Record<string, ConfigurableAppId>>> =
  Object.fromEntries(NATIVE_APP_REGISTRY.map((entry) => [entry.startScreenLabel, entry.id]));

export const APP_MODAL_TITLE_KEYS: Readonly<Record<ConfigurableAppId, StudioTranslationKey>> =
  Object.fromEntries(NATIVE_APP_REGISTRY.map((entry) => [entry.id, entry.modalTitleKey])) as Record<
    ConfigurableAppId,
    StudioTranslationKey
  >;

export const MAX_WALLPAPER_UPLOAD_BYTES = STUDIO_LIMITS.wallpaper_upload_max_bytes;
export const PHOTO_LIBRARY_PAGE_SIZE = 36;

export const VIRTUAL_COLLECTION_ALL = "__all__";
export const VIRTUAL_COLLECTION_DEFAULTS = "__defaults__";
export const VIRTUAL_COLLECTION_UPLOADS = "__uploads__";
export const VIRTUAL_COLLECTION_UNCATEGORIZED = "__uncategorized__";

export const DEVICE_VIEW_SLUGS: Readonly<
  Record<Exclude<DeviceViewId, "select_device_prompt" | "discovered_devices">, string>
> = {
  dashboard: "overview",
  display: "display",
  interface: "interface",
  audio_voice: "audio",
  power: "power",
  presence: "presence",
  system: "system",
};

export const SYSTEM_VIEW_SLUGS: Readonly<Record<SystemViewId, string>> = {
  system_overview: "overview",
  shared_entities: "shared",
  photos: "photos",
  remotes: "remotes",
  system_sync: "groups",
  area_tracking: "presence",
  system_tools: "tools",
};

export const START_SCREEN_OPTIONS: ReadonlyArray<string> =
  DEVICE_PREF_SPECS_MAP.start_screen?.options ?? [];

export const HOME_CLOCK_TAP_OPTIONS: ReadonlyArray<string> =
  DEVICE_PREF_SPECS_MAP.home_clock_tap_action?.options ?? [];

export const HOME_DATE_TAP_OPTIONS: ReadonlyArray<string> =
  DEVICE_PREF_SPECS_MAP.home_date_tap_action?.options ?? [];

export const HOME_WEATHER_TAP_OPTIONS: ReadonlyArray<string> =
  DEVICE_PREF_SPECS_MAP.home_weather_tap_action?.options ?? [];

export const CALENDAR_WEEK_START_OPTIONS: ReadonlyArray<string> =
  DEVICE_PREF_SPECS_MAP.calendar_week_start?.options ?? [];

export const MAX_WORLD_CLOCKS = PROTOCOL_LIMITS.world_clocks_max;
export const DEFAULT_ALARMS_SUMMARY = "07:00|0|1;08:30|0|2";
export const MAX_ALARM_SLOTS = PROTOCOL_LIMITS.alarms_max;

export interface WakeWordModelMeta {
  readonly sensKey: string;
  readonly cutoffKey: string;
  readonly wakeWordName: string;
  readonly presets: Readonly<{
    "Slightly sensitive": number;
    "Moderately sensitive": number;
    "Very sensitive": number;
  }>;
}

export const WAKE_WORD_CUTOFF_MIN = DEVICE_PREF_SPECS_MAP.ww_cutoff_okay_nabu?.min ?? 77;
export const WAKE_WORD_CUTOFF_MAX = DEVICE_PREF_SPECS_MAP.ww_cutoff_okay_nabu?.max ?? 254;

/**
 * Per-model micro_wake_word sensitivity presets derived from `protocol_v1.json` (`D-096`).
 */
export const WAKE_WORD_MODELS: ReadonlyArray<WakeWordModelMeta> = WAKE_WORD_PRESETS_CATALOG.map(
  (spec) => ({
    sensKey: spec.sensKey,
    cutoffKey: spec.cutoffKey,
    wakeWordName: spec.name,
    presets: spec.presets,
  }),
);

export const WAKE_WORD_BY_SENS_KEY: Readonly<Record<string, WakeWordModelMeta>> =
  Object.fromEntries(WAKE_WORD_MODELS.map((m) => [m.sensKey, m]));

export const WAKE_WORD_BY_CUTOFF_KEY: Readonly<Record<string, WakeWordModelMeta>> =
  Object.fromEntries(WAKE_WORD_MODELS.map((m) => [m.cutoffKey, m]));

export const RETURN_TO_HOME_TIMEOUT_OPTIONS: ReadonlyArray<string> =
  DEVICE_PREF_SPECS_MAP.return_to_home_timeout?.options ?? [];

export const DEFAULT_DEVICE_GROUP_IDS = new Set([
  "pocket_carry",
  "handhelds",
  "wearables",
  "wall_panels",
]);

export const GROUP_DISPLAY_NON_PREF_KEYS: ReadonlyArray<string> = [
  "wallpaper_mode",
  "wallpaper_source",
  "wallpaper_collection",
  "wallpaper_cycle_minutes",
  "screensaver_photo_mode",
  "screensaver_photo_source",
  "screensaver_photo_collection",
  "screensaver_cycle_minutes",
  "screensaver_shuffle",
  "screensaver_camera_entity",
  "screensaver_camera_grid_entities",
  "device_custom_color",
];

export const GROUP_INTERFACE_NON_PREF_KEYS: ReadonlyArray<string> = [
  "dock_items",
  "pinned_items",
  "pinned_page_titles",
  "area_categories",
  "home_categories",
  "broadcast_speaker_entities",
  "camera_visible_entities",
  "camera_carousel_entities",
  "camera_pinned_entity",
  "tools_items",
  "games_items",
  "activity_card",
  "activity_sources",
  "device_remote_group",
  "security_pin_policy",
];

export const LABEL_ACRONYMS: Record<string, string> = {
  ble: "BLE",
  cpu: "CPU",
  db: "dB",
  dbm: "dBm",
  dns: "DNS",
  esp: "ESP",
  esphome: "ESPHome",
  ha: "HA",
  http: "HTTP",
  id: "ID",
  imu: "IMU",
  ip: "IP",
  ips: "IPS",
  led: "LED",
  ma: "MA",
  mac: "MAC",
  mic: "Mic",
  mjpeg: "MJPEG",
  ota: "OTA",
  pin: "PIN",
  pmu: "PMU",
  psram: "PSRAM",
  ram: "RAM",
  rgb: "RGB",
  rssi: "RSSI",
  rtsp: "RTSP",
  sram: "SRAM",
  ssid: "SSID",
  tts: "TTS",
  ui: "UI",
  url: "URL",
  usb: "USB",
  uuid: "UUID",
  va: "VA",
  wifi: "Wi-Fi",
  "wi-fi": "Wi-Fi",
};
