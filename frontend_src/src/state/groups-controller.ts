/**
 * `store.groups` Controller (`GroupsController`, `D-050`, `D-064`, `D-075`):
 * - Device Groups CRUD, scope toggles (`include_display`, `include_interface`), & baseline updates
 * - Delegates staged `Batch controls` operations to `BatchController`
 * - Delegates Walk-Around BLE calibration & Area sensor/illuminance fusion to `ble-calibration-ops`
 */

import { formatWsError, isConflictError, isStudioRevMismatchError } from "../api/ws-client.js";
import { STUDIO_LIMITS } from "../constants.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import type { SharedControlItem, SharedControlTarget, SystemDeviceEntry } from "../types.js";
import { BatchController } from "./batch-controller.js";
import {
  calibrateAreaIlluminanceOp,
  captureBleAreaSignatureOp,
  clearBleAreaSignatureOp,
  getActiveSurveyDeviceOp,
  type IlluminanceCalibrationState,
  isCalibratingIlluminanceOp,
  requestClearBleAreaSignatureOp,
  selectBleCalibrateAreaOp,
  selectBleSurveyDeviceOp,
  setAreaClimateOp,
  setAreaFusionOp,
  setAreaIlluminanceOp,
  setBleScannerOffsetOp,
  toggleBleLiveStreamOp,
} from "./ble-calibration-ops.js";
import type { BatchPillState, GroupsControllerContract, StudioStoreContext } from "./store-types.js";

export type { BatchPillState };

function slugifyGroupName(raw: string): string {
  return raw
    .trim()
    .slice(0, STUDIO_LIMITS.device_group_name_max_len)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, STUDIO_LIMITS.device_group_id_max_len);
}

async function handleGroupError(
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

export class GroupsController implements GroupsControllerContract, IlluminanceCalibrationState {
  private readonly store: StudioStoreContext;
  private readonly batch: BatchController;
  private readonly pendingGroupBaselinePatches = new Map<string, Record<string, unknown>>();
  private readonly groupBaselineChains = new Map<string, Promise<void>>();

  calibratingAllIlluminance = false;
  readonly calibratingIlluminanceAreas = new Set<string>();

  constructor(store: StudioStoreContext) {
    this.store = store;
    this.batch = new BatchController(store);
  }

  get batchPillDrafts(): Map<string, Record<string, boolean>> { return this.batch.batchPillDrafts; }
  get batchBusy(): boolean { return this.batch.batchBusy; }
  set batchBusy(val: boolean) { this.batch.batchBusy = val; }
  get batchDraft(): Map<string, unknown> { return this.batch.batchDraft; }
  get batchDraftCount(): number { return this.batch.batchDraftCount; }
  get hasBatchDraft(): boolean { return this.batch.hasBatchDraft; }
  getBatchControls(): SharedControlItem[] { return this.batch.getBatchControls(); }
  isCalibratingIlluminance(areaId?: string): boolean { return isCalibratingIlluminanceOp(this, areaId); }

  private get expected_config_rev(): { expected_config_rev?: number } {
    const r = this.store.state?.system_config_rev ?? 0;
    return r > 0 ? { expected_config_rev: r } : {};
  }

  toggleNewGroupForm(open?: boolean): void {
    const nextOpen = open !== undefined ? Boolean(open) : !this.store.newGroupFormOpen;
    this.store.newGroupFormOpen = nextOpen;
    if (!nextOpen) {
      this.store.newGroupName = "";
      this.store.newGroupDesc = "";
      this.store.newGroupSourceSubentryId = "";
      this.store.newGroupIncludeDisplay = false;
      this.store.newGroupIncludeInterface = false;
      this.store.clearFieldError("new-group-name");
    }
    this.store.host.requestUpdate();
    if (nextOpen && typeof globalThis.requestAnimationFrame === "function") {
      globalThis.requestAnimationFrame(() => {
        const root = (this.store.host as unknown as { renderRoot?: ShadowRoot }).renderRoot || this.store.host.shadowRoot;
        const inputEl = root?.getElementById("new-group-name") as HTMLInputElement | null;
        if (inputEl && typeof inputEl.focus === "function") {
          try { inputEl.focus({ preventScroll: true }); } catch { inputEl.focus(); }
        }
      });
    }
  }

  async createDeviceGroup(): Promise<void> {
    const name = this.store.newGroupName.trim();
    const description = this.store.newGroupDesc.trim();
    const sourceSubentryId = this.store.newGroupSourceSubentryId.trim();
    if (!name) {
      const msg = this.store.t("groups.enter_name_error");
      this.store.setFieldError("new-group-name", msg);
      this.store.showToast(msg, true);
      return;
    }
    this.store.clearFieldError("new-group-name");
    await this.store.runGuardedCommand("create_device_group", async () => {
      try {
        await this.store.entity.flushAllPendingSettings();
        const res = await this.store.ws.runSystemCommand(
          "create_device_group",
          {
            name,
            description,
            ...(sourceSubentryId ? { source_subentry_id: sourceSubentryId } : {}),
            ...(this.store.newGroupIncludeDisplay ? { include_display: true } : {}),
            ...(this.store.newGroupIncludeInterface ? { include_interface: true } : {}),
            ...this.expected_config_rev,
          },
          this.store.activeSubentryId || null,
        );
        this.store.newGroupFormOpen = false;
        this.store.newGroupName = "";
        this.store.newGroupDesc = "";
        this.store.newGroupSourceSubentryId = "";
        this.store.newGroupIncludeDisplay = false;
        this.store.newGroupIncludeInterface = false;
        this.store.openGroupIds.add(slugifyGroupName(name) || "group");
        if (res) this.store.ingestPayload(res, false);
        this.store.showToast(this.store.t("groups.created_toast", { name }));
      } catch (err) {
        await handleGroupError(this.store, err, "groups.create_failed");
      }
    });
  }

  openSaveGroupModal(): void {
    if (!this.store.activeSubentryId) return;
    this.store.modalError = "";
    const devTitle = this.store.state?.title || "";
    this.store.saveGroupModal = {
      open: true,
      subentryId: this.store.activeSubentryId,
      name: "",
      description: devTitle ? this.store.t("groups.saved_from_device", { device: devTitle }) : "",
      includeDisplay: false,
      includeInterface: false,
      busy: false,
    };
    this.store.host.requestUpdate();
  }

  closeSaveGroupModal(): void {
    this.store.modalError = "";
    this.store.saveGroupModal = { ...this.store.saveGroupModal, open: false, busy: false };
    this.store.host.requestUpdate();
  }

  async confirmSaveGroupModal(): Promise<void> {
    if (this.store.saveGroupModal.busy) return;
    const name = this.store.saveGroupModal.name.trim();
    const description = this.store.saveGroupModal.description.trim();
    const sourceSubentryId = this.store.saveGroupModal.subentryId || this.store.activeSubentryId;
    if (!name) {
      this.store.showToast(this.store.t("groups.enter_name_error"), true);
      return;
    }
    if (!sourceSubentryId) {
      this.store.showToast(this.store.t("groups.choose_device_first"), true);
      return;
    }
    this.store.saveGroupModal = { ...this.store.saveGroupModal, busy: true };
    this.store.host.requestUpdate();
    try {
      await this.store.entity.flushAllPendingSettings();
      const res = await this.store.ws.runSystemCommand(
        "create_device_group",
        {
          name,
          description,
          source_subentry_id: sourceSubentryId,
          assign_source: true,
          ...(this.store.saveGroupModal.includeDisplay ? { include_display: true } : {}),
          ...(this.store.saveGroupModal.includeInterface ? { include_interface: true } : {}),
          ...this.expected_config_rev,
        },
        this.store.activeSubentryId || null,
      );
      this.store.modalError = "";
      this.store.saveGroupModal = { open: false, subentryId: "", name: "", description: "", includeDisplay: false, includeInterface: false, busy: false };
      if (res) this.store.ingestPayload(res, false);
      else this.store.host.requestUpdate();
      this.store.showToast(this.store.t("groups.saved_custom_toast", { name }));
    } catch (err) {
      this.store.saveGroupModal = { ...this.store.saveGroupModal, busy: false };
      this.store.host.requestUpdate();
      await handleGroupError(this.store, err, "groups.save_custom_failed");
    }
  }

  async deleteDeviceGroup(groupId: string): Promise<void> {
    const cleanId = String(groupId || "").trim();
    if (!cleanId) return;
    try {
      await this.store.entity.flushAllPendingSettings();
      const res = await this.store.ws.runSystemCommand(
        "delete_device_group",
        { group_id: cleanId, ...this.expected_config_rev },
        this.store.activeSubentryId || null,
      );
      this.store.openGroupIds.delete(cleanId);
      this.store.groupCopySourceDrafts.delete(cleanId);
      if (this.store.batchTargetFilter === `group:${cleanId}`) {
        this.store.batchTargetFilter = "all";
        this.resetBatchDraft();
      }
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("groups.deleted_toast"));
    } catch (err) {
      await handleGroupError(this.store, err, "groups.delete_failed");
    }
  }

  private resolveGroupMeta(groupId: string, groupName?: string, memberCount?: number): { cleanId: string; name: string; count: number } {
    const cleanId = String(groupId || "").trim();
    const grp = this.store.state?.device_groups?.find((g) => g.id === cleanId);
    const name = groupName || grp?.name || cleanId;
    const count =
      memberCount ??
      (this.store.state?.system_devices || []).filter((d) => d.kind !== "ble_tag" && d.device_group === cleanId).length;
    return { cleanId, name, count };
  }

  requestDeleteDeviceGroup(groupId: string, groupName?: string, memberCount?: number): void {
    const { cleanId, name, count } = this.resolveGroupMeta(groupId, groupName, memberCount);
    if (!cleanId) return;
    this.store.openConfirm({
      kind: "delete_group",
      title: this.store.t("confirm.delete_group.title", { name }),
      consequence: this.store.t("confirm.delete_group.body"),
      confirmLabel: this.store.t("confirm.delete_group.confirm"),
      danger: true,
      blastRadiusCount: count > 0 ? count : null,
      onConfirm: async () => { await this.deleteDeviceGroup(cleanId); },
    });
  }

  async resetDeviceGroupPreset(groupId: string, groupName?: string): Promise<void> {
    const { cleanId, name } = this.resolveGroupMeta(groupId, groupName);
    if (!cleanId) return;
    try {
      await this.store.entity.flushAllPendingSettings();
      const res = await this.store.ws.runSystemCommand(
        "update_group_baseline",
        { group_id: cleanId, reset_to_default: true, ...this.expected_config_rev },
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("groups.reset_preset_toast", { name }));
    } catch (err) {
      await handleGroupError(this.store, err, "groups.reset_preset_failed");
    }
  }

  requestResetDeviceGroup(groupId: string, groupName?: string, memberCount?: number): void {
    const { cleanId, name, count } = this.resolveGroupMeta(groupId, groupName, memberCount);
    if (!cleanId) return;
    this.store.openConfirm({
      kind: "reset_group",
      title: this.store.t("confirm.reset_group.title", { name }),
      consequence: this.store.t("confirm.reset_group.body"),
      confirmLabel: this.store.t("confirm.reset_group.confirm"),
      danger: false,
      blastRadiusCount: count > 0 ? count : null,
      onConfirm: async () => { await this.resetDeviceGroupPreset(cleanId, name); },
    });
  }

  updateGroupBaseline(groupId: string, patch: Record<string, unknown>): Promise<void> {
    const cleanId = String(groupId || "").trim();
    if (!cleanId || !patch || Object.keys(patch).length === 0) return Promise.resolve();

    const applyLocal = (p: Record<string, unknown>): void => {
      this.store.patchState((prev) => ({
        ...prev,
        device_groups: (prev.device_groups || []).map((g) =>
          g.id === cleanId ? { ...g, device_config: { ...(g.device_config || {}), ...p } } : g,
        ),
      }));
    };
    applyLocal(patch);

    const queued = this.pendingGroupBaselinePatches.get(cleanId) || {};
    Object.assign(queued, patch);
    this.pendingGroupBaselinePatches.set(cleanId, queued);
    const existingChain = this.groupBaselineChains.get(cleanId);
    if (existingChain) return existingChain;

    const drain = (async () => {
      try {
        while (this.pendingGroupBaselinePatches.has(cleanId)) {
          const nextPatch = this.pendingGroupBaselinePatches.get(cleanId);
          this.pendingGroupBaselinePatches.delete(cleanId);
          if (!nextPatch || Object.keys(nextPatch).length === 0) continue;
          await this.store.entity.flushAllPendingSettings();
          const res = await this.store.ws.runSystemCommand(
            "update_group_baseline",
            { group_id: cleanId, config: nextPatch, ...this.expected_config_rev },
            this.store.activeSubentryId || null,
          );
          if (this.store.host.isConnected === false) return;
          if (res) {
            this.store.ingestPayload(res, false);
            const pendingAfter = this.pendingGroupBaselinePatches.get(cleanId);
            if (pendingAfter && Object.keys(pendingAfter).length > 0) applyLocal(pendingAfter);
          }
          if (!this.pendingGroupBaselinePatches.has(cleanId)) this.store.showSavedToast();
        }
      } catch (err) {
        this.pendingGroupBaselinePatches.delete(cleanId);
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
        await this.store.refreshState();
        if (this.store.host.isConnected === false) return;
        this.store.showToast(
          isConflictError(err)
            ? this.store.t("sync.conflict_reloaded")
            : formatWsError(err, this.store.t("groups.update_baseline_failed")),
          true,
        );
      } finally {
        this.groupBaselineChains.delete(cleanId);
      }
    })();

    this.groupBaselineChains.set(cleanId, drain);
    return drain;
  }

  async updateGroupScope(groupId: string, scope: { include_display?: boolean; include_interface?: boolean }): Promise<void> {
    if (!groupId) return;
    try {
      await this.store.entity.flushAllPendingSettings();
      const res = await this.store.ws.runSystemCommand(
        "update_group_baseline",
        { group_id: groupId, ...scope, ...this.expected_config_rev },
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showSavedToast();
    } catch (err) {
      await handleGroupError(this.store, err, "groups.update_scope_failed");
    }
  }

  async copyDeviceToGroupBaseline(groupId: string, sourceSubentryId: string, copyKeys?: string[]): Promise<void> {
    if (!groupId || !sourceSubentryId) {
      this.store.showToast(this.store.t("groups.choose_copy_source"), true);
      return;
    }
    try {
      await this.store.entity.flushAllPendingSettings();
      const res = await this.store.ws.runSystemCommand(
        "update_group_baseline",
        {
          group_id: groupId,
          source_subentry_id: sourceSubentryId,
          ...(copyKeys && copyKeys.length ? { copy_keys: copyKeys } : {}),
          ...this.expected_config_rev,
        },
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("groups.copied_to_baseline"));
    } catch (err) {
      await handleGroupError(this.store, err, "groups.copy_to_baseline_failed");
    }
  }

  resolvedBatchTargetId(): string { return this.batch.resolvedBatchTargetId(); }
  setBatchTargetFilter(nextFilter: string): void { this.batch.setBatchTargetFilter(nextFilter); }
  matchingBatchDevices(): SystemDeviceEntry[] { return this.batch.matchingBatchDevices(); }
  filteredControlTargets(ctrl: SharedControlItem): SharedControlTarget[] { return this.batch.filteredControlTargets(ctrl); }
  getEffectiveBatchValue(ctrl: SharedControlItem): { value: string; mixed: boolean; staged: boolean } { return this.batch.getEffectiveBatchValue(ctrl); }
  getEffectiveBatchPillStates(ctrl: SharedControlItem): BatchPillState[] { return this.batch.getEffectiveBatchPillStates(ctrl); }
  stageBatchSetting(key: string, value: unknown): void { this.batch.stageBatchSetting(key, value); }
  stageBatchColor(ctrl: SharedControlItem, hex: string): void { this.batch.stageBatchColor(ctrl, hex); }
  stageBatchPillToggle(ctrl: SharedControlItem, rawToken: string, forceEnabled?: boolean): void { this.batch.stageBatchPillToggle(ctrl, rawToken, forceEnabled); }
  resetBatchDraft(): void { this.batch.resetBatchDraft(); }
  previewBatchDetachmentCount(): number { return this.batch.previewBatchDetachmentCount(); }
  requestApplyBatchDraft(): void { this.batch.requestApplyBatchDraft(); }
  async applyBatchDraft(): Promise<void> { await this.batch.applyBatchDraft(); }
  async applyBatchCopyFromDevice(sourceSubentryId: string, copyKeys: string[]): Promise<void> { await this.batch.applyBatchCopyFromDevice(sourceSubentryId, copyKeys); }

  selectBleSurveyDevice(subentryId: string): void { selectBleSurveyDeviceOp(this.store, subentryId); }
  selectBleCalibrateArea(areaId: string, fromAreaCard = false): void { selectBleCalibrateAreaOp(this.store, areaId, fromAreaCard); }
  toggleBleLiveStream(enabled: boolean): void { toggleBleLiveStreamOp(this.store, enabled); }
  getActiveSurveyDevice(): SystemDeviceEntry | undefined { return getActiveSurveyDeviceOp(this.store); }
  async setBleScannerOffset(scannerSource: string, offsetDb: number): Promise<void> { await setBleScannerOffsetOp(this.store, scannerSource, offsetDb); }
  async captureBleAreaSignature(areaId: string): Promise<void> { await captureBleAreaSignatureOp(this.store, areaId); }
  async clearBleAreaSignature(areaId: string): Promise<void> { await clearBleAreaSignatureOp(this.store, areaId); }
  requestClearBleAreaSignature(areaId: string, areaName?: string): void { requestClearBleAreaSignatureOp(this.store, areaId, areaName); }
  async setAreaFusion(areaId: string, update: { mode?: string; threshold_pct?: number; sensors?: string[] }): Promise<void> { await setAreaFusionOp(this.store, areaId, update); }
  async setAreaIlluminance(areaId: string, update: { entity_id?: string; dark_lux?: number; bright_lux?: number }): Promise<void> { await setAreaIlluminanceOp(this.store, areaId, update); }
  async setAreaClimate(areaId: string, update: { temperature_entity?: string; humidity_entity?: string }): Promise<void> { await setAreaClimateOp(this.store, areaId, update); }
  async calibrateAreaIlluminance(areaId?: string): Promise<void> { await calibrateAreaIlluminanceOp(this.store, this, areaId); }
}
