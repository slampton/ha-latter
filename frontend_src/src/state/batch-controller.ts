/**
 * Client-Derived `Batch controls` & Staged Draft Controller (`BatchController`, `D-064`, `D-111`).
 *
 * - Derives `SharedControlItem[]` directly on the client from `DEVICE_PREF_SPECS_CATALOG` +
 *   per-Device `dev.prefs` on `state.system_devices` (`groups_controls.py` & `system_controls` eliminated).
 * - Preserves untouched per-Device tokens during `Mixed` pill toggling (`batchPillDrafts`).
 * - Applies `expected_config_rev`, clears committed drafts, and resyncs on conflict.
 */

import { formatWsError, isConflictError, isStudioRevMismatchError } from "../api/ws-client.js";
import {
  ACTIVITY_SOURCES_CATALOG,
  AREA_CATEGORIES_CATALOG,
  type CatalogItem,
  DEFAULT_ACTIVITY_SOURCES,
  DEFAULT_AREA_CATEGORIES,
  DEFAULT_GAMES_ITEMS,
  DEFAULT_HOME_CATEGORIES,
  DEFAULT_TOOLS_ITEMS,
  DEVICE_PREF_SPECS_CATALOG,
  GAMES_ITEMS_CATALOG,
  GROUP_DISPLAY_NON_PREF_KEYS,
  GROUP_DRIFT_EXEMPT_KEYS,
  GROUP_INTERFACE_NON_PREF_KEYS,
  HOME_CATEGORIES_CATALOG,
  STUDIO_LIMITS,
  TOOLS_ITEMS_CATALOG,
  VIRTUAL_COLLECTION_ALL,
  VIRTUAL_COLLECTION_DEFAULTS,
  VIRTUAL_COLLECTION_UNCATEGORIZED,
  VIRTUAL_COLLECTION_UPLOADS,
  WAKE_WORD_BY_SENS_KEY,
} from "../constants.js";
import { type StudioTranslationKey, t } from "../i18n/index.js";
import type {
  DeviceCapabilities,
  DeviceGroup,
  SharedControlItem,
  SharedControlTarget,
  StudioStatePayload,
  SystemDeviceEntry,
} from "../types.js";
import { isValidHexColor, parseBoolPref } from "../utils/format.js";
import { type BatchPillState, isCatalogItemSupported, type StudioStoreContext } from "./store-types.js";

const PILL_CATALOG_BY_PREF: Readonly<Record<string, ReadonlyArray<CatalogItem>>> = {
  games_items: GAMES_ITEMS_CATALOG,
  tools_items: TOOLS_ITEMS_CATALOG,
};

const DISPLAY_NON_PREF_KEY_SET = new Set<string>(GROUP_DISPLAY_NON_PREF_KEYS);
const INTERFACE_NON_PREF_KEY_SET = new Set<string>(GROUP_INTERFACE_NON_PREF_KEYS);
const SHARED_SECTION_TITLES: Readonly<Record<string, string>> = {
  display: "Display", interface: "Interface", audio: "Audio", power: "Power", presence: "Presence", system: "System",
};
const SHARED_SECTION_ORDER: Readonly<Record<string, number>> = {
  display: 0, interface: 1, audio: 2, power: 3, presence: 4, system: 5,
};

const SHARED_CONTROL_LAYOUT: Readonly<Record<string, readonly [string, number]>> = {
  auto_brightness_mode: ["brightness", 10], manual_brightness: ["brightness", 20],
  day_brightness: ["brightness", 30], night_brightness: ["brightness", 40],
  day_start_hour: ["brightness", 50], night_start_hour: ["brightness", 60],
  screensaver_mode: ["screensaver", 110], screensaver_timeout: ["screensaver", 115],
  screensaver_style: ["screensaver", 120],
  screensaver_clock_face: ["screensaver", 125], screensaver_camera_layout: ["screensaver", 126],
  screensaver_brightness: ["screensaver", 130], screensaver_photo_collection: ["screensaver", 140],
  screensaver_cycle_minutes: ["screensaver", 150], screensaver_shuffle: ["screensaver", 160],
  screensaver_photo_clock: ["screensaver", 170], screensaver_camera_clock: ["screensaver", 172],
  accent_color: ["colors_wallpapers", 210], theme_color_hex: ["colors_wallpapers", 220],
  glass_style: ["colors_wallpapers", 230], wallpaper_source: ["colors_wallpapers", 240],
  wallpaper_collection: ["colors_wallpapers", 250], wallpaper_cycle_minutes: ["colors_wallpapers", 260],
  wallpaper_scrim: ["colors_wallpapers", 270], va_visual_profile: ["voice_visuals", 310],
  home_screen_enabled: ["home_screen", 10], start_screen: ["home_screen", 20],
  return_to_home_timeout: ["home_screen", 30], home_show_time: ["home_screen", 40],
  home_clock_tap_action: ["home_screen", 50], home_show_date: ["home_screen", 60],
  home_date_tap_action: ["home_screen", 70], home_show_weather: ["home_screen", 80],
  home_weather_tap_action: ["home_screen", 90], home_show_battery: ["home_screen", 100],
  wake_greeting: ["home_screen", 110], weather_background: ["home_screen", 120],
  home_sun: ["home_screen", 130], home_moon: ["home_screen", 140],
  activity_card: ["home_screen", 150], activity_sources: ["home_screen", 160],
  time_format: ["clock_time", 210], clock_face: ["clock_time", 220],
  show_clock_seconds: ["clock_time", 230], clock_show_weather: ["clock_time", 232],
  clock_show_alarm: ["clock_time", 234], show_utc_clock: ["clock_time", 240],
  calendar_default_tab: ["calendar", 310], calendar_lookahead_days: ["calendar", 320],
  calendar_week_start: ["calendar", 330], music_default_tab: ["music", 410],
  album_art_style: ["music", 420], music_overlay_style: ["music", 430],
  music_auto_open: ["music", 440], album_sort_order: ["music", 450],
  artist_album_sort_order: ["music", 460], podcast_sort_order: ["music", 470],
  camera_default_view: ["cameras", 510], camera_framing: ["cameras", 520],
  camera_carousel_interval: ["cameras", 530], camera_stream_mode: ["cameras", 540],
  camera_hud_timeout: ["cameras", 550], camera_doorbell_popup: ["cameras", 560],
  weather_app_background: ["weather_sky", 610], nav_bar_overflow: ["apps_launchers", 705],
  home_categories: ["apps_launchers", 710], area_categories: ["apps_launchers", 720],
  device_remote_group: ["apps_launchers", 730], tools_items: ["apps_launchers", 740],
  games_items: ["apps_launchers", 750], wake_word_mode: ["voice_assistant", 10],
  wake_screen_on_assist: ["voice_assistant", 20], sync_device_area: ["voice_assistant", 30],
  area_follow_dwell_s: ["voice_assistant", 40],
  ww_sens_okay_nabu: ["wake_word_sensitivity", 110], ww_cutoff_okay_nabu: ["wake_word_sensitivity", 111],
  ww_sens_hey_jarvis: ["wake_word_sensitivity", 120], ww_cutoff_hey_jarvis: ["wake_word_sensitivity", 121],
  ww_sens_hey_mycroft: ["wake_word_sensitivity", 130], ww_cutoff_hey_mycroft: ["wake_word_sensitivity", 131],
  area_handoff: ["sound_playback", 210], alert_volume: ["sound_playback", 220],
  volume_step_size: ["sound_playback", 230], game_sound_effects: ["sound_playback", 240],
  tap_to_wake: ["sleep_wake", 10], pickup_to_wake: ["sleep_wake", 20],
  battery_screen_timeout: ["sleep_wake", 30], docked_screen_timeout: ["sleep_wake", 40],
  battery_hibernate_timeout: ["sleep_wake", 50],
  do_not_disturb: ["dnd_notifications", 110], notify_wake_policy: ["dnd_notifications", 120],
  dnd_allow_critical: ["dnd_notifications", 130],
  bedtime_active: ["bedtime", 210], bedtime_display: ["bedtime", 220],
  bedtime_brightness: ["bedtime", 230], bedtime_mute_wake_word: ["bedtime", 240],
  bedtime_schedule: ["bedtime", 250], bedtime_start_hour: ["bedtime", 260],
  bedtime_end_hour: ["bedtime", 270],
  ble_beacon_enabled: ["area_tracking", 10], ble_auto_switch: ["area_tracking", 20],
  ble_beacon_mode: ["area_tracking", 30],
  security_pin_policy: ["security", 10], settings_access_policy: ["security", 20],
};

export const BUILTIN_WALLPAPER_PRESET_OPTIONS: ReadonlyArray<
  readonly [id: `preset:${string}`, labelKey: StudioTranslationKey]
> = [
  ["preset:day_night_sky", "wp_preset.day_night_sky"],
  ["preset:forest_mountains", "wp_preset.forest_mountains"],
  ["preset:wheat_field", "wp_preset.wheat_field"],
  ["preset:ocean_waves", "wp_preset.ocean_waves"],
  ["preset:sahara_dunes", "wp_preset.sahara_dunes"],
  ["preset:andromeda_galaxy", "wp_preset.andromeda_galaxy"],
  ["preset:mars_crater", "wp_preset.mars_crater"],
];

function parseCsvTokens(raw: string | undefined | null): string[] {
  return String(raw || "").split(",").map((s) => s.trim()).filter(Boolean);
}

function entryCapabilities(dev: SystemDeviceEntry): DeviceCapabilities {
  return {
    ...(dev.is_round !== undefined ? { is_round: dev.is_round } : {}),
    ...(dev.has_imu !== undefined ? { has_imu: dev.has_imu } : {}),
    has_battery: dev.has_battery,
    has_ble_beacon: dev.has_ble,
    is_roaming_device: dev.is_roaming,
    ...(dev.hw_jpeg !== undefined ? { hw_jpeg: dev.hw_jpeg } : {}),
  };
}

function readDevPrefRaw(dev: SystemDeviceEntry, state: StudioStatePayload, key: string, fallback: unknown): unknown {
  if (dev.prefs && key in dev.prefs) return dev.prefs[key];
  if (state.subentry_id === dev.subentry_id && state.config && key in state.config) return state.config[key];
  if (key === "device_remote_group" && dev.device_remote_group) return dev.device_remote_group;
  if (key === "ble_beacon_mode" && dev.ble_beacon_mode) return dev.ble_beacon_mode;
  return fallback;
}

export function deriveBatchControls(state: StudioStatePayload | null | undefined): SharedControlItem[] {
  if (!state) return [];
  const hwDevices = (state.system_devices || []).filter((d) => d.kind !== "ble_tag");
  if (!hwDevices.length) return [];
  const overlay = state.locale_strings ?? null;

  const controls: SharedControlItem[] = [];
  const makeEntry = (
    prefKey: string,
    section: string,
    domain: string,
    name: string,
    targets: SharedControlTarget[],
    extra?: Partial<SharedControlItem>,
  ): void => {
    if (!targets.length) return;
    controls.push({
      key: `${section}:${domain}:${name.toLowerCase()}`,
      pref_key: prefKey,
      section,
      section_title: SHARED_SECTION_TITLES[section] || section,
      subgroup: SHARED_CONTROL_LAYOUT[prefKey]?.[0] ?? "",
      name,
      domain,
      state: "",
      options: [],
      targets,
      ...extra,
    });
  };

  const makeTargets = (
    prefKey: string,
    resolveState: (dev: SystemDeviceEntry) => string,
    predicate?: (dev: SystemDeviceEntry) => boolean,
  ): SharedControlTarget[] =>
    hwDevices
      .filter((dev) => (predicate ? predicate(dev) : true))
      .map((dev) => ({
        device_slug: dev.device_slug,
        device_group: dev.device_group || "custom",
        is_online: dev.is_online,
        is_roaming: dev.is_roaming,
        pref_key: prefKey,
        state: resolveState(dev),
      }));

  for (const spec of DEVICE_PREF_SPECS_CATALOG) {
    if (spec.section === "developer" || (spec.domain !== "select" && spec.domain !== "switch" && spec.domain !== "number")) continue;
    const targets = makeTargets(
      spec.key,
      (dev) => {
        const val = readDevPrefRaw(dev, state, spec.key, spec.default);
        return spec.domain === "switch" ? (parseBoolPref(val, Boolean(spec.default)) ? "on" : "off") : String(val ?? spec.default);
      },
      (dev) => isCatalogItemSupported(spec, entryCapabilities(dev)),
    );
    makeEntry(spec.key, spec.section, spec.domain, spec.label, targets, {
      state: spec.domain === "switch" ? (spec.default ? "on" : "off") : String(spec.default),
      options: [...spec.options],
      min: spec.min,
      max: spec.max,
      step: spec.step,
      unit: spec.unit,
    });
  }

  for (const [key, label, sec, roamingOnly, defBool] of [
    ["ble_auto_switch", "Auto-switch active Area", "presence", false, false],
    ["sync_device_area", "Voice Follows Me", "audio", true, false],
    ["area_handoff", "Media Area handoff", "audio", false, true],
  ] as const) {
    makeEntry(
      key,
      sec,
      "switch",
      label,
      makeTargets(
        key,
        (dev) => (parseBoolPref(readDevPrefRaw(dev, state, key, defBool), defBool) ? "on" : "off"),
        roamingOnly ? (dev) => Boolean(dev.is_roaming) : undefined,
      ),
      { state: defBool ? "on" : "off" },
    );
  }
  makeEntry(
    "area_follow_dwell_s",
    "audio",
    "number",
    "Area follow dwell",
    makeTargets("area_follow_dwell_s", (dev) => String(readDevPrefRaw(dev, state, "area_follow_dwell_s", 10) ?? 10), (dev) => Boolean(dev.is_roaming)),
    { state: "10", min: STUDIO_LIMITS.area_follow_dwell_min_s, max: STUDIO_LIMITS.area_follow_dwell_max_s, step: 1, unit: "s" },
  );
  makeEntry(
    "security_pin_policy",
    "system",
    "select",
    "Perimeter security policy",
    makeTargets("security_pin_policy", (dev) => String(readDevPrefRaw(dev, state, "security_pin_policy", "auto") || "auto")),
    { state: "auto", options: ["auto", "allow", "require_pin", "block"] },
  );
  makeEntry(
    "theme_color_hex",
    "display",
    "color",
    "Custom accent color",
    makeTargets("theme_color_hex", (dev) => String(readDevPrefRaw(dev, state, "theme_color_hex", "#3898FF") || "#3898FF")),
    { state: "#3898FF" },
  );

  const wpOpts = ["", ...BUILTIN_WALLPAPER_PRESET_OPTIONS.map(([id]) => id)];
  const wpLabels: Record<string, string> = {
    "": t("batch.wp_none", undefined, overlay),
    ...Object.fromEntries(
      BUILTIN_WALLPAPER_PRESET_OPTIONS.map(([id, labelKey]) => [id, t(labelKey, undefined, overlay)]),
    ),
  };
  makeEntry("wallpaper_source", "display", "select", "Wallpaper", makeTargets("wallpaper_source", (dev) => String(readDevPrefRaw(dev, state, "wallpaper_source", "") ?? "")), { options: wpOpts, option_labels: wpLabels });
  makeEntry("wallpaper_cycle_minutes", "display", "select", "Wallpaper rotation", makeTargets("wallpaper_cycle_minutes", (dev) => String(readDevPrefRaw(dev, state, "wallpaper_cycle_minutes", 0) ?? 0)), { state: "0", options: ["0", "5", "15", "30", "60", "360", "1440"] });

  const colOpts = [VIRTUAL_COLLECTION_ALL, VIRTUAL_COLLECTION_DEFAULTS, VIRTUAL_COLLECTION_UPLOADS, VIRTUAL_COLLECTION_UNCATEGORIZED];
  const colLabels: Record<string, string> = {
    [VIRTUAL_COLLECTION_ALL]: t("photos.filter_all", undefined, overlay),
    [VIRTUAL_COLLECTION_DEFAULTS]: t("photos.filter_defaults", undefined, overlay),
    [VIRTUAL_COLLECTION_UPLOADS]: t("photos.filter_my_photos", undefined, overlay),
    [VIRTUAL_COLLECTION_UNCATEGORIZED]: t("photos.filter_uncategorized", undefined, overlay),
  };
  for (const col of state.photo_collections || []) {
    if (col.id && !(col.id in colLabels)) {
      colOpts.push(col.id);
      colLabels[col.id] = col.name || col.id;
    }
  }
  makeEntry("wallpaper_collection", "display", "select", "Wallpaper collection", makeTargets("wallpaper_collection", (dev) => String(readDevPrefRaw(dev, state, "wallpaper_collection", "") ?? "")), {
    options: ["", ...colOpts],
    option_labels: { "": t("batch.col_not_using", undefined, overlay), ...colLabels },
  });
  makeEntry("screensaver_photo_collection", "display", "select", "Photo Frame collection", makeTargets("screensaver_photo_collection", (dev) => String(readDevPrefRaw(dev, state, "screensaver_photo_collection", VIRTUAL_COLLECTION_ALL) || VIRTUAL_COLLECTION_ALL)), {
    state: VIRTUAL_COLLECTION_ALL,
    options: colOpts,
    option_labels: colLabels,
  });
  makeEntry("screensaver_cycle_minutes", "display", "select", "Photo Frame rotation", makeTargets("screensaver_cycle_minutes", (dev) => String(readDevPrefRaw(dev, state, "screensaver_cycle_minutes", 5) ?? 5)), {
    state: "5",
    options: ["0", "1", "5", "15", "30", "60", "360", "1440"],
  });
  makeEntry("screensaver_shuffle", "display", "switch", "Shuffle Photo Frame photos", makeTargets("screensaver_shuffle", (dev) => (parseBoolPref(readDevPrefRaw(dev, state, "screensaver_shuffle", false), false) ? "on" : "off")), { state: "off" });
  makeEntry("activity_card", "interface", "switch", "Home activity card", makeTargets("activity_card", (dev) => (parseBoolPref(readDevPrefRaw(dev, state, "activity_card", true), true) ? "on" : "off")), { state: "on" });

  for (const [key, label, minReq, catalog, defCsv] of [
    ["activity_sources", "Activity card sources", 0, ACTIVITY_SOURCES_CATALOG, DEFAULT_ACTIVITY_SOURCES],
    ["home_categories", "Home Hub categories", 1, HOME_CATEGORIES_CATALOG, DEFAULT_HOME_CATEGORIES],
    ["area_categories", "Area control categories", 1, AREA_CATEGORIES_CATALOG, DEFAULT_AREA_CATEGORIES],
    ["tools_items", "Tools", 1, TOOLS_ITEMS_CATALOG, DEFAULT_TOOLS_ITEMS],
    ["games_items", "Games", 1, GAMES_ITEMS_CATALOG, DEFAULT_GAMES_ITEMS],
  ] as const) {
    makeEntry(key, "interface", "pills", label, makeTargets(key, (dev) => String(readDevPrefRaw(dev, state, key, defCsv) ?? defCsv)), {
      options: catalog.map((c) => c.token),
      option_labels: Object.fromEntries(catalog.map((c) => [c.token, c.label])),
      min: minReq,
    });
  }

  const remGroups = state.system_config?.remote_groups || [];
  makeEntry(
    "device_remote_group",
    "interface",
    "select",
    "Remote control scope",
    makeTargets("device_remote_group", (dev) => String(readDevPrefRaw(dev, state, "device_remote_group", "area_auto") || "area_auto")),
    {
      state: "area_auto",
      options: ["area_auto", ...remGroups.map((rg) => `group:${rg.id}`), "all"],
      option_labels: {
        area_auto: "Follow the active Area",
        ...Object.fromEntries(remGroups.map((rg) => [`group:${rg.id}`, `Group: ${rg.name}`])),
        all: "All System remotes",
      },
    },
  );

  return controls.sort((a, b) => {
    const secDiff = (SHARED_SECTION_ORDER[a.section] ?? 99) - (SHARED_SECTION_ORDER[b.section] ?? 99);
    if (secDiff !== 0) return secDiff;
    const ordDiff = (SHARED_CONTROL_LAYOUT[a.pref_key || ""]?.[1] ?? 999) - (SHARED_CONTROL_LAYOUT[b.pref_key || ""]?.[1] ?? 999);
    return ordDiff !== 0 ? ordDiff : a.name.toLowerCase().localeCompare(b.name.toLowerCase());
  });
}

function matchesBatchFilter(
  filter: string,
  item: { is_online?: boolean | undefined; is_roaming?: boolean | undefined; device_group?: string | undefined },
): boolean {
  if (filter === "all") return true;
  if (filter === "online") return Boolean(item.is_online);
  if (filter === "roaming") return Boolean(item.is_roaming);
  if (filter === "stationary") return !item.is_roaming;
  return (item.device_group || "custom") === (filter.startsWith("group:") ? filter.slice(6) : filter);
}

export class BatchController {
  private readonly store: StudioStoreContext;
  private cachedStateRef: StudioStatePayload | null = null;
  private cachedControls: SharedControlItem[] = [];

  readonly batchPillDrafts = new Map<string, Record<string, boolean>>();
  batchBusy = false;

  constructor(store: StudioStoreContext) {
    this.store = store;
  }

  getBatchControls(): SharedControlItem[] {
    const st = this.store.state;
    if (!st) return [];
    if (this.cachedStateRef !== st) {
      this.cachedStateRef = st;
      this.cachedControls = deriveBatchControls(st);
    }
    return this.cachedControls;
  }

  get batchDraft(): Map<string, unknown> { return this.store.batchDraft; }
  get hasBatchDraft(): boolean { return this.batchDraftCount > 0; }

  private stagedKeySet(): Set<string> {
    const keys = new Set<string>(this.store.batchDraft.keys());
    for (const [pk, deltas] of this.batchPillDrafts.entries()) {
      if (Object.keys(deltas).length > 0) keys.add(pk);
    }
    return keys;
  }

  get batchDraftCount(): number { return this.stagedKeySet().size; }

  setBatchTargetFilter(nextFilter: string): void {
    const cleaned = String(nextFilter || "all").trim() || "all";
    if (this.store.batchTargetFilter === cleaned) return;
    this.store.batchTargetFilter = cleaned;
    this.resetBatchDraft();
  }

  matchingBatchDevices(): SystemDeviceEntry[] {
    const filter = this.store.batchTargetFilter || "all";
    return (this.store.state?.system_devices || []).filter((d) => d.kind !== "ble_tag" && matchesBatchFilter(filter, d));
  }

  filteredControlTargets(ctrl: SharedControlItem): SharedControlTarget[] {
    const filter = this.store.batchTargetFilter || "all";
    return (ctrl.targets || []).filter((t) => matchesBatchFilter(filter, t));
  }

  getEffectiveBatchValue(ctrl: SharedControlItem): { value: string; mixed: boolean; staged: boolean } {
    const prefKey = ctrl.pref_key || "";
    if (prefKey && this.store.batchDraft.has(prefKey)) {
      const raw = this.store.batchDraft.get(prefKey);
      return { value: ctrl.domain === "switch" ? (raw ? "on" : "off") : String(raw ?? ""), mixed: false, staged: true };
    }
    const targets = this.filteredControlTargets(ctrl);
    const firstTarget = targets[0];
    if (!firstTarget) return { value: String(ctrl.state ?? ""), mixed: false, staged: false };
    return {
      value: String(firstTarget.state ?? ""),
      mixed: new Set(targets.map((t) => String(t.state ?? ""))).size > 1,
      staged: false,
    };
  }

  private applyTokenDeltasToCsv(baseCsv: string, deltas: Record<string, boolean>, canonicalOrder: readonly string[]): string {
    const current = parseCsvTokens(baseCsv);
    const active = new Set(current);
    for (const [tok, wantOn] of Object.entries(deltas)) {
      if (wantOn) active.add(tok);
      else active.delete(tok);
    }
    const preserved = current.filter((tok) => active.has(tok));
    const preservedSet = new Set(preserved);
    const appended = canonicalOrder.filter((tok) => active.has(tok) && !preservedSet.has(tok));
    const extras = Array.from(active).filter((tok) => !preservedSet.has(tok) && !appended.includes(tok));
    return [...preserved, ...appended, ...extras].join(",");
  }

  private targetDeviceCaps(target: SharedControlTarget): DeviceCapabilities | undefined {
    const dev = (this.store.state?.system_devices || []).find((d) => Boolean(target.device_slug && d.device_slug === target.device_slug));
    return dev ? entryCapabilities(dev) : undefined;
  }

  private pillCatalogMap(prefKey: string): Map<string, CatalogItem> | null {
    const catalog = PILL_CATALOG_BY_PREF[prefKey];
    return catalog ? new Map(catalog.map((c) => [c.token, c])) : null;
  }

  getEffectiveBatchPillStates(ctrl: SharedControlItem): BatchPillState[] {
    const prefKey = ctrl.pref_key || "";
    const options = ctrl.options || [];
    const labels = ctrl.option_labels || {};
    const targets = this.filteredControlTargets(ctrl);
    const deltas = (prefKey && this.batchPillDrafts.get(prefKey)) || {};
    const explicitCsv = prefKey && this.store.batchDraft.has(prefKey) ? String(this.store.batchDraft.get(prefKey) ?? "") : null;
    const capByToken = this.pillCatalogMap(prefKey);
    const targetEntries = capByToken ? targets.map((target) => ({ target, caps: this.targetDeviceCaps(target) })) : null;
    const explicitSet = explicitCsv !== null ? new Set(parseCsvTokens(explicitCsv)) : null;

    const out: BatchPillState[] = [];
    for (const token of options) {
      const catItem = capByToken?.get(token);
      let capableTargets = targets;
      if (catItem?.capability && targetEntries?.length) {
        capableTargets = targetEntries.filter((e) => isCatalogItemSupported(catItem, e.caps)).map((e) => e.target);
        if (!capableTargets.length) continue;
      }
      const label = labels[token] || token;
      if (explicitSet) {
        out.push({ token, label, state: explicitSet.has(token) ? "on" : "off", staged: true });
      } else if (token in deltas) {
        out.push({ token, label, state: deltas[token] ? "on" : "off", staged: true });
      } else if (!capableTargets.length) {
        out.push({ token, label, state: "off", staged: false });
      } else {
        const onCount = capableTargets.filter((t) => parseCsvTokens(t.state).includes(token)).length;
        out.push({
          token,
          label,
          state: onCount === 0 ? "off" : onCount === capableTargets.length ? "on" : "mixed",
          staged: false,
        });
      }
    }
    return out;
  }

  stageBatchSetting(key: string, value: unknown): void {
    const cleanKey = String(key || "").trim();
    if (!cleanKey) return;
    this.batchPillDrafts.delete(cleanKey);
    this.store.batchDraft.set(cleanKey, value);
    const wwMeta = WAKE_WORD_BY_SENS_KEY[cleanKey];
    if (wwMeta && String(value ?? "") !== "custom") this.store.batchDraft.delete(wwMeta.cutoffKey);
    this.store.host.requestUpdate();
  }

  stageBatchColor(ctrl: SharedControlItem, hex: string): void {
    const cleaned = String(hex || "").trim().toUpperCase();
    if (!ctrl.pref_key || !isValidHexColor(cleaned)) return;
    this.store.batchDraft.set(ctrl.pref_key, cleaned);
    this.store.batchDraft.set("accent_color", "custom");
    this.store.host.requestUpdate();
  }

  stageBatchPillToggle(ctrl: SharedControlItem, rawToken: string, forceEnabled?: boolean): void {
    const prefKey = ctrl.pref_key || "";
    const token = String(rawToken || "").trim();
    if (!prefKey || !token) return;

    const currentPill = this.getEffectiveBatchPillStates(ctrl).find((p) => p.token === token);
    const wantOn = forceEnabled !== undefined ? Boolean(forceEnabled) : currentPill?.state !== "on";
    const targets = this.filteredControlTargets(ctrl);
    const order = ctrl.options || [];
    const existingDeltas = { ...(this.batchPillDrafts.get(prefKey) || {}) };

    if (this.store.batchDraft.has(prefKey)) {
      const fullSet = new Set(parseCsvTokens(String(this.store.batchDraft.get(prefKey) ?? "")));
      for (const opt of order) existingDeltas[opt] = fullSet.has(opt);
      this.store.batchDraft.delete(prefKey);
    }

    const candidateDeltas: Record<string, boolean> = { ...existingDeltas, [token]: wantOn };
    const capByToken = this.pillCatalogMap(prefKey);
    const clickedItem = capByToken?.get(token);
    const minRequired = ctrl.min ?? 0;

    if (!wantOn && minRequired > 0 && targets.length > 0) {
      const violatesMin = targets.some((t) => {
        const nextTokens = parseCsvTokens(this.applyTokenDeltasToCsv(t.state, candidateDeltas, order));
        if (nextTokens.length < minRequired) return true;
        if (!capByToken) return false;
        const tCaps = this.targetDeviceCaps(t);
        if (clickedItem && !isCatalogItemSupported(clickedItem, tCaps)) return false;
        const supportedNext = nextTokens.filter((tok) => {
          const item = capByToken.get(tok);
          return item ? isCatalogItemSupported(item, tCaps) : true;
        });
        return supportedNext.length < minRequired;
      });
      if (violatesMin) {
        const errKey =
          prefKey === "tools_items"
            ? "common.keep_one_tool_enabled"
            : prefKey === "games_items"
              ? "common.keep_one_game_enabled"
              : "common.keep_one_category_enabled";
        this.store.showToast(this.store.t(errKey), true);
        return;
      }
    }

    const relevantTargets =
      clickedItem?.capability && targets.length > 0
        ? targets.filter((t) => isCatalogItemSupported(clickedItem, this.targetDeviceCaps(t)))
        : targets;
    if (relevantTargets.length > 0 && relevantTargets.every((t) => parseCsvTokens(t.state).includes(token) === wantOn)) {
      delete candidateDeltas[token];
    }

    if (Object.keys(candidateDeltas).length === 0) this.batchPillDrafts.delete(prefKey);
    else this.batchPillDrafts.set(prefKey, candidateDeltas);
    this.store.host.requestUpdate();
  }

  resetBatchDraft(): void {
    this.store.batchDraft.clear();
    this.batchPillDrafts.clear();
    this.store.host.requestUpdate();
  }

  private keyGroupTier(key: string): "behavior" | "display" | "interface" | null {
    if (GROUP_DRIFT_EXEMPT_KEYS.has(key)) return null;
    const spec = this.store.entity.getPrefSpec(key);
    if (spec) {
      return spec.group_tier === "behavior" || spec.group_tier === "display" || spec.group_tier === "interface"
        ? spec.group_tier
        : null;
    }
    if (DISPLAY_NON_PREF_KEY_SET.has(key)) return "display";
    if (INTERFACE_NON_PREF_KEY_SET.has(key)) return "interface";
    return null;
  }

  previewBatchDetachmentCount(): number {
    if (!this.hasBatchDraft) return 0;
    const tiers: Array<"behavior" | "display" | "interface"> = [];
    for (const key of this.stagedKeySet()) {
      const tier = this.keyGroupTier(key);
      if (tier) tiers.push(tier);
    }
    if (!tiers.length) return 0;

    const groupsById = new Map<string, DeviceGroup>((this.store.state?.device_groups || []).map((g) => [g.id, g]));
    let count = 0;
    for (const dev of this.matchingBatchDevices()) {
      const grpId = dev.device_group || "custom";
      if (!grpId || grpId === "custom") continue;
      const grp = groupsById.get(grpId);
      if (tiers.some((tier) => (tier === "behavior" ? true : tier === "display" ? Boolean(grp?.include_display) : Boolean(grp?.include_interface)))) {
        count += 1;
      }
    }
    return count;
  }

  requestApplyBatchDraft(): void {
    if (!this.hasBatchDraft || this.batchBusy) return;
    const targets = this.matchingBatchDevices();
    if (!targets.length) {
      this.store.showToast(this.store.t("batch.no_targets"), true);
      return;
    }
    if (targets.length === 1) {
      void this.applyBatchDraft();
      return;
    }
    const count = targets.length;
    const settingCount = this.batchDraftCount;
    const controlsByKey = new Map<string, SharedControlItem>(
      this.getBatchControls()
        .filter((c): c is SharedControlItem & { pref_key: string } => Boolean(c.pref_key))
        .map((c) => [c.pref_key, c]),
    );
    const stagedLabels = Array.from(this.stagedKeySet(), (key) => this.store.tPrefLabel(key, controlsByKey.get(key)?.name));
    const bodyText =
      settingCount === 1
        ? this.store.t("confirm.apply_batch.body_one", { count })
        : this.store.t("confirm.apply_batch.body_many", { settingCount, count });
    const settingsSummary = stagedLabels.length > 0 ? ` ${this.store.t("confirm.apply_batch.settings_list", { settings: stagedLabels.join(", ") })}` : "";
    this.store.openConfirm({
      kind: "apply_batch",
      title: this.store.t("confirm.apply_batch.title", { count }),
      consequence: `${bodyText}${settingsSummary}`,
      confirmLabel: this.store.t("confirm.apply_batch.confirm"),
      danger: false,
      blastRadiusCount: count,
      onConfirm: async () => { await this.applyBatchDraft(); },
    });
  }

  async applyBatchDraft(): Promise<void> {
    if (!this.hasBatchDraft || this.batchBusy) return;
    const matchedDevices = this.matchingBatchDevices();
    if (!matchedDevices.length) {
      this.store.showToast(this.store.t("batch.no_targets"), true);
      return;
    }

    const beforeGroups = new Map<string, { title: string; group: string }>();
    const subentryBySlug = new Map<string, string>();
    for (const d of matchedDevices) {
      subentryBySlug.set(d.device_slug, d.subentry_id);
      if (d.device_group && d.device_group !== "custom") beforeGroups.set(d.subentry_id, { title: d.title, group: d.device_group });
    }

    const uniformPatch: Record<string, unknown> = Object.fromEntries(this.store.batchDraft.entries());
    const perDevicePatches = new Map<string, Record<string, unknown>>();
    const controls = this.getBatchControls();

    for (const [prefKey, deltas] of this.batchPillDrafts.entries()) {
      if (!Object.keys(deltas).length) continue;
      const ctrl = controls.find((c) => c.pref_key === prefKey);
      const order = ctrl?.options || [];
      const targets = ctrl ? this.filteredControlTargets(ctrl) : [];
      const resolvedPerTarget: Array<{ subentryId: string; csv: string }> = [];
      for (const t of targets) {
        const subId = (t.device_slug ? subentryBySlug.get(t.device_slug) : "") || "";
        if (subId) resolvedPerTarget.push({ subentryId: subId, csv: this.applyTokenDeltasToCsv(t.state, deltas, order) });
      }
      const firstResolved = resolvedPerTarget[0];
      if (!firstResolved) continue;
      if (new Set(resolvedPerTarget.map((r) => r.csv)).size === 1) {
        uniformPatch[prefKey] = firstResolved.csv;
      } else {
        for (const item of resolvedPerTarget) {
          const cur = perDevicePatches.get(item.subentryId) || {};
          cur[prefKey] = item.csv;
          perDevicePatches.set(item.subentryId, cur);
        }
      }
    }

    this.batchBusy = true;
    this.store.host.requestUpdate();

    try {
      await this.store.entity.flushAllPendingSettings();
      let lastRes = null;
      if (Object.keys(uniformPatch).length > 0 || perDevicePatches.size > 0) {
        const expectedSysRev = this.store.state?.system_config_rev ?? 0;
        lastRes = await this.store.ws.runSystemCommand(
          "apply_batch_device_setting",
          {
            target: this.store.batchTargetFilter || "all",
            ...(Object.keys(uniformPatch).length > 0 ? { config: uniformPatch } : {}),
            ...(perDevicePatches.size > 0 ? { per_device_patches: Object.fromEntries(perDevicePatches.entries()) } : {}),
            ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
          },
          this.store.activeSubentryId || null,
        );
        for (const d of lastRes?.system_devices || []) {
          if (d.subentry_id && typeof d.device_config_rev === "number" && d.device_config_rev > 0) {
            this.store.recordKnownDeviceConfigRev(d.subentry_id, d.device_config_rev);
          }
        }
      }

      this.store.batchDraft.clear();
      this.batchPillDrafts.clear();
      if (lastRes) this.store.ingestPayload(lastRes, false);

      const afterDevs = this.store.state?.system_devices || [];
      const detachedTitles: string[] = [];
      for (const [subId, prev] of beforeGroups.entries()) {
        const cur = afterDevs.find((d) => d.subentry_id === subId);
        if (cur && cur.device_group === "custom" && prev.group !== "custom") detachedTitles.push(prev.title);
      }
      const singleDetached = detachedTitles[0];
      if (detachedTitles.length === 1 && singleDetached !== undefined) {
        this.store.showToast(this.store.t("groups.detached_toast", { title: singleDetached }));
      } else if (detachedTitles.length > 1) {
        this.store.showToast(this.store.t("groups.detached_many_toast", { count: detachedTitles.length }));
      } else {
        const count = matchedDevices.length;
        this.store.showToast(count === 1 ? this.store.t("batch.applied_to_one") : this.store.t("batch.applied_to_n", { count }));
      }
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
      if (isConflictError(err)) {
        await this.store.refreshState();
        this.store.showToast(this.store.t("sync.conflict_reloaded"), true);
      } else {
        this.store.showToast(formatWsError(err, this.store.t("batch.apply_failed")), true);
      }
    } finally {
      this.batchBusy = false;
      this.store.host.requestUpdate();
    }
  }

  async applyBatchCopyFromDevice(sourceSubentryId: string, copyKeys: string[]): Promise<void> {
    if (!sourceSubentryId || !copyKeys.length) {
      this.store.showToast(this.store.t("batch.choose_template_first"), true);
      return;
    }
    try {
      await this.store.entity.flushAllPendingSettings();
      const expectedSysRev = this.store.state?.system_config_rev ?? 0;
      const res = await this.store.ws.runSystemCommand(
        "apply_batch_device_setting",
        {
          target: this.store.batchTargetFilter || "all",
          source_subentry_id: sourceSubentryId,
          copy_keys: copyKeys,
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("batch.copy_pushed"));
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
      if (isConflictError(err)) {
        await this.store.refreshState();
        this.store.showToast(this.store.t("sync.conflict_reloaded"), true);
        return;
      }
      this.store.showToast(formatWsError(err, this.store.t("batch.copy_failed")), true);
    }
  }
}
