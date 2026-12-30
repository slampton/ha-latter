/**
 * Focused unit tests: BatchController, Group Baseline Drawer & capability gates.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { buildOrderedPillItems } from "../../src/components/dialogs/app-config.js";
import { DEVICE_PREF_SPECS_MAP, GAMES_ITEMS_CATALOG } from "../../src/constants.js";
import { nothing } from "../../src/lib/lit.js";
import { DEFAULT_GAMES_ITEMS } from "../../src/protocol-schema.js";
import { applyDevicePatchToPayload, isCatalogItemSupported } from "../../src/state/group-overlay.js";
import type { DeviceGroup, SharedControlItem, SystemDeviceEntry } from "../../src/types.js";
import { renderDeviceAudioView } from "../../src/views/device-audio-view.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import { renderBatchControlsCard } from "../../src/views/groups/batch-controls.js";
import { deriveGroupCapabilities, renderGroupBaselineDrawer } from "../../src/views/groups/group-baseline-drawer.js";
import { createHeadlessStore, flattenWithDirectives } from "./test-harness.js";

describe("BatchController, Group Baseline Drawer & capability gates", () => {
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

});
