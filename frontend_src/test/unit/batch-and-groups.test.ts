/**
 * Focused unit tests: BatchController, Group Baseline Drawer, wallpaper presets & capability gates.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { buildOrderedPillItems } from "../../src/components/dialogs/app-config.js";
import { DEVICE_PREF_SPECS_MAP, GAMES_ITEMS_CATALOG } from "../../src/constants.js";
import { t } from "../../src/i18n/index.js";
import { DEFAULT_GAMES_ITEMS } from "../../src/protocol-schema.js";
import {
  BUILTIN_WALLPAPER_PRESET_OPTIONS,
  deriveBatchControls,
} from "../../src/state/batch-controller.js";
import { applyDevicePatchToPayload, isCatalogItemSupported } from "../../src/state/group-overlay.js";
import type { HomeAssistant, SystemDeviceEntry } from "../../src/types.js";
import { renderDeviceAudioView } from "../../src/views/device-audio-view.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import { renderBatchControlsCard } from "../../src/views/groups/batch-controls.js";
import {
  deriveGroupCapabilities,
  renderGroupBaselineDrawer,
} from "../../src/views/groups/group-baseline-drawer.js";
import { renderOverviewAssignmentsCard } from "../../src/views/overview/assignments-card.js";
import { renderOverviewTimersAlarmsCard } from "../../src/views/overview/timers-alarms-card.js";
import { renderSystemGroupsView } from "../../src/views/system-groups-view.js";
import {
  createHeadlessStore,
  deskDev,
  flattenTemplate,
  flattenWithDirectives,
  makeGroup,
  makePref,
  pocketDev,
} from "./test-harness.js";

describe("BatchController, Group Baseline Drawer & capability gates", () => {
  it("exposes all 7 canonical BUILTIN_WALLPAPER_PRESET_OPTIONS with localized labels and zero pre-D-072 IDs", () => {
    const expectedIds = [
      "preset:day_night_sky",
      "preset:forest_mountains",
      "preset:wheat_field",
      "preset:ocean_waves",
      "preset:sahara_dunes",
      "preset:andromeda_galaxy",
      "preset:mars_crater",
    ];
    assert.deepEqual(
      BUILTIN_WALLPAPER_PRESET_OPTIONS.map(([id]) => id),
      expectedIds,
    );
    for (const [id, labelKey] of BUILTIN_WALLPAPER_PRESET_OPTIONS) {
      assert.equal(id.includes("coastal_horizon"), false);
      assert.equal(id.includes("desert_dunes"), false);
      assert.equal(id.includes("northern_lights"), false);
      const label = t(labelKey);
      assert.ok(label.length > 0 && label !== labelKey, `Unresolved i18n key ${labelKey}`);
    }

    const { store } = createHeadlessStore({
      locale_strings: {
        "batch.wp_none": "Aucun (météo ou uni)",
        "wp_preset.mars_crater": "Cratère de Mars",
      },
      system_devices: [deskDev({ prefs: { wallpaper_source: "preset:mars_crater" } })],
    });
    const wpCtrl = deriveBatchControls(store.state).find((c) => c.pref_key === "wallpaper_source");
    assert.ok(wpCtrl);
    assert.deepEqual(wpCtrl.options, ["", ...expectedIds]);
    assert.equal(wpCtrl.option_labels?.[""], "Aucun (météo ou uni)");
    assert.equal(wpCtrl.option_labels?.["preset:mars_crater"], "Cratère de Mars");
    assert.equal(wpCtrl.option_labels?.["preset:ocean_waves"], "Ocean waves");
  });

  it("preserves Mixed per-Device tokens in BatchController and exempts do_not_disturb from detachment count", async () => {
    const { store, wsLog } = createHeadlessStore({
      system_devices: [
        deskDev({ prefs: { area_categories: "scene,light" } }),
        pocketDev({ prefs: { area_categories: "light,climate" } }),
      ],
    });

    store.groups.stageBatchSetting("do_not_disturb", true);
    assert.equal(store.groups.previewBatchDetachmentCount(), 0);

    store.groups.stageBatchSetting("wake_word_mode", "disabled");
    assert.equal(store.groups.previewBatchDetachmentCount(), 2);
    store.groups.resetBatchDraft();

    const areaPillsCtrl = store.groups
      .getBatchControls()
      .find((c) => c.pref_key === "area_categories")!;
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

  it("filters Configure Games pills by has_imu, guards last supported game, and derives Handhelds/custom group capabilities", () => {
    const defaultTokens = DEFAULT_GAMES_ITEMS.split(",");
    assert.deepEqual(
      buildOrderedPillItems(GAMES_ITEMS_CATALOG, defaultTokens, { has_imu: false }).map(
        (p) => p.token,
      ),
      ["blocks", "drop_four", "bricks"],
    );
    assert.deepEqual(
      buildOrderedPillItems(GAMES_ITEMS_CATALOG, defaultTokens, { has_imu: true }).map(
        (p) => p.token,
      ),
      ["marbles", "archery", "bricks"],
    );
    assert.deepEqual(
      buildOrderedPillItems(GAMES_ITEMS_CATALOG, defaultTokens, {}).map((p) => p.token),
      ["blocks", "drop_four", "marbles", "archery", "bricks"],
    );

    const { store: noImuStore } = createHeadlessStore({
      subentry_id: "sub_desk",
      capabilities: { has_imu: false, is_round: false },
      config: { device_slug: "desk_assistant", kind: "device", games_items: DEFAULT_GAMES_ITEMS },
    });
    noImuStore.applyRoute({ prefix: "/latter", path: "devices/sub_desk/interface" });
    noImuStore.entity.toggleGameItemToken("blocks", false);
    noImuStore.entity.toggleGameItemToken("drop_four", false);
    assert.deepEqual(noImuStore.entity.getEnabledGamesItems(), ["marbles", "archery", "bricks"]);
    noImuStore.entity.toggleGameItemToken("bricks", false);
    assert.equal(noImuStore.toastIsError, true);
    assert.ok(noImuStore.entity.getEnabledGamesItems().includes("bricks"));
    noImuStore.entity.discardDeviceBucket("sub_desk");

    const { store: imuStore } = createHeadlessStore({
      subentry_id: "sub_pocket",
      capabilities: { has_imu: true, is_round: true },
      config: { device_slug: "pocket_assistant", kind: "device", games_items: DEFAULT_GAMES_ITEMS },
    });
    imuStore.applyRoute({ prefix: "/latter", path: "devices/sub_pocket/interface" });
    imuStore.entity.toggleGameItemToken("archery", false);
    imuStore.entity.toggleGameItemToken("bricks", false);
    assert.deepEqual(imuStore.entity.getEnabledGamesItems(), ["blocks", "drop_four", "marbles"]);
    imuStore.entity.toggleGameItemToken("marbles", false);
    assert.equal(imuStore.toastIsError, true);
    assert.ok(imuStore.entity.getEnabledGamesItems().includes("marbles"));
    imuStore.entity.discardDeviceBucket("sub_pocket");

    const imuMember = pocketDev();
    const noImuMember = deskDev();
    const { has_imu: _omitImu, ...unknownMemberRest } = noImuMember;
    const unknownMember: SystemDeviceEntry = unknownMemberRest;
    const grp = (id: string) => makeGroup(id, { builtin: id !== "custom_mix", include_interface: true });

    assert.equal(deriveGroupCapabilities(grp("pocket_carry"), []).has_imu, true);
    assert.equal(deriveGroupCapabilities(grp("pocket_carry"), []).grid_cols, 2);
    assert.equal(deriveGroupCapabilities(grp("wearables"), []).has_imu, true);
    assert.equal(deriveGroupCapabilities(grp("wearables"), []).grid_cols, 2);
    assert.equal(deriveGroupCapabilities(grp("wall_panels"), []).has_imu, false);
    assert.equal(deriveGroupCapabilities(grp("wall_panels"), []).grid_cols, 3);
    assert.equal(deriveGroupCapabilities(grp("wall_panels"), []).grid_rows, 3);

    for (const id of ["handhelds", "custom_mix"]) {
      assert.equal(deriveGroupCapabilities(grp(id), []).has_imu, undefined);
      assert.equal(deriveGroupCapabilities(grp(id), [imuMember]).has_imu, true);
      assert.equal(deriveGroupCapabilities(grp(id), [noImuMember]).has_imu, false);
      assert.equal(deriveGroupCapabilities(grp(id), [imuMember, noImuMember]).has_imu, undefined);
    }
    assert.equal(deriveGroupCapabilities(grp("handhelds"), [unknownMember]).has_imu, undefined);

    const { store: batchStore } = createHeadlessStore({
      system_devices: [
        deskDev({ has_imu: false, prefs: { games_items: DEFAULT_GAMES_ITEMS } }),
        pocketDev({ has_imu: true, prefs: { games_items: DEFAULT_GAMES_ITEMS } }),
      ],
    });
    const gamesCtrl = batchStore.groups
      .getBatchControls()
      .find((c) => c.pref_key === "games_items")!;

    assert.deepEqual(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).map((p) => p.token),
      ["blocks", "drop_four", "marbles", "archery", "bricks"],
    );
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

    batchStore.groups.setBatchTargetFilter("group:wall_panels");
    assert.deepEqual(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).map((p) => p.token),
      ["blocks", "drop_four", "bricks"],
    );

    batchStore.groups.setBatchTargetFilter("group:pocket_carry");
    assert.deepEqual(
      batchStore.groups.getEffectiveBatchPillStates(gamesCtrl).map((p) => p.token),
      ["marbles", "archery", "bricks"],
    );
  });

  it("wires 3-way glass_style across Display view, Group baselines, Batch controls, and capability gates", async () => {
    assert.equal(isCatalogItemSupported(DEVICE_PREF_SPECS_MAP.glass_style!, {}), true);
    assert.equal(isCatalogItemSupported(DEVICE_PREF_SPECS_MAP.do_not_disturb!, {}), true);

    const { store, wsLog } = createHeadlessStore({
      config: {
        device_slug: "desk_assistant",
        kind: "device",
        is_roaming: false,
        device_group: "wall_panels",
        glass_style: "auto",
      },
      device_prefs: [
        makePref("glass_style", "auto", {
          label: "Glass Style",
          group_tier: "display",
          options: ["auto", "clear", "dark"],
        }),
      ],
      system_devices: [
        deskDev({ prefs: { glass_style: "auto" } }),
        pocketDev({ prefs: { glass_style: "clear" } }),
      ],
    });
    store.applyRoute({ prefix: "/latter", path: "devices/sub_desk/display" });

    const displayHtml = flattenTemplate(renderDeviceDisplayView(store));
    assert.ok(displayHtml.includes("cfg-glass_style"));
    assert.ok(displayHtml.includes("Glass style"));
    assert.ok(displayHtml.includes("Auto adapts contrast over bright backdrops"));
    assert.ok(displayHtml.includes("Clear"));
    assert.ok(displayHtml.includes("Dark"));

    store.entity.stageDeviceSetting("glass_style", "dark", "cfg-glass_style", 60_000);
    await store.entity.flushDeviceBucket("sub_desk");
    assert.equal(wsLog.length, 1);
    assert.deepEqual((wsLog[0]?.payload as Record<string, unknown>)?.config, {
      glass_style: "dark",
    });

    const displayGroup = makeGroup("custom_display", {
      name: "Bright Areas",
      description: "Display group",
      builtin: false,
      include_display: true,
      device_config: { glass_style: "clear", accent_color: "steel_blue" },
    });
    store.openGroupIds.add("custom_display");
    const deskMember = store.state!.system_devices[0]!;
    const groupDrawerHtml = flattenTemplate(
      renderGroupBaselineDrawer(store, displayGroup, [deskMember], [deskMember]),
    );
    assert.ok(groupDrawerHtml.includes("Glass style"));
    assert.ok(groupDrawerHtml.includes("Glass style for Bright Areas"));

    const payloadWithDisplayGrp = structuredClone(store.state!);
    payloadWithDisplayGrp.device_groups = [displayGroup];
    payloadWithDisplayGrp.config.device_group = "custom_display";
    payloadWithDisplayGrp.config.glass_style = "clear";
    applyDevicePatchToPayload(payloadWithDisplayGrp, { glass_style: "dark" });
    assert.equal(payloadWithDisplayGrp.config.device_group, "custom");
    applyDevicePatchToPayload(payloadWithDisplayGrp, { device_group: "custom_display" });
    assert.equal(payloadWithDisplayGrp.config.glass_style, "clear");

    const glassBatchCtrl = store.groups
      .getBatchControls()
      .find((c) => c.pref_key === "glass_style")!;
    assert.equal(store.groups.getEffectiveBatchValue(glassBatchCtrl).mixed, true);
    store.groups.stageBatchSetting("glass_style", "dark");
    const effAfter = store.groups.getEffectiveBatchValue(glassBatchCtrl);
    assert.equal(effAfter.staged, true);
    assert.equal(effAfter.value, "dark");
    assert.equal(store.groups.previewBatchDetachmentCount(), 0);

    store.state!.device_groups = [...store.state!.device_groups, displayGroup];
    store.state!.system_devices = store.state!.system_devices.map((d) =>
      d.subentry_id === "sub_desk" ? { ...d, device_group: "custom_display" } : d,
    );
    assert.equal(store.groups.previewBatchDetachmentCount(), 1);
    store.batchDraft.clear();
    store.groups.stageBatchSetting("do_not_disturb", true);
    assert.equal(store.groups.previewBatchDetachmentCount(), 0);
  });

  it("renders wake-word weights, Active chip, custom cutoff sliders, and grouped Batch controls (D-096)", () => {
    const wwOpts = ["slightly_sensitive", "moderately_sensitive", "very_sensitive", "custom"];
    const { store } = createHeadlessStore({
      capabilities: { has_ble_beacon: true, is_roaming_device: true },
      system_devices: [
        deskDev({
          prefs: {
            wake_word_mode: "always_on",
            ww_sens_okay_nabu: "slightly_sensitive",
            ww_cutoff_okay_nabu: 230,
            ww_sens_hey_jarvis: "custom",
            ww_cutoff_hey_jarvis: 247,
            alert_volume: 70,
            screensaver_brightness: 0,
          },
        }),
        pocketDev({
          is_online: true,
          prefs: {
            wake_word_mode: "always_on",
            ww_sens_okay_nabu: "slightly_sensitive",
            ww_cutoff_okay_nabu: 230,
            ww_sens_hey_jarvis: "slightly_sensitive",
            ww_cutoff_hey_jarvis: 247,
            alert_volume: 70,
            screensaver_brightness: 0,
          },
        }),
      ],
      device_prefs: [
        makePref("wake_word_mode", "always_on", {
          label: "Wake word mode",
          section: "audio",
          options: ["always_on", "docked_only", "disabled"],
        }),
        makePref("ww_sens_okay_nabu", "custom", {
          label: "Okay Nabu sensitivity",
          section: "audio",
          options: wwOpts,
        }),
        makePref("ww_cutoff_okay_nabu", 235, {
          label: "Okay Nabu custom cutoff",
          section: "audio",
          min: 77,
          max: 254,
          step: 1,
        }),
        makePref("ww_sens_hey_jarvis", "slightly_sensitive", {
          label: "Hey Jarvis sensitivity",
          section: "audio",
          options: wwOpts,
        }),
        makePref("ww_cutoff_hey_jarvis", 251, {
          label: "Hey Jarvis custom cutoff",
          section: "audio",
          min: 77,
          max: 254,
          step: 1,
        }),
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

    const audioHtml = flattenWithDirectives(renderDeviceAudioView(store));
    assert.equal(audioHtml.split("chip-primary").length - 1, 2);
    assert.ok(audioHtml.includes("Slightly sensitive (0.851 · 217)"));
    assert.ok(audioHtml.includes("Slightly sensitive (0.969 · 247)"));
    assert.ok(audioHtml.includes("cfg-ww_cutoff_okay_nabu"));
    assert.ok(audioHtml.includes("235 (0.922)"));
    assert.equal(audioHtml.includes("cfg-ww_cutoff_hey_jarvis"), false);

    const customGroup = makeGroup("wall_panels", {
      name: "Wall & Desk Panels",
      description: "Stationary panels",
      device_config: { wake_word_mode: "always_on", tap_to_wake: "single_tap" },
    });
    store.openGroupIds.add("wall_panels");
    const allDevs = store.state!.system_devices;
    const drawerHtml = flattenWithDirectives(
      renderGroupBaselineDrawer(store, customGroup, allDevs, allDevs),
    );
    assert.ok(drawerHtml.includes("Power &amp; wake") || drawerHtml.includes("Power & wake"));
    assert.ok(drawerHtml.includes("Wake word mode"));
    assert.equal(drawerHtml.includes("Okay Nabu custom cutoff"), false);
    assert.equal(drawerHtml.includes("Hey Jarvis custom cutoff"), false);

    store.groups.stageBatchSetting("ww_sens_okay_nabu", "custom");
    store.groups.stageBatchSetting("ww_cutoff_okay_nabu", 235);
    assert.equal(store.batchDraft.get("ww_cutoff_okay_nabu"), 235);
    store.groups.stageBatchSetting("ww_sens_okay_nabu", "slightly_sensitive");
    assert.equal(store.batchDraft.has("ww_cutoff_okay_nabu"), false);
    store.groups.resetBatchDraft();

    const batchControls = store.groups.getBatchControls();
    store.batchCategoryFilter = "audio";
    const batchHtmlPreset = flattenWithDirectives(
      renderBatchControlsCard(store, store.state!.device_groups, allDevs, batchControls),
    );
    assert.ok(batchHtmlPreset.includes('<h3 class="subsection-title">Voice assistant</h3>'));
    assert.ok(batchHtmlPreset.includes('<h3 class="subsection-title">Wake word sensitivity</h3>'));
    assert.ok(
      batchHtmlPreset.includes('<h3 class="subsection-title">Sound &amp; playback</h3>') ||
        batchHtmlPreset.includes('<h3 class="subsection-title">Sound & playback</h3>'),
    );
    assert.equal(batchHtmlPreset.includes("Okay Nabu custom cutoff"), false);
    assert.ok(batchHtmlPreset.includes("Hey Jarvis custom cutoff"));
    assert.ok(batchHtmlPreset.includes("247 (0.969)"));

    store.groups.stageBatchSetting("ww_sens_okay_nabu", "custom");
    const batchHtmlStaged = flattenWithDirectives(
      renderBatchControlsCard(store, store.state!.device_groups, allDevs, batchControls),
    );
    assert.ok(batchHtmlStaged.includes("Okay Nabu custom cutoff"));
    assert.ok(batchHtmlStaged.includes("230 (0.902)"));

    store.batchCategoryFilter = "display";
    const batchHtmlDisplay = flattenWithDirectives(
      renderBatchControlsCard(store, store.state!.device_groups, allDevs, batchControls),
    );
    assert.ok(batchHtmlDisplay.includes("Auto dims proportionally from active brightness"));
    assert.ok(batchHtmlDisplay.includes("aria-valuetext=Auto"));
    assert.equal(batchHtmlDisplay.includes("aria-valuetext=0%"), false);
  });

  it("gates round-only tools_items pills in BatchController via SystemDeviceEntry.is_round", () => {
    const sqDev = deskDev({
      device_slug: "desk_sq",
      is_round: false,
      prefs: { tools_items: "flashlight" },
    });
    const rdDev = pocketDev({
      device_slug: "pocket_rd",
      title: "Pocket",
      is_online: true,
      is_round: true,
      prefs: { tools_items: "stopwatch,flashlight" },
    });
    const { store } = createHeadlessStore({ system_devices: [sqDev] });
    store.batchTargetFilter = "all";

    const sqCtrl = store.groups.getBatchControls().find((c) => c.pref_key === "tools_items")!;
    const sqPills = store.groups.getEffectiveBatchPillStates(sqCtrl);
    assert.equal(sqPills.some((p) => p.token === "stopwatch"), false);
    assert.equal(sqPills.some((p) => p.token === "flashlight"), true);

    store.state = { ...store.state!, system_devices: [sqDev, rdDev] };
    const mixedCtrl = store.groups.getBatchControls().find((c) => c.pref_key === "tools_items")!;
    const mixedPills = store.groups.getEffectiveBatchPillStates(mixedCtrl);
    assert.equal(mixedPills.some((p) => p.token === "stopwatch"), true);
  });

  it("disables write controls in read-only RBAC sessions across Group Baseline, Assignments, and System Groups", () => {
    const { store } = createHeadlessStore({
      session: {
        role: "guest",
        permissions: ["system.read"],
        sites: [{ id: "primary", name: "Primary", is_default: true }],
        active_site_id: "primary",
      },
    });
    assert.equal(store.can("groups.write"), false);
    assert.equal(store.can("devices.write"), false);

    store.openGroupIds.add("wall_panels");
    const grp = makeGroup("wall_panels", {
      name: "Wall & Desk Panels",
      include_display: true,
      include_interface: true,
      device_config: {
        accent_color: "custom",
        screensaver_style: "photo_frame",
        screensaver_brightness: 25,
      },
    });
    const drawerHtml = flattenWithDirectives(
      renderGroupBaselineDrawer(store, grp, [], store.state?.system_devices || []),
    );
    assert.ok(drawerHtml.includes("grp-wall_panels-wallpaper-pool"));
    assert.ok(flattenWithDirectives(renderSystemGroupsView(store)).includes("btn-open-create-group"));
    const assignHtml = flattenWithDirectives(
      renderOverviewAssignmentsCard(store, {
        curDevEntry: store.state?.system_devices?.[0],
        isBleOnly: false,
      }),
    );
    assert.ok(assignHtml.includes("cfg-device_group"));
  });

  it("BatchController.applyBatchDraft flushes pending saves and sends atomic single-call apply_batch_device_setting with per_device_patches", async () => {
    const devA = deskDev({
      subentry_id: "sub-a",
      device_slug: "dev_a",
      title: "Dev A",
      device_config_rev: 10,
      is_current: true,
      prefs: { area_categories: "scene" },
    });
    const devB = deskDev({
      subentry_id: "sub-b",
      device_slug: "dev_b",
      title: "Dev B",
      device_config_rev: 20,
      is_current: false,
      prefs: { area_categories: "light" },
    });
    const { store } = createHeadlessStore({
      subentry_id: "sub-a",
      device_config_rev: 10,
      system_devices: [devA, devB],
    });

    const calls: Array<Record<string, unknown>> = [];
    let flushCalled = 0;
    const origFlush = store.entity.flushAllPendingSettings.bind(store.entity);
    store.entity.flushAllPendingSettings = async () => {
      flushCalled += 1;
      return origFlush();
    };

    const hass: HomeAssistant = {
      states: {},
      connection: { subscribeMessage: async () => () => {} },
      callWS: async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
        calls.push({ ...msg });
        if (msg.command === "apply_batch_device_setting") {
          return {
            ...structuredClone(store.state!),
            subentry_id: "sub-a",
            device_config_rev: 11,
            system_devices: [
              { ...devA, device_config_rev: 11 },
              { ...devB, device_config_rev: 21 },
            ],
          } as T;
        }
        return structuredClone(store.state!) as T;
      },
    };

    store.setHass(hass);
    store.batchTargetFilter = "all";
    const pillCtrl = store.groups
      .getBatchControls()
      .find((c) => c.pref_key === "area_categories")!;
    store.groups.stageBatchSetting("screen_brightness", 75);
    store.groups.stageBatchPillToggle(pillCtrl, "climate", true);

    await store.groups.applyBatchDraft();

    assert.equal(flushCalled, 1);
    assert.equal(calls.length, 1);
    assert.equal(calls[0]?.command, "apply_batch_device_setting");
    assert.deepEqual(calls[0]?.payload, {
      target: "all",
      config: { screen_brightness: 75 },
      per_device_patches: {
        "sub-a": { area_categories: "scene,climate" },
        "sub-b": { area_categories: "light,climate" },
      },
      expected_config_rev: 3,
    });
    assert.equal(store.getKnownDeviceConfigRev("sub-a"), 11);
    assert.equal(store.getKnownDeviceConfigRev("sub-b"), 21);
    store.hostDisconnected();
  });

  it("derives Batch Controls on the client from dev.prefs and renders per-slot timer_slots[] countdowns", () => {
    const { store } = createHeadlessStore({
      system_devices: [
        deskDev({ prefs: { do_not_disturb: false, auto_brightness_mode: "ambient_light" } }),
        pocketDev({ prefs: { do_not_disturb: true, auto_brightness_mode: "time_schedule" } }),
      ],
      live: {
        area_presence_grid: [],
        timer_slots: [
          {
            slot: 1,
            label: "Pasta",
            running: true,
            ends_at: new Date(Date.now() + 95_000).toISOString(),
            remaining_sec: 95,
          },
          { slot: 2, label: "", running: false, paused: true, remaining_sec: 45 },
        ],
      },
    });

    const dndCtrl = store.groups.getBatchControls().find((c) => c.pref_key === "do_not_disturb");
    assert.ok(dndCtrl);
    assert.equal(store.groups.getEffectiveBatchValue(dndCtrl).mixed, true);

    const timersHtml = flattenWithDirectives(
      renderOverviewTimersAlarmsCard(store, { isBleOnly: false, isOffline: false }),
    );
    assert.match(timersHtml, /Pasta/);
    assert.match(timersHtml, /Timer 2/);
    store.hostDisconnected();
  });
});
