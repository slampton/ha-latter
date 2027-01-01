/**
 * Hybrid typed Studio i18n runtime (`D-061`):
 * - Compile-time typed `t()` lookup against `StudioTranslationKey` with eager `EN_SHELL_STRINGS`
 *   and lazy full catalog hydration (`registerStudioEnCatalog`) + runtime `<lang>.json` overlay
 * - Preference label & canonical wire option localization (`tPrefLabel`, `tPrefOption`)
 * - Home Assistant Repairs `hass.localize` bridge (`localizeRepairIssue`)
 * - Home Assistant entity state formatter bridge (`formatHaEntityState`)
 */

import type { HassEntityState, HomeAssistant, SecurityPinPolicy, StudioViewId } from "../types.js";
import type { StudioTranslationKey } from "./en.js";
import { EN_SHELL_STRINGS } from "./en-shell.js";

export type { StudioTranslationKey };

let activeStrings: Readonly<Record<string, string>> = EN_SHELL_STRINGS;
let activeNonPrefLabels: Readonly<Record<string, string>> = {};
let activePrefSpecMap: Readonly<Record<string, { readonly label?: string }>> = {};
let activePrefOptionLabels: Readonly<Record<string, string>> = {};

export function registerStudioEnCatalog(catalog: {
  strings: Readonly<Record<string, string>>;
  nonPrefLabels: Readonly<Record<string, string>>;
  prefSpecMap: Readonly<Record<string, { readonly label?: string }>>;
  prefOptionLabels: Readonly<Record<string, string>>;
}): void {
  activeStrings = catalog.strings;
  activeNonPrefLabels = catalog.nonPrefLabels;
  activePrefSpecMap = catalog.prefSpecMap;
  activePrefOptionLabels = catalog.prefOptionLabels;
}

export const VIEW_TITLE_KEYS: Readonly<Record<StudioViewId, StudioTranslationKey>> = {
  sites_overview: "view.sites_overview",
  system_overview: "view.system_overview",
  shared_entities: "view.shared_entities",
  photos: "view.photos",
  remotes: "view.remotes",
  system_sync: "view.system_sync",
  area_tracking: "view.area_tracking",
  system_tools: "view.system_tools",
  select_device_prompt: "view.select_device_prompt",
  discovered_devices: "view.discovered_devices",
  dashboard: "view.dashboard",
  display: "view.display",
  interface: "view.interface",
  audio_voice: "view.audio_voice",
  power: "view.power",
  presence: "view.presence",
  system: "view.device_system",
};

export type CalendarLookaheadOption = "7" | "14" | "30" | "60";
export const CALENDAR_LOOKAHEAD_VALUES: ReadonlyArray<CalendarLookaheadOption> = ["7", "14", "30", "60"];
export const SECURITY_PIN_POLICY_VALUES: ReadonlyArray<SecurityPinPolicy> = ["auto", "allow", "require_pin", "block"];
export const WALLPAPER_ROTATION_VALUES: ReadonlyArray<number> = [0, 5, 15, 30, 60, 360, 1440];
export const SCREENSAVER_ROTATION_VALUES: ReadonlyArray<number> = [0, 1, 5, 15, 30, 60, 360, 1440];

export function localizedRotationLabel(
  translate: (key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>) => string,
  minutes: number,
  fallback?: string,
): string {
  const key = `dev_display.rot_${minutes}` as StudioTranslationKey;
  return key in activeStrings ? translate(key) : (fallback ?? translate("dev_display.rot_custom_minutes", { minutes }));
}

export function localizedCalendarLookaheadOptions(
  translate: (key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>) => string,
): ReadonlyArray<{ value: CalendarLookaheadOption; label: string }> {
  return CALENDAR_LOOKAHEAD_VALUES.map((days) => ({ value: days, label: translate("dev_display.cal_days", { days }) }));
}

export function localizedSecurityPinPolicyOptions(
  translate: (key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>) => string,
): ReadonlyArray<{ value: SecurityPinPolicy; label: string }> {
  return [
    { value: "auto", label: translate("security.pin_policy_auto") },
    { value: "allow", label: translate("security.pin_policy_allow") },
    { value: "require_pin", label: translate("security.pin_policy_require_pin") },
    { value: "block", label: translate("security.pin_policy_block") },
  ];
}

export function localizedRotationOptions(
  translate: (key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>) => string,
  values: ReadonlyArray<number>,
): ReadonlyArray<{ value: number; label: string }> {
  return values.map((minutes) => ({ value: minutes, label: localizedRotationLabel(translate, minutes) }));
}

type HassI18nCapable = HomeAssistant & {
  localize?: (key: string, placeholders?: Record<string, string | number>) => string;
  formatEntityState?: (stateObj: HassEntityState, state?: string) => string;
};

const PLACEHOLDER_RE = /\{([A-Za-z0-9_]+)\}/g;

function interpolate(template: string, vars?: Readonly<Record<string, string | number>>): string {
  if (!vars) return template;
  return template.replace(PLACEHOLDER_RE, (match, name: string) => {
    const val = vars[name];
    return val === undefined || val === null ? match : String(val);
  });
}

export function t(
  key: StudioTranslationKey,
  vars?: Readonly<Record<string, string | number>>,
  overlay?: Readonly<Record<string, string>> | null,
): string {
  return interpolate((overlay && overlay[key]) || activeStrings[key] || key, vars);
}

export function tPrefLabel(
  key: string,
  fallback?: string,
  overlay?: Readonly<Record<string, string>> | null,
): string {
  const cleanKey = String(key || "").trim();
  if (!cleanKey) return fallback || "—";
  const overlayVal = overlay?.[`pref.${cleanKey}`];
  if (overlayVal) return overlayVal;
  const known = activeNonPrefLabels[cleanKey] ?? activePrefSpecMap[cleanKey]?.label;
  if (known) return known;
  if (fallback?.trim()) return fallback.trim();
  const humanized = cleanKey.replace(/_/g, " ").trim();
  return humanized ? humanized.charAt(0).toUpperCase() + humanized.slice(1) : "—";
}

export function tPrefOption(
  prefKey: string,
  rawOption: string,
  overlay?: Readonly<Record<string, string>> | null,
): string {
  const opt = String(rawOption ?? "");
  if (!opt) return "";
  if (overlay) {
    const scoped = prefKey ? overlay[`pref_option.${prefKey}.${opt}`] : undefined;
    if (scoped) return scoped;
    const generic = overlay[`pref_option.${opt}`];
    if (generic) return generic;
  }
  if (prefKey === "security_pin_policy" && opt === "auto") {
    return activeStrings["security.pin_policy_auto"] ?? "Auto (require PIN on roaming Devices)";
  }
  return activePrefOptionLabels[opt] ?? opt;
}

export function localizeRepairIssue(
  hass: HomeAssistant | null | undefined,
  issueKey: string,
  placeholders?: Readonly<Record<string, string | number>>,
  fallback?: string,
): string {
  const cleanKey = String(issueKey || "").trim();
  const h = hass as HassI18nCapable | null | undefined;
  if (cleanKey && typeof h?.localize === "function") {
    const params = placeholders ? { ...placeholders } : undefined;
    for (const suffix of [".description", ".title", ""]) {
      const haKey = `component.latter.issues.${cleanKey}${suffix}`;
      try {
        const localized = h.localize(haKey, params);
        if (localized && localized !== haKey && !localized.startsWith("component.latter.")) return localized;
      } catch {
        // Fall through to Studio catalog / fallback string.
      }
    }
  }
  if (fallback) return fallback;
  if (!cleanKey) return t("issue.generic", { label: t("common.noun_issue") });
  const detail = placeholders?.detail !== undefined ? String(placeholders.detail) : "";
  if (cleanKey === "missing_mapped_entity") {
    return detail ? t("issue.missing_mapped_entity_detail", { detail }) : t("issue.missing_mapped_entity");
  }
  if (cleanKey === "device_crashed") {
    if (detail === "stall") return t("issue.device_crashed_stall");
    return detail ? t("issue.device_crashed_detail", { detail }) : t("issue.device_crashed");
  }
  if (cleanKey === "outdated_firmware") {
    return detail ? t("issue.outdated_firmware_detail", { detail }) : t("issue.outdated_firmware");
  }
  if (cleanKey === "integration_update_recommended") {
    return detail ? t("issue.integration_update_recommended_detail", { detail }) : t("issue.integration_update_recommended");
  }
  const catalogKey = `issue.${cleanKey}` as StudioTranslationKey;
  return catalogKey in activeStrings ? t(catalogKey, placeholders) : t("issue.generic", { label: cleanKey.replace(/_/g, " ") });
}

export function formatHaEntityState(
  hass: HomeAssistant | null | undefined,
  entityId: string,
  option?: string,
): string {
  const cleanId = String(entityId || "").trim();
  const stateObj = cleanId ? hass?.states?.[cleanId] : undefined;
  const h = hass as HassI18nCapable | null | undefined;
  if (stateObj && typeof h?.formatEntityState === "function") {
    try {
      const formatted = h.formatEntityState(stateObj, option);
      if (formatted) return formatted;
    } catch {
      // Fall back to raw state string below.
    }
  }
  return (option ?? stateObj?.state ?? "") || "—";
}
