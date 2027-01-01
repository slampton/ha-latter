/**
 * Multi-File Photo Upload & Non-Destructive Photo Crop Modals (`#latter-photo-upload-modal`, `#latter-photo-edit-modal`, `D-072`, `D-111`).
 */

import { STUDIO_LIMITS } from "../../constants.js";
import { focusSafe, html, live, nothing, repeat, type TemplateResult } from "../../lib/lit.js";
import { isPhotoUploaded } from "../../state/photo-ops.js";
import type { StudioStore } from "../../state/store.js";
import type { CropPreviewAspect, PhotoCrop } from "../../types.js";
import {
  applyCanvasPanDelta,
  computeCropSourceRect,
  cropPreviewCanvasSize,
  DEFAULT_PHOTO_CROP,
  normalizePhotoCrop,
} from "../../utils/crop-math.js";
import { fmtNumber } from "../../utils/format.js";
import { handleRadioGroupArrowKey, isImeSafeEnter } from "../controls/aria-helpers.js";
import { renderLatterDialog } from "./latter-dialog.js";

export const MAX_PREVIEW_EDGE_PX = 1024;
const MAX_CACHED_CROP_IMAGES = 16;

type DrawablePhotoPreview = ImageBitmap | HTMLCanvasElement | HTMLImageElement;

export interface CachedPhotoPreview {
  source: DrawablePhotoPreview | null;
  naturalWidth: number;
  naturalHeight: number;
  previewWidth: number;
  previewHeight: number;
  loadingImg: HTMLImageElement | null;
  listeners: Set<() => void>;
  disposed: boolean;
}

const loadedImageCache = new Map<string, CachedPhotoPreview>();
const lastCanvasPaintSig = new WeakMap<HTMLCanvasElement, string>();
const pendingCropRafs = new Map<StudioStore, { rafId: number; activeOnly: boolean; root: ShadowRoot }>();
const trackedUploadUrls = new WeakMap<StudioStore, Set<string>>();
const trackedEditUrls = new WeakMap<StudioStore, Set<string>>();
const activeDragMap = new WeakMap<HTMLCanvasElement, { pointerId: number; lastX: number; lastY: number }>();

export function computeBoundedPreviewDims(
  naturalWidth: number,
  naturalHeight: number,
  maxEdge = MAX_PREVIEW_EDGE_PX,
): { width: number; height: number; downscaled: boolean } {
  if (naturalWidth <= 0 || naturalHeight <= 0) return { width: 0, height: 0, downscaled: false };
  const longest = Math.max(naturalWidth, naturalHeight);
  if (longest <= maxEdge) return { width: naturalWidth, height: naturalHeight, downscaled: false };
  const scale = maxEdge / longest;
  return { width: Math.max(1, Math.round(naturalWidth * scale)), height: Math.max(1, Math.round(naturalHeight * scale)), downscaled: true };
}

function releaseHtmlImage(img: HTMLImageElement): void {
  img.onload = null;
  img.onerror = null;
  img.src = "";
}

function disposeCachedPreview(entry: CachedPhotoPreview): void {
  entry.disposed = true;
  entry.listeners.clear();
  if (entry.loadingImg) {
    releaseHtmlImage(entry.loadingImg);
    entry.loadingImg = null;
  }
  const src = entry.source;
  entry.source = null;
  if (!src) return;
  if (typeof (src as { close?: unknown }).close === "function") {
    try { (src as { close: () => void }).close(); } catch { /* ignore */ }
  } else if (typeof HTMLCanvasElement !== "undefined" && src instanceof HTMLCanvasElement) {
    src.width = 0;
    src.height = 0;
  } else if ("src" in src) {
    releaseHtmlImage(src as HTMLImageElement);
  }
}

export function evictLoadedPhotoImage(url: string): void {
  if (!url) return;
  const entry = loadedImageCache.get(url);
  if (!entry) return;
  loadedImageCache.delete(url);
  disposeCachedPreview(entry);
}

export function clearLoadedPhotoImages(): void {
  for (const entry of loadedImageCache.values()) disposeCachedPreview(entry);
  loadedImageCache.clear();
  for (const pending of pendingCropRafs.values()) {
    if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(pending.rafId);
  }
  pendingCropRafs.clear();
}

export function getLoadedPhotoImageCacheSize(): number {
  return loadedImageCache.size;
}

function notifyPreviewListeners(entry: CachedPhotoPreview): void {
  const callbacks = Array.from(entry.listeners);
  entry.listeners.clear();
  for (const cb of callbacks) cb();
}

function setEntryLoadedSource(
  entry: CachedPhotoPreview,
  source: DrawablePhotoPreview,
  natW: number,
  natH: number,
  prevW: number,
  prevH: number,
): void {
  entry.loadingImg = null;
  entry.source = source;
  entry.naturalWidth = natW;
  entry.naturalHeight = natH;
  entry.previewWidth = prevW;
  entry.previewHeight = prevH;
  notifyPreviewListeners(entry);
}

function finalizeDownscaleFallback(
  url: string,
  entry: CachedPhotoPreview,
  img: HTMLImageElement,
  natW: number,
  natH: number,
  dstW: number,
  dstH: number,
): void {
  if (entry.disposed || loadedImageCache.get(url) !== entry) {
    releaseHtmlImage(img);
    entry.loadingImg = null;
    return;
  }
  if (typeof document !== "undefined") {
    const offscreen = document.createElement("canvas");
    offscreen.width = dstW;
    offscreen.height = dstH;
    const ctx = offscreen.getContext("2d");
    if (ctx) {
      ctx.drawImage(img, 0, 0, dstW, dstH);
      releaseHtmlImage(img);
      setEntryLoadedSource(entry, offscreen, natW, natH, dstW, dstH);
      return;
    }
  }
  setEntryLoadedSource(entry, img, natW, natH, natW, natH);
}

export function getOrLoadPhotoPreview(url: string, onLoad: () => void): CachedPhotoPreview | null {
  if (!url || typeof Image === "undefined") return null;
  const existing = loadedImageCache.get(url);
  if (existing) {
    loadedImageCache.delete(url);
    loadedImageCache.set(url, existing);
    if (existing.source && existing.previewWidth > 0 && existing.previewHeight > 0) return existing;
    if (!existing.disposed) existing.listeners.add(onLoad);
    return null;
  }
  if (loadedImageCache.size >= MAX_CACHED_CROP_IMAGES) {
    const firstKey = loadedImageCache.keys().next().value;
    if (firstKey) evictLoadedPhotoImage(firstKey);
  }
  const entry: CachedPhotoPreview = {
    source: null, naturalWidth: 0, naturalHeight: 0, previewWidth: 0, previewHeight: 0,
    loadingImg: null, listeners: new Set([onLoad]), disposed: false,
  };
  loadedImageCache.set(url, entry);

  const img = new Image();
  img.crossOrigin = "anonymous";
  img.decoding = "async";
  entry.loadingImg = img;
  let handled = false;

  const handleLoaded = (): void => {
    if (handled) return;
    handled = true;
    img.onload = null;
    if (entry.disposed || loadedImageCache.get(url) !== entry) {
      releaseHtmlImage(img);
      entry.loadingImg = null;
      return;
    }
    const natW = img.naturalWidth;
    const natH = img.naturalHeight;
    if (natW <= 0 || natH <= 0) {
      evictLoadedPhotoImage(url);
      return;
    }
    const dims = computeBoundedPreviewDims(natW, natH, MAX_PREVIEW_EDGE_PX);
    if (!dims.downscaled) {
      setEntryLoadedSource(entry, img, natW, natH, natW, natH);
      return;
    }
    if (typeof createImageBitmap === "function") {
      void createImageBitmap(img, { resizeWidth: dims.width, resizeHeight: dims.height, resizeQuality: "medium" })
        .then((bitmap) => {
          releaseHtmlImage(img);
          entry.loadingImg = null;
          if (entry.disposed || loadedImageCache.get(url) !== entry) {
            try { bitmap.close?.(); } catch { /* ignore */ }
            return;
          }
          setEntryLoadedSource(entry, bitmap, natW, natH, bitmap.width || dims.width, bitmap.height || dims.height);
        })
        .catch(() => finalizeDownscaleFallback(url, entry, img, natW, natH, dims.width, dims.height));
      return;
    }
    finalizeDownscaleFallback(url, entry, img, natW, natH, dims.width, dims.height);
  };

  img.onload = handleLoaded;
  img.onerror = () => (loadedImageCache.get(url) === entry ? evictLoadedPhotoImage(url) : releaseHtmlImage(img));
  img.src = url;
  if (img.complete && img.naturalWidth > 0) handleLoaded();
  return entry.source && entry.previewWidth > 0 ? entry : null;
}

function paintPreviewCropCanvas(
  canvas: HTMLCanvasElement,
  url: string,
  preview: CachedPhotoPreview | null,
  crop: PhotoCrop,
  aspect: CropPreviewAspect,
): boolean {
  const w = canvas.width;
  const h = canvas.height;
  const sig = `${url}|${preview?.previewWidth ?? 0}x${preview?.previewHeight ?? 0}|${crop.x},${crop.y},${crop.zoom}|${aspect}|${w}x${h}`;
  if (lastCanvasPaintSig.get(canvas) === sig) return false;
  const ctx = canvas.getContext("2d");
  if (!ctx) return false;
  lastCanvasPaintSig.set(canvas, sig);

  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#111111";
  ctx.fillRect(0, 0, w, h);

  if (preview?.source && preview.previewWidth > 0 && preview.previewHeight > 0) {
    const rect = computeCropSourceRect(preview.previewWidth, preview.previewHeight, w, h, crop);
    ctx.save();
    if (aspect === "round") {
      ctx.beginPath();
      ctx.arc(w / 2, h / 2, Math.min(w, h) / 2, 0, Math.PI * 2);
      ctx.clip();
    }
    ctx.drawImage(preview.source, rect.sx, rect.sy, rect.sw, rect.sh, 0, 0, w, h);
    ctx.restore();
  }

  ctx.save();
  if (aspect !== "round") {
    ctx.strokeStyle = "rgba(255, 255, 255, 0.28)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(w / 3, 0); ctx.lineTo(w / 3, h);
    ctx.moveTo((2 * w) / 3, 0); ctx.lineTo((2 * w) / 3, h);
    ctx.moveTo(0, h / 3); ctx.lineTo(w, h / 3);
    ctx.moveTo(0, (2 * h) / 3); ctx.lineTo(w, (2 * h) / 3);
    ctx.stroke();
  }
  if (aspect === "square" || aspect === "round") {
    ctx.strokeStyle = aspect === "round" ? "rgba(255, 255, 255, 0.72)" : "rgba(255, 255, 255, 0.65)";
    ctx.lineWidth = aspect === "round" ? 2 : 1.5;
    if (aspect === "square") ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.arc(w / 2, h / 2, Math.min(w, h) / 2 - (aspect === "round" ? 1 : 2), 0, Math.PI * 2);
    ctx.stroke();
  }
  ctx.restore();
  return true;
}

function cancelCropPaintRaf(store: StudioStore): void {
  const pending = pendingCropRafs.get(store);
  if (!pending) return;
  pendingCropRafs.delete(store);
  if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(pending.rafId);
}

function paintStudioCropCanvasesNow(renderRoot: ShadowRoot, store: StudioStore): void {
  if (store.photoUploadModal.open && !store.photoUploadModal.uploading && store.photoUploadModal.files.length > 0) {
    const modal = store.photoUploadModal;
    const active = modal.files[modal.activeIndex] || modal.files[0];
    const mainCanvas = renderRoot.getElementById("latter-upload-crop-canvas") as HTMLCanvasElement | null;
    if (mainCanvas && active) {
      const expectedUrl = active.objectUrl;
      const preview = getOrLoadPhotoPreview(expectedUrl, () => {
        if (!store.photoUploadModal.open || store.photoUploadModal.uploading || !store.host.isConnected) return;
        const curActive = store.photoUploadModal.files[store.photoUploadModal.activeIndex] || store.photoUploadModal.files[0];
        if (curActive?.objectUrl === expectedUrl) scheduleCropCanvasPaint(renderRoot, store, true);
      });
      if (preview && (active.width !== preview.naturalWidth || active.height !== preview.naturalHeight)) {
        active.width = preview.naturalWidth;
        active.height = preview.naturalHeight;
      }
      paintPreviewCropCanvas(mainCanvas, expectedUrl, preview, active.crop, modal.previewAspect);
    }
  }
  if (store.photoEditModal.open && store.photoEditModal.photoId) {
    const modal = store.photoEditModal;
    const photo = modal.photo ?? store.photoKnownMetaCache.get(modal.photoId) ?? null;
    const editCanvas = renderRoot.getElementById("latter-edit-crop-canvas") as HTMLCanvasElement | null;
    if (editCanvas && photo) {
      const srcUrl = photo.orig_url || photo.thumb_url || "";
      const preview = getOrLoadPhotoPreview(srcUrl, () => {
        if (!store.photoEditModal.open || !store.host.isConnected) return;
        const curPhoto = store.photoEditModal.photo ?? store.photoKnownMetaCache.get(store.photoEditModal.photoId) ?? null;
        if ((curPhoto?.orig_url || curPhoto?.thumb_url || "") === srcUrl) scheduleCropCanvasPaint(renderRoot, store, true);
      });
      paintPreviewCropCanvas(editCanvas, srcUrl, preview, modal.crop, modal.previewAspect);
    }
  }
}

function scheduleCropCanvasPaint(renderRoot: ShadowRoot, store: StudioStore, activeOnly: boolean): void {
  const existing = pendingCropRafs.get(store);
  if (existing) {
    existing.root = renderRoot;
    if (!activeOnly) existing.activeOnly = false;
    return;
  }
  if (typeof requestAnimationFrame !== "function") {
    paintStudioCropCanvasesNow(renderRoot, store);
    return;
  }
  const entry = { rafId: 0, activeOnly, root: renderRoot };
  entry.rafId = requestAnimationFrame(() => {
    pendingCropRafs.delete(store);
    paintStudioCropCanvasesNow(entry.root, store);
  });
  pendingCropRafs.set(store, entry);
}

export function syncPhotoCropCanvases(renderRoot: ShadowRoot, store: StudioStore): void {
  const uploadActive = store.photoUploadModal.open && !store.photoUploadModal.uploading && store.photoUploadModal.files.length > 0;
  const editActive = store.photoEditModal.open && Boolean(store.photoEditModal.photoId);
  if (!uploadActive && !editActive) cancelCropPaintRaf(store);
  else scheduleCropCanvasPaint(renderRoot, store, true);
}

export const syncPhotoUploadCanvas = syncPhotoCropCanvases;
export const syncPhotoEditCanvas = syncPhotoCropCanvases;

function syncTrackedUrlSet(map: WeakMap<StudioStore, Set<string>>, store: StudioStore, nextUrls: Set<string>): void {
  const prev = map.get(store);
  if (prev) {
    for (const url of prev) if (!nextUrls.has(url)) evictLoadedPhotoImage(url);
  }
  map.set(store, nextUrls);
}

function resolveElementShadowRoot(el: Element | null): ShadowRoot | null {
  const root = el?.getRootNode?.();
  return root && typeof (root as ShadowRoot).getElementById === "function" ? (root as ShadowRoot) : null;
}

function renderPhotoCropStage(opts: {
  store: StudioStore;
  canvasId: string;
  hintId: string;
  zoomId: string;
  resetId: string;
  aspect: CropPreviewAspect;
  disabled: boolean;
  getCrop: () => PhotoCrop;
  getDims: () => { width: number; height: number };
  onSelectAspect: (next: CropPreviewAspect) => void;
  onUpdateLive: (next: PhotoCrop, sourceEl: Element | null) => void;
  onCommit: (sourceEl: Element | null) => void;
  onReset: () => void;
}): TemplateResult {
  const { store, aspect, disabled } = opts;
  const canvasSize = cropPreviewCanvasSize(aspect);
  const crop = opts.getCrop();
  const aspectOptions: ReadonlyArray<{ id: CropPreviewAspect; label: string }> = [
    { id: "square", label: store.t("photo_edit.aspect_square") },
    { id: "round", label: store.t("photo_edit.aspect_round") },
    { id: "widescreen", label: store.t("photo_edit.aspect_widescreen") },
  ];
  const onPointerUp = (ev: Event): void => {
    const pev = ev as PointerEvent;
    const canvas = pev.currentTarget as HTMLCanvasElement;
    const wasDragging = activeDragMap.delete(canvas);
    canvas.classList.remove("dragging");
    if (canvas.hasPointerCapture?.(pev.pointerId)) canvas.releasePointerCapture(pev.pointerId);
    if (wasDragging) opts.onCommit(canvas);
  };
  const zoomText = `${fmtNumber(crop.zoom, store.hass, 2, 2)}×`;

  return html`<div
      role="radiogroup"
      aria-label=${store.t("photo_edit.aspect_aria")}
      @keydown=${(ev: KeyboardEvent) => handleRadioGroupArrowKey(ev, aspectOptions.map((o) => o.id), aspect, opts.onSelectAspect)}
      class="segmented"
    >
      ${aspectOptions.map(
        (opt) => html`<button type="button" role="radio" aria-checked=${aspect === opt.id ? "true" : "false"} tabindex=${aspect === opt.id ? "0" : "-1"} @click=${() => opts.onSelectAspect(opt.id)} class=${aspect === opt.id ? "active" : ""}>${opt.label}</button>`,
      )}
    </div>
    <canvas
      id=${opts.canvasId}
      role="application"
      tabindex="0"
      aria-label=${store.t("photo_edit.crop_canvas_aria")}
      aria-describedby=${opts.hintId}
      width=${String(canvasSize.width)}
      height=${String(canvasSize.height)}
      @pointerdown=${(ev: PointerEvent) => {
        if (disabled) return;
        const canvas = ev.currentTarget as HTMLCanvasElement;
        canvas.setPointerCapture?.(ev.pointerId);
        canvas.classList.add("dragging");
        activeDragMap.set(canvas, { pointerId: ev.pointerId, lastX: ev.clientX, lastY: ev.clientY });
      }}
      @pointermove=${(ev: PointerEvent) => {
        if (disabled) return;
        const canvas = ev.currentTarget as HTMLCanvasElement;
        const drag = activeDragMap.get(canvas);
        if (!drag || drag.pointerId !== ev.pointerId) return;
        const dx = ev.clientX - drag.lastX;
        const dy = ev.clientY - drag.lastY;
        if (dx === 0 && dy === 0) return;
        drag.lastX = ev.clientX;
        drag.lastY = ev.clientY;
        const rect = canvas.getBoundingClientRect();
        const dims = opts.getDims();
        opts.onUpdateLive(
          applyCanvasPanDelta(
            opts.getCrop(),
            dx * (rect.width > 0 ? canvas.width / rect.width : 1),
            dy * (rect.height > 0 ? canvas.height / rect.height : 1),
            dims.width || canvas.width,
            dims.height || canvas.height,
            canvas.width,
            canvas.height,
          ),
          canvas,
        );
      }}
      @pointerup=${onPointerUp}
      @pointercancel=${onPointerUp}
      @lostpointercapture=${onPointerUp}
      @keydown=${(ev: KeyboardEvent) => {
        if (disabled) return;
        const canvas = ev.currentTarget as HTMLCanvasElement;
        if (ev.key === "Home" || ev.key === "0") {
          ev.preventDefault();
          opts.onUpdateLive({ ...DEFAULT_PHOTO_CROP, zoom: opts.getCrop().zoom }, canvas);
          opts.onCommit(canvas);
          store.announcePolite(store.t("photo_edit.crop_centered"));
          return;
        }
        const step = ev.shiftKey ? 24 : 8;
        const dx = ev.key === "ArrowLeft" ? step : ev.key === "ArrowRight" ? -step : 0;
        const dy = ev.key === "ArrowUp" ? step : ev.key === "ArrowDown" ? -step : 0;
        if (dx === 0 && dy === 0) return;
        ev.preventDefault();
        const dims = opts.getDims();
        const next = applyCanvasPanDelta(opts.getCrop(), dx, dy, dims.width, dims.height, canvas.width, canvas.height);
        opts.onUpdateLive(next, canvas);
        opts.onCommit(canvas);
        store.announcePolite(store.t("photo_edit.crop_panned", { x: Math.round(next.x * 100), y: Math.round(next.y * 100) }));
      }}
      class="crop-canvas ${aspect === "round" ? "round" : ""}"
    ></canvas>
    <p id=${opts.hintId} class="row-description">${store.t("photo_edit.crop_hint")}</p>
    <div class="crop-controls-row">
      <div class="crop-zoom-control">
        <label for=${opts.zoomId}>${store.t("photo_edit.zoom_label")}</label>
        <input
          type="range"
          id=${opts.zoomId}
          min="1"
          max="3"
          step="0.05"
          aria-valuetext=${live(zoomText)}
          ?disabled=${disabled}
          .value=${live(String(crop.zoom))}
          @input=${(ev: Event) => {
            const inputEl = ev.currentTarget as HTMLInputElement;
            const nextCrop = normalizePhotoCrop({ ...opts.getCrop(), zoom: Number(inputEl.value) || 1 });
            const fmt = `${fmtNumber(nextCrop.zoom, store.hass, 2, 2)}×`;
            inputEl.setAttribute("aria-valuetext", fmt);
            const readout = inputEl.parentElement?.querySelector(".kv-value");
            if (readout) readout.textContent = fmt;
            opts.onUpdateLive(nextCrop, inputEl);
          }}
          @change=${(ev: Event) => opts.onCommit(ev.currentTarget as Element)}
        />
        <span class="kv-value" .textContent=${live(zoomText)}></span>
      </div>
      <button type="button" id=${opts.resetId} ?disabled=${disabled} @click=${opts.onReset} class="btn btn-text btn-compact">
        ${store.t("photo_edit.reset_crop")}
      </button>
    </div>`;
}

export function renderPhotoUploadDialogBody(store: StudioStore, close: () => void): TemplateResult {
  const modal = store.photoUploadModal;
  const uploadBusy = Boolean(modal.uploading || modal.creatingCollection);
  const collections = store.state?.photo_collections || [];
  const active = modal.files[modal.activeIndex] || modal.files[0] || null;
  const canvasSize = cropPreviewCanvasSize(modal.previewAspect);

  const updateActiveItem = (patch: Partial<{ name: string; crop: PhotoCrop }>): void => {
    if (!active) return;
    const files = store.photoUploadModal.files.map((item, idx) => (idx === store.photoUploadModal.activeIndex ? { ...item, ...patch } : item));
    store.photoUploadModal = { ...store.photoUploadModal, files };
    store.host.requestUpdate();
  };
  const updateActiveCropLive = (nextCrop: PhotoCrop, sourceEl: Element | null): void => {
    const curActive = store.photoUploadModal.files[store.photoUploadModal.activeIndex] || store.photoUploadModal.files[0];
    if (!curActive) return;
    curActive.crop = nextCrop;
    const root = resolveElementShadowRoot(sourceEl);
    if (root) scheduleCropCanvasPaint(root, store, true);
    else updateActiveItem({ crop: nextCrop });
  };
  const commitActiveCrop = (sourceEl: Element | null): void => {
    const curActive = store.photoUploadModal.files[store.photoUploadModal.activeIndex] || store.photoUploadModal.files[0];
    if (!curActive) return;
    const root = resolveElementShadowRoot(sourceEl);
    if (root) {
      cancelCropPaintRaf(store);
      paintStudioCropCanvasesNow(root, store);
    }
    updateActiveItem({ crop: { ...curActive.crop } });
  };

  const onTriggerFilePicker = (ev: Event): void => {
    ((ev.currentTarget as HTMLElement | null)?.closest(".dialog-body")?.querySelector("#input-photo-upload-files") as HTMLInputElement | null)?.click();
  };
  const onDragOver = (ev: Event): void => {
    ev.preventDefault();
    if (!store.photoUploadModal.draggingFiles) {
      store.photoUploadModal = { ...store.photoUploadModal, draggingFiles: true };
      store.host.requestUpdate();
    }
  };
  const onDragLeave = (): void => {
    if (store.photoUploadModal.draggingFiles) {
      store.photoUploadModal = { ...store.photoUploadModal, draggingFiles: false };
      store.host.requestUpdate();
    }
  };
  const onDrop = (ev: Event): void => {
    ev.preventDefault();
    const dev = ev as DragEvent;
    store.photoUploadModal = { ...store.photoUploadModal, draggingFiles: false };
    if (dev.dataTransfer?.files?.length) store.entity.stageUploadFiles(dev.dataTransfer.files);
    else store.host.requestUpdate();
  };

  const uploadBtnLabel =
    modal.files.length === 1
      ? store.t("photo_upload.upload_all_one")
      : store.t("photo_upload.upload_all_many", { count: fmtNumber(modal.files.length, store.hass, 0) });

  return html`<div class="dialog-body">
    <div class="dialog-header-row">
      <h1 id="latter-photo-upload-title" class="dialog-title">${store.t("photo_upload.title")}</h1>
      ${modal.files.length > 0 && !modal.uploading
        ? html`<button type="button" id="btn-upload-add-more" @click=${onTriggerFilePicker} class="btn btn-secondary btn-compact">${store.t("photo_upload.add_more")}</button>`
        : nothing}
    </div>
    <input
      type="file"
      id="input-photo-upload-files"
      tabindex="-1"
      accept="image/*"
      multiple
      aria-label=${store.t("photo_upload.choose_files")}
      @change=${(ev: Event) => {
        const input = ev.currentTarget as HTMLInputElement;
        if (input.files?.length) {
          store.entity.stageUploadFiles(input.files);
          input.value = "";
        }
      }}
      class="offscreen"
    />
    ${modal.files.length === 0
      ? html`<button type="button" id="photo-upload-dropzone" @click=${onTriggerFilePicker} @dragover=${onDragOver} @dragleave=${onDragLeave} @drop=${onDrop} class="crop-dropzone ${modal.draggingFiles ? "dragging" : ""}">
          <strong>${store.t("photo_upload.dropzone_title")}</strong>
          <span class="row-description">${store.t("photo_upload.dropzone_hint")}</span>
          <span class="btn btn-secondary btn-compact">${store.t("photo_upload.choose_files")}</span>
        </button>`
      : html`<div class="crop-stage-wrap" @dragover=${onDragOver} @dragleave=${onDragLeave} @drop=${onDrop}>
          ${renderPhotoCropStage({
            store,
            canvasId: "latter-upload-crop-canvas",
            hintId: "upload-crop-hint",
            zoomId: "upload-crop-zoom",
            resetId: "btn-upload-reset-crop",
            aspect: modal.previewAspect,
            disabled: modal.uploading,
            getCrop: () => (store.photoUploadModal.files[store.photoUploadModal.activeIndex] || store.photoUploadModal.files[0])?.crop || { ...DEFAULT_PHOTO_CROP },
            getDims: () => {
              const cur = store.photoUploadModal.files[store.photoUploadModal.activeIndex] || store.photoUploadModal.files[0];
              const cached = cur?.objectUrl ? loadedImageCache.get(cur.objectUrl) : null;
              return { width: cached?.naturalWidth || cur?.width || canvasSize.width, height: cached?.naturalHeight || cur?.height || canvasSize.height };
            },
            onSelectAspect: (previewAspect) => {
              store.photoUploadModal = { ...store.photoUploadModal, previewAspect };
              store.host.requestUpdate();
            },
            onUpdateLive: updateActiveCropLive,
            onCommit: commitActiveCrop,
            onReset: () => updateActiveItem({ crop: { ...DEFAULT_PHOTO_CROP } }),
          })}
        </div>
        <div class="stacked-field">
          <label for="upload-photo-name">${store.t("photo_edit.name_label")}</label>
          <input type="text" id="upload-photo-name" maxlength=${String(STUDIO_LIMITS.photo_name_max_len)} placeholder=${store.t("photo_edit.name_placeholder")} ?disabled=${modal.uploading} .value=${focusSafe(active?.name || "")} @input=${(ev: Event) => updateActiveItem({ name: (ev.currentTarget as HTMLInputElement).value })} />
        </div>
        ${modal.files.length > 1
          ? html`<div class="crop-filmstrip" role="list">
              ${repeat(
                modal.files,
                (item) => item.id,
                (item, idx) => html`<div role="listitem" class="crop-filmstrip-item ${idx === modal.activeIndex ? "active" : ""}">
                  <button type="button" aria-label=${store.t("photo_upload.select_staged_aria", { name: item.name })} aria-current=${idx === modal.activeIndex ? "true" : nothing} ?disabled=${modal.uploading} @click=${() => { store.photoUploadModal = { ...store.photoUploadModal, activeIndex: idx }; store.host.requestUpdate(); }} class="crop-filmstrip-btn">
                    <img id=${`latter-upload-thumb-${item.id}`} src=${item.objectUrl} loading="lazy" decoding="async" width="56" height="56" alt="" class="crop-filmstrip-thumb" />
                  </button>
                  ${!modal.uploading
                    ? html`<button type="button" aria-label=${store.t("photo_upload.remove_staged_aria", { name: item.name })} @click=${() => store.entity.removeStagedUpload(idx)} class="crop-filmstrip-remove">×</button>`
                    : nothing}
                </div>`,
              )}
            </div>`
          : nothing}
        <div class="stacked-field">
          <label for="upload-photo-collection">${store.t("photo_upload.collection_label")}</label>
          <div class="input-action-row">
            <select id="upload-photo-collection" ?disabled=${uploadBusy} .value=${live(modal.collectionId)} @change=${(ev: Event) => { store.photoUploadModal = { ...store.photoUploadModal, collectionId: (ev.currentTarget as HTMLSelectElement).value }; store.host.requestUpdate(); }}>
              <option value="" .selected=${live(!modal.collectionId)}>${store.t("photo_upload.no_collection")}</option>
              ${collections.map((col) => html`<option value=${col.id} .selected=${live(modal.collectionId === col.id)}>${col.name}</option>`)}
            </select>
            ${!modal.newCollectionOpen
              ? html`<button type="button" id="btn-upload-new-collection" ?disabled=${uploadBusy} @click=${() => { store.photoUploadModal = { ...store.photoUploadModal, newCollectionOpen: true, newCollectionName: "" }; store.host.requestUpdate(); }} class="btn btn-secondary btn-compact">${store.t("photos.new_collection_btn")}</button>`
              : nothing}
          </div>
          ${modal.newCollectionOpen
            ? html`<div class="input-action-row">
                <input
                  type="text"
                  id="input-upload-new-collection-name"
                  maxlength=${String(STUDIO_LIMITS.photo_collection_name_max_len)}
                  aria-label=${store.t("photos.new_collection_btn")}
                  placeholder=${store.t("photos.new_collection_placeholder")}
                  ?disabled=${uploadBusy}
                  .value=${focusSafe(modal.newCollectionName)}
                  @input=${(ev: Event) => { store.photoUploadModal = { ...store.photoUploadModal, newCollectionName: (ev.currentTarget as HTMLInputElement).value }; store.host.requestUpdate(); }}
                  @keydown=${(ev: KeyboardEvent) => {
                    if (isImeSafeEnter(ev)) {
                      ev.preventDefault();
                      void store.entity.createUploadCollection();
                    } else if (ev.key === "Escape") {
                      ev.preventDefault();
                      ev.stopPropagation();
                      store.photoUploadModal = { ...store.photoUploadModal, newCollectionOpen: false, newCollectionName: "" };
                      store.host.requestUpdate();
                    }
                  }}
                />
                <button type="button" id="btn-upload-create-collection" ?disabled=${uploadBusy || !modal.newCollectionName.trim()} @click=${() => void store.entity.createUploadCollection()} class="btn btn-secondary btn-compact">${store.t("photos.create_collection")}</button>
                <button type="button" id="btn-upload-cancel-collection" ?disabled=${uploadBusy} @click=${() => { store.photoUploadModal = { ...store.photoUploadModal, newCollectionOpen: false, newCollectionName: "" }; store.host.requestUpdate(); }} class="btn btn-text btn-compact">${store.t("action.cancel")}</button>
              </div>`
            : nothing}
        </div>
        ${modal.uploading
          ? html`<div class="stack">
              <div class="photo-upload-status"><span>${store.t("photo_upload.uploading_progress", { current: fmtNumber(modal.currentIndex, store.hass, 0), total: fmtNumber(modal.totalCount || modal.files.length, store.hass, 0), percent: fmtNumber(modal.currentPercent, store.hass, 0) })}</span></div>
              <progress aria-label=${store.t("wp_gallery.upload_progress_aria")} max="100" value=${String(modal.currentPercent)} class="upload-progress"></progress>
            </div>`
          : nothing}`}
    <div class="dialog-actions">
      <button type="button" ?disabled=${uploadBusy} @click=${close} class="btn btn-secondary">${store.t("action.cancel")}</button>
      <button type="button" id="btn-upload-submit-all" ?disabled=${uploadBusy || modal.files.length === 0 || !store.can("photos.write")} @click=${() => void store.entity.uploadAllStagedPhotos()} class="btn btn-primary">
        ${modal.uploading ? store.t("wp_gallery.uploading") : uploadBtnLabel}
      </button>
    </div>
  </div>`;
}

export function renderPhotoUploadDialog(store: StudioStore): TemplateResult {
  const modal = store.photoUploadModal;
  const uploadBusy = Boolean(modal.uploading || modal.creatingCollection);
  syncTrackedUrlSet(trackedUploadUrls, store, modal.open ? new Set(modal.files.map((f) => f.objectUrl).filter(Boolean)) : new Set());
  const close = (): void => {
    if (store.photoUploadModal.open && !store.photoUploadModal.uploading && !store.photoUploadModal.creatingCollection) {
      store.entity.closePhotoUploadModal();
    }
  };
  return renderLatterDialog({
    id: "latter-photo-upload-modal",
    dialogClass: "photo-dialog",
    open: modal.open,
    suspended: store.confirmModal.open,
    busy: uploadBusy,
    labelledBy: "latter-photo-upload-title",
    errorMessage: store.modalError,
    politeText: store.politeAnnouncement,
    assertiveText: store.assertiveAnnouncement,
    onRequestClose: close,
    onAfterOpenSync: () => { if (store.host.shadowRoot) syncPhotoCropCanvases(store.host.shadowRoot, store); },
    body: modal.open ? renderPhotoUploadDialogBody(store, close) : nothing,
  });
}

export function renderPhotoEditDialogBody(store: StudioStore, close: () => void): TemplateResult {
  const modal = store.photoEditModal;
  const photo = modal.photo ?? store.photoKnownMetaCache.get(modal.photoId) ?? null;
  const vanished = !photo;
  const uploaded = photo ? isPhotoUploaded(photo) : false;
  const collections = store.state?.photo_collections || [];
  const isReadOnlyBuiltIn = !vanished && !uploaded && collections.length === 0;
  const canvasSize = cropPreviewCanvasSize(modal.previewAspect);

  const updateEditCropLive = (nextCrop: PhotoCrop, sourceEl: Element | null): void => {
    store.photoEditModal = { ...store.photoEditModal, crop: nextCrop };
    const root = resolveElementShadowRoot(sourceEl);
    if (root) scheduleCropCanvasPaint(root, store, true);
    else store.host.requestUpdate();
  };
  const commitEditCrop = (sourceEl: Element | null): void => {
    const root = resolveElementShadowRoot(sourceEl);
    if (root) {
      cancelCropPaintRaf(store);
      paintStudioCropCanvasesNow(root, store);
    }
    store.host.requestUpdate();
  };

  return html`<div class="dialog-body">
    <div class="dialog-header-row">
      <h1 id="latter-photo-edit-title" class="dialog-title">${store.t("photo_edit.title")}</h1>
      ${photo?.width && photo?.height
        ? html`<span class="chip">${store.t("photo_edit.dimensions_meta", { width: fmtNumber(photo.width, store.hass, 0), height: fmtNumber(photo.height, store.hass, 0) })}</span>`
        : nothing}
    </div>
    ${vanished
      ? html`<div role="alert" class="alert alert-warning"><div class="alert-body"><span>${store.t("photo_edit.vanished")}</span></div></div>`
      : uploaded
        ? html`<div class="crop-stage-wrap">
              ${renderPhotoCropStage({
                store,
                canvasId: "latter-edit-crop-canvas",
                hintId: "edit-crop-hint",
                zoomId: "edit-crop-zoom",
                resetId: "btn-edit-reset-crop",
                aspect: modal.previewAspect,
                disabled: modal.busy,
                getCrop: () => store.photoEditModal.crop,
                getDims: () => {
                  const srcUrl = photo?.orig_url || photo?.thumb_url || "";
                  const cached = srcUrl ? loadedImageCache.get(srcUrl) : null;
                  return { width: cached?.naturalWidth || photo?.width || canvasSize.width, height: cached?.naturalHeight || photo?.height || canvasSize.height };
                },
                onSelectAspect: (previewAspect) => { store.photoEditModal = { ...store.photoEditModal, previewAspect }; store.host.requestUpdate(); },
                onUpdateLive: updateEditCropLive,
                onCommit: commitEditCrop,
                onReset: () => { store.photoEditModal = { ...store.photoEditModal, crop: { ...DEFAULT_PHOTO_CROP } }; store.host.requestUpdate(); },
              })}
            </div>
            <div class="stacked-field">
              <label for="edit-photo-name">${store.t("photo_edit.name_label")}</label>
              <input type="text" id="edit-photo-name" maxlength=${String(STUDIO_LIMITS.photo_name_max_len)} placeholder=${store.t("photo_edit.name_placeholder")} ?disabled=${modal.busy} .value=${focusSafe(modal.name)} @input=${(ev: Event) => { store.photoEditModal = { ...store.photoEditModal, name: (ev.currentTarget as HTMLInputElement).value }; }} />
            </div>`
        : html`<div class="photo-pool-preview">
            ${photo?.thumb_url ? html`<img src=${photo.thumb_url} alt=${photo.name || photo.id} class="photo-pool-thumb" />` : nothing}
            <div class="photo-pool-info">
              <span class="photo-pool-title">${photo?.name || modal.photoId}</span>
              <span class="photo-pool-meta">${store.t("wp_gallery.builtin")}</span>
            </div>
          </div>`}
    ${photo?.media_source_path ? html`<p class="help-text">${store.t("photo_edit.source_media", { path: photo.media_source_path })}</p>` : nothing}
    ${!vanished
      ? html`<div class="stacked-field">
          <span class="field-label">${store.t("photo_edit.collections_label")}</span>
          ${collections.length > 0
            ? html`<div role="group" aria-label=${store.t("photo_edit.collections_label")} class="pill-list">
                ${collections.map((col) => {
                  const on = modal.collections.includes(col.id);
                  return html`<span class="pill ${on ? "enabled" : ""}">
                    <button type="button" aria-pressed=${on ? "true" : "false"} ?disabled=${modal.busy} @click=${() => { store.photoEditModal = { ...store.photoEditModal, collections: on ? modal.collections.filter((id) => id !== col.id) : [...modal.collections, col.id] }; store.host.requestUpdate(); }} class="pill-toggle">${col.name}</button>
                  </span>`;
                })}
              </div>`
            : html`<p class="row-description">${store.t("photo_edit.collections_empty")}</p>`}
        </div>`
      : nothing}
    <div class="dialog-actions ${uploaded ? "with-secondary" : ""}">
      ${uploaded
        ? html`<button type="button" id="btn-edit-delete-photo" ?disabled=${modal.busy || !store.can("photos.write")} @click=${() => { const pid = modal.photoId; const pname = modal.name || photo?.name || pid; close(); store.entity.requestDeletePhoto(pid, pname); }} class="btn btn-danger">${store.t("action.delete")}</button>`
        : nothing}
      <div class="dialog-actions-end">
        <button type="button" ?disabled=${modal.busy} @click=${close} class="btn btn-secondary">${vanished ? store.t("action.close") : store.t("action.cancel")}</button>
        ${!vanished
          ? html`<button type="button" id="btn-edit-save-photo" ?disabled=${modal.busy || isReadOnlyBuiltIn || !store.can("photos.write")} @click=${() => void store.entity.savePhotoEditModal()} class="btn btn-primary">${store.t("action.save")}</button>`
          : nothing}
      </div>
    </div>
  </div>`;
}

export function renderPhotoEditDialog(store: StudioStore): TemplateResult {
  const modal = store.photoEditModal;
  const isOpen = Boolean(modal.open && modal.photoId);
  const nextUrls = new Set<string>();
  if (isOpen) {
    if (modal.photo?.orig_url) nextUrls.add(modal.photo.orig_url);
    if (modal.photo?.thumb_url) nextUrls.add(modal.photo.thumb_url);
  }
  syncTrackedUrlSet(trackedEditUrls, store, nextUrls);
  const close = (): void => {
    if (store.photoEditModal.open && !store.photoEditModal.busy) store.entity.closePhotoEditModal();
  };
  return renderLatterDialog({
    id: "latter-photo-edit-modal",
    dialogClass: "photo-dialog",
    open: isOpen,
    suspended: store.confirmModal.open,
    busy: modal.busy,
    labelledBy: "latter-photo-edit-title",
    errorMessage: store.modalError,
    politeText: store.politeAnnouncement,
    assertiveText: store.assertiveAnnouncement,
    onRequestClose: close,
    onAfterOpenSync: () => { if (store.host.shadowRoot) syncPhotoCropCanvases(store.host.shadowRoot, store); },
    body: isOpen ? renderPhotoEditDialogBody(store, close) : nothing,
  });
}
