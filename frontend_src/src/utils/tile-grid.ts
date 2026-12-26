/**
 * Pure 2D Pinned Tile-Grid Solver & Layout Mutation Utilities (`D-086`).
 *
 * Maintains 1:1 parity with the firmware and backend 2-pass bitmask solver:
 * - Adaptive 2×3, 3×3, and 4×3 page grids resolved from Device hardware capabilities
 * - Pass 1 places items with valid explicit `(page, col, row)` and clamped spans
 * - Pass 2 auto-flows unplaced, out-of-bounds, and colliding items row-major
 * - Flags `hasReflow` whenever any tile's stored coordinates or spans had to adjust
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

/**
 * Normalize an optional `#RRGGBB` custom shortcut accent color to uppercase (`""` when invalid).
 */
export function normalizeCustomHexAccent(raw: unknown): string {
  const clean = String(raw ?? "").trim();
  return CUSTOM_HEX_ACCENT_RE.test(clean) ? clean.toUpperCase() : "";
}

/**
 * Return `true` when `accent` is a valid `#RRGGBB` custom hex shortcut color.
 */
export function isCustomHexAccent(accent: string | undefined | null): boolean {
  return normalizeCustomHexAccent(accent) !== "";
}

/**
 * Compute WCAG 2.2 relative luminance and return a high-contrast foreground (`#000000` or `#ffffff`)
 * for custom-colored inverted tiles and badges (guaranteeing >= 4.58:1 everywhere).
 */
export function contrastForegroundForHex(hex: string): "#000000" | "#ffffff" {
  const clean = normalizeCustomHexAccent(hex);
  if (!clean) return "#ffffff";
  const toLinear = (channel8: number): number => {
    const s = channel8 / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  const r = toLinear(Number.parseInt(clean.slice(1, 3), 16));
  const g = toLinear(Number.parseInt(clean.slice(3, 5), 16));
  const b = toLinear(Number.parseInt(clean.slice(5, 7), 16));
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return luminance > WCAG_CONTRAST_THRESHOLD ? "#000000" : "#ffffff";
}

/**
 * Return `--tile-custom-accent` / `--tile-custom-accent-fg` inline CSS variables for a custom
 * `#RRGGBB` shortcut accent, or `""` for default/semantic tokens.
 */
export function shortcutAccentStyle(accent: string | undefined | null): string {
  const hex = normalizeCustomHexAccent(accent);
  if (!hex) return "";
  const fg = contrastForegroundForHex(hex);
  return `--tile-custom-accent: ${hex}; --tile-custom-accent-fg: ${fg};`;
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

function clampInt(val: number, lo: number, hi: number): number {
  if (!Number.isFinite(val)) return lo;
  return Math.max(lo, Math.min(hi, Math.trunc(val)));
}

function isWholeInRange(val: unknown, lo: number, hi: number): val is number {
  return (
    typeof val === "number" &&
    Number.isInteger(val) &&
    val >= lo &&
    val <= hi
  );
}

function normalizeSpan(raw: unknown, maxVal: number): number {
  if (typeof raw !== "number" || !Number.isFinite(raw)) return 1;
  return clampInt(Math.trunc(raw), 1, maxVal);
}

function hasExplicitPlacement(item: ShortcutItem): item is ShortcutItem & {
  page: number;
  col: number;
  row: number;
} {
  return (
    isWholeInRange(item.page, 0, MAX_PINNED_GRID_PAGES - 1) &&
    isWholeInRange(item.col, 0, PINNED_GRID_MAX_COLS - 1) &&
    isWholeInRange(item.row, 0, PINNED_GRID_MAX_ROWS - 1)
  );
}

function rectBitmask(
  col: number,
  row: number,
  colSpan: number,
  rowSpan: number,
  cols: number,
): number {
  let mask = 0;
  for (let r = row; r < row + rowSpan; r += 1) {
    for (let c = col; c < col + colSpan; c += 1) {
      mask |= 1 << (r * cols + c);
    }
  }
  return mask;
}

function rectsOverlap(
  aCol: number,
  aRow: number,
  aW: number,
  aH: number,
  bCol: number,
  bRow: number,
  bW: number,
  bH: number,
): boolean {
  return aCol < bCol + bW && aCol + aW > bCol && aRow < bRow + bH && aRow + aH > bRow;
}

/**
 * Compute UI scale factor in milli-units matching firmware `state_tile_grid.h:core_ui_scale_milli_for()`.
 */
export function coreUiScaleMilliFor(
  width: number,
  height: number,
  ppi = 266,
  viewScalePct = 0,
  isStationary = false,
): number {
  const effPpi = ppi > 50 ? Math.trunc(ppi) : 266;
  const effVs = viewScalePct > 0 ? Math.trunc(viewScalePct) : isStationary ? 145 : 100;
  const sMin = isStationary || effVs >= 120 ? 900 : 760;
  const rawS = Math.trunc((effPpi * effVs * 10 + 133) / 266);
  const minDim = width > 120 && height > 120 ? Math.min(width, height) : 0;
  const vpFloor =
    isStationary && minDim > 0 ? Math.trunc((minDim * 1000 + 260) / 520) : 0;
  return Math.max(rawS, sMin, vpFloor);
}

/**
 * Compute fallback `(cols, rows)` from screen dimensions matching firmware `state_tile_grid.h`
 * and backend `protocol_specs.py:tile_grid_dims_for_screen()`.
 */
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
  if (isRound) {
    return { cols: 2, rows: height < 400 || hDp < 400 ? 2 : 3 };
  }
  const cols =
    wDp >= 800 || (width >= 800 && height >= 480)
      ? 4
      : width >= 600 && height >= 600
        ? 3
        : 2;
  const rows = width >= 800 && height < 540 ? 2 : 3;
  return { cols, rows };
}

/**
 * Resolve adaptive Pinned grid dimensions (`cols × rows`) from Device capabilities.
 * Prefers explicit `grid_cols`/`grid_rows`, else delegates to `tileGridDimsForScreen()`,
 * defaulting to `480×480` (`2 × 3`).
 */
export function resolveDeviceGridDims(caps?: DeviceCapabilities): DeviceGridDims {
  const explicitCols =
    isWholeInRange(caps?.grid_cols, 2, PINNED_GRID_MAX_COLS) ? caps.grid_cols : null;
  const explicitRows =
    isWholeInRange(caps?.grid_rows, 2, PINNED_GRID_MAX_ROWS) ? caps.grid_rows : null;

  if (explicitCols !== null && explicitRows !== null) {
    return { cols: explicitCols, rows: explicitRows };
  }

  const isRound = caps?.is_round === true;
  const rawW =
    typeof caps?.screen_w === "number" && Number.isFinite(caps.screen_w) && caps.screen_w > 0
      ? Math.round(caps.screen_w)
      : 0;
  const rawH =
    typeof caps?.screen_h === "number" && Number.isFinite(caps.screen_h) && caps.screen_h > 0
      ? Math.round(caps.screen_h)
      : 0;
  const effW = rawW || rawH || 480;
  const effH =
    rawH || (isRound ? effW : effW >= 800 ? Math.round(effW * 0.6) : effW);
  const ppi =
    typeof caps?.ppi === "number" && Number.isFinite(caps.ppi) ? Math.trunc(caps.ppi) : 266;
  const viewScalePct =
    typeof caps?.view_scale_pct === "number" && Number.isFinite(caps.view_scale_pct)
      ? Math.trunc(caps.view_scale_pct)
      : 0;
  const isStationary = caps?.is_stationary === true;
  const fallback = tileGridDimsForScreen(effW, effH, isRound, ppi, viewScalePct, isStationary);

  return {
    cols: explicitCols ?? fallback.cols,
    rows: explicitRows ?? fallback.rows,
  };
}

/**
 * Resolve proportional on-device screen bezel & tile-grid safe-area geometry from Device
 * capabilities, mirroring `esphome-latter-core`'s `compute_tile_grid_geom()` across round,
 * square, curved-watch, portrait, and landscape displays.
 */
export function resolveDeviceScreenPreview(caps?: DeviceCapabilities): DeviceScreenPreview {
  const { cols, rows } = resolveDeviceGridDims(caps);
  const isRound = caps?.is_round === true;
  const rawW =
    typeof caps?.screen_w === "number" && Number.isFinite(caps.screen_w) && caps.screen_w > 0
      ? Math.round(caps.screen_w)
      : 0;
  const rawH =
    typeof caps?.screen_h === "number" && Number.isFinite(caps.screen_h) && caps.screen_h > 0
      ? Math.round(caps.screen_h)
      : 0;
  const hasKnownDimensions = rawW > 0 && rawH > 0;

  let screenW: number;
  let screenH: number;
  if (isRound) {
    const dim = rawW || rawH || 466;
    screenW = dim;
    screenH = dim;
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
  let cornerR = 0;
  if (isRound) {
    cornerR = maxCornerR;
  } else if (
    typeof caps?.corner_r === "number" &&
    Number.isFinite(caps.corner_r) &&
    caps.corner_r >= 0
  ) {
    cornerR = clampInt(Math.round(caps.corner_r), 0, maxCornerR);
  }

  let borderRadiusCss: string;
  if (isRound) {
    borderRadiusCss = "50%";
  } else if (cornerR > 0) {
    const rx = ((cornerR / screenW) * 100).toFixed(2);
    const ry = ((cornerR / screenH) * 100).toFixed(2);
    borderRadiusCss = `${rx}% / ${ry}%`;
  } else {
    borderRadiusCss = "var(--studio-grid-bezel-flat-radius)";
  }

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
      let dy = 0;
      if (yPx < cornerR) dy = cornerR - yPx;
      else if (yPx > screenH - cornerR) dy = yPx - (screenH - cornerR);
      if (dy <= 0) return bezelMargin;
      const rEff = cornerR - bezelMargin;
      if (dy >= rEff) return cornerR;
      return Math.max(bezelMargin, cornerR - Math.sqrt(rEff * rEff - dy * dy));
    };
    const baseSidePad = Math.max(18, Math.min(34, Math.round(minDim * 0.045)));
    const xInsetPx = Math.max(
      baseSidePad,
      rectCornerInset((screenH * insetTopPercent) / 100),
      rectCornerInset((screenH * (100 - insetBottomPercent)) / 100),
    );
    insetXPercent = Number(((xInsetPx / screenW) * 100).toFixed(2));
  }

  const aspect = screenW / screenH;
  const targetMaxH = isRound ? 460 : 440;
  const targetMaxW = 580;
  const frameMaxWidthPx = clampInt(
    Math.round(Math.min(targetMaxW, targetMaxH * aspect)),
    280,
    targetMaxW,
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

/**
 * Sanitize an optional per-page Pinned header title (`<= 24` chars, wire-delimiter-safe).
 */
export function sanitizePinnedPageTitle(raw: unknown): string {
  return sanitizeWireLabel(raw, {
    maxLength: PINNED_PAGE_TITLE_MAX,
    trimEdges: true,
  });
}

/**
 * Normalize a sparse `pinned_page_titles` map (`"0".."31"` -> trimmed non-empty title `<= 24` chars).
 */
export function normalizePinnedPageTitles(raw: unknown): Record<string, string> {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return {};
  }
  const out: Record<string, string> = {};
  for (const [key, val] of Object.entries(raw as Record<string, unknown>)) {
    if (!/^(?:0|[1-9]\d?)$/.test(key)) continue;
    const pageNum = Number(key);
    if (!Number.isInteger(pageNum) || pageNum < 0 || pageNum >= MAX_PINNED_GRID_PAGES) {
      continue;
    }
    const clean = sanitizePinnedPageTitle(val);
    if (clean) {
      out[String(pageNum)] = clean;
    }
  }
  return out;
}

/**
 * Return a shallow copy of `item` with explicit `(page, col, row)` and non-default spans
 * (`col_span` / `row_span` omitted when equal to `1`).
 */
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
  if (cleanCs > 1) {
    copy.col_span = cleanCs;
  }
  if (cleanRs > 1) {
    copy.row_span = cleanRs;
  }
  return copy;
}

/**
 * Deterministic 2-pass bitmask layout solver for Pinned tiles on a `cols × rows` grid.
 */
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

  // Pass 1: honor valid explicit (page, col, row) with clamped spans if in bounds & free.
  for (let i = 0; i < items.length; i += 1) {
    const item = items[i];
    if (!item) continue;
    const storedCs = normalizeSpan(item.col_span, PINNED_GRID_MAX_COLS);
    const storedRs = normalizeSpan(item.row_span, PINNED_GRID_MAX_ROWS);
    const effCs = Math.min(storedCs, cols);
    const effRs = Math.min(storedRs, rows);

    if (hasExplicitPlacement(item)) {
      const { page, col, row } = item;
      const inBounds = col + effCs <= cols && row + effRs <= rows;
      if (inBounds) {
        const mask = rectBitmask(col, row, effCs, effRs, cols);
        const occ = pageMasks.get(page) ?? 0;
        if ((occ & mask) === 0) {
          pageMasks.set(page, occ | mask);
          placed[i] = {
            index: i,
            item,
            page,
            col,
            row,
            colSpan: effCs,
            rowSpan: effRs,
            reflowed: effCs !== storedCs || effRs !== storedRs,
          };
          continue;
        }
      }
    }
    unplaced.push(i);
  }

  // Pass 2: row-major auto-flow for unplaced, out-of-bounds, and colliding items.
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
            const moved =
              hadExplicit && (p !== item.page || c !== item.col || r !== item.row);
            placed[idx] = {
              index: idx,
              item,
              page: p,
              col: c,
              row: r,
              colSpan: effCs,
              rowSpan: effRs,
              reflowed: moved || spanClamped,
            };
            done = true;
          }
        }
      }
    }

    if (!done) {
      const fallbackPage = MAX_PINNED_GRID_PAGES - 1;
      placed[idx] = {
        index: idx,
        item,
        page: fallbackPage,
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

  return {
    cols,
    rows,
    tiles,
    pageCount: tiles.length === 0 ? 1 : maxPage + 1,
    hasReflow,
  };
}

/**
 * Return `true` when `(col, row, colSpan, rowSpan)` fits within `cols × rows` on `page`
 * without overlapping any resolved tile other than `excludeIdx`.
 */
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
    !Number.isInteger(page) ||
    page < 0 ||
    page >= MAX_PINNED_GRID_PAGES ||
    !Number.isInteger(col) ||
    !Number.isInteger(row) ||
    !Number.isInteger(colSpan) ||
    !Number.isInteger(rowSpan) ||
    col < 0 ||
    row < 0 ||
    colSpan < 1 ||
    rowSpan < 1 ||
    col + colSpan > cols ||
    row + rowSpan > rows
  ) {
    return false;
  }
  let occ = 0;
  for (const t of resolved.tiles) {
    if (t.index === excludeIdx || t.page !== page) continue;
    occ |= rectBitmask(t.col, t.row, t.colSpan, t.rowSpan, cols);
  }
  const candMask = rectBitmask(col, row, colSpan, rowSpan, cols);
  return (occ & candMask) === 0;
}

function materializeResolvedItems(
  items: readonly ShortcutItem[],
  resolved: ResolvedTileGridLayout,
): ShortcutItem[] {
  const out = items.map((it) => ({ ...it }));
  for (const t of resolved.tiles) {
    const base = out[t.index];
    if (!base) continue;
    out[t.index] = withExplicitLayout(base, t.page, t.col, t.row, t.colSpan, t.rowSpan);
  }
  return out;
}

/**
 * Move tile `itemIdx` to `(targetPage, targetCol, targetRow)` if free, OR swap cleanly with
 * a single blocking tile when that blocker fits into `itemIdx`'s vacated rect.
 * Materializes explicit coordinates on all resolved tiles so unrelated items never jump.
 */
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
  if (!moving) return null;
  if (
    !Number.isInteger(targetPage) ||
    targetPage < 0 ||
    targetPage >= MAX_PINNED_GRID_PAGES ||
    !Number.isInteger(targetCol) ||
    !Number.isInteger(targetRow) ||
    targetCol < 0 ||
    targetRow < 0 ||
    targetCol + moving.colSpan > cols ||
    targetRow + moving.rowSpan > rows
  ) {
    return null;
  }
  if (
    targetPage === moving.page &&
    targetCol === moving.col &&
    targetRow === moving.row
  ) {
    return null;
  }

  const blockers = resolved.tiles.filter(
    (t) =>
      t.index !== itemIdx &&
      t.page === targetPage &&
      rectsOverlap(
        targetCol,
        targetRow,
        moving.colSpan,
        moving.rowSpan,
        t.col,
        t.row,
        t.colSpan,
        t.rowSpan,
      ),
  );

  if (blockers.length === 0) {
    const next = materializeResolvedItems(items, resolved);
    const cur = next[itemIdx];
    if (!cur) return null;
    next[itemIdx] = withExplicitLayout(
      cur,
      targetPage,
      targetCol,
      targetRow,
      moving.colSpan,
      moving.rowSpan,
    );
    return next;
  }

  if (blockers.length === 1) {
    const blocker = blockers[0]!;
    // Blocker must fit within grid bounds when placed at moving's vacated origin.
    if (
      moving.col + blocker.colSpan > cols ||
      moving.row + blocker.rowSpan > rows
    ) {
      return null;
    }
    // Moving's destination rect and blocker's swapped rect must not overlap on the same page.
    if (
      moving.page === targetPage &&
      rectsOverlap(
        targetCol,
        targetRow,
        moving.colSpan,
        moving.rowSpan,
        moving.col,
        moving.row,
        blocker.colSpan,
        blocker.rowSpan,
      )
    ) {
      return null;
    }
    // Blocker's swapped rect must not collide with any third tile on moving.page.
    let occOriginPage = 0;
    for (const t of resolved.tiles) {
      if (t.index === itemIdx || t.index === blocker.index || t.page !== moving.page) {
        continue;
      }
      occOriginPage |= rectBitmask(t.col, t.row, t.colSpan, t.rowSpan, cols);
    }
    const blockerNewMask = rectBitmask(
      moving.col,
      moving.row,
      blocker.colSpan,
      blocker.rowSpan,
      cols,
    );
    if ((occOriginPage & blockerNewMask) !== 0) {
      return null;
    }

    const next = materializeResolvedItems(items, resolved);
    const movingBase = next[itemIdx];
    const blockerBase = next[blocker.index];
    if (!movingBase || !blockerBase) return null;
    next[itemIdx] = withExplicitLayout(
      movingBase,
      targetPage,
      targetCol,
      targetRow,
      moving.colSpan,
      moving.rowSpan,
    );
    next[blocker.index] = withExplicitLayout(
      blockerBase,
      moving.page,
      moving.col,
      moving.row,
      blocker.colSpan,
      blocker.rowSpan,
    );
    return next;
  }

  return null;
}

/**
 * Resize tile `itemIdx` to `nextColSpan × nextRowSpan`.
 * Expands in-place when possible; if hitting the right/bottom grid edge, shifts `col`/`row`
 * back to `cols - nextColSpan` / `rows - nextRowSpan` when collision-free; else returns `null`.
 */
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
  if (!tile) return null;
  if (
    !Number.isInteger(nextColSpan) ||
    !Number.isInteger(nextRowSpan) ||
    nextColSpan < 1 ||
    nextColSpan > cols ||
    nextRowSpan < 1 ||
    nextRowSpan > rows
  ) {
    return null;
  }
  if (nextColSpan === tile.colSpan && nextRowSpan === tile.rowSpan) {
    return null;
  }

  let finalCol: number | null = null;
  let finalRow: number | null = null;

  if (
    canPlaceTile(
      resolved,
      itemIdx,
      tile.page,
      tile.col,
      tile.row,
      nextColSpan,
      nextRowSpan,
      cols,
      rows,
    )
  ) {
    finalCol = tile.col;
    finalRow = tile.row;
  } else {
    const shiftedCol = Math.min(tile.col, cols - nextColSpan);
    const shiftedRow = Math.min(tile.row, rows - nextRowSpan);
    if (
      canPlaceTile(
        resolved,
        itemIdx,
        tile.page,
        shiftedCol,
        shiftedRow,
        nextColSpan,
        nextRowSpan,
        cols,
        rows,
      )
    ) {
      finalCol = shiftedCol;
      finalRow = shiftedRow;
    }
  }

  if (finalCol === null || finalRow === null) {
    return null;
  }

  const next = materializeResolvedItems(items, resolved);
  const cur = next[itemIdx];
  if (!cur) return null;
  next[itemIdx] = withExplicitLayout(
    cur,
    tile.page,
    finalCol,
    finalRow,
    nextColSpan,
    nextRowSpan,
  );
  return next;
}

/**
 * Find the first collision-free slot for a `colSpan × rowSpan` tile, starting on `preferredPage`
 * row-major, then scanning subsequent pages before wrapping to earlier pages.
 */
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
        if (canPlaceTile(resolved, excludeIdx, p, c, r, effCs, effRs, effCols, effRows)) {
          return { page: p, col: c, row: r };
        }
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
  return {
    page: Math.min(MAX_PINNED_GRID_PAGES - 1, Math.max(0, resolved.pageCount)),
    col: 0,
    row: 0,
  };
}

/**
 * Remove all tiles on `pageIdx`, shift subsequent pages (`page > pageIdx`) down by 1,
 * drop any `kind === "page"` jump tile targeting `pageIdx`, shift later page-jump targets
 * down by 1, and shift `pageTitles` keys accordingly.
 */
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
        if (targetPage > cleanIdx) {
          nextItem = { ...t.item, target: String(targetPage - 1) };
        }
      }
    }
    const nextPage = t.page > cleanIdx ? t.page - 1 : t.page;
    nextItems.push(withExplicitLayout(nextItem, nextPage, t.col, t.row, t.colSpan, t.rowSpan));
  }

  const normalizedTitles = normalizePinnedPageTitles(pageTitles);
  const nextTitles: Record<string, string> = {};
  for (const [k, v] of Object.entries(normalizedTitles)) {
    const p = Number(k);
    if (p === cleanIdx) continue;
    const shifted = p > cleanIdx ? p - 1 : p;
    nextTitles[String(shifted)] = v;
  }

  return { items: nextItems, pageTitles: nextTitles };
}

/**
 * Move logical Pinned page `fromPage` to `toPage` (shifting intermediate pages cleanly),
 * remapping every tile's `page`, every `pinned_page_titles` key, and every `kind === "page"`
 * jump tile's `target` so subpage jumps keep pointing to the same destination page.
 */
export function reorderPinnedPages(
  items: readonly ShortcutItem[],
  pageTitles: Readonly<Record<string, string>> | undefined,
  fromPage: number,
  toPage: number,
  cols: number,
  rows: number,
): { items: ShortcutItem[]; pageTitles: Record<string, string> } | null {
  if (
    !Number.isInteger(fromPage) ||
    !Number.isInteger(toPage) ||
    fromPage === toPage ||
    fromPage < 0 ||
    fromPage >= MAX_PINNED_GRID_PAGES ||
    toPage < 0 ||
    toPage >= MAX_PINNED_GRID_PAGES
  ) {
    return null;
  }

  const remapPage = (p: number): number => {
    if (p === fromPage) return toPage;
    if (fromPage < toPage && p > fromPage && p <= toPage) return p - 1;
    if (fromPage > toPage && p >= toPage && p < fromPage) return p + 1;
    return p;
  };

  const resolved = resolveTileGridLayout(items, cols, rows);
  const nextItems: ShortcutItem[] = [];
  for (const t of resolved.tiles) {
    let nextItem = t.item;
    if (t.item.kind === "page") {
      const targetPage = Number(t.item.target);
      if (
        Number.isInteger(targetPage) &&
        targetPage >= 0 &&
        targetPage < MAX_PINNED_GRID_PAGES
      ) {
        nextItem = { ...t.item, target: String(remapPage(targetPage)) };
      }
    }
    const nextPage = remapPage(t.page);
    nextItems.push(withExplicitLayout(nextItem, nextPage, t.col, t.row, t.colSpan, t.rowSpan));
  }

  const normalizedTitles = normalizePinnedPageTitles(pageTitles);
  const nextTitles: Record<string, string> = {};
  for (const [k, v] of Object.entries(normalizedTitles)) {
    const p = Number(k);
    nextTitles[String(remapPage(p))] = v;
  }

  return { items: nextItems, pageTitles: nextTitles };
}

/**
 * Clone tile `tileIdx` into the first open collision-free slot starting on the tile's own page,
 * preserving its spans and visual styling. Returns `null` if out of bounds or at max tile cap.
 */
export function duplicateTileOnGrid(
  items: readonly ShortcutItem[],
  tileIdx: number,
  cols: number,
  rows: number,
): { items: ShortcutItem[]; page: number; col: number; row: number } | null {
  if (
    !Number.isInteger(tileIdx) ||
    tileIdx < 0 ||
    tileIdx >= items.length ||
    items.length >= MAX_PINNED_ITEMS
  ) {
    return null;
  }
  const resolved = resolveTileGridLayout(items, cols, rows);
  const tile = resolved.tiles.find((t) => t.index === tileIdx);
  if (!tile) return null;

  const slot = findFirstOpenSlot(resolved, tile.page, tile.colSpan, tile.rowSpan, cols, rows);
  const packed = materializeResolvedItems(items, resolved);
  const clone = withExplicitLayout(
    tile.item,
    slot.page,
    slot.col,
    slot.row,
    tile.colSpan,
    tile.rowSpan,
  );
  packed.push(clone);
  return { items: packed, page: slot.page, col: slot.col, row: slot.row };
}

/**
 * Materialize the resolved `(page, col, row, col_span, row_span)` layout onto every item
 * for the active Device's `cols × rows` grid, eliminating cross-device reflow drift.
 */
export function packLayoutToGrid(
  items: readonly ShortcutItem[],
  cols: number,
  rows: number,
): ShortcutItem[] {
  const resolved = resolveTileGridLayout(items, cols, rows);
  return resolved.tiles.map((t) =>
    withExplicitLayout(t.item, t.page, t.col, t.row, t.colSpan, t.rowSpan),
  );
}
