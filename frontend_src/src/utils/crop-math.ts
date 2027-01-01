/**
 * Pure non-destructive focal-point crop math (`D-072`). Mirrors `wallpapers/models.py:compute_crop_box()`.
 */

export interface PhotoCrop {
  x: number;
  y: number;
  zoom: number;
}

export interface CropSourceRect {
  sx: number;
  sy: number;
  sw: number;
  sh: number;
}

export type CropPreviewAspect = "square" | "round" | "widescreen";

export const DEFAULT_PHOTO_CROP: Readonly<PhotoCrop> = { x: 0.5, y: 0.5, zoom: 1 };

export function clampNum(val: number, min: number, max: number): number {
  return !Number.isFinite(val) || val < min ? min : val > max ? max : val;
}

export function normalizePhotoCrop(raw?: Partial<PhotoCrop> | null): PhotoCrop {
  return {
    x: clampNum(Number(raw?.x ?? 0.5), 0, 1),
    y: clampNum(Number(raw?.y ?? 0.5), 0, 1),
    zoom: clampNum(Number(raw?.zoom ?? 1), 1, 3),
  };
}

export function computeCropSourceRect(
  srcW: number,
  srcH: number,
  dstW: number,
  dstH: number,
  crop: PhotoCrop,
): CropSourceRect {
  const safeSrcW = Number.isFinite(srcW) && srcW >= 1 ? srcW : 1;
  const safeSrcH = Number.isFinite(srcH) && srcH >= 1 ? srcH : 1;
  const dstAspect = (Number.isFinite(dstW) && dstW >= 1 ? dstW : 1) / (Number.isFinite(dstH) && dstH >= 1 ? dstH : 1);
  const zoom = clampNum(crop.zoom, 1, 3);
  const wider = safeSrcW / safeSrcH > dstAspect;
  const baseW = wider ? safeSrcH * dstAspect : safeSrcW;
  const baseH = wider ? safeSrcH : safeSrcW / dstAspect;
  const sw = Math.min(safeSrcW, baseW / zoom);
  const sh = Math.min(safeSrcH, baseH / zoom);
  const sx = clampNum(clampNum(crop.x, 0, 1) * safeSrcW - sw / 2, 0, Math.max(0, safeSrcW - sw));
  const sy = clampNum(clampNum(crop.y, 0, 1) * safeSrcH - sh / 2, 0, Math.max(0, safeSrcH - sh));
  return { sx, sy, sw, sh };
}

export function applyCanvasPanDelta(
  crop: PhotoCrop,
  dxPx: number,
  dyPx: number,
  srcW: number,
  srcH: number,
  canvasW: number,
  canvasH: number,
): PhotoCrop {
  if (srcW <= 0 || srcH <= 0 || canvasW <= 0 || canvasH <= 0) return normalizePhotoCrop(crop);
  const rect = computeCropSourceRect(srcW, srcH, canvasW, canvasH, crop);
  const halfFracX = rect.sw / (2 * srcW);
  const halfFracY = rect.sh / (2 * srcH);
  const curCenterX = (rect.sx + rect.sw / 2) / srcW;
  const curCenterY = (rect.sy + rect.sh / 2) / srcH;
  const nextX = clampNum(curCenterX - (dxPx / canvasW) * (rect.sw / srcW), Math.min(0.5, halfFracX), Math.max(0.5, 1 - halfFracX));
  const nextY = clampNum(curCenterY - (dyPx / canvasH) * (rect.sh / srcH), Math.min(0.5, halfFracY), Math.max(0.5, 1 - halfFracY));
  return {
    x: Math.round(nextX * 1000) / 1000,
    y: Math.round(nextY * 1000) / 1000,
    zoom: clampNum(crop.zoom, 1, 3),
  };
}

export function cropPreviewCanvasSize(aspect: CropPreviewAspect): { width: number; height: number } {
  return aspect === "widescreen" ? { width: 320, height: 180 } : { width: 260, height: 260 };
}
