/**
 * Unified `createTokenListOps` CSV pill factory & Shortcut (`dock_items` / `pinned_items`)
 * normalization and modal operations (`D-047`, `D-080`, `D-086`, `D-111`).
 */

import {
  ACTIVITY_SOURCES_CATALOG,
  AREA_CATEGORIES_CATALOG,
  type CatalogItem,
  DEFAULT_ACTIVITY_SOURCES_TOKENS,
  DEFAULT_AREA_CATEGORIES_TOKENS,
  DEFAULT_GAMES_ITEMS_TOKENS,
  DEFAULT_HOME_CATEGORIES_TOKENS,
  DEFAULT_TOOLS_ITEMS_TOKENS,
  GAMES_ITEMS_CATALOG,
  HOME_CATEGORIES_CATALOG,
  MAX_DOCK_ITEMS,
  MAX_PINNED_GRID_PAGES,
  MAX_PINNED_ITEMS,
  NATIVE_DOCK_APP_TOKENS,
  PINNED_GRID_MAX_COLS,
  PINNED_GRID_MAX_ROWS,
  SHORTCUT_ACCENTS_CATALOG,
  SHORTCUT_ROUTES_CATALOG,
  TOOLS_ITEMS_CATALOG,
} from "../constants.js";
import {
  computePinnedTotalPages as computeDomainPinnedTotalPages,
  defaultDockShortcutItems as buildDomainDefaultDockShortcuts,
  ROUTE_SPEC_MAP,
  sanitizeShortcutLabel,
} from "../domain/shortcuts.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import { ensureMdiCatalogLoaded, isKnownMdiIcon } from "../mdi-catalog.js";
import { SHORTCUT_DOMAIN_ACTIONS as PROTOCOL_SHORTCUT_DOMAIN_ACTIONS } from "../protocol-schema.js";
import type { ShortcutAccent, ShortcutBadgeStyle, ShortcutItem } from "../types.js";
import { normalizeMdiIconSlug } from "../utils/format.js";
import {
  canPlaceTile,
  deletePageAndShift,
  duplicateTileOnGrid,
  findFirstOpenSlot,
  isCustomHexAccent,
  normalizeCustomHexAccent,
  normalizePinnedPageTitles,
  packLayoutToGrid,
  reorderPinnedPages,
  resolveDeviceGridDims,
  resolveTileGridLayout,
  withExplicitLayout,
} from "../utils/tile-grid.js";
import {
  isCatalogItemSupported,
  type StudioStoreContext,
  type TokenListKey,
  type TokenListOps,
} from "./store-types.js";

export { sanitizeShortcutLabel };

export interface TokenListSpec {
  readonly key: TokenListKey;
  readonly catalog: ReadonlyArray<CatalogItem>;
  readonly defaultTokens: ReadonlyArray<string>;
  readonly minRequired: number;
  readonly nounKey: StudioTranslationKey;
  readonly allowEmpty: boolean;
  readonly checkPrefFallback: boolean;
}

export const TOKEN_LIST_SPECS: Readonly<Record<TokenListKey, TokenListSpec>> = {
  area_categories: {
    key: "area_categories",
    catalog: AREA_CATEGORIES_CATALOG,
    defaultTokens: DEFAULT_AREA_CATEGORIES_TOKENS,
    minRequired: 1,
    nounKey: "common.noun_area_category",
    allowEmpty: false,
    checkPrefFallback: false,
  },
  home_categories: {
    key: "home_categories",
    catalog: HOME_CATEGORIES_CATALOG,
    defaultTokens: DEFAULT_HOME_CATEGORIES_TOKENS,
    minRequired: 1,
    nounKey: "common.noun_home_category",
    allowEmpty: false,
    checkPrefFallback: false,
  },
  tools_items: {
    key: "tools_items",
    catalog: TOOLS_ITEMS_CATALOG,
    defaultTokens: DEFAULT_TOOLS_ITEMS_TOKENS,
    minRequired: 1,
    nounKey: "common.noun_tool",
    allowEmpty: false,
    checkPrefFallback: true,
  },
  games_items: {
    key: "games_items",
    catalog: GAMES_ITEMS_CATALOG,
    defaultTokens: DEFAULT_GAMES_ITEMS_TOKENS,
    minRequired: 1,
    nounKey: "common.noun_game",
    allowEmpty: false,
    checkPrefFallback: true,
  },
  activity_sources: {
    key: "activity_sources",
    catalog: ACTIVITY_SOURCES_CATALOG,
    defaultTokens: DEFAULT_ACTIVITY_SOURCES_TOKENS,
    minRequired: 0,
    nounKey: "common.noun_source",
    allowEmpty: true,
    checkPrefFallback: false,
  },
};

export function createTokenListOps(store: StudioStoreContext, spec: TokenListSpec): TokenListOps {
  const knownByToken = new Map(spec.catalog.map((c) => [c.token, c]));
  const isTokenSupported = (token: string): boolean => {
    const item = knownByToken.get(token);
    return item ? isCatalogItemSupported(item, store.state?.capabilities) : false;
  };

  const getEnabled = (): string[] => {
    const raw =
      store.state?.config?.[spec.key] ??
      (spec.checkPrefFallback ? store.entity.getPref(spec.key)?.value : undefined);
    if (raw === undefined || raw === null) return [...spec.defaultTokens];
    const rawStr = String(raw);
    if (!rawStr.trim()) return spec.allowEmpty ? [] : [...spec.defaultTokens];
    const parsed = rawStr
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter((s, i, arr) => Boolean(s) && knownByToken.has(s) && arr.indexOf(s) === i);
    return parsed.length === 0 && !spec.allowEmpty ? [...spec.defaultTokens] : parsed;
  };

  const toggle = (rawToken: string, forceEnabled?: boolean): void => {
    const token = String(rawToken || "").trim().toLowerCase();
    if (!knownByToken.has(token)) return;
    const current = getEnabled();
    const idx = current.indexOf(token);
    const currentlyOn = idx >= 0;
    const wantOn = forceEnabled !== undefined ? Boolean(forceEnabled) : !currentlyOn;
    if (wantOn === currentlyOn) return;
    if (!wantOn) {
      if (spec.minRequired > 0) {
        const visibleEnabled = current.filter((t) => isTokenSupported(t));
        if (current.length <= spec.minRequired || (isTokenSupported(token) && visibleEnabled.length <= spec.minRequired)) {
          store.showToast(store.t("common.keep_one_enabled", { noun: store.t(spec.nounKey) }), true);
          return;
        }
      }
      current.splice(idx, 1);
    } else {
      current.push(token);
    }
    store.entity.stageDeviceSetting(spec.key, current.join(","));
  };

  const move = (rawToken: string, delta: -1 | 1): void => {
    const token = String(rawToken || "").trim().toLowerCase();
    const current = getEnabled();
    const idx = current.indexOf(token);
    if (idx < 0) return;
    let swapIdx = idx + delta;
    while (swapIdx >= 0 && swapIdx < current.length) {
      const candidate = current[swapIdx];
      if (candidate !== undefined && isTokenSupported(candidate)) break;
      swapIdx += delta;
    }
    const curVal = current[idx];
    const swapVal = swapIdx >= 0 && swapIdx < current.length ? current[swapIdx] : undefined;
    if (curVal === undefined || swapVal === undefined) return;
    current[idx] = swapVal;
    current[swapIdx] = curVal;
    store.entity.stageDeviceSetting(spec.key, current.join(","));
  };

  const reorder = (fromEnabledIndex: number, toEnabledIndex: number): void => {
    const current = getEnabled();
    const supportedIndices: number[] = [];
    for (let i = 0; i < current.length; i += 1) {
      if (current[i] !== undefined && isTokenSupported(current[i]!)) supportedIndices.push(i);
    }
    if (
      fromEnabledIndex < 0 ||
      toEnabledIndex < 0 ||
      fromEnabledIndex >= supportedIndices.length ||
      toEnabledIndex >= supportedIndices.length ||
      fromEnabledIndex === toEnabledIndex
    ) {
      return;
    }
    const visibleTokens = supportedIndices.map((i) => current[i]).filter((t): t is string => t !== undefined);
    const [moved] = visibleTokens.splice(fromEnabledIndex, 1);
    if (moved === undefined) return;
    visibleTokens.splice(toEnabledIndex, 0, moved);
    for (let j = 0; j < supportedIndices.length; j += 1) {
      const targetIdx = supportedIndices[j];
      const nextTok = visibleTokens[j];
      if (targetIdx !== undefined && nextTok !== undefined) current[targetIdx] = nextTok;
    }
    store.entity.stageDeviceSetting(spec.key, current.join(","));
  };

  return { getEnabled, toggle, move, reorder };
}

const VALID_SHORTCUT_ACCENTS = new Set<ShortcutAccent>(
  SHORTCUT_ACCENTS_CATALOG.map((item) => item.token as ShortcutAccent),
);

export function normalizeShortcutBadgeStyle(raw: unknown): ShortcutBadgeStyle {
  return String(raw ?? "").trim().toLowerCase() === "inverted" ? "inverted" : "";
}

export function normalizeShortcutAccent(raw: unknown): ShortcutAccent {
  const trimmed = String(raw ?? "").trim();
  if (!trimmed) return "";
  const lower = trimmed.toLowerCase();
  if (lower === "default") return "";
  if (VALID_SHORTCUT_ACCENTS.has(lower as ShortcutAccent)) return lower as ShortcutAccent;
  const customHex = normalizeCustomHexAccent(trimmed);
  return customHex ? (customHex as ShortcutAccent) : "";
}

export function shortcutBadgeClass(badgeStyle?: ShortcutBadgeStyle, accent?: ShortcutAccent): string {
  const classes = ["shortcut-icon-badge"];
  if (normalizeShortcutBadgeStyle(badgeStyle) === "inverted") classes.push("badge-inverted");
  const cleanAccent = normalizeShortcutAccent(accent);
  if (cleanAccent) classes.push(isCustomHexAccent(cleanAccent) ? "accent-custom" : `accent-${cleanAccent}`);
  return classes.join(" ");
}

export function isProtectedNativeDockItem(item: ShortcutItem): boolean {
  return (
    item.kind === "route" &&
    NATIVE_DOCK_APP_TOKENS.includes(item.target) &&
    !item.label &&
    !item.icon &&
    !normalizeShortcutBadgeStyle(item.badge_style) &&
    !normalizeShortcutAccent(item.accent)
  );
}

export function defaultDockShortcutItems(): ShortcutItem[] {
  return buildDomainDefaultDockShortcuts().map((it) => ({ ...it, badge_style: "", accent: "" }));
}

function applyNormalizedPinnedLayout(rec: Record<string, unknown>, target: ShortcutItem): void {
  const { page, col, row, col_span: colSpan, row_span: rowSpan } = rec;
  if (
    typeof page === "number" && Number.isInteger(page) && page >= 0 && page < MAX_PINNED_GRID_PAGES &&
    typeof col === "number" && Number.isInteger(col) && col >= 0 && col < PINNED_GRID_MAX_COLS &&
    typeof row === "number" && Number.isInteger(row) && row >= 0 && row < PINNED_GRID_MAX_ROWS
  ) {
    target.page = page;
    target.col = col;
    target.row = row;
  }
  if (typeof colSpan === "number" && Number.isInteger(colSpan) && colSpan >= 2 && colSpan <= PINNED_GRID_MAX_COLS) {
    target.col_span = colSpan;
  }
  if (typeof rowSpan === "number" && Number.isInteger(rowSpan) && rowSpan >= 2 && rowSpan <= PINNED_GRID_MAX_ROWS) {
    target.row_span = rowSpan;
  }
}

export function computePinnedTotalPages(
  pinnedItems: readonly ShortcutItem[],
  cols: number,
  rows: number,
  extraPages: number,
  pageTitles?: Readonly<Record<string, string>>,
): number {
  const resolved = resolveTileGridLayout(pinnedItems, cols, rows);
  return computeDomainPinnedTotalPages(resolved.pageCount, pageTitles, extraPages);
}

export function normalizeShortcutArray(raw: unknown, isDock: boolean): ShortcutItem[] {
  if (!Array.isArray(raw)) return isDock ? defaultDockShortcutItems() : [];
  const maxItems = isDock ? MAX_DOCK_ITEMS : MAX_PINNED_ITEMS;
  const out: ShortcutItem[] = [];
  const seen = new Set<string>();

  for (const entry of raw) {
    if (!entry || typeof entry !== "object") continue;
    const rec = entry as Record<string, unknown>;
    const kind = String(rec.kind || "").trim().toLowerCase();
    let built: ShortcutItem | null = null;
    let dedupPrefix = "";

    if (kind === "route") {
      const target = String(rec.target || "").trim().toLowerCase();
      const spec = ROUTE_SPEC_MAP.get(target);
      if (!spec || (!isDock && spec.dockOnly)) continue;
      const native = isDock && NATIVE_DOCK_APP_TOKENS.includes(target);
      built = {
        kind: "route",
        target,
        action: "",
        label: native ? "" : sanitizeShortcutLabel(rec.label),
        icon: native ? "" : normalizeMdiIconSlug(rec.icon),
        confirm: false,
        badge_style: native ? "" : normalizeShortcutBadgeStyle(rec.badge_style),
        accent: native ? "" : normalizeShortcutAccent(rec.accent),
      };
      dedupPrefix = `route|${target}|`;
    } else if (kind === "entity") {
      const target = String(rec.target || "").trim().toLowerCase();
      const dotIdx = target.indexOf(".");
      if (dotIdx <= 0) continue;
      const validActions = PROTOCOL_SHORTCUT_DOMAIN_ACTIONS[target.slice(0, dotIdx)];
      const defaultAct = validActions?.[0];
      if (!validActions || !defaultAct) continue;
      const rawAct = String(rec.action || "").trim().toLowerCase();
      const action = validActions.includes(rawAct) ? rawAct : defaultAct;
      built = {
        kind: "entity",
        target,
        action,
        label: sanitizeShortcutLabel(rec.label),
        icon: normalizeMdiIconSlug(rec.icon),
        confirm: action === "none" || action === "inspect" ? false : rec.confirm === undefined ? isDock : Boolean(rec.confirm),
        badge_style: normalizeShortcutBadgeStyle(rec.badge_style),
        accent: normalizeShortcutAccent(rec.accent),
      };
      dedupPrefix = `entity|${target}|${action}`;
    } else if (kind === "page" && !isDock) {
      const rawTarget = String(rec.target ?? "").trim();
      if (!/^(?:0|[1-9]\d?)$/.test(rawTarget)) continue;
      const targetPage = Number(rawTarget);
      if (!Number.isInteger(targetPage) || targetPage < 0 || targetPage >= MAX_PINNED_GRID_PAGES) continue;
      const target = String(targetPage);
      built = {
        kind: "page",
        target,
        action: "",
        label: sanitizeShortcutLabel(rec.label),
        icon: normalizeMdiIconSlug(rec.icon),
        confirm: false,
        badge_style: normalizeShortcutBadgeStyle(rec.badge_style),
        accent: normalizeShortcutAccent(rec.accent),
      };
      dedupPrefix = `page|${target}|`;
    }

    if (!built) continue;
    if (!isDock) applyNormalizedPinnedLayout(rec, built);
    const gridSuffix = !isDock && built.page !== undefined ? `|${built.page},${built.col},${built.row}` : "";
    const dedupKey = `${dedupPrefix}${gridSuffix}`;
    if (seen.has(dedupKey)) continue;
    seen.add(dedupKey);
    out.push(built);
    if (out.length >= maxItems) break;
  }
  return out;
}

export function savePinnedPageTitlesOp(store: StudioStoreContext, nextTitles: Record<string, string>): void {
  const dims = resolveDeviceGridDims(store.state?.capabilities);
  const pinnedItems = store.entity.getPinnedItems();
  const cleanTitles = normalizePinnedPageTitles(nextTitles);
  const prevBase = computePinnedTotalPages(pinnedItems, dims.cols, dims.rows, 0, store.entity.getPinnedPageTitles());
  const nextBase = computePinnedTotalPages(pinnedItems, dims.cols, dims.rows, 0, cleanTitles);
  if (nextBase > prevBase) store.pinnedExtraPages = Math.max(0, store.pinnedExtraPages - (nextBase - prevBase));
  store.entity.stageDeviceSetting("pinned_page_titles", cleanTitles);
}

export function savePinnedGridStateOp(
  store: StudioStoreContext,
  nextItems: ShortcutItem[],
  nextTitles?: Record<string, string>,
): void {
  store.entity.stageDeviceSetting("pinned_items", normalizeShortcutArray(nextItems, false));
  if (nextTitles !== undefined) {
    store.entity.stageDeviceSetting("pinned_page_titles", normalizePinnedPageTitles(nextTitles));
  }
}

export function deletePinnedPageOp(store: StudioStoreContext, pageIdx: number): void {
  const dims = resolveDeviceGridDims(store.state?.capabilities);
  const pinnedItems = store.entity.getPinnedItems();
  const pageTitles = store.entity.getPinnedPageTitles();
  const prevTotal = computePinnedTotalPages(pinnedItems, dims.cols, dims.rows, store.pinnedExtraPages, pageTitles);
  if (prevTotal <= 1) return;
  const { items: nextItems, pageTitles: nextTitles } = deletePageAndShift(pinnedItems, pageTitles, pageIdx, dims.cols, dims.rows);
  const nextBase = computePinnedTotalPages(nextItems, dims.cols, dims.rows, 0, nextTitles);
  const targetTotal = Math.max(1, prevTotal - 1);
  store.pinnedExtraPages = Math.max(0, targetTotal - nextBase);
  store.pinnedActivePage = Math.max(0, Math.min(store.pinnedActivePage, targetTotal - 1));
  store.pinnedSelectedIndex = null;
  savePinnedGridStateOp(store, nextItems, nextTitles);
}

export function duplicatePinnedTileOp(store: StudioStoreContext, tileIdx: number): void {
  const dims = resolveDeviceGridDims(store.state?.capabilities);
  const pinnedItems = store.entity.getPinnedItems();
  const pageTitles = store.entity.getPinnedPageTitles();
  const prevBase = computePinnedTotalPages(pinnedItems, dims.cols, dims.rows, 0, pageTitles);
  const res = duplicateTileOnGrid(pinnedItems, tileIdx, dims.cols, dims.rows);
  if (!res) return;
  const nextBase = computePinnedTotalPages(res.items, dims.cols, dims.rows, 0, pageTitles);
  if (nextBase > prevBase) store.pinnedExtraPages = Math.max(0, store.pinnedExtraPages - (nextBase - prevBase));
  store.pinnedActivePage = res.page;
  savePinnedGridStateOp(store, res.items);
}

export function reorderPinnedPageOp(store: StudioStoreContext, fromPage: number, toPage: number): void {
  const dims = resolveDeviceGridDims(store.state?.capabilities);
  const pinnedItems = store.entity.getPinnedItems();
  const pageTitles = store.entity.getPinnedPageTitles();
  const prevTotal = computePinnedTotalPages(pinnedItems, dims.cols, dims.rows, store.pinnedExtraPages, pageTitles);
  if (fromPage < 0 || toPage < 0 || fromPage >= prevTotal || toPage >= prevTotal || fromPage === toPage) return;
  const res = reorderPinnedPages(pinnedItems, pageTitles, fromPage, toPage, dims.cols, dims.rows);
  if (!res) return;
  const nextBase = computePinnedTotalPages(res.items, dims.cols, dims.rows, 0, res.pageTitles);
  store.pinnedExtraPages = Math.max(0, prevTotal - nextBase);
  store.pinnedActivePage = toPage;
  store.pinnedSelectedIndex = null;
  savePinnedGridStateOp(store, res.items, res.pageTitles);
}

export function movePinnedTileToPageOp(store: StudioStoreContext, tileIdx: number, targetPage: number): number | null {
  const dims = resolveDeviceGridDims(store.state?.capabilities);
  const pinnedItems = store.entity.getPinnedItems();
  const pageTitles = store.entity.getPinnedPageTitles();
  if (
    !Number.isInteger(tileIdx) || tileIdx < 0 || tileIdx >= pinnedItems.length ||
    !Number.isInteger(targetPage) || targetPage < 0 || targetPage >= MAX_PINNED_GRID_PAGES
  ) {
    return null;
  }
  const prevBase = computePinnedTotalPages(pinnedItems, dims.cols, dims.rows, 0, pageTitles);
  const resolved = resolveTileGridLayout(pinnedItems, dims.cols, dims.rows);
  const tile = resolved.tiles.find((t) => t.index === tileIdx);
  if (!tile || tile.page === targetPage) return null;

  const slot = findFirstOpenSlot(resolved, targetPage, tile.colSpan, tile.rowSpan, dims.cols, dims.rows, tileIdx);
  const next = packLayoutToGrid(pinnedItems, dims.cols, dims.rows);
  const cur = next[tileIdx];
  if (!cur) return null;
  next[tileIdx] = withExplicitLayout(cur, slot.page, slot.col, slot.row, tile.colSpan, tile.rowSpan);
  const nextBase = computePinnedTotalPages(next, dims.cols, dims.rows, 0, pageTitles);
  if (nextBase > prevBase) store.pinnedExtraPages = Math.max(0, store.pinnedExtraPages - (nextBase - prevBase));
  store.pinnedActivePage = slot.page;
  savePinnedGridStateOp(store, next);
  return slot.page;
}

function isKnownShortcutIcon(icon: string): boolean {
  return isKnownMdiIcon(icon);
}

export function openShortcutModalOp(
  store: StudioStoreContext,
  listKey: "dock_items" | "pinned_items",
  editIndex: number | null = null,
  targetCell: { page: number; col: number; row: number } | null = null,
): void {
  store.modalError = "";
  const isDock = listKey === "dock_items";
  store.pinnedExtraPagesBeforeShortcutModal = !isDock ? store.pinnedExtraPages : null;
  if (!isDock && store.appConfigModal?.open && store.appConfigModal.app === "pinned") {
    store.returnToPinnedModal = true;
    store.appConfigModal = { open: false, app: null };
  } else {
    store.returnToPinnedModal = false;
  }

  const current = isDock ? store.entity.getDockItems() : store.entity.getPinnedItems();
  const caps = store.state?.capabilities;
  const dims = resolveDeviceGridDims(caps);
  const resolvedPinned = !isDock ? resolveTileGridLayout(current, dims.cols, dims.rows) : null;
  const compatibleRoutes = SHORTCUT_ROUTES_CATALOG.filter(
    (r) => !(!isDock && r.dockOnly) && !(isDock && NATIVE_DOCK_APP_TOKENS.includes(r.token)) && isCatalogItemSupported(r, caps),
  );
  const firstRoute = compatibleRoutes[0]?.token || "weather:moon";
  const entities = store.state?.catalog?.shortcut_entities || [];
  const firstEnt = entities[0];
  const firstDomain = firstEnt ? firstEnt.domain : "light";
  const firstAction = PROTOCOL_SHORTCUT_DOMAIN_ACTIONS[firstDomain]?.[0] || "toggle";
  const pinnedTotalPages = !isDock
    ? computePinnedTotalPages(current, dims.cols, dims.rows, store.pinnedExtraPages, store.entity.getPinnedPageTitles())
    : 1;
  const pickDefaultPageTarget = (curPage: number): number => (pinnedTotalPages <= 1 ? 0 : curPage === 0 ? 1 : 0);

  const existing = editIndex !== null && editIndex >= 0 && editIndex < current.length ? current[editIndex] : undefined;
  if (existing && editIndex !== null) {
    const resTile = resolvedPinned?.tiles.find((t) => t.index === editIndex);
    const tilePage = !isDock ? (resTile?.page ?? Math.max(0, store.pinnedActivePage)) : 0;
    const baseModal = {
      open: true,
      listKey,
      editIndex,
      kind: "route" as "route" | "entity" | "page",
      routeTarget: firstRoute,
      pageTarget: pickDefaultPageTarget(tilePage),
      entityDomainFilter: "all",
      entityTarget: firstEnt?.id || "",
      action: firstAction,
      label: existing.label,
      icon: existing.icon,
      iconSearch: "",
      iconStyleFilter: "all" as const,
      badgeStyle: normalizeShortcutBadgeStyle(existing.badge_style),
      accent: normalizeShortcutAccent(existing.accent),
      confirm: isDock,
      tilePage,
      tileCol: !isDock && resTile ? resTile.col : null,
      tileRow: !isDock && resTile ? resTile.row : null,
      tileColSpan: !isDock ? (resTile?.colSpan ?? 1) : 1,
      tileRowSpan: !isDock ? (resTile?.rowSpan ?? 1) : 1,
    };
    if (existing.kind === "entity") {
      const dom = existing.target.split(".", 1)[0] || firstDomain;
      const effAct = existing.action || PROTOCOL_SHORTCUT_DOMAIN_ACTIONS[dom]?.[0] || "toggle";
      store.shortcutModal = {
        ...baseModal,
        kind: "entity",
        entityTarget: existing.target,
        action: effAct,
        confirm: effAct === "none" || effAct === "inspect" ? false : Boolean(existing.confirm),
      };
    } else if (existing.kind === "page" && !isDock) {
      const parsed = Number(existing.target);
      store.shortcutModal = {
        ...baseModal,
        kind: "page",
        pageTarget: Number.isInteger(parsed) && parsed >= 0 && parsed < MAX_PINNED_GRID_PAGES ? parsed : 0,
        confirm: false,
      };
    } else {
      store.shortcutModal = { ...baseModal, kind: "route", routeTarget: existing.target };
    }
  } else {
    const initPage = !isDock
      ? targetCell
        ? Math.max(0, Math.min(MAX_PINNED_GRID_PAGES - 1, Math.trunc(targetCell.page)))
        : Math.max(0, store.pinnedActivePage)
      : 0;
    store.shortcutModal = {
      open: true,
      listKey,
      editIndex: null,
      kind: isDock ? "route" : entities.length > 0 ? "entity" : "route",
      routeTarget: firstRoute,
      pageTarget: pickDefaultPageTarget(initPage),
      entityDomainFilter: "all",
      entityTarget: firstEnt?.id || "",
      action: firstAction,
      label: "",
      icon: "",
      iconSearch: "",
      iconStyleFilter: "all",
      badgeStyle: "",
      accent: "",
      confirm: firstAction === "none" || firstAction === "inspect" ? false : isDock,
      tilePage: initPage,
      tileCol: !isDock && targetCell ? Math.max(0, Math.min(dims.cols - 1, targetCell.col)) : null,
      tileRow: !isDock && targetCell ? Math.max(0, Math.min(dims.rows - 1, targetCell.row)) : null,
      tileColSpan: 1,
      tileRowSpan: 1,
    };
  }

  store.host.requestUpdate();
  void ensureMdiCatalogLoaded()
    .then(() => {
      if (store.shortcutModal.open) store.host.requestUpdate();
    })
    .catch(() => {});
}

export function saveShortcutModalOp(store: StudioStoreContext): void {
  const modal = store.shortcutModal;
  const isDock = modal.listKey === "dock_items";
  const maxItems = isDock ? MAX_DOCK_ITEMS : MAX_PINNED_ITEMS;
  const current = (isDock ? store.entity.getDockItems() : store.entity.getPinnedItems()).map((it) => ({ ...it }));

  if (modal.editIndex === null && current.length >= maxItems) {
    store.showToast(store.t(isDock ? "shortcuts.max_dock_error" : "shortcuts.max_pinned_error", { max: maxItems }), true);
    return;
  }

  const rawSelectedIcon = modal.icon.trim();
  const rawTypedIcon = modal.iconSearch.trim();
  let cleanIcon = "";
  if (rawSelectedIcon) {
    const candidate = normalizeMdiIconSlug(rawSelectedIcon);
    if (!candidate || !isKnownShortcutIcon(candidate)) {
      store.showToast(store.t("shortcuts.select_supported_icon"), true);
      return;
    }
    cleanIcon = candidate;
  } else if (rawTypedIcon) {
    const candidate = normalizeMdiIconSlug(rawTypedIcon);
    if (!candidate || !isKnownShortcutIcon(candidate)) {
      store.showToast(store.t("shortcuts.pick_matching_icon"), true);
      return;
    }
    cleanIcon = candidate;
  }

  const cleanLabel = sanitizeShortcutLabel(modal.label);
  const badgeStyle = normalizeShortcutBadgeStyle(modal.badgeStyle);
  const accent = normalizeShortcutAccent(modal.accent);

  let built: ShortcutItem;
  if (modal.kind === "route") {
    const routeTok = modal.routeTarget.trim().toLowerCase();
    const spec = ROUTE_SPEC_MAP.get(routeTok);
    if (
      !spec ||
      (!isDock && spec.dockOnly) ||
      (isDock && NATIVE_DOCK_APP_TOKENS.includes(routeTok)) ||
      !isCatalogItemSupported(spec, store.state?.capabilities)
    ) {
      store.showToast(store.t("shortcuts.select_app_or_page"), true);
      return;
    }
    built = { kind: "route", target: routeTok, action: "", label: cleanLabel, icon: cleanIcon, confirm: false, badge_style: badgeStyle, accent };
  } else if (modal.kind === "page") {
    const targetPage = Math.trunc(modal.pageTarget);
    if (isDock || !Number.isInteger(targetPage) || targetPage < 0 || targetPage >= MAX_PINNED_GRID_PAGES) {
      store.showToast(store.t("shortcuts.select_target_page"), true);
      return;
    }
    built = { kind: "page", target: String(targetPage), action: "", label: cleanLabel, icon: cleanIcon, confirm: false, badge_style: badgeStyle, accent };
  } else {
    const entId = modal.entityTarget.trim().toLowerCase();
    const dotIdx = entId.indexOf(".");
    if (dotIdx <= 0) {
      store.showToast(store.t("shortcuts.select_ha_entity"), true);
      return;
    }
    const dom = entId.slice(0, dotIdx);
    const validActs = PROTOCOL_SHORTCUT_DOMAIN_ACTIONS[dom] || [];
    const act = validActs.includes(modal.action) ? modal.action : validActs[0] || "";
    if (!act) {
      store.showToast(store.t("shortcuts.unsupported_domain", { domain: dom }), true);
      return;
    }
    built = {
      kind: "entity",
      target: entId,
      action: act,
      label: cleanLabel,
      icon: cleanIcon,
      confirm: act === "none" || act === "inspect" ? false : Boolean(modal.confirm),
      badge_style: badgeStyle,
      accent,
    };
  }

  if (isDock) {
    const dup = current.some(
      (it, idx) => idx !== modal.editIndex && it.kind === built.kind && it.target === built.target && it.action === built.action,
    );
    if (dup) {
      store.showToast(store.t("shortcuts.duplicate_error"), true);
      return;
    }
    if (modal.editIndex !== null && modal.editIndex >= 0 && modal.editIndex < current.length) current[modal.editIndex] = built;
    else current.push(built);
  } else {
    const dims = resolveDeviceGridDims(store.state?.capabilities);
    const pageTitles = store.entity.getPinnedPageTitles();
    const resolved = resolveTileGridLayout(current, dims.cols, dims.rows);
    const prevBase = computePinnedTotalPages(current, dims.cols, dims.rows, 0, pageTitles);
    const wantCs = Math.max(1, Math.min(dims.cols, Math.trunc(modal.tileColSpan || 1)));
    const wantRs = Math.max(1, Math.min(dims.rows, Math.trunc(modal.tileRowSpan || 1)));
    const wantPage = Math.max(0, Math.min(MAX_PINNED_GRID_PAGES - 1, Math.trunc(modal.tilePage || 0)));
    const excludeIdx = modal.editIndex !== null ? modal.editIndex : -1;

    let placed: { page: number; col: number; row: number } | null = null;
    if (modal.tileCol !== null && modal.tileRow !== null) {
      if (canPlaceTile(resolved, excludeIdx, wantPage, modal.tileCol, modal.tileRow, wantCs, wantRs, dims.cols, dims.rows)) {
        placed = { page: wantPage, col: modal.tileCol, row: modal.tileRow };
      } else {
        const sc = Math.min(modal.tileCol, dims.cols - wantCs);
        const sr = Math.min(modal.tileRow, dims.rows - wantRs);
        if (canPlaceTile(resolved, excludeIdx, wantPage, sc, sr, wantCs, wantRs, dims.cols, dims.rows)) {
          placed = { page: wantPage, col: sc, row: sr };
        }
      }
    }
    if (!placed) placed = findFirstOpenSlot(resolved, wantPage, wantCs, wantRs, dims.cols, dims.rows, excludeIdx);

    built = withExplicitLayout(built, placed.page, placed.col, placed.row, wantCs, wantRs);
    if (modal.editIndex !== null && modal.editIndex >= 0 && modal.editIndex < current.length) current[modal.editIndex] = built;
    else current.push(built);

    store.pinnedActivePage = placed.page;
    const nextBase = computePinnedTotalPages(current, dims.cols, dims.rows, 0, pageTitles);
    if (nextBase > prevBase) store.pinnedExtraPages = Math.max(0, store.pinnedExtraPages - (nextBase - prevBase));
  }

  const reopenPinned = Boolean(store.returnToPinnedModal);
  store.modalError = "";
  store.returnToPinnedModal = false;
  store.pinnedExtraPagesBeforeShortcutModal = null;
  store.shortcutModal = { ...store.shortcutModal, open: false };
  if (reopenPinned) store.appConfigModal = { open: true, app: "pinned" };
  store.entity.stageDeviceSetting(modal.listKey, current);
}
