/**
 * Serialized System & Per-Device Settings Save Controller (`SettingsSaveController`, `D-062`, `D-064`).
 *
 * - Serialized `systemSaveChain` & per-Device `deviceSaveChains` with `inFlight` patch overlays.
 * - Monotonic per-key edit ownership so failed saves never clobber newer pending/in-flight edits.
 * - `expected_config_rev` optimistic concurrency with automatic `"conflict"` state resync.
 */

import {
  formatWsError,
  isConflictError,
  isStudioRevMismatchError,
} from "../api/ws-client.js";
import type { DeviceConfig, StudioStatePayload, SystemConfig } from "../types.js";
import {
  applyDevicePatchToPayload,
  cleanPersistedStringList,
  computeExpandedDevicePatch,
  isStringListKey,
  overlayPendingBlankListSlots,
  STRING_LIST_MAX_ITEMS,
} from "./group-overlay.js";
import type { StudioStoreContext } from "./store-types.js";

export const SAVE_DEBOUNCE_MS = 220;

function toControlRevertValue(v: unknown): string | boolean {
  if (typeof v === "boolean") return v;
  if (v !== undefined && v !== null) return String(v);
  return "";
}

export class SettingsSaveController {
  private readonly store: StudioStoreContext;

  private editSeqCounter = 0;
  private systemSaveGen = 0;
  private systemSaveChain: Promise<void> = Promise.resolve();
  private readonly inFlightSystemPatch: Record<string, unknown> = {};
  private readonly inFlightSystemBatches: Array<{
    id: number;
    domKeyMap: Record<string, string>;
  }> = [];
  private systemBatchCounter = 0;
  private readonly systemKeySeqs = new Map<string, number>();
  private pendingSystemKeySeqs: Record<string, number> = {};
  private pendingSystemDomMap: Record<string, string> = {};
  private pendingSystemExpectedRev = 0;
  private systemOwnRevRange: { baseRev: number; latestRev: number } | null = null;

  private readonly deviceSaveGen = new Map<string, number>();
  private readonly deviceSaveChains = new Map<string, Promise<void>>();
  private readonly inFlightDeviceBatches = new Map<
    string,
    Array<{ id: number; patch: Record<string, unknown>; domKeyMap: Record<string, string> }>
  >();
  private deviceBatchCounter = 0;
  private readonly deviceKeySeqs = new Map<string, Map<string, number>>();
  private readonly deviceOwnRevRanges = new Map<
    string,
    { baseRev: number; latestRev: number }
  >();

  constructor(store: StudioStoreContext) {
    this.store = store;
  }

  private isHostDisconnected(): boolean {
    return this.store.host.isConnected === false;
  }

  getEffectiveSystemPatch(): Record<string, unknown> {
    return {
      ...this.inFlightSystemPatch,
      ...this.store.pendingSystemPatch,
    };
  }

  getEffectiveDevicePatch(subentryId: string): Record<string, unknown> {
    const merged: Record<string, unknown> = {};
    for (const batch of this.inFlightDeviceBatches.get(subentryId) || []) {
      Object.assign(merged, batch.patch);
    }
    const pending = this.store.pendingDeviceBuckets.get(subentryId)?.patch;
    if (pending) {
      Object.assign(merged, pending);
    }
    return merged;
  }

  getAllEffectiveDevicePatches(): Map<string, Record<string, unknown>> {
    const out = new Map<string, Record<string, unknown>>();
    const allIds = new Set<string>([
      ...this.inFlightDeviceBatches.keys(),
      ...this.store.pendingDeviceBuckets.keys(),
    ]);
    for (const subId of allIds) {
      const merged = this.getEffectiveDevicePatch(subId);
      if (Object.keys(merged).length > 0) {
        out.set(subId, merged);
      }
    }
    return out;
  }

  discardDeviceBucket(subentryId: string): void {
    this.deviceSaveGen.set(subentryId, (this.deviceSaveGen.get(subentryId) ?? 0) + 1);
    const bucket = this.store.pendingDeviceBuckets.get(subentryId);
    if (bucket?.timer) {
      clearTimeout(bucket.timer);
      bucket.timer = null;
    }
    this.store.pendingDeviceBuckets.delete(subentryId);
    this.inFlightDeviceBatches.delete(subentryId);
    this.deviceKeySeqs.delete(subentryId);
    this.deviceSaveChains.delete(subentryId);
    this.deviceOwnRevRanges.delete(subentryId);
  }

  enqueueDeviceTask<T>(subentryId: string, fn: () => Promise<T>): Promise<T> {
    const prev = this.deviceSaveChains.get(subentryId) ?? Promise.resolve();
    const resultPromise = prev.then(() => fn());
    this.deviceSaveChains.set(
      subentryId,
      resultPromise.then(
        () => undefined,
        () => undefined,
      ),
    );
    return resultPromise;
  }

  private abortDevicePendingOnConflict(subentryId: string): Record<string, string> {
    this.deviceSaveGen.set(subentryId, (this.deviceSaveGen.get(subentryId) ?? 0) + 1);
    const collectedDomMap: Record<string, string> = {};
    for (const batch of this.inFlightDeviceBatches.get(subentryId) || []) {
      Object.assign(collectedDomMap, batch.domKeyMap);
    }
    const bucket = this.store.pendingDeviceBuckets.get(subentryId);
    if (bucket) {
      Object.assign(collectedDomMap, bucket.domKeyMap);
      if (bucket.timer) {
        clearTimeout(bucket.timer);
        bucket.timer = null;
      }
    }
    this.store.pendingDeviceBuckets.delete(subentryId);
    this.inFlightDeviceBatches.delete(subentryId);
    this.deviceOwnRevRanges.delete(subentryId);
    return collectedDomMap;
  }

  private abortSystemPendingOnConflict(): Record<string, string> {
    this.systemSaveGen += 1;
    const collectedDomMap: Record<string, string> = {};
    for (const batch of this.inFlightSystemBatches) {
      Object.assign(collectedDomMap, batch.domKeyMap);
    }
    Object.assign(collectedDomMap, this.pendingSystemDomMap);
    this.inFlightSystemBatches.length = 0;
    if (this.store.systemSaveTimer) {
      clearTimeout(this.store.systemSaveTimer);
      this.store.systemSaveTimer = null;
    }
    this.store.pendingSystemPatch = {};
    this.store.pendingSystemPrevious = {};
    this.pendingSystemKeySeqs = {};
    this.pendingSystemDomMap = {};
    this.pendingSystemExpectedRev = 0;
    this.systemOwnRevRange = null;
    for (const k of Object.keys(this.inFlightSystemPatch)) {
      delete this.inFlightSystemPatch[k];
    }
    return collectedDomMap;
  }

  private getDeviceKeySeqMap(subentryId: string): Map<string, number> {
    let map = this.deviceKeySeqs.get(subentryId);
    if (!map) {
      map = new Map<string, number>();
      this.deviceKeySeqs.set(subentryId, map);
    }
    return map;
  }

  stageDeviceSetting(
    key: string,
    value: unknown,
    controlDomId?: string,
    debounceMs = SAVE_DEBOUNCE_MS,
  ): void {
    const targetSubentryId = this.store.activeSubentryId;
    if (!targetSubentryId || this.store.deviceLoading) return;

    let bucket = this.store.pendingDeviceBuckets.get(targetSubentryId);
    const activeDevEntry = this.store.state?.system_devices?.find(
      (d) => d.subentry_id === targetSubentryId,
    );
    const targetTitle =
      (this.store.state?.subentry_id === targetSubentryId ? this.store.state.title : "") ||
      activeDevEntry?.title ||
      targetSubentryId;

    if (!bucket) {
      bucket = {
        targetSubentryId,
        targetTitle,
        patch: {},
        previousValues: {},
        keySeqs: {},
        domKeyMap: {},
        expectedRev: this.store.getKnownDeviceConfigRev(targetSubentryId),
        timer: null,
      };
      this.store.pendingDeviceBuckets.set(targetSubentryId, bucket);
    }

    const activeMatchesTarget = Boolean(
      this.store.state && this.store.state.subentry_id === targetSubentryId,
    );
    const curCfg = activeMatchesTarget
      ? ((this.store.state?.config || {}) as Record<string, unknown>)
      : {};
    const expandedPreview =
      activeMatchesTarget && this.store.state
        ? computeExpandedDevicePatch(this.store.state, { [key]: value })
        : { [key]: value };
    const targetBucket = bucket;
    const snapshotKey = (k: string): void => {
      if (!(k in targetBucket.previousValues)) {
        targetBucket.previousValues[k] =
          curCfg[k] !== undefined ? structuredClone(curCfg[k]) : undefined;
      }
    };
    snapshotKey(key);
    snapshotKey("device_group");
    for (const ek of Object.keys(expandedPreview)) {
      snapshotKey(ek);
    }
    if (controlDomId && !(`__dom:${controlDomId}` in targetBucket.previousValues)) {
      targetBucket.previousValues[`__dom:${controlDomId}`] = targetBucket.previousValues[key];
    }

    const seq = ++this.editSeqCounter;
    const seqMap = this.getDeviceKeySeqMap(targetSubentryId);
    seqMap.set(key, seq);
    targetBucket.keySeqs[key] = seq;
    for (const ek of Object.keys(expandedPreview)) {
      seqMap.set(ek, seq);
      targetBucket.keySeqs[ek] = seq;
    }
    if (controlDomId) {
      seqMap.set(`__dom:${controlDomId}`, seq);
      targetBucket.keySeqs[`__dom:${controlDomId}`] = seq;
      targetBucket.domKeyMap[controlDomId] = key;
    }

    targetBucket.patch[key] = value;
    if (this.store.state) {
      if (activeMatchesTarget) {
        const nextPayload: StudioStatePayload = {
          ...this.store.state,
          config: { ...this.store.state.config },
        };
        applyDevicePatchToPayload(nextPayload, { [key]: value });
        this.store.state = nextPayload;
      } else if (key === "device_remote_group" && Array.isArray(this.store.state.system_devices)) {
        this.store.state = {
          ...this.store.state,
          system_devices: this.store.state.system_devices.map((d) =>
            d.subentry_id === targetSubentryId
              ? { ...d, device_remote_group: String(value || "area_auto") }
              : d,
          ),
        };
      }
    }

    if (targetBucket.timer) clearTimeout(targetBucket.timer);
    targetBucket.timer = setTimeout(() => {
      void this.flushDeviceBucket(targetSubentryId);
    }, Math.max(0, debounceMs));
    this.store.host.requestUpdate();
  }

  flushDeviceBucket(
    targetSubentryId: string,
    opts?: { fromModal?: boolean },
  ): Promise<void> {
    const bucket = this.store.pendingDeviceBuckets.get(targetSubentryId);
    const prevChain = this.deviceSaveChains.get(targetSubentryId) ?? Promise.resolve();
    if (!bucket) return prevChain;

    if (bucket.timer) {
      clearTimeout(bucket.timer);
      bucket.timer = null;
    }
    const patch = { ...bucket.patch };
    const previousValues = { ...bucket.previousValues };
    const batchKeySeqs = { ...bucket.keySeqs };
    const domKeyMap = { ...bucket.domKeyMap };
    const targetTitle = bucket.targetTitle;
    const stagedExpectedRev = bucket.expectedRev ?? 0;
    const targetModal = Boolean(opts?.fromModal);
    this.store.pendingDeviceBuckets.delete(targetSubentryId);

    if (Object.keys(patch).length === 0) return prevChain;

    const batchId = ++this.deviceBatchCounter;
    const batches = this.inFlightDeviceBatches.get(targetSubentryId) || [];
    batches.push({ id: batchId, patch, domKeyMap });
    this.inFlightDeviceBatches.set(targetSubentryId, batches);

    const myGen = this.deviceSaveGen.get(targetSubentryId) ?? 0;

    const nextChain = prevChain.then(async () => {
      const clearOwnedInFlight = (): void => {
        const curBatches = this.inFlightDeviceBatches.get(targetSubentryId);
        if (!curBatches) return;
        const remaining = curBatches.filter((b) => b.id !== batchId);
        if (remaining.length === 0) {
          this.inFlightDeviceBatches.delete(targetSubentryId);
        } else {
          this.inFlightDeviceBatches.set(targetSubentryId, remaining);
        }
      };

      if (myGen !== (this.deviceSaveGen.get(targetSubentryId) ?? 0)) {
        clearOwnedInFlight();
        return;
      }

      const seqMap = this.getDeviceKeySeqMap(targetSubentryId);
      const ownRange = this.deviceOwnRevRanges.get(targetSubentryId);
      let expectedRev = stagedExpectedRev;
      if (ownRange && expectedRev >= ownRange.baseRev && expectedRev < ownRange.latestRev) {
        expectedRev = ownRange.latestRev;
      } else if (expectedRev <= 0) {
        expectedRev = this.store.getKnownDeviceConfigRev(targetSubentryId);
      }
      const reqPayload: Record<string, unknown> = { config: patch };
      if (expectedRev > 0) {
        reqPayload.expected_config_rev = expectedRev;
      }

      try {
        const res = await this.store.ws.runDeviceCommand(
          targetSubentryId,
          "save_device_config",
          reqPayload,
        );
        clearOwnedInFlight();
        if (myGen !== (this.deviceSaveGen.get(targetSubentryId) ?? 0)) return;
        if (res && res.subentry_id === targetSubentryId && res.device_config_rev > 0) {
          this.store.recordKnownDeviceConfigRev(targetSubentryId, res.device_config_rev);
          const curRange = this.deviceOwnRevRanges.get(targetSubentryId);
          if (curRange && expectedRev === curRange.latestRev) {
            this.deviceOwnRevRanges.set(targetSubentryId, {
              baseRev: curRange.baseRev,
              latestRev: res.device_config_rev,
            });
          } else if (expectedRev > 0) {
            this.deviceOwnRevRanges.set(targetSubentryId, {
              baseRev: expectedRev,
              latestRev: res.device_config_rev,
            });
          }
        }
        if (
          !this.inFlightDeviceBatches.has(targetSubentryId) &&
          !this.store.pendingDeviceBuckets.has(targetSubentryId)
        ) {
          this.deviceOwnRevRanges.delete(targetSubentryId);
        }
        if (this.isHostDisconnected()) return;
        if (res) {
          this.store.ingestPayload(res, false);
        }
        this.store.showSavedToast();
      } catch (err) {
        clearOwnedInFlight();
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
        if (myGen !== (this.deviceSaveGen.get(targetSubentryId) ?? 0)) return;
        if (isConflictError(err)) {
          const abortedDomMap = this.abortDevicePendingOnConflict(targetSubentryId);
          const allConflictDomMap = { ...domKeyMap, ...abortedDomMap };
          if (this.isHostDisconnected()) return;
          await this.store.refreshState();
          if (this.isHostDisconnected()) return;
          if (
            this.store.activeSubentryId === targetSubentryId &&
            this.store.state?.subentry_id === targetSubentryId
          ) {
            const reloadedCfg = (this.store.state.config || {}) as Record<string, unknown>;
            const conflictRevert: Record<string, string | boolean> = {};
            for (const [domId, cfgKey] of Object.entries(allConflictDomMap)) {
              conflictRevert[domId] = toControlRevertValue(reloadedCfg[cfgKey]);
            }
            if (Object.keys(conflictRevert).length > 0) {
              this.store.mergeDomRevert(conflictRevert);
              this.store.host.requestUpdate();
            }
          }
          this.store.showToast(this.store.t("sync.conflict_reloaded"), true, undefined, {
            targetModal,
          });
          return;
        }
        if (
          !this.inFlightDeviceBatches.has(targetSubentryId) &&
          !this.store.pendingDeviceBuckets.has(targetSubentryId)
        ) {
          this.deviceOwnRevRanges.delete(targetSubentryId);
        }

        const controlRevert: Record<string, string | boolean> = {};
        for (const [k, v] of Object.entries(previousValues)) {
          if (k.startsWith("__dom:")) {
            if (seqMap.get(k) !== batchKeySeqs[k]) continue;
            controlRevert[k.slice(6)] = toControlRevertValue(v);
          }
        }

        const remoteGroupOwned =
          "device_remote_group" in previousValues &&
          seqMap.get("device_remote_group") === batchKeySeqs.device_remote_group;
        const deviceGroupOwned =
          "device_group" in previousValues &&
          seqMap.get("device_group") === batchKeySeqs.device_group;

        if (this.store.state) {
          const groups = this.store.state.device_groups || [];
          const restoredGrpId =
            String(previousValues.device_group || "custom").trim() || "custom";
          const restoredGrpName =
            restoredGrpId === "custom"
              ? this.store.t("common.custom")
              : groups.find((g) => g.id === restoredGrpId)?.name || restoredGrpId;
          const nextSystemDevices =
            (remoteGroupOwned || deviceGroupOwned) &&
            Array.isArray(this.store.state.system_devices)
              ? this.store.state.system_devices.map((d) =>
                  d.subentry_id === targetSubentryId
                    ? {
                        ...d,
                        ...(remoteGroupOwned
                          ? {
                              device_remote_group: String(
                                previousValues.device_remote_group || "area_auto",
                              ),
                            }
                          : {}),
                        ...(deviceGroupOwned
                          ? {
                              device_group: restoredGrpId,
                              device_group_name: restoredGrpName,
                            }
                          : {}),
                      }
                    : d,
                )
              : this.store.state.system_devices;
          if (this.store.state.subentry_id === targetSubentryId) {
            const restoredConfig: Record<string, unknown> = {
              ...(this.store.state.config as Record<string, unknown>),
            };
            const restoredPrefs: Record<string, unknown> = {};
            for (const [k, v] of Object.entries(previousValues)) {
              if (k.startsWith("__dom:")) continue;
              if (k in batchKeySeqs && seqMap.get(k) !== batchKeySeqs[k]) continue;
              if (v === undefined) {
                delete restoredConfig[k];
              } else {
                restoredConfig[k] = v;
                restoredPrefs[k] = v;
              }
            }
            const nextPayload: StudioStatePayload = {
              ...this.store.state,
              system_devices: nextSystemDevices,
              config: restoredConfig as DeviceConfig,
            };
            if (Object.keys(restoredPrefs).length > 0) {
              applyDevicePatchToPayload(nextPayload, restoredPrefs, true);
            }
            const newerPatch = this.getEffectiveDevicePatch(targetSubentryId);
            if (Object.keys(newerPatch).length > 0) {
              applyDevicePatchToPayload(nextPayload, newerPatch);
            }
            this.store.state = nextPayload;
          } else if (nextSystemDevices !== this.store.state.system_devices) {
            this.store.state = {
              ...this.store.state,
              system_devices: nextSystemDevices,
            };
          }
        }
        if (this.isHostDisconnected()) return;
        if (
          this.store.activeSubentryId === targetSubentryId &&
          Object.keys(controlRevert).length > 0
        ) {
          this.store.mergeDomRevert(controlRevert);
        }
        const rawReason = formatWsError(err, this.store.t("sync.save_device_failed"));
        const msg =
          this.store.activeSubentryId !== targetSubentryId && targetTitle
            ? this.store.t("sync.save_device_named_failed", {
                title: targetTitle,
                error: rawReason,
              })
            : rawReason;
        this.store.showToast(msg, true, undefined, { targetModal });
        this.store.host.requestUpdate();
      }
    });

    this.deviceSaveChains.set(targetSubentryId, nextChain);
    return nextChain;
  }

  stageSystemSetting<K extends keyof SystemConfig>(
    key: K,
    value: SystemConfig[K],
    controlDomId?: string,
    debounceMs = SAVE_DEBOUNCE_MS,
  ): void {
    const keyStr = String(key);
    if (Object.keys(this.store.pendingSystemPatch).length === 0) {
      this.pendingSystemExpectedRev = this.store.state?.system_config_rev ?? 0;
    }
    if (!(keyStr in this.store.pendingSystemPrevious)) {
      const prev = (this.store.state?.system_config as unknown as Record<string, unknown>)?.[
        keyStr
      ];
      if (isStringListKey(keyStr) && Array.isArray(prev)) {
        this.store.pendingSystemPrevious[keyStr] = cleanPersistedStringList(
          prev,
          STRING_LIST_MAX_ITEMS[keyStr],
        );
      } else {
        this.store.pendingSystemPrevious[keyStr] =
          prev !== undefined ? structuredClone(prev) : undefined;
      }
    }
    if (controlDomId && !(`__dom:${controlDomId}` in this.store.pendingSystemPrevious)) {
      const prevScalar = this.store.pendingSystemPrevious[keyStr];
      if (
        typeof prevScalar === "string" ||
        typeof prevScalar === "number" ||
        typeof prevScalar === "boolean"
      ) {
        this.store.pendingSystemPrevious[`__dom:${controlDomId}`] = prevScalar;
      }
    }

    const seq = ++this.editSeqCounter;
    this.systemKeySeqs.set(keyStr, seq);
    this.pendingSystemKeySeqs[keyStr] = seq;
    if (controlDomId) {
      this.systemKeySeqs.set(`__dom:${controlDomId}`, seq);
      this.pendingSystemKeySeqs[`__dom:${controlDomId}`] = seq;
      this.pendingSystemDomMap[controlDomId] = keyStr;
    }

    this.store.pendingSystemPatch[keyStr] = value;
    if (this.store.state?.system_config) {
      this.store.state = {
        ...this.store.state,
        system_config: {
          ...this.store.state.system_config,
          [keyStr]: value,
        },
      };
    }

    if (this.store.systemSaveTimer) clearTimeout(this.store.systemSaveTimer);
    this.store.systemSaveTimer = setTimeout(() => {
      void this.flushSystemSettings();
    }, Math.max(0, debounceMs));
    this.store.host.requestUpdate();
  }

  flushSystemSettings(opts?: { fromModal?: boolean }): Promise<void> {
    if (this.store.systemSaveTimer) {
      clearTimeout(this.store.systemSaveTimer);
      this.store.systemSaveTimer = null;
    }
    const patch = { ...this.store.pendingSystemPatch };
    const previousValues = { ...this.store.pendingSystemPrevious };
    const batchKeySeqs = { ...this.pendingSystemKeySeqs };
    const domKeyMap = { ...this.pendingSystemDomMap };
    const stagedExpectedRev = this.pendingSystemExpectedRev;
    const targetModal = Boolean(opts?.fromModal);
    this.store.pendingSystemPatch = {};
    this.store.pendingSystemPrevious = {};
    this.pendingSystemKeySeqs = {};
    this.pendingSystemDomMap = {};
    this.pendingSystemExpectedRev = 0;

    if (Object.keys(patch).length === 0) return this.systemSaveChain;

    const sysBatchId = ++this.systemBatchCounter;
    this.inFlightSystemBatches.push({ id: sysBatchId, domKeyMap });
    Object.assign(this.inFlightSystemPatch, patch);
    const mySysGen = this.systemSaveGen;

    this.systemSaveChain = this.systemSaveChain.then(async () => {
      const clearOwnedInFlight = (): void => {
        const idx = this.inFlightSystemBatches.findIndex((b) => b.id === sysBatchId);
        if (idx >= 0) {
          this.inFlightSystemBatches.splice(idx, 1);
        }
        for (const k of Object.keys(patch)) {
          if (this.systemKeySeqs.get(k) === batchKeySeqs[k]) {
            delete this.inFlightSystemPatch[k];
          }
        }
      };

      if (mySysGen !== this.systemSaveGen) {
        clearOwnedInFlight();
        return;
      }

      let expectedRev = stagedExpectedRev;
      if (
        this.systemOwnRevRange &&
        expectedRev >= this.systemOwnRevRange.baseRev &&
        expectedRev < this.systemOwnRevRange.latestRev
      ) {
        expectedRev = this.systemOwnRevRange.latestRev;
      } else if (expectedRev <= 0) {
        expectedRev = this.store.state?.system_config_rev ?? 0;
      }
      const reqPayload: Record<string, unknown> = { config: patch };
      if (expectedRev > 0) {
        reqPayload.expected_config_rev = expectedRev;
      }

      try {
        const res = await this.store.ws.runSystemCommand(
          "save_system_config",
          reqPayload,
          this.store.activeSubentryId || null,
        );
        clearOwnedInFlight();
        if (mySysGen !== this.systemSaveGen) return;
        if (res && res.system_config_rev > 0) {
          if (this.systemOwnRevRange && expectedRev === this.systemOwnRevRange.latestRev) {
            this.systemOwnRevRange = {
              baseRev: this.systemOwnRevRange.baseRev,
              latestRev: res.system_config_rev,
            };
          } else if (expectedRev > 0) {
            this.systemOwnRevRange = {
              baseRev: expectedRev,
              latestRev: res.system_config_rev,
            };
          }
        }
        if (
          Object.keys(this.inFlightSystemPatch).length === 0 &&
          Object.keys(this.store.pendingSystemPatch).length === 0
        ) {
          this.systemOwnRevRange = null;
        }
        if (this.isHostDisconnected()) return;
        if (res) {
          this.store.ingestPayload(res, false);
        }
        this.store.showSavedToast();
      } catch (err) {
        clearOwnedInFlight();
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
        if (mySysGen !== this.systemSaveGen) return;
        if (isConflictError(err)) {
          const abortedDomMap = this.abortSystemPendingOnConflict();
          const allConflictDomMap = { ...domKeyMap, ...abortedDomMap };
          if (this.isHostDisconnected()) return;
          await this.store.refreshState();
          if (this.isHostDisconnected()) return;
          if (this.store.state?.system_config) {
            const reloadedSys = this.store.state.system_config as unknown as Record<
              string,
              unknown
            >;
            const conflictRevert: Record<string, string | boolean> = {};
            for (const [domId, sysKey] of Object.entries(allConflictDomMap)) {
              conflictRevert[domId] = toControlRevertValue(reloadedSys[sysKey]);
            }
            if (Object.keys(conflictRevert).length > 0) {
              this.store.mergeDomRevert(conflictRevert);
              this.store.host.requestUpdate();
            }
          }
          this.store.showToast(this.store.t("sync.conflict_reloaded"), true, undefined, {
            targetModal,
          });
          return;
        }
        if (
          Object.keys(this.inFlightSystemPatch).length === 0 &&
          Object.keys(this.store.pendingSystemPatch).length === 0
        ) {
          this.systemOwnRevRange = null;
        }

        const controlRevert: Record<string, string | boolean> = {};
        if (this.store.state?.system_config) {
          const prevUiSys = this.store.state.system_config;
          const restored: Record<string, unknown> = {
            ...(prevUiSys as unknown as Record<string, unknown>),
          };
          for (const [k, v] of Object.entries(previousValues)) {
            if (k in batchKeySeqs && this.systemKeySeqs.get(k) !== batchKeySeqs[k]) continue;
            if (k.startsWith("__dom:")) {
              const domId = k.slice(6);
              controlRevert[domId] = typeof v === "boolean" ? v : String(v ?? "");
            } else if (v === undefined) {
              delete restored[k];
            } else {
              restored[k] = v;
            }
          }
          const newerSys = this.getEffectiveSystemPatch();
          Object.assign(restored, newerSys);
          const nextPayload: StudioStatePayload = {
            ...this.store.state,
            system_config: restored as unknown as SystemConfig,
          };
          overlayPendingBlankListSlots(this.store, nextPayload, prevUiSys);
          this.store.state = nextPayload;
        }
        if (this.isHostDisconnected()) return;
        if (Object.keys(controlRevert).length > 0) {
          this.store.mergeDomRevert(controlRevert);
        }
        this.store.showToast(
          formatWsError(err, this.store.t("sync.save_system_failed")),
          true,
          undefined,
          { targetModal },
        );
        this.store.host.requestUpdate();
      }
    });

    return this.systemSaveChain;
  }

  async flushAllPendingSettings(): Promise<void> {
    const tasks: Array<Promise<void>> = [];
    if (Object.keys(this.store.pendingSystemPatch).length > 0) {
      tasks.push(this.flushSystemSettings());
    }
    for (const subId of Array.from(this.store.pendingDeviceBuckets.keys())) {
      tasks.push(this.flushDeviceBucket(subId));
    }
    await Promise.allSettled(tasks);
  }
}
