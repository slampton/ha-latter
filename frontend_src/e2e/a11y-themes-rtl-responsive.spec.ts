/**
 * WCAG 2.2 AA Accessibility (`@axe-core/playwright`), Light & Dark HA Themes,
 * Desktop (`1440×900`) & Mobile (`360×800`) Responsive Viewports, and LTR / RTL (`dir="rtl"`)
 * Zero-Overflow Verification Suite.
 */

import { expect, test, type Page } from "@playwright/test";
import {
  expectZeroAxeViolations,
  expectZeroHorizontalOverflow,
  mountStudio,
} from "./studio-harness.js";

type AuditRoute = { label: string; path: string; openDrawers?: boolean };

const SYSTEM_ROUTES: ReadonlyArray<AuditRoute> = [
  { label: "Managed devices", path: "/latter/devices" },
  { label: "Discovered devices", path: "/latter/devices/discovered" },
  { label: "System -> Overview", path: "/latter/system/overview" },
  { label: "System -> Shared entities", path: "/latter/system/shared" },
  { label: "System -> Photos", path: "/latter/system/photos" },
  { label: "System -> Media & remotes", path: "/latter/system/remotes" },
  { label: "System -> Device groups", path: "/latter/system/groups", openDrawers: true },
  { label: "System -> Areas & presence", path: "/latter/system/presence", openDrawers: true },
  { label: "System -> Tools", path: "/latter/system/tools", openDrawers: true },
];

const DEVICE_ROUTES: ReadonlyArray<AuditRoute> = [
  { label: "Device -> Overview", path: "/latter/devices/sub_desk/overview", openDrawers: true },
  { label: "Device -> Overview (Sleeping)", path: "/latter/devices/sub_pocket/overview" },
  { label: "Device -> Display", path: "/latter/devices/sub_desk/display" },
  { label: "Device -> Interface", path: "/latter/devices/sub_desk/interface" },
  { label: "Device -> Audio", path: "/latter/devices/sub_desk/audio" },
  { label: "Device -> Power", path: "/latter/devices/sub_desk/power" },
  { label: "Device -> Presence", path: "/latter/devices/sub_pocket/presence" },
  { label: "Device -> System", path: "/latter/devices/sub_desk/system", openDrawers: true },
  { label: "Device -> System (Using System PIN)", path: "/latter/devices/sub_pocket/system", openDrawers: true },
];

async function mountAndAuditRoutes(
  page: Page,
  darkMode: boolean,
  themeLabel: string,
  routes: ReadonlyArray<AuditRoute>,
): Promise<void> {
  await mountStudio(page, {
    path: "/latter/devices",
    darkMode,
    customizeHub: (hub) => {
      hub.systemConfig.area_pinned_entities = {
        harbor_studio: ["scene.evening_focus", "climate.main_zone"],
      };
      // >= 2 custom colors on Shared entities to verify unique descId (`C4`) under axe-core
      hub.systemConfig.custom_colors = [
        { name: "Ocean Teal", hex: "#0088AA" },
        { name: "Warm Amber", hex: "#D97706" },
      ];
      hub.devices["sub_desk"]!.config.ww_sens_okay_nabu = "Custom";
      hub.devices["sub_desk"]!.config.pinned_items = [
        {
          kind: "route",
          target: "weather:moon",
          action: "",
          label: "Moon Sky",
          icon: "mdi:weather-night",
          confirm: false,
          badge_style: "inverted",
          accent: "gold",
          page: 0,
          col: 0,
          row: 0,
        },
      ];
      hub.devices["sub_pocket"]!.config.has_device_security_pin = false;
      hub.issues = [
        {
          kind: "outdated_firmware",
          severity: "warning",
          subentry_id: "sub_desk",
          device_title: "Desk Assistant",
          detail: "Core rev 2026112202 < 2026112401",
        },
      ];
    },
  });

  if (darkMode) {
    await expect(page.locator("latter-studio")).toHaveAttribute("dark", "");
  } else {
    await expect(page.locator("latter-studio")).not.toHaveAttribute("dark");
  }

  for (const route of routes) {
    await page.evaluate((nextPath) => {
      window.history.pushState(null, "", nextPath);
      window.dispatchEvent(new Event("location-changed"));
    }, route.path);
    await page.waitForTimeout(30);

    if (route.openDrawers) {
      for (let i = 0; i < 50; i += 1) {
        const nextClosed = page
          .locator("latter-studio main details:not([open]) > summary")
          .and(page.locator(":visible"))
          .first();
        if ((await nextClosed.count()) === 0) break;
        await nextClosed.click();
      }
    }

    await expectZeroAxeViolations(page, `${themeLabel} :: ${route.label}`);
  }
}

test.describe("WCAG 2.2 AA axe-core, Light/Dark Themes, Mobile 360x800 & RTL E2E", () => {
  for (const darkMode of [false, true]) {
    const themeLabel = darkMode ? "Dark theme" : "Light theme";

    test(`passes @axe-core/playwright WCAG 2.2 AA with 0 violations across System views (${themeLabel})`, async ({
      page,
    }) => {
      test.setTimeout(60_000);
      await mountAndAuditRoutes(page, darkMode, themeLabel, SYSTEM_ROUTES);
    });

    test(`passes @axe-core/playwright WCAG 2.2 AA with 0 violations across Device views & all 12 modals (${themeLabel})`, async ({
      page,
    }) => {
      test.setTimeout(90_000);
      await mountAndAuditRoutes(page, darkMode, themeLabel, DEVICE_ROUTES);

      const gotoRoute = async (nextPath: string): Promise<void> => {
        await page.evaluate((p) => {
          window.history.pushState(null, "", p);
          window.dispatchEvent(new Event("location-changed"));
        }, nextPath);
        await page.waitForTimeout(30);
      };

      // 1. Clock/Time appConfigModal over device-interface-view (`C4` duplicate-ID + contrast check)
      await gotoRoute("/latter/devices/sub_desk/interface");
      await page
        .locator("#card-app-dock")
        .getByRole("button", { name: "Configure Time" })
        .click();
      await expect(page.locator("#latter-app-config-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: App Config modal (Time over Interface)`);
      await page.locator("#latter-app-config-modal").getByRole("button", { name: "Done" }).click();

      // 2. Pinned Grid appConfigModal (with inverted tile)
      await page
        .locator("#dock-shortcuts-container .dock-row")
        .filter({ hasText: "Pinned" })
        .getByRole("button", { name: "Configure" })
        .click();
      await expect(page.locator("#latter-app-config-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: App Config modal (Pinned Grid)`);
      await page.locator("#latter-app-config-modal").getByRole("button", { name: "Done" }).click();

      // 3. Shortcut modal
      await page.locator("#btn-add-dock-item").click();
      await expect(page.locator("#latter-shortcut-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Shortcut modal`);
      await page.locator("#latter-shortcut-modal").getByRole("button", { name: "Cancel" }).click();

      // 4. Confirm modal & 5. Reset Device modal
      await gotoRoute("/latter/devices/sub_desk/system");
      await page.getByRole("button", { name: "Clear PIN" }).click();
      await expect(page.locator("#latter-confirm-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Confirm modal`);
      await page.locator("#latter-confirm-modal").getByRole("button", { name: "Cancel" }).click();

      await page.locator("#view-system").getByRole("button", { name: "Reset" }).click();
      await expect(page.locator("#latter-reset-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Reset Device modal`);
      await page.locator("#latter-reset-modal").getByRole("button", { name: "Cancel" }).click();

      // 6. Save Custom Group modal
      await gotoRoute("/latter/devices/sub_desk/overview");
      await page.locator("#cfg-device_group").selectOption("custom");
      await page.locator("#btn-save-custom-group").click();
      await expect(page.locator("#latter-save-group-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Save Custom Group modal`);
      await page.locator("#latter-save-group-modal").getByRole("button", { name: "Cancel" }).click();

      // 7. Photo Picker modal (Device -> Display)
      await gotoRoute("/latter/devices/sub_desk/display");
      await page.locator("#btn-choose-wallpaper").click();
      await expect(page.locator("#latter-photo-picker-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Photo Picker modal`);
      await page.locator("#latter-photo-picker-modal").getByRole("button", { name: "Cancel" }).click();

      // 8. Add BLE Tag modal (Discovered Devices)
      await gotoRoute("/latter/devices/discovered");
      await page.getByRole("button", { name: "Add BLE tag" }).click();
      await expect(page.locator("#latter-add-dev-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Add BLE Tag modal`);
      await page.locator("#latter-add-dev-modal").getByRole("button", { name: "Cancel" }).click();

      // 9. Color Wheel modal & 10. Camera Config modal (System -> Shared entities)
      await gotoRoute("/latter/system/shared");
      await page.getByRole("button", { name: "Add color" }).click();
      await expect(page.locator("#latter-cw-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Color Wheel modal`);
      await page.locator("#latter-cw-modal").getByRole("button", { name: "Cancel" }).click();

      await page.locator("#cameras-list").getByRole("button", { name: "Configure" }).first().click();
      await expect(page.locator("#latter-camera-config-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Camera Config modal`);
      await page.locator("#latter-camera-config-modal").getByRole("button", { name: "Cancel" }).click();

      // 11. Photo Upload modal (with staged photo), 12. Photo Edit modal, & 13. Media Import modal (System -> Photos)
      await gotoRoute("/latter/system/photos");
      await page.getByRole("button", { name: "Upload photos" }).click();
      const uploadModal = page.locator("#latter-photo-upload-modal");
      await expect(uploadModal).toBeVisible();
      const pngBuf = Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
        "base64",
      );
      await uploadModal.locator("input[type='file']").setInputFiles([
        { name: "audit_sample.png", mimeType: "image/png", buffer: pngBuf },
      ]);
      await expect(page.locator("#latter-upload-crop-canvas")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Photo Upload modal`);
      await uploadModal.getByRole("button", { name: "Cancel" }).click();

      await page.locator(".photo-tile-thumb-btn").nth(2).click();
      await expect(page.locator("#latter-photo-edit-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Photo Edit modal`);
      await page.locator("#latter-photo-edit-modal").getByRole("button", { name: "Cancel" }).click();

      await page.getByRole("button", { name: "Import from Media" }).click();
      await expect(page.locator("#latter-media-import-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Media Import modal`);
      await page.locator("#latter-media-import-modal").getByRole("button", { name: "Cancel" }).click();

      // Audit active `.toast.error` + Dismiss button WCAG 2.2 AA contrast in both light & dark themes
      await page.evaluate(() => {
        const el = document.querySelector("latter-studio") as unknown as {
          store: { showToast: (msg: string, isError?: boolean) => void };
        };
        el.store.showToast("Failed to save setting — contrast audit", true);
      });
      await expect(page.locator("#studio-toast.error")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Error toast`);
      await page.locator("#studio-toast.error button").click();
    });
  }

  test("routes polite live announcements into open dialog [data-dialog-live-polite] (C3)", async ({
    page,
  }) => {
    await mountStudio(page, {
      path: "/latter/devices/sub_desk/interface",
      customizeHub: (hub) => {
        hub.devices["sub_desk"]!.config.pinned_items = [
          {
            kind: "route",
            target: "weather:moon",
            action: "",
            label: "Moon Tile",
            icon: "mdi:weather-night",
            confirm: false,
            page: 0,
            col: 0,
            row: 0,
          },
        ];
      },
    });

    await page
      .locator("#dock-shortcuts-container .dock-row")
      .filter({ hasText: "Pinned" })
      .getByRole("button", { name: "Configure" })
      .click();
    const appModal = page.locator("#latter-app-config-modal");
    await expect(appModal).toBeVisible();

    const tile = appModal.locator(".pinned-grid-tile").first();
    await tile.focus();
    await tile.press("ArrowRight");

    const dialogLive = appModal.locator("[data-dialog-live-polite]");
    await expect(dialogLive).toHaveCount(1);
    await expect
      .poll(async () => (await dialogLive.textContent())?.trim() || "")
      .toMatch(/Moved|row 1|column 2|Saved/i);
  });

  test("renders .pinned-selection-toolbar below bezel on coarse-pointer 360x780 mobile with zero clipped buttons (C5)", async ({
    browser,
    browserName,
  }) => {
    const context = await browser.newContext({
      viewport: { width: 360, height: 780 },
      hasTouch: true,
      ...(browserName !== "firefox" ? { isMobile: true } : {}),
    });
    const page = await context.newPage();
    try {
      await mountStudio(page, {
        path: "/latter/devices/sub_desk/interface",
        viewport: { width: 360, height: 780 },
        customizeHub: (hub) => {
          hub.devices["sub_desk"]!.config.pinned_items = [
            {
              kind: "route",
              target: "weather:moon",
              action: "",
              label: "Moon Tile",
              icon: "mdi:weather-night",
              confirm: false,
              page: 0,
              col: 0,
              row: 0,
            },
            {
              kind: "route",
              target: "app:music",
              action: "",
              label: "Music Page 2",
              icon: "mdi:music",
              confirm: false,
              page: 1,
              col: 0,
              row: 0,
            },
          ];
        },
      });

      await expectZeroAxeViolations(page, "Mobile coarse-pointer 360x780 Interface view");

      await page
        .locator("#dock-shortcuts-container .dock-row")
        .filter({ hasText: "Pinned" })
        .getByRole("button", { name: "Configure" })
        .click();
      const appModal = page.locator("#latter-app-config-modal");
      await expect(appModal).toBeVisible();
      await expect(page.locator("latter-studio .app-shell")).toHaveAttribute("inert", "");

      // Tap tile to select it on coarse-pointer mobile
      const tile = appModal.locator(".pinned-grid-tile").first();
      await tile.click();
      await expect(tile).toHaveClass(/is-selected/);

      // Hover tile action buttons must be hidden on coarse-pointer / narrow screens
      const hoverActionsDisplay = await tile
        .locator(".pinned-tile-actions")
        .evaluate((el) => getComputedStyle(el).display);
      expect(hoverActionsDisplay).toBe("none");

      // `.pinned-selection-toolbar` renders BELOW `#pinned-device-screen` with all controls unclipped
      const toolbar = appModal.locator(".pinned-selection-toolbar");
      await expect(toolbar).toBeVisible();
      const screenBox = await appModal.locator("#pinned-device-screen").boundingBox();
      const toolbarBox = await toolbar.boundingBox();
      expect(screenBox).not.toBeNull();
      expect(toolbarBox).not.toBeNull();
      expect(toolbarBox!.y).toBeGreaterThanOrEqual(screenBox!.y + screenBox!.height - 4);
      expect(toolbarBox!.x + toolbarBox!.width).toBeLessThanOrEqual(360);

      const actionControls = toolbar.locator("button, select");
      const ctrlCount = await actionControls.count();
      expect(ctrlCount).toBeGreaterThanOrEqual(4);
      for (let i = 0; i < ctrlCount; i += 1) {
        const box = await actionControls.nth(i).boundingBox();
        expect(box).not.toBeNull();
        expect(box!.x).toBeGreaterThanOrEqual(0);
        expect(box!.x + box!.width).toBeLessThanOrEqual(360);
        expect(box!.height).toBeGreaterThanOrEqual(32);
      }

      await expectZeroHorizontalOverflow(page, "Mobile coarse-pointer 360x780 Pinned Grid");
      await expectZeroAxeViolations(page, "Mobile coarse-pointer 360x780 Pinned Grid");
    } finally {
      await context.close();
    }
  });

  test("reflows cleanly at 400% zoom (320x256px) with non-sticky header/sidebar and zero horizontal overflow (M12)", async ({
    page,
  }) => {
    await mountStudio(page, {
      path: "/latter/system/overview",
      viewport: { width: 320, height: 256 },
    });

    const positions = await page.evaluate(() => {
      const sr = document.querySelector("latter-studio")!.shadowRoot!;
      const header = sr.querySelector(".latter-top-titlebar");
      const sidebar = sr.querySelector("aside.sidebar");
      return {
        headerPos: header ? getComputedStyle(header).position : "",
        sidebarPos: sidebar ? getComputedStyle(sidebar).position : "",
      };
    });
    expect(positions.headerPos).toBe("static");
    expect(positions.sidebarPos).toBe("static");

    for (const reflowPath of [
      "/latter/system/overview",
      "/latter/devices",
      "/latter/devices/sub_desk/overview",
      "/latter/devices/sub_desk/display",
    ]) {
      await page.evaluate((p) => {
        window.history.pushState(null, "", p);
        window.dispatchEvent(new Event("location-changed"));
      }, reflowPath);
      await page.waitForTimeout(25);
      await expectZeroHorizontalOverflow(page, `400% zoom 320x256 :: ${reflowPath}`);
    }
  });

  test("preserves visible focus-visible outlines and forced-colors borders on alerts, chips, nav-badges, and inverted tiles (M9)", async ({
    page,
  }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await mountStudio(page, {
      path: "/latter/devices/sub_desk/system",
      customizeHub: (hub) => {
        hub.devices["sub_desk"]!.live.core_rev = "2026112202";
        hub.devices["sub_desk"]!.live.firmware_outdated = true;
        hub.devices["sub_desk"]!.config.pinned_items = [
          {
            kind: "route",
            target: "weather:moon",
            action: "",
            label: "Moon Inverted",
            icon: "mdi:weather-night",
            confirm: false,
            badge_style: "inverted",
            accent: "gold",
            page: 0,
            col: 0,
            row: 0,
          },
        ];
      },
    });

    // Verify visible borders on `.alert-warning` and `.chip` in forced-colors mode (`M9`)
    const borderMetrics = await page.evaluate(() => {
      const sr = document.querySelector("latter-studio")!.shadowRoot!;
      const readBorder = (sel: string) => {
        const el = sr.querySelector(sel) as HTMLElement | null;
        if (!el) return null;
        const cs = getComputedStyle(el);
        return {
          style: cs.borderTopStyle,
          width: parseFloat(cs.borderTopWidth || "0"),
        };
      };
      return {
        alertWarning: readBorder(".alert-warning"),
        chip: readBorder(".chip"),
      };
    });
    expect(borderMetrics.alertWarning?.style).not.toBe("none");
    expect(borderMetrics.alertWarning?.width ?? 0).toBeGreaterThanOrEqual(1);
    expect(borderMetrics.chip?.style).not.toBe("none");
    expect(borderMetrics.chip?.width ?? 0).toBeGreaterThanOrEqual(1);

    // Check `.nav-badge` border on Managed Devices sidebar
    await page.locator("#nav-scope-device .nav-back-btn").click();
    await expect(page.locator(".nav-badge").first()).toBeVisible();
    const navBadgeBorder = await page.evaluate(() => {
      const sr = document.querySelector("latter-studio")!.shadowRoot!;
      const el = sr.querySelector(".nav-badge") as HTMLElement | null;
      if (!el) return null;
      const cs = getComputedStyle(el);
      return { style: cs.borderTopStyle, width: parseFloat(cs.borderTopWidth || "0") };
    });
    expect(navBadgeBorder?.style).not.toBe("none");
    expect(navBadgeBorder?.width ?? 0).toBeGreaterThanOrEqual(1);

    // Check `.pinned-grid-tile.tile-inverted` border inside Pinned Grid modal
    await page.evaluate(() => {
      window.history.pushState(null, "", "/latter/devices/sub_desk/interface");
      window.dispatchEvent(new Event("location-changed"));
    });
    await page
      .locator("#dock-shortcuts-container .dock-row")
      .filter({ hasText: "Pinned" })
      .getByRole("button", { name: "Configure" })
      .click();
    await expect(page.locator(".pinned-grid-tile.tile-inverted").first()).toBeVisible();
    const tileBorder = await page
      .locator(".pinned-grid-tile.tile-inverted")
      .first()
      .evaluate((el) => {
        const cs = getComputedStyle(el as HTMLElement);
        return { style: cs.borderTopStyle, width: parseFloat(cs.borderTopWidth || "0") };
      });
    expect(tileBorder?.style).not.toBe("none");
    expect(tileBorder?.width ?? 0).toBeGreaterThanOrEqual(1);
    await page.locator("#latter-app-config-modal").getByRole("button", { name: "Done" }).click();

    await page.evaluate(() => {
      window.history.pushState(null, "", "/latter/devices/sub_desk/system");
      window.dispatchEvent(new Event("location-changed"));
    });

    // Click and Tab through form controls to trigger :focus-visible in Chromium forced-colors mode
    const pinPolicy = page.locator("#cfg-security_pin_policy");
    await expect(pinPolicy).toBeVisible();
    await pinPolicy.focus();
    await page.keyboard.press("Tab");
    const focusedStyle = await page.evaluate(() => {
      const sr = document.querySelector("latter-studio")!.shadowRoot!;
      const active = sr.activeElement as HTMLElement | null;
      if (!active) return null;
      const cs = getComputedStyle(active);
      return {
        tag: active.tagName,
        id: active.id,
        outlineStyle: cs.outlineStyle,
        outlineWidth: parseFloat(cs.outlineWidth || "0"),
      };
    });
    expect(focusedStyle).not.toBeNull();
    expect(focusedStyle!.outlineStyle).not.toBe("none");
    expect(focusedStyle!.outlineWidth).toBeGreaterThanOrEqual(2);

    // Also verify text/password input focus-visible ring explicitly on System -> Tools
    await page.evaluate(() => {
      window.history.pushState(null, "", "/latter/system/tools");
      window.dispatchEvent(new Event("location-changed"));
    });
    const sysPin = page.locator("#sys-security-pin-input");
    await expect(sysPin).toBeVisible();
    await page.locator("#card-perimeter-security").locator("select, button, input").first().focus();
    // Tab until #sys-security-pin-input is keyboard-focused
    for (let i = 0; i < 12; i += 1) {
      const isTarget = await page.evaluate(() => {
        const sr = document.querySelector("latter-studio")!.shadowRoot!;
        return sr.activeElement?.id === "sys-security-pin-input";
      });
      if (isTarget) break;
      await page.keyboard.press("Tab");
    }
    const inputStyle = await page.evaluate(() => {
      const sr = document.querySelector("latter-studio")!.shadowRoot!;
      const active = sr.activeElement as HTMLElement | null;
      if (!active) return null;
      const cs = getComputedStyle(active);
      return {
        id: active.id,
        outlineStyle: cs.outlineStyle,
        outlineWidth: parseFloat(cs.outlineWidth || "0"),
      };
    });
    expect(inputStyle?.id).toBe("sys-security-pin-input");
    expect(inputStyle?.outlineStyle).not.toBe("none");
    expect(inputStyle?.outlineWidth).toBeGreaterThanOrEqual(2);
  });

  test("adapts cleanly to Mobile 360x800 viewport with drawer menu toggle and zero horizontal overflow", async ({
    page,
  }) => {
    await mountStudio(page, {
      path: "/latter/system/overview",
      viewport: { width: 360, height: 800 },
    });

    await expect(page.locator("latter-studio")).toHaveAttribute("narrow", "");
    await expect(page.locator("latter-studio")).toHaveAttribute("show-menu", "");

    // Mobile hamburger button is visible and dispatches `hass-toggle-menu`
    const menuBtn = page.locator(".ha-menu-btn");
    await expect(menuBtn).toBeVisible();
    await menuBtn.click();
    const toggleCount = await page.evaluate(
      () => (window as unknown as { __toggledSidebarCount: number }).__toggledSidebarCount,
    );
    expect(toggleCount).toBe(1);

    // Columns stack vertically on 360px mobile and status tiles stay compact 2x2 without overflow
    for (const mobilePath of [
      "/latter/system/overview",
      "/latter/system/shared",
      "/latter/system/presence",
      "/latter/devices",
      "/latter/devices/sub_desk/overview",
      "/latter/devices/sub_desk/display",
      "/latter/devices/sub_desk/interface",
      "/latter/devices/sub_desk/audio",
      "/latter/devices/sub_desk/system",
    ]) {
      await page.evaluate((p) => {
        window.history.pushState(null, "", p);
        window.dispatchEvent(new Event("location-changed"));
      }, mobilePath);
      await page.waitForTimeout(25);
      await expectZeroHorizontalOverflow(page, `Mobile 360x800 :: ${mobilePath}`);
    }
  });

  test("mirrors layout cleanly in RTL (dir='rtl') across Desktop 1440x900 and Mobile 360x800 with zero overflow", async ({
    page,
  }) => {
    await mountStudio(page, {
      path: "/latter/system/overview",
      viewport: { width: 1440, height: 900 },
      dir: "rtl",
      lang: "ar",
      darkMode: true,
    });

    // Verify logical CSS places `.sidebar` to the right of `.main-area` in RTL desktop
    const layoutBoxes = await page.evaluate(() => {
      const sr = document.querySelector("latter-studio")!.shadowRoot!;
      const sidebar = sr.querySelector("aside.sidebar")!.getBoundingClientRect();
      const main = sr.querySelector("main.main-area")!.getBoundingClientRect();
      return { sidebarLeft: sidebar.left, mainLeft: main.left, mainRight: main.right };
    });
    expect(layoutBoxes.sidebarLeft).toBeGreaterThanOrEqual(layoutBoxes.mainRight - 2);

    for (const rtlPath of [
      "/latter/system/overview",
      "/latter/system/shared",
      "/latter/system/presence",
      "/latter/devices",
      "/latter/devices/sub_desk/overview",
      "/latter/devices/sub_desk/interface",
      "/latter/devices/sub_desk/audio",
      "/latter/devices/sub_desk/system",
    ]) {
      await page.evaluate((p) => {
        window.history.pushState(null, "", p);
        window.dispatchEvent(new Event("location-changed"));
      }, rtlPath);
      await page.waitForTimeout(25);
      await expectZeroHorizontalOverflow(page, `RTL 1440x900 :: ${rtlPath}`);
    }
    await expectZeroAxeViolations(page, "RTL Dark :: Device Interface");

    // Resize to Mobile 360x800 in RTL and verify zero horizontal overflow
    await page.setViewportSize({ width: 360, height: 800 });
    await page.waitForTimeout(25);
    await expectZeroHorizontalOverflow(page, "RTL 360x800 :: Device Interface");
  });

  test("Phase 6: lazy custom-element islands mount with open Shadow DOM, viewer RBAC locks writes, and multi-site scope re-subscribes", async ({
    page,
  }) => {
    // 1. Mount default admin session on System Presence -> lazy <latter-system-presence-view> island mounts
    await mountStudio(page, { path: "/latter/system/presence" });
    await expect(page.locator("latter-system-presence-view")).toBeVisible();
    const hasPresenceShadow = await page
      .locator("latter-system-presence-view")
      .evaluate((el) => Boolean(el.shadowRoot));
    expect(hasPresenceShadow).toBe(true);
    await expectZeroAxeViolations(page, "Phase 6 :: Lazy <latter-system-presence-view>");

    // 2. Navigate to Device Interface -> encapsulated <latter-sortable-list> + lazy <latter-pinned-grid-editor>
    await page.evaluate(() => {
      window.history.pushState(null, "", "/latter/devices/sub_desk/interface");
      window.dispatchEvent(new Event("location-changed"));
    });
    await expect(page.locator("latter-sortable-list").first()).toBeVisible();
    const hasSortableShadow = await page
      .locator("latter-sortable-list")
      .first()
      .evaluate((el) => Boolean(el.shadowRoot));
    expect(hasSortableShadow).toBe(true);

    await page
      .locator("#dock-shortcuts-container .dock-row")
      .filter({ hasText: "Pinned" })
      .getByRole("button", { name: "Configure" })
      .click();
    await expect(page.locator("latter-pinned-grid-editor")).toBeVisible();
    const hasGridShadow = await page
      .locator("latter-pinned-grid-editor")
      .evaluate((el) => Boolean(el.shadowRoot));
    expect(hasGridShadow).toBe(true);
    await expectZeroAxeViolations(page, "Phase 6 :: Lazy <latter-pinned-grid-editor>");
    await page.locator("#latter-app-config-modal").getByRole("button", { name: "Done" }).click();

    // 3. Viewer RBAC + multi-site selector
    const ctrl = await mountStudio(page, {
      path: "/latter/system/tools",
      customizeHub: (hub) => {
        hub.session = {
          role: "viewer",
          permissions: ["system.read"],
          sites: [
            { id: "primary", name: "Primary", is_default: true },
            { id: "annex", name: "Annex", is_default: false },
          ],
          active_site_id: "primary",
        };
      },
    });
    await expect(page.locator("#studio-readonly-banner")).toBeVisible();
    await expect(page.locator("#card-system-logs")).toHaveCount(0);
    await expect(page.locator("#hdr-site-select")).toBeVisible();
    await page.locator("#hdr-site-select").selectOption("annex");
    await expect
      .poll(() =>
        ctrl.wsCalls.some(
          (c) =>
            c.type === "latter/system/subscribe" &&
            c.site_id === "annex" &&
            Array.isArray(c.resources) &&
            (c.resources as string[]).includes("site/annex"),
        ),
      )
      .toBe(true);

    await page.evaluate(() => {
      window.history.pushState(null, "", "/latter/devices/sub_desk/display");
      window.dispatchEvent(new Event("location-changed"));
    });
    await expect(page.locator("#cfg-glass_style")).toBeDisabled();
    await expectZeroAxeViolations(page, "Phase 6 :: Viewer RBAC & Multi-site");
  });
});
