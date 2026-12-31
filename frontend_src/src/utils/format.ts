/**
 * Locale-aware formatters (`hass.locale` number/time/date/weekday), cached `Intl` instances,
 * entity label humanizer, color helpers, and shadow-safe clipboard / download helpers.
 * Note: Avoid literal `#RRGGBB` color constants here so `[STUDIO TOKENS]` stays 100% pure.
 */

import {
  LABEL_ACRONYMS,
  WAKE_WORD_BY_SENS_KEY,
  WAKE_WORD_CUTOFF_MAX,
  WAKE_WORD_CUTOFF_MIN,
} from "../constants.js";
import { localizeRepairIssue } from "../i18n/index.js";
import type { HomeAssistant, IssueItem } from "../types.js";

export interface HassLocaleInfo {
  language?: string;
  number_format?: "language" | "system" | "comma_decimal" | "decimal_comma" | "space_comma" | "none" | string;
  time_format?: "language" | "system" | "am_pm" | "24" | string;
  date_format?: "language" | "system" | "DMY" | "MDY" | "YMD" | string;
  time_zone?: "local" | "server" | string;
  first_weekday?:
    | "language"
    | "monday"
    | "tuesday"
    | "wednesday"
    | "thursday"
    | "friday"
    | "saturday"
    | "sunday"
    | string;
}

type HassWithLocale = HomeAssistant & { locale?: HassLocaleInfo };

const MAX_FORMATTER_CACHE = 64;
const NUMBER_FMT_CACHE = new Map<string, Intl.NumberFormat>();
const REL_TIME_FMT_CACHE = new Map<string, Intl.RelativeTimeFormat>();
const DATE_TIME_FMT_CACHE = new Map<string, Intl.DateTimeFormat>();
const CLOCK_FMT_CACHE = new Map<string, Intl.DateTimeFormat>();
const COLLATOR_CACHE = new Map<string, Intl.Collator>();
const DEFAULT_TIME_FMT_CACHE = new Map<string, "24-Hour" | "12-Hour (AM/PM)">();
const FIRST_WEEKDAY_CACHE = new Map<string, "Sunday" | "Monday">();
const UTF8_ENCODER = typeof TextEncoder !== "undefined" ? new TextEncoder() : null;
const NUMERIC_PART_TYPES = new Set([
  "minusSign",
  "plusSign",
  "integer",
  "group",
  "decimal",
  "fraction",
]);

function setBoundedCache<V>(cache: Map<string, V>, key: string, val: V): V {
  if (!cache.has(key) && cache.size >= MAX_FORMATTER_CACHE) {
    const oldest = cache.keys().next().value;
    if (oldest !== undefined) {
      cache.delete(oldest);
    }
  }
  cache.set(key, val);
  return val;
}

function getLocaleObj(hass: HomeAssistant | null | undefined): HassLocaleInfo | undefined {
  return (hass as HassWithLocale | null | undefined)?.locale;
}

export function hassLanguage(hass: HomeAssistant | null | undefined): string {
  const navLang = typeof navigator !== "undefined" ? navigator.language : "";
  return String(getLocaleObj(hass)?.language || hass?.language || navLang || "en");
}

export function compareLocaleText(
  a: string | null | undefined,
  b: string | null | undefined,
  hass?: HomeAssistant | null,
): number {
  const sa = String(a ?? "");
  const sb = String(b ?? "");
  const locale = hassLanguage(hass);
  let collator = COLLATOR_CACHE.get(locale);
  if (!collator) {
    try {
      collator = new Intl.Collator(locale, { numeric: true, sensitivity: "base" });
    } catch {
      collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
    }
    setBoundedCache(COLLATOR_CACHE, locale, collator);
  }
  return collator.compare(sa, sb);
}

function resolveNumberLocaleAndGrouping(
  hass: HomeAssistant | null | undefined,
): { locale: string | undefined; useGrouping: boolean | undefined } {
  const nf = getLocaleObj(hass)?.number_format;
  switch (nf) {
    case "comma_decimal":
      return { locale: "en-US", useGrouping: true };
    case "decimal_comma":
      return { locale: "de-DE", useGrouping: true };
    case "space_comma":
      return { locale: "fr-FR", useGrouping: true };
    case "none":
      return { locale: hassLanguage(hass), useGrouping: false };
    case "system":
      return { locale: undefined, useGrouping: undefined };
    default:
      return { locale: hassLanguage(hass), useGrouping: undefined };
  }
}

function getNumberFormatter(
  locale: string | undefined,
  opts: Intl.NumberFormatOptions,
): Intl.NumberFormat {
  const key = `${locale || "sys"}|${opts.style || "decimal"}|${opts.unit || ""}|${opts.minimumFractionDigits ?? ""}|${opts.maximumFractionDigits ?? ""}|${String(opts.useGrouping ?? "")}`;
  const cached = NUMBER_FMT_CACHE.get(key);
  if (cached) return cached;
  return setBoundedCache(NUMBER_FMT_CACHE, key, new Intl.NumberFormat(locale, opts));
}

function getRelativeTimeFormatter(locale: string): Intl.RelativeTimeFormat {
  const cached = REL_TIME_FMT_CACHE.get(locale);
  if (cached) return cached;
  return setBoundedCache(
    REL_TIME_FMT_CACHE,
    locale,
    new Intl.RelativeTimeFormat(locale, { numeric: "auto" }),
  );
}

function resolveDateTimeLocale(hass: HomeAssistant | null | undefined): string | undefined {
  const df = getLocaleObj(hass)?.date_format;
  switch (df) {
    case "DMY":
      return "en-GB";
    case "MDY":
      return "en-US";
    case "YMD":
      return "sv-SE";
    case "system":
      return undefined;
    default:
      return hassLanguage(hass);
  }
}

function resolveHour12(hass: HomeAssistant | null | undefined): boolean | undefined {
  const tf = getLocaleObj(hass)?.time_format;
  if (tf === "am_pm") return true;
  if (tf === "24") return false;
  return undefined;
}

export function defaultLocaleTimeFormat(
  hass: HomeAssistant | null | undefined,
): "24-Hour" | "12-Hour (AM/PM)" {
  const tf = getLocaleObj(hass)?.time_format;
  if (tf === "24") return "24-Hour";
  if (tf === "am_pm") return "12-Hour (AM/PM)";
  const lang = getLocaleObj(hass)?.language || hass?.language || "";
  const cacheKey = lang || "sys";
  const cached = DEFAULT_TIME_FMT_CACHE.get(cacheKey);
  if (cached) return cached;
  let result: "24-Hour" | "12-Hour (AM/PM)" = "12-Hour (AM/PM)";
  try {
    const hour12 = new Intl.DateTimeFormat(lang || undefined, { hour: "numeric" }).resolvedOptions().hour12;
    if (hour12 === false) {
      result = "24-Hour";
    }
  } catch {
    // Fall back to 12-hour wire token when Intl options are unavailable.
  }
  return setBoundedCache(DEFAULT_TIME_FMT_CACHE, cacheKey, result);
}

function formatLocalized12hTime(hh: number, mm: number, hass: HomeAssistant): string {
  const locale = hassLanguage(hass);
  let fmt = CLOCK_FMT_CACHE.get(locale);
  if (!fmt) {
    fmt = setBoundedCache(
      CLOCK_FMT_CACHE,
      locale,
      new Intl.DateTimeFormat(locale, {
        hour: "numeric",
        minute: "2-digit",
        hour12: true,
        timeZone: "UTC",
      }),
    );
  }
  return fmt.format(new Date(Date.UTC(2026, 0, 1, hh, mm, 0)));
}

export function formatClockHhMm(
  hhmm: string | null | undefined,
  is24h: boolean,
  hass?: HomeAssistant | null,
): string {
  const raw = String(hhmm ?? "").trim();
  const m = /^(\d{1,2}):(\d{2})$/.exec(raw);
  if (!m) return raw || "—";
  const hh = Number(m[1]);
  const mm = Number(m[2]);
  if (!Number.isFinite(hh) || !Number.isFinite(mm) || hh < 0 || hh > 23 || mm < 0 || mm > 59) {
    return raw;
  }
  const mmStr = String(mm).padStart(2, "0");
  if (is24h) {
    return `${String(hh).padStart(2, "0")}:${mmStr}`;
  }
  if (hass) {
    try {
      return formatLocalized12hTime(hh, mm, hass);
    } catch {
      // Fall back to ASCII 12-hour label below.
    }
  }
  const h12 = hh % 12 === 0 ? 12 : hh % 12;
  return `${h12}:${mmStr} ${hh >= 12 ? "PM" : "AM"}`;
}

export function formatHourSlot(
  hour: number | string | null | undefined,
  is24h: boolean,
  hass?: HomeAssistant | null,
): string {
  const n = Number(hour);
  if (!Number.isFinite(n)) return "—";
  const hh = ((Math.round(n) % 24) + 24) % 24;
  if (is24h) {
    return `${String(hh).padStart(2, "0")}:00`;
  }
  if (hass) {
    try {
      return formatLocalized12hTime(hh, 0, hass);
    } catch {
      // Fall back to ASCII 12-hour label below.
    }
  }
  const h12 = hh % 12 === 0 ? 12 : hh % 12;
  return `${h12}:00 ${hh >= 12 ? "PM" : "AM"}`;
}

function getDateTimeFormatter(
  locale: string | undefined,
  opts: Intl.DateTimeFormatOptions,
  kind = "dt",
): Intl.DateTimeFormat {
  const key = `${kind}|${locale || "sys"}|${opts.timeZone || "local"}|${String(opts.hour12 ?? "auto")}`;
  const cached = DATE_TIME_FMT_CACHE.get(key);
  if (cached) return cached;
  return setBoundedCache(DATE_TIME_FMT_CACHE, key, new Intl.DateTimeFormat(locale, opts));
}

export function hassFirstWeekday(hass?: HomeAssistant | null): "Sunday" | "Monday" {
  const fw = String(getLocaleObj(hass)?.first_weekday || "language").toLowerCase();
  if (fw === "monday") return "Monday";
  if (fw === "sunday") return "Sunday";
  const lang = hassLanguage(hass);
  const cached = FIRST_WEEKDAY_CACHE.get(lang);
  if (cached) return cached;
  let result: "Sunday" | "Monday" = "Sunday";
  try {
    const loc = new Intl.Locale(lang) as Intl.Locale & {
      getWeekInfo?: () => { firstDay?: number };
      weekInfo?: { firstDay?: number };
    };
    const firstDay = loc.getWeekInfo?.()?.firstDay ?? loc.weekInfo?.firstDay;
    if (firstDay === 1) {
      result = "Monday";
    }
  } catch {
    // Default to Sunday when Intl.Locale weekInfo is unavailable.
  }
  return setBoundedCache(FIRST_WEEKDAY_CACHE, lang, result);
}

export function fmtNumber(
  value: number | string | null | undefined,
  hass?: HomeAssistant | null,
  maximumFractionDigits = 1,
  minimumFractionDigits?: number,
): string {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return String(value);
  try {
    const { locale, useGrouping } = resolveNumberLocaleAndGrouping(hass);
    return getNumberFormatter(locale, {
      ...(minimumFractionDigits !== undefined ? { minimumFractionDigits } : {}),
      maximumFractionDigits,
      useGrouping,
    }).format(num);
  } catch {
    return String(num);
  }
}

export function fmtPercent(
  value: number | string | null | undefined,
  hass?: HomeAssistant | null,
): string {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return String(value);
  try {
    const { locale, useGrouping } = resolveNumberLocaleAndGrouping(hass);
    return getNumberFormatter(locale, {
      style: "percent",
      maximumFractionDigits: 0,
      useGrouping,
    }).format(num / 100);
  } catch {
    return `${Math.round(num)}%`;
  }
}

export function fmtDistance(
  meters: number | null | undefined,
  hass?: HomeAssistant | null,
): string {
  if (meters === null || meters === undefined || !Number.isFinite(Number(meters))) return "—";
  const unitLen = hass?.config?.unit_system?.length;
  const isImperial = unitLen === "mi" || unitLen === "ft";
  const value = isImperial ? Number(meters) * 3.28084 : Number(meters);
  const unit = isImperial ? "foot" : "meter";
  const fallbackUnit = isImperial ? "ft" : "m";
  const nf = getLocaleObj(hass)?.number_format;
  const { locale, useGrouping } = resolveNumberLocaleAndGrouping(hass);
  try {
    if (nf === "comma_decimal" || nf === "decimal_comma" || nf === "space_comma") {
      const numStr = getNumberFormatter(locale, {
        maximumFractionDigits: 1,
        useGrouping,
      }).format(value);
      const unitParts = getNumberFormatter(hassLanguage(hass), {
        style: "unit",
        unit,
        maximumFractionDigits: 1,
      }).formatToParts(value);
      let out = "";
      let emittedNum = false;
      for (const part of unitParts) {
        if (NUMERIC_PART_TYPES.has(part.type)) {
          if (!emittedNum) {
            out += numStr;
            emittedNum = true;
          }
        } else {
          out += part.value;
        }
      }
      return emittedNum ? out : `${numStr} ${fallbackUnit}`;
    }
    return getNumberFormatter(locale, {
      style: "unit",
      unit,
      maximumFractionDigits: 1,
      useGrouping,
    }).format(value);
  } catch {
    return `${value.toFixed(1)} ${fallbackUnit}`;
  }
}

export function fmtAgo(
  secondsAgo: number | null | undefined,
  hass?: HomeAssistant | null,
): string {
  if (secondsAgo === null || secondsAgo === undefined || !Number.isFinite(Number(secondsAgo))) {
    return "—";
  }
  const secs = Math.max(0, Math.round(Number(secondsAgo)));
  try {
    const rtf = getRelativeTimeFormatter(hassLanguage(hass));
    if (secs < 60) return rtf.format(-secs, "second");
    const mins = Math.round(secs / 60);
    if (mins < 60) return rtf.format(-mins, "minute");
    const hrs = Math.round(secs / 3600);
    if (hrs < 24) return rtf.format(-hrs, "hour");
    return rtf.format(-Math.round(secs / 86400), "day");
  } catch {
    return `${secs}s ago`;
  }
}

export function fmtDateTime(
  ts: number | string | null | undefined,
  hass?: HomeAssistant | null,
): string {
  if (ts === null || ts === undefined || ts === "") return "";
  const date = typeof ts === "number" ? new Date(ts < 1e12 ? ts * 1000 : ts) : new Date(ts);
  if (Number.isNaN(date.getTime())) return String(ts);
  const localeObj = getLocaleObj(hass);
  const useServerTz = localeObj?.time_zone === "server" && Boolean(hass?.config?.time_zone);
  const timeZone = useServerTz && hass?.config?.time_zone ? hass.config.time_zone : undefined;
  const hour12 = resolveHour12(hass);

  if (localeObj?.date_format === "YMD") {
    try {
      const dateOpts: Intl.DateTimeFormatOptions = {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        ...(timeZone ? { timeZone } : {}),
      };
      const parts = getDateTimeFormatter("sv-SE", dateOpts, "ymd").formatToParts(date);
      let y = "";
      let m = "";
      let d = "";
      for (const p of parts) {
        if (p.type === "year") y = p.value;
        else if (p.type === "month") m = p.value;
        else if (p.type === "day") d = p.value;
      }
      const timeOpts: Intl.DateTimeFormatOptions = {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        ...(hour12 !== undefined ? { hour12 } : {}),
        ...(timeZone ? { timeZone } : {}),
      };
      const timeStr = getDateTimeFormatter(hassLanguage(hass), timeOpts, "time").format(date);
      return `${y}-${m}-${d} ${timeStr}`;
    } catch {
      return date.toISOString();
    }
  }

  const opts: Intl.DateTimeFormatOptions = {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  };
  if (hour12 !== undefined) {
    opts.hour12 = hour12;
  }
  if (timeZone) {
    opts.timeZone = timeZone;
  }
  try {
    return getDateTimeFormatter(resolveDateTimeLocale(hass), opts, "dt").format(date);
  } catch {
    return date.toISOString();
  }
}

const EXTRA_PRESERVED_WORDS: Readonly<Record<string, string>> = {
  av: "AV",
  nvs: "NVS",
  tv: "TV",
  utc: "UTC",
  system: "System",
  site: "Site",
  sites: "Sites",
  area: "Area",
  areas: "Areas",
  device: "Device",
  devices: "Devices",
  role: "Role",
  roles: "Roles",
  policy: "Policy",
  policies: "Policies",
  bridge: "Bridge",
  bridges: "Bridges",
  latter: "Latter",
  repairs: "Repairs",
  bluetooth: "Bluetooth",
};

const PRESERVED_MULTI_WORD_PHRASES: ReadonlyArray<readonly [RegExp, string]> = [
  [/\bhome assistant\b/gi, "Home Assistant"],
  [/\bmusic assistant\b/gi, "Music Assistant"],
  [/\bapp dock\b/gi, "App Dock"],
  [/\bvoice follows me\b/gi, "Voice Follows Me"],
  [/\bwi-fi\b/gi, "Wi-Fi"],
];

function formatSentenceSegment(seg: string, isFirstWord: boolean): string {
  if (!seg) return seg;
  const low = seg.toLowerCase();
  const acronym = LABEL_ACRONYMS[low] ?? EXTRA_PRESERVED_WORDS[low];
  if (acronym) return acronym;
  if (/^[a-z]+[A-Z]/.test(seg) || /^[A-Z0-9]{2,}$/.test(seg)) return seg;
  if (isFirstWord) {
    return seg.charAt(0).toUpperCase() + seg.slice(1).toLowerCase();
  }
  if (/^[A-Z][a-z]+$/.test(seg)) {
    return seg.toLowerCase();
  }
  return seg;
}

/**
 * Formats an entity or setting label in Home Assistant Sentence case (`D-061`),
 * capitalizing the leading word while lowercasing subsequent Title Case words
 * and preserving acronyms (`BLE`, `Wi-Fi`, `ESPHome`, `PIN`, `UTC`, `IMU`, `NVS`,
 * `TV`, `AV`, `LED`, `HA`), canonical HA nouns (`System`, `Areas`, `Devices`,
 * `Music Assistant`), and parenthesized units (`(ms)`, `(dBm)`, `(%)`).
 */
export function entityLabel(rawName: string | null | undefined): string {
  const cleaned = String(rawName || "").trim();
  if (!cleaned) return "—";
  const words = cleaned.split(/\s+/).filter(Boolean);
  let out = words
    .map((word, idx) => {
      const m = /^([([{"']*)(.*?)([)\]}"':,.?]*)$/.exec(word);
      const lead = m?.[1] ?? "";
      const core = m?.[2] ?? word;
      const trail = m?.[3] ?? "";
      if (!core) return word;
      if (
        lead === "(" &&
        trail === ")" &&
        /^(ms|s|m|h|d|dB|dBm|Hz|kHz|MHz|V|mV|A|mA|W|%|°C|°F)$/.test(core)
      ) {
        return word;
      }
      const low = core.toLowerCase();
      const acronym = LABEL_ACRONYMS[low] ?? EXTRA_PRESERVED_WORDS[low];
      if (acronym) {
        return `${lead}${acronym}${trail}`;
      }
      const hyph = core
        .split("-")
        .map((seg, segIdx) => formatSentenceSegment(seg, idx === 0 && segIdx === 0))
        .join("-");
      return `${lead}${hyph}${trail}`;
    })
    .join(" ");
  for (const [pattern, replacement] of PRESERVED_MULTI_WORD_PHRASES) {
    out = out.replace(pattern, replacement);
  }
  return out;
}

/**
 * Extracts the Home Assistant friendly name from a backend catalog label
 * (`"Friendly Name (domain.entity_id)"` or `"Friendly Name (domain.entity_id) (unavailable)"`),
 * preserving legitimate parenthesized text inside the friendly name (e.g. `"Porch (East)"`).
 */
export function catalogFriendlyName(
  rawName: string | null | undefined,
  entityId?: string | null,
): string {
  const cleanId = String(entityId || "").trim();
  const cleaned = String(rawName || "").trim();
  if (!cleaned) return cleanId;
  let stripped = cleaned.replace(/\s*\(unavailable\)\s*$/i, "").trim();
  if (cleanId && stripped.toLowerCase().endsWith(`(${cleanId.toLowerCase()})`)) {
    stripped = stripped.slice(0, stripped.length - (cleanId.length + 2)).trim();
  } else {
    stripped = stripped.replace(/\s*\([a-z0-9_]+\.[a-z0-9_]+\)\s*$/i, "").trim();
  }
  return stripped || cleanId || cleaned;
}

/**
 * Formats a backend catalog item's friendly name cleanly without repeating `(entity_id)`,
 * returning `entityId` verbatim when no friendly name is set.
 */
export function formatCatalogEntityLabel(
  rawName: string | null | undefined,
  entityId: string,
): string {
  const cleanId = String(entityId || "").trim();
  const friendly = catalogFriendlyName(rawName, cleanId);
  if (!friendly) return cleanId;
  return friendly.toLowerCase() === cleanId.toLowerCase() ? cleanId : friendly;
}

export function issueMessage(issue: IssueItem, hass?: HomeAssistant | null): string {
  const kind = String(issue.kind || "");
  return localizeRepairIssue(
    hass,
    kind,
    issue.detail ? { detail: issue.detail } : undefined,
  );
}

export function rssiToPercent(rssi: number | null | undefined): number {
  if (rssi === null || rssi === undefined || !Number.isFinite(Number(rssi))) return 0;
  const clamped = Math.max(-95, Math.min(-35, Number(rssi)));
  return Math.round(((clamped + 95) / 60) * 100);
}

export function isValidHexColor(val: string | null | undefined): boolean {
  const s = String(val || "").trim();
  if (s.length !== 7 || s.charCodeAt(0) !== 35) return false;
  for (let i = 1; i < 7; i += 1) {
    const code = s.charCodeAt(i);
    const isDigit = code >= 48 && code <= 57;
    const isUpper = code >= 65 && code <= 70;
    const isLower = code >= 97 && code <= 102;
    if (!isDigit && !isUpper && !isLower) return false;
  }
  return true;
}

function byteToHex(b: number): string {
  const clamped = Math.max(0, Math.min(255, Math.round(b)));
  return clamped.toString(16).padStart(2, "0").toUpperCase();
}

function packRgbHex(r: number, g: number, b: number): string {
  return String.fromCharCode(35) + byteToHex(r) + byteToHex(g) + byteToHex(b);
}

export function hsvToRgbJS(h: number, s: number, v: number): [number, number, number] {
  const c = v * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = v - c;
  let r1 = 0;
  let g1 = 0;
  let b1 = 0;
  if (h < 60) [r1, g1, b1] = [c, x, 0];
  else if (h < 120) [r1, g1, b1] = [x, c, 0];
  else if (h < 180) [r1, g1, b1] = [0, c, x];
  else if (h < 240) [r1, g1, b1] = [0, x, c];
  else if (h < 300) [r1, g1, b1] = [x, 0, c];
  else [r1, g1, b1] = [c, 0, x];
  return [
    Math.round((r1 + m) * 255),
    Math.round((g1 + m) * 255),
    Math.round((b1 + m) * 255),
  ];
}

export function hsvToHex(h: number, s: number, v: number): string {
  const [r, g, b] = hsvToRgbJS(h, s, v);
  return packRgbHex(r, g, b);
}

export function defaultThemeHex(hostEl?: Element | null): string {
  if (hostEl && typeof getComputedStyle === "function") {
    const raw = getComputedStyle(hostEl).getPropertyValue("--primary-color").trim();
    if (isValidHexColor(raw)) return raw.toUpperCase();
  }
  return packRgbHex(0, 154, 199);
}

export function prefersReducedMotion(): boolean {
  return Boolean(
    typeof globalThis.matchMedia === "function" &&
      globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
}

export async function copyTextToClipboard(
  text: string,
  root?: ParentNode | null,
): Promise<boolean> {
  if (!text) return false;
  try {
    if (typeof navigator !== "undefined" && typeof navigator.clipboard?.writeText === "function") {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall back to offscreen textarea selection below.
  }
  if (typeof document === "undefined") return false;
  try {
    const shadow =
      (root && "querySelector" in root ? root : null) ??
      document.activeElement?.shadowRoot ??
      document.querySelector("latter-studio")?.shadowRoot ??
      null;
    const prevActive =
      (shadow && "activeElement" in shadow
        ? (shadow as ShadowRoot).activeElement
        : document.activeElement) as HTMLElement | null;
    const openDialog = shadow?.querySelector("dialog[open]") ?? null;
    const mountTarget: Node = openDialog ?? document.body;

    const ta = document.createElement("textarea");
    ta.className = "offscreen";
    ta.setAttribute("aria-hidden", "true");
    ta.tabIndex = -1;
    ta.readOnly = true;
    ta.value = text;
    mountTarget.appendChild(ta);
    ta.focus({ preventScroll: true });
    ta.select();
    ta.setSelectionRange?.(0, text.length);
    // Non-TLS LAN `http://<ha-host>:8123` origins disable `navigator.clipboard`
    // (Secure Context only); retain offscreen textarea + `execCommand("copy")` fallback.
    const ok = typeof document.execCommand === "function" && document.execCommand("copy");
    mountTarget.removeChild(ta);
    prevActive?.focus?.({ preventScroll: true });
    return Boolean(ok);
  } catch {
    return false;
  }
}

export function triggerJsonDownload(filename: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function navigateHaPath(path: string, replace = false): void {
  if (!path || typeof globalThis.history === "undefined") return;
  if (replace) {
    globalThis.history.replaceState(null, "", path);
  } else {
    globalThis.history.pushState(null, "", path);
  }
  if (typeof globalThis.dispatchEvent === "function" && typeof CustomEvent === "function") {
    globalThis.dispatchEvent(
      new CustomEvent("location-changed", {
        bubbles: true,
        composed: true,
        detail: { replace },
      }),
    );
  }
}

export function truncateUtf8Bytes(raw: string, maxBytes: number): string {
  const str = String(raw ?? "");
  if (maxBytes <= 0 || !str) return "";
  if (!UTF8_ENCODER) {
    return str.slice(0, maxBytes);
  }
  if (UTF8_ENCODER.encode(str).length <= maxBytes) {
    return str;
  }
  let out = "";
  for (const cp of str) {
    if (UTF8_ENCODER.encode(out + cp).length > maxBytes) break;
    out += cp;
  }
  return out;
}

/**
 * Formats a quantized uint8 micro_wake_word cutoff (`77..254`) with its normalized probability
 * (e.g. `252 (0.988)`).
 */
export function formatWakeWordCutoff(cutoff: number): string {
  const n = Number.isFinite(cutoff)
    ? Math.max(WAKE_WORD_CUTOFF_MIN, Math.min(WAKE_WORD_CUTOFF_MAX, Math.round(cutoff)))
    : WAKE_WORD_CUTOFF_MIN;
  return `${n} (${(n / 255).toFixed(3)})`;
}

/**
 * Appends the model-specific probability & quantized cutoff weight to canonical wake-word
 * sensitivity preset labels (e.g. `Slightly sensitive (0.851 · 217)`), leaving `Custom` bare.
 */
export function formatWakeWordPresetOption(
  prefKey: string,
  rawOption: string,
  baseLabel: string,
): string {
  const meta = WAKE_WORD_BY_SENS_KEY[prefKey];
  if (!meta) return baseLabel;
  const presets = meta.presets as Readonly<Record<string, number | undefined>>;
  const cutoff = presets[rawOption];
  if (cutoff === undefined) return baseLabel;
  return `${baseLabel} (${(cutoff / 255).toFixed(3)} · ${cutoff})`;
}

export interface SanitizeWireLabelOptions {
  maxLength: number;
  byteLimit?: boolean;
  trimEdges?: boolean;
  disallowSemicolon?: boolean;
}

export function sanitizeWireLabel(raw: unknown, opts: SanitizeWireLabelOptions): string {
  const trimEdges = opts.trimEdges ?? true;
  const disallowSemicolon = opts.disallowSemicolon ?? false;
  const str = String(raw ?? "");
  let collapsed = "";
  let prevSpace = trimEdges;
  for (const ch of str) {
    const code = ch.charCodeAt(0);
    if (
      code < 0x20 ||
      code === 0x7f ||
      ch === "|" ||
      (disallowSemicolon && ch === ";") ||
      ch === "\x1e" ||
      ch === "\x1f" ||
      ch === " " ||
      ch === "\t" ||
      ch === "\r" ||
      ch === "\n"
    ) {
      if (!prevSpace) {
        collapsed += " ";
        prevSpace = true;
      }
      continue;
    }
    collapsed += ch;
    prevSpace = false;
  }
  const normalized = trimEdges ? collapsed.trim() : collapsed;
  const capped = opts.byteLimit
    ? truncateUtf8Bytes(normalized, opts.maxLength)
    : normalized.length > opts.maxLength
      ? normalized.slice(0, opts.maxLength)
      : normalized;
  return trimEdges ? capped.trimEnd() : capped;
}

export function parseBoolPref(raw: unknown, fallback: boolean): boolean {
  if (raw === undefined || raw === null) return fallback;
  if (typeof raw === "string") {
    return !["", "0", "false", "off", "disabled"].includes(raw.trim().toLowerCase());
  }
  return Boolean(raw);
}

export function snapCalendarLookaheadDays(raw: unknown): number {
  const n = Number(raw);
  if (!Number.isFinite(n)) return 30;
  return n <= 10 ? 7 : n <= 21 ? 14 : n <= 45 ? 30 : 60;
}

/**
 * Returns the lux reading that maps to 50% on Latter's logarithmic `normalize_ambient_lux` curve.
 */
export function computeAmbientMidpointLux(darkLux: number, brightLux: number): number {
  const lo = Number.isFinite(darkLux) ? Math.max(0, darkLux) : 0.5;
  const hi = Number.isFinite(brightLux) ? Math.max(lo + 1, brightLux) : Math.max(lo + 1, 40);
  const span = Math.max(1, hi - lo);
  return lo + Math.sqrt(1 + span) - 1;
}

/**
 * Formats an ambient illuminance value with locale-aware grouping (`< 10` up to 1 decimal, `>= 10` rounded integer).
 */
export function formatAmbientLuxValue(lux: number, hass?: HomeAssistant | null): string {
  if (!Number.isFinite(lux) || lux < 0.05) return fmtNumber(0, hass, 0);
  const clamped = Math.min(100000, lux);
  if (clamped < 10) {
    return fmtNumber(clamped, hass, 1);
  }
  return fmtNumber(Math.round(clamped), hass, 0);
}

/**
 * Computes the on-device target screen brightness (%) for `Ambient Light` mode, mirroring firmware `resolve_active_brightness_target`.
 */
export function computeAmbientScreenBrightnessPct(
  ambientPct: number,
  darkBrightnessPct: number,
  brightBrightnessPct: number,
): number {
  const dark = Number.isFinite(darkBrightnessPct) ? darkBrightnessPct : 20;
  const bright = Number.isFinite(brightBrightnessPct) ? brightBrightnessPct : 80;
  const lo = Math.max(1, Math.min(100, Math.round(Math.min(dark, bright))));
  const hi = Math.max(1, Math.min(100, Math.round(Math.max(dark, bright))));
  const pct = Number.isFinite(ambientPct) ? Math.max(0, Math.min(100, Math.round(ambientPct))) : 0;
  return Math.max(1, Math.min(100, lo + Math.floor((pct * (hi - lo) + 50) / 100)));
}

const MDI_SLUG_PATTERN = /^mdi:[a-z0-9]+(?:-[a-z0-9]+)*$/;
const BARE_MDI_SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function normalizeMdiIconSlug(raw: unknown): string {
  let clean = String(raw ?? "").trim().toLowerCase().replace(/_/g, "-");
  if (!clean) return "";
  if (clean.startsWith("mdi-")) {
    clean = `mdi:${clean.slice(4)}`;
  } else if (!clean.startsWith("mdi:") && BARE_MDI_SLUG_PATTERN.test(clean)) {
    clean = `mdi:${clean}`;
  }
  return MDI_SLUG_PATTERN.test(clean) ? clean : "";
}
