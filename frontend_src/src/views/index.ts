/**
 * Active-View-Only Coarse Lazy Router (`D-023`, `D-026`, `D-078`, `D-111`):
 * - Keeps Managed Devices (`devices-list-view.ts`) and Sites (`sites-list-view.ts`) eager for instant startup.
 * - Dynamically `import()`s 2 coarse view bundles (`bundles/device-views.ts` and `bundles/system-views.ts`)
 *   with accessible loading and Retry UI (`H-18`).
 */

import { html, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import type { DeviceBundleViewKey } from "./bundles/device-views.js";
import type { SystemBundleViewKey } from "./bundles/system-views.js";
import { renderDevicesListView } from "./devices-list-view.js";
import { renderSitesListView } from "./sites-list-view.js";

type DeviceBundleMod = typeof import("./bundles/device-views.js");
type SystemBundleMod = typeof import("./bundles/system-views.js");

interface CoarseBundleEntry<T> {
  status: "idle" | "loading" | "ready" | "error";
  mod: T | null;
}

const deviceBundle: CoarseBundleEntry<DeviceBundleMod> = { status: "idle", mod: null };
const systemBundle: CoarseBundleEntry<SystemBundleMod> = { status: "idle", mod: null };

function ensureCoarseBundle<T>(
  entry: CoarseBundleEntry<T>,
  loader: () => Promise<T>,
  store: StudioStore,
): CoarseBundleEntry<T> {
  if (entry.status !== "idle") return entry;
  entry.status = "loading";
  void loader()
    .then((mod) => {
      entry.mod = mod;
      entry.status = "ready";
      store.host.requestUpdate();
    })
    .catch(() => {
      entry.mod = null;
      entry.status = "error";
      store.host.requestUpdate();
    });
  return entry;
}

function renderCoarseBundleFallback<T>(
  entry: CoarseBundleEntry<T>,
  loader: () => Promise<T>,
  store: StudioStore,
): TemplateResult {
  if (entry.status === "error") {
    return html`<div role="alert" class="alert alert-error">
      <div class="alert-body">
        <span>${store.t("shell.chunk_load_failed")}</span>
      </div>
      <div class="alert-actions">
        <button
          type="button"
          class="btn btn-secondary btn-compact"
          @click=${() => {
            entry.status = "idle";
            ensureCoarseBundle(entry, loader, store);
            store.host.requestUpdate();
          }}
        >
          ${store.t("shell.retry")}
        </button>
      </div>
    </div>`;
  }
  return html`<div class="loading-state" role="status" data-lazy-view-loading="1">
    ${store.t("shell.loading_view")}
  </div>`;
}

function renderLazySystemView(key: SystemBundleViewKey, store: StudioStore): TemplateResult {
  const loader = () => import("./bundles/system-views.js");
  const entry = ensureCoarseBundle(systemBundle, loader, store);
  if (entry.status === "ready" && entry.mod) {
    return entry.mod.renderSystemBundleView(key, store);
  }
  return renderCoarseBundleFallback(entry, loader, store);
}

function renderLazyDeviceView(key: DeviceBundleViewKey, store: StudioStore): TemplateResult {
  const loader = () => import("./bundles/device-views.js");
  const entry = ensureCoarseBundle(deviceBundle, loader, store);
  if (entry.status === "ready" && entry.mod) {
    return entry.mod.renderDeviceBundleView(key, store);
  }
  return renderCoarseBundleFallback(entry, loader, store);
}

export function renderActiveView(store: StudioStore): TemplateResult {
  if (store.currentScope === "sites" || store.currentViewId === "sites_overview") {
    return renderSitesListView(store);
  }

  if (store.currentScope === "system") {
    switch (store.currentViewId) {
      case "shared_entities":
        return renderLazySystemView("system_shared", store);
      case "photos":
        return renderLazySystemView("system_photos", store);
      case "remotes":
        return renderLazySystemView("system_remotes", store);
      case "system_sync":
        return renderLazySystemView("system_groups", store);
      case "area_tracking":
        return renderLazySystemView("system_presence", store);
      case "system_tools":
        return renderLazySystemView("system_tools", store);
      case "system_overview":
      default:
        return renderLazySystemView("system_overview", store);
    }
  }

  const viewId = store.currentViewId;
  if (viewId === "discovered_devices") {
    return renderLazyDeviceView("devices_discovered", store);
  }

  if (!store.deviceSelected || viewId === "select_device_prompt") {
    return renderDevicesListView(store);
  }

  switch (viewId) {
    case "display":
      return renderLazyDeviceView(
        store.deviceHasView("display") ? "device_display" : "device_overview",
        store,
      );
    case "interface":
      return renderLazyDeviceView(
        store.deviceHasView("interface") ? "device_interface" : "device_overview",
        store,
      );
    case "audio_voice":
      return renderLazyDeviceView(
        store.deviceHasView("audio_voice") ? "device_audio" : "device_overview",
        store,
      );
    case "power":
      return renderLazyDeviceView(
        store.deviceHasView("power") ? "device_power" : "device_overview",
        store,
      );
    case "presence":
      return renderLazyDeviceView(
        store.deviceHasView("presence") ? "device_presence" : "device_overview",
        store,
      );
    case "system":
      return renderLazyDeviceView(
        store.deviceHasView("system") ? "device_system" : "device_overview",
        store,
      );
    case "dashboard":
    default:
      return renderLazyDeviceView("device_overview", store);
  }
}
