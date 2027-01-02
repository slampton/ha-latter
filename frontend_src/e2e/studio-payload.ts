/**
 * `STUDIO_REV = 94` `StudioStatePayload` Builder for Playwright E2E & QueryBus Golden Parity.
 *
 * Emits per-device `prefs` on `system_devices` items (`{}` on `ble_tag`) matching Wave 4
 * client-derived Batch Controls (`groups_controls.py` & `system_controls` deleted).
 */

import type { StudioStatePayload } from "../src/types.js";
import {
  buildDevicePrefsForRecord,
  type MockDeviceRecord,
  type MockHubState,
} from "./studio-fixtures.js";

export interface BuildPayloadOptions {
  includeLogs?: boolean;
  includeCatalog?: boolean;
  includeDiscoveredBle?: boolean;
}

export function buildPayloadFromHub(
  hub: MockHubState,
  requestedSubentryId?: string | null,
  includeLogsOrOpts: boolean | BuildPayloadOptions = false,
): StudioStatePayload {
  const opts: BuildPayloadOptions =
    typeof includeLogsOrOpts === "boolean"
      ? { includeLogs: includeLogsOrOpts }
      : includeLogsOrOpts;
  const includeLogs = Boolean(opts.includeLogs);
  const includeCatalog = opts.includeCatalog !== false;
  const includeDiscoveredBle = opts.includeDiscoveredBle !== false;
  const activeId =
    requestedSubentryId && hub.devices[requestedSubentryId]
      ? requestedSubentryId
      : hub.deviceOrder[0] || "";
  const rec = activeId ? hub.devices[activeId] : undefined;
  const systemDevices = hub.deviceOrder
    .map((id) => hub.devices[id])
    .filter((d): d is MockDeviceRecord => Boolean(d))
    .map((d) => {
      const winRow = (d.entry.ble_survey_rows || []).find((r) => r.is_winner);
      const pinnedCount =
        d.entry.kind === "ble_tag"
          ? 0
          : Array.isArray(d.config.pinned_items)
            ? d.config.pinned_items.length
            : 0;
      const prefs: Record<string, unknown> =
        d.entry.kind === "ble_tag" ? {} : structuredClone(d.config);
      return {
        ...structuredClone(d.entry),
        device_config_rev: d.deviceConfigRev,
        pinned_count: pinnedCount,
        prefs,
        ble_winning_rssi:
          winRow && typeof winRow.effective_rssi === "number"
            ? Math.round(winRow.effective_rssi)
            : null,
        ble_winning_distance_m:
          winRow && typeof winRow.distance_m === "number" ? winRow.distance_m : null,
        is_current: d.entry.subentry_id === activeId,
      };
    });

  const fullPayload: StudioStatePayload = {
    type: "state",
    subentry_id: rec ? activeId : "",
    title: rec ? rec.entry.title : "",
    version: "0.9.0",
    studio_rev: hub.studioRev,
    system_config_rev: hub.systemConfigRev,
    device_config_rev: rec ? rec.deviceConfigRev : 0,
    session: structuredClone(hub.session),
    subscribed_resources: ["system", ...(rec ? [`device/${activeId}`] : [])],
    system_info: {
      ha_version: "2026.12.2",
      integration_version: "0.9.0",
      min_protocol_rev: 3,
      supported_protocol_rev: 3,
      studio_rev: hub.studioRev,
    },
    internal_logs: includeLogs
      ? [
          {
            ts: "2026-11-21T19:00:00Z",
            level: "INFO",
            source: "coordinator",
            message: "Synchronized Protocol v1 payload for desk_assistant",
          },
        ]
      : [],
    system_devices: systemDevices,
    issues: structuredClone(hub.issues),
    ble_proxy_count: hub.bleProxyCount,
    ble_area_signatures: structuredClone(hub.bleSignatures),
    discovered_latter_devices: structuredClone(hub.discoveredLatter),
    ignored_latter_devices: structuredClone(hub.ignoredLatter),
    discovered_ble_devices: [
      {
        target_address: "FE:ED:00:11:22:33",
        title: "Backpack Beacon",
        kind: "iBeacon",
        is_tracker: true,
        rssi: -64,
        area_name: "Entryway",
      },
    ],
    device_groups: structuredClone(hub.deviceGroups),
    system_config: structuredClone(hub.systemConfig),
    has_security_pin: hub.hasSecurityPin,
    wallpaper_token: 1,
    photo_collections: structuredClone(hub.collections),
    photo_library_counts: {
      __all__: hub.photos.length,
      __defaults__: hub.photos.filter((p) => p.kind !== "uploaded").length,
      __uploads__: hub.photos.filter((p) => p.kind === "uploaded").length,
      __uncategorized__: hub.photos.filter(
        (p) => p.kind === "uploaded" && !(p.collections || []).length,
      ).length,
    },
    catalog: {
      areas: [
        { id: "harbor_studio", name: "Harbor Studio" },
        { id: "kitchen", name: "Kitchen" },
        { id: "entryway", name: "Entryway" },
      ],
      persons: [
        { id: "person.alex", name: "Alex" },
        { id: "person.sam", name: "Sam" },
      ],
      ha_users: [{ id: "user_operator_alex", name: "Alex" }],
      ma_speakers: [
        {
          id: "media_player.kitchen_speaker",
          name: "Kitchen Speaker (media_player.kitchen_speaker)",
          area_name: "Kitchen",
        },
        {
          id: "media_player.studio_monitors",
          name: "Studio Monitors (media_player.studio_monitors)",
          area_name: "Harbor Studio",
        },
        {
          id: "media_player.patio_horn",
          name: "Patio Speaker (media_player.patio_horn)",
          area_name: "Patio",
        },
      ],
      ma_players: [
        { id: "media_player.desk_assistant_ma", name: "Desk Assistant MA", area_name: "Harbor Studio" },
      ],
      remotes: [
        {
          id: "remote.studio_display",
          name: "Studio Display (remote.studio_display)",
          area_name: "Harbor Studio",
        },
      ],
      volume_targets: [{ id: "media_player.studio_avr", name: "Studio AVR", area_name: "Harbor Studio" }],
      alarms: [{ id: "alarm_control_panel.perimeter", name: "Perimeter Alarm" }],
      cameras: [
        {
          id: "camera.front_entry",
          name: "Front Entry (camera.front_entry)",
          area_name: "Entryway",
          stream_kind: "rtsp",
          has_audio: true,
          has_talkback: true,
          is_doorbell: true,
        },
        {
          id: "camera.courtyard",
          name: "Courtyard Wide Channel (camera.courtyard)",
          area_name: "Entryway",
          stream_kind: "mjpeg",
          has_audio: true,
          is_doorbell: false,
        },
        {
          id: "camera.workshop",
          name: "Workshop Bench (camera.workshop)",
          area_name: "Harbor Studio",
          stream_kind: "snapshot",
        },
      ],
      climates: [{ id: "climate.main_zone", name: "Main Zone", area_name: "Harbor Studio" }],
      locks: [
        { id: "lock.front_entry", name: "Front Entry Lock (lock.front_entry)", area_name: "Entryway" },
      ],
      garages: [
        { id: "cover.main_garage", name: "Main Garage (cover.main_garage)", area_name: "Entryway" },
      ],
      vacuums: [{ id: "vacuum.studio_bot", name: "Studio Bot", area_name: "Harbor Studio" }],
      weathers: [{ id: "weather.harbor", name: "Harbor Weather" }],
      calendars: [{ id: "calendar.team_schedule", name: "Team Schedule" }],
      shortcut_entities: [
        {
          id: "light.kitchen_island",
          name: "Kitchen Island",
          domain: "light",
          device_class: "",
          icon: "mdi:ceiling-light",
          area_name: "Kitchen",
        },
        {
          id: "light.kitchen_pendant",
          name: "Kitchen Island Pendant",
          domain: "light",
          device_class: "",
          icon: "mdi:lamp",
          area_name: "Kitchen",
        },
        {
          id: "scene.evening_focus",
          name: "Evening Focus",
          domain: "scene",
          device_class: "",
          icon: "mdi:shimmer",
          area_name: "Harbor Studio",
        },
        {
          id: "lock.front_entry",
          name: "Front Entry Lock",
          domain: "lock",
          device_class: "",
          icon: "mdi:lock",
          area_name: "Entryway",
        },
        {
          id: "sensor.harbor_temp",
          name: "Harbor Temperature",
          domain: "sensor",
          device_class: "temperature",
          icon: "mdi:thermometer",
          area_name: "Harbor Studio",
        },
      ],
      illuminance_sensors: structuredClone(hub.illuminanceSensors),
      area_entities: {
        harbor_studio: [
          { id: "scene.evening_focus", name: "Evening Focus", domain: "scene" },
          { id: "climate.main_zone", name: "Main Zone", domain: "climate" },
          { id: "media_player.studio_monitors", name: "Studio Monitors", domain: "media_player" },
        ],
        kitchen: [
          { id: "light.kitchen_island", name: "Kitchen Island", domain: "light" },
          { id: "light.kitchen_pendant", name: "Kitchen Island Pendant", domain: "light" },
        ],
        entryway: [
          { id: "lock.front_entry", name: "Front Entry Lock", domain: "lock" },
          { id: "cover.main_garage", name: "Main Garage", domain: "cover" },
        ],
      },
    },
    capabilities: rec ? structuredClone(rec.capabilities) : {},
    config: rec ? structuredClone(rec.config) : {},
    device_prefs: rec ? buildDevicePrefsForRecord(rec) : [],
    quick_actions:
      !rec || rec.entry.kind === "ble_tag"
        ? []
        : [
            {
              key: "find_my",
              device_command: "find_my",
              label: "Find my Device",
              domain: "button",
              state: rec.entry.is_online ? "2026-11-21T18:00:00Z" : "unavailable",
            },
            {
              key: "trigger_va",
              device_command: "trigger_va",
              label: "Trigger voice assistant",
              domain: "button",
              state: rec.entry.is_online ? "unknown" : "unavailable",
            },
            {
              key: rec.live.screensaver_active ? "deactivate_screensaver" : "activate_screensaver",
              device_command: rec.live.screensaver_active
                ? "deactivate_screensaver"
                : "activate_screensaver",
              label: rec.live.screensaver_active ? "Exit screensaver" : "Activate screensaver",
              domain: "button",
              state: rec.entry.is_online ? "unknown" : "unavailable",
            },
            {
              key: "restart",
              device_command: "restart",
              label: "Restart Device",
              domain: "button",
              state: rec.entry.is_online ? "unknown" : "unavailable",
              device_class: "restart",
            },
          ],
    speaker_volume:
      !rec || rec.entry.kind === "ble_tag" || rec.speakerless
        ? null
        : {
            entity_id: `media_player.${rec.nodeName}_media_player`,
            domain: "number",
            name: "Built-in Speaker Volume",
            state: rec.entry.is_online ? "65" : "unavailable",
            min: 0,
            max: 100,
            step: 5,
            unit: "%",
          },
    esphome: rec
      ? {
          device: {
            node_name: rec.nodeName,
            model: rec.entry.model_label,
            sw_version: rec.swVersion,
            mac: rec.mac,
          },
          sections:
            rec.entry.kind === "ble_tag"
              ? []
              : [
                  {
                    id: "network",
                    title: "Network",
                    items: [
                      {
                        entity_id: `update.${rec.nodeName}_firmware`,
                        domain: "update",
                        name: "Firmware",
                        state: "off",
                      },
                    ],
                  },
                  {
                    id: "voice",
                    title: "Voice",
                    items: [
                      {
                        entity_id: `select.${rec.nodeName}_wake_word`,
                        domain: "select",
                        key: "wake_word",
                        name: "Wake word",
                        state: "Okay Nabu",
                        options: ["Okay Nabu", "Hey Jarvis"],
                      },
                    ],
                  },
                ],
        }
      : { device: {}, sections: [] },
    device_photo_previews: rec
      ? {
          wallpaper: {
            mode: String(rec.config.wallpaper_mode || "off"),
            collection: String(rec.config.wallpaper_collection || ""),
            collection_name: "",
            total_count: hub.photos.length,
            previews: hub.photos.slice(0, 5).map((p) => ({
              id: p.id,
              name: p.name,
              ...(p.kind !== undefined ? { kind: p.kind } : {}),
              ...(p.thumb_url !== undefined ? { thumb_url: p.thumb_url } : {}),
            })),
          },
          screensaver: {
            mode: String(rec.config.screensaver_photo_mode || "off"),
            collection: String(rec.config.screensaver_photo_collection || ""),
            collection_name: "",
            total_count: hub.photos.length,
            previews: hub.photos.slice(0, 5).map((p) => ({
              id: p.id,
              name: p.name,
              ...(p.kind !== undefined ? { kind: p.kind } : {}),
              ...(p.thumb_url !== undefined ? { thumb_url: p.thumb_url } : {}),
            })),
          },
        }
      : null,
    links: rec
      ? {
          entry_id: "entry_latter_hub",
          esphome_device_id: `esp_${rec.nodeName}`,
          latter_device_id: `latter_${rec.nodeName}`,
        }
      : {
          entry_id: "entry_latter_hub",
          esphome_device_id: "",
          latter_device_id: "",
        },
    live: rec
      ? {
          ...structuredClone(rec.live),
          area_presence_grid: structuredClone(hub.areaPresence),
        }
      : {
          area_presence_grid: structuredClone(hub.areaPresence),
        },
  };

  if (!includeCatalog) {
    delete (fullPayload as unknown as Record<string, unknown>).catalog;
  }
  if (!includeDiscoveredBle) {
    delete (fullPayload as unknown as Record<string, unknown>).discovered_ble_devices;
  }

  return fullPayload;
}
