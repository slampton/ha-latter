/**
 * Event-First `latter/system/subscribe` Manager, Reconnect Backoff, BLE Delta Stream,
 * & Cross-Device Payload Isolation (`SubscriptionController`, `D-064`, `D-065`).
 */

import { formatWsError, isStudioRevMismatchError } from "../api/ws-client.js";
import { VIRTUAL_COLLECTION_ALL } from "../constants.js";
import type {
  BleSurveyDeltaEvent,
  BleSurveyRow,
  DeviceViewId,
  DiscoveredBleCandidate,
  HassConnection,
  StudioStatePayload,
  SystemConfig,
} from "../types.js";
import { readPersistedBleSurveyDeviceId } from "./ble-calibration-ops.js";
import {
  applyDevicePatchToPayload,
  overlayPendingBlankListSlots,
  overlayPendingDeviceSummariesOnSystemDevices,
  overlayPendingEntityStates,
} from "./group-overlay.js";
import { deviceHasView } from "./routing.js";
import { type StudioStoreContext } from "./store-types.js";

const RECONNECT_BACKOFF_MS: ReadonlyArray<number> = [2_000, 5_000, 15_000, 60_000];

export class SubscriptionController {
  private readonly store: StudioStoreContext;

  private subGen = 0;
  private stateReqSeq = 0;
  private lastAppliedReqSeq = 0;
  private applyingRefreshState = false;
  private wsUnsub: (() => void) | null = null;
  private inFlightSubKey: string | null = null;
  private subscribedKey = "";
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private reconnectAttempt = 0;
  private boundConnection: HassConnection | null = null;
  private forceFullInitialOnNextSubscribe = false;
  private readonly bleSurveyDeltaListeners = new Set<(delta: BleSurveyDeltaEvent) => void>();

  private readonly onConnectionReady = (): void => {
    if (this.store.studioRevMismatch || !this.store.host.isConnected) return;
    this.reconnectAttempt = 0;
    this.forceFullInitialOnNextSubscribe = true;
    this.clearReconnectTimer();
    void this.store.ensureSubscription(true);
  };

  constructor(store: StudioStoreContext) {
    this.store = store;
  }

  clearReconnectTimer(): void {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  syncConnectionListener(): void {
    const nextConn = this.store.host.isConnected
      ? (this.store.ws.hass?.connection ?? null)
      : null;
    if (this.boundConnection === nextConn) return;
    this.detachConnectionListener();
    if (nextConn && typeof nextConn.addEventListener === "function") {
      nextConn.addEventListener("ready", this.onConnectionReady);
      this.boundConnection = nextConn;
    }
  }

  detachConnectionListener(): void {
    if (this.boundConnection && typeof this.boundConnection.removeEventListener === "function") {
      try {
        this.boundConnection.removeEventListener("ready", this.onConnectionReady);
      } catch {
        // Ignore teardown errors on closed sockets.
      }
    }
    this.boundConnection = null;
  }

  teardownSubscription(): void {
    this.subGen += 1;
    this.inFlightSubKey = null;
    if (typeof this.wsUnsub === "function") {
      try {
        this.wsUnsub();
      } catch {
        // Ignore stale unsubscribe errors on disconnect.
      }
    }
    this.wsUnsub = null;
    this.subscribedKey = "";
  }

  subscribeBleSurveyDelta(listener: (delta: BleSurveyDeltaEvent) => void): () => void {
    this.bleSurveyDeltaListeners.add(listener);
    return () => {
      this.bleSurveyDeltaListeners.delete(listener);
    };
  }

  desiredResources(): string[] {
    const resources: string[] = ["system"];
    const siteId = String(this.store.activeSiteId || "primary").trim().toLowerCase();
    if (siteId) {
      resources.push(`site/${siteId}`);
    }
    const sub = this.store.deviceSelected ? this.store.activeSubentryId || "" : "";
    if (sub) {
      resources.push(`device/${sub}`);
    }
    const scope = this.store.currentScope;
    const view = this.store.currentViewId;
    const activeDevEntry = sub
      ? (this.store.state?.system_devices || []).find((d) => d.subentry_id === sub)
      : undefined;
    const isActiveBleOrTracked = Boolean(
      sub &&
        (activeDevEntry?.kind === "ble_tag" ||
          activeDevEntry?.ble_tracked ||
          (this.store.state?.subentry_id === sub &&
            (this.store.state?.config?.kind === "ble_tag" ||
              this.store.state?.config?.native_ble_tracking))),
    );
    if (
      (scope === "system" && view === "area_tracking") ||
      (scope === "device" && view === "presence") ||
      (scope === "device" && view === "dashboard" && isActiveBleOrTracked)
    ) {
      resources.push("presence");
    }
    if (
      (scope === "system" && (view === "photos" || view === "system_sync")) ||
      (scope === "device" && view === "display") ||
      this.store.photoPickerModal.open
    ) {
      resources.push("photos");
    }
    if (
      view === "discovered_devices" ||
      view === "select_device_prompt" ||
      view === "system_overview"
    ) {
      resources.push("discovered");
    }
    if (scope === "system" && view === "system_sync") {
      resources.push("groups");
    }
    if (this.store.shouldIncludeLogs() && this.store.can("logs.read")) {
      resources.push("logs");
    }
    return resources;
  }

  private desiredSurveySubentryId(): string {
    if (
      this.store.currentScope === "system" &&
      this.store.currentViewId === "area_tracking" &&
      this.store.bleLiveStreamActive
    ) {
      return this.store.bleSurveySubentryId || "";
    }
    if (
      this.store.currentScope === "device" &&
      this.store.deviceSelected &&
      this.store.activeSubentryId &&
      this.store.currentViewId === "dashboard"
    ) {
      const sub = this.store.activeSubentryId;
      const devEntry = (this.store.state?.system_devices || []).find(
        (d) => d.subentry_id === sub,
      );
      if (
        devEntry?.kind === "ble_tag" ||
        (this.store.state?.subentry_id === sub &&
          this.store.state?.config?.kind === "ble_tag")
      ) {
        return sub;
      }
    }
    return "";
  }

  desiredSubscriptionKey(): string {
    const resources = this.desiredResources();
    const survey = this.desiredSurveySubentryId();
    return `${resources.join(",")}|${survey}`;
  }

  async ensureSubscription(forceResubscribe = false): Promise<void> {
    if (this.store.studioRevMismatch || !this.store.ws.hass?.connection) return;
    const nextKey = this.store.desiredSubscriptionKey();
    if (
      !forceResubscribe &&
      (this.wsUnsub || this.inFlightSubKey === nextKey) &&
      this.subscribedKey === nextKey
    ) {
      return;
    }
    this.clearReconnectTimer();
    this.store.teardownSubscription();
    const myGen = ++this.subGen;
    this.inFlightSubKey = nextKey;
    this.subscribedKey = nextKey;
    const resources = this.desiredResources();
    const siteId = String(this.store.activeSiteId || "primary").trim().toLowerCase() || null;
    const targetSubId = this.store.deviceSelected ? this.store.activeSubentryId || null : null;
    const surveyId = this.desiredSurveySubentryId() || null;
    const includeLogs = resources.includes("logs");
    const canReuseStatic = !forceResubscribe && !this.forceFullInitialOnNextSubscribe;
    const includeCatalog = !(canReuseStatic && Boolean(this.store.state?.catalog));
    const includeLocale = !(canReuseStatic && Boolean(this.store.state?.locale_strings));

    try {
      const unsub = await this.store.ws.subscribe(
        {
          resources,
          siteId,
          subentryId: targetSubId,
          surveySubentryId: surveyId,
          includeCatalog,
          includeLocale,
        },
        (eventPayload) => {
          if (myGen !== this.subGen || !eventPayload) return;
          this.handleSubscriptionEvent(eventPayload, includeLogs);
        },
      );
      if (myGen !== this.subGen) {
        try {
          unsub();
        } catch {
          // Ignore stale teardown.
        }
        return;
      }
      this.inFlightSubKey = null;
      this.wsUnsub = unsub;
      this.subscribedKey = nextKey;
      this.reconnectAttempt = 0;
      this.forceFullInitialOnNextSubscribe = false;
    } catch (err) {
      if (myGen !== this.subGen) return;
      this.inFlightSubKey = null;
      this.subscribedKey = "";
      this.forceFullInitialOnNextSubscribe = true;
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) {
        this.store.handleStudioRevMismatch();
        return;
      }
      if (!this.store.state) {
        this.store.loading = false;
        this.store.deviceLoading = false;
        this.store.loadError = formatWsError(err, this.store.t("shell.connect_failed"));
        this.store.host.requestUpdate();
      } else if (this.store.deviceLoading) {
        this.store.deviceLoading = false;
        this.store.loadError = formatWsError(err, this.store.t("shell.connect_failed"));
        this.store.host.requestUpdate();
      }
      const delay =
        RECONNECT_BACKOFF_MS[
          Math.min(this.reconnectAttempt, RECONNECT_BACKOFF_MS.length - 1)
        ] ?? 60_000;
      this.reconnectAttempt += 1;
      this.clearReconnectTimer();
      this.reconnectTimer = setTimeout(() => {
        this.reconnectTimer = null;
        if (this.store.host.isConnected && !this.store.studioRevMismatch) {
          void this.store.ensureSubscription(true);
        }
      }, delay);
    }
  }

  async refreshPartialSections(
    sections: readonly string[],
    opts?: { notifyError?: boolean },
  ): Promise<void> {
    if (this.store.studioRevMismatch || !this.store.ws.hass || sections.length === 0) return;
    const targetSubId = this.store.deviceSelected ? this.store.activeSubentryId || null : null;
    const includeLogs =
      sections.includes("system_log") || sections.includes("internal_logs");
    try {
      const payload = await this.store.ws.getState({
        subentryId: targetSubId,
        siteId: this.store.activeSiteId || null,
        includeLogs,
        includeCatalog: false,
        sections,
      });
      if (this.store.host.isConnected === false || this.store.studioRevMismatch) return;
      this.store.ingestPayload({ ...payload, partial_sections: true }, includeLogs);
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) {
        this.store.handleStudioRevMismatch();
        return;
      }
      if (opts?.notifyError) {
        this.store.showToast(formatWsError(err, this.store.t("shell.load_failed")), true);
      }
    }
  }

  patchState(mutator: (prev: StudioStatePayload) => StudioStatePayload): void {
    const prev = this.store.state;
    if (!prev) return;
    const next = mutator(prev);
    if (next !== prev) {
      this.store.state = next;
      this.store.host.requestUpdate();
    }
  }

  async refreshState(options?: { includeLogs?: boolean }): Promise<void> {
    if (this.store.studioRevMismatch || !this.store.ws.hass) return;
    const reqSeq = ++this.stateReqSeq;
    const targetSubId = this.store.deviceSelected ? this.store.activeSubentryId || null : null;
    const includeLogs = options?.includeLogs ?? this.store.shouldIncludeLogs();
    try {
      const payload = await this.store.ws.getState({
        subentryId: targetSubId,
        siteId: this.store.activeSiteId || null,
        resources: this.desiredResources(),
        includeLogs,
      });
      if (reqSeq < this.lastAppliedReqSeq) return;
      this.lastAppliedReqSeq = reqSeq;
      this.store.loadError = "";
      this.store.loading = false;
      this.applyingRefreshState = true;
      try {
        this.store.ingestPayload(payload, includeLogs);
      } finally {
        this.applyingRefreshState = false;
      }
      if (
        !this.wsUnsub &&
        !this.inFlightSubKey &&
        this.store.host.isConnected &&
        !this.store.studioRevMismatch
      ) {
        void this.store.ensureSubscription(false);
      }
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) {
        this.store.handleStudioRevMismatch();
        return;
      }
      if (reqSeq < this.lastAppliedReqSeq) return;
      this.store.loading = false;
      this.store.deviceLoading = false;
      this.store.loadError = formatWsError(err, this.store.t("shell.load_failed"));
      this.store.host.requestUpdate();
    }
  }

  private handleSubscriptionEvent(raw: unknown, subscribedWithLogs: boolean): void {
    if (!raw || typeof raw !== "object") return;
    const rec = raw as Record<string, unknown>;
    if (rec.type === "ble_survey_delta") {
      this.store.applyBleSurveyDelta(rec as unknown as BleSurveyDeltaEvent);
      return;
    }

    this.lastAppliedReqSeq = ++this.stateReqSeq;
    const payload = raw as StudioStatePayload;
    this.store.loading = false;
    this.store.loadError = "";
    this.store.ingestPayload(payload, subscribedWithLogs);
  }

  applyBleSurveyDelta(delta: BleSurveyDeltaEvent): void {
    if (!this.store.state || !this.store.bleLiveStreamActive) return;

    const targetId = String(
      delta.subentry_id || this.store.bleSurveySubentryId || this.store.state.subentry_id || "",
    );
    let nextDevices = this.store.state.system_devices;
    let nextLive = this.store.state.live;
    let hasRowUpdate = false;
    let hasLiveUpdate = false;

    if (Array.isArray(delta.ble_survey_rows)) {
      const nextRows: BleSurveyRow[] = delta.ble_survey_rows;
      const winRow = nextRows.find((r) => r.is_winner);
      if (Array.isArray(nextDevices) && targetId) {
        let deviceMatched = false;
        nextDevices = nextDevices.map((dev) => {
          if (dev.subentry_id !== targetId) return dev;
          deviceMatched = true;
          const nextWinRssi =
            winRow && typeof winRow.effective_rssi === "number"
              ? Math.round(winRow.effective_rssi)
              : dev.ble_winning_rssi;
          const nextWinDist =
            winRow && typeof winRow.distance_m === "number"
              ? winRow.distance_m
              : dev.ble_winning_distance_m;
          return {
            ...dev,
            ble_survey_rows: nextRows,
            ...(nextWinRssi !== undefined ? { ble_winning_rssi: nextWinRssi } : {}),
            ...(nextWinDist !== undefined ? { ble_winning_distance_m: nextWinDist } : {}),
            ble_packets_seen:
              typeof delta.ble_packets_seen === "number"
                ? delta.ble_packets_seen
                : dev.ble_packets_seen,
            active_area_name: winRow?.area_name || dev.active_area_name,
          };
        });
        hasRowUpdate = deviceMatched;
      }
      if (
        this.store.state.subentry_id === targetId &&
        nextLive &&
        typeof delta.ble_closest_proxy === "string"
      ) {
        nextLive = {
          ...nextLive,
          ble_closest_proxy: delta.ble_closest_proxy,
        };
        hasLiveUpdate = true;
      }
    }
    if (!hasRowUpdate && !hasLiveUpdate) {
      return;
    }
    this.store.state = {
      ...this.store.state,
      system_devices: nextDevices,
      live: nextLive,
    };
    if (this.bleSurveyDeltaListeners.size > 0) {
      for (const listener of this.bleSurveyDeltaListeners) {
        try {
          listener(delta);
        } catch {
          // Isolate island subscriber errors from the shared WS stream.
        }
      }
      return;
    }
    this.store.host.requestUpdate();
  }

  private mergeFrozenBleRows(
    devices: StudioStatePayload["system_devices"],
  ): StudioStatePayload["system_devices"] {
    if (
      this.store.currentScope !== "system" ||
      this.store.currentViewId !== "area_tracking" ||
      this.store.bleLiveStreamActive ||
      !Array.isArray(devices)
    ) {
      return devices;
    }
    return devices.map((dev) => {
      if (!dev.subentry_id) return dev;
      const frozen = this.store.bleSurveyFrozen.get(dev.subentry_id);
      if (frozen) {
        return {
          ...dev,
          ble_survey_rows: frozen.rows.map((r) => ({ ...r })),
          ble_packets_seen: frozen.packetsSeen,
          active_area_name: frozen.activeAreaName,
        };
      }
      this.store.bleSurveyFrozen.set(dev.subentry_id, {
        rows: (dev.ble_survey_rows || []).map((r) => ({ ...r })),
        packetsSeen: dev.ble_packets_seen ?? 0,
        activeAreaName: dev.active_area_name || "",
      });
      return dev;
    });
  }

  private buildMergedSystemFields(
    incoming: StudioStatePayload,
    prev: StudioStatePayload | null,
    logsWereRequested: boolean,
  ): Pick<
    StudioStatePayload,
    | "studio_rev"
    | "session"
    | "subscribed_resources"
    | "system_info"
    | "locale_strings"
    | "has_security_pin"
    | "wallpaper_token"
    | "system_devices"
    | "discovered_latter_devices"
    | "ignored_latter_devices"
    | "discovered_ble_devices"
    | "system_controls"
    | "photo_collections"
    | "photo_library_counts"
    | "device_photo_previews"
    | "ble_area_signatures"
    | "catalog"
    | "internal_logs"
  > {
    const studioRev = incoming.studio_rev ?? prev?.studio_rev;
    const session = incoming.session ?? prev?.session;
    const subscribedResources = incoming.subscribed_resources ?? prev?.subscribed_resources;
    const systemInfo = incoming.system_info ?? prev?.system_info;
    const localeStrings = incoming.locale_strings ?? prev?.locale_strings;
    const hasSecurityPin = incoming.has_security_pin ?? prev?.has_security_pin;
    const wallpaperToken = incoming.wallpaper_token ?? prev?.wallpaper_token;
    const photoLibraryCounts = incoming.photo_library_counts ?? prev?.photo_library_counts;
    const devicePhotoPreviews =
      incoming.device_photo_previews !== undefined
        ? incoming.device_photo_previews
        : prev && prev.subentry_id === incoming.subentry_id
          ? prev.device_photo_previews
          : undefined;
    const bleAreaSignatures = incoming.ble_area_signatures ?? prev?.ble_area_signatures;
    const catalog = incoming.catalog ?? prev?.catalog;
    return {
      ...(studioRev !== undefined ? { studio_rev: studioRev } : {}),
      ...(session !== undefined ? { session } : {}),
      ...(subscribedResources !== undefined
        ? { subscribed_resources: subscribedResources }
        : {}),
      ...(systemInfo !== undefined ? { system_info: systemInfo } : {}),
      ...(localeStrings !== undefined ? { locale_strings: localeStrings } : {}),
      ...(hasSecurityPin !== undefined ? { has_security_pin: hasSecurityPin } : {}),
      ...(wallpaperToken !== undefined ? { wallpaper_token: wallpaperToken } : {}),
      system_devices:
        incoming.system_devices !== undefined
          ? this.mergeFrozenBleRows(incoming.system_devices)
          : prev?.system_devices ?? [],
      discovered_latter_devices:
        incoming.discovered_latter_devices ?? prev?.discovered_latter_devices ?? [],
      ignored_latter_devices:
        incoming.ignored_latter_devices ?? prev?.ignored_latter_devices ?? [],
      discovered_ble_devices:
        incoming.discovered_ble_devices !== undefined
          ? this.stabilizeDiscoveredBle(
              incoming.discovered_ble_devices,
              incoming.system_devices ?? prev?.system_devices ?? [],
            )
          : prev?.discovered_ble_devices ?? [],
      system_controls: incoming.system_controls ?? prev?.system_controls ?? [],
      photo_collections: incoming.photo_collections ?? prev?.photo_collections ?? [],
      ...(photoLibraryCounts !== undefined ? { photo_library_counts: photoLibraryCounts } : {}),
      ...(devicePhotoPreviews !== undefined ? { device_photo_previews: devicePhotoPreviews } : {}),
      ...(bleAreaSignatures !== undefined ? { ble_area_signatures: bleAreaSignatures } : {}),
      ...(catalog !== undefined ? { catalog } : {}),
      internal_logs: Array.isArray(incoming.internal_logs)
        ? incoming.internal_logs
        : this.store.shouldIncludeLogs() || logsWereRequested
          ? prev?.internal_logs || []
          : [],
    };
  }

  private applyPendingOverlays(
    payload: StudioStatePayload,
    prevSysConfig?: SystemConfig,
    includeDeviceOverlays = false,
  ): void {
    const effSysPatch = this.store.entity.getEffectiveSystemPatch();
    if (Object.keys(effSysPatch).length > 0 && payload.system_config) {
      payload.system_config = {
        ...payload.system_config,
        ...(effSysPatch as Partial<SystemConfig>),
      };
    }
    overlayPendingBlankListSlots(this.store, payload, prevSysConfig);
    overlayPendingDeviceSummariesOnSystemDevices(
      payload,
      this.store.entity.getAllEffectiveDevicePatches(),
    );
    if (includeDeviceOverlays && payload.subentry_id) {
      const effDevPatch = this.store.entity.getEffectiveDevicePatch(payload.subentry_id);
      if (Object.keys(effDevPatch).length > 0 && payload.config) {
        applyDevicePatchToPayload(payload, effDevPatch);
      }
      overlayPendingEntityStates(payload, this.store.pendingEntityStates);
    }
  }

  private pruneSessionCollections(
    incoming: StudioStatePayload,
    systemFields: ReturnType<SubscriptionController["buildMergedSystemFields"]>,
  ): void {
    if (Array.isArray(systemFields.system_devices)) {
      const validDevIds = new Set<string>();
      const validDisplayIds = new Set<string>();
      const validSlugs = new Set<string>();
      const validScanners = new Set<string>();
      let hasSurveyRows = false;
      for (const d of systemFields.system_devices) {
        if (d.subentry_id) {
          validDevIds.add(d.subentry_id);
          if (d.kind !== "ble_tag") validDisplayIds.add(d.subentry_id);
        }
        if (d.device_slug) validSlugs.add(d.device_slug);
        if (Array.isArray(d.ble_survey_rows) && d.ble_survey_rows.length > 0) {
          hasSurveyRows = true;
          for (const row of d.ble_survey_rows) {
            const src = String(row.scanner_source || "").trim();
            if (src) validScanners.add(src);
          }
        }
      }
      this.store.pruneKnownDeviceConfigRevs(validDevIds);
      if (
        this.store.batchCopySourceSubentryId &&
        !validDisplayIds.has(this.store.batchCopySourceSubentryId)
      ) {
        this.store.batchCopySourceSubentryId = "";
      }
      if (
        this.store.newGroupSourceSubentryId &&
        !validDisplayIds.has(this.store.newGroupSourceSubentryId)
      ) {
        this.store.newGroupSourceSubentryId = "";
      }
      if (
        this.store.pinnedCopySourceSubentryId &&
        !validDisplayIds.has(this.store.pinnedCopySourceSubentryId)
      ) {
        this.store.pinnedCopySourceSubentryId = "";
      }
      if (
        this.store.backupRestoreSubentryId &&
        !validDevIds.has(this.store.backupRestoreSubentryId)
      ) {
        this.store.backupRestoreSubentryId = "";
      }
      if (
        this.store.backupExportScope.startsWith("device:") &&
        !validDevIds.has(this.store.backupExportScope.slice(7))
      ) {
        this.store.backupExportScope = "system";
      }
      if (
        this.store.logFilter.startsWith("device:") &&
        !validSlugs.has(this.store.logFilter.slice(7))
      ) {
        this.store.logFilter = "all";
      }
      if (
        this.store.announceTarget &&
        this.store.announceTarget !== "all" &&
        this.store.announceTarget !== "occupied_areas" &&
        !validSlugs.has(this.store.announceTarget)
      ) {
        this.store.announceTarget = "all";
      }
      for (const [gid, srcId] of Array.from(this.store.groupCopySourceDrafts.entries())) {
        if (srcId && !validDisplayIds.has(srcId)) {
          this.store.groupCopySourceDrafts.delete(gid);
        }
      }
      for (const id of Array.from(this.store.bleSurveyFrozen.keys())) {
        if (!validDevIds.has(id)) this.store.bleSurveyFrozen.delete(id);
      }
      if (hasSurveyRows && this.store.openProxyTrims.size > 0) {
        for (const src of Array.from(this.store.openProxyTrims)) {
          if (!validScanners.has(src)) this.store.openProxyTrims.delete(src);
        }
      }
    }
    if (Array.isArray(incoming.photo_collections)) {
      const validColIds = new Set(incoming.photo_collections.map((c) => c.id).filter(Boolean));
      const isVirtual = (id: string): boolean => !id || id.startsWith("__");
      if (!isVirtual(this.store.photosFilterCollection) && !validColIds.has(this.store.photosFilterCollection)) {
        this.store.photosFilterCollection = VIRTUAL_COLLECTION_ALL;
        this.store.photosPage = 1;
      }
      if (
        this.store.photosBulkTargetCollectionId &&
        !validColIds.has(this.store.photosBulkTargetCollectionId)
      ) {
        this.store.photosBulkTargetCollectionId = "";
      }
      if (this.store.photoPickerModal.open) {
        const pm = this.store.photoPickerModal;
        const resetCol = !isVirtual(pm.collectionId) && !validColIds.has(pm.collectionId);
        const resetFilter =
          !isVirtual(pm.filterCollection) && !validColIds.has(pm.filterCollection);
        if (resetCol || resetFilter) {
          this.store.photoPickerModal = {
            ...pm,
            ...(resetCol ? { collectionId: VIRTUAL_COLLECTION_ALL } : {}),
            ...(resetFilter ? { filterCollection: VIRTUAL_COLLECTION_ALL, page: 1 } : {}),
          };
        }
      }
      if (
        this.store.photoUploadModal.open &&
        this.store.photoUploadModal.collectionId &&
        !validColIds.has(this.store.photoUploadModal.collectionId)
      ) {
        this.store.photoUploadModal = {
          ...this.store.photoUploadModal,
          collectionId: "",
        };
      }
      if (
        this.store.mediaImportModal.open &&
        this.store.mediaImportModal.collectionId &&
        !validColIds.has(this.store.mediaImportModal.collectionId)
      ) {
        this.store.mediaImportModal = {
          ...this.store.mediaImportModal,
          collectionId: "",
        };
      }
      if (
        this.store.photoEditModal.open &&
        this.store.photoEditModal.collections.some((cid) => !validColIds.has(cid))
      ) {
        this.store.photoEditModal = {
          ...this.store.photoEditModal,
          collections: this.store.photoEditModal.collections.filter((cid) =>
            validColIds.has(cid),
          ),
        };
      }
    }
    if (
      incoming.discovered_ble_devices !== undefined &&
      this.store.discoveredBlePersonDrafts.size > 0
    ) {
      const validBleKeys = new Set<string>();
      const allBle = [
        ...(systemFields.discovered_ble_devices || []),
        ...(this.store.discoveredBleFrozenSnapshot || []),
      ];
      for (const c of allBle) {
        const addr = String(c.target_address || "").trim().toLowerCase();
        const title = String(c.title || "").trim().toLowerCase();
        if (addr) validBleKeys.add(addr);
        if (title) validBleKeys.add(title);
      }
      for (const key of Array.from(this.store.discoveredBlePersonDrafts.keys())) {
        if (!validBleKeys.has(key)) this.store.discoveredBlePersonDrafts.delete(key);
      }
    }
    if (Array.isArray(incoming.discovered_latter_devices)) {
      if (
        this.store.discoveredLatterGroupDrafts.size > 0 ||
        this.store.discoveredLatterPersonDrafts.size > 0
      ) {
        const validLatterIds = new Set(
          incoming.discovered_latter_devices.map((d) => d.esphome_device_id).filter(Boolean),
        );
        for (const id of Array.from(this.store.discoveredLatterGroupDrafts.keys())) {
          if (!validLatterIds.has(id)) this.store.discoveredLatterGroupDrafts.delete(id);
        }
        for (const id of Array.from(this.store.discoveredLatterPersonDrafts.keys())) {
          if (!validLatterIds.has(id)) this.store.discoveredLatterPersonDrafts.delete(id);
        }
      }
    }
    if (Array.isArray(incoming.device_groups)) {
      if (this.store.openGroupIds.size > 0 || this.store.groupCopySourceDrafts.size > 0) {
        const validGroupIds = new Set(incoming.device_groups.map((g) => g.id).filter(Boolean));
        for (const id of Array.from(this.store.openGroupIds)) {
          if (!validGroupIds.has(id)) this.store.openGroupIds.delete(id);
        }
        for (const id of Array.from(this.store.groupCopySourceDrafts.keys())) {
          if (!validGroupIds.has(id)) this.store.groupCopySourceDrafts.delete(id);
        }
      }
    }
    if (Array.isArray(incoming.live?.area_presence_grid) && this.store.openFusionAreas.size > 0) {
      const validAreaIds = new Set(
        incoming.live.area_presence_grid.map((a) => a.area_id).filter(Boolean),
      );
      for (const id of Array.from(this.store.openFusionAreas)) {
        if (!validAreaIds.has(id)) this.store.openFusionAreas.delete(id);
      }
    }
  }

  ingestPayload(incoming: StudioStatePayload, logsWereRequested: boolean): void {
    const prev = this.store.state;
    if (incoming.partial_sections && prev) {
      const mergedPartial: StudioStatePayload = { ...prev };
      if (incoming.studio_rev !== undefined) mergedPartial.studio_rev = incoming.studio_rev;
      if (incoming.discovered_ble_devices !== undefined) {
        mergedPartial.discovered_ble_devices = this.stabilizeDiscoveredBle(
          incoming.discovered_ble_devices,
          incoming.system_devices ?? prev.system_devices,
        );
      }
      if (incoming.discovered_latter_devices !== undefined) {
        mergedPartial.discovered_latter_devices = incoming.discovered_latter_devices;
      }
      if (incoming.ignored_latter_devices !== undefined) {
        mergedPartial.ignored_latter_devices = incoming.ignored_latter_devices;
      }
      if (incoming.internal_logs !== undefined) {
        mergedPartial.internal_logs = incoming.internal_logs;
      }
      if (incoming.system_devices !== undefined) {
        mergedPartial.system_devices = this.mergeFrozenBleRows(incoming.system_devices);
      }
      if (incoming.photo_collections !== undefined) {
        mergedPartial.photo_collections = incoming.photo_collections;
      }
      if (incoming.photo_library_counts !== undefined) {
        mergedPartial.photo_library_counts = incoming.photo_library_counts;
      }
      if (incoming.wallpaper_token !== undefined) {
        mergedPartial.wallpaper_token = incoming.wallpaper_token;
      }
      if (incoming.device_photo_previews !== undefined) {
        mergedPartial.device_photo_previews = incoming.device_photo_previews;
      }
      if (incoming.system_controls !== undefined) {
        mergedPartial.system_controls = incoming.system_controls;
      }
      if (incoming.ble_area_signatures !== undefined) {
        mergedPartial.ble_area_signatures = incoming.ble_area_signatures;
      }
      if (incoming.issues !== undefined) {
        mergedPartial.issues = incoming.issues;
      }
      if (incoming.device_groups !== undefined) {
        mergedPartial.device_groups = incoming.device_groups;
      }
      if (incoming.system_config !== undefined) {
        mergedPartial.system_config = incoming.system_config;
      }
      if (incoming.catalog !== undefined) {
        mergedPartial.catalog = incoming.catalog;
      }
      if (incoming.locale_strings !== undefined) {
        mergedPartial.locale_strings = incoming.locale_strings;
      }
      const systemFieldsForPrune = this.buildMergedSystemFields(
        mergedPartial,
        prev,
        logsWereRequested,
      );
      this.pruneSessionCollections(incoming, systemFieldsForPrune);
      this.store.state = mergedPartial;
      this.store.host.requestUpdate();
      return;
    }

    if (!this.applyingRefreshState) {
      this.lastAppliedReqSeq = ++this.stateReqSeq;
    }
    const prevSysConfig = prev?.system_config;
    const systemFields = this.buildMergedSystemFields(incoming, prev, logsWereRequested);

    if (Array.isArray(systemFields.system_devices)) {
      for (const d of systemFields.system_devices) {
        if (
          d.subentry_id &&
          typeof d.device_config_rev === "number" &&
          d.device_config_rev > 0
        ) {
          this.store.recordKnownDeviceConfigRev(d.subentry_id, d.device_config_rev);
        }
      }
    }
    if (incoming.subentry_id && incoming.device_config_rev > 0) {
      this.store.recordKnownDeviceConfigRev(incoming.subentry_id, incoming.device_config_rev);
    }
    this.pruneSessionCollections(incoming, systemFields);

    if (
      this.store.deviceSelected &&
      this.store.activeSubentryId &&
      Array.isArray(systemFields.system_devices) &&
      !systemFields.system_devices.some((d) => d.subentry_id === this.store.activeSubentryId)
    ) {
      const sysOnly: StudioStatePayload = {
        ...incoming,
        ...systemFields,
        device_prefs: incoming.device_prefs || [],
      };
      this.applyPendingOverlays(sysOnly, prevSysConfig, false);
      this.store.state = sysOnly;
      this.store.redirectInvalidDeviceRoute(this.store.activeSubentryId);
      return;
    }

    if (
      this.store.deviceSelected &&
      this.store.activeSubentryId &&
      incoming.subentry_id !== this.store.activeSubentryId
    ) {
      const keepPrevDevice = prev && prev.subentry_id === this.store.activeSubentryId;
      const sysMerged: StudioStatePayload = {
        ...(keepPrevDevice ? prev : incoming),
        version: incoming.version ?? prev?.version ?? "",
        system_config_rev: incoming.system_config_rev ?? prev?.system_config_rev ?? 0,
        issues: incoming.issues ?? prev?.issues ?? [],
        ble_proxy_count: incoming.ble_proxy_count ?? prev?.ble_proxy_count ?? 0,
        device_groups: incoming.device_groups ?? prev?.device_groups ?? [],
        system_config: incoming.system_config ?? prev?.system_config,
        ...systemFields,
        subentry_id: keepPrevDevice ? prev.subentry_id : "",
        title: keepPrevDevice ? prev.title : "",
        device_config_rev: keepPrevDevice ? prev.device_config_rev : 0,
        capabilities: keepPrevDevice ? prev.capabilities : {},
        config: keepPrevDevice ? prev.config : {},
        device_prefs: keepPrevDevice ? prev.device_prefs : [],
        quick_actions: keepPrevDevice ? (prev.quick_actions ?? []) : [],
        speaker_volume: keepPrevDevice ? (prev.speaker_volume ?? null) : null,
        esphome: keepPrevDevice ? prev.esphome : { device: {}, sections: [] },
        device_photo_previews: keepPrevDevice ? (prev.device_photo_previews ?? null) : null,
        ...(keepPrevDevice && prev.links !== undefined ? { links: prev.links } : {}),
        live: (() => {
          const nextAreaGrid =
            incoming.live?.area_presence_grid ??
            (keepPrevDevice ? prev.live.area_presence_grid : undefined);
          return keepPrevDevice
            ? {
                ...prev.live,
                ...(nextAreaGrid !== undefined ? { area_presence_grid: nextAreaGrid } : {}),
              }
            : {
                ...(nextAreaGrid !== undefined ? { area_presence_grid: nextAreaGrid } : {}),
              };
        })(),
      };

      this.applyPendingOverlays(sysMerged, prevSysConfig, false);

      this.store.deviceLoading = !keepPrevDevice;
      this.store.state = sysMerged;
      this.store.ensureDefaultSurveyDevice();
      this.store.ensureDefaultDoorbellTester();
      this.store.ensureValidBatchTargetFilter();
      this.store.syncLiveClockTimer();
      this.store.host.requestUpdate();
      if (
        !keepPrevDevice &&
        this.store.host.isConnected &&
        this.store.ws.hass &&
        !this.store.studioRevMismatch
      ) {
        void this.store.ensureSubscription(false);
      } else {
        this.reconcileDesiredSubscription();
      }
      return;
    }

    this.store.deviceLoading = false;
    const sameDeviceAsPrev = Boolean(prev && prev.subentry_id === incoming.subentry_id);
    const mergedLive =
      incoming.live !== undefined
        ? incoming.live.area_presence_grid !== undefined
          ? incoming.live
          : {
              ...incoming.live,
              ...(prev?.live?.area_presence_grid !== undefined
                ? { area_presence_grid: prev.live.area_presence_grid }
                : {}),
            }
        : (prev?.live ?? {});
    const merged: StudioStatePayload = {
      ...(sameDeviceAsPrev && prev ? prev : {}),
      ...incoming,
      title: incoming.title ?? (sameDeviceAsPrev ? prev?.title : undefined) ?? "",
      version: incoming.version ?? prev?.version ?? "",
      system_config_rev: incoming.system_config_rev ?? prev?.system_config_rev ?? 0,
      device_config_rev:
        incoming.device_config_rev ?? (sameDeviceAsPrev ? prev?.device_config_rev : undefined) ?? 0,
      issues: incoming.issues ?? prev?.issues ?? [],
      ble_proxy_count: incoming.ble_proxy_count ?? prev?.ble_proxy_count ?? 0,
      device_groups: incoming.device_groups ?? prev?.device_groups ?? [],
      system_config: incoming.system_config ?? prev?.system_config,
      capabilities: incoming.capabilities ?? (sameDeviceAsPrev ? prev?.capabilities : undefined) ?? {},
      config: incoming.config ?? (sameDeviceAsPrev ? prev?.config : undefined) ?? {},
      esphome:
        incoming.esphome ??
        (sameDeviceAsPrev ? prev?.esphome : undefined) ??
        { device: {}, sections: [] },
      quick_actions:
        incoming.quick_actions ?? (sameDeviceAsPrev ? prev?.quick_actions : undefined) ?? [],
      speaker_volume:
        incoming.speaker_volume !== undefined
          ? incoming.speaker_volume
          : sameDeviceAsPrev
            ? (prev?.speaker_volume ?? null)
            : null,
      ...(incoming.links !== undefined
        ? { links: incoming.links }
        : sameDeviceAsPrev && prev?.links !== undefined
          ? { links: prev.links }
          : {}),
      ...systemFields,
      live: mergedLive,
      device_prefs:
        incoming.device_prefs ?? (sameDeviceAsPrev ? prev?.device_prefs : undefined) ?? [],
    };

    this.applyPendingOverlays(merged, prevSysConfig, true);

    if (
      this.store.currentScope === "device" &&
      this.store.deviceSelected &&
      merged.subentry_id === this.store.activeSubentryId &&
      !deviceHasView(
        this.store.currentViewId as DeviceViewId,
        merged.capabilities,
        merged.config?.kind,
      )
    ) {
      this.store.currentViewId = "dashboard";
      this.store.syncUrl(true);
    }

    const prevWpToken = prev?.wallpaper_token;
    const nextWpToken = merged.wallpaper_token;
    this.store.state = merged;
    this.store.ensureDefaultSurveyDevice();
    this.store.ensureDefaultDoorbellTester();
    this.store.ensureValidBatchTargetFilter();
    this.store.syncLiveClockTimer();
    this.store.host.requestUpdate();
    this.reconcileDesiredSubscription();
    if (nextWpToken !== undefined && nextWpToken !== prevWpToken) {
      if (this.store.currentScope === "system" && this.store.currentViewId === "photos") {
        void this.store.entity.loadPhotosPage(true);
      }
      if (this.store.photoPickerModal.open) {
        void this.store.entity.loadPhotoPickerPage(true);
      }
    }
  }

  private reconcileDesiredSubscription(): void {
    if (
      this.store.host.isConnected &&
      this.store.ws.hass?.connection &&
      !this.store.studioRevMismatch &&
      (this.wsUnsub !== null || this.inFlightSubKey !== null) &&
      this.subscribedKey !== this.store.desiredSubscriptionKey()
    ) {
      void this.store.ensureSubscription(false);
    }
  }

  private stabilizeDiscoveredBle(
    candidates: readonly DiscoveredBleCandidate[],
    systemDevices: StudioStatePayload["system_devices"],
  ): DiscoveredBleCandidate[] {
    const RETENTION_MS = 90_000;
    const now = Date.now();
    const onboardedSlugs = new Set(
      (systemDevices || [])
        .map((d) => String(d.device_slug || "").trim().toLowerCase())
        .filter(Boolean),
    );
    for (const [addrKey, entry] of this.store.discoveredBleSeenCache.entries()) {
      const candSlug = String(entry.candidate.slug || "")
        .trim()
        .toLowerCase();
      if (
        now - entry.lastSeenMs > RETENTION_MS ||
        (candSlug && onboardedSlugs.has(candSlug))
      ) {
        this.store.discoveredBleSeenCache.delete(addrKey);
      }
    }
    const extraNoKey: DiscoveredBleCandidate[] = [];
    for (const c of candidates) {
      const addrKey = String(c.target_address || "").trim().toLowerCase();
      if (addrKey) {
        this.store.discoveredBleSeenCache.set(addrKey, { candidate: c, lastSeenMs: now });
      } else {
        extraNoKey.push(c);
      }
    }
    return [
      ...Array.from(this.store.discoveredBleSeenCache.values(), (entry) => entry.candidate),
      ...extraNoKey,
    ];
  }

  toggleDiscoveredBlePause(paused?: boolean): void {
    const next = paused ?? !this.store.discoveredBlePaused;
    this.store.discoveredBlePaused = next;
    if (next) {
      this.store.discoveredBleFrozenSnapshot = [
        ...(this.store.state?.discovered_ble_devices || []),
      ];
    } else {
      this.store.discoveredBleFrozenSnapshot = null;
    }
    this.store.syncDiscoveredBlePollTimer();
    this.store.host.requestUpdate();
  }

  evictAdoptedBleCandidate(targetAddress: string): void {
    const addrKey = String(targetAddress || "").trim().toLowerCase();
    if (!addrKey) return;
    this.store.discoveredBleSeenCache.delete(addrKey);
    this.store.discoveredBlePersonDrafts.delete(addrKey);
    if (this.store.discoveredBleFrozenSnapshot) {
      this.store.discoveredBleFrozenSnapshot = this.store.discoveredBleFrozenSnapshot.filter(
        (c) => String(c.target_address || "").trim().toLowerCase() !== addrKey,
      );
    }
  }

  ensureDefaultSurveyDevice(): void {
    const rawDevs = this.store.state?.system_devices;
    if (!Array.isArray(rawDevs)) {
      if (!this.store.bleSurveySubentryId) {
        this.store.bleSurveySubentryId = readPersistedBleSurveyDeviceId();
      }
      return;
    }
    const bleDevs = rawDevs.filter((d) => d.ble_tracked || d.kind === "ble_tag");
    if (
      this.store.bleSurveySubentryId &&
      bleDevs.some((d) => d.subentry_id === this.store.bleSurveySubentryId)
    ) {
      return;
    }
    const persistedId = readPersistedBleSurveyDeviceId();
    if (persistedId && bleDevs.some((d) => d.subentry_id === persistedId)) {
      this.store.bleSurveySubentryId = persistedId;
      return;
    }
    const current = bleDevs.find((d) => d.subentry_id === this.store.activeSubentryId);
    this.store.bleSurveySubentryId = current?.subentry_id || bleDevs[0]?.subentry_id || "";
  }

  ensureDefaultDoorbellTester(): void {
    const devs = (this.store.state?.system_devices || []).filter((d) => d.kind !== "ble_tag");
    if (
      this.store.doorbellTestSubentryId &&
      devs.some((d) => d.subentry_id === this.store.doorbellTestSubentryId)
    ) {
      return;
    }
    this.store.doorbellTestSubentryId = devs[0]?.subentry_id || "";
  }

  ensureValidBatchTargetFilter(): void {
    if (!this.store.batchTargetFilter.startsWith("group:")) return;
    const gid = this.store.batchTargetFilter.slice(6);
    if (gid === "custom") return;
    const groups = this.store.state?.device_groups || [];
    if (!groups.some((g) => g.id === gid)) {
      this.store.batchTargetFilter = "all";
      this.store.groups.resetBatchDraft();
    }
  }
}
