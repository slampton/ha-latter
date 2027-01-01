/**
 * Photo Library, Collections, Non-Destructive Crop, HA Media Import, & Device Photo Pool
 * operations (`D-072`, `D-111`).
 */

import {
  formatWsError,
  isConflictError,
  isStudioRevMismatchError,
} from "../api/ws-client.js";
import {
  MAX_WALLPAPER_UPLOAD_BYTES,
  PHOTO_LIBRARY_PAGE_SIZE,
  VIRTUAL_COLLECTION_ALL,
  VIRTUAL_COLLECTION_DEFAULTS,
  VIRTUAL_COLLECTION_UNCATEGORIZED,
  VIRTUAL_COLLECTION_UPLOADS,
} from "../constants.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import type {
  PhotoItem,
  PhotoPoolMode,
  PhotoPoolTarget,
  StudioStatePayload,
} from "../types.js";
import { DEFAULT_PHOTO_CROP, normalizePhotoCrop } from "../utils/crop-math.js";
import {
  emptyMediaImportModalState,
  emptyPhotoEditModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  type MediaImportModalState,
  type PhotoEditModalState,
  type PhotoPickerModalState,
  type PhotoUploadModalState,
  type StagedUploadPhoto,
  type StudioStoreContext,
} from "./store-types.js";

export const MEDIA_IMPORT_CHUNK_SIZE = 15;

export {
  emptyMediaImportModalState,
  emptyPhotoEditModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  type MediaImportModalState,
  type PhotoEditModalState,
  type PhotoPickerModalState,
  type PhotoUploadModalState,
  type StagedUploadPhoto,
};

export function isPhotoUploaded(photo: PhotoItem): boolean {
  return (
    photo.kind === "uploaded" ||
    photo.source_kind === "upload" ||
    photo.source_kind === "media_import" ||
    Boolean(photo.deletable)
  );
}

export function isPhotoDynamic(photo: PhotoItem): boolean {
  return photo.kind === "dynamic_preset" || photo.source_kind === "dynamic_preset";
}

export function resolveCollectionDisplayName(store: StudioStoreContext, collectionId: string): string {
  if (!collectionId || collectionId === VIRTUAL_COLLECTION_ALL) return store.t("photos.filter_all");
  if (collectionId === VIRTUAL_COLLECTION_DEFAULTS) return store.t("photos.filter_defaults");
  if (collectionId === VIRTUAL_COLLECTION_UPLOADS) return store.t("photos.filter_my_photos");
  if (collectionId === VIRTUAL_COLLECTION_UNCATEGORIZED) return store.t("photos.filter_uncategorized");
  return (store.state?.photo_collections || []).find((c) => c.id === collectionId)?.name || collectionId;
}

function deriveBaseName(filename: string): string {
  return (
    String(filename || "")
      .replace(/^.*[\\/]/, "")
      .replace(/\.[^.]+$/, "")
      .replace(/[_-]+/g, " ")
      .trim() || "Photo"
  );
}

function revokeStagedUrls(files: readonly StagedUploadPhoto[]): void {
  const canRevoke = typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function";
  for (const f of files) {
    if (f.objectUrl && canRevoke) {
      try {
        URL.revokeObjectURL(f.objectUrl);
      } catch {
        // Ignore revoke errors in test shims.
      }
    }
  }
}

export function revokeAllStagedPhotoUploads(files: readonly StagedUploadPhoto[]): void {
  revokeStagedUrls(files);
}

function cachePhotos(store: StudioStoreContext, photos: readonly PhotoItem[]): void {
  for (const photo of photos) {
    if (photo?.id) store.photoKnownMetaCache.set(photo.id, photo);
  }
}

let stagedUploadSeq = 0;
let activeUploadAbortController: AbortController | null = null;
let mediaBrowseSeq = 0;
let photosPageSeq = 0;
let pickerPageSeq = 0;

function bindWallpaperTokenWatcher(store: StudioStoreContext): void {
  store.onWallpaperTokenChanged = () => {
    if (store.currentScope === "system" && store.currentViewId === "photos") {
      void loadPhotosPageOp(store, true);
    }
    if (store.photoPickerModal.open) {
      void loadPhotoPickerPageOp(store, true);
    }
  };
}

async function handleWsMutationError(
  store: StudioStoreContext,
  err: unknown,
  fallbackKey: StudioTranslationKey,
): Promise<void> {
  if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
  if (isConflictError(err)) {
    await store.refreshState();
    store.showToast(store.t("sync.conflict_reloaded"), true);
    return;
  }
  store.showToast(formatWsError(err, store.t(fallbackKey)), true);
}

type SystemCommandName = Parameters<StudioStoreContext["ws"]["runSystemCommand"]>[0];

async function runRevSystemCommand(
  store: StudioStoreContext,
  command: SystemCommandName,
  payload: Record<string, unknown>,
): Promise<StudioStatePayload | null> {
  const expectedSysRev = store.state?.system_config_rev ?? 0;
  return store.ws.runSystemCommand(
    command,
    { ...payload, ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}) },
    store.activeSubentryId || null,
  );
}

export async function loadPhotosPageOp(store: StudioStoreContext, force = false): Promise<void> {
  bindWallpaperTokenWatcher(store);
  if (!store.ws.hass || store.studioRevMismatch) return;
  const collection = store.photosFilterCollection || VIRTUAL_COLLECTION_ALL;
  const query = store.photosSearch.trim();
  const page = Math.max(1, store.photosPage || 1);
  const token = store.state?.wallpaper_token ?? 0;
  const nextKey = `${collection}|${query}|${page}|${token}`;
  if (!force && store.photosPageQueryKey === nextKey && store.photosPageData) return;

  const reqSeq = ++photosPageSeq;
  store.photosPageQueryKey = nextKey;
  store.photosPageLoading = true;
  store.photosPageError = "";
  store.host.requestUpdate();
  try {
    const res = await store.ws.browsePhotoLibrary({
      page,
      pageSize: PHOTO_LIBRARY_PAGE_SIZE,
      collection,
      query,
      excludeDynamic: false,
    });
    if (reqSeq !== photosPageSeq || store.host.isConnected === false) return;
    cachePhotos(store, res.items || []);
    store.photosPageData = res;
    store.photosPage = res.page || 1;
    store.photosPageLoading = false;
    store.photosPageError = "";
    store.photosPageQueryKey = `${collection}|${query}|${res.page || 1}|${res.wallpaper_token ?? token}`;
    if (store.state && res.counts) {
      store.state = {
        ...store.state,
        photo_library_counts: res.counts,
        wallpaper_token: res.wallpaper_token ?? store.state.wallpaper_token,
      };
    }
  } catch (err) {
    if (reqSeq !== photosPageSeq || store.host.isConnected === false) return;
    store.photosPageLoading = false;
    if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
    store.photosPageError = formatWsError(err, store.t("shell.load_failed"));
  }
  store.host.requestUpdate();
}

export async function loadPhotoPickerPageOp(store: StudioStoreContext, _force = false): Promise<void> {
  bindWallpaperTokenWatcher(store);
  const modal = store.photoPickerModal;
  if (!modal.open || !store.ws.hass || store.studioRevMismatch) return;
  const excludeDynamic =
    modal.target === "screensaver" ||
    modal.target === "group_screensaver" ||
    modal.target === "batch_screensaver";
  const reqSeq = ++pickerPageSeq;
  store.photoPickerModal = { ...modal, loading: true, error: "" };
  store.host.requestUpdate();
  try {
    if (modal.mode === "collection") {
      const res = await store.ws.browsePhotoLibrary({
        page: 1,
        pageSize: 5,
        collection: modal.collectionId || VIRTUAL_COLLECTION_ALL,
        excludeDynamic,
      });
      if (reqSeq !== pickerPageSeq || !store.photoPickerModal.open) return;
      cachePhotos(store, res.items || []);
      store.photoPickerModal = {
        ...store.photoPickerModal,
        loading: false,
        error: "",
        collectionPreviewItems: res.items || [],
        collectionPreviewTotal: res.total ?? 0,
        counts: res.counts || store.photoPickerModal.counts,
      };
    } else {
      const res = await store.ws.browsePhotoLibrary({
        page: Math.max(1, modal.page || 1),
        pageSize: PHOTO_LIBRARY_PAGE_SIZE,
        collection: modal.filterCollection || VIRTUAL_COLLECTION_ALL,
        query: modal.search.trim(),
        excludeDynamic,
      });
      if (reqSeq !== pickerPageSeq || !store.photoPickerModal.open) return;
      cachePhotos(store, res.items || []);
      store.photoPickerModal = {
        ...store.photoPickerModal,
        loading: false,
        error: "",
        items: res.items || [],
        page: res.page || 1,
        total: res.total ?? 0,
        totalPages: res.total_pages || 1,
        counts: res.counts || store.photoPickerModal.counts,
      };
    }
  } catch (err) {
    if (reqSeq !== pickerPageSeq || !store.photoPickerModal.open) return;
    if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
    store.photoPickerModal = {
      ...store.photoPickerModal,
      loading: false,
      error: formatWsError(err, store.t("shell.load_failed")),
    };
  }
  store.host.requestUpdate();
}

export async function resolvePhotoMetaByIdsOp(
  store: StudioStoreContext,
  ids: readonly string[],
): Promise<void> {
  if (!store.ws.hass || store.studioRevMismatch) return;
  const missing = Array.from(
    new Set(ids.map((i) => String(i || "").trim()).filter((i) => Boolean(i) && !store.photoKnownMetaCache.has(i))),
  );
  if (missing.length === 0) return;
  try {
    const res = await store.ws.browsePhotoLibrary({
      ids: missing.slice(0, PHOTO_LIBRARY_PAGE_SIZE),
      pageSize: PHOTO_LIBRARY_PAGE_SIZE,
    });
    if (store.host.isConnected === false) return;
    cachePhotos(store, res.items || []);
    store.host.requestUpdate();
  } catch {
    // Ignore transient preview metadata lookup failures.
  }
}

export function abortActivePhotoUploadOp(): void {
  if (activeUploadAbortController) {
    activeUploadAbortController.abort();
    activeUploadAbortController = null;
  }
}

export function bumpMediaBrowseSeqOp(): void {
  mediaBrowseSeq += 1;
}

export function openPhotoUploadModalOp(
  store: StudioStoreContext,
  options?: {
    defaultCollectionId?: string;
    onComplete?: (uploadedIds: string[]) => void;
    onCancel?: () => void;
  },
): void {
  store.modalError = "";
  revokeStagedUrls(store.photoUploadModal.files);
  store.photoUploadModal = {
    ...emptyPhotoUploadModalState(),
    open: true,
    collectionId:
      options?.defaultCollectionId ??
      (store.photosFilterCollection.startsWith("col_") ? store.photosFilterCollection : ""),
    onComplete: options?.onComplete ?? null,
    onCancel: options?.onCancel ?? null,
  };
  store.host.requestUpdate();
}

export function closePhotoUploadModalOp(store: StudioStoreContext): void {
  if (store.photoUploadModal.uploading || store.photoUploadModal.creatingCollection) return;
  const onCancel = store.photoUploadModal.onCancel;
  store.modalError = "";
  revokeStagedUrls(store.photoUploadModal.files);
  store.photoUploadModal = emptyPhotoUploadModalState();
  onCancel?.();
  store.host.requestUpdate();
}

export function stageUploadFilesOp(store: StudioStoreContext, fileList: FileList | readonly File[]): void {
  const incoming = Array.from(fileList || []);
  if (!incoming.length) return;
  const nextFiles = [...store.photoUploadModal.files];
  for (const file of incoming) {
    if (!file) continue;
    if (file.size > MAX_WALLPAPER_UPLOAD_BYTES) {
      store.showToast(store.t("photo_upload.file_too_large", { name: file.name || "image" }), true);
      continue;
    }
    nextFiles.push({
      id: `staged_${++stagedUploadSeq}`,
      file,
      name: deriveBaseName(file.name),
      crop: { ...DEFAULT_PHOTO_CROP },
      objectUrl: typeof URL !== "undefined" && typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : "",
      width: 0,
      height: 0,
    });
  }
  const activeIndex =
    store.photoUploadModal.files.length === 0 && nextFiles.length > 0
      ? 0
      : Math.min(store.photoUploadModal.activeIndex, Math.max(0, nextFiles.length - 1));
  store.photoUploadModal = { ...store.photoUploadModal, files: nextFiles, activeIndex, draggingFiles: false };
  store.host.requestUpdate();
}

export function removeStagedUploadOp(store: StudioStoreContext, index: number): void {
  const files = store.photoUploadModal.files;
  if (index < 0 || index >= files.length || store.photoUploadModal.uploading) return;
  if (files[index]) revokeStagedUrls([files[index]!]);
  const next = files.filter((_, i) => i !== index);
  const prevActive = store.photoUploadModal.activeIndex;
  const activeIndex =
    index < prevActive
      ? Math.max(0, prevActive - 1)
      : Math.min(prevActive, Math.max(0, next.length - 1));
  store.photoUploadModal = { ...store.photoUploadModal, files: next, activeIndex };
  store.host.requestUpdate();
}

export async function uploadAllStagedPhotosOp(store: StudioStoreContext): Promise<void> {
  let modal = store.photoUploadModal;
  if (modal.uploading || modal.creatingCollection || modal.files.length === 0) return;

  if (modal.newCollectionOpen && modal.newCollectionName.trim()) {
    if (!(await createUploadCollectionOp(store))) return;
    modal = store.photoUploadModal;
  }

  store.photoUploadModal = { ...modal, uploading: true, currentIndex: 0, totalCount: modal.files.length, currentPercent: 0 };
  store.host.requestUpdate();

  const uploadedIds: string[] = [];
  const colId = modal.collectionId || "";
  const onComplete = modal.onComplete;
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  activeUploadAbortController = controller;

  try {
    let completedCount = 0;
    while (store.photoUploadModal.files.length > 0) {
      const item = store.photoUploadModal.files[0];
      if (!item) break;
      store.photoUploadModal = { ...store.photoUploadModal, currentIndex: completedCount + 1, currentPercent: 0 };
      store.host.requestUpdate();

      const res = await store.ws.uploadWallpaperMultipart({
        file: item.file,
        name: item.name.trim() || deriveBaseName(item.file.name),
        crop: normalizePhotoCrop(item.crop),
        ...(colId ? { collectionId: colId } : {}),
        ...(controller?.signal ? { signal: controller.signal } : {}),
        onProgress: (pct) => {
          if (pct === store.photoUploadModal.currentPercent) return;
          store.photoUploadModal = { ...store.photoUploadModal, currentPercent: pct };
          store.host.requestUpdate();
        },
      });
      completedCount += 1;
      const createdId = res.photo_id || res.id || res.photo?.id || "";
      if (createdId) uploadedIds.push(createdId);
      revokeStagedUrls([item]);
      const remaining = store.photoUploadModal.files.slice(1);
      store.photoUploadModal = {
        ...store.photoUploadModal,
        files: remaining,
        activeIndex: Math.min(store.photoUploadModal.activeIndex, Math.max(0, remaining.length - 1)),
      };
      if (res.photo) cachePhotos(store, [res.photo]);
      if (store.state && (res.photo_collections || res.wallpaper_token)) {
        const nextCollections = res.photo_collections ?? store.state.photo_collections;
        const parsedTok = res.wallpaper_token ? Number(res.wallpaper_token) : NaN;
        store.state = {
          ...store.state,
          ...(nextCollections !== undefined ? { photo_collections: nextCollections } : {}),
          ...(Number.isFinite(parsedTok) ? { wallpaper_token: parsedTok } : {}),
        };
      }
    }

    store.modalError = "";
    store.photoUploadModal = emptyPhotoUploadModalState();
    store.host.requestUpdate();
    store.showToast(
      uploadedIds.length === 1
        ? store.t("photo_upload.uploaded_one_toast")
        : store.t("photo_upload.uploaded_many_toast", { count: uploadedIds.length }),
    );
    if (store.currentScope === "system" && store.currentViewId === "photos") void loadPhotosPageOp(store, true);
    onComplete?.(uploadedIds);
  } catch (err) {
    if (controller?.signal.aborted && !store.host.isConnected) return;
    store.photoUploadModal = { ...store.photoUploadModal, uploading: false };
    store.host.requestUpdate();
    if (!isStudioRevMismatchError(err) && !store.studioRevMismatch) {
      store.showToast(formatWsError(err, store.t("photo_upload.upload_failed")), true);
    }
  } finally {
    if (activeUploadAbortController === controller) activeUploadAbortController = null;
  }
}

export function openPhotoEditModalOp(store: StudioStoreContext, photo: PhotoItem): void {
  store.modalError = "";
  cachePhotos(store, [photo]);
  store.photoEditModal = {
    open: true,
    photoId: photo.id,
    photo,
    name: photo.name || photo.id,
    crop: normalizePhotoCrop(photo.crop),
    collections: [...(photo.collections || [])],
    previewAspect: "square",
    busy: false,
  };
  store.host.requestUpdate();
}

export function closePhotoEditModalOp(store: StudioStoreContext): void {
  if (store.photoEditModal.busy) return;
  store.modalError = "";
  store.photoEditModal = emptyPhotoEditModalState();
  store.host.requestUpdate();
}

export async function savePhotoEditModalOp(store: StudioStoreContext): Promise<void> {
  const modal = store.photoEditModal;
  if (!modal.open || !modal.photoId || modal.busy) return;
  const photo = modal.photo ?? store.photoKnownMetaCache.get(modal.photoId) ?? null;
  const uploaded = photo ? isPhotoUploaded(photo) : modal.photoId.startsWith("photo:");
  store.photoEditModal = { ...modal, busy: true };
  store.host.requestUpdate();

  try {
    const payload: Record<string, unknown> = { photo_id: modal.photoId, collections: [...modal.collections] };
    if (uploaded) {
      const cleanName = modal.name.trim();
      if (cleanName) payload.name = cleanName;
      payload.crop = normalizePhotoCrop(modal.crop);
    }
    const res = await runRevSystemCommand(store, "update_photo_metadata", payload);
    if (res?.photo) cachePhotos(store, [res.photo]);
    store.photoEditModal = emptyPhotoEditModalState();
    if (res) store.ingestPayload(res, false);
    else store.host.requestUpdate();
    if (store.currentScope === "system" && store.currentViewId === "photos") void loadPhotosPageOp(store, true);
    store.showToast(store.t("photos.updated_photo_toast"));
  } catch (err) {
    store.photoEditModal = { ...store.photoEditModal, busy: false };
    store.host.requestUpdate();
    await handleWsMutationError(store, err, "photos.update_photo_failed");
  }
}

export async function createPhotoCollectionOp(store: StudioStoreContext, rawName: string): Promise<string | null> {
  const name = String(rawName || "").trim();
  if (!name) return null;
  const result = await store.runGuardedCommand("create_photo_collection", async () => {
    try {
      const res = await runRevSystemCommand(store, "create_photo_collection", { name });
      store.photosNewCollectionOpen = false;
      store.photosNewCollectionName = "";
      if (res) store.ingestPayload(res, false);
      store.showToast(store.t("photos.created_collection_toast", { name }));
      return String(res?.collection?.id || "").trim() || null;
    } catch (err) {
      await handleWsMutationError(store, err, "photos.create_collection_failed");
      return null;
    }
  });
  return result ?? null;
}

export async function createUploadCollectionOp(store: StudioStoreContext): Promise<string | null> {
  const modal = store.photoUploadModal;
  const name = modal.newCollectionName.trim();
  if (!modal.open || modal.uploading || modal.creatingCollection || !name) return null;
  store.photoUploadModal = { ...modal, creatingCollection: true };
  store.host.requestUpdate();
  const createdId = await createPhotoCollectionOp(store, name);
  store.photoUploadModal = createdId
    ? { ...store.photoUploadModal, collectionId: createdId, newCollectionOpen: false, newCollectionName: "", creatingCollection: false }
    : { ...store.photoUploadModal, creatingCollection: false };
  store.host.requestUpdate();
  return createdId;
}

export async function renamePhotoCollectionOp(
  store: StudioStoreContext,
  collectionId: string,
  rawName: string,
): Promise<void> {
  const cleanId = String(collectionId || "").trim();
  const name = String(rawName || "").trim();
  if (!cleanId || !name) return;
  await store.runGuardedCommand(`rename_photo_collection:${cleanId}`, async () => {
    try {
      const res = await runRevSystemCommand(store, "rename_photo_collection", { collection_id: cleanId, name });
      store.photosRenamingCollectionId = "";
      store.photosRenamingCollectionName = "";
      if (res) store.ingestPayload(res, false);
      store.showToast(store.t("photos.renamed_collection_toast", { name }));
    } catch (err) {
      await handleWsMutationError(store, err, "photos.rename_collection_failed");
    }
  });
}

export function requestDeletePhotoCollectionOp(
  store: StudioStoreContext,
  collectionId: string,
  name: string,
): void {
  const cleanId = String(collectionId || "").trim();
  if (!cleanId) return;
  store.openConfirm({
    kind: "delete_collection",
    title: store.t("confirm.delete_collection.title", { name }),
    consequence: store.t("confirm.delete_collection.body"),
    confirmLabel: store.t("confirm.delete_collection.confirm"),
    danger: true,
    onConfirm: async () => {
      await store.runGuardedCommand(`delete_photo_collection:${cleanId}`, async () => {
        try {
          const res = await runRevSystemCommand(store, "delete_photo_collection", { collection_id: cleanId });
          if (store.photosFilterCollection === cleanId) {
            store.photosFilterCollection = VIRTUAL_COLLECTION_ALL;
            store.photosPage = 1;
          }
          if (store.photosBulkTargetCollectionId === cleanId) store.photosBulkTargetCollectionId = "";
          if (res) store.ingestPayload(res, false);
          store.showToast(store.t("photos.deleted_collection_toast"));
        } catch (err) {
          await handleWsMutationError(store, err, "photos.delete_collection_failed");
        }
      });
    },
  });
}

export async function deletePhotoOp(store: StudioStoreContext, photoId: string): Promise<void> {
  const cleanId = String(photoId || "").trim();
  if (!cleanId) return;
  await store.runGuardedCommand(`delete_photo:${cleanId}`, async () => {
    try {
      const res = await runRevSystemCommand(store, "delete_photo", { photo_id: cleanId });
      store.photoKnownMetaCache.delete(cleanId);
      store.photosSelectedIds.delete(cleanId);
      if (store.photoEditModal.open && store.photoEditModal.photoId === cleanId) {
        store.photoEditModal = emptyPhotoEditModalState();
      }
      if (res) store.ingestPayload(res, false);
      if (store.currentScope === "system" && store.currentViewId === "photos") void loadPhotosPageOp(store, true);
      store.showToast(store.t("photos.deleted_photo_toast"));
    } catch (err) {
      await handleWsMutationError(store, err, "photos.delete_photo_failed");
    }
  });
}

export function requestDeletePhotoOp(store: StudioStoreContext, photoId: string, name?: string): void {
  const cleanId = String(photoId || "").trim();
  if (!cleanId) return;
  store.openConfirm({
    kind: "delete_photo",
    title: store.t("confirm.delete_photo.title", { name: String(name || cleanId).trim() }),
    consequence: store.t("confirm.delete_photo.body"),
    confirmLabel: store.t("confirm.delete_photo.confirm"),
    danger: true,
    onConfirm: async () => {
      await deletePhotoOp(store, cleanId);
    },
  });
}

export async function bulkUpdatePhotosOp(
  store: StudioStoreContext,
  options: { addCollection?: string; removeCollection?: string; deletePhotos?: boolean },
): Promise<void> {
  const ids = Array.from(store.photosSelectedIds);
  if (ids.length === 0) return;
  const payload: Record<string, unknown> = { photo_ids: ids };
  if (options.addCollection) payload.add_collection = options.addCollection;
  if (options.removeCollection) payload.remove_collection = options.removeCollection;
  if (options.deletePhotos) payload.delete = true;
  await store.runGuardedCommand("bulk_update_photos", async () => {
    try {
      const res = await runRevSystemCommand(store, "bulk_update_photos", payload);
      store.photosSelectedIds.clear();
      if (options.deletePhotos) store.photosSelectMode = false;
      if (res) store.ingestPayload(res, false);
      if (options.deletePhotos) {
        for (const id of ids) store.photoKnownMetaCache.delete(id);
      }
      if (store.currentScope === "system" && store.currentViewId === "photos") void loadPhotosPageOp(store, true);
      if (options.deletePhotos) {
        const count = res?.bulk_result?.deleted_ids?.length || ids.length;
        store.showToast(count === 1 ? store.t("photos.bulk_deleted_one_toast") : store.t("photos.bulk_deleted_many_toast", { count }));
      } else {
        const count = res?.bulk_result?.updated ?? ids.length;
        store.showToast(count === 1 ? store.t("photos.bulk_updated_one_toast") : store.t("photos.bulk_updated_many_toast", { count }));
      }
    } catch (err) {
      await handleWsMutationError(store, err, "photos.bulk_update_failed");
    }
  });
}

export function requestBulkDeletePhotosOp(store: StudioStoreContext): void {
  const deletableSelected = Array.from(store.photosSelectedIds).filter((id) => {
    const item = store.photoKnownMetaCache.get(id);
    return item ? isPhotoUploaded(item) : id.startsWith("photo:");
  });
  if (deletableSelected.length === 0) return;
  store.openConfirm({
    kind: "bulk_delete_photos",
    title: store.t("confirm.delete_photos_bulk.title", { count: deletableSelected.length }),
    consequence: store.t("confirm.delete_photos_bulk.body"),
    confirmLabel: store.t("confirm.delete_photos_bulk.confirm"),
    danger: true,
    onConfirm: async () => {
      store.photosSelectedIds.clear();
      for (const id of deletableSelected) store.photosSelectedIds.add(id);
      await bulkUpdatePhotosOp(store, { deletePhotos: true });
    },
  });
}

export async function browseMediaFolderOp(store: StudioStoreContext, root?: string, subpath?: string): Promise<void> {
  const reqSeq = ++mediaBrowseSeq;
  store.mediaImportModal = { ...store.mediaImportModal, loading: true, error: "", selectedPaths: [], page: 1 };
  store.host.requestUpdate();
  try {
    const res = await store.ws.browseMediaFolder(root, subpath);
    if (reqSeq !== mediaBrowseSeq || !store.mediaImportModal.open) return;
    const folderLeaf = (res.subpath || "").split("/").filter(Boolean).pop() || res.root || "";
    store.mediaImportModal = {
      ...store.mediaImportModal,
      loading: false,
      error: "",
      roots: res.roots || [],
      root: res.root || "",
      subpath: res.subpath || "",
      parentSubpath: res.parent_subpath ?? null,
      folders: res.folders || [],
      images: res.images || [],
      selectedPaths: [],
      page: 1,
      newCollectionName: store.mediaImportModal.useNewFolderCollection ? folderLeaf : store.mediaImportModal.newCollectionName,
    };
  } catch (err) {
    if (reqSeq !== mediaBrowseSeq || !store.mediaImportModal.open) return;
    store.mediaImportModal = {
      ...store.mediaImportModal,
      loading: false,
      error: formatWsError(err, store.t("media_import.browse_failed")),
    };
  }
  store.host.requestUpdate();
}

export function openMediaImportModalOp(store: StudioStoreContext): void {
  store.modalError = "";
  store.mediaImportModal = {
    ...emptyMediaImportModalState(),
    open: true,
    collectionId: store.photosFilterCollection.startsWith("col_") ? store.photosFilterCollection : "",
  };
  store.host.requestUpdate();
  void browseMediaFolderOp(store);
}

export function closeMediaImportModalOp(store: StudioStoreContext): void {
  if (store.mediaImportModal.importing) return;
  store.modalError = "";
  mediaBrowseSeq += 1;
  store.mediaImportProgress = null;
  store.mediaImportModal = emptyMediaImportModalState();
  store.host.requestUpdate();
}

export async function importSelectedMediaOp(store: StudioStoreContext): Promise<void> {
  const modal = store.mediaImportModal;
  if (modal.importing || !modal.root || modal.selectedPaths.length === 0) return;

  const allPaths = [...modal.selectedPaths];
  const total = allPaths.length;
  store.mediaImportModal = { ...modal, importing: true };
  store.mediaImportProgress = { done: 0, total };
  store.announcePolite(store.t("media_import.progress_batch", { done: 0, total }));
  store.host.requestUpdate();

  let totalImported = 0;
  let totalSkipped = 0;
  let totalFailed = 0;
  let resolvedCollectionId = modal.useNewFolderCollection ? "" : modal.collectionId || "";
  const wantNewColName = modal.useNewFolderCollection ? modal.newCollectionName.trim() : "";
  let lastRes = null;

  try {
    for (let offset = 0; offset < total; offset += MEDIA_IMPORT_CHUNK_SIZE) {
      const chunk = allPaths.slice(offset, offset + MEDIA_IMPORT_CHUNK_SIZE);
      const payload: Record<string, unknown> = { root: modal.root, paths: chunk, deduplicate: modal.deduplicate };
      if (resolvedCollectionId) payload.collection_id = resolvedCollectionId;
      else if (wantNewColName) payload.new_collection_name = wantNewColName;

      const res = await runRevSystemCommand(store, "import_media_photos", payload);
      lastRes = res;
      const imp = res?.import_result;
      totalImported += imp?.imported ?? chunk.length;
      totalSkipped += imp?.skipped ?? 0;
      totalFailed += imp?.failed?.length ?? 0;
      const createdColId = String(imp?.collection_id || res?.collection?.id || "").trim();
      if (!resolvedCollectionId && createdColId) resolvedCollectionId = createdColId;

      const done = Math.min(total, offset + chunk.length);
      store.mediaImportProgress = { done, total };
      if (done < total) store.announcePolite(store.t("media_import.progress_batch", { done, total }));
      if (res) store.ingestPayload(res, false);
      else store.host.requestUpdate();
    }

    store.mediaImportProgress = null;
    store.mediaImportModal = emptyMediaImportModalState();
    if (!lastRes) store.host.requestUpdate();

    const skippedSuffix =
      totalSkipped === 1
        ? store.t("media_import.skipped_suffix_one")
        : totalSkipped > 1
          ? store.t("media_import.skipped_suffix_many", { count: totalSkipped })
          : "";
    const failedSuffix = totalFailed > 0 ? store.t("media_import.failed_suffix", { count: totalFailed }) : "";
    store.showToast(
      totalImported === 1
        ? store.t("media_import.summary_toast_one", { skippedSuffix, failedSuffix })
        : store.t("media_import.summary_toast_many", { imported: totalImported, skippedSuffix, failedSuffix }),
    );
  } catch (err) {
    store.mediaImportProgress = null;
    store.mediaImportModal = { ...store.mediaImportModal, importing: false };
    store.host.requestUpdate();
    await handleWsMutationError(store, err, "media_import.import_failed");
  }
}

export async function setDevicePhotoPoolOp(
  store: StudioStoreContext,
  options: {
    target: PhotoPoolTarget;
    mode: PhotoPoolMode;
    sourceId?: string;
    collectionId?: string;
    photoIds?: readonly string[];
    cycleMinutes?: number;
    shuffle?: boolean;
  },
  toastMessage?: string,
): Promise<boolean> {
  const targetSubentryId = store.activeSubentryId;
  if (!targetSubentryId) return false;
  const basePayload: Record<string, unknown> = { target: options.target, mode: options.mode };
  if (options.sourceId !== undefined) basePayload.source_id = options.sourceId;
  if (options.collectionId !== undefined) basePayload.collection_id = options.collectionId;
  if (options.photoIds !== undefined) basePayload.photo_ids = [...options.photoIds];
  if (options.cycleMinutes !== undefined) basePayload.cycle_minutes = options.cycleMinutes;
  if (options.shuffle !== undefined) basePayload.shuffle = options.shuffle;

  void store.entity.flushDeviceBucket(targetSubentryId);
  return store.entity.enqueueDeviceTask(targetSubentryId, async () => {
    try {
      const expectedRev = store.getKnownDeviceConfigRev(targetSubentryId);
      const payload: Record<string, unknown> = {
        ...basePayload,
        ...(expectedRev > 0 ? { expected_config_rev: expectedRev } : {}),
      };
      const res = await store.ws.runDeviceCommand(targetSubentryId, "set_device_photo_pool", payload);
      if (store.host.isConnected === false) return true;
      if (res && res.subentry_id === targetSubentryId && res.device_config_rev > 0) {
        store.recordKnownDeviceConfigRev(targetSubentryId, res.device_config_rev);
      }
      if (res && store.activeSubentryId === targetSubentryId) store.ingestPayload(res, false);
      if (toastMessage) store.showToast(toastMessage);
      else store.showSavedToast();
      return true;
    } catch (err) {
      await handleWsMutationError(store, err, "photos.pool_update_failed");
      return false;
    }
  });
}

export function openPhotoPickerModalOp(
  store: StudioStoreContext,
  target: PhotoPoolTarget,
  options?: {
    groupId?: string;
    initialMode?: "photos" | "collection";
    initialCollectionId?: string;
    initialSelectedIds?: readonly string[];
    singleOnly?: boolean;
    batchKey?: string;
  },
): void {
  store.modalError = "";
  const isGroup = target === "group_wallpaper" || target === "group_screensaver";
  const isBatch = target === "batch_wallpaper" || target === "batch_screensaver";
  const isScreensaver =
    target === "screensaver" || target === "group_screensaver" || target === "batch_screensaver";
  const cfg = store.state?.config || {};

  let mode: "photos" | "collection" = options?.initialMode ?? "photos";
  let collectionId = options?.initialCollectionId ?? VIRTUAL_COLLECTION_ALL;
  let initialIds: string[] = options?.initialSelectedIds ? [...options.initialSelectedIds] : [];

  if (!isGroup && !isBatch) {
    const rawMode = String(isScreensaver ? cfg.screensaver_photo_mode || "off" : cfg.wallpaper_mode || "off");
    mode = rawMode === "collection" ? "collection" : "photos";
    const rawSingle = String(isScreensaver ? cfg.screensaver_photo_source || "" : cfg.wallpaper_source || "");
    collectionId = String(
      (isScreensaver ? cfg.screensaver_photo_collection : cfg.wallpaper_collection) || VIRTUAL_COLLECTION_ALL,
    );
    const rawList = isScreensaver ? cfg.screensaver_photo_ids : cfg.wallpaper_favorites;
    const rawCustomIds = Array.isArray(rawList) ? (rawList as string[]) : [];
    initialIds =
      rawMode === "single"
        ? rawSingle ? [rawSingle] : []
        : rawMode === "custom"
          ? rawCustomIds
          : rawCustomIds.length > 0
            ? rawCustomIds
            : rawSingle
              ? [rawSingle]
              : [];
  }

  const singleOnly = Boolean(options?.singleOnly || isBatch);
  const selectedIds = Array.from(new Set(initialIds.map((i) => String(i || "").trim()).filter(Boolean))).slice(
    0,
    singleOnly ? 1 : undefined,
  );

  store.photoPickerModal = {
    ...emptyPhotoPickerModalState(),
    open: true,
    target,
    mode: singleOnly ? "photos" : mode,
    collectionId: collectionId || VIRTUAL_COLLECTION_ALL,
    selectedIds,
    search: "",
    filterCollection: VIRTUAL_COLLECTION_ALL,
    busy: false,
    page: 1,
    groupId: String(options?.groupId || ""),
    singleOnly,
    batchKey: String(options?.batchKey || ""),
  };
  store.host.requestUpdate();
  void loadPhotoPickerPageOp(store, true);
}

export function closePhotoPickerModalOp(store: StudioStoreContext): void {
  if (store.photoPickerModal.busy) return;
  store.modalError = "";
  pickerPageSeq += 1;
  store.photoPickerModal = emptyPhotoPickerModalState();
  store.host.requestUpdate();
}

export async function applyPhotoPickerModalOp(store: StudioStoreContext): Promise<void> {
  const modal = store.photoPickerModal;
  if (!modal.open || modal.busy) return;
  const cleanIds = Array.from(new Set(modal.selectedIds.map((i) => String(i || "").trim()).filter(Boolean)));

  if (modal.target === "batch_wallpaper" || modal.target === "batch_screensaver") {
    const key = modal.batchKey || (modal.target === "batch_screensaver" ? "screensaver_photo_source" : "wallpaper_source");
    store.groups.stageBatchSetting(key, cleanIds[0] || "");
    store.photoPickerModal = emptyPhotoPickerModalState();
    store.host.requestUpdate();
    return;
  }

  const wireMode: Exclude<PhotoPoolMode, "off"> =
    modal.mode === "collection" ? "collection" : cleanIds.length === 1 ? "single" : "custom";

  if (modal.target === "group_wallpaper" || modal.target === "group_screensaver") {
    const gid = modal.groupId;
    if (!gid) {
      store.photoPickerModal = emptyPhotoPickerModalState();
      store.host.requestUpdate();
      return;
    }
    store.photoPickerModal = { ...modal, selectedIds: cleanIds, busy: true };
    store.host.requestUpdate();
    const isSs = modal.target === "group_screensaver";
    const modeKey = isSs ? "screensaver_photo_mode" : "wallpaper_mode";
    const srcKey = isSs ? "screensaver_photo_source" : "wallpaper_source";
    const colKey = isSs ? "screensaver_photo_collection" : "wallpaper_collection";
    const idsKey = isSs ? "screensaver_photo_ids" : "wallpaper_favorites";
    await store.groups.updateGroupBaseline(gid, {
      [modeKey]: wireMode,
      [srcKey]: wireMode === "single" ? cleanIds[0] || "" : "",
      [colKey]: wireMode === "collection" ? modal.collectionId : "",
      [idsKey]: wireMode === "custom" ? cleanIds : [],
    });
    store.photoPickerModal = emptyPhotoPickerModalState();
    store.host.requestUpdate();
    return;
  }

  const isScreensaver = modal.target === "screensaver";
  store.photoPickerModal = { ...modal, selectedIds: cleanIds, busy: true };
  store.host.requestUpdate();

  const cfg = store.state?.config || {};
  const currentCycle = Number(isScreensaver ? cfg.screensaver_cycle_minutes ?? 5 : cfg.wallpaper_cycle_minutes ?? 0);
  const ok = await setDevicePhotoPoolOp(store, {
    target: modal.target,
    mode: wireMode,
    ...(wireMode === "single" && cleanIds[0] !== undefined ? { sourceId: cleanIds[0] } : {}),
    ...(wireMode === "collection" ? { collectionId: modal.collectionId } : {}),
    ...(wireMode === "custom" ? { photoIds: cleanIds } : {}),
    cycleMinutes: wireMode === "single" ? 0 : currentCycle > 0 ? currentCycle : isScreensaver ? 5 : 15,
    ...(isScreensaver ? { shuffle: Boolean(cfg.screensaver_shuffle) } : {}),
  });

  store.photoPickerModal = ok ? emptyPhotoPickerModalState() : { ...store.photoPickerModal, busy: false };
  store.host.requestUpdate();
}
