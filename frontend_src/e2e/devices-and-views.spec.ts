/**
 * Playwright E2E tests for Devices table & per-Device views (`D-071`–`D-077`):
 * - `Devices` list row click, Ctrl-click `_blank`, keyboard `Tab`/`Enter`, & `Discovered` ignore/restore
 * - `Device -> Overview` (`Status` tiles, `Do not disturb` sleep-safe vs offline disabled quick actions)
 * - `Device -> Display` (`Ambient Light` live status, `Photo Frame` picker filtering `dynamic_preset`)
 * - `Device -> Interface` (24-item App Dock live switch sync, lazy `latter-studio-mdi.js` 7,447-icon load,
 *   `hw_jpeg` Cameras modal gate, Broadcast speakers subset, Single-App Mode, & `focusSafe` live-push safety)
 * - `Device -> Audio`, `Device -> Power` (`Bedtime mode`), & `Device -> Tools` (`device_telemetry` live metrics)
 */

import { expect, test } from "@playwright/test";
import { mountStudio } from "./studio-harness.js";

test.describe("Devices List & Per-Device Views E2E", () => {
  test("supports row click, Ctrl-click new tab, keyboard Enter, and Discovered ignore/restore", async ({
    page,
  }) => {
    const ctrl = await mountStudio(page, { path: "/latter" });
    await expect(page.locator("#unified-page-title")).toContainText("Managed Devices");

    const deskRow = page.locator("table.data-table tbody tr", { hasText: "Desk Assistant" });
    await expect(deskRow).toContainText("Wall & Desk Panels");

    // Ctrl-click on row opens `_blank` without leaving Managed devices
    await deskRow.locator("td").nth(1).click({ modifiers: ["Control"] });
    const popups = await page.evaluate(
      () => (window as unknown as { __openedPopups: Array<{ url: string }> }).__openedPopups,
    );
    expect(popups[0]?.url).toBe("/latter/devices/sub_desk");
    await expect(page.locator("#view-select_device_prompt")).toBeVisible();

    // Plain row click on non-link cell opens Device -> Overview and updates URL via pushState
    await deskRow.locator("td").nth(2).click();
    await expect(page.locator("#view-dashboard")).toBeVisible();
    expect(new URL(page.url()).pathname).toBe("/latter/devices/sub_desk/overview");
    await expect(page.locator("#view-dashboard > #card-device-status")).toBeVisible();
    await expect(page.locator("#card-device-status #btn-open-in-ha")).toContainText("ESPHome device");
    await expect(page.locator("#card-device-status #btn-overview-download-backup")).toContainText(
      "Download backup",
    );
    await expect(page.locator("#view-dashboard .columns > .column").first().locator("#card-device-quick-actions")).toBeVisible();
    await expect(
      page
        .locator("#card-device-quick-actions")
        .getByRole("slider", { name: "Built-in speaker volume" }),
    ).toBeEnabled();
    await expect(page.locator("#card-device-quick-actions")).toContainText(
      "Controls this Device's built-in speaker (voice replies and local playback).",
    );
    await expect(page.locator("#view-dashboard .columns > .column").nth(1).locator("#card-device-assignments")).toBeVisible();
    await expect(page.locator("#view-dashboard .columns > .column").nth(1).locator("#card-device-timers-alarms")).toBeVisible();

    // Return to Managed via sidebar back link and navigate via keyboard Enter on link
    await page.locator("#nav-scope-device .nav-back-btn").click();
    await expect(page.locator("#view-select_device_prompt")).toBeVisible();
    const pocketLink = page
      .locator("table.data-table tbody tr", { hasText: "Pocket Assistant" })
      .locator("a");
    await pocketLink.focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("#view-dashboard")).toBeVisible();
    await expect(page.locator("#unified-page-title")).toContainText("Pocket Assistant");

    // Sleeping battery Pocket Assistant renders `.offline-banner`, disables live Quick action tiles,
    // yet keeps sleep-safe `Do not disturb` switch ENABLED!
    await expect(page.locator(".offline-banner")).toBeVisible();
    const qaButtons = page.locator("#card-device-quick-actions .quick-action-btn");
    await expect(qaButtons.first()).toBeDisabled();
    const dndSwitch = page
      .locator("#card-device-quick-actions")
      .getByRole("switch", { name: "Do not disturb" });
    await expect(dndSwitch).toBeEnabled();

    // Discovered devices: Ignore and Restore unbound Latter hardware
    await page.locator("#nav-scope-device .nav-back-btn").click();
    await page.locator("a[data-view='discovered_devices']").click();
    await expect(page.locator("#view-discovered_devices")).toBeVisible();
    await expect(page.locator("#card-discovered-latter")).toContainText("Entryway Panel");
    await page.locator("#card-discovered-latter").getByRole("button", { name: "Ignore" }).click();
    expect(ctrl.wsCalls.some((m) => m.command === "ignore_discovered_device")).toBe(true);
    await page.locator("#card-discovered-latter summary").click();
    await page.locator("#card-discovered-latter").getByRole("button", { name: "Restore" }).click();
    expect(ctrl.wsCalls.some((m) => m.command === "unignore_discovered_device")).toBe(true);
  });

  test("renders Display Ambient Light status, filters dynamic_preset in Photo Frame picker, and hides Never rows", async ({
    page,
  }) => {
    const ctrl = await mountStudio(page, { path: "/latter/devices/sub_desk/display" });

    // D-075 Ambient Light subtitle + contextual Bright/Dark brightness slider labels & descriptions
    const brtCard = page.locator("#card-brightness");
    await expect(brtCard).toContainText("Harbor Studio");
    await expect(brtCard).toContainText("18.5 lx (64% ambient) → 70% screen");
    await expect(brtCard).toContainText("Scales smoothly between Dark brightness and Bright brightness");
    await expect(brtCard).toContainText("Bright brightness");
    await expect(brtCard).toContainText("Dark brightness");
    await expect(brtCard).toContainText("Reached at or above 45 lx (100% ambient) in Harbor Studio.");
    await expect(brtCard).toContainText("Held at or below 0.8 lx (0% ambient) in Harbor Studio.");

    // Wallpaper Photo Picker includes `Day & Night Sky`; Screensaver Photo Frame picker excludes it
    await page.locator("#btn-choose-wallpaper").click();
    const pickerModal = page.locator("#latter-photo-picker-modal");
    await expect(pickerModal).toBeVisible();
    await expect(pickerModal).toContainText("Day & Night Sky");
    await pickerModal.getByRole("button", { name: "Cancel" }).click();

    await page.locator("#btn-choose-ss-photos").click();
    await expect(pickerModal).toBeVisible();
    await page.locator("#btn-picker-mode-photos").click();
    await expect(pickerModal).not.toContainText("Day & Night Sky");
    await expect(pickerModal).toContainText("Harbor Sunset");
    await pickerModal.getByRole("button", { name: "Cancel" }).click();

    // Glass style 3-way selector (`auto` | `clear` | `dark`) stages `save_device_config`
    const glassSelect = page.locator("#cfg-glass_style");
    await expect(glassSelect).toBeVisible();
    await expect(glassSelect).toHaveValue("auto");
    await glassSelect.selectOption("dark");
    await expect(glassSelect).toHaveValue("dark");

    // Switching `screensaver_style` to "clock_face" reveals "Match App Dock clock face" + inline Configure modal trigger
    await page.locator("#cfg-screensaver_style").selectOption("clock_face");
    const ssClockFaceSelect = page.locator("#cfg-screensaver_clock_face");
    await expect(ssClockFaceSelect).toBeVisible();
    await expect(ssClockFaceSelect.locator('option[value="match_clock_face"]')).toHaveText(
      "Match App Dock clock face",
    );
    const ssClockCfgBtn = page.locator("#btn-configure-screensaver-clock-face");
    await expect(ssClockCfgBtn).toBeVisible();
    await ssClockCfgBtn.click();
    const clockModal = page.locator("#latter-app-config-modal");
    await expect(clockModal).toBeVisible();
    await expect(page.locator("#cfg-modal-clock_face")).toBeVisible();
    await clockModal.getByRole("button", { name: "Done" }).click();
    await expect(clockModal).toBeHidden();
    await ssClockFaceSelect.selectOption("minimal_digital");
    await expect(ssClockCfgBtn).toHaveCount(0);

    // Switching `screensaver_mode` to "never" hides Photo Frame section & style select
    await page.locator("#cfg-screensaver_mode").selectOption("never");
    await expect(page.locator("#screensaver-photo-frame-section")).toHaveCount(0);
    await expect
      .poll(() => ctrl.wsCalls.some((m) => m.command === "save_device_config"))
      .toBe(true);
  });

  test("syncs Interface App Dock switches, lazy-loads 7,447 MDI icons, gates hw_jpeg Cameras, and protects focusSafe inputs", async ({
    page,
  }) => {
    const ctrl = await mountStudio(page, { path: "/latter/devices/sub_desk/interface" });

    // 1. App Dock & Hidden from dock switch sync (real Chromium DOM property sync from retired lit.test.ts)
    const hiddenContainer = page.locator("#dock-hidden-native-apps");
    await expect(hiddenContainer.locator('input[type="checkbox"]')).toHaveCount(4);
    await hiddenContainer.locator('input[type="checkbox"]').first().click();
    await expect(hiddenContainer.locator('input[type="checkbox"]')).toHaveCount(3);
    const remainingUnchecked = await hiddenContainer
      .locator('input[type="checkbox"]')
      .evaluateAll((els) => els.every((el) => !(el as HTMLInputElement).checked));
    expect(remainingUnchecked).toBe(true);

    // 2. P4 Desk Assistant (`hw_jpeg: true`) renders `#cfg-modal-camera_doorbell_popup` inside Cameras modal
    await expect(page.locator("#card-app-dock")).toContainText("Grid • Uncropped • 3 cameras");
    await page
      .locator("#dock-shortcuts-container")
      .getByRole("button", { name: "Configure Cameras" })
      .click();
    const appModal = page.locator("#latter-app-config-modal");
    await expect(appModal).toBeVisible();
    await expect(page.locator("#cfg-modal-camera_doorbell_popup")).toBeVisible();
    await appModal.getByRole("button", { name: "Done" }).click();

    // 3. Configure Games filters by `has_imu` (`sub_desk` has_imu=false -> 3 games: Blocks/Drop Four/Bricks)
    await expect(page.locator("#card-app-dock")).toContainText("3 games enabled");
    await page
      .locator("#dock-shortcuts-container")
      .getByRole("button", { name: "Configure Games" })
      .click();
    const gamesPills = page.locator("#games-items-pills");
    await expect(gamesPills).toBeVisible();
    await expect(gamesPills).toContainText("Blocks");
    await expect(gamesPills).toContainText("Drop Four");
    await expect(gamesPills).toContainText("Bricks");
    await expect(gamesPills).not.toContainText("Marbles");
    await expect(gamesPills).not.toContainText("Snake");
    await expect(gamesPills).not.toContainText("Archery");
    await expect(gamesPills).not.toContainText("Chomp");
    await appModal.getByRole("button", { name: "Done" }).click();

    // 4. Configure Home hub per-Device Broadcast speakers subset pills
    await page
      .locator("#dock-shortcuts-container")
      .getByRole("button", { name: "Configure Home hub" })
      .click();
    await expect(page.locator("#broadcast-speakers-pills")).toBeVisible();
    await page
      .locator("#broadcast-speakers-pills button", { hasText: "Studio Monitors" })
      .click();
    await appModal.getByRole("button", { name: "Done" }).click();

    // 4. Open Add Shortcut modal -> triggers real dynamic `import("./latter-studio-mdi.js?v=...")`
    //    and protects `#shortcut-label-input` via `focusSafe()` during live WebSocket pushes!
    await page.locator("#btn-add-dock-item").click();
    const scModal = page.locator("#latter-shortcut-modal");
    await expect(scModal).toBeVisible();

    const iconSearch = page.locator("#shortcut-icon-input");
    await iconSearch.fill("telescope");
    await expect(scModal.locator(".mdi-picker-btn[title='mdi:telescope']")).toBeVisible();

    const labelInput = page.locator("#shortcut-label-input");
    await labelInput.focus();
    await labelInput.fill("Night Sky ");
    // Push a live state update from hub while `#shortcut-label-input` is focused!
    await ctrl.pushLiveState("sub_desk");
    await expect(labelInput).toHaveValue("Night Sky ");
    await scModal.getByRole("button", { name: "Cancel" }).click();

    // 5. S3 Pocket Assistant (`hw_jpeg: false`) omits `#cfg-camera_doorbell_popup` and supports Single-App Configure
    await mountStudio(page, {
      path: "/latter/devices/sub_pocket/interface",
      customizeHub: (hub) => {
        hub.devices["sub_pocket"]!.config.home_screen_enabled = false;
        hub.devices["sub_pocket"]!.config.start_screen = "cameras";
      },
    });
    await expect(page.locator("#card-app-dock")).toHaveCount(0);
    await page.locator("#btn-configure-start-screen").click();
    await expect(page.locator("#latter-app-config-modal")).toBeVisible();
    await expect(page.locator("#cfg-modal-camera_default_view")).toBeVisible();
    await expect(page.locator("#cfg-modal-camera_doorbell_popup")).toHaveCount(0);
  });

  test("renders Audio, Power Bedtime mode, and System Developer & telemetry live metrics", async ({
    page,
  }) => {
    const ctrl = await mountStudio(page, { path: "/latter/devices/sub_desk/audio" });
    // Stationary Desk Assistant (`ble_beacon_enabled: false`) hides roaming Voice Follows Me row
    await expect(page.locator("#cfg-sync_device_area")).toHaveCount(0);
    await expect(page.locator("#cfg-area_handoff")).toBeVisible();
    await expect(
      page.locator("#card-device-sound").getByRole("slider", { name: "Built-in speaker volume" }),
    ).toBeEnabled();

    // Navigate to Power -> Bedtime mode card + Do not disturb & notifications card
    await page.locator("#nav-btn-power").click();
    await expect(page.locator("#card-dnd-notifications")).toBeVisible();
    await expect(page.locator("#card-bedtime-mode")).toBeVisible();
    await expect(
      page.locator("#card-bedtime-mode").getByRole("slider", { name: "Bedtime brightness" }),
    ).toBeVisible();

    // Navigate to System -> expand Developer & telemetry drawer and verify live `device_telemetry` rows
    await page.locator("a[data-view='system']").click();
    await expect(page.locator("#diag-core-rev")).toHaveText("2026112402");
    const devDrawer = page.locator("#card-device-diagnostics details.sub-collapsible");
    await devDrawer.locator("summary").click();
    await expect(devDrawer).toContainText("212 / 168 / 128 KB");
    await expect(devDrawer).toContainText("24,576 KB");
    await expect(devDrawer).toContainText("POWERON");

    await page.locator("#dev-telemetry-profiler").click();
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "device_action" &&
          (m.payload as Record<string, unknown>)?.action === "set_profiler_on",
      ),
    ).toBe(true);

    await page.locator("#btn-refresh-telemetry").click();
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "device_action" &&
          (m.payload as Record<string, unknown>)?.action === "request_telemetry",
      ),
    ).toBe(true);

    // Outdated firmware renders warning banner & badge on Device Overview and Tools
    await mountStudio(page, {
      path: "/latter/devices/sub_desk/overview",
      customizeHub: (hub) => {
        hub.devices["sub_desk"]!.live.core_rev = "2026112202";
        hub.devices["sub_desk"]!.live.firmware_outdated = true;
      },
    });
    await expect(page.locator("#device-firmware-outdated-banner")).toBeVisible();
    await expect(page.locator("#device-firmware-outdated-banner")).toContainText(
      "Firmware update required",
    );
    await expect(page.locator("#st-status-chip")).toContainText("Firmware update required");
    await page.locator("a[data-view='system']").click();
    await expect(page.locator("#device-firmware-outdated-banner")).toBeVisible();
    await expect(page.locator("#diag-core-rev")).toHaveText("2026112202");
    await expect(page.locator("#diag-firmware-outdated-badge")).toContainText(
      "Firmware update required",
    );
  });

  test("manages dynamic 0-6 alarms, wake-word Active badge & custom cutoff, and 3-state PIN inheritance", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    // 1. Dynamic 0-6 alarms drawer in Device -> Overview
    const ctrl = await mountStudio(page, { path: "/latter/devices/sub_desk/overview" });
    const alarmsDrawer = page.locator("#overview-alarms-drawer");
    await alarmsDrawer.locator("summary").click();
    await expect(page.locator("#overview-alarms-chip")).toContainText("All off");

    await page.locator("#btn-add-alarm").click();
    const alarm3Time = page.locator("#cfg-alarm_3_time");
    await expect(alarm3Time).toBeVisible();
    await alarm3Time.fill("09:45");
    await alarm3Time.dispatchEvent("change");
    await page.locator("#cfg-alarm_3_enabled").click();
    await expect(page.locator("#overview-alarms-chip")).toContainText("1 enabled");
    await expect
      .poll(() =>
        ctrl.wsCalls.some(
          (m) =>
            m.command === "save_device_config" &&
            typeof ((m.payload as Record<string, unknown>)?.config as Record<string, unknown>)
              ?.alarms_summary === "string" &&
            String(
              ((m.payload as Record<string, unknown>)?.config as Record<string, unknown>)
                ?.alarms_summary,
            ).includes("09:45"),
        ),
      )
      .toBe(true);

    // Delete all 3 alarms -> drops cleanly to 0 alarms empty state
    for (let i = 0; i < 3; i += 1) {
      await alarmsDrawer.getByRole("button", { name: "Delete alarm" }).first().click();
    }
    await expect(alarmsDrawer).toContainText("No alarms configured.");
    await expect(page.locator("#overview-alarms-chip")).toContainText("All off");

    // 2. Wake-word `Active` badge + `Custom` cutoff slider gating in Device -> Audio
    await page.locator("a[data-view='audio_voice']").click();
    await expect(page.locator("#view-audio_voice")).toBeVisible();
    await page.locator("#view-audio_voice details.sub-collapsible > summary").click();
    const okayNabuRow = page.locator(".settings-row", { hasText: "Okay Nabu sensitivity" });
    await expect(okayNabuRow.locator(".chip-primary")).toHaveText("Active");
    await expect(page.locator("#cfg-ww_cutoff_okay_nabu")).toHaveCount(0);

    await page.locator("#cfg-ww_sens_okay_nabu").selectOption("custom");
    await expect(page.locator("#cfg-ww_cutoff_okay_nabu")).toBeVisible();
    await page.locator("#cfg-ww_sens_okay_nabu").selectOption("slightly_sensitive");
    await expect(page.locator("#cfg-ww_cutoff_okay_nabu")).toHaveCount(0);

    // 3. 3-state PIN inheritance (`Device PIN override` -> `Using System PIN` -> `Not set`)
    await page.locator("a[data-view='system']").click();
    await expect(page.locator("#dev-security-pin-status")).toHaveText("Device PIN override");
    await expect(page.locator("#dev-security-pin-status")).toHaveClass(/chip-success/);

    await page.getByRole("button", { name: "Clear PIN" }).click();
    const confirmModal = page.locator("#latter-confirm-modal");
    await expect(confirmModal).toBeVisible();
    await expect(confirmModal).toContainText("fall back to the System security PIN");
    await page.locator("#btn-confirm-modal-accept").click();
    await expect(confirmModal).toBeHidden();

    await expect(page.locator("#dev-security-pin-status")).toHaveText("Using System PIN");
    await expect(page.locator("#btn-manage-system-pin")).toBeVisible();
    await page.locator("#btn-manage-system-pin").click();
    await expect(page.locator("#view-system_tools")).toBeVisible();
    await expect(page.locator("#card-perimeter-security")).toBeVisible();

    // Clear System PIN -> Device falls through to `Not set` + `#dev-pin-missing-alert`
    await page.locator("#card-perimeter-security").getByRole("button", { name: "Clear PIN" }).click();
    await page.locator("#btn-confirm-modal-accept").click();
    await page.locator("#tab-scope-device").click();
    await page
      .locator("table.data-table tbody tr", { hasText: "Desk Assistant" })
      .locator("a")
      .click();
    await page.locator("a[data-view='system']").click();
    await expect(page.locator("#dev-security-pin-status")).toHaveText("Not set");
    await expect(page.locator("#dev-pin-missing-alert")).toBeVisible();
    expect(pageErrors).toEqual([]);
  });

  test("preserves sub-tab in sidebar Device switcher (Q3), confirms Restart (Q11), and handles BLE-tag (H17) & speakerless display (H9) capability matrices", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    // 1. Sidebar sibling Device switcher preserves active sub-tab (`display` -> `display`) and falls back to `overview` for BLE tags (`Q3`)
    const ctrl = await mountStudio(page, { path: "/latter/devices/sub_desk/display" });
    const switcher = page.locator("#nav-device-switcher");
    await expect(switcher).toBeVisible();
    await expect(switcher).toHaveValue("sub_desk");

    await switcher.selectOption("sub_pocket");
    await expect(page.locator("#view-display")).toBeVisible();
    expect(new URL(page.url()).pathname).toBe("/latter/devices/sub_pocket/display");

    await switcher.selectOption("sub_phone_alex");
    await expect(page.locator("#view-dashboard")).toBeVisible();
    expect(new URL(page.url()).pathname).toBe("/latter/devices/sub_phone_alex/overview");
    await expect(page.locator("#view-dashboard > #card-device-status")).toBeVisible();
    await expect(page.locator("#card-device-status #btn-open-in-ha")).toContainText("Device page");
    await expect(page.locator("#card-device-status #btn-overview-download-backup")).toContainText(
      "Download backup",
    );
    await expect(page.locator("#view-dashboard .columns > .column").first().locator("#card-device-assignments")).toBeVisible();
    await expect(page.locator("#view-dashboard .columns > .column").nth(1).locator("#card-ble-nearby-proxies")).toBeVisible();
    await expect(page.locator("#card-ble-nearby-proxies")).toContainText(
      "No BLE proxies are currently hearing this Device.",
    );

    // 2. BLE-only tracker (`ble_tag`) hides Display/Interface/Audio/Power tabs and renders BLE-tag Reset/Remove copy (`H17`)
    await expect(page.locator("#nav-scope-device a[data-view='display']")).toHaveCount(0);
    await expect(page.locator("#nav-scope-device a[data-view='interface']")).toHaveCount(0);
    await expect(page.locator("#nav-scope-device a[data-view='audio_voice']")).toHaveCount(0);
    await expect(page.locator("#nav-scope-device a[data-view='power']")).toHaveCount(0);
    await page.locator("#nav-scope-device a[data-view='system']").click();
    await expect(page.locator("#view-system")).toContainText(
      "Removes this BLE tag from Latter and stops Area tracking.",
    );

    await page.locator("#view-system").getByRole("button", { name: "Reset" }).click();
    const resetModal = page.locator("#latter-reset-modal");
    await expect(resetModal).toBeVisible();
    await expect(resetModal).toContainText(
      "Resets this BLE tag's Area tracking settings to defaults while keeping its Bluetooth address.",
    );
    await expect(page.locator("#latter-reset-device-settings")).toHaveCount(0);
    await resetModal.getByRole("button", { name: "Cancel" }).click();

    await page.locator("#view-system").getByRole("button", { name: "Remove" }).click();
    const confirmModal = page.locator("#latter-confirm-modal");
    await expect(confirmModal).toBeVisible();
    await expect(confirmModal).toContainText(
      'Removes "Alex\'s Phone" from Latter and stops tracking its Area presence.',
    );
    await confirmModal.getByRole("button", { name: "Cancel" }).click();

    // 3. Restart Device requires confirmation before sending `device_action: restart` (`Q11`)
    await switcher.selectOption("sub_desk");
    await page.locator("#nav-scope-device a[data-view='dashboard']").click();
    await page.locator("#btn-restart-device").click();
    await expect(confirmModal).toBeVisible();
    await expect(confirmModal).toContainText("Restart Desk Assistant?");
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "device_action" &&
          (m.payload as Record<string, unknown>)?.action === "restart",
      ),
    ).toBe(false);
    await page.locator("#btn-confirm-modal-accept").click();
    await expect(confirmModal).toBeHidden();
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "device_action" &&
          (m.payload as Record<string, unknown>)?.action === "restart",
      ),
    ).toBe(true);

    // 4. Speaker-equipped vs speakerless display (`H9`): speaker-equipped omits empty option; speakerless offers Active Area speaker (automatic)
    await page.locator("#nav-scope-device a[data-view='audio_voice']").click();
    const speakerOpts = await page
      .locator("#cfg-default_speaker option")
      .evaluateAll((els) => els.map((o) => ({ value: (o as HTMLOptionElement).value, text: o.textContent?.trim() || "" })));
    expect(speakerOpts.some((o) => o.value === "" || o.text === "None")).toBe(false);

    await mountStudio(page, {
      path: "/latter/devices/sub_desk/audio",
      customizeHub: (hub) => {
        hub.devices["sub_desk"]!.speakerless = true;
        hub.devices["sub_desk"]!.config.default_speaker = "";
        hub.devices["sub_desk"]!.live.local_speaker = "";
      },
    });
    const speakerlessOpts = await page
      .locator("#cfg-default_speaker option")
      .evaluateAll((els) => els.map((o) => ({ value: (o as HTMLOptionElement).value, text: o.textContent?.trim() || "" })));
    expect(speakerlessOpts[0]?.value).toBe("");
    expect(speakerlessOpts[0]?.text).toContain("Active Area speaker (automatic)");
    await expect(
      page.locator("#card-device-sound").getByRole("slider", { name: "Built-in speaker volume" }),
    ).toHaveCount(0);
    expect(pageErrors).toEqual([]);
  });
});
