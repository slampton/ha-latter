"""Studio WebSocket endpoints, subscribe diet, 250 ms survey delta, panel lifecycle, and TS store/client tests."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
import tempfile
from typing import Any
import unittest

from homeassistant.components import frontend, panel_custom
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import CoreState
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.const import CONF_PINNED_ITEMS, STUDIO_REV
from custom_components.latter.hub_registry import async_save_global_config, get_domain_data
from custom_components.latter.presence.ble_fabric import get_ble_fabric
from custom_components.latter.studio import panel as studio_panel
from custom_components.latter.studio.commands import _bind_subscription_cleanup
from custom_components.latter.studio.domains.common import log_studio_event
from custom_components.latter.studio.panel import (
    async_register_studio_icon_module,
    async_register_studio_panel,
    async_unregister_studio_panel,
    content_digest,
)
from custom_components.latter.wallpapers.store import delete_photo
from tests.conftest import (
    LATTER_DIR,
    NODE_BIN as NODE,
    run_studio_node_esm as _run_node_esm,
)
from tests.helpers import (
    ensure_area,
    flush_debouncers,
    get_extra_js_urls,
    make_jpeg_bytes,
    prepare_latter_dependencies,
    save_test_photo_bytes,
)
from tests.helpers.ha_setup import make_studio_ws


@unittest.skipUnless(NODE, "node is not installed")
class TestStudioFrontendAndWsClientLogic(unittest.TestCase):
    """Node ESM tests for StudioWsClient, StudioStore, optimistic overlay, formatters, catalogs, and 7,447 MDI icons."""

    def test_pending_state_overlay_and_quick_action_ordering(self) -> None:
        got = _run_node_esm(
            """
            globalThis.document ??= { createTreeWalker: () => ({}), createComment: () => ({}) };
            import { overlayPendingEntityStates } from "./src/state/group-overlay.js";
            const { sortQuickActionButtons } = await import("./src/components/controls/entity-adapters.js");
            const pending = new Map();
            const payload = (state) => ({
              subentry_id: "sub_x",
              esphome: { sections: [{ id: "voice", title: "voice", items: [{ entity_id: "select.x_wake_word_mode", domain: "select", name: "Wake word mode", state }] }] },
            });
            const out = {};
            pending.set("sub_x:select.x_wake_word_mode", { subentryId: "sub_x", state: "always_on", previousValue: "disabled", seq: 1, inFlightCount: 0, expires: Date.now() + 5000 });
            let p = payload("disabled");
            overlayPendingEntityStates(p, pending);
            out.staleAnswer = p.esphome.sections[0].items[0].state;
            out.stillPending = pending.size;
            p = payload("always_on");
            overlayPendingEntityStates(p, pending);
            out.confirmed = p.esphome.sections[0].items[0].state;
            out.clearedAfterConfirm = pending.size;
            pending.set("sub_x:number.x_volume", { subentryId: "sub_x", state: "70", previousValue: "50", seq: 2, inFlightCount: 0, expires: Date.now() + 5000 });
            p = { subentry_id: "sub_x", esphome: { sections: [{ id: "sound", title: "sound", items: [{ entity_id: "number.x_volume", domain: "number", name: "Volume", state: "70.0" }] }] } };
            overlayPendingEntityStates(p, pending);
            out.numericMatch = pending.size;
            pending.set("sub_x:select.x_wake_word_mode", { subentryId: "sub_x", state: "always_on", previousValue: "disabled", seq: 3, inFlightCount: 0, expires: Date.now() - 1 });
            p = payload("disabled");
            overlayPendingEntityStates(p, pending);
            out.expired = [p.esphome.sections[0].items[0].state, pending.size];
            const shuffled = [
              {
                entity_id: "button.pocket_assistant_actions_restart_device",
                domain: "button",
                name: "Restart Device",
                state: "unknown",
              },
              {
                entity_id: "button.pocket_assistant_actions_hibernate_device",
                domain: "button",
                name: "Hibernate Device",
                state: "unknown",
              },
              {
                entity_id: "button.pocket_assistant_actions_activate_screensaver",
                domain: "button",
                name: "Activate Screensaver",
                state: "unavailable",
              },
              {
                entity_id: "button.pocket_assistant_actions_trigger_voice_assistant",
                domain: "button",
                name: "Trigger Voice Assistant",
                state: "unknown",
              },
              {
                entity_id: "button.pocket_assistant_actions_find_my_device",
                domain: "button",
                name: "Find My Device",
                state: "2026-11-12T18:00:00+00:00",
              },
            ];
            out.sortedActions = sortQuickActionButtons(shuffled).map((it) => it.entity_id);
            process.stdout.write(JSON.stringify(out));
            """
        )
        self.assertEqual(got["staleAnswer"], "always_on")
        self.assertEqual(got["stillPending"], 1)
        self.assertEqual(got["confirmed"], "always_on")
        self.assertEqual(got["clearedAfterConfirm"], 0)
        self.assertEqual(got["numericMatch"], 0)
        self.assertEqual(got["expired"], ["disabled", 0])
        self.assertEqual(
            got["sortedActions"],
            [
                "button.pocket_assistant_actions_find_my_device",
                "button.pocket_assistant_actions_trigger_voice_assistant",
                "button.pocket_assistant_actions_activate_screensaver",
                "button.pocket_assistant_actions_hibernate_device",
                "button.pocket_assistant_actions_restart_device",
            ],
        )

    def test_xhr_bearer_header_preflight_refresh_and_401_retry(self) -> None:
        got = _run_node_esm(
            """
            import { StudioWsClient } from "./src/api/ws-client.js";
            const wsCalls = [];
            const xhrLog = [];
            let nextResponses = [];
            globalThis.XMLHttpRequest = class MockXHR {
              constructor() { this.headers = {}; this.upload = {}; this.status = 0; this.response = null; this.responseType = ""; }
              open(method, url) { this.method = method; this.url = url; }
              setRequestHeader(k, v) { this.headers[k] = v; }
              send(form) {
                const step = nextResponses.shift() || { status: 200, body: { ok: true } };
                xhrLog.push({ method: this.method, url: this.url, auth: this.headers.Authorization || "", name: form.get("name"), collectionId: form.get("collection_id") });
                if (this.upload && this.upload.onprogress) this.upload.onprogress({ lengthComputable: true, loaded: 50, total: 100 });
                this.status = step.status;
                this.response = step.body;
                this.onload();
              }
            };
            let refreshCalls = 0;
            const auth = {
              data: { access_token: "tok_live" },
              expired: false,
              async refreshAccessToken() { refreshCalls += 1; auth.expired = false; auth.data.access_token = `tok_refreshed_${refreshCalls}`; },
            };
            const client = new StudioWsClient(() => {});
            client.setHass({ auth, async callWS(msg) { wsCalls.push(msg.type); throw new Error(`Unexpected WS call: ${msg.type}`); } });
            const file = new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "crater.png", { type: "image/png" });
            const progress = [];
            nextResponses = [{ status: 200, body: { ok: true, photo_id: "photo:crater_1a2b3c" } }];
            const sysRes = await client.uploadWallpaperMultipart({ file, name: "Crater", onProgress: (p) => progress.push(p) });
            auth.expired = true;
            nextResponses = [{ status: 200, body: { ok: true, photo_id: "photo:crater_2b3c4d" } }];
            const colRes = await client.uploadWallpaperMultipart({ file, collectionId: "col_trips" });
            nextResponses = [{ status: 401, body: null }, { status: 200, body: { ok: true, photo_id: "photo:retry_ok" } }];
            const skewRes = await client.uploadWallpaperMultipart({ file });
            nextResponses = [{ status: 401, body: null }, { status: 401, body: null }];
            let persistentErr = "";
            try { await client.uploadWallpaperMultipart({ file }); } catch (err) { persistentErr = err.message; }
            process.stdout.write(JSON.stringify({ wsCalls, refreshCalls, progress, sysRes, colRes, skewRes, persistentErr, xhrCount: xhrLog.length }));
            """
        )
        self.assertEqual(got["wsCalls"], [])
        self.assertEqual(got["refreshCalls"], 3)
        self.assertEqual(got["progress"], [50, 100])
        self.assertEqual(got["sysRes"]["photo_id"], "photo:crater_1a2b3c")
        self.assertEqual(got["colRes"]["photo_id"], "photo:crater_2b3c4d")
        self.assertEqual(got["skewRes"]["photo_id"], "photo:retry_ok")
        self.assertEqual(got["persistentErr"], "Photo upload failed (HTTP 401)")
        self.assertEqual(got["xhrCount"], 6)

    def test_focus_guard_keydown_world_clocks_labels_and_time_formatters(self) -> None:
        cases = {
            "Wake word": "Wake word",
            "Wake word 2": "Wake word 2",
            "Finished speaking detection": "Finished speaking detection",
            "Assist satellite": "Assist satellite",
            "wifi signal": "Wi-Fi signal",
            "BLE presence beacon": "BLE presence beacon",
            "iBeacon uuid": "iBeacon UUID",
            "Ram low water": "RAM low water",
            "Latency (ms)": "Latency (ms)",
            "Signal (dBm)": "Signal (dBm)",
            "ESPHome node": "ESPHome node",
            "security pin": "Security PIN",
        }
        got = _run_node_esm(
            f"""
            globalThis.document ??= {{ createTreeWalker: () => ({{}}), createComment: () => ({{}}) }};
            globalThis.customElements ??= {{ get: () => undefined, define() {{}} }};
            import {{ WORLD_CLOCK_ZONES_CATALOG }} from "./src/constants.js";
            import {{ formatClockDuration, parseAlarmsSummary, serializeAlarmsSummary }} from "./src/domain/alarms.js";
            import {{ isValidWorldClockZone, parseWorldClocksSpec, sanitizeClockLabel, serializeWorldClocksSpec }} from "./src/domain/world-clocks.js";
            import {{ defaultLocaleTimeFormat, entityLabel, formatClockHhMm, formatHourSlot }} from "./src/utils/format.js";
            const {{ LatterStudio }} = await import("./src/latter-studio.js");
            const {{ isActivelyFocusedTextControl }} = await import("./src/lib/lit.js");

            const rootObj = {{ activeElement: null }};
            const textEl = {{ tagName: "INPUT", type: "text", getRootNode: () => rootObj }};
            const rangeEl = {{ tagName: "INPUT", type: "range", getRootNode: () => rootObj }};
            rootObj.activeElement = textEl;
            const focusedText = isActivelyFocusedTextControl(textEl);
            rootObj.activeElement = rangeEl;
            const focusedRange = isActivelyFocusedTextControl(rangeEl);
            rootObj.activeElement = null;
            const blurredText = isActivelyFocusedTextControl(textEl);

            function runKeyDown(key, opts = {{}}) {{
              let stopped = false;
              const fakeInner = {{ tagName: opts.tagName || "INPUT" }};
              LatterStudio.prototype._onRootKeyDown.call({{}}, {{
                key,
                ctrlKey: Boolean(opts.ctrlKey),
                metaKey: Boolean(opts.metaKey),
                altKey: Boolean(opts.altKey),
                composedPath: () => [fakeInner],
                stopPropagation() {{ stopped = true; }},
              }});
              return stopped;
            }}

            const parsed = parseWorldClocksSpec("Westminster|Europe/London; ;Invalid|UTC");
            const serialized = serializeWorldClocksSpec([
              ...parsed,
              {{ label: sanitizeClockLabel("  Akron; OH | "), iana: "America/New_York" }},
            ]);
            const slots = parseAlarmsSummary("19:30|1|0;08:30|0|2;09:00|0|2");
            const hours12 = Array.from({{ length: 24 }}, (_, h) => formatHourSlot(h, false));
            const hours24 = Array.from({{ length: 24 }}, (_, h) => formatHourSlot(h, true));
            const labelInputs = {json.dumps(list(cases))};
            process.stdout.write(JSON.stringify({{
              labels: labelInputs.map(entityLabel),
              focusedText, focusedRange, blurredText,
              stopLetterA: runKeyDown("a"),
              stopLetterC: runKeyDown("c"),
              allowEscape: !runKeyDown("Escape"),
              allowTab: !runKeyDown("Tab"),
              allowCtrlC: !runKeyDown("c", {{ ctrlKey: true }}),
              allowButtonKey: !runKeyDown("c", {{ tagName: "BUTTON" }}),
              firstCatalogZone: WORLD_CLOCK_ZONES_CATALOG[0],
              lastCatalogZone: WORLD_CLOCK_ZONES_CATALOG[WORLD_CLOCK_ZONES_CATALOG.length - 1],
              rejectPinnedUtc: isValidWorldClockZone("UTC"),
              acceptIana: isValidWorldClockZone("America/New_York"),
              liveUntrimmed: sanitizeClockLabel("Main ", 32, false),
              committedTrimmed: sanitizeClockLabel("Main "),
              serialized,
              tf24: defaultLocaleTimeFormat({{ locale: {{ language: "en", time_format: "24" }} }}),
              tf12: defaultLocaleTimeFormat({{ locale: {{ language: "en", time_format: "am_pm" }} }}),
              alarm12: formatClockHhMm(slots[0].time, false),
              alarm24: formatClockHhMm(slots[0].time, true),
              roundtrip: serializeAlarmsSummary(slots),
              hours12Sample: [hours12[0], hours12[7], hours12[12], hours12[22]],
              hours24Sample: [hours24[0], hours24[7], hours24[12], hours24[22]],
              durShort: formatClockDuration(125),
              durLong: formatClockDuration(3665),
            }}));
            """
        )
        self.assertEqual(dict(zip(cases, got["labels"], strict=True)), cases)
        self.assertEqual(got["focusedText"], True)
        self.assertEqual(got["focusedRange"], False)
        self.assertEqual(got["blurredText"], False)
        self.assertTrue(got["stopLetterA"] and got["stopLetterC"])
        self.assertTrue(
            got["allowEscape"] and got["allowTab"] and got["allowCtrlC"] and got["allowButtonKey"]
        )
        self.assertEqual(got["firstCatalogZone"]["iana"], "Etc/GMT+12")
        self.assertEqual(got["lastCatalogZone"]["iana"], "Pacific/Kiritimati")
        self.assertEqual(got["rejectPinnedUtc"], False)
        self.assertEqual(got["acceptIana"], True)
        self.assertEqual(got["liveUntrimmed"], "Main ")
        self.assertEqual(got["committedTrimmed"], "Main")
        self.assertEqual(
            got["serialized"],
            "Westminster|Europe/London;Akron OH|America/New_York",
        )
        self.assertEqual(got["tf24"], "24h")
        self.assertEqual(got["tf12"], "12h")
        self.assertEqual(got["alarm12"], "7:30 PM")
        self.assertEqual(got["alarm24"], "19:30")
        self.assertEqual(got["roundtrip"], "19:30|1|0;08:30|0|2;09:00|0|2")
        self.assertEqual(
            got["hours12Sample"],
            ["12:00 AM", "7:00 AM", "12:00 PM", "10:00 PM"],
        )
        self.assertEqual(got["hours24Sample"], ["00:00", "07:00", "12:00", "22:00"])
        self.assertEqual(got["durShort"], "02:05")
        self.assertEqual(got["durLong"], "01:01:05")

    def test_capability_routing_catalog_filtering_and_pref_overlay(self) -> None:
        got = _run_node_esm(
            """
            import { GAMES_ITEMS_CATALOG, SHORTCUT_ROUTES_CATALOG, TOOLS_ITEMS_CATALOG } from "./src/constants.js";
            import { applyDevicePatchToPayload, isCatalogItemSupported } from "./src/state/group-overlay.js";
            import { deviceHasView } from "./src/state/routing.js";
            import { StudioStore } from "./src/state/store.js";
            const host = { isConnected: false, addController() {}, removeController() {}, requestUpdate() {}, updateComplete: Promise.resolve(true) };
            const store = new StudioStore(host);
            store.activeSubentryId = "sub_ble";
            store.state = { subentry_id: "sub_ble", config: { kind: "ble_tag" }, capabilities: {}, system_devices: [{ subentry_id: "sub_ble", kind: "ble_tag" }] };
            const views = ["dashboard", "display", "interface", "audio_voice", "power", "presence", "system"];
            const bleViews = views.filter((v) => store.deviceHasView(v));
            const deviceViews = views.filter((v) => deviceHasView(v, {}, "device"));

            const roundImuCaps = { is_round: true, has_imu: true };
            const rectWallCaps = { is_round: false, has_imu: false };
            const roundTools = TOOLS_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, roundImuCaps)).map((it) => it.token);
            const rectTools = TOOLS_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, rectWallCaps)).map((it) => it.token);
            const imuGames = GAMES_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, roundImuCaps)).map((it) => it.token);
            const noImuGames = GAMES_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, rectWallCaps)).map((it) => it.token);
            const unknownGames = GAMES_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, {})).map((it) => it.token);
            const imuGameRoutes = SHORTCUT_ROUTES_CATALOG.filter((it) => it.group === "Games" && isCatalogItemSupported(it, roundImuCaps)).map((it) => it.token);
            const noImuGameRoutes = SHORTCUT_ROUTES_CATALOG.filter((it) => it.group === "Games" && isCatalogItemSupported(it, rectWallCaps)).map((it) => it.token);

            const payload = {
              subentry_id: "sub_1",
              config: {
                kind: "device",
                device_group: "pocket_carry",
                home_screen_enabled: true,
                start_screen: "home",
                is_roaming: true,
              },
              capabilities: rectWallCaps,
              device_groups: [{ id: "pocket_carry", name: "Pocket Carry", device_config: { sync_device_area: false } }],
              device_prefs: [
                {
                  key: "sync_device_area",
                  label: "Voice Follows Me",
                  section: "audio",
                  group_tier: "behavior",
                  domain: "switch",
                  value: false,
                },
                {
                  key: "bedtime_brightness",
                  label: "Bedtime brightness",
                  section: "power",
                  group_tier: "behavior",
                  domain: "number",
                  value: 15,
                },
              ],
            };
            applyDevicePatchToPayload(payload, { home_screen_enabled: false, bedtime_brightness: 25 });
            const startAfterSingleApp = payload.config.start_screen;
            const bedtimePrefValue = payload.device_prefs.find((p) => p.key === "bedtime_brightness")?.value;
            applyDevicePatchToPayload(payload, { sync_device_area: true });
            process.stdout.write(JSON.stringify({
              bleViews, deviceViews, roundTools, rectTools, imuGames, noImuGames, unknownGames,
              imuGameRoutes, noImuGameRoutes, startAfterSingleApp, bedtimePrefValue, detachedGroup: payload.config.device_group,
            }));
            """
        )
        self.assertEqual(got["bleViews"], ["dashboard", "presence", "system"])
        self.assertEqual(
            got["deviceViews"],
            [
                "dashboard",
                "display",
                "interface",
                "audio_voice",
                "power",
                "presence",
                "system",
            ],
        )
        self.assertIn("level", got["roundTools"])
        self.assertNotIn("level", got["rectTools"])
        self.assertIn("flashlight", got["rectTools"])
        self.assertEqual(got["imuGames"], ["marbles", "archery", "bricks"])
        self.assertEqual(got["noImuGames"], ["blocks", "drop_four", "bricks"])
        self.assertEqual(
            got["unknownGames"],
            [
                "blocks",
                "drop_four",
                "marbles",
                "archery",
                "bricks",
            ],
        )
        self.assertEqual(
            got["imuGameRoutes"],
            ["games:marbles", "games:archery", "games:bricks"],
        )
        self.assertEqual(
            got["noImuGameRoutes"],
            ["games:bricks", "games:blocks", "games:drop_four"],
        )
        self.assertEqual(got["startAfterSingleApp"], "time_app")
        self.assertEqual(got["bedtimePrefValue"], 25)
        self.assertEqual(got["detachedGroup"], "custom")

    def test_store_survey_batch_groups_handoff_and_mdi_7447_catalog(self) -> None:
        got = _run_node_esm(
            """
            globalThis.document ??= { createTreeWalker: () => ({}), createComment: () => ({}) };
            globalThis.dispatchEvent ??= () => true;
            globalThis.history = { pushState() {}, replaceState() {} };
            import { PACKED_MDI_CHUNKS } from "../custom_components/latter/frontend/latter-studio-mdi.js";
            import { SHORTCUT_ROUTES_CATALOG } from "./src/constants.js";
            import {
              getAllMdiIcons, isKnownMdiIcon, isMdiCatalogLoaded, registerPackedMdiChunks, ROUTE_PREVIEW_ICONS, searchMdiIcons,
            } from "./src/mdi-catalog.js";
            import { StudioStore } from "./src/state/store.js";
            const { EAGER_STUDIO_STYLES } = await import("./src/styles/eager-styles.js");

            const sysCalls = [];
            const host = { isConnected: false, addController() {}, removeController() {}, requestUpdate() {}, dispatchEvent() { return true; }, updateComplete: Promise.resolve(true) };
            const store = new StudioStore(host);
            store.ws.runSystemCommand = async (command, payload, activeSubentryId) => {
              sysCalls.push({ command, payload, activeSubentryId });
              return null;
            };
            store.activeSubentryId = "sub_desk";
            store.deviceSelected = true;
            store.ingestPayload({
              subentry_id: "sub_desk",
              device_config_rev: 1,
              title: "Desk Assistant",
              config: {
                kind: "device",
                device_slug: "desk_assistant",
                device_group: "custom",
                ble_beacon_enabled: true,
              },
              live: {
                timer_running: true,
                timer_ends_at: "2026-11-19T00:02:05Z",
                stopwatch_running: true,
                stopwatch_started_at: "2026-11-18T22:58:55Z",
              },
              system_config: {
                ble_away_timeout_s: 180,
                ble_max_radius_m: 12,
                ble_max_velocity_mps: 3.5,
                ble_attenuation: 2.2,
              },
              device_groups: [{ id: "pocket_carry", name: "Pocket Carry", description: "Compact displays", builtin: true, device_config: { sync_device_area: false } }],
              system_devices: [
                {
                  subentry_id: "sub_desk",
                  title: "Desk Assistant",
                  device_slug: "desk_assistant",
                  has_ble: true,
                  ble_tracked: false,
                  kind: "device",
                  is_online: true,
                  device_group: "custom",
                  ble_packets_seen: 0,
                  ble_survey_rows: [],
                },
                { subentry_id: "sub_pocket", title: "Pocket Assistant", device_slug: "pocket_assistant", has_ble: true, ble_tracked: true, kind: "device", is_online: true, device_group: "pocket_carry", ble_packets_seen: 14, ble_survey_rows: [{ area_id: "bedroom", area_name: "Bedroom", scanner_source: "AA:BB:CC:DD:EE:01", scanner_name: "Bedroom Proxy", raw_rssi: -58, effective_rssi: -57, offset_db: 1.0, distance_m: 1.2, age_seconds: 1, is_fresh: true, is_winner: true }] },
                {
                  subentry_id: "sub_tag",
                  title: "Keyring Tag",
                  has_ble: false,
                  ble_tracked: false,
                  kind: "ble_tag",
                  ble_packets_seen: 5,
                  ble_survey_rows: [],
                },
              ],
              ble_area_signatures: [{ area_id: "bedroom", area_name: "Bedroom", floor_id: "upstairs", has_ble_proxy: true, has_signature: true, scanner_count: 2, sample_count: 18, captured_at: "2026-11-16T20:00:00Z" }],
              discovered_ble_devices: [
                {
                  title: "Zoe's Watch",
                  target_address: "device_tracker.watch_ble",
                  kind: "Private BLE",
                  is_tracker: true,
                  rssi: -58,
                  area_name: "Office",
                },
                {
                  title: "Living TV BLE",
                  target_address: "11:22:33:44:55:66",
                  kind: "Named BLE",
                  is_tracker: false,
                  rssi: -79,
                  area_name: "Living Area",
                },
              ],
            }, false);

            const defaultSurvey = store.bleSurveySubentryId;
            store.groups.selectBleCalibrateArea("office", true);
            const handoffActive = store.bleCalibrateHandoffActive;
            await store.groups.captureBleAreaSignature("office");
            const handoffAfterCapture = store.bleCalibrateHandoffActive;

            store.groups.toggleBleLiveStream(false);
            store.applyBleSurveyDelta({ type: "ble_survey_delta", subentry_id: "sub_pocket", ble_packets_seen: 99, ble_survey_rows: [] });
            const pausedPkts = store.groups.getActiveSurveyDevice().ble_packets_seen;
            store.groups.toggleBleLiveStream(true);
            store.applyBleSurveyDelta({ type: "ble_survey_delta", subentry_id: "sub_pocket", ble_packets_seen: 42, ble_survey_rows: [] });
            const resumedPkts = store.groups.getActiveSurveyDevice().ble_packets_seen;

            store.toggleDiscoveredBlePause(true);
            const frozenCount = store.discoveredBleFrozenSnapshot?.length || 0;
            store.evictAdoptedBleCandidate("11:22:33:44:55:66");
            const frozenAfterEvict = store.discoveredBleFrozenSnapshot?.length || 0;

            store.liveClockNowMs = Date.parse("2026-11-19T00:00:00Z");
            const timerRemaining = store.activeTimerRemainingSec();
            const stopwatchElapsed = store.activeStopwatchElapsedSec();

            store.groups.stageBatchSetting("bedtime_active", true);
            const detachBedtimeOnly = store.groups.previewBatchDetachmentCount();
            store.groups.stageBatchSetting("tap_to_wake", "double_tap");
            const detachWithPolicy = store.groups.previewBatchDetachmentCount();
            store.groups.resetBatchDraft();
            store.groups.requestResetDeviceGroup("pocket_carry", "Pocket Carry", 1);
            await store.runConfirmedAction();
            store.newGroupName = "Patio Panels";
            await store.groups.createDeviceGroup();
            store.groups.stageBatchSetting("sync_device_area", true);
            await store.groups.applyBatchDraft();
            store.groups.openSaveGroupModal();
            store.saveGroupModal = {
              ...store.saveGroupModal,
              name: " Alex Carry ",
              description: "Personal handheld",
            };
            await store.groups.confirmSaveGroupModal();

            store.openSystemSection("area_tracking", "area-box-living");
            const areaTargets = Array.from(store.handoffTargetIds);
            const areaScroll = store.pendingScrollCardId;
            store.openSystemSection("shared_entities", "card-cameras-doorbell", ["card-cameras-doorbell", "card-calendars"]);
            const sharedTargets = Array.from(store.handoffTargetIds);
            store.openManageGroups("pocket_carry");
            const groupsTargets = Array.from(store.handoffTargetIds);
            const groupOpen = store.openGroupIds.has("pocket_carry");
            store.openDeviceSection("tools", "card-device-diagnostics");
            const devTargetsBefore = Array.from(store.handoffTargetIds);
            store.hostUpdated();
            store.onMainFocusIn({ target: { tagName: "BUTTON", id: "other-btn", parentElement: { id: "card-replace-hardware", parentElement: null } } });
            const devTargetsAfterOutsideFocus = Array.from(store.handoffTargetIds);
            const cssText = Array.isArray(EAGER_STUDIO_STYLES) ? EAGER_STUDIO_STYLES.map((s) => s.cssText).join("\\n") : EAGER_STUDIO_STYLES.cssText;

            const beforeLoaded = isMdiCatalogLoaded();
            registerPackedMdiChunks(PACKED_MDI_CHUNKS);
            const allMdi = getAllMdiIcons();
            const missingRouteIcons = SHORTCUT_ROUTES_CATALOG.map((r) => r.token).filter((tok) => !ROUTE_PREVIEW_ICONS[tok] || !isKnownMdiIcon(ROUTE_PREVIEW_ICONS[tok]));

            process.stdout.write(JSON.stringify({
              defaultSurvey, handoffActive, handoffAfterCapture, pausedPkts, resumedPkts, frozenCount, frozenAfterEvict,
              timerRemaining, stopwatchElapsed, detachBedtimeOnly, detachWithPolicy,
              commands: sysCalls.map((c) => c.command), resetPayload: sysCalls[1].payload,
              areaTargets, areaScroll, sharedTargets, groupsTargets, groupOpen, devTargetsBefore, devTargetsAfterOutsideFocus,
              hasHandoffToken: cssText.includes("--studio-handoff-surface:"),
              beforeLoaded, afterLoaded: isMdiCatalogLoaded(), mdiCount: allMdi.length, missingRouteIcons,
              hasTeddy: isKnownMdiIcon("mdi:teddy-bear"), hasBareTeddy: isKnownMdiIcon("teddy-bear"),
              unknownFake: isKnownMdiIcon("mdi:definitely-not-an-icon-xyz"),
              teddyTop: searchMdiIcons("teddy-bear").items[0],
              multiWordTop: searchMdiIcons("teddy bear").items[0],
              emptyTotal: searchMdiIcons("").totalMatches,
            }));
            """
        )
        self.assertEqual(got["defaultSurvey"], "sub_pocket")
        self.assertEqual(got["handoffActive"], True)
        self.assertEqual(got["handoffAfterCapture"], False)
        self.assertEqual(got["pausedPkts"], 14)
        self.assertEqual(got["resumedPkts"], 42)
        self.assertEqual(got["frozenCount"], 2)
        self.assertEqual(got["frozenAfterEvict"], 1)
        self.assertEqual(got["timerRemaining"], 125)
        self.assertEqual(got["stopwatchElapsed"], 3665)
        self.assertEqual(got["detachBedtimeOnly"], 0)
        self.assertEqual(got["detachWithPolicy"], 1)
        self.assertEqual(
            got["commands"],
            [
                "capture_ble_area_signature",
                "update_group_baseline",
                "create_device_group",
                "apply_batch_device_setting",
                "create_device_group",
            ],
        )
        self.assertEqual(
            got["resetPayload"],
            {
                "group_id": "pocket_carry",
                "reset_to_default": True,
            },
        )
        self.assertEqual(got["areaTargets"], ["area-box-living"])
        self.assertEqual(got["areaScroll"], "area-box-living")
        self.assertEqual(
            got["sharedTargets"],
            ["card-cameras-doorbell", "card-calendars"],
        )
        self.assertEqual(got["groupsTargets"], ["group-box-pocket_carry"])
        self.assertEqual(got["groupOpen"], True)
        self.assertEqual(got["devTargetsBefore"], ["card-device-diagnostics"])
        self.assertEqual(got["devTargetsAfterOutsideFocus"], [])
        self.assertTrue(got["hasHandoffToken"] and got["beforeLoaded"] and got["afterLoaded"])
        self.assertEqual(got["mdiCount"], 7447)
        self.assertEqual(got["missingRouteIcons"], [])
        self.assertEqual(got["emptyTotal"], 7447)
        self.assertEqual(got["hasTeddy"], True)
        self.assertEqual(got["hasBareTeddy"], True)
        self.assertEqual(got["unknownFake"], False)
        self.assertEqual(got["teddyTop"], "mdi:teddy-bear")
        self.assertEqual(got["multiWordTop"], "mdi:teddy-bear")


async def test_studio_panel_cache_buster_lifecycle_and_stop_cleanup(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify ?v= cache-buster digest, Studio panel/icon registration error & idempotency branches, and HA-stop cleanup."""
    js = LATTER_DIR / "frontend" / "latter-studio.js"
    assert content_digest(js) == content_digest(js)
    assert len(content_digest(js)) == 16
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "a.js"
        f.write_text("one", encoding="utf-8")
        first_digest = content_digest(f)
        f.write_text("two", encoding="utf-8")
        assert first_digest != content_digest(f)

    await prepare_latter_dependencies(hass)
    domain_data = get_domain_data(hass)

    def _raise_os_err(_path: Path) -> str:
        raise OSError("missing icon bundle")

    with monkeypatch.context() as mp:
        mp.setattr(studio_panel, "content_digest", _raise_os_err)
        assert await async_register_studio_icon_module(hass) is None

    domain_data.studio_static_prefixes.clear()

    async def _fail_static_paths(_configs: list[Any]) -> None:
        raise RuntimeError("http busy")

    with monkeypatch.context() as mp:
        mp.setattr(hass.http, "async_register_static_paths", _fail_static_paths)
        with pytest.raises(RuntimeError, match="http busy"):
            await studio_panel._async_ensure_static_dir(hass)
    assert not domain_data.studio_static_prefixes

    stale_url_1 = "/latter_ui_old/latter-icons.js?v=old1"
    frontend.add_extra_js_url(hass, stale_url_1)
    domain_data.studio_icon_js_url = stale_url_1
    first_icon_url = await async_register_studio_icon_module(hass)
    assert first_icon_url is not None
    assert stale_url_1 not in get_extra_js_urls(hass)
    assert first_icon_url in get_extra_js_urls(hass)

    with monkeypatch.context() as mp:
        mp.setattr(studio_panel, "content_digest", _raise_os_err)
        assert await async_register_studio_icon_module(hass) == first_icon_url

    domain_data.studio_icon_js_url = "/latter_ui_old/latter-icons.js?v=old2"

    def _raise_remove_err(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("frontend busy")

    with monkeypatch.context() as mp:
        mp.setattr(frontend, "remove_extra_js_url", _raise_remove_err)
        assert await async_register_studio_icon_module(hass) == first_icon_url

    panel_calls: list[dict[str, Any]] = []
    orig_reg_panel = panel_custom.async_register_panel

    async def _spy_reg_panel(*args: Any, **kwargs: Any) -> Any:
        panel_calls.append(dict(kwargs))
        return await orig_reg_panel(*args, **kwargs)

    with monkeypatch.context() as mp:
        mp.setattr(panel_custom, "async_register_panel", _spy_reg_panel)
        await async_register_studio_panel(hass)
        await async_register_studio_panel(hass)
    assert len(panel_calls) == 1
    assert domain_data.registered_panel_url is not None

    domain_data.registered_panel_url = None

    async def _fail_reg_panel(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("panel_custom failure")

    with monkeypatch.context() as mp:
        mp.setattr(panel_custom, "async_register_panel", _fail_reg_panel)
        await async_register_studio_panel(hass)
    assert domain_data.registered_panel_url is None

    domain_data.studio_icon_js_url = first_icon_url
    with monkeypatch.context() as mp:
        mp.setattr(frontend, "async_remove_panel", _raise_remove_err)
        mp.setattr(frontend, "remove_extra_js_url", _raise_remove_err)
        async_unregister_studio_panel(hass, remove_icon_module=True)
    assert domain_data.registered_panel_url is None
    assert domain_data.studio_icon_js_url is None

    # Subscription stop cleanup callback
    cleaned: list[str] = []
    debounce_slot: list[Any] = [lambda: cleaned.append("debounce")]
    state_slot: list[Any] = [lambda: cleaned.append("state")]
    coord_slots: dict[int, Any] = {1: lambda: cleaned.append("coord")}
    extra_slots: list[Any] = [lambda: cleaned.append("extra")]
    _bind_subscription_cleanup(
        hass,
        debounce_slot,
        state_slot,
        coord_slots,
        extra_slots,
    )
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert set(cleaned) == {"debounce", "state", "coord", "extra"}
    assert debounce_slot[0] is None
    assert state_slot[0] is None
    assert coord_slots == {}
    assert extra_slots == []


async def test_studio_ws_rev_guards_scoped_reads_subscribe_diet_and_multi_tab(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify WS rev/auth guards, scoped get_state, CatalogGate diet, multi-tab isolation, and 250 ms BLE survey deltas."""
    hass.states.async_set("camera.porch", "idle", {"friendly_name": "Porch"})
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]
    fabric = get_ble_fabric(hass)

    coord.prefs.update_device_config(
        {
            **coord.device_data,
            CONF_PINNED_ITEMS: [
                {
                    "kind": "entity",
                    "target": "light.living_lamp",
                    "action": "toggle",
                    "label": "Living Lamp",
                    "icon": "mdi:lightbulb",
                    "confirm": False,
                },
                {
                    "kind": "entity",
                    "target": "light.kitchen_lamp",
                    "action": "toggle",
                    "label": "Kitchen Lamp",
                    "icon": "mdi:lightbulb",
                    "confirm": False,
                },
            ],
        },
        mark_applied=True,
    )
    uploaded = save_test_photo_bytes(
        hass,
        "custom.jpg",
        make_jpeg_bytes(64, 64),
        name="Beach Shot",
    )

    try:
        # 1) Non-admin rejected & mandatory/mismatched studio_rev rejected across all 4 WS endpoints
        member_ws = make_studio_ws(hass, is_admin=False)
        await member_ws.raw("latter/system/get_state", studio_rev=STUDIO_REV)
        assert member_ws.conn.errors[-1][1] == "unauthorized"

        ws = make_studio_ws(hass, coord.subentry_id)
        for ws_type, extra in (
            ("latter/system/get_state", {}),
            ("latter/system/subscribe", {}),
            ("latter/system/command", {"command": "clear_internal_logs"}),
            (
                "latter/device/command",
                {
                    "command": "save_device_config",
                    "subentry_id": coord.subentry_id,
                },
            ),
        ):
            await ws.raw(ws_type, **extra)
            assert ws.conn.errors[-1][1] == "invalid_format"
            ws.conn.errors.clear()
            await ws.raw(ws_type, studio_rev=999, **extra)
            assert ws.conn.errors[-1][1] == "studio_rev_mismatch"
            ws.conn.errors.clear()

        # 2) Resource-scoped get_state: discovered, logs gating, retired sections error, and full pinned_count
        disc_state = await ws.get_state(
            resources=["discovered"],
            include_catalog=False,
            include_locale=False,
        )
        assert {
            "discovered_ble_devices",
            "discovered_latter_devices",
            "ignored_latter_devices",
        } <= set(disc_state)
        for omitted in (
            "catalog",
            "system_wallpapers",
            "locale_strings",
            "system_controls",
            "device_prefs",
            "internal_logs",
        ):
            assert omitted not in disc_state

        log_studio_event(hass, "INFO", "system", "Test diagnostic log line")
        no_logs = await ws.get_state(include_logs=False)
        assert no_logs.get("internal_logs", []) == []
        with_logs = await ws.get_state(
            resources=["logs"],
            include_logs=True,
            include_catalog=False,
            include_locale=False,
        )
        assert len(with_logs["internal_logs"]) >= 1
        assert "catalog" not in with_logs

        await ws.raw(
            "latter/system/get_state",
            sections=["no_such_section"],
            studio_rev=STUDIO_REV,
        )
        assert ws.conn.errors[-1][1] == "invalid_format"
        ws.conn.errors.clear()

        full_state = await ws.get_state(subentry_id=coord.subentry_id)
        assert "catalog" in full_state
        assert "system_controls" not in full_state
        dev_by_id = {d["subentry_id"]: d for d in full_state["system_devices"]}
        assert dev_by_id[coord.subentry_id]["pinned_count"] == 2
        assert dev_by_id["sub_tag"]["pinned_count"] == 0
        assert dev_by_id[coord.subentry_id]["ble_survey_rows"] == []
        assert uploaded["id"] != dev_by_id[coord.subentry_id]["prefs"]["wallpaper_source"]

        # 3) Subscribe CatalogGate diet, irrelevant event filtering, RSSI deadband, signing key rotation, & timer timestamp
        ws.conn.messages.clear()
        sub_id = await ws.subscribe(
            resources=[
                "system",
                f"device/{coord.subentry_id}",
                "presence",
                "photos",
                "groups",
            ],
        )
        init_evt = ws.conn.messages[-1]["event"]
        assert init_evt["type"] == "state"
        assert {
            "catalog",
            "session",
            "photo_collections",
            "device_photo_previews",
            "ble_area_signatures",
            "device_groups",
        } <= set(init_evt)
        assert "system_wallpapers" not in init_evt
        assert "system_controls" not in init_evt

        # Without survey_subentry_id, BLE survey deltas are not streamed
        ws.conn.messages.clear()
        assert coord.presence.ble_tracker is not None
        fabric.emit_survey_delta(coord.presence.ble_tracker)
        assert [m for m in ws.conn.messages if m["event"].get("type") == "ble_survey_delta"] == []

        # Unchanged notify & irrelevant icon-only entity registry updates produce zero messages
        coord.async_update_listeners()
        await flush_debouncers(hass)
        hass.bus.async_fire(
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            {
                "action": "update",
                "entity_id": "sensor.unrelated",
                "changes": {"icon": "mdi:old"},
            },
        )
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        assert ws.conn.messages == []

        # Non-volume global config bump pushes state WITHOUT re-sending catalog
        await async_save_global_config(hass, {"ble_away_timeout_s": 240})
        coord.async_update_listeners()
        await flush_debouncers(hass)
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        assert ws.conn.messages
        assert "catalog" not in ws.conn.messages[-1]["event"]

        # Area registry mutation dirties CatalogGate (including on an include_catalog=False subscriber!)
        ws_nocat = make_studio_ws(hass)
        sub_nocat = await ws_nocat.subscribe(
            resources=["system", f"device/{coord.subentry_id}"],
            include_catalog=False,
            include_locale=False,
        )
        assert "catalog" not in ws_nocat.conn.messages[-1]["event"]
        ws.conn.messages.clear()
        ws_nocat.conn.messages.clear()
        ensure_area(hass, "Sunroom", area_id="sunroom")
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
        await hass.async_block_till_done()
        assert any("catalog" in m["event"] for m in ws.conn.messages)
        assert any("catalog" in m["event"] for m in ws_nocat.conn.messages)
        ws_nocat.conn.subscriptions.pop(sub_nocat)()

        # 3 dBm live Wi-Fi RSSI deadband (-61 -> -60) does not wake subscriber
        wifi_eid = f"sensor.{coord.device_slug}_wi_fi_signal"
        hass.states.async_set(wifi_eid, "-61", {"unit_of_measurement": "dBm"})
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=4))
        await hass.async_block_till_done()
        ws.conn.messages.clear()
        hass.states.async_set(wifi_eid, "-60", {"unit_of_measurement": "dBm"})
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
        await hass.async_block_till_done()
        assert [m for m in ws.conn.messages if m["event"].get("type") == "state"] == []

        # Rotate signing key refreshes device_photo_previews; raw RPC event does not spam pushes; media state omits previews
        ws.conn.messages.clear()
        await ws.sys_cmd("rotate_signing_key")
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
        await hass.async_block_till_done()
        rotated_evts = [m["event"] for m in ws.conn.messages if m["event"].get("type") == "state"]
        assert rotated_evts
        assert "device_photo_previews" in rotated_evts[-1]

        ws.conn.messages.clear()
        hass.bus.async_fire(
            "esphome.latter_rpc",
            {
                "device_id": coord.esphome_device_id,
                "p": 'deadbeef:99|{"s":"invalid","d":{}}',
            },
        )
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=7))
        await hass.async_block_till_done()
        assert [m for m in ws.conn.messages if m["event"].get("type") == "state"] == []

        hass.states.async_set(f"media_player.{coord.device_slug}_music", "playing")
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=9))
        await hass.async_block_till_done()
        media_evts = [m["event"] for m in ws.conn.messages if m["event"].get("type") == "state"]
        assert media_evts
        assert "device_photo_previews" not in media_evts[-1]

        # Timestamp-based timer anchor produces zero 1 Hz steady-state ticks
        coord.prefs.handle_timer_alarm_state(
            timer_running=True,
            timer_paused=False,
            remaining_sec=45,
            ringing=False,
        )
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=11))
        await hass.async_block_till_done()
        ws.conn.messages.clear()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=15))
        await hass.async_block_till_done()
        assert ws.conn.messages == []
        coord.prefs.handle_timer_alarm_state(
            timer_running=False,
            timer_paused=False,
            remaining_sec=0,
            ringing=False,
        )
        ws.conn.subscriptions.pop(sub_id)()

        # 4) Multi-tab concurrent resource isolation (display tab vs BLE tag tab vs photos-only tab)
        ws_a = make_studio_ws(hass)
        ws_b = make_studio_ws(hass)
        ws_p = make_studio_ws(hass)
        sub_a = await ws_a.subscribe(resources=["system", f"device/{coord.subentry_id}"])
        sub_b = await ws_b.subscribe(resources=["system", f"device/{tag_coord.subentry_id}"])
        sub_p = await ws_p.subscribe(
            resources=["system", "photos"],
            include_catalog=False,
            include_locale=False,
        )
        assert "photo_collections" in ws_p.conn.messages[-1]["event"]
        assert "config" not in ws_p.conn.messages[-1]["event"]
        assert ws_p.conn.messages[-1]["event"]["subscribed_resources"] == ["system", "photos"]

        ws_a.conn.sent.clear()
        ws_b.conn.sent.clear()
        coord.prefs.update_device_config(
            {
                **coord.device_data,
                "device_group": "wall_panels",
            },
            bump_prefs_seq=False,
            preserve_group=True,
        )
        coord.async_update_listeners()
        await flush_debouncers(hass)
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=17))
        await hass.async_block_till_done()

        ev_a = next(m["event"] for m in ws_a.conn.sent if m.get("id") == sub_a and m.get("type") == "event")
        ev_b = next(m["event"] for m in ws_b.conn.sent if m.get("id") == sub_b and m.get("type") == "event")
        cur_a = {d["subentry_id"]: d["is_current"] for d in ev_a["system_devices"]}
        cur_b = {d["subentry_id"]: d["is_current"] for d in ev_b["system_devices"]}
        assert cur_a[coord.subentry_id] is True
        assert cur_a[tag_coord.subentry_id] is False
        assert cur_b[tag_coord.subentry_id] is True
        assert cur_b[coord.subentry_id] is False
        ws_a.conn.subscriptions.pop(sub_a)()
        ws_b.conn.subscriptions.pop(sub_b)()
        ws_p.conn.subscriptions.pop(sub_p)()

        # 5) Scoped `survey_subentry_id`: 250 ms burst coalescing, foreign/missing tracker isolation, CoreState.stopping, & unsub
        ws_survey = make_studio_ws(hass)
        ws_missing = make_studio_ws(hass)
        sub_survey = await ws_survey.subscribe(
            resources=["system", f"device/{coord.subentry_id}", "presence"],
            survey_subentry_id=coord.subentry_id,
        )
        sub_missing = await ws_missing.subscribe(
            resources=["system", "presence"],
            survey_subentry_id="nonexistent_sub",
        )
        ws_survey.conn.messages.clear()
        ws_missing.conn.messages.clear()

        assert tag_coord.presence.ble_tracker is not None
        fabric.emit_survey_delta(tag_coord.presence.ble_tracker)
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=18))
        await hass.async_block_till_done()
        assert [m for m in ws_survey.conn.messages if m["event"].get("type") == "ble_survey_delta"] == []

        fabric.emit_survey_delta(coord.presence.ble_tracker)
        fabric.emit_survey_delta(coord.presence.ble_tracker)
        assert ws_survey.conn.messages == []
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=19))
        await hass.async_block_till_done()
        assert [m for m in ws_missing.conn.messages if m["event"].get("type") == "ble_survey_delta"] == []
        deltas = [m["event"] for m in ws_survey.conn.messages if m["event"].get("type") == "ble_survey_delta"]
        assert len(deltas) == 1
        assert deltas[0]["subentry_id"] == coord.subentry_id
        assert "device_slug" not in deltas[0]
        assert {
            "ble_survey_rows",
            "ble_packets_seen",
            "ble_closest_proxy",
        } <= set(deltas[0])
        assert "ble_area_signatures" not in deltas[0]
        assert "area_presence_grid" not in deltas[0]

        ws_survey.conn.messages.clear()
        orig_state = hass.state
        hass.state = CoreState.stopping
        try:
            fabric.emit_survey_delta(coord.presence.ble_tracker)
            coord.async_notify_listeners()
        finally:
            hass.state = orig_state
        assert ws_survey.conn.messages == []

        ws_survey.conn.subscriptions.pop(sub_survey)()
        ws_missing.conn.subscriptions.pop(sub_missing)()
        fabric.emit_survey_delta(coord.presence.ble_tracker)
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=21))
        await hass.async_block_till_done()
        assert ws_survey.conn.messages == []
    finally:
        delete_photo(hass, uploaded["id"])
        assert await hass.config_entries.async_unload(entry.entry_id) is True
