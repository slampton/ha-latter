/**
 * Admin-gated WebSocket & Bearer-authenticated XHR multipart client for Latter Studio (`D-025`, `D-065`).
 * - Sends mandatory `studio_rev: STUDIO_REV` on the 4 canonical WS endpoints
 *   (`latter/system/subscribe`, `latter/system/get_state`, `latter/system/command`, `latter/device/command`)
 * - Threads explicit `site_id` across all 4 WS endpoints and `POST /api/latter/wallpaper/upload`
 */

import { type StudioTranslationKey, t } from "../i18n/index.js";
import {
  DEVICE_WS_COMMANDS,
  type DeviceWsCommand,
  STUDIO_LIMITS,
  STUDIO_REV,
  SYSTEM_WS_COMMANDS,
  type SystemWsCommand,
} from "../protocol-schema.js";
import type {
  HomeAssistant,
  MediaBrowseResult,
  PhotoCollection,
  PhotoCrop,
  PhotoItem,
  PhotoLibraryPageResult,
  StudioScope,
  StudioStatePayload,
} from "../types.js";

export { DEVICE_WS_COMMANDS, SYSTEM_WS_COMMANDS };
export type { DeviceWsCommand, SystemWsCommand };

export const WS_STANDARD_TIMEOUT_MS = 15_000;
export const WS_LONG_TIMEOUT_MS = 60_000;

export interface WsErrorLike { code?: string; message?: string; }

export function isStudioRevMismatchError(err: unknown): boolean {
  return Boolean(err && typeof err === "object" && String((err as WsErrorLike).code || "") === "studio_rev_mismatch");
}

export function isUnauthorizedWsError(err: unknown): boolean {
  return Boolean(err && typeof err === "object" && String((err as WsErrorLike).code || "") === "unauthorized");
}

export function isConflictError(err: unknown): boolean {
  return Boolean(err && typeof err === "object" && String((err as WsErrorLike).code || "") === "conflict");
}

export function formatWsError(err: unknown, fallback?: string, overlay?: Readonly<Record<string, string>> | null): string {
  const resolvedFallback = fallback ?? t("ws.action_failed", undefined, overlay);
  if (!err) return resolvedFallback;
  if (typeof err === "string") return err;
  if (typeof err === "object" && "message" in err && (err as WsErrorLike).message) {
    return String((err as WsErrorLike).message);
  }
  return resolvedFallback;
}

export interface MintCameraPreviewResult { camera_entity: string; preview_url: string; expires_in: number; }
export interface UploadWallpaperResult {
  ok: boolean;
  id?: string;
  photo_id?: string;
  filename?: string;
  wallpaper_token?: string;
  photo?: PhotoItem;
  photo_collections?: PhotoCollection[];
}

function withWsTimeout<T>(promise: Promise<T>, timeoutMs: number, timeoutMessage: string): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | null = null;
  const timeoutPromise = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => reject(new Error(timeoutMessage)), timeoutMs);
  });
  return Promise.race([promise, timeoutPromise]).finally(() => {
    if (timer !== null) clearTimeout(timer);
  });
}

export class StudioWsClient {
  private hassRef: HomeAssistant | null = null;
  private readonly onRevMismatch: () => void;
  private readonly getLocaleOverlay: (() => Readonly<Record<string, string>> | null) | undefined;
  private readonly getSiteId: (() => string) | undefined;

  constructor(
    onRevMismatch: () => void,
    getLocaleOverlay?: () => Readonly<Record<string, string>> | null,
    getSiteId?: () => string,
  ) {
    this.onRevMismatch = onRevMismatch;
    this.getLocaleOverlay = getLocaleOverlay;
    this.getSiteId = getSiteId;
  }

  private resolveExplicitSiteId(): string | null {
    const raw = String(this.getSiteId?.() || "").trim().toLowerCase();
    return raw && raw !== "primary" ? raw : null;
  }

  private attachSiteId(msg: Record<string, unknown>, explicit?: string | null): void {
    const siteId = explicit || this.resolveExplicitSiteId();
    if (siteId) msg.site_id = siteId;
  }

  private tr(key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>): string {
    return t(key, vars, this.getLocaleOverlay?.() ?? null);
  }

  setHass(hass: HomeAssistant | null): void { this.hassRef = hass; }
  get hass(): HomeAssistant | null { return this.hassRef; }

  private requireHass(): HomeAssistant {
    if (!this.hassRef) throw new Error(this.tr("ws.connection_not_ready"));
    return this.hassRef;
  }

  private async callWS<T>(msg: Record<string, unknown>, timeoutMs = WS_STANDARD_TIMEOUT_MS): Promise<T> {
    const hass = this.requireHass();
    try {
      return await withWsTimeout(hass.callWS<T>(msg), timeoutMs, this.tr("ws.timeout"));
    } catch (err) {
      if (isStudioRevMismatchError(err)) this.onRevMismatch();
      throw err;
    }
  }

  async getState(
    options: {
      subentryId?: string | null;
      siteId?: string | null;
      resources?: readonly string[];
      includeLogs?: boolean;
      includeCatalog?: boolean;
    } = {},
  ): Promise<StudioStatePayload> {
    const msg: Record<string, unknown> = {
      type: "latter/system/get_state",
      subentry_id: options.subentryId || null,
      include_logs: Boolean(options.includeLogs),
      studio_rev: STUDIO_REV,
    };
    this.attachSiteId(msg, options.siteId);
    if (options.resources?.length) msg.resources = [...options.resources];
    if (options.includeCatalog !== undefined) msg.include_catalog = Boolean(options.includeCatalog);
    return this.callWS<StudioStatePayload>(msg);
  }

  async subscribe(
    options: {
      resources?: readonly string[];
      siteId?: string | null;
      subentryId?: string | null;
      surveySubentryId?: string | null;
      includeCatalog?: boolean;
      includeLocale?: boolean;
    },
    onEvent: (payload: unknown) => void,
  ): Promise<() => void> {
    const hass = this.requireHass();
    if (!hass.connection) throw new Error(this.tr("ws.connection_unavailable"));
    const msg: Record<string, unknown> = { type: "latter/system/subscribe", studio_rev: STUDIO_REV };
    if (options.resources?.length) msg.resources = [...options.resources];
    this.attachSiteId(msg, options.siteId);
    if (options.subentryId) msg.subentry_id = options.subentryId;
    if (options.surveySubentryId) msg.survey_subentry_id = options.surveySubentryId;
    if (options.includeCatalog !== undefined) msg.include_catalog = Boolean(options.includeCatalog);
    if (options.includeLocale !== undefined) msg.include_locale = Boolean(options.includeLocale);
    const subPromise = hass.connection.subscribeMessage(onEvent, msg);
    let timedOut = false;
    subPromise.then(
      (unsub) => { if (timedOut) { try { unsub(); } catch { /* ignore */ } } },
      () => {},
    );
    try {
      return await withWsTimeout(subPromise, WS_STANDARD_TIMEOUT_MS, this.tr("ws.timeout"));
    } catch (err) {
      timedOut = true;
      if (isStudioRevMismatchError(err)) this.onRevMismatch();
      throw err;
    }
  }

  private buildSystemCommandMsg(
    command: string,
    payload: Record<string, unknown>,
    selectedSubentryId: string | null = null,
    expectedConfigRev?: number,
  ): Record<string, unknown> {
    const msg: Record<string, unknown> = {
      type: "latter/system/command",
      command,
      subentry_id: selectedSubentryId,
      payload,
      studio_rev: STUDIO_REV,
    };
    this.attachSiteId(msg);
    if (expectedConfigRev && expectedConfigRev > 0) msg.expected_config_rev = expectedConfigRev;
    return msg;
  }

  private buildDeviceCommandMsg(
    subentryId: string,
    command: string,
    payload: Record<string, unknown>,
    expectedConfigRev?: number,
  ): Record<string, unknown> {
    const msg: Record<string, unknown> = {
      type: "latter/device/command",
      command,
      subentry_id: subentryId,
      payload,
      studio_rev: STUDIO_REV,
    };
    this.attachSiteId(msg);
    if (expectedConfigRev && expectedConfigRev > 0) msg.expected_config_rev = expectedConfigRev;
    return msg;
  }

  async runSystemCommand(
    cmd: Exclude<SystemWsCommand, "mint_camera_preview_url" | "browse_media_folder" | "browse_photo_library" | "export_system_backup">,
    payload: Record<string, unknown> = {},
    selectedSubentryId?: string | null,
  ): Promise<StudioStatePayload> {
    if (!SYSTEM_WS_COMMANDS.has(cmd)) throw new Error(this.tr("ws.unknown_system_command", { cmd }));
    const timeoutMs =
      cmd === "check_system_updates" || cmd === "import_media_photos" || cmd === "import_system_backup"
        ? WS_LONG_TIMEOUT_MS
        : WS_STANDARD_TIMEOUT_MS;
    const rev = typeof payload.expected_config_rev === "number" && payload.expected_config_rev > 0 ? payload.expected_config_rev : undefined;
    return this.callWS<StudioStatePayload>(this.buildSystemCommandMsg(cmd, payload, selectedSubentryId || null, rev), timeoutMs);
  }

  async browsePhotoLibrary(
    options: { page?: number; pageSize?: number; collection?: string; query?: string; excludeDynamic?: boolean; ids?: readonly string[] } = {},
  ): Promise<PhotoLibraryPageResult> {
    if (!SYSTEM_WS_COMMANDS.has("browse_photo_library")) {
      throw new Error(this.tr("ws.contract_command_missing", { cmd: "browse_photo_library" }));
    }
    const payload: Record<string, unknown> = {
      ...(options.page !== undefined ? { page: options.page } : {}),
      ...(options.pageSize !== undefined ? { page_size: options.pageSize } : {}),
      ...(options.collection ? { collection: options.collection } : {}),
      ...(options.query ? { query: options.query } : {}),
      ...(options.excludeDynamic !== undefined ? { exclude_dynamic: Boolean(options.excludeDynamic) } : {}),
      ...(options.ids !== undefined ? { ids: [...options.ids] } : {}),
    };
    return this.callWS<PhotoLibraryPageResult>(this.buildSystemCommandMsg("browse_photo_library", payload));
  }

  async browseMediaFolder(root?: string, subpath?: string): Promise<MediaBrowseResult> {
    if (!SYSTEM_WS_COMMANDS.has("browse_media_folder")) {
      throw new Error(this.tr("ws.contract_command_missing", { cmd: "browse_media_folder" }));
    }
    return this.callWS<MediaBrowseResult>(
      this.buildSystemCommandMsg("browse_media_folder", { ...(root ? { root } : {}), ...(subpath ? { subpath } : {}) }),
    );
  }

  async mintCameraPreviewUrl(cameraEntity: string): Promise<MintCameraPreviewResult> {
    if (!SYSTEM_WS_COMMANDS.has("mint_camera_preview_url")) {
      throw new Error(this.tr("ws.contract_command_missing", { cmd: "mint_camera_preview_url" }));
    }
    return this.callWS<MintCameraPreviewResult>(this.buildSystemCommandMsg("mint_camera_preview_url", { camera_entity: cameraEntity }));
  }

  async runDeviceCommand(
    subentryId: string,
    cmd: Exclude<DeviceWsCommand, "export_device_backup">,
    payload: Record<string, unknown> = {},
  ): Promise<StudioStatePayload> {
    if (!DEVICE_WS_COMMANDS.has(cmd)) throw new Error(this.tr("ws.unknown_device_command", { cmd }));
    if (!subentryId) throw new Error(this.tr("ws.choose_device_first"));
    const timeoutMs = cmd === "import_device_backup" || cmd === "reset_device" ? WS_LONG_TIMEOUT_MS : WS_STANDARD_TIMEOUT_MS;
    const rev = typeof payload.expected_config_rev === "number" && payload.expected_config_rev > 0 ? payload.expected_config_rev : undefined;
    return this.callWS<StudioStatePayload>(this.buildDeviceCommandMsg(subentryId, cmd, payload, rev), timeoutMs);
  }

  async exportBackup(scope: StudioScope, subentryId?: string): Promise<{ bundle: Record<string, unknown> }> {
    if (scope === "device") {
      if (!subentryId) throw new Error(this.tr("ws.choose_device_export"));
      return this.callWS<{ bundle: Record<string, unknown> }>(this.buildDeviceCommandMsg(subentryId, "export_device_backup", {}));
    }
    return this.callWS<{ bundle: Record<string, unknown> }>(this.buildSystemCommandMsg("export_system_backup", {}));
  }

  async importBackup(options: {
    scope: StudioScope;
    bundle: Record<string, unknown>;
    targetSubentryId?: string | null;
    selectedSubentryId?: string | null;
    expectedConfigRev?: number | undefined;
  }): Promise<StudioStatePayload> {
    const rev = options.expectedConfigRev && options.expectedConfigRev > 0 ? options.expectedConfigRev : undefined;
    const payload: Record<string, unknown> = { bundle: options.bundle, ...(rev ? { expected_config_rev: rev } : {}) };
    if (options.scope === "device") {
      if (!options.targetSubentryId) throw new Error(this.tr("ws.choose_device_restore"));
      return this.callWS<StudioStatePayload>(
        this.buildDeviceCommandMsg(options.targetSubentryId, "import_device_backup", payload, rev),
        WS_LONG_TIMEOUT_MS,
      );
    }
    return this.callWS<StudioStatePayload>(
      this.buildSystemCommandMsg("import_system_backup", payload, options.selectedSubentryId || null, rev),
      WS_LONG_TIMEOUT_MS,
    );
  }

  async resetDevice(options: {
    subentryId: string;
    deviceSettings: boolean;
    latterOptions: boolean;
    expectedConfigRev?: number | undefined;
  }): Promise<StudioStatePayload> {
    if (!options.subentryId) throw new Error(this.tr("ws.choose_device_first"));
    const rev = options.expectedConfigRev && options.expectedConfigRev > 0 ? options.expectedConfigRev : undefined;
    const payload: Record<string, unknown> = {
      device_settings: options.deviceSettings,
      latter_options: options.latterOptions,
      ...(rev ? { expected_config_rev: rev } : {}),
    };
    return this.callWS<StudioStatePayload>(this.buildDeviceCommandMsg(options.subentryId, "reset_device", payload, rev), WS_LONG_TIMEOUT_MS);
  }

  async signHaPath(path: string, expires = 300): Promise<string> {
    const signed = await this.callWS<{ path: string }>({ type: "auth/sign_path", path, expires });
    if (!signed?.path) throw new Error(this.tr("ws.sign_path_failed"));
    return signed.path;
  }

  private async getAccessToken(forceRefresh = false): Promise<string> {
    const auth = this.requireHass().auth;
    if (!auth) throw new Error(this.tr("ws.auth_not_ready"));
    if ((forceRefresh || auth.expired) && typeof auth.refreshAccessToken === "function") await auth.refreshAccessToken();
    const token = auth.data?.access_token;
    if (!token) throw new Error(this.tr("ws.access_token_unavailable"));
    return token;
  }

  async uploadWallpaperMultipart(options: {
    file: File;
    name?: string;
    crop?: PhotoCrop;
    collectionId?: string;
    signal?: AbortSignal;
    onProgress?: (percent: number) => void;
  }): Promise<UploadWallpaperResult> {
    if (!options.file) throw new Error(this.tr("ws.upload_choose_file"));
    if (options.file.size > STUDIO_LIMITS.wallpaper_upload_max_bytes) throw new Error(this.tr("ws.upload_too_large"));
    if (options.signal?.aborted) throw new Error(this.tr("ws.upload_canceled"));

    const form = new FormData();
    form.append("file", options.file, options.file.name || "photo.jpg");
    const siteId = this.resolveExplicitSiteId();
    if (siteId) form.append("site_id", siteId);
    if (options.name?.trim()) form.append("name", options.name.trim());
    if (options.crop) {
      form.append("crop_x", String(options.crop.x));
      form.append("crop_y", String(options.crop.y));
      form.append("crop_zoom", String(options.crop.zoom));
    }
    if (options.collectionId?.trim()) form.append("collection_id", options.collectionId.trim());

    const sendOnce = (bearerToken: string) =>
      new Promise<{ status: number; body: Record<string, unknown> | null }>((resolve, reject) => {
        if (options.signal?.aborted) {
          reject(new Error(this.tr("ws.upload_canceled")));
          return;
        }
        const xhr = new XMLHttpRequest();
        const onAbortSignal = () => xhr.abort();
        const cleanupAbort = () => options.signal?.removeEventListener("abort", onAbortSignal);
        options.signal?.addEventListener("abort", onAbortSignal, { once: true });

        xhr.open("POST", "/api/latter/wallpaper/upload", true);
        xhr.setRequestHeader("Authorization", `Bearer ${bearerToken}`);
        xhr.responseType = "json";
        xhr.timeout = WS_LONG_TIMEOUT_MS;
        if (xhr.upload && options.onProgress) {
          xhr.upload.onprogress = (ev: ProgressEvent) => {
            if (ev.lengthComputable && ev.total > 0) {
              options.onProgress?.(Math.min(100, Math.round((ev.loaded / ev.total) * 100)));
            }
          };
        }
        xhr.onload = () => {
          cleanupAbort();
          resolve({ status: xhr.status, body: xhr.response && typeof xhr.response === "object" ? (xhr.response as Record<string, unknown>) : null });
        };
        xhr.onerror = () => { cleanupAbort(); reject(new Error(this.tr("ws.upload_network_error"))); };
        xhr.ontimeout = () => { cleanupAbort(); reject(new Error(this.tr("ws.upload_timed_out"))); };
        xhr.onabort = () => { cleanupAbort(); reject(new Error(this.tr("ws.upload_canceled"))); };
        xhr.send(form);
      });

    let token = await this.getAccessToken(false);
    if (options.signal?.aborted) throw new Error(this.tr("ws.upload_canceled"));
    let response = await sendOnce(token);
    if (response.status === 401 && typeof this.hassRef?.auth?.refreshAccessToken === "function") {
      token = await this.getAccessToken(true);
      if (options.signal?.aborted) throw new Error(this.tr("ws.upload_canceled"));
      response = await sendOnce(token);
    }

    const { status, body } = response;
    if (status >= 200 && status < 300) {
      options.onProgress?.(100);
      return {
        ok: true,
        ...(body?.id ? { id: String(body.id) } : {}),
        ...(body?.photo_id ? { photo_id: String(body.photo_id) } : {}),
        ...(body?.filename ? { filename: String(body.filename) } : {}),
        ...(body?.wallpaper_token ? { wallpaper_token: String(body.wallpaper_token) } : {}),
        ...(body?.photo && typeof body.photo === "object" ? { photo: body.photo as PhotoItem } : {}),
        ...(Array.isArray(body?.photo_collections) ? { photo_collections: body.photo_collections as PhotoCollection[] } : {}),
      };
    }
    throw new Error(body?.error ? String(body.error) : body?.message ? String(body.message) : this.tr("ws.upload_http_error", { status }));
  }
}
