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
  first_weekday?: "language" | "monday" | "tuesday" | "wednesday" | "thursday" | "friday" | "saturday" | "sunday" | string;
}

type HassWithLocale = HomeAssistant & { locale?: HassLocaleInfo };

const MAX_FORMATTER_CACHE = 64;
const NUMBER_FMT_CACHE = new Map<string, Intl.NumberFormat>();
const REL_TIME_FMT_CACHE = new Map<string, Intl.RelativeTimeFormat>();
const DATE_TIME_FMT_CACHE = new Map<string, Intl.DateTimeFormat>();
const CLOCK_FMT_CACHE = new Map<string, Intl.DateTimeFormat>();
const COLLATOR_CACHE = new Map<string, Intl.Collator>();
const DEFAULT_TIME_FMT_CACHE = new Map<string, "24h" | "12h">();
const FIRST_WEEKDAY_CACHE = new Map<string, "sunday" | "monday">();
const UTF8_ENCODER = typeof TextEncoder !== "undefined" ? new TextEncoder() : null;
const NUMERIC_PART_TYPES = new Set(["minusSign", "plusSign", "integer", "group", "decimal", "fraction"]);

function setBoundedCache<V>(cache: Map<string, V>, key: string, val: V): V {
  if (!cache.has(key) && cache.size >= MAX_FORMATTER_CACHE) {
    const oldest = cache.keys().next().value;
    if (oldest !== undefined) cache.delete(oldest);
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
  return collator.compare(String(a ?? ""), String(b ?? ""));
}

function resolveNumberLocaleAndGrouping(
  hass: HomeAssistant | null | undefined,
): { locale: string | undefined; useGrouping: boolean | undefined } {
  switch (getLocaleObj(hass)?.number_format) {
    case "comma_decimal": return { locale: "en-US", useGrouping: true };
    case "decimal_comma": return { locale: "de-DE", useGrouping: true };
    case "space_comma": return { locale: "fr-FR", useGrouping: true };
    case "none": return { locale: hassLanguage(hass), useGrouping: false };
    case "system": return { locale: undefined, useGrouping: undefined };
    default: return { locale: hassLanguage(hass), useGrouping: undefined };
  }
}

function getNumberFormatter(locale: string | undefined, opts: Intl.NumberFormatOptions): Intl.NumberFormat {
  const key = `${locale || "sys"}|${opts.style || "decimal"}|${opts.unit || ""}|${opts.minimumFractionDigits ?? ""}|${opts.maximumFractionDigits ?? ""}|${String(opts.useGrouping ?? "")}`;
  return NUMBER_FMT_CACHE.get(key) ?? setBoundedCache(NUMBER_FMT_CACHE, key, new Intl.NumberFormat(locale, opts));
}

function getRelativeTimeFormatter(locale: string): Intl.RelativeTimeFormat {
  return REL_TIME_FMT_CACHE.get(locale) ?? setBoundedCache(REL_TIME_FMT_CACHE, locale, new Intl.RelativeTimeFormat(locale, { numeric: "auto" }));
}

function resolveDateTimeLocale(hass: HomeAssistant | null | undefined): string | undefined {
  switch (getLocaleObj(hass)?.date_format) {
    case "DMY": return "en-GB";
    case "MDY": return "en-US";
    case "YMD": return "sv-SE";
    case "system": return undefined;
    default: return hassLanguage(hass);
  }
}

function resolveHour12(hass: HomeAssistant | null | undefined): boolean | undefined {
  const tf = getLocaleObj(hass)?.time_format;
  return tf === "am_pm" ? true : tf === "24" ? false : undefined;
}

export function defaultLocaleTimeFormat(hass: HomeAssistant | null | undefined): "24h" | "12h" {
  const tf = getLocaleObj(hass)?.time_format;
  if (tf === "24") return "24h";
  if (tf === "am_pm") return "12h";
  const lang = getLocaleObj(hass)?.language || hass?.language || "";
  const cacheKey = lang || "sys";
  const cached = DEFAULT_TIME_FMT_CACHE.get(cacheKey);
  if (cached) return cached;
  let result: "24h" | "12h" = "12h";
  try {
    if (new Intl.DateTimeFormat(lang || undefined, { hour: "numeric" }).resolvedOptions().hour12 === false) result = "24h";
  } catch {
    // Fall back to 12-hour wire token when Intl options are unavailable.
  }
  return setBoundedCache(DEFAULT_TIME_FMT_CACHE, cacheKey, result);
}

function formatLocalized12hTime(hh: number, mm: number, hass: HomeAssistant): string {
  const locale = hassLanguage(hass);
  const fmt =
    CLOCK_FMT_CACHE.get(locale) ??
    setBoundedCache(
      CLOCK_FMT_CACHE,
      locale,
      new Intl.DateTimeFormat(locale, { hour: "numeric", minute: "2-digit", hour12: true, timeZone: "UTC" }),
    );
  return fmt.format(new Date(Date.UTC(2026, 0, 1, hh, mm, 0)));
}

export function formatClockHhMm(hhmm: string | null | undefined, is24h: boolean, hass?: HomeAssistant | null): string {
  const raw = String(hhmm ?? "").trim();
  const m = /^(\d{1,2}):(\d{2})$/.exec(raw);
  if (!m) return raw || "—";
  const hh = Number(m[1]);
  const mm = Number(m[2]);
  if (!Number.isFinite(hh) || !Number.isFinite(mm) || hh < 0 || hh > 23 || mm < 0 || mm > 59) return raw;
  const mmStr = String(mm).padStart(2, "0");
  if (is24h) return `${String(hh).padStart(2, "0")}:${mmStr}`;
  if (hass) {
    try { return formatLocalized12hTime(hh, mm, hass); } catch { /* ASCII fallback */ }
  }
  return `${hh % 12 === 0 ? 12 : hh % 12}:${mmStr} ${hh >= 12 ? "PM" : "AM"}`;
}

export function formatHourSlot(hour: number | string | null | undefined, is24h: boolean, hass?: HomeAssistant | null): string {
  const n = Number(hour);
  if (!Number.isFinite(n)) return "—";
  const hh = ((Math.round(n) % 24) + 24) % 24;
  if (is24h) return `${String(hh).padStart(2, "0")}:00`;
  if (hass) {
    try { return formatLocalized12hTime(hh, 0, hass); } catch { /* ASCII fallback */ }
  }
  return `${hh % 12 === 0 ? 12 : hh % 12}:00 ${hh >= 12 ? "PM" : "AM"}`;
}

function getDateTimeFormatter(locale: string | undefined, opts: Intl.DateTimeFormatOptions, kind = "dt"): Intl.DateTimeFormat {
  const key = `${kind}|${locale || "sys"}|${opts.timeZone || "local"}|${String(opts.hour12 ?? "auto")}`;
  return DATE_TIME_FMT_CACHE.get(key) ?? setBoundedCache(DATE_TIME_FMT_CACHE, key, new Intl.DateTimeFormat(locale, opts));
}

export function hassFirstWeekday(hass?: HomeAssistant | null): "sunday" | "monday" {
  const fw = String(getLocaleObj(hass)?.first_weekday || "language").toLowerCase();
  if (fw === "monday" || fw === "sunday") return fw;
  const lang = hassLanguage(hass);
  const cached = FIRST_WEEKDAY_CACHE.get(lang);
  if (cached) return cached;
  let result: "sunday" | "monday" = "sunday";
  try {
    const loc = new Intl.Locale(lang) as Intl.Locale & { getWeekInfo?: () => { firstDay?: number }; weekInfo?: { firstDay?: number } };
    if ((loc.getWeekInfo?.()?.firstDay ?? loc.weekInfo?.firstDay) === 1) result = "monday";
  } catch {
    // Default to sunday when Intl.Locale weekInfo is unavailable.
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

export function fmtPercent(value: number | string | null | undefined, hass?: HomeAssistant | null): string {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return String(value);
  try {
    const { locale, useGrouping } = resolveNumberLocaleAndGrouping(hass);
    return getNumberFormatter(locale, { style: "percent", maximumFractionDigits: 0, useGrouping }).format(num / 100);
  } catch {
    return `${Math.round(num)}%`;
  }
}

export function fmtDistance(meters: number | null | undefined, hass?: HomeAssistant | null): string {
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
      const numStr = getNumberFormatter(locale, { maximumFractionDigits: 1, useGrouping }).format(value);
      const unitParts = getNumberFormatter(hassLanguage(hass), { style: "unit", unit, maximumFractionDigits: 1 }).formatToParts(value);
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
    return getNumberFormatter(locale, { style: "unit", unit, maximumFractionDigits: 1, useGrouping }).format(value);
  } catch {
    return `${value.toFixed(1)} ${fallbackUnit}`;
  }
}

export function fmtAgo(secondsAgo: number | null | undefined, hass?: HomeAssistant | null): string {
  if (secondsAgo === null || secondsAgo === undefined || !Number.isFinite(Number(secondsAgo))) return "—";
  const secs = Math.max(0, Math.round(Number(secondsAgo)));
  try {
    const rtf = getRelativeTimeFormatter(hassLanguage(hass));
    if (secs < 60) return rtf.format(-secs, "second");
    const mins = Math.round(secs / 60);
    if (mins < 60) return rtf.format(-mins, "minute");
    const hrs = Math.round(secs / 3600);
    return hrs < 24 ? rtf.format(-hrs, "hour") : rtf.format(-Math.round(secs / 86400), "day");
  } catch {
    return `${secs}s ago`;
  }
}

export function fmtDateTime(ts: number | string | null | undefined, hass?: HomeAssistant | null): string {
  if (ts === null || ts === undefined || ts === "") return "";
  const date = typeof ts === "number" ? new Date(ts < 1e12 ? ts * 1000 : ts) : new Date(ts);
  if (Number.isNaN(date.getTime())) return String(ts);
  const localeObj = getLocaleObj(hass);
  const timeZone = localeObj?.time_zone === "server" && hass?.config?.time_zone ? hass.config.time_zone : undefined;
  const hour12 = resolveHour12(hass);

  if (localeObj?.date_format === "YMD") {
    try {
      const parts = getDateTimeFormatter("sv-SE", { year: "numeric", month: "2-digit", day: "2-digit", ...(timeZone ? { timeZone } : {}) }, "ymd").formatToParts(date);
      const y = parts.find((p) => p.type === "year")?.value ?? "";
      const m = parts.find((p) => p.type === "month")?.value ?? "";
      const d = parts.find((p) => p.type === "day")?.value ?? "";
      const timeStr = getDateTimeFormatter(
        hassLanguage(hass),
        { hour: "2-digit", minute: "2-digit", second: "2-digit", ...(hour12 !== undefined ? { hour12 } : {}), ...(timeZone ? { timeZone } : {}) },
        "time",
      ).format(date);
      return `${y}-${m}-${d} ${timeStr}`;
    } catch {
      return date.toISOString();
    }
  }

  try {
    return getDateTimeFormatter(
      resolveDateTimeLocale(hass),
      { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", ...(hour12 !== undefined ? { hour12 } : {}), ...(timeZone ? { timeZone } : {}) },
      "dt",
    ).format(date);
  } catch {
    return date.toISOString();
  }
}

const EXTRA_PRESERVED_WORDS: Readonly<Record<string, string>> = {
  av: "AV", nvs: "NVS", tv: "TV", utc: "UTC",
  system: "System", site: "Site", sites: "Sites", area: "Area", areas: "Areas",
  device: "Device", devices: "Devices", role: "Role", roles: "Roles",
  policy: "Policy", policies: "Policies", bridge: "Bridge", bridges: "Bridges",
  latter: "Latter", repairs: "Repairs", bluetooth: "Bluetooth",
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
  const acronym = LABEL_ACRONYMS[seg.toLowerCase()] ?? EXTRA_PRESERVED_WORDS[seg.toLowerCase()];
  if (acronym) return acronym;
  if (/^[a-z]+[A-Z]/.test(seg) || /^[A-Z0-9]{2,}$/.test(seg)) return seg;
  if (isFirstWord) return seg.charAt(0).toUpperCase() + seg.slice(1).toLowerCase();
  return /^[A-Z][a-z]+$/.test(seg) ? seg.toLowerCase() : seg;
}

export function entityLabel(rawName: string | null | undefined): string {
  const cleaned = String(rawName || "").trim();
  if (!cleaned) return "—";
  let out = cleaned
    .split(/\s+/)
    .filter(Boolean)
    .map((word, idx) => {
      const m = /^([([{"']*)(.*?)([)\]}"':,.?]*)$/.exec(word);
      const lead = m?.[1] ?? "";
      const core = m?.[2] ?? word;
      const trail = m?.[3] ?? "";
      if (!core || (lead === "(" && trail === ")" && /^(ms|s|m|h|d|dB|dBm|Hz|kHz|MHz|V|mV|A|mA|W|%|°C|°F)$/.test(core))) {
        return word;
      }
      const acronym = LABEL_ACRONYMS[core.toLowerCase()] ?? EXTRA_PRESERVED_WORDS[core.toLowerCase()];
      if (acronym) return `${lead}${acronym}${trail}`;
      return `${lead}${core.split("-").map((seg, segIdx) => formatSentenceSegment(seg, idx === 0 && segIdx === 0)).join("-")}${trail}`;
    })
    .join(" ");
  for (const [pattern, replacement] of PRESERVED_MULTI_WORD_PHRASES) out = out.replace(pattern, replacement);
  return out;
}

export function catalogFriendlyName(rawName: string | null | undefined, entityId?: string | null): string {
  const cleanId = String(entityId || "").trim();
  const cleaned = String(rawName || "").trim();
  if (!cleaned) return cleanId;
  let stripped = cleaned.replace(/\s*\(unavailable\)\s*$/i, "").trim();
  stripped =
    cleanId && stripped.toLowerCase().endsWith(`(${cleanId.toLowerCase()})`)
      ? stripped.slice(0, stripped.length - (cleanId.length + 2)).trim()
      : stripped.replace(/\s*\([a-z0-9_]+\.[a-z0-9_]+\)\s*$/i, "").trim();
  return stripped || cleanId || cleaned;
}

export function formatCatalogEntityLabel(rawName: string | null | undefined, entityId: string): string {
  const cleanId = String(entityId || "").trim();
  const friendly = catalogFriendlyName(rawName, cleanId);
  return !friendly || friendly.toLowerCase() === cleanId.toLowerCase() ? cleanId : friendly;
}

export function issueMessage(issue: IssueItem, hass?: HomeAssistant | null): string {
  return localizeRepairIssue(hass, String(issue.kind || ""), issue.detail ? { detail: issue.detail } : undefined);
}

export function rssiToPercent(rssi: number | null | undefined): number {
  if (rssi === null || rssi === undefined || !Number.isFinite(Number(rssi))) return 0;
  return Math.round(((Math.max(-95, Math.min(-35, Number(rssi))) + 95) / 60) * 100);
}

export function isValidHexColor(val: string | null | undefined): boolean {
  const s = String(val || "").trim();
  if (s.length !== 7 || s.charCodeAt(0) !== 35) return false;
  for (let i = 1; i < 7; i += 1) {
    const c = s.charCodeAt(i);
    if (!((c >= 48 && c <= 57) || (c >= 65 && c <= 70) || (c >= 97 && c <= 102))) return false;
  }
  return true;
}

function packRgbHex(r: number, g: number, b: number): string {
  const hex = (v: number): string => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0").toUpperCase();
  return String.fromCharCode(35) + hex(r) + hex(g) + hex(b);
}

export function hsvToRgbJS(h: number, s: number, v: number): [number, number, number] {
  const c = v * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = v - c;
  const [r1, g1, b1] =
    h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x];
  return [Math.round((r1 + m) * 255), Math.round((g1 + m) * 255), Math.round((b1 + m) * 255)];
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
  return Boolean(typeof globalThis.matchMedia === "function" && globalThis.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

export async function copyTextToClipboard(text: string, root?: ParentNode | null): Promise<boolean> {
  if (!text) return false;
  try {
    if (typeof navigator !== "undefined" && typeof navigator.clipboard?.writeText === "function") {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall back to offscreen textarea selection for non-TLS LAN origins.
  }
  if (typeof document === "undefined") return false;
  try {
    const shadow =
      (root && "querySelector" in root ? root : null) ??
      document.activeElement?.shadowRoot ??
      document.querySelector("latter-studio")?.shadowRoot ??
      null;
    const prevActive = (shadow && "activeElement" in shadow ? (shadow as ShadowRoot).activeElement : document.activeElement) as HTMLElement | null;
    const mountTarget: Node = shadow?.querySelector("dialog[open]") ?? document.body;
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
    const ok = typeof document.execCommand === "function" && document.execCommand("copy");
    mountTarget.removeChild(ta);
    prevActive?.focus?.({ preventScroll: true });
    return Boolean(ok);
  } catch {
    return false;
  }
}

export function triggerJsonDownload(filename: string, data: unknown): void {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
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
  if (replace) globalThis.history.replaceState(null, "", path);
  else globalThis.history.pushState(null, "", path);
  if (typeof globalThis.dispatchEvent === "function" && typeof CustomEvent === "function") {
    globalThis.dispatchEvent(new CustomEvent("location-changed", { bubbles: true, composed: true, detail: { replace } }));
  }
}

export function truncateUtf8Bytes(raw: string, maxBytes: number): string {
  const str = String(raw ?? "");
  if (maxBytes <= 0 || !str) return "";
  if (!UTF8_ENCODER) return str.slice(0, maxBytes);
  if (UTF8_ENCODER.encode(str).length <= maxBytes) return str;
  let out = "";
  for (const cp of str) {
    if (UTF8_ENCODER.encode(out + cp).length > maxBytes) break;
    out += cp;
  }
  return out;
}

export function formatWakeWordCutoff(cutoff: number): string {
  const n = Number.isFinite(cutoff)
    ? Math.max(WAKE_WORD_CUTOFF_MIN, Math.min(WAKE_WORD_CUTOFF_MAX, Math.round(cutoff)))
    : WAKE_WORD_CUTOFF_MIN;
  return `${n} (${(n / 255).toFixed(3)})`;
}

export function formatWakeWordPresetOption(prefKey: string, rawOption: string, baseLabel: string): string {
  const presets = WAKE_WORD_BY_SENS_KEY[prefKey]?.presets as Readonly<Record<string, number | undefined>> | undefined;
  const cutoff = presets?.[rawOption];
  return cutoff === undefined ? baseLabel : `${baseLabel} (${(cutoff / 255).toFixed(3)} · ${cutoff})`;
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
  let collapsed = "";
  let prevSpace = trimEdges;
  for (const ch of String(raw ?? "")) {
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
  return typeof raw === "string"
    ? !["", "0", "false", "off", "disabled"].includes(raw.trim().toLowerCase())
    : Boolean(raw);
}

export function computeAmbientMidpointLux(darkLux: number, brightLux: number): number {
  const lo = Number.isFinite(darkLux) ? Math.max(0, darkLux) : 0.5;
  const hi = Number.isFinite(brightLux) ? Math.max(lo + 1, brightLux) : Math.max(lo + 1, 40);
  return lo + Math.sqrt(1 + Math.max(1, hi - lo)) - 1;
}

export function formatAmbientLuxValue(lux: number, hass?: HomeAssistant | null): string {
  if (!Number.isFinite(lux) || lux < 0.05) return fmtNumber(0, hass, 0);
  const clamped = Math.min(100000, lux);
  return clamped < 10 ? fmtNumber(clamped, hass, 1) : fmtNumber(Math.round(clamped), hass, 0);
}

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
  if (clean.startsWith("mdi-")) clean = `mdi:${clean.slice(4)}`;
  else if (!clean.startsWith("mdi:") && BARE_MDI_SLUG_PATTERN.test(clean)) clean = `mdi:${clean}`;
  return MDI_SLUG_PATTERN.test(clean) ? clean : "";
}
