/**
 * Modular Native `<dialog>` Orchestrator for Latter Studio (`D-053`, `D-062`, `D-064`, `D-078`).
 * - Dynamically `import()`s every modal dialog and island chunk on first open so zero modal code
 *   ships in the initial Studio bundle.
 * - Fails open (`H-18`): any modal chunk load rejection closes the modal state immediately so
 *   `<header>` and `.app-shell` are never permanently `inert`-locked, and surfaces a retryable toast.
 * - Two-pass close-before-open orchestration so two modals are never open simultaneously.
 * - Coordinates opener focus restoration cleanly across host dialogs and island `<dialog>`s (`M-18`).
 */

import { html, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";

type AppConfigModule = typeof import("./dialogs/app-config.js");
type CameraConfigModule = typeof import("./dialogs/camera-config-modal.js");
type ColorWheelModule = typeof import("./dialogs/color-wheel.js");
type DeviceModalsModule = typeof import("./dialogs/device-modals.js");
type MediaImportModule = typeof import("./dialogs/media-import-modal.js");
type PhotoPickerModule = typeof import("./dialogs/photo-picker-modal.js");

interface LazyChunkState<T> {
  status: "idle" | "loading" | "ready";
  mod: T | null;
}

const appConfigChunk: LazyChunkState<AppConfigModule> = { status: "idle", mod: null };
const cameraConfigChunk: LazyChunkState<CameraConfigModule> = { status: "idle", mod: null };
const colorWheelChunk: LazyChunkState<ColorWheelModule> = { status: "idle", mod: null };
const deviceModalsChunk: LazyChunkState<DeviceModalsModule> = { status: "idle", mod: null };
const mediaImportChunk: LazyChunkState<MediaImportModule> = { status: "idle", mod: null };
const photoPickerChunk: LazyChunkState<PhotoPickerModule> = { status: "idle", mod: null };
const photoDialogsIslandChunk: LazyChunkState<true> = { status: "idle", mod: null };
const shortcutModalIslandChunk: LazyChunkState<true> = { status: "idle", mod: null };

/** Compact readiness signature for lazy dialog chunks so `<latter-studio>` re-syncs native `showModal()`. */
export function getLoadedModalChunkSig(): string {
  return [
    deviceModalsChunk.status === "ready",
    colorWheelChunk.status === "ready",
    appConfigChunk.status === "ready",
    cameraConfigChunk.status === "ready",
    mediaImportChunk.status === "ready",
    photoPickerChunk.status === "ready",
    photoDialogsIslandChunk.status === "ready",
    shortcutModalIslandChunk.status === "ready",
  ]
    .map((ready) => (ready ? "1" : "0"))
    .join("");
}

function ensureModalChunk<T>(
  state: LazyChunkState<T>,
  loader: () => Promise<T>,
  store: StudioStore,
  onFailureCloseModal: () => void,
): T | null {
  if (state.status === "ready") return state.mod;
  if (state.status === "loading") return null;
  state.status = "loading";
  void loader()
    .then((mod) => {
      state.mod = mod;
      state.status = "ready";
      store.host.requestUpdate();
    })
    .catch(() => {
      state.mod = null;
      state.status = "idle";
      onFailureCloseModal();
      store.showToast(store.t("shell.chunk_load_failed"), true, undefined, {
        targetModal: false,
      });
      store.host.requestUpdate();
    });
  return null;
}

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
    const hostPairs: Array<[string, boolean]> = [
      ["latter-confirm-modal", confirmOpen],
      ["latter-reset-modal", store.resetModal.open],
      ["latter-add-dev-modal", store.addBleModal.open],
      ["latter-cw-modal", store.colorWheelModal.open],
      ["latter-save-group-modal", store.saveGroupModal.open],
      ["latter-app-config-modal", store.appConfigModal.open],
      ["latter-camera-config-modal", store.cameraConfigModal.open],
      ["latter-media-import-modal", store.mediaImportModal.open],
      ["latter-photo-picker-modal", store.photoPickerModal.open],
    ];
    const allPairs: Array<[string, boolean]> = [
      ...hostPairs,
      ["latter-shortcut-modal", store.shortcutModal.open],
      ["latter-photo-upload-modal", store.photoUploadModal.open],
      ["latter-photo-edit-modal", store.photoEditModal.open],
    ];

    let nextActiveId: string | null = null;
    for (const [id, wantOpen] of allPairs) {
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

    // Pass 1: close any open host dialog that should now be closed BEFORE opening another modal.
    for (const [id, wantOpen] of hostPairs) {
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

    // Pass 2: open the active host dialog natively via `showModal()` (never > 1 open simultaneously).
    for (const [id, wantOpen] of hostPairs) {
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

    // Pass 3: restore focus across stacked/suspended host modal returns and root modal dismissal.
    // Closed island `<dialog>`s restore their own `_suspendedOpener` right after `showModal()` (`M-18`).
    if (restoreTarget && restoreTarget.isConnected) {
      if (restoreInsideDialogId) {
        const parentDlg = renderRoot.getElementById(
          restoreInsideDialogId,
        ) as HTMLDialogElement | null;
        if (parentDlg && parentDlg.open && parentDlg.contains(restoreTarget)) {
          focusElementSafe(restoreTarget);
        }
      } else if (!restoreTarget.closest?.("dialog")) {
        focusElementSafe(restoreTarget);
      }
    }
  }

  if (store.colorWheelModal.open && colorWheelChunk.mod) {
    colorWheelChunk.mod.syncColorWheelCanvas(renderRoot, store);
  }
}

export function renderStudioDialogs(store: StudioStore): TemplateResult {
  const needDeviceModals =
    store.resetModal.open || store.addBleModal.open || store.saveGroupModal.open;
  const deviceMod = needDeviceModals
    ? ensureModalChunk(
        deviceModalsChunk,
        () => import("./dialogs/device-modals.js"),
        store,
        () => {
          if (store.resetModal.open) store.tools.closeResetDeviceModal();
          if (store.addBleModal.open) store.tools.closeAddBleModal();
          if (store.saveGroupModal.open) store.groups.closeSaveGroupModal();
        },
      )
    : deviceModalsChunk.mod;

  const colorWheelMod = store.colorWheelModal.open
    ? ensureModalChunk(
        colorWheelChunk,
        () => import("./dialogs/color-wheel.js"),
        store,
        () => store.tools.closeColorWheelModal(),
      )
    : colorWheelChunk.mod;

  const appConfigMod = store.appConfigModal.open
    ? ensureModalChunk(
        appConfigChunk,
        () => import("./dialogs/app-config.js"),
        store,
        () => store.entity.closeAppConfigModal(),
      )
    : appConfigChunk.mod;

  const cameraConfigMod = store.cameraConfigModal.open
    ? ensureModalChunk(
        cameraConfigChunk,
        () => import("./dialogs/camera-config-modal.js"),
        store,
        () => {
          store.modalError = "";
          store.cameraConfigModal = { ...store.cameraConfigModal, open: false };
        },
      )
    : cameraConfigChunk.mod;

  const mediaImportMod = store.mediaImportModal.open
    ? ensureModalChunk(
        mediaImportChunk,
        () => import("./dialogs/media-import-modal.js"),
        store,
        () => store.entity.closeMediaImportModal(),
      )
    : mediaImportChunk.mod;

  const photoPickerMod = store.photoPickerModal.open
    ? ensureModalChunk(
        photoPickerChunk,
        () => import("./dialogs/photo-picker-modal.js"),
        store,
        () => store.entity.closePhotoPickerModal(),
      )
    : photoPickerChunk.mod;

  if (store.shortcutModal.open) {
    ensureModalChunk(
      shortcutModalIslandChunk,
      () => import("./islands/latter-shortcut-modal.js").then(() => true as const),
      store,
      () => store.entity.closeShortcutModal(),
    );
  }
  if (store.photoUploadModal.open || store.photoEditModal.open) {
    ensureModalChunk(
      photoDialogsIslandChunk,
      () => import("./islands/latter-photo-dialogs.js").then(() => true as const),
      store,
      () => {
        if (store.photoUploadModal.open) store.entity.closePhotoUploadModal();
        if (store.photoEditModal.open) store.entity.closePhotoEditModal();
      },
    );
  }

  return html`
    ${deviceMod ? deviceMod.renderResetDeviceDialog(store) : nothing}
    ${deviceMod ? deviceMod.renderAddBleDialog(store) : nothing}
    ${colorWheelMod ? colorWheelMod.renderColorWheelDialog(store) : nothing}
    ${deviceMod ? deviceMod.renderSaveGroupDialog(store) : nothing}
    ${appConfigMod ? appConfigMod.renderAppConfigDialog(store) : nothing}
    ${cameraConfigMod ? cameraConfigMod.renderCameraConfigDialog(store) : nothing}
    ${store.shortcutModal.open
      ? html`<latter-shortcut-modal .store=${store}></latter-shortcut-modal>`
      : nothing}
    ${store.photoUploadModal.open
      ? html`<latter-photo-upload-dialog .store=${store}></latter-photo-upload-dialog>`
      : nothing}
    ${store.photoEditModal.open
      ? html`<latter-photo-edit-dialog .store=${store}></latter-photo-edit-dialog>`
      : nothing}
    ${mediaImportMod ? mediaImportMod.renderMediaImportDialog(store) : nothing}
    ${photoPickerMod ? photoPickerMod.renderPhotoPickerDialog(store) : nothing}
  `;
}
