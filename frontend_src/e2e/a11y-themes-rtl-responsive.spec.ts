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
  { label: "System -> BLE & Area presence", path: "/latter/system/presence", openDrawers: true },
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
      hub.devices["sub_desk"]!.config.ww_sens_okay_nabu = "Custom";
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

    test(`passes @axe-core/playwright WCAG 2.2 AA with 0 violations across Device views & modals (${themeLabel})`, async ({
      page,
    }) => {
      test.setTimeout(60_000);
      await mountAndAuditRoutes(page, darkMode, themeLabel, DEVICE_ROUTES);

      // Also audit open HTML5 <dialog> modals in top-layer (`Add shortcut` + `Confirm`)
      await page.evaluate(() => {
        window.history.pushState(null, "", "/latter/devices/sub_desk/interface");
        window.dispatchEvent(new Event("location-changed"));
      });
      await page.locator("#btn-add-dock-item").click();
      await expect(page.locator("#latter-shortcut-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Shortcut modal`);
      await page.locator("#latter-shortcut-modal").getByRole("button", { name: "Cancel" }).click();

      await page.evaluate(() => {
        window.history.pushState(null, "", "/latter/devices/sub_desk/system");
        window.dispatchEvent(new Event("location-changed"));
      });
      await page.getByRole("button", { name: "Clear PIN" }).click();
      await expect(page.locator("#latter-confirm-modal")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Confirm modal`);
      await page.locator("#latter-confirm-modal").getByRole("button", { name: "Cancel" }).click();

      // Audit active `.toast.error` + Dismiss button WCAG 2.2 AA contrast in both light & dark themes
      await page.evaluate(() => {
        const el = document.querySelector("latter-studio") as unknown as {
          store: { showToast: (msg: string, tone?: "info" | "error") => void };
        };
        el.store.showToast("Failed to save setting — contrast audit", "error");
      });
      await expect(page.locator("#studio-toast.error")).toBeVisible();
      await expectZeroAxeViolations(page, `${themeLabel} :: Error toast`);
      await page.locator("#studio-toast.error button").click();
    });
  }

  test("preserves visible focus-visible outlines on text and select controls under forced-colors: active", async ({
    page,
  }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await mountStudio(page, {
      path: "/latter/devices/sub_desk/system",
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
});
