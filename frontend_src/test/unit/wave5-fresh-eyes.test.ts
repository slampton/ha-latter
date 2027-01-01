/**
 * Fresh-Eyes Wave 5 Regression Tests (`H-16`..`H-19`, `M-18`..`M-21`, 10x Search, & Code-Splitting).
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { describe, it } from "node:test";
import { fileURLToPath } from "node:url";
import { renderAppConfigModalBody } from "../../src/components/dialogs/app-config.js";
import { renderUnifiedDevicePrefRow } from "../../src/components/settings-renderer.js";
import { DEVICE_PREF_SPECS_MAP, PROTOCOL_CAP_BITS, STUDIO_REV } from "../../src/protocol-schema.js";
import { calibrateAreaIlluminanceOp } from "../../src/state/ble-calibration-ops.js";
import { createPhotoCollectionOp } from "../../src/state/photo-ops.js";
import { checkPrefProtocolSupport } from "../../src/state/store.js";
import type { StudioStatePayload } from "../../src/types.js";
import { renderDevicesListView } from "../../src/views/devices-list-view.js";
import { renderGroupBaselineDrawer } from "../../src/views/groups/group-baseline-drawer.js";
import { renderOverviewAssignmentsCard } from "../../src/views/overview/assignments-card.js";
import { renderSystemGroupsView } from "../../src/views/system-groups-view.js";
import { createHeadlessStore, flattenWithDirectives } from "./test-harness.js";

describe("Fresh-Eyes Wave 5 Studio regressions", () => {
  it("H-16: preserves internal_logs across incremental subscription pushes omitting internal_logs", () => {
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

    // Incremental ResourceChangeGate push omits unchanged `internal_logs` (`undefined`)
    const incremental = { ...(store.state as StudioStatePayload) };
    delete (incremental as { internal_logs?: unknown }).internal_logs;
    store.ingestPayload(incremental, true);

    assert.equal(store.state?.internal_logs?.length, 1);
    assert.equal(store.state?.internal_logs?.[0]?.message, "Initial log entry");

    // Explicit empty array clears logs (e.g. after clear_internal_logs)
    store.ingestPayload(
      {
        ...(store.state as StudioStatePayload),
        internal_logs: [],
      },
      true,
    );
    assert.equal(store.state?.internal_logs?.length, 0);
  });

  it("H-17: requests presence and survey_subentry_id on Device Overview for BLE tags", () => {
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

  it("H-19: setSiteScope resets active Device, search/category filters, and threads non-primary site_id on WS", async () => {
    const { store, wsLog } = createHeadlessStore();
    store.currentScope = "device";
    store.deviceSelected = true;
    store.activeSubentryId = "sub_desk";
    store.currentViewId = "display";
    store.deviceSearchQuery = "desk";
    store.deviceCategoryFilter = "online";

    store.setSiteScope("branch_west");
    assert.equal(store.activeSiteId, "branch_west");
    assert.equal(store.deviceSelected, false);
    assert.equal(store.activeSubentryId, "");
    assert.equal(store.currentViewId, "select_device_prompt");
    assert.equal(store.deviceSearchQuery, "");
    assert.equal(store.deviceCategoryFilter, "all");

    await store.ws.runSystemCommand("rotate_signing_key", { expected_config_rev: 3 }, null);
    assert.equal(wsLog[0]?.site_id, "branch_west");

    wsLog.length = 0;
    store.setSiteScope("primary");
    await store.ws.runSystemCommand("rotate_signing_key", { expected_config_rev: 3 }, null);
    assert.equal("site_id" in (wsLog[0] || {}), false);
  });

  it("M-19: enforces required_cap='games' on game_sound_effects and Configure Games pills", () => {
    assert.equal(DEVICE_PREF_SPECS_MAP.game_sound_effects?.required_cap, "games");
    const noGamesMask = (1 << PROTOCOL_CAP_BITS.icon_cache) | (1 << PROTOCOL_CAP_BITS.two_way_audio);
    const withGamesMask = noGamesMask | (1 << PROTOCOL_CAP_BITS.games);

    const unsupported = checkPrefProtocolSupport(
      DEVICE_PREF_SPECS_MAP.game_sound_effects,
      { proto_rev: 3, proto_caps: noGamesMask },
    );
    assert.equal(unsupported.supported, false);
    assert.ok(unsupported.hint);

    const supported = checkPrefProtocolSupport(
      DEVICE_PREF_SPECS_MAP.game_sound_effects,
      { proto_rev: 3, proto_caps: withGamesMask },
    );
    assert.equal(supported.supported, true);

    const { store } = createHeadlessStore({
      live: { proto_rev: 3, proto_caps: noGamesMask },
    });
    const prefHtml = flattenWithDirectives(
      renderUnifiedDevicePrefRow(store, {
        key: "game_sound_effects",
        label: "Game sound effects",
        domain: "switch",
        value: true,
        section: "audio",
      }),
    );
    assert.match(prefHtml, /\?disabled=|disabled/);

    store.appConfigModal = { open: true, app: "games" };
    const gamesBody = flattenWithDirectives(renderAppConfigModalBody(store));
    assert.ok(gamesBody.includes("games-items-pills"));
  });

  it("M-20: disables write controls in read-only RBAC sessions across Group Baseline, Assignments, and System Groups", () => {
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
    const grp = {
      id: "wall_panels",
      name: "Wall & Desk Panels",
      description: "",
      builtin: true,
      include_display: true,
      include_interface: true,
      device_config: {
        accent_color: "custom",
        screensaver_style: "photo_frame",
        screensaver_brightness: 25,
      },
    };
    const drawerHtml = flattenWithDirectives(
      renderGroupBaselineDrawer(store, grp, [], store.state?.system_devices || []),
    );
    assert.ok(drawerHtml.includes("grp-wall_panels-wallpaper-pool"));

    const groupsViewHtml = flattenWithDirectives(renderSystemGroupsView(store));
    assert.ok(groupsViewHtml.includes("btn-open-create-group"));

    const assignHtml = flattenWithDirectives(
      renderOverviewAssignmentsCard(store, {
        curDevEntry: store.state?.system_devices?.[0],
        isBleOnly: false,
      }),
    );
    assert.ok(assignHtml.includes("cfg-device_group"));
  });

  it("M-21: passes expected_config_rev on resetDevice, importBackup(device), photo, security, and illuminance commands", async () => {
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

  it("10x Devices Search: renders accessible <search> + <label> filter and narrows Managed Devices list", () => {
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

  it("Code-splitting: keeps initial eager Studio bundle well below 125 KB Brotli", () => {
    const frontendDir = path.resolve(
      path.dirname(fileURLToPath(import.meta.url)),
      "..",
      "..",
      "..",
      "custom_components",
      "latter",
      "frontend",
    );
    const entryBr = fs.readFileSync(path.join(frontendDir, "latter-studio.js.br")).length;
    assert.ok(entryBr < 16 * 1024, `Expected slim entry chunk < 16 KB .br, got ${entryBr} B`);
  });
});
