/**
 * Custom HSV Color Wheel Modal (`#latter-cw-modal`).
 * - Short-circuits closed `<dialog>` body
 * - Uses per-store `store.colorWheelModal.painted` flag (zero module-global state)
 * - Uses component-scoped pointer capture on `<canvas>` and `focusSafe` text inputs
 */

import { STUDIO_LIMITS } from "../../constants.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import {
  defaultThemeHex,
  hsvToHex,
  hsvToRgbJS,
  isValidHexColor,
} from "../../utils/format.js";
import { createDialogBackdropHandlers, isDialogSuspended } from "../controls/aria-helpers.js";

function paintHsvColorWheel(canvas: HTMLCanvasElement): void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const size = canvas.width;
  const radius = size / 2;
  const img = ctx.createImageData(size, size);
  const data = img.data;
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const dx = x - radius;
      const dy = y - radius;
      const dist = Math.sqrt(dx * dx + dy * dy);
      const idx = (y * size + x) * 4;
      if (dist > radius) {
        data[idx + 3] = 0;
        continue;
      }
      const sat = Math.min(1, dist / radius);
      const angle = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
      const [r, g, b] = hsvToRgbJS(angle, sat, 1);
      data[idx] = r;
      data[idx + 1] = g;
      data[idx + 2] = b;
      data[idx + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
}

function pickWheelHexFromEvent(canvas: HTMLCanvasElement, ev: PointerEvent): string | null {
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return null;
  const cx = rect.width / 2;
  const cy = rect.height / 2;
  const dx = ev.clientX - rect.left - cx;
  const dy = ev.clientY - rect.top - cy;
  const radius = Math.min(cx, cy);
  const sat = Math.min(1, Math.sqrt(dx * dx + dy * dy) / radius);
  const angle = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
  return hsvToHex(angle, sat, 1);
}

interface ColorWheelRafState {
  rafId: number | null;
  pendingHex: string | null;
}

const colorWheelRafByStore = new WeakMap<StudioStore, ColorWheelRafState>();

function getColorWheelRafState(store: StudioStore): ColorWheelRafState {
  let st = colorWheelRafByStore.get(store);
  if (!st) {
    st = { rafId: null, pendingHex: null };
    colorWheelRafByStore.set(store, st);
  }
  return st;
}

export function cancelColorWheelRaf(store: StudioStore): void {
  const st = colorWheelRafByStore.get(store);
  if (st) {
    if (st.rafId !== null && typeof cancelAnimationFrame === "function") {
      cancelAnimationFrame(st.rafId);
    }
    st.rafId = null;
    st.pendingHex = null;
  }
  store.cancelTransientTimer("color_wheel_raf");
}

function flushColorWheelHex(store: StudioStore, st: ColorWheelRafState): void {
  const nextHex = st.pendingHex;
  st.pendingHex = null;
  if (
    nextHex &&
    store.colorWheelModal.open &&
    store.host.isConnected !== false &&
    nextHex !== store.colorWheelModal.hex
  ) {
    store.colorWheelModal = { ...store.colorWheelModal, hex: nextHex };
    store.host.requestUpdate();
  }
}

export function syncColorWheelCanvas(renderRoot: ShadowRoot, store: StudioStore): void {
  if (store.colorWheelModal.open && !store.colorWheelModal.painted) {
    const canvas = renderRoot.getElementById("latter-cw-canvas") as HTMLCanvasElement | null;
    if (canvas) {
      paintHsvColorWheel(canvas);
      store.colorWheelModal.painted = true;
    }
  } else if (!store.colorWheelModal.open) {
    cancelColorWheelRaf(store);
    if (store.colorWheelModal.painted) {
      store.colorWheelModal.painted = false;
    }
  }
}

export function renderColorWheelDialog(store: StudioStore): TemplateResult {
  const modal = store.colorWheelModal;

  const close = (): void => {
    if (store.colorWheelModal.open && !store.colorWheelModal.busy) {
      cancelColorWheelRaf(store);
      store.clearFieldError("latter-cw-hex");
      store.tools.closeColorWheelModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close, () => store.colorWheelModal.busy);

  if (!modal.open) {
    return html`<dialog
      id="latter-cw-modal"
      aria-labelledby="latter-cw-title"
      closedby=${modal.busy ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  const onCwPointerDown = (ev: Event): void => {
    const pev = ev as PointerEvent;
    const canvas = pev.currentTarget as HTMLCanvasElement;
    canvas.setPointerCapture?.(pev.pointerId);
    const hex = pickWheelHexFromEvent(canvas, pev);
    if (hex && hex !== store.colorWheelModal.hex) {
      cancelColorWheelRaf(store);
      store.colorWheelModal = { ...store.colorWheelModal, hex };
      store.host.requestUpdate();
    }
  };

  const onCwPointerMove = (ev: Event): void => {
    const pev = ev as PointerEvent;
    if (pev.buttons === 0) return;
    const canvas = pev.currentTarget as HTMLCanvasElement;
    const hex = pickWheelHexFromEvent(canvas, pev);
    if (!hex) return;
    const st = getColorWheelRafState(store);
    const currentHex = st.pendingHex ?? store.colorWheelModal.hex;
    if (hex === currentHex) return;
    st.pendingHex = hex;
    if (st.rafId === null) {
      if (typeof requestAnimationFrame === "function") {
        store.registerTransientTimer("color_wheel_raf", () => cancelColorWheelRaf(store));
        st.rafId = requestAnimationFrame(() => {
          st.rafId = null;
          flushColorWheelHex(store, st);
          store.cancelTransientTimer("color_wheel_raf");
        });
      } else {
        flushColorWheelHex(store, st);
      }
    }
  };

  const onCwPointerUp = (ev: Event): void => {
    const pev = ev as PointerEvent;
    const canvas = pev.currentTarget as HTMLCanvasElement;
    if (canvas.hasPointerCapture?.(pev.pointerId)) {
      canvas.releasePointerCapture(pev.pointerId);
    }
    const st = colorWheelRafByStore.get(store);
    if (st) {
      if (st.rafId !== null && typeof cancelAnimationFrame === "function") {
        cancelAnimationFrame(st.rafId);
      }
      st.rafId = null;
      flushColorWheelHex(store, st);
      store.cancelTransientTimer("color_wheel_raf");
    }
  };

  const scheduleNativeColorRaf = (rawHex: string): void => {
    const hex = rawHex.toUpperCase();
    store.clearFieldError("latter-cw-hex");
    const st = getColorWheelRafState(store);
    const currentHex = st.pendingHex ?? store.colorWheelModal.hex;
    if (hex === currentHex) return;
    st.pendingHex = hex;
    if (st.rafId === null) {
      if (typeof requestAnimationFrame === "function") {
        store.registerTransientTimer("color_wheel_raf", () => cancelColorWheelRaf(store));
        st.rafId = requestAnimationFrame(() => {
          st.rafId = null;
          flushColorWheelHex(store, st);
          store.cancelTransientTimer("color_wheel_raf");
        });
      } else {
        flushColorWheelHex(store, st);
      }
    }
  };

  const onCwNativeInput = (ev: Event): void => {
    scheduleNativeColorRaf((ev.currentTarget as HTMLInputElement).value);
  };

  const onCwNativeChange = (ev: Event): void => {
    const hex = (ev.currentTarget as HTMLInputElement).value.toUpperCase();
    cancelColorWheelRaf(store);
    store.clearFieldError("latter-cw-hex");
    if (hex !== store.colorWheelModal.hex) {
      store.colorWheelModal = { ...store.colorWheelModal, hex };
      store.host.requestUpdate();
    }
  };

  const onCwHexInput = (ev: Event): void => {
    const raw = (ev.currentTarget as HTMLInputElement).value.toUpperCase();
    if (isValidHexColor(raw)) {
      store.clearFieldError("latter-cw-hex");
    }
    store.colorWheelModal = { ...store.colorWheelModal, hex: raw };
    store.host.requestUpdate();
  };

  const onCwNameInput = (ev: Event): void => {
    store.colorWheelModal = {
      ...store.colorWheelModal,
      name: (ev.currentTarget as HTMLInputElement).value,
    };
  };

  const cwHexValid = isValidHexColor(modal.hex);
  const cwValidHex = cwHexValid ? modal.hex : defaultThemeHex(store.host);
  const cwHexErr = store.fieldErrors["latter-cw-hex"] || "";
  const cwHexInvalid = Boolean(cwHexErr) || (modal.hex.trim() !== "" && !cwHexValid);

  return html`<dialog
    id="latter-cw-modal"
    aria-labelledby="latter-cw-title"
    closedby=${modal.busy ? "none" : "any"}
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-cw-title" class="dialog-title">${store.t("dialogs.cw_title")}</h1>
      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">${store.modalError}</div>`
        : nothing}
      <div class="color-wheel" aria-hidden="true">
        <canvas
          id="latter-cw-canvas"
          width="220"
          height="220"
          @pointerdown=${onCwPointerDown}
          @pointermove=${onCwPointerMove}
          @pointerup=${onCwPointerUp}
          @pointercancel=${onCwPointerUp}
          @lostpointercapture=${onCwPointerUp}
        ></canvas>
      </div>
      <div class="color-hex-row">
        <input
          type="color"
          id="latter-cw-native"
          aria-label=${store.t("dialogs.cw_color_aria")}
          .value=${live(cwValidHex)}
          @input=${onCwNativeInput}
          @change=${onCwNativeChange}
        />
        <input
          type="text"
          id="latter-cw-hex"
          aria-label=${store.t("dialogs.cw_hex_aria")}
          aria-invalid=${cwHexInvalid ? "true" : nothing}
          aria-describedby=${cwHexErr ? "latter-cw-hex-error" : nothing}
          placeholder="#RRGGBB"
          maxlength="7"
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${focusSafe(modal.hex)}
          @input=${onCwHexInput}
        />
      </div>
      ${cwHexErr
        ? html`<span id="latter-cw-hex-error" class="field-error-text">${cwHexErr}</span>`
        : nothing}
      <div class="stacked-field">
        <label for="latter-cw-name">${store.t("dialogs.cw_name_label")}</label>
        <input
          type="text"
          id="latter-cw-name"
          maxlength=${String(STUDIO_LIMITS.custom_color_name_max_len)}
          placeholder=${store.t("dialogs.cw_name_placeholder")}
          .value=${focusSafe(modal.name)}
          @input=${onCwNameInput}
        />
      </div>
      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${modal.busy}
          @click=${close}
          class="btn btn-secondary"
        >
          ${store.t("action.cancel")}
        </button>
        <button
          type="button"
          ?disabled=${modal.busy ||
          !(modal.targetScope === "device"
            ? store.can("devices.write")
            : store.can("system.write"))}
          @click=${() => void store.tools.saveColorWheelSelection()}
          class="btn btn-primary"
        >
          ${store.t("action.save_color")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}
