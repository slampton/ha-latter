/**
 * Coarse Lazy Bundle: All System Views (`src/views/bundles/system-views.ts`, `D-078`, `D-111`).
 *
 * Groups all 7 System-scope views into a single dynamic `import()` split point so `esbuild`
 * emits one cohesive System views bundle instead of 15 combinatorial view chunks.
 */

import { html, type TemplateResult } from "../../lib/lit.js";
import { ensureStoreControllers, type StudioStore } from "../../state/store.js";
import { DATA_STYLES } from "../../styles/data.js";
import { ensureLazyRootStyles } from "../../styles/lazy-styles.js";
import { renderSystemGroupsView } from "../system-groups-view.js";
import { renderSystemOverviewView } from "../system-overview-view.js";
import { renderSystemPhotosView } from "../system-photos-view.js";
import "../system-presence-view.js";
import { renderSystemRemotesView } from "../system-remotes-view.js";
import { renderSystemSharedView } from "../system-shared-view.js";
import { renderSystemToolsView } from "../system-tools-view.js";

export type SystemBundleViewKey =
  | "system_overview"
  | "system_shared"
  | "system_photos"
  | "system_remotes"
  | "system_groups"
  | "system_tools"
  | "system_presence";

export function renderSystemBundleView(
  key: SystemBundleViewKey,
  store: StudioStore,
): TemplateResult {
  ensureStoreControllers(store);
  ensureLazyRootStyles(store.host, "data", DATA_STYLES);
  switch (key) {
    case "system_shared":
      return renderSystemSharedView(store);
    case "system_photos":
      return renderSystemPhotosView(store);
    case "system_remotes":
      return renderSystemRemotesView(store);
    case "system_groups":
      return renderSystemGroupsView(store);
    case "system_presence":
      return html`<latter-system-presence-view .store=${store}></latter-system-presence-view>`;
    case "system_tools":
      return renderSystemToolsView(store);
    case "system_overview":
    default:
      return renderSystemOverviewView(store);
  }
}
