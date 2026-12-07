/**
 * Optimistic Device-Group Baseline & Pending-Entity Payload Overlays.
 *
 * Imports strictly leaf constants/types (`constants.ts`, `types.ts`) and `store-types.ts`.
 */

import {
  GROUP_BEHAVIOR_NON_PREF_KEYS,
  GROUP_DISPLAY_NON_PREF_KEYS,
  GROUP_DRIFT_EXEMPT_KEYS,
  GROUP_INTERFACE_NON_PREF_KEYS,
} from "../constants.js";
import type { EspHomeEntityItem, StudioStatePayload, SystemConfig } from "../types.js";
import {
  cleanPersistedStringList,
  isCatalogItemSupported,
  isStringListKey,
  mergePersistedWithBlankSlots,
  type PendingEntityEntry,
  STRING_LIST_KEYS,
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
  type StudioStoreContext,
} from "./store-types.js";

export {
  cleanPersistedStringList,
  isCatalogItemSupported,
  isStringListKey,
  mergePersistedWithBlankSlots,
  STRING_LIST_KEYS,
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
};

const BEHAVIOR_NON_PREF_KEY_SET = new Set<string>(GROUP_BEHAVIOR_NON_PREF_KEYS);
const DISPLAY_NON_PREF_KEY_SET = new Set<string>(GROUP_DISPLAY_NON_PREF_KEYS);
const INTERFACE_NON_PREF_KEY_SET = new Set<string>(GROUP_INTERFACE_NON_PREF_KEYS);

function activeGroupKeySet(
  grp: { include_display?: boolean; include_interface?: boolean },
  devicePrefs: ReadonlyArray<{ key: string; group_tier?: string | null }>,
): Set<string> {
  const keys = new Set<string>(BEHAVIOR_NON_PREF_KEY_SET);
  for (const p of devicePrefs) {
    if (p.group_tier === "behavior") keys.add(p.key);
    else if (p.group_tier === "display" && grp.include_display) keys.add(p.key);
    else if (p.group_tier === "interface" && grp.include_interface) keys.add(p.key);
  }
  if (grp.include_display) {
    for (const k of DISPLAY_NON_PREF_KEY_SET) keys.add(k);
  }
  if (grp.include_interface) {
    for (const k of INTERFACE_NON_PREF_KEY_SET) keys.add(k);
  }
  return keys;
}

function sameGroupControlVal(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (
    Array.isArray(a) ||
    (a && typeof a === "object") ||
    Array.isArray(b) ||
    (b && typeof b === "object")
  ) {
    return JSON.stringify(a) === JSON.stringify(b);
  }
  return String(a) === String(b);
}

function expandDevicePrefPatch(
  currentCfg: Record<string, unknown>,
  rawPatch: Record<string, unknown>,
): Record<string, unknown> {
  const expanded: Record<string, unknown> = { ...rawPatch };
  if (rawPatch.home_screen_enabled === false) {
    const effStart = String(rawPatch.start_screen ?? currentCfg.start_screen ?? "Home");
    if (effStart === "Home") {
      expanded.start_screen = "Time App";
    }
  }
  if (
    rawPatch.native_ble_tracking === true &&
    !("ble_auto_switch" in rawPatch) &&
    currentCfg.native_ble_tracking === false
  ) {
    expanded.ble_auto_switch = true;
  }
  return expanded;
}

export function computeExpandedDevicePatch(
  payload: StudioStatePayload,
  rawPatch: Record<string, unknown>,
): Record<string, unknown> {
  if (!rawPatch || Object.keys(rawPatch).length === 0) return {};
  const curCfg = (payload.config || {}) as Record<string, unknown>;
  const expanded = expandDevicePrefPatch(curCfg, rawPatch);
  const groups = payload.device_groups || [];
  const devicePrefs = payload.device_prefs || [];
  const supportedPrefKeys = new Set(devicePrefs.map((p) => p.key));
  const isRoaming = curCfg.is_roaming !== false;

  if ("device_group" in rawPatch) {
    const targetGrpId = String(rawPatch.device_group || "custom").trim() || "custom";
    expanded.device_group = targetGrpId;
    if (targetGrpId !== "custom") {
      const grp = groups.find((g) => g.id === targetGrpId);
      if (grp?.device_config) {
        const enforcedKeys = activeGroupKeySet(grp, devicePrefs);
        for (const [gk, gv] of Object.entries(grp.device_config)) {
          if (gk in rawPatch || gv === undefined || gv === null) continue;
          if (!enforcedKeys.has(gk)) continue;
          if ((gk === "sync_device_area" || gk === "area_follow_dwell_s") && !isRoaming) continue;
          if (
            BEHAVIOR_NON_PREF_KEY_SET.has(gk) ||
            DISPLAY_NON_PREF_KEY_SET.has(gk) ||
            INTERFACE_NON_PREF_KEY_SET.has(gk) ||
            supportedPrefKeys.has(gk)
          ) {
            expanded[gk] = gv;
          }
        }
      }
    }
  } else {
    const curGrpId = String(curCfg.device_group || "custom").trim() || "custom";
    if (curGrpId !== "custom") {
      const grp = groups.find((g) => g.id === curGrpId);
      if (grp?.device_config) {
        const enforcedKeys = activeGroupKeySet(grp, devicePrefs);
        for (const [ek, ev] of Object.entries(expanded)) {
          if (GROUP_DRIFT_EXEMPT_KEYS.has(ek)) continue;
          if ((ek === "sync_device_area" || ek === "area_follow_dwell_s") && !isRoaming) continue;
          if (
            enforcedKeys.has(ek) &&
            grp.device_config[ek] !== undefined &&
            !sameGroupControlVal(grp.device_config[ek], ev)
          ) {
            expanded.device_group = "custom";
            break;
          }
        }
      }
    }
  }
  return expanded;
}

export function overlayPendingDeviceSummariesOnSystemDevices(
  payload: StudioStatePayload,
  pendingPatchesBySubentry: ReadonlyMap<string, Record<string, unknown>>,
): void {
  if (!Array.isArray(payload.system_devices) || pendingPatchesBySubentry.size === 0) return;
  const groups = payload.device_groups || [];
  let changed = false;
  const nextDevices = payload.system_devices.map((dev) => {
    const rawPatch = pendingPatchesBySubentry.get(dev.subentry_id);
    if (!rawPatch || Object.keys(rawPatch).length === 0) return dev;
    let nextGrp: string | undefined;
    if ("device_group" in rawPatch) {
      nextGrp = String(rawPatch.device_group || "custom").trim() || "custom";
    } else if (dev.subentry_id === payload.subentry_id) {
      const exp = computeExpandedDevicePatch(payload, rawPatch);
      if ("device_group" in exp) {
        nextGrp = String(exp.device_group || "custom").trim() || "custom";
      }
    } else {
      const curGrpId = String(dev.device_group || "custom").trim() || "custom";
      if (curGrpId !== "custom") {
        const grp = groups.find((g) => g.id === curGrpId);
        if (grp?.device_config) {
          for (const [ek, ev] of Object.entries(rawPatch)) {
            if (GROUP_DRIFT_EXEMPT_KEYS.has(ek)) continue;
            if (
              grp.device_config[ek] !== undefined &&
              !sameGroupControlVal(grp.device_config[ek], ev)
            ) {
              nextGrp = "custom";
              break;
            }
          }
        }
      }
    }
    const hasRemote = "device_remote_group" in rawPatch;
    if (nextGrp === undefined && !hasRemote) return dev;
    changed = true;
    const nextGrpName =
      nextGrp !== undefined
        ? nextGrp === "custom"
          ? "Custom"
          : groups.find((g) => g.id === nextGrp)?.name || nextGrp
        : dev.device_group_name;
    return {
      ...dev,
      ...(nextGrp !== undefined ? { device_group: nextGrp, device_group_name: nextGrpName } : {}),
      ...(hasRemote
        ? { device_remote_group: String(rawPatch.device_remote_group || "area_auto") }
        : {}),
    };
  });
  if (changed) {
    payload.system_devices = nextDevices;
  }
}

export function overlayDevicePrefsOnSections(
  payload: StudioStatePayload,
  rawPatch: Record<string, unknown>,
  skipGroupExpansion = false,
): Record<string, unknown> {
  if (!rawPatch || Object.keys(rawPatch).length === 0) return {};
  const expanded = skipGroupExpansion
    ? { ...rawPatch }
    : computeExpandedDevicePatch(payload, rawPatch);

  payload.config = {
    ...payload.config,
    ...expanded,
  };
  if (
    ("device_group" in expanded || "device_remote_group" in expanded) &&
    payload.subentry_id
  ) {
    overlayPendingDeviceSummariesOnSystemDevices(
      payload,
      new Map([[payload.subentry_id, expanded]]),
    );
  }
  if (payload.device_prefs) {
    let prefsChanged = false;
    const nextPrefs = payload.device_prefs.map((p) => {
      if (p.key in expanded) {
        prefsChanged = true;
        return { ...p, value: expanded[p.key] };
      }
      return p;
    });
    if (prefsChanged) {
      payload.device_prefs = nextPrefs;
    }
  }
  if ("volume_step_size" in expanded && payload.speaker_volume) {
    const stepNum = Number(expanded.volume_step_size);
    if (Number.isFinite(stepNum) && stepNum > 0) {
      payload.speaker_volume = { ...payload.speaker_volume, step: stepNum };
    }
  }
  const sections = payload?.esphome?.sections;
  if (!sections) return expanded;
  let anySectionChanged = false;
  const nextSections = sections.map((sec) => {
    const items = sec.items || [];
    let secChanged = false;
    const nextItems = items.map((item) => {
      if (item.pref_key && item.pref_key in expanded) {
        const val = expanded[item.pref_key];
        const nextState = item.domain === "switch" ? (val ? "on" : "off") : String(val ?? "");
        if (item.state !== nextState) {
          secChanged = true;
          return { ...item, state: nextState };
        }
      }
      return item;
    });
    if (!secChanged) return sec;
    anySectionChanged = true;
    return { ...sec, items: nextItems };
  });
  if (anySectionChanged) {
    payload.esphome = {
      ...payload.esphome,
      sections: nextSections,
    };
  }
  return expanded;
}

export function patchEntityItemState(
  payload: StudioStatePayload,
  entityId: string,
  nextState: string,
): StudioStatePayload {
  const sections = payload.esphome?.sections;
  const matchesSpeaker = payload.speaker_volume?.entity_id === entityId;
  if (!sections && !matchesSpeaker) return payload;
  return {
    ...payload,
    ...(matchesSpeaker && payload.speaker_volume
      ? { speaker_volume: { ...payload.speaker_volume, state: nextState } }
      : {}),
    ...(sections
      ? {
          esphome: {
            ...payload.esphome,
            sections: sections.map((sec) => ({
              ...sec,
              items: (sec.items || []).map((it) =>
                it.entity_id === entityId ? { ...it, state: nextState } : it,
              ),
            })),
          },
        }
      : {}),
  };
}

function applyPendingToEntityItem(
  item: EspHomeEntityItem,
  pendingMap: Map<string, PendingEntityEntry>,
  payloadSubentryId: string,
): EspHomeEntityItem {
  if (!payloadSubentryId) return item;
  const pendingKey = `${payloadSubentryId}:${item.entity_id}`;
  const pending = pendingMap.get(pendingKey);
  if (!pending) return item;
  const curState = String(item.state ?? "");
  const sameNumeric =
    curState !== "" &&
    pending.state !== "" &&
    Number.isFinite(Number(curState)) &&
    Number.isFinite(Number(pending.state)) &&
    Number(curState) === Number(pending.state);
  if (pending.inFlightCount === 0 && (curState === pending.state || sameNumeric)) {
    pendingMap.delete(pendingKey);
    return item;
  }
  return { ...item, state: pending.state };
}

export function overlayPendingEntityStates(
  payload: StudioStatePayload,
  pendingMap: Map<string, PendingEntityEntry>,
): void {
  const now = Date.now();
  for (const [pendingKey, entry] of pendingMap.entries()) {
    if (entry.inFlightCount === 0 && entry.expires <= now) {
      pendingMap.delete(pendingKey);
    }
  }
  if (pendingMap.size === 0) return;
  const payloadSubId = String(payload.subentry_id || "");
  if (payload.speaker_volume) {
    payload.speaker_volume = applyPendingToEntityItem(
      payload.speaker_volume,
      pendingMap,
      payloadSubId,
    );
  }
  const sections = payload?.esphome?.sections;
  if (!sections || pendingMap.size === 0) return;
  payload.esphome = {
    ...payload.esphome,
    sections: sections.map((sec) => ({
      ...sec,
      items: (sec.items || []).map((item) =>
        applyPendingToEntityItem(item, pendingMap, payloadSubId),
      ),
    })),
  };
}

export function overlayPendingBlankListSlots(
  store: Pick<StudioStoreContext, "pendingBlankListSlots">,
  payload: StudioStatePayload,
  prevSysConfig?: SystemConfig,
): void {
  if (!payload.system_config) return;
  let mutated = false;
  const nextSys: SystemConfig = { ...payload.system_config };
  for (const key of STRING_LIST_KEYS) {
    const wantBlanks = store.pendingBlankListSlots[key] || 0;
    if (wantBlanks <= 0) continue;
    const maxItems = STRING_LIST_MAX_ITEMS[key];
    const base = Array.isArray(nextSys[key]) ? nextSys[key] : [];
    const { uiList, clampedBlankCount } = mergePersistedWithBlankSlots(
      base,
      wantBlanks,
      maxItems,
      prevSysConfig?.[key],
    );
    store.pendingBlankListSlots[key] = clampedBlankCount;
    nextSys[key] = uiList;
    mutated = true;
  }
  if (mutated) {
    payload.system_config = nextSys;
  }
}
