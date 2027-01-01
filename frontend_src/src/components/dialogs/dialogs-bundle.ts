/**
 * Coarse Lazy Dialogs Bundle (`src/components/dialogs/dialogs-bundle.ts`, `D-053`, `D-078`, `D-111`).
 */

import { html, type TemplateResult } from "../../lib/lit.js";
import { ensureStoreControllers, type StudioStore } from "../../state/store.js";
import { DATA_STYLES } from "../../styles/data.js";
import { DIALOG_STYLES } from "../../styles/dialogs.js";
import { ensureLazyRootStyles } from "../../styles/lazy-styles.js";
import { renderAppConfigDialog } from "./app-config.js";
import { renderCameraConfigDialog } from "./camera-config-modal.js";
import { renderColorWheelDialog } from "./color-wheel.js";
import { renderAddBleDialog, renderResetDeviceDialog, renderSaveGroupDialog } from "./device-modals.js";
import { renderMediaImportDialog } from "./media-import-modal.js";
import { renderPhotoPickerDialog } from "./photo-picker-modal.js";
import { renderPhotoEditDialog, renderPhotoUploadDialog } from "./photo-upload-modal.js";
import { renderShortcutDialog } from "./shortcut-modal.js";

export function renderAllStudioDialogs(store: StudioStore): TemplateResult {
  ensureStoreControllers(store);
  ensureLazyRootStyles(store.host, "data", DATA_STYLES);
  ensureLazyRootStyles(store.host, "dialogs", DIALOG_STYLES);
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
