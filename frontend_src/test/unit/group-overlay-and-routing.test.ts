/**
 * Focused unit tests: group-overlay, URL routing & pending entity state controllers.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  applyDevicePatchToPayload,
  isCatalogItemSupported,
  mergePersistedWithBlankSlots,
  overlayPendingBlankListSlots,
  overlayPendingDeviceSummariesOnSystemDevices,
  overlayPendingEntityStates,
} from "../../src/state/group-overlay.js";
import { deviceHasView } from "../../src/state/routing.js";
import type { StudioStatePayload } from "../../src/types.js";
import { renderDeviceSystemView } from "../../src/views/device-system-view.js";
import {
  bleTagDev,
  createHeadlessStore,
  flattenTemplate,
  makePref,
  withWindowHistoryStub,
} from "./test-harness.js";

async function withMinimalDomGlobals<T>(fn: () => Promise<T>): Promise<T> {
  const keys = ["HTMLElement", "customElements", "document", "CSSStyleSheet"] as const;
  const saved = keys.map((k) => [k, Object.getOwnPropertyDescriptor(globalThis, k)] as const);
  const registry = new Map<string, unknown>();

  if (!saved[0]![1]) {
    Object.defineProperty(globalThis, "HTMLElement", {
      configurable: true,
      value: class {
        isConnected = true;
        shadowRoot: unknown = null;
        attachShadow() {
          return {};
        }
        setAttribute() {}
        removeAttribute() {}
        toggleAttribute() {}
      },
    });
  }
  if (!saved[1]![1]) {
    Object.defineProperty(globalThis, "customElements", {
      configurable: true,
      value: {
        get: (name: string) => registry.get(name),
        define: (name: string, ctor: unknown) => {
          registry.set(name, ctor);
        },
      },
    });
  }
  if (!saved[2]![1]) {
    Object.defineProperty(globalThis, "document", {
      configurable: true,
      value: { adoptedStyleSheets: [], title: "" },
    });
  }
  if (!saved[3]![1]) {
    Object.defineProperty(globalThis, "CSSStyleSheet", {
      configurable: true,
      value: class {
        replaceSync() {}
      },
    });
  }
  try {
    return await fn();
  } finally {
    for (const [k, desc] of saved) {
      if (!desc) delete (globalThis as Record<string, unknown>)[k];
    }
  }
}

describe("group-overlay, URL routing & pending entity state controllers", () => {
  it("never detaches a Device to Custom on group_tier=null keys (do_not_disturb, bedtime_active) while detaching on enforced keys", () => {
    const { store } = createHeadlessStore();
    const payload = structuredClone(store.state!);

    applyDevicePatchToPayload(payload, { do_not_disturb: true });
    assert.equal(payload.config.do_not_disturb, true);
    assert.equal(payload.config.device_group, "wall_panels");

    applyDevicePatchToPayload(payload, { bedtime_active: true });
    assert.equal(payload.config.bedtime_active, true);
    assert.equal(payload.config.device_group, "wall_panels");

    applyDevicePatchToPayload(payload, { clock_face: "split_flap" });
    assert.equal(payload.config.device_group, "wall_panels");

    applyDevicePatchToPayload(payload, { wake_word_mode: "disabled" });
    assert.equal(payload.config.device_group, "custom");
    assert.equal(
      payload.system_devices.find((d) => d.subentry_id === "sub_desk")?.device_group,
      "custom",
    );

    applyDevicePatchToPayload(payload, { device_group: "wall_panels" });
    assert.equal(payload.config.device_group, "wall_panels");
    assert.equal(payload.config.wake_word_mode, "always_on");

    applyDevicePatchToPayload(payload, { home_screen_enabled: false });
    assert.equal(payload.config.start_screen, "time_app");

    // screensaver_mode is Display-scoped (group_tier="display"): even if a stored built-in group
    // carries a legacy screensaver_mode key while include_display=false, assigning the group never
    // overwrites the Device's screensaver_mode and toggling screensaver_mode never detaches to Custom.
    const wallGrp = payload.device_groups.find((g) => g.id === "wall_panels")!;
    wallGrp.include_display = false;
    wallGrp.device_config = { ...wallGrp.device_config, screensaver_mode: "docked_only" };
    payload.device_prefs = [
      ...(payload.device_prefs || []),
      makePref("screensaver_mode", "never", {
        group_tier: "display",
        options: ["docked_only", "always", "never"],
      }),
    ];
    payload.config.screensaver_mode = "never";

    applyDevicePatchToPayload(payload, { device_group: "wall_panels" });
    assert.equal(payload.config.device_group, "wall_panels");
    assert.equal(payload.config.screensaver_mode, "never");

    applyDevicePatchToPayload(payload, { screensaver_mode: "always" });
    assert.equal(payload.config.screensaver_mode, "always");
    assert.equal(payload.config.device_group, "wall_panels");

    applyDevicePatchToPayload(payload, { screensaver_mode: "never" });
    assert.equal(payload.config.screensaver_mode, "never");
    assert.equal(payload.config.device_group, "wall_panels");

    // Background sibling device patching screensaver_mode also stays in its Power & Wake group
    const pocketEntry = payload.system_devices.find((d) => d.subentry_id === "sub_pocket")!;
    pocketEntry.device_group = "pocket_carry";
    const pocketGrp = payload.device_groups.find((g) => g.id === "pocket_carry")!;
    pocketGrp.include_display = false;
    pocketGrp.device_config = { ...pocketGrp.device_config, screensaver_mode: "docked_only" };
    overlayPendingDeviceSummariesOnSystemDevices(
      payload,
      new Map([["sub_pocket", { screensaver_mode: "never" }]]),
    );
    assert.equal(
      payload.system_devices.find((d) => d.subentry_id === "sub_pocket")?.device_group,
      "pocket_carry",
    );
  });

  it("overlays pending entity states, blank draft slots, and capability gates accurately", () => {
    assert.equal(isCatalogItemSupported({ capability: "hw_jpeg" }, { hw_jpeg: false }), false);
    assert.equal(isCatalogItemSupported({ capability: "hw_jpeg" }, { hw_jpeg: true }), true);
    assert.equal(isCatalogItemSupported({ capability: "round" }, { is_round: false }), false);
    assert.equal(isCatalogItemSupported({ capability: "round" }, undefined), true);
    assert.equal(isCatalogItemSupported({ capability: "imu" }, { has_imu: true }), true);
    assert.equal(isCatalogItemSupported({ capability: "imu" }, { has_imu: false }), false);
    assert.equal(isCatalogItemSupported({ capability: "imu" }, {}), true);
    assert.equal(isCatalogItemSupported({ capability: "imu" }, undefined), true);
    assert.equal(isCatalogItemSupported({ capability: "no_imu" }, { has_imu: true }), false);
    assert.equal(isCatalogItemSupported({ capability: "no_imu" }, { has_imu: false }), true);
    assert.equal(isCatalogItemSupported({ capability: "no_imu" }, {}), true);
    assert.equal(isCatalogItemSupported({ capability: "no_imu" }, undefined), true);

    assert.deepEqual(
      mergePersistedWithBlankSlots(["camera.front_entry"], 2, 4, ["", "camera.front_entry", ""]),
      { uiList: ["", "camera.front_entry", ""], clampedBlankCount: 2 },
    );

    const { store } = createHeadlessStore();
    store.pendingBlankListSlots.camera_entities = 1;
    const snap = structuredClone(store.state!);
    overlayPendingBlankListSlots(store, snap);
    assert.deepEqual(snap.system_config.camera_entities, ["camera.front_entry", ""]);

    snap.esphome = {
      sections: [
        {
          id: "actions",
          title: "Actions",
          items: [{ entity_id: "number.desk_vol", domain: "number", name: "Vol", state: "50.0" }],
        },
      ],
    };
    const pendingMap = new Map([
      [
        "sub_desk:number.desk_vol",
        {
          subentryId: "sub_desk",
          state: "50",
          previousValue: "40",
          seq: 1,
          inFlightCount: 0,
          expires: Date.now() + 5000,
        },
      ],
      [
        "sub_desk:switch.expired",
        {
          subentryId: "sub_desk",
          state: "on",
          previousValue: "off",
          seq: 2,
          inFlightCount: 0,
          expires: Date.now() - 10,
        },
      ],
    ]);
    overlayPendingEntityStates(snap, pendingMap);
    assert.equal(pendingMap.size, 0);
  });

  it("parses Studio URLs across Devices, Discovered, Device tabs, and System tabs", () => {
    const { store } = createHeadlessStore();

    assert.equal(deviceHasView("display", {}, "device"), true);
    assert.equal(deviceHasView("display", {}, "ble_tag"), false);
    assert.equal(deviceHasView("presence", {}, "ble_tag"), true);

    store.applyRoute({ prefix: "/latter", path: "" });
    assert.equal(store.currentScope, "device");
    assert.equal(store.currentViewId, "select_device_prompt");

    store.applyRoute({ prefix: "/latter", path: "devices/discovered" });
    assert.equal(store.currentScope, "device");
    assert.equal(store.currentViewId, "discovered_devices");

    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/interface" });
    assert.equal(store.currentScope, "device");
    assert.equal(store.activeSubentryId, "sub_desk");
    assert.equal(store.currentViewId, "interface");

    store.applyRoute({ prefix: "/latter", path: "system/presence" });
    assert.equal(store.currentScope, "system");
    assert.equal(store.currentViewId, "area_tracking");
    assert.equal(store.activeSubentryId, "");
    assert.equal(store.bleSurveySubentryId, "sub_pocket");

    store.applyRoute({ prefix: "/latter", path: "system/photos" });
    assert.equal(store.currentScope, "system");
    assert.equal(store.currentViewId, "photos");
  });

  it("supports Device System routing, group drift-exempt keys, and PIN missing alert (D-090/D-091)", () => {
    assert.equal(deviceHasView("system", {}), true);

    const payload = {
      subentry_id: "sub_desk",
      config: {
        device_group: "handhelds",
        day_brightness: 90,
        night_brightness: 35,
        bedtime_brightness: 15,
        screensaver_brightness: 0,
        alert_volume: 80,
        tap_to_wake: "single_tap",
      },
      device_groups: [
        {
          id: "handhelds",
          name: "Handhelds",
          include_display: true,
          include_interface: false,
          device_config: {
            day_brightness: 90,
            night_brightness: 35,
            bedtime_brightness: 15,
            screensaver_brightness: 0,
            alert_volume: 80,
            tap_to_wake: "single_tap",
          },
        },
      ],
      device_prefs: [
        { key: "day_brightness", group_tier: null, value: 90 },
        { key: "screensaver_brightness", group_tier: "display", value: 0 },
        { key: "alert_volume", group_tier: null, value: 80 },
        { key: "tap_to_wake", group_tier: "behavior", value: "single_tap" },
      ],
      system_devices: [{ subentry_id: "sub_desk", device_group: "handhelds" }],
    } as unknown as StudioStatePayload;
    applyDevicePatchToPayload(payload, {
      day_brightness: 55,
      alert_volume: 60,
      screensaver_brightness: 25,
      ble_beacon_enabled: false,
    });
    assert.equal(payload.config?.device_group, "handhelds");
    applyDevicePatchToPayload(payload, { tap_to_wake: "double_tap" });
    assert.equal(payload.config?.device_group, "custom");

    const { store: sysStore } = createHeadlessStore({
      capabilities: {},
      config: {
        device_slug: "desk_panel",
        security_pin_policy: "auto",
        settings_access_policy: "require_pin",
        has_security_pin: false,
      } as StudioStatePayload["config"],
      live: { effective_security_pin_policy: "allow" },
    });
    sysStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/system" });
    assert.equal(sysStore.currentViewId, "system");
    const sysHtml = flattenTemplate(renderDeviceSystemView(sysStore));
    assert.ok(sysHtml.includes("cfg-settings_access_policy"));
    assert.ok(sysHtml.includes("dev-pin-missing-alert"));
  });

  it("overlays, settles, rolls back, and updates step on top-level speaker_volume", async () => {
    const speakerEid = "media_player.desk_assistant_music";
    const { store, wsLog } = createHeadlessStore({
      speaker_volume: {
        entity_id: speakerEid,
        domain: "number",
        name: "Speaker volume",
        state: "58",
        min: 0,
        max: 100,
        step: 5,
        unit: "%",
      },
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    let failNext = false;
    const origCallWS = store.hass!.callWS;
    store.hass!.callWS = async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      wsLog.push(structuredClone(msg));
      if (failNext) {
        failNext = false;
        throw new Error("volume failed");
      }
      if (msg.type === "latter/device/command" && msg.command === "esphome_entity_action") {
        return structuredClone({
          ...(store.state || {}),
          speaker_volume: { ...store.state!.speaker_volume!, state: "58" },
        }) as T;
      }
      return origCallWS(msg);
    };

    await store.entity.espNumber(speakerEid, 75);
    const volCmd = wsLog.find(
      (m) => m.type === "latter/device/command" && m.command === "esphome_entity_action",
    );
    assert.deepEqual(volCmd?.payload, { entity_id: speakerEid, level: 75 });
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), true);

    store.ingestPayload(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "58" },
      }),
      false,
    );
    assert.equal(store.state?.speaker_volume?.state, "75");

    store.ingestPayload(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "75" },
      }),
      false,
    );
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);

    failNext = true;
    await store.entity.espNumber(speakerEid, 90);
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);

    const stepPayload = structuredClone(store.state!);
    applyDevicePatchToPayload(stepPayload, { volume_step_size: 2 });
    assert.equal(stepPayload.speaker_volume?.step, 2);
  });

  it("coalesces rapid in-flight entity drags, protects A->B->A drags, and isolates subentryId", async () => {
    const speakerEid = "media_player.desk_assistant_music";
    const { store, wsLog } = createHeadlessStore({
      speaker_volume: {
        entity_id: speakerEid,
        domain: "number",
        name: "Speaker volume",
        state: "50",
        min: 0,
        max: 100,
        step: 5,
        unit: "%",
      },
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    type Deferred = {
      resolve: (val: unknown) => void;
      reject: (err: unknown) => void;
      msg: Record<string, unknown>;
    };
    const pendingCalls: Deferred[] = [];
    store.hass!.callWS = <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      wsLog.push(structuredClone(msg));
      return new Promise<T>((resolve, reject) => {
        pendingCalls.push({ resolve: resolve as (v: unknown) => void, reject, msg });
      });
    };

    const p1 = store.entity.espNumber(speakerEid, 30);
    const p2 = store.entity.espNumber(speakerEid, 60);
    const p3 = store.entity.espNumber(speakerEid, 75);

    assert.equal(pendingCalls.length, 1);
    assert.deepEqual(pendingCalls[0]!.msg.payload, { entity_id: speakerEid, level: 30 });
    assert.equal(store.state?.speaker_volume?.state, "75");

    let p2Settled = false;
    void p2.then(() => {
      p2Settled = true;
    });
    pendingCalls.shift()!.reject(new Error("stale drag 30 failed"));
    await p1;
    await Promise.resolve();
    assert.equal(p2Settled, false);
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(pendingCalls.length, 1);
    assert.deepEqual(pendingCalls[0]!.msg.payload, { entity_id: speakerEid, level: 75 });

    pendingCalls.shift()!.reject(new Error("latest drag 75 failed"));
    await Promise.all([p2, p3]);
    assert.equal(p2Settled, true);
    assert.equal(store.state?.speaker_volume?.state, "50");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);

    const d1 = store.entity.espNumber(speakerEid, 70);
    const d2 = store.entity.espNumber(speakerEid, 50);
    assert.equal(pendingCalls.length, 1);

    store.ingestPayload(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "50" },
      }),
      false,
    );
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), true);

    pendingCalls.shift()!.resolve(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "70" },
      }),
    );
    await d1;
    assert.equal(store.state?.speaker_volume?.state, "50");
    assert.equal(pendingCalls.length, 1);
    assert.deepEqual(pendingCalls[0]!.msg.payload, { entity_id: speakerEid, level: 50 });

    const pocketPayload = structuredClone({
      ...store.state!,
      subentry_id: "sub_pocket",
      speaker_volume: { ...store.state!.speaker_volume!, state: "90" },
    });
    overlayPendingEntityStates(pocketPayload, store.pendingEntityStates);
    assert.equal(pocketPayload.speaker_volume?.state, "90");

    pendingCalls.shift()!.resolve(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "50" },
      }),
    );
    await d2;
    assert.equal(store.state?.speaker_volume?.state, "50");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);
  });

  it("rolls back all expanded device_group keys (protecting newer edits) and mirrors ble_beacon_enabled -> ble_auto_switch", async () => {
    const { store } = createHeadlessStore({
      config: {
        device_slug: "desk_assistant",
        device_group: "custom",
        wake_word_mode: "always_on",
        tap_to_wake: "single_tap",
        pickup_to_wake: "always_on",
        ble_beacon_enabled: false,
        ble_auto_switch: false,
      } as StudioStatePayload["config"],
      device_prefs: [
        makePref("wake_word_mode", "always_on", {
          section: "voice",
          options: ["always_on", "docked_only", "disabled"],
        }),
        makePref("tap_to_wake", "single_tap", {
          section: "power",
          options: ["single_tap", "docked_only", "disabled"],
        }),
        makePref("pickup_to_wake", "always_on", {
          section: "power",
          options: ["always_on", "disabled"],
        }),
      ],
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });

    let rejectGroupSave!: (err: unknown) => void;
    let callIdx = 0;
    store.hass!.callWS = <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      callIdx += 1;
      if (callIdx === 1) {
        return new Promise<T>((_res, rej) => {
          rejectGroupSave = rej;
        });
      }
      if (
        msg.command === "save_device_config" &&
        (msg.payload as { config?: Record<string, unknown> })?.config?.ble_beacon_enabled === true
      ) {
        return Promise.reject(new Error("ble save failed"));
      }
      return Promise.resolve(
        structuredClone({
          ...store.state!,
          device_config_rev: (store.state?.device_config_rev ?? 1) + 1,
        }) as T,
      );
    };

    store.entity.stageDeviceSetting("device_group", "pocket_carry", undefined, 0);
    assert.equal(store.state?.config.device_group, "pocket_carry");
    assert.equal(store.state?.config.wake_word_mode, "docked_only");
    assert.equal(store.state?.config.tap_to_wake, "docked_only");
    assert.equal(store.state?.config.pickup_to_wake, "disabled");

    const flushPromise = store.entity.flushDeviceBucket("sub_desk");
    await Promise.resolve();
    store.entity.stageDeviceSetting("tap_to_wake", "disabled", undefined, 0);

    rejectGroupSave(new Error("group save failed"));
    await flushPromise;

    assert.equal(store.state?.config.device_group, "custom");
    assert.equal(store.state?.config.wake_word_mode, "always_on");
    assert.equal(store.state?.config.pickup_to_wake, "always_on");
    assert.equal(store.state?.config.tap_to_wake, "disabled");

    await store.entity.flushDeviceBucket("sub_desk");

    store.entity.stageDeviceSetting("ble_beacon_enabled", true, undefined, 0);
    assert.equal(store.state?.config.ble_beacon_enabled, true);
    assert.equal(store.state?.config.ble_auto_switch, true);
    await store.entity.flushDeviceBucket("sub_desk");
    assert.equal(store.state?.config.ble_beacon_enabled, false);
    assert.equal(store.state?.config.ble_auto_switch, false);
  });

  it("isolates pendingEntityStates for two devices sharing the same entity_id", () => {
    const { store } = createHeadlessStore();
    const sharedEid = "light.shared_room";
    const pendingMap = new Map([
      [
        `sub_desk:${sharedEid}`,
        {
          subentryId: "sub_desk",
          state: "on",
          previousValue: "off",
          seq: 1,
          inFlightCount: 1,
          expires: Date.now() + 10_000,
        },
      ],
      [
        `sub_pocket:${sharedEid}`,
        {
          subentryId: "sub_pocket",
          state: "off",
          previousValue: "on",
          seq: 2,
          inFlightCount: 1,
          expires: Date.now() + 10_000,
        },
      ],
    ]);

    const checkSnap = (subentryId: string, initial: string, expected: string) => {
      const snap = structuredClone(store.state!);
      snap.subentry_id = subentryId;
      snap.esphome = {
        sections: [
          {
            id: "lights",
            title: "Lights",
            items: [{ entity_id: sharedEid, domain: "light", name: "Shared", state: initial }],
          },
        ],
      };
      overlayPendingEntityStates(snap, pendingMap);
      assert.equal(snap.esphome?.sections?.[0]?.items[0]?.state, expected);
    };
    checkSnap("sub_desk", "off", "on");
    checkSnap("sub_pocket", "on", "off");
    assert.equal(pendingMap.size, 2);
  });

  it("Q3 / Q11: switchToSiblingDevice preserves active tab (falling back to overview for BLE tags) and requestRestartDevice confirms before acting", async () => {
    await withWindowHistoryStub(async () => {
      const { store, wsLog } = createHeadlessStore();
      store.state!.system_devices.push(
        bleTagDev({ subentry_id: "sub_tag_2", device_slug: "key_tag", title: "Key Tag" }),
      );

      store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });
      assert.equal(store.currentViewId, "display");
      await store.switchToSiblingDevice("sub_pocket");
      assert.equal(store.activeSubentryId, "sub_pocket");
      assert.equal(store.currentViewId, "display");

      await store.switchToSiblingDevice("sub_tag_2");
      assert.equal(store.activeSubentryId, "sub_tag_2");
      assert.equal(store.currentViewId, "dashboard");

      wsLog.length = 0;
      store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });
      store.entity.requestRestartDevice({
        entity_id: "button.desk_assistant_restart",
        device_command: "restart",
      });
      assert.equal(store.confirmModal.open, true);
      assert.equal(store.confirmModal.kind, "restart_device");
      assert.equal(store.confirmModal.danger, true);
      assert.equal(
        wsLog.some((m) => m.command === "device_action"),
        false,
      );

      await store.runConfirmedAction();
      assert.equal(store.confirmModal.open, false);
      assert.ok(
        wsLog.some(
          (m) =>
            m.command === "device_action" &&
            (m.payload as Record<string, unknown>)?.action === "restart",
        ),
      );
    });
  });

  it("failed Device switch A -> B renders #studio-load-error and never falls through to Device A settings under Device B header", async () => {
    await withMinimalDomGlobals(async () => {
      const mod = (await import("../../src/latter-studio.js")) as unknown as {
        LatterStudio: {
          prototype: {
            render: (this: Record<string, unknown>) => unknown;
          };
        };
      };

      const { store } = createHeadlessStore({
        subentry_id: "sub_desk",
        title: "Alpha Panel",
        config: { kind: "device", screensaver_mode: "always" },
        device_prefs: [
          makePref("screensaver_mode", "always", {
            options: ["docked_only", "always", "never"],
          }),
        ],
      });
      store.state!.system_devices = store.state!.system_devices.map((d) =>
        d.subentry_id === "sub_desk"
          ? { ...d, title: "Alpha Panel" }
          : d.subentry_id === "sub_pocket"
            ? { ...d, title: "Beta Panel" }
            : d,
      );

      store.currentScope = "device";
      store.currentViewId = "display";
      store.activeSubentryId = "sub_pocket";
      store.deviceSelected = true;
      store.deviceLoading = false;
      store.loadError = "Timed out loading Beta Panel";

      const fakeEl = { store, _renderSidebar: () => "", _renderDeviceNav: () => "" };
      const joined = flattenTemplate(mod.LatterStudio.prototype.render.call(fakeEl));

      assert.ok(joined.includes('id="studio-load-error"'));
      assert.ok(joined.includes("Timed out loading Beta Panel"));
      assert.ok(joined.includes("Beta Panel"));
      assert.equal(joined.includes('id="view-display"'), false);
      assert.equal(joined.includes("cfg-screensaver_mode"), false);

      store.loadError = "";
      const joinedLoading = flattenTemplate(mod.LatterStudio.prototype.render.call(fakeEl));
      assert.ok(joinedLoading.includes('id="studio-device-loading"'));
      assert.equal(joinedLoading.includes('id="view-display"'), false);
      store.hostDisconnected();
    });
  });
});
