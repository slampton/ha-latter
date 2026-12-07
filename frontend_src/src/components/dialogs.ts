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
