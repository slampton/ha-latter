/**
 * Playwright E2E tests for System views (`D-072`–`D-076`):
 * - `System -> Overview` layout (full-width `Status` bar above `Occupied Areas` & `Roaming Devices` columns), `Sleeping` vs
 *   `Away` vs unexpected `Offline` vs `<= 20%` discharging `Low battery` health badges
 * - `System -> BLE & Area presence` (`D-075` Area-Aware `Ambient Light` & 7-day Recorder
 *   auto-calibration, occupancy fusion controls, Walk-Around BLE calibration handoff)
 * - `System -> Shared entities` (`D-074` Broadcast speakers & phrases, native `<select>`,
 *   `D-073` Camera options modal) & `System -> Photos` (`D-072` pagination, crop, XHR upload, import)
 */

import { expect, test } from "@playwright/test";
import { PHOTO_LIBRARY_PAGE_SIZE } from "../src/constants.js";
import { expectZeroAxeViolations, mountStudio } from "./studio-harness.js";

test.describe("System Overview, Presence, Shared Entities & Photos E2E", () => {
  test("renders System -> Overview (full-width Status bar + Occupied Areas & Roaming Devices columns) and distinguishes Sleeping, Away, Offline & Low battery", async ({
    page,
  }) => {
    // 1. Default hub has Wrist Assist at 16% discharging -> warns "1 low battery" while Pocket Assistant (Sleeping) & Alex's Phone (Away) stay non-offline
    await mountStudio(page, { path: "/latter/system/overview" });

    const topStatus = page.locator("#card-system-status");
    const col1Occupied = page.locator(".columns > .column").nth(0).locator("#card-occupied-areas");
    const col2Roaming = page.locator(".columns > .column").nth(1).locator("#card-roaming-devices");
    await expect(topStatus).toBeVisible();
    await expect(col1Occupied).toBeVisible();
    await expect(col2Roaming).toBeVisible();
    await expect(page.locator("#card-system-capabilities")).toHaveCount(0);

    await expect(page.locator("#sys-status-chip")).toContainText("1 low battery");
    await expect(page.locator("#sys-tile-devices .status-tile-meta")).toContainText(
      "1 low battery • 1 sleeping • 1 away",
    );
    // D-003 Q12: System release tile shows "Not checked yet" before a manual firmware update check
    await expect(topStatus).toContainText("Not checked yet");

    // Column 1 Occupied Areas shows Harbor Studio as a uniform expandable row (no BLE/floor/lux config clutter)
    const studioRow = col1Occupied.locator("#overview-area-harbor_studio");
    await expect(studioRow).toBeVisible();
    await expect(studioRow.locator("summary")).toContainText("Harbor Studio");
    await expect(col1Occupied).not.toContainText("BLE proxy");
    await expect(col1Occupied).not.toContainText("Ambient light");
    await studioRow.locator("summary").click();
    await expect(studioRow).toContainText("Sam");
    await expect(studioRow).toContainText("Desk Assistant");
    await expect(studioRow).toContainText("1 active sensor");

    // Column 2 Roaming Devices shows home/total ratio and expands per-Device for details + Open Device
    await expect(col2Roaming).toContainText("2 / 3 home");
    const pocketRow = col2Roaming.locator("#overview-roaming-sub_pocket");
    await expect(pocketRow).toBeVisible();
    await expect(pocketRow.locator("summary")).toContainText("Pocket Assistant");
    await expect(pocketRow.locator("summary")).toContainText("Kitchen • Sleeping");
    await pocketRow.locator("summary").click();
    await expect(pocketRow).toContainText("Open Device");

    // 2. When Wrist Assist is charging (16% charging), system reports "Healthy" (chip-success)
    await mountStudio(page, {
      path: "/latter/system/overview",
      customizeHub: (hub) => {
        hub.devices["sub_wrist"]!.entry.is_charging = true;
        hub.devices["sub_wrist"]!.entry.is_usb_connected = true;
      },
    });
    await expect(page.locator("#sys-status-chip")).toContainText("Healthy");
    await expect(page.locator("#sys-status-chip")).toHaveClass(/chip-success/);

    // 3. Unexpected hardware disconnect on Desk Assistant flags "1 offline" warning
    await mountStudio(page, {
      path: "/latter/system/overview",
      customizeHub: (hub) => {
        hub.devices["sub_wrist"]!.entry.battery_level = 85;
        hub.devices["sub_desk"]!.entry.is_online = false;
        hub.devices["sub_desk"]!.entry.status_code = "offline";
        hub.devices["sub_desk"]!.entry.status_label = "Offline";
      },
    });
    await expect(page.locator("#sys-status-chip")).toContainText("1 offline");
    await expect(page.locator("#sys-status-chip")).toHaveClass(/chip-warning/);
  });

  test("manages D-075 Area-Aware Ambient Light, 7-day Recorder auto-calibration, occupancy mode & BLE handoff", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    const ctrl = await mountStudio(page, { path: "/latter/system/presence" });

    const studioBox = page.locator("#area-box-harbor_studio");
    await expect(studioBox).toBeVisible();
    await expect(studioBox).toContainText("18.5 lx (64%)");

    // Open Occupancy & ambient light settings drawer while mode is `weighted` to test range slider + curve readout
    await expect(studioBox.locator("details.sub-collapsible > summary")).toHaveText(
      "Occupancy & ambient light settings",
    );
    await studioBox.locator("details.sub-collapsible > summary").click();
    await expect(studioBox).toContainText("Ambient light range");
    await expect(studioBox).toContainText("50% midpoint at 6.5 lx");
    const threshSlider = studioBox.locator("#fusion-threshold-harbor_studio");
    await threshSlider.fill("65");
    await threshSlider.dispatchEvent("input");
    await threshSlider.dispatchEvent("change");
    await expect(
      studioBox.locator(".settings-row", { hasText: "Occupied at" }).locator(".kv-value"),
    ).toHaveText("65%");

    // Change occupancy fusion mode on Harbor Studio -> sends `set_area_fusion` (including `sensor_only`)
    const modeSelect = studioBox.locator('select[aria-label*="Harbor Studio"]').first();
    await modeSelect.selectOption("ble_and_sensor");
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "set_area_fusion" &&
          (m.payload as Record<string, unknown>)?.area_id === "harbor_studio" &&
          (m.payload as Record<string, unknown>)?.mode === "ble_and_sensor",
      ),
    ).toBe(true);
    await modeSelect.selectOption("sensor_only");
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "set_area_fusion" &&
          (m.payload as Record<string, unknown>)?.area_id === "harbor_studio" &&
          (m.payload as Record<string, unknown>)?.mode === "sensor_only",
      ),
    ).toBe(true);

    // D-094: Ambient light sensor picker offers `average` and cross-Area `Other Areas & System` optgroup
    const luxSelect = studioBox.locator('select[aria-label="Ambient light sensor for Harbor Studio"]');
    await expect(luxSelect.locator('option[value="average"]')).toHaveText("Average all in Area (2 sensors)");
    await expect(luxSelect.locator('optgroup[label="In this Area"]')).toHaveCount(1);
    await expect(luxSelect.locator('optgroup[label="Other Areas & System"]')).toHaveCount(1);
    await luxSelect.selectOption("sensor.patio_outdoor_lux");
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "set_area_illuminance" &&
          (m.payload as Record<string, unknown>)?.area_id === "harbor_studio" &&
          (m.payload as Record<string, unknown>)?.entity_id === "sensor.patio_outdoor_lux",
      ),
    ).toBe(true);
    await expect(studioBox).toContainText("480 lx (64%)");
    await luxSelect.selectOption("average");
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "set_area_illuminance" &&
          (m.payload as Record<string, unknown>)?.area_id === "harbor_studio" &&
          (m.payload as Record<string, unknown>)?.entity_id === "average",
      ),
    ).toBe(true);

    // Test D-075 Ambient Light bounds + 7-day calibration
    const darkInput = studioBox.locator('input.lux-number-input').nth(0);
    const brightInput = studioBox.locator('input.lux-number-input').nth(1);
    await expect(darkInput).toHaveValue("0.8");
    await expect(brightInput).toHaveValue("45");

    // Guard: dark_lux >= bright_lux shows error toast and reverts input
    await darkInput.fill("60");
    await darkInput.dispatchEvent("change");
    await expect(page.locator(".toast.error")).toBeVisible();
    await expect(darkInput).toHaveValue("0.8");
    await page.locator(".toast.error button").click();

    // Per-Area 7-day Recorder auto-calibration updates bounds (0.6 / 52.4)
    await studioBox.getByRole("button", { name: "Auto-calibrate" }).click();
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "calibrate_area_illuminance" &&
          (m.payload as Record<string, unknown>)?.area_id === "harbor_studio",
      ),
    ).toBe(true);
    await expect(darkInput).toHaveValue("0.6");
    await expect(brightInput).toHaveValue("52.4");

    // Header 1-click "Auto-calibrate lux" calibrates all Areas
    await page.locator("#card-area-presence .card-header-actions button").click();
    expect(
      ctrl.wsCalls.some(
        (m) =>
          m.command === "calibrate_area_illuminance" &&
          !(m.payload as Record<string, unknown>)?.area_id,
      ),
    ).toBe(true);

    // Clicking "Calibrate" on Harbor Studio highlights `#ble-calibrate-target-box.handoff-active`
    await studioBox.getByRole("button", { name: "Calibrate", exact: true }).click();
    await expect(page.locator("#ble-calibrate-target-box")).toHaveClass(/handoff-active/);
    await expect(page.locator("#ble-calibrate-area-select")).toHaveValue("harbor_studio");
    expect(pageErrors).toEqual([]);
  });

  test("supports D-094 Display -> Configure ambient light handoff, clear sensor/lux-only Overview Areas, and BLE-less adaptive presence", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    // 1. Device -> Display -> Brightness "Configure ambient light" jumps directly to #area-box-harbor_studio with drawer open
    await mountStudio(page, { path: "/latter/devices/sub_desk/display" });
    await expect(page.locator("#card-brightness")).toContainText(
      "Harbor Studio · 18.5 lx (64% ambient) → 70% screen · Harbor Studio Illuminance",
    );
    const cfgLuxBtn = page.locator("#btn-configure-ambient-light");
    await expect(cfgLuxBtn).toBeVisible();
    await expect(cfgLuxBtn).toHaveText("Configure ambient light");
    await cfgLuxBtn.click();

    const studioBox = page.locator("#area-box-harbor_studio");
    await expect(studioBox).toBeVisible();
    await expect(studioBox).toHaveClass(/handoff-active/);
    await expect(studioBox.locator("details.sub-collapsible")).toHaveAttribute("open", "");

    // 2. BLE-less System with clear default-mode sensor-only Area + lux-only Area + uninstrumented Area
    await mountStudio(page, {
      path: "/latter/system/overview",
      customizeHub: (hub) => {
        hub.bleProxyCount = 0;
        hub.deviceOrder = ["sub_desk"];
        hub.devices["sub_desk"]!.entry.ble_tracked = false;
        hub.devices["sub_desk"]!.entry.has_ble = false;
        hub.bleSignatures = [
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
            area_id: "conservatory",
            area_name: "Conservatory",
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
        ];
        hub.areaPresence = [
          {
            area_id: "hallway",
            area_name: "Hallway",
            has_ble_proxy: false,
            is_occupied: false,
            confidence_pct: 0,
            available_sensors: ["binary_sensor.hallway_pir"],
            fusion_mode: "sensor_only",
            fusion_sensors: [],
            fusion_sensor_choices: [
              { entity_id: "binary_sensor.hallway_pir", name: "Hallway PIR", state: "off" },
            ],
          },
          {
            area_id: "conservatory",
            area_name: "Conservatory",
            has_ble_proxy: false,
            is_occupied: false,
            illuminance_entity: "auto",
            illuminance_resolved_entity: "sensor.conservatory_lux",
            illuminance_resolved_name: "Conservatory Lux",
            illuminance_lux_display: "240",
            illuminance_unit: "lx",
            illuminance_ambient_pct: 82,
            illuminance_dark_lux: 1,
            illuminance_bright_lux: 400,
            illuminance_sensor_choices: [
              {
                entity_id: "sensor.conservatory_lux",
                name: "Conservatory Lux",
                lux: 240,
                lux_display: "240",
                unit: "lx",
                available: true,
                area_id: "conservatory",
                area_name: "Conservatory",
              },
            ],
          },
        ];
        hub.illuminanceSensors = [
          {
            entity_id: "sensor.conservatory_lux",
            name: "Conservatory Lux",
            lux: 240,
            lux_display: "240",
            unit: "lx",
            available: true,
            area_id: "conservatory",
            area_name: "Conservatory",
          },
        ];
      },
    });

    // Overview keeps Occupied Areas uncluttered: clear Areas live inside the collapsed Clear Areas drawer with zero config nags
    const occupiedCard = page.locator("#card-occupied-areas");
    await expect(occupiedCard).toContainText("All Areas are clear.");
    await expect(occupiedCard).not.toContainText("No BLE proxy");
    await expect(occupiedCard).not.toContainText("Ambient light");
    const clearDrawer = occupiedCard.locator("#overview-clear-areas-drawer");
    await expect(clearDrawer).toBeVisible();
    await expect(clearDrawer).not.toHaveAttribute("open", "");
    await clearDrawer.locator("summary").click();
    await expect(clearDrawer).toContainText("Hallway");
    await expect(clearDrawer).toContainText("Conservatory");

    // Navigate to System -> Areas & presence via Column 1 Area presence tile (`D-075`)
    await page.locator("#sys-tile-areas").click();
    const conservatoryBox = page.locator("#area-box-conservatory");
    await expect(conservatoryBox).toBeVisible();
    await expect(conservatoryBox).toContainText("Ambient light sensor only");
    await expect(conservatoryBox).toContainText("240 lx (82%)");
    await expect(conservatoryBox).not.toContainText("No BLE proxy");
    await expect(conservatoryBox).not.toContainText("Presence mode");

    // Uninstrumented Storage Area is tucked inside the collapsed #other-areas-presence-drawer
    const otherDrawer = page.locator("#other-areas-presence-drawer");
    await expect(otherDrawer).toBeVisible();
    await expect(otherDrawer).not.toHaveAttribute("open", "");
    await expect(otherDrawer).toContainText("Other Areas without sensors or proxies (1)");
    await otherDrawer.locator("summary").first().click();
    await expect(otherDrawer.locator("#area-box-storage")).toBeVisible();
    expect(pageErrors).toEqual([]);
  });

  test("configures D-074 Broadcast speakers & phrases and D-073 Camera options modal in Shared entities", async ({
    page,
  }) => {
    const ctrl = await mountStudio(page, {
      path: "/latter/system/shared",
      customizeHub: (hub) => {
        // Populate >10 speakers & cameras in catalog via default + verify native <select> (never combobox)
        hub.systemConfig.broadcast_speakers = [
          "media_player.kitchen_speaker",
          "media_player.studio_monitors",
        ];
      },
    });

    const speakerDomain = page.locator("#hub-domain-broadcast_speakers");
    const phraseDomain = page.locator("#hub-domain-broadcast_phrases");
    const camerasList = page.locator("#cameras-list");

    // Q10: Voice broadcasts is a dedicated card in Column 1 on Shared entities
    const voiceBroadcastsCard = page
      .locator(".columns > .column")
      .nth(0)
      .locator("#card-voice-broadcasts");
    await expect(voiceBroadcastsCard).toBeVisible();
    await expect(voiceBroadcastsCard).toContainText("Voice broadcasts");
    await expect(voiceBroadcastsCard.locator("#hub-domain-broadcast_speakers")).toBeVisible();
    await expect(voiceBroadcastsCard.locator("#hub-domain-broadcast_phrases")).toBeVisible();

    await expect(speakerDomain).toContainText("Kitchen");
    await expect(phraseDomain.locator("input[type='text']").first()).toHaveValue("Dinner is ready");
    await expect(page.locator("#view-shared_entities input[role='combobox']")).toHaveCount(0);
    await expect(speakerDomain.locator("select").first()).toBeVisible();
    await expect(camerasList.locator("select").first()).toBeVisible();

    // Declarative camera capability chips (`RTSP`, `MJPEG`, `Snapshot`, `Doorbell`, `Label: Courtyard`)
    await expect(camerasList).toContainText("RTSP");
    await expect(camerasList).toContainText("MJPEG");
    await expect(camerasList).toContainText("Snapshot");
    await expect(camerasList).toContainText("Doorbell");
    await expect(camerasList).toContainText("Label: Courtyard");

    // Open Camera Options modal for Courtyard (`camera.courtyard`, index 1), edit label + bind Front Entry Lock
    await camerasList.getByRole("button", { name: "Configure" }).nth(1).click();
    const camModal = page.locator("#latter-camera-config-modal");
    await expect(camModal).toBeVisible();
    await expect(camModal.locator(".dialog-text")).toHaveText(
      "Courtyard Wide Channel (camera.courtyard)",
    );
    await expect(page.locator("#cam-cfg-label")).toHaveAttribute(
      "placeholder",
      "Courtyard Wide Channel",
    );
    await expect(page.locator("#cam-cfg-label")).toHaveValue("Courtyard");

    await page.locator("#cam-cfg-label").fill("Courtyard Gate");
    await page.locator("#cam-cfg-unlock").selectOption("lock.front_entry");
    await page.locator("#cam-cfg-save").click();
    await expect(camModal).toBeHidden();

    await expect
      .poll(() =>
        ctrl.wsCalls.some(
          (m) =>
            m.command === "save_system_config" &&
            Boolean(
              (
                ((m.payload as Record<string, unknown>)?.config as Record<string, unknown>)
                  ?.camera_configs as Record<string, { label?: string; unlock_entity?: string }>
              )?.["camera.courtyard"]?.unlock_entity === "lock.front_entry",
            ),
        ),
      )
      .toBe(true);
    await expect(camerasList).toContainText("Label: Courtyard Gate");
  });

  test("renders D-072 Photo library pagination, crop editor, multipart XHR upload, and HA Media import", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    const ctrl = await mountStudio(page, {
      path: "/latter/system/photos",
      customizeHub: (hub) => {
        for (let i = 0; i < PHOTO_LIBRARY_PAGE_SIZE; i += 1) {
          hub.photos.push({
            id: `photo:extra_${i}`,
            name: `Gallery Shot ${i + 1}`,
            kind: "uploaded",
            source_kind: "upload",
            deletable: true,
            thumb_url: "http://studio.local/thumb/extra.png",
            collections: [],
          });
        }
      },
    });

    await expect(page.locator(".photo-tile")).toHaveCount(PHOTO_LIBRARY_PAGE_SIZE);
    await expect(page.locator("#btn-photos-next-page")).toBeVisible();

    // Uncategorized excludes built-in defaults (Day & Night Sky has collections: []) and counts strictly user photos
    const uncatBtn = page.locator("[data-collection-filter='__uncategorized__']");
    await expect(uncatBtn).toContainText(`(${PHOTO_LIBRARY_PAGE_SIZE})`);
    await uncatBtn.click();
    await expect(page.locator(".photo-tile[data-photo-id='preset:day_night_sky']")).toHaveCount(0);
    await expect(page.locator(".photo-tile[data-photo-id='photo:extra_0']")).toHaveCount(1);

    // Filter to Coastal collection -> shows Forest Mountains + Harbor Sunset
    await page.locator("[data-collection-filter='col_coastal']").click();
    await expect(page.locator(".photo-tile")).toHaveCount(2);

    // Click Harbor Sunset -> opens Photo Editor & Crop modal, drags zoom slider, resets crop, and saves cleanly
    await page.locator(".photo-tile-thumb-btn").nth(1).click();
    const editModal = page.locator("#latter-photo-edit-modal");
    await expect(editModal).toBeVisible();
    await expect(page.locator("#latter-edit-crop-canvas")).toBeVisible();
    const editZoom = editModal.locator("#edit-crop-zoom");
    await editZoom.fill("2.1");
    await editZoom.dispatchEvent("input");
    await editZoom.dispatchEvent("change");
    await expect(editModal.locator(".crop-zoom-control .kv-value")).toHaveText("2.10×");
    await editModal.locator("#btn-edit-reset-crop").click();
    await expect(editModal.locator(".crop-zoom-control .kv-value")).toHaveText("1.00×");
    await editModal.getByRole("button", { name: "Save" }).click();
    expect(ctrl.wsCalls.some((m) => m.command === "update_photo_metadata")).toBe(true);

    // Open Upload modal, stage 5 files, zoom/frame each, remove the 4th, select others, and upload 4 via Bearer XHR
    await page.getByRole("button", { name: "Upload photos" }).click();
    const uploadModal = page.locator("#latter-photo-upload-modal");
    await expect(uploadModal).toBeVisible();
    const pngBuf = Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
      "base64",
    );
    await uploadModal.locator("input[type='file']").setInputFiles([
      { name: "bay_sunrise.png", mimeType: "image/png", buffer: pngBuf },
      { name: "harbor_dusk.png", mimeType: "image/png", buffer: pngBuf },
      { name: "cypress_trail.png", mimeType: "image/png", buffer: pngBuf },
      { name: "foggy_pier.png", mimeType: "image/png", buffer: pngBuf },
      { name: "golden_bluff.png", mimeType: "image/png", buffer: pngBuf },
    ]);
    await expect(page.locator("#latter-upload-crop-canvas")).toBeVisible();
    await expect(uploadModal.locator(".crop-filmstrip-item")).toHaveCount(5);
    await expect(uploadModal.locator("#btn-upload-submit-all")).toContainText("Upload all (5)");

    // Zoom & recenter each of the 5 staged photos (regression: live zoom readout must never clobber Lit markers)
    const uploadZoom = uploadModal.locator("#upload-crop-zoom");
    const zoomSteps = ["1.35", "1.6", "1.85", "2.1", "1.5"];
    for (let i = 0; i < 5; i += 1) {
      await uploadModal.locator(".crop-filmstrip-btn").nth(i).click();
      await uploadZoom.fill(zoomSteps[i]!);
      await uploadZoom.dispatchEvent("input");
      await uploadZoom.dispatchEvent("change");
    }
    await expect(uploadModal.locator("#upload-photo-name")).toHaveValue("golden bluff");

    // Delete the 4th staged photo (`foggy pier`, index 3) -> disappears immediately, count drops to 4, selection keeps working
    await uploadModal.locator(".crop-filmstrip-remove").nth(3).click();
    await expect(uploadModal.locator(".crop-filmstrip-item")).toHaveCount(4);
    await expect(uploadModal.locator("#btn-upload-submit-all")).toContainText("Upload all (4)");
    await expect(uploadModal.locator("#upload-photo-name")).toHaveValue("golden bluff");
    await expect(uploadModal.locator(".crop-zoom-control .kv-value")).toHaveText("1.50×");

    // Remaining photos remain selectable for further editing with their saved zoom preserved
    await uploadModal.locator(".crop-filmstrip-btn").nth(1).click();
    await expect(uploadModal.locator("#upload-photo-name")).toHaveValue("harbor dusk");
    await expect(uploadModal.locator(".crop-zoom-control .kv-value")).toHaveText("1.60×");

    await uploadModal.locator("#btn-upload-submit-all").click();
    await expect(uploadModal).toBeHidden();
    expect(ctrl.uploadedForms).toHaveLength(4);
    expect(ctrl.uploadedForms[0]?.authHeader).toBe("Bearer e2e-admin-bearer-token");

    // Open Import from Media modal, navigate into CoastalTrips, select all, and import
    await page.getByRole("button", { name: "Import from Media" }).click();
    const importModal = page.locator("#latter-media-import-modal");
    await expect(importModal).toBeVisible();
    await importModal.getByRole("button", { name: /CoastalTrips/ }).click();
    await page.locator("#btn-media-select-all").click();
    await page.locator("#btn-media-new-col-from-folder").click();
    await page.locator("#btn-media-import-confirm").click();
    await expect(importModal).toBeHidden();
    expect(ctrl.wsCalls.some((m) => m.command === "import_media_photos")).toBe(true);
    expect(pageErrors).toEqual([]);
  });

  test("manages #card-area-pinned controls and surfaces BLE calibration quiet-signal notice", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    const ctrl = await mountStudio(page, {
      path: "/latter/system/shared",
      customizeHub: (hub) => {
        hub.devices["sub_pocket"]!.entry.ble_packets_seen = 0;
        hub.devices["sub_pocket"]!.entry.ble_survey_rows = [];
        hub.devices["sub_phone_alex"]!.entry.ble_transmitter_state = "Transmitting";
        hub.devices["sub_phone_alex"]!.entry.ble_transmitter_low_power = true;
        hub.devices["sub_phone_alex"]!.entry.ble_packets_seen = 0;
        hub.devices["sub_phone_alex"]!.entry.ble_survey_rows = [];
        hub.devices["sub_wrist"]!.entry.ble_packets_seen = 14;
        hub.devices["sub_wrist"]!.entry.ble_survey_rows = [
          {
            area_id: "kitchen",
            area_name: "Kitchen",
            scanner_name: "Kitchen Proxy",
            scanner_source: "esp_kitchen",
            raw_rssi: -58,
            offset_db: 0,
            effective_rssi: -58,
            distance_m: 1.5,
            is_winner: true,
            is_fresh: true,
            age_seconds: 1,
            packet_count: 14,
          },
        ];
      },
    });

    // 1. `#card-area-pinned` add, reorder, and delete Area pinned entities
    const areaPinnedCard = page.locator("#card-area-pinned");
    await expect(areaPinnedCard).toBeVisible();
    await page.locator("#sys-area-pinned-select").selectOption("harbor_studio");
    await page.locator("#sys-area-pinned-add").selectOption("scene.evening_focus");
    await page.locator("#btn-area-pinned-add").click();
    await page.locator("#sys-area-pinned-add").selectOption("climate.main_zone");
    await page.locator("#btn-area-pinned-add").click();

    const pinnedList = page.locator("#sys-area-pinned-list");
    await expect(pinnedList.locator(".sortable-row")).toHaveCount(2);
    await expect(pinnedList.locator(".sortable-row").first()).toContainText("Evening Focus");

    // Move first pinned entity down -> Main Zone becomes first
    await pinnedList
      .locator(".sortable-row")
      .first()
      .getByRole("button", { name: /Move .* down/ })
      .click();
    await expect(pinnedList.locator(".sortable-row").first()).toContainText("Main Zone");

    await expect
      .poll(() =>
        ctrl.wsCalls.some(
          (m) =>
            m.command === "save_system_config" &&
            Array.isArray(
              (
                ((m.payload as Record<string, unknown>)?.config as Record<string, unknown>)
                  ?.area_pinned_entities as Record<string, unknown> | undefined
              )?.harbor_studio,
            ),
        ),
      )
      .toBe(true);

    // 2. BLE calibration quiet-signal notice (`resolveBleCalibrationQuietNotice`)
    await page.locator("a[data-view='area_tracking']").click();
    const blePicker = page.locator("#ble-survey-device-picker");
    await expect(blePicker).toBeVisible();
    const signalAlert = page.locator("#ble-calibration-signal-alert");

    // Active stream surfaces warning notices for Sleeping & Low-power companion
    await blePicker.selectOption("sub_pocket");
    await expect(signalAlert).toHaveClass(/alert-warning/);
    await expect(signalAlert).toContainText("sleeping");

    await blePicker.selectOption("sub_phone_alex");
    await expect(signalAlert).toHaveClass(/alert-warning/);
    await expect(signalAlert).toContainText("raise transmit power");

    // Pausing live stream switches to non-warning paused notice; resuming + selecting active tag clears warning
    await page.locator("#btn-toggle-ble-stream").click();
    await expect(signalAlert).not.toHaveClass(/alert-warning/);
    await expect(signalAlert).toContainText("paused");

    await page.locator("#btn-toggle-ble-stream").click();
    await blePicker.selectOption("sub_wrist");
    await expect(signalAlert).not.toHaveClass(/alert-warning/);
    await expect(signalAlert).toContainText("Live BLE signal active");

    // Selected Carried Device persists across page reloads instead of resetting to the first BLE device
    await page.reload();
    await page.locator("latter-studio #studio-root:not(.is-loading)").waitFor({ state: "visible" });
    await expect(page.locator("#ble-survey-device-picker")).toHaveValue("sub_wrist");
    expect(pageErrors).toEqual([]);
  });

  test("operates cleanly as a 0-display standalone BLE hub (D-060) with zero axe-core violations", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await mountStudio(page, {
      path: "/latter/devices",
      customizeHub: (hub) => {
        hub.deviceOrder = [];
        hub.devices = {};
        hub.bleProxyCount = 2;
      },
    });

    // Managed Devices landing shows zero-device CTAs to Discovered Devices and Areas & presence
    await expect(page.locator("#view-select_device_prompt")).toBeVisible();
    await expect(
      page.locator("#view-select_device_prompt").getByRole("button", { name: "View discovered Devices" }),
    ).toBeVisible();
    await expect(
      page.locator("#view-select_device_prompt").getByRole("button", { name: "Configure Area presence" }),
    ).toBeVisible();
    await expectZeroAxeViolations(page, "0-display standalone BLE hub :: Managed Devices");

    // System -> Overview and System -> Areas & presence both work with 0 displays
    await page.locator("#tab-scope-system").click();
    await expect(page.locator("#view-system_overview")).toBeVisible();
    await expect(page.locator("#sys-status-chip")).toContainText("No Devices");
    await expectZeroAxeViolations(page, "0-display standalone BLE hub :: System Overview");

    await page.locator("a[data-view='area_tracking']").click();
    await expect(page.locator("#view-area_tracking")).toBeVisible();
    await expect(page.locator("#area-box-harbor_studio")).toBeVisible();
    await expectZeroAxeViolations(page, "0-display standalone BLE hub :: Areas & presence");
    expect(pageErrors).toEqual([]);
  });
});
