/**
 * Playwright E2E + `@axe-core/playwright` Configuration.
 *
 * - Default run executes fast headless Chromium (`chromium` project) so local & `dev` CI runs stay crisp.
 * - Set `STUDIO_E2E_ALL_BROWSERS=1` (or `STUDIO_E2E_BROWSERS=chromium,firefox,webkit`) to include
 *   Firefox and WebKit cross-browser projects (`Q7`).
 * - Serves `<latter-studio>` in-memory via `page.route("http://studio.local/**", ...)` with zero
 *   TCP port binding so tests run deterministically inside Windows/Linux sandboxes.
 * - Writes transient test artifacts to `os.tmpdir()` so `ha-latter/` stays 100% free of scratch files.
 */

import { defineConfig, type PlaywrightTestProject } from "@playwright/test";
import os from "node:os";
import path from "node:path";

const chromiumProject: PlaywrightTestProject = {
  name: "chromium",
  use: {
    browserName: "chromium",
    launchOptions: {
      args: [
        `--log-file=${path.join(os.tmpdir(), "latter-studio-chromium.log")}`,
        "--disable-logging",
        "--disable-gpu",
      ],
    },
  },
};

const firefoxProject: PlaywrightTestProject = {
  name: "firefox",
  use: {
    browserName: "firefox",
  },
};

const webkitProject: PlaywrightTestProject = {
  name: "webkit",
  use: {
    browserName: "webkit",
  },
};

const requestedBrowsers = new Set(
  (process.env.STUDIO_E2E_BROWSERS || "")
    .split(",")
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean),
);
const allBrowsers =
  process.env.STUDIO_E2E_ALL_BROWSERS === "1" ||
  process.env.STUDIO_E2E_ALL_BROWSERS === "true";

const projects: PlaywrightTestProject[] = allBrowsers
  ? [chromiumProject, firefoxProject, webkitProject]
  : requestedBrowsers.size > 0
    ? [
        ...(requestedBrowsers.has("chromium") ? [chromiumProject] : []),
        ...(requestedBrowsers.has("firefox") ? [firefoxProject] : []),
        ...(requestedBrowsers.has("webkit") ? [webkitProject] : []),
      ]
    : [chromiumProject];

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  outputDir: path.join(os.tmpdir(), "latter-studio-playwright-results"),
  globalTeardown: "./e2e/global-teardown.ts",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  workers: 4,
  reporter: "list",
  timeout: 30_000,
  expect: {
    timeout: 5_000,
  },
  use: {
    headless: true,
    viewport: { width: 1440, height: 900 },
    actionTimeout: 10_000,
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects,
});
