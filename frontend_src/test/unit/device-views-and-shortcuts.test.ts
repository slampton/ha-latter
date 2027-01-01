/**
 * Focused unit tests: Device views, shortcuts & entity adapters.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { renderFirmwareOutdatedBanner } from "../../src/components/controls/device-banners.js";
import {
  RangeDragSafeDirective,
  RangeReadoutSafeDirective,
  renderRangeControl,
} from "../../src/components/controls/rows.js";
import { renderAppConfigModalBody } from "../../src/components/dialogs/app-config.js";
import {
  nothing,
  PartType,
  type PartInfo,
  type PropertyPart,
} from "../../src/lib/lit.js";
import { DEVICE_PREF_SPECS_CATALOG } from "../../src/protocol-schema.js";
import { addVolumeOverrideRowOp, getVolumeOverrideSourceChoices } from "../../src/state/lists-ops.js";
import {
  isProtectedNativeDockItem,
  normalizeShortcutAccent,
  normalizeShortcutArray,
  normalizeShortcutBadgeStyle,
  shortcutBadgeClass,
} from "../../src/state/shortcuts-ops.js";
import type { DeviceGroup, StudioStatePayload, SystemDeviceEntry } from "../../src/types.js";
import { renderDeviceAudioView } from "../../src/views/device-audio-view.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import { renderDeviceInterfaceView } from "../../src/views/device-interface-view.js";
import { renderDeviceOverviewView } from "../../src/views/device-overview-view.js";
import { renderDevicePowerView } from "../../src/views/device-power-view.js";
import { renderDeviceSystemView } from "../../src/views/device-system-view.js";
import { renderDevicesListView } from "../../src/views/devices-list-view.js";
import { renderGroupBaselineDrawer } from "../../src/views/groups/group-baseline-drawer.js";
import { renderSystemRemotesView } from "../../src/views/system-remotes-view.js";
import {
  createHeadlessStore,
  findClickHandlerForId,
  flattenTemplate,
  flattenWithDirectives,
} from "./test-harness.js";

describe("Device views, shortcuts & entity adapters", () => {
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

  it("renders core_rev and firmware_outdated warning banner/badges", () => {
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
        home_clock_tap_action: "time_app",
        home_date_tap_action: "overview",
        home_weather_tap_action: "current_weather",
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
        start_screen: "clock_face",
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

    // 4. Calendar app config modal renders `calendar_lookahead_days` as 4-option select ("7", "14", "30", "60")
    battStore.appConfigModal = { open: true, app: "calendar" };
    const calModalHtml = flattenWithDirectives(renderAppConfigModalBody(battStore));
    assert.ok(calModalHtml.includes("cfg-modal-calendar_lookahead_days"));
    assert.ok(calModalHtml.includes("7 days"));
    assert.ok(calModalHtml.includes("14 days"));
    assert.ok(calModalHtml.includes("30 days"));
    assert.ok(calModalHtml.includes("60 days"));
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

  it("renders accessible <search> + <label> filter and narrows Managed Devices list", () => {
    const { store } = createHeadlessStore();
    store.deviceSearchQuery = "pocket";
    const htmlStr = flattenWithDirectives(renderDevicesListView(store));
    assert.ok(htmlStr.includes('<search class="devices-search">'));
    assert.ok(htmlStr.includes('for="device-search-input"'));
    assert.ok(htmlStr.includes('id="device-search-input"'));
    assert.ok(htmlStr.includes('id="device-search-clear"'));
    assert.ok(htmlStr.includes("Pocket Assistant"));
    assert.ok(!htmlStr.includes("Desk Assistant"));

    store.deviceSearchQuery = "nonexistent-device-xyz";
    const emptyHtml = flattenWithDirectives(renderDevicesListView(store));
    assert.ok(emptyHtml.includes("No Devices match your search."));
  });

  it("renderRangeControl protects active pointer drag from background value/readout clobbering", () => {
    let committed: number | null = null;
    const tpl = renderRangeControl({
      id: "brightness-slider",
      min: 0,
      max: 100,
      step: 1,
      value: 50,
      unit: "%",
      onCommit: (v) => {
        committed = v;
      },
    }) as { values?: readonly unknown[] };

    const vals = tpl.values ?? [];
    const handlePointerDown = vals[10] as (ev: { currentTarget: unknown }) => void;
    const handleLiveInput = vals[15] as (ev: { currentTarget: unknown }) => void;
    const handleCommit = vals[16] as (ev: { currentTarget: unknown }) => void;

    assert.equal(typeof handlePointerDown, "function");
    assert.equal(typeof handleLiveInput, "function");
    assert.equal(typeof handleCommit, "function");

    const readoutInst = new RangeReadoutSafeDirective({
      type: PartType.PROPERTY,
      name: "textContent",
    } as PartInfo);
    const rangeInst = new RangeDragSafeDirective({
      type: PartType.PROPERTY,
      name: "value",
    } as PartInfo);

    let ariaValueText = "50%";
    const fakeReadout = {
      textContent: "50%",
      classList: { contains: (c: string) => c === "kv-value" },
      nextElementSibling: null as unknown,
    };
    const fakeInput = {
      value: "50",
      previousElementSibling: fakeReadout,
      setAttribute: (k: string, v: string) => {
        if (k === "aria-valuetext") ariaValueText = v;
      },
    };
    fakeReadout.nextElementSibling = fakeInput;

    const readoutPart = {
      type: PartType.PROPERTY,
      name: "textContent",
      element: fakeReadout,
    } as unknown as PropertyPart;
    const rangePart = {
      type: PartType.PROPERTY,
      name: "value",
      element: fakeInput,
    } as unknown as PropertyPart;

    handlePointerDown({ currentTarget: fakeInput });
    fakeInput.value = "82";
    handleLiveInput({ currentTarget: fakeInput });
    assert.equal(fakeReadout.textContent, "82%");
    assert.equal(ariaValueText, "82%");

    rangeInst.update(rangePart, ["50"]);
    readoutInst.update(readoutPart, ["50%"]);
    assert.equal(fakeInput.value, "82");
    assert.equal(fakeReadout.textContent, "82%");

    handleCommit({ currentTarget: fakeInput });
    assert.equal(committed, 82);

    rangeInst.update(rangePart, ["80"]);
    readoutInst.update(readoutPart, ["80%"]);
    assert.equal(fakeInput.value, "80");
    assert.equal(fakeReadout.textContent, "80%");
  });

  it("defaults bedtime_display to ambient_clock and renders Bedtime override note + jump action on #card-screensaver", () => {
    const btSpec = DEVICE_PREF_SPECS_CATALOG.find((s) => s.key === "bedtime_display");
    assert.equal(btSpec?.default, "ambient_clock");

    const renderWithBedtime = (bedtimeActive: boolean) => {
      const { store } = createHeadlessStore({
        subentry_id: "sub_desk",
        config: { bedtime_active: bedtimeActive, screensaver_mode: "always" },
        device_prefs: [
          {
            key: "screensaver_mode",
            label: "Screensaver mode",
            domain: "select",
            section: "display",
            value: "always",
            options: ["docked_only", "always", "never"],
            group_tier: "behavior",
          },
          {
            key: "bedtime_active",
            label: "Bedtime mode",
            domain: "switch",
            section: "power",
            value: bedtimeActive,
            group_tier: null,
          },
        ],
      });
      const opened: Array<[string, string | undefined]> = [];
      store.openDeviceSection = (section: string, focusId?: string) => {
        opened.push([section, focusId]);
      };
      const tpl = renderDeviceDisplayView(store);
      const htmlStr = flattenWithDirectives(tpl);
      const jumpHandler = findClickHandlerForId(tpl, "btn-open-bedtime-mode");
      store.hostDisconnected();
      return { htmlStr, jumpHandler, opened };
    };

    const offRes = renderWithBedtime(false);
    assert.equal(offRes.htmlStr.includes('id="btn-open-bedtime-mode"'), false);
    assert.equal(offRes.htmlStr.includes("controlling automatic idle display"), false);
    assert.equal(offRes.jumpHandler, null);

    const onRes = renderWithBedtime(true);
    assert.equal(onRes.htmlStr.includes('id="btn-open-bedtime-mode"'), true);
    assert.equal(onRes.htmlStr.includes("controlling automatic idle display"), true);
    assert.ok(onRes.jumpHandler);
    onRes.jumpHandler();
    assert.deepEqual(onRes.opened, [["power", "card-bedtime-mode"]]);
  });
});
