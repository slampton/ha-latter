/**
 * Shared Photo Pool Picker Modal (`#latter-photo-picker-modal`, `D-072`).
 * Reused by both `Device -> Display -> Wallpaper` and `Device -> Display -> Screensaver (Photo Frame)`:
 * - Modes: Photos (select 1 for static or multiple to rotate) & Collection (follows an album dynamically)
 * - Quick Upload photos trigger (re-opens/updates picker cleanly)
 * - Filters `dynamic_preset` (such as `Day & Night Sky`) out of Photo Frame pickers
 */

import {
  PHOTO_LIBRARY_PAGE_SIZE,
  STUDIO_LIMITS,
  VIRTUAL_COLLECTION_ALL,
  VIRTUAL_COLLECTION_DEFAULTS,
  VIRTUAL_COLLECTION_UNCATEGORIZED,
  VIRTUAL_COLLECTION_UPLOADS,
} from "../../constants.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import {
  filterEligiblePhotoIds,
  filterLibraryPhotos,
  isPhotoDynamic,
  resolveCollectionDisplayName,
} from "../../state/photo-ops.js";
import type { StudioStore } from "../../state/store.js";
import { fmtNumber } from "../../utils/format.js";
import {
  createDialogBackdropHandlers,
  handleRadioGroupArrowKey,
  isDialogSuspended,
} from "../controls/aria-helpers.js";

const PICKER_PAGE_SIZE = PHOTO_LIBRARY_PAGE_SIZE;
const PICKER_SEARCH_DEBOUNCE_MS = 120;

interface PickerSearchDebounceEntry {
  timer: ReturnType<typeof setTimeout> | null;
  committedQuery: string;
}

const pickerSearchDebounceByStore = new WeakMap<StudioStore, PickerSearchDebounceEntry>();

function cancelPickerSearchDebounce(store: StudioStore): void {
  const entry = pickerSearchDebounceByStore.get(store);
  if (entry) {
    if (entry.timer !== null) {
      clearTimeout(entry.timer);
      entry.timer = null;
    }
    entry.committedQuery = store.photoPickerModal.search;
  }
  store.cancelTransientTimer("photo_picker_search");
}

function schedulePickerSearchDebounce(store: StudioStore, rawQuery: string): void {
  let entry = pickerSearchDebounceByStore.get(store);
  if (!entry) {
    entry = { timer: null, committedQuery: store.photoPickerModal.search };
    pickerSearchDebounceByStore.set(store, entry);
  }
  store.photoPickerModal = {
    ...store.photoPickerModal,
    search: rawQuery,
    page: 1,
  };
  store.cancelTransientTimer("photo_picker_search");
  if (entry.timer !== null) {
    clearTimeout(entry.timer);
    entry.timer = null;
  }
  entry.timer = setTimeout(() => {
    entry.timer = null;
    entry.committedQuery = store.photoPickerModal.search;
    store.cancelTransientTimer("photo_picker_search");
    if (store.photoPickerModal.open && store.host.isConnected !== false) {
      store.host.requestUpdate();
    }
  }, PICKER_SEARCH_DEBOUNCE_MS);
  store.registerTransientTimer("photo_picker_search", () => {
    cancelPickerSearchDebounce(store);
  });
}

export function renderPhotoPickerDialog(store: StudioStore): TemplateResult {
  const modal = store.photoPickerModal;
  const close = (): void => {
    if (store.photoPickerModal.open && !store.photoPickerModal.busy) {
      cancelPickerSearchDebounce(store);
      store.entity.closePhotoPickerModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close, () => store.photoPickerModal.busy);

  if (!modal.open) {
    cancelPickerSearchDebounce(store);
    return html`<dialog
      id="latter-photo-picker-modal"
      aria-labelledby="latter-photo-picker-title"
      closedby=${modal.busy ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog photo-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  const isScreensaver = modal.target === "screensaver";
  const shapeClass =
    String(store.state?.config?.display_shape || "square") === "circle" ? "circle" : "";
  const allPhotos =
    (store.state?.wallpapers && store.state.wallpapers.length > 0
      ? store.state.wallpapers
      : store.state?.system_wallpapers) || [];
  const collections = store.state?.photo_collections || [];

  const isCollectionMode = modal.mode === "collection";
  const searchDebounce = pickerSearchDebounceByStore.get(store);
  const activeSearchQuery =
    searchDebounce && searchDebounce.timer !== null
      ? searchDebounce.committedQuery
      : modal.search;
  if (searchDebounce && searchDebounce.timer === null) {
    searchDebounce.committedQuery = modal.search;
  }
  const filteredPhotos = isCollectionMode
    ? []
    : filterLibraryPhotos(allPhotos, modal.filterCollection, activeSearchQuery, {
        excludeDynamic: isScreensaver,
      });
  const totalPickerPages = Math.max(1, Math.ceil(filteredPhotos.length / PICKER_PAGE_SIZE));
  const curPickerPage = Math.max(1, Math.min(modal.page || 1, totalPickerPages));
  const pagePhotos = filteredPhotos.slice(
    (curPickerPage - 1) * PICKER_PAGE_SIZE,
    curPickerPage * PICKER_PAGE_SIZE,
  );

  const collectionPreviewPhotos = isCollectionMode
    ? filterLibraryPhotos(allPhotos, modal.collectionId || VIRTUAL_COLLECTION_ALL, "", {
        excludeDynamic: isScreensaver,
      })
    : [];

  const validSelectedIds = filterEligiblePhotoIds(modal.selectedIds, allPhotos, isScreensaver);
  const selectedSet = new Set(validSelectedIds);

  const togglePhoto = (photoId: string): void => {
    if (!selectedSet.has(photoId) && validSelectedIds.length >= STUDIO_LIMITS.photo_pool_ids_max) {
      store.showToast(
        store.t("lists.max_entries_reached", { cap: STUDIO_LIMITS.photo_pool_ids_max }),
        true,
      );
      return;
    }
    const next = selectedSet.has(photoId)
      ? validSelectedIds.filter((id) => id !== photoId)
      : [...validSelectedIds, photoId];
    store.photoPickerModal = { ...store.photoPickerModal, selectedIds: next };
    store.host.requestUpdate();
  };

  const canApply =
    !modal.busy &&
    (modal.mode === "collection" ? Boolean(modal.collectionId) : validSelectedIds.length > 0);

  const title = isScreensaver
    ? store.t("photo_picker.title_screensaver")
    : store.t("photo_picker.title_wallpaper");

  const virtualCollectionOptions: ReadonlyArray<{ id: string; label: string }> = [
    { id: VIRTUAL_COLLECTION_ALL, label: store.t("photos.filter_all") },
    { id: VIRTUAL_COLLECTION_DEFAULTS, label: store.t("photos.filter_defaults") },
    { id: VIRTUAL_COLLECTION_UPLOADS, label: store.t("photos.filter_my_photos") },
    { id: VIRTUAL_COLLECTION_UNCATEGORIZED, label: store.t("photos.filter_uncategorized") },
  ];

  const onQuickUpload = (): void => {
    const resumeSubentryId = store.activeSubentryId;
    const resumeTarget = modal.target;
    const resumeMode = modal.mode;
    const resumeSelected = [...validSelectedIds];
    const resumeCollection = modal.collectionId;
    const resumeSearch = modal.search;
    const resumeFilterCollection = modal.filterCollection;
    const resumePage = modal.page;
    const restorePicker = (uploadedIds: readonly string[]): void => {
      if (store.activeSubentryId !== resumeSubentryId || store.currentScope !== "device") {
        return;
      }
      store.entity.openPhotoPickerModal(resumeTarget);
      const nextSelected =
        uploadedIds.length > 0 && resumeMode === "photos"
          ? Array.from(new Set([...resumeSelected, ...uploadedIds])).slice(
              0,
              STUDIO_LIMITS.photo_pool_ids_max,
            )
          : resumeSelected;
      store.photoPickerModal = {
        ...store.photoPickerModal,
        mode: resumeMode,
        collectionId: resumeCollection,
        selectedIds: nextSelected,
        search: resumeSearch,
        filterCollection: resumeFilterCollection,
        page: resumePage,
      };
      store.host.requestUpdate();
    };
    close();
    store.entity.openPhotoUploadModal({
      defaultCollectionId: resumeCollection.startsWith("col_") ? resumeCollection : "",
      onComplete: (uploadedIds) => {
        restorePicker(uploadedIds);
      },
    });
    store.photoUploadModal = {
      ...store.photoUploadModal,
      onCancel: () => {
        restorePicker([]);
      },
    };
  };

  return html`<dialog
    id="latter-photo-picker-modal"
    aria-labelledby="latter-photo-picker-title"
    closedby=${modal.busy ? "none" : "any"}
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-photo-picker-title" class="dialog-title">${title}</h1>
        <button
          type="button"
          id="btn-picker-quick-upload"
          ?disabled=${modal.busy}
          @click=${onQuickUpload}
          class="btn btn-secondary btn-compact"
        >
          ${store.t("photos.upload_btn")}
        </button>
      </div>

      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">${store.modalError}</div>`
        : nothing}

      <div
        role="radiogroup"
        aria-label=${store.t("photo_picker.mode_aria")}
        @keydown=${(ev: KeyboardEvent) =>
          handleRadioGroupArrowKey(
            ev,
            ["photos", "collection"] as const,
            modal.mode,
            (next) => {
              store.photoPickerModal = { ...store.photoPickerModal, mode: next };
              store.host.requestUpdate();
            },
            (next) => `#btn-picker-mode-${next}`,
          )}
        class="segmented"
      >
        <button
          type="button"
          id="btn-picker-mode-photos"
          role="radio"
          aria-checked=${modal.mode === "photos" ? "true" : "false"}
          tabindex=${modal.mode === "photos" ? "0" : "-1"}
          @click=${() => {
            store.photoPickerModal = { ...store.photoPickerModal, mode: "photos" };
            store.host.requestUpdate();
          }}
          class=${modal.mode === "photos" ? "active" : ""}
        >
          ${store.t("photo_picker.mode_photos")}
        </button>
        <button
          type="button"
          id="btn-picker-mode-collection"
          role="radio"
          aria-checked=${modal.mode === "collection" ? "true" : "false"}
          tabindex=${modal.mode === "collection" ? "0" : "-1"}
          @click=${() => {
            store.photoPickerModal = { ...store.photoPickerModal, mode: "collection" };
            store.host.requestUpdate();
          }}
          class=${modal.mode === "collection" ? "active" : ""}
        >
          ${store.t("photo_picker.mode_collection")}
        </button>
      </div>

      ${modal.mode === "collection"
        ? html`<div class="stack">
            <div class="stacked-field">
              <label for="photo-picker-collection-select">
                ${store.t("photo_picker.collection_label")}
              </label>
              <select
                id="photo-picker-collection-select"
                .value=${live(modal.collectionId)}
                @change=${(ev: Event) => {
                  store.photoPickerModal = {
                    ...store.photoPickerModal,
                    collectionId: (ev.currentTarget as HTMLSelectElement).value,
                  };
                  store.host.requestUpdate();
                }}
              >
                ${virtualCollectionOptions.map(
                  (v) => html`<option value=${v.id} .selected=${live(modal.collectionId === v.id)}>
                    ${v.label}
                  </option>`,
                )}
                ${collections.map(
                  (col) => html`<option value=${col.id} .selected=${live(modal.collectionId === col.id)}>
                    ${col.name} (${fmtNumber(col.count, store.hass, 0)})
                  </option>`,
                )}
              </select>
            </div>
            <div class="photo-pool-preview">
              ${collectionPreviewPhotos.length > 0
                ? html`<div class="photo-pool-thumbs">
                    ${collectionPreviewPhotos.slice(0, 5).map(
                      (p) => html`<img
                        src=${p.thumb_url || ""}
                        alt=${p.name || p.id}
                        loading="lazy"
                        decoding="async"
                        width="48"
                        height="48"
                        class="photo-pool-thumb ${shapeClass}"
                      />`,
                    )}
                  </div>`
                : nothing}
              <div class="photo-pool-info">
                <span class="photo-pool-title">
                  ${resolveCollectionDisplayName(store, modal.collectionId)}
                </span>
                <span class="photo-pool-meta">
                  ${collectionPreviewPhotos.length === 1
                    ? store.t("sys_overview.photos_count_one")
                    : store.t("sys_overview.photos_count_many", {
                        count: fmtNumber(collectionPreviewPhotos.length, store.hass, 0),
                      })}
                </span>
              </div>
            </div>
          </div>`
        : html`<div class="stack">
            <search class="photo-toolbar">
              <input
                type="search"
                id="photo-picker-search"
                aria-label=${store.t("photos.search_aria")}
                placeholder=${store.t("photos.search_placeholder")}
                .value=${focusSafe(modal.search)}
                @input=${(ev: Event) => {
                  schedulePickerSearchDebounce(
                    store,
                    (ev.currentTarget as HTMLInputElement).value,
                  );
                }}
                class="photo-search-input"
              />
              <select
                id="photo-picker-filter-col"
                aria-label=${store.t("photo_picker.collection_label")}
                .value=${live(modal.filterCollection)}
                @change=${(ev: Event) => {
                  store.photoPickerModal = {
                    ...store.photoPickerModal,
                    filterCollection: (ev.currentTarget as HTMLSelectElement).value,
                    page: 1,
                  };
                  store.host.requestUpdate();
                }}
              >
                ${virtualCollectionOptions.map(
                  (v) => html`<option value=${v.id} .selected=${live(modal.filterCollection === v.id)}>
                    ${v.label}
                  </option>`,
                )}
                ${collections.map(
                  (col) => html`<option
                    value=${col.id}
                    .selected=${live(modal.filterCollection === col.id)}
                  >
                    ${col.name}
                  </option>`,
                )}
              </select>
            </search>

            <div class="photo-toolbar">
              <span class="row-description">${store.t("photo_picker.custom_hint")}</span>
              <span class="chip chip-primary">
                ${validSelectedIds.length === 1
                  ? store.t("photo_picker.custom_selected_one")
                  : store.t("photo_picker.custom_selected_many", {
                      count: fmtNumber(validSelectedIds.length, store.hass, 0),
                    })}
              </span>
              ${validSelectedIds.length > 0
                ? html`<button
                    type="button"
                    id="btn-picker-clear-custom"
                    ?disabled=${modal.busy}
                    @click=${() => {
                      store.photoPickerModal = { ...store.photoPickerModal, selectedIds: [] };
                      store.host.requestUpdate();
                    }}
                    class="btn btn-text btn-compact"
                  >
                    ${store.t("photos.clear_selection")}
                  </button>`
                : nothing}
            </div>

            ${filteredPhotos.length === 0
              ? html`<p class="empty-state">
                  ${activeSearchQuery.trim()
                    ? store.t("photo_picker.no_search_matches")
                    : store.t("photo_picker.empty")}
                </p>`
              : html`<div class="photo-picker-grid">
                  ${pagePhotos.map((photo) => {
                    const isSelected = selectedSet.has(photo.id);
                    const thumbSrc = photo.thumb_url || "";
                    return html`<button
                      type="button"
                      data-photo-id=${photo.id}
                      aria-pressed=${isSelected ? "true" : "false"}
                      @click=${() => togglePhoto(photo.id)}
                      class="photo-picker-item ${isSelected ? "selected" : ""}"
                    >
                      ${thumbSrc
                        ? html`<img
                            src=${thumbSrc}
                            alt=""
                            loading="lazy"
                            decoding="async"
                            width="56"
                            height="56"
                            class="photo-picker-thumb ${shapeClass}"
                          />`
                        : html`<span class="photo-picker-thumb ${shapeClass}" aria-hidden="true"></span>`}
                      <span class="photo-picker-name">${photo.name || photo.id}</span>
                      ${isPhotoDynamic(photo)
                        ? html`<span class="chip chip-primary">
                            ${store.t("photos.badge_dynamic")}
                          </span>`
                        : nothing}
                    </button>`;
                  })}
                </div>
                ${totalPickerPages > 1
                  ? html`<nav
                      aria-label=${store.t("common.pagination_nav_aria")}
                      class="photo-pagination"
                    >
                      <span class="row-description">
                        ${store.t("photos.page_status", {
                          start: fmtNumber(
                            (curPickerPage - 1) * PICKER_PAGE_SIZE + 1,
                            store.hass,
                            0,
                          ),
                          end: fmtNumber(
                            Math.min(curPickerPage * PICKER_PAGE_SIZE, filteredPhotos.length),
                            store.hass,
                            0,
                          ),
                          total: fmtNumber(filteredPhotos.length, store.hass, 0),
                        })}
                      </span>
                      <div class="photo-toolbar-end">
                        <button
                          type="button"
                          id="btn-picker-page-prev"
                          ?disabled=${curPickerPage <= 1 || modal.busy}
                          @click=${() => {
                            store.photoPickerModal = {
                              ...store.photoPickerModal,
                              page: Math.max(1, curPickerPage - 1),
                            };
                            store.host.requestUpdate();
                          }}
                          class="btn btn-secondary btn-compact"
                        >
                          ${store.t("photos.prev_page")}
                        </button>
                        <button
                          type="button"
                          id="btn-picker-page-next"
                          ?disabled=${curPickerPage >= totalPickerPages || modal.busy}
                          @click=${() => {
                            store.photoPickerModal = {
                              ...store.photoPickerModal,
                              page: Math.min(totalPickerPages, curPickerPage + 1),
                            };
                            store.host.requestUpdate();
                          }}
                          class="btn btn-secondary btn-compact"
                        >
                          ${store.t("photos.next_page")}
                        </button>
                      </div>
                    </nav>`
                  : nothing}`}
          </div>`}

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
          id="btn-picker-apply"
          ?disabled=${!canApply}
          @click=${() => void store.entity.applyPhotoPickerModal()}
          class="btn btn-primary"
        >
          ${store.t("photo_picker.apply_btn")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}
