/**
 * Home Assistant `/media` Folder Import Modal (`#latter-media-import-modal`, `D-072`).
 * - Calls `browse_media_folder` to navigate `media_dirs` roots & NAS subdirectories with breadcrumbs
 * - Lazy thumbnail grid with checkboxes, Select all in folder, 1-click "New collection from folder name",
 *   and batch `import_media_photos` with summary toast.
 */

import { PHOTO_LIBRARY_PAGE_SIZE, STUDIO_LIMITS } from "../../constants.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import { fmtNumber } from "../../utils/format.js";
import { renderSvgIcon } from "../controls.js";
import { createDialogBackdropHandlers, isDialogSuspended } from "../controls/aria-helpers.js";

const ICON_FOLDER =
  "M10,4H4C2.89,4 2,4.89 2,6V18A2,2 0 0,0 4,20H20A2,2 0 0,0 22,18V8C22,6.89 21.1,6 20,6H12L10,4Z";
const MAX_MEDIA_IMPORT_BATCH = STUDIO_LIMITS.media_import_batch_max;
const MEDIA_PAGE_SIZE = PHOTO_LIBRARY_PAGE_SIZE;

export function renderMediaImportDialog(store: StudioStore): TemplateResult {
  const modal = store.mediaImportModal;
  const close = (): void => {
    if (store.mediaImportModal.open && !store.mediaImportModal.importing) {
      store.entity.closeMediaImportModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close, () => store.mediaImportModal.importing);

  if (!modal.open) {
    return html`<dialog
      id="latter-media-import-modal"
      aria-labelledby="latter-media-import-title"
      closedby=${modal.importing ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog photo-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  const collections = store.state?.photo_collections || [];
  const selectableImages = modal.images.filter((img) => !img.too_large);
  const cappedSelectable = selectableImages.slice(0, MAX_MEDIA_IMPORT_BATCH);
  const selectedSet = new Set(modal.selectedPaths);
  const allFolderSelected =
    cappedSelectable.length > 0 && cappedSelectable.every((img) => selectedSet.has(img.relpath));

  const totalImagePages = Math.max(1, Math.ceil(modal.images.length / MEDIA_PAGE_SIZE));
  const curPage = Math.max(1, Math.min(modal.page || 1, totalImagePages));
  const pageImages = modal.images.slice(
    (curPage - 1) * MEDIA_PAGE_SIZE,
    curPage * MEDIA_PAGE_SIZE,
  );

  const crumbs = modal.subpath ? modal.subpath.split("/").filter(Boolean) : [];
  const currentFolderName =
    (crumbs.length > 0 ? crumbs[crumbs.length - 1] : undefined) ??
    (modal.root || store.t("media_import.default_root"));

  const toggleImagePath = (relpath: string): void => {
    if (!selectedSet.has(relpath) && modal.selectedPaths.length >= MAX_MEDIA_IMPORT_BATCH) {
      store.showToast(
        store.t("media_import.batch_limit_error", { max: MAX_MEDIA_IMPORT_BATCH }),
        true,
      );
      return;
    }
    const next = selectedSet.has(relpath)
      ? modal.selectedPaths.filter((p) => p !== relpath)
      : [...modal.selectedPaths, relpath];
    store.mediaImportModal = { ...store.mediaImportModal, selectedPaths: next };
    store.host.requestUpdate();
  };

  const toggleSelectAllFolder = (): void => {
    if (allFolderSelected) {
      store.mediaImportModal = { ...store.mediaImportModal, selectedPaths: [] };
      store.host.requestUpdate();
      return;
    }
    const next = cappedSelectable.map((img) => img.relpath);
    store.mediaImportModal = { ...store.mediaImportModal, selectedPaths: next };
    if (selectableImages.length > MAX_MEDIA_IMPORT_BATCH) {
      store.showToast(
        store.t("media_import.batch_limit_selected", { max: MAX_MEDIA_IMPORT_BATCH }),
      );
    }
    store.host.requestUpdate();
  };

  const importBtnLabel = modal.importing
    ? store.t("media_import.importing_btn")
    : modal.selectedPaths.length === 1
      ? store.t("media_import.import_btn_one")
      : store.t("media_import.import_btn_many", {
          count: fmtNumber(modal.selectedPaths.length, store.hass, 0),
        });

  return html`<dialog
    id="latter-media-import-modal"
    aria-labelledby="latter-media-import-title"
    closedby=${modal.importing ? "none" : "any"}
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-media-import-title" class="dialog-title">
          ${store.t("media_import.title")}
        </h1>
        ${modal.roots.length > 1
          ? html`<select
              id="media-import-root-select"
              aria-label=${store.t("media_import.root_label")}
              ?disabled=${modal.loading || modal.importing}
              .value=${live(modal.root)}
              @change=${(ev: Event) =>
                void store.entity.browseMediaFolder(
                  (ev.currentTarget as HTMLSelectElement).value,
                  "",
                )}
            >
              ${modal.roots.map(
                (r) => html`<option value=${r.id} .selected=${live(r.id === modal.root)}>
                  ${r.name}
                </option>`,
              )}
            </select>`
          : nothing}
      </div>

      <p class="dialog-text">${store.t("media_import.subtitle")}</p>

      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${store.modalError}</span></div>
          </div>`
        : nothing}

      ${modal.error
        ? html`<div role="alert" class="alert alert-error">
            <span>${modal.error}</span>
          </div>`
        : nothing}

      ${modal.roots.length > 0
        ? html`<nav class="media-breadcrumbs" aria-label=${store.t("media_import.root_label")}>
            ${modal.parentSubpath !== null
              ? html`<button
                  type="button"
                  id="btn-media-up"
                  ?disabled=${modal.loading || modal.importing}
                  @click=${() =>
                    void store.entity.browseMediaFolder(modal.root, modal.parentSubpath || "")}
                  class="btn btn-secondary btn-compact"
                >
                  ${store.t("media_import.up_folder")}
                </button>`
              : nothing}
            <button
              type="button"
              ?disabled=${modal.loading || modal.importing || !modal.subpath}
              aria-current=${!modal.subpath ? "page" : nothing}
              @click=${() => void store.entity.browseMediaFolder(modal.root, "")}
              class="btn btn-text btn-compact"
            >
              ${modal.roots.find((r) => r.id === modal.root)?.name || modal.root}
            </button>
            ${crumbs.map((seg, idx) => {
              const targetSub = crumbs.slice(0, idx + 1).join("/");
              const isLast = idx === crumbs.length - 1;
              return html`<span aria-hidden="true">/</span>
                <button
                  type="button"
                  ?disabled=${modal.loading || modal.importing || isLast}
                  aria-current=${isLast ? "page" : nothing}
                  @click=${() => void store.entity.browseMediaFolder(modal.root, targetSub)}
                  class="btn btn-text btn-compact"
                >
                  ${seg}
                </button>`;
            })}
            ${selectableImages.length > 0
              ? html`<button
                  type="button"
                  id="btn-media-select-all"
                  ?disabled=${modal.loading || modal.importing}
                  @click=${toggleSelectAllFolder}
                  class="btn btn-secondary btn-compact"
                >
                  ${allFolderSelected
                    ? store.t("media_import.clear_folder_selection")
                    : store.t("media_import.select_all_folder")}
                </button>`
              : nothing}
          </nav>`
        : nothing}

      <div class="media-scroll-area">
        ${modal.loading
          ? html`<div role="status" class="loading-state">${store.t("common.loading")}</div>`
          : modal.roots.length === 0 && !modal.error
            ? html`<p class="empty-state">${store.t("media_import.empty_roots")}</p>`
            : modal.folders.length === 0 && modal.images.length === 0
              ? html`<p class="empty-state">${store.t("media_import.empty_folder")}</p>`
              : html`${modal.folders.length > 0
                    ? html`<div class="media-folder-list">
                        ${modal.folders.map(
                          (f) => html`<button
                            type="button"
                            ?disabled=${modal.importing}
                            @click=${() =>
                              void store.entity.browseMediaFolder(modal.root, f.subpath)}
                            class="media-folder-btn"
                          >
                            ${renderSvgIcon(ICON_FOLDER)}
                            <span>${f.name}</span>
                          </button>`,
                        )}
                      </div>`
                    : nothing}
                  ${modal.images.length > 0
                    ? html`<div class="photo-grid">
                        ${pageImages.map((img) => {
                          const isSelected = selectedSet.has(img.relpath);
                          return html`<div class="photo-tile ${isSelected ? "selected" : ""}">
                            <button
                              type="button"
                              aria-label=${img.name}
                              aria-pressed=${isSelected ? "true" : "false"}
                              ?disabled=${img.too_large || modal.importing}
                              @click=${() => toggleImagePath(img.relpath)}
                              class="photo-tile-thumb-btn"
                            >
                              <span class="photo-tile-check-badge" aria-hidden="true">
                                ${isSelected ? "✓" : ""}
                              </span>
                              ${img.thumb_url
                                ? html`<img
                                    src=${img.thumb_url}
                                    alt=""
                                    loading="lazy"
                                    decoding="async"
                                    width="180"
                                    height="180"
                                    class="photo-tile-img"
                                  />`
                                : nothing}
                              ${img.too_large
                                ? html`<span class="photo-tile-badge">
                                    ${store.t("media_import.too_large")}
                                  </span>`
                                : img.already_imported
                                  ? html`<span class="photo-tile-badge">
                                      ${store.t("media_import.already_imported")}
                                    </span>`
                                  : nothing}
                            </button>
                            <div class="photo-tile-meta">
                              <span class="photo-tile-name">${img.name}</span>
                            </div>
                          </div>`;
                        })}
                      </div>
                      ${totalImagePages > 1
                        ? html`<nav
                            aria-label=${store.t("common.pagination_nav_aria")}
                            class="photo-pagination"
                          >
                            <span class="row-description">
                              ${store.t("photos.page_status", {
                                start: fmtNumber((curPage - 1) * MEDIA_PAGE_SIZE + 1, store.hass, 0),
                                end: fmtNumber(
                                  Math.min(curPage * MEDIA_PAGE_SIZE, modal.images.length),
                                  store.hass,
                                  0,
                                ),
                                total: fmtNumber(modal.images.length, store.hass, 0),
                              })}
                            </span>
                            <div class="photo-toolbar-end">
                              <button
                                type="button"
                                id="btn-media-page-prev"
                                ?disabled=${curPage <= 1 || modal.importing}
                                @click=${() => {
                                  store.mediaImportModal = {
                                    ...store.mediaImportModal,
                                    page: Math.max(1, curPage - 1),
                                  };
                                  store.host.requestUpdate();
                                }}
                                class="btn btn-secondary btn-compact"
                              >
                                ${store.t("photos.prev_page")}
                              </button>
                              <button
                                type="button"
                                id="btn-media-page-next"
                                ?disabled=${curPage >= totalImagePages || modal.importing}
                                @click=${() => {
                                  store.mediaImportModal = {
                                    ...store.mediaImportModal,
                                    page: Math.min(totalImagePages, curPage + 1),
                                  };
                                  store.host.requestUpdate();
                                }}
                                class="btn btn-secondary btn-compact"
                              >
                                ${store.t("photos.next_page")}
                              </button>
                            </div>
                          </nav>`
                        : nothing}`
                    : nothing}`}
      </div>

      ${modal.images.length > 0
        ? html`<div class="stack">
            <div class="input-action-row">
              <select
                id="media-import-collection"
                aria-label=${store.t("media_import.collection_label")}
                ?disabled=${modal.importing || modal.useNewFolderCollection}
                .value=${live(modal.collectionId)}
                @change=${(ev: Event) => {
                  store.mediaImportModal = {
                    ...store.mediaImportModal,
                    collectionId: (ev.currentTarget as HTMLSelectElement).value,
                  };
                  store.host.requestUpdate();
                }}
              >
                <option value="" .selected=${live(!modal.collectionId)}>
                  ${store.t("photo_upload.no_collection")}
                </option>
                ${collections.map(
                  (col) => html`<option value=${col.id} .selected=${live(modal.collectionId === col.id)}>
                    ${col.name}
                  </option>`,
                )}
              </select>
              <button
                type="button"
                id="btn-media-new-col-from-folder"
                aria-pressed=${modal.useNewFolderCollection ? "true" : "false"}
                ?disabled=${modal.importing}
                @click=${() => {
                  const nextOn = !modal.useNewFolderCollection;
                  store.mediaImportModal = {
                    ...store.mediaImportModal,
                    useNewFolderCollection: nextOn,
                    newCollectionName: nextOn ? currentFolderName : "",
                  };
                  store.host.requestUpdate();
                }}
                class="btn btn-secondary btn-compact"
              >
                ${store.t("media_import.new_from_folder")}
              </button>
            </div>
            ${modal.useNewFolderCollection
              ? html`<div class="stacked-field">
                  <label for="media-import-new-col-name">
                    ${store.t("media_import.new_collection_name")}
                  </label>
                  <input
                    type="text"
                    id="media-import-new-col-name"
                    maxlength=${String(STUDIO_LIMITS.photo_collection_name_max_len)}
                    ?disabled=${modal.importing}
                    .value=${focusSafe(modal.newCollectionName)}
                    @input=${(ev: Event) => {
                      store.mediaImportModal = {
                        ...store.mediaImportModal,
                        newCollectionName: (ev.currentTarget as HTMLInputElement).value,
                      };
                    }}
                  />
                </div>`
              : nothing}
          </div>`
        : nothing}

      ${modal.importing && store.mediaImportProgress
        ? html`<div class="stack">
            <div role="status" class="photo-upload-status">
              <span>
                ${store.t("media_import.progress_batch", {
                  done: fmtNumber(store.mediaImportProgress.done, store.hass, 0),
                  total: fmtNumber(store.mediaImportProgress.total, store.hass, 0),
                })}
              </span>
            </div>
            <progress
              aria-label=${store.t("media_import.importing_btn")}
              max=${String(Math.max(1, store.mediaImportProgress.total))}
              value=${String(store.mediaImportProgress.done)}
              class="upload-progress"
            ></progress>
          </div>`
        : nothing}

      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${modal.importing}
          @click=${close}
          class="btn btn-secondary"
        >
          ${store.t("action.cancel")}
        </button>
        <button
          type="button"
          id="btn-media-import-confirm"
          ?disabled=${modal.importing ||
          !store.can("photos.write") ||
          modal.selectedPaths.length === 0}
          @click=${() => void store.entity.importSelectedMedia()}
          class="btn btn-primary"
        >
          ${importBtnLabel}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}
