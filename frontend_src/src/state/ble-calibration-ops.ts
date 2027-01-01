/**
 * Walk-Around BLE Calibration, Scanner Antenna Trim, Area Sensor Fusion,
 * & Area Illuminance Calibration Operations (`D-064`, `D-075`).
 */

import { formatWsError, isConflictError, isStudioRevMismatchError } from "../api/ws-client.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import type { StudioStatePayload, SystemDeviceEntry } from "../types.js";
import { prefersReducedMotion } from "../utils/format.js";
import { findDeepElementById } from "./routing.js";
import {
  BLE_SURVEY_DEVICE_STORAGE_KEY,
  readPersistedBleSurveyDeviceId,
  type StudioStoreContext,
  writePersistedBleSurveyDeviceId,
} from "./store-types.js";

export { BLE_SURVEY_DEVICE_STORAGE_KEY, readPersistedBleSurveyDeviceId, writePersistedBleSurveyDeviceId };

interface AreaFusionUpdate {
  mode?: string;
  threshold_pct?: number;
  sensors?: string[];
}

interface BleMutationQueues {
  scannerPending: Map<string, number>;
  scannerChains: Map<string, Promise<void>>;
  fusionPending: Map<string, AreaFusionUpdate>;
  fusionChains: Map<string, Promise<void>>;
}

const bleQueuesByStore = new WeakMap<StudioStoreContext, BleMutationQueues>();

function getBleMutationQueues(store: StudioStoreContext): BleMutationQueues {
  let q = bleQueuesByStore.get(store);
  if (!q) {
    q = { scannerPending: new Map(), scannerChains: new Map(), fusionPending: new Map(), fusionChains: new Map() };
    bleQueuesByStore.set(store, q);
  }
  return q;
}

async function runSysWithExpectedRev(
  store: StudioStoreContext,
  command: Parameters<StudioStoreContext["ws"]["runSystemCommand"]>[0],
  payload: Record<string, unknown>,
): Promise<StudioStatePayload | null> {
  await store.entity.flushSystemSettings();
  const expectedSysRev = store.state?.system_config_rev ?? 0;
  return store.ws.runSystemCommand(
    command,
    expectedSysRev > 0 ? { ...payload, expected_config_rev: expectedSysRev } : payload,
    store.activeSubentryId || null,
  );
}

async function handleBleOpError(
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

export interface IlluminanceCalibrationState {
  calibratingAllIlluminance: boolean;
  readonly calibratingIlluminanceAreas: Set<string>;
}

export function isCalibratingIlluminanceOp(calState: IlluminanceCalibrationState, areaId?: string): boolean {
  return calState.calibratingAllIlluminance || Boolean(areaId && calState.calibratingIlluminanceAreas.has(String(areaId)));
}

export function selectBleSurveyDeviceOp(store: StudioStoreContext, subentryId: string): void {
  const cleanId = String(subentryId || "").trim();
  store.bleSurveySubentryId = cleanId;
  writePersistedBleSurveyDeviceId(cleanId);
  store.host.requestUpdate();
  void store.ensureSubscription(false);
}

export function selectBleCalibrateAreaOp(store: StudioStoreContext, areaId: string, fromAreaCard = false): void {
  store.bleCalibrateAreaId = String(areaId || "");
  if (fromAreaCard) {
    store.handoffTargetIds.clear();
    store.bleCalibrateHandoffActive = true;
  }
  store.host.requestUpdate();
  if (fromAreaCard && typeof globalThis.requestAnimationFrame === "function") {
    globalThis.requestAnimationFrame(() => {
      const root = (store.host as unknown as { renderRoot?: ShadowRoot }).renderRoot || store.host.shadowRoot;
      const cardEl = findDeepElementById(root, "card-ble-calibration") || findDeepElementById(root, "ble-calibrate-target-box");
      cardEl?.scrollIntoView?.({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
      const selectEl = findDeepElementById(root, "ble-calibrate-area-select") as HTMLSelectElement | null;
      if (selectEl && typeof selectEl.focus === "function") {
        try { selectEl.focus({ preventScroll: true }); } catch { selectEl.focus(); }
      }
    });
  }
}

export function toggleBleLiveStreamOp(store: StudioStoreContext, enabled: boolean): void {
  store.bleSurveyFrozen.clear();
  if (!enabled) {
    for (const dev of store.state?.system_devices || []) {
      if (!dev.subentry_id) continue;
      store.bleSurveyFrozen.set(dev.subentry_id, {
        rows: (dev.ble_survey_rows || []).map((r) => ({ ...r })),
        packetsSeen: dev.ble_packets_seen ?? 0,
        activeAreaName: dev.active_area_name || "",
      });
    }
  }
  store.bleLiveStreamActive = enabled;
  store.host.requestUpdate();
  void store.ensureSubscription(false);
}

export function getActiveSurveyDeviceOp(store: StudioStoreContext): SystemDeviceEntry | undefined {
  return (store.state?.system_devices || [])
    .filter((d) => d.ble_tracked || d.kind === "ble_tag")
    .find((d) => d.subentry_id === store.bleSurveySubentryId);
}

function applyOptimisticScannerOffset(store: StudioStoreContext, sourceNorm: string, offsetDb: number): void {
  store.patchState((prev) => ({
    ...prev,
    system_devices: (prev.system_devices || []).map((dev) => {
      if (!Array.isArray(dev.ble_survey_rows) || !dev.ble_survey_rows.length) return dev;
      let changed = false;
      const nextRows = dev.ble_survey_rows.map((r) => {
        if (String(r.scanner_source || "").trim().toLowerCase() !== sourceNorm) return r;
        changed = true;
        return { ...r, offset_db: offsetDb, effective_rssi: typeof r.raw_rssi === "number" ? r.raw_rssi + offsetDb : r.effective_rssi };
      });
      return changed ? { ...dev, ble_survey_rows: nextRows } : dev;
    }),
  }));
  if (!store.bleLiveStreamActive) {
    for (const frozen of store.bleSurveyFrozen.values()) {
      frozen.rows = frozen.rows.map((r) =>
        String(r.scanner_source || "").trim().toLowerCase() === sourceNorm
          ? { ...r, offset_db: offsetDb, effective_rssi: typeof r.raw_rssi === "number" ? r.raw_rssi + offsetDb : r.effective_rssi }
          : r,
      );
    }
  }
}

export function setBleScannerOffsetOp(store: StudioStoreContext, scannerSource: string, offsetDb: number): Promise<void> {
  const source = String(scannerSource || "").trim();
  if (!source) {
    store.showToast(store.t("presence_sys.missing_scanner_source"), true);
    return Promise.resolve();
  }
  const sourceNorm = source.toLowerCase();
  const queues = getBleMutationQueues(store);
  applyOptimisticScannerOffset(store, sourceNorm, offsetDb);
  queues.scannerPending.set(sourceNorm, offsetDb);
  const existingChain = queues.scannerChains.get(sourceNorm);
  if (existingChain) return existingChain;

  const drain = (async () => {
    try {
      while (queues.scannerPending.has(sourceNorm)) {
        const nextOffset = queues.scannerPending.get(sourceNorm)!;
        queues.scannerPending.delete(sourceNorm);
        const res = await runSysWithExpectedRev(store, "set_ble_scanner_offset", { scanner_source: source, offset_db: nextOffset });
        if (store.host.isConnected === false) return;
        if (res) {
          if (!store.bleLiveStreamActive && Array.isArray(res.system_devices)) {
            for (const incomingDev of res.system_devices) {
              const frozen = incomingDev.subentry_id ? store.bleSurveyFrozen.get(incomingDev.subentry_id) : undefined;
              const incomingRow = frozen
                ? (incomingDev.ble_survey_rows || []).find((r) => String(r.scanner_source || "").trim().toLowerCase() === sourceNorm)
                : undefined;
              if (frozen && incomingRow) {
                frozen.rows = frozen.rows.map((r) =>
                  String(r.scanner_source || "").trim().toLowerCase() === sourceNorm
                    ? { ...r, offset_db: incomingRow.offset_db, effective_rssi: incomingRow.effective_rssi }
                    : r,
                );
              }
            }
          }
          store.ingestPayload(res, false);
          const pendingAfter = queues.scannerPending.get(sourceNorm);
          if (pendingAfter !== undefined) applyOptimisticScannerOffset(store, sourceNorm, pendingAfter);
        }
        if (!queues.scannerPending.has(sourceNorm)) store.showSavedToast();
      }
    } catch (err) {
      queues.scannerPending.delete(sourceNorm);
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
      await store.refreshState();
      if (store.host.isConnected === false) return;
      store.showToast(
        isConflictError(err) ? store.t("sync.conflict_reloaded") : formatWsError(err, store.t("presence_sys.scanner_offset_failed")),
        true,
      );
    } finally {
      queues.scannerChains.delete(sourceNorm);
    }
  })();

  queues.scannerChains.set(sourceNorm, drain);
  return drain;
}

export async function captureBleAreaSignatureOp(store: StudioStoreContext, areaId: string): Promise<void> {
  const sysDevs = store.state?.system_devices;
  const activeDev = Array.isArray(sysDevs)
    ? getActiveSurveyDeviceOp(store) || sysDevs.find((d) => d.ble_tracked || d.kind === "ble_tag")
    : undefined;
  const surveySubentryId = Array.isArray(sysDevs) ? activeDev?.subentry_id || "" : store.bleSurveySubentryId;
  if (!surveySubentryId) {
    store.showToast(store.t("presence_sys.select_calibration_device_first"), true);
    return;
  }
  await store.runGuardedCommand("capture_ble_area_signature", async () => {
    try {
      const res = await runSysWithExpectedRev(store, "capture_ble_area_signature", { area_id: areaId, survey_subentry_id: surveySubentryId });
      store.bleCalibrateHandoffActive = false;
      if (res) store.ingestPayload(res, false);
      else store.host?.requestUpdate?.();
      store.showToast(store.t("presence_sys.signature_captured"));
    } catch (err) {
      await handleBleOpError(store, err, "presence_sys.signature_capture_failed");
    }
  });
}

export async function clearBleAreaSignatureOp(store: StudioStoreContext, areaId: string): Promise<void> {
  const cleanId = String(areaId || "").trim();
  if (!cleanId) return;
  try {
    const res = await runSysWithExpectedRev(store, "clear_ble_area_signature", { area_id: cleanId });
    if (res) store.ingestPayload(res, false);
    store.showToast(store.t("presence_sys.signature_cleared"));
  } catch (err) {
    await handleBleOpError(store, err, "presence_sys.signature_clear_failed");
  }
}

export function requestClearBleAreaSignatureOp(store: StudioStoreContext, areaId: string, areaName?: string): void {
  const cleanId = String(areaId || "").trim();
  if (!cleanId) return;
  const area = areaName || cleanId;
  store.openConfirm({
    kind: "clear_ble_signature",
    title: store.t("confirm.clear_ble_signature.title", { area }),
    consequence: store.t("confirm.clear_ble_signature.body", { area }),
    confirmLabel: store.t("confirm.clear_ble_signature.confirm"),
    danger: true,
    onConfirm: async () => { await clearBleAreaSignatureOp(store, cleanId); },
  });
}

function applyOptimisticAreaFusion(store: StudioStoreContext, areaId: string, update: AreaFusionUpdate): void {
  store.patchState((prev) => {
    const grid = prev.live?.area_presence_grid;
    if (!Array.isArray(grid)) return prev;
    let changed = false;
    const nextGrid = grid.map((row) => {
      if (row.area_id !== areaId) return row;
      changed = true;
      return {
        ...row,
        ...(update.mode !== undefined ? { fusion_mode: update.mode } : {}),
        ...(update.threshold_pct !== undefined ? { fusion_threshold_pct: update.threshold_pct } : {}),
        ...(update.sensors !== undefined ? { fusion_sensors: [...update.sensors] } : {}),
      };
    });
    return changed ? { ...prev, live: { ...prev.live, area_presence_grid: nextGrid } } : prev;
  });
}

export function setAreaFusionOp(store: StudioStoreContext, areaId: string, update: AreaFusionUpdate): Promise<void> {
  const cleanId = String(areaId || "").trim();
  if (!cleanId) return Promise.resolve();
  const queues = getBleMutationQueues(store);
  applyOptimisticAreaFusion(store, cleanId, update);
  const queued = queues.fusionPending.get(cleanId) || {};
  queues.fusionPending.set(cleanId, {
    ...queued,
    ...(update.mode !== undefined ? { mode: update.mode } : {}),
    ...(update.threshold_pct !== undefined ? { threshold_pct: update.threshold_pct } : {}),
    ...(update.sensors !== undefined ? { sensors: [...update.sensors] } : {}),
  });
  const existingChain = queues.fusionChains.get(cleanId);
  if (existingChain) return existingChain;

  const drain = (async () => {
    try {
      while (queues.fusionPending.has(cleanId)) {
        const nextUpdate = queues.fusionPending.get(cleanId)!;
        queues.fusionPending.delete(cleanId);
        const res = await runSysWithExpectedRev(store, "set_area_fusion", { area_id: cleanId, ...nextUpdate });
        if (store.host.isConnected === false) return;
        if (res) {
          store.ingestPayload(res, false);
          const pendingAfter = queues.fusionPending.get(cleanId);
          if (pendingAfter) applyOptimisticAreaFusion(store, cleanId, pendingAfter);
        }
        if (!queues.fusionPending.has(cleanId)) store.showSavedToast();
      }
    } catch (err) {
      queues.fusionPending.delete(cleanId);
      if (isStudioRevMismatchError(err) || store.studioRevMismatch) return;
      await store.refreshState();
      if (store.host.isConnected === false) return;
      store.showToast(
        isConflictError(err) ? store.t("sync.conflict_reloaded") : formatWsError(err, store.t("presence_sys.area_fusion_failed")),
        true,
      );
    } finally {
      queues.fusionChains.delete(cleanId);
    }
  })();

  queues.fusionChains.set(cleanId, drain);
  return drain;
}

export async function setAreaIlluminanceOp(
  store: StudioStoreContext,
  areaId: string,
  update: { entity_id?: string; dark_lux?: number; bright_lux?: number },
): Promise<void> {
  try {
    const res = await runSysWithExpectedRev(store, "set_area_illuminance", { area_id: areaId, ...update });
    if (res) store.ingestPayload(res, false);
    store.showSavedToast();
  } catch (err) {
    await handleBleOpError(store, err, "presence_sys.area_lux_failed");
  }
}

export async function setAreaClimateOp(
  store: StudioStoreContext,
  areaId: string,
  update: { temperature_entity?: string; humidity_entity?: string },
): Promise<void> {
  try {
    const res = await runSysWithExpectedRev(store, "set_area_climate", { area_id: areaId, ...update });
    if (res) store.ingestPayload(res, false);
    store.showSavedToast();
  } catch (err) {
    await handleBleOpError(store, err, "presence_sys.area_climate_failed");
  }
}

export async function calibrateAreaIlluminanceOp(
  store: StudioStoreContext,
  calState: IlluminanceCalibrationState,
  areaId?: string,
): Promise<void> {
  if (isCalibratingIlluminanceOp(calState, areaId)) return;
  if (areaId) calState.calibratingIlluminanceAreas.add(areaId);
  else calState.calibratingAllIlluminance = true;
  store.host.requestUpdate();
  try {
    const res = await runSysWithExpectedRev(store, "calibrate_area_illuminance", areaId ? { area_id: areaId } : {});
    if (res) store.ingestPayload(res, false);
    const rawResp = res as unknown as {
      calibrated?: Array<{ area_name?: string; dark_lux?: number; bright_lux?: number; unit?: string }>;
      skipped?: string[];
    } | null;
    const list = Array.isArray(rawResp?.calibrated) ? rawResp.calibrated : [];
    const skipped = Array.isArray(rawResp?.skipped) ? rawResp.skipped.map((s) => String(s || "").trim()).filter(Boolean) : [];
    const single = list[0];
    if (list.length === 1 && single) {
      const baseVars = {
        area: String(single.area_name || ""),
        dark: String(single.dark_lux ?? 0),
        bright: String(single.bright_lux ?? 40),
        unit: String(single.unit || "lx"),
      };
      store.showToast(
        skipped.length > 0
          ? store.t("presence_sys.calibrate_lux_one_done_skipped", { ...baseVars, skipped: skipped.length, areas: skipped.join(", ") })
          : store.t("presence_sys.calibrate_lux_one_done", baseVars),
        false,
      );
    } else if (list.length > 1) {
      store.showToast(
        skipped.length > 0
          ? store.t("presence_sys.calibrate_lux_done_skipped", { count: list.length, skipped: skipped.length, areas: skipped.join(", ") })
          : store.t("presence_sys.calibrate_lux_done", { count: list.length }),
        false,
      );
    }
  } catch (err) {
    await handleBleOpError(store, err, "presence_sys.calibrate_lux_failed");
  } finally {
    if (areaId) calState.calibratingIlluminanceAreas.delete(areaId);
    else calState.calibratingAllIlluminance = false;
    store.host.requestUpdate();
  }
}
