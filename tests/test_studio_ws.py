"""Studio WS client, optimistic overlay, quick actions sorting, store controllers, handoff state, and 7,447 MDI catalog."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
import unittest
from unittest.mock import patch

from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.const import CONF_PINNED_ITEMS, STUDIO_REV
from custom_components.latter.hub_registry import get_system_config_rev
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains.common import CATALOG_RELEVANT_DOMAINS, StudioCommandError
from custom_components.latter.studio.state_gates import (
    ResourceChangeGate,
    is_catalog_relevant_registry_event,
    parse_subscription_resources,
    quantize_rssi_bucket,
)
from custom_components.latter.wallpapers.store import delete_photo
from tests.conftest import (
    NODE_BIN as NODE,
    run_studio_node_esm as _run_node_esm,
)
from tests.helpers import call_ws, ensure_area, make_jpeg_bytes, make_ws_connection, save_test_photo_bytes


@unittest.skipUnless(NODE, "node is not installed")
class TestLiveConditionalRows(unittest.TestCase):
    """A Device entity change shows at once and survives payloads that still carry the old state."""

    def test_pending_state_overlay(self) -> None:
        got = _run_node_esm(
            """
            import { overlayPendingEntityStates } from "./src/state/group-overlay.js";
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
            process.stdout.write(JSON.stringify(out));
            """
        )
        self.assertEqual(
            got,
            {
                "staleAnswer": "always_on",
                "stillPending": 1,
                "confirmed": "always_on",
                "clearedAfterConfirm": 0,
                "numericMatch": 0,
                "expired": ["disabled", 0],
            },
        )


@unittest.skipUnless(NODE, "node is not installed")
class TestQuickActionsSorting(unittest.TestCase):
    """Quick-action buttons sort deterministically by canonical rank regardless of entity state."""

    def test_quick_action_ordering(self) -> None:
        got = _run_node_esm(
            """
            globalThis.document ??= { createTreeWalker: () => ({}), createComment: () => ({}) };
            const { sortQuickActionButtons } = await import("./src/components/controls/entity-adapters.js");
            const shuffled = [
              { entity_id: "button.pocket_assistant_actions_restart_device", domain: "button", name: "Restart Device", state: "unknown" },
              { entity_id: "button.pocket_assistant_actions_hibernate_device", domain: "button", name: "Hibernate Device", state: "unknown" },
              { entity_id: "button.pocket_assistant_actions_activate_screensaver", domain: "button", name: "Activate Screensaver", state: "unavailable" },
              { entity_id: "button.pocket_assistant_actions_trigger_voice_assistant", domain: "button", name: "Trigger Voice Assistant", state: "unknown" },
              { entity_id: "button.pocket_assistant_actions_find_my_device", domain: "button", name: "Find My Device", state: "2026-11-12T18:00:00+00:00" },
            ];
            const sorted = sortQuickActionButtons(shuffled);
            process.stdout.write(JSON.stringify(sorted.map((it) => it.entity_id)));
            """
        )
        self.assertEqual(
            got,
            [
                "button.pocket_assistant_actions_find_my_device",
                "button.pocket_assistant_actions_trigger_voice_assistant",
                "button.pocket_assistant_actions_activate_screensaver",
                "button.pocket_assistant_actions_hibernate_device",
                "button.pocket_assistant_actions_restart_device",
            ],
        )


@unittest.skipUnless(NODE, "node is not installed")
class TestWallpaperUploadBearerAuth(unittest.TestCase):
    """D-025: POST /api/latter/wallpaper/upload uses live hass.auth Bearer token, never auth/sign_path."""

    def test_xhr_bearer_header_preflight_refresh_and_401_retry(self) -> None:
        got = _run_node_esm(
            """
            import { StudioWsClient } from "./src/api/ws-client.js";
            const wsCalls = [];
            const xhrLog = [];
            let nextResponses = [];
            globalThis.XMLHttpRequest = class MockXHR {
              constructor() {
                this.headers = {};
                this.upload = {};
                this.status = 0;
                this.response = null;
                this.responseType = "";
              }
              open(method, url) {
                this.method = method;
                this.url = url;
              }
              setRequestHeader(k, v) {
                this.headers[k] = v;
              }
              send(form) {
                const step = nextResponses.shift() || { status: 200, body: { ok: true } };
                xhrLog.push({
                  method: this.method,
                  url: this.url,
                  auth: this.headers.Authorization || "",
                  name: form.get("name"),
                  collectionId: form.get("collection_id"),
                });
                if (this.upload && this.upload.onprogress) {
                  this.upload.onprogress({ lengthComputable: true, loaded: 50, total: 100 });
                }
                this.status = step.status;
                this.response = step.body;
                this.onload();
              }
            };
            let refreshCalls = 0;
            const auth = {
              data: { access_token: "tok_live" },
              expired: false,
              async refreshAccessToken() {
                refreshCalls += 1;
                auth.expired = false;
                auth.data.access_token = `tok_refreshed_${refreshCalls}`;
              },
            };
            const client = new StudioWsClient(() => {});
            client.setHass({
              auth,
              async callWS(msg) {
                wsCalls.push(msg.type);
                throw new Error(`Unexpected WS call: ${msg.type}`);
              },
            });
            const file = new File([new Uint8Array([0x89, 0x50, 0x4e, 0x47])], "crater.png", { type: "image/png" });
            const progress = [];
            nextResponses = [{ status: 200, body: { ok: true, photo_id: "photo:crater_1a2b3c" } }];
            const sysRes = await client.uploadWallpaperMultipart({
              file,
              name: "Crater",
              onProgress: (p) => progress.push(p),
            });
            auth.expired = true;
            nextResponses = [{ status: 200, body: { ok: true, photo_id: "photo:crater_2b3c4d" } }];
            const colRes = await client.uploadWallpaperMultipart({
              file,
              collectionId: "col_trips",
            });
            nextResponses = [
              { status: 401, body: null },
              { status: 200, body: { ok: true, photo_id: "photo:retry_ok" } },
            ];
            const skewRes = await client.uploadWallpaperMultipart({ file });
            nextResponses = [{ status: 401, body: null }, { status: 401, body: null }];
            let persistentErr = "";
            try {
              await client.uploadWallpaperMultipart({ file });
            } catch (err) {
              persistentErr = err.message;
            }
            process.stdout.write(JSON.stringify({
              wsCalls, refreshCalls, progress, sysRes, colRes, skewRes, persistentErr, xhrLog,
            }));
            """
        )
        self.assertEqual(got["wsCalls"], [])
        self.assertEqual(got["refreshCalls"], 3)
        self.assertEqual(got["progress"], [50, 100])
        self.assertEqual(got["sysRes"]["photo_id"], "photo:crater_1a2b3c")
        self.assertEqual(got["colRes"]["photo_id"], "photo:crater_2b3c4d")
        self.assertEqual(got["skewRes"]["photo_id"], "photo:retry_ok")
        self.assertEqual(got["persistentErr"], "Photo upload failed (HTTP 401)")
        self.assertEqual(len(got["xhrLog"]), 6)


@unittest.skipUnless(NODE, "node is not installed")
class TestStudioInteractiveFlows(unittest.TestCase):
    """Focus-safe input detection, keydown isolation, world clock domain, group batch controllers, handoff state, and 7,447 MDI catalog."""

    def test_focus_guard_keydown_isolation_and_world_clocks_domain(self) -> None:
        got = _run_node_esm(
            """
            globalThis.document ??= { createTreeWalker: () => ({}), createComment: () => ({}) };
            globalThis.customElements ??= { get: () => undefined, define() {} };
            import { WORLD_CLOCK_ZONES_CATALOG } from "./src/constants.js";
            import {
              isValidWorldClockZone,
              parseWorldClocksSpec,
              sanitizeClockLabel,
              serializeWorldClocksSpec,
            } from "./src/domain/world-clocks.js";
            const { LatterStudio } = await import("./src/latter-studio.js");
            const { isActivelyFocusedTextControl } = await import("./src/lib/lit.js");

            const rootObj = { activeElement: null };
            const textEl = { tagName: "INPUT", type: "text", getRootNode: () => rootObj };
            const rangeEl = { tagName: "INPUT", type: "range", getRootNode: () => rootObj };
            rootObj.activeElement = textEl;
            const focusedText = isActivelyFocusedTextControl(textEl);
            rootObj.activeElement = rangeEl;
            const focusedRange = isActivelyFocusedTextControl(rangeEl);
            rootObj.activeElement = null;
            const blurredText = isActivelyFocusedTextControl(textEl);

            function runKeyDown(key, opts = {}) {
              let stopped = false;
              const fakeInner = { tagName: opts.tagName || "INPUT" };
              const ev = {
                key,
                ctrlKey: Boolean(opts.ctrlKey),
                metaKey: Boolean(opts.metaKey),
                altKey: Boolean(opts.altKey),
                composedPath: () => [fakeInner],
                stopPropagation() { stopped = true; },
              };
              LatterStudio.prototype._onRootKeyDown.call({}, ev);
              return stopped;
            }

            const parsed = parseWorldClocksSpec("Westminster|Europe/London; ;Invalid|UTC");
            const serialized = serializeWorldClocksSpec([
              ...parsed,
              { label: sanitizeClockLabel("  Akron; OH | "), iana: "America/New_York" },
            ]);
            process.stdout.write(JSON.stringify({
              focusedText,
              focusedRange,
              blurredText,
              stopLetterA: runKeyDown("a"),
              stopLetterC: runKeyDown("c"),
              allowEscape: !runKeyDown("Escape"),
              allowTab: !runKeyDown("Tab"),
              allowCtrlC: !runKeyDown("c", { ctrlKey: true }),
              allowButtonKey: !runKeyDown("c", { tagName: "BUTTON" }),
              firstCatalogZone: WORLD_CLOCK_ZONES_CATALOG[0],
              lastCatalogZone: WORLD_CLOCK_ZONES_CATALOG[WORLD_CLOCK_ZONES_CATALOG.length - 1],
              rejectPinnedUtc: isValidWorldClockZone("UTC"),
              acceptIana: isValidWorldClockZone("America/New_York"),
              liveUntrimmed: sanitizeClockLabel("Main ", 32, false),
              committedTrimmed: sanitizeClockLabel("Main "),
              serialized,
            }));
            """
        )
        self.assertTrue(got["focusedText"])
        self.assertFalse(got["focusedRange"])
        self.assertFalse(got["blurredText"])
        self.assertTrue(got["stopLetterA"])
        self.assertTrue(got["stopLetterC"])
        self.assertTrue(got["allowEscape"])
        self.assertTrue(got["allowTab"])
        self.assertTrue(got["allowCtrlC"])
        self.assertTrue(got["allowButtonKey"])
        self.assertEqual(got["firstCatalogZone"]["iana"], "Etc/GMT+12")
        self.assertEqual(got["lastCatalogZone"]["iana"], "Pacific/Kiritimati")
        self.assertFalse(got["rejectPinnedUtc"])
        self.assertTrue(got["acceptIana"])
        self.assertEqual(got["liveUntrimmed"], "Main ")
        self.assertEqual(got["committedTrimmed"], "Main")
        self.assertEqual(got["serialized"], "Westminster|Europe/London;Akron OH|America/New_York")

    def test_groups_staged_batch_controls_timers_and_non_detaching_bedtime_preview(self) -> None:
        got = _run_node_esm(
            """
            import { StudioStore } from "./src/state/store.js";
            const sysCalls = [];
            const host = {
              isConnected: false,
              addController() {},
              removeController() {},
              requestUpdate() {},
              updateComplete: Promise.resolve(true),
            };
            const store = new StudioStore(host);
            store.ws.runSystemCommand = async (command, payload, activeSubentryId) => {
              sysCalls.push({ command, payload, activeSubentryId });
              return null;
            };
            store.activeSubentryId = "sub_mobile";
            store.ingestPayload({
              subentry_id: "sub_mobile",
              device_config_rev: 1,
              title: "Mobile Assistant",
              config: {
                kind: "device",
                device_slug: "mobile_assistant",
                device_group: "custom",
                ble_beacon_enabled: true,
              },
              live: {
                timer_running: true,
                timer_ends_at: "2026-11-19T00:02:05Z",
                stopwatch_running: true,
                stopwatch_started_at: "2026-11-18T22:58:55Z",
              },
              device_groups: [
                { id: "pocket_carry", name: "Pocket Carry", description: "Compact displays", builtin: true, device_config: { sync_device_area: false } },
              ],
              system_devices: [
                { subentry_id: "sub_mobile", title: "Mobile Assistant", device_slug: "mobile_assistant", kind: "device", is_online: true, device_group: "custom" },
                { subentry_id: "sub_pocket", title: "Pocket Assistant", device_slug: "pocket_assistant", kind: "device", is_online: true, device_group: "pocket_carry" },
              ],
            }, false);

            store.liveClockNowMs = Date.parse("2026-11-19T00:00:00Z");
            const timerRemaining = store.activeTimerRemainingSec();
            const stopwatchElapsed = store.activeStopwatchElapsedSec();

            store.groups.stageBatchSetting("bedtime_active", true);
            const detachBedtimeOnly = store.groups.previewBatchDetachmentCount();
            store.groups.stageBatchSetting("tap_to_wake", "double_tap");
            const detachWithPolicy = store.groups.previewBatchDetachmentCount();
            store.groups.resetBatchDraft();

            store.groups.requestResetDeviceGroup("pocket_carry", "Pocket Carry", 1);
            await store.tools.runConfirmedAction();
            store.newGroupName = "Patio Panels";
            await store.groups.createDeviceGroup();
            store.groups.stageBatchSetting("sync_device_area", true);
            await store.groups.applyBatchDraft();
            store.groups.openSaveGroupModal();
            store.saveGroupModal = { ...store.saveGroupModal, name: " Alex Carry ", description: "Personal handheld" };
            await store.groups.confirmSaveGroupModal();

            process.stdout.write(JSON.stringify({
              timerRemaining,
              stopwatchElapsed,
              detachBedtimeOnly,
              detachWithPolicy,
              sysCalls,
            }));
            """
        )
        self.assertEqual(got["timerRemaining"], 125)
        self.assertEqual(got["stopwatchElapsed"], 3665)
        self.assertEqual(got["detachBedtimeOnly"], 0)
        self.assertEqual(got["detachWithPolicy"], 1)
        self.assertEqual(
            [c["command"] for c in got["sysCalls"]],
            [
                "update_group_baseline",
                "create_device_group",
                "apply_batch_device_setting",
                "create_device_group",
            ],
        )
        self.assertEqual(
            got["sysCalls"][0]["payload"],
            {"group_id": "pocket_carry", "reset_to_default": True},
        )

    def test_full_7447_mdi_catalog_and_ranked_search(self) -> None:
        """Lazy `latter-studio-mdi.js` chunk unpacks all 7,447 icons in 1:1 parity with firmware."""
        got = _run_node_esm(
            """
            import { PACKED_MDI_CHUNKS } from "../custom_components/latter/frontend/latter-studio-mdi.js";
            import { SHORTCUT_ROUTES_CATALOG } from "./src/constants.js";
            import {
              getAllMdiIcons,
              isKnownMdiIcon,
              isMdiCatalogLoaded,
              registerPackedMdiChunks,
              ROUTE_PREVIEW_ICONS,
              searchMdiIcons,
            } from "./src/mdi-catalog.js";
            const beforeLoaded = isMdiCatalogLoaded();
            registerPackedMdiChunks(PACKED_MDI_CHUNKS);
            const afterLoaded = isMdiCatalogLoaded();
            const all = getAllMdiIcons();
            const teddy = searchMdiIcons("teddy-bear");
            const multiWord = searchMdiIcons("teddy bear");
            const empty = searchMdiIcons("");
            const missingRouteIcons = SHORTCUT_ROUTES_CATALOG
              .map((r) => r.token)
              .filter((tok) => !ROUTE_PREVIEW_ICONS[tok] || !isKnownMdiIcon(ROUTE_PREVIEW_ICONS[tok]));
            process.stdout.write(JSON.stringify({
              beforeLoaded,
              afterLoaded,
              count: all.length,
              hasTeddyBear: isKnownMdiIcon("mdi:teddy-bear"),
              hasBareTeddy: isKnownMdiIcon("teddy-bear"),
              unknownFake: isKnownMdiIcon("mdi:definitely-not-an-icon-xyz"),
              teddyTop: teddy.items[0],
              multiWordTop: multiWord.items[0],
              emptyTotal: empty.totalMatches,
              missingRouteIcons,
            }));
            """
        )
        self.assertTrue(got["beforeLoaded"])
        self.assertTrue(got["afterLoaded"])
        self.assertEqual(got["count"], 7447)
        self.assertEqual(got["missingRouteIcons"], [])
        self.assertTrue(got["hasTeddyBear"])
        self.assertTrue(got["hasBareTeddy"])
        self.assertFalse(got["unknownFake"])
        self.assertEqual(got["teddyTop"], "mdi:teddy-bear")
        self.assertEqual(got["multiWordTop"], "mdi:teddy-bear")
        self.assertEqual(got["emptyTotal"], 7447)

    def test_section_handoff_state_machine_and_css_tokens(self) -> None:
        got = _run_node_esm(
            """
            globalThis.document ??= { createTreeWalker: () => ({}), createComment: () => ({}) };
            globalThis.dispatchEvent ??= () => true;
            import { StudioStore } from "./src/state/store.js";
            const { STUDIO_STYLES } = await import("./src/styles/studio-styles.js");
            globalThis.history = { pushState() {}, replaceState() {} };
            const host = {
              isConnected: false,
              addController() {},
              removeController() {},
              requestUpdate() {},
              dispatchEvent() { return true; },
              updateComplete: Promise.resolve(true),
            };
            const store = new StudioStore(host);
            store.activeSubentryId = "sub_1";
            store.deviceSelected = true;
            store.state = {
              subentry_id: "sub_1",
              device_config_rev: 1,
              config: { kind: "device", device_slug: "alex_pocket", device_group: "handhelds" },
              system_devices: [{ subentry_id: "sub_1", title: "Alex Pocket", kind: "device", is_online: true }],
            };

            store.openSystemSection("area_tracking", "area-box-living");
            const areaTargets = Array.from(store.handoffTargetIds);
            const areaScroll = store.pendingScrollCardId;

            store.openSystemSection("shared_entities", "card-cameras-doorbell", ["card-cameras-doorbell", "card-calendars"]);
            const sharedTargets = Array.from(store.handoffTargetIds);

            store.openSystemSection("remotes");
            const remotesTargets = Array.from(store.handoffTargetIds);

            store.openManageGroups("handhelds");
            const groupsTargets = Array.from(store.handoffTargetIds);
            const groupOpen = store.openGroupIds.has("handhelds");

            store.openDeviceSection("tools", "card-device-diagnostics");
            const devTargetsBefore = Array.from(store.handoffTargetIds);
            store.hostUpdated();
            store.onMainFocusIn({
              target: { tagName: "BUTTON", id: "other-btn", parentElement: { id: "card-replace-hardware", parentElement: null } },
            });
            const devTargetsAfterOutsideFocus = Array.from(store.handoffTargetIds);

            const cssText = Array.isArray(STUDIO_STYLES)
              ? STUDIO_STYLES.map((s) => s.cssText).join("\\n")
              : STUDIO_STYLES.cssText;
            process.stdout.write(JSON.stringify({
              cssText,
              areaTargets,
              areaScroll,
              sharedTargets,
              remotesTargets,
              groupsTargets,
              groupOpen,
              devTargetsBefore,
              devTargetsAfterOutsideFocus,
            }));
            """
        )
        self.assertIn("--studio-handoff-surface:", got["cssText"])
        self.assertEqual(got["areaTargets"], ["area-box-living"])
        self.assertEqual(got["areaScroll"], "area-box-living")
        self.assertEqual(got["sharedTargets"], ["card-cameras-doorbell", "card-calendars"])
        self.assertEqual(got["remotesTargets"], [])
        self.assertEqual(got["groupsTargets"], ["group-box-handhelds"])
        self.assertTrue(got["groupOpen"])
        self.assertEqual(got["devTargetsBefore"], ["card-device-diagnostics"])
        self.assertEqual(got["devTargetsAfterOutsideFocus"], [])


async def test_studio_ws_get_state_and_subscribe_catalog_diet(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify live Studio WS `get_state` and `subscribe` enforce the catalog diet across pushes and registry updates."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant.common import async_fire_time_changed

    from custom_components.latter.const import STUDIO_REV
    from tests.helpers.ble_and_ws import call_ws, make_ws_connection
    from tests.helpers.ha_setup import ensure_area, flush_debouncers

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    conn = make_ws_connection(hass)

    res = await call_ws(
        hass,
        conn,
        1,
        "latter/system/get_state",
        subentry_id=coord.subentry_id,
        studio_rev=STUDIO_REV,
    )
    assert res is not None and res["success"] is True
    assert "catalog" in res["result"]

    sub_res = await call_ws(
        hass,
        conn,
        2,
        "latter/system/subscribe",
        subentry_id=coord.subentry_id,
        studio_rev=STUDIO_REV,
    )
    assert sub_res is not None and sub_res["success"] is True
    await hass.async_block_till_done()
    initial_events = [m for m in conn.sent if m.get("id") == 2 and m.get("type") == "event"]
    assert initial_events
    assert "catalog" in initial_events[0]["event"]

    # Subsequent coordinator notify with unchanged state is suppressed (diet); real state change omits catalog
    conn.sent.clear()
    coord.async_update_listeners()
    await flush_debouncers(hass)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert [m for m in conn.sent if m.get("id") == 2 and m.get("type") == "event"] == []

    # Unrelated system_config_rev bump (non-volume_overrides) must NOT dirty CatalogGate
    from custom_components.latter.hub_registry import async_save_global_config

    conn.sent.clear()
    await async_save_global_config(hass, {"ble_away_timeout_s": 240})
    coord.async_update_listeners()
    await flush_debouncers(hass)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1.5))
    await hass.async_block_till_done()
    sys_events = [m for m in conn.sent if m.get("id") == 2 and m.get("type") == "event"]
    assert sys_events
    assert "catalog" not in sys_events[-1]["event"]

    # Area registry mutation marks CatalogGate dirty so next push carries catalog again
    conn.sent.clear()
    ensure_area(hass, "Sunroom", area_id="sunroom")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    reg_events = [m for m in conn.sent if m.get("id") == 2 and m.get("type") == "event"]
    assert reg_events
    assert any("catalog" in ev["event"] for ev in reg_events)
    conn.subscriptions.pop(2)()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_studio_ws_multi_tab_resource_isolation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify concurrent Studio tabs with distinct resource subscriptions each receive accurate `is_current` and scoped slices."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant.common import async_fire_time_changed

    from custom_components.latter.const import STUDIO_REV
    from tests.helpers.ble_and_ws import call_ws, make_ws_connection
    from tests.helpers.ha_setup import flush_debouncers

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]

    conn_a = make_ws_connection(hass)
    conn_b = make_ws_connection(hass)
    await call_ws(
        hass,
        conn_a,
        101,
        "latter/system/subscribe",
        resources=["system", f"device/{coord.subentry_id}"],
        studio_rev=STUDIO_REV,
    )
    await call_ws(
        hass,
        conn_b,
        102,
        "latter/system/subscribe",
        resources=["system", f"device/{tag_coord.subentry_id}"],
        studio_rev=STUDIO_REV,
    )
    await hass.async_block_till_done()
    conn_a.sent.clear()
    conn_b.sent.clear()

    coord.update_device_config(
        {**coord.device_data, "device_group": "wall_panels"},
        bump_prefs_seq=False,
    )
    coord.async_update_listeners()
    await flush_debouncers(hass)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()

    ev_a = next(m["event"] for m in conn_a.sent if m.get("id") == 101 and m.get("type") == "event")
    ev_b = next(m["event"] for m in conn_b.sent if m.get("id") == 102 and m.get("type") == "event")
    cur_a = {d["subentry_id"]: d["is_current"] for d in ev_a["system_devices"]}
    cur_b = {d["subentry_id"]: d["is_current"] for d in ev_b["system_devices"]}
    assert cur_a[coord.subentry_id] is True
    assert cur_a[tag_coord.subentry_id] is False
    assert cur_b[tag_coord.subentry_id] is True
    assert cur_b[coord.subentry_id] is False

    conn_a.subscriptions.pop(101)()
    conn_b.subscriptions.pop(102)()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


if __name__ == "__main__":
    unittest.main()


@pytest.mark.asyncio
async def test_scoped_get_state_subscribe_memo_and_pinned_counts(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify scoped get_state, memoized subscribe, opt-in BLE discovery, live registry_rev, and controls dedup."""
    _entry, _sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, with_ble_tag=True
    )
    assert coord is not None
    coord.update_device_config(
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
        hass, "custom.jpg", make_jpeg_bytes(64, 64), name="Beach Shot"
    )
    conn = make_ws_connection(hass)
    try:
        # 1) Resource-scoped get_state for discovered omits heavy unrelated slices
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/get_state",
            resources=["discovered"],
            include_catalog=False,
            include_locale=False,
            studio_rev=STUDIO_REV,
        )
        part_res = conn.results[-1][1]
        assert part_res["studio_rev"] == STUDIO_REV
        assert "discovered_ble_devices" in part_res
        assert "discovered_latter_devices" in part_res
        assert "ignored_latter_devices" in part_res
        for omitted in (
            "catalog",
            "system_wallpapers",
            "locale_strings",
            "system_controls",
            "device_prefs",
            "internal_logs",
        ):
            assert omitted not in part_res

        # 2) Resource-scoped get_state with include_logs=True returns internal_logs cleanly
        await call_ws(
            hass,
            conn,
            2,
            "latter/system/get_state",
            resources=["logs"],
            include_logs=True,
            include_catalog=False,
            include_locale=False,
            studio_rev=STUDIO_REV,
        )
        log_res = conn.results[-1][1]
        assert isinstance(log_res["internal_logs"], list)
        assert "catalog" not in log_res

        # 3) Retired `sections` argument is rejected by WS schema with invalid_format
        await call_ws(
            hass,
            conn,
            3,
            "latter/system/get_state",
            sections=["no_such_section"],
            studio_rev=STUDIO_REV,
        )
        assert conn.errors[-1][:2] == (3, "invalid_format")
        conn.errors.clear()

        # 4) Full get_state: M1 presets-only wallpaper_source + Sentence case + pinned_count (#18) + empty survey rows
        await call_ws(
            hass,
            conn,
            4,
            "latter/system/get_state",
            subentry_id=coord.subentry_id,
            studio_rev=STUDIO_REV,
        )
        full_state = conn.results[-1][1]
        assert "system_controls" not in full_state

        dev_row = next(
            d
            for d in full_state["system_devices"]
            if d["subentry_id"] == coord.subentry_id
        )
        tag_row = next(
            d for d in full_state["system_devices"] if d["subentry_id"] == "sub_tag"
        )
        assert dev_row["prefs"]["wallpaper_source"] == full_state["config"]["wallpaper_source"]
        assert uploaded["id"] != dev_row["prefs"]["wallpaper_source"]
        assert dev_row["pinned_count"] == 2
        assert tag_row["pinned_count"] == 0
        assert dev_row["ble_survey_rows"] == []

        # 5) Resource-scoped subscribe with include_catalog=False, include_locale=False
        conn.messages.clear()
        await call_ws(
            hass,
            conn,
            10,
            "latter/system/subscribe",
            resources=["system", f"device/{coord.subentry_id}"],
            include_catalog=False,
            include_locale=False,
            studio_rev=STUDIO_REV,
        )
        init_evt = conn.messages[-1]["event"]
        assert "catalog" not in init_evt
        assert "discovered_ble_devices" not in init_evt
        assert "locale_strings" not in init_evt
        assert "session" in init_evt
        assert init_evt["session"]["role"] == "admin"
        assert "system.write" in init_evt["session"]["permissions"]
        assert "device_groups" in init_evt
        assert "system_config" in init_evt
        assert "config" in init_evt
        assert "capabilities" in init_evt
        assert "device_prefs" in init_evt

        # Unchanged entity tick is completely suppressed by ResourceChangeGate
        conn.messages.clear()
        coord.async_update_listeners()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        assert conn.messages == []

        # Registry update wakes catalog_gate even when initial subscribe passed include_catalog=False
        conn.messages.clear()
        ensure_area(hass, "Study", area_id="study")
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        cat_push = conn.messages[-1]["event"]
        assert "catalog" in cat_push

        # 6) Second subscriber targeting photos resource receives photo_collections & session
        conn2 = make_ws_connection(hass)
        await call_ws(
            hass,
            conn2,
            20,
            "latter/system/subscribe",
            resources=["system", "photos"],
            include_catalog=False,
            include_locale=False,
            studio_rev=STUDIO_REV,
        )
        init_evt2 = conn2.messages[-1]["event"]
        assert "photo_collections" in init_evt2
        assert "config" not in init_evt2
        assert init_evt2["subscribed_resources"] == ["system", "photos"]
        for unsub in list(conn.subscriptions.values()):
            unsub()
        for unsub in list(conn2.subscriptions.values()):
            unsub()
    finally:
        delete_photo(hass, uploaded["id"])


def test_resource_change_gate_rev_stable_slices() -> None:
    """ResourceChangeGate suppresses unchanged rev-stable slices and passes through mutated slices only."""
    spec = parse_subscription_resources(["system", "site/primary", "device/sub_a", "presence"])
    assert spec.site_id == "primary"
    assert spec.device_subentry_id == "sub_a"
    assert spec.include_presence is True

    gate = ResourceChangeGate()
    baseline = {
        "device_groups": [{"id": "wall_panels"}],
        "system_config": {"weather_entity": "weather.home"},
        "config": {"device_group": "wall_panels"},
        "capabilities": {"has_imu": False},
        "device_prefs": [{"key": "manual_brightness", "value": 80}],
        "live": {"area_presence_grid": [{"area_id": "kitchen", "lux": "100"}]},
    }
    gate.record_initial(baseline)

    # Identical payload emits nothing
    same = {k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in baseline.items()}
    assert gate.filter_unchanged(same) is False
    assert same == {}

    # Device pref mutation emits only device_prefs
    dev_mut = {
        **baseline,
        "device_prefs": [{"key": "manual_brightness", "value": 60}],
    }
    assert gate.filter_unchanged(dev_mut) is True
    assert list(dev_mut.keys()) == ["device_prefs"]

    # Illuminance / occupancy change emits only live
    lux_mut = {
        **baseline,
        "device_prefs": [{"key": "manual_brightness", "value": 60}],
        "live": {"area_presence_grid": [{"area_id": "kitchen", "lux": "250"}]},
    }
    assert gate.filter_unchanged(lux_mut) is True
    assert list(lux_mut.keys()) == ["live"]
    cap_mut = {**lux_mut, "capabilities": {"has_imu": True}}
    assert gate.filter_unchanged(cap_mut) is True
    assert list(cap_mut.keys()) == ["capabilities"]


@pytest.mark.asyncio
async def test_expected_config_rev_conflicts_across_all_site_mutations_and_imports(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """All 11 site-mutating commands + system/device import reject stale expected_config_rev with `conflict`."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None
    esp_extra, _mac_extra = make_esphome_device(
        hass, slug="unadopted_panel", mac="aa:bb:cc:dd:ee:99", name="Unadopted Panel"
    )
    await async_execute_studio_command(
        hass,
        "create_device_group",
        {"name": "Deletable Target"},
        scope="system",
    )
    stale_rev = get_system_config_rev(hass) + 99

    site_commands: list[tuple[str, dict[str, Any]]] = [
        ("set_area_fusion", {"area_id": "living_room", "mode": "ble_only"}),
        ("set_area_illuminance", {"area_id": "living_room", "entity_id": "auto"}),
        ("set_ble_scanner_offset", {"scanner_source": "AA:BB:CC:DD:EE:FF", "offset_db": 2.0}),
        (
            "capture_ble_area_signature",
            {"area_id": "living_room", "survey_subentry_id": coord.subentry_id},
        ),
        ("clear_ble_area_signature", {"area_id": "living_room"}),
        ("create_device_group", {"name": "Conflict Group"}),
        ("update_group_baseline", {"group_id": "wall_panels", "config": {"backlight": 55}}),
        ("delete_device_group", {"group_id": "deletable_target"}),
        ("apply_batch_device_setting", {"target": "all", "config": {"backlight": 55}}),
        ("ignore_discovered_device", {"esphome_device_id": esp_extra.id}),
        ("unignore_discovered_device", {"esphome_device_id": esp_extra.id}),
    ]
    assert coord.presence.ble_tracker is not None
    with patch.object(
        coord.presence.ble_tracker,
        "capture_area_signature",
        return_value={"AA:BB:CC:DD:EE:FF": {"rssi": -55.0, "n": 3}},
    ):
        for cmd_name, payload in site_commands:
            with pytest.raises(StudioCommandError) as exc_info:
                await async_execute_studio_command(
                    hass,
                    cmd_name,
                    {**payload, "expected_config_rev": stale_rev},
                    scope="system",
                )
            assert (
                exc_info.value.code == "conflict"
            ), f"{cmd_name} did not enforce expected_config_rev"

    # System import & device import also reject stale expected_config_rev with `conflict`
    conn = make_ws_connection(hass)
    await call_ws(
        hass,
        conn,
        100,
        "latter/system/command",
        command="export_system_backup",
        payload={},
        studio_rev=STUDIO_REV,
    )
    sys_bundle = conn.results[-1][1]["bundle"]
    await call_ws(
        hass,
        conn,
        101,
        "latter/system/command",
        command="import_system_backup",
        payload={"bundle": sys_bundle, "expected_config_rev": stale_rev},
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][:2] == (101, "conflict")

    await call_ws(
        hass,
        conn,
        102,
        "latter/device/command",
        command="export_device_backup",
        subentry_id=coord.subentry_id,
        payload={},
        studio_rev=STUDIO_REV,
    )
    dev_bundle = conn.results[-1][1]["bundle"]
    await call_ws(
        hass,
        conn,
        103,
        "latter/device/command",
        command="import_device_backup",
        subentry_id=coord.subentry_id,
        payload={"bundle": dev_bundle},
        expected_config_rev=coord.prefs.device_config_rev + 99,
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][:2] == (103, "conflict")


async def test_photo_pagination_groups_subscribe_catalog_filter_and_rssi_deadband(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify browse_photo_library pagination, opt-in include_controls, catalog domain filtering, and 3 dBm RSSI deadband."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        uploaded = save_test_photo_bytes(
            hass, "sunset.jpg", make_jpeg_bytes(48, 48), name="Sunset Pier"
        )
        conn = make_ws_connection(hass)

        # 1) browse_photo_library pagination, filtering, search, exclude_dynamic, and explicit ids lookup
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="browse_photo_library",
            payload={"page": 1, "page_size": 2, "collection": "__all__"},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        p1 = conn.results[-1][1]
        assert len(p1["items"]) == 2
        assert p1["total"] >= 3
        assert p1["total_pages"] >= 2
        assert all("shape=square" in item["thumb_url"] for item in p1["items"])

        await call_ws(
            hass,
            conn,
            2,
            "latter/system/command",
            command="browse_photo_library",
            payload={"query": "Sunset Pier", "collection": "__uploads__", "exclude_dynamic": True},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        search_res = conn.results[-1][1]
        assert [item["id"] for item in search_res["items"]] == [uploaded["id"]]

        await call_ws(
            hass,
            conn,
            3,
            "latter/system/command",
            command="browse_photo_library",
            payload={"ids": [uploaded["id"]]},
            studio_rev=STUDIO_REV,
        )
        assert [item["id"] for item in conn.results[-1][1]["items"]] == [uploaded["id"]]

        # 2) Resource-scoped subscribe with "groups" includes device_groups + system_devices[*]["prefs"] and omits retired system_controls
        sub_conn = make_ws_connection(hass)
        await call_ws(
            hass,
            sub_conn,
            10,
            "latter/system/subscribe",
            resources=["system", f"device/{coord.subentry_id}", "groups"],
            studio_rev=STUDIO_REV,
        )
        evt = sub_conn.messages[0]["event"]
        assert "device_groups" in evt
        assert "system_controls" not in evt
        assert isinstance(evt["system_devices"][0]["prefs"], dict)

        # 3) Catalog-relevant registry event filter ignores unrelated domains (update/sun/zone)
        assert is_catalog_relevant_registry_event(
            "entity_registry_updated",
            {"entity_id": "update.core_update"},
            CATALOG_RELEVANT_DOMAINS,
        ) is False
        assert is_catalog_relevant_registry_event(
            "entity_registry_updated",
            {"entity_id": "tts.piper"},
            CATALOG_RELEVANT_DOMAINS,
        ) is True
        assert is_catalog_relevant_registry_event(
            "area_registry_updated",
            {"area_id": "living_room"},
            CATALOG_RELEVANT_DOMAINS,
        ) is True

        # 4) 3 dBm Wi-Fi RSSI deadband in ResourceChangeGate & live WS entity listener
        assert quantize_rssi_bucket(-61) == -60
        assert quantize_rssi_bucket(-60) == -60
        assert quantize_rssi_bucket(-65) == -66
        hgate = ResourceChangeGate()
        hgate.record_initial(
            {"system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -61}]},
        )
        same_bucket = {"system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -60}]}
        assert hgate.filter_unchanged(same_bucket) is False
        assert "system_devices" not in same_bucket
        cross_bucket = {"system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -65}]}
        assert hgate.filter_unchanged(cross_bucket) is True
        assert "system_devices" in cross_bucket

        # Live _wi_fi_signal state change within same 3 dBm bucket (-61 -> -60) does NOT wake subscriber!
        wifi_eid = f"sensor.{coord.device_slug}_wi_fi_signal"
        hass.states.async_set(wifi_eid, "-61", {"unit_of_measurement": "dBm"})
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
        await hass.async_block_till_done()
        sub_conn.messages.clear()

        hass.states.async_set(wifi_eid, "-60", {"unit_of_measurement": "dBm"})
        await hass.async_block_till_done()
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
        await hass.async_block_till_done()
        assert [m for m in sub_conn.messages if m["event"].get("type") == "state"] == []
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_resource_subscription_spec_and_change_gate_precision() -> None:
    """ResourceSubscriptionSpec isolates slices and ResourceChangeGate deduplicates unchanged live state."""
    spec = parse_subscription_resources(["system", "device/sub_a", "presence"])
    assert spec.include_system is True
    assert spec.device_subentry_id == "sub_a"
    assert spec.include_presence is True
    assert spec.include_discovered is False
    assert spec.include_groups is False

    gate = ResourceChangeGate()
    grid_v1 = [{"area_id": "living_room", "occupied": True, "occupants": ["pocket_dev"]}]
    grid_v2 = [{"area_id": "living_room", "occupied": False, "occupants": []}]

    initial = {"live": {"active_area_id": "living_room", "area_presence_grid": grid_v1}}
    gate.record_initial(initial)
    assert "area_presence_grid" in initial["live"]

    # Unchanged live slice is stripped cleanly
    push_same = {"live": {"active_area_id": "living_room", "area_presence_grid": list(grid_v1)}}
    assert gate.filter_unchanged(push_same) is False
    assert "live" not in push_same

    # Changed live slice passes through and updates digest
    push_changed = {"live": {"active_area_id": "living_room", "area_presence_grid": grid_v2}}
    assert gate.filter_unchanged(push_changed) is True
    assert push_changed["live"]["area_presence_grid"] == grid_v2

    # Subsequent identical push strips live again
    push_same_v2 = {"live": {"active_area_id": "living_room", "area_presence_grid": list(grid_v2)}}
    assert gate.filter_unchanged(push_same_v2) is False
    assert "live" not in push_same_v2
