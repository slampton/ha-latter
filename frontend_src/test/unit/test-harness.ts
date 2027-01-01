/**
 * Shared headless StudioStore harness & pure template inspection helpers for unit tests.
 */

import { nothing, type ReactiveController, type ReactiveControllerHost } from "../../src/lib/lit.js";
import { STUDIO_REV } from "../../src/protocol-schema.js";
import { StudioStore } from "../../src/state/store.js";
import type { DeviceGroup, HomeAssistant, StudioStatePayload } from "../../src/types.js";

export function flattenTemplate(node: unknown): string {
  if (node === null || node === undefined || node === nothing) return "";
  if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
    return String(node);
  }
  if (Array.isArray(node)) return node.map(flattenTemplate).join("");
  if (typeof node === "object") {
    const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
    if (Array.isArray(tpl.strings)) {
      let out = "";
      for (let i = 0; i < tpl.strings.length; i += 1) {
        out += tpl.strings[i] ?? "";
        if (Array.isArray(tpl.values) && i < tpl.values.length) {
          out += flattenTemplate(tpl.values[i]);
        }
      }
      return out;
    }
  }
  return "";
}

export function flattenWithDirectives(node: unknown): string {
  if (node === null || node === undefined || node === nothing) return "";
  if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
    return String(node);
  }
  if (Array.isArray(node)) return node.map(flattenWithDirectives).join("");
  if (typeof node === "object") {
    const tpl = node as {
      strings?: readonly string[];
      values?: readonly unknown[];
    };
    if (Array.isArray(tpl.strings)) {
      let out = "";
      for (let i = 0; i < tpl.strings.length; i += 1) {
        out += tpl.strings[i] ?? "";
        if (Array.isArray(tpl.values) && i < tpl.values.length) {
          out += flattenWithDirectives(tpl.values[i]);
        }
      }
      return out;
    }
    if (Array.isArray(tpl.values)) {
      if (tpl.values.length === 1) {
        return flattenWithDirectives(tpl.values[0]);
      }
      if (tpl.values.length === 2 && typeof tpl.values[1] === "function") {
        return flattenWithDirectives((tpl.values[1] as () => unknown)());
      }
      if (
        tpl.values.length === 3 &&
        Array.isArray(tpl.values[0]) &&
        typeof tpl.values[2] === "function"
      ) {
        const items = tpl.values[0] as unknown[];
        const templateFn = tpl.values[2] as (item: unknown, idx: number) => unknown;
        return items.map((item, idx) => flattenWithDirectives(templateFn(item, idx))).join("");
      }
      return flattenWithDirectives(tpl.values);
    }
  }
  return "";
}

export function findClickHandlerForId(node: unknown, idAttr: string): (() => void) | null {
  if (!node || typeof node !== "object") return null;
  if (Array.isArray(node)) {
    for (const item of node) {
      const found = findClickHandlerForId(item, idAttr);
      if (found) return found;
    }
    return null;
  }
  const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
  if (Array.isArray(tpl.strings) && Array.isArray(tpl.values)) {
    for (let i = 0; i < tpl.strings.length; i += 1) {
      if (tpl.strings[i]?.includes(`id="${idAttr}"`) && typeof tpl.values[i] === "function") {
        return tpl.values[i] as () => void;
      }
    }
    for (const v of tpl.values) {
      const found = findClickHandlerForId(v, idAttr);
      if (found) return found;
    }
  }
  return null;
}

export interface HeadlessStoreHarness {
  store: StudioStore;
  wsLog: Array<Record<string, unknown>>;
  updateCount: () => number;
  resetUpdates: () => void;
}

export function createMockHost(): ReactiveControllerHost & HTMLElement {
  const controllers = new Set<ReactiveController>();
  const host: ReactiveControllerHost & { isConnected: boolean } = {
    isConnected: true,
    addController(c) {
      controllers.add(c);
    },
    removeController(c) {
      controllers.delete(c);
    },
    requestUpdate() {},
    updateComplete: Promise.resolve(true),
  };
  return host as unknown as ReactiveControllerHost & HTMLElement;
}

export function createHeadlessStore(initialPayload?: Partial<StudioStatePayload>): HeadlessStoreHarness {
  let updates = 0;
  const controllers = new Set<ReactiveController>();
  const host: ReactiveControllerHost & { isConnected: boolean } = {
    isConnected: true,
    addController(c) {
      controllers.add(c);
    },
    removeController(c) {
      controllers.delete(c);
    },
    requestUpdate() {
      updates += 1;
    },
    updateComplete: Promise.resolve(true),
  };

  const wsLog: Array<Record<string, unknown>> = [];
  const store = new StudioStore(host as ReactiveControllerHost & HTMLElement);
  const hass: HomeAssistant = {
    locale: { language: "en", time_format: "am_pm" },
    config: { unit_system: { length: "km" }, time_zone: "UTC", version: "2026.11.2" },
    themes: { darkMode: false },
    states: {},
    connection: {
      subscribeMessage: async () => () => {},
    },
    callWS: async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
      wsLog.push(structuredClone(msg));
      if (msg.type === "latter/device/command" && msg.command === "save_device_config") {
        const nextRev = (store.state?.device_config_rev ?? 1) + 1;
        return structuredClone({
          ...(store.state || {}),
          subentry_id: String(msg.subentry_id || ""),
          device_config_rev: nextRev,
        }) as T;
      }
      if (msg.type === "latter/system/command" && msg.command === "save_system_config") {
        const nextSysRev = (store.state?.system_config_rev ?? 1) + 1;
        return structuredClone({
          ...(store.state || {}),
          system_config_rev: nextSysRev,
        }) as T;
      }
      return structuredClone(store.state) as T;
    },
  };
  store.setHass(hass);

  const defaultGroups: DeviceGroup[] = [
    {
      id: "wall_panels",
      name: "Wall & Desk Panels",
      description: "Stationary panels",
      builtin: true,
      include_display: false,
      include_interface: false,
      device_config: {
        wake_word_mode: "always_on",
        auto_brightness_mode: "ambient_light",
        day_brightness: 90,
        night_brightness: 35,
        bedtime_brightness: 15,
      },
    },
    {
      id: "pocket_carry",
      name: "Pocket Carry",
      description: "Pocket carry",
      builtin: true,
      include_display: false,
      include_interface: false,
      device_config: {
        wake_word_mode: "docked_only",
        tap_to_wake: "docked_only",
        pickup_to_wake: "disabled",
      },
    },
  ];

  const basePayload: StudioStatePayload = {
    subentry_id: "sub_desk",
    title: "Desk Assistant",
    version: "0.9.0",
    studio_rev: STUDIO_REV,
    system_config_rev: 3,
    device_config_rev: 7,
    system_info: {
      ha_version: "2026.11.2",
      integration_version: "0.9.0",
      min_protocol_rev: 1,
      supported_protocol_rev: 1,
      studio_rev: STUDIO_REV,
    },
    internal_logs: [],
    system_devices: [
      {
        subentry_id: "sub_desk",
        device_slug: "desk_assistant",
        title: "Desk Assistant",
        model_label: "Desk Assistant 4.0\"",
        area_id: "harbor_studio",
        has_assigned_area: true,
        area_label: "Harbor Studio",
        status_code: "online",
        status_label: "Online",
        is_online: true,
        kind: "device",
        has_battery: false,
        has_imu: false,
        hw_jpeg: true,
        is_roaming: false,
        device_group: "wall_panels",
        device_remote_group: "area_auto",
        device_group_name: "Wall & Desk Panels",
        assigned_person: "",
        active_area_name: "Harbor Studio",
        is_latter_native: true,
        battery_level: null,
        is_charging: false,
        is_usb_connected: true,
        wifi_rssi: -49,
        ip_address: "192.168.10.24",
        has_ble: true,
        ble_tracked: false,
        ble_survey_rows: [],
        ble_packets_seen: 0,
        is_current: true,
      },
      {
        subentry_id: "sub_pocket",
        device_slug: "pocket_assistant",
        title: "Pocket Assistant",
        model_label: "Pocket Assistant 1.75\"",
        area_id: "kitchen",
        has_assigned_area: false,
        area_label: "Kitchen (Roaming)",
        status_code: "offline",
        status_label: "Sleeping",
        is_online: false,
        kind: "device",
        has_battery: true,
        has_imu: true,
        hw_jpeg: false,
        is_roaming: true,
        device_group: "pocket_carry",
        device_remote_group: "area_auto",
        device_group_name: "Pocket Carry",
        assigned_person: "person.alex",
        active_area_name: "Kitchen",
        is_latter_native: true,
        battery_level: 82,
        is_charging: false,
        is_usb_connected: false,
        wifi_rssi: null,
        ip_address: "192.168.10.31",
        has_ble: true,
        ble_tracked: true,
        ble_survey_rows: [],
        ble_packets_seen: 12,
        is_current: false,
      },
      {
        subentry_id: "sub_tag",
        device_slug: "alex_phone",
        title: "Alex's Phone",
        model_label: "Pixel 9 Pro (HA Companion App)",
        area_id: "kitchen",
        has_assigned_area: false,
        area_label: "Kitchen (Roaming)",
        status_code: "online",
        status_label: "Online",
        is_online: true,
        kind: "ble_tag",
        ble_category: "phone",
        has_battery: false,
        is_roaming: true,
        device_group: "",
        device_remote_group: "",
        device_group_name: "Phones",
        assigned_person: "person.alex",
        active_area_name: "Kitchen",
        is_latter_native: false,
        battery_level: null,
        is_charging: false,
        is_usb_connected: false,
        wifi_rssi: null,
        ip_address: "",
        has_ble: true,
        ble_tracked: true,
        ble_survey_rows: [],
        ble_packets_seen: 42,
        is_current: false,
      },
    ],
    issues: [],
    ble_proxy_count: 2,
    discovered_ble_devices: [],
    device_groups: defaultGroups,
    system_config: {
      weather_entity: "weather.harbor",
      alarm_entities: [],
      thermostat_entities: [],
      lock_entities: [],
      garage_entities: [],
      vacuum_entities: [],
      broadcast_speakers: ["media_player.kitchen_speaker"],
      broadcast_phrases: ["Dinner is ready"],
      camera_entities: ["camera.front_entry"],
      remotes_list: [],
      remote_groups: [],
      volume_overrides: [],
      calendar_entities: [],
      custom_colors: [],
      doorbell_noise_reduction: "strong",
    },
    capabilities: { hw_jpeg: true },
    config: {
      device_slug: "desk_assistant",
      kind: "device",
      is_roaming: false,
      device_group: "wall_panels",
      wake_word_mode: "always_on",
      do_not_disturb: false,
      bedtime_active: false,
      start_screen: "home",
      home_screen_enabled: true,
    },
    device_prefs: [
      {
        key: "do_not_disturb",
        label: "Do not disturb",
        section: "power",
        group_tier: null,
        domain: "switch",
        value: false,
      },
      {
        key: "bedtime_active",
        label: "Bedtime mode",
        section: "power",
        group_tier: null,
        domain: "switch",
        value: false,
      },
      {
        key: "wake_word_mode",
        label: "Wake word mode",
        section: "voice",
        group_tier: "behavior",
        domain: "select",
        value: "always_on",
        options: ["always_on", "docked_only", "disabled"],
      },
      {
        key: "clock_face",
        label: "Clock face",
        section: "interface",
        group_tier: "interface",
        domain: "select",
        value: "minimal_digital",
      },
    ],
    esphome: { sections: [] },
    live: {},
    ...initialPayload,
  };

  store.ingestPayload(basePayload, false);
  updates = 0;
  return {
    store,
    wsLog,
    updateCount: () => updates,
    resetUpdates: () => {
      updates = 0;
    },
  };
}

