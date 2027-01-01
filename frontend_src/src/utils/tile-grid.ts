/**
 * Pure 2D Pinned Tile-Grid Solver & Layout Mutation Utilities (`D-086`).
 */

import {
  MAX_PINNED_GRID_PAGES,
  MAX_PINNED_ITEMS,
  PINNED_GRID_MAX_COLS,
  PINNED_GRID_MAX_ROWS,
  PINNED_PAGE_TITLE_MAX,
} from "../constants.js";
import type { DeviceCapabilities, ShortcutItem } from "../types.js";
import { sanitizeWireLabel } from "./format.js";

const CUSTOM_HEX_ACCENT_RE = /^#[0-9A-Fa-f]{6}$/;
const WCAG_CONTRAST_THRESHOLD = Math.sqrt(1.05 * 0.05) - 0.05;

export function normalizeCustomHexAccent(raw: unknown): string {
  const clean = String(raw ?? "").trim();
  return CUSTOM_HEX_ACCENT_RE.test(clean) ? clean.toUpperCase() : "";
}

export function isCustomHexAccent(accent: string | undefined | null): boolean {
  return normalizeCustomHexAccent(accent) !== "";
}

export function contrastForegroundForHex(hex: string): "#000000" | "#ffffff" {
  const clean = normalizeCustomHexAccent(hex);
  if (!clean) return "#ffffff";
  const toLinear = (c8: number): number => {
    const s = c8 / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  const r = toLinear(Number.parseInt(clean.slice(1, 3), 16));
  const g = toLinear(Number.parseInt(clean.slice(3, 5), 16));
  const b = toLinear(Number.parseInt(clean.slice(5, 7), 16));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > WCAG_CONTRAST_THRESHOLD ? "#000000" : "#ffffff";
}

export function shortcutAccentStyle(accent: string | undefined | null): string {
  const hex = normalizeCustomHexAccent(accent);
  return hex ? `--tile-custom-accent: ${hex}; --tile-custom-accent-fg: ${contrastForegroundForHex(hex)};` : "";
}

export interface DeviceGridDims {
  cols: number;
  rows: number;
}

export interface DeviceScreenPreview {
  screenW: number;
  screenH: number;
  isRound: boolean;
  cornerR: number;
  cols: number;
  rows: number;
  frameMaxWidthPx: number;
  borderRadiusCss: string;
  insetXPercent: number;
  insetTopPercent: number;
  insetBottomPercent: number;
  headerTopPercent: number;
  homeBarBottomPercent: number;
  hasKnownDimensions: boolean;
}

export interface ResolvedGridTile {
  index: number;
  item: ShortcutItem;
  page: number;
  col: number;
  row: number;
  colSpan: number;
  rowSpan: number;
  reflowed: boolean;
}

export interface ResolvedTileGridLayout {
  cols: number;
  rows: number;
  tiles: ResolvedGridTile[];
  pageCount: number;
  hasReflow: boolean;
}

export function clampInt(val: number, lo: number, hi: number): number {
  return Number.isFinite(val) ? Math.max(lo, Math.min(hi, Math.trunc(val))) : lo;
}

function isWholeInRange(val: unknown, lo: number, hi: number): val is number {
  return typeof val === "number" && Number.isInteger(val) && val >= lo && val <= hi;
}

function normalizeSpan(raw: unknown, maxVal: number): number {
  return typeof raw === "number" && Number.isFinite(raw) ? clampInt(Math.trunc(raw), 1, maxVal) : 1;
}

function hasExplicitPlacement(item: ShortcutItem): item is ShortcutItem & { page: number; col: number; row: number } {
  return (
    isWholeInRange(item.page, 0, MAX_PINNED_GRID_PAGES - 1) &&
    isWholeInRange(item.col, 0, PINNED_GRID_MAX_COLS - 1) &&
    isWholeInRange(item.row, 0, PINNED_GRID_MAX_ROWS - 1)
  );
}

function rectBitmask(col: number, row: number, colSpan: number, rowSpan: number, cols: number): number {
  let mask = 0;
  for (let r = row; r < row + rowSpan; r += 1) {
    for (let c = col; c < col + colSpan; c += 1) mask |= 1 << (r * cols + c);
  }
  return mask;
}

function rectsOverlap(aCol: number, aRow: number, aW: number, aH: number, bCol: number, bRow: number, bW: number, bH: number): boolean {
  return aCol < bCol + bW && aCol + aW > bCol && aRow < bRow + bH && aRow + aH > bRow;
}

function coreUiScaleMilliFor(width: number, height: number, ppi = 266, viewScalePct = 0, isStationary = false): number {
  const effPpi = ppi > 50 ? Math.trunc(ppi) : 266;
  const effVs = viewScalePct > 0 ? Math.trunc(viewScalePct) : isStationary ? 145 : 100;
  const sMin = isStationary || effVs >= 120 ? 900 : 760;
  const rawS = Math.trunc((effPpi * effVs * 10 + 133) / 266);
  const minDim = width > 120 && height > 120 ? Math.min(width, height) : 0;
  const vpFloor = isStationary && minDim > 0 ? Math.trunc((minDim * 1000 + 260) / 520) : 0;
  return Math.max(rawS, sMin, vpFloor);
}

export function tileGridDimsForScreen(
  width: number,
  height: number,
  isRound: boolean,
  ppi = 266,
  viewScalePct = 0,
  isStationary = false,
): DeviceGridDims {
  const s = coreUiScaleMilliFor(width, height, ppi, viewScalePct, isStationary);
  const wDp = Math.trunc((width * 1000 + Math.trunc(s / 2)) / s);
  const hDp = Math.trunc((height * 1000 + Math.trunc(s / 2)) / s);
  if (isRound) return { cols: 2, rows: height < 400 || hDp < 400 ? 2 : 3 };
  const cols = wDp >= 800 || (width >= 800 && height >= 480) ? 4 : width >= 600 && height >= 600 ? 3 : 2;
  const rows = width >= 800 && height < 540 ? 2 : 3;
  return { cols, rows };
}

export function resolveDeviceGridDims(caps?: DeviceCapabilities): DeviceGridDims {
  const explicitCols = isWholeInRange(caps?.grid_cols, 2, PINNED_GRID_MAX_COLS) ? caps.grid_cols : null;
  const explicitRows = isWholeInRange(caps?.grid_rows, 2, PINNED_GRID_MAX_ROWS) ? caps.grid_rows : null;
  if (explicitCols !== null && explicitRows !== null) return { cols: explicitCols, rows: explicitRows };

  const isRound = caps?.is_round === true;
  const rawW = typeof caps?.screen_w === "number" && Number.isFinite(caps.screen_w) && caps.screen_w > 0 ? Math.round(caps.screen_w) : 0;
  const rawH = typeof caps?.screen_h === "number" && Number.isFinite(caps.screen_h) && caps.screen_h > 0 ? Math.round(caps.screen_h) : 0;
  const effW = rawW || rawH || 480;
  const effH = rawH || (isRound ? effW : effW >= 800 ? Math.round(effW * 0.6) : effW);
  const ppi = typeof caps?.ppi === "number" && Number.isFinite(caps.ppi) ? Math.trunc(caps.ppi) : 266;
  const viewScalePct = typeof caps?.view_scale_pct === "number" && Number.isFinite(caps.view_scale_pct) ? Math.trunc(caps.view_scale_pct) : 0;
  const fallback = tileGridDimsForScreen(effW, effH, isRound, ppi, viewScalePct, caps?.is_stationary === true);
  return { cols: explicitCols ?? fallback.cols, rows: explicitRows ?? fallback.rows };
}

export function resolveDeviceScreenPreview(caps?: DeviceCapabilities): DeviceScreenPreview {
  const { cols, rows } = resolveDeviceGridDims(caps);
  const isRound = caps?.is_round === true;
  const rawW = typeof caps?.screen_w === "number" && Number.isFinite(caps.screen_w) && caps.screen_w > 0 ? Math.round(caps.screen_w) : 0;
  const rawH = typeof caps?.screen_h === "number" && Number.isFinite(caps.screen_h) && caps.screen_h > 0 ? Math.round(caps.screen_h) : 0;
  const hasKnownDimensions = rawW > 0 && rawH > 0;

  let screenW: number;
  let screenH: number;
  if (isRound) {
    screenW = rawW || rawH || 466;
    screenH = screenW;
  } else if (rawW > 0 && rawH > 0) {
    screenW = rawW;
    screenH = rawH;
  } else if (rawW > 0) {
    screenW = rawW;
    screenH = cols >= 4 ? Math.round(rawW * 0.6) : rawW;
  } else if (rawH > 0) {
    screenW = rawH;
    screenH = rawH;
  } else if (cols >= 4) {
    screenW = 1024;
    screenH = 600;
  } else if (cols === 3) {
    screenW = 720;
    screenH = 720;
  } else {
    screenW = 480;
    screenH = 480;
  }

  const minDim = Math.min(screenW, screenH);
  const maxCornerR = Math.floor(minDim / 2);
  const cornerR = isRound
    ? maxCornerR
    : typeof caps?.corner_r === "number" && Number.isFinite(caps.corner_r) && caps.corner_r >= 0
      ? clampInt(Math.round(caps.corner_r), 0, maxCornerR)
      : 0;
  const borderRadiusCss = isRound
    ? "50%"
    : cornerR > 0
      ? `${((cornerR / screenW) * 100).toFixed(2)}% / ${((cornerR / screenH) * 100).toFixed(2)}%`
      : "var(--studio-grid-bezel-flat-radius)";

  let headerTopPercent: number;
  let homeBarBottomPercent: number;
  let insetTopPercent: number;
  let insetBottomPercent: number;
  let insetXPercent: number;

  if (isRound) {
    headerTopPercent = 9.5;
    homeBarBottomPercent = 6.0;
    insetTopPercent = rows <= 2 ? 21.5 : 19.0;
    insetBottomPercent = insetTopPercent;
    const rNorm = 0.5 - 0.022;
    const dyNorm = Math.max(0, 0.5 - insetTopPercent / 100);
    const halfChord = dyNorm < rNorm ? Math.sqrt(rNorm * rNorm - dyNorm * dyNorm) : 0.35;
    insetXPercent = Number(((0.5 - halfChord) * 100).toFixed(2));
  } else {
    const crRatio = minDim > 0 ? cornerR / minDim : 0;
    headerTopPercent = crRatio >= 0.2 ? 6.2 : 5.6;
    homeBarBottomPercent = crRatio >= 0.2 ? 5.2 : 3.2;
    insetTopPercent = crRatio >= 0.14 ? 17.0 : 14.5;
    insetBottomPercent = crRatio >= 0.2 ? 15.5 : crRatio >= 0.12 ? 12.3 : 7.4;

    const bezelMargin = Math.max(8, Math.round(minDim * 0.02));
    const rectCornerInset = (yPx: number): number => {
      if (cornerR <= bezelMargin) return bezelMargin;
      const dy = yPx < cornerR ? cornerR - yPx : yPx > screenH - cornerR ? yPx - (screenH - cornerR) : 0;
      if (dy <= 0) return bezelMargin;
      const rEff = cornerR - bezelMargin;
      return dy >= rEff ? cornerR : Math.max(bezelMargin, cornerR - Math.sqrt(rEff * rEff - dy * dy));
    };
    const xInsetPx = Math.max(
      Math.max(18, Math.min(34, Math.round(minDim * 0.045))),
      rectCornerInset((screenH * insetTopPercent) / 100),
      rectCornerInset((screenH * (100 - insetBottomPercent)) / 100),
    );
    insetXPercent = Number(((xInsetPx / screenW) * 100).toFixed(2));
  }

  const frameMaxWidthPx = clampInt(
    Math.round(Math.min(580, (isRound ? 460 : 440) * (screenW / screenH))),
    280,
    580,
  );

  return {
    screenW,
    screenH,
    isRound,
    cornerR,
    cols,
    rows,
    frameMaxWidthPx,
    borderRadiusCss,
    insetXPercent,
    insetTopPercent,
    insetBottomPercent,
    headerTopPercent,
    homeBarBottomPercent,
    hasKnownDimensions,
  };
}

export function sanitizePinnedPageTitle(raw: unknown): string {
  return sanitizeWireLabel(raw, { maxLength: PINNED_PAGE_TITLE_MAX, trimEdges: true });
}

export function normalizePinnedPageTitles(raw: unknown): Record<string, string> {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
  const out: Record<string, string> = {};
  for (const [key, val] of Object.entries(raw as Record<string, unknown>)) {
    if (!/^(?:0|[1-9]\d?)$/.test(key)) continue;
    const pageNum = Number(key);
    if (!Number.isInteger(pageNum) || pageNum < 0 || pageNum >= MAX_PINNED_GRID_PAGES) continue;
    const clean = sanitizePinnedPageTitle(val);
    if (clean) out[String(pageNum)] = clean;
  }
  return out;
}

export function withExplicitLayout(
  item: ShortcutItem,
  page: number,
  col: number,
  row: number,
  colSpan = 1,
  rowSpan = 1,
): ShortcutItem {
  const copy: ShortcutItem = {
    kind: item.kind,
    target: item.target,
    action: item.action,
    label: item.label,
    icon: item.icon,
    confirm: item.confirm,
    badge_style: item.badge_style ?? "",
    accent: item.accent ?? "",
    page: clampInt(page, 0, MAX_PINNED_GRID_PAGES - 1),
    col: clampInt(col, 0, PINNED_GRID_MAX_COLS - 1),
    row: clampInt(row, 0, PINNED_GRID_MAX_ROWS - 1),
  };
  const cleanCs = clampInt(colSpan, 1, PINNED_GRID_MAX_COLS);
  const cleanRs = clampInt(rowSpan, 1, PINNED_GRID_MAX_ROWS);
  if (cleanCs > 1) copy.col_span = cleanCs;
  if (cleanRs > 1) copy.row_span = cleanRs;
  return copy;
}

export function resolveTileGridLayout(
  items: readonly ShortcutItem[],
  rawCols: number,
  rawRows: number,
): ResolvedTileGridLayout {
  const cols = clampInt(rawCols, 2, PINNED_GRID_MAX_COLS);
  const rows = clampInt(rawRows, 1, PINNED_GRID_MAX_ROWS);
  const pageMasks = new Map<number, number>();
  const placed: Array<ResolvedGridTile | null> = new Array(items.length).fill(null);
  const unplaced: number[] = [];

  for (let i = 0; i < items.length; i += 1) {
    const item = items[i];
    if (!item) continue;
    const storedCs = normalizeSpan(item.col_span, PINNED_GRID_MAX_COLS);
    const storedRs = normalizeSpan(item.row_span, PINNED_GRID_MAX_ROWS);
    const effCs = Math.min(storedCs, cols);
    const effRs = Math.min(storedRs, rows);

    if (hasExplicitPlacement(item) && item.col + effCs <= cols && item.row + effRs <= rows) {
      const mask = rectBitmask(item.col, item.row, effCs, effRs, cols);
      const occ = pageMasks.get(item.page) ?? 0;
      if ((occ & mask) === 0) {
        pageMasks.set(item.page, occ | mask);
        placed[i] = {
          index: i,
          item,
          page: item.page,
          col: item.col,
          row: item.row,
          colSpan: effCs,
          rowSpan: effRs,
          reflowed: effCs !== storedCs || effRs !== storedRs,
        };
        continue;
      }
    }
    unplaced.push(i);
  }

  for (const idx of unplaced) {
    const item = items[idx];
    if (!item) continue;
    const hadExplicit = hasExplicitPlacement(item);
    const storedCs = normalizeSpan(item.col_span, PINNED_GRID_MAX_COLS);
    const storedRs = normalizeSpan(item.row_span, PINNED_GRID_MAX_ROWS);
    const effCs = Math.min(storedCs, cols);
    const effRs = Math.min(storedRs, rows);
    const spanClamped = effCs !== storedCs || effRs !== storedRs;

    let done = false;
    for (let p = 0; p < MAX_PINNED_GRID_PAGES && !done; p += 1) {
      const occ = pageMasks.get(p) ?? 0;
      for (let r = 0; r <= rows - effRs && !done; r += 1) {
        for (let c = 0; c <= cols - effCs && !done; c += 1) {
          const mask = rectBitmask(c, r, effCs, effRs, cols);
          if ((occ & mask) === 0) {
            pageMasks.set(p, occ | mask);
            placed[idx] = {
              index: idx,
              item,
              page: p,
              col: c,
              row: r,
              colSpan: effCs,
              rowSpan: effRs,
              reflowed: (hadExplicit && (p !== item.page || c !== item.col || r !== item.row)) || spanClamped,
            };
            done = true;
          }
        }
      }
    }
    if (!done) {
      placed[idx] = {
        index: idx,
        item,
        page: MAX_PINNED_GRID_PAGES - 1,
        col: 0,
        row: 0,
        colSpan: effCs,
        rowSpan: effRs,
        reflowed: true,
      };
    }
  }

  const tiles = placed.filter((t): t is ResolvedGridTile => t !== null);
  let maxPage = 0;
  let hasReflow = false;
  for (const t of tiles) {
    if (t.page > maxPage) maxPage = t.page;
    if (t.reflowed) hasReflow = true;
  }
  return { cols, rows, tiles, pageCount: tiles.length === 0 ? 1 : maxPage + 1, hasReflow };
}

export function canPlaceTile(
  resolved: ResolvedTileGridLayout,
  excludeIdx: number,
  page: number,
  col: number,
  row: number,
  colSpan: number,
  rowSpan: number,
  cols: number,
  rows: number,
): boolean {
  if (
    !Number.isInteger(page) || page < 0 || page >= MAX_PINNED_GRID_PAGES ||
    !Number.isInteger(col) || !Number.isInteger(row) ||
    !Number.isInteger(colSpan) || !Number.isInteger(rowSpan) ||
    col < 0 || row < 0 || colSpan < 1 || rowSpan < 1 ||
    col + colSpan > cols || row + rowSpan > rows
  ) {
    return false;
  }
  let occ = 0;
  for (const t of resolved.tiles) {
    if (t.index !== excludeIdx && t.page === page) occ |= rectBitmask(t.col, t.row, t.colSpan, t.rowSpan, cols);
  }
  return (occ & rectBitmask(col, row, colSpan, rowSpan, cols)) === 0;
}

function materializeResolvedItems(items: readonly ShortcutItem[], resolved: ResolvedTileGridLayout): ShortcutItem[] {
  const out = items.map((it) => ({ ...it }));
  for (const t of resolved.tiles) {
    const base = out[t.index];
    if (base) out[t.index] = withExplicitLayout(base, t.page, t.col, t.row, t.colSpan, t.rowSpan);
  }
  return out;
}

export function moveOrSwapTile(
  items: readonly ShortcutItem[],
  resolved: ResolvedTileGridLayout,
  itemIdx: number,
  targetPage: number,
  targetCol: number,
  targetRow: number,
  cols: number,
  rows: number,
): ShortcutItem[] | null {
  const moving = resolved.tiles.find((t) => t.index === itemIdx);
  if (
    !moving ||
    !Number.isInteger(targetPage) || targetPage < 0 || targetPage >= MAX_PINNED_GRID_PAGES ||
    !Number.isInteger(targetCol) || !Number.isInteger(targetRow) ||
    targetCol < 0 || targetRow < 0 ||
    targetCol + moving.colSpan > cols || targetRow + moving.rowSpan > rows ||
    (targetPage === moving.page && targetCol === moving.col && targetRow === moving.row)
  ) {
    return null;
  }

  const blockers = resolved.tiles.filter(
    (t) =>
      t.index !== itemIdx &&
      t.page === targetPage &&
      rectsOverlap(targetCol, targetRow, moving.colSpan, moving.rowSpan, t.col, t.row, t.colSpan, t.rowSpan),
  );

  if (blockers.length === 0) {
    const next = materializeResolvedItems(items, resolved);
    const cur = next[itemIdx];
    if (!cur) return null;
    next[itemIdx] = withExplicitLayout(cur, targetPage, targetCol, targetRow, moving.colSpan, moving.rowSpan);
    return next;
  }

  if (blockers.length === 1) {
    const blocker = blockers[0]!;
    if (moving.col + blocker.colSpan > cols || moving.row + blocker.rowSpan > rows) return null;
    if (
      moving.page === targetPage &&
      rectsOverlap(targetCol, targetRow, moving.colSpan, moving.rowSpan, moving.col, moving.row, blocker.colSpan, blocker.rowSpan)
    ) {
      return null;
    }
    let occOriginPage = 0;
    for (const t of resolved.tiles) {
      if (t.index !== itemIdx && t.index !== blocker.index && t.page === moving.page) {
        occOriginPage |= rectBitmask(t.col, t.row, t.colSpan, t.rowSpan, cols);
      }
    }
    if ((occOriginPage & rectBitmask(moving.col, moving.row, blocker.colSpan, blocker.rowSpan, cols)) !== 0) {
      return null;
    }
    const next = materializeResolvedItems(items, resolved);
    const movingBase = next[itemIdx];
    const blockerBase = next[blocker.index];
    if (!movingBase || !blockerBase) return null;
    next[itemIdx] = withExplicitLayout(movingBase, targetPage, targetCol, targetRow, moving.colSpan, moving.rowSpan);
    next[blocker.index] = withExplicitLayout(blockerBase, moving.page, moving.col, moving.row, blocker.colSpan, blocker.rowSpan);
    return next;
  }
  return null;
}

export function resizeTile(
  items: readonly ShortcutItem[],
  resolved: ResolvedTileGridLayout,
  itemIdx: number,
  nextColSpan: number,
  nextRowSpan: number,
  cols: number,
  rows: number,
): ShortcutItem[] | null {
  const tile = resolved.tiles.find((t) => t.index === itemIdx);
  if (
    !tile ||
    !Number.isInteger(nextColSpan) || !Number.isInteger(nextRowSpan) ||
    nextColSpan < 1 || nextColSpan > cols || nextRowSpan < 1 || nextRowSpan > rows ||
    (nextColSpan === tile.colSpan && nextRowSpan === tile.rowSpan)
  ) {
    return null;
  }

  let finalCol: number | null = null;
  let finalRow: number | null = null;
  if (canPlaceTile(resolved, itemIdx, tile.page, tile.col, tile.row, nextColSpan, nextRowSpan, cols, rows)) {
    finalCol = tile.col;
    finalRow = tile.row;
  } else {
    const shiftedCol = Math.min(tile.col, cols - nextColSpan);
    const shiftedRow = Math.min(tile.row, rows - nextRowSpan);
    if (canPlaceTile(resolved, itemIdx, tile.page, shiftedCol, shiftedRow, nextColSpan, nextRowSpan, cols, rows)) {
      finalCol = shiftedCol;
      finalRow = shiftedRow;
    }
  }
  if (finalCol === null || finalRow === null) return null;

  const next = materializeResolvedItems(items, resolved);
  const cur = next[itemIdx];
  if (!cur) return null;
  next[itemIdx] = withExplicitLayout(cur, tile.page, finalCol, finalRow, nextColSpan, nextRowSpan);
  return next;
}

export function findFirstOpenSlot(
  resolved: ResolvedTileGridLayout,
  preferredPage: number,
  colSpan: number,
  rowSpan: number,
  cols: number,
  rows: number,
  excludeIdx = -1,
): { page: number; col: number; row: number } {
  const effCols = clampInt(cols, 2, PINNED_GRID_MAX_COLS);
  const effRows = clampInt(rows, 1, PINNED_GRID_MAX_ROWS);
  const effCs = clampInt(colSpan, 1, effCols);
  const effRs = clampInt(rowSpan, 1, effRows);
  const startPage = clampInt(preferredPage, 0, MAX_PINNED_GRID_PAGES - 1);

  const scanPage = (p: number): { page: number; col: number; row: number } | null => {
    for (let r = 0; r <= effRows - effRs; r += 1) {
      for (let c = 0; c <= effCols - effCs; c += 1) {
        if (canPlaceTile(resolved, excludeIdx, p, c, r, effCs, effRs, effCols, effRows)) return { page: p, col: c, row: r };
      }
    }
    return null;
  };

  for (let p = startPage; p < MAX_PINNED_GRID_PAGES; p += 1) {
    const hit = scanPage(p);
    if (hit) return hit;
  }
  for (let p = 0; p < startPage; p += 1) {
    const hit = scanPage(p);
    if (hit) return hit;
  }
  return { page: Math.min(MAX_PINNED_GRID_PAGES - 1, Math.max(0, resolved.pageCount)), col: 0, row: 0 };
}

export function deletePageAndShift(
  items: readonly ShortcutItem[],
  pageTitles: Readonly<Record<string, string>> | undefined,
  pageIdx: number,
  cols: number,
  rows: number,
): { items: ShortcutItem[]; pageTitles: Record<string, string> } {
  const cleanIdx = clampInt(pageIdx, 0, MAX_PINNED_GRID_PAGES - 1);
  const resolved = resolveTileGridLayout(items, cols, rows);
  const nextItems: ShortcutItem[] = [];

  for (const t of resolved.tiles) {
    if (t.page === cleanIdx) continue;
    let nextItem = t.item;
    if (t.item.kind === "page") {
      const targetPage = Number(t.item.target);
      if (Number.isInteger(targetPage)) {
        if (targetPage === cleanIdx) continue;
        if (targetPage > cleanIdx) nextItem = { ...t.item, target: String(targetPage - 1) };
      }
    }
    nextItems.push(withExplicitLayout(nextItem, t.page > cleanIdx ? t.page - 1 : t.page, t.col, t.row, t.colSpan, t.rowSpan));
  }

  const nextTitles: Record<string, string> = {};
  for (const [k, v] of Object.entries(normalizePinnedPageTitles(pageTitles))) {
    const p = Number(k);
    if (p !== cleanIdx) nextTitles[String(p > cleanIdx ? p - 1 : p)] = v;
  }
  return { items: nextItems, pageTitles: nextTitles };
}

export function reorderPinnedPages(
  items: readonly ShortcutItem[],
  pageTitles: Readonly<Record<string, string>> | undefined,
  fromPage: number,
  toPage: number,
  cols: number,
  rows: number,
): { items: ShortcutItem[]; pageTitles: Record<string, string> } | null {
  if (
    !Number.isInteger(fromPage) || !Number.isInteger(toPage) || fromPage === toPage ||
    fromPage < 0 || fromPage >= MAX_PINNED_GRID_PAGES || toPage < 0 || toPage >= MAX_PINNED_GRID_PAGES
  ) {
    return null;
  }
  const remapPage = (p: number): number =>
    p === fromPage
      ? toPage
      : fromPage < toPage && p > fromPage && p <= toPage
        ? p - 1
        : fromPage > toPage && p >= toPage && p < fromPage
          ? p + 1
          : p;

  const resolved = resolveTileGridLayout(items, cols, rows);
  const nextItems = resolved.tiles.map((t) => {
    let nextItem = t.item;
    if (t.item.kind === "page") {
      const tp = Number(t.item.target);
      if (Number.isInteger(tp) && tp >= 0 && tp < MAX_PINNED_GRID_PAGES) {
        nextItem = { ...t.item, target: String(remapPage(tp)) };
      }
    }
    return withExplicitLayout(nextItem, remapPage(t.page), t.col, t.row, t.colSpan, t.rowSpan);
  });

  const nextTitles: Record<string, string> = {};
  for (const [k, v] of Object.entries(normalizePinnedPageTitles(pageTitles))) {
    nextTitles[String(remapPage(Number(k)))] = v;
  }
  return { items: nextItems, pageTitles: nextTitles };
}

export function duplicateTileOnGrid(
  items: readonly ShortcutItem[],
  tileIdx: number,
  cols: number,
  rows: number,
): { items: ShortcutItem[]; page: number; col: number; row: number } | null {
  if (!Number.isInteger(tileIdx) || tileIdx < 0 || tileIdx >= items.length || items.length >= MAX_PINNED_ITEMS) {
    return null;
  }
  const resolved = resolveTileGridLayout(items, cols, rows);
  const tile = resolved.tiles.find((t) => t.index === tileIdx);
  if (!tile) return null;

  const slot = findFirstOpenSlot(resolved, tile.page, tile.colSpan, tile.rowSpan, cols, rows);
  const packed = materializeResolvedItems(items, resolved);
  packed.push(withExplicitLayout(tile.item, slot.page, slot.col, slot.row, tile.colSpan, tile.rowSpan));
  return { items: packed, page: slot.page, col: slot.col, row: slot.row };
}

export function packLayoutToGrid(items: readonly ShortcutItem[], cols: number, rows: number): ShortcutItem[] {
  return resolveTileGridLayout(items, cols, rows).tiles.map((t) =>
    withExplicitLayout(t.item, t.page, t.col, t.row, t.colSpan, t.rowSpan),
  );
}
