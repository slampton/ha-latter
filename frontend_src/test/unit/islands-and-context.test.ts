/**
 * Studio Architecture Unit Tests (`D-111`, Multi-Site Routing, RBAC & Privacy Shield, `<latter-dialog>`, & Islands):
 *  - `StudioIslandElement` `.store` reactive subscription & `<latter-dialog>` lifecycle rendering
 *  - `ScopeContext`, RBAC `session` & `store.can(perm)` (`privacy.shielded` for `msp_admin` vs `admin`), `setSiteScope()`
 *  - `/latter/sites` & `/latter/sites/<site_id>/...` multi-site URL routing (`buildSiteScopedPath`, `applyRoute`)
 *  - `checkPrefProtocolSupport` (`min_protocol_rev` & `required_cap`) & unified `renderBoundSettingRow`
 *  - 4 Hz BLE survey delta isolation (`subscribeBleSurveyDelta` bypasses root `requestUpdate()`)
 *  - `deriveGroupCapabilities` driven directly from `GROUP_ARCHETYPE_CAPABILITIES`
 *  - Encapsulated `LitElement` islands (`<latter-entity-combobox>`, `<latter-sortable-list>`)
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { LatterDialog, renderLatterDialog } from "../../src/components/dialogs/latter-dialog.js";
import { LatterEntityCombobox } from "../../src/components/islands/latter-entity-combobox.js";
import { LatterSortableList } from "../../src/components/islands/latter-sortable-list.js";
import { StudioIslandElement } from "../../src/components/islands/studio-island-base.js";
import {
  deriveGroupCapabilities,
  renderBoundSettingRow,
  renderUnifiedDevicePrefRow,
} from "../../src/components/settings-renderer.js";
import { GROUP_ARCHETYPE_CAPABILITIES, PROTOCOL_CAP_BITS } from "../../src/constants.js";
import { html, type TemplateResult } from "../../src/lib/lit.js";
import { buildSiteScopedPath } from "../../src/state/routing.js";
import { checkPrefProtocolSupport } from "../../src/state/store-types.js";
import type { DeviceGroup, DevicePrefItem, HomeAssistant } from "../../src/types.js";
import { renderSitesListView } from "../../src/views/sites-list-view.js";
import { createHeadlessStore, flattenWithDirectives } from "./test-harness.js";

class TestStudioIsland extends StudioIslandElement {
  islandRenders = 0;
  override requestUpdate(name?: PropertyKey, oldValue?: unknown): void {
    if (name === undefined) this.islandRenders += 1;
    super.requestUpdate(name, oldValue);
  }
  protected override performUpdate(): void {
    // Headless Node unit test has no DOM document.createComment.
  }
}
if (typeof customElements !== "undefined" && !customElements.get("test-studio-island-w4")) {
  customElements.define("test-studio-island-w4", TestStudioIsland);
}

describe("D-111 StudioIslandElement, <latter-dialog>, Multi-Site Routing, RBAC & Privacy Shield", () => {
  it("subscribes StudioIslandElement via .store property, cleans up on disconnect, and renders <latter-dialog>", () => {
    const { store } = createHeadlessStore();
    const island = new TestStudioIsland();
    island.store = store;
    island.connectedCallback();
    assert.equal(store.hasSubscribers, true);

    store.notifySubscribers();
    assert.equal(island.islandRenders, 1);

    island.disconnectedCallback();
    assert.equal(store.hasSubscribers, false);
    store.notifySubscribers();
    assert.equal(island.islandRenders, 1);

    const dlg = new LatterDialog();
    dlg.dialogId = "latter-unit-dlg";
    dlg.open = true;
    dlg.labelledBy = "unit-dlg-title";
    dlg.errorMessage = "Modal validation failed";
    dlg.politeText = "Saved";
    dlg.body = html`<h2 id="unit-dlg-title">Unit dialog</h2>`;
    const dlgHtml = flattenWithDirectives(
      (dlg as unknown as { render(): TemplateResult }).render(),
    );
    assert.match(dlgHtml, /id=latter-unit-dlg/);
    assert.match(dlgHtml, /data-dialog-live-polite/);
    assert.match(dlgHtml, /Modal validation failed/);

    const helperHtml = flattenWithDirectives(
      renderLatterDialog({
        id: "latter-helper-dlg",
        open: false,
        labelledBy: "helper-dlg-title",
        onRequestClose: () => {},
        body: html`<p id="helper-dlg-title">Closed</p>`,
      }),
    );
    assert.match(helperHtml, /<latter-dialog/);
    store.hostDisconnected();
  });

  it("enforces ScopeContext, RBAC session, msp_admin Privacy Shield, multi-site URLs, and Sites console", async () => {
    const subCalls: Array<Record<string, unknown>> = [];
    const { store } = createHeadlessStore({
      session: {
        role: "msp_admin",
        permissions: ["system.read", "devices.write", "system.write"],
        sites: [
          { id: "primary", name: "North Campus", is_default: true, device_count: 2 },
          { id: "annex", name: "South Annex", is_default: false, device_count: 1 },
        ],
        active_site_id: "primary",
      },
    });

    assert.equal(store.can("system.read"), true);
    assert.equal(store.can("devices.write"), true);
    assert.equal(store.can("privacy.shielded"), false, "msp_admin must be blocked by Privacy Shield");
    assert.equal(store.can("logs.read"), false);

    // Multi-site URL builders & route parsing
    assert.equal(buildSiteScopedPath("primary", "/devices"), "/latter/devices");
    assert.equal(buildSiteScopedPath("annex", "/devices/sub_desk/display"), "/latter/sites/annex/devices/sub_desk/display");

    store.applyRoute({ prefix: "/latter", path: "/sites" }, { subscribe: false });
    assert.equal(store.currentScope, "sites");
    assert.equal(store.currentViewId, "sites_overview");
    const sitesHtml = flattenWithDirectives(renderSitesListView(store));
    assert.match(sitesHtml, /North Campus/);
    assert.match(sitesHtml, /South Annex/);

    store.applyRoute({ prefix: "/latter", path: "/sites/annex/system/presence" }, { subscribe: false });
    assert.equal(store.activeSiteId, "annex");
    assert.equal(store.currentScope, "system");
    assert.equal(store.currentViewId, "area_tracking");
    assert.deepEqual(store.scopeContext, { scope: "site", site_id: "annex" });

    store.setSiteScope("primary");
    store.currentScope = "device";
    store.deviceSelected = true;
    store.activeSubentryId = "sub_desk";
    assert.deepEqual(store.scopeContext, {
      scope: "device",
      site_id: "primary",
      subentry_id: "sub_desk",
    });

    const hass: HomeAssistant = {
      states: {},
      connection: {
        subscribeMessage: async (_cb, msg) => {
          subCalls.push(structuredClone(msg));
          return () => {};
        },
      },
      callWS: async <T = unknown>() => structuredClone(store.state) as T,
    };
    store.setHass(hass);
    await store.ensureSubscription(true);
    assert.equal(subCalls.at(-1)?.site_id, "primary");

    store.setSiteScope("annex");
    await Promise.resolve();
    await Promise.resolve();
    assert.deepEqual(store.scopeContext, { scope: "site", site_id: "annex" });
    const lastSub = subCalls.at(-1);
    assert.equal(lastSub?.site_id, "annex");
    assert.ok(Array.isArray(lastSub?.resources) && (lastSub.resources as string[]).includes("site/annex"));

    store.hostDisconnected();
  });

  it("gates Device/Group/Batch controls via renderBoundSettingRow on proto_rev, proto_caps, and RBAC", () => {
    assert.deepEqual(
      checkPrefProtocolSupport({ min_protocol_rev: 3, required_cap: "two_way_audio" }, {}),
      { supported: true },
    );

    const revRes = checkPrefProtocolSupport(
      { min_protocol_rev: 3 },
      { proto_rev: 2, proto_caps: 0xffff },
    );
    assert.equal(revRes.supported, false);
    assert.match(revRes.hint || "", /protocol v3/i);

    const capRes = checkPrefProtocolSupport(
      { min_protocol_rev: 3, required_cap: "two_way_audio" },
      { proto_rev: 3, proto_caps: 1 << PROTOCOL_CAP_BITS.icon_cache },
    );
    assert.equal(capRes.supported, false);
    assert.match(capRes.hint || "", /two_way_audio/);

    const okRes = checkPrefProtocolSupport(
      { min_protocol_rev: 3, required_cap: "two_way_audio" },
      { proto_rev: 3, proto_caps: 1 << PROTOCOL_CAP_BITS.two_way_audio },
    );
    assert.deepEqual(okRes, { supported: true });

    const { store } = createHeadlessStore({
      live: { proto_rev: 2, proto_caps: 0 },
      session: {
        role: "admin",
        permissions: ["devices.write", "system.read", "privacy.shielded"],
        sites: [{ id: "primary", name: "Primary", is_default: true }],
        active_site_id: "primary",
      },
    });
    assert.equal(store.can("privacy.shielded"), true);

    const gatedPref: DevicePrefItem = {
      key: "wake_word_mode",
      label: "Wake word mode",
      section: "voice",
      group_tier: "behavior",
      domain: "select",
      value: "always_on",
      options: ["always_on", "docked_only", "disabled"],
      min_protocol_rev: 3,
    };
    const gatedHtml = flattenWithDirectives(renderUnifiedDevicePrefRow(store, gatedPref));
    assert.match(gatedHtml, /protocol v3/i);
    assert.match(gatedHtml, /disabled/);

    store.ingestPayload(
      {
        ...store.state!,
        live: { proto_rev: 3, proto_caps: 0xffff },
        session: {
          role: "guest",
          permissions: ["system.read"],
          sites: [{ id: "primary", name: "Primary", is_default: true }],
          active_site_id: "primary",
        },
      },
      false,
    );
    const guestHtml = flattenWithDirectives(
      renderBoundSettingRow(store, "wake_word_mode", {
        binding: { kind: "device", pref: gatedPref },
      }),
    );
    assert.doesNotMatch(guestHtml, /protocol v3/i);
    assert.match(guestHtml, /disabled/);

    store.hostDisconnected();
  });

  it("isolates 4 Hz BLE survey deltas to subscribeBleSurveyDelta listeners without re-rendering root host", () => {
    const { store, updateCount } = createHeadlessStore();
    let islandTicks = 0;
    const unsub = store.subscribeBleSurveyDelta(() => {
      islandTicks += 1;
    });

    const beforeUpdates = updateCount();
    store.applyBleSurveyDelta({
      type: "ble_survey_delta",
      subentry_id: "sub_pocket",
      ble_survey_rows: [
        {
          scanner_source: "aa:bb:cc:dd:ee:01",
          scanner_name: "Kitchen Proxy",
          area_id: "kitchen",
          area_name: "Kitchen",
          raw_rssi: -59,
          offset_db: 0,
          effective_rssi: -59,
          distance_m: 1.5,
          age_seconds: 0,
          is_fresh: true,
          is_winner: true,
        },
      ],
      ble_packets_seen: 44,
    });

    assert.equal(islandTicks, 1);
    assert.equal(updateCount(), beforeUpdates);

    unsub();
    store.applyBleSurveyDelta({
      type: "ble_survey_delta",
      subentry_id: "sub_pocket",
      ble_survey_rows: [],
      ble_packets_seen: 45,
    });
    assert.equal(islandTicks, 1);
    assert.equal(updateCount(), beforeUpdates + 1);

    store.hostDisconnected();
  });

  it("derives group archetype capabilities directly from studio_contract.json GROUP_ARCHETYPE_CAPABILITIES", () => {
    for (const [id, archetype] of Object.entries(GROUP_ARCHETYPE_CAPABILITIES)) {
      const grp: DeviceGroup = {
        id,
        name: id,
        description: "",
        builtin: true,
        include_display: false,
        include_interface: false,
        device_config: {},
      };
      const caps = deriveGroupCapabilities(grp, []);
      if (typeof archetype.is_round === "boolean") {
        assert.equal(caps.is_round, archetype.is_round, `${id}.is_round`);
      }
      if (typeof archetype.has_battery === "boolean") {
        assert.equal(caps.has_battery, archetype.has_battery, `${id}.has_battery`);
      }
      if (typeof archetype.grid_cols === "number") {
        assert.equal(caps.grid_cols, archetype.grid_cols, `${id}.grid_cols`);
      }
    }
  });

  it("renders encapsulated <latter-entity-combobox> and <latter-sortable-list> islands cleanly", () => {
    const combo = new LatterEntityCombobox();
    combo.config = {
      id: "island-cb",
      value: "light.kitchen",
      options: [{ id: "light.kitchen", name: "Kitchen Light", domain: "light" }],
      onChange: () => {},
    };
    const cbHtml = flattenWithDirectives(
      (combo as unknown as { render(): TemplateResult }).render(),
    );
    assert.match(cbHtml, /role="combobox"/);
    assert.match(cbHtml, /id=island-cb/);

    const sortable = new LatterSortableList();
    sortable.mode = "list";
    sortable.listOptions = {
      id: "island-list",
      items: ["a", "b"],
      getKey: (x) => String(x),
      getLabel: (x) => `Item ${String(x)}`,
      renderContent: (x) => `Body ${String(x)}`,
      onReorder: () => {},
    };
    const sortHtml = flattenWithDirectives(
      (sortable as unknown as { render(): TemplateResult }).render(),
    );
    assert.match(sortHtml, /Body a/);
    assert.match(sortHtml, /Body b/);
  });
});
