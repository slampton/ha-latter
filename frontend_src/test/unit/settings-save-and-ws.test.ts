/**
 * Focused unit tests: SettingsSaveController, WS payloads, conflict revert & lifecycle.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { renderPrefControlRow } from "../../src/components/controls/entity-adapters.js";
import { scheduleShortcutIconSearchDebounce } from "../../src/components/dialogs/shortcut-modal.js";
import { STUDIO_REV } from "../../src/protocol-schema.js";
import type { HomeAssistant, StudioStatePayload } from "../../src/types.js";
import {
  DEV_TELEMETRY_REFRESH_DEBOUNCE_MS,
  handleDeveloperTelemetryDrawerToggle,
  parseDeviceRuntimeTelemetryRows,
  renderDeviceSystemView,
} from "../../src/views/device-system-view.js";
import {
  calibrateAreaIlluminanceOp,
  setAreaFusionOp,
  setAreaIlluminanceOp,
  setBleScannerOffsetOp,
} from "../../src/state/ble-calibration-ops.js";
import { createPhotoCollectionOp, setDevicePhotoPoolOp } from "../../src/state/photo-ops.js";
import { createHeadlessStore, flattenWithDirectives } from "./test-harness.js";

describe("SettingsSaveController, WS payloads, conflict revert & lifecycle", () => {
  it("constructs STUDIO_REV WS payloads with snapshot-isolated saves and expected_config_rev", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    // Stage setting on `sub_desk` and switch to `sub_pocket` -> flushes strictly to `sub_desk`!
    store.entity.stageDeviceSetting("do_not_disturb", true, undefined, 60_000);
    store.applyRoute({ prefix: "/latter", path: "devices/sub_pocket/overview" });
    await new Promise<void>((r) => setTimeout(r, 0));

    assert.equal(wsLog.length, 1);
    assert.deepEqual(wsLog[0], {
      type: "latter/device/command",
      command: "save_device_config",
      subentry_id: "sub_desk",
      expected_config_rev: 7,
      payload: {
        config: { do_not_disturb: true },
        expected_config_rev: 7,
      },
      studio_rev: STUDIO_REV,
    });

    // System setting save on System scope sends `subentry_id: null` + `expected_config_rev` + `studio_rev: STUDIO_REV`
    wsLog.length = 0;
    store.applyRoute({ prefix: "/latter", path: "system/presence" });
    store.entity.stageSystemSetting("ble_away_timeout_s", 240, undefined, 60_000);
    await store.entity.flushSystemSettings();
    assert.equal(wsLog.length, 1);
    assert.deepEqual(wsLog[0], {
      type: "latter/system/command",
      command: "save_system_config",
      subentry_id: null,
      expected_config_rev: 3,
      payload: {
        config: { ble_away_timeout_s: 240 },
        expected_config_rev: 3,
      },
      studio_rev: STUDIO_REV,
    });
    store.dismissToast();

    // `studio_rev_mismatch` sets `studioRevMismatch = true`
    store.ws.setHass({
      callWS: async () => {
        const err = new Error("Outdated Studio");
        (err as Error & { code?: string }).code = "studio_rev_mismatch";
        throw err;
      },
    } as unknown as HomeAssistant);
    await assert.rejects(() => store.ws.getState({}));
    assert.equal(store.studioRevMismatch, true);
  });

  it("auto-refreshes Device runtime telemetry silently when Developer drawer opens with per-Device debounce", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/tools" });

    // Closed toggle is a no-op
    assert.equal(handleDeveloperTelemetryDrawerToggle(store, false, false, 10_000), false);
    assert.equal(wsLog.length, 0);

    // Offline Device open is skipped and does NOT prime the debounce window
    assert.equal(handleDeveloperTelemetryDrawerToggle(store, true, true, 10_000), false);
    assert.equal(wsLog.length, 0);

    // Online Device open triggers a silent `request_telemetry` device_action (no toast)
    assert.equal(handleDeveloperTelemetryDrawerToggle(store, true, false, 10_500), true);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(wsLog.length, 1);
    assert.deepEqual(wsLog[0], {
      type: "latter/device/command",
      command: "device_action",
      subentry_id: "sub_desk",
      payload: { action: "request_telemetry" },
      studio_rev: STUDIO_REV,
    });
    assert.equal(store.toastMessage, "");

    // Re-opening within the 10s debounce window is skipped
    assert.equal(
      handleDeveloperTelemetryDrawerToggle(
        store,
        true,
        false,
        10_500 + DEV_TELEMETRY_REFRESH_DEBOUNCE_MS - 1,
      ),
      false,
    );
    assert.equal(wsLog.length, 1);

    // Different subentry_id has its own independent debounce window
    store.activeSubentryId = "sub_pocket";
    assert.equal(handleDeveloperTelemetryDrawerToggle(store, true, false, 12_000), true);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(wsLog.length, 2);
    assert.equal(wsLog[1]?.subentry_id, "sub_pocket");
    assert.equal(store.toastMessage, "");

    // Once >= 10s has elapsed for `sub_desk`, re-opening triggers again silently
    store.activeSubentryId = "sub_desk";
    assert.equal(
      handleDeveloperTelemetryDrawerToggle(
        store,
        true,
        false,
        10_500 + DEV_TELEMETRY_REFRESH_DEBOUNCE_MS,
      ),
      true,
    );
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(wsLog.length, 3);
    assert.equal(wsLog[2]?.subentry_id, "sub_desk");
  });

  it("deduplicates concurrent identical runDeviceAction calls while pending", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/tools" });
    let releaseCmd!: () => void;
    const origRun = store.ws.runDeviceCommand.bind(store.ws);
    store.ws.runDeviceCommand = async (...args) => {
      await new Promise<void>((r) => {
        releaseCmd = r;
      });
      return await origRun(...args);
    };

    const p1 = store.entity.runDeviceAction("set_profiler_on");
    assert.equal(store.entity.isDeviceActionPending("set_profiler_on"), true);
    const p2 = store.entity.runDeviceAction("set_profiler_on");
    assert.equal(await p2, false);
    assert.equal(wsLog.length, 0);

    releaseCmd();
    assert.equal(await p1, true);
    assert.equal(wsLog.length, 1);
    assert.equal(store.entity.isDeviceActionPending("set_profiler_on"), false);
    assert.equal(store.toastMessage, "");

    // Verify rendered `<details class="sub-collapsible">` wires `@toggle` accurately for online vs offline Devices
    const findDrawerToggle = (node: unknown): ((ev: Event) => void) | null => {
      if (!node || typeof node !== "object") return null;
      if (Array.isArray(node)) {
        for (const item of node) {
          const hit = findDrawerToggle(item);
          if (hit) return hit;
        }
        return null;
      }
      const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
      if (Array.isArray(tpl.strings) && Array.isArray(tpl.values)) {
        for (let i = 0; i < tpl.strings.length; i += 1) {
          const s = tpl.strings[i] ?? "";
          if (s.includes("<details") && s.includes("@toggle=") && typeof tpl.values[i] === "function") {
            return tpl.values[i] as (ev: Event) => void;
          }
        }
        for (const v of tpl.values) {
          const hit = findDrawerToggle(v);
          if (hit) return hit;
        }
      }
      return null;
    };

    const { store: renderStore, wsLog: renderWs } = createHeadlessStore();
    renderStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/tools" });
    const onlineToggle = findDrawerToggle(renderDeviceSystemView(renderStore));
    assert.ok(onlineToggle, "Expected @toggle handler on Developer & telemetry <details>");
    onlineToggle({ currentTarget: { open: false } } as unknown as Event);
    assert.equal(renderWs.length, 0);
    onlineToggle({ currentTarget: { open: true } } as unknown as Event);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(renderWs.length, 1);
    assert.equal(renderStore.toastMessage, "");
    // Immediate second open via DOM toggle is debounced
    onlineToggle({ currentTarget: { open: true } } as unknown as Event);
    assert.equal(renderWs.length, 1);

    // Offline `sub_pocket` (`is_online: false`) skips auto-refresh when its drawer opens
    renderStore.applyRoute({ prefix: "/latter", path: "devices/sub_pocket/tools" });
    const offlineToggle = findDrawerToggle(renderDeviceSystemView(renderStore));
    assert.ok(offlineToggle);
    offlineToggle({ currentTarget: { open: true } } as unknown as Event);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(renderWs.length, 1);
    // Verify live RPC-backed `parseDeviceRuntimeTelemetryRows()` renders RAM, PSRAM, BLE & link stats cleanly
    assert.deepEqual(parseDeviceRuntimeTelemetryRows(null), []);
    const telemRows = parseDeviceRuntimeTelemetryRows(
      {
        int_ram_free_kb: 212,
        int_ram_min_kb: 168,
        int_ram_largest_kb: 128,
        psram_min_kb: 24576,
        ble_active: true,
        link: {
          up_s: 7320,
          rst: "POWERON",
          disc: 1,
          bto: 2,
          rssi_avg: -48,
          rssi_min: -53,
          ha: 3,
          gap_s: 90,
          nvs_w: 4,
          nvs_e: 1,
          nvs_max_ms: 8,
        },
      },
      renderStore.hass,
    );
    assert.equal(telemRows.length, 9);
    assert.deepEqual(telemRows[0], {
      label: "Internal RAM (free / min / largest)",
      value: "212 / 168 / 128 KB",
    });
    assert.deepEqual(telemRows[1], { label: "PSRAM low-water mark", value: "24,576 KB" });
    assert.deepEqual(telemRows[2], { label: "BLE beacon radio", value: "Active" });
    assert.deepEqual(telemRows[3], { label: "Session uptime", value: "2h 2m" });
    assert.deepEqual(telemRows[4], { label: "Last reset", value: "POWERON", code: true });
    assert.deepEqual(telemRows[5], { label: "Wi-Fi disconnects", value: "1 (2 beacon timeouts)" });
    assert.deepEqual(telemRows[6], { label: "Wi-Fi avg / min", value: "-48 / -53 dBm" });
    assert.deepEqual(telemRows[7], { label: "Home Assistant sessions", value: "3 (max gap 1m 30s)" });
    assert.deepEqual(telemRows[8], { label: "NVS flash writes", value: "4 writes (1 erases, 8 ms max)" });
  });

  it("preserves cross-device pending badges, frozen BLE rows, and system_config_rev across background saves and managed list pushes", async () => {
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    let resolveDeskSave!: (val: StudioStatePayload) => void;
    store.hass!.callWS = <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.command === "save_device_config" && msg.subentry_id === "sub_desk") {
        return new Promise<T>((resolve) => {
          resolveDeskSave = resolve as (v: StudioStatePayload) => void;
        });
      }
      return Promise.resolve(structuredClone(store.state!) as T);
    };

    // Stage a change on sub_desk, kick off flush, then switch to sub_pocket
    store.entity.stageDeviceSetting("device_group", "pocket_carry", undefined, 0);
    const deskFlush = store.entity.flushDeviceBucket("sub_desk");
    await Promise.resolve();

    store.activeSubentryId = "sub_pocket";
    store.deviceSelected = true;
    const pocketState = structuredClone(store.state!);
    pocketState.subentry_id = "sub_pocket";
    pocketState.title = "Pocket Assistant";
    pocketState.config = {
      ...pocketState.config,
      device_slug: "pocket_assistant",
      device_group: "pocket_carry",
      device_remote_group: "area_auto",
    };
    store.ingestPayload(pocketState, false);

    // Freeze BLE survey rows for sub_pocket and stage a pending remote group change on sub_pocket
    store.bleLiveStreamActive = false;
    store.bleSurveyFrozen.set("sub_pocket", {
      rows: [
        {
          area_id: "kitchen",
          area_name: "Kitchen",
          scanner_name: "Kitchen Proxy",
          raw_rssi: -58,
          offset_db: 0,
          effective_rssi: -58,
          is_winner: true,
        },
      ],
      packetsSeen: 42,
      activeAreaName: "Kitchen",
    });
    store.entity.stageDeviceSetting("device_remote_group", "custom_remote", undefined, 5000);

    // Background sub_desk save completes with newer system_config_rev and un-overlaid system_devices
    const deskResponse = structuredClone(store.state!);
    deskResponse.subentry_id = "sub_desk";
    deskResponse.system_config_rev = 9;
    deskResponse.system_devices = deskResponse.system_devices.map((d) =>
      d.subentry_id === "sub_pocket"
        ? { ...d, device_remote_group: "area_auto", ble_survey_rows: [], ble_packets_seen: 0 }
        : d,
    );
    resolveDeskSave(deskResponse);
    await deskFlush;

    assert.equal(store.state?.subentry_id, "sub_pocket");
    assert.equal(store.state?.system_config_rev, 9);
    const pocketRow = store.state?.system_devices.find((d) => d.subentry_id === "sub_pocket");
    assert.equal(pocketRow?.device_remote_group, "custom_remote");
    // Outside `system / area_tracking`, frozen BLE rows must NOT leak into device views
    assert.equal(pocketRow?.ble_packets_seen, 0);
    assert.equal(pocketRow?.ble_survey_rows.length, 0);

    // Inside `system / area_tracking`, frozen BLE rows ARE preserved across ingestPayload
    store.currentScope = "system";
    store.currentViewId = "area_tracking";
    store.ingestPayload(structuredClone(deskResponse), false);
    const areaTrackingPocket = store.state?.system_devices.find((d) => d.subentry_id === "sub_pocket");
    assert.equal(areaTrackingPocket?.ble_packets_seen, 42);
    assert.equal(areaTrackingPocket?.ble_survey_rows.length, 1);

    // Managed devices landing list (subentry_id: "") must also keep pending device badges overlaid
    store.currentScope = "device";
    store.currentViewId = "select_device_prompt";
    store.activeSubentryId = "";
    store.deviceSelected = false;
    const landingPayload = structuredClone(deskResponse);
    landingPayload.subentry_id = "";
    store.ingestPayload(landingPayload, false);
    const landingPocket = store.state?.system_devices.find((d) => d.subentry_id === "sub_pocket");
    assert.equal(landingPocket?.device_remote_group, "custom_remote");

    store.entity.discardDeviceBucket("sub_pocket");
  });

  it("populates pendingDomRevert with freshly reloaded server values on device and system save conflicts", async () => {
    const { store } = createHeadlessStore({
      config: {
        device_slug: "desk_assistant",
        day_brightness: 70,
      } as StudioStatePayload["config"],
      system_config: {
        weather_entity: "weather.old",
      } as unknown as StudioStatePayload["system_config"],
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });

    store.hass!.callWS = async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.command === "save_device_config" || msg.command === "save_system_config") {
        throw { code: "conflict", message: "stale revision" };
      }
      if (msg.type === "latter/system/get_state") {
        return structuredClone({
          ...store.state!,
          device_config_rev: 20,
          system_config_rev: 12,
          config: { ...store.state!.config, day_brightness: 42 },
          system_config: { ...store.state!.system_config, weather_entity: "weather.fresh" },
        }) as T;
      }
      return structuredClone(store.state!) as T;
    };

    store.entity.stageDeviceSetting("day_brightness", 95, "cfg-day_brightness", 0);
    await store.entity.flushDeviceBucket("sub_desk");
    assert.equal(store.state?.config.day_brightness, 42);
    assert.equal(store.pendingDomRevert?.controlIds["cfg-day_brightness"], "42");

    const resetRevert = (): void => {
      store.pendingDomRevert = null;
    };
    resetRevert();
    store.entity.stageSystemSetting("weather_entity", "weather.local", "sys-weather_entity", 0);
    await store.entity.flushSystemSettings();
    assert.equal(store.state?.system_config.weather_entity, "weather.fresh");
    assert.equal(store.pendingDomRevert?.controlIds["sys-weather_entity"], "weather.fresh");
  });

  it("cancels shortcut icon debounce timers and clears pendingEntityStates on modal close, disconnect, and invalid route redirect", async () => {
    const { store, updateCount } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/interface" });

    // Closing shortcut modal cancels pending debounce timer
    store.shortcutModal = { ...store.shortcutModal, open: true };
    scheduleShortcutIconSearchDebounce(store, "lamp", 30);
    store.entity.closeShortcutModal();
    const afterClose = updateCount();
    await new Promise((resolve) => setTimeout(resolve, 60));
    assert.equal(updateCount(), afterClose, "Debounce timer must not fire after closeShortcutModal");

    // hostDisconnected cancels pending debounce timer and clears pendingEntityStates
    store.shortcutModal = { ...store.shortcutModal, open: true };
    store.pendingEntityStates.set("sub_desk:switch.desk_led", {
      subentryId: "sub_desk",
      state: "on",
      previousValue: "off",
      seq: 1,
      inFlightCount: 0,
      expires: Date.now() + 10_000,
    });
    scheduleShortcutIconSearchDebounce(store, "bulb", 30);
    store.hostDisconnected();
    assert.equal(store.pendingEntityStates.size, 0);
    const afterDisconnect = updateCount();
    await new Promise((resolve) => setTimeout(resolve, 60));
    assert.equal(
      updateCount(),
      afterDisconnect,
      "Debounce timer must not fire after hostDisconnected",
    );

    // redirectInvalidDeviceRoute clears pendingEntityStates owned by the removed device
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });
    store.pendingEntityStates.set("sub_desk:switch.desk_led", {
      subentryId: "sub_desk",
      state: "on",
      previousValue: "off",
      seq: 1,
      inFlightCount: 0,
      expires: Date.now() + 10_000,
    });
    store.pendingEntityStates.set("sub_pocket:switch.pocket_led", {
      subentryId: "sub_pocket",
      state: "on",
      previousValue: "off",
      seq: 2,
      inFlightCount: 0,
      expires: Date.now() + 10_000,
    });
    const prevHistory = (globalThis as { history?: unknown }).history;
    const prevDispatch = (globalThis as { dispatchEvent?: unknown }).dispatchEvent;
    (globalThis as { history?: unknown }).history = {
      replaceState: () => {},
      pushState: () => {},
    };
    (globalThis as { dispatchEvent?: unknown }).dispatchEvent = () => true;
    try {
      store.redirectInvalidDeviceRoute("sub_desk");
    } finally {
      if (prevHistory === undefined) {
        delete (globalThis as { history?: unknown }).history;
      } else {
        (globalThis as { history?: unknown }).history = prevHistory;
      }
      if (prevDispatch === undefined) {
        delete (globalThis as { dispatchEvent?: unknown }).dispatchEvent;
      } else {
        (globalThis as { dispatchEvent?: unknown }).dispatchEvent = prevDispatch;
      }
    }
    assert.equal(store.pendingEntityStates.has("sub_desk:switch.desk_led"), false);
    assert.equal(store.pendingEntityStates.has("sub_pocket:switch.pocket_led"), true);
  });

  it("deduplicates concurrent cold-mount ensureSubscription calls via inFlightSubKey", async () => {
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" }, { subscribe: false });

    let subscribeCalls = 0;
    let resolveSub!: (unsub: () => void) => void;
    store.ws.setHass({
      ...store.hass!,
      connection: {
        subscribeMessage: () => {
          subscribeCalls += 1;
          return new Promise<() => void>((resolve) => {
            resolveSub = resolve;
          });
        },
      },
    } as unknown as HomeAssistant);

    const p1 = store.ensureSubscription(false);
    const p2 = store.ensureSubscription(false);
    assert.equal(subscribeCalls, 1, "Concurrent identical subscribe requests must deduplicate");

    resolveSub(() => {});
    await Promise.all([p1, p2]);
    assert.equal(subscribeCalls, 1);
  });

  it("aborts queued device/system saves on conflict and cancels in-flight chains on discardDeviceBucket", async () => {
    // 1. Device conflict on Batch 1 aborts queued Batch 2 without issuing a second save WS call
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" }, { subscribe: false });

    const saveCalls: Array<Record<string, unknown>> = [];
    let rejectBatch1!: (err: unknown) => void;
    store.hass!.callWS = <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.command === "save_device_config") {
        saveCalls.push(structuredClone(msg));
        return new Promise<T>((_resolve, reject) => {
          rejectBatch1 = reject;
        });
      }
      return Promise.resolve(structuredClone(store.state!) as T);
    };

    store.entity.stageDeviceSetting("day_brightness", 85, undefined, 60_000);
    const flush1 = store.entity.flushDeviceBucket("sub_desk");
    await Promise.resolve();
    // Queue Batch 2 while Batch 1 is in-flight
    store.entity.stageDeviceSetting("night_brightness", 25, undefined, 60_000);
    const flush2 = store.entity.flushDeviceBucket("sub_desk");

    rejectBatch1({ code: "conflict", message: "stale rev" });
    await Promise.all([flush1, flush2]);
    assert.equal(saveCalls.length, 1, "Conflict on Batch 1 must abort queued Batch 2");

    // 2. discardDeviceBucket cancels in-flight save follow-ups via deviceSaveGen
    let resolveDesk!: (val: StudioStatePayload) => void;
    let deskSaveCalls = 0;
    store.hass!.callWS = <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.command === "save_device_config") {
        deskSaveCalls += 1;
        return new Promise<T>((resolve) => {
          resolveDesk = resolve as (v: StudioStatePayload) => void;
        });
      }
      return Promise.resolve(structuredClone(store.state!) as T);
    };

    store.entity.stageDeviceSetting("day_brightness", 95, undefined, 60_000);
    const inFlightFlush = store.entity.flushDeviceBucket("sub_desk");
    await Promise.resolve();
    store.entity.stageDeviceSetting("night_brightness", 15, undefined, 60_000);
    store.entity.discardDeviceBucket("sub_desk");

    const staleResp = structuredClone(store.state!);
    staleResp.config.day_brightness = 42;
    resolveDesk(staleResp);
    await inFlightFlush;
    assert.equal(deskSaveCalls, 1, "Discarded bucket must not flush queued Batch 2");
    assert.equal(
      store.state?.config.day_brightness,
      95,
      "Stale response after discardDeviceBucket must not overwrite local state",
    );
  });

  it("D-098: shows bottom-of-screen Saved toast across inline saves and above open modals without polluting modalError", async () => {
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    // Device inline save -> shows "Saved" toast + increments toastSeq
    const seqBefore = store.toastSeq;
    store.entity.stageDeviceSetting("do_not_disturb", true, undefined, 60_000);
    await store.entity.flushDeviceBucket("sub_desk");
    assert.equal(store.toastMessage, "Saved");
    assert.equal(store.toastIsError, false);
    assert.equal(store.toastSeq, seqBefore + 1);
    assert.equal(store.modalError, "");

    // System inline save -> shows "Saved" toast
    store.dismissToast();
    store.applyRoute({ prefix: "/latter", path: "system/presence" });
    store.entity.stageSystemSetting("ble_away_timeout_s", 240, undefined, 60_000);
    await store.entity.flushSystemSettings();
    assert.equal(store.toastMessage, "Saved");
    assert.equal(store.toastIsError, false);

    // Group baseline & scope saves -> show "Saved" toast
    store.dismissToast();
    await store.groups.updateGroupBaseline("wall_panels", { alert_volume: 65 });
    assert.equal(store.toastMessage, "Saved");
    store.dismissToast();
    await store.groups.updateGroupScope("wall_panels", { include_display: true });
    assert.equal(store.toastMessage, "Saved");

    // BLE calibration ops (fusion, illuminance, scanner offset) -> show "Saved" toast
    store.dismissToast();
    await setAreaFusionOp(store, "kitchen", { mode: "hybrid" });
    assert.equal(store.toastMessage, "Saved");
    store.dismissToast();
    await setAreaIlluminanceOp(store, "kitchen", { dark_lux: 15 });
    assert.equal(store.toastMessage, "Saved");
    store.dismissToast();
    await setBleScannerOffsetOp(store, "proxy_1", 2);
    assert.equal(store.toastMessage, "Saved");

    // Photo pool inline save without custom toast -> shows "Saved" toast
    store.dismissToast();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });
    await setDevicePhotoPoolOp(store, { target: "wallpaper", mode: "single" });
    assert.equal(store.toastMessage, "Saved");

    // ESPHome inline controls (espSelect, espNumber, optimistic espAction) -> show "Saved" toast
    store.dismissToast();
    await store.entity.espSelect("select.desk_assistant_wake_word", "Okay Nabu");
    assert.equal(store.toastMessage, "Saved");
    store.dismissToast();
    await store.entity.espNumber("number.desk_assistant_volume", 60);
    assert.equal(store.toastMessage, "Saved");
    store.dismissToast();
    await store.entity.espAction("switch.desk_assistant_mute", "turn_on", "on");
    assert.equal(store.toastMessage, "Saved");

    // Non-optimistic espAction without toastMessage & silent runDeviceAction remain quiet
    store.dismissToast();
    await store.entity.espAction("button.desk_assistant_ping", "press");
    assert.equal(store.toastMessage, "");
    await store.entity.runDeviceAction("request_telemetry");
    assert.equal(store.toastMessage, "");

    // Open modal separation: non-error "Saved" toast renders via toastMessage (leaving modalError empty),
    // whereas error toasts still route into modalError!
    store.appConfigModal = { open: true, app: "home_hub" };
    assert.equal(store.hasOpenModal, true);
    const modalSeqBefore = store.toastSeq;
    store.showSavedToast();
    assert.equal(store.toastMessage, "Saved");
    assert.equal(store.toastIsError, false);
    assert.equal(store.modalError, "");
    assert.equal(store.toastSeq, modalSeqBefore + 1);

    store.showToast("Failed to save setting", true);
    assert.equal(store.modalError, "Failed to save setting");

    store.dismissToast();
  });

  it("C1: closes confirmModal (Clear Device PIN) and device colorWheelModal on Device switch / remote removal and refuses to clear System PIN if targetSubentryId is missing", async () => {
    const origHistory = Object.getOwnPropertyDescriptor(globalThis, "history");
    const origDispatch = globalThis.dispatchEvent;
    Object.defineProperty(globalThis, "history", {
      configurable: true,
      value: { pushState() {}, replaceState() {} },
    });
    (globalThis as unknown as { dispatchEvent: () => boolean }).dispatchEvent = () => true;

    try {
      const { store, wsLog } = createHeadlessStore();
      store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/system" });

      // 1. Open Clear Device PIN confirmation while on sub_desk -> closes cleanly when switching to sub_pocket
      store.tools.requestClearSecurityPin("device");
      assert.equal(store.confirmModal.open, true);
      assert.equal(store.confirmModal.kind, "clear_pin");
      store.onActiveDeviceChanged("sub_desk", "sub_pocket");
      assert.equal(store.confirmModal.open, false);

      // 2. Open device-scoped colorWheelModal -> closes cleanly on Device switch AND on remote removal
      store.activeSubentryId = "sub_desk";
      store.deviceSelected = true;
      store.tools.openColorWheelModal("device");
      assert.equal(store.colorWheelModal.open, true);
      assert.equal(store.colorWheelModal.targetSubentryId, "sub_desk");
      store.onActiveDeviceChanged("sub_desk", "sub_pocket");
      assert.equal(store.colorWheelModal.open, false);
      assert.equal(store.colorWheelModal.targetSubentryId, "");

      // Remote removal of active Device closes both confirmModal and device-scoped colorWheelModal
      store.activeSubentryId = "sub_pocket";
      store.deviceSelected = true;
      store.tools.requestClearSecurityPin("device");
      assert.equal(store.confirmModal.open, true);
      const withoutPocket = structuredClone(store.state!);
      withoutPocket.system_devices = withoutPocket.system_devices.filter(
        (d) => d.subentry_id !== "sub_pocket",
      );
      store.ingestPayload(withoutPocket, false);
      assert.equal(store.confirmModal.open, false);

      // 3. Direct clearSecurityPin("device") when activeSubentryId is empty NEVER clears System PIN!
      wsLog.length = 0;
      store.activeSubentryId = "";
      await store.tools.clearSecurityPin("device");
      await store.tools.clearSecurityPin("device", "");
      assert.equal(wsLog.length, 0);
      store.tools.requestClearSecurityPin("device");
      assert.equal(store.confirmModal.open, false);

      // 4. Captured targetSubentryId sends explicit subentry_id (never falls through to System PIN)
      store.activeSubentryId = "sub_desk";
      store.deviceSelected = true;
      store.tools.requestClearSecurityPin("device");
      await store.runConfirmedAction();
      const clearCall = wsLog.find((m) => m.command === "set_security_pin");
      assert.ok(clearCall);
      assert.deepEqual(clearCall.payload, {
        clear: true,
        expected_config_rev: 3,
        subentry_id: "sub_desk",
      });
    } finally {
      if (origHistory) Object.defineProperty(globalThis, "history", origHistory);
      else delete (globalThis as Record<string, unknown>).history;
      globalThis.dispatchEvent = origDispatch;
    }
  });

  it("H8: multi-batch conflict reverts BOTH Batch 1 and aborted Batch 2 DOM control values unconditionally and renderPrefControlRow emits cfg-<key> + controlDomId", async () => {
    const { store } = createHeadlessStore({
      config: {
        kind: "device",
        day_brightness: 80,
        night_brightness: 30,
      },
      device_prefs: [
        {
          key: "day_brightness",
          label: "Bright brightness",
          section: "display",
          group_tier: null,
          domain: "number",
          value: 80,
          min: 1,
          max: 100,
          step: 1,
          unit: "%",
        },
        {
          key: "screensaver_mode",
          label: "Screensaver mode",
          section: "display",
          group_tier: "behavior",
          domain: "select",
          value: "docked_only",
          options: ["docked_only", "always", "never"],
        },
      ],
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });

    // 1. renderPrefControlRow emits id="cfg-<key>", for="cfg-<key>", and passes controlDomId into stageDeviceSetting
    const ssPref = store.entity.getPref("screensaver_mode")!;
    const rowTpl = renderPrefControlRow(store, ssPref);
    const rowHtml = flattenWithDirectives(rowTpl);
    assert.ok(rowHtml.includes("for=cfg-screensaver_mode") || rowHtml.includes('for="cfg-screensaver_mode"'));
    assert.ok(rowHtml.includes("id=cfg-screensaver_mode") || rowHtml.includes('id="cfg-screensaver_mode"'));
    // Invoke the @change handler inside the rendered select template to verify controlDomId is wired
    const stagedCalls: Array<{ key: string; value: unknown; controlDomId?: string }> = [];
    const origStage = store.entity.stageDeviceSetting.bind(store.entity);
    store.entity.stageDeviceSetting = (key, value, controlDomId, debounceMs) => {
      stagedCalls.push({ key, value, ...(controlDomId ? { controlDomId } : {}) });
      origStage(key, value, controlDomId, debounceMs);
    };
    const findChangeHandler = (node: unknown): ((ev: Event) => void) | null => {
      if (!node || typeof node !== "object") return null;
      if (Array.isArray(node)) {
        for (const it of node) {
          const h = findChangeHandler(it);
          if (h) return h;
        }
        return null;
      }
      const rec = node as { strings?: readonly string[]; values?: readonly unknown[] };
      if (Array.isArray(rec.strings) && Array.isArray(rec.values)) {
        for (let i = 0; i < rec.strings.length; i += 1) {
          if (rec.strings[i]?.includes("@change=") && typeof rec.values[i] === "function") {
            return rec.values[i] as (ev: Event) => void;
          }
          const nested = findChangeHandler(rec.values[i]);
          if (nested) return nested;
        }
      }
      return null;
    };
    const onSelectChange = findChangeHandler(rowTpl);
    assert.ok(onSelectChange, "expected @change handler on renderPrefControlRow select");
    onSelectChange({ currentTarget: { value: "never" } } as unknown as Event);
    assert.deepEqual(stagedCalls, [
      { key: "screensaver_mode", value: "never", controlDomId: "cfg-screensaver_mode" },
    ]);
    store.entity.stageDeviceSetting = origStage;
    store.entity.discardDeviceBucket("sub_desk");

    // 2. Multi-batch conflict: Batch 1 is in-flight, Batch 2 is pending; Batch 1 conflicts -> BOTH revert!
    let rejectBatch1!: (err: Error) => void;
    let saveCalls = 0;
    store.hass!.callWS = async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.type === "latter/device/command" && msg.command === "save_device_config") {
        saveCalls += 1;
        return await new Promise<T>((_resolve, reject) => {
          rejectBatch1 = reject;
        });
      }
      if (msg.type === "latter/system/get_state") {
        const refreshed = structuredClone(store.state!);
        refreshed.device_config_rev = 12;
        refreshed.config.day_brightness = 77;
        refreshed.config.night_brightness = 22;
        return refreshed as unknown as T;
      }
      return structuredClone(store.state!) as unknown as T;
    };

    store.entity.stageDeviceSetting("day_brightness", 95, "cfg-day_brightness", 60_000);
    const batch1Done = store.entity.flushDeviceBucket("sub_desk");
    // Wait a microtask so Batch 1 enters callWS, then stage Batch 2 while Batch 1 is in-flight
    await new Promise<void>((r) => setTimeout(r, 0));
    store.entity.stageDeviceSetting("night_brightness", 45, "cfg-night_brightness", 60_000);

    const conflictErr = new Error("Stale revision");
    (conflictErr as Error & { code?: string }).code = "conflict";
    rejectBatch1(conflictErr);
    await batch1Done;

    assert.equal(saveCalls, 1, "aborted Batch 2 must not fire after Batch 1 conflict");
    assert.deepEqual(store.pendingDomRevert?.controlIds, {
      "cfg-day_brightness": "77",
      "cfg-night_brightness": "22",
    });
  });

  it("H10: serializes concurrent Photo Frame updates and coalesces rapid Group Baseline, Area Fusion, and BLE scanner +1 dB trims without clobbering", async () => {
    // 1. Concurrent Photo Frame rotation + shuffle serialize sequentially via enqueueDeviceTask
    const { store } = createHeadlessStore({
      device_config_rev: 10,
      system_config_rev: 5,
      device_groups: [
        {
          id: "wall_panels",
          name: "Wall & Desk Panels",
          description: "",
          builtin: true,
          include_display: false,
          include_interface: true,
          device_config: { area_categories: "scene,light" },
        },
      ],
      live: {
        area_presence_grid: [
          {
            area_id: "kitchen",
            area_name: "Kitchen",
            fusion_mode: "weighted",
            fusion_threshold_pct: 50,
            fusion_sensors: ["binary_sensor.a"],
          },
        ],
      },
    });
    store.state!.system_devices[0]!.ble_survey_rows = [
      {
        scanner_source: "proxy_kitchen",
        scanner_name: "Kitchen Proxy",
        area_id: "kitchen",
        area_name: "Kitchen",
        raw_rssi: -60,
        offset_db: 0,
        effective_rssi: -60,
        distance_m: 2.0,
        age_seconds: 1,
        is_fresh: true,
        is_winner: true,
      },
    ];
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });

    let inFlightPhotoCalls = 0;
    let maxConcurrentPhotoCalls = 0;
    const photoOrder: Array<Record<string, unknown>> = [];
    const deferredResolvers: Array<() => void> = [];

    const sysCmdLog: Array<{ cmd: string; payload: Record<string, unknown> }> = [];

    store.hass!.callWS = async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.command === "set_device_photo_pool") {
        inFlightPhotoCalls += 1;
        maxConcurrentPhotoCalls = Math.max(maxConcurrentPhotoCalls, inFlightPhotoCalls);
        const p = structuredClone(msg.payload as Record<string, unknown>);
        photoOrder.push(p);
        await new Promise<void>((resolve) => {
          deferredResolvers.push(resolve);
        });
        inFlightPhotoCalls -= 1;
        const next = structuredClone(store.state!);
        next.device_config_rev += 1;
        return next as unknown as T;
      }
      if (msg.type === "latter/system/command") {
        const cmd = String(msg.command || "");
        const p = structuredClone(msg.payload as Record<string, unknown>);
        sysCmdLog.push({ cmd, payload: p });
        await new Promise<void>((resolve) => {
          deferredResolvers.push(resolve);
        });
        const next = structuredClone(store.state!);
        next.system_config_rev += 1;
        if (cmd === "set_ble_scanner_offset") {
          const offset = Number(p.offset_db ?? 0);
          next.system_devices[0]!.ble_survey_rows[0]!.offset_db = offset;
          next.system_devices[0]!.ble_survey_rows[0]!.effective_rssi = -60 + offset;
        } else if (cmd === "update_group_baseline") {
          const cfgPatch = (p.config || {}) as Record<string, unknown>;
          next.device_groups[0]!.device_config = {
            ...next.device_groups[0]!.device_config,
            ...cfgPatch,
          };
        } else if (cmd === "set_area_fusion") {
          const row = next.live.area_presence_grid![0]!;
          if (Array.isArray(p.sensors)) row.fusion_sensors = [...(p.sensors as string[])];
        }
        return next as unknown as T;
      }
      return structuredClone(store.state!) as unknown as T;
    };

    const p1 = setDevicePhotoPoolOp(store, {
      target: "screensaver",
      mode: "collection",
      collectionId: "__all__",
      cycleMinutes: 15,
    });
    const p2 = setDevicePhotoPoolOp(store, {
      target: "screensaver",
      mode: "collection",
      collectionId: "__all__",
      shuffle: false,
    });
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(photoOrder.length, 1, "second Photo Frame call must wait in deviceSaveChains");
    assert.equal(maxConcurrentPhotoCalls, 1);
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(photoOrder.length, 2);
    assert.equal(photoOrder[1]?.expected_config_rev, 11);
    deferredResolvers.shift()?.();
    await Promise.all([p1, p2]);
    assert.equal(maxConcurrentPhotoCalls, 1);

    // 2. Rapid BLE scanner +1 dB trims coalesce (0 -> 1 -> 2 -> 3 sends 1 then coalesced 3, never clobbering optimistic 3!)
    const t1 = setBleScannerOffsetOp(store, "proxy_kitchen", 1);
    await new Promise<void>((r) => setTimeout(r, 0));
    const t2 = setBleScannerOffsetOp(store, "proxy_kitchen", 2);
    const t3 = setBleScannerOffsetOp(store, "proxy_kitchen", 3);
    // Optimistic state is already 3 while request #1 (offset 1) is still in-flight!
    assert.equal(store.state!.system_devices[0]!.ble_survey_rows[0]!.offset_db, 3);
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    // Even after request #1 returned offset=1, optimistic pending 3 was re-applied and NOT clobbered!
    assert.equal(store.state!.system_devices[0]!.ble_survey_rows[0]!.offset_db, 3);
    deferredResolvers.shift()?.();
    await Promise.all([t1, t2, t3]);
    const bleCalls = sysCmdLog.filter((c) => c.cmd === "set_ble_scanner_offset");
    assert.deepEqual(
      bleCalls.map((c) => c.payload.offset_db),
      [1, 3],
    );

    // 3. Rapid Group Baseline pill updates coalesce without clobbering
    const g1 = store.groups.updateGroupBaseline("wall_panels", { area_categories: "scene,light,climate" });
    await new Promise<void>((r) => setTimeout(r, 0));
    const g2 = store.groups.updateGroupBaseline("wall_panels", { area_categories: "scene,light,climate,media" });
    const g3 = store.groups.updateGroupBaseline("wall_panels", { area_categories: "scene,light,climate,media,cover" });
    assert.equal(store.state!.device_groups[0]!.device_config?.area_categories, "scene,light,climate,media,cover");
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(store.state!.device_groups[0]!.device_config?.area_categories, "scene,light,climate,media,cover");
    deferredResolvers.shift()?.();
    await Promise.all([g1, g2, g3]);
    const grpCalls = sysCmdLog.filter((c) => c.cmd === "update_group_baseline");
    assert.equal(grpCalls.length, 2);
    assert.equal(
      (grpCalls[1]?.payload.config as Record<string, unknown>)?.area_categories,
      "scene,light,climate,media,cover",
    );

    // 4. Rapid Area Fusion pill toggles coalesce without clobbering
    const f1 = setAreaFusionOp(store, "kitchen", { sensors: ["binary_sensor.a", "binary_sensor.b"] });
    await new Promise<void>((r) => setTimeout(r, 0));
    const f2 = setAreaFusionOp(store, "kitchen", { sensors: ["binary_sensor.a", "binary_sensor.b", "binary_sensor.c"] });
    const f3 = setAreaFusionOp(store, "kitchen", { sensors: ["binary_sensor.a", "binary_sensor.c"] });
    assert.deepEqual(store.state!.live.area_presence_grid![0]!.fusion_sensors, [
      "binary_sensor.a",
      "binary_sensor.c",
    ]);
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.deepEqual(store.state!.live.area_presence_grid![0]!.fusion_sensors, [
      "binary_sensor.a",
      "binary_sensor.c",
    ]);
    deferredResolvers.shift()?.();
    await Promise.all([f1, f2, f3]);
    const fusionCalls = sysCmdLog.filter((c) => c.cmd === "set_area_fusion");
    assert.equal(fusionCalls.length, 2);
    assert.deepEqual(fusionCalls[1]?.payload.sensors, ["binary_sensor.a", "binary_sensor.c"]);
  });

  it("preserves internal_logs across incremental subscription pushes omitting internal_logs", () => {
    const { store } = createHeadlessStore();
    store.currentScope = "system";
    store.currentViewId = "system_tools";
    store.logsOpen = true;

    store.ingestPayload(
      {
        ...(store.state as StudioStatePayload),
        internal_logs: [
          {
            ts: "2026-12-31T08:00:00Z",
            level: "INFO",
            source: "custom_components.latter",
            message: "Initial log entry",
          },
        ],
      },
      true,
    );
    assert.equal(store.state?.internal_logs?.length, 1);

    const incremental = { ...(store.state as StudioStatePayload) };
    delete (incremental as { internal_logs?: unknown }).internal_logs;
    store.ingestPayload(incremental, true);

    assert.equal(store.state?.internal_logs?.length, 1);
    assert.equal(store.state?.internal_logs?.[0]?.message, "Initial log entry");

    store.ingestPayload(
      {
        ...(store.state as StudioStatePayload),
        internal_logs: [],
      },
      true,
    );
    assert.equal(store.state?.internal_logs?.length, 0);
  });

  it("passes expected_config_rev on resetDevice, importBackup(device), exportBackup, photo, security, and illuminance commands", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.activeSubentryId = "sub_desk";
    store.deviceSelected = true;

    await store.ws.resetDevice({
      subentryId: "sub_desk",
      deviceSettings: true,
      latterOptions: true,
      expectedConfigRev: 7,
    });
    assert.deepEqual(wsLog.at(-1), {
      type: "latter/device/command",
      command: "reset_device",
      subentry_id: "sub_desk",
      payload: {
        device_settings: true,
        latter_options: true,
        expected_config_rev: 7,
      },
      expected_config_rev: 7,
      studio_rev: STUDIO_REV,
    });

    await store.ws.importBackup({
      scope: "device",
      bundle: { scope: "device" },
      targetSubentryId: "sub_desk",
      expectedConfigRev: 7,
    });
    assert.equal(wsLog.at(-1)?.type, "latter/device/command");
    assert.equal(wsLog.at(-1)?.command, "import_device_backup");
    assert.equal(wsLog.at(-1)?.expected_config_rev, 7);

    await store.ws.exportBackup("device", "sub_desk");
    assert.equal(wsLog.at(-1)?.type, "latter/device/command");
    assert.equal(wsLog.at(-1)?.command, "export_device_backup");

    await store.ws.exportBackup("system");
    assert.equal(wsLog.at(-1)?.type, "latter/system/command");
    assert.equal(wsLog.at(-1)?.command, "export_system_backup");

    await createPhotoCollectionOp(store, "Family");
    const colCall = wsLog.find((m) => m.command === "create_photo_collection");
    assert.equal((colCall?.payload as Record<string, unknown>)?.expected_config_rev, 3);

    await store.tools.rotateSigningKey();
    const rotCall = wsLog.find((m) => m.command === "rotate_signing_key");
    assert.equal((rotCall?.payload as Record<string, unknown>)?.expected_config_rev, 3);

    await calibrateAreaIlluminanceOp(
      store,
      { calibratingIlluminanceAreas: new Set(), calibratingAllIlluminance: false },
      "office",
    );
    const calCall = wsLog.find((m) => m.command === "calibrate_area_illuminance");
    assert.equal((calCall?.payload as Record<string, unknown>)?.expected_config_rev, 3);
  });

  it("runConfirmedAction retains confirmModal open with modalError on failure and clears busy", async () => {
    const { store } = createHeadlessStore();
    store.openConfirm({
      title: "Delete collection?",
      consequence: "Removes collection.",
      confirmLabel: "Delete",
      danger: true,
      onConfirm: async () => {
        throw new Error("Simulated backend rejection");
      },
    });
    assert.equal(store.confirmModal.open, true);

    await store.runConfirmedAction();

    assert.equal(store.confirmModal.open, true);
    assert.equal(store.confirmModal.busy, false);
    assert.match(store.modalError, /Simulated backend rejection/);
    store.hostDisconnected();
  });

  it("retains backend-gated sections across incremental state frames and handles compact 4 Hz ble_survey_delta", () => {
    const { store, updateCount, resetUpdates } = createHeadlessStore({
      locale_strings: { "action.cancel": "Annuler" },
      ble_area_signatures: [
        {
          area_id: "kitchen",
          area_name: "Kitchen",
          has_ble_proxy: true,
          has_signature: true,
          scanner_count: 2,
          sample_count: 20,
          captured_at: "2026-11-24T12:00:00Z",
        },
      ],
      discovered_latter_devices: [
        {
          esphome_device_id: "esp_entry",
          node_name: "latter_entry",
          title: "Entry Panel",
          model_label: "Wall Panel",
          area_name: "Entryway",
          default_group: "wall_panels",
        },
      ],
      ignored_latter_devices: [
        {
          esphome_device_id: "esp_bench",
          node_name: "latter_bench",
          title: "Bench Node",
          model_label: "Bench Node",
          area_name: "Office",
          default_group: "wall_panels",
        },
      ],
      device_photo_previews: {
        wallpaper: {
          mode: "single",
          collection: "",
          collection_name: "",
          total_count: 1,
          previews: [{ id: "photo:desk_1", name: "Desk Sunset", kind: "uploaded" }],
        },
        screensaver: {
          mode: "off",
          collection: "",
          collection_name: "",
          total_count: 0,
          previews: [],
        },
      },
      live: {
        area_presence_grid: [
          {
            area_id: "kitchen",
            area_name: "Kitchen",
            is_occupied: true,
            confidence_pct: 92,
            occupant_names: ["Alex"],
          },
        ],
      },
    });
    store.deviceSelected = true;
    store.activeSubentryId = "sub_desk";
    store.state!.system_devices = store.state!.system_devices.map((d) =>
      d.subentry_id === "sub_desk"
        ? { ...d, prefs: { do_not_disturb: false, auto_brightness_mode: "ambient_light" } }
        : d.subentry_id === "sub_pocket"
          ? { ...d, prefs: { do_not_disturb: true, auto_brightness_mode: "time_schedule" } }
          : d,
    );

    const compactSameDevice = {
      ...structuredClone(store.state!),
      locale_strings: undefined,
      discovered_latter_devices: undefined,
      ignored_latter_devices: undefined,
      device_photo_previews: undefined,
    } as unknown as StudioStatePayload;
    store.ingestPayload(compactSameDevice, false);

    assert.deepEqual(store.state?.locale_strings, { "action.cancel": "Annuler" });
    assert.ok(store.groups.getBatchControls().some((c) => c.pref_key === "do_not_disturb"));
    assert.equal(store.state?.discovered_latter_devices?.[0]?.esphome_device_id, "esp_entry");
    assert.equal(store.state?.ignored_latter_devices?.[0]?.esphome_device_id, "esp_bench");
    assert.equal(store.state?.device_photo_previews?.wallpaper.previews[0]?.id, "photo:desk_1");

    const mismatchedPush = {
      ...structuredClone(store.state!),
      subentry_id: "sub_pocket",
      locale_strings: undefined,
      discovered_latter_devices: undefined,
      ignored_latter_devices: undefined,
      device_photo_previews: undefined,
    } as unknown as StudioStatePayload;
    store.ingestPayload(mismatchedPush, false);

    assert.equal(store.state?.subentry_id, "sub_desk");
    assert.equal(store.state?.device_photo_previews?.wallpaper.previews[0]?.id, "photo:desk_1");
    assert.ok(store.groups.getBatchControls().length > 10);
    assert.equal(store.state?.discovered_latter_devices?.[0]?.esphome_device_id, "esp_entry");
    assert.equal(store.state?.ignored_latter_devices?.[0]?.esphome_device_id, "esp_bench");

    store.activeSubentryId = "sub_pocket";
    const switchedPush = {
      ...structuredClone(store.state!),
      subentry_id: "sub_pocket",
      device_photo_previews: undefined,
      locale_strings: undefined,
      discovered_latter_devices: undefined,
      ignored_latter_devices: undefined,
    } as unknown as StudioStatePayload;
    store.ingestPayload(switchedPush, false);

    assert.equal(store.state?.subentry_id, "sub_pocket");
    assert.equal(store.state?.device_photo_previews, undefined);
    assert.deepEqual(store.state?.locale_strings, { "action.cancel": "Annuler" });
    assert.ok(store.groups.getBatchControls().length > 10);

    const preDeltaPresenceGrid = store.state?.live.area_presence_grid;
    const preDeltaSignatures = store.state?.ble_area_signatures;
    store.bleSurveySubentryId = "sub_desk";
    store.bleLiveStreamActive = true;
    resetUpdates();
    store.applyBleSurveyDelta({
      type: "ble_survey_delta",
      subentry_id: "sub_desk",
      ble_packets_seen: 42,
      ble_survey_rows: [
        {
          scanner_source: "proxy_kitchen",
          scanner_name: "Kitchen Proxy",
          area_id: "kitchen",
          area_name: "Kitchen",
          raw_rssi: -46,
          offset_db: 0,
          effective_rssi: -46,
          distance_m: 0.9,
          age_seconds: 0,
          is_fresh: true,
          is_winner: true,
        },
      ],
    });

    assert.equal(updateCount(), 1);
    const deskDev = store.state?.system_devices.find((d) => d.subentry_id === "sub_desk");
    assert.equal(deskDev?.ble_packets_seen, 42);
    assert.equal(deskDev?.ble_survey_rows[0]?.effective_rssi, -46);
    assert.equal(store.state?.live.area_presence_grid, preDeltaPresenceGrid);
    assert.equal(store.state?.ble_area_signatures, preDeltaSignatures);

    store.bleLiveStreamActive = false;
    resetUpdates();
    store.applyBleSurveyDelta({
      type: "ble_survey_delta",
      subentry_id: "sub_desk",
      ble_packets_seen: 99,
      ble_survey_rows: [],
    });
    assert.equal(updateCount(), 0);
  });

});
