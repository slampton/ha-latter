/**
 * Modular Native `<dialog>` Orchestrator for Latter Studio (`D-053`, `D-062`, `D-064`).
 * - Two-pass close-before-open orchestration so two modals are never open simultaneously
 * - Closed `<dialog>` shells render empty (`!modal.open` short-circuit)
 * - Uses native `showModal()` lifecycle and per-store `colorWheelModal.painted` state (no module globals)
 */

import { html, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import {
  renderAppConfigDialog,
  renderAppConfigModalBody,
} from "./dialogs/app-config.js";
import { renderCameraConfigDialog } from "./dialogs/camera-config-modal.js";
import {
  renderColorWheelDialog,
  syncColorWheelCanvas,
} from "./dialogs/color-wheel.js";
import {
  renderAddBleDialog,
  renderResetDeviceDialog,
  renderSaveGroupDialog,
} from "./dialogs/device-modals.js";
import { renderMediaImportDialog } from "./dialogs/media-import-modal.js";
import { renderPhotoPickerDialog } from "./dialogs/photo-picker-modal.js";
import {
  renderPhotoEditDialog,
  renderPhotoUploadDialog,
  syncPhotoCropCanvases,
} from "./dialogs/photo-upload-modal.js";
import { renderShortcutDialog } from "./dialogs/shortcut-modal.js";

export { renderAppConfigModalBody };

interface DialogFocusFrame {
  id: string;
  opener: WeakRef<HTMLElement> | null;
}

const dialogFocusStacks = new WeakMap<ShadowRoot, DialogFocusFrame[]>();

function getDialogFocusStack(renderRoot: ShadowRoot): DialogFocusFrame[] {
  let stack = dialogFocusStacks.get(renderRoot);
  if (!stack) {
    stack = [];
    dialogFocusStacks.set(renderRoot, stack);
  }
  return stack;
}

function getDeepActiveElement(renderRoot: ShadowRoot): HTMLElement | null {
  let active: Element | null =
    renderRoot.activeElement ??
    (typeof document !== "undefined" ? document.activeElement : null);
  while (active && active.shadowRoot?.activeElement) {
    active = active.shadowRoot.activeElement;
  }
  if (typeof HTMLElement === "undefined" || !(active instanceof HTMLElement)) {
    return null;
  }
  if (
    typeof document !== "undefined" &&
    (active === document.body || active === document.documentElement)
  ) {
    return null;
  }
  if (active === renderRoot.host) {
    return null;
  }
  return active;
}

function focusElementSafe(el: HTMLElement | null): void {
  if (!el || !el.isConnected || typeof el.focus !== "function") return;
  if ("disabled" in el && (el as HTMLButtonElement).disabled) return;
  try {
    el.focus({ preventScroll: true });
  } catch {
    el.focus();
  }
}

export function syncStudioDialogs(
  renderRoot: ShadowRoot,
  store: StudioStore,
  options?: { syncOpenStates?: boolean },
): void {
  if (options?.syncOpenStates !== false) {
    const confirmOpen = Boolean(store.confirmModal.open);
    const pairs: Array<[string, boolean]> = [
      ["latter-confirm-modal", confirmOpen],
      ["latter-reset-modal", store.resetModal.open],
      ["latter-add-dev-modal", store.addBleModal.open],
      ["latter-cw-modal", store.colorWheelModal.open],
      ["latter-save-group-modal", store.saveGroupModal.open],
      ["latter-app-config-modal", store.appConfigModal.open],
      ["latter-camera-config-modal", store.cameraConfigModal.open],
      ["latter-shortcut-modal", store.shortcutModal.open],
      ["latter-photo-upload-modal", store.photoUploadModal.open],
      ["latter-photo-edit-modal", store.photoEditModal.open],
      ["latter-media-import-modal", store.mediaImportModal.open],
      ["latter-photo-picker-modal", store.photoPickerModal.open],
    ];

    let nextActiveId: string | null = null;
    for (const [id, wantOpen] of pairs) {
      const effectiveOpen = confirmOpen ? id === "latter-confirm-modal" : wantOpen;
      if (effectiveOpen) {
        nextActiveId = id;
        break;
      }
    }

    const focusStack = getDialogFocusStack(renderRoot);
    const currentFocus = getDeepActiveElement(renderRoot);
    let restoreTarget: HTMLElement | null = null;
    let restoreInsideDialogId: string | null = null;

    if (nextActiveId !== null) {
      const existingIdx = focusStack.findIndex((f) => f.id === nextActiveId);
      if (existingIdx >= 0) {
        if (existingIdx < focusStack.length - 1) {
          restoreTarget = focusStack[existingIdx + 1]?.opener?.deref() ?? null;
          restoreInsideDialogId = nextActiveId;
          focusStack.length = existingIdx + 1;
        }
      } else {
        focusStack.push({
          id: nextActiveId,
          opener:
            currentFocus && typeof WeakRef === "function"
              ? new WeakRef(currentFocus)
              : null,
        });
      }
    } else if (focusStack.length > 0) {
      restoreTarget = focusStack[0]?.opener?.deref() ?? null;
      focusStack.length = 0;
    }

    // Pass 1: close any open dialog that should now be closed BEFORE opening another modal.
    for (const [id, wantOpen] of pairs) {
      const effectiveOpen = confirmOpen ? id === "latter-confirm-modal" : wantOpen;
      if (effectiveOpen) continue;
      const dlg = renderRoot.getElementById(id) as HTMLDialogElement | null;
      if (dlg && dlg.open && typeof dlg.close === "function") {
        if (wantOpen && confirmOpen) {
          dlg.dataset.suspendedByConfirm = "1";
        }
        try {
          dlg.close();
        } catch {
          dlg.removeAttribute("open");
        }
      }
    }

    // Pass 2: open the active dialog natively via `showModal()` (never > 1 open simultaneously).
    for (const [id, wantOpen] of pairs) {
      const effectiveOpen = confirmOpen ? id === "latter-confirm-modal" : wantOpen;
      if (!effectiveOpen) continue;
      const dlg = renderRoot.getElementById(id) as HTMLDialogElement | null;
      if (dlg && !dlg.open && typeof dlg.showModal === "function") {
        if (dlg.dataset?.suspendedByConfirm) {
          delete dlg.dataset.suspendedByConfirm;
        }
        try {
          dlg.showModal();
        } catch {
          dlg.setAttribute("open", "");
        }
      }
    }

    // Pass 3: restore focus across stacked/suspended modal returns and root modal dismissal (`M10`).
    if (restoreTarget && restoreTarget.isConnected) {
      if (restoreInsideDialogId) {
        const parentDlg = renderRoot.getElementById(
          restoreInsideDialogId,
        ) as HTMLDialogElement | null;
        if (parentDlg && parentDlg.contains(restoreTarget)) {
          focusElementSafe(restoreTarget);
        }
      } else if (!restoreTarget.closest?.("dialog")) {
        focusElementSafe(restoreTarget);
      }
    }
  }

  syncColorWheelCanvas(renderRoot, store);
  syncPhotoCropCanvases(renderRoot, store);
}

export function renderStudioDialogs(store: StudioStore): TemplateResult {
  return html`
    ${renderResetDeviceDialog(store)}
    ${renderAddBleDialog(store)}
    ${renderColorWheelDialog(store)}
    ${renderSaveGroupDialog(store)}
    ${renderAppConfigDialog(store)}
    ${renderCameraConfigDialog(store)}
    ${renderShortcutDialog(store)}
    ${renderPhotoUploadDialog(store)}
    ${renderPhotoEditDialog(store)}
    ${renderMediaImportDialog(store)}
    ${renderPhotoPickerDialog(store)}
  `;
}
