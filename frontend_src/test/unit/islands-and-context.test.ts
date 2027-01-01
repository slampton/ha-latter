/**
 * Phase 6 unit tests:
 *  - W3C `context-request` `ContextProvider` & `ContextConsumer`
 *  - `ScopeContext`, RBAC `session` & `store.can(perm)` gating, `setSiteScope()`
 *  - `checkPrefProtocolSupport` (`min_protocol_rev` & `required_cap`) & unified settings renderer
 *  - 4 Hz BLE survey delta isolation (`subscribeBleSurveyDelta` bypasses root `requestUpdate()`)
 *  - `deriveGroupCapabilities` driven directly from `GROUP_ARCHETYPE_CAPABILITIES`
 *  - Encapsulated `LitElement` islands (`<latter-entity-combobox>`, `<latter-sortable-list>`, `<latter-system-presence-view>`)
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { LatterEntityCombobox } from "../../src/components/islands/latter-entity-combobox.js";
import { LatterSortableList } from "../../src/components/islands/latter-sortable-list.js";
import {
  deriveGroupCapabilities,
  renderUnifiedDevicePrefRow,
} from "../../src/components/settings-renderer.js";
import { GROUP_ARCHETYPE_CAPABILITIES, PROTOCOL_CAP_BITS } from "../../src/constants.js";
import {
  ContextConsumer,
  ContextProvider,
  createContext,
} from "../../src/lib/context.js";
import type { ReactiveController, ReactiveControllerHost, TemplateResult } from "../../src/lib/lit.js";
import { checkPrefProtocolSupport } from "../../src/state/store-types.js";
import type { DeviceGroup, DevicePrefItem, HomeAssistant } from "../../src/types.js";
import { createHeadlessStore, flattenWithDirectives } from "./test-harness.js";

class MockEventHost extends EventTarget implements ReactiveControllerHost {
  updates = 0;
  readonly controllers: ReactiveController[] = [];
  updateComplete = Promise.resolve(true);

  addController(controller: ReactiveController): void {
    this.controllers.push(controller);
  }
  removeController(controller: ReactiveController): void {
    const idx = this.controllers.indexOf(controller);
    if (idx >= 0) this.controllers.splice(idx, 1);
  }
  requestUpdate(): void {
    this.updates += 1;
  }
  connectAll(): void {
    for (const c of this.controllers) c.hostConnected?.();
  }
  disconnectAll(): void {
    for (const c of this.controllers) c.hostDisconnected?.();
  }
}

describe("Phase 6: Context protocol, ScopeContext, RBAC session, protocol gating & islands", () => {
  it("delivers values synchronously via W3C context-request, broadcasts updates, and cleans up on disconnect", () => {
    const testCtx = createContext<string>("test-ctx");
    const host = new MockEventHost();
    const provider = new ContextProvider(host, testCtx, "initial");
    const received: string[] = [];
    const consumer = new ContextConsumer(host, testCtx, (v) => received.push(v));

    provider.hostConnected();
    consumer.hostConnected();

    assert.equal(consumer.value, "initial");
    assert.deepEqual(received, ["initial"]);
    assert.equal(host.updates, 1);

    provider.setValue("updated");
    assert.equal(consumer.value, "updated");
    assert.deepEqual(received, ["initial", "updated"]);
    assert.equal(host.updates, 2);

    // Same value is a no-op
    provider.setValue("updated");
    assert.equal(host.updates, 2);

    // Disconnecting consumer unsubscribes it cleanly
    consumer.hostDisconnected();
    provider.setValue("after-disconnect");
    assert.equal(consumer.value, "updated");
    assert.deepEqual(received, ["initial", "updated"]);

    provider.hostDisconnected();
  });

  it("enforces ScopeContext, RBAC session permissions, and multi-site setSiteScope() re-subscription", async () => {
    const subCalls: Array<Record<string, unknown>> = [];
    const { store } = createHeadlessStore({
      session: {
        role: "guest",
        permissions: ["system.read"],
        sites: [
          { id: "primary", name: "Primary", is_default: true },
          { id: "annex", name: "Annex", is_default: false },
        ],
        active_site_id: "primary",
      },
    });

    assert.equal(store.can("system.read"), true);
    assert.equal(store.can("devices.operate"), false);
    assert.equal(store.can("devices.write"), false);
    assert.equal(store.can("system.write"), false);
    assert.equal(store.can("logs.read"), false);

    // Device scope vs System scope vs Site scope
    store.currentScope = "device";
    store.deviceSelected = true;
    store.activeSubentryId = "sub_desk";
    assert.deepEqual(store.scopeContext, {
      scope: "device",
      site_id: "primary",
      subentry_id: "sub_desk",
    });

    store.currentScope = "system";
    assert.deepEqual(store.scopeContext, {
      scope: "system",
      site_id: "primary",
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

    // Switching site updates scopeContext to "site" and subscribes to site/annex
    store.setSiteScope("annex");
    await Promise.resolve();
    await Promise.resolve();
    assert.deepEqual(store.scopeContext, {
      scope: "site",
      site_id: "annex",
    });
    const lastSub = subCalls.at(-1);
    assert.equal(lastSub?.site_id, "annex");
    assert.ok(
      Array.isArray(lastSub?.resources) &&
        (lastSub.resources as string[]).includes("site/annex"),
    );

    store.hostDisconnected();
  });

  it("gates Device prefs on proto_rev & proto_caps with inline hints and disables writes for guest role", () => {
    // Unknown / offline proto_rev never falsely disables controls
    assert.deepEqual(
      checkPrefProtocolSupport({ min_protocol_rev: 3, required_cap: "two_way_audio" }, {}),
      { supported: true },
    );

    // Outdated proto_rev blocks with localized hint
    const revRes = checkPrefProtocolSupport(
      { min_protocol_rev: 3 },
      { proto_rev: 2, proto_caps: 0xffff },
    );
    assert.equal(revRes.supported, false);
    assert.match(revRes.hint || "", /protocol v3/i);

    // Missing capability bit blocks with localized hint (bit 0 = icon_cache, bit 1 = two_way_audio)
    const capRes = checkPrefProtocolSupport(
      { min_protocol_rev: 3, required_cap: "two_way_audio" },
      { proto_rev: 3, proto_caps: 1 << PROTOCOL_CAP_BITS.icon_cache },
    );
    assert.equal(capRes.supported, false);
    assert.match(capRes.hint || "", /two_way_audio/);

    // Matching proto_rev + capability bitmask (`1 << bitPos`) passes
    const okRes = checkPrefProtocolSupport(
      { min_protocol_rev: 3, required_cap: "two_way_audio" },
      { proto_rev: 3, proto_caps: 1 << PROTOCOL_CAP_BITS.two_way_audio },
    );
    assert.deepEqual(okRes, { supported: true });

    // Unified renderer disables unsupported control & shows inline hint
    const { store } = createHeadlessStore({
      live: { proto_rev: 2, proto_caps: 0 },
      session: {
        role: "admin",
        permissions: ["devices.write", "system.read"],
        sites: [{ id: "primary", name: "Primary", is_default: true }],
        active_site_id: "primary",
      },
    });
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

    // Guest role disables supported preference even when protocol is satisfied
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
    const guestHtml = flattenWithDirectives(renderUnifiedDevicePrefRow(store, gatedPref));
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

    // Island listener fired, root host did NOT re-render!
    assert.equal(islandTicks, 1);
    assert.equal(updateCount(), beforeUpdates);

    // Unsubscribing falls back to root host requestUpdate()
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
