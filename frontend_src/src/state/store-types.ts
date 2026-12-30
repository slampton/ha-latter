/**
 * Shared Store Context & Modal/Pending Contracts (`StudioStoreContext`).
 *
 * Keeps `state/` strictly acyclic by providing a contract interface that every
 * `state/` sub-controller imports instead of importing `state/store.ts`.
 */

import type { StudioWsClient } from "../api/ws-client.js";
import {
  type DevicePrefSpecItem,
  PROTOCOL_CAP_BITS,
  PROTOCOL_LIMITS,
  STUDIO_LIMITS,
  VIRTUAL_COLLECTION_ALL,
} from "../constants.js";
import { type StudioTranslationKey, t } from "../i18n/index.js";
import { createContext } from "../lib/context.js";
import type { ReactiveControllerHost } from "../lib/lit.js";
import type { MdiIconStyleFilter } from "../mdi-catalog.js";
import type {
  BleSurveyDeltaEvent,
  BleSurveyRow,
  ConfigurableAppId,
  CropPreviewAspect,
  DeviceCapabilities,
  DevicePrefItem,
  DeviceViewId,
  DiscoveredBleCandidate,
  HomeAssistant,
  LiveDeviceTelemetry,
  MediaBrowseFolder,
  MediaBrowseImage,
  MediaBrowseRoot,
  PhotoCrop,
  PhotoItem,
  PhotoLibraryPageResult,
  PhotoPoolTarget,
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
import { DEFAULT_PHOTO_CROP } from "../utils/crop-math.js";

export interface PrefProtocolSupportResult {
  supported: boolean;
  hint?: string;
}

/**
 * Gate a Device preference row against the active Device's negotiated `proto_rev` & `proto_caps`.
 * When `live.proto_rev` is unknown (offline / pre-hello), never falsely disables controls.
 */
export function checkPrefProtocolSupport(
  spec: { min_protocol_rev?: number | undefined; required_cap?: string | undefined } | undefined,
  live: LiveDeviceTelemetry | undefined,
  overlay?: Readonly<Record<string, string>> | null,
): PrefProtocolSupportResult {
  if (!spec || !live) return { supported: true };
  const devRev = live.proto_rev;
  if (typeof devRev !== "number" || !Number.isFinite(devRev) || devRev <= 0) {
    return { supported: true };
  }
  if (typeof spec.min_protocol_rev === "number" && devRev < spec.min_protocol_rev) {
    return {
      supported: false,
      hint: t("protocol.requires_rev", { rev: spec.min_protocol_rev }, overlay),
    };
  }
  const reqCap = spec.required_cap;
  if (
    reqCap &&
    Object.hasOwn(PROTOCOL_CAP_BITS, reqCap) &&
    typeof live.proto_caps === "number" &&
    Number.isFinite(live.proto_caps)
  ) {
    const bitPos = PROTOCOL_CAP_BITS[reqCap as keyof typeof PROTOCOL_CAP_BITS];
    const mask = 1n << BigInt(bitPos);
    const capsMask = BigInt(Math.trunc(live.proto_caps));
    if ((capsMask & mask) === 0n) {
      return {
        supported: false,
        hint: t("protocol.requires_capability", { capability: reqCap }, overlay),
      };
    }
  }
  return { supported: true };
}

/**
 * Single canonical trait-driven capability gate.
 * Never hides or rejects items when `caps` or an individual trait is `undefined` (unknown).
 */
export function isCatalogItemSupported(
  item: { capability?: string },
  caps?: DeviceCapabilities,
): boolean {
  const cap = item.capability;
  if (!cap || cap === "always" || !caps) return true;
  switch (cap) {
    case "round":
      return caps.is_round !== false;
    case "imu":
      return caps.has_imu !== false;
    case "no_imu":
      return caps.has_imu !== true;
    case "battery":
      return caps.has_battery !== false;
    case "beacon_battery":
      return caps.has_ble_beacon !== false && caps.has_battery !== false;
    case "hw_jpeg":
      return caps.hw_jpeg === true;
    default:
      return true;
  }
}

export type TokenListKey =
  | "area_categories"
  | "home_categories"
  | "tools_items"
  | "games_items"
  | "activity_sources";

export interface TokenListOps {
  getEnabled(): string[];
  toggle(token: string, forceEnabled?: boolean): void;
  move(token: string, delta: -1 | 1): void;
  reorder(fromEnabledIndex: number, toEnabledIndex: number): void;
}

export const STRING_LIST_KEYS = [
  "calendar_entities",
  "camera_entities",
  "remotes_list",
  "alarm_entities",
  "thermostat_entities",
  "lock_entities",
  "garage_entities",
  "vacuum_entities",
  "broadcast_speakers",
  "broadcast_phrases",
  "doorbell_reply_phrases",
] as const;

export type StringListKey = (typeof STRING_LIST_KEYS)[number];

export const STRING_LIST_MAX_ITEMS: Readonly<Record<StringListKey, number>> = {
  camera_entities: STUDIO_LIMITS.system_cameras_max,
  remotes_list: STUDIO_LIMITS.system_remotes_max,
  calendar_entities: PROTOCOL_LIMITS.calendar_sources_max_records,
  alarm_entities: PROTOCOL_LIMITS.alarms_panels_max,
  thermostat_entities: PROTOCOL_LIMITS.thermostats_max_records,
  lock_entities: PROTOCOL_LIMITS.locks_max_records,
  garage_entities: PROTOCOL_LIMITS.garages_max_records,
  vacuum_entities: PROTOCOL_LIMITS.vacuums_max_records,
  broadcast_speakers: STUDIO_LIMITS.broadcast_speakers_max,
  broadcast_phrases: PROTOCOL_LIMITS.broadcast_phrases_max_records,
  doorbell_reply_phrases: PROTOCOL_LIMITS.doorbell_reply_phrases_max_records,
};

export function isStringListKey(key: string): key is StringListKey {
  return (
    key === "calendar_entities" ||
    key === "camera_entities" ||
    key === "remotes_list" ||
    key === "alarm_entities" ||
    key === "thermostat_entities" ||
    key === "lock_entities" ||
    key === "garage_entities" ||
    key === "vacuum_entities" ||
    key === "broadcast_speakers" ||
    key === "broadcast_phrases" ||
    key === "doorbell_reply_phrases"
  );
}

export function cleanPersistedStringList(items: readonly unknown[], maxItems: number): string[] {
  const out: string[] = [];
  for (const raw of items) {
    const ent = String(raw || "").trim();
    if (ent && !out.includes(ent)) {
      out.push(ent);
      if (out.length >= maxItems) break;
    }
  }
  return out;
}

export function mergePersistedWithBlankSlots(
  persisted: readonly string[],
  blankCount: number,
  maxItems: number,
  prevUiList?: readonly string[],
): { uiList: string[]; clampedBlankCount: number } {
  const cleaned = cleanPersistedStringList(persisted, maxItems);
  const clampedBlankCount = Math.max(0, Math.min(blankCount, maxItems - cleaned.length));
  if (clampedBlankCount === 0) {
    return { uiList: cleaned, clampedBlankCount: 0 };
  }
  if (prevUiList && prevUiList.some((v) => !String(v || "").trim())) {
    const uiList: string[] = [];
    let cleanIdx = 0;
    let blanksPlaced = 0;
    for (const slot of prevUiList) {
      if (uiList.length >= maxItems) break;
      if (!String(slot || "").trim()) {
        if (blanksPlaced < clampedBlankCount) {
          uiList.push("");
          blanksPlaced += 1;
        }
      } else if (cleanIdx < cleaned.length) {
        const cleanItem = cleaned[cleanIdx];
        if (cleanItem !== undefined) {
          uiList.push(cleanItem);
        }
        cleanIdx += 1;
      }
    }
    while (cleanIdx < cleaned.length && uiList.length < maxItems) {
      const cleanItem = cleaned[cleanIdx];
      if (cleanItem !== undefined) {
        uiList.push(cleanItem);
      }
      cleanIdx += 1;
    }
    while (blanksPlaced < clampedBlankCount && uiList.length < maxItems) {
      uiList.push("");
      blanksPlaced += 1;
    }
    return { uiList, clampedBlankCount: blanksPlaced };
  }
  return {
    uiList: [...cleaned, ...Array<string>(clampedBlankCount).fill("")],
    clampedBlankCount,
  };
}

export interface DevicePendingBucket {
  targetSubentryId: string;
  targetTitle: string;
  patch: Record<string, unknown>;
  previousValues: Record<string, unknown>;
  keySeqs: Record<string, number>;
  domKeyMap: Record<string, string>;
  expectedRev?: number;
  timer: ReturnType<typeof setTimeout> | null;
}

export interface PendingEntityEntry {
  subentryId: string;
  state: string;
  previousValue: string;
  serverState?: string;
  seq: number;
  inFlightCount: number;
  expires: number;
}

export interface PendingDomRevert {
  controlIds: Record<string, string | boolean>;
}

export interface BatchPillState {
  token: string;
  label: string;
  state: "on" | "off" | "mixed";
  staged: boolean;
}

export interface StagedUploadPhoto {
  id: string;
  file: File;
  name: string;
  crop: PhotoCrop;
  objectUrl: string;
  width: number;
  height: number;
}

export interface PhotoUploadModalState {
  open: boolean;
  files: StagedUploadPhoto[];
  activeIndex: number;
  collectionId: string;
  newCollectionOpen: boolean;
  newCollectionName: string;
  creatingCollection: boolean;
  previewAspect: CropPreviewAspect;
  uploading: boolean;
  currentIndex: number;
  totalCount: number;
  currentPercent: number;
  draggingFiles: boolean;
  onComplete: ((uploadedIds: string[]) => void) | null;
  onCancel?: (() => void) | null;
}

export interface PhotoEditModalState {
  open: boolean;
  photoId: string;
  photo: PhotoItem | null;
  name: string;
  crop: PhotoCrop;
  collections: string[];
  previewAspect: CropPreviewAspect;
  busy: boolean;
}

export interface MediaImportModalState {
  open: boolean;
  loading: boolean;
  importing: boolean;
  error: string;
  roots: MediaBrowseRoot[];
  root: string;
  subpath: string;
  parentSubpath: string | null;
  folders: MediaBrowseFolder[];
  images: MediaBrowseImage[];
  selectedPaths: string[];
  collectionId: string;
  useNewFolderCollection: boolean;
  newCollectionName: string;
  deduplicate: boolean;
  page: number;
}

export interface PhotoPickerModalState {
  open: boolean;
  target: PhotoPoolTarget;
  mode: "photos" | "collection";
  collectionId: string;
  selectedIds: string[];
  search: string;
  filterCollection: string;
  busy: boolean;
  loading: boolean;
  error: string;
  page: number;
  total: number;
  totalPages: number;
  items: PhotoItem[];
  counts: Record<string, number>;
  collectionPreviewItems: PhotoItem[];
  collectionPreviewTotal: number;
  groupId: string;
  singleOnly: boolean;
  batchKey: string;
}

export interface ConfirmModalState {
  open: boolean;
  kind: string;
  title: string;
  consequence: string;
  confirmLabel: string;
  cancelLabel: string;
  danger: boolean;
  blastRadiusCount: number | null;
  blastRadiusLabel: string;
  busy: boolean;
  onConfirm: (() => Promise<void> | void) | null;
  onDownloadBackupFirst: (() => Promise<void> | void) | null;
}

export interface OpenConfirmOptions {
  kind?: string;
  title: string;
  consequence: string;
  confirmLabel: string;
  cancelLabel?: string;
  danger?: boolean;
  blastRadiusCount?: number | null;
  blastRadiusLabel?: string;
  onConfirm: () => Promise<void> | void;
  onDownloadBackupFirst?: (() => Promise<void> | void) | null;
}

export function emptyPhotoUploadModalState(): PhotoUploadModalState {
  return {
    open: false,
    files: [],
    activeIndex: 0,
    collectionId: "",
    newCollectionOpen: false,
    newCollectionName: "",
    creatingCollection: false,
    previewAspect: "square",
    uploading: false,
    currentIndex: 0,
    totalCount: 0,
    currentPercent: 0,
    draggingFiles: false,
    onComplete: null,
  };
}

export function emptyPhotoEditModalState(): PhotoEditModalState {
  return {
    open: false,
    photoId: "",
    photo: null,
    name: "",
    crop: { ...DEFAULT_PHOTO_CROP },
    collections: [],
    previewAspect: "square",
    busy: false,
  };
}

export function emptyMediaImportModalState(): MediaImportModalState {
  return {
    open: false,
    loading: false,
    importing: false,
    error: "",
    roots: [],
    root: "",
    subpath: "",
    parentSubpath: null,
    folders: [],
    images: [],
    selectedPaths: [],
    collectionId: "",
    useNewFolderCollection: false,
    newCollectionName: "",
    deduplicate: true,
    page: 1,
  };
}

export function emptyPhotoPickerModalState(): PhotoPickerModalState {
  return {
    open: false,
    target: "wallpaper",
    mode: "photos",
    collectionId: VIRTUAL_COLLECTION_ALL,
    selectedIds: [],
    search: "",
    filterCollection: VIRTUAL_COLLECTION_ALL,
    busy: false,
    loading: false,
    error: "",
    page: 1,
    total: 0,
    totalPages: 1,
    items: [],
    counts: {},
    collectionPreviewItems: [],
    collectionPreviewTotal: 0,
    groupId: "",
    singleOnly: false,
    batchKey: "",
  };
}

export function emptyConfirmModalState(): ConfirmModalState {
  return {
    open: false,
    kind: "",
    title: "",
    consequence: "",
    confirmLabel: "",
    cancelLabel: "",
    danger: true,
    blastRadiusCount: null,
    blastRadiusLabel: "",
    busy: false,
    onConfirm: null,
    onDownloadBackupFirst: null,
  };
}

export interface EntityControllerContract {
  getPref(key: string): DevicePrefItem | undefined;
  getPrefSpec(key: string): DevicePrefSpecItem | undefined;
  getEffectiveSystemPatch(): Record<string, unknown>;
  getEffectiveDevicePatch(subentryId: string): Record<string, unknown>;
  getAllEffectiveDevicePatches(): Map<string, Record<string, unknown>>;
  clearPendingEntityStates(subentryId?: string): void;
  stageDeviceSetting(
    key: string,
    value: unknown,
    controlDomId?: string,
    debounceMs?: number,
  ): void;
  flushDeviceBucket(subentryId: string, opts?: { fromModal?: boolean }): Promise<void>;
  discardDeviceBucket(subentryId: string): void;
  enqueueDeviceTask<T>(subentryId: string, fn: () => Promise<T>): Promise<T>;
  stageSystemSetting<K extends keyof SystemConfig>(
    key: K,
    value: SystemConfig[K],
    controlDomId?: string,
    debounceMs?: number,
  ): void;
  flushSystemSettings(opts?: { fromModal?: boolean }): Promise<void>;
  flushAllPendingSettings(): Promise<void>;
  isDevicePrefManagedByGroup(prefKey: string): string | null;
  requestRestartDevice(restartButton: { entity_id: string; device_command?: string }): void;
  getDockItems(): ShortcutItem[];
  getPinnedItems(): ShortcutItem[];
  getPinnedPageTitles(): Record<string, string>;
  savePinnedPageTitles(nextTitles: Record<string, string>): void;
  savePinnedGridState(nextItems: ShortcutItem[], nextTitles?: Record<string, string>): void;
  duplicatePinnedTile(tileIdx: number): void;
  reorderPinnedPage(fromPage: number, toPage: number): void;
  movePinnedTileToPage(tileIdx: number, targetPage: number): number | null;
  copyPinnedFromDevice(sourceSubentryId: string): Promise<boolean>;
  applyDeviceCustomColor(hex: string, switchAccentColor?: boolean): void;
  clearCameraPreviewCache(): void;
  isDeviceActionPending(action: string): boolean;
  loadPhotosPage(force?: boolean): Promise<void>;
  loadPhotoPickerPage(force?: boolean): Promise<void>;
  resolvePhotoMetaByIds(ids: readonly string[]): Promise<void>;
}

export interface GroupsControllerContract {
  resetBatchDraft(): void;
  updateGroupBaseline(groupId: string, patch: Record<string, unknown>): Promise<void>;
  stageBatchSetting(key: string, value: unknown): void;
}

export interface ToolsControllerContract {
  openConfirm(opts: OpenConfirmOptions): void;
  closeConfirm(): void;
  runConfirmedAction(): Promise<void>;
}

export interface StudioStoreContext {
  readonly host: ReactiveControllerHost & HTMLElement;
  readonly ws: StudioWsClient;
  readonly hass: HomeAssistant | null;
  readonly localeOverlay: Readonly<Record<string, string>> | null;
  readonly entity: EntityControllerContract;
  readonly groups: GroupsControllerContract;
  readonly tools: ToolsControllerContract;

  currentScope: StudioScope;
  currentViewId: StudioViewId;
  activeSubentryId: string;
  activeSiteId: string;
  readonly scopeContext: ScopeContext;
  readonly session: StudioSessionInfo | null;
  deviceSelected: boolean;
  deviceLoading: boolean;

  state: StudioStatePayload | null;
  loading: boolean;
  loadError: string;
  studioRevMismatch: boolean;

  toastMessage: string;
  toastIsError: boolean;
  toastBypassModal: boolean;
  toastSeq: number;
  modalError: string;
  politeAnnouncement: string;
  assertiveAnnouncement: string;
  readonly pageSubtitle: string;
  readonly hasDeviceSecurityPin: boolean;
  readonly hasSystemSecurityPin: boolean;
  readonly hasConfiguredSecurityPin: boolean;
  readonly hasOpenModal: boolean;
  readonly pendingCommands: Set<string>;
  fieldErrors: Record<string, string>;
  otherAreasPresenceOpen: boolean;
  pinnedSelectedIndex: number | null;
  pinnedExtraPagesBeforeShortcutModal: number | null;
  mediaImportProgress: { done: number; total: number } | null;
  liveClockNowMs: number;
  selectedBackupFile: File | null;

  deviceSortField: "title" | "model" | "area" | "group" | "status";
  deviceSortAsc: boolean;
  deviceCategoryFilter: string;
  discoveredBleSearch: string;
  discoveredBleKindFilter: "all" | "tracker" | "named";
  discoveredBleSort: "name" | "rssi" | "area";
  discoveredBlePaused: boolean;
  discoveredBleFrozenSnapshot: DiscoveredBleCandidate[] | null;
  discoveredIgnoredOpen: boolean;
  readonly discoveredBlePersonDrafts: Map<string, string>;
  readonly discoveredLatterGroupDrafts: Map<string, string>;
  readonly discoveredLatterPersonDrafts: Map<string, string>;
  readonly discoveredBleSeenCache: Map<
    string,
    { candidate: DiscoveredBleCandidate; lastSeenMs: number }
  >;

  devicePinDraft: string;
  systemPinDraft: string;
  showDevicePin: boolean;
  showSystemPin: boolean;
  pinBusy: boolean;
  worldClockNewLabel: string;
  worldClockNewZone: string;
  worldClockRowKeys: string[];
  worldClockRowSeq: number;
  overviewAlarmsOpen: boolean;

  activeCameraPreviewEntity: string;
  cameraPreviewUrl: string;
  photosFilterCollection: string;
  photosSearch: string;
  photosPage: number;
  photosPageData: PhotoLibraryPageResult | null;
  photosPageLoading: boolean;
  photosPageError: string;
  photosPageQueryKey: string;
  readonly photoKnownMetaCache: Map<string, PhotoItem>;
  photosSelectMode: boolean;
  readonly photosSelectedIds: Set<string>;
  photosNewCollectionOpen: boolean;
  photosNewCollectionName: string;
  photosRenamingCollectionId: string;
  photosRenamingCollectionName: string;
  photosBulkTargetCollectionId: string;

  newGroupFormOpen: boolean;
  newGroupName: string;
  newGroupDesc: string;
  newGroupSourceSubentryId: string;
  newGroupIncludeDisplay: boolean;
  newGroupIncludeInterface: boolean;
  readonly openGroupIds: Set<string>;
  readonly groupCopySourceDrafts: Map<string, string>;
  batchTargetFilter: string;
  batchCategoryFilter: string;
  batchCopySourceSubentryId: string;
  readonly openBatchCategories: Set<string>;
  readonly batchDraft: Map<string, unknown>;

  bleSurveySubentryId: string;
  bleCalibrateAreaId: string;
  bleCalibrateHandoffActive: boolean;
  bleLiveStreamActive: boolean;
  readonly bleSurveyFrozen: Map<
    string,
    { rows: BleSurveyRow[]; packetsSeen: number; activeAreaName: string }
  >;
  readonly openProxyTrims: Set<string>;
  advancedBleOpen: boolean;
  readonly openFusionAreas: Set<string>;

  announceMode: "notify" | "broadcast";
  announceTarget: string;
  announceTitle: string;
  announceMessage: string;
  announcePriority: "normal" | "warning" | "critical";
  announceIncludeCamera: boolean;
  doorbellTestSubentryId: string;
  doorbellTestReply: string;
  backupExportScope: string;
  backupRestoreSubentryId: string;
  logsOpen: boolean;
  logFilter: string;
  selectedPinnedAreaId: string;
  pendingPinnedAreaEntityId: string;

  confirmModal: ConfirmModalState;
  resetModal: {
    open: boolean;
    deviceSettings: boolean;
    latterOptions: boolean;
    busy: boolean;
  };
  addBleModal: {
    open: boolean;
    candidateAddr: string;
    name: string;
    address: string;
    assignedPerson: string;
    bleCategory: string;
    busy: boolean;
  };
  colorWheelModal: {
    open: boolean;
    targetScope: StudioScope;
    targetSubentryId: string;
    hex: string;
    name: string;
    busy: boolean;
    painted: boolean;
  };
  saveGroupModal: {
    open: boolean;
    subentryId: string;
    name: string;
    description: string;
    includeDisplay: boolean;
    includeInterface: boolean;
    busy: boolean;
  };
  shortcutModal: {
    open: boolean;
    listKey: "dock_items" | "pinned_items";
    editIndex: number | null;
    kind: "route" | "entity" | "page";
    routeTarget: string;
    pageTarget: number;
    entityDomainFilter: string;
    entityTarget: string;
    action: string;
    label: string;
    icon: string;
    iconSearch: string;
    iconStyleFilter: MdiIconStyleFilter;
    badgeStyle: ShortcutBadgeStyle;
    accent: ShortcutAccent;
    confirm: boolean;
    tilePage: number;
    tileCol: number | null;
    tileRow: number | null;
    tileColSpan: number;
    tileRowSpan: number;
  };
  appConfigModal: { open: boolean; app: ConfigurableAppId | null };
  pinnedActivePage: number;
  pinnedExtraPages: number;
  pinnedCopySourceSubentryId: string;
  cameraConfigModal: {
    open: boolean;
    cameraId: string;
    label: string;
    showListen: boolean;
    showTalk: boolean;
    showReply: boolean;
    unlockEntity: string;
  };
  photoUploadModal: PhotoUploadModalState;
  photoEditModal: PhotoEditModalState;
  mediaImportModal: MediaImportModalState;
  photoPickerModal: PhotoPickerModalState;
  returnToPinnedModal: boolean;

  pendingScrollCardId: string;
  readonly handoffTargetIds: Set<string>;
  pendingDomRevert: PendingDomRevert | null;
  pendingSystemPatch: Record<string, unknown>;
  pendingSystemPrevious: Record<string, unknown>;
  systemSaveTimer: ReturnType<typeof setTimeout> | null;
  readonly pendingBlankListSlots: Record<StringListKey, number>;
  readonly pendingDeviceBuckets: Map<string, DevicePendingBucket>;
  readonly pendingEntityStates: Map<string, PendingEntityEntry>;

  t(key: StudioTranslationKey, vars?: Readonly<Record<string, string | number>>): string;
  tPrefLabel(key: string, fallback?: string): string;
  tPrefOption(prefKey: string, opt: string): string;
  can(perm: StudioPermission): boolean;
  setSiteScope(siteId: string): void;
  subscribeBleSurveyDelta(listener: (delta: BleSurveyDeltaEvent) => void): () => void;
  openConfirm(opts: OpenConfirmOptions): void;
  closeConfirm(): void;
  runConfirmedAction(): Promise<void>;
  getKnownDeviceConfigRev(subentryId: string): number;
  recordKnownDeviceConfigRev(subentryId: string, rev: number): void;
  pruneKnownDeviceConfigRevs(validIds: ReadonlySet<string>): void;
  syncLiveClockTimer(): void;
  syncDiscoveredBlePollTimer(): void;
  subscribe(listener: () => void): () => void;
  notifySubscribers(): void;
  registerTransientTimer(key: string, cancel: () => void): void;
  cancelTransientTimer(key: string): void;
  clearTransientTimers(): void;
  mergeDomRevert(controlIds: Record<string, string | boolean>): void;
  isHandoffTarget(targetId: string): boolean;
  clearHandoffTargets(): void;
  applySectionHandoff(scrollId?: string, highlightIds?: readonly string[]): void;
  handleStudioRevMismatch(): void;
  announcePolite(message: string): void;
  recordPoliteAnnouncementSilent(message: string): string;
  announceAssertive(message: string): void;
  showToast(
    message: string,
    isError?: boolean,
    durationMs?: number,
    opts?: { targetModal?: boolean },
  ): void;
  showSavedToast(): void;
  dismissToast(): void;
  pauseToastTimer(): void;
  resumeToastTimer(): void;
  isCommandPending(key: string): boolean;
  runGuardedCommand<T>(key: string, fn: () => Promise<T>): Promise<T | undefined>;
  setFieldError(id: string, msg: string): void;
  clearFieldError(id?: string): void;
  isDevicePrefManagedByGroup(prefKey: string): string | null;
  shouldIncludeLogs(): boolean;
  deviceHasView(viewId: DeviceViewId): boolean;
  onActiveDeviceChanged(
    prevId: string,
    nextId: string,
    options?: { discardPrevPending?: boolean },
  ): void;
  redirectInvalidDeviceRoute(invalidId?: string): void;
  syncUrl(replace?: boolean): void;
  openDevicesLanding(): void;
  openDiscoveredDevices(cardId?: string): void;
  switchView(viewId: StudioViewId): void;
  openSystemSection(
    viewId: SystemViewId,
    cardId?: string,
    highlightIds?: readonly string[],
  ): void;
  openDeviceSection(
    viewId: Exclude<DeviceViewId, "select_device_prompt" | "discovered_devices">,
    cardId?: string,
    highlightIds?: readonly string[],
  ): void;
  switchSystemDevice(nextSubentryId: string, targetView?: DeviceViewId): Promise<void>;
  switchToSiblingDevice(nextSubentryId: string): Promise<void>;
  teardownSubscription(): void;
  desiredSubscriptionKey(): string;
  ensureSubscription(forceResubscribe?: boolean): Promise<void>;
  refreshState(options?: { includeLogs?: boolean }): Promise<void>;
  refreshPartialSections(
    sections: readonly string[],
    opts?: { notifyError?: boolean },
  ): Promise<void>;
  refreshLogsOnly(): Promise<void>;
  patchState(mutator: (prev: StudioStatePayload) => StudioStatePayload): void;
  applyBleSurveyDelta(delta: BleSurveyDeltaEvent): void;
  ingestPayload(incoming: StudioStatePayload, logsWereRequested: boolean): void;
  evictAdoptedBleCandidate(targetAddress: string): void;
  ensureDefaultSurveyDevice(): void;
  ensureDefaultDoorbellTester(): void;
  ensureValidBatchTargetFilter(): void;
}

export const studioStoreContext = createContext<StudioStoreContext>("latter-studio-store");
