/**
 * Photo Library, Collections, Non-Destructive Crop, HA Media Import, & Device Photo Pool
 * operations (`D-072`).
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

export const MEDIA_IMPORT_CHUNK_SIZE = 15;
import type {
  PhotoItem,
  PhotoPoolMode,
  PhotoPoolTarget,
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

export function filterEligiblePhotoIds(
  ids: readonly string[] | undefined,
  photos: readonly PhotoItem[],
  excludeDynamic = false,
): string[] {
  const eligible = new Set(
    photos.filter((p) => !excludeDynamic || !isPhotoDynamic(p)).map((p) => p.id),
  );
  const out: string[] = [];
  const seen = new Set<string>();
  for (const raw of ids || []) {
    const id = String(raw || "").trim();
    if (!id || seen.has(id) || !eligible.has(id)) continue;
    seen.add(id);
    out.push(id);
  }
  return out;
}

export function derivePhotoBaseName(filename: string): string {
  const clean = String(filename || "")
    .replace(/^.*[\\/]/, "")
    .replace(/\.[^.]+$/, "")
    .replace(/[_-]+/g, " ")
    .trim();
  return clean || "Photo";
}

export function filterLibraryPhotos(
  photos: readonly PhotoItem[],
  filterCollection: string,
  search: string,
  options?: { excludeDynamic?: boolean },
): PhotoItem[] {
  const q = String(search || "").trim().toLowerCase();
  return photos.filter((p) => {
    if (options?.excludeDynamic && isPhotoDynamic(p)) {
      return false;
    }
    if (filterCollection === VIRTUAL_COLLECTION_DEFAULTS) {
      if (isPhotoUploaded(p)) return false;
    } else if (filterCollection === VIRTUAL_COLLECTION_UPLOADS) {
      if (!isPhotoUploaded(p)) return false;
    } else if (filterCollection === VIRTUAL_COLLECTION_UNCATEGORIZED) {
      if (!isPhotoUploaded(p) || (p.collections || []).length > 0) return false;
    } else if (filterCollection && filterCollection !== VIRTUAL_COLLECTION_ALL) {
      if (!(p.collections || []).includes(filterCollection)) return false;
    }
    if (q) {
      const hay = `${p.name || ""} ${p.id || ""} ${p.media_source_path || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function resolveCollectionDisplayName(store: StudioStoreContext, collectionId: string): string {
  if (!collectionId || collectionId === VIRTUAL_COLLECTION_ALL) {
    return store.t("photos.filter_all");
  }
  if (collectionId === VIRTUAL_COLLECTION_DEFAULTS) {
    return store.t("photos.filter_defaults");
  }
  if (collectionId === VIRTUAL_COLLECTION_UPLOADS) {
    return store.t("photos.filter_my_photos");
  }
  if (collectionId === VIRTUAL_COLLECTION_UNCATEGORIZED) {
    return store.t("photos.filter_uncategorized");
  }
  const found = (store.state?.photo_collections || []).find((c) => c.id === collectionId);
  return found?.name || collectionId;
}

export function resolvePoolPhotos(
  photos: readonly PhotoItem[],
  mode: string,
  singleSource: string,
  collectionId: string,
  customIds: readonly string[],
  options?: { excludeDynamic?: boolean },
): PhotoItem[] {
  const pool = options?.excludeDynamic ? photos.filter((p) => !isPhotoDynamic(p)) : [...photos];
  if (mode === "off") return [];
  if (mode === "single") {
    const found = pool.find((p) => p.id === singleSource);
    return found ? [found] : [];
  }
  if (mode === "collection") {
    return filterLibraryPhotos(pool, collectionId || VIRTUAL_COLLECTION_ALL, "", options);
  }
  if (mode === "custom") {
    const byId = new Map(pool.map((p) => [p.id, p]));
    const seen = new Set<string>();
    const out: PhotoItem[] = [];
    for (const id of customIds) {
      if (seen.has(id)) continue;
      const item = byId.get(id);
      if (item) {
        seen.add(id);
        out.push(item);
      }
    }
    return out;
  }
  return [];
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

let stagedUploadSeq = 0;
let activeUploadAbortController: AbortController | null = null;
let mediaBrowseSeq = 0;
let photosPageSeq = 0;
let pickerPageSeq = 0;

export function cacheKnownPhotos(
  store: StudioStoreContext,
  photos: readonly PhotoItem[],
): void {
  for (const photo of photos) {
    if (photo?.id) {
      store.photoKnownMetaCache.set(photo.id, photo);
    }
  }
}

export async function loadPhotosPageOp(
  store: StudioStoreContext,
  force = false,
): Promise<void> {
  if (!store.ws.hass || store.studioRevMismatch) return;
  const collection = store.photosFilterCollection || VIRTUAL_COLLECTION_ALL;
  const query = store.photosSearch.trim();
  const page = Math.max(1, store.photosPage || 1);
  const token = store.state?.wallpaper_token ?? 0;
  const nextKey = `${collection}|${query}|${page}|${token}`;
  if (!force && store.photosPageQueryKey === nextKey && store.photosPageData) {
    return;
  }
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
    cacheKnownPhotos(store, res.items || []);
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

export async function loadPhotoPickerPageOp(
  store: StudioStoreContext,
  _force = false,
): Promise<void> {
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
      cacheKnownPhotos(store, res.items || []);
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
      cacheKnownPhotos(store, res.items || []);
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
    new Set(
      ids
        .map((i) => String(i || "").trim())
        .filter((i) => Boolean(i) && !store.photoKnownMetaCache.has(i)),
    ),
  );
  if (missing.length === 0) return;
  try {
    const res = await store.ws.browsePhotoLibrary({
      ids: missing.slice(0, PHOTO_LIBRARY_PAGE_SIZE),
      pageSize: PHOTO_LIBRARY_PAGE_SIZE,
    });
    if (store.host.isConnected === false) return;
    cacheKnownPhotos(store, res.items || []);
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
  const defaultCol =
    options?.defaultCollectionId ??
    (store.photosFilterCollection.startsWith("col_") ? store.photosFilterCollection : "");
  store.photoUploadModal = {
    ...emptyPhotoUploadModalState(),
    open: true,
    collectionId: defaultCol,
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
  if (onCancel) {
    onCancel();
  }
  store.host.requestUpdate();
}

export function stageUploadFilesOp(store: StudioStoreContext, fileList: FileList | readonly File[]): void {
  const incoming = Array.from(fileList || []);
  if (!incoming.length) return;
  const nextFiles = [...store.photoUploadModal.files];
  for (const file of incoming) {
    if (!file) continue;
    if (file.size > MAX_WALLPAPER_UPLOAD_BYTES) {
      store.showToast(
        store.t("photo_upload.file_too_large", { name: file.name || "image" }),
        true,
      );
      continue;
    }
    const id = `staged_${++stagedUploadSeq}`;
    const objectUrl =
      typeof URL !== "undefined" && typeof URL.createObjectURL === "function"
        ? URL.createObjectURL(file)
        : "";
    nextFiles.push({
      id,
      file,
      name: derivePhotoBaseName(file.name),
      crop: { ...DEFAULT_PHOTO_CROP },
      objectUrl,
      width: 0,
      height: 0,
    });
  }
  const activeIdx =
    store.photoUploadModal.files.length === 0 && nextFiles.length > 0
      ? 0
      : Math.min(store.photoUploadModal.activeIndex, Math.max(0, nextFiles.length - 1));
  store.photoUploadModal = {
    ...store.photoUploadModal,
    files: nextFiles,
    activeIndex: activeIdx,
    draggingFiles: false,
  };
  store.host.requestUpdate();
}

export function removeStagedUploadOp(store: StudioStoreContext, index: number): void {
  const files = store.photoUploadModal.files;
  if (index < 0 || index >= files.length || store.photoUploadModal.uploading) return;
  const removed = files[index];
  if (removed) revokeStagedUrls([removed]);
  const next = files.filter((_, i) => i !== index);
  const prevActive = store.photoUploadModal.activeIndex;
  const nextActive =
    index < prevActive
      ? Math.max(0, prevActive - 1)
      : Math.min(prevActive, Math.max(0, next.length - 1));
  store.photoUploadModal = {
    ...store.photoUploadModal,
    files: next,
    activeIndex: nextActive,
  };
  store.host.requestUpdate();
}

export async function uploadAllStagedPhotosOp(store: StudioStoreContext): Promise<void> {
  let modal = store.photoUploadModal;
  if (modal.uploading || modal.creatingCollection || modal.files.length === 0) return;

  if (modal.newCollectionOpen && modal.newCollectionName.trim()) {
    const createdId = await createUploadCollectionOp(store);
    if (!createdId) return;
    modal = store.photoUploadModal;
  }

  store.photoUploadModal = {
    ...modal,
    uploading: true,
    currentIndex: 0,
    totalCount: modal.files.length,
    currentPercent: 0,
  };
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
      store.photoUploadModal = {
        ...store.photoUploadModal,
        currentIndex: completedCount + 1,
        currentPercent: 0,
      };
      store.host.requestUpdate();

      const res = await store.ws.uploadWallpaperMultipart({
        file: item.file,
        name: item.name.trim() || derivePhotoBaseName(item.file.name),
        crop: normalizePhotoCrop(item.crop),
        ...(colId ? { collectionId: colId } : {}),
        ...(controller?.signal ? { signal: controller.signal } : {}),
        onProgress: (pct) => {
          if (pct === store.photoUploadModal.currentPercent) return;
          store.photoUploadModal = {
            ...store.photoUploadModal,
            currentPercent: pct,
          };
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
      if (res.photo) {
        cacheKnownPhotos(store, [res.photo]);
      }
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
    if (store.currentScope === "system" && store.currentViewId === "photos") {
      void loadPhotosPageOp(store, true);
    }
    if (onComplete) {
      onComplete(uploadedIds);
    }
  } catch (err) {
    if (controller?.signal.aborted && !store.host.isConnected) {
      return;
    }
    if (isStudioRevMismatchError(err) || store.studioRevMismatch) {
      store.photoUploadModal = { ...store.photoUploadModal, uploading: false };
      store.host.requestUpdate();
      return;
    }
    store.photoUploadModal = {
      ...store.photoUploadModal,
      uploading: false,
    };
    store.host.requestUpdate();
    store.showToast(formatWsError(err, store.t("photo_upload.upload_failed")), true);
  } finally {
    if (activeUploadAbortController === controller) {
      activeUploadAbortController = null;
    }
  }
}

// ---------- Photo Editor & Crop Modal ----------

export function openPhotoEditModalOp(store: StudioStoreContext, photo: PhotoItem): void {
  store.modalError = "";
  cacheKnownPhotos(store, [photo]);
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

  const photo =
    modal.photo ?? store.photoKnownMetaCache.get(modal.photoId) ?? null;
  const uploaded = photo ? isPhotoUploaded(photo) : modal.photoId.startsWith("photo:");

  store.photoEditModal = { ...modal, busy: true };
  store.host.requestUpdate();

  try {
    const expectedSysRev = store.state?.system_config_rev ?? 0;
    const payload: Record<string, unknown> = {
      photo_id: modal.photoId,
      collections: [...modal.collections],
      ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
    };
    if (uploaded) {
      const cleanName = modal.name.trim();
      if (cleanName) payload.name = cleanName;
      payload.crop = normalizePhotoCrop(modal.crop);
    }
    const res = await store.ws.runSystemCommand(
      "update_photo_metadata",
      payload,
      store.activeSubentryId || null,
    );
    if (res?.photo) {
      cacheKnownPhotos(store, [res.photo]);
    }
    store.photoEditModal = emptyPhotoEditModalState();
    if (res) store.ingestPayload(res, false);
    else store.host.requestUpdate();
    if (store.currentScope === "system" && store.currentViewId === "photos") {
      void loadPhotosPageOp(store, true);
    }
    store.showToast(store.t("photos.updated_photo_toast"));
  } catch (err) {
    store.photoEditModal = { ...store.photoEditModal, busy: false };
    store.host.requestUpdate();
    if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
    if (isConflictError(err)) {
      await store.refreshState();
      store.showToast(store.t("sync.conflict_reloaded"), true);
      return;
    }
    store.showToast(formatWsError(err, store.t("photos.update_photo_failed")), true);
  }
}

// ---------- Photo Library Collections & Bulk Actions ----------

export async function createPhotoCollectionOp(
  store: StudioStoreContext,
  rawName: string,
): Promise<string | null> {
  const name = String(rawName || "").trim();
  if (!name) return null;
  const result = await store.runGuardedCommand("create_photo_collection", async () => {
    try {
      const expectedSysRev = store.state?.system_config_rev ?? 0;
      const res = await store.ws.runSystemCommand(
        "create_photo_collection",
        {
          name,
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
        store.activeSubentryId || null,
      );
      store.photosNewCollectionOpen = false;
      store.photosNewCollectionName = "";
      if (res) store.ingestPayload(res, false);
      store.showToast(store.t("photos.created_collection_toast", { name }));
      const createdId = String(res?.collection?.id || "").trim();
      return createdId || null;
    } catch (err) {
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return null;
      if (isConflictError(err)) {
        await store.refreshState();
        store.showToast(store.t("sync.conflict_reloaded"), true);
        return null;
      }
      store.showToast(formatWsError(err, store.t("photos.create_collection_failed")), true);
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
  if (createdId) {
    store.photoUploadModal = {
      ...store.photoUploadModal,
      collectionId: createdId,
      newCollectionOpen: false,
      newCollectionName: "",
      creatingCollection: false,
    };
  } else {
    store.photoUploadModal = {
      ...store.photoUploadModal,
      creatingCollection: false,
    };
  }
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
      const expectedSysRev = store.state?.system_config_rev ?? 0;
      const res = await store.ws.runSystemCommand(
        "rename_photo_collection",
        {
          collection_id: cleanId,
          name,
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
        store.activeSubentryId || null,
      );
      store.photosRenamingCollectionId = "";
      store.photosRenamingCollectionName = "";
      if (res) store.ingestPayload(res, false);
      store.showToast(store.t("photos.renamed_collection_toast", { name }));
    } catch (err) {
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
      if (isConflictError(err)) {
        await store.refreshState();
        store.showToast(store.t("sync.conflict_reloaded"), true);
        return;
      }
      store.showToast(formatWsError(err, store.t("photos.rename_collection_failed")), true);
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
          const expectedSysRev = store.state?.system_config_rev ?? 0;
          const res = await store.ws.runSystemCommand(
            "delete_photo_collection",
            {
              collection_id: cleanId,
              ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
            },
            store.activeSubentryId || null,
          );
          if (store.photosFilterCollection === cleanId) {
            store.photosFilterCollection = VIRTUAL_COLLECTION_ALL;
            store.photosPage = 1;
          }
          if (store.photosBulkTargetCollectionId === cleanId) {
            store.photosBulkTargetCollectionId = "";
          }
          if (res) store.ingestPayload(res, false);
          store.showToast(store.t("photos.deleted_collection_toast"));
        } catch (err) {
          if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
          if (isConflictError(err)) {
            await store.refreshState();
            store.showToast(store.t("sync.conflict_reloaded"), true);
            return;
          }
          store.showToast(formatWsError(err, store.t("photos.delete_collection_failed")), true);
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
      const expectedSysRev = store.state?.system_config_rev ?? 0;
      const res = await store.ws.runSystemCommand(
        "delete_photo",
        {
          photo_id: cleanId,
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
        store.activeSubentryId || null,
      );
      store.photoKnownMetaCache.delete(cleanId);
      store.photosSelectedIds.delete(cleanId);
      if (store.photoEditModal.open && store.photoEditModal.photoId === cleanId) {
        store.photoEditModal = emptyPhotoEditModalState();
      }
      if (res) store.ingestPayload(res, false);
      if (store.currentScope === "system" && store.currentViewId === "photos") {
        void loadPhotosPageOp(store, true);
      }
      store.showToast(store.t("photos.deleted_photo_toast"));
    } catch (err) {
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
      if (isConflictError(err)) {
        await store.refreshState();
        store.showToast(store.t("sync.conflict_reloaded"), true);
        return;
      }
      store.showToast(formatWsError(err, store.t("photos.delete_photo_failed")), true);
    }
  });
}

export function requestDeletePhotoOp(store: StudioStoreContext, photoId: string, name?: string): void {
  const cleanId = String(photoId || "").trim();
  if (!cleanId) return;
  const label = String(name || cleanId).trim();
  store.openConfirm({
    kind: "delete_photo",
    title: store.t("confirm.delete_photo.title", { name: label }),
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
      const expectedSysRev = store.state?.system_config_rev ?? 0;
      const res = await store.ws.runSystemCommand(
        "bulk_update_photos",
        {
          ...payload,
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
        store.activeSubentryId || null,
      );
      store.photosSelectedIds.clear();
      if (options.deletePhotos) {
        store.photosSelectMode = false;
      }
      if (res) store.ingestPayload(res, false);
      if (options.deletePhotos) {
        for (const id of ids) store.photoKnownMetaCache.delete(id);
      }
      if (store.currentScope === "system" && store.currentViewId === "photos") {
        void loadPhotosPageOp(store, true);
      }
      const deletedCount = res?.bulk_result?.deleted_ids?.length ?? 0;
      const updatedCount = res?.bulk_result?.updated ?? ids.length;
      if (options.deletePhotos) {
        const finalDeleted = deletedCount || ids.length;
        store.showToast(
          finalDeleted === 1
            ? store.t("photos.bulk_deleted_one_toast")
            : store.t("photos.bulk_deleted_many_toast", { count: finalDeleted }),
        );
      } else {
        store.showToast(
          updatedCount === 1
            ? store.t("photos.bulk_updated_one_toast")
            : store.t("photos.bulk_updated_many_toast", { count: updatedCount }),
        );
      }
    } catch (err) {
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
      if (isConflictError(err)) {
        await store.refreshState();
        store.showToast(store.t("sync.conflict_reloaded"), true);
        return;
      }
      store.showToast(formatWsError(err, store.t("photos.bulk_update_failed")), true);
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
      for (const id of deletableSelected) {
        store.photosSelectedIds.add(id);
      }
      await bulkUpdatePhotosOp(store, { deletePhotos: true });
    },
  });
}

// ---------- HA Media Folder Import Modal ----------

export async function browseMediaFolderOp(
  store: StudioStoreContext,
  root?: string,
  subpath?: string,
): Promise<void> {
  const reqSeq = ++mediaBrowseSeq;
  store.mediaImportModal = {
    ...store.mediaImportModal,
    loading: true,
    error: "",
    selectedPaths: [],
    page: 1,
  };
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
      newCollectionName: store.mediaImportModal.useNewFolderCollection
        ? folderLeaf
        : store.mediaImportModal.newCollectionName,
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
  const defaultCol = store.photosFilterCollection.startsWith("col_")
    ? store.photosFilterCollection
    : "";
  store.mediaImportModal = {
    ...emptyMediaImportModalState(),
    open: true,
    collectionId: defaultCol,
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
      const expectedSysRev = store.state?.system_config_rev ?? 0;
      const payload: Record<string, unknown> = {
        root: modal.root,
        paths: chunk,
        deduplicate: modal.deduplicate,
        ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
      };
      if (resolvedCollectionId) {
        payload.collection_id = resolvedCollectionId;
      } else if (wantNewColName) {
        payload.new_collection_name = wantNewColName;
      }

      const res = await store.ws.runSystemCommand(
        "import_media_photos",
        payload,
        store.activeSubentryId || null,
      );
      lastRes = res;
      const imp = res?.import_result;
      totalImported += imp?.imported ?? chunk.length;
      totalSkipped += imp?.skipped ?? 0;
      totalFailed += imp?.failed?.length ?? 0;
      const createdColId = String(imp?.collection_id || res?.collection?.id || "").trim();
      if (!resolvedCollectionId && createdColId) {
        resolvedCollectionId = createdColId;
      }
      const done = Math.min(total, offset + chunk.length);
      store.mediaImportProgress = { done, total };
      if (done < total) {
        store.announcePolite(store.t("media_import.progress_batch", { done, total }));
      }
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
    const failedSuffix =
      totalFailed > 0
        ? store.t("media_import.failed_suffix", { count: totalFailed })
        : "";
    store.showToast(
      totalImported === 1
        ? store.t("media_import.summary_toast_one", { skippedSuffix, failedSuffix })
        : store.t("media_import.summary_toast_many", {
            imported: totalImported,
            skippedSuffix,
            failedSuffix,
          }),
    );
  } catch (err) {
    store.mediaImportProgress = null;
    store.mediaImportModal = { ...store.mediaImportModal, importing: false };
    store.host.requestUpdate();
    if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
    if (isConflictError(err)) {
      await store.refreshState();
      store.showToast(store.t("sync.conflict_reloaded"), true);
      return;
    }
    store.showToast(formatWsError(err, store.t("media_import.import_failed")), true);
  }
}

// ---------- Device Photo Pool Picker & Command ----------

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
  const basePayload: Record<string, unknown> = {
    target: options.target,
    mode: options.mode,
  };
  if (options.sourceId !== undefined) basePayload.source_id = options.sourceId;
  if (options.collectionId !== undefined) basePayload.collection_id = options.collectionId;
  if (options.photoIds !== undefined) basePayload.photo_ids = [...options.photoIds];
  if (options.cycleMinutes !== undefined) basePayload.cycle_minutes = options.cycleMinutes;
  if (options.shuffle !== undefined) basePayload.shuffle = options.shuffle;

  void store.entity.flushDeviceBucket(targetSubentryId);
  return store.entity.enqueueDeviceTask(targetSubentryId, async () => {
    try {
      const payload: Record<string, unknown> = { ...basePayload };
      const expectedRev = store.getKnownDeviceConfigRev(targetSubentryId);
      if (expectedRev > 0) {
        payload.expected_config_rev = expectedRev;
      }
      const res = await store.ws.runDeviceCommand(
        targetSubentryId,
        "set_device_photo_pool",
        payload,
      );
      if (store.host.isConnected === false) return true;
      if (res && res.subentry_id === targetSubentryId && res.device_config_rev > 0) {
        store.recordKnownDeviceConfigRev(targetSubentryId, res.device_config_rev);
      }
      if (res && store.activeSubentryId === targetSubentryId) {
        store.ingestPayload(res, false);
      }
      if (toastMessage) {
        store.showToast(toastMessage);
      } else {
        store.showSavedToast();
      }
      return true;
    } catch (err) {
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return false;
      if (isConflictError(err)) {
        await store.refreshState();
        store.showToast(store.t("sync.conflict_reloaded"), true);
        return false;
      }
      store.showToast(formatWsError(err, store.t("photos.pool_update_failed")), true);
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
    const rawMode = String(
      isScreensaver ? cfg.screensaver_photo_mode || "off" : cfg.wallpaper_mode || "off",
    );
    mode = rawMode === "collection" ? "collection" : "photos";
    const rawSingleSource = String(
      isScreensaver ? cfg.screensaver_photo_source || "" : cfg.wallpaper_source || "",
    );
    collectionId = String(
      isScreensaver
        ? cfg.screensaver_photo_collection || VIRTUAL_COLLECTION_ALL
        : cfg.wallpaper_collection || VIRTUAL_COLLECTION_ALL,
    );
    const rawCustomIds = Array.isArray(
      isScreensaver ? cfg.screensaver_photo_ids : cfg.wallpaper_favorites,
    )
      ? ((isScreensaver ? cfg.screensaver_photo_ids : cfg.wallpaper_favorites) as string[])
      : [];
    initialIds =
      rawMode === "single"
        ? rawSingleSource
          ? [rawSingleSource]
          : []
        : rawMode === "custom"
          ? rawCustomIds
          : rawCustomIds.length > 0
            ? rawCustomIds
            : rawSingleSource
              ? [rawSingleSource]
              : [];
  }

  const singleOnly = Boolean(options?.singleOnly || isBatch);
  const selectedIds = Array.from(
    new Set(initialIds.map((i) => String(i || "").trim()).filter(Boolean)),
  ).slice(0, singleOnly ? 1 : undefined);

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

  const cleanSelectedIds = Array.from(
    new Set(modal.selectedIds.map((i) => String(i || "").trim()).filter(Boolean)),
  );

  if (modal.target === "batch_wallpaper" || modal.target === "batch_screensaver") {
    const key =
      modal.batchKey ||
      (modal.target === "batch_screensaver" ? "screensaver_photo_source" : "wallpaper_source");
    const chosen = cleanSelectedIds[0] || "";
    store.groups.stageBatchSetting(key, chosen);
    store.photoPickerModal = emptyPhotoPickerModalState();
    store.host.requestUpdate();
    return;
  }

  if (modal.target === "group_wallpaper" || modal.target === "group_screensaver") {
    const gid = modal.groupId;
    if (!gid) {
      store.photoPickerModal = emptyPhotoPickerModalState();
      store.host.requestUpdate();
      return;
    }
    const isGroupSs = modal.target === "group_screensaver";
    store.photoPickerModal = { ...modal, selectedIds: cleanSelectedIds, busy: true };
    store.host.requestUpdate();
    const wireMode: Exclude<PhotoPoolMode, "off"> =
      modal.mode === "collection"
        ? "collection"
        : cleanSelectedIds.length === 1
          ? "single"
          : "custom";
    const patch: Record<string, unknown> = isGroupSs
      ? wireMode === "collection"
        ? {
            screensaver_photo_mode: "collection",
            screensaver_photo_collection: modal.collectionId,
            screensaver_photo_source: "",
            screensaver_photo_ids: [],
          }
        : wireMode === "single"
          ? {
              screensaver_photo_mode: "single",
              screensaver_photo_source: cleanSelectedIds[0] || "",
              screensaver_photo_collection: "",
              screensaver_photo_ids: [],
            }
          : {
              screensaver_photo_mode: "custom",
              screensaver_photo_source: "",
              screensaver_photo_collection: "",
              screensaver_photo_ids: cleanSelectedIds,
            }
      : wireMode === "collection"
        ? {
            wallpaper_mode: "collection",
            wallpaper_collection: modal.collectionId,
            wallpaper_source: "",
            wallpaper_favorites: [],
          }
        : wireMode === "single"
          ? {
              wallpaper_mode: "single",
              wallpaper_source: cleanSelectedIds[0] || "",
              wallpaper_collection: "",
              wallpaper_favorites: [],
            }
          : {
              wallpaper_mode: "custom",
              wallpaper_source: "",
              wallpaper_collection: "",
              wallpaper_favorites: cleanSelectedIds,
            };
    await store.groups.updateGroupBaseline(gid, patch);
    store.photoPickerModal = emptyPhotoPickerModalState();
    store.host.requestUpdate();
    return;
  }

  const isScreensaver = modal.target === "screensaver";
  store.photoPickerModal = { ...modal, selectedIds: cleanSelectedIds, busy: true };
  store.host.requestUpdate();

  const cfg = store.state?.config || {};
  const currentCycle = Number(
    isScreensaver ? cfg.screensaver_cycle_minutes ?? 5 : cfg.wallpaper_cycle_minutes ?? 0,
  );
  const wireMode: Exclude<PhotoPoolMode, "off"> =
    modal.mode === "collection"
      ? "collection"
      : cleanSelectedIds.length === 1
        ? "single"
        : "custom";
  const nextCycle =
    wireMode === "single"
      ? 0
      : currentCycle > 0
        ? currentCycle
        : isScreensaver
          ? 5
          : 15;

  const ok = await setDevicePhotoPoolOp(store, {
    target: modal.target,
    mode: wireMode,
    ...(wireMode === "single" && cleanSelectedIds[0] !== undefined
      ? { sourceId: cleanSelectedIds[0] }
      : {}),
    ...(wireMode === "collection" ? { collectionId: modal.collectionId } : {}),
    ...(wireMode === "custom" ? { photoIds: cleanSelectedIds } : {}),
    cycleMinutes: nextCycle,
    ...(isScreensaver ? { shuffle: Boolean(cfg.screensaver_shuffle) } : {}),
  });

  if (ok) {
    store.photoPickerModal = emptyPhotoPickerModalState();
  } else {
    store.photoPickerModal = { ...store.photoPickerModal, busy: false };
  }
  store.host.requestUpdate();
}
