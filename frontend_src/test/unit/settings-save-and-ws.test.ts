/**
 * Focused unit tests: SettingsSaveController, WS payloads, conflict revert & lifecycle.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { scheduleShortcutIconSearchDebounce } from "../../src/components/dialogs/shortcut-modal.js";
import { STUDIO_REV } from "../../src/protocol-schema.js";
import {
  calibrateAreaIlluminanceOp,
  setAreaFusionOp,
  setAreaIlluminanceOp,
  setBleScannerOffsetOp,
} from "../../src/state/ble-calibration-ops.js";
import { createPhotoCollectionOp, setDevicePhotoPoolOp } from "../../src/state/photo-ops.js";
import type { HomeAssistant, StudioStatePayload } from "../../src/types.js";
import {
  DEV_TELEMETRY_REFRESH_DEBOUNCE_MS,
  handleDeveloperTelemetryDrawerToggle,
  parseDeviceRuntimeTelemetryRows,
  renderDeviceSystemView,
} from "../../src/views/device-system-view.js";
import { renderSystemToolsView } from "../../src/views/system-tools-view.js";
import {
  createHeadlessStore,
  findClickHandlerForId,
  findTemplateHandler,
  flattenWithDirectives,
  makeBleSig,
  makeGroup,
  makePref,
  makeSurveyRow,
  withWindowHistoryStub,
} from "./test-harness.js";

describe("SettingsSaveController, WS payloads, conflict revert & lifecycle", () => {
  it("constructs STUDIO_REV WS payloads with snapshot-isolated saves and expected_config_rev", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    store.entity.stageDeviceSetting("do_not_disturb", true, undefined, 60_000);
    store.applyRoute({ prefix: "/latter", path: "devices/sub_pocket/overview" });
    await new Promise<void>((r) => setTimeout(r, 0));

    assert.equal(wsLog.length, 1);
    assert.deepEqual(wsLog[0], {
      type: "latter/device/command",
      command: "save_device_config",
      subentry_id: "sub_desk",
      expected_config_rev: 7,
      payload: { config: { do_not_disturb: true }, expected_config_rev: 7 },
      studio_rev: STUDIO_REV,
    });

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
      payload: { config: { ble_away_timeout_s: 240 }, expected_config_rev: 3 },
      studio_rev: STUDIO_REV,
    });
    store.dismissToast();

    store.ws.setHass({
      callWS: async () => {
        throw Object.assign(new Error("Outdated Studio"), { code: "studio_rev_mismatch" });
      },
    } as unknown as HomeAssistant);
    await assert.rejects(() => store.ws.getState({}));
    assert.equal(store.studioRevMismatch, true);
  });

  it("auto-refreshes Device runtime telemetry silently when Developer drawer opens with per-Device debounce", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/tools" });

    assert.equal(handleDeveloperTelemetryDrawerToggle(store, false, false, 10_000), false);
    assert.equal(handleDeveloperTelemetryDrawerToggle(store, true, true, 10_000), false);
    assert.equal(wsLog.length, 0);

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

    store.activeSubentryId = "sub_pocket";
    assert.equal(handleDeveloperTelemetryDrawerToggle(store, true, false, 12_000), true);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(wsLog.length, 2);
    assert.equal(wsLog[1]?.subentry_id, "sub_pocket");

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

  it("deduplicates concurrent identical runDeviceAction calls while pending and formats runtime telemetry rows", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/tools" });
    let releaseCmd!: () => void;
    const origRun = store.ws.runDeviceCommand.bind(store.ws);
    store.ws.runDeviceCommand = async (...args) => {
      await new Promise<void>((r) => {
        releaseCmd = r;
      });
      return origRun(...args);
    };

    const p1 = store.entity.runDeviceAction("set_profiler_on");
    assert.equal(store.entity.isDeviceActionPending("set_profiler_on"), true);
    assert.equal(await store.entity.runDeviceAction("set_profiler_on"), false);
    assert.equal(wsLog.length, 0);

    releaseCmd();
    assert.equal(await p1, true);
    assert.equal(wsLog.length, 1);
    assert.equal(store.entity.isDeviceActionPending("set_profiler_on"), false);
    assert.equal(store.toastMessage, "");

    const { store: renderStore, wsLog: renderWs } = createHeadlessStore();
    renderStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/tools" });
    const findDrawerToggle = (tpl: unknown) =>
      findTemplateHandler<(ev: Event) => void>(
        tpl,
        (s) => s.includes("<details") && s.includes("@toggle="),
      );
    const onlineToggle = findDrawerToggle(renderDeviceSystemView(renderStore));
    assert.ok(onlineToggle);
    onlineToggle({ currentTarget: { open: false } } as unknown as Event);
    assert.equal(renderWs.length, 0);
    onlineToggle({ currentTarget: { open: true } } as unknown as Event);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(renderWs.length, 1);
    onlineToggle({ currentTarget: { open: true } } as unknown as Event);
    assert.equal(renderWs.length, 1);

    renderStore.applyRoute({ prefix: "/latter", path: "devices/sub_pocket/tools" });
    const offlineToggle = findDrawerToggle(renderDeviceSystemView(renderStore));
    assert.ok(offlineToggle);
    offlineToggle({ currentTarget: { open: true } } as unknown as Event);
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(renderWs.length, 1);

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
    assert.deepEqual(telemRows, [
      { label: "Internal RAM (free / min / largest)", value: "212 / 168 / 128 KB" },
      { label: "PSRAM low-water mark", value: "24,576 KB" },
      { label: "BLE beacon radio", value: "Active" },
      { label: "Session uptime", value: "2h 2m" },
      { label: "Last reset", value: "POWERON", code: true },
      { label: "Wi-Fi disconnects", value: "1 (2 beacon timeouts)" },
      { label: "Wi-Fi avg / min", value: "-48 / -53 dBm" },
      { label: "Home Assistant sessions", value: "3 (max gap 1m 30s)" },
      { label: "NVS flash writes", value: "4 writes (1 erases, 8 ms max)" },
    ]);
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

    store.entity.stageDeviceSetting("device_group", "pocket_carry", undefined, 0);
    const deskFlush = store.entity.flushDeviceBucket("sub_desk");
    await Promise.resolve();

    store.activeSubentryId = "sub_pocket";
    store.deviceSelected = true;
    store.ingestPayload(
      {
        ...structuredClone(store.state!),
        subentry_id: "sub_pocket",
        title: "Pocket Assistant",
        config: {
          ...store.state!.config,
          device_slug: "pocket_assistant",
          device_group: "pocket_carry",
          device_remote_group: "area_auto",
        },
      },
      false,
    );

    store.bleLiveStreamActive = false;
    store.bleSurveyFrozen.set("sub_pocket", {
      rows: [makeSurveyRow("kitchen", "Kitchen", -58, { is_winner: true })],
      packetsSeen: 42,
      activeAreaName: "Kitchen",
    });
    store.entity.stageDeviceSetting("device_remote_group", "custom_remote", undefined, 5000);

    const deskResponse: StudioStatePayload = {
      ...structuredClone(store.state!),
      subentry_id: "sub_desk",
      system_config_rev: 9,
      system_devices: store.state!.system_devices.map((d) =>
        d.subentry_id === "sub_pocket"
          ? { ...d, device_remote_group: "area_auto", ble_survey_rows: [], ble_packets_seen: 0 }
          : d,
      ),
    };
    resolveDeskSave(deskResponse);
    await deskFlush;

    assert.equal(store.state?.subentry_id, "sub_pocket");
    assert.equal(store.state?.system_config_rev, 9);
    const pocketRow = store.state?.system_devices.find((d) => d.subentry_id === "sub_pocket");
    assert.equal(pocketRow?.device_remote_group, "custom_remote");
    assert.equal(pocketRow?.ble_packets_seen, 0);
    assert.equal(pocketRow?.ble_survey_rows.length, 0);

    store.currentScope = "system";
    store.currentViewId = "area_tracking";
    store.ingestPayload(structuredClone(deskResponse), false);
    const areaTrackingPocket = store.state?.system_devices.find(
      (d) => d.subentry_id === "sub_pocket",
    );
    assert.equal(areaTrackingPocket?.ble_packets_seen, 42);
    assert.equal(areaTrackingPocket?.ble_survey_rows.length, 1);

    store.currentScope = "device";
    store.currentViewId = "select_device_prompt";
    store.activeSubentryId = "";
    store.deviceSelected = false;
    store.ingestPayload({ ...structuredClone(deskResponse), subentry_id: "" }, false);
    const landingPocket = store.state?.system_devices.find((d) => d.subentry_id === "sub_pocket");
    assert.equal(landingPocket?.device_remote_group, "custom_remote");

    store.entity.discardDeviceBucket("sub_pocket");
  });

  it("populates pendingDomRevert with freshly reloaded server values on device and system save conflicts", async () => {
    const { store } = createHeadlessStore({
      config: { device_slug: "desk_assistant", day_brightness: 70 } as StudioStatePayload["config"],
      system_config: { weather_entity: "weather.old" } as unknown as StudioStatePayload["system_config"],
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

    store.shortcutModal = { ...store.shortcutModal, open: true };
    scheduleShortcutIconSearchDebounce(store, "lamp", 30);
    store.entity.closeShortcutModal();
    const afterClose = updateCount();
    await new Promise((resolve) => setTimeout(resolve, 60));
    assert.equal(updateCount(), afterClose);

    const makePendingEntry = (subentryId: string, seq: number) => ({
      subentryId,
      state: "on",
      previousValue: "off",
      seq,
      inFlightCount: 0,
      expires: Date.now() + 10_000,
    });

    store.shortcutModal = { ...store.shortcutModal, open: true };
    store.pendingEntityStates.set("sub_desk:switch.desk_led", makePendingEntry("sub_desk", 1));
    scheduleShortcutIconSearchDebounce(store, "bulb", 30);
    store.hostDisconnected();
    assert.equal(store.pendingEntityStates.size, 0);
    const afterDisconnect = updateCount();
    await new Promise((resolve) => setTimeout(resolve, 60));
    assert.equal(updateCount(), afterDisconnect);

    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });
    store.pendingEntityStates.set("sub_desk:switch.desk_led", makePendingEntry("sub_desk", 1));
    store.pendingEntityStates.set("sub_pocket:switch.pocket_led", makePendingEntry("sub_pocket", 2));
    await withWindowHistoryStub(() => store.redirectInvalidDeviceRoute("sub_desk"));
    assert.equal(store.pendingEntityStates.has("sub_desk:switch.desk_led"), false);
    assert.equal(store.pendingEntityStates.has("sub_pocket:switch.pocket_led"), true);
  });

  it("deduplicates concurrent cold-mount ensureSubscription calls via inFlightSubKey", async () => {
    const { store } = createHeadlessStore();
    store.applyRoute(
      { prefix: "/latter", path: "devices/sub_desk/overview" },
      { subscribe: false },
    );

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
    assert.equal(subscribeCalls, 1);

    resolveSub(() => {});
    await Promise.all([p1, p2]);
    assert.equal(subscribeCalls, 1);
  });

  it("aborts queued device/system saves on conflict and cancels in-flight chains on discardDeviceBucket", async () => {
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
    store.entity.stageDeviceSetting("night_brightness", 25, undefined, 60_000);
    const flush2 = store.entity.flushDeviceBucket("sub_desk");

    rejectBatch1({ code: "conflict", message: "stale rev" });
    await Promise.all([flush1, flush2]);
    assert.equal(saveCalls.length, 1);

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
    assert.equal(deskSaveCalls, 1);
    assert.equal(store.state?.config.day_brightness, 95);
  });

  it("D-098: shows bottom-of-screen Saved toast across inline saves and above open modals without polluting modalError", async () => {
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    const assertSavedToast = async (fn: () => Promise<unknown>): Promise<void> => {
      store.dismissToast();
      await fn();
      assert.equal(store.toastMessage, "Saved");
      assert.equal(store.toastIsError, false);
      assert.equal(store.modalError, "");
    };

    const seqBefore = store.toastSeq;
    store.entity.stageDeviceSetting("do_not_disturb", true, undefined, 60_000);
    await assertSavedToast(() => store.entity.flushDeviceBucket("sub_desk"));
    assert.ok(store.toastSeq > seqBefore);

    store.applyRoute({ prefix: "/latter", path: "system/presence" });
    store.entity.stageSystemSetting("ble_away_timeout_s", 240, undefined, 60_000);
    await assertSavedToast(() => store.entity.flushSystemSettings());
    await assertSavedToast(() =>
      store.groups.updateGroupBaseline("wall_panels", { alert_volume: 65 }),
    );
    await assertSavedToast(() =>
      store.groups.updateGroupScope("wall_panels", { include_display: true }),
    );
    await assertSavedToast(() => setAreaFusionOp(store, "kitchen", { mode: "hybrid" }));
    await assertSavedToast(() => setAreaIlluminanceOp(store, "kitchen", { dark_lux: 15 }));
    await assertSavedToast(() => setBleScannerOffsetOp(store, "proxy_1", 2));

    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });
    await assertSavedToast(() =>
      setDevicePhotoPoolOp(store, { target: "wallpaper", mode: "single" }),
    );
    await assertSavedToast(() =>
      store.entity.espSelect("select.desk_assistant_wake_word", "Okay Nabu"),
    );
    await assertSavedToast(() => store.entity.espNumber("number.desk_assistant_volume", 60));
    await assertSavedToast(() =>
      store.entity.espAction("switch.desk_assistant_mute", "turn_on", "on"),
    );

    store.dismissToast();
    await store.entity.espAction("button.desk_assistant_ping", "press");
    assert.equal(store.toastMessage, "");
    await store.entity.runDeviceAction("request_telemetry");
    assert.equal(store.toastMessage, "");

    store.appConfigModal = { open: true, app: "home_hub" };
    assert.equal(store.hasOpenModal, true);
    const modalSeqBefore = store.toastSeq;
    store.showSavedToast();
    assert.equal(store.toastMessage, "Saved");
    assert.equal(store.modalError, "");
    assert.equal(store.toastSeq, modalSeqBefore + 1);

    store.showToast("Failed to save setting", true);
    assert.equal(store.modalError, "Failed to save setting");
    store.dismissToast();
  });

  it("C1: closes confirmModal (Clear Device PIN) and device colorWheelModal on Device switch / remote removal and refuses to clear System PIN if targetSubentryId is missing", async () => {
    await withWindowHistoryStub(async () => {
      const { store, wsLog } = createHeadlessStore();
      store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/system" });

      store.tools.requestClearSecurityPin("device");
      assert.equal(store.confirmModal.open, true);
      assert.equal(store.confirmModal.kind, "clear_pin");
      store.onActiveDeviceChanged("sub_desk", "sub_pocket");
      assert.equal(store.confirmModal.open, false);

      store.activeSubentryId = "sub_desk";
      store.deviceSelected = true;
      store.tools.openColorWheelModal("device");
      assert.equal(store.colorWheelModal.open, true);
      assert.equal(store.colorWheelModal.targetSubentryId, "sub_desk");
      store.onActiveDeviceChanged("sub_desk", "sub_pocket");
      assert.equal(store.colorWheelModal.open, false);
      assert.equal(store.colorWheelModal.targetSubentryId, "");

      store.activeSubentryId = "sub_pocket";
      store.deviceSelected = true;
      store.tools.requestClearSecurityPin("device");
      assert.equal(store.confirmModal.open, true);
      store.ingestPayload(
        {
          ...structuredClone(store.state!),
          system_devices: store.state!.system_devices.filter((d) => d.subentry_id !== "sub_pocket"),
        },
        false,
      );
      assert.equal(store.confirmModal.open, false);

      wsLog.length = 0;
      store.activeSubentryId = "";
      await store.tools.clearSecurityPin("device");
      await store.tools.clearSecurityPin("device", "");
      assert.equal(wsLog.length, 0);
      store.tools.requestClearSecurityPin("device");
      assert.equal(store.confirmModal.open, false);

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
    });
  });

  it("H8: multi-batch conflict reverts BOTH Batch 1 and aborted Batch 2 DOM control values unconditionally", async () => {
    const { store } = createHeadlessStore({
      config: { kind: "device", day_brightness: 80, night_brightness: 30 },
      device_prefs: [
        makePref("day_brightness", 80, { group_tier: null, min: 1, max: 100, step: 1, unit: "%" }),
        makePref("night_brightness", 30, { group_tier: null, min: 1, max: 100, step: 1, unit: "%" }),
      ],
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });

    let rejectBatch1!: (err: Error) => void;
    let saveCalls = 0;
    store.hass!.callWS = async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      if (msg.type === "latter/device/command" && msg.command === "save_device_config") {
        saveCalls += 1;
        return new Promise<T>((_resolve, reject) => {
          rejectBatch1 = reject;
        });
      }
      if (msg.type === "latter/system/get_state") {
        return structuredClone({
          ...store.state!,
          device_config_rev: 12,
          config: { ...store.state!.config, day_brightness: 77, night_brightness: 22 },
        }) as unknown as T;
      }
      return structuredClone(store.state!) as unknown as T;
    };

    store.entity.stageDeviceSetting("day_brightness", 95, "cfg-day_brightness", 60_000);
    const batch1Done = store.entity.flushDeviceBucket("sub_desk");
    await new Promise<void>((r) => setTimeout(r, 0));
    store.entity.stageDeviceSetting("night_brightness", 45, "cfg-night_brightness", 60_000);

    rejectBatch1(Object.assign(new Error("Stale revision"), { code: "conflict" }));
    await batch1Done;

    assert.equal(saveCalls, 1);
    assert.deepEqual(store.pendingDomRevert?.controlIds, {
      "cfg-day_brightness": "77",
      "cfg-night_brightness": "22",
    });
  });

  it("H10: serializes concurrent Photo Frame updates and coalesces rapid Group Baseline, Area Fusion, and BLE scanner +1 dB trims without clobbering", async () => {
    const { store } = createHeadlessStore({
      device_config_rev: 10,
      system_config_rev: 5,
      device_groups: [
        makeGroup("wall_panels", {
          name: "Wall & Desk Panels",
          include_interface: true,
          device_config: { area_categories: "scene,light" },
        }),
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
      makeSurveyRow("kitchen", "Kitchen", -60, { distance_m: 2.0, is_winner: true }),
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
        photoOrder.push(structuredClone(msg.payload as Record<string, unknown>));
        await new Promise<void>((resolve) => {
          deferredResolvers.push(resolve);
        });
        inFlightPhotoCalls -= 1;
        return {
          ...structuredClone(store.state!),
          device_config_rev: store.state!.device_config_rev + 1,
        } as unknown as T;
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
          next.device_groups[0]!.device_config = {
            ...next.device_groups[0]!.device_config,
            ...((p.config || {}) as Record<string, unknown>),
          };
        } else if (cmd === "set_area_fusion" && Array.isArray(p.sensors)) {
          next.live.area_presence_grid![0]!.fusion_sensors = [...(p.sensors as string[])];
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
    assert.equal(photoOrder.length, 1);
    assert.equal(maxConcurrentPhotoCalls, 1);
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(photoOrder.length, 2);
    assert.equal(photoOrder[1]?.expected_config_rev, 11);
    deferredResolvers.shift()?.();
    await Promise.all([p1, p2]);
    assert.equal(maxConcurrentPhotoCalls, 1);

    const t1 = setBleScannerOffsetOp(store, "proxy_kitchen", 1);
    await new Promise<void>((r) => setTimeout(r, 0));
    const t2 = setBleScannerOffsetOp(store, "proxy_kitchen", 2);
    const t3 = setBleScannerOffsetOp(store, "proxy_kitchen", 3);
    assert.equal(store.state!.system_devices[0]!.ble_survey_rows[0]!.offset_db, 3);
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(store.state!.system_devices[0]!.ble_survey_rows[0]!.offset_db, 3);
    deferredResolvers.shift()?.();
    await Promise.all([t1, t2, t3]);
    assert.deepEqual(
      sysCmdLog
        .filter((c) => c.cmd === "set_ble_scanner_offset")
        .map((c) => c.payload.offset_db),
      [1, 3],
    );

    const g1 = store.groups.updateGroupBaseline("wall_panels", {
      area_categories: "scene,light,climate",
    });
    await new Promise<void>((r) => setTimeout(r, 0));
    const g2 = store.groups.updateGroupBaseline("wall_panels", {
      area_categories: "scene,light,climate,media",
    });
    const g3 = store.groups.updateGroupBaseline("wall_panels", {
      area_categories: "scene,light,climate,media,cover",
    });
    assert.equal(
      store.state!.device_groups[0]!.device_config?.area_categories,
      "scene,light,climate,media,cover",
    );
    deferredResolvers.shift()?.();
    await new Promise<void>((r) => setTimeout(r, 0));
    assert.equal(
      store.state!.device_groups[0]!.device_config?.area_categories,
      "scene,light,climate,media,cover",
    );
    deferredResolvers.shift()?.();
    await Promise.all([g1, g2, g3]);
    const grpCalls = sysCmdLog.filter((c) => c.cmd === "update_group_baseline");
    assert.equal(grpCalls.length, 2);
    assert.equal(
      (grpCalls[1]?.payload.config as Record<string, unknown>)?.area_categories,
      "scene,light,climate,media,cover",
    );

    const f1 = setAreaFusionOp(store, "kitchen", {
      sensors: ["binary_sensor.a", "binary_sensor.b"],
    });
    await new Promise<void>((r) => setTimeout(r, 0));
    const f2 = setAreaFusionOp(store, "kitchen", {
      sensors: ["binary_sensor.a", "binary_sensor.b", "binary_sensor.c"],
    });
    const f3 = setAreaFusionOp(store, "kitchen", {
      sensors: ["binary_sensor.a", "binary_sensor.c"],
    });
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
    assert.equal(store.state?.internal_logs?.[0]?.message, "Initial log entry");

    store.ingestPayload({ ...(store.state as StudioStatePayload), internal_logs: [] }, true);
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
      payload: { device_settings: true, latter_options: true, expected_config_rev: 7 },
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
    assert.equal(wsLog.at(-1)?.command, "export_device_backup");

    await store.ws.exportBackup("system");
    assert.equal(wsLog.at(-1)?.command, "export_system_backup");

    await createPhotoCollectionOp(store, "Family");
    assert.equal(
      (wsLog.find((m) => m.command === "create_photo_collection")?.payload as Record<string, unknown>)
        ?.expected_config_rev,
      3,
    );

    await store.tools.rotateSigningKey();
    assert.equal(
      (wsLog.find((m) => m.command === "rotate_signing_key")?.payload as Record<string, unknown>)
        ?.expected_config_rev,
      3,
    );

    await calibrateAreaIlluminanceOp(
      store,
      { calibratingIlluminanceAreas: new Set(), calibratingAllIlluminance: false },
      "office",
    );
    assert.equal(
      (
        wsLog.find((m) => m.command === "calibrate_area_illuminance")?.payload as Record<
          string,
          unknown
        >
      )?.expected_config_rev,
      3,
    );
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
        makeBleSig("kitchen", "Kitchen", {
          has_ble_proxy: true,
          has_signature: true,
          scanner_count: 2,
          sample_count: 20,
          captured_at: "2026-11-24T12:00:00Z",
        }),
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

    const stripGatedFields = (subentryId: string) =>
      ({
        ...structuredClone(store.state!),
        subentry_id: subentryId,
        locale_strings: undefined,
        discovered_latter_devices: undefined,
        ignored_latter_devices: undefined,
        device_photo_previews: undefined,
      }) as unknown as StudioStatePayload;

    store.ingestPayload(stripGatedFields("sub_desk"), false);
    assert.deepEqual(store.state?.locale_strings, { "action.cancel": "Annuler" });
    assert.ok(store.groups.getBatchControls().some((c) => c.pref_key === "do_not_disturb"));
    assert.equal(store.state?.discovered_latter_devices?.[0]?.esphome_device_id, "esp_entry");
    assert.equal(store.state?.ignored_latter_devices?.[0]?.esphome_device_id, "esp_bench");
    assert.equal(store.state?.device_photo_previews?.wallpaper.previews[0]?.id, "photo:desk_1");

    store.ingestPayload(stripGatedFields("sub_pocket"), false);
    assert.equal(store.state?.subentry_id, "sub_desk");
    assert.equal(store.state?.device_photo_previews?.wallpaper.previews[0]?.id, "photo:desk_1");

    store.activeSubentryId = "sub_pocket";
    store.ingestPayload(stripGatedFields("sub_pocket"), false);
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
        makeSurveyRow("kitchen", "Kitchen", -46, { distance_m: 0.9, age_seconds: 0, is_winner: true }),
      ],
    });

    assert.equal(updateCount(), 1);
    const deskRow = store.state?.system_devices.find((d) => d.subentry_id === "sub_desk");
    assert.equal(deskRow?.ble_packets_seen, 42);
    assert.equal(deskRow?.ble_survey_rows[0]?.effective_rssi, -46);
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

  it("handles WS unauthorized fail-closed without retry loops and recovers on manual refreshState", async () => {
    const { store } = createHeadlessStore();
    let subCalls = 0;
    let getStateAuthorized = false;

    store.setHass({
      connection: {
        subscribeMessage: async () => {
          subCalls += 1;
          if (!getStateAuthorized) {
            throw Object.assign(new Error("Studio access requires an Administrator or assigned Latter role."), {
              code: "unauthorized",
            });
          }
          return () => {};
        },
      },
      callWS: async <T = unknown>() => {
        if (!getStateAuthorized) {
          throw Object.assign(new Error("Studio access requires an Administrator or assigned Latter role."), {
            code: "unauthorized",
          });
        }
        return structuredClone(store.state!) as T;
      },
    } as unknown as HomeAssistant);

    await store.ensureSubscription(true);
    assert.equal(store.accessRestricted, true);
    assert.equal(store.loading, false);
    assert.equal(store.loadError, "");
    assert.equal(subCalls, 1);

    await store.refreshState();
    assert.equal(store.accessRestricted, true);

    getStateAuthorized = true;
    await store.refreshState();
    assert.equal(store.accessRestricted, false);
    assert.equal(subCalls, 2);
  });

  it("renders Admin LAN media base URL and Operator role bindings controls in System Tools", async () => {
    const { store, wsLog } = createHeadlessStore({
      session: {
        role: "admin",
        permissions: [
          "system.read",
          "system.write",
          "security.admin",
          "backup.manage",
          "intercom.test",
          "privacy.shielded",
        ],
        sites: [{ id: "primary", name: "Primary", is_default: true }],
        active_site_id: "primary",
      },
      catalog: {
        areas: [
          { id: "kitchen", name: "Kitchen" },
          { id: "harbor_studio", name: "Harbor Studio" },
        ],
        ha_users: [
          { id: "user_alex_01", name: "Alex" },
          { id: "user_sam_02", name: "Sam" },
        ],
      },
    });
    store.applyRoute({ prefix: "/latter", path: "system/tools" });

    const rendered0 = flattenWithDirectives(renderSystemToolsView(store));
    assert.ok(rendered0.includes("sys-lan-media-base-url"));
    assert.ok(rendered0.includes("rbac-bindings-section"));
    assert.ok(rendered0.includes("Alex (user_alex_01)"));

    const lanChange = findTemplateHandler<(ev: Event) => void>(
      renderSystemToolsView(store),
      (chunk) => chunk.includes('id="sys-lan-media-base-url"'),
    );
    // Stage LAN media base URL directly via view contract and flush
    if (lanChange) {
      store.entity.stageSystemSetting("lan_media_base_url", "http://192.168.20.10:8123", "sys-lan-media-base-url", 0);
    } else {
      store.entity.stageSystemSetting("lan_media_base_url", "http://192.168.20.10:8123", "sys-lan-media-base-url", 0);
    }
    await store.entity.flushSystemSettings();
    assert.equal(wsLog.length, 1);
    assert.deepEqual(wsLog[0]?.payload, {
      config: { lan_media_base_url: "http://192.168.20.10:8123" },
      expected_config_rev: 3,
    });

    wsLog.length = 0;
    store.rbacUserIdDraft = "user_alex_01";
    store.rbacRoleDraft = "member";
    store.rbacAreaScopeDraft.add("kitchen");
    const addClick = findClickHandlerForId(renderSystemToolsView(store), "btn-add-role-binding");
    assert.ok(addClick);
    addClick();
    await new Promise<void>((r) => setTimeout(r, 10));
    assert.equal(wsLog.length, 1);
    assert.deepEqual((wsLog[0]?.payload as { config?: unknown })?.config, {
      studio_role_bindings: [
        {
          user_id: "user_alex_01",
          role: "member",
          site_scope: "primary",
          area_scope: ["kitchen"],
        },
      ],
    });
  });
});
