/**
 * Visual Tile-Grid Page Editor & `<latter-pinned-grid-editor>` (`D-047`, `D-053`, `D-086`, `D-111`).
 */

import { MAX_PINNED_GRID_PAGES, MAX_PINNED_ITEMS, PINNED_PAGE_TITLE_MAX } from "../../constants.js";
import { getMemoizedShortcutEntityMap, ROUTE_SPEC_MAP, shortcutBadgeClass } from "../../domain/shortcuts.js";
import { formatHaEntityState } from "../../i18n/index.js";
import { focusSafe, html, live, nothing, repeat, type TemplateResult } from "../../lib/lit.js";
import { ROUTE_PREVIEW_ICONS, shortcutActionLabel } from "../../mdi-catalog.js";
import { computePinnedTotalPages } from "../../state/shortcuts-ops.js";
import type { StudioStore } from "../../state/store.js";
import { CARD_STYLES } from "../../styles/cards.js";
import { CONTROL_STYLES } from "../../styles/controls.js";
import { DIALOG_STYLES } from "../../styles/dialogs.js";
import { EAGER_DATA_AND_DIALOG_CHROME_STYLES } from "../../styles/eager-styles.js";
import { ISLAND_BASE_STYLES } from "../../styles/island-base.js";
import { SORTABLE_ITEM_STYLES } from "../../styles/sortable-item-styles.js";
import { FORCED_COLORS_STYLES } from "../../styles/tokens.js";
import type { ShortcutItem } from "../../types.js";
import { fmtNumber, parseBoolPref } from "../../utils/format.js";
import {
  canPlaceTile,
  clampInt,
  isCustomHexAccent,
  moveOrSwapTile,
  packLayoutToGrid,
  type ResolvedGridTile,
  type ResolvedTileGridLayout,
  resizeTile,
  resolveDeviceScreenPreview,
  resolveTileGridLayout,
  sanitizePinnedPageTitle,
  shortcutAccentStyle,
} from "../../utils/tile-grid.js";
import { isImeSafeEnter } from "../controls/aria-helpers.js";
import { StudioIslandElement } from "../islands/studio-island-base.js";

interface PinnedGridDragSession {
  mode: "move" | "resize";
  pointerId: number;
  itemIndex: number;
  page: number;
  startX: number;
  startY: number;
  originCol: number;
  originRow: number;
  colSpan: number;
  rowSpan: number;
  grabOffsetCols: number;
  grabOffsetRows: number;
  targetCol: number;
  targetRow: number;
  targetColSpan: number;
  targetRowSpan: number;
  dropTargetPage: number | null;
  valid: boolean;
  active: boolean;
  dragEl: HTMLElement | null;
  canvasRect: DOMRect | null;
  isRtl: boolean;
  pageTabRects: ReadonlyArray<{ page: number; rect: DOMRect }>;
  rafId: number | null;
  pendingDx: number;
  pendingDy: number;
  pendingClientX: number;
  pendingClientY: number;
  onEscapeKey?: ((ev: KeyboardEvent) => void) | null;
}

const DRAG_THRESHOLD_PX = 6;
const activeDragSessions = new WeakMap<StudioStore, PinnedGridDragSession>();
const suppressClickUntil = new WeakMap<StudioStore, number>();
const lastPointerTypeByStore = new WeakMap<StudioStore, string>();

const isRtlElement = (el: Element | null): boolean =>
  Boolean(el) && typeof getComputedStyle === "function" && getComputedStyle(el!).direction === "rtl";
const isCoarseOrNarrowViewport = (): boolean =>
  typeof globalThis.matchMedia === "function" && globalThis.matchMedia("(pointer: coarse), (max-width: 640px)").matches;

export function shouldRequestGridDragUpdate(
  prev: { targetCol: number; targetRow: number; valid: boolean },
  next: { targetCol: number; targetRow: number; valid: boolean },
  justActivated: boolean,
): boolean {
  return justActivated || next.targetCol !== prev.targetCol || next.targetRow !== prev.targetRow || next.valid !== prev.valid;
}

function clearDragSession(store: StudioStore): PinnedGridDragSession | null {
  const session = activeDragSessions.get(store) ?? null;
  if (!session) {
    store.cancelTransientTimer("pinned_grid_drag");
    return null;
  }
  activeDragSessions.delete(store);
  store.cancelTransientTimer("pinned_grid_drag");
  if (session.onEscapeKey && typeof globalThis.removeEventListener === "function") {
    globalThis.removeEventListener("keydown", session.onEscapeKey, true);
  }
  session.onEscapeKey = null;
  if (session.rafId !== null && typeof cancelAnimationFrame === "function") cancelAnimationFrame(session.rafId);
  session.rafId = null;
  const el = session.dragEl;
  if (el) {
    try {
      if (typeof el.hasPointerCapture === "function" && el.hasPointerCapture(session.pointerId)) {
        el.releasePointerCapture(session.pointerId);
      }
    } catch { /* ignore */ }
    if (el.style) {
      el.style.setProperty("--drag-x", "0px");
      el.style.setProperty("--drag-y", "0px");
    }
  }
  session.dragEl = null;
  return session;
}

function beginTileDragSession(
  store: StudioStore,
  mode: "move" | "resize",
  ev: PointerEvent,
  tile: ResolvedGridTile,
  page: number,
  dragEl: HTMLElement,
  canvasEl: HTMLElement | null,
  grabOffsetCols = 0,
  grabOffsetRows = 0,
  pageTabRects: ReadonlyArray<{ page: number; rect: DOMRect }> = [],
): void {
  clearDragSession(store);
  try { dragEl.setPointerCapture(ev.pointerId); } catch { /* headless */ }
  const session: PinnedGridDragSession = {
    mode,
    pointerId: ev.pointerId,
    itemIndex: tile.index,
    page,
    startX: ev.clientX,
    startY: ev.clientY,
    originCol: tile.col,
    originRow: tile.row,
    colSpan: tile.colSpan,
    rowSpan: tile.rowSpan,
    grabOffsetCols,
    grabOffsetRows,
    targetCol: tile.col,
    targetRow: tile.row,
    targetColSpan: tile.colSpan,
    targetRowSpan: tile.rowSpan,
    dropTargetPage: null,
    valid: true,
    active: mode === "resize",
    dragEl,
    canvasRect: canvasEl ? canvasEl.getBoundingClientRect() : null,
    isRtl: isRtlElement(canvasEl),
    pageTabRects,
    rafId: null,
    pendingDx: 0,
    pendingDy: 0,
    pendingClientX: ev.clientX,
    pendingClientY: ev.clientY,
  };
  if (typeof globalThis.addEventListener === "function") {
    const onEscape = (kev: KeyboardEvent): void => {
      if (kev.key !== "Escape" || !activeDragSessions.has(store)) return;
      kev.preventDefault();
      kev.stopPropagation();
      clearDragSession(store);
      store.host.requestUpdate();
    };
    session.onEscapeKey = onEscape;
    globalThis.addEventListener("keydown", onEscape, true);
  }
  activeDragSessions.set(store, session);
  store.registerTransientTimer("pinned_grid_drag", () => clearDragSession(store));
}

function formatPinnedEntityLivePreview(store: StudioStore, entityId: string): string {
  const stObj = store.hass?.states?.[entityId];
  if (!stObj) return "";
  const stLow = String(stObj.state || "").trim().toLowerCase();
  if (!stLow || stLow === "unknown" || stLow === "unavailable") return "";
  const formatted = formatHaEntityState(store.hass, entityId);
  return formatted && formatted !== "—" ? formatted : "";
}

function resolveTilePresentation(
  store: StudioStore,
  item: ShortcutItem,
  shortcutEntityMap: ReadonlyMap<string, { id: string; name: string; icon?: string }>,
  pageTitles: Readonly<Record<string, string>>,
): { displayTitle: string; shortMeta: string; liveValue: string; iconSlug: string } {
  if (item.kind === "route") {
    const spec = ROUTE_SPEC_MAP.get(item.target);
    return {
      displayTitle: item.label || spec?.label || item.target,
      shortMeta: spec?.group || item.target,
      liveValue: "",
      iconSlug: item.icon || ROUTE_PREVIEW_ICONS[item.target] || "mdi:apps",
    };
  }
  if (item.kind === "page") {
    const parsedIdx = Number(item.target);
    const pageNum = Number.isInteger(parsedIdx) && parsedIdx >= 0 ? parsedIdx + 1 : 1;
    const customTitle = Number.isInteger(parsedIdx) && parsedIdx >= 0 ? pageTitles[String(parsedIdx)] || "" : "";
    return {
      displayTitle: item.label || customTitle || store.t("dialogs.pinned_page_slot", { page: pageNum }),
      shortMeta: customTitle
        ? store.t("dialogs.sc_page_jump_titled_meta", { page: pageNum, title: customTitle })
        : store.t("dialogs.sc_page_jump_meta", { page: pageNum }),
      liveValue: "",
      iconSlug: item.icon || "mdi:folder-open",
    };
  }
  const ent = shortcutEntityMap.get(item.target);
  const actLbl = shortcutActionLabel(item.target.split(".", 1)[0] || "", item.action, (k) => store.t(k));
  const liveValue = formatPinnedEntityLivePreview(store, item.target);
  return { displayTitle: item.label || ent?.name || item.target, shortMeta: liveValue || actLbl, liveValue, iconSlug: item.icon || ent?.icon || "mdi:flash" };
}

function tileVisualClass(tile: ResolvedGridTile): string {
  const classes = ["pinned-grid-tile"];
  if (tile.colSpan >= 2 && tile.rowSpan >= 2) classes.push("tile-layout-hero");
  else if (tile.colSpan >= 2 && tile.rowSpan === 1) classes.push("tile-layout-wide");
  if (tile.item.badge_style === "inverted") classes.push("tile-inverted");
  if (tile.item.accent) classes.push(isCustomHexAccent(tile.item.accent) ? "tile-accent-custom" : `tile-accent-${tile.item.accent}`);
  return classes.join(" ");
}

function pointerCellFromSnapshot(
  clientX: number,
  clientY: number,
  rect: DOMRect | null,
  isRtl: boolean,
  cols: number,
  rows: number,
): { col: number; row: number } {
  if (!rect || rect.width <= 0 || rect.height <= 0) return { col: 0, row: 0 };
  const relX = isRtl ? (rect.right - clientX) / rect.width : (clientX - rect.left) / rect.width;
  const relY = (clientY - rect.top) / rect.height;
  return { col: clampInt(Math.floor(relX * cols), 0, cols - 1), row: clampInt(Math.floor(relY * rows), 0, rows - 1) };
}

function snapshotPageTabRects(editorEl: HTMLElement | null): Array<{ page: number; rect: DOMRect }> {
  if (!editorEl) return [];
  const out: Array<{ page: number; rect: DOMRect }> = [];
  for (const tabEl of editorEl.querySelectorAll(".pinned-page-tab[data-pinned-page-index]")) {
    const idx = Number(tabEl.getAttribute("data-pinned-page-index"));
    if (Number.isInteger(idx) && idx >= 0) out.push({ page: idx, rect: tabEl.getBoundingClientRect() });
  }
  return out;
}

function restoreTileFocus(rootEl: HTMLElement, tileKey: string): void {
  const root = typeof rootEl.getRootNode === "function" ? (rootEl.getRootNode() as Document | ShadowRoot) : document;
  if (typeof requestAnimationFrame !== "function") return;
  requestAnimationFrame(() => {
    if (!root || typeof root.querySelector !== "function") return;
    (root.querySelector(`[data-pinned-tile-key="${CSS.escape(tileKey)}"]`) as HTMLElement | null)?.focus({ preventScroll: true });
  });
}

export function renderPinnedGridEditor(store: StudioStore): TemplateResult {
  const data = store.state;
  const canWrite = store.can("devices.write");
  const preview = resolveDeviceScreenPreview(data?.capabilities);
  const { cols, rows, isRound } = preview;
  const showHomeBar = parseBoolPref(store.entity.getPref("home_screen_enabled")?.value ?? data?.config?.home_screen_enabled, true);

  const pinnedItems = store.entity.getPinnedItems();
  const pageTitles = store.entity.getPinnedPageTitles();
  const resolved: ResolvedTileGridLayout = resolveTileGridLayout(pinnedItems, cols, rows);
  const totalPages = computePinnedTotalPages(pinnedItems, cols, rows, store.pinnedExtraPages, pageTitles);
  const activePage = clampInt(store.pinnedActivePage, 0, totalPages - 1);
  if (activePage !== store.pinnedActivePage) store.pinnedActivePage = activePage;

  const tilesOnPage = resolved.tiles.filter((t) => t.page === activePage);
  const occupiedCells = new Set<number>();
  for (const t of tilesOnPage) {
    for (let r = t.row; r < t.row + t.rowSpan; r += 1) {
      for (let c = t.col; c < t.col + t.colSpan; c += 1) occupiedCells.add(r * cols + c);
    }
  }

  const currentTitle = pageTitles[String(activePage)] || "";
  const pageLabelOf = (p: number): string => pageTitles[String(p)] || store.t("dialogs.pinned_page_slot", { page: p + 1 });
  const activePageLabel = pageLabelOf(activePage);
  const shortcutEntityMap = getMemoizedShortcutEntityMap(data?.catalog?.shortcut_entities);
  const dragSession = activeDragSessions.get(store) ?? null;
  const activeGhost = dragSession && dragSession.active && dragSession.page === activePage && dragSession.dropTargetPage === null ? dragSession : null;

  const otherDisplays = (data?.system_devices || []).filter((d) => d.kind === "device" && d.subentry_id !== store.activeSubentryId);
  const defaultCopySource = otherDisplays.find((d) => d.pinned_count === undefined || d.pinned_count > 0)?.subentry_id || otherDisplays[0]?.subentry_id || "";
  const selectedCopySource = otherDisplays.some((d) => d.subentry_id === store.pinnedCopySourceSubentryId)
    ? store.pinnedCopySourceSubentryId
    : defaultCopySource;
  const selectedCopyDevice = otherDisplays.find((d) => d.subentry_id === selectedCopySource);
  const selectedCopySourceEmpty = typeof selectedCopyDevice?.pinned_count === "number" && selectedCopyDevice.pinned_count === 0;
  const selectedTile = store.pinnedSelectedIndex !== null ? tilesOnPage.find((t) => t.index === store.pinnedSelectedIndex) ?? null : null;

  const keyCounts = new Map<string, number>();
  const pinnedItemKeys = pinnedItems.map((it) => {
    const base = `${it.kind}|${it.target}|${it.action}`;
    const occ = (keyCounts.get(base) || 0) + 1;
    keyCounts.set(base, occ);
    return occ === 1 ? base : `${base}#${occ}`;
  });

  const requestCopyFromDevice = (sourceId: string): void => {
    if (!canWrite) return;
    const sourceDev = otherDisplays.find((d) => d.subentry_id === sourceId);
    if (!sourceDev || (typeof sourceDev.pinned_count === "number" && sourceDev.pinned_count === 0)) return;
    if (pinnedItems.length === 0) {
      void store.entity.copyPinnedFromDevice(sourceId);
      return;
    }
    store.openConfirm({
      kind: "copy_pinned_from_device",
      title: store.t("confirm.copy_pinned.title", { device: sourceDev.title }),
      consequence:
        pinnedItems.length === 1
          ? store.t("confirm.copy_pinned.body_one", { device: sourceDev.title })
          : store.t("confirm.copy_pinned.body_many", { device: sourceDev.title, count: fmtNumber(pinnedItems.length, store.hass, 0) }),
      confirmLabel: store.t("confirm.copy_pinned.confirm"),
      danger: true,
      onConfirm: async () => { await store.entity.copyPinnedFromDevice(sourceId); },
    });
  };

  const selectPage = (nextPage: number, focusTabEl?: HTMLElement | null): void => {
    clearDragSession(store);
    store.pinnedSelectedIndex = null;
    store.pinnedActivePage = clampInt(nextPage, 0, totalPages - 1);
    store.host.requestUpdate();
    if (focusTabEl) requestAnimationFrame(() => focusTabEl.focus());
  };

  const commitPageTitle = (inputEl: HTMLInputElement): void => {
    if (!canWrite) return;
    const clean = sanitizePinnedPageTitle(inputEl.value);
    inputEl.value = clean;
    if (clean === (pageTitles[String(activePage)] || "")) return;
    const nextTitles = { ...pageTitles };
    if (clean) nextTitles[String(activePage)] = clean;
    else delete nextTitles[String(activePage)];
    store.entity.savePinnedPageTitles(nextTitles);
  };

  const requestDeleteActivePage = (): void => {
    if (!canWrite || totalPages <= 1) return;
    const countOnPage = tilesOnPage.length;
    if (countOnPage === 0) {
      store.entity.deletePinnedPage(activePage);
      return;
    }
    store.openConfirm({
      kind: "delete_pinned_page",
      title: store.t("confirm.delete_pinned_page.title", { page: activePageLabel }),
      consequence:
        countOnPage === 1
          ? store.t("confirm.delete_pinned_page.body_one")
          : store.t("confirm.delete_pinned_page.body_many", { count: fmtNumber(countOnPage, store.hass, 0) }),
      confirmLabel: store.t("confirm.delete_pinned_page.confirm"),
      danger: true,
      onConfirm: () => store.entity.deletePinnedPage(activePage),
    });
  };

  const removeTile = (tileIdx: number, title: string): void => {
    if (!canWrite) return;
    clearDragSession(store);
    if (store.pinnedSelectedIndex === tileIdx) store.pinnedSelectedIndex = null;
    else if (store.pinnedSelectedIndex !== null && store.pinnedSelectedIndex > tileIdx) store.pinnedSelectedIndex -= 1;
    store.entity.savePinnedGridState(packLayoutToGrid(pinnedItems, cols, rows).filter((_, i) => i !== tileIdx));
    store.announcePolite(store.t("dialogs.pinned_removed_status", { item: title }));
  };

  const onTilePointerDown = (ev: PointerEvent, tile: ResolvedGridTile): void => {
    if (!canWrite || ev.button !== 0 || (ev.target as HTMLElement | null)?.closest("button, .pinned-tile-resize-handle")) return;
    const tileEl = ev.currentTarget as HTMLElement;
    const canvasEl = tileEl.closest(".pinned-grid-canvas") as HTMLElement | null;
    if (!canvasEl) return;
    lastPointerTypeByStore.set(store, ev.pointerType || "mouse");
    const pCell = pointerCellFromSnapshot(ev.clientX, ev.clientY, canvasEl.getBoundingClientRect(), isRtlElement(canvasEl), cols, rows);
    beginTileDragSession(
      store,
      "move",
      ev,
      tile,
      activePage,
      tileEl,
      canvasEl,
      clampInt(pCell.col - tile.col, 0, tile.colSpan - 1),
      clampInt(pCell.row - tile.row, 0, tile.rowSpan - 1),
      snapshotPageTabRects(tileEl.closest(".pinned-grid-editor") as HTMLElement | null),
    );
  };

  const evaluateMoveDragFrame = (session: PinnedGridDragSession, justActivated: boolean): void => {
    if (!session.active) return;
    if (session.dragEl?.style) {
      session.dragEl.style.setProperty("--drag-x", `${session.pendingDx}px`);
      session.dragEl.style.setProperty("--drag-y", `${session.pendingDy}px`);
    }
    let nextDropTargetPage: number | null = null;
    for (const tab of session.pageTabRects) {
      const r = tab.rect;
      if (session.pendingClientX >= r.left && session.pendingClientX <= r.right && session.pendingClientY >= r.top && session.pendingClientY <= r.bottom) {
        if (tab.page !== session.page) nextDropTargetPage = tab.page;
        break;
      }
    }
    if (nextDropTargetPage !== session.dropTargetPage) {
      session.dropTargetPage = nextDropTargetPage;
      store.host.requestUpdate();
    }
    if (nextDropTargetPage !== null) return;

    const pCell = pointerCellFromSnapshot(session.pendingClientX, session.pendingClientY, session.canvasRect, session.isRtl, cols, rows);
    const nextCol = clampInt(pCell.col - session.grabOffsetCols, 0, cols - session.colSpan);
    const nextRow = clampInt(pCell.row - session.grabOffsetRows, 0, rows - session.rowSpan);
    if (!justActivated && nextCol === session.targetCol && nextRow === session.targetRow) return;

    const nextValid =
      (nextCol === session.originCol && nextRow === session.originRow) ||
      moveOrSwapTile(pinnedItems, resolved, session.itemIndex, session.page, nextCol, nextRow, cols, rows) !== null;
    if (shouldRequestGridDragUpdate(session, { targetCol: nextCol, targetRow: nextRow, valid: nextValid }, justActivated)) {
      session.targetCol = nextCol;
      session.targetRow = nextRow;
      session.valid = nextValid;
      store.host.requestUpdate();
    }
  };

  const onTilePointerMove = (ev: PointerEvent): void => {
    const session = activeDragSessions.get(store);
    if (!session || session.mode !== "move" || session.pointerId !== ev.pointerId) return;
    let justActivated = false;
    if (!session.active) {
      if (Math.hypot(ev.clientX - session.startX, ev.clientY - session.startY) < DRAG_THRESHOLD_PX) return;
      session.active = true;
      justActivated = true;
    }
    session.dragEl = ev.currentTarget as HTMLElement;
    session.pendingDx = ev.clientX - session.startX;
    session.pendingDy = ev.clientY - session.startY;
    session.pendingClientX = ev.clientX;
    session.pendingClientY = ev.clientY;
    if (justActivated) {
      if (session.rafId !== null && typeof cancelAnimationFrame === "function") {
        cancelAnimationFrame(session.rafId);
        session.rafId = null;
      }
      evaluateMoveDragFrame(session, true);
      return;
    }
    if (session.rafId === null) {
      const applyFrame = (): void => {
        session.rafId = null;
        evaluateMoveDragFrame(session, false);
      };
      if (typeof requestAnimationFrame === "function") session.rafId = requestAnimationFrame(applyFrame);
      else applyFrame();
    }
  };

  const finishMovePointer = (ev: PointerEvent, cancelled: boolean, displayTitle: string): void => {
    const existing = activeDragSessions.get(store);
    if (!existing || existing.mode !== "move" || existing.pointerId !== ev.pointerId) return;
    const session = clearDragSession(store);
    if (!session || !session.active) return;
    suppressClickUntil.set(store, Date.now() + 250);
    if (!cancelled && session.dropTargetPage !== null && session.dropTargetPage !== session.page) {
      const landedPage = store.entity.movePinnedTileToPage(session.itemIndex, session.dropTargetPage);
      if (landedPage !== null) {
        store.announcePolite(store.t("dialogs.pinned_moved_page_status", { item: displayTitle, page: pageLabelOf(landedPage) }));
      }
      return;
    }
    if (!cancelled && session.valid && (session.targetCol !== session.originCol || session.targetRow !== session.originRow)) {
      const nextItems = moveOrSwapTile(pinnedItems, resolved, session.itemIndex, session.page, session.targetCol, session.targetRow, cols, rows);
      if (nextItems) {
        store.entity.savePinnedGridState(nextItems);
        store.announcePolite(store.t("dialogs.pinned_moved_status", { item: displayTitle, row: session.targetRow + 1, col: session.targetCol + 1 }));
        return;
      }
    }
    store.host.requestUpdate();
  };

  const onResizePointerDown = (ev: PointerEvent, tile: ResolvedGridTile): void => {
    if (!canWrite || ev.button !== 0) return;
    ev.stopPropagation();
    ev.preventDefault();
    const handleEl = ev.currentTarget as HTMLElement;
    beginTileDragSession(store, "resize", ev, tile, activePage, handleEl, handleEl.closest(".pinned-grid-canvas") as HTMLElement | null);
    store.host.requestUpdate();
  };

  const evaluateResizeDragFrame = (session: PinnedGridDragSession): void => {
    if (!session.active) return;
    const pCell = pointerCellFromSnapshot(session.pendingClientX, session.pendingClientY, session.canvasRect, session.isRtl, cols, rows);
    const nextCs = clampInt(pCell.col - session.originCol + 1, 1, cols - session.originCol);
    const nextRs = clampInt(pCell.row - session.originRow + 1, 1, rows - session.originRow);
    if (nextCs === session.targetColSpan && nextRs === session.targetRowSpan) return;
    const nextValid =
      (nextCs === session.colSpan && nextRs === session.rowSpan) ||
      canPlaceTile(resolved, session.itemIndex, session.page, session.originCol, session.originRow, nextCs, nextRs, cols, rows);
    if (nextCs !== session.targetColSpan || nextRs !== session.targetRowSpan || nextValid !== session.valid) {
      session.targetColSpan = nextCs;
      session.targetRowSpan = nextRs;
      session.valid = nextValid;
      store.host.requestUpdate();
    }
  };

  const onResizePointerMove = (ev: PointerEvent): void => {
    const session = activeDragSessions.get(store);
    if (!session || session.mode !== "resize" || session.pointerId !== ev.pointerId) return;
    session.pendingClientX = ev.clientX;
    session.pendingClientY = ev.clientY;
    if (session.rafId === null) {
      const applyFrame = (): void => {
        session.rafId = null;
        evaluateResizeDragFrame(session);
      };
      if (typeof requestAnimationFrame === "function") session.rafId = requestAnimationFrame(applyFrame);
      else applyFrame();
    }
  };

  const finishResizePointer = (ev: PointerEvent, cancelled: boolean, displayTitle: string): void => {
    const existing = activeDragSessions.get(store);
    if (!existing || existing.mode !== "resize" || existing.pointerId !== ev.pointerId) return;
    const session = clearDragSession(store);
    if (!session) return;
    suppressClickUntil.set(store, Date.now() + 250);
    if (!cancelled && session.valid && (session.targetColSpan !== session.colSpan || session.targetRowSpan !== session.rowSpan)) {
      const nextItems = resizeTile(pinnedItems, resolved, session.itemIndex, session.targetColSpan, session.targetRowSpan, cols, rows);
      if (nextItems) {
        store.entity.savePinnedGridState(nextItems);
        store.announcePolite(store.t("dialogs.pinned_resized_status", { item: displayTitle, colSpan: session.targetColSpan, rowSpan: session.targetRowSpan }));
        return;
      }
    }
    store.host.requestUpdate();
  };

  const applyTileResizeDelta = (el: HTMLElement, tile: ResolvedGridTile, tileKey: string, displayTitle: string, dCol: number, dRow: number): void => {
    if (!canWrite) return;
    const nextCs = clampInt(tile.colSpan + dCol, 1, cols);
    const nextRs = clampInt(tile.rowSpan + dRow, 1, rows);
    if (nextCs === tile.colSpan && nextRs === tile.rowSpan) return;
    const nextItems = resizeTile(pinnedItems, resolved, tile.index, nextCs, nextRs, cols, rows);
    if (!nextItems) return;
    store.entity.savePinnedGridState(nextItems);
    store.announcePolite(store.t("dialogs.pinned_resized_status", { item: displayTitle, colSpan: nextCs, rowSpan: nextRs }));
    restoreTileFocus(el, tileKey);
  };

  const arrowDelta = (ev: KeyboardEvent, el: Element): { dCol: number; dRow: number } | null => {
    if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown" && ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return null;
    const s = isRtlElement(el) ? -1 : 1;
    return { dCol: ev.key === "ArrowRight" ? s : ev.key === "ArrowLeft" ? -s : 0, dRow: ev.key === "ArrowDown" ? 1 : ev.key === "ArrowUp" ? -1 : 0 };
  };

  const onTileKeyDown = (ev: KeyboardEvent, tile: ResolvedGridTile, tileKey: string, displayTitle: string): void => {
    const tileEl = ev.currentTarget as HTMLElement;
    if (ev.target !== tileEl) return;
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      store.entity.openShortcutModal("pinned_items", tile.index);
      return;
    }
    if (ev.key === "Delete" || ev.key === "Backspace") {
      if (!canWrite) return;
      ev.preventDefault();
      removeTile(tile.index, displayTitle);
      return;
    }
    const delta = arrowDelta(ev, tileEl);
    if (!delta || !canWrite) return;
    ev.preventDefault();
    if (ev.shiftKey) {
      applyTileResizeDelta(tileEl, tile, tileKey, displayTitle, delta.dCol, delta.dRow);
      return;
    }
    const nextCol = clampInt(tile.col + delta.dCol, 0, cols - tile.colSpan);
    const nextRow = clampInt(tile.row + delta.dRow, 0, rows - tile.rowSpan);
    if (nextCol === tile.col && nextRow === tile.row) return;
    const nextItems = moveOrSwapTile(pinnedItems, resolved, tile.index, tile.page, nextCol, nextRow, cols, rows);
    if (!nextItems) return;
    store.entity.savePinnedGridState(nextItems);
    store.announcePolite(store.t("dialogs.pinned_moved_status", { item: displayTitle, row: nextRow + 1, col: nextCol + 1 }));
    restoreTileFocus(tileEl, tileKey);
  };

  const pageIndices = Array.from({ length: totalPages }, (_, i) => i);
  const allCells: Array<{ col: number; row: number }> = [];
  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) allCells.push({ col: c, row: r });
  }

  return html`<div class="pinned-grid-editor">
    <p class="row-description">${store.t("dialogs.pinned_desc")}</p>
    <div class="pinned-page-bar">
      <div role="tablist" aria-label=${store.t("dialogs.pinned_pages_aria")} class="pinned-page-tabs">
        ${pageIndices.map((pIdx) => {
          const isSelected = pIdx === activePage;
          const isDropTarget = Boolean(dragSession && dragSession.active && dragSession.mode === "move" && dragSession.dropTargetPage === pIdx);
          return html`<button
            type="button"
            id=${`pinned-page-tab-${pIdx}`}
            data-pinned-page-index=${String(pIdx)}
            role="tab"
            aria-selected=${isSelected ? "true" : "false"}
            aria-controls="pinned-grid-tabpanel"
            tabindex=${isSelected ? "0" : "-1"}
            @click=${() => selectPage(pIdx)}
            @keydown=${(ev: KeyboardEvent) => {
              if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight" && ev.key !== "Home" && ev.key !== "End") return;
              ev.preventDefault();
              const tablist = (ev.currentTarget as HTMLElement).parentElement;
              const isRtl = isRtlElement(tablist);
              const movePrev = (!isRtl && ev.key === "ArrowLeft") || (isRtl && ev.key === "ArrowRight");
              const nextP = ev.key === "Home" ? 0 : ev.key === "End" ? totalPages - 1 : movePrev ? (pIdx - 1 + totalPages) % totalPages : (pIdx + 1) % totalPages;
              selectPage(nextP, tablist?.querySelector(`#pinned-page-tab-${nextP}`) as HTMLElement | null);
            }}
            class="pinned-page-tab ${isSelected ? "active" : ""}${isDropTarget ? " drop-target" : ""}"
          >${pageLabelOf(pIdx)}</button>`;
        })}
      </div>
      <div class="pinned-page-bar-end">
        <button type="button" id="btn-pinned-add-page" ?disabled=${!canWrite || totalPages >= MAX_PINNED_GRID_PAGES} @click=${() => { if (!canWrite || totalPages >= MAX_PINNED_GRID_PAGES) return; clearDragSession(store); store.pinnedSelectedIndex = null; store.pinnedExtraPages = Math.max(0, store.pinnedExtraPages) + 1; store.pinnedActivePage = totalPages; store.host.requestUpdate(); }} class="btn btn-secondary btn-compact">${store.t("dialogs.pinned_add_page")}</button>
        <span class="chip pinned-grid-dims-chip">${store.t("dialogs.pinned_grid_dims", { cols, rows })}</span>
      </div>
    </div>

    <div id="pinned-grid-tabpanel" role="tabpanel" aria-labelledby=${`pinned-page-tab-${activePage}`}>
      <div class="pinned-page-controls">
        <div class="stacked-field pinned-page-title-field">
          <label for="pinned-page-title-input">${store.t("dialogs.pinned_page_title_label")}</label>
          <input type="text" id="pinned-page-title-input" maxlength=${String(PINNED_PAGE_TITLE_MAX)} placeholder=${store.t("dialogs.pinned_page_title_placeholder")} ?disabled=${!canWrite} .value=${focusSafe(currentTitle)} @change=${(ev: Event) => commitPageTitle(ev.currentTarget as HTMLInputElement)} @keydown=${(ev: KeyboardEvent) => { if (isImeSafeEnter(ev)) { ev.preventDefault(); commitPageTitle(ev.currentTarget as HTMLInputElement); } }} />
        </div>
        ${totalPages > 1
          ? html`<div class="pinned-page-order-btns" role="group" aria-label=${store.t("dialogs.pinned_reorder_page_aria")}>
                <button type="button" id="btn-pinned-move-page-prev" ?disabled=${!canWrite || activePage <= 0} aria-label=${store.t("dialogs.pinned_move_page_prev")} title=${store.t("dialogs.pinned_move_page_prev")} @click=${() => { if (!canWrite || activePage <= 0) return; store.entity.reorderPinnedPage(activePage, activePage - 1); store.announcePolite(store.t("dialogs.pinned_page_moved_status", { page: activePageLabel, position: activePage })); }} class="btn btn-secondary btn-compact"><ha-icon .icon=${"mdi:chevron-left"} aria-hidden="true"></ha-icon></button>
                <button type="button" id="btn-pinned-move-page-next" ?disabled=${!canWrite || activePage >= totalPages - 1} aria-label=${store.t("dialogs.pinned_move_page_next")} title=${store.t("dialogs.pinned_move_page_next")} @click=${() => { if (!canWrite || activePage >= totalPages - 1) return; store.entity.reorderPinnedPage(activePage, activePage + 1); store.announcePolite(store.t("dialogs.pinned_page_moved_status", { page: activePageLabel, position: activePage + 2 })); }} class="btn btn-secondary btn-compact"><ha-icon .icon=${"mdi:chevron-right"} aria-hidden="true"></ha-icon></button>
              </div>
              <button type="button" id="btn-pinned-delete-page" ?disabled=${!canWrite} @click=${requestDeleteActivePage} class="btn btn-danger btn-compact">${store.t("dialogs.pinned_delete_page")}</button>`
          : nothing}
      </div>

      ${resolved.hasReflow
        ? html`<div id="pinned-reflow-banner" role="status" class="alert alert-info pinned-reflow-banner">
            <div class="alert-body"><span>${store.t("dialogs.pinned_reflow_notice", { cols, rows })}</span></div>
            <button type="button" id="btn-pinned-pack-grid" ?disabled=${!canWrite} @click=${() => { store.entity.savePinnedGridState(packLayoutToGrid(pinnedItems, cols, rows)); store.announcePolite(store.t("dialogs.pinned_packed_status")); }} class="btn btn-secondary btn-compact">${store.t("dialogs.pinned_pack_to_grid")}</button>
          </div>`
        : nothing}

      <div class="pinned-device-stage">
        <div
          id="pinned-device-screen"
          style="--screen-w: ${preview.screenW}; --screen-h: ${preview.screenH}; --screen-frame-w: ${preview.frameMaxWidthPx}px; --screen-radius: ${preview.borderRadiusCss}; --screen-hdr-top: ${preview.headerTopPercent}%; --screen-home-bot: ${preview.homeBarBottomPercent}%; --grid-inset-x: ${preview.insetXPercent}%; --grid-inset-top: ${preview.insetTopPercent}%; --grid-inset-bot: ${preview.insetBottomPercent}%;"
          class="pinned-device-screen ${isRound ? "is-round" : ""}"
        >
          <div class="pinned-screen-chrome-header" aria-hidden="true">
            <span class="pinned-screen-title">${currentTitle || store.t("dialogs.pinned_page_title_placeholder")}</span>
            ${totalPages > 1
              ? html`<div class="pinned-screen-pips">${pageIndices.map((pIdx) => html`<span class="pinned-screen-pip ${pIdx === activePage ? "active" : ""}"></span>`)}</div>`
              : nothing}
          </div>

          <div id="pinned-grid-canvas" role="region" aria-label=${store.t("dialogs.pinned_grid_aria", { page: activePageLabel })} style="--grid-cols: ${cols}; --grid-rows: ${rows};" class="pinned-grid-canvas ${isRound ? "is-round" : ""}">
            ${allCells.map((cell) => html`<div aria-hidden="true" style="--grid-col: ${cell.col + 1}; --grid-row: ${cell.row + 1};" class="pinned-grid-slot-guide"></div>`)}
            ${allCells.map((cell) =>
              occupiedCells.has(cell.row * cols + cell.col)
                ? nothing
                : html`<button type="button" ?disabled=${!canWrite || pinnedItems.length >= MAX_PINNED_ITEMS} data-grid-cell="${cell.col},${cell.row}" aria-label=${store.t("dialogs.pinned_add_cell_aria", { row: cell.row + 1, col: cell.col + 1 })} style="--grid-col: ${cell.col + 1}; --grid-row: ${cell.row + 1};" @click=${() => store.entity.openShortcutModal("pinned_items", null, { page: activePage, col: cell.col, row: cell.row })} class="pinned-grid-empty-cell"><ha-icon .icon=${"mdi:plus"} aria-hidden="true"></ha-icon></button>`,
            )}

            ${repeat(
              tilesOnPage,
              (tile) => pinnedItemKeys[tile.index] ?? `${tile.item.kind}|${tile.item.target}|${tile.item.action}#${tile.index}`,
              (tile) => {
                const tileKey = pinnedItemKeys[tile.index] ?? `${tile.item.kind}|${tile.item.target}|${tile.item.action}#${tile.index}`;
                const info = resolveTilePresentation(store, tile.item, shortcutEntityMap, pageTitles);
                const isBeingDragged = Boolean(dragSession && dragSession.active && dragSession.page === activePage && dragSession.itemIndex === tile.index);
                const isSelected = store.pinnedSelectedIndex === tile.index;
                const showSpan = tile.colSpan > 1 || tile.rowSpan > 1;
                const isWideLayout = tile.colSpan >= 2 && tile.rowSpan === 1;
                const customAccentCss = shortcutAccentStyle(tile.item.accent);
                return html`<div
                  role="group"
                  aria-roledescription="pinned tile"
                  tabindex="0"
                  aria-label=${store.t("dialogs.pinned_tile_aria", { title: info.displayTitle, row: tile.row + 1, col: tile.col + 1, colSpan: tile.colSpan, rowSpan: tile.rowSpan })}
                  data-pinned-tile-key=${tileKey}
                  data-pinned-tile-index=${String(tile.index)}
                  style="--grid-col: ${tile.col + 1}; --grid-row: ${tile.row + 1}; --grid-w: ${tile.colSpan}; --grid-h: ${tile.rowSpan}; ${customAccentCss}"
                  @pointerdown=${(ev: PointerEvent) => onTilePointerDown(ev, tile)}
                  @pointermove=${onTilePointerMove}
                  @pointerup=${(ev: PointerEvent) => finishMovePointer(ev, false, info.displayTitle)}
                  @pointercancel=${(ev: PointerEvent) => finishMovePointer(ev, true, info.displayTitle)}
                  @lostpointercapture=${(ev: PointerEvent) => finishMovePointer(ev, true, info.displayTitle)}
                  @click=${(ev: MouseEvent) => {
                    if ((ev.target as HTMLElement | null)?.closest("button, .pinned-tile-resize-handle")) return;
                    if (Date.now() < (suppressClickUntil.get(store) ?? 0)) return;
                    if (isCoarseOrNarrowViewport() || lastPointerTypeByStore.get(store) === "touch") {
                      store.pinnedSelectedIndex = tile.index;
                      store.host.requestUpdate();
                      return;
                    }
                    store.entity.openShortcutModal("pinned_items", tile.index);
                  }}
                  @keydown=${(ev: KeyboardEvent) => onTileKeyDown(ev, tile, tileKey, info.displayTitle)}
                  class="${tileVisualClass(tile)}${isBeingDragged ? " is-dragging" : ""}${isSelected ? " is-selected" : ""}"
                >
                  <div class="pinned-tile-top-bar">
                    <div class="pinned-tile-meta-badges">
                      ${showSpan ? html`<span class="pinned-tile-span-badge">${tile.colSpan}×${tile.rowSpan}</span>` : nothing}
                      ${tile.item.confirm
                        ? html`<span title=${store.t("dialogs.pinned_confirm_badge_title")} class="pinned-tile-confirm-badge"><ha-icon .icon=${"mdi:shield-check"} aria-hidden="true"></ha-icon><span class="sr-only">${store.t("dialogs.pinned_confirm_required")}</span></span>`
                        : nothing}
                    </div>
                    <div class="pinned-tile-actions">
                      <button type="button" aria-label=${store.t("action.edit_item", { item: info.displayTitle })} @click=${(ev: Event) => { ev.stopPropagation(); store.entity.openShortcutModal("pinned_items", tile.index); }} class="pinned-tile-action-btn"><ha-icon .icon=${"mdi:pencil"} aria-hidden="true"></ha-icon></button>
                      <button type="button" ?disabled=${!canWrite || pinnedItems.length >= MAX_PINNED_ITEMS} aria-label=${store.t("action.duplicate_item", { item: info.displayTitle })} title=${store.t("action.duplicate_item", { item: info.displayTitle })} @click=${(ev: Event) => { ev.stopPropagation(); store.entity.duplicatePinnedTile(tile.index); store.announcePolite(store.t("dialogs.pinned_duplicated_status", { item: info.displayTitle })); }} class="pinned-tile-action-btn"><ha-icon .icon=${"mdi:content-copy"} aria-hidden="true"></ha-icon></button>
                      <button type="button" ?disabled=${!canWrite} aria-label=${store.t("action.remove_item", { item: info.displayTitle })} @click=${(ev: Event) => { ev.stopPropagation(); removeTile(tile.index, info.displayTitle); }} class="pinned-tile-action-btn danger"><ha-icon .icon=${"mdi:delete-outline"} aria-hidden="true"></ha-icon></button>
                    </div>
                  </div>

                  <div class="pinned-tile-content">
                    <span class=${shortcutBadgeClass(tile.item.badge_style, tile.item.accent)} style=${customAccentCss || nothing} aria-hidden="true">
                      <ha-icon .icon=${info.iconSlug} aria-hidden="true"></ha-icon>
                    </span>
                    ${isWideLayout
                      ? html`<span class="pinned-tile-text-stack"><span class="pinned-tile-label">${info.displayTitle}</span><span class="pinned-tile-sub">${info.shortMeta}</span></span>`
                      : html`<span class="pinned-tile-label">${info.displayTitle}</span>${showSpan || info.liveValue || tile.item.kind === "page" ? html`<span class="pinned-tile-sub">${info.shortMeta}</span>` : nothing}`}
                  </div>

                  <button
                    type="button"
                    ?disabled=${!canWrite}
                    aria-label=${store.t("dialogs.pinned_resize_tile")}
                    title=${store.t("dialogs.pinned_resize_tile")}
                    @pointerdown=${(ev: PointerEvent) => onResizePointerDown(ev, tile)}
                    @pointermove=${onResizePointerMove}
                    @pointerup=${(ev: PointerEvent) => finishResizePointer(ev, false, info.displayTitle)}
                    @pointercancel=${(ev: PointerEvent) => finishResizePointer(ev, true, info.displayTitle)}
                    @lostpointercapture=${(ev: PointerEvent) => finishResizePointer(ev, true, info.displayTitle)}
                    @click=${(ev: Event) => ev.stopPropagation()}
                    @keydown=${(ev: KeyboardEvent) => {
                      const handleEl = ev.currentTarget as HTMLElement;
                      const delta = arrowDelta(ev, handleEl);
                      if (!delta) return;
                      ev.preventDefault();
                      ev.stopPropagation();
                      applyTileResizeDelta(handleEl, tile, tileKey, info.displayTitle, delta.dCol, delta.dRow);
                    }}
                    class="pinned-tile-resize-handle"
                  ></button>
                </div>`;
              },
            )}

            ${activeGhost
              ? html`<div aria-hidden="true" style="--grid-col: ${activeGhost.targetCol + 1}; --grid-row: ${activeGhost.targetRow + 1}; --grid-w: ${activeGhost.targetColSpan}; --grid-h: ${activeGhost.targetRowSpan};" class="pinned-grid-ghost ${activeGhost.valid ? "valid" : "invalid"}"></div>`
              : nothing}
          </div>

          ${showHomeBar ? html`<div class="pinned-screen-home-bar" aria-hidden="true"></div>` : nothing}
        </div>

        ${preview.hasKnownDimensions
          ? html`<span class="pinned-screen-caption">${store.t(isRound ? "dialogs.pinned_screen_dims_round" : "dialogs.pinned_screen_dims", { width: fmtNumber(preview.screenW, store.hass, 0), height: fmtNumber(preview.screenH, store.hass, 0) })}</span>`
          : nothing}

        ${selectedTile !== null
          ? (() => {
              const selInfo = resolveTilePresentation(store, selectedTile.item, shortcutEntityMap, pageTitles);
              return html`<div id="pinned-selection-toolbar" role="toolbar" aria-label=${store.t("dialogs.pinned_toolbar_aria")} class="pinned-selection-toolbar">
                <span class="pinned-selection-summary">${store.t("dialogs.pinned_toolbar_selected", { item: selInfo.displayTitle })}</span>
                <div class="pinned-selection-actions">
                  <button type="button" id="btn-pinned-toolbar-edit" @click=${() => store.entity.openShortcutModal("pinned_items", selectedTile.index)} class="btn btn-secondary btn-compact">${store.t("action.edit")}</button>
                  <button type="button" id="btn-pinned-toolbar-duplicate" ?disabled=${!canWrite || pinnedItems.length >= MAX_PINNED_ITEMS} @click=${() => { store.entity.duplicatePinnedTile(selectedTile.index); store.announcePolite(store.t("dialogs.pinned_duplicated_status", { item: selInfo.displayTitle })); }} class="btn btn-secondary btn-compact">${store.t("action.duplicate")}</button>
                  ${totalPages > 1
                    ? html`<select id="select-pinned-toolbar-move-page" aria-label=${store.t("dialogs.pinned_toolbar_move_page")} ?disabled=${!canWrite} .value=${live(String(activePage))} @change=${(ev: Event) => { const destPage = Number((ev.currentTarget as HTMLSelectElement).value); if (!Number.isInteger(destPage) || destPage === activePage) return; const landed = store.entity.movePinnedTileToPage(selectedTile.index, destPage); if (landed !== null) { store.pinnedSelectedIndex = selectedTile.index; store.announcePolite(store.t("dialogs.pinned_moved_page_status", { item: selInfo.displayTitle, page: pageLabelOf(landed) })); } }}>
                        ${pageIndices.map((pIdx) => html`<option value=${String(pIdx)} .selected=${live(pIdx === activePage)}>${pageLabelOf(pIdx)}</option>`)}
                      </select>`
                    : nothing}
                  <button type="button" id="btn-pinned-toolbar-remove" ?disabled=${!canWrite} aria-label=${store.t("action.remove_item", { item: selInfo.displayTitle })} @click=${() => removeTile(selectedTile.index, selInfo.displayTitle)} class="btn btn-danger btn-compact">${store.t("action.delete")}</button>
                </div>
              </div>`;
            })()
          : nothing}
      </div>
    </div>

    ${pinnedItems.length === 0 ? html`<p class="empty-state">${store.t("dialogs.pinned_empty")}</p>` : nothing}

    ${otherDisplays.length > 0
      ? html`<div class="pinned-copy-bar">
          <label for="pinned-copy-source-select" class="pinned-copy-label">${store.t("dialogs.pinned_copy_from_label")}</label>
          <select id="pinned-copy-source-select" aria-label=${store.t("dialogs.pinned_copy_from_aria")} ?disabled=${!canWrite} .value=${live(selectedCopySource)} @change=${(ev: Event) => { store.pinnedCopySourceSubentryId = (ev.currentTarget as HTMLSelectElement).value; store.host.requestUpdate(); }}>
            ${otherDisplays.map((d) => {
              const optLabel = typeof d.pinned_count === "number"
                ? d.pinned_count === 1
                  ? store.t("dialogs.pinned_copy_device_option_one", { name: d.title })
                  : store.t("dialogs.pinned_copy_device_option_many", { name: d.title, count: fmtNumber(d.pinned_count, store.hass, 0) })
                : d.title;
              return html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === selectedCopySource)}>${optLabel}</option>`;
            })}
          </select>
          <button type="button" id="btn-pinned-copy-from" ?disabled=${!canWrite || selectedCopySourceEmpty} @click=${() => requestCopyFromDevice(selectedCopySource)} class="btn btn-secondary btn-compact">${store.t("dialogs.pinned_copy_layout_btn")}</button>
        </div>`
      : nothing}

    <div class="pinned-grid-footer">
      <button type="button" id="btn-add-pinned-item" ?disabled=${!canWrite || pinnedItems.length >= MAX_PINNED_ITEMS} @click=${() => store.entity.openShortcutModal("pinned_items", null)} class="btn btn-primary">${store.t("dialogs.pinned_add_tile")}</button>
      <span class="row-description pinned-grid-count">${store.t("dialogs.pinned_tile_count", { count: fmtNumber(pinnedItems.length, store.hass, 0), max: fmtNumber(MAX_PINNED_ITEMS, store.hass, 0) })}</span>
    </div>
  </div>`;
}

export class LatterPinnedGridEditor extends StudioIslandElement {
  static override styles = [
    ISLAND_BASE_STYLES,
    CARD_STYLES,
    CONTROL_STYLES,
    SORTABLE_ITEM_STYLES,
    EAGER_DATA_AND_DIALOG_CHROME_STYLES,
    DIALOG_STYLES,
    FORCED_COLORS_STYLES,
  ];

  override disconnectedCallback(): void {
    if (this.store) clearDragSession(this.store);
    super.disconnectedCallback();
  }

  protected override render(): TemplateResult | typeof nothing {
    return this.store ? renderPinnedGridEditor(this.store) : nothing;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("latter-pinned-grid-editor")) {
  customElements.define("latter-pinned-grid-editor", LatterPinnedGridEditor);
}
