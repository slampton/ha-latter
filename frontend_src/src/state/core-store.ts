/**
 * Lean Eager Store Core (`CoreStudioStore`, `D-023`, `D-064`, `D-111`).
 *
 * Powers `<latter-studio>`, Managed Devices, Sites console, URL routing, live WS subscription,
 * settings persistence (`SettingsSaveController`), and `#latter-confirm-modal` without eagerly
 * bundling heavy view/dialog controllers (`EntityController`, `GroupsController`, `ToolsController`,
 * `photo-ops`, `shortcuts-ops`, `tile-grid`, `crop-math`, `lists-ops`, `ble-calibration-ops`).
 */

import { formatWsError, isStudioRevMismatchError, StudioWsClient } from "../api/ws-client.js";
import { type StudioTranslationKey, t, tPrefLabel, tPrefOption, VIEW_TITLE_KEYS } from "../i18n/index.js";
import type { ReactiveController, ReactiveControllerHost } from "../lib/lit.js";
import type { MdiIconStyleFilter } from "../mdi-catalog.js";
import type {
  BleSurveyDeltaEvent,
  BleSurveyRow,
  ConfigurableAppId,
  DeviceCapabilities,
  DeviceViewId,
  DiscoveredBleCandidate,
  HassRoute,
  HomeAssistant,
  PhotoItem,
  PhotoLibraryPageResult,
  ScopeContext,
  ShortcutAccent,
  ShortcutBadgeStyle,
  ShortcutItem,
  StudioPermission,
  StudioScope,
  StudioSessionInfo,
  StudioStatePayload,
  StudioViewId,
  SystemConfig,
  SystemViewId,
} from "../types.js";
import { navigateHaPath } from "../utils/format.js";
import {
  applyRouteOp,
  applySectionHandoffOp,
  deviceHasView,
  hostUpdatedDomOp,
  onActiveDeviceChangedOp,
  onMainFocusInOp,
  openDeviceInHaOp,
  openDevicesLandingOp,
  openDiscoveredDevicesOp,
  redirectInvalidDeviceRouteOp,
  type RoutingRuntime,
  setScopeOp,
  storeDeviceHasView,
  switchSystemDeviceOp,
  switchViewOp,
  syncUrlOp,
} from "./routing.js";
import { SettingsSaveController } from "./settings-save-controller.js";
import {
  type ConfirmModalState,
  type DevicePendingBucket,
  emptyConfirmModalState,
  emptyMediaImportModalState,
  emptyPhotoEditModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  type EntityControllerContract,
  type GroupsControllerContract,
  isCatalogItemSupported,
  type MediaImportModalState,
  type OpenConfirmOptions,
  type PendingDomRevert,
  type PendingEntityEntry,
  type PhotoEditModalState,
  type PhotoPickerModalState,
  type PhotoUploadModalState,
  readPersistedBleSurveyDeviceId,
  type StringListKey,
  type StudioStoreContext,
  type ToolsControllerContract,
} from "./store-types.js";
import { SubscriptionController } from "./subscription.js";

const INFO_TOAST_DURATION_MS = 3_500;
const SAVED_TOAST_DURATION_MS = 2_500;

export class CoreStudioStore implements ReactiveController, StudioStoreContext {
  readonly host: ReactiveControllerHost & HTMLElement;
  readonly ws: StudioWsClient;
  readonly saves: SettingsSaveController;
  protected readonly sub: SubscriptionController;
  private readonly routingRt: RoutingRuntime = { routeApplying: false, scrollGen: 0, handoffArming: false };

  private _entity: EntityControllerContract | null = null;
  private _groups: GroupsControllerContract | null = null;
  private _tools: ToolsControllerContract | null = null;
  private readonly _eagerEntityFallback: EntityControllerContract;
  private readonly _eagerGroupsFallback: GroupsControllerContract;
  private readonly _eagerToolsFallback: ToolsControllerContract;

  currentScope: StudioScope = "device";
  currentViewId: StudioViewId = "select_device_prompt";
  activeSubentryId = "";
  activeSiteId = "primary";
  deviceSelected = false;
  deviceLoading = false;

  state: StudioStatePayload | null = null;
  loading = true;
  loadError = "";
  studioRevMismatch = false;
  onWallpaperTokenChanged: (() => void) | null = null;

  toastMessage = "";
  toastIsError = false;
  toastBypassModal = false;
  toastSeq = 0;
  modalError = "";
  politeAnnouncement = "";
  assertiveAnnouncement = "";
  readonly pendingCommands = new Set<string>();
  fieldErrors: Record<string, string> = {};
  otherAreasPresenceOpen = false;
  pinnedSelectedIndex: number | null = null;
  pinnedExtraPagesBeforeShortcutModal: number | null = null;
  mediaImportProgress: { done: number; total: number } | null = null;
  private politeSeq = 0;
  private assertiveSeq = 0;
  private toastTimer: ReturnType<typeof setTimeout> | null = null;
  private toastDurationMs = INFO_TOAST_DURATION_MS;
  private toastPaused = false;
  private toastPendingAutoDismiss = false;
  private readonly transientTimers = new Map<string, () => void>();
  private readonly updateSubscribers = new Set<() => void>();

  liveClockNowMs = Date.now();
  private liveClockTimer: ReturnType<typeof setInterval> | null = null;
  selectedBackupFile: File | null = null;

  deviceSortField: "title" | "model" | "area" | "group" | "status" = "title";
  deviceSortAsc = true;
  deviceCategoryFilter = "all";
  deviceSearchQuery = "";
  discoveredBleSearch = "";
  discoveredBleKindFilter: "all" | "tracker" | "named" = "all";
  discoveredBleSort: "name" | "rssi" | "area" = "name";
  discoveredBlePaused = false;
  discoveredBleFrozenSnapshot: DiscoveredBleCandidate[] | null = null;
  discoveredIgnoredOpen = false;
  readonly discoveredBlePersonDrafts = new Map<string, string>();
  readonly discoveredLatterGroupDrafts = new Map<string, string>();
  readonly discoveredLatterPersonDrafts = new Map<string, string>();
  readonly discoveredBleSeenCache = new Map<string, { candidate: DiscoveredBleCandidate; lastSeenMs: number }>();

  devicePinDraft = "";
  systemPinDraft = "";
  showDevicePin = false;
  showSystemPin = false;
  pinBusy = false;
  worldClockNewLabel = "";
  worldClockNewZone = "";
  worldClockRowKeys: string[] = [];
  worldClockRowSeq = 0;
  overviewAlarmsOpen = false;

  activeCameraPreviewEntity = "";
  cameraPreviewUrl = "";
  photosFilterCollection = "__all__";
  photosSearch = "";
  photosPage = 1;
  photosPageData: PhotoLibraryPageResult | null = null;
  photosPageLoading = false;
  photosPageError = "";
  photosPageQueryKey = "";
  readonly photoKnownMetaCache = new Map<string, PhotoItem>();
  photosSelectMode = false;
  readonly photosSelectedIds = new Set<string>();
  photosNewCollectionOpen = false;
  photosNewCollectionName = "";
  photosRenamingCollectionId = "";
  photosRenamingCollectionName = "";
  photosBulkTargetCollectionId = "";

  newGroupFormOpen = false;
  newGroupName = "";
  newGroupDesc = "";
  newGroupSourceSubentryId = "";
  newGroupIncludeDisplay = false;
  newGroupIncludeInterface = false;
  readonly openGroupIds = new Set<string>();
  readonly groupCopySourceDrafts = new Map<string, string>();
  batchTargetFilter = "all";
  batchCategoryFilter = "all";
  batchCopySourceSubentryId = "";
  readonly openBatchCategories = new Set<string>();
  readonly batchDraft = new Map<string, unknown>();

  bleSurveySubentryId = readPersistedBleSurveyDeviceId();
  bleCalibrateAreaId = "";
  bleCalibrateHandoffActive = false;
  bleLiveStreamActive = true;
  readonly bleSurveyFrozen = new Map<string, { rows: BleSurveyRow[]; packetsSeen: number; activeAreaName: string }>();
  readonly openProxyTrims = new Set<string>();
  advancedBleOpen = false;
  readonly openFusionAreas = new Set<string>();

  announceMode: "notify" | "broadcast" = "notify";
  announceTarget = "all";
  announceTitle = "";
  announceMessage = "";
  announcePriority: "normal" | "warning" | "critical" = "normal";
  announceIncludeCamera = false;
  doorbellTestSubentryId = "";
  doorbellTestReply = "";
  backupExportScope = "system";
  backupRestoreSubentryId = "";
  logsOpen = false;
  logFilter = "all";
  selectedPinnedAreaId = "";
  pendingPinnedAreaEntityId = "";

  confirmModal: ConfirmModalState = emptyConfirmModalState();
  resetModal = { open: false, deviceSettings: true, latterOptions: true, busy: false };
  addBleModal = { open: false, candidateAddr: "", name: "", address: "", assignedPerson: "", bleCategory: "auto", busy: false };
  colorWheelModal = { open: false, targetScope: "system" as StudioScope, targetSubentryId: "", hex: "", name: "", busy: false, painted: false };
  saveGroupModal = { open: false, subentryId: "", name: "", description: "", includeDisplay: false, includeInterface: false, busy: false };
  shortcutModal = {
    open: false, listKey: "pinned_items" as "dock_items" | "pinned_items", editIndex: null as number | null,
    kind: "route" as "route" | "entity" | "page", routeTarget: "weather:moon", pageTarget: 0,
    entityDomainFilter: "all", entityTarget: "", action: "", label: "", icon: "", iconSearch: "",
    iconStyleFilter: "all" as MdiIconStyleFilter, badgeStyle: "" as ShortcutBadgeStyle, accent: "" as ShortcutAccent,
    confirm: false, tilePage: 0, tileCol: null as number | null, tileRow: null as number | null, tileColSpan: 1, tileRowSpan: 1,
  };
  appConfigModal: { open: boolean; app: ConfigurableAppId | null } = { open: false, app: null };
  pinnedActivePage = 0;
  pinnedExtraPages = 0;
  pinnedCopySourceSubentryId = "";
  cameraConfigModal = { open: false, cameraId: "", label: "", showListen: false, showTalk: false, showReply: false, unlockEntity: "" };
  photoUploadModal: PhotoUploadModalState = emptyPhotoUploadModalState();
  photoEditModal: PhotoEditModalState = emptyPhotoEditModalState();
  mediaImportModal: MediaImportModalState = emptyMediaImportModalState();
  photoPickerModal: PhotoPickerModalState = emptyPhotoPickerModalState();
  returnToPinnedModal = false;

  pendingScrollCardId = "";
  readonly handoffTargetIds = new Set<string>();
  pendingDomRevert: PendingDomRevert | null = null;
  pendingSystemPatch: Record<string, unknown> = {};
  pendingSystemPrevious: Record<string, unknown> = {};
  systemSaveTimer: ReturnType<typeof setTimeout> | null = null;
  readonly pendingBlankListSlots: Record<StringListKey, number> = {
    calendar_entities: 0, camera_entities: 0, remotes_list: 0, alarm_entities: 0,
    thermostat_entities: 0, lock_entities: 0, garage_entities: 0, vacuum_entities: 0,
    broadcast_speakers: 0, broadcast_phrases: 0, doorbell_reply_phrases: 0,
  };
  readonly pendingDeviceBuckets = new Map<string, DevicePendingBucket>();
  readonly pendingEntityStates = new Map<string, PendingEntityEntry>();
  private readonly deviceConfigRevs = new Map<string, number>();

  constructor(host: ReactiveControllerHost & HTMLElement) {
    this.host = host;
    this.ws = new StudioWsClient(
      () => this.handleStudioRevMismatch(),
      () => this.localeOverlay,
      () => this.activeSiteId,
    );
    this.saves = new SettingsSaveController(this);
    this.sub = new SubscriptionController(this);

    this._eagerEntityFallback = {
      getPref: (k) => this.state?.device_prefs?.find((p) => p.key === k),
      getPrefSpec: () => undefined,
      getEffectiveSystemPatch: () => this.saves.getEffectiveSystemPatch(),
      getEffectiveDevicePatch: (id) => this.saves.getEffectiveDevicePatch(id),
      getAllEffectiveDevicePatches: () => this.saves.getAllEffectiveDevicePatches(),
      clearPendingEntityStates: (id) => {
        if (!id) this.pendingEntityStates.clear();
        else {
          const pfx = `${id}:`;
          for (const k of Array.from(this.pendingEntityStates.keys())) {
            if (k.startsWith(pfx)) this.pendingEntityStates.delete(k);
          }
        }
      },
      stageDeviceSetting: (k, v, id, ms) => this.saves.stageDeviceSetting(k, v, id, ms),
      flushDeviceBucket: (id, opts) => this.saves.flushDeviceBucket(id, opts),
      discardDeviceBucket: (id) => this.saves.discardDeviceBucket(id),
      enqueueDeviceTask: (id, fn) => this.saves.enqueueDeviceTask(id, fn),
      stageSystemSetting: <K extends keyof SystemConfig>(k: K, v: SystemConfig[K], id?: string, ms?: number) =>
        this.saves.stageSystemSetting(k, v, id, ms),
      flushSystemSettings: (opts) => this.saves.flushSystemSettings(opts),
      flushAllPendingSettings: () => this.saves.flushAllPendingSettings(),
      isDevicePrefManagedByGroup: () => null,
      requestRestartDevice: () => {},
      getDockItems: () => [] as ShortcutItem[],
      getPinnedItems: () => [] as ShortcutItem[],
      getPinnedPageTitles: () => ({}),
      savePinnedPageTitles: () => {},
      savePinnedGridState: () => {},
      duplicatePinnedTile: () => {},
      reorderPinnedPage: () => {},
      movePinnedTileToPage: () => null,
      copyPinnedFromDevice: async () => false,
      applyDeviceCustomColor: () => {},
      clearCameraPreviewCache: () => {},
      isDeviceActionPending: () => false,
    };
    this._eagerGroupsFallback = {
      resetBatchDraft: () => this.batchDraft.clear(),
      updateGroupBaseline: async () => {},
      stageBatchSetting: (k, v) => {
        this.batchDraft.set(k, v);
        this.host.requestUpdate();
      },
      getBatchControls: () => [],
    };
    this._eagerToolsFallback = {
      openConfirm: (opts) => this.openConfirm(opts),
      closeConfirm: () => this.closeConfirm(),
      runConfirmedAction: () => this.runConfirmedAction(),
    };
  }

  attachControllers(entity: EntityControllerContract, groups: GroupsControllerContract, tools: ToolsControllerContract): void {
    this._entity = entity;
    this._groups = groups;
    this._tools = tools;
  }

  get hasFullControllers(): boolean { return this._entity !== null && this._groups !== null && this._tools !== null; }
  get entity(): EntityControllerContract { return this._entity ?? this._eagerEntityFallback; }
  get groups(): GroupsControllerContract { return this._groups ?? this._eagerGroupsFallback; }
  get tools(): ToolsControllerContract { return this._tools ?? this._eagerToolsFallback; }

  isCatalogItemSupported(item: { capability?: string }, caps?: DeviceCapabilities): boolean {
    return isCatalogItemSupported(item, caps ?? this.state?.capabilities);
  }

  get localeOverlay(): Readonly<Record<string, string>> | null {
    const raw = this.state?.locale_strings;
    return raw && typeof raw === "object" ? raw : null;
  }

  get session(): StudioSessionInfo | null { return this.state?.session ?? null; }

  get scopeContext(): ScopeContext {
    const site_id = String(this.activeSiteId || this.state?.session?.active_site_id || "primary").trim().toLowerCase() || "primary";
    if (this.currentScope === "device" && this.deviceSelected && this.activeSubentryId) {
      return { scope: "device", site_id, subentry_id: this.activeSubentryId };
    }
    return { scope: site_id !== "primary" || this.currentScope === "sites" ? "site" : "system", site_id };
  }

  can(perm: StudioPermission): boolean {
    const sess = this.state?.session;
    if (!sess) return true;
    if (perm === "privacy.shielded" && sess.role === "msp_admin") return false;
    return Array.isArray(sess.permissions) && sess.permissions.includes(perm);
  }

  setSiteScope(siteId: string, navigateToDevices = false): void {
    const clean = String(siteId || "primary").trim().toLowerCase() || "primary";
    const siteChanged = clean !== this.activeSiteId;
    if (!siteChanged && !navigateToDevices) return;
    const prevSubId = this.activeSubentryId;
    this.activeSiteId = clean;
    this.deviceSearchQuery = "";
    this.deviceCategoryFilter = "all";
    if (this.deviceSelected || prevSubId) {
      this.onActiveDeviceChanged(prevSubId, "");
      this.deviceSelected = false;
      this.activeSubentryId = "";
    }
    if (navigateToDevices || this.currentScope === "sites") {
      this.currentScope = "device";
      this.currentViewId = "select_device_prompt";
    } else if (this.currentScope === "device") {
      this.currentViewId = "select_device_prompt";
    }
    this.syncUrl(!navigateToDevices);
    this.syncLiveClockTimer();
    this.host.requestUpdate();
    if (siteChanged && this.host.isConnected && !this.studioRevMismatch) void this.ensureSubscription(true);
  }

  subscribeBleSurveyDelta(listener: (delta: BleSurveyDeltaEvent) => void): () => void {
    return this.sub.subscribeBleSurveyDelta(listener);
  }

  t(key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>): string { return t(key, vars, this.localeOverlay); }
  tPrefLabel(key: string, fallback?: string): string { return tPrefLabel(key, fallback, this.localeOverlay); }
  tPrefOption(prefKey: string, opt: string): string { return tPrefOption(prefKey, opt, this.localeOverlay); }

  openConfirm(opts: OpenConfirmOptions): void {
    this.modalError = "";
    this.confirmModal = {
      open: true,
      kind: opts.kind || "confirm",
      title: opts.title,
      consequence: opts.consequence,
      confirmLabel: opts.confirmLabel,
      cancelLabel: opts.cancelLabel || this.t("action.cancel"),
      danger: opts.danger !== false,
      blastRadiusCount: opts.blastRadiusCount ?? null,
      blastRadiusLabel: opts.blastRadiusLabel || "",
      busy: false,
      onConfirm: opts.onConfirm,
      onDownloadBackupFirst: opts.onDownloadBackupFirst ?? null,
    };
    this.host.requestUpdate();
  }

  closeConfirm(): void {
    if (this.confirmModal.busy) return;
    this.modalError = "";
    this.confirmModal = emptyConfirmModalState();
    this.host.requestUpdate();
  }

  async runConfirmedAction(): Promise<void> {
    const action = this.confirmModal.onConfirm;
    if (!action || this.confirmModal.busy) return;
    this.modalError = "";
    this.confirmModal = { ...this.confirmModal, busy: true };
    this.host.requestUpdate();
    try {
      await action();
      if (!this.modalError) this.confirmModal = emptyConfirmModalState();
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.studioRevMismatch) {
        this.confirmModal = emptyConfirmModalState();
        return;
      }
      if (!this.modalError) this.showToast(formatWsError(err, this.t("confirm.action_failed")), true);
    } finally {
      if (this.confirmModal.busy) this.confirmModal = { ...this.confirmModal, busy: false };
      this.host.requestUpdate();
    }
  }

  getKnownDeviceConfigRev(subentryId: string): number {
    const tracked = this.deviceConfigRevs.get(subentryId) ?? 0;
    return this.state?.subentry_id === subentryId && this.state.device_config_rev > 0
      ? Math.max(tracked, this.state.device_config_rev)
      : tracked;
  }

  recordKnownDeviceConfigRev(subentryId: string, rev: number): void {
    if (subentryId && rev > 0) this.deviceConfigRevs.set(subentryId, rev);
  }

  pruneKnownDeviceConfigRevs(validIds: ReadonlySet<string>): void {
    for (const id of Array.from(this.deviceConfigRevs.keys())) {
      if (!validIds.has(id)) this.deviceConfigRevs.delete(id);
    }
  }

  subscribe(listener: () => void): () => void {
    this.updateSubscribers.add(listener);
    return () => { this.updateSubscribers.delete(listener); };
  }

  get hasSubscribers(): boolean { return this.updateSubscribers.size > 0; }

  notifySubscribers(): void {
    for (const listener of this.updateSubscribers) {
      try { listener(); } catch { /* isolate island errors */ }
    }
  }

  activeTimerRemainingSec(): number {
    const live = this.state?.live;
    if (!live) return 0;
    if (live.timer_running && live.timer_ends_at) {
      const endsMs = Date.parse(live.timer_ends_at);
      if (Number.isFinite(endsMs)) return Math.max(0, Math.ceil((endsMs - this.liveClockNowMs) / 1000));
    }
    return Math.max(0, Math.round(Number(live.timer_remaining_sec || 0)));
  }

  activeStopwatchElapsedSec(): number {
    const live = this.state?.live;
    if (!live) return 0;
    if (live.stopwatch_running && live.stopwatch_started_at) {
      const startedMs = Date.parse(live.stopwatch_started_at);
      if (Number.isFinite(startedMs)) return Math.max(0, Math.floor((this.liveClockNowMs - startedMs) / 1000));
    }
    return Math.max(0, Math.round(Number(live.stopwatch_elapsed_sec || 0)));
  }

  private hasActiveLiveCountdown(nowMs: number): boolean {
    const live = this.state?.live;
    if (!live) return false;
    if (Array.isArray(live.timer_slots) && live.timer_slots.some((s) => Boolean(s.running && s.ends_at && Date.parse(s.ends_at) > nowMs))) {
      return true;
    }
    return Boolean(live.timer_running && live.timer_ends_at && Date.parse(live.timer_ends_at) > nowMs);
  }

  private hasActiveLiveStopwatch(): boolean {
    return Boolean(this.state?.live?.stopwatch_running && this.state.live.stopwatch_started_at);
  }

  syncLiveClockTimer(): void {
    const nowMs = Date.now();
    const shouldTick =
      this.host.isConnected &&
      this.currentScope === "device" &&
      this.deviceSelected &&
      !this.deviceLoading &&
      this.currentViewId === "dashboard" &&
      (this.hasActiveLiveCountdown(nowMs) || this.hasActiveLiveStopwatch());

    if (shouldTick) {
      this.liveClockNowMs = nowMs;
      if (this.liveClockTimer === null) {
        this.liveClockTimer = setInterval(() => {
          this.liveClockNowMs = Date.now();
          this.host.requestUpdate();
          if (!this.hasActiveLiveCountdown(this.liveClockNowMs) && !this.hasActiveLiveStopwatch() && this.liveClockTimer !== null) {
            clearInterval(this.liveClockTimer);
            this.liveClockTimer = null;
          }
        }, 1000);
      }
    } else if (this.liveClockTimer !== null) {
      clearInterval(this.liveClockTimer);
      this.liveClockTimer = null;
    }
  }

  hostConnected(): void {
    this.sub.syncConnectionListener();
    this.syncLiveClockTimer();
    if (this.ws.hass && !this.studioRevMismatch) void this.ensureSubscription(false);
  }

  hostDisconnected(): void {
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
      this.toastTimer = null;
    }
    this.toastPaused = false;
    this.toastPendingAutoDismiss = false;
    this.toastBypassModal = false;
    this.modalError = "";
    this.clearTransientTimers();
    this.sub.clearReconnectTimer();
    if (this.liveClockTimer !== null) {
      clearInterval(this.liveClockTimer);
      this.liveClockTimer = null;
    }
    this.entity.clearCameraPreviewCache();
    this.bleSurveyFrozen.clear();
    this.discoveredBleSeenCache.clear();
    this.discoveredBleFrozenSnapshot = null;
    this.discoveredBlePersonDrafts.clear();
    this.discoveredLatterGroupDrafts.clear();
    this.discoveredLatterPersonDrafts.clear();
    this.groupCopySourceDrafts.clear();
    this.groups.resetBatchDraft();
    this.fieldErrors = {};
    this.otherAreasPresenceOpen = false;
    this.pinnedSelectedIndex = null;
    this.pinnedExtraPagesBeforeShortcutModal = null;
    this.mediaImportProgress = null;
    this.pendingCommands.clear();
    if (this.photoUploadModal.files.length > 0 || this.photoUploadModal.open) {
      for (const item of this.photoUploadModal.files) {
        if (item.objectUrl && typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function") {
          try { URL.revokeObjectURL(item.objectUrl); } catch { /* ignore */ }
        }
      }
      this.photoUploadModal = emptyPhotoUploadModalState();
    }
    this.confirmModal = emptyConfirmModalState();
    this.resetModal = { ...this.resetModal, open: false, busy: false };
    this.addBleModal = { ...this.addBleModal, open: false, busy: false };
    this.colorWheelModal = { ...this.colorWheelModal, open: false, targetSubentryId: "", busy: false, painted: false };
    this.saveGroupModal = { ...this.saveGroupModal, open: false, busy: false };
    this.appConfigModal = { open: false, app: null };
    this.cameraConfigModal = { ...this.cameraConfigModal, open: false };
    this.shortcutModal = { ...this.shortcutModal, open: false };
    this.photoEditModal = emptyPhotoEditModalState();
    this.mediaImportModal = emptyMediaImportModalState();
    this.photoPickerModal = emptyPhotoPickerModalState();
    this.photosPageData = null;
    this.photosPageLoading = false;
    this.photosPageError = "";
    this.photosPageQueryKey = "";
    this.photoKnownMetaCache.clear();
    this.returnToPinnedModal = false;
    this.sub.detachConnectionListener();
    this.entity.clearPendingEntityStates();
    void this.saves.flushAllPendingSettings();
    this.teardownSubscription();
  }

  registerTransientTimer(key: string, cancel: () => void): void {
    const existing = this.transientTimers.get(key);
    if (existing && existing !== cancel) {
      this.transientTimers.delete(key);
      existing();
    }
    this.transientTimers.set(key, cancel);
  }

  cancelTransientTimer(key: string): void {
    const cancel = this.transientTimers.get(key);
    if (!cancel) return;
    this.transientTimers.delete(key);
    cancel();
  }

  clearTransientTimers(): void {
    if (!this.transientTimers.size) return;
    const disposers = [...this.transientTimers.values()];
    this.transientTimers.clear();
    for (const cancel of disposers) cancel();
  }

  hostUpdated(): void { hostUpdatedDomOp(this, this.routingRt); }
  mergeDomRevert(controlIds: Record<string, string | boolean>): void {
    this.pendingDomRevert = { controlIds: { ...(this.pendingDomRevert?.controlIds || {}), ...controlIds } };
  }
  isHandoffTarget(targetId: string): boolean { return Boolean(targetId) && this.handoffTargetIds.has(targetId); }
  clearHandoffTargets(): void {
    this.bleCalibrateHandoffActive = false;
    this.handoffTargetIds.clear();
    this.routingRt.handoffArming = false;
  }
  applySectionHandoff(scrollId = "", highlightIds?: readonly string[]): void {
    applySectionHandoffOp(this, this.routingRt, scrollId, highlightIds);
  }
  onMainFocusIn(ev: FocusEvent): void { onMainFocusInOp(this, this.routingRt, ev); }

  handleStudioRevMismatch(): void {
    this.studioRevMismatch = true;
    this.loading = false;
    this.deviceLoading = false;
    this.sub.clearReconnectTimer();
    this.teardownSubscription();
    this.host.requestUpdate();
  }

  setHass(hass: HomeAssistant | null): void {
    const prevConn = this.ws.hass?.connection ?? null;
    this.ws.setHass(hass);
    this.sub.syncConnectionListener();
    if (hass?.connection && hass.connection !== prevConn && this.host.isConnected && !this.studioRevMismatch) {
      void this.ensureSubscription(false);
    }
  }

  get hass(): HomeAssistant | null { return this.ws.hass; }
  reloadPage(): void { globalThis.location.reload(); }

  recordPoliteAnnouncementSilent(message: string): string {
    const clean = String(message || "").trim();
    if (!clean) return "";
    this.politeSeq += 1;
    this.politeAnnouncement = this.politeSeq % 2 === 0 ? `${clean}\u200B` : clean;
    return this.politeAnnouncement;
  }

  announcePolite(message: string): void {
    if (this.recordPoliteAnnouncementSilent(message)) this.host.requestUpdate();
  }

  announceAssertive(message: string): void {
    const clean = String(message || "").trim();
    if (!clean) return;
    this.assertiveSeq += 1;
    this.assertiveAnnouncement = this.assertiveSeq % 2 === 0 ? `${clean}\u200B` : clean;
    this.host.requestUpdate();
  }

  showToast(message: string, isError = false, durationMs = INFO_TOAST_DURATION_MS, opts?: { targetModal?: boolean }): void {
    if (this.host.isConnected === false) return;
    const clean = String(message || "");
    const errFlag = Boolean(isError);
    const routeToModal = opts?.targetModal ?? true;
    if (errFlag && this.hasOpenModal && routeToModal) {
      this.announceAssertive(clean);
      this.modalError = clean;
      this.host.requestUpdate();
      return;
    }
    if (routeToModal) this.modalError = "";
    this.toastSeq += 1;
    this.toastMessage = clean;
    this.toastIsError = errFlag;
    this.toastBypassModal = errFlag && !routeToModal;
    this.toastDurationMs = Math.max(500, Number(durationMs) || INFO_TOAST_DURATION_MS);
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
      this.toastTimer = null;
    }
    if (errFlag) {
      this.toastPendingAutoDismiss = false;
      this.announceAssertive(clean);
    } else {
      this.announcePolite(clean);
      this.toastPendingAutoDismiss = true;
      if (!this.toastPaused) {
        this.toastTimer = setTimeout(() => {
          this.toastTimer = null;
          this.toastPendingAutoDismiss = false;
          this.toastMessage = "";
          this.host.requestUpdate();
        }, this.toastDurationMs);
      }
    }
    this.host.requestUpdate();
  }

  isCommandPending(key: string): boolean { return Boolean(key) && this.pendingCommands.has(key); }

  async runGuardedCommand<T>(key: string, fn: () => Promise<T>): Promise<T | undefined> {
    if (!key || this.pendingCommands.has(key)) return undefined;
    this.pendingCommands.add(key);
    this.host.requestUpdate();
    try { return await fn(); }
    finally {
      this.pendingCommands.delete(key);
      if (this.host.isConnected !== false) this.host.requestUpdate();
    }
  }

  setFieldError(id: string, msg: string): void {
    const cleanId = String(id || "").trim();
    if (!cleanId) return;
    const cleanMsg = String(msg || "").trim();
    if (!cleanMsg) {
      this.clearFieldError(cleanId);
      return;
    }
    if (this.fieldErrors[cleanId] === cleanMsg) return;
    this.fieldErrors = { ...this.fieldErrors, [cleanId]: cleanMsg };
    this.host.requestUpdate();
  }

  clearFieldError(id?: string): void {
    if (id === undefined) {
      if (!Object.keys(this.fieldErrors).length) return;
      this.fieldErrors = {};
      this.host.requestUpdate();
      return;
    }
    const cleanId = String(id || "").trim();
    if (!cleanId || !(cleanId in this.fieldErrors)) return;
    const next = { ...this.fieldErrors };
    delete next[cleanId];
    this.fieldErrors = next;
    this.host.requestUpdate();
  }

  isDevicePrefManagedByGroup(prefKey: string): string | null { return this.entity.isDevicePrefManagedByGroup(prefKey); }
  showSavedToast(): void { this.showToast(this.t("shell.saved_status"), false, SAVED_TOAST_DURATION_MS); }

  pauseToastTimer(): void {
    this.toastPaused = true;
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
      this.toastTimer = null;
    }
  }

  resumeToastTimer(): void {
    this.toastPaused = false;
    if (this.toastPendingAutoDismiss && this.toastMessage && !this.toastIsError && !this.toastTimer && this.host.isConnected !== false) {
      this.toastTimer = setTimeout(() => {
        this.toastTimer = null;
        this.toastPendingAutoDismiss = false;
        this.toastMessage = "";
        this.host.requestUpdate();
      }, this.toastDurationMs);
    }
  }

  dismissToast(): void {
    if (this.toastTimer) {
      clearTimeout(this.toastTimer);
      this.toastTimer = null;
    }
    this.toastPaused = false;
    this.toastPendingAutoDismiss = false;
    this.toastMessage = "";
    this.toastIsError = false;
    this.toastBypassModal = false;
    this.host.requestUpdate();
  }

  shouldIncludeLogs(): boolean {
    return this.currentScope === "system" && this.currentViewId === "system_tools" && this.logsOpen && this.can("logs.read");
  }

  get pageTitle(): string { return this.t(VIEW_TITLE_KEYS[this.currentViewId] || "view.select_device_prompt"); }

  get pageSubtitle(): string {
    if (this.currentScope === "device" && this.deviceSelected && this.currentViewId !== "select_device_prompt" && this.currentViewId !== "discovered_devices") {
      if (this.state?.subentry_id === this.activeSubentryId && this.state.title) return this.state.title;
      return this.state?.system_devices?.find((d) => d.subentry_id === this.activeSubentryId)?.title || "";
    }
    return "";
  }

  get hasDeviceSecurityPin(): boolean { return Boolean(this.state?.config?.has_device_security_pin); }
  get hasSystemSecurityPin(): boolean { return Boolean(this.state?.has_security_pin); }
  get hasConfiguredSecurityPin(): boolean {
    return Boolean(this.hasDeviceSecurityPin || this.state?.config?.has_security_pin || this.hasSystemSecurityPin);
  }

  get hasOpenModal(): boolean {
    return Boolean(
      this.confirmModal.open || this.resetModal.open || this.addBleModal.open || this.colorWheelModal.open ||
        this.saveGroupModal.open || this.appConfigModal.open || this.cameraConfigModal.open || this.shortcutModal.open ||
        this.photoUploadModal.open || this.photoEditModal.open || this.mediaImportModal.open || this.photoPickerModal.open,
    );
  }

  deviceHasView(viewId: DeviceViewId): boolean { return storeDeviceHasView(this, viewId); }
  onActiveDeviceChanged(prevId: string, nextId: string, options?: { discardPrevPending?: boolean }): void {
    onActiveDeviceChangedOp(this, prevId, nextId, options);
  }
  applyRoute(route: HassRoute | null | undefined, options?: { subscribe?: boolean }): void { applyRouteOp(this, this.routingRt, route, options); }
  redirectInvalidDeviceRoute(invalidId?: string): void { redirectInvalidDeviceRouteOp(this, invalidId); }
  syncUrl(replace = false): void { syncUrlOp(this, this.routingRt, replace); }
  openDevicesLanding(): void { openDevicesLandingOp(this); }
  openDiscoveredDevices(cardId = ""): void { openDiscoveredDevicesOp(this, cardId); }
  openDevicesWithCategory(category: string): void {
    this.deviceCategoryFilter = category;
    this.openDevicesLanding();
  }
  setScope(scope: StudioScope, explicitViewId?: StudioViewId): void { setScopeOp(this, scope, explicitViewId); }
  switchView(viewId: StudioViewId): void { switchViewOp(this, viewId); }

  openSystemSection(viewId: SystemViewId, cardId = "", highlightIds?: readonly string[]): void {
    this.switchView(viewId);
    this.applySectionHandoff(cardId, highlightIds);
  }

  openDeviceSection(viewId: Exclude<DeviceViewId, "select_device_prompt" | "discovered_devices">, cardId = "", highlightIds?: readonly string[]): void {
    this.switchView(viewId);
    this.applySectionHandoff(cardId, highlightIds);
  }

  openManageGroups(groupId = ""): void {
    const cleanId = String(groupId || "").trim();
    if (cleanId === "custom") this.openSystemSection("system_sync", "group-box-custom");
    else if (cleanId) {
      this.openGroupIds.add(cleanId);
      this.openSystemSection("system_sync", `group-box-${cleanId}`);
    } else this.openSystemSection("system_sync");
  }

  async switchSystemDevice(nextSubentryId: string, targetView: DeviceViewId = "dashboard"): Promise<void> {
    await switchSystemDeviceOp(this, nextSubentryId, targetView);
  }

  async switchToSiblingDevice(nextSubentryId: string): Promise<void> {
    const cleanNext = String(nextSubentryId || "").trim();
    if (!cleanNext || cleanNext === this.activeSubentryId) return;
    const targetView: DeviceViewId =
      this.currentScope === "device" && this.currentViewId !== "select_device_prompt" && this.currentViewId !== "discovered_devices"
        ? (this.currentViewId as DeviceViewId)
        : "dashboard";
    await this.switchSystemDevice(cleanNext, targetView);
  }

  openHaPage(path: string): void { navigateHaPath(path, false); }
  openDeviceInHa(preferLatterEntry = false): void { openDeviceInHaOp(this, preferLatterEntry); }
  toggleParentHaSidebar(): void {
    this.host.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
  }

  teardownSubscription(): void { this.sub.teardownSubscription(); }
  desiredSubscriptionKey(): string { return this.sub.desiredSubscriptionKey(); }
  async ensureSubscription(forceResubscribe = false): Promise<void> { await this.sub.ensureSubscription(forceResubscribe); }
  async refreshState(options?: { includeLogs?: boolean }): Promise<void> { await this.sub.refreshState(options); }
  async refreshLogsOnly(): Promise<void> { await this.sub.refreshState({ includeLogs: true }); }
  patchState(mutator: (prev: StudioStatePayload) => StudioStatePayload): void { this.sub.patchState(mutator); }
  applyBleSurveyDelta(delta: BleSurveyDeltaEvent): void { this.sub.applyBleSurveyDelta(delta); }
  ingestPayload(incoming: StudioStatePayload, logsWereRequested: boolean): void { this.sub.ingestPayload(incoming, logsWereRequested); }
  toggleDiscoveredBlePause(paused?: boolean): void { this.sub.toggleDiscoveredBlePause(paused); }
  evictAdoptedBleCandidate(targetAddress: string): void { this.sub.evictAdoptedBleCandidate(targetAddress); }
  ensureDefaultSurveyDevice(): void { this.sub.ensureDefaultSurveyDevice(); }
  ensureDefaultDoorbellTester(): void { this.sub.ensureDefaultDoorbellTester(); }
  ensureValidBatchTargetFilter(): void { this.sub.ensureValidBatchTargetFilter(); }
}

export { deviceHasView };
