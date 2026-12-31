/**
 * Lazy-Loaded Encapsulated Photo Upload & Photo Edit Dialog Islands
 * (`<latter-photo-upload-dialog>`, `<latter-photo-edit-dialog>`, `D-072`, `D-111`).
 *
 * Dynamically `import()`ed on first photo upload or edit, owning their native `<dialog>`
 * lifecycles and canvas preview cache eviction cleanly in `updated()` / `disconnectedCallback()`.
 */

import { nothing, type PropertyValues, type TemplateResult } from "../../lib/lit.js";
import { CARD_STYLES } from "../../styles/cards.js";
import { CONTROL_STYLES } from "../../styles/controls.js";
import { DATA_STYLES } from "../../styles/data.js";
import { DIALOG_STYLES } from "../../styles/dialogs.js";
import { ISLAND_BASE_STYLES } from "../../styles/island-base.js";
import { FORCED_COLORS_STYLES } from "../../styles/tokens.js";
import {
  clearLoadedPhotoImages,
  evictLoadedPhotoImage,
  renderPhotoEditDialog,
  renderPhotoUploadDialog,
  syncPhotoCropCanvases,
} from "../dialogs/photo-upload-modal.js";
import { StudioIslandElement } from "./studio-island-base.js";

const PHOTO_DIALOG_STYLES = [
  ISLAND_BASE_STYLES,
  CARD_STYLES,
  CONTROL_STYLES,
  DATA_STYLES,
  DIALOG_STYLES,
  FORCED_COLORS_STYLES,
];

export class LatterPhotoUploadDialog extends StudioIslandElement {
  static override styles = PHOTO_DIALOG_STYLES;

  private trackedObjectUrls = new Set<string>();

  override disconnectedCallback(): void {
    for (const url of this.trackedObjectUrls) {
      evictLoadedPhotoImage(url);
    }
    this.trackedObjectUrls.clear();
    clearLoadedPhotoImages();
    super.disconnectedCallback();
  }

  protected override updated(_changed: PropertyValues): void {
    const store = this.store;
    if (!store) return;
    const modal = store.photoUploadModal;
    const nextUrls = new Set(modal.files.map((f) => f.objectUrl).filter(Boolean));
    for (const prevUrl of this.trackedObjectUrls) {
      if (!nextUrls.has(prevUrl)) {
        evictLoadedPhotoImage(prevUrl);
      }
    }
    this.trackedObjectUrls = nextUrls;

    this.syncNativeDialog(
      "latter-photo-upload-modal",
      modal.open,
      Boolean(store.confirmModal.open),
    );
    if (modal.open && !store.confirmModal.open) {
      syncPhotoCropCanvases(this.renderRoot as ShadowRoot, store);
    }
  }

  protected override render(): TemplateResult | typeof nothing {
    const store = this.store;
    if (!store) return nothing;
    return renderPhotoUploadDialog(store);
  }
}

export class LatterPhotoEditDialog extends StudioIslandElement {
  static override styles = PHOTO_DIALOG_STYLES;

  private trackedPhotoUrls = new Set<string>();

  override disconnectedCallback(): void {
    for (const url of this.trackedPhotoUrls) {
      evictLoadedPhotoImage(url);
    }
    this.trackedPhotoUrls.clear();
    super.disconnectedCallback();
  }

  protected override updated(_changed: PropertyValues): void {
    const store = this.store;
    if (!store) return;
    const modal = store.photoEditModal;
    const nextUrls = new Set<string>();
    if (modal.photo?.orig_url) nextUrls.add(modal.photo.orig_url);
    if (modal.photo?.thumb_url) nextUrls.add(modal.photo.thumb_url);
    for (const prevUrl of this.trackedPhotoUrls) {
      if (!nextUrls.has(prevUrl)) {
        evictLoadedPhotoImage(prevUrl);
      }
    }
    this.trackedPhotoUrls = nextUrls;

    this.syncNativeDialog(
      "latter-photo-edit-modal",
      modal.open,
      Boolean(store.confirmModal.open),
    );
    if (modal.open && !store.confirmModal.open) {
      syncPhotoCropCanvases(this.renderRoot as ShadowRoot, store);
    }
  }

  protected override render(): TemplateResult | typeof nothing {
    const store = this.store;
    if (!store) return nothing;
    return renderPhotoEditDialog(store);
  }
}

if (
  typeof customElements !== "undefined" &&
  !customElements.get("latter-photo-upload-dialog")
) {
  customElements.define("latter-photo-upload-dialog", LatterPhotoUploadDialog);
}
if (
  typeof customElements !== "undefined" &&
  !customElements.get("latter-photo-edit-dialog")
) {
  customElements.define("latter-photo-edit-dialog", LatterPhotoEditDialog);
}
