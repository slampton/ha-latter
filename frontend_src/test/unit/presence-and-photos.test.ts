/**
 * Focused unit tests: Presence calibration, illuminance & Photo Library controllers.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { StudioWsClient } from "../../src/api/ws-client.js";
import { renderEntityCombobox } from "../../src/components/controls/combobox.js";
import {
  clearLoadedPhotoImages,
  computeBoundedPreviewDims,
  evictLoadedPhotoImage,
  getLoadedPhotoImageCacheSize,
  getOrLoadPhotoPreview,
  MAX_PREVIEW_EDGE_PX,
  renderPhotoUploadDialog,
  syncPhotoCropCanvases,
} from "../../src/components/dialogs/photo-upload-modal.js";
import { LatterEntityCombobox } from "../../src/components/islands/latter-entity-combobox.js";
import type { TemplateResult } from "../../src/lib/lit.js";
import { STUDIO_REV } from "../../src/protocol-schema.js";
import {
  BLE_SURVEY_DEVICE_STORAGE_KEY,
  calibrateAreaIlluminanceOp,
  readPersistedBleSurveyDeviceId,
  setAreaClimateOp,
  writePersistedBleSurveyDeviceId,
} from "../../src/state/ble-calibration-ops.js";
import {
  emptyMediaImportModalState,
  emptyPhotoPickerModalState,
  emptyPhotoUploadModalState,
  loadPhotosPageOp,
  openPhotoPickerModalOp,
  requestDeletePhotoCollectionOp,
  uploadAllStagedPhotosOp,
} from "../../src/state/photo-ops.js";
import { StudioStore } from "../../src/state/store.js";
import type {
  DiscoveredBleCandidate,
  HomeAssistant,
  PhotoItem,
  StudioStatePayload,
  SystemDeviceEntry,
} from "../../src/types.js";
import { computeCropSourceRect, DEFAULT_PHOTO_CROP, normalizePhotoCrop } from "../../src/utils/crop-math.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import {
  DISCOVERED_BLE_PAGE_SIZE,
  discoveredBleCandidateKey,
  discoveredLatterDeviceKey,
  renderDevicesDiscoveredView,
} from "../../src/views/devices-discovered-view.js";
import { renderSystemOverviewView } from "../../src/views/system-overview-view.js";
import { renderSystemPresenceView, resolveBleCalibrationQuietNotice } from "../../src/views/system-presence-view.js";
import { renderSystemSharedView } from "../../src/views/system-shared-view.js";
import {
  createHeadlessStore,
  createMockHost,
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
          value: "ambient_light",
          options: ["disabled", "sun_synchronized", "time_schedule", "ambient_light"],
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
      ble_beacon_mode: "handheld_only",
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
      { ...baseDevice, is_usb_connected: true, ble_beacon_mode: "handheld_only" },
      2,
    );
    assert.match(pluggedInHandheld.message, /plugged in.*Handheld only.*Unplug it.*Always/);

    const chargingScreenOffMode = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_charging: true, ble_beacon_mode: "handheld_screen_off" },
      2,
    );
    assert.match(chargingScreenOffMode.message, /plugged in.*Handheld \+ screen off.*Unplug it/);

    // 6. On battery with screen off: Handheld Only vs Handheld + Screen Off
    const screenOffHandheld = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, display_power_state: 2, ble_beacon_mode: "handheld_only" },
      2,
    );
    assert.match(screenOffHandheld.message, /screen is off.*Handheld only.*pauses the beacon/);

    const screenOffBurst = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, display_power_state: 2, ble_beacon_mode: "handheld_screen_off" },
      2,
    );
    assert.match(screenOffBurst.message, /slower standby BLE bursts \(Handheld \+ screen off\)/);

    // 7. General roaming battery vs Always / mains fallback
    const roamingGeneral = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, display_power_state: 0, ble_beacon_mode: "handheld_only" },
      2,
    );
    assert.match(roamingGeneral.message, /Wake it, unplug it, or move closer/);

    const pluggedInAlways = resolveBleCalibrationQuietNotice(
      store,
      { ...baseDevice, is_usb_connected: true, ble_beacon_mode: "always" },
      2,
    );
    assert.match(pluggedInAlways.message, /Wait a moment or move closer/);

    // 8. Rendered view emits `#ble-calibration-signal-alert` with the plugged-in guidance
    store.state!.ble_proxy_count = 2;
    store.state!.system_devices = [
      { ...baseDevice, is_usb_connected: true, ble_beacon_mode: "handheld_only" },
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
      const remounted = new StudioStore(createMockHost());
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

  it("requests presence and survey_subentry_id on Device Overview for BLE tags", () => {
    const { store } = createHeadlessStore();
    const baseDev = store.state?.system_devices?.[0];
    assert.ok(baseDev);
    store.ingestPayload(
      {
        ...(store.state as StudioStatePayload),
        system_devices: [
          {
            ...baseDev,
            subentry_id: "sub_tag",
            title: "Keys Tag",
            kind: "ble_tag",
            ble_category: "ble_tag",
            ble_tracked: true,
            is_latter_native: false,
            is_roaming: true,
            model_label: "BLE tag",
          },
        ],
      },
      false,
    );
    store.currentScope = "device";
    store.deviceSelected = true;
    store.activeSubentryId = "sub_tag";
    store.currentViewId = "dashboard";

    const key = store.desiredSubscriptionKey();
    assert.ok(key.includes("presence"), `Expected presence resource in key: ${key}`);
    assert.ok(key.endsWith("|sub_tag"), `Expected surveySubentryId=sub_tag in key: ${key}`);
  });

  it("cold-load #presence reconciles subscription with survey_subentry_id after first payload", async () => {
    const { store: seedStore } = createHeadlessStore();
    const seedPayload = structuredClone(seedStore.state!);
    seedStore.hostDisconnected();

    const store = new StudioStore(createMockHost());
    const subscribeMessages: Array<Record<string, unknown>> = [];
    const hass: HomeAssistant = {
      states: {},
      connection: {
        subscribeMessage: async (_cb, msg) => {
          subscribeMessages.push({ ...msg });
          return () => {};
        },
      },
      callWS: async <T = unknown>() => structuredClone(seedPayload) as T,
    };
    store.currentScope = "system";
    store.currentViewId = "area_tracking";
    store.bleLiveStreamActive = true;
    store.bleSurveySubentryId = "";
    store.deviceSelected = false;
    store.setHass(hass);

    await store.ensureSubscription();
    assert.equal(subscribeMessages.length, 1);
    assert.equal(subscribeMessages[0]?.["survey_subentry_id"], undefined);
    assert.ok(
      Array.isArray(subscribeMessages[0]?.["resources"]) &&
        (subscribeMessages[0]?.["resources"] as string[]).includes("presence"),
    );

    store.ingestPayload({ ...seedPayload, subentry_id: "sub_pocket" }, false);
    await Promise.resolve();
    await Promise.resolve();

    assert.equal(store.bleSurveySubentryId, "sub_pocket");
    assert.equal(subscribeMessages.length, 2);
    assert.equal(subscribeMessages[1]?.["survey_subentry_id"], "sub_pocket");
    store.hostDisconnected();
  });

  it("downscales high-res crop previews to <= 1024 px and evicts bitmaps on revoke and hostDisconnected()", async () => {
    assert.deepEqual(computeBoundedPreviewDims(800, 600), {
      width: 800,
      height: 600,
      downscaled: false,
    });
    assert.deepEqual(computeBoundedPreviewDims(4032, 3024, MAX_PREVIEW_EDGE_PX), {
      width: 1024,
      height: 768,
      downscaled: true,
    });
    assert.deepEqual(computeBoundedPreviewDims(3000, 6000, MAX_PREVIEW_EDGE_PX), {
      width: 512,
      height: 1024,
      downscaled: true,
    });

    const origImage = globalThis.Image;
    const origCreateBitmap = globalThis.createImageBitmap;
    const origCreateObjectUrl = URL.createObjectURL;
    const origRevokeObjectUrl = URL.revokeObjectURL;

    const createdImgs: Array<{ src: string }> = [];
    const createdBitmaps: Array<{ width: number; height: number; closed: boolean; close(): void }> =
      [];
    const revokedUrls: string[] = [];
    let urlSeq = 0;

    class MockImage {
      crossOrigin = "";
      decoding = "";
      naturalWidth = 4032;
      naturalHeight = 3024;
      complete = false;
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      private _src = "";

      constructor() {
        createdImgs.push(this);
      }
      get src(): string {
        return this._src;
      }
      set src(val: string) {
        this._src = val;
        if (val) {
          this.complete = true;
          this.onload?.();
        }
      }
    }

    try {
      clearLoadedPhotoImages();
      (globalThis as unknown as { Image: typeof MockImage }).Image = MockImage;
      (globalThis as unknown as { createImageBitmap: unknown }).createImageBitmap = async (
        _img: unknown,
        opts?: { resizeWidth?: number; resizeHeight?: number },
      ) => {
        const bm = {
          width: opts?.resizeWidth ?? 1024,
          height: opts?.resizeHeight ?? 768,
          closed: false,
          close() {
            this.closed = true;
          },
        };
        createdBitmaps.push(bm);
        return bm;
      };
      URL.createObjectURL = () => `blob:test-photo-${++urlSeq}`;
      URL.revokeObjectURL = (u: string) => {
        revokedUrls.push(u);
      };

      const { store } = createHeadlessStore();
      const f1 = new File([new Uint8Array(16)], "phone_48mp_a.jpg", { type: "image/jpeg" });
      const f2 = new File([new Uint8Array(16)], "phone_48mp_b.jpg", { type: "image/jpeg" });
      store.entity.stageUploadFiles([f1, f2]);
      assert.equal(store.photoUploadModal.files.length, 2);

      const url1 = store.photoUploadModal.files[0]!.objectUrl;
      const url2 = store.photoUploadModal.files[1]!.objectUrl;

      let loadEvents = 0;
      getOrLoadPhotoPreview(url1, () => {
        loadEvents += 1;
      });
      getOrLoadPhotoPreview(url2, () => {
        loadEvents += 1;
      });
      await new Promise((r) => setTimeout(r, 10));

      assert.equal(loadEvents, 2);
      assert.equal(getLoadedPhotoImageCacheSize(), 2);
      assert.equal(createdBitmaps.length, 2);
      assert.equal(createdBitmaps[0]?.width, 1024);
      assert.equal(createdBitmaps[0]?.height, 768);
      assert.equal(createdImgs[0]?.src, "");
      assert.equal(createdImgs[1]?.src, "");

      store.entity.removeStagedUpload(0);
      assert.deepEqual(revokedUrls, [url1]);
      evictLoadedPhotoImage(url1);
      assert.equal(createdBitmaps[0]?.closed, true);
      assert.equal(createdBitmaps[1]?.closed, false);
      assert.equal(getLoadedPhotoImageCacheSize(), 1);

      store.hostDisconnected();
      clearLoadedPhotoImages();
      assert.deepEqual(revokedUrls, [url1, url2]);
      assert.equal(createdBitmaps[1]?.closed, true);
      assert.equal(getLoadedPhotoImageCacheSize(), 0);
      assert.equal(store.photoUploadModal.files.length, 0);

      evictLoadedPhotoImage("blob:nonexistent");
      assert.equal(getLoadedPhotoImageCacheSize(), 0);

      const batch = [1, 2, 3, 4, 5].map(
        (n) => new File([new Uint8Array(8)], `trip_${n}.jpg`, { type: "image/jpeg" }),
      );
      store.entity.stageUploadFiles(batch);
      store.photoUploadModal = { ...store.photoUploadModal, activeIndex: 3 };
      store.entity.removeStagedUpload(1);
      assert.equal(store.photoUploadModal.activeIndex, 2);
      assert.equal(store.photoUploadModal.files[2]?.name, "trip 4");
      store.entity.removeStagedUpload(2);
      assert.equal(store.photoUploadModal.activeIndex, 2);
      assert.equal(store.photoUploadModal.files[2]?.name, "trip 5");
      store.entity.removeStagedUpload(2);
      assert.equal(store.photoUploadModal.activeIndex, 1);
      assert.equal(store.photoUploadModal.files[1]?.name, "trip 3");
      store.hostDisconnected();
    } finally {
      clearLoadedPhotoImages();
      globalThis.Image = origImage;
      globalThis.createImageBitmap = origCreateBitmap;
      URL.createObjectURL = origCreateObjectUrl;
      URL.revokeObjectURL = origRevokeObjectUrl;
    }
  });

  it("staging 24 photos uses native lazy filmstrip <img> and keeps loadedImageCache strictly to active crop canvas without LRU thrashing", async () => {
    const origImage = globalThis.Image;
    const origCreateBitmap = globalThis.createImageBitmap;
    const origCreateObjectUrl = URL.createObjectURL;
    const origRevokeObjectUrl = URL.revokeObjectURL;
    const origRaf = globalThis.requestAnimationFrame;
    const origCancelRaf = globalThis.cancelAnimationFrame;

    let imageDecodes = 0;
    let urlSeq = 0;
    const pendingOnloads: Array<() => void> = [];

    class MockImage {
      crossOrigin = "";
      decoding = "";
      naturalWidth = 800;
      naturalHeight = 600;
      complete = false;
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      private _src = "";
      get src(): string {
        return this._src;
      }
      set src(val: string) {
        this._src = val;
        if (val) {
          imageDecodes += 1;
          pendingOnloads.push(() => {
            this.complete = true;
            this.onload?.();
          });
        }
      }
    }

    try {
      clearLoadedPhotoImages();
      (globalThis as unknown as { Image: typeof MockImage }).Image = MockImage;
      (globalThis as unknown as { createImageBitmap: unknown }).createImageBitmap = undefined;
      (globalThis as unknown as { requestAnimationFrame: unknown }).requestAnimationFrame = undefined;
      (globalThis as unknown as { cancelAnimationFrame: unknown }).cancelAnimationFrame = undefined;
      URL.createObjectURL = () => `blob:c2-photo-${++urlSeq}`;
      URL.revokeObjectURL = () => {};

      const { store } = createHeadlessStore();
      const batch24 = Array.from({ length: 24 }, (_, i) =>
        new File([new Uint8Array(8)], `vacation_${i + 1}.jpg`, { type: "image/jpeg" }),
      );
      store.photoUploadModal = { ...store.photoUploadModal, open: true };
      store.entity.stageUploadFiles(batch24);
      assert.equal(store.photoUploadModal.files.length, 24);

      const modalHtml = flattenWithDirectives(renderPhotoUploadDialog(store));
      assert.match(modalHtml, /id="?latter-upload-crop-canvas"?/);
      assert.ok(modalHtml.includes('loading="lazy"'));
      assert.ok(modalHtml.includes('decoding="async"'));
      assert.equal(modalHtml.includes("crop-filmstrip-canvas"), false);

      let mainPaints = 0;
      const mockMainCanvas = {
        width: 300,
        height: 300,
        getContext: () => ({
          clearRect() {},
          drawImage() {
            mainPaints += 1;
          },
          save() {},
          restore() {},
          beginPath() {},
          moveTo() {},
          lineTo() {},
          closePath() {},
          clip() {},
          arc() {},
          rect() {},
          stroke() {},
          fill() {},
          fillRect() {},
          setLineDash() {},
        }),
      };
      const mockRoot = {
        getElementById: (id: string) =>
          id === "latter-upload-crop-canvas" ? mockMainCanvas : null,
        querySelectorAll: () => {
          throw new Error("syncPhotoCropCanvases must not query filmstrip canvases");
        },
      } as unknown as ShadowRoot;

      syncPhotoCropCanvases(mockRoot, store);
      assert.equal(imageDecodes, 1);
      assert.equal(getLoadedPhotoImageCacheSize(), 1);
      assert.equal(pendingOnloads.length, 1);

      pendingOnloads.shift()?.();
      assert.equal(imageDecodes, 1);
      assert.equal(getLoadedPhotoImageCacheSize(), 1);
      assert.equal(mainPaints, 1);

      store.hostDisconnected();
    } finally {
      clearLoadedPhotoImages();
      globalThis.Image = origImage;
      globalThis.createImageBitmap = origCreateBitmap;
      URL.createObjectURL = origCreateObjectUrl;
      URL.revokeObjectURL = origRevokeObjectUrl;
      globalThis.requestAnimationFrame = origRaf;
      globalThis.cancelAnimationFrame = origCancelRaf;
    }
  });

  it("mounts combobox options lazily only when open, uses stable discovered keys with BLE pagination, and renders collapsed presence drawers lazily", () => {
    const comboboxCfg = {
      id: "test-cb-closed",
      value: "light.kitchen",
      options: [
        { id: "light.kitchen", name: "Kitchen Light", domain: "light" },
        { id: "light.desk", name: "Desk Lamp", domain: "light" },
      ],
      onChange: () => {},
    };
    const hostWrapperHtml = flattenWithDirectives(renderEntityCombobox(comboboxCfg));
    assert.match(hostWrapperHtml, /<latter-entity-combobox/);
    assert.match(hostWrapperHtml, /data-combobox-id=test-cb-closed/);

    const island = new LatterEntityCombobox();
    island.config = comboboxCfg;
    const closedHtml = flattenWithDirectives(
      (island as unknown as { render(): TemplateResult }).render(),
    );
    assert.match(closedHtml, /role="combobox"/);
    assert.match(closedHtml, /aria-controls=/);
    assert.match(closedHtml, /aria-expanded=/);
    assert.equal(closedHtml.includes('role="option"'), false);
    assert.equal(closedHtml.includes("Desk Lamp"), false);

    const manyBle: DiscoveredBleCandidate[] = Array.from({ length: 45 }, (_, i) => ({
      target_address: `AA:BB:CC:DD:00:${i.toString(16).padStart(2, "0").toUpperCase()}`,
      title: `Beacon ${String(i + 1).padStart(2, "0")}`,
      is_tracker: true,
      rssi: -50 - i,
      area_name: "Kitchen",
    }));
    const { store } = createHeadlessStore({
      device_groups: [],
      discovered_ble_devices: manyBle,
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
      live: {
        area_presence_grid: [
          {
            area_id: "kitchen",
            area_name: "Kitchen",
            is_occupied: true,
            confidence_pct: 92,
            occupant_names: ["Alex"],
            available_sensors: ["binary_sensor.kitchen_motion", "binary_sensor.kitchen_mmwave"],
            fusion_sensor_choices: [
              { entity_id: "binary_sensor.kitchen_motion", name: "Kitchen Motion" },
              { entity_id: "binary_sensor.kitchen_mmwave", name: "Kitchen mmWave" },
            ],
            fusion_mode: "weighted",
            fusion_threshold_pct: 50,
            fusion_sensors: ["binary_sensor.kitchen_motion"],
          },
        ],
      },
    });
    store.state!.system_devices[0] = {
      ...store.state!.system_devices[0]!,
      ble_tracked: true,
      ble_packets_seen: 10,
      ble_survey_rows: [
        {
          scanner_source: "proxy_kitchen",
          scanner_name: "Kitchen Proxy",
          area_id: "kitchen",
          area_name: "Kitchen",
          raw_rssi: -52,
          offset_db: 0,
          effective_rssi: -52,
          distance_m: 1.4,
          age_seconds: 1,
          is_fresh: true,
          is_winner: true,
        },
      ],
    };

    assert.equal(discoveredBleCandidateKey(store, manyBle[0]!), "aa:bb:cc:dd:00:00");
    assert.equal(discoveredBleCandidateKey(store, manyBle[0]!).includes("::0"), false);
    assert.equal(
      discoveredLatterDeviceKey(store.state!.discovered_latter_devices![0]!),
      "esp_entry",
    );

    const discHtml = flattenWithDirectives(renderDevicesDiscoveredView(store));
    assert.equal(discHtml.includes("Beacon 01"), true);
    assert.equal(
      discHtml.includes(`Beacon ${String(DISCOVERED_BLE_PAGE_SIZE).padStart(2, "0")}`),
      true,
    );
    assert.equal(
      discHtml.includes(`Beacon ${String(DISCOVERED_BLE_PAGE_SIZE + 1).padStart(2, "0")}`),
      false,
    );
    assert.equal(discHtml.includes("btn-discovered-ble-show-more"), true);
    assert.equal(discHtml.includes("Group: Auto (Wall panels)"), true);

    const { store: pendingStore } = createHeadlessStore({
      discovered_latter_devices: [
        {
          esphome_device_id: "esp_pending",
          node_name: "latter_pending",
          title: "Pending Panel",
          model_label: "Latter ESPHome Device",
          area_name: "Garage",
          default_group: "",
        },
      ],
    });
    const pendingDiscHtml = flattenWithDirectives(renderDevicesDiscoveredView(pendingStore));
    assert.equal(pendingDiscHtml.includes("Group: Auto-detect"), true);
    assert.equal(pendingDiscHtml.includes("Auto (Handhelds)"), false);

    store.openFusionAreas.clear();
    store.openProxyTrims.clear();
    store.advancedBleOpen = false;
    store.bleSurveySubentryId = "sub_desk";
    const collapsedPresence = flattenWithDirectives(renderSystemPresenceView(store));
    assert.equal(collapsedPresence.includes("fusion-threshold-kitchen"), false);
    assert.equal(collapsedPresence.includes("sys-ble_away_timeout_s"), false);
    assert.equal(collapsedPresence.includes("proxy-trim-body"), false);

    store.openFusionAreas.add("kitchen");
    store.openProxyTrims.add("proxy_kitchen");
    store.advancedBleOpen = true;
    const expandedPresence = flattenWithDirectives(
      renderSystemPresenceView(store) as TemplateResult,
    );
    assert.equal(expandedPresence.includes("fusion-threshold-kitchen"), true);
    assert.equal(expandedPresence.includes("binary_sensor.kitchen_motion"), true);
    assert.equal(expandedPresence.includes("sys-ble_away_timeout_s"), true);
    assert.equal(expandedPresence.includes("proxy-trim-body"), true);
  });

  it("scopes latter/system/subscribe resources by view, paginates photo browse, and wires Area climate & System TTS controls", async () => {
    const { store } = createHeadlessStore({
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
    const wsCalls: Array<Record<string, unknown>> = [];
    const subCalls: Array<Record<string, unknown>> = [];
    store.ws.setHass({
      locale: { language: "en", time_format: "am_pm" },
      config: { unit_system: { length: "km" }, time_zone: "UTC", version: "2026.12.0" },
      themes: { darkMode: false },
      states: {},
      connection: {
        subscribeMessage: async (_cb: unknown, msg: Record<string, unknown>) => {
          subCalls.push(msg);
          return () => {};
        },
      },
      callWS: async <T = unknown>(msg: Record<string, unknown>) => {
        wsCalls.push(msg);
        if (msg.command === "browse_photo_library") {
          return {
            items: [
              {
                id: "preset:ocean_waves",
                name: "Ocean Waves",
                kind: "preset",
                source_kind: "preset",
                thumb_url: "/api/latter/wallpaper/system?src=preset%3Aocean_waves&shape=square",
                collections: [],
              },
            ],
            total: 1,
            page: 1,
            page_size: 48,
            total_pages: 1,
            counts: {
              __all__: 1,
              __defaults__: 1,
              __uploads__: 0,
              __uncategorized__: 0,
            },
            wallpaper_token: 42,
          } as T;
        }
        return structuredClone(store.state) as T;
      },
    });

    store.currentScope = "system";
    store.currentViewId = "system_overview";
    await store.ensureSubscription(true);
    const overviewResources = subCalls.at(-1)?.resources as string[] | undefined;
    assert.ok(Array.isArray(overviewResources));
    assert.equal(overviewResources.includes("groups"), false);
    store.currentViewId = "system_sync";
    await store.ensureSubscription(false);
    const syncResources = subCalls.at(-1)?.resources as string[] | undefined;
    assert.ok(Array.isArray(syncResources));
    assert.equal(syncResources.includes("groups"), true);

    await loadPhotosPageOp(store, true);
    assert.equal(store.photosPageData?.items.length, 1);
    assert.equal(store.photoKnownMetaCache.get("preset:ocean_waves")?.name, "Ocean Waves");
    assert.equal(store.state?.wallpaper_token, 42);
    assert.ok(wsCalls.some((c) => c.command === "browse_photo_library"));

    await setAreaClimateOp(store, "kitchen", {
      temperature_entity: "sensor.kitchen_temp",
      humidity_entity: "disabled",
    });
    const climateCall = wsCalls.find((c) => c.command === "set_area_climate");
    assert.ok(climateCall);
    assert.deepEqual(
      (climateCall.payload as Record<string, unknown>).temperature_entity,
      "sensor.kitchen_temp",
    );
    assert.deepEqual((climateCall.payload as Record<string, unknown>).humidity_entity, "disabled");

    if (store.state) {
      store.state = {
        ...store.state,
        live: {
          ...store.state.live,
          area_presence_grid: [
            {
              ...store.state.live.area_presence_grid![0]!,
              climate_temperature_entity: "sensor.kitchen_temp",
              climate_temperature_resolved_entity: "sensor.kitchen_temp",
              climate_temperature_display: "71°",
              climate_humidity_entity: "auto",
              climate_humidity_display: "46%",
              climate_temperature_choices: [
                { entity_id: "sensor.kitchen_temp", name: "Kitchen Temp", value_display: "71°" },
              ],
              climate_humidity_choices: [
                { entity_id: "sensor.kitchen_hum", name: "Kitchen Humidity", value_display: "46%" },
              ],
            },
          ],
        },
        catalog: {
          ...store.state.catalog,
          tts_engines: [{ id: "tts.piper", name: "Piper" }],
        },
        system_config: {
          ...store.state.system_config,
          tts_entity: "tts.piper",
        },
      };
    }
    store.openFusionAreas.add("kitchen");
    const presHtml = flattenWithDirectives(renderSystemPresenceView(store));
    assert.ok(presHtml.includes("71°"));
    assert.ok(presHtml.includes("46%"));
    assert.ok(presHtml.includes("sensor.kitchen_temp"));

    const sharedHtml = flattenWithDirectives(renderSystemSharedView(store));
    assert.ok(sharedHtml.includes("tts.piper"));
    assert.ok(sharedHtml.includes("Piper"));

    store.hostDisconnected();
  });

});
