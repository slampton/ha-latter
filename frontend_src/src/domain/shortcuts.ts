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
import { sanitizeWireLabel } from "../utils/format.js";

const NATIVE_DOCK_ROUTE_SET: ReadonlySet<string> = new Set(NATIVE_DOCK_APP_TOKENS);
const ALLOWED_SHORTCUT_SEMANTIC_ACCENTS: ReadonlySet<string> = new Set(
  SHORTCUT_ACCENTS_CATALOG.map((a) => a.token).filter(
    (tok) => Boolean(tok) && tok !== "default" && tok !== "custom",
  ),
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
  return Boolean(
    item &&
      item.kind === "route" &&
      NATIVE_DOCK_ROUTE_SET.has(item.target) &&
      !item.label &&
      !item.icon &&
      !normalizeShortcutBadgeStyle(item.badge_style) &&
      !normalizeShortcutAccent(item.accent),
  );
}

export function normalizeShortcutBadgeStyle(raw: unknown): ShortcutBadgeStyle {
  return String(raw ?? "").trim().toLowerCase() === "inverted" ? "inverted" : "";
}

export function normalizeShortcutAccent(raw: unknown): ShortcutAccent {
  const s = String(raw ?? "").trim();
  if (!s) return "";
  if (CUSTOM_HEX_ACCENT_RE.test(s)) {
    return s.toUpperCase() as `#${string}`;
  }
  const low = s.toLowerCase();
  if (low === "default") return "";
  return ALLOWED_SHORTCUT_SEMANTIC_ACCENTS.has(low) ? (low as ShortcutAccent) : "";
}

export function shortcutBadgeClass(
  badgeStyle?: unknown,
  accent?: unknown,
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
    badge_style: "",
    accent: "",
  }));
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
