/**
 * Focused unit tests: Presence calibration, illuminance & Photo Library controllers.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { StudioWsClient } from "../../src/api/ws-client.js";
import { type ReactiveController, type ReactiveControllerHost } from "../../src/lib/lit.js";
import { STUDIO_REV } from "../../src/protocol-schema.js";
import {
  emptyMediaImportModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  openPhotoPickerModalOp,
  requestDeletePhotoCollectionOp,
  uploadAllStagedPhotosOp,
} from "../../src/state/photo-ops.js";
import { StudioStore } from "../../src/state/store.js";
import type { HomeAssistant, PhotoItem, SystemDeviceEntry } from "../../src/types.js";
import { computeCropSourceRect, DEFAULT_PHOTO_CROP, normalizePhotoCrop } from "../../src/utils/crop-math.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import { renderSystemOverviewView } from "../../src/views/system-overview-view.js";
import { renderSystemPresenceView, resolveBleCalibrationQuietNotice } from "../../src/views/system-presence-view.js";
import {
  BLE_SURVEY_DEVICE_STORAGE_KEY,
  calibrateAreaIlluminanceOp,
  readPersistedBleSurveyDeviceId,
  writePersistedBleSurveyDeviceId,
} from "../../src/state/ble-calibration-ops.js";
import {
  createHeadlessStore,
  findClickHandlerForId,
  flattenTemplate,
  flattenWithDirectives,
} from "./test-harness.js";

describe("Presence calibration, illuminance & Photo Library controllers", () => {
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

  it("enforces System Photo Library upload contract, picker/collection pagination reset, crop bounds, and batch upload totalCount", async () => {
    assert.ok(Number.isInteger(STUDIO_REV) && STUDIO_REV >= 1);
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

});
