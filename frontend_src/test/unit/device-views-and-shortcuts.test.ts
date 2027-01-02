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
import { nothing, PartType, type PartInfo, type PropertyPart } from "../../src/lib/lit.js";
import { DEVICE_PREF_SPECS_CATALOG } from "../../src/protocol-schema.js";
import { addVolumeOverrideRowOp, getVolumeOverrideSourceChoices } from "../../src/state/lists-ops.js";
import {
  isProtectedNativeDockItem,
  normalizeShortcutAccent,
  normalizeShortcutArray,
  normalizeShortcutBadgeStyle,
  shortcutBadgeClass,
} from "../../src/state/shortcuts-ops.js";
import type { StudioStatePayload } from "../../src/types.js";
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
  bleTagDev,
  createHeadlessStore,
  deskDev,
  findClickHandlerForId,
  flattenTemplate,
  flattenWithDirectives,
  makeGroup,
  makePref,
  makeSurveyRow,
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

    const { store, wsLog } = createHeadlessStore({
      catalog: {
        shortcut_entities: [
          {
            id: "scene.goodnight",
            name: "Goodnight",
            domain: "scene",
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

    store.entity.openShortcutModal("pinned_items", 0);
    assert.equal(store.shortcutModal.badgeStyle, "inverted");
    assert.equal(store.shortcutModal.accent, "gold");
    assert.equal(store.shortcutModal.iconStyleFilter, "all");
  });

  it("renders core_rev and firmware_outdated warning banner/badges and BLE nearby proxies", () => {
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

    const { store: bleStore } = createHeadlessStore({
      config: { kind: "ble_tag", device_slug: "alex_phone" },
      live: { firmware_outdated: true },
    });
    assert.equal(renderFirmwareOutdatedBanner(bleStore), nothing);

    const { store: bleProxiesStore } = createHeadlessStore({
      subentry_id: "sub_ble_1",
      config: { kind: "ble_tag", device_slug: "alex_phone", ble_category: "phone" },
      links: { latter_device_id: "dev_latter_ble_1" },
      system_devices: [
        bleTagDev({
          subentry_id: "sub_ble_1",
          model_label: "Mobile Phone",
          area_label: "Roaming",
          is_current: true,
          ble_survey_rows: [
            makeSurveyRow("garage", "Garage", -82, { distance_m: 9.1, age_seconds: 20, is_fresh: false }),
            makeSurveyRow("kitchen", "Kitchen", -57, { distance_m: 1.4, age_seconds: 2, is_winner: true }),
            makeSurveyRow("office", "Office", -68, { distance_m: 3.2, age_seconds: 3 }),
            makeSurveyRow("hall", "Hallway", -71, { scanner_name: "Hall Proxy", distance_m: 4.1, age_seconds: 4 }),
            makeSurveyRow("studio", "Studio", -74, { distance_m: 4.8, age_seconds: 5 }),
            makeSurveyRow("entry", "Entryway", -77, { scanner_name: "Entry Proxy", distance_m: 6.0, age_seconds: 6 }),
          ],
        }),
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
    for (const token of [
      "Home elements",
      "Background",
      "cfg-home_show_time",
      "cfg-home_clock_tap_action",
      "cfg-home_show_date",
      "cfg-home_date_tap_action",
      "cfg-home_show_weather",
      "cfg-home_weather_tap_action",
      "cfg-home_show_battery",
      "5-day forecast",
      "None",
    ]) {
      assert.ok(fullHtml.includes(token), `Missing ${token}`);
    }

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
    assert.ok(hiddenHtml.includes("cfg-clock_face"));

    const deskMember = wallStore.state!.system_devices[0]!;
    const wallGroup = makeGroup("wall_panels", {
      name: "Wall & Desk Panels",
      include_interface: true,
      device_config: { home_show_time: true, home_show_date: false, home_show_weather: true },
    });
    wallStore.openGroupIds.add("wall_panels");
    const wallGrpHtml = flattenTemplate(
      renderGroupBaselineDrawer(wallStore, wallGroup, [deskMember], [deskMember]),
    );
    assert.ok(wallGrpHtml.includes("Home time tap"));
    assert.equal(wallGrpHtml.includes("Home date tap"), false);
    assert.ok(wallGrpHtml.includes("Home weather tap"));
    assert.equal(wallGrpHtml.includes("Show battery"), false);

    const pocketGroup = makeGroup("pocket_carry", {
      name: "Pocket Carry",
      include_interface: true,
    });
    battStore.openGroupIds.add("pocket_carry");
    const pocketGrpHtml = flattenTemplate(
      renderGroupBaselineDrawer(battStore, pocketGroup, [], [deskMember]),
    );
    assert.ok(pocketGrpHtml.includes("Show battery"));

    battStore.appConfigModal = { open: true, app: "calendar" };
    const calModalHtml = flattenWithDirectives(renderAppConfigModalBody(battStore));
    assert.ok(calModalHtml.includes("cfg-modal-calendar_lookahead_days"));
    for (const label of ["7 days", "14 days", "30 days", "60 days"]) {
      assert.ok(calModalHtml.includes(label));
    }
  });

  it("deduplicates Wi-Fi Signal in Device System and surfaces Power & battery telemetry in Device Power", () => {
    const { store } = createHeadlessStore({
      capabilities: { has_battery: true },
      system_devices: [
        deskDev({
          device_slug: "mobile_assistant",
          title: "Mobile Assistant",
          wifi_rssi: -58,
          battery_level: 84,
          is_charging: true,
        }),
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
                domain: "sensor",
                name: "Wi-Fi Signal",
                state: "-58",
                unit: "dBm",
                device_class: "signal_strength",
              },
              {
                entity_id: "sensor.mobile_assistant_uptime",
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
                domain: "sensor",
                name: "Battery Level",
                state: "84",
                unit: "%",
                device_class: "battery",
              },
              {
                entity_id: "sensor.mobile_assistant_battery_voltage",
                domain: "sensor",
                name: "Battery Voltage",
                state: "4.12",
                unit: "V",
                device_class: "voltage",
              },
              {
                entity_id: "sensor.mobile_assistant_battery_charge_state",
                domain: "sensor",
                name: "Battery Charge State",
                state: "Charging",
              },
            ],
          },
        ],
      },
    });

    const toolsHtml = flattenTemplate(renderDeviceSystemView(store));
    const wifiOccurrences = toolsHtml.match(/Wi-Fi signal|Wi-Fi Signal|System Wi-Fi Signal/g) || [];
    assert.equal(wifiOccurrences.length, 1);
    for (const token of ["diag-battery-row", "4.12 V", "Charging", "Battery voltage", "Uptime"]) {
      assert.ok(toolsHtml.includes(token));
    }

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
    });
    viewStore.state!.system_config = {
      ...viewStore.state!.system_config,
      remotes_list: ["remote.shield_tv"],
      volume_overrides: [{ speaker: "remote.shield_tv", target: "media_player.marantz_avr" }],
    };
    const remotesHtml = flattenTemplate(renderSystemRemotesView(viewStore));
    assert.ok(remotesHtml.includes("Kitchen — built-in speaker (media_player.kitchen)"));
    assert.ok(remotesHtml.includes("Shield TV (remote.shield_tv)"));
    const kitchenOptionMatches =
      remotesHtml.match(/value=media_player\.kitchen\b|value="media_player\.kitchen"/g) || [];
    assert.equal(kitchenOptionMatches.length, 1);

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

    const initialCams = fallbackStore.state?.system_config?.camera_entities?.length || 0;
    for (let i = 0; i < 14; i += 1) addVolumeOverrideRowOp(fallbackStore);
    assert.equal(fallbackStore.state?.system_config?.volume_overrides?.length, 15);
    for (let i = 0; i < 15; i += 1) {
      fallbackStore.entity.addStringListRow("remotes_list", `remote.tv_${i}`);
      fallbackStore.entity.addStringListRow("camera_entities", `camera.cam_${i}`);
    }
    assert.equal(fallbackStore.state?.system_config?.remotes_list?.length, 15);
    assert.equal(fallbackStore.state?.system_config?.camera_entities?.length, initialCams + 15);
    for (let i = 0; i < 25; i += 1) fallbackStore.entity.addRemoteGroupRow();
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

    const { store: autoStore } = createHeadlessStore({
      config: {
        device_slug: "desk_panel",
        default_speaker: "",
        ma_player_entity: "",
      } as StudioStatePayload["config"],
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

    autoStore.appConfigModal = { open: true, app: "music" };
    const modalTpl = renderAppConfigModalBody(autoStore);
    const modalHtml = flattenTemplate(modalTpl);
    assert.ok(modalHtml.includes("btn-music-open-audio"));
    assert.ok(modalHtml.includes("Configure music speaker"));

    const openCalls: Array<[string, string | undefined]> = [];
    autoStore.openDeviceSection = (viewId, cardId) => {
      openCalls.push([viewId, cardId]);
    };
    const clickFn = findClickHandlerForId(modalTpl, "btn-music-open-audio");
    assert.ok(clickFn, "Expected @click handler on #btn-music-open-audio");
    clickFn();
    assert.deepEqual(openCalls, [["audio_voice", "card-music-playback"]]);
    assert.equal(autoStore.appConfigModal.open, false);
  });

  it("H9: speaker-equipped Default music speaker omits empty None option while speakerless display renders Active Area speaker (automatic)", () => {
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
        ma_speakers: [
          { id: "media_player.desk_builtin", name: "Desk Built-in" },
          { id: "media_player.hifi", name: "Studio Hi-Fi" },
        ],
      },
    });
    const htmlWithSpk = flattenWithDirectives(renderDeviceAudioView(withSpeaker));
    assert.ok(
      htmlWithSpk.includes("id=cfg-default_speaker") ||
        htmlWithSpk.includes('id="cfg-default_speaker"'),
    );
    assert.equal(htmlWithSpk.includes(">None<"), false);
    assert.ok(htmlWithSpk.includes("Desk Built-in"));

    const { store: speakerless } = createHeadlessStore({
      config: { kind: "device", default_speaker: "" },
      live: { local_speaker: "" },
      speaker_volume: null,
      catalog: { ma_speakers: [{ id: "media_player.hifi", name: "Studio Hi-Fi" }] },
    });
    const htmlNoSpk = flattenWithDirectives(renderDeviceAudioView(speakerless));
    assert.ok(
      htmlNoSpk.includes("id=cfg-default_speaker") ||
        htmlNoSpk.includes('id="cfg-default_speaker"'),
    );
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

    store.state!.config.default_speaker = "media_player.desk_assistant_media_player";
    const localHtml = flattenTemplate(renderDeviceOverviewView(store));
    assert.ok(localHtml.includes("Built-in speaker volume"));
    assert.ok(
      localHtml.includes(
        "Controls this Device's built-in speaker (voice replies and local playback).",
      ),
    );
    assert.ok(!localHtml.includes("Music plays on "));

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
    assert.ok(
      flattenWithDirectives(renderDevicesListView(store)).includes(
        "No Devices match your search.",
      ),
    );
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
          makePref("screensaver_mode", "always", {
            label: "Screensaver mode",
            options: ["docked_only", "always", "never"],
          }),
          makePref("bedtime_active", bedtimeActive, {
            label: "Bedtime mode",
            section: "power",
            group_tier: null,
          }),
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
    assert.equal(offRes.jumpHandler, null);

    const onRes = renderWithBedtime(true);
    assert.equal(onRes.htmlStr.includes('id="btn-open-bedtime-mode"'), true);
    assert.equal(onRes.htmlStr.includes("controlling automatic idle display"), true);
    assert.ok(onRes.jumpHandler);
    onRes.jumpHandler();
    assert.deepEqual(onRes.opened, [["power", "card-bedtime-mode"]]);
  });

  it("decouples screensaver_timeout from docked_screen_timeout and hides Docked only on non-battery displays", () => {
    const ssTimeoutSpec = DEVICE_PREF_SPECS_CATALOG.find((s) => s.key === "screensaver_timeout");
    const dockedScreenSpec = DEVICE_PREF_SPECS_CATALOG.find((s) => s.key === "docked_screen_timeout");
    assert.equal(ssTimeoutSpec?.default, "1_min");
    assert.equal(ssTimeoutSpec?.options.includes("never"), false);
    assert.equal(dockedScreenSpec?.default, "never");
    assert.equal(dockedScreenSpec?.options.includes("never"), true);

    // 1. Non-battery stationary display: hides 'docked_only', labels 'always' as 'Enabled', shows 'Screen off timeout'
    const { store: statStore } = createHeadlessStore({
      subentry_id: "sub_desk",
      capabilities: { has_battery: false, is_roaming_device: false },
      config: {
        screensaver_mode: "docked_only",
        screensaver_timeout: "1_min",
        docked_screen_timeout: "never",
      },
      device_prefs: [
        makePref("screensaver_mode", "docked_only", {
          label: "Screensaver mode",
          options: ["docked_only", "always", "never"],
        }),
        makePref("screensaver_timeout", "1_min", {
          label: "Screensaver timeout",
          options: ["10s", "15s", "30s", "1_min", "2_min", "5_min", "10_min", "15_min"],
        }),
        makePref("docked_screen_timeout", "never", {
          label: "Docked screen timeout",
          section: "power",
          options: ["30s", "1_min", "2_min", "5_min", "10_min", "15_min", "30_min", "never"],
        }),
      ],
    });
    const statDispHtml = flattenWithDirectives(renderDeviceDisplayView(statStore));
    assert.equal(statDispHtml.includes("Docked only"), false);
    assert.equal(statDispHtml.includes(">Enabled<"), true);
    assert.equal(statDispHtml.includes("cfg-screensaver_timeout"), true);
    assert.equal(statDispHtml.includes("Idle time before the screensaver starts."), true);

    const statPowerHtml = flattenWithDirectives(renderDevicePowerView(statStore));
    assert.equal(statPowerHtml.includes("Screen off timeout"), true);
    assert.equal(statPowerHtml.includes("Idle time before turning the screen off."), true);
    statStore.hostDisconnected();

    // 2. Stationary display with screensaver_mode = 'never' hides screensaver_timeout
    const { store: statNeverStore } = createHeadlessStore({
      subentry_id: "sub_desk",
      capabilities: { has_battery: false, is_roaming_device: false },
      config: { screensaver_mode: "never" },
      device_prefs: [
        makePref("screensaver_mode", "never", {
          options: ["docked_only", "always", "never"],
        }),
        makePref("screensaver_timeout", "1_min", {
          options: ["10s", "15s", "30s", "1_min", "2_min", "5_min", "10_min", "15_min"],
        }),
      ],
    });
    const statNeverHtml = flattenWithDirectives(renderDeviceDisplayView(statNeverStore));
    assert.equal(statNeverHtml.includes("cfg-screensaver_timeout"), false);
    statNeverStore.hostDisconnected();

    // 3. Battery display with screensaver_mode = 'always' and battery_screen_timeout <= screensaver_timeout shows preempt hint
    const { store: battStore } = createHeadlessStore({
      subentry_id: "sub_pocket",
      capabilities: { has_battery: true, is_roaming_device: true },
      config: {
        screensaver_mode: "always",
        screensaver_timeout: "1_min",
        battery_screen_timeout: "30s",
        docked_screen_timeout: "never",
      },
      device_prefs: [
        makePref("screensaver_mode", "always", {
          options: ["docked_only", "always", "never"],
        }),
        makePref("screensaver_timeout", "1_min", {
          options: ["10s", "15s", "30s", "1_min", "2_min", "5_min", "10_min", "15_min"],
        }),
        makePref("battery_screen_timeout", "30s", {
          section: "power",
          options: ["10s", "15s", "30s", "1_min", "2_min", "never"],
        }),
        makePref("docked_screen_timeout", "never", {
          section: "power",
          options: ["30s", "1_min", "2_min", "5_min", "10_min", "15_min", "30_min", "never"],
        }),
      ],
    });
    const battDispHtml = flattenWithDirectives(renderDeviceDisplayView(battStore));
    assert.equal(battDispHtml.includes("Docked only"), true);
    assert.equal(battDispHtml.includes("Battery screen timeout (30 seconds) turns the screen off first."), true);
    const battPowerHtml = flattenWithDirectives(renderDevicePowerView(battStore));
    assert.equal(battPowerHtml.includes("Docked screen timeout"), true);
    battStore.hostDisconnected();

    // 4. Screensaver clock face displays "Match App Dock clock face" + inline Configure button only when matched
    const { store: ssMatchStore } = createHeadlessStore({
      subentry_id: "sub_desk",
      capabilities: { has_battery: false, is_roaming_device: false },
      config: {
        screensaver_mode: "always",
        screensaver_style: "clock_face",
        screensaver_clock_face: "match_clock_face",
      },
      device_prefs: [
        makePref("screensaver_mode", "always", {
          options: ["docked_only", "always", "never"],
        }),
        makePref("screensaver_style", "clock_face", {
          options: ["clock_face", "photo_frame", "aurora"],
        }),
        makePref("screensaver_clock_face", "match_clock_face", {
          options: ["match_clock_face", "minimal_digital", "split_flap"],
        }),
      ],
    });
    const ssMatchTpl = renderDeviceDisplayView(ssMatchStore);
    const ssMatchHtml = flattenWithDirectives(ssMatchTpl);
    assert.equal(ssMatchHtml.includes("Match App Dock clock face"), true);
    assert.equal(ssMatchHtml.includes("btn-configure-screensaver-clock-face"), true);
    const openClockModal = findClickHandlerForId(ssMatchTpl, "btn-configure-screensaver-clock-face");
    assert.ok(openClockModal);
    openClockModal();
    assert.deepEqual(ssMatchStore.appConfigModal, { open: true, app: "clock" });
    ssMatchStore.hostDisconnected();

    const { store: ssExplicitStore } = createHeadlessStore({
      subentry_id: "sub_desk",
      capabilities: { has_battery: false, is_roaming_device: false },
      config: {
        screensaver_mode: "always",
        screensaver_style: "clock_face",
        screensaver_clock_face: "minimal_digital",
      },
      device_prefs: [
        makePref("screensaver_mode", "always", {
          options: ["docked_only", "always", "never"],
        }),
        makePref("screensaver_style", "clock_face", {
          options: ["clock_face", "photo_frame", "aurora"],
        }),
        makePref("screensaver_clock_face", "minimal_digital", {
          options: ["match_clock_face", "minimal_digital", "split_flap"],
        }),
      ],
    });
    const ssExplicitHtml = flattenWithDirectives(renderDeviceDisplayView(ssExplicitStore));
    assert.equal(ssExplicitHtml.includes("Match App Dock clock face"), true);
    assert.equal(ssExplicitHtml.includes("btn-configure-screensaver-clock-face"), false);
    ssExplicitStore.hostDisconnected();
  });
});
