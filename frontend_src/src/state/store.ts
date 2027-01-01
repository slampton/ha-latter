/**
 * Full Reactive Store Facade (`StudioStore`, `D-023`, `D-062`, `D-064`, `D-111`).
 *
 * Extends `CoreStudioStore` with full `EntityController`, `GroupsController`, and `ToolsController`
 * attachment (`ensureStoreControllers`) and hydrates the complete English i18n catalog for lazy
 * view/dialog bundles and unit/integration tests.
 */

import {
  computePinnedTotalPages,
  isProtectedNativeDockItem,
  normalizeShortcutAccent,
  normalizeShortcutBadgeStyle,
  shortcutBadgeClass,
} from "../domain/shortcuts.js";
import { EN_STRINGS, NON_PREF_LABELS, PREF_OPTION_LABELS } from "../i18n/en.js";
import { registerStudioEnCatalog } from "../i18n/index.js";
import type { ReactiveControllerHost } from "../lib/lit.js";
import { DEVICE_PREF_SPECS_MAP } from "../protocol-schema.js";
import type { StudioScope, StudioViewId } from "../types.js";
import { CoreStudioStore, deviceHasView } from "./core-store.js";
import { EntityController } from "./entity-actions-controller.js";
import {
  applyDevicePatchToPayload,
  computeExpandedDevicePatch,
  isCatalogItemSupported,
  overlayPendingDeviceSummariesOnSystemDevices,
  overlayPendingEntityStates,
  patchEntityItemState,
} from "./group-overlay.js";
import { GroupsController } from "./groups-controller.js";
import {
  type BatchPillState,
  checkPrefProtocolSupport,
  type ConfirmModalState,
  type DevicePendingBucket,
  type MediaImportModalState,
  type OpenConfirmOptions,
  type PendingEntityEntry,
  type PhotoEditModalState,
  type PhotoPickerModalState,
  type PhotoUploadModalState,
  type StagedUploadPhoto,
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
  type TokenListKey,
  type TokenListOps,
} from "./store-types.js";
import { ToolsController } from "./tools-controller.js";

registerStudioEnCatalog({
  strings: EN_STRINGS,
  nonPrefLabels: NON_PREF_LABELS,
  prefSpecMap: DEVICE_PREF_SPECS_MAP,
  prefOptionLabels: PREF_OPTION_LABELS,
});

export {
  applyDevicePatchToPayload,
  type BatchPillState,
  checkPrefProtocolSupport,
  computeExpandedDevicePatch,
  computePinnedTotalPages,
  type ConfirmModalState,
  CoreStudioStore,
  type DevicePendingBucket,
  deviceHasView,
  EntityController,
  GroupsController,
  isCatalogItemSupported,
  isProtectedNativeDockItem,
  type MediaImportModalState,
  normalizeShortcutAccent,
  normalizeShortcutBadgeStyle,
  type OpenConfirmOptions,
  overlayPendingDeviceSummariesOnSystemDevices,
  overlayPendingEntityStates,
  patchEntityItemState,
  type PendingEntityEntry,
  type PhotoEditModalState,
  type PhotoPickerModalState,
  type PhotoUploadModalState,
  shortcutBadgeClass,
  type StagedUploadPhoto,
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
  type TokenListKey,
  type TokenListOps,
  ToolsController,
};

export function ensureStoreControllers(store: CoreStudioStore): StudioStore {
  if (!store.hasFullControllers) {
    store.attachControllers(
      new EntityController(store),
      new GroupsController(store),
      new ToolsController(store),
    );
  }
  return store as StudioStore;
}

export class StudioStore extends CoreStudioStore {
  override currentScope: StudioScope = "device";
  override currentViewId: StudioViewId = "select_device_prompt";

  override get entity(): EntityController { return super.entity as EntityController; }
  override get groups(): GroupsController { return super.groups as GroupsController; }
  override get tools(): ToolsController { return super.tools as ToolsController; }

  constructor(host: ReactiveControllerHost & HTMLElement) {
    super(host);
    ensureStoreControllers(this);
  }
}
