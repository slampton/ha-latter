/**
 * `store.entity` Controller (`EntityController`, `D-062`, `D-064`, `D-065`):
 * - Delegates serialized System & per-Device settings persistence to `SettingsSaveController`
 * - Optimistic ESPHome entity actions, unified `tokenListOps`, shortcuts, photos, & 600 s camera signing
 */

import {
  formatWsError,
  isConflictError,
  isStudioRevMismatchError,
} from "../api/ws-client.js";
import {
  ALLOWED_DEVICE_ACTIONS,
  DEVICE_PREF_SPECS_MAP,
  type DevicePrefSpecItem,
  GROUP_DISPLAY_NON_PREF_KEYS,
  GROUP_DRIFT_EXEMPT_KEYS,
  GROUP_INTERFACE_NON_PREF_KEYS,
  MAX_DOCK_ITEMS,
  NATIVE_DOCK_APP_TOKENS,
  STUDIO_LIMITS,
} from "../constants.js";
import type {
  ConfigurableAppId,
  CustomColor,
  DeviceCapabilities,
  DevicePrefItem,
  EspHomeEntityItem,
  EspHomeSectionId,
  PhotoItem,
  PhotoPoolMode,
  PhotoPoolTarget,
  ShortcutItem,
  StudioStatePayload,
  SystemConfig,
} from "../types.js";
import { isValidHexColor } from "../utils/format.js";
import { normalizePinnedPageTitles } from "../utils/tile-grid.js";
import {
  isCatalogItemSupported,
  overlayPendingEntityStates,
  patchEntityItemState,
} from "./group-overlay.js";
import {
  addRemoteGroupRowOp,
  addStringListRowOp,
  addVolumeOverrideRowOp,
  getBroadcastSpeakersOp,
  getCarouselCamerasOp,
  getPinnedCameraOp,
  getSystemBroadcastSpeakersOp,
  getSystemCameraEntitiesOp,
  getVisibleCamerasOp,
  removeRemoteGroupRowOp,
  removeStringListRowOp,
  removeVolumeOverrideRowOp,
  reorderBroadcastSpeakersOp,
  reorderCarouselCamerasOp,
  reorderStringListRowsOp,
  reorderVisibleCamerasOp,
  setPinnedCameraOp,
  toggleBroadcastSpeakerOp,
  toggleCarouselCameraOp,
  toggleRemoteInGroupOp,
  toggleVisibleCameraOp,
  updateRemoteGroupFieldOp,
  updateStringListRowOp,
  updateVolumeOverrideRowOp,
} from "./lists-ops.js";
import {
  applyPhotoPickerModalOp,
  browseMediaFolderOp,
  bulkUpdatePhotosOp,
  closeMediaImportModalOp,
  closePhotoEditModalOp,
  closePhotoPickerModalOp,
  closePhotoUploadModalOp,
  createPhotoCollectionOp,
  createUploadCollectionOp,
  deletePhotoOp,
  importSelectedMediaOp,
  loadPhotoPickerPageOp,
  loadPhotosPageOp,
  openMediaImportModalOp,
  openPhotoEditModalOp,
  openPhotoPickerModalOp,
  openPhotoUploadModalOp,
  removeStagedUploadOp,
  renamePhotoCollectionOp,
  requestBulkDeletePhotosOp,
  requestDeletePhotoCollectionOp,
  requestDeletePhotoOp,
  resolvePhotoMetaByIdsOp,
  savePhotoEditModalOp,
  setDevicePhotoPoolOp,
  stageUploadFilesOp,
  uploadAllStagedPhotosOp,
} from "./photo-ops.js";
import { SettingsSaveController } from "./settings-save-controller.js";
import {
  createTokenListOps,
  defaultDockShortcutItems,
  deletePinnedPageOp,
  duplicatePinnedTileOp,
  movePinnedTileToPageOp,
  normalizeShortcutArray,
  openShortcutModalOp,
  reorderPinnedPageOp,
  savePinnedGridStateOp,
  savePinnedPageTitlesOp,
  saveShortcutModalOp,
  TOKEN_LIST_SPECS,
} from "./shortcuts-ops.js";
import type {
  EntityControllerContract,
  StringListKey,
  StudioStoreContext,
  TokenListKey,
  TokenListOps,
} from "./store-types.js";

const ENTITY_OPTIMISTIC_TTL_MS = 8000;
const ALLOWED_DEVICE_ACTION_SET = new Set<string>(ALLOWED_DEVICE_ACTIONS);
const DISPLAY_NON_PREF_KEY_SET = new Set<string>(GROUP_DISPLAY_NON_PREF_KEYS);
const INTERFACE_NON_PREF_KEY_SET = new Set<string>(GROUP_INTERFACE_NON_PREF_KEYS);

interface QueuedEntityAction {
  body: Record<string, unknown>;
  optimisticState: string;
  errorPrefix: string;
  seq: number;
  resolvers: Array<(ok: boolean) => void>;
}

export class EntityController implements EntityControllerContract {
  private readonly store: StudioStoreContext;
  private readonly saves: SettingsSaveController;
  private readonly cameraPreviewCache = new Map<string, { url: string; expiresAtMs: number }>();
  private readonly pendingDeviceActions = new Set<string>();
  private readonly devicePrefsIndex = new WeakMap<
    readonly DevicePrefItem[],
    Map<string, DevicePrefItem>
  >();
  private entityActionSeq = 0;
  private readonly entityLatestSeq = new Map<string, number>();
  private readonly activeEntityKeys = new Map<string, number>();
  private readonly queuedEntityActions = new Map<string, QueuedEntityAction>();

  readonly tokenLists: Readonly<Record<TokenListKey, TokenListOps>>;

  constructor(store: StudioStoreContext) {
    this.store = store;
    this.saves = new SettingsSaveController(store);
    this.tokenLists = {
      area_categories: createTokenListOps(store, TOKEN_LIST_SPECS.area_categories),
      home_categories: createTokenListOps(store, TOKEN_LIST_SPECS.home_categories),
      tools_items: createTokenListOps(store, TOKEN_LIST_SPECS.tools_items),
      games_items: createTokenListOps(store, TOKEN_LIST_SPECS.games_items),
      activity_sources: createTokenListOps(store, TOKEN_LIST_SPECS.activity_sources),
    };
  }

  isCatalogItemSupported(item: { capability?: string }, caps?: DeviceCapabilities): boolean {
    return isCatalogItemSupported(item, caps ?? this.store.state?.capabilities);
  }

  // ---------- Settings Staging & Flushing Delegation ----------

  getEffectiveSystemPatch(): Record<string, unknown> {
    return this.saves.getEffectiveSystemPatch();
  }

  getEffectiveDevicePatch(subentryId: string): Record<string, unknown> {
    return this.saves.getEffectiveDevicePatch(subentryId);
  }

  getAllEffectiveDevicePatches(): Map<string, Record<string, unknown>> {
    return this.saves.getAllEffectiveDevicePatches();
  }

  clearPendingEntityStates(subentryId?: string): void {
    if (!subentryId) {
      for (const queued of this.queuedEntityActions.values()) {
        for (const res of queued.resolvers) res(false);
      }
      this.queuedEntityActions.clear();
      this.activeEntityKeys.clear();
      this.entityLatestSeq.clear();
      this.store.pendingEntityStates.clear();
      return;
    }
    const prefix = `${subentryId}:`;
    for (const key of Array.from(this.store.pendingEntityStates.keys())) {
      if (key.startsWith(prefix)) {
        this.store.pendingEntityStates.delete(key);
      }
    }
    for (const [k, queued] of this.queuedEntityActions.entries()) {
      if (k.startsWith(prefix)) {
        for (const res of queued.resolvers) res(false);
        this.queuedEntityActions.delete(k);
      }
    }
    for (const k of Array.from(this.activeEntityKeys.keys())) {
      if (k.startsWith(prefix)) {
        this.activeEntityKeys.delete(k);
      }
    }
    for (const k of Array.from(this.entityLatestSeq.keys())) {
      if (k.startsWith(prefix)) {
        this.entityLatestSeq.delete(k);
      }
    }
  }

  discardDeviceBucket(subentryId: string): void {
    this.saves.discardDeviceBucket(subentryId);
  }

  enqueueDeviceTask<T>(subentryId: string, fn: () => Promise<T>): Promise<T> {
    return this.saves.enqueueDeviceTask(subentryId, fn);
  }

  stageDeviceSetting(
    key: string,
    value: unknown,
    controlDomId?: string,
    debounceMs?: number,
  ): void {
    this.saves.stageDeviceSetting(key, value, controlDomId, debounceMs);
  }

  flushDeviceBucket(
    targetSubentryId: string,
    opts?: { fromModal?: boolean },
  ): Promise<void> {
    return this.saves.flushDeviceBucket(targetSubentryId, opts);
  }

  stageSystemSetting<K extends keyof SystemConfig>(
    key: K,
    value: SystemConfig[K],
    controlDomId?: string,
    debounceMs?: number,
  ): void {
    this.saves.stageSystemSetting(key, value, controlDomId, debounceMs);
  }

  flushSystemSettings(opts?: { fromModal?: boolean }): Promise<void> {
    return this.saves.flushSystemSettings(opts);
  }

  flushAllPendingSettings(): Promise<void> {
    return this.saves.flushAllPendingSettings();
  }

  isDevicePrefManagedByGroup(prefKey: string): string | null {
    const cleanKey = String(prefKey || "").trim();
    if (!cleanKey || GROUP_DRIFT_EXEMPT_KEYS.has(cleanKey)) return null;
    const grpId = String(this.store.state?.config?.device_group || "custom").trim() || "custom";
    if (grpId === "custom") return null;
    const grp = (this.store.state?.device_groups || []).find((g) => g.id === grpId);
    if (!grp) return null;
    const grpName = grp.name || grp.id;
    const spec = this.getPrefSpec(cleanKey);
    const pref = this.getPref(cleanKey);
    const tier = spec?.group_tier ?? pref?.group_tier ?? null;
    if (tier === "behavior") return grpName;
    if (tier === "display") return grp.include_display ? grpName : null;
    if (tier === "interface") return grp.include_interface ? grpName : null;
    if (DISPLAY_NON_PREF_KEY_SET.has(cleanKey)) return grp.include_display ? grpName : null;
    if (INTERFACE_NON_PREF_KEY_SET.has(cleanKey)) return grp.include_interface ? grpName : null;
    return null;
  }

  requestRestartDevice(restartButton: { entity_id: string; device_command?: string }): void {
    const targetSubentryId = this.store.activeSubentryId;
    if (!targetSubentryId || !restartButton?.entity_id) return;
    const name =
      this.store.pageSubtitle ||
      this.store.state?.title ||
      this.store.t("devices.col_device");
    const toastMsg = this.store.t("sync.restarting_device");
    this.store.openConfirm({
      kind: "restart_device",
      title: this.store.t("confirm.restart_device.title", { name }),
      consequence: this.store.t("confirm.restart_device.body"),
      confirmLabel: this.store.t("confirm.restart_device.confirm"),
      danger: true,
      blastRadiusCount: 1,
      onConfirm: async () => {
        if (this.store.activeSubentryId !== targetSubentryId) return;
        if (restartButton.device_command) {
          await this.runDeviceAction(restartButton.device_command, toastMsg);
        } else {
          await this.espAction(restartButton.entity_id, "press", undefined, toastMsg);
        }
      },
    });
  }

  // ---------- Device Preferences & ESPHome Entity Actions ----------

  getPref(key: string): DevicePrefItem | undefined {
    const prefs = this.store.state?.device_prefs;
    if (!prefs || prefs.length === 0) return undefined;
    let index = this.devicePrefsIndex.get(prefs);
    if (!index) {
      index = new Map<string, DevicePrefItem>();
      for (const p of prefs) {
        index.set(p.key, p);
      }
      this.devicePrefsIndex.set(prefs, index);
    }
    return index.get(key);
  }

  getPrefs(keys?: readonly string[]): DevicePrefItem[] {
    const all = this.store.state?.device_prefs || [];
    if (!keys || keys.length === 0) return all;
    const keySet = new Set(keys);
    return all.filter((p) => keySet.has(p.key));
  }

  getPrefSpec(key: string): DevicePrefSpecItem | undefined {
    return DEVICE_PREF_SPECS_MAP[key];
  }

  getSectionItems(sectionId: EspHomeSectionId): EspHomeEntityItem[] {
    const sec = (this.store.state?.esphome?.sections || []).find((s) => s.id === sectionId);
    return sec?.items || [];
  }

  private currentEntityState(entityId: string): string {
    if (this.store.state?.speaker_volume?.entity_id === entityId) {
      return this.store.state.speaker_volume.state;
    }
    for (const sec of this.store.state?.esphome?.sections || []) {
      for (const it of sec.items || []) {
        if (it.entity_id === entityId) return it.state;
      }
    }
    return "";
  }

  private applyOptimisticEntity(
    targetSubentryId: string,
    entityId: string,
    nextState: string,
    seq: number,
    inFlightCount: number,
  ): string {
    const actionKey = `${targetSubentryId}:${entityId}`;
    const existing = this.store.pendingEntityStates.get(actionKey);
    const confirmedPrev = existing ? existing.previousValue : this.currentEntityState(entityId);
    this.store.pendingEntityStates.set(actionKey, {
      subentryId: targetSubentryId,
      state: nextState,
      previousValue: confirmedPrev,
      seq,
      inFlightCount,
      expires: Date.now() + ENTITY_OPTIMISTIC_TTL_MS,
    });
    if (
      this.store.state &&
      this.store.state.subentry_id === targetSubentryId &&
      (this.store.state.esphome?.sections || this.store.state.speaker_volume)
    ) {
      const nextPayload: StudioStatePayload = { ...this.store.state };
      overlayPendingEntityStates(nextPayload, this.store.pendingEntityStates);
      this.store.state = nextPayload;
      this.store.host.requestUpdate();
    }
    return confirmedPrev;
  }

  private scheduleOptimisticEntityExpiry(): void {
    let earliest = Infinity;
    for (const entry of this.store.pendingEntityStates.values()) {
      if (entry.inFlightCount === 0 && entry.expires < earliest) {
        earliest = entry.expires;
      }
    }
    if (!Number.isFinite(earliest)) {
      this.store.cancelTransientTimer("entity_optimistic_ttl");
      return;
    }
    const delayMs = Math.max(20, earliest - Date.now());
    const timer = setTimeout(() => {
      this.expireStaleOptimisticEntities();
    }, delayMs);
    this.store.registerTransientTimer("entity_optimistic_ttl", () => {
      clearTimeout(timer);
    });
  }

  private expireStaleOptimisticEntities(): void {
    const now = Date.now();
    let curState = this.store.state;
    let changed = false;
    for (const [key, entry] of Array.from(this.store.pendingEntityStates.entries())) {
      if (entry.inFlightCount !== 0 || entry.expires > now) continue;
      this.store.pendingEntityStates.delete(key);
      const restoreVal = entry.serverState ?? entry.previousValue;
      const entityId = key.slice(entry.subentryId.length + 1);
      if (curState && curState.subentry_id === entry.subentryId && entityId) {
        const patched = patchEntityItemState(curState, entityId, restoreVal);
        if (patched !== curState) {
          curState = patched;
          changed = true;
        }
      }
    }
    if (changed && curState) {
      this.store.state = curState;
      this.store.host.requestUpdate();
    }
    this.scheduleOptimisticEntityExpiry();
  }

  private rollbackOptimisticEntity(
    targetSubentryId: string,
    entityId: string,
    confirmedPrev: string,
  ): void {
    this.store.pendingEntityStates.delete(`${targetSubentryId}:${entityId}`);
    const curState = this.store.state;
    if (curState && curState.subentry_id === targetSubentryId) {
      const nextState = patchEntityItemState(curState, entityId, confirmedPrev);
      if (nextState !== curState) {
        this.store.state = nextState;
      }
    }
    this.store.host.requestUpdate();
  }

  async executeEntityAction(
    entityId: string,
    optimisticState: string | undefined,
    body: Record<string, unknown>,
    errorPrefix: string,
  ): Promise<boolean> {
    const targetSubentryId = this.store.activeSubentryId;
    if (!targetSubentryId || !entityId) return false;

    const actionKey = `${targetSubentryId}:${entityId}`;
    if (optimisticState === undefined) {
      if (this.activeEntityKeys.has(actionKey)) return false;
      const seq = ++this.entityActionSeq;
      this.entityLatestSeq.set(actionKey, seq);
      this.activeEntityKeys.set(actionKey, seq);
      try {
        const res = await this.store.ws.runDeviceCommand(
          targetSubentryId,
          "esphome_entity_action",
          {
            entity_id: entityId,
            ...body,
          },
        );
        if (
          res &&
          this.store.host.isConnected !== false &&
          this.entityLatestSeq.get(actionKey) === seq
        ) {
          this.store.ingestPayload(res, false);
        }
        return true;
      } catch (err) {
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return false;
        if (this.store.host.isConnected !== false) {
          this.store.showToast(formatWsError(err, errorPrefix), true);
        }
        return false;
      } finally {
        if (this.activeEntityKeys.get(actionKey) === seq) {
          this.activeEntityKeys.delete(actionKey);
        }
      }
    }

    const seq = ++this.entityActionSeq;
    this.entityLatestSeq.set(actionKey, seq);
    const alreadyActive = this.activeEntityKeys.has(actionKey);
    const confirmedPrev = this.applyOptimisticEntity(
      targetSubentryId,
      entityId,
      optimisticState,
      seq,
      alreadyActive ? 2 : 1,
    );

    if (alreadyActive) {
      const prevQueued = this.queuedEntityActions.get(actionKey);
      const carriedResolvers = prevQueued ? prevQueued.resolvers : [];
      return new Promise<boolean>((resolve) => {
        this.queuedEntityActions.set(actionKey, {
          body: { ...body },
          optimisticState,
          errorPrefix,
          seq,
          resolvers: [...carriedResolvers, resolve],
        });
      });
    }

    this.activeEntityKeys.set(actionKey, seq);
    return new Promise<boolean>((resolve) => {
      const firstAction: QueuedEntityAction = {
        body: { ...body },
        optimisticState,
        errorPrefix,
        seq,
        resolvers: [resolve],
      };
      void this.drainEntityActionQueue(
        actionKey,
        targetSubentryId,
        entityId,
        firstAction,
        confirmedPrev,
        seq,
      );
    });
  }

  private async drainEntityActionQueue(
    actionKey: string,
    targetSubentryId: string,
    entityId: string,
    initialAction: QueuedEntityAction,
    confirmedPrev: string,
    drainToken: number,
  ): Promise<void> {
    let current = initialAction;
    let lastConfirmedValue = confirmedPrev;
    try {
      while (true) {
        const liveBefore = this.store.pendingEntityStates.get(actionKey);
        if (liveBefore) {
          liveBefore.inFlightCount = this.queuedEntityActions.has(actionKey) ? 2 : 1;
        }
        try {
          const res = await this.store.ws.runDeviceCommand(
            targetSubentryId,
            "esphome_entity_action",
            {
              entity_id: entityId,
              ...current.body,
            },
          );
          if (this.activeEntityKeys.get(actionKey) !== drainToken) {
            for (const r of current.resolvers) r(false);
            break;
          }
          lastConfirmedValue = current.optimisticState;
          const curPendingAfter = this.store.pendingEntityStates.get(actionKey);
          if (curPendingAfter) {
            curPendingAfter.previousValue = lastConfirmedValue;
          }
          const nextQueued = this.queuedEntityActions.get(actionKey);
          if (nextQueued) {
            this.queuedEntityActions.delete(actionKey);
            if (res && this.store.host.isConnected !== false) {
              this.store.ingestPayload(res, false);
            }
            for (const r of current.resolvers) r(true);
            current = nextQueued;
            continue;
          }
          if (curPendingAfter && curPendingAfter.seq === current.seq) {
            curPendingAfter.inFlightCount = 0;
            curPendingAfter.expires = Date.now() + ENTITY_OPTIMISTIC_TTL_MS;
          }
          if (
            res &&
            this.store.host.isConnected !== false &&
            this.entityLatestSeq.get(actionKey) === current.seq
          ) {
            this.store.ingestPayload(res, false);
          }
          this.scheduleOptimisticEntityExpiry();
          for (const r of current.resolvers) r(true);
          break;
        } catch (err) {
          if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) {
            for (const r of current.resolvers) r(false);
            break;
          }
          if (this.activeEntityKeys.get(actionKey) !== drainToken) {
            for (const r of current.resolvers) r(false);
            break;
          }
          const nextQueued = this.queuedEntityActions.get(actionKey);
          if (nextQueued) {
            this.queuedEntityActions.delete(actionKey);
            for (const r of current.resolvers) r(false);
            current = nextQueued;
            continue;
          }
          if (this.entityLatestSeq.get(actionKey) === current.seq) {
            const curPending = this.store.pendingEntityStates.get(actionKey);
            const revertTo = curPending ? curPending.previousValue : lastConfirmedValue;
            if (this.store.host.isConnected !== false) {
              this.rollbackOptimisticEntity(targetSubentryId, entityId, revertTo);
              this.store.showToast(formatWsError(err, current.errorPrefix), true);
            } else {
              this.store.pendingEntityStates.delete(actionKey);
            }
          }
          for (const r of current.resolvers) r(false);
          break;
        }
      }
    } finally {
      if (this.activeEntityKeys.get(actionKey) === drainToken) {
        this.activeEntityKeys.delete(actionKey);
      }
    }
  }

  async espAction(
    entityId: string,
    action: string,
    optimisticState?: string,
    toastMessage?: string,
  ): Promise<boolean> {
    const ok = await this.executeEntityAction(
      entityId,
      optimisticState,
      { action },
      "Device action failed",
    );
    if (ok) {
      if (toastMessage) {
        this.store.showToast(toastMessage);
      } else if (optimisticState !== undefined) {
        this.store.showSavedToast();
      }
    }
    return ok;
  }

  async espSelect(entityId: string, option: string): Promise<void> {
    if (await this.executeEntityAction(entityId, option, { option }, "Could not update option")) {
      this.store.showSavedToast();
    }
  }

  async espNumber(entityId: string, level: number): Promise<void> {
    if (!Number.isFinite(level)) return;
    if (
      await this.executeEntityAction(
        entityId,
        String(level),
        { level },
        "Could not update level",
      )
    ) {
      this.store.showSavedToast();
    }
  }

  isDeviceActionPending(action: string): boolean {
    const targetSubentryId = this.store.activeSubentryId;
    const cleanAction = String(action || "").trim().toLowerCase();
    if (!targetSubentryId || !cleanAction) return false;
    return this.pendingDeviceActions.has(`${targetSubentryId}:${cleanAction}`);
  }

  async runDeviceAction(action: string, toastMessage?: string): Promise<boolean> {
    const targetSubentryId = this.store.activeSubentryId;
    const cleanAction = String(action || "").trim().toLowerCase();
    if (!targetSubentryId || !cleanAction) return false;
    if (!ALLOWED_DEVICE_ACTION_SET.has(cleanAction)) {
      this.store.showToast(
        this.store.t("dev_actions.unsupported_action", { action: cleanAction }),
        true,
      );
      return false;
    }
    const pendingKey = `${targetSubentryId}:${cleanAction}`;
    if (this.pendingDeviceActions.has(pendingKey)) return false;
    this.pendingDeviceActions.add(pendingKey);
    this.store.host.requestUpdate();
    try {
      const res = await this.store.ws.runDeviceCommand(targetSubentryId, "device_action", {
        action: cleanAction,
      });
      if (res && this.store.activeSubentryId === targetSubentryId) {
        this.store.ingestPayload(res, false);
      }
      if (toastMessage) {
        this.store.showToast(toastMessage);
      }
      return true;
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return false;
      this.store.showToast(formatWsError(err, this.store.t("dev_actions.action_failed")), true);
      return false;
    } finally {
      this.pendingDeviceActions.delete(pendingKey);
      this.store.host.requestUpdate();
    }
  }

  async triggerHeaderFirmwareUpdate(): Promise<void> {
    const updEntity = this.store.state?.live?.fw_update_entity || "";
    if (!updEntity) return;
    if (await this.espAction(updEntity, "install")) {
      this.store.showToast(this.store.t("dev_actions.firmware_update_started"));
    }
  }

  // ---------- Token Lists ----------

  getEnabledAreaCategories(): string[] {
    return this.tokenLists.area_categories.getEnabled();
  }
  toggleAreaCategoryToken(token: string, forceEnabled?: boolean): void {
    this.tokenLists.area_categories.toggle(token, forceEnabled);
  }
  moveAreaCategoryToken(token: string, delta: -1 | 1): void {
    this.tokenLists.area_categories.move(token, delta);
  }
  reorderAreaCategories(fromIndex: number, toIndex: number): void {
    this.tokenLists.area_categories.reorder(fromIndex, toIndex);
  }

  private stageAreaPinnedEntitiesMap(areaId: string, nextList: string[]): void {
    const cleanArea = String(areaId || "").trim();
    if (!cleanArea) return;
    const cur = this.store.state?.system_config?.area_pinned_entities || {};
    const next: Record<string, string[]> = {};
    for (const [k, v] of Object.entries(cur)) {
      if (Array.isArray(v) && v.length > 0) {
        next[k] = [...v];
      }
    }
    const deduped = Array.from(new Set(nextList.map((e) => String(e || "").trim()).filter(Boolean))).slice(
      0,
      STUDIO_LIMITS.area_pinned_entities_max,
    );
    if (deduped.length > 0) {
      next[cleanArea] = deduped;
    } else {
      delete next[cleanArea];
    }
    this.stageSystemSetting("area_pinned_entities", next);
  }

  addAreaPinnedEntity(areaId: string, entityId: string): void {
    const eid = String(entityId || "").trim();
    if (!areaId || !eid) return;
    const cur = this.store.state?.system_config?.area_pinned_entities?.[areaId] || [];
    if (cur.includes(eid) || cur.length >= STUDIO_LIMITS.area_pinned_entities_max) return;
    this.store.pendingPinnedAreaEntityId = "";
    this.stageAreaPinnedEntitiesMap(areaId, [...cur, eid]);
  }

  removeAreaPinnedEntity(areaId: string, idx: number): void {
    const cur = this.store.state?.system_config?.area_pinned_entities?.[areaId] || [];
    if (idx < 0 || idx >= cur.length) return;
    const next = cur.filter((_, i) => i !== idx);
    this.stageAreaPinnedEntitiesMap(areaId, next);
  }

  reorderAreaPinnedEntities(areaId: string, fromIdx: number, toIdx: number): void {
    const cur = this.store.state?.system_config?.area_pinned_entities?.[areaId] || [];
    if (fromIdx < 0 || toIdx < 0 || fromIdx >= cur.length || toIdx >= cur.length || fromIdx === toIdx) {
      return;
    }
    const next = [...cur];
    const [moved] = next.splice(fromIdx, 1);
    if (moved === undefined) return;
    next.splice(toIdx, 0, moved);
    this.stageAreaPinnedEntitiesMap(areaId, next);
  }

  getEnabledHomeCategories(): string[] {
    return this.tokenLists.home_categories.getEnabled();
  }
  toggleHomeCategoryToken(token: string, forceEnabled?: boolean): void {
    this.tokenLists.home_categories.toggle(token, forceEnabled);
  }
  moveHomeCategoryToken(token: string, delta: -1 | 1): void {
    this.tokenLists.home_categories.move(token, delta);
  }
  reorderHomeCategories(fromIndex: number, toIndex: number): void {
    this.tokenLists.home_categories.reorder(fromIndex, toIndex);
  }

  getEnabledToolsItems(): string[] {
    return this.tokenLists.tools_items.getEnabled();
  }
  toggleToolItemToken(token: string, forceEnabled?: boolean): void {
    this.tokenLists.tools_items.toggle(token, forceEnabled);
  }
  moveToolItemToken(token: string, delta: -1 | 1): void {
    this.tokenLists.tools_items.move(token, delta);
  }
  reorderToolsItems(fromIndex: number, toIndex: number): void {
    this.tokenLists.tools_items.reorder(fromIndex, toIndex);
  }

  getEnabledGamesItems(): string[] {
    return this.tokenLists.games_items.getEnabled();
  }
  toggleGameItemToken(token: string, forceEnabled?: boolean): void {
    this.tokenLists.games_items.toggle(token, forceEnabled);
  }
  moveGameItemToken(token: string, delta: -1 | 1): void {
    this.tokenLists.games_items.move(token, delta);
  }
  reorderGamesItems(fromIndex: number, toIndex: number): void {
    this.tokenLists.games_items.reorder(fromIndex, toIndex);
  }

  getEnabledActivitySources(): string[] {
    return this.tokenLists.activity_sources.getEnabled();
  }
  toggleActivitySource(sourceId: string, forceEnabled?: boolean): void {
    this.tokenLists.activity_sources.toggle(sourceId, forceEnabled);
  }
  reorderActivitySources(fromIndex: number, toIndex: number): void {
    this.tokenLists.activity_sources.reorder(fromIndex, toIndex);
  }

  // ---------- Per-Device Broadcast Speakers & Cameras ----------

  getSystemBroadcastSpeakers(): string[] {
    return getSystemBroadcastSpeakersOp(this.store);
  }
  getBroadcastSpeakers(): string[] {
    return getBroadcastSpeakersOp(this.store);
  }
  toggleBroadcastSpeaker(entityId: string, forceEnabled?: boolean): void {
    toggleBroadcastSpeakerOp(this.store, entityId, forceEnabled);
  }
  reorderBroadcastSpeakers(fromIndex: number, toIndex: number): void {
    reorderBroadcastSpeakersOp(this.store, fromIndex, toIndex);
  }

  getSystemCameraEntities(): string[] {
    return getSystemCameraEntitiesOp(this.store);
  }
  getVisibleCameras(): string[] {
    return getVisibleCamerasOp(this.store);
  }
  toggleVisibleCamera(entityId: string, forceEnabled?: boolean): void {
    toggleVisibleCameraOp(this.store, entityId, forceEnabled);
  }
  reorderVisibleCameras(fromIndex: number, toIndex: number): void {
    reorderVisibleCamerasOp(this.store, fromIndex, toIndex);
  }

  getCarouselCameras(): string[] {
    return getCarouselCamerasOp(this.store);
  }
  toggleCarouselCamera(entityId: string, forceEnabled?: boolean): void {
    toggleCarouselCameraOp(this.store, entityId, forceEnabled);
  }
  reorderCarouselCameras(fromIndex: number, toIndex: number): void {
    reorderCarouselCamerasOp(this.store, fromIndex, toIndex);
  }
  getPinnedCamera(): string {
    return getPinnedCameraOp(this.store);
  }
  setPinnedCamera(entityId: string): void {
    setPinnedCameraOp(this.store, entityId);
  }

  // ---------- Shortcuts & App Config Modal ----------

  getDockItems(): ShortcutItem[] {
    const raw = this.store.state?.config?.dock_items;
    return raw === undefined || raw === null
      ? defaultDockShortcutItems()
      : normalizeShortcutArray(raw, true);
  }

  getPinnedItems(): ShortcutItem[] {
    const raw = this.store.state?.config?.pinned_items;
    return raw === undefined || raw === null ? [] : normalizeShortcutArray(raw, false);
  }

  getPinnedPageTitles(): Record<string, string> {
    return normalizePinnedPageTitles(this.store.state?.config?.pinned_page_titles);
  }

  savePinnedPageTitles(nextTitles: Record<string, string>): void {
    savePinnedPageTitlesOp(this.store, nextTitles);
  }

  savePinnedGridState(nextItems: ShortcutItem[], nextTitles?: Record<string, string>): void {
    savePinnedGridStateOp(this.store, nextItems, nextTitles);
  }

  deletePinnedPage(pageIdx: number): void {
    deletePinnedPageOp(this.store, pageIdx);
  }

  duplicatePinnedTile(tileIdx: number): void {
    duplicatePinnedTileOp(this.store, tileIdx);
  }

  reorderPinnedPage(fromPage: number, toPage: number): void {
    reorderPinnedPageOp(this.store, fromPage, toPage);
  }

  movePinnedTileToPage(tileIdx: number, targetPage: number): number | null {
    return movePinnedTileToPageOp(this.store, tileIdx, targetPage);
  }

  async copyPinnedFromDevice(sourceSubentryId: string): Promise<boolean> {
    const targetSubentryId = this.store.activeSubentryId;
    const cleanSource = String(sourceSubentryId || "").trim();
    if (!targetSubentryId || !cleanSource || cleanSource === targetSubentryId) {
      return false;
    }
    const sourceTitle =
      this.store.state?.system_devices?.find((d) => d.subentry_id === cleanSource)?.title ||
      cleanSource;
    await this.flushDeviceBucket(targetSubentryId);
    const expectedRev = this.store.getKnownDeviceConfigRev(targetSubentryId);
    try {
      const res = await this.store.ws.runDeviceCommand(
        targetSubentryId,
        "copy_pinned_from_device",
        {
          source_subentry_id: cleanSource,
          ...(expectedRev > 0 ? { expected_config_rev: expectedRev } : {}),
        },
      );
      if (this.store.host.isConnected === false) return true;
      if (this.store.activeSubentryId === targetSubentryId) {
        this.store.pinnedActivePage = 0;
        this.store.pinnedExtraPages = 0;
        this.store.pinnedSelectedIndex = null;
        if (res) {
          this.store.ingestPayload(res, false);
        }
      }
      const msg = this.store.t("dialogs.pinned_copied_status", { device: sourceTitle });
      this.store.announcePolite(msg);
      this.store.showToast(msg);
      return true;
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return false;
      if (isConflictError(err)) {
        await this.store.refreshState();
        this.store.showToast(this.store.t("sync.conflict_reloaded"), true);
        return false;
      }
      this.store.showToast(formatWsError(err, this.store.t("dialogs.pinned_copy_failed")), true);
      return false;
    }
  }

  moveShortcutItem(listKey: "dock_items" | "pinned_items", idx: number, delta: -1 | 1): void {
    this.reorderShortcutItems(listKey, idx, idx + delta);
  }

  reorderShortcutItems(
    listKey: "dock_items" | "pinned_items",
    fromIndex: number,
    toIndex: number,
  ): void {
    const current = listKey === "dock_items" ? this.getDockItems() : this.getPinnedItems();
    if (
      fromIndex < 0 ||
      toIndex < 0 ||
      fromIndex >= current.length ||
      toIndex >= current.length ||
      fromIndex === toIndex
    ) {
      return;
    }
    const next = current.map((it) => ({ ...it }));
    const [moved] = next.splice(fromIndex, 1);
    if (!moved) return;
    next.splice(toIndex, 0, moved);
    this.stageDeviceSetting(listKey, next);
  }

  removeShortcutItem(listKey: "dock_items" | "pinned_items", idx: number): void {
    const current = listKey === "dock_items" ? this.getDockItems() : this.getPinnedItems();
    if (idx < 0 || idx >= current.length) return;
    const next = current.filter((_, i) => i !== idx).map((it) => ({ ...it }));
    this.stageDeviceSetting(listKey, next);
  }

  resetDockItemsToDefault(): void {
    this.stageDeviceSetting("dock_items", defaultDockShortcutItems());
    this.store.showToast(this.store.t("dev_interface.dock_restored"));
  }

  requestResetDockItems(): void {
    const targetSubentryId = this.store.activeSubentryId;
    if (!targetSubentryId) return;
    this.store.openConfirm({
      kind: "reset_dock",
      title: this.store.t("confirm.reset_dock.title"),
      consequence: this.store.t("confirm.reset_dock.body"),
      confirmLabel: this.store.t("confirm.reset_dock.confirm"),
      danger: true,
      blastRadiusCount: 1,
      onConfirm: () => {
        if (this.store.activeSubentryId !== targetSubentryId) return;
        this.resetDockItemsToDefault();
      },
    });
  }

  toggleNativeDockApp(routeToken: string, enabled: boolean): void {
    const target = String(routeToken || "").trim().toLowerCase();
    if (!NATIVE_DOCK_APP_TOKENS.includes(target)) return;
    const current = this.getDockItems().map((it) => ({ ...it }));
    if (!enabled) {
      const next = current.filter((it) => !(it.kind === "route" && it.target === target));
      this.stageDeviceSetting("dock_items", next);
      return;
    }
    if (current.some((it) => it.kind === "route" && it.target === target)) {
      return;
    }
    if (current.length >= MAX_DOCK_ITEMS) {
      this.store.showToast(
        this.store.t("dev_interface.dock_max_shortcuts", { max: MAX_DOCK_ITEMS }),
        true,
      );
      return;
    }
    current.push({
      kind: "route",
      target,
      action: "",
      label: "",
      icon: "",
      confirm: false,
      badge_style: "",
      accent: "",
    });
    this.stageDeviceSetting("dock_items", current);
  }

  openAppConfigModal(app: ConfigurableAppId): void {
    this.store.modalError = "";
    this.store.returnToPinnedModal = false;
    if (this.store.shortcutModal.open) {
      this.store.shortcutModal = { ...this.store.shortcutModal, open: false };
    }
    if (app === "pinned") {
      this.store.pinnedActivePage = 0;
      this.store.pinnedExtraPages = 0;
      this.store.pinnedSelectedIndex = null;
    }
    this.store.appConfigModal = { open: true, app };
    this.store.host.requestUpdate();
  }

  closeAppConfigModal(): void {
    this.store.modalError = "";
    this.store.cancelActiveSortableDrag();
    this.store.cancelTransientTimer("pinned_grid_drag");
    this.store.appConfigModal = { open: false, app: null };
    this.store.pinnedExtraPages = 0;
    this.store.pinnedSelectedIndex = null;
    this.store.host.requestUpdate();
  }

  openShortcutModal(
    listKey: "dock_items" | "pinned_items",
    editIndex: number | null = null,
    targetCell: { page: number; col: number; row: number } | null = null,
  ): void {
    openShortcutModalOp(this.store, listKey, editIndex, targetCell);
  }

  closeShortcutModal(): void {
    this.store.modalError = "";
    this.store.cancelTransientTimer("shortcut_icon_search");
    if (this.store.pinnedExtraPagesBeforeShortcutModal !== null) {
      this.store.pinnedExtraPages = this.store.pinnedExtraPagesBeforeShortcutModal;
      this.store.pinnedExtraPagesBeforeShortcutModal = null;
    }
    const reopenPinned = this.store.returnToPinnedModal;
    this.store.returnToPinnedModal = false;
    this.store.shortcutModal = { ...this.store.shortcutModal, open: false };
    if (reopenPinned) {
      this.store.appConfigModal = { open: true, app: "pinned" };
    }
    this.store.host.requestUpdate();
  }

  saveShortcutModal(): void {
    saveShortcutModalOp(this.store);
  }

  // ---------- Colors, Photo Library, Media Import & Device Photo Pools ----------

  applyDeviceCustomColor(hex: string, switchAccentColor = true): void {
    if (!isValidHexColor(hex)) return;
    this.stageDeviceSetting("device_custom_color", hex.toUpperCase());
    if (switchAccentColor) {
      this.stageDeviceSetting("accent_color", "Custom");
    }
  }

  deleteCustomColor(hex: string): void {
    const target = hex.toUpperCase();
    const next: CustomColor[] = (this.store.state?.system_config?.custom_colors || []).filter(
      (p) => p.hex.toUpperCase() !== target,
    );
    this.stageSystemSetting("custom_colors", next);
  }

  openPhotoUploadModal(options?: {
    defaultCollectionId?: string;
    onComplete?: (uploadedIds: string[]) => void;
  }): void {
    openPhotoUploadModalOp(this.store, options);
  }
  closePhotoUploadModal(): void {
    closePhotoUploadModalOp(this.store);
  }
  stageUploadFiles(fileList: FileList | readonly File[]): void {
    stageUploadFilesOp(this.store, fileList);
  }
  removeStagedUpload(index: number): void {
    removeStagedUploadOp(this.store, index);
  }
  async uploadAllStagedPhotos(): Promise<void> {
    await uploadAllStagedPhotosOp(this.store);
  }
  openPhotoEditModal(photo: PhotoItem): void {
    openPhotoEditModalOp(this.store, photo);
  }
  closePhotoEditModal(): void {
    closePhotoEditModalOp(this.store);
  }
  async savePhotoEditModal(): Promise<void> {
    await savePhotoEditModalOp(this.store);
  }
  async createPhotoCollection(name: string): Promise<string | null> {
    return createPhotoCollectionOp(this.store, name);
  }
  async createUploadCollection(): Promise<string | null> {
    return createUploadCollectionOp(this.store);
  }
  async renamePhotoCollection(collectionId: string, name: string): Promise<void> {
    await renamePhotoCollectionOp(this.store, collectionId, name);
  }
  requestDeletePhotoCollection(collectionId: string, name: string): void {
    requestDeletePhotoCollectionOp(this.store, collectionId, name);
  }
  async deletePhoto(photoId: string): Promise<void> {
    await deletePhotoOp(this.store, photoId);
  }
  requestDeletePhoto(photoId: string, name?: string): void {
    requestDeletePhotoOp(this.store, photoId, name);
  }
  async bulkUpdatePhotos(options: {
    addCollection?: string;
    removeCollection?: string;
    deletePhotos?: boolean;
  }): Promise<void> {
    await bulkUpdatePhotosOp(this.store, options);
  }
  requestBulkDeletePhotos(): void {
    requestBulkDeletePhotosOp(this.store);
  }
  openMediaImportModal(): void {
    openMediaImportModalOp(this.store);
  }
  closeMediaImportModal(): void {
    closeMediaImportModalOp(this.store);
  }
  async browseMediaFolder(root?: string, subpath?: string): Promise<void> {
    await browseMediaFolderOp(this.store, root, subpath);
  }
  async importSelectedMedia(): Promise<void> {
    await importSelectedMediaOp(this.store);
  }
  async loadPhotosPage(force = false): Promise<void> {
    await loadPhotosPageOp(this.store, force);
  }
  async loadPhotoPickerPage(force = false): Promise<void> {
    await loadPhotoPickerPageOp(this.store, force);
  }
  async resolvePhotoMetaByIds(ids: readonly string[]): Promise<void> {
    await resolvePhotoMetaByIdsOp(this.store, ids);
  }
  openPhotoPickerModal(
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
    openPhotoPickerModalOp(this.store, target, options);
  }
  closePhotoPickerModal(): void {
    closePhotoPickerModalOp(this.store);
  }
  async applyPhotoPickerModal(): Promise<void> {
    await applyPhotoPickerModalOp(this.store);
  }
  async setDevicePhotoPool(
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
    return setDevicePhotoPoolOp(this.store, options, toastMessage);
  }

  async setWallpaperRotation(minutes: number): Promise<void> {
    const cfg = this.store.state?.config || {};
    const cleanMins = Math.max(0, Math.round(Number(minutes) || 0));
    const mode = String(cfg.wallpaper_mode || "off") as PhotoPoolMode;
    await setDevicePhotoPoolOp(this.store, {
      target: "wallpaper",
      mode,
      sourceId: String(cfg.wallpaper_source || ""),
      collectionId: String(cfg.wallpaper_collection || ""),
      photoIds: Array.isArray(cfg.wallpaper_favorites) ? cfg.wallpaper_favorites : [],
      cycleMinutes: cleanMins,
    });
  }

  async setScreensaverRotation(minutes: number, shuffle?: boolean): Promise<void> {
    const cfg = this.store.state?.config || {};
    const cleanMins = Math.max(0, Math.round(Number(minutes) || 0));
    const mode = String(cfg.screensaver_photo_mode || "off") as PhotoPoolMode;
    await setDevicePhotoPoolOp(this.store, {
      target: "screensaver",
      mode,
      sourceId: String(cfg.screensaver_photo_source || ""),
      collectionId: String(cfg.screensaver_photo_collection || ""),
      photoIds: Array.isArray(cfg.screensaver_photo_ids) ? cfg.screensaver_photo_ids : [],
      cycleMinutes: cleanMins,
      shuffle: shuffle !== undefined ? shuffle : Boolean(cfg.screensaver_shuffle),
    });
  }

  // ---------- System String Lists, Volume Overrides, Remote Groups & Camera Preview ----------

  updateStringListRow(key: StringListKey, index: number, value: string): void {
    updateStringListRowOp(this.store, key, index, value);
  }
  addStringListRow(key: StringListKey, defaultEntity = "", maxLen?: number): void {
    addStringListRowOp(this.store, key, defaultEntity, maxLen);
  }
  removeStringListRow(key: StringListKey, index: number): void {
    removeStringListRowOp(this.store, key, index);
  }
  moveStringListRow(key: StringListKey, index: number, direction: -1 | 1): void {
    reorderStringListRowsOp(this.store, key, index, index + direction);
  }
  reorderStringListRows(key: StringListKey, fromIndex: number, toIndex: number): void {
    reorderStringListRowsOp(this.store, key, fromIndex, toIndex);
  }

  addVolumeOverrideRow(): void {
    addVolumeOverrideRowOp(this.store);
  }
  updateVolumeOverrideRow(index: number, field: "speaker" | "target", value: string): void {
    updateVolumeOverrideRowOp(this.store, index, field, value);
  }
  removeVolumeOverrideRow(index: number): void {
    removeVolumeOverrideRowOp(this.store, index);
  }

  addRemoteGroupRow(): void {
    addRemoteGroupRowOp(this.store);
  }
  updateRemoteGroupField(groupId: string, field: "name" | "area_id", value: string): void {
    updateRemoteGroupFieldOp(this.store, groupId, field, value);
  }
  toggleRemoteInGroup(groupId: string, remoteEntity: string): void {
    toggleRemoteInGroupOp(this.store, groupId, remoteEntity);
  }
  removeRemoteGroupRow(groupId: string): void {
    removeRemoteGroupRowOp(this.store, groupId);
  }

  clearCameraPreviewCache(): void {
    this.cameraPreviewCache.clear();
  }

  async previewCamera(cameraEntity: string, bustCache = false): Promise<void> {
    const cleanEntity = String(cameraEntity || "").trim();
    if (!cleanEntity) {
      this.closeCameraPreview();
      return;
    }
    const now = Date.now();
    const cached = this.cameraPreviewCache.get(cleanEntity);
    if (!bustCache && cached && cached.expiresAtMs > now) {
      this.store.activeCameraPreviewEntity = cleanEntity;
      this.store.cameraPreviewUrl = cached.url;
      this.store.host.requestUpdate();
      return;
    }
    try {
      const minted = await this.store.ws.mintCameraPreviewUrl(cleanEntity);
      const ttlSec = Math.max(30, Number(minted.expires_in || 600) - 30);
      this.cameraPreviewCache.set(cleanEntity, {
        url: minted.preview_url,
        expiresAtMs: now + ttlSec * 1000,
      });
      const sep = minted.preview_url.includes("?") ? "&" : "?";
      this.store.activeCameraPreviewEntity = cleanEntity;
      this.store.cameraPreviewUrl = bustCache
        ? `${minted.preview_url}${sep}_ts=${now}`
        : minted.preview_url;
      this.store.host.requestUpdate();
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
      this.store.showToast(formatWsError(err, this.store.t("cameras.preview_load_failed")), true);
    }
  }

  closeCameraPreview(): void {
    this.store.activeCameraPreviewEntity = "";
    this.store.cameraPreviewUrl = "";
    this.store.host.requestUpdate();
  }

  async testDoorbellSpeaker(): Promise<void> {
    const cams = (this.store.state?.system_config?.camera_entities || [])
      .map((c) => String(c || "").trim())
      .filter(Boolean);
    const firstCam = cams[0];
    if (!firstCam) {
      this.store.showToast(this.store.t("tools.doorbell_add_camera_first"), true);
      return;
    }
    if (!this.store.doorbellTestSubentryId) {
      this.store.showToast(this.store.t("tools.doorbell_choose_device"), true);
      return;
    }
    const message = this.store.doorbellTestReply.trim() || "Testing Latter doorbell audio.";
    await this.store.runGuardedCommand("test_doorbell_speaker", async () => {
      await this.flushSystemSettings();
      try {
        const res = await this.store.ws.runSystemCommand(
          "test_doorbell_speaker",
          {
            subentry_id: this.store.doorbellTestSubentryId,
            camera_entity: firstCam,
            message,
          },
          this.store.activeSubentryId || null,
        );
        if (res) this.store.ingestPayload(res, false);
        this.store.showToast(this.store.t("tools.doorbell_test_played"));
      } catch (err) {
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
        this.store.showToast(formatWsError(err, this.store.t("tools.doorbell_test_failed")), true);
      }
    });
  }
}
