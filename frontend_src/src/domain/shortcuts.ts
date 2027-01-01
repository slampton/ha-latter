/**
 * Canonical pure-domain Shortcut & Pinned-Page helpers (`src/domain/shortcuts.ts`, `D-047`, `D-080`, `D-086`).
 *
 * Deduplicates route lookups, memoized `shortcut_entities` maps & combobox options,
 * protected native dock checks, badge/accent class resolvers, and pinned page count math
 * across `device-interface-view.ts`, `pinned-grid-editor.ts`, `shortcut-modal.ts`, and `shortcuts-ops.ts`.
 */

import {
  type CatalogItem,
  DEFAULT_DOCK_ROUTES_TOKENS,
  MAX_PINNED_GRID_PAGES,
  NATIVE_DOCK_APP_TOKENS,
  SHORTCUT_ACCENTS_CATALOG,
  SHORTCUT_LABEL_MAX,
  SHORTCUT_ROUTES_CATALOG,
} from "../constants.js";
import type {
  ShortcutAccent,
  ShortcutBadgeStyle,
  ShortcutEntityOption,
  ShortcutItem,
} from "../types.js";
import { normalizeMdiIconSlug, sanitizeWireLabel } from "../utils/format.js";

const NATIVE_DOCK_ROUTE_SET: ReadonlySet<string> = new Set(NATIVE_DOCK_APP_TOKENS);
const ALLOWED_SHORTCUT_SEMANTIC_ACCENTS: ReadonlySet<string> = new Set(
  SHORTCUT_ACCENTS_CATALOG.map((a) => a.token).filter((tok) => Boolean(tok) && tok !== "custom"),
);
const CUSTOM_HEX_ACCENT_RE = /^#[0-9A-Fa-f]{6}$/;

export const ROUTE_SPEC_MAP: ReadonlyMap<string, CatalogItem> = new Map(
  SHORTCUT_ROUTES_CATALOG.map((r) => [r.token, r]),
);

const EMPTY_SHORTCUT_ENTITY_MAP: ReadonlyMap<string, ShortcutEntityOption> = new Map();
const shortcutEntityMapCache = new WeakMap<
  readonly ShortcutEntityOption[],
  Map<string, ShortcutEntityOption>
>();

export function getMemoizedShortcutEntityMap(
  entities: readonly ShortcutEntityOption[] | undefined,
): ReadonlyMap<string, ShortcutEntityOption> {
  if (!entities || entities.length === 0) return EMPTY_SHORTCUT_ENTITY_MAP;
  let cached = shortcutEntityMapCache.get(entities);
  if (!cached) {
    cached = new Map(entities.map((e) => [e.id, e]));
    shortcutEntityMapCache.set(entities, cached);
  }
  return cached;
}

export interface ShortcutComboboxOption {
  id: string;
  name: string;
  domain?: string;
  area_name?: string;
  secondary?: string;
}

let cachedDomainsCatalogRef: readonly ShortcutEntityOption[] | null = null;
let cachedAvailableDomains: string[] = [];
let cachedEntityOptsCatalogRef: readonly ShortcutEntityOption[] | null = null;
let cachedEntityOptsDomainFilter = "";
let cachedEntityOpts: ShortcutComboboxOption[] = [];

export function clearShortcutEntityOptionsCache(): void {
  cachedDomainsCatalogRef = null;
  cachedAvailableDomains = [];
  cachedEntityOptsCatalogRef = null;
  cachedEntityOptsDomainFilter = "";
  cachedEntityOpts = [];
}

export function getMemoizedAvailableShortcutDomains(
  allEntities: readonly ShortcutEntityOption[],
): string[] {
  if (cachedDomainsCatalogRef === allEntities) {
    return cachedAvailableDomains;
  }
  cachedDomainsCatalogRef = allEntities;
  cachedAvailableDomains = Array.from(new Set(allEntities.map((e) => e.domain))).sort();
  return cachedAvailableDomains;
}

export function getMemoizedShortcutEntityOptions(
  allEntities: readonly ShortcutEntityOption[],
  domainFilter: string,
  formatState: (entityId: string) => string,
): ShortcutComboboxOption[] {
  if (
    cachedEntityOptsCatalogRef === allEntities &&
    cachedEntityOptsDomainFilter === domainFilter
  ) {
    return cachedEntityOpts;
  }
  const filtered =
    domainFilter === "all"
      ? allEntities
      : allEntities.filter((e) => e.domain === domainFilter);
  cachedEntityOptsCatalogRef = allEntities;
  cachedEntityOptsDomainFilter = domainFilter;
  cachedEntityOpts = filtered.map((e) => {
    const stateLbl = formatState(e.id);
    const metaParts: string[] = [];
    if (e.area_name) metaParts.push(e.area_name);
    if (stateLbl && stateLbl !== "—") metaParts.push(stateLbl);
    metaParts.push(e.id);
    return {
      id: e.id,
      name: e.name || e.id,
      domain: e.domain,
      ...(e.area_name ? { area_name: e.area_name } : {}),
      secondary: metaParts.join(" · "),
    };
  });
  return cachedEntityOpts;
}

export function isProtectedNativeDockItem(item: ShortcutItem | null | undefined): boolean {
  return Boolean(item && item.kind === "route" && NATIVE_DOCK_ROUTE_SET.has(item.target));
}

export function normalizeShortcutBadgeStyle(raw: unknown): ShortcutBadgeStyle {
  return raw === "inverted" ? "inverted" : "";
}

export function normalizeShortcutAccent(raw: unknown): ShortcutAccent {
  const s = typeof raw === "string" ? raw.trim() : "";
  if (CUSTOM_HEX_ACCENT_RE.test(s)) {
    return s.toUpperCase() as `#${string}`;
  }
  const low = s.toLowerCase();
  return ALLOWED_SHORTCUT_SEMANTIC_ACCENTS.has(low) ? (low as ShortcutAccent) : "";
}

export function shortcutBadgeClass(
  badgeStyle: unknown,
  accent: unknown,
  baseClass = "shortcut-icon-badge",
): string {
  const classes = [baseClass];
  if (normalizeShortcutBadgeStyle(badgeStyle) === "inverted") {
    classes.push("badge-inverted");
  }
  const normAccent = normalizeShortcutAccent(accent);
  if (normAccent) {
    classes.push(normAccent.startsWith("#") ? "accent-custom" : `accent-${normAccent}`);
  }
  return classes.join(" ");
}

function clampGridInt(raw: unknown, min: number, max: number): number | undefined {
  if (typeof raw !== "number" && typeof raw !== "string") return undefined;
  if (typeof raw === "string" && !raw.trim()) return undefined;
  const n = Number(raw);
  if (!Number.isFinite(n)) return undefined;
  return Math.max(min, Math.min(max, Math.trunc(n)));
}

export function sanitizeShortcutLabel(raw: unknown, trimEdges = true): string {
  return sanitizeWireLabel(raw, {
    maxLength: SHORTCUT_LABEL_MAX,
    trimEdges,
  });
}

export function defaultDockShortcutItems(): ShortcutItem[] {
  return DEFAULT_DOCK_ROUTES_TOKENS.map((route) => ({
    kind: "route",
    target: route,
    action: "",
    label: "",
    icon: "",
    confirm: false,
  }));
}

export function normalizeShortcutArray(raw: unknown, maxLen: number): ShortcutItem[] {
  if (!Array.isArray(raw)) return [];
  const out: ShortcutItem[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const rec = item as Record<string, unknown>;
    const kind = rec.kind === "entity" ? "entity" : rec.kind === "page" ? "page" : "route";
    let target = String(rec.target || "").trim();
    if (!target) continue;
    if (kind === "page") {
      if (!target.startsWith("page:")) continue;
      const idx = Number.parseInt(target.slice(5), 10);
      if (!Number.isFinite(idx) || idx < 0 || idx >= MAX_PINNED_GRID_PAGES) continue;
      target = `page:${idx}`;
    }
    const badgeStyle = normalizeShortcutBadgeStyle(rec.badge_style);
    const accent = normalizeShortcutAccent(rec.accent);
    const page = clampGridInt(rec.page, 0, MAX_PINNED_GRID_PAGES - 1);
    const col = clampGridInt(rec.col, 0, 3);
    const row = clampGridInt(rec.row, 0, 2);
    const colSpan = clampGridInt(rec.col_span, 1, 2);
    const rowSpan = clampGridInt(rec.row_span, 1, 2);
    out.push({
      kind,
      target,
      action: kind === "entity" ? String(rec.action || "").trim() : "",
      label: sanitizeShortcutLabel(rec.label, true),
      icon: normalizeMdiIconSlug(rec.icon),
      confirm: Boolean(rec.confirm),
      ...(badgeStyle ? { badge_style: badgeStyle } : {}),
      ...(accent ? { accent } : {}),
      ...(page !== undefined ? { page } : {}),
      ...(col !== undefined ? { col } : {}),
      ...(row !== undefined ? { row } : {}),
      ...(colSpan !== undefined && colSpan > 1 ? { col_span: colSpan } : {}),
      ...(rowSpan !== undefined && rowSpan > 1 ? { row_span: rowSpan } : {}),
    });
    if (out.length >= maxLen) break;
  }
  return out;
}

export function computePinnedTotalPages(
  layoutPageCount: number,
  titles: Readonly<Record<string, string>> | undefined,
  extraPages: number,
): number {
  let maxTitledIdx = -1;
  if (titles) {
    for (const [k, v] of Object.entries(titles)) {
      if (!String(v || "").trim() || !/^\d+$/.test(k)) continue;
      const idx = Number(k);
      if (idx >= 0 && idx < MAX_PINNED_GRID_PAGES && idx > maxTitledIdx) {
        maxTitledIdx = idx;
      }
    }
  }
  const basePages = Math.max(1, layoutPageCount, maxTitledIdx + 1);
  return Math.max(1, Math.min(MAX_PINNED_GRID_PAGES, basePages + Math.max(0, extraPages)));
}
