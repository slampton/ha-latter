#!/usr/bin/env node
/**
 * Local Zero-Dependency Studio Preview Server (`npm --prefix frontend_src run dev`, `D-111`).
 *
 * Serves the real built `latter-studio.js` + lazy chunks from `custom_components/latter/frontend/`
 * against live `e2e/studio-payload.ts` mock hub state on `http://127.0.0.1:4173/latter` for instant
 * browser UI iteration without a running Home Assistant instance.
 */

import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import "./src/lib/node-ts-loader.mjs";
import { buildBundles, writeBuildOutputs } from "./build.mjs";
import { createDefaultMockHubState } from "./e2e/studio-fixtures.js";
import { buildPayloadFromHub } from "./e2e/studio-payload.js";

const __filename = fileURLToPath(import.meta.url);
const FRONTEND_DIR = path.dirname(__filename);
const FRONTEND_OUT_DIR = path.resolve(
  FRONTEND_DIR,
  "..",
  "custom_components",
  "latter",
  "frontend",
);
const PORT = Number(process.env.STUDIO_DEV_PORT || 4173);
const SAFE_JS_NAME_RE = /^[a-zA-Z0-9._-]+\.js$/;

function renderPreviewHtml() {
  const initialFixture = buildPayloadFromHub(createDefaultMockHubState(), "sub_desk", true);

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Latter Studio Dev Preview</title>
  <style>
    html, body { margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; }
  </style>
</head>
<body>
  <latter-studio></latter-studio>
  <script type="module">
    if (!customElements.get("ha-icon")) {
      class PreviewHaIcon extends HTMLElement {
        connectedCallback() {
          if (!this.shadowRoot) {
            const sr = this.attachShadow({ mode: "open" });
            sr.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="8" fill="currentColor"/></svg>';
          }
        }
      }
      customElements.define("ha-icon", PreviewHaIcon);
    }
    const fixture = ${JSON.stringify(initialFixture)};
    await import("/latter_ui_dev/latter-studio.js?t=" + Date.now());
    const el = document.querySelector("latter-studio");
    const syncRoute = () => {
      const p = window.location.pathname || "/latter";
      const sub = p.startsWith("/latter") ? p.slice("/latter".length).replace(/^\\/+/, "") : "";
      el.route = { prefix: "/latter", path: sub };
    };
    window.addEventListener("location-changed", syncRoute);
    window.addEventListener("popstate", syncRoute);
    syncRoute();
    el.hass = {
      user: { id: "dev_admin", name: "Dev Admin", is_admin: true },
      language: "en",
      dockedSidebar: "docked",
      themes: { darkMode: window.matchMedia("(prefers-color-scheme: dark)").matches },
      locale: { language: "en", number_format: "language", time_format: "am_pm", date_format: "MDY", time_zone: "local", first_weekday: "sunday" },
      config: { unit_system: { length: "km" }, time_zone: "UTC", version: "2026.12.0" },
      states: {},
      localize: () => "",
      formatEntityState: (s) => s?.state ?? "",
      connection: {
        subscribeMessage: async (cb) => {
          queueMicrotask(() => cb(structuredClone(fixture)));
          return () => {};
        },
        addEventListener: () => {},
        removeEventListener: () => {},
      },
      callWS: async () => structuredClone(fixture),
    };
  </script>
</body>
</html>`;
}

async function main() {
  if (!fs.existsSync(path.join(FRONTEND_OUT_DIR, "latter-studio.js"))) {
    process.stdout.write("[dev-preview] Building initial Studio bundle...\n");
    writeBuildOutputs(await buildBundles(FRONTEND_DIR, { skipTsc: true }));
  }
  const server = http.createServer((req, res) => {
    const url = new URL(req.url || "/", `http://127.0.0.1:${PORT}`);
    if (url.pathname.startsWith("/latter_ui_dev/")) {
      const fname = path.basename(url.pathname);
      if (!SAFE_JS_NAME_RE.test(fname)) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const target = path.join(FRONTEND_OUT_DIR, fname);
      if (!fs.existsSync(target)) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      res.writeHead(200, {
        "Content-Type": "application/javascript; charset=utf-8",
        "Cache-Control": "no-store",
      });
      res.end(fs.readFileSync(target));
      return;
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(renderPreviewHtml());
  });
  server.listen(PORT, "127.0.0.1", () => {
    process.stdout.write(
      `[dev-preview] Latter Studio preview running at http://127.0.0.1:${PORT}/latter\n`,
    );
  });
}

void main();
