/**
 * Coarse Lazy Modal Loader (`src/components/dialogs.ts`, `D-053`, `D-078`, `D-111`).
 *
 * - Dynamically `import()`s `dialogs/dialogs-bundle.js` on first non-confirm modal open so zero
 *   modal UI or `DIALOG_STYLES` ships in the initial Studio bundle.
 * - Fails open (`H-18`): any chunk load rejection closes open modal flags immediately so
 *   `<header>` and `.app-shell` are never permanently `inert`-locked.
 * - Top-layer `showModal()`/`close()` and focus restoration are owned by `<latter-dialog>`.
 */

import { nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import {
  emptyMediaImportModalState,
  emptyPhotoEditModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
} from "../state/store-types.js";

type DialogsBundleModule = typeof import("./dialogs/dialogs-bundle.js");

let bundleStatus: "idle" | "loading" | "ready" = "idle";
let bundleMod: DialogsBundleModule | null = null;

function hasAnyLazyModalOpen(store: StudioStore): boolean {
  return Boolean(
    store.resetModal.open ||
      store.addBleModal.open ||
      store.colorWheelModal.open ||
      store.saveGroupModal.open ||
      store.appConfigModal.open ||
      store.cameraConfigModal.open ||
      store.shortcutModal.open ||
      store.photoUploadModal.open ||
      store.photoEditModal.open ||
      store.mediaImportModal.open ||
      store.photoPickerModal.open,
  );
}

function closeAllLazyModalsOnChunkFailure(store: StudioStore): void {
  store.modalError = "";
  store.resetModal = { ...store.resetModal, open: false, busy: false };
  store.addBleModal = { ...store.addBleModal, open: false, busy: false };
  store.saveGroupModal = { ...store.saveGroupModal, open: false, busy: false };
  store.colorWheelModal = { ...store.colorWheelModal, open: false, busy: false };
  store.appConfigModal = { open: false, app: null };
  store.cameraConfigModal = { ...store.cameraConfigModal, open: false };
  store.shortcutModal = { ...store.shortcutModal, open: false };
  store.photoUploadModal = emptyPhotoUploadModalState();
  store.photoEditModal = emptyPhotoEditModalState();
  store.mediaImportModal = emptyMediaImportModalState();
  store.photoPickerModal = emptyPhotoPickerModalState();
}

export function renderStudioDialogs(store: StudioStore): TemplateResult | typeof nothing {
  if (bundleStatus === "ready" && bundleMod) {
    return bundleMod.renderAllStudioDialogs(store);
  }
  if (!hasAnyLazyModalOpen(store)) {
    return nothing;
  }
  if (bundleStatus === "idle") {
    bundleStatus = "loading";
    void import("./dialogs/dialogs-bundle.js")
      .then((mod) => {
        bundleMod = mod;
        bundleStatus = "ready";
        store.host.requestUpdate();
      })
      .catch(() => {
        bundleMod = null;
        bundleStatus = "idle";
        closeAllLazyModalsOnChunkFailure(store);
        store.showToast(store.t("shell.chunk_load_failed"), true, undefined, {
          targetModal: false,
        });
        store.host.requestUpdate();
      });
  }
  return nothing;
}
