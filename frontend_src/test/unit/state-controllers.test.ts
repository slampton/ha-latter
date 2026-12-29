/**
 * Pure Node TypeScript unit tests for `group-overlay.ts`, `routing.ts`, `StudioStore`,
 * `BatchController`, and `StudioWsClient` payload construction with ZERO fake DOM.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { StudioWsClient } from "../../src/api/ws-client.js";
import { renderFirmwareOutdatedBanner } from "../../src/components/controls/device-banners.js";
import { renderPrefControlRow } from "../../src/components/controls/entity-adapters.js";
import {
  buildOrderedPillItems,
  renderAppConfigModalBody,
} from "../../src/components/dialogs/app-config.js";
import { scheduleShortcutIconSearchDebounce } from "../../src/components/dialogs/shortcut-modal.js";
import { DEVICE_PREF_SPECS_MAP, GAMES_ITEMS_CATALOG } from "../../src/constants.js";
import { nothing, type ReactiveController, type ReactiveControllerHost } from "../../src/lib/lit.js";
import {
  DEFAULT_GAMES_ITEMS,
  STUDIO_REV,
} from "../../src/protocol-schema.js";
import {
  applyDevicePatchToPayload,
  isCatalogItemSupported,
  mergePersistedWithBlankSlots,
  overlayPendingBlankListSlots,
  overlayPendingEntityStates,
} from "../../src/state/group-overlay.js";
import { addVolumeOverrideRowOp, getVolumeOverrideSourceChoices } from "../../src/state/lists-ops.js";
import {
  emptyMediaImportModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  openPhotoPickerModalOp,
  requestDeletePhotoCollectionOp,
  uploadAllStagedPhotosOp,
} from "../../src/state/photo-ops.js";
import { deviceHasView } from "../../src/state/routing.js";
import {
  isProtectedNativeDockItem,
  normalizeShortcutAccent,
  normalizeShortcutArray,
  normalizeShortcutBadgeStyle,
  shortcutBadgeClass,
} from "../../src/state/shortcuts-ops.js";
import { StudioStore } from "../../src/state/store.js";
import type {
  DeviceGroup,
  HomeAssistant,
  PhotoItem,
  SharedControlItem,
  StudioStatePayload,
  SystemDeviceEntry,
} from "../../src/types.js";
import { computeCropSourceRect, DEFAULT_PHOTO_CROP, normalizePhotoCrop } from "../../src/utils/crop-math.js";
import { renderDeviceAudioView } from "../../src/views/device-audio-view.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import { renderDeviceInterfaceView } from "../../src/views/device-interface-view.js";
import { renderDeviceOverviewView } from "../../src/views/device-overview-view.js";
import { renderDevicePowerView } from "../../src/views/device-power-view.js";
import {
  DEV_TELEMETRY_REFRESH_DEBOUNCE_MS,
  handleDeveloperTelemetryDrawerToggle,
  parseDeviceRuntimeTelemetryRows,
  renderDeviceSystemView,
} from "../../src/views/device-system-view.js";
import { renderBatchControlsCard } from "../../src/views/groups/batch-controls.js";
import {
  deriveGroupCapabilities,
  renderGroupBaselineDrawer,
} from "../../src/views/groups/group-baseline-drawer.js";
import { renderSystemOverviewView } from "../../src/views/system-overview-view.js";
import {
  renderSystemPresenceView,
  resolveBleCalibrationQuietNotice,
} from "../../src/views/system-presence-view.js";
import { renderSystemRemotesView } from "../../src/views/system-remotes-view.js";
import {
  BLE_SURVEY_DEVICE_STORAGE_KEY,
  calibrateAreaIlluminanceOp,
  readPersistedBleSurveyDeviceId,
  setAreaFusionOp,
  setAreaIlluminanceOp,
  setBleScannerOffsetOp,
  writePersistedBleSurveyDeviceId,
} from "../../src/state/ble-calibration-ops.js";
import { setDevicePhotoPoolOp } from "../../src/state/photo-ops.js";

function flattenTemplate(node: unknown): string {
  if (node === null || node === undefined || node === nothing) return "";
  if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
    return String(node);
  }
  if (Array.isArray(node)) return node.map(flattenTemplate).join("");
  if (typeof node === "object") {
    const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
    if (Array.isArray(tpl.strings)) {
      let out = "";
      for (let i = 0; i < tpl.strings.length; i += 1) {
        out += tpl.strings[i] ?? "";
        if (Array.isArray(tpl.values) && i < tpl.values.length) {
          out += flattenTemplate(tpl.values[i]);
        }
      }
      return out;
    }
  }
  return "";
}

function flattenWithDirectives(node: unknown): string {
  if (node === null || node === undefined || node === nothing) return "";
  if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
    return String(node);
  }
  if (Array.isArray(node)) return node.map(flattenWithDirectives).join("");
  if (typeof node === "object") {
    const tpl = node as {
      strings?: readonly string[];
      values?: readonly unknown[];
      _$litDirective$?: unknown;
    };
    if (Array.isArray(tpl.strings)) {
      let out = "";
      for (let i = 0; i < tpl.strings.length; i += 1) {
        out += tpl.strings[i] ?? "";
        if (Array.isArray(tpl.values) && i < tpl.values.length) {
          out += flattenWithDirectives(tpl.values[i]);
        }
      }
      return out;
    }
    if (tpl._$litDirective$ && Array.isArray(tpl.values)) {
      if (tpl.values.length === 1) {
        return flattenWithDirectives(tpl.values[0]);
      }
      if (tpl.values.length === 2 && typeof tpl.values[1] === "function") {
        return flattenWithDirectives((tpl.values[1] as () => unknown)());
      }
      if (
        tpl.values.length === 3 &&
        Array.isArray(tpl.values[0]) &&
        typeof tpl.values[2] === "function"
      ) {
        const items = tpl.values[0] as unknown[];
        const templateFn = tpl.values[2] as (item: unknown, idx: number) => unknown;
        return items.map((item, idx) => flattenWithDirectives(templateFn(item, idx))).join("");
      }
    }
  }
  return "";
}

function findClickHandlerForId(node: unknown, idAttr: string): (() => void) | null {
  if (!node || typeof node !== "object") return null;
  if (Array.isArray(node)) {
    for (const item of node) {
      const found = findClickHandlerForId(item, idAttr);
      if (found) return found;
    }
    return null;
  }
  const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
  if (Array.isArray(tpl.strings) && Array.isArray(tpl.values)) {
    for (let i = 0; i < tpl.strings.length; i += 1) {
      if (tpl.strings[i]?.includes(`id="${idAttr}"`) && typeof tpl.values[i] === "function") {
        return tpl.values[i] as () => void;
      }
    }
    for (const v of tpl.values) {
      const found = findClickHandlerForId(v, idAttr);
      if (found) return found;
    }
  }
  return null;
}

interface HeadlessStoreHarness {
  store: StudioStore;
  wsLog: Array<Record<string, unknown>>;
  updateCount: () => number;
}

function createHeadlessStore(initialPayload?: Partial<StudioStatePayload>): HeadlessStoreHarness {
  let updates = 0;
  const controllers = new Set<ReactiveController>();
  const host: ReactiveControllerHost = {
    addController(c) {
      controllers.add(c);
    },
    removeController(c) {
      controllers.delete(c);
    },
    requestUpdate() {
      updates += 1;
    },
    updateComplete: Promise.resolve(true),
  };

  const wsLog: Array<Record<string, unknown>> = [];
  const store = new StudioStore(host as ReactiveControllerHost & HTMLElement);
  const hass: HomeAssistant = {
    locale: { language: "en", time_format: "am_pm" },
    config: { unit_system: { length: "km" }, time_zone: "UTC", version: "2026.11.2" },
    themes: { darkMode: false },
    states: {},
    connection: {
      subscribeMessage: async () => () => {},
    },
    callWS: async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      wsLog.push(structuredClone(msg));
      if (msg.type === "latter/device/command" && msg.command === "save_device_config") {
        const nextRev = (store.state?.device_config_rev ?? 1) + 1;
        return structuredClone({
          ...(store.state || {}),
          subentry_id: String(msg.subentry_id || ""),
          device_config_rev: nextRev,
        }) as T;
      }
      if (msg.type === "latter/system/command" && msg.command === "save_system_config") {
        const nextSysRev = (store.state?.system_config_rev ?? 1) + 1;
        return structuredClone({
          ...(store.state || {}),
          system_config_rev: nextSysRev,
        }) as T;
      }
      return structuredClone(store.state) as T;
    },
  };
  store.setHass(hass);

  const defaultGroups: DeviceGroup[] = [
    {
      id: "wall_panels",
      name: "Wall & Desk Panels",
      description: "Stationary panels",
      builtin: true,
      include_display: false,
      include_interface: false,
      device_config: {
        wake_word_mode: "Always On",
        auto_brightness_mode: "Ambient Light",
        day_brightness: 90,
        night_brightness: 35,
        bedtime_brightness: 15,
      },
    },
    {
      id: "pocket_carry",
      name: "Pocket Carry",
      description: "Pocket carry",
      builtin: true,
      include_display: false,
      include_interface: false,
      device_config: {
        wake_word_mode: "Docked Only",
        tap_to_wake: "Docked Only",
        pickup_to_wake: "Disabled",
      },
    },
  ];

  const basePayload: StudioStatePayload = {
    subentry_id: "sub_desk",
    title: "Desk Assistant",
    version: "0.9.0",
    studio_rev: STUDIO_REV,
    system_config_rev: 3,
    device_config_rev: 7,
    system_info: {
      ha_version: "2026.11.2",
      integration_version: "0.9.0",
      min_protocol_rev: 1,
      supported_protocol_rev: 1,
      studio_rev: STUDIO_REV,
    },
    internal_logs: [],
    system_devices: [
      {
        subentry_id: "sub_desk",
        device_slug: "desk_assistant",
        title: "Desk Assistant",
        model_label: "Desk Assistant 4.0\"",
        area_id: "harbor_studio",
        has_assigned_area: true,
        area_label: "Harbor Studio",
        status_code: "online",
        status_label: "Online",
        is_online: true,
        kind: "device",
        has_battery: false,
        has_imu: false,
        hw_jpeg: true,
        is_roaming: false,
        device_group: "wall_panels",
        device_remote_group: "area_auto",
        device_group_name: "Wall & Desk Panels",
        assigned_person: "",
        active_area_name: "Harbor Studio",
        is_latter_native: true,
        battery_level: null,
        is_charging: false,
        is_usb_connected: true,
        wifi_rssi: -49,
        ip_address: "192.168.10.24",
        has_ble: true,
        ble_tracked: false,
        ble_survey_rows: [],
        ble_packets_seen: 0,
        is_current: true,
      },
      {
        subentry_id: "sub_pocket",
        device_slug: "pocket_assistant",
        title: "Pocket Assistant",
        model_label: "Pocket Assistant 1.75\"",
        area_id: "kitchen",
        has_assigned_area: false,
        area_label: "Kitchen (Roaming)",
        status_code: "offline",
        status_label: "Sleeping",
        is_online: false,
        kind: "device",
        has_battery: true,
        has_imu: true,
        hw_jpeg: false,
        is_roaming: true,
        device_group: "pocket_carry",
        device_remote_group: "area_auto",
        device_group_name: "Pocket Carry",
        assigned_person: "person.alex",
        active_area_name: "Kitchen",
        is_latter_native: true,
        battery_level: 82,
        is_charging: false,
        is_usb_connected: false,
        wifi_rssi: null,
        ip_address: "192.168.10.31",
        has_ble: true,
        ble_tracked: true,
        ble_survey_rows: [],
        ble_packets_seen: 12,
        is_current: false,
      },
      {
        subentry_id: "sub_tag",
        device_slug: "alex_phone",
        title: "Alex's Phone",
        model_label: "Pixel 9 Pro (HA Companion App)",
        area_id: "kitchen",
        has_assigned_area: false,
        area_label: "Kitchen (Roaming)",
        status_code: "online",
        status_label: "Online",
        is_online: true,
        kind: "ble_tag",
        ble_category: "phone",
        has_battery: false,
        is_roaming: true,
        device_group: "",
        device_remote_group: "",
        device_group_name: "Phones",
        assigned_person: "person.alex",
        active_area_name: "Kitchen",
        is_latter_native: false,
        battery_level: null,
        is_charging: false,
        is_usb_connected: false,
        wifi_rssi: null,
        ip_address: "",
        has_ble: true,
        ble_tracked: true,
        ble_survey_rows: [],
        ble_packets_seen: 42,
        is_current: false,
      },
    ],
    issues: [],
    ble_proxy_count: 2,
    discovered_ble_devices: [],
    system_controls: [],
    device_groups: defaultGroups,
    system_config: {
      weather_entity: "weather.harbor",
      alarm_entities: [],
      thermostat_entities: [],
      lock_entities: [],
      garage_entities: [],
      vacuum_entities: [],
      broadcast_speakers: ["media_player.kitchen_speaker"],
      broadcast_phrases: ["Dinner is ready"],
      camera_entities: ["camera.front_entry"],
      remotes_list: [],
      remote_groups: [],
      volume_overrides: [],
      calendar_entities: [],
      custom_colors: [],
      doorbell_noise_reduction: "strong",
    },
    capabilities: { hw_jpeg: true },
    config: {
      device_slug: "desk_assistant",
      kind: "device",
      is_roaming: false,
      device_group: "wall_panels",
      wake_word_mode: "Always On",
      do_not_disturb: false,
      bedtime_active: false,
      start_screen: "Home",
      home_screen_enabled: true,
    },
    device_prefs: [
      {
        key: "do_not_disturb",
        label: "Do not disturb",
        section: "power",
        group_tier: null,
        domain: "switch",
        value: false,
      },
      {
        key: "bedtime_active",
        label: "Bedtime mode",
        section: "power",
        group_tier: null,
        domain: "switch",
        value: false,
      },
      {
        key: "wake_word_mode",
        label: "Wake word mode",
        section: "voice",
        group_tier: "behavior",
        domain: "select",
        value: "Always On",
        options: ["Always On", "Docked Only", "Disabled"],
      },
      {
        key: "clock_face",
        label: "Clock face",
        section: "interface",
        group_tier: "interface",
        domain: "select",
        value: "Minimal Digital",
      },
    ],
    esphome: { sections: [] },
    live: {},
    ...initialPayload,
  };

  store.ingestPayload(basePayload, false);
  return { store, wsLog, updateCount: () => updates };
}

describe("group-overlay, URL routing, StudioStore & BatchController pure state", () => {
  it("never detaches a Device to Custom on group_tier=null keys (do_not_disturb, bedtime_active) while detaching on enforced keys", () => {
    const { store } = createHeadlessStore();
    const payload = structuredClone(store.state!);

    // 1. Toggling `do_not_disturb` (`group_tier: null`) keeps `device_group === "wall_panels"`
    applyDevicePatchToPayload(payload, { do_not_disturb: true });
    assert.equal(payload.config.do_not_disturb, true);
    assert.equal(payload.config.device_group, "wall_panels");

    // 2. Toggling `bedtime_active` (`group_tier: null`) ALSO keeps `device_group === "wall_panels"`
    applyDevicePatchToPayload(payload, { bedtime_active: true });
    assert.equal(payload.config.bedtime_active, true);
    assert.equal(payload.config.device_group, "wall_panels");

    // 3. Editing `clock_face` (`group_tier: "interface"`) when `include_interface: false` keeps group
    applyDevicePatchToPayload(payload, { clock_face: "Split-Flap" });
    assert.equal(payload.config.device_group, "wall_panels");

    // 4. Editing `wake_word_mode` (`group_tier: "behavior"`) away from baseline detaches to `"custom"`
    applyDevicePatchToPayload(payload, { wake_word_mode: "Disabled" });
    assert.equal(payload.config.device_group, "custom");
    assert.equal(
      payload.system_devices.find((d) => d.subentry_id === "sub_desk")?.device_group,
      "custom",
    );

    // 5. Reassigning `device_group: "wall_panels"` overlays enforced baseline values back onto config
    applyDevicePatchToPayload(payload, { device_group: "wall_panels" });
    assert.equal(payload.config.device_group, "wall_panels");
    assert.equal(payload.config.wake_word_mode, "Always On");

    // 6. Single-App Mode (`home_screen_enabled: false`) coerces `start_screen: "Home"` -> `"Time App"`
    applyDevicePatchToPayload(payload, { home_screen_enabled: false });
    assert.equal(payload.config.start_screen, "Time App");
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

    const merged = mergePersistedWithBlankSlots(
      ["camera.front_entry"],
      2,
      4,
      ["", "camera.front_entry", ""],
    );
    assert.deepEqual(merged, {
      uiList: ["", "camera.front_entry", ""],
      clampedBlankCount: 2,
    });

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
    assert.equal(pendingMap.size, 0, "Matching numeric state and expired entry must clear");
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
    // `sub_desk` has `ble_tracked: false`, so default survey device picks `sub_pocket` (`ble_tracked: true`)!
    assert.equal(store.bleSurveySubentryId, "sub_pocket");

    store.applyRoute({ prefix: "/latter", path: "system/photos" });
    assert.equal(store.currentScope, "system");
    assert.equal(store.currentViewId, "photos");
  });

  it("constructs STUDIO_REV=90 WS payloads with snapshot-isolated saves and expected_config_rev", async () => {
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
      payload: {
        config: { do_not_disturb: true },
        expected_config_rev: 7,
      },
      studio_rev: 90,
    });

    // System setting save on System scope sends `subentry_id: null` + `expected_config_rev` + `studio_rev: 90`
    wsLog.length = 0;
    store.applyRoute({ prefix: "/latter", path: "system/presence" });
    store.entity.stageSystemSetting("ble_away_timeout_s", 240, undefined, 60_000);
    await store.entity.flushSystemSettings();
    assert.equal(wsLog.length, 1);
    assert.deepEqual(wsLog[0], {
      type: "latter/system/command",
      command: "save_system_config",
      subentry_id: null,
      payload: {
        config: { ble_away_timeout_s: 240 },
        expected_config_rev: 3,
      },
      studio_rev: 90,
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

  it("preserves Mixed per-Device tokens in BatchController and exempts do_not_disturb from detachment count", async () => {
    const areaPillsCtrl: SharedControlItem = {
      key: "interface:pills:area control categories",
      pref_key: "area_categories",
      section: "interface",
      section_title: "Interface",
      name: "Area Control Categories",
      domain: "pills",
      state: "",
      options: ["scene", "light", "climate", "media"],
      min: 1,
      targets: [
        {
          device_slug: "desk_assistant",
          device_group: "wall_panels",
          is_online: true,
          is_roaming: false,
          pref_key: "area_categories",
          state: "scene,light",
        },
        {
          device_slug: "pocket_assistant",
          device_group: "pocket_carry",
          is_online: false,
          is_roaming: true,
          pref_key: "area_categories",
          state: "light,climate",
        },
      ],
    };

    const { store, wsLog } = createHeadlessStore({ system_controls: [areaPillsCtrl] });

    // `do_not_disturb` (`group_tier === null`) has 0 detachment preview count!
    store.groups.stageBatchSetting("do_not_disturb", true);
    assert.equal(store.groups.previewBatchDetachmentCount(), 0);

    // `wake_word_mode` (`group_tier === "behavior"`) previews 2 detaching group members
    store.groups.stageBatchSetting("wake_word_mode", "Disabled");
    assert.equal(store.groups.previewBatchDetachmentCount(), 2);
    store.groups.resetBatchDraft();

    // Mixed-safe pill toggle preserves `scene` on `sub_desk` and `climate` on `sub_pocket`
    // in a single atomic `apply_batch_device_setting` call with `per_device_patches` (`M5`)
    store.groups.stageBatchPillToggle(areaPillsCtrl, "media");
    await store.groups.applyBatchDraft();
    assert.equal(wsLog.length, 1);
    assert.equal(wsLog[0]?.command, "apply_batch_device_setting");
    assert.deepEqual(wsLog[0]?.payload, {
      target: "all",
      per_device_patches: {
        sub_desk: { area_categories: "scene,light,media" },
        sub_pocket: { area_categories: "light,climate,media" },
      },
      expected_config_rev: 3,
    });
  });

  it("normalizes per-shortcut badge_style & accent, protects native dock apps, and persists shortcut modal edits", async () => {
    assert.equal(normalizeShortcutBadgeStyle(""), "");
    assert.equal(normalizeShortcutBadgeStyle("glass"), "");
    assert.equal(normalizeShortcutBadgeStyle("INVERTED"), "inverted");
    assert.equal(normalizeShortcutBadgeStyle("unknown"), "");

    assert.equal(normalizeShortcutAccent(""), "");
    assert.equal(normalizeShortcutAccent("default"), "");
    assert.equal(normalizeShortcutAccent("primary"), "primary");
    assert.equal(normalizeShortcutAccent("GOLD"), "gold");
    assert.equal(normalizeShortcutAccent("green"), "green");
    assert.equal(normalizeShortcutAccent("red"), "red");
    assert.equal(normalizeShortcutAccent("orange"), "orange");
    assert.equal(normalizeShortcutAccent("purple"), "");

    assert.equal(shortcutBadgeClass("", ""), "shortcut-icon-badge");
    assert.equal(shortcutBadgeClass("inverted", ""), "shortcut-icon-badge badge-inverted");
    assert.equal(
      shortcutBadgeClass("inverted", "gold"),
      "shortcut-icon-badge badge-inverted accent-gold",
    );
    assert.equal(shortcutBadgeClass("", "red"), "shortcut-icon-badge accent-red");

    const normalizedDock = normalizeShortcutArray(
      [
        {
          kind: "route",
          target: "app:music",
          label: "Custom Music",
          icon: "mdi:speaker",
          badge_style: "inverted",
          accent: "gold",
        },
        {
          kind: "route",
          target: "weather:moon",
          label: "Moon",
          icon: "mdi:weather-night",
          badge_style: "inverted",
          accent: "primary",
        },
        {
          kind: "entity",
          target: "light.desk_lamp",
          action: "toggle",
          label: "Desk Lamp",
          icon: "mdi:desk-lamp",
          confirm: false,
          badge_style: "glass",
          accent: "orange",
        },
      ],
      true,
    );
    assert.equal(normalizedDock.length, 3);
    // Protected native dock app keeps empty label, icon, badge_style, and accent
    assert.deepEqual(normalizedDock[0], {
      kind: "route",
      target: "app:music",
      action: "",
      label: "",
      icon: "",
      confirm: false,
      badge_style: "",
      accent: "",
    });
    assert.equal(isProtectedNativeDockItem(normalizedDock[0]!), true);
    assert.deepEqual(normalizedDock[1], {
      kind: "route",
      target: "weather:moon",
      action: "",
      label: "Moon",
      icon: "mdi:weather-night",
      confirm: false,
      badge_style: "inverted",
      accent: "primary",
    });
    assert.deepEqual(normalizedDock[2], {
      kind: "entity",
      target: "light.desk_lamp",
      action: "toggle",
      label: "Desk Lamp",
      icon: "mdi:desk-lamp",
      confirm: false,
      badge_style: "",
      accent: "orange",
    });

    // Modal open -> configure badge_style & accent -> save -> reopen edit round-trip
    const { store, wsLog } = createHeadlessStore({
      catalog: {
        shortcut_entities: [
          {
            id: "scene.goodnight",
            name: "Goodnight",
            domain: "scene",
            device_class: "",
            icon: "mdi:weather-night",
            area_name: "Harbor Studio",
          },
        ],
      },
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/interface" });

    store.entity.openShortcutModal("pinned_items", null);
    assert.equal(store.shortcutModal.open, true);
    assert.equal(store.shortcutModal.iconStyleFilter, "all");
    assert.equal(store.shortcutModal.badgeStyle, "");
    assert.equal(store.shortcutModal.accent, "");

    store.shortcutModal = {
      ...store.shortcutModal,
      kind: "entity",
      entityTarget: "scene.goodnight",
      action: "turn_on",
      label: "Goodnight",
      icon: "mdi:weather-night",
      iconStyleFilter: "solid",
      badgeStyle: "inverted",
      accent: "gold",
      confirm: false,
    };
    store.entity.saveShortcutModal();
    await store.entity.flushDeviceBucket("sub_desk");

    assert.equal(store.shortcutModal.open, false);
    assert.equal(wsLog.length, 1);
    const savedPinned = (
      (wsLog[0]?.payload as Record<string, unknown>)?.config as Record<string, unknown>
    )?.pinned_items as Array<Record<string, unknown>>;
    assert.deepEqual(savedPinned, [
      {
        kind: "entity",
        target: "scene.goodnight",
        action: "turn_on",
        label: "Goodnight",
        icon: "mdi:weather-night",
        confirm: false,
        badge_style: "inverted",
        accent: "gold",
        page: 0,
        col: 0,
        row: 0,
      },
    ]);

    // Reopening existing shortcut restores saved badge_style & accent and resets iconStyleFilter
    store.entity.openShortcutModal("pinned_items", 0);
    assert.equal(store.shortcutModal.badgeStyle, "inverted");
    assert.equal(store.shortcutModal.accent, "gold");
    assert.equal(store.shortcutModal.iconStyleFilter, "all");
  });

  it("filters Configure Games pills by has_imu, guards last supported game, and derives Handhelds/custom group capabilities", () => {
    const defaultTokens = DEFAULT_GAMES_ITEMS.split(",");
    assert.deepEqual(
      buildOrderedPillItems(GAMES_ITEMS_CATALOG, defaultTokens, { has_imu: false }).map((p) => p.token),
      ["blocks", "drop_four", "bricks"],
    );
    assert.deepEqual(
      buildOrderedPillItems(GAMES_ITEMS_CATALOG, defaultTokens, { has_imu: true }).map((p) => p.token),
      ["marbles", "archery", "bricks"],
    );
    assert.deepEqual(
      buildOrderedPillItems(GAMES_ITEMS_CATALOG, defaultTokens, {}).map((p) => p.token),
      ["blocks", "drop_four", "marbles", "archery", "bricks"],
    );

    // On a non-IMU device with all 5 default games stored, turning off the 3rd visible game is blocked
    const { store: noImuStore } = createHeadlessStore({
      subentry_id: "sub_desk",
      capabilities: { has_imu: false, is_round: false },
      config: {
        device_slug: "desk_assistant",
        kind: "device",
        games_items: DEFAULT_GAMES_ITEMS,
      },
    });
    noImuStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/interface" });
    noImuStore.entity.toggleGameItemToken("blocks", false);
    noImuStore.entity.toggleGameItemToken("drop_four", false);
    assert.deepEqual(noImuStore.entity.getEnabledGamesItems(), [
      "marbles",
      "archery",
      "bricks",
    ]);
    noImuStore.entity.toggleGameItemToken("bricks", false);
    assert.equal(noImuStore.toastIsError, true);
    assert.ok(noImuStore.entity.getEnabledGamesItems().includes("bricks"));
    noImuStore.entity.discardDeviceBucket("sub_desk");

    // Symmetric guard on an IMU device: turning off the last IMU-supported game is blocked
    const { store: imuStore } = createHeadlessStore({
      subentry_id: "sub_pocket",
      capabilities: { has_imu: true, is_round: true },
      config: {
        device_slug: "pocket_assistant",
        kind: "device",
        games_items: DEFAULT_GAMES_ITEMS,
      },
    });
    imuStore.applyRoute({ prefix: "/latter", path: "devices/sub_pocket/interface" });
    imuStore.entity.toggleGameItemToken("archery", false);
    imuStore.entity.toggleGameItemToken("bricks", false);
    assert.deepEqual(imuStore.entity.getEnabledGamesItems(), [
      "blocks",
      "drop_four",
      "marbles",
    ]);
    imuStore.entity.toggleGameItemToken("marbles", false);
    assert.equal(imuStore.toastIsError, true);
    assert.ok(imuStore.entity.getEnabledGamesItems().includes("marbles"));
    imuStore.entity.discardDeviceBucket("sub_pocket");

    // Group baseline capability derivation across built-in archetypes, Handhelds, and custom groups
    const imuMember = imuStore.state!.system_devices.find((d) => d.subentry_id === "sub_pocket")!;
    const noImuMember = imuStore.state!.system_devices.find((d) => d.subentry_id === "sub_desk")!;
    const makeGroup = (id: string): DeviceGroup => ({
      id,
      name: id,
      description: "",
      builtin: id !== "custom_mix",
      include_display: false,
      include_interface: true,
    });
    const { has_imu: _omitImu, ...unknownMemberRest } = noImuMember;
    const unknownMember: SystemDeviceEntry = unknownMemberRest;

    assert.equal(deriveGroupCapabilities(makeGroup("pocket_carry"), []).has_imu, true);
    assert.equal(deriveGroupCapabilities(makeGroup("pocket_carry"), []).grid_cols, 2);
    assert.equal(deriveGroupCapabilities(makeGroup("wearables"), []).has_imu, true);
    assert.equal(deriveGroupCapabilities(makeGroup("wearables"), []).grid_cols, 2);
    assert.equal(deriveGroupCapabilities(makeGroup("wall_panels"), []).has_imu, false);
    assert.equal(deriveGroupCapabilities(makeGroup("wall_panels"), []).grid_cols, 3);
    assert.equal(deriveGroupCapabilities(makeGroup("wall_panels"), []).grid_rows, 3);

    // Handhelds spans IMU Mobile Assistant & non-IMU Remote Assistant
    assert.equal(deriveGroupCapabilities(makeGroup("handhelds"), []).has_imu, undefined);
    assert.equal(deriveGroupCapabilities(makeGroup("handhelds"), [imuMember]).has_imu, true);
    assert.equal(deriveGroupCapabilities(makeGroup("handhelds"), [noImuMember]).has_imu, false);
    assert.equal(
      deriveGroupCapabilities(makeGroup("handhelds"), [imuMember, noImuMember]).has_imu,
      undefined,
    );
    assert.equal(deriveGroupCapabilities(makeGroup("handhelds"), [unknownMember]).has_imu, undefined);

    // Custom groups match homogeneous IMU / non-IMU and open all games for mixed-IMU groups
    assert.equal(deriveGroupCapabilities(makeGroup("custom_mix"), []).has_imu, undefined);
    assert.equal(deriveGroupCapabilities(makeGroup("custom_mix"), [imuMember]).has_imu, true);
    assert.equal(deriveGroupCapabilities(makeGroup("custom_mix"), [noImuMember]).has_imu, false);
    assert.equal(
      deriveGroupCapabilities(makeGroup("custom_mix"), [imuMember, noImuMember]).has_imu,
      undefined,
    );

    // BatchController games_items pill lists filter cleanly for homogeneous targets and protect mixed targets
    const gamesCtrl: SharedControlItem = {
      key: "interface:pills:games",
      pref_key: "games_items",
      section: "interface",
      section_title: "Interface",
      name: "Games",
      domain: "pills",
      state: "",
      options: GAMES_ITEMS_CATALOG.map((g) => g.token),
      option_labels: Object.fromEntries(GAMES_ITEMS_CATALOG.map((g) => [g.token, g.label])),
      min: 1,
      targets: [
        {
          device_slug: "desk_assistant",
          device_group: "wall_panels",
          is_online: true,
          is_roaming: false,
          pref_key: "games_items",
          state: DEFAULT_GAMES_ITEMS,
        },
        {
          device_slug: "pocket_assistant",
          device_group: "pocket_carry",
          is_online: false,
          is_roaming: true,
          pref_key: "games_items",
          state: DEFAULT_GAMES_ITEMS,
        },
      ],
    };
    const { store: batchStore } = createHeadlessStore({ system_controls: [gamesCtrl] });

    // Mixed target ("all") exposes all 5 games
    assert.deepEqual(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).map((p) => p.token),
      ["blocks", "drop_four", "marbles", "archery", "bricks"],
    );
    // Toggling off blocks/drop_four is allowed, then toggling off bricks is blocked to protect non-IMU sub_desk
    batchStore.groups.stageBatchPillToggle(gamesCtrl, "blocks", false);
    batchStore.groups.stageBatchPillToggle(gamesCtrl, "drop_four", false);
    batchStore.toastIsError = false;
    batchStore.groups.stageBatchPillToggle(gamesCtrl, "bricks", false);
    assert.equal(batchStore.toastIsError, true);
    assert.equal(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).find((p) => p.token === "bricks")
        ?.state,
      "on",
    );

    // Homogeneous non-IMU target ("group:wall_panels") shows only non-IMU + universal games
    batchStore.groups.setBatchTargetFilter("group:wall_panels");
    assert.deepEqual(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).map((p) => p.token),
      ["blocks", "drop_four", "bricks"],
    );

    // Homogeneous IMU target ("group:pocket_carry") shows only IMU + universal games
    batchStore.groups.setBatchTargetFilter("group:pocket_carry");
    assert.deepEqual(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).map((p) => p.token),
      ["marbles", "archery", "bricks"],
    );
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

  it("renders core_rev and firmware_outdated warning banner/badges", () => {
    const flattenTemplate = (node: unknown): string => {
      if (node === null || node === undefined || node === nothing) return "";
      if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
        return String(node);
      }
      if (Array.isArray(node)) {
        return node.map(flattenTemplate).join("");
      }
      if (typeof node === "object") {
        const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
        if (Array.isArray(tpl.strings)) {
          let out = "";
          for (let i = 0; i < tpl.strings.length; i += 1) {
            out += tpl.strings[i] ?? "";
            if (Array.isArray(tpl.values) && i < tpl.values.length) {
              out += flattenTemplate(tpl.values[i]);
            }
          }
          return out;
        }
      }
      return "";
    };

    const { store: currentStore } = createHeadlessStore({
      live: { core_rev: "2026112402", proto_rev: 1, firmware_outdated: false },
    });
    currentStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });
    const summaryText = currentStore.tools.formatSystemInfoSummary();
    assert.ok(summaryText.includes("Protocol v1: v1"));
    assert.equal(summaryText.includes("SDK"), false);
    assert.equal(renderFirmwareOutdatedBanner(currentStore), nothing);
    const currentToolsHtml = flattenTemplate(renderDeviceSystemView(currentStore));
    assert.ok(currentToolsHtml.includes("diag-core-rev"));
    assert.ok(currentToolsHtml.includes("2026112402"));
    assert.equal(currentToolsHtml.includes("diag-firmware-outdated-badge"), false);

    // Outdated firmware renders warning banner on Overview & Tools and badge on Diagnostics & Status card
    const { store: outdatedStore } = createHeadlessStore({
      live: { core_rev: "2026112202", proto_rev: 0, firmware_outdated: true },
    });
    outdatedStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });
    const bannerHtml = flattenTemplate(renderFirmwareOutdatedBanner(outdatedStore));
    assert.ok(bannerHtml.includes("device-firmware-outdated-banner"));
    assert.ok(bannerHtml.includes("alert-warning"));
    assert.ok(bannerHtml.includes("Firmware update required"));
    assert.ok(bannerHtml.includes("rev 0"));
    assert.ok(bannerHtml.includes("rev 1"));

    const overviewHtml = flattenTemplate(renderDeviceOverviewView(outdatedStore));
    assert.ok(overviewHtml.includes("device-firmware-outdated-banner"));
    assert.ok(overviewHtml.includes("Firmware update required"));

    const outdatedToolsHtml = flattenTemplate(renderDeviceSystemView(outdatedStore));
    assert.ok(outdatedToolsHtml.includes("device-firmware-outdated-banner"));
    assert.ok(outdatedToolsHtml.includes("diag-core-rev"));
    assert.ok(outdatedToolsHtml.includes("diag-firmware-outdated-badge"));
    assert.ok(outdatedToolsHtml.includes("2026112202"));

    // BLE tags never show firmware outdated banners
    const { store: bleStore } = createHeadlessStore({
      config: { kind: "ble_tag", device_slug: "alex_phone" },
      live: { firmware_outdated: true },
    });
    assert.equal(renderFirmwareOutdatedBanner(bleStore), nothing);

    // BLE tag Overview renders full-width Status + Assignments (Col 1) + Nearby proxies (Col 2) with sorting & >5 overflow drawer
    const { store: bleProxiesStore } = createHeadlessStore({
      subentry_id: "sub_ble_1",
      config: { kind: "ble_tag", device_slug: "alex_phone", ble_category: "phone" },
      links: { latter_device_id: "dev_latter_ble_1" },
      system_devices: [
        {
          subentry_id: "sub_ble_1",
          device_slug: "alex_phone",
          title: "Alex's Phone",
          model_label: "Mobile Phone",
          area_id: "kitchen",
          has_assigned_area: false,
          area_label: "Roaming",
          status_code: "online",
          status_label: "Online",
          is_online: true,
          kind: "ble_tag",
          ble_category: "phone",
          has_battery: false,
          has_imu: false,
          is_roaming: true,
          device_group: "",
          device_remote_group: "",
          device_group_name: "Phones",
          assigned_person: "person.alex",
          active_area_name: "Kitchen",
          is_latter_native: false,
          battery_level: null,
          is_charging: false,
          is_usb_connected: false,
          wifi_rssi: null,
          ip_address: "",
          has_ble: true,
          ble_tracked: true,
          ble_survey_rows: [
            { scanner_name: "Garage Proxy", area_id: "garage", area_name: "Garage", raw_rssi: -82, offset_db: 0, effective_rssi: -82, distance_m: 9.1, age_seconds: 20, is_fresh: false, is_winner: false },
            { scanner_name: "Kitchen Proxy", area_id: "kitchen", area_name: "Kitchen", raw_rssi: -57, offset_db: 0, effective_rssi: -57, distance_m: 1.4, age_seconds: 2, is_fresh: true, is_winner: true },
            { scanner_name: "Office Proxy", area_id: "office", area_name: "Office", raw_rssi: -68, offset_db: 0, effective_rssi: -68, distance_m: 3.2, age_seconds: 3, is_fresh: true, is_winner: false },
            { scanner_name: "Hall Proxy", area_id: "hall", area_name: "Hallway", raw_rssi: -71, offset_db: 0, effective_rssi: -71, distance_m: 4.1, age_seconds: 4, is_fresh: true, is_winner: false },
            { scanner_name: "Studio Proxy", area_id: "studio", area_name: "Studio", raw_rssi: -74, offset_db: 0, effective_rssi: -74, distance_m: 4.8, age_seconds: 5, is_fresh: true, is_winner: false },
            { scanner_name: "Entry Proxy", area_id: "entry", area_name: "Entryway", raw_rssi: -77, offset_db: 0, effective_rssi: -77, distance_m: 6.0, age_seconds: 6, is_fresh: true, is_winner: false },
          ],
          ble_packets_seen: 42,
          is_current: true,
        },
      ],
    });
    bleProxiesStore.activeSubentryId = "sub_ble_1";
    const bleOvHtml = flattenTemplate(renderDeviceOverviewView(bleProxiesStore));
    assert.ok(bleOvHtml.includes("card-device-status"));
    assert.ok(bleOvHtml.includes("Device page"));
    assert.ok(bleOvHtml.includes("Download backup"));
    assert.ok(bleOvHtml.includes("card-device-assignments"));
    assert.ok(bleOvHtml.includes("card-ble-nearby-proxies"));
    assert.ok(bleOvHtml.includes("Closest"));
    assert.ok(bleOvHtml.includes("Kitchen Proxy"));
    assert.ok(bleOvHtml.includes("overview-more-proxies-drawer"));
    assert.ok(bleOvHtml.includes("More proxies (1)"));
    assert.ok(bleOvHtml.includes(" (stale)"));
    assert.ok(bleOvHtml.indexOf("Kitchen") < bleOvHtml.indexOf("Office"));
  });

  it("wires 3-way glass_style across Display view, Group baselines, Batch controls, and capability gates", async () => {
    const flattenTemplate = (node: unknown): string => {
      if (node === null || node === undefined || node === nothing) return "";
      if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
        return String(node);
      }
      if (Array.isArray(node)) {
        return node.map(flattenTemplate).join("");
      }
      if (typeof node === "object") {
        const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
        if (Array.isArray(tpl.strings)) {
          let out = "";
          for (let i = 0; i < tpl.strings.length; i += 1) {
            out += tpl.strings[i] ?? "";
            if (Array.isArray(tpl.values) && i < tpl.values.length) {
              out += flattenTemplate(tpl.values[i]);
            }
          }
          return out;
        }
      }
      return "";
    };

    // `glass_style` and `do_not_disturb` are supported on all Latter Devices (`always`)
    assert.equal(isCatalogItemSupported(DEVICE_PREF_SPECS_MAP.glass_style!, {}), true);
    assert.equal(isCatalogItemSupported(DEVICE_PREF_SPECS_MAP.do_not_disturb!, {}), true);

    const glassPref = {
      key: "glass_style",
      label: "Glass Style",
      section: "display",
      group_tier: "display",
      domain: "select",
      value: "Auto",
      options: ["Auto", "Clear", "Dark"],
    };
    const glassBatchCtrl: SharedControlItem = {
      key: "display:select:glass_style",
      pref_key: "glass_style",
      section: "display",
      section_title: "Display",
      name: "Glass Style",
      domain: "select",
      options: ["Auto", "Clear", "Dark"],
      targets: [
        {
          device_slug: "desk_assistant",
          device_group: "wall_panels",
          is_online: true,
          is_roaming: false,
          pref_key: "glass_style",
          state: "Auto",
        },
        {
          device_slug: "pocket_assistant",
          device_group: "pocket_carry",
          is_online: false,
          is_roaming: true,
          pref_key: "glass_style",
          state: "Clear",
        },
      ],
    };

    const { store, wsLog } = createHeadlessStore({
      config: {
        device_slug: "desk_assistant",
        kind: "device",
        is_roaming: false,
        device_group: "wall_panels",
        glass_style: "Auto",
      },
      device_prefs: [glassPref],
      system_controls: [glassBatchCtrl],
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });

    // 1. Device -> Display renders `#cfg-glass_style` with Auto / Clear / Dark & description
    const displayHtml = flattenTemplate(renderDeviceDisplayView(store));
    assert.ok(displayHtml.includes("cfg-glass_style"));
    assert.ok(displayHtml.includes("Glass style"));
    assert.ok(displayHtml.includes("Auto adapts contrast over bright backdrops"));
    assert.ok(displayHtml.includes("Clear"));
    assert.ok(displayHtml.includes("Dark"));

    // Staging `glass_style` flushes cleanly via `save_device_config`
    store.entity.stageDeviceSetting("glass_style", "Dark", "cfg-glass_style", 60_000);
    await store.entity.flushDeviceBucket("sub_desk");
    assert.equal(wsLog.length, 1);
    assert.deepEqual((wsLog[0]?.payload as Record<string, unknown>)?.config, {
      glass_style: "Dark",
    });

    // 2. Group Baseline Drawer renders `Glass style` under Display tier when `include_display: true`
    const displayGroup: DeviceGroup = {
      id: "custom_display",
      name: "Bright Areas",
      description: "Display group",
      builtin: false,
      include_display: true,
      include_interface: false,
      device_config: { glass_style: "Clear", accent_color: "Steel Blue" },
    };
    store.openGroupIds.add("custom_display");
    const deskMember = store.state!.system_devices.find((d) => d.subentry_id === "sub_desk")!;
    const groupDrawerHtml = flattenTemplate(
      renderGroupBaselineDrawer(store, displayGroup, [deskMember], [deskMember]),
    );
    assert.ok(groupDrawerHtml.includes("Glass style"));
    assert.ok(groupDrawerHtml.includes("Glass style for Bright Areas"));

    // Group overlay respects `include_display` for `glass_style` (`group_tier: "display"`)
    const payloadWithDisplayGrp = structuredClone(store.state!);
    payloadWithDisplayGrp.device_groups = [displayGroup];
    payloadWithDisplayGrp.config.device_group = "custom_display";
    payloadWithDisplayGrp.config.glass_style = "Clear";
    applyDevicePatchToPayload(payloadWithDisplayGrp, { glass_style: "Dark" });
    assert.equal(payloadWithDisplayGrp.config.device_group, "custom");
    applyDevicePatchToPayload(payloadWithDisplayGrp, { device_group: "custom_display" });
    assert.equal(payloadWithDisplayGrp.config.glass_style, "Clear");

    // 3. BatchController detects Mixed `glass_style` values, stages `"Dark"`, and respects group tier flags
    const effBefore = store.groups.getEffectiveBatchValue(glassBatchCtrl);
    assert.equal(effBefore.mixed, true);
    store.groups.stageBatchSetting("glass_style", "Dark");
    const effAfter = store.groups.getEffectiveBatchValue(glassBatchCtrl);
    assert.equal(effAfter.staged, true);
    assert.equal(effAfter.value, "Dark");
    // Builtin groups (`wall_panels`, `pocket_carry`) have `include_display: false`, so Display-tier `glass_style` detaches 0
    assert.equal(store.groups.previewBatchDetachmentCount(), 0);
    // Assigning `sub_desk` to `custom_display` (`include_display: true`) makes `glass_style` detach exactly 1 device
    store.state!.device_groups = [...store.state!.device_groups, displayGroup];
    store.state!.system_devices = store.state!.system_devices.map((d) =>
      d.subentry_id === "sub_desk" ? { ...d, device_group: "custom_display" } : d,
    );
    assert.equal(store.groups.previewBatchDetachmentCount(), 1);
    // `GROUP_DRIFT_EXEMPT_KEYS` (`do_not_disturb`) never cause detachment even for display-group members
    store.batchDraft.clear();
    store.groups.stageBatchSetting("do_not_disturb", true);
    assert.equal(store.groups.previewBatchDetachmentCount(), 0);
  });

  it("renders grouped Home screen element toggles, conditional tap actions, and battery gating (D-085)", () => {
    // 1. Battery display shows all 5 new controls + Home elements / Background subsections + "None" option
    const { store: battStore } = createHeadlessStore({
      capabilities: { has_battery: true, is_round: true },
      config: {
        home_screen_enabled: true,
        home_show_time: true,
        home_show_date: true,
        home_show_weather: true,
        home_show_battery: true,
        home_clock_tap_action: "Time App",
        home_date_tap_action: "Overview",
        home_weather_tap_action: "Current Weather",
      },
    });
    const fullHtml = flattenTemplate(renderDeviceInterfaceView(battStore));
    assert.ok(fullHtml.includes("Home elements"));
    assert.ok(fullHtml.includes("Background"));
    assert.ok(fullHtml.includes("cfg-home_show_time"));
    assert.ok(fullHtml.includes("cfg-home_clock_tap_action"));
    assert.ok(fullHtml.includes("cfg-home_show_date"));
    assert.ok(fullHtml.includes("cfg-home_date_tap_action"));
    assert.ok(fullHtml.includes("cfg-home_show_weather"));
    assert.ok(fullHtml.includes("cfg-home_weather_tap_action"));
    assert.ok(fullHtml.includes("cfg-home_show_battery"));
    assert.ok(fullHtml.includes("5-day forecast"));
    assert.ok(fullHtml.includes("None"));

    // 2. Hiding Time / Date / Weather hides their paired tap selects; non-battery device hides Show battery
    const { store: wallStore } = createHeadlessStore({
      capabilities: { has_battery: false, is_round: false },
      config: {
        home_screen_enabled: true,
        start_screen: "Clock Face",
        home_show_time: false,
        home_show_date: false,
        home_show_weather: false,
      },
    });
    const hiddenHtml = flattenTemplate(renderDeviceInterfaceView(wallStore));
    assert.ok(hiddenHtml.includes("cfg-home_show_time"));
    assert.equal(hiddenHtml.includes("cfg-home_clock_tap_action"), false);
    assert.equal(hiddenHtml.includes("cfg-home_date_tap_action"), false);
    assert.equal(hiddenHtml.includes("cfg-home_weather_tap_action"), false);
    assert.equal(hiddenHtml.includes("cfg-home_show_battery"), false);
    // Start screen == Clock Face still shows Clock face selector cleanly when Home time is hidden
    assert.ok(hiddenHtml.includes("cfg-clock_face"));

    // 3. Group Baseline Drawer omits Show battery for wall_panels (has_battery: false) and includes it for pocket_carry
    const deskMember = wallStore.state!.system_devices.find((d) => d.subentry_id === "sub_desk")!;
    const wallGroup: DeviceGroup = {
      id: "wall_panels",
      name: "Wall & Desk Panels",
      description: "Stationary displays",
      builtin: true,
      include_display: false,
      include_interface: true,
      device_config: { home_show_time: true, home_show_date: false, home_show_weather: true },
    };
    wallStore.openGroupIds.add("wall_panels");
    const wallGrpHtml = flattenTemplate(
      renderGroupBaselineDrawer(wallStore, wallGroup, [deskMember], [deskMember]),
    );
    assert.ok(wallGrpHtml.includes("Home time tap"));
    assert.equal(wallGrpHtml.includes("Home date tap"), false);
    assert.ok(wallGrpHtml.includes("Home weather tap"));
    assert.equal(wallGrpHtml.includes("Show battery"), false);

    const pocketGroup: DeviceGroup = {
      id: "pocket_carry",
      name: "Pocket Carry",
      description: "Battery displays",
      builtin: true,
      include_display: false,
      include_interface: true,
      device_config: {},
    };
    battStore.openGroupIds.add("pocket_carry");
    const pocketGrpHtml = flattenTemplate(
      renderGroupBaselineDrawer(battStore, pocketGroup, [], [deskMember]),
    );
    assert.ok(pocketGrpHtml.includes("Show battery"));
  });

  it("deduplicates Wi-Fi Signal in Device System and surfaces Power & battery telemetry in Device Power", () => {
    const { store } = createHeadlessStore({
      capabilities: { has_battery: true },
      system_devices: [
        {
          subentry_id: "sub_desk",
          kind: "device",
          device_slug: "mobile_assistant",
          title: "Mobile Assistant",
          is_online: true,
          is_current: true,
          wifi_rssi: -58,
          battery_level: 84,
          is_charging: true,
        } as SystemDeviceEntry,
      ],
      esphome: {
        device: { node_name: "mobile-assistant", mac: "AA:BB:CC:DD:EE:FF" },
        sections: [
          {
            id: "network",
            title: "Network & diagnostics",
            items: [
              {
                entity_id: "sensor.mobile_assistant_wi_fi_signal",
                key: "",
                domain: "sensor",
                name: "Wi-Fi Signal",
                state: "-58",
                unit: "dBm",
                device_class: "signal_strength",
              },
              {
                entity_id: "sensor.mobile_assistant_uptime",
                key: "",
                domain: "sensor",
                name: "Uptime",
                state: "420",
                unit: "s",
                device_class: "duration",
              },
            ],
          },
          {
            id: "battery",
            title: "Battery & power",
            items: [
              {
                entity_id: "sensor.mobile_assistant_battery_level",
                key: "",
                domain: "sensor",
                name: "Battery Level",
                state: "84",
                unit: "%",
                device_class: "battery",
                category: "diagnostic",
              },
              {
                entity_id: "sensor.mobile_assistant_battery_voltage",
                key: "",
                domain: "sensor",
                name: "Battery Voltage",
                state: "4.12",
                unit: "V",
                device_class: "voltage",
                category: "diagnostic",
              },
              {
                entity_id: "sensor.mobile_assistant_battery_charge_state",
                key: "",
                domain: "sensor",
                name: "Battery Charge State",
                state: "Charging",
                unit: "",
                device_class: "",
                category: "diagnostic",
              },
            ],
          },
        ],
      } as StudioStatePayload["esphome"],
    });

    const toolsHtml = flattenTemplate(renderDeviceSystemView(store));
    const wifiOccurrences = toolsHtml.match(/Wi-Fi signal|Wi-Fi Signal|System Wi-Fi Signal/g) || [];
    assert.equal(wifiOccurrences.length, 1);
    assert.ok(toolsHtml.includes("diag-battery-row"));
    assert.ok(toolsHtml.includes("4.12 V"));
    assert.ok(toolsHtml.includes("Charging"));
    assert.ok(toolsHtml.includes("Battery voltage"));
    assert.ok(toolsHtml.includes("Uptime"));

    const powerHtml = flattenTemplate(renderDevicePowerView(store));
    assert.ok(powerHtml.includes("Power &amp; battery") || powerHtml.includes("Power & battery"));
    assert.ok(powerHtml.includes("Battery voltage"));
    assert.ok(powerHtml.includes("Battery level"));
  });

  it("merges and deduplicates ma_speakers and remotes in volume_overrides source choices and addVolumeOverrideRowOp", () => {
    const deduped = getVolumeOverrideSourceChoices({
      ma_speakers: [
        { id: "media_player.kitchen", name: "Kitchen — built-in speaker (media_player.kitchen)" },
        { id: "", name: "Empty id ignored" },
      ],
      remotes: [
        { id: "media_player.kitchen", name: "Kitchen (media_player.kitchen)" },
        { id: "remote.shield_tv", name: "Shield TV (remote.shield_tv)" },
        { id: "media_player.lg_oled", name: "LG OLED (media_player.lg_oled)" },
      ],
    });
    assert.deepEqual(deduped, [
      { id: "media_player.kitchen", name: "Kitchen — built-in speaker (media_player.kitchen)" },
      { id: "remote.shield_tv", name: "Shield TV (remote.shield_tv)" },
      { id: "media_player.lg_oled", name: "LG OLED (media_player.lg_oled)" },
    ]);

    const { store: viewStore } = createHeadlessStore({
      catalog: {
        ma_speakers: [
          { id: "media_player.kitchen", name: "Kitchen — built-in speaker (media_player.kitchen)" },
        ],
        remotes: [
          { id: "media_player.kitchen", name: "Kitchen (media_player.kitchen)" },
          { id: "remote.shield_tv", name: "Shield TV (remote.shield_tv)" },
        ],
        volume_targets: [
          { id: "media_player.marantz_avr", name: "Marantz AVR (media_player.marantz_avr)" },
        ],
      },
      system_config: {
        weather_entity: "",
        alarm_entities: [],
        thermostat_entities: [],
        lock_entities: [],
        garage_entities: [],
        vacuum_entities: [],
        broadcast_speakers: [],
        broadcast_phrases: [],
        camera_entities: [],
        remotes_list: ["remote.shield_tv"],
        remote_groups: [],
        volume_overrides: [
          { speaker: "remote.shield_tv", target: "media_player.marantz_avr" },
        ],
        calendar_entities: [],
        custom_colors: [],
        doorbell_noise_reduction: "strong",
      },
    });
    const remotesHtml = flattenTemplate(renderSystemRemotesView(viewStore));
    assert.ok(remotesHtml.includes("Kitchen — built-in speaker (media_player.kitchen)"));
    assert.ok(remotesHtml.includes("Shield TV (remote.shield_tv)"));
    const kitchenOptionMatches = remotesHtml.match(/value=media_player\.kitchen\b|value="media_player\.kitchen"/g) || [];
    assert.equal(kitchenOptionMatches.length, 1);

    // Fallback when ma_speakers is empty uses remotes[0].id
    const { store: fallbackStore } = createHeadlessStore({
      catalog: {
        ma_speakers: [],
        remotes: [{ id: "remote.shield_tv", name: "Shield TV (remote.shield_tv)" }],
        volume_targets: [{ id: "number.avr_master", name: "AVR Master (number.avr_master)" }],
      },
    });
    addVolumeOverrideRowOp(fallbackStore);
    assert.deepEqual(fallbackStore.state?.system_config?.volume_overrides, [
      { speaker: "remote.shield_tv", target: "number.avr_master" },
    ]);

    // Uncapped >10 volume overrides, remotes, cameras, and >20 remote groups
    const initialCams = fallbackStore.state?.system_config?.camera_entities?.length || 0;
    for (let i = 0; i < 14; i += 1) {
      addVolumeOverrideRowOp(fallbackStore);
    }
    assert.equal(fallbackStore.state?.system_config?.volume_overrides?.length, 15);
    for (let i = 0; i < 15; i += 1) {
      fallbackStore.entity.addStringListRow("remotes_list", `remote.tv_${i}`);
      fallbackStore.entity.addStringListRow("camera_entities", `camera.cam_${i}`);
    }
    assert.equal(fallbackStore.state?.system_config?.remotes_list?.length, 15);
    assert.equal(fallbackStore.state?.system_config?.camera_entities?.length, initialCams + 15);
    for (let i = 0; i < 25; i += 1) {
      fallbackStore.entity.addRemoteGroupRow();
    }
    assert.equal(fallbackStore.state?.system_config?.remote_groups?.length, 25);
  });

  it("always renders resolved_ma_player and ma_link_source on Device Audio without node_name guessing", () => {
    const flattenTemplate = (node: unknown): string => {
      if (node == null || node === false || node === true || node === nothing) {
        return "";
      }
      if (typeof node === "string" || typeof node === "number") {
        return String(node);
      }
      if (Array.isArray(node)) {
        return node.map(flattenTemplate).join("");
      }
      if (typeof node === "object") {
        const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
        if (Array.isArray(tpl.strings)) {
          let out = "";
          for (let i = 0; i < tpl.strings.length; i += 1) {
            out += tpl.strings[i] ?? "";
            if (Array.isArray(tpl.values) && i < tpl.values.length) {
              out += flattenTemplate(tpl.values[i]);
            }
          }
          return out;
        }
      }
      return "";
    };

    const maChoices = [
      { id: "media_player.office_sendspin", name: "Office Assistant (media_player.office_sendspin)" },
      { id: "media_player.kitchen", name: "Kitchen (media_player.kitchen)" },
    ];
    const spkChoices = [
      { id: "media_player.garage_hifi", name: "Garage HiFi (media_player.garage_hifi)" },
      {
        id: "media_player.desk_panel_music",
        name: "Desk Panel — built-in speaker (media_player.desk_panel_music)",
      },
    ];

    // 1. Auto-linked via Sendspin (D-106): pairing picker hides on Device -> Audio,
    //    read-only link renders in Device -> System -> Diagnostics, and speaker-equipped display
    //    orders built-in speaker first with no duplicate "Automatic" option.
    const { store: autoStore } = createHeadlessStore({
      config: { device_slug: "desk_panel", default_speaker: "", ma_player_entity: "" } as StudioStatePayload["config"],
      live: {
        local_speaker: "media_player.desk_panel_music",
        ma_link_matched: true,
        resolved_ma_player: "media_player.office_sendspin",
        ma_link_source: "sendspin",
      },
      catalog: { ma_players: maChoices, ma_speakers: spkChoices },
    });
    const autoHtml = flattenTemplate(renderDeviceAudioView(autoStore));
    assert.ok(autoHtml.includes("card-music-playback"));
    assert.ok(!autoHtml.includes("row-ma-player-entity"));
    assert.ok(!autoHtml.includes("Active Area speaker (automatic)"));
    assert.ok(
      autoHtml.indexOf("media_player.desk_panel_music") <
        autoHtml.indexOf("media_player.garage_hifi"),
    );

    const sysHtml = flattenTemplate(renderDeviceSystemView(autoStore));
    assert.ok(sysHtml.includes("diag-ma-player-row"));
    assert.ok(sysHtml.includes("media_player.office_sendspin"));
    assert.ok(sysHtml.includes("Sendspin"));

    // 2. Manual override still surfaces pairing row on Device -> Audio with manual description
    const { store: manualStore } = createHeadlessStore({
      config: {
        device_slug: "desk_panel",
        ma_player_entity: "media_player.kitchen",
      } as StudioStatePayload["config"],
      live: {
        local_speaker: "media_player.desk_panel_music",
        ma_link_matched: true,
        resolved_ma_player: "media_player.kitchen",
        ma_link_source: "manual",
      },
      catalog: { ma_players: maChoices, ma_speakers: spkChoices },
    });
    const manualHtml = flattenTemplate(renderDeviceAudioView(manualStore));
    assert.ok(manualHtml.includes("row-ma-player-entity"));
    assert.ok(manualHtml.includes("Manual pairing override: media_player.kitchen"));

    // 3. Unmatched renders pairing picker on Audio + warning chip in System Diagnostics
    const { store: unmatchedStore } = createHeadlessStore({
      config: { device_slug: "desk_panel", ma_player_entity: "" } as StudioStatePayload["config"],
      live: {
        local_speaker: "",
        ma_link_matched: false,
        resolved_ma_player: "",
        ma_link_source: "unmatched",
      },
      catalog: { ma_players: maChoices, ma_speakers: spkChoices.slice(0, 1) },
    });
    const unmatchedHtml = flattenTemplate(renderDeviceAudioView(unmatchedStore));
    assert.ok(unmatchedHtml.includes("row-ma-player-entity"));
    assert.ok(unmatchedHtml.includes("Active Area speaker (automatic)"));
    assert.ok(
      unmatchedHtml.includes(
        "No Music Assistant player matched this Device's built-in speaker automatically",
      ),
    );
    assert.ok(!unmatchedHtml.includes("media_player.desk_panel"));
    const unmatchedSysHtml = flattenTemplate(renderDeviceSystemView(unmatchedStore));
    assert.ok(unmatchedSysHtml.includes("diag-ma-player-row"));
    assert.ok(unmatchedSysHtml.includes("Unmatched"));

    // 4. Music app config modal exposes Configure music speaker jump button targeting card-music-playback
    autoStore.appConfigModal = { open: true, app: "music" };
    const modalTpl = renderAppConfigModalBody(autoStore);
    const modalHtml = flattenTemplate(modalTpl);
    assert.ok(modalHtml.includes("btn-music-open-audio"));
    assert.ok(modalHtml.includes("Configure music speaker"));

    const findClickHandler = (tpl: unknown): (() => void) | null => {
      if (!tpl || typeof tpl !== "object") return null;
      const t = tpl as { strings?: readonly string[]; values?: readonly unknown[] };
      if (Array.isArray(t.strings) && Array.isArray(t.values)) {
        for (let i = 0; i < t.strings.length; i++) {
          if (t.strings[i]?.includes("btn-music-open-audio") && typeof t.values[i] === "function") {
            return t.values[i] as () => void;
          }
        }
        for (const v of t.values) {
          if (Array.isArray(v)) {
            for (const item of v) {
              const hit = findClickHandler(item);
              if (hit) return hit;
            }
          } else {
            const hit = findClickHandler(v);
            if (hit) return hit;
          }
        }
      }
      return null;
    };
    const openCalls: Array<[string, string | undefined]> = [];
    autoStore.openDeviceSection = (viewId, cardId) => {
      openCalls.push([viewId, cardId]);
    };
    const clickFn = findClickHandler(modalTpl);
    assert.ok(clickFn, "Expected @click handler on #btn-music-open-audio");
    clickFn();
    assert.deepEqual(openCalls, [["audio_voice", "card-music-playback"]]);
    assert.equal(autoStore.appConfigModal.open, false);
  });

  it("supports Device System routing, group drift-exempt keys, and PIN missing alert (D-090/D-091)", () => {
    // 1. Device System route
    assert.equal(deviceHasView("system", {}), true);

    // 2. Group drift-exempt brightness & alert_volume keys never detach a grouped Device to Custom
    const payload = {
      subentry_id: "sub_desk",
      config: {
        device_group: "handhelds",
        day_brightness: 90,
        night_brightness: 35,
        bedtime_brightness: 15,
        screensaver_brightness: 0,
        alert_volume: 80,
        tap_to_wake: "Single Tap",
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
            tap_to_wake: "Single Tap",
          },
        },
      ],
      device_prefs: [
        { key: "day_brightness", group_tier: null, value: 90 },
        { key: "screensaver_brightness", group_tier: "display", value: 0 },
        { key: "alert_volume", group_tier: null, value: 80 },
        { key: "tap_to_wake", group_tier: "behavior", value: "Single Tap" },
      ],
      system_devices: [{ subentry_id: "sub_desk", device_group: "handhelds" }],
    } as unknown as StudioStatePayload;
    applyDevicePatchToPayload(payload, {
      day_brightness: 55,
      alert_volume: 60,
      screensaver_brightness: 25,
      native_ble_tracking: false,
    });
    assert.equal(payload.config?.device_group, "handhelds");
    applyDevicePatchToPayload(payload, { tap_to_wake: "Double Tap" });
    assert.equal(payload.config?.device_group, "custom");

    // 3. Device System view renders settings_access_policy & missing-PIN warning alert
    const { store: sysStore } = createHeadlessStore({
      capabilities: {},
      config: {
        device_slug: "desk_panel",
        security_pin_policy: "auto",
        settings_access_policy: "Require PIN",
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

    // Return a stale response ("58") from the WS command to simulate ESPHome echoing slightly later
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
    assert.ok(volCmd);
    assert.deepEqual(volCmd.payload, { entity_id: speakerEid, level: 75 });
    assert.equal(
      store.state?.speaker_volume?.state,
      "75",
      "Optimistic speaker_volume must hold across a stale command response",
    );
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), true);

    // A stale subscription push must still keep the optimistic value
    store.ingestPayload(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "58" },
      }),
      false,
    );
    assert.equal(store.state?.speaker_volume?.state, "75");

    // Once matching state arrives, pending entry clears cleanly
    store.ingestPayload(
      structuredClone({
        ...store.state!,
        speaker_volume: { ...store.state!.speaker_volume!, state: "75" },
      }),
      false,
    );
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);

    // On WS rejection, speaker_volume rolls back to its previous state ("75")
    failNext = true;
    await store.entity.espNumber(speakerEid, 90);
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);

    // Updating volume_step_size overlays payload.speaker_volume.step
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

    // Rapid drags 50 -> 30 -> 60 -> 75 while Call 1 (30) is in-flight
    const p1 = store.entity.espNumber(speakerEid, 30);
    const p2 = store.entity.espNumber(speakerEid, 60);
    const p3 = store.entity.espNumber(speakerEid, 75);

    assert.equal(pendingCalls.length, 1, "Only the first drag should be dispatched immediately");
    assert.deepEqual(pendingCalls[0]!.msg.payload, { entity_id: speakerEid, level: 30 });
    assert.equal(store.state?.speaker_volume?.state, "75");

    // Failing stale Call 1 must NOT roll back "75"; it must dispatch ONE coalesced Call 2 (75),
    // and superseded Call 2 promise (`p2`) stays chained to Call 3 (`p3`) rather than resolving early.
    let p2Settled = false;
    void p2.then(() => {
      p2Settled = true;
    });
    pendingCalls.shift()!.reject(new Error("stale drag 30 failed"));
    await p1;
    await Promise.resolve();
    assert.equal(p2Settled, false, "Coalesced p2 must wait for latest coalesced Call 2 to settle");
    assert.equal(store.state?.speaker_volume?.state, "75");
    assert.equal(pendingCalls.length, 1, "Superseded 60 must coalesce into a single 75 call");
    assert.deepEqual(pendingCalls[0]!.msg.payload, { entity_id: speakerEid, level: 75 });

    // Failing latest Call 2 must roll back to true server-confirmed "50" and settle both p2 & p3
    pendingCalls.shift()!.reject(new Error("latest drag 75 failed"));
    await Promise.all([p2, p3]);
    assert.equal(p2Settled, true);
    assert.equal(store.state?.speaker_volume?.state, "50");
    assert.equal(store.pendingEntityStates.has(`sub_desk:${speakerEid}`), false);

    // A -> B -> A drag (50 -> 70 -> 50): stale "50" push while Call 1 (70) is in-flight must NOT clear pending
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
    assert.equal(
      store.pendingEntityStates.has(`sub_desk:${speakerEid}`),
      true,
      "Pending entry must remain active while in-flight calls remain",
    );

    // Call 1 returns stale "70"; queued "50" must keep UI at "50"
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

    // Cross-device isolation: sub_pocket payload must not receive sub_desk's pending state
    const pocketPayload = structuredClone({
      ...store.state!,
      subentry_id: "sub_pocket",
      speaker_volume: { ...store.state!.speaker_volume!, state: "90" },
    });
    overlayPendingEntityStates(pocketPayload, store.pendingEntityStates);
    assert.equal(pocketPayload.speaker_volume?.state, "90");

    // Completing Call 2 with matching "50" clears pending cleanly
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

  it("rolls back all expanded device_group keys (protecting newer edits) and mirrors native_ble_tracking -> ble_auto_switch", async () => {
    const { store } = createHeadlessStore({
      config: {
        device_slug: "desk_assistant",
        device_group: "custom",
        wake_word_mode: "Always On",
        tap_to_wake: "Always On",
        pickup_to_wake: "Enabled",
        native_ble_tracking: false,
        ble_auto_switch: false,
      } as StudioStatePayload["config"],
      device_prefs: [
        {
          key: "wake_word_mode",
          label: "Wake word mode",
          section: "voice",
          group_tier: "behavior",
          domain: "select",
          value: "Always On",
          options: ["Always On", "Docked Only", "Disabled"],
        },
        {
          key: "tap_to_wake",
          label: "Tap to wake",
          section: "power",
          group_tier: "behavior",
          domain: "select",
          value: "Always On",
          options: ["Always On", "Docked Only", "Never"],
        },
        {
          key: "pickup_to_wake",
          label: "Pickup to wake",
          section: "power",
          group_tier: "behavior",
          domain: "select",
          value: "Enabled",
          options: ["Enabled", "Disabled"],
        },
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
        ((msg.payload as { config?: Record<string, unknown> })?.config?.native_ble_tracking ===
          true)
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

    // Switch device_group custom -> pocket_carry (expands wake_word_mode, tap_to_wake, pickup_to_wake)
    store.entity.stageDeviceSetting("device_group", "pocket_carry", undefined, 0);
    assert.equal(store.state?.config.device_group, "pocket_carry");
    assert.equal(store.state?.config.wake_word_mode, "Docked Only");
    assert.equal(store.state?.config.tap_to_wake, "Docked Only");
    assert.equal(store.state?.config.pickup_to_wake, "Disabled");

    const flushPromise = store.entity.flushDeviceBucket("sub_desk");
    await Promise.resolve();
    // While Call 1 is in-flight, user edits tap_to_wake to a newer value
    store.entity.stageDeviceSetting("tap_to_wake", "Never", undefined, 0);
    assert.equal(store.state?.config.tap_to_wake, "Never");

    rejectGroupSave(new Error("group save failed"));
    await flushPromise;

    // Failed expanded keys roll back; newer tap_to_wake edit is preserved
    assert.equal(store.state?.config.device_group, "custom");
    assert.equal(store.state?.config.wake_word_mode, "Always On");
    assert.equal(store.state?.config.pickup_to_wake, "Enabled");
    assert.equal(store.state?.config.tap_to_wake, "Never");

    // Flush the newer tap_to_wake edit so bucket is clean
    await store.entity.flushDeviceBucket("sub_desk");

    // native_ble_tracking false -> true optimistically enables ble_auto_switch, and rolls both back on failure
    store.entity.stageDeviceSetting("native_ble_tracking", true, undefined, 0);
    assert.equal(store.state?.config.native_ble_tracking, true);
    assert.equal(store.state?.config.ble_auto_switch, true);
    await store.entity.flushDeviceBucket("sub_desk");
    assert.equal(store.state?.config.native_ble_tracking, false);
    assert.equal(store.state?.config.ble_auto_switch, false);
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

    const deskSnap = structuredClone(store.state!);
    deskSnap.subentry_id = "sub_desk";
    deskSnap.esphome = {
      sections: [
        {
          id: "lights",
          title: "Lights",
          items: [{ entity_id: sharedEid, domain: "light", name: "Shared", state: "off" }],
        },
      ],
    };
    overlayPendingEntityStates(deskSnap, pendingMap);
    assert.equal(deskSnap.esphome?.sections?.[0]?.items[0]?.state, "on");

    const pocketSnap = structuredClone(store.state!);
    pocketSnap.subentry_id = "sub_pocket";
    pocketSnap.esphome = {
      sections: [
        {
          id: "lights",
          title: "Lights",
          items: [{ entity_id: sharedEid, domain: "light", name: "Shared", state: "on" }],
        },
      ],
    };
    overlayPendingEntityStates(pocketSnap, pendingMap);
    assert.equal(pocketSnap.esphome?.sections?.[0]?.items[0]?.state, "off");
    assert.equal(pendingMap.size, 2);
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

  it("renders D-094 lux-only Areas without BLE warnings, collapses uninstrumented Areas, formats skipped calibration toasts, and wires Configure ambient light handoff", async () => {
    // 1. BLE-less System with lux-only Area, clear sensor-only Area, and uninstrumented Area
    const { store } = createHeadlessStore({
      ble_proxy_count: 0,
      system_devices: [
        {
          subentry_id: "sub_desk",
          device_slug: "desk_assistant",
          title: "Desk Assistant",
          model_label: "Desk Assistant 4.0\"",
          area_id: "conservatory",
          has_assigned_area: true,
          area_label: "Conservatory",
          status_code: "online",
          status_label: "Online",
          is_online: true,
          kind: "device",
          has_battery: false,
          is_roaming: false,
          device_group: "wall_panels",
          device_remote_group: "area_auto",
          device_group_name: "Wall & Desk Panels",
          assigned_person: "",
          active_area_name: "Conservatory",
          is_latter_native: true,
          battery_level: null,
          is_charging: false,
          is_usb_connected: true,
          wifi_rssi: -48,
          ip_address: "192.168.10.24",
          has_ble: false,
          ble_tracked: false,
          ble_survey_rows: [],
          ble_packets_seen: 0,
          is_current: true,
        },
      ],
      ble_area_signatures: [
        {
          area_id: "conservatory",
          area_name: "Conservatory",
          has_ble_proxy: false,
          has_signature: false,
          scanner_count: 0,
          sample_count: 0,
          captured_at: "",
        },
        {
          area_id: "hallway",
          area_name: "Hallway",
          has_ble_proxy: false,
          has_signature: false,
          scanner_count: 0,
          sample_count: 0,
          captured_at: "",
        },
        {
          area_id: "storage",
          area_name: "Storage",
          has_ble_proxy: false,
          has_signature: false,
          scanner_count: 0,
          sample_count: 0,
          captured_at: "",
        },
      ],
      catalog: {
        illuminance_sensors: [
          {
            entity_id: "sensor.conservatory_lux",
            name: "Shared Lux",
            lux: 120,
            lux_display: "120",
            unit: "lx",
            available: true,
            area_id: "conservatory",
            area_name: "Conservatory",
          },
          {
            entity_id: "sensor.patio_lux",
            name: "Shared Lux",
            lux: 480,
            lux_display: "480",
            unit: "lx",
            available: false,
            area_id: "patio",
            area_name: "Patio",
          },
        ],
      },
      device_prefs: [
        {
          key: "auto_brightness_mode",
          label: "Auto brightness mode",
          section: "display",
          group_tier: "behavior",
          domain: "select",
          value: "Ambient Light",
          options: ["Disabled", "Sun Synchronized", "Time Schedule", "Ambient Light"],
        },
        {
          key: "day_brightness",
          label: "Day brightness",
          section: "display",
          group_tier: "behavior",
          domain: "number",
          value: 90,
          min: 10,
          max: 100,
          step: 5,
          unit: "%",
        },
      ],
      live: {
        active_area_id: "conservatory",
        active_area_name: "Conservatory",
        active_area_lux_display: "120",
        active_area_illuminance_unit: "fc",
        active_area_ambient_pct: 75,
        area_presence_grid: [
          {
            area_id: "conservatory",
            area_name: "Conservatory",
            has_ble_proxy: false,
            is_occupied: false,
            illuminance_entity: "auto",
            illuminance_resolved_entity: "sensor.conservatory_lux",
            illuminance_resolved_name: "Shared Lux",
            illuminance_lux_display: "120",
            illuminance_unit: "fc",
            illuminance_ambient_pct: 75,
            illuminance_dark_lux: 1,
            illuminance_bright_lux: 200,
            illuminance_calibrated: true,
            illuminance_sensor_choices: [
              {
                entity_id: "sensor.conservatory_lux",
                name: "Shared Lux",
                lux: 120,
                lux_display: "120",
                unit: "fc",
                available: true,
                area_id: "conservatory",
                area_name: "Conservatory",
              },
            ],
          },
          {
            area_id: "hallway",
            area_name: "Hallway",
            has_ble_proxy: false,
            is_occupied: false,
            confidence_pct: 0,
            available_sensors: ["binary_sensor.hallway_pir"],
            fusion_mode: "ble_only",
            fusion_sensors: [],
            fusion_sensor_choices: [
              { entity_id: "binary_sensor.hallway_pir", name: "Hallway PIR", state: "off" },
            ],
          },
        ],
      },
    });

    // System -> BLE & Area presence: lux-only Conservatory has zero BLE warnings, Storage is in collapsed drawer,
    // and Hallway in ble_only mode without BLE proxy shows sensor_only_mode_warning
    store.openFusionAreas.add("conservatory");
    store.openFusionAreas.add("hallway");
    const presenceHtml = flattenWithDirectives(renderSystemPresenceView(store));
    assert.ok(presenceHtml.includes("Ambient light sensor only"));
    assert.ok(presenceHtml.includes("Ambient light settings"));
    assert.ok(presenceHtml.includes("Occupancy & ambient light settings"));
    assert.ok(presenceHtml.includes("Occupancy detection"));
    assert.ok(presenceHtml.includes("Ambient light range"));
    assert.ok(presenceHtml.includes("Calibrated"));
    assert.ok(presenceHtml.includes("Default range"));
    assert.ok(presenceHtml.includes("50% midpoint at 14 fc"));
    assert.ok(presenceHtml.includes("Dark floor (fc)"));
    assert.ok(presenceHtml.includes("Bright ceiling (fc)"));
    assert.ok(presenceHtml.includes("120 fc (75%)"));
    assert.equal(presenceHtml.includes("No BLE proxy"), false);
    assert.ok(presenceHtml.includes('id="other-areas-presence-drawer"'));
    assert.ok(presenceHtml.includes("Other Areas without sensors or proxies (1)"));
    assert.ok(presenceHtml.includes("This Area has no BLE proxy or signature"));
    assert.ok(presenceHtml.includes("Shared Lux (sensor.conservatory_lux) (120 fc)"));
    assert.ok(presenceHtml.includes("Patio — Shared Lux (sensor.patio_lux) (unavailable)"));

    // System -> Overview stays uncluttered: all-clear Areas tuck into Clear Areas drawer with zero BLE/ambient-light config clutter
    const overviewHtml = flattenTemplate(renderSystemOverviewView(store));
    assert.ok(overviewHtml.includes("All Areas are clear."));
    assert.ok(overviewHtml.includes("Clear Areas (3)"));
    assert.ok(overviewHtml.includes("Hallway"));
    assert.ok(overviewHtml.includes("Conservatory"));
    assert.equal(overviewHtml.includes("No BLE proxy"), false);
    assert.equal(overviewHtml.includes("Ambient light"), false);

    // 2. calibrateAreaIlluminanceOp skipped toast formatting (single with custom unit & multi-Area)
    const calState = {
      calibratingAllIlluminance: false,
      calibratingIlluminanceAreas: new Set<string>(),
    };
    store.hass!.callWS = async <T = unknown>(): Promise<T> =>
      ({
        ...structuredClone(store.state!),
        calibrated: [{ area_name: "Conservatory", dark_lux: 1.5, bright_lux: 180, unit: "fc" }],
        skipped: ["Hallway"],
      }) as unknown as T;
    await calibrateAreaIlluminanceOp(store, calState, "conservatory");
    assert.equal(
      store.toastMessage,
      "Calibrated Conservatory: 1.5–180 fc (1 skipped: Hallway).",
    );

    store.hass!.callWS = async <T = unknown>(): Promise<T> =>
      ({
        ...structuredClone(store.state!),
        calibrated: [
          { area_name: "Conservatory", dark_lux: 1.5, bright_lux: 180, unit: "fc" },
          { area_name: "Kitchen", dark_lux: 2, bright_lux: 120, unit: "lx" },
        ],
        skipped: ["Hallway", "Storage"],
      }) as unknown as T;
    await calibrateAreaIlluminanceOp(store, calState);
    assert.equal(
      store.toastMessage,
      "Calibrated ambient light for 2 Areas (2 skipped: Hallway, Storage).",
    );

    // 3. Device -> Display -> Brightness "Configure ambient light" handoff opens area_tracking + drawer
    store.openFusionAreas.clear();
    const displayTpl = renderDeviceDisplayView(store);
    const displayHtml = flattenTemplate(displayTpl);
    assert.ok(displayHtml.includes("Conservatory · 120 fc (75% ambient) → 73% screen · Shared Lux"));
    assert.ok(displayHtml.includes("Scales smoothly between Dark brightness and Bright brightness"));
    assert.ok(displayHtml.includes("Reached at or above 200 fc (100% ambient) in Conservatory."));
    assert.ok(displayHtml.includes('id="btn-configure-ambient-light"'));
    const clickFn = findClickHandlerForId(displayTpl, "btn-configure-ambient-light");
    assert.ok(clickFn, "Configure ambient light button must expose click handler");
    const prevHistory = (globalThis as { history?: unknown }).history;
    const prevDispatch = (globalThis as { dispatchEvent?: unknown }).dispatchEvent;
    (globalThis as { history?: unknown }).history = {
      replaceState: () => {},
      pushState: () => {},
    };
    (globalThis as { dispatchEvent?: unknown }).dispatchEvent = () => true;
    try {
      clickFn();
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
    assert.equal(store.currentScope, "system");
    assert.equal(store.currentViewId, "area_tracking");
    assert.equal(store.openFusionAreas.has("conservatory"), true);
    assert.equal(store.isHandoffTarget("area-box-conservatory"), true);
  });

  it("renders wake-word weights, Active chip, custom cutoff sliders, and grouped Batch controls (D-096)", () => {
    const { store } = createHeadlessStore({
      capabilities: {
        has_ble_beacon: true,
        is_roaming_device: true,
      },
      device_prefs: [
        {
          key: "wake_word_mode",
          label: "Wake word mode",
          section: "audio",
          group_tier: "behavior",
          domain: "select",
          value: "Always On",
          options: ["Always On", "Docked Only", "Disabled"],
        },
        {
          key: "ww_sens_okay_nabu",
          label: "Okay Nabu sensitivity",
          section: "audio",
          group_tier: "behavior",
          domain: "select",
          value: "Custom",
          options: ["Slightly sensitive", "Moderately sensitive", "Very sensitive", "Custom"],
        },
        {
          key: "ww_cutoff_okay_nabu",
          label: "Okay Nabu custom cutoff",
          section: "audio",
          group_tier: "behavior",
          domain: "number",
          value: 235,
          min: 77,
          max: 254,
          step: 1,
        },
        {
          key: "ww_sens_hey_jarvis",
          label: "Hey Jarvis sensitivity",
          section: "audio",
          group_tier: "behavior",
          domain: "select",
          value: "Slightly sensitive",
          options: ["Slightly sensitive", "Moderately sensitive", "Very sensitive", "Custom"],
        },
        {
          key: "ww_cutoff_hey_jarvis",
          label: "Hey Jarvis custom cutoff",
          section: "audio",
          group_tier: "behavior",
          domain: "number",
          value: 251,
          min: 77,
          max: 254,
          step: 1,
        },
      ],
      esphome: {
        sections: [
          {
            id: "voice",
            title: "Voice",
            items: [
              {
                entity_id: "select.desk_assistant_wake_word",
                key: "wake_word",
                domain: "select",
                name: "Wake word",
                state: "Okay Nabu",
              },
              {
                entity_id: "select.desk_assistant_wake_word_2",
                key: "wake_word_n",
                domain: "select",
                name: "Wake word 2",
                state: "hey_jarvis",
              },
            ],
          },
        ],
      },
    });

    // 1. Device -> Audio view: Active chips on both friendly + snake_case wake words, weights in options,
    //    custom cutoff slider rendered only when "Custom" is selected
    const audioHtml = flattenWithDirectives(renderDeviceAudioView(store));
    assert.equal(audioHtml.split("chip-primary").length - 1, 2);
    assert.ok(audioHtml.includes("Slightly sensitive (0.851 · 217)"));
    assert.ok(audioHtml.includes("Slightly sensitive (0.969 · 247)"));
    assert.ok(audioHtml.includes("cfg-ww_cutoff_okay_nabu"));
    assert.ok(audioHtml.includes("235 (0.922)"));
    assert.equal(audioHtml.includes("cfg-ww_cutoff_hey_jarvis"), false);

    // 2. Group Baseline Drawer: scopes default core to Power & wake (excludes per-device wake-word cutoffs)
    const customGroup: DeviceGroup = {
      id: "wall_panels",
      name: "Wall & Desk Panels",
      description: "Stationary panels",
      builtin: true,
      include_display: false,
      include_interface: false,
      device_config: {
        wake_word_mode: "Always On",
        tap_to_wake: "Single Tap",
      },
    };
    store.openGroupIds.add("wall_panels");
    const allDevs = store.state!.system_devices || [];
    const drawerHtml = flattenWithDirectives(
      renderGroupBaselineDrawer(store, customGroup, allDevs, allDevs),
    );
    assert.ok(drawerHtml.includes("Power &amp; wake") || drawerHtml.includes("Power & wake"));
    assert.ok(drawerHtml.includes("Wake word mode"));
    assert.equal(drawerHtml.includes("Okay Nabu custom cutoff"), false);
    assert.equal(drawerHtml.includes("Hey Jarvis custom cutoff"), false);

    // 3. BatchController clears staged cutoff when switching sensitivity away from "Custom"
    store.groups.stageBatchSetting("ww_sens_okay_nabu", "Custom");
    store.groups.stageBatchSetting("ww_cutoff_okay_nabu", 235);
    assert.equal(store.batchDraft.get("ww_cutoff_okay_nabu"), 235);
    store.groups.stageBatchSetting("ww_sens_okay_nabu", "Slightly sensitive");
    assert.equal(store.batchDraft.has("ww_cutoff_okay_nabu"), false);
    store.groups.resetBatchDraft();

    // 4. Batch Controls card: renders logical sub-group headings & conditional cutoff visibility
    const batchControls: SharedControlItem[] = [
      {
        key: "wake_word_mode",
        pref_key: "wake_word_mode",
        name: "Wake word mode",
        section: "audio",
        section_title: "Audio",
        subgroup: "voice_assistant",
        domain: "select",
        options: ["Always On", "Docked Only", "Disabled"],
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "wake_word_mode", state: "Always On" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "wake_word_mode", state: "Always On" },
        ],
      },
      {
        key: "ww_sens_okay_nabu",
        pref_key: "ww_sens_okay_nabu",
        name: "Okay Nabu sensitivity",
        section: "audio",
        section_title: "Audio",
        subgroup: "wake_word_sensitivity",
        domain: "select",
        options: ["Slightly sensitive", "Moderately sensitive", "Very sensitive", "Custom"],
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "ww_sens_okay_nabu", state: "Slightly sensitive" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "ww_sens_okay_nabu", state: "Slightly sensitive" },
        ],
      },
      {
        key: "ww_cutoff_okay_nabu",
        pref_key: "ww_cutoff_okay_nabu",
        name: "Okay Nabu custom cutoff",
        section: "audio",
        section_title: "Audio",
        subgroup: "wake_word_sensitivity",
        domain: "number",
        min: 77,
        max: 254,
        step: 1,
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "ww_cutoff_okay_nabu", state: "230" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "ww_cutoff_okay_nabu", state: "230" },
        ],
      },
      {
        key: "ww_sens_hey_jarvis",
        pref_key: "ww_sens_hey_jarvis",
        name: "Hey Jarvis sensitivity",
        section: "audio",
        section_title: "Audio",
        subgroup: "wake_word_sensitivity",
        domain: "select",
        options: ["Slightly sensitive", "Moderately sensitive", "Very sensitive", "Custom"],
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "ww_sens_hey_jarvis", state: "Custom" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "ww_sens_hey_jarvis", state: "Slightly sensitive" },
        ],
      },
      {
        key: "ww_cutoff_hey_jarvis",
        pref_key: "ww_cutoff_hey_jarvis",
        name: "Hey Jarvis custom cutoff",
        section: "audio",
        section_title: "Audio",
        subgroup: "wake_word_sensitivity",
        domain: "number",
        min: 77,
        max: 254,
        step: 1,
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "ww_cutoff_hey_jarvis", state: "247" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "ww_cutoff_hey_jarvis", state: "247" },
        ],
      },
      {
        key: "alert_volume",
        pref_key: "alert_volume",
        name: "Alert volume",
        section: "audio",
        section_title: "Audio",
        subgroup: "sound_playback",
        domain: "number",
        min: 10,
        max: 100,
        step: 5,
        unit: "%",
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "alert_volume", state: "70" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "alert_volume", state: "70" },
        ],
      },
    ];
    store.batchCategoryFilter = "audio";
    const batchHtmlPreset = flattenWithDirectives(
      renderBatchControlsCard(
        store,
        store.state!.device_groups || [],
        store.state!.system_devices || [],
        batchControls,
      ),
    );
    assert.ok(batchHtmlPreset.includes('<h3 class="subsection-title">Voice assistant</h3>'));
    assert.ok(batchHtmlPreset.includes('<h3 class="subsection-title">Wake word sensitivity</h3>'));
    assert.ok(batchHtmlPreset.includes('<h3 class="subsection-title">Sound &amp; playback</h3>') || batchHtmlPreset.includes('<h3 class="subsection-title">Sound & playback</h3>'));
    // Uniform preset hides okay_nabu cutoff; Mixed with one device on Custom shows hey_jarvis cutoff
    assert.equal(batchHtmlPreset.includes("Okay Nabu custom cutoff"), false);
    assert.ok(batchHtmlPreset.includes("Hey Jarvis custom cutoff"));
    assert.ok(batchHtmlPreset.includes("247 (0.969)"));

    // Staging "Custom" for okay_nabu reveals its cutoff slider immediately
    store.groups.stageBatchSetting("ww_sens_okay_nabu", "Custom");
    const batchHtmlStaged = flattenWithDirectives(
      renderBatchControlsCard(
        store,
        store.state!.device_groups || [],
        store.state!.system_devices || [],
        batchControls,
      ),
    );
    assert.ok(batchHtmlStaged.includes("Okay Nabu custom cutoff"));
    assert.ok(batchHtmlStaged.includes("230 (0.902)"));

    // Display batch screensaver_brightness formats 0 cleanly as "Auto" with proportional hint
    store.batchCategoryFilter = "display";
    const ssBriControls: SharedControlItem[] = [
      {
        key: "screensaver_brightness",
        pref_key: "screensaver_brightness",
        name: "Screensaver brightness",
        section: "display",
        section_title: "Display",
        domain: "number",
        min: 0,
        max: 100,
        step: 1,
        unit: "%",
        targets: [
          { device_slug: "desk_assistant", device_group: "wall_panels", is_online: true, is_roaming: false, pref_key: "screensaver_brightness", state: "0" },
          { device_slug: "pocket_assistant", device_group: "pocket_carry", is_online: true, is_roaming: true, pref_key: "screensaver_brightness", state: "0" },
        ],
      },
    ];
    const batchHtmlDisplay = flattenWithDirectives(
      renderBatchControlsCard(
        store,
        store.state!.device_groups || [],
        store.state!.system_devices || [],
        ssBriControls,
      ),
    );
    assert.ok(batchHtmlDisplay.includes("Auto dims proportionally from active brightness"));
    assert.ok(batchHtmlDisplay.includes("aria-valuetext=Auto"));
    assert.equal(batchHtmlDisplay.includes("aria-valuetext=0%"), false);
  });

  it("D-098: diagnoses all Walk-around BLE calibration quiet-signal conditions accurately", () => {
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "system/presence" });
    const baseDevice: SystemDeviceEntry = {
      subentry_id: "sub_pocket",
      device_slug: "pocket_assistant",
      title: "Pocket Assistant",
      model_label: "Portable Display",
      area_id: "",
      has_assigned_area: false,
      area_label: "Roaming",
      status_code: "online",
      status_label: "Online",
      is_online: true,
      kind: "device",
      has_battery: true,
      is_roaming: true,
      device_group: "pocket_carry",
      device_remote_group: "pocket_carry",
      device_group_name: "Pocket Carry",
      assigned_person: "",
      active_area_name: "Unassigned",
      is_latter_native: true,
      battery_level: 85,
      is_charging: false,
      is_usb_connected: false,
      wifi_rssi: -52,
      ip_address: "192.168.1.50",
      has_ble: true,
      ble_tracked: true,
      ble_beacon_mode: "Handheld Only",
      display_power_state: 0,
      ble_transmitter_state: "",
      ble_transmitter_low_power: false,
      ble_survey_rows: [],
      ble_packets_seen: 0,
      is_current: false,
    };

    // 1. Live stream paused -> non-warning info alert
    store.bleLiveStreamActive = false;
    const paused = resolveBleCalibrationQuietNotice(store, baseDevice, 2);
    assert.equal(paused.isWarning, false);
    assert.match(paused.message, /paused.*Resume stream.*Pocket Assistant/);

    // 2. Zero Bluetooth proxies
    store.bleLiveStreamActive = true;
    const noProxies = resolveBleCalibrationQuietNotice(store, baseDevice, 0);
    assert.equal(noProxies.isWarning, true);
    assert.match(noProxies.message, /No active Bluetooth proxies found/);

    // 3. Adopted BLE tag / Companion App states
    const companionOff = resolveBleCalibrationQuietNotice(
      store,
      {
        ...baseDevice,
        kind: "ble_tag",
        title: "Alex Phone",
        ble_category: "phone",
        ble_transmitter_state: "Stopped",
        ble_transmitter_low_power: false,
      },
      2,
    );
    assert.match(companionOff.message, /Alex Phone's Companion App BLE transmitter is Stopped/);

    const companionLowPower = resolveBleCalibrationQuietNotice(
      store,
      {
        ...baseDevice,
        kind: "ble_tag",
        title: "Alex Phone",
        ble_category: "phone",
        ble_transmitter_state: "Transmitting",
        ble_transmitter_low_power: true,
      },
      2,
    );
    assert.match(companionLowPower.message, /raise transmit power in the Companion App/);

    const genericPhone = resolveBleCalibrationQuietNotice(
      store,
      {
        ...baseDevice,
        kind: "ble_tag",
        title: "Alex Phone",
        ble_category: "phone",
        ble_transmitter_state: "",
        ble_transmitter_low_power: false,
      },
      2,
    );
    assert.match(genericPhone.message, /Unlock the phone/);

    const genericTag = resolveBleCalibrationQuietNotice(
      store,
      {
        ...baseDevice,
        kind: "ble_tag",
        title: "Key Tag",
        ble_category: "ble_tag",
        ble_transmitter_state: "",
        ble_transmitter_low_power: false,
      },
      2,
    );
    assert.match(genericTag.message, /Check its battery/);

    // 4. Hibernating vs offline Latter Device (checked before USB because sensors are unavailable offline)
    const sleeping = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_online: false, status_label: "Sleeping" },
      2,
    );
    assert.match(sleeping.message, /is sleeping with its Bluetooth beacon off/);

    const offline = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_online: false, status_label: "Offline" },
      2,
    );
    assert.match(offline.message, /is offline\. Power it on/);

    // 5. Plugged in / charging with Handheld beacon mode -> explicit unplug guidance
    const pluggedInHandheld = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_usb_connected: true, ble_beacon_mode: "Handheld Only" },
      2,
    );
    assert.match(pluggedInHandheld.message, /plugged in.*Handheld only.*Unplug it.*Always/);

    const chargingScreenOffMode = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_charging: true, ble_beacon_mode: "Handheld + Screen Off" },
      2,
    );
    assert.match(chargingScreenOffMode.message, /plugged in.*Handheld \+ screen off.*Unplug it/);

    // 6. On battery with screen off: Handheld Only vs Handheld + Screen Off
    const screenOffHandheld = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, display_power_state: 2, ble_beacon_mode: "Handheld Only" },
      2,
    );
    assert.match(screenOffHandheld.message, /screen is off.*Handheld only.*pauses the beacon/);

    const screenOffBurst = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, display_power_state: 2, ble_beacon_mode: "Handheld + Screen Off" },
      2,
    );
    assert.match(screenOffBurst.message, /slower standby BLE bursts \(Handheld \+ screen off\)/);

    // 7. General roaming battery vs Always / mains fallback
    const roamingGeneral = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, display_power_state: 0, ble_beacon_mode: "Handheld Only" },
      2,
    );
    assert.match(roamingGeneral.message, /Wake it, unplug it, or move closer/);

    const pluggedInAlways = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_usb_connected: true, ble_beacon_mode: "Always" },
      2,
    );
    assert.match(pluggedInAlways.message, /Wait a moment or move closer/);

    // 8. Rendered view emits `#ble-calibration-signal-alert` with the plugged-in guidance
    store.state!.ble_proxy_count = 2;
    store.state!.system_devices = [
      { ...baseDevice, is_usb_connected: true, ble_beacon_mode: "Handheld Only" },
    ];
    store.bleSurveySubentryId = "sub_pocket";
    const rendered = flattenWithDirectives(renderSystemPresenceView(store));
    assert.ok(rendered.includes('id="ble-calibration-signal-alert"'));
    assert.ok(rendered.includes("Unplug it, or switch BLE beacon mode to Always"));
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

  it("gates round-only tools_items pills in BatchController via SystemDeviceEntry.is_round", () => {
    const { store } = createHeadlessStore();
    const baseDevs = store.state!.system_devices;
    const deskDev: SystemDeviceEntry = { ...baseDevs[0]!, device_slug: "desk_sq", is_round: false };
    const pocketDev: SystemDeviceEntry = {
      ...baseDevs[0]!,
      subentry_id: "sub_pocket",
      device_slug: "pocket_rd",
      title: "Pocket",
      is_round: true,
    };
    const toolsCtrl: SharedControlItem = {
      key: "interface:pill_list:tools",
      pref_key: "tools_items",
      section: "interface",
      section_title: "Interface",
      name: "Tools",
      domain: "pill_list",
      options: ["stopwatch", "level", "flashlight"],
      option_labels: { stopwatch: "Analog Chronograph", level: "Level", flashlight: "Flashlight" },
      targets: [
        { device_slug: "desk_sq", device_group: "wall_panels", is_online: true, is_roaming: false, state: "flashlight" },
      ],
    };
    store.state = {
      ...store.state!,
      system_devices: [deskDev, pocketDev],
      system_controls: [toolsCtrl],
    };
    store.batchTargetFilter = "all";

    // Only square target -> round-only stopwatch pill is hidden
    const sqPills = store.groups.getEffectiveBatchPillStates(toolsCtrl);
    assert.equal(sqPills.some((p) => p.token === "stopwatch"), false);
    assert.equal(sqPills.some((p) => p.token === "flashlight"), true);

    // Adding a round target -> stopwatch pill is shown
    toolsCtrl.targets.push({
      device_slug: "pocket_rd",
      device_group: "pocket_carry",
      is_online: true,
      is_roaming: true,
      state: "stopwatch,flashlight",
    });
    const mixedPills = store.groups.getEffectiveBatchPillStates(toolsCtrl);
    assert.equal(mixedPills.some((p) => p.token === "stopwatch"), true);
  });

  it("enforces System Photo Library upload contract, picker/collection pagination reset, crop bounds, and batch upload totalCount", async () => {
    assert.equal(STUDIO_REV, 90);
    const picker = emptyPhotoPickerModalState();
    assert.equal(picker.page, 1);
    assert.equal(picker.open, false);
    const upload = emptyPhotoUploadModalState();
    assert.equal(upload.open, false);
    assert.deepEqual(upload.files, []);
    assert.equal(upload.totalCount, 0);
    const mediaImport = emptyMediaImportModalState();
    assert.equal(mediaImport.open, false);
    assert.deepEqual(mediaImport.selectedPaths, []);

    // 1. Multipart upload sends only System Photo Library FormData fields (no scope/subentry_id/device_slug)
    const sentForms: Array<Record<string, unknown>> = [];
    const origXhr = (globalThis as Record<string, unknown>).XMLHttpRequest;
    class StubXHR {
      status = 200;
      response: unknown = { ok: true, photo_id: "photo:new1" };
      responseType = "";
      upload: { onprogress?: (ev: { lengthComputable: boolean; loaded: number; total: number }) => void } = {};
      onload?: () => void;
      onerror?: () => void;
      open(_method: string, _url: string): void {}
      setRequestHeader(_k: string, _v: string): void {}
      send(form: FormData): void {
        const snapshot: Record<string, unknown> = {};
        for (const [k, v] of form.entries()) {
          snapshot[k] = typeof v === "string" ? v : `[File:${v.name}]`;
        }
        sentForms.push(snapshot);
        this.onload?.();
      }
    }
    (globalThis as Record<string, unknown>).XMLHttpRequest = StubXHR;
    try {
      const client = new StudioWsClient(() => {});
      client.setHass({
        auth: {
          data: { access_token: "tok_ok" },
          expired: false,
          async refreshAccessToken() {},
        },
        async callWS() {
          throw new Error("unexpected WS call");
        },
      } as unknown as HomeAssistant);
      const file = new File([new Uint8Array([0xff, 0xd8, 0xff])], "beach.jpg", {
        type: "image/jpeg",
      });
      const res = await client.uploadWallpaperMultipart({
        file,
        name: "Beach Day",
        collectionId: "col_trips",
        crop: { x: 0.25, y: 0.75, zoom: 1.5 },
      });
      assert.equal(res.ok, true);
      assert.equal(sentForms.length, 1);
      const form = sentForms[0]!;
      assert.equal("scope" in form, false);
      assert.equal("subentry_id" in form, false);
      assert.equal("device_slug" in form, false);
      assert.equal(form.name, "Beach Day");
      assert.equal(form.collection_id, "col_trips");
      assert.equal(form.crop_x, "0.25");
      assert.equal(form.crop_y, "0.75");
      assert.equal(form.crop_zoom, "1.5");
    } finally {
      (globalThis as Record<string, unknown>).XMLHttpRequest = origXhr;
    }

    // 2. Opening photo picker initializes page=1 and deleting active collection resets filter + page
    const makePhoto = (id: string, name: string, collections: string[] = []): PhotoItem => ({
      id,
      name,
      kind: "uploaded",
      source_kind: "upload",
      deletable: true,
      collections,
      width: 800,
      height: 600,
      crop: { x: 0.5, y: 0.5, zoom: 1 },
      thumb_url: `/api/latter/wallpaper/system?src=${id}&w=240&h=240&mode=thumb&sig=ok`,
      orig_url: `/api/latter/wallpaper/system?src=${id}&w=1200&h=1200&mode=original&sig=ok`,
    });
    const { store, wsLog } = createHeadlessStore({
      photo_collections: [{ id: "col_trips", name: "Trips", count: 2 }],
      photo_library_counts: { __all__: 3, __defaults__: 0, __uploads__: 3, __uncategorized__: 1 },
    });
    store.ws.browsePhotoLibrary = async () => ({
      items: [
        makePhoto("photo:p1", "Sunset", ["col_trips"]),
        makePhoto("photo:p2", "Mountains", ["col_trips"]),
        makePhoto("photo:p3", "Ocean", []),
      ],
      total: 3,
      page: 1,
      page_size: 36,
      total_pages: 1,
      counts: { __all__: 3, __defaults__: 0, __uploads__: 3, __uncategorized__: 1 },
      wallpaper_token: 1,
    });
    openPhotoPickerModalOp(store, "wallpaper");
    assert.equal(store.photoPickerModal.open, true);
    assert.equal(store.photoPickerModal.page, 1);

    store.photosFilterCollection = "col_trips";
    store.photosPage = 3;
    requestDeletePhotoCollectionOp(store, "col_trips", "Trips");
    assert.equal(store.confirmModal.open, true);
    await store.tools.runConfirmedAction();
    assert.equal(store.photosFilterCollection, "__all__");
    assert.equal(store.photosPage, 1);
    assert.equal(wsLog.some((c) => c.command === "delete_photo_collection"), true);

    // 3. Crop math clamps focal point & zoom inside source bounds
    const crop = normalizePhotoCrop({ x: 5, y: -2, zoom: 99 });
    assert.deepEqual(crop, { x: 1, y: 0, zoom: 3 });
    const rect = computeCropSourceRect(1600, 900, 466, 466, DEFAULT_PHOTO_CROP);
    assert.equal(rect.sh, 900);
    assert.equal(rect.sw, 900);
    assert.equal(rect.sx, 350);
    assert.equal(rect.sy, 0);

    // 4. Multi-file upload preserves initial batch totalCount
    const observedTotals: number[] = [];
    store.ws.uploadWallpaperMultipart = async (opts) => {
      observedTotals.push(store.photoUploadModal.totalCount);
      return {
        ok: true,
        photo_id: `photo:${opts.name}`,
      };
    };
    const mkFile = (name: string) => ({
      id: `f_${name}`,
      file: new Blob(["img"], { type: "image/jpeg" }) as unknown as File,
      objectUrl: "",
      name,
      width: 800,
      height: 600,
      crop: { ...DEFAULT_PHOTO_CROP },
    });
    store.photoUploadModal = {
      ...emptyPhotoUploadModalState(),
      open: true,
      files: [mkFile("One"), mkFile("Two")],
    };
    await uploadAllStagedPhotosOp(store);
    assert.deepEqual(observedTotals, [2, 2]);
    assert.equal(store.photoUploadModal.open, false);
    assert.equal(store.photoUploadModal.totalCount, 0);
  });

  it("persists selected BLE calibration Carried Device in localStorage and falls back cleanly", () => {
    const origDesc = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
    const backing = new Map<string, string>();
    const mockStorage = {
      getItem: (key: string) => backing.get(key) ?? null,
      setItem: (key: string, value: string) => {
        backing.set(key, String(value));
      },
      removeItem: (key: string) => {
        backing.delete(key);
      },
      clear: () => {
        backing.clear();
      },
      key: (idx: number) => Array.from(backing.keys())[idx] ?? null,
      get length() {
        return backing.size;
      },
    };
    const restoreLocalStorage = (): void => {
      if (origDesc) {
        Object.defineProperty(globalThis, "localStorage", origDesc);
      } else {
        delete (globalThis as { localStorage?: unknown }).localStorage;
      }
    };

    Object.defineProperty(globalThis, "localStorage", {
      value: mockStorage,
      configurable: true,
      writable: true,
    });

    try {
      const makeBleDevice = (
        subentryId: string,
        title: string,
        bleTracked = true,
      ): SystemDeviceEntry => ({
        subentry_id: subentryId,
        device_slug: subentryId,
        title,
        model_label: title,
        area_id: "kitchen",
        has_assigned_area: false,
        area_label: "Kitchen (Roaming)",
        status_code: "online",
        status_label: "Online",
        is_online: true,
        kind: "device",
        has_battery: true,
        has_imu: true,
        hw_jpeg: false,
        is_roaming: bleTracked,
        device_group: "pocket_carry",
        device_remote_group: "area_auto",
        device_group_name: "Pocket Carry",
        assigned_person: "person.alex",
        active_area_name: "Kitchen",
        is_latter_native: true,
        battery_level: 85,
        is_charging: false,
        is_usb_connected: false,
        wifi_rssi: -55,
        ip_address: "192.168.10.32",
        has_ble: true,
        ble_tracked: bleTracked,
        ble_survey_rows: [],
        ble_packets_seen: 10,
        is_current: false,
      });

      const twoBleDevices = [
        makeBleDevice("sub_pocket", "Pocket Assistant", true),
        makeBleDevice("sub_wrist", "Wrist Assist", true),
      ];

      // 1. With empty storage, defaults to first BLE-tracked device and leaves localStorage untouched
      const first = createHeadlessStore({ system_devices: twoBleDevices });
      assert.equal(first.store.bleSurveySubentryId, "sub_pocket");
      assert.equal(backing.has(BLE_SURVEY_DEVICE_STORAGE_KEY), false);

      // 2. Explicit selection updates store and persists under BLE_SURVEY_DEVICE_STORAGE_KEY
      first.store.groups.selectBleSurveyDevice("sub_wrist");
      assert.equal(first.store.bleSurveySubentryId, "sub_wrist");
      assert.equal(backing.get(BLE_SURVEY_DEVICE_STORAGE_KEY), "sub_wrist");

      // 3. Fresh StudioStore mounting directly on /latter/system/presence before payload arrives
      //    preserves persisted selection instead of clobbering it to "" or resetting to sub_pocket
      const controllers = new Set<ReactiveController>();
      const host: ReactiveControllerHost = {
        addController(c) {
          controllers.add(c);
        },
        removeController(c) {
          controllers.delete(c);
        },
        requestUpdate() {},
        updateComplete: Promise.resolve(true),
      };
      const remounted = new StudioStore(host as ReactiveControllerHost & HTMLElement);
      assert.equal(remounted.bleSurveySubentryId, "sub_wrist");
      remounted.applyRoute({ prefix: "/latter", path: "system/presence" }, { subscribe: false });
      assert.equal(remounted.bleSurveySubentryId, "sub_wrist");
      remounted.ingestPayload(structuredClone(first.store.state!), false);
      assert.equal(remounted.bleSurveySubentryId, "sub_wrist");

      // 4. Removed or non-BLE-tracked persisted device falls back cleanly to first BLE device
      const untrackedWrist = createHeadlessStore({
        system_devices: [
          makeBleDevice("sub_pocket", "Pocket Assistant", true),
          makeBleDevice("sub_wrist", "Wrist Assist", false),
        ],
      });
      assert.equal(untrackedWrist.store.bleSurveySubentryId, "sub_pocket");

      const removedWrist = createHeadlessStore({
        system_devices: [makeBleDevice("sub_pocket", "Pocket Assistant", true)],
      });
      assert.equal(removedWrist.store.bleSurveySubentryId, "sub_pocket");

      // 5. Private-browsing / SecurityError storage failures never throw
      Object.defineProperty(globalThis, "localStorage", {
        configurable: true,
        get() {
          throw new DOMException("Storage disabled", "SecurityError");
        },
      });
      assert.equal(readPersistedBleSurveyDeviceId(), "");
      writePersistedBleSurveyDeviceId("sub_wrist");
      first.store.groups.selectBleSurveyDevice("sub_pocket");
      assert.equal(first.store.bleSurveySubentryId, "sub_pocket");
    } finally {
      restoreLocalStorage();
    }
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
      assert.deepEqual(clearCall.payload, { clear: true, subentry_id: "sub_desk" });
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
          value: "Docked Only",
          options: ["Docked Only", "Always", "Never"],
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
    onSelectChange({ currentTarget: { value: "Never" } } as unknown as Event);
    assert.deepEqual(stagedCalls, [
      { key: "screensaver_mode", value: "Never", controlDomId: "cfg-screensaver_mode" },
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

  it("H9: speaker-equipped Default music speaker omits empty None option while speakerless display renders Active Area speaker (automatic)", () => {
    // 1. Speaker-equipped display (`local_speaker` + `speaker_volume`)
    const { store: withSpeaker } = createHeadlessStore({
      config: { kind: "device", default_speaker: "media_player.desk_builtin" },
      live: { local_speaker: "media_player.desk_builtin" },
      speaker_volume: {
        entity_id: "media_player.desk_builtin",
        domain: "media_player",
        name: "Speaker volume",
        state: "65",
      },
      catalog: {
        areas: [],
        persons: [],
        ma_speakers: [
          { id: "media_player.desk_builtin", name: "Desk Built-in" },
          { id: "media_player.hifi", name: "Studio Hi-Fi" },
        ],
        ma_players: [],
        remotes: [],
        volume_targets: [],
        alarms: [],
        cameras: [],
        climates: [],
        locks: [],
        garages: [],
        vacuums: [],
        weathers: [],
        calendars: [],
        shortcut_entities: [],
        illuminance_sensors: [],
        area_entities: {},
      },
    });
    const htmlWithSpk = flattenWithDirectives(renderDeviceAudioView(withSpeaker));
    assert.ok(htmlWithSpk.includes("id=cfg-default_speaker") || htmlWithSpk.includes('id="cfg-default_speaker"'));
    assert.equal(
      htmlWithSpk.includes(">None<"),
      false,
      "speaker-equipped display must NOT render an empty None option",
    );
    assert.ok(htmlWithSpk.includes("Desk Built-in"));

    // 2. Speakerless display (`local_speaker: ""` and `speaker_volume: null`)
    const { store: speakerless } = createHeadlessStore({
      config: { kind: "device", default_speaker: "" },
      live: { local_speaker: "" },
      speaker_volume: null,
      catalog: {
        areas: [],
        persons: [],
        ma_speakers: [{ id: "media_player.hifi", name: "Studio Hi-Fi" }],
        ma_players: [],
        remotes: [],
        volume_targets: [],
        alarms: [],
        cameras: [],
        climates: [],
        locks: [],
        garages: [],
        vacuums: [],
        weathers: [],
        calendars: [],
        shortcut_entities: [],
        illuminance_sensors: [],
        area_entities: {},
      },
    });
    const htmlNoSpk = flattenWithDirectives(renderDeviceAudioView(speakerless));
    assert.ok(htmlNoSpk.includes("id=cfg-default_speaker") || htmlNoSpk.includes('id="cfg-default_speaker"'));
    assert.ok(htmlNoSpk.includes("Active Area speaker (automatic)"));
    assert.equal(htmlNoSpk.includes(">None<"), false);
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

  it("Q3 / Q11: switchToSiblingDevice preserves active tab (falling back to overview for BLE tags) and requestRestartDevice confirms before acting", async () => {
    const origHistory = Object.getOwnPropertyDescriptor(globalThis, "history");
    const origDispatch = globalThis.dispatchEvent;
    Object.defineProperty(globalThis, "history", {
      configurable: true,
      value: { pushState() {}, replaceState() {} },
    });
    (globalThis as unknown as { dispatchEvent: () => boolean }).dispatchEvent = () => true;

    try {
      const { store, wsLog } = createHeadlessStore();
      store.state!.system_devices.push({
        ...structuredClone(store.state!.system_devices[1]!),
        subentry_id: "sub_tag",
        device_slug: "key_tag",
        title: "Key Tag",
        kind: "ble_tag",
        is_latter_native: false,
      });

      // Q3: Display -> Display preserves active tab ("display")
      store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });
      assert.equal(store.currentViewId, "display");
      await store.switchToSiblingDevice("sub_pocket");
      assert.equal(store.activeSubentryId, "sub_pocket");
      assert.equal(store.currentViewId, "display");

      // Q3: Display -> BLE tag falls back to "dashboard" (overview) because BLE tags lack Display tab
      await store.switchToSiblingDevice("sub_tag");
      assert.equal(store.activeSubentryId, "sub_tag");
      assert.equal(store.currentViewId, "dashboard");

      // Q11: requestRestartDevice opens confirm dialog before sending WS restart action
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
        "restart must NOT fire before user confirms",
      );

      await store.runConfirmedAction();
      assert.equal(store.confirmModal.open, false);
      assert.ok(
        wsLog.some(
          (m) =>
            m.command === "device_action" &&
            (m.payload as Record<string, unknown>)?.action === "restart",
        ),
        "restart device_action fires after confirmation",
      );
    } finally {
      if (origHistory) Object.defineProperty(globalThis, "history", origHistory);
      else delete (globalThis as Record<string, unknown>).history;
      globalThis.dispatchEvent = origDispatch;
    }
  });

  it("disambiguates Built-in speaker volume on Device Overview when music routes to an external speaker", () => {
    const { store } = createHeadlessStore();
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/overview" });
    store.state!.speaker_volume = {
      entity_id: "media_player.desk_assistant_media_player",
      domain: "number",
      name: "Built-in Speaker Volume",
      state: "65",
      min: 0,
      max: 100,
      step: 5,
      unit: "%",
    };
    store.state!.live.local_speaker = "media_player.desk_assistant_media_player";

    // Local default music speaker -> built-in speaker description without external suffix
    store.state!.config.default_speaker = "media_player.desk_assistant_media_player";
    const localHtml = flattenTemplate(renderDeviceOverviewView(store));
    assert.ok(localHtml.includes("Built-in speaker volume"));
    assert.ok(
      localHtml.includes("Controls this Device's built-in speaker (voice replies and local playback)."),
    );
    assert.ok(!localHtml.includes("Music plays on "));

    // External default music speaker -> appends clean friendly name without raw entity_id suffix
    store.state!.config.default_speaker = "media_player.studio_monitors";
    store.state!.catalog = {
      ...(store.state!.catalog || {}),
      ma_speakers: [
        {
          id: "media_player.studio_monitors",
          name: "Studio Monitors (media_player.studio_monitors)",
        },
      ],
    };
    const remoteHtml = flattenTemplate(renderDeviceOverviewView(store));
    assert.ok(remoteHtml.includes("Built-in speaker volume"));
    assert.ok(remoteHtml.includes("Music plays on Studio Monitors."));
    assert.ok(!remoteHtml.includes("Music plays on Studio Monitors (media_player.studio_monitors)"));

    // hass.states friendly_name takes precedence even without catalog.ma_speakers hydrated
    store.state!.catalog = { ...(store.state!.catalog || {}), ma_speakers: [] };
    if (store.hass?.states) {
      store.hass.states["media_player.studio_monitors"] = {
        entity_id: "media_player.studio_monitors",
        state: "playing",
        attributes: { friendly_name: "Harbor Studio Hi-Fi" },
      };
    }
    const hassHtml = flattenTemplate(renderDeviceOverviewView(store));
    assert.ok(hassHtml.includes("Music plays on Harbor Studio Hi-Fi."));
  });
});
