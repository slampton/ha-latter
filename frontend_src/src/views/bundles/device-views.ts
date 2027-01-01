/**
 * Coarse Lazy Bundle: All Device & Discovered Views (`src/views/bundles/device-views.ts`, `D-078`, `D-111`).
 *
 * Groups all 8 Device-scope views into a single dynamic `import()` split point so `esbuild`
 * emits one cohesive Device views bundle instead of 15 combinatorial view chunks.
 */

import type { TemplateResult } from "../../lib/lit.js";
import { ensureStoreControllers, type StudioStore } from "../../state/store.js";
import { DATA_STYLES } from "../../styles/data.js";
import { ensureLazyRootStyles } from "../../styles/lazy-styles.js";
import { renderDeviceAudioView } from "../device-audio-view.js";
import { renderDeviceDisplayView } from "../device-display-view.js";
import { renderDeviceInterfaceView } from "../device-interface-view.js";
import { renderDeviceOverviewView } from "../device-overview-view.js";
import { renderDevicePowerView } from "../device-power-view.js";
import { renderDevicePresenceView } from "../device-presence-view.js";
import { renderDeviceSystemView } from "../device-system-view.js";
import { renderDevicesDiscoveredView } from "../devices-discovered-view.js";

export type DeviceBundleViewKey =
  | "devices_discovered"
  | "device_overview"
  | "device_display"
  | "device_interface"
  | "device_audio"
  | "device_power"
  | "device_presence"
  | "device_system";

export function renderDeviceBundleView(
  key: DeviceBundleViewKey,
  store: StudioStore,
): TemplateResult {
  ensureStoreControllers(store);
  ensureLazyRootStyles(store.host, "data", DATA_STYLES);
  switch (key) {
    case "devices_discovered":
      return renderDevicesDiscoveredView(store);
    case "device_display":
      return renderDeviceDisplayView(store);
    case "device_interface":
      return renderDeviceInterfaceView(store);
    case "device_audio":
      return renderDeviceAudioView(store);
    case "device_power":
      return renderDevicePowerView(store);
    case "device_presence":
      return renderDevicePresenceView(store);
    case "device_system":
      return renderDeviceSystemView(store);
    case "device_overview":
    default:
      return renderDeviceOverviewView(store);
  }
}
