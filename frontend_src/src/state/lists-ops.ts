/**
 * System String-List Slots, Volume Overrides, Remote Control Groups, & Per-Device
 * Broadcast/Camera List Operations.
 */

import { PROTOCOL_LIMITS, STUDIO_LIMITS } from "../constants.js";
import type { CatalogChoice, RemoteGroup, VolumeOverride } from "../types.js";
import {
  cleanPersistedStringList,
  mergePersistedWithBlankSlots,
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
  type StudioStoreContext,
} from "./store-types.js";

function patchSystemStringListUi(
  store: StudioStoreContext,
  key: StringListKey,
  nextUiList: string[],
): void {
  if (!store.state?.system_config) return;
  store.state = {
    ...store.state,
    system_config: {
      ...store.state.system_config,
      [key]: nextUiList,
    },
  };
  store.host.requestUpdate();
}

function pruneOrphanedCameraConfigs(
  store: StudioStoreContext,
  nextCameras: readonly string[],
): void {
  const existing = store.state?.system_config?.camera_configs;
  if (!existing || typeof existing !== "object") return;
  const keep = new Set(nextCameras);
  let pruned = false;
  const nextConfigs: Record<string, (typeof existing)[string]> = {};
  for (const [camId, cfg] of Object.entries(existing)) {
    if (keep.has(camId)) {
      nextConfigs[camId] = cfg;
    } else {
      pruned = true;
    }
  }
  if (pruned) {
    store.entity.stageSystemSetting("camera_configs", nextConfigs);
  }
}

export function updateStringListRowOp(
  store: StudioStoreContext,
  key: StringListKey,
  index: number,
  value: string,
): void {
  const maxItems = STRING_LIST_MAX_ITEMS[key];
  const prevUiList = [...(store.state?.system_config?.[key] || [])];
  if (index < 0 || index >= prevUiList.length) return;

  const prevPersisted = cleanPersistedStringList(prevUiList, maxItems);
  const nextRaw = [...prevUiList];
  nextRaw[index] = String(value || "").trim();

  const seen = new Set<string>();
  const nextUiList: string[] = [];
  for (const item of nextRaw) {
    const ent = String(item || "").trim();
    if (!ent) {
      nextUiList.push("");
    } else if (!seen.has(ent)) {
      seen.add(ent);
      nextUiList.push(ent);
    }
    if (nextUiList.length >= maxItems) break;
  }

  const nextPersisted = nextUiList.filter(Boolean);
  store.pendingBlankListSlots[key] = nextUiList.length - nextPersisted.length;

  const persistedChanged =
    prevPersisted.length !== nextPersisted.length ||
    prevPersisted.some((v, i) => v !== nextPersisted[i]);

  if (persistedChanged) {
    store.entity.stageSystemSetting(key, nextPersisted);
    if (key === "camera_entities") {
      pruneOrphanedCameraConfigs(store, nextPersisted);
    }
    if (store.pendingBlankListSlots[key] > 0) {
      patchSystemStringListUi(store, key, nextUiList);
    }
  } else {
    patchSystemStringListUi(store, key, nextUiList);
  }
}

export function addStringListRowOp(
  store: StudioStoreContext,
  key: StringListKey,
  defaultEntity = "",
  maxLen = STRING_LIST_MAX_ITEMS[key],
): void {
  const cap = Math.min(maxLen, STRING_LIST_MAX_ITEMS[key]);
  const list = [...(store.state?.system_config?.[key] || [])];
  if (list.length >= cap) {
    store.showToast(store.t("lists.max_entries_reached", { cap }), true);
    return;
  }
  const cleanDefault = String(defaultEntity || "").trim();
  if (!cleanDefault) {
    list.push("");
    store.pendingBlankListSlots[key] = list.filter((s) => !String(s || "").trim()).length;
    patchSystemStringListUi(store, key, list);
    return;
  }
  const nextPersisted = cleanPersistedStringList([...list, cleanDefault], cap);
  const wantBlanks = Math.max(
    0,
    Math.min(store.pendingBlankListSlots[key] || 0, cap - nextPersisted.length),
  );
  store.pendingBlankListSlots[key] = wantBlanks;
  store.entity.stageSystemSetting(key, nextPersisted);
  if (wantBlanks > 0) {
    patchSystemStringListUi(store, key, [...nextPersisted, ...Array<string>(wantBlanks).fill("")]);
  }
}

export function removeStringListRowOp(
  store: StudioStoreContext,
  key: StringListKey,
  index: number,
): void {
  const maxItems = STRING_LIST_MAX_ITEMS[key];
  const list = [...(store.state?.system_config?.[key] || [])];
  if (index < 0 || index >= list.length) return;
  const [removed] = list.splice(index, 1);
  const wasBlank = !String(removed || "").trim();
  store.pendingBlankListSlots[key] = list.filter((s) => !String(s || "").trim()).length;

  if (wasBlank) {
    patchSystemStringListUi(store, key, list);
    return;
  }

  const nextPersisted = cleanPersistedStringList(list, maxItems);
  store.entity.stageSystemSetting(key, nextPersisted);
  if (key === "camera_entities") {
    pruneOrphanedCameraConfigs(store, nextPersisted);
  }
  if (store.pendingBlankListSlots[key] > 0) {
    const { uiList, clampedBlankCount } = mergePersistedWithBlankSlots(
      nextPersisted,
      store.pendingBlankListSlots[key],
      maxItems,
      list,
    );
    store.pendingBlankListSlots[key] = clampedBlankCount;
    patchSystemStringListUi(store, key, uiList);
  }
}

export function reorderStringListRowsOp(
  store: StudioStoreContext,
  key: StringListKey,
  fromIndex: number,
  toIndex: number,
): void {
  const maxItems = STRING_LIST_MAX_ITEMS[key];
  const list = [...(store.state?.system_config?.[key] || [])];
  if (
    fromIndex < 0 ||
    fromIndex >= list.length ||
    toIndex < 0 ||
    toIndex >= list.length ||
    fromIndex === toIndex
  ) {
    return;
  }
  const prevPersisted = cleanPersistedStringList(list, maxItems);
  const [moved] = list.splice(fromIndex, 1);
  if (moved === undefined) return;
  list.splice(toIndex, 0, moved);
  const nextPersisted = cleanPersistedStringList(list, maxItems);
  store.pendingBlankListSlots[key] = list.filter((s) => !String(s || "").trim()).length;

  const persistedChanged =
    prevPersisted.length !== nextPersisted.length ||
    prevPersisted.some((v, i) => v !== nextPersisted[i]);

  if (persistedChanged) {
    store.entity.stageSystemSetting(key, nextPersisted);
    if (store.pendingBlankListSlots[key] > 0) {
      patchSystemStringListUi(store, key, list);
    }
  } else {
    patchSystemStringListUi(store, key, list);
  }
}

export function getVolumeOverrideSourceChoices(catalog?: {
  ma_speakers?: CatalogChoice[];
  remotes?: CatalogChoice[];
}): CatalogChoice[] {
  const out: CatalogChoice[] = [];
  const seen = new Set<string>();
  for (const item of catalog?.ma_speakers || []) {
    if (item.id && !seen.has(item.id)) {
      seen.add(item.id);
      out.push(item);
    }
  }
  for (const item of catalog?.remotes || []) {
    if (item.id && !seen.has(item.id)) {
      seen.add(item.id);
      out.push(item);
    }
  }
  return out;
}

const MAX_VOLUME_OVERRIDES = STUDIO_LIMITS.volume_overrides_max;
const MAX_REMOTE_GROUPS = STUDIO_LIMITS.remote_groups_max;
const MAX_REMOTE_GROUP_REMOTES = STUDIO_LIMITS.remote_group_remotes_max;
const MAX_DEVICE_CAMERAS = PROTOCOL_LIMITS.cameras_max_records;

export function addVolumeOverrideRowOp(store: StudioStoreContext): void {
  const list: VolumeOverride[] = [...(store.state?.system_config?.volume_overrides || [])];
  if (list.length >= MAX_VOLUME_OVERRIDES) {
    store.showToast(
      store.t("lists.max_entries_reached", { cap: MAX_VOLUME_OVERRIDES }),
      true,
    );
    return;
  }
  const speakers = getVolumeOverrideSourceChoices(store.state?.catalog);
  const targets = store.state?.catalog?.volume_targets || store.state?.catalog?.remotes || [];
  list.push({
    speaker: speakers[0]?.id || "",
    target: targets[0]?.id || speakers[0]?.id || "",
  });
  store.entity.stageSystemSetting("volume_overrides", list);
}

export function updateVolumeOverrideRowOp(
  store: StudioStoreContext,
  index: number,
  field: "speaker" | "target",
  value: string,
): void {
  const list: VolumeOverride[] = (store.state?.system_config?.volume_overrides || []).map((v) => ({
    ...v,
  }));
  const row = list[index];
  if (!row) return;
  row[field] = value;
  store.entity.stageSystemSetting("volume_overrides", list);
}

export function removeVolumeOverrideRowOp(store: StudioStoreContext, index: number): void {
  const list: VolumeOverride[] = [...(store.state?.system_config?.volume_overrides || [])];
  list.splice(index, 1);
  store.entity.stageSystemSetting("volume_overrides", list);
}

export function addRemoteGroupRowOp(store: StudioStoreContext): void {
  const groups: RemoteGroup[] = (store.state?.system_config?.remote_groups || []).map((g) => ({
    ...g,
    remotes: [...(g.remotes || [])],
  }));
  if (groups.length >= MAX_REMOTE_GROUPS) {
    store.showToast(
      store.t("lists.max_entries_reached", { cap: MAX_REMOTE_GROUPS }),
      true,
    );
    return;
  }
  const id = `group_${Date.now().toString(36)}`;
  groups.push({ id, name: "New remote group", area_id: "", remotes: [] });
  store.entity.stageSystemSetting("remote_groups", groups);
}

export function updateRemoteGroupFieldOp(
  store: StudioStoreContext,
  groupId: string,
  field: "name" | "area_id",
  value: string,
): void {
  const groups: RemoteGroup[] = (store.state?.system_config?.remote_groups || []).map((g) =>
    g.id === groupId ? { ...g, [field]: value } : { ...g, remotes: [...(g.remotes || [])] },
  );
  store.entity.stageSystemSetting("remote_groups", groups);
}

export function toggleRemoteInGroupOp(
  store: StudioStoreContext,
  groupId: string,
  remoteEntity: string,
): void {
  let limitHit = false;
  const groups: RemoteGroup[] = (store.state?.system_config?.remote_groups || []).map((g) => {
    if (g.id !== groupId) return { ...g, remotes: [...(g.remotes || [])] };
    const remotes = [...(g.remotes || [])];
    const idx = remotes.indexOf(remoteEntity);
    if (idx >= 0) {
      remotes.splice(idx, 1);
    } else if (remotes.length >= MAX_REMOTE_GROUP_REMOTES) {
      limitHit = true;
    } else {
      remotes.push(remoteEntity);
    }
    return { ...g, remotes };
  });
  if (limitHit) {
    store.showToast(
      store.t("lists.max_entries_reached", { cap: MAX_REMOTE_GROUP_REMOTES }),
      true,
    );
    return;
  }
  store.entity.stageSystemSetting("remote_groups", groups);
}

export function removeRemoteGroupRowOp(store: StudioStoreContext, groupId: string): void {
  const groups = (store.state?.system_config?.remote_groups || []).filter((g) => g.id !== groupId);
  store.entity.stageSystemSetting("remote_groups", groups);
}

// ---------- Per-Device Broadcast Speakers & Visible/Carousel Camera Lists ----------

export function getSystemBroadcastSpeakersOp(store: StudioStoreContext): string[] {
  const out: string[] = [];
  for (const raw of store.state?.system_config?.broadcast_speakers || []) {
    const id = String(raw || "").trim();
    if (id && !out.includes(id)) {
      out.push(id);
    }
  }
  return out;
}

export function getBroadcastSpeakersOp(store: StudioStoreContext): string[] {
  const sys = getSystemBroadcastSpeakersOp(store);
  if (sys.length === 0) return [];
  const raw = store.state?.config?.broadcast_speaker_entities;
  if (!Array.isArray(raw) || raw.length === 0) {
    return [...sys];
  }
  const filtered: string[] = [];
  for (const item of raw) {
    const id = String(item || "").trim();
    if (id && sys.includes(id) && !filtered.includes(id)) {
      filtered.push(id);
    }
  }
  return filtered.length > 0 ? filtered : [...sys];
}

export function toggleBroadcastSpeakerOp(
  store: StudioStoreContext,
  entityId: string,
  forceEnabled?: boolean,
): void {
  const cleanId = String(entityId || "").trim();
  const sys = getSystemBroadcastSpeakersOp(store);
  if (!cleanId || !sys.includes(cleanId)) return;
  const current = getBroadcastSpeakersOp(store);
  const idx = current.indexOf(cleanId);
  const currentlyOn = idx >= 0;
  const wantOn = forceEnabled !== undefined ? Boolean(forceEnabled) : !currentlyOn;
  if (wantOn === currentlyOn) return;

  let next: string[];
  if (!wantOn) {
    if (current.length <= 1) {
      store.showToast(
        store.t("common.keep_one_enabled", { noun: store.t("common.noun_speaker") }),
        true,
      );
      return;
    }
    next = current.filter((id) => id !== cleanId);
  } else {
    next = [...current, cleanId];
  }
  const sameAsSys = next.length === sys.length && next.every((id, i) => id === sys[i]);
  store.entity.stageDeviceSetting("broadcast_speaker_entities", sameAsSys ? [] : next);
}

export function reorderBroadcastSpeakersOp(
  store: StudioStoreContext,
  fromIndex: number,
  toIndex: number,
): void {
  const sys = getSystemBroadcastSpeakersOp(store);
  const current = getBroadcastSpeakersOp(store);
  if (
    fromIndex < 0 ||
    toIndex < 0 ||
    fromIndex >= current.length ||
    toIndex >= current.length ||
    fromIndex === toIndex
  ) {
    return;
  }
  const next = [...current];
  const [moved] = next.splice(fromIndex, 1);
  if (moved === undefined) return;
  next.splice(toIndex, 0, moved);
  const sameAsSys = next.length === sys.length && next.every((id, i) => id === sys[i]);
  store.entity.stageDeviceSetting("broadcast_speaker_entities", sameAsSys ? [] : next);
}

export function getSystemCameraEntitiesOp(store: StudioStoreContext): string[] {
  const out: string[] = [];
  for (const raw of store.state?.system_config?.camera_entities || []) {
    const id = String(raw || "").trim();
    if (id && !out.includes(id)) {
      out.push(id);
    }
  }
  return out;
}

export function getVisibleCamerasOp(store: StudioStoreContext): string[] {
  const sys = getSystemCameraEntitiesOp(store);
  if (sys.length === 0) return [];
  const raw = store.state?.config?.camera_visible_entities;
  if (!Array.isArray(raw) || raw.length === 0) {
    return sys.slice(0, MAX_DEVICE_CAMERAS);
  }
  const filtered: string[] = [];
  for (const item of raw) {
    const id = String(item || "").trim();
    if (id && sys.includes(id) && !filtered.includes(id)) {
      filtered.push(id);
      if (filtered.length >= MAX_DEVICE_CAMERAS) break;
    }
  }
  return filtered.length > 0 ? filtered : sys.slice(0, MAX_DEVICE_CAMERAS);
}

export function toggleVisibleCameraOp(
  store: StudioStoreContext,
  entityId: string,
  forceEnabled?: boolean,
): void {
  const cleanId = String(entityId || "").trim();
  const sys = getSystemCameraEntitiesOp(store);
  if (!cleanId || !sys.includes(cleanId)) return;
  const current = getVisibleCamerasOp(store);
  const idx = current.indexOf(cleanId);
  const currentlyOn = idx >= 0;
  const wantOn = forceEnabled !== undefined ? Boolean(forceEnabled) : !currentlyOn;
  if (wantOn === currentlyOn) return;

  let next: string[];
  if (!wantOn) {
    if (current.length <= 1) {
      store.showToast(
        store.t("common.keep_one_enabled", { noun: store.t("common.noun_camera") }),
        true,
      );
      return;
    }
    next = current.filter((id) => id !== cleanId);
  } else {
    if (current.length >= MAX_DEVICE_CAMERAS) {
      store.showToast(
        store.t("lists.max_entries_reached", { cap: MAX_DEVICE_CAMERAS }),
        true,
      );
      return;
    }
    next = [...current, cleanId];
  }
  const sameAsSys =
    sys.length <= MAX_DEVICE_CAMERAS &&
    next.length === sys.length &&
    next.every((id, i) => id === sys[i]);
  store.entity.stageDeviceSetting("camera_visible_entities", sameAsSys ? [] : next);

  if (!wantOn) {
    const rawCarousel = Array.isArray(store.state?.config?.camera_carousel_entities)
      ? store.state.config.camera_carousel_entities
          .map((c) => String(c || "").trim())
          .filter(Boolean)
      : [];
    if (rawCarousel.length > 0 && rawCarousel.includes(cleanId)) {
      const pruned = rawCarousel.filter((id) => next.includes(id));
      const sameAsVisible =
        pruned.length === next.length && pruned.every((id, i) => id === next[i]);
      store.entity.stageDeviceSetting(
        "camera_carousel_entities",
        pruned.length === 0 || sameAsVisible ? [] : pruned,
      );
    }
    if (getPinnedCameraOp(store) === cleanId) {
      setPinnedCameraOp(store, "");
    }
    const rawSsCam = String(store.state?.config?.screensaver_camera_entity || "").trim();
    if (rawSsCam === cleanId) {
      store.entity.stageDeviceSetting("screensaver_camera_entity", "");
    }
    const rawSsGrid = Array.isArray(store.state?.config?.screensaver_camera_grid_entities)
      ? store.state.config.screensaver_camera_grid_entities
          .map((c) => String(c || "").trim())
          .filter(Boolean)
      : [];
    if (rawSsGrid.length > 0 && rawSsGrid.includes(cleanId)) {
      const prunedGrid = rawSsGrid.filter((id) => next.includes(id));
      store.entity.stageDeviceSetting("screensaver_camera_grid_entities", prunedGrid);
    }
  }
}

export function reorderVisibleCamerasOp(
  store: StudioStoreContext,
  fromIndex: number,
  toIndex: number,
): void {
  const sys = getSystemCameraEntitiesOp(store);
  const current = getVisibleCamerasOp(store);
  if (
    fromIndex < 0 ||
    toIndex < 0 ||
    fromIndex >= current.length ||
    toIndex >= current.length ||
    fromIndex === toIndex
  ) {
    return;
  }
  const next = [...current];
  const [moved] = next.splice(fromIndex, 1);
  if (moved === undefined) return;
  next.splice(toIndex, 0, moved);
  const sameAsSys =
    sys.length <= MAX_DEVICE_CAMERAS &&
    next.length === sys.length &&
    next.every((id, i) => id === sys[i]);
  store.entity.stageDeviceSetting("camera_visible_entities", sameAsSys ? [] : next);
}

export function getCarouselCamerasOp(store: StudioStoreContext): string[] {
  const visible = getVisibleCamerasOp(store);
  if (visible.length === 0) return [];
  const raw = store.state?.config?.camera_carousel_entities;
  if (!Array.isArray(raw) || raw.length === 0) {
    return [...visible];
  }
  const filtered: string[] = [];
  for (const item of raw) {
    const id = String(item || "").trim();
    if (id && visible.includes(id) && !filtered.includes(id)) {
      filtered.push(id);
      if (filtered.length >= MAX_DEVICE_CAMERAS) break;
    }
  }
  return filtered.length > 0 ? filtered : [...visible];
}

export function toggleCarouselCameraOp(
  store: StudioStoreContext,
  entityId: string,
  forceEnabled?: boolean,
): void {
  const cleanId = String(entityId || "").trim();
  const visible = getVisibleCamerasOp(store);
  if (!cleanId || !visible.includes(cleanId)) return;
  const current = getCarouselCamerasOp(store);
  const idx = current.indexOf(cleanId);
  const currentlyOn = idx >= 0;
  const wantOn = forceEnabled !== undefined ? Boolean(forceEnabled) : !currentlyOn;
  if (wantOn === currentlyOn) return;

  let next: string[];
  if (!wantOn) {
    if (current.length <= 1) {
      store.showToast(
        store.t("common.keep_one_enabled", { noun: store.t("common.noun_camera") }),
        true,
      );
      return;
    }
    next = current.filter((id) => id !== cleanId);
  } else {
    if (current.length >= MAX_DEVICE_CAMERAS) {
      store.showToast(
        store.t("lists.max_entries_reached", { cap: MAX_DEVICE_CAMERAS }),
        true,
      );
      return;
    }
    next = [...current, cleanId];
  }
  const sameAsVisible =
    next.length === visible.length && next.every((id, i) => id === visible[i]);
  store.entity.stageDeviceSetting("camera_carousel_entities", sameAsVisible ? [] : next);
}

export function reorderCarouselCamerasOp(
  store: StudioStoreContext,
  fromIndex: number,
  toIndex: number,
): void {
  const visible = getVisibleCamerasOp(store);
  const current = getCarouselCamerasOp(store);
  if (
    fromIndex < 0 ||
    toIndex < 0 ||
    fromIndex >= current.length ||
    toIndex >= current.length ||
    fromIndex === toIndex
  ) {
    return;
  }
  const next = [...current];
  const [moved] = next.splice(fromIndex, 1);
  if (moved === undefined) return;
  next.splice(toIndex, 0, moved);
  const sameAsVisible =
    next.length === visible.length && next.every((id, i) => id === visible[i]);
  store.entity.stageDeviceSetting("camera_carousel_entities", sameAsVisible ? [] : next);
}

export function getPinnedCameraOp(store: StudioStoreContext): string {
  const visible = getVisibleCamerasOp(store);
  const raw = String(store.state?.config?.camera_pinned_entity || "").trim();
  return raw && visible.includes(raw) ? raw : "";
}

export function setPinnedCameraOp(store: StudioStoreContext, entityId: string): void {
  const cleanId = String(entityId || "").trim();
  const visible = getVisibleCamerasOp(store);
  const nextVal = cleanId && visible.includes(cleanId) ? cleanId : "";
  store.entity.stageDeviceSetting("camera_pinned_entity", nextVal);
  if (!nextVal) {
    const liveView = store.entity.getPref("camera_default_view")?.value;
    const cfgView = store.state?.config?.camera_default_view;
    const curView = String(liveView ?? cfgView ?? "grid").trim();
    if (curView === "pinned") {
      store.entity.stageDeviceSetting("camera_default_view", "grid");
    }
  }
}
