/**
 * Active-View-Only Lazy Router (`D-023`, `D-026`, `D-078`, `D-111`):
 * - Keeps the default Managed Devices landing view eager for zero-round-trip startup.
 * - Dynamically `import()`s all secondary System and Device views into `esbuild` split chunks.
 * - Tracks per-chunk `loading | ready | error` states with accessible loading and Retry UI (`H-18`).
 */

import { html, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import { renderDevicesListView } from "./devices-list-view.js";

type ViewRenderer = (store: StudioStore) => TemplateResult;

type LazyViewKey =
  | "devices_discovered"
  | "device_overview"
  | "device_display"
  | "device_interface"
  | "device_audio"
  | "device_power"
  | "device_presence"
  | "device_system"
  | "system_overview"
  | "system_shared"
  | "system_photos"
  | "system_remotes"
  | "system_groups"
  | "system_tools"
  | "system_presence";

interface LazyViewEntry {
  status: "loading" | "ready" | "error";
  render?: ViewRenderer;
}

const lazyViewCache = new Map<LazyViewKey, LazyViewEntry>();

const LAZY_VIEW_LOADERS: Readonly<Record<LazyViewKey, () => Promise<ViewRenderer>>> = {
  devices_discovered: () =>
    import("./devices-discovered-view.js").then((m) => m.renderDevicesDiscoveredView),
  device_overview: () =>
    import("./device-overview-view.js").then((m) => m.renderDeviceOverviewView),
  device_display: () =>
    import("./device-display-view.js").then((m) => m.renderDeviceDisplayView),
  device_interface: () =>
    import("./device-interface-view.js").then((m) => m.renderDeviceInterfaceView),
  device_audio: () =>
    import("./device-audio-view.js").then((m) => m.renderDeviceAudioView),
  device_power: () =>
    import("./device-power-view.js").then((m) => m.renderDevicePowerView),
  device_presence: () =>
    import("./device-presence-view.js").then((m) => m.renderDevicePresenceView),
  device_system: () =>
    import("./device-system-view.js").then((m) => m.renderDeviceSystemView),
  system_overview: () =>
    import("./system-overview-view.js").then((m) => m.renderSystemOverviewView),
  system_shared: () =>
    import("./system-shared-view.js").then((m) => m.renderSystemSharedView),
  system_photos: () =>
    import("./system-photos-view.js").then((m) => m.renderSystemPhotosView),
  system_remotes: () =>
    import("./system-remotes-view.js").then((m) => m.renderSystemRemotesView),
  system_groups: () =>
    import("./system-groups-view.js").then((m) => m.renderSystemGroupsView),
  system_tools: () =>
    import("./system-tools-view.js").then((m) => m.renderSystemToolsView),
  system_presence: () =>
    import("./system-presence-view.js").then(
      () => (store: StudioStore) =>
        html`<latter-system-presence-view .store=${store}></latter-system-presence-view>`,
    ),
};

function requestLazyView(key: LazyViewKey, store: StudioStore): LazyViewEntry {
  const existing = lazyViewCache.get(key);
  if (existing) return existing;
  const entry: LazyViewEntry = { status: "loading" };
  lazyViewCache.set(key, entry);
  void LAZY_VIEW_LOADERS[key]()
    .then((render) => {
      lazyViewCache.set(key, { status: "ready", render });
      store.host.requestUpdate();
    })
    .catch(() => {
      lazyViewCache.set(key, { status: "error" });
      store.host.requestUpdate();
    });
  return entry;
}

function renderLazyView(key: LazyViewKey, store: StudioStore): TemplateResult {
  const entry = requestLazyView(key, store);
  if (entry.status === "ready" && entry.render) {
    return entry.render(store);
  }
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
            lazyViewCache.delete(key);
            requestLazyView(key, store);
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

export function renderActiveView(store: StudioStore): TemplateResult {
  if (store.currentScope === "system") {
    switch (store.currentViewId) {
      case "shared_entities":
        return renderLazyView("system_shared", store);
      case "photos":
        return renderLazyView("system_photos", store);
      case "remotes":
        return renderLazyView("system_remotes", store);
      case "system_sync":
        return renderLazyView("system_groups", store);
      case "area_tracking":
        return renderLazyView("system_presence", store);
      case "system_tools":
        return renderLazyView("system_tools", store);
      case "system_overview":
      default:
        return renderLazyView("system_overview", store);
    }
  }

  const viewId = store.currentViewId;
  if (viewId === "discovered_devices") {
    return renderLazyView("devices_discovered", store);
  }

  if (!store.deviceSelected || viewId === "select_device_prompt") {
    return renderDevicesListView(store);
  }

  switch (viewId) {
    case "display":
      return renderLazyView(
        store.deviceHasView("display") ? "device_display" : "device_overview",
        store,
      );
    case "interface":
      return renderLazyView(
        store.deviceHasView("interface") ? "device_interface" : "device_overview",
        store,
      );
    case "audio_voice":
      return renderLazyView(
        store.deviceHasView("audio_voice") ? "device_audio" : "device_overview",
        store,
      );
    case "power":
      return renderLazyView(
        store.deviceHasView("power") ? "device_power" : "device_overview",
        store,
      );
    case "presence":
      return renderLazyView(
        store.deviceHasView("presence") ? "device_presence" : "device_overview",
        store,
      );
    case "system":
      return renderLazyView(
        store.deviceHasView("system") ? "device_system" : "device_overview",
        store,
      );
    case "dashboard":
    default:
      return renderLazyView("device_overview", store);
  }
}
