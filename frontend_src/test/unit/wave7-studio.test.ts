/**
 * Wave 7 Studio regression unit tests:
 *  1. Cold-load `#presence` BLE survey subscription reconciliation (`[A-9]`).
 *  2. Mixed scalar + pill `BatchController.applyBatchDraft` rev handling (`[A-8]`).
 *  3. `runConfirmedAction` modal error retention (`[A-14]`).
 *  4. `FocusSafeDirective` post-blur sync + collision-proof `repeat()` duplicate keys (`[A-11]`).
 *  5. `renderRangeControl` active pointer-drag non-clobbering (`[A-10]`).
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { renderRangeControl } from "../../src/components/controls/rows.js";
import {
  focusSafe,
  noChange,
  PartType,
  repeat,
  type DirectiveClass,
  type DirectiveResult,
  type Part,
  type PartInfo,
  type PropertyPart,
  type ReactiveController,
  type ReactiveControllerHost,
} from "../../src/lib/lit.js";
import { DEVICE_PREF_SPECS_CATALOG, STUDIO_REV } from "../../src/protocol-schema.js";
import { StudioStore } from "../../src/state/store.js";
import { renderDeviceDisplayView } from "../../src/views/device-display-view.js";
import type {
  HomeAssistant,
  SharedControlItem,
  StudioStatePayload,
  SystemDeviceEntry,
} from "../../src/types.js";

function makeHost(): ReactiveControllerHost & HTMLElement {
  const controllers: ReactiveController[] = [];
  const host = {
    isConnected: true,
    updateCount: 0,
    addController(c: ReactiveController) {
      controllers.push(c);
    },
    removeController(c: ReactiveController) {
      const idx = controllers.indexOf(c);
      if (idx >= 0) controllers.splice(idx, 1);
    },
    requestUpdate() {
      host.updateCount += 1;
    },
    updateComplete: Promise.resolve(true),
  };
  return host as unknown as ReactiveControllerHost & HTMLElement;
}

function makeDevice(
  subentryId: string,
  slug: string,
  title: string,
  rev: number,
): SystemDeviceEntry {
  return {
    subentry_id: subentryId,
    device_config_rev: rev,
    device_slug: slug,
    title,
    model_label: "Waveshare 4-inch",
    area_id: "living_room",
    has_assigned_area: true,
    area_label: "Living Room",
    status_code: "online",
    status_label: "Online",
    is_online: true,
    kind: "device",
    has_battery: true,
    has_imu: true,
    is_round: false,
    hw_jpeg: false,
    is_roaming: true,
    device_group: "custom",
    device_remote_group: "",
    device_group_name: "Custom",
    assigned_person: "",
    active_area_name: "Living Room",
    is_latter_native: true,
    battery_level: 85,
    is_charging: false,
    is_usb_connected: false,
    wifi_rssi: -55,
    ip_address: "192.168.1.50",
    has_ble: true,
    ble_tracked: true,
    ble_winning_rssi: -58,
    ble_winning_distance_m: 1.4,
    ble_survey_rows: [],
    ble_packets_seen: 12,
    is_current: true,
  };
}

function makePayload(overrides: Partial<StudioStatePayload> = {}): StudioStatePayload {
  return {
    subentry_id: "sub-1",
    title: "Desk A",
    version: "0.9.0",
    studio_rev: STUDIO_REV,
    system_config_rev: 3,
    device_config_rev: 5,
    internal_logs: [],
    system_devices: [makeDevice("sub-1", "desk_a", "Desk A", 5)],
    issues: [],
    ble_proxy_count: 1,
    discovered_ble_devices: [],
    system_controls: [],
    device_groups: [],
    system_config: {
      weather_entity: "",
      alarm_entity: "",
      thermostat_entities: [],
      lock_entities: [],
      garage_entities: [],
      vacuum_entities: [],
      broadcast_speakers: [],
      broadcast_phrases: [],
      camera_entities: [],
      remotes_list: [],
      remote_groups: [],
      volume_overrides: [],
      calendar_entities: [],
      custom_colors: [],
      doorbell_noise_reduction: "off",
    },
    system_wallpapers: [],
    capabilities: { has_ble_beacon: true, has_imu: true, has_battery: true },
    config: {},
    device_prefs: [],
    esphome: { device: {}, sections: [] },
    wallpapers: [],
    live: {},
    ...overrides,
  };
}

describe("Wave 7 Studio unit tests", () => {
  it("cold-load #presence reconciles subscription with survey_subentry_id after first payload", async () => {
    const store = new StudioStore(makeHost());

    const subscribeMessages: Array<Record<string, unknown>> = [];
    const hass: HomeAssistant = {
      states: {},
      connection: {
        subscribeMessage: async (_cb, msg) => {
          subscribeMessages.push({ ...msg });
          return () => {};
        },
      },
      callWS: async <T = unknown>() => makePayload() as T,
    };
    store.setHass(hass);
    store.currentScope = "system";
    store.currentViewId = "area_tracking";
    store.bleLiveStreamActive = true;
    store.bleSurveySubentryId = "";
    store.deviceSelected = false;

    // Initial subscribe before any payload arrives has no survey_subentry_id yet.
    await store.ensureSubscription();
    assert.equal(subscribeMessages.length, 1);
    assert.equal(subscribeMessages[0]?.["survey_subentry_id"], undefined);

    // First payload resolves bleSurveySubentryId -> ingestPayload reconciles desired subscription.
    store.ingestPayload(makePayload({ subentry_id: "sub-1" }), false);
    await Promise.resolve();
    await Promise.resolve();

    assert.equal(store.bleSurveySubentryId, "sub-1");
    assert.equal(subscribeMessages.length, 2);
    assert.equal(subscribeMessages[1]?.["survey_subentry_id"], "sub-1");

    store.hostDisconnected();
  });

  it("BatchController.applyBatchDraft flushes pending saves and sends atomic single-call apply_batch_device_setting with per_device_patches (M5)", async () => {
    const store = new StudioStore(makeHost());

    const devA = makeDevice("sub-a", "dev_a", "Dev A", 10);
    const devB = makeDevice("sub-b", "dev_b", "Dev B", 20);
    const pillCtrl: SharedControlItem = {
      pref_key: "dock_apps",
      name: "Dock apps",
      domain: "text",
      section: "interface",
      section_title: "Interface",
      options: ["music", "weather", "cameras"],
      targets: [
        {
          device_slug: "dev_a",
          state: "music",
        },
        {
          device_slug: "dev_b",
          state: "weather",
        },
      ],
    };

    const calls: Array<Record<string, unknown>> = [];
    let flushCalled = 0;
    const origFlush = store.entity.flushAllPendingSettings.bind(store.entity);
    store.entity.flushAllPendingSettings = async () => {
      flushCalled += 1;
      return origFlush();
    };

    const hass: HomeAssistant = {
      states: {},
      connection: {
        subscribeMessage: async () => () => {},
      },
      callWS: async <T = unknown>(msg: Record<string, unknown>): Promise<T> => {
        calls.push({ ...msg });
        if (msg["command"] === "apply_batch_device_setting") {
          return makePayload({
            subentry_id: "sub-a",
            device_config_rev: 11,
            system_devices: [
              makeDevice("sub-a", "dev_a", "Dev A", 11),
              makeDevice("sub-b", "dev_b", "Dev B", 21),
            ],
            system_controls: [pillCtrl],
          }) as T;
        }
        return makePayload() as T;
      },
    };
    store.setHass(hass);

    store.ingestPayload(
      makePayload({
        subentry_id: "sub-a",
        device_config_rev: 10,
        system_devices: [devA, devB],
        system_controls: [pillCtrl],
      }),
      false,
    );
    store.batchTargetFilter = "all";
    // Stage one uniform scalar + one divergent pill delta ("cameras" ON -> "music,cameras" vs "weather,cameras")
    store.groups.stageBatchSetting("screen_brightness", 75);
    store.groups.stageBatchPillToggle(pillCtrl, "cameras", true);

    await store.groups.applyBatchDraft();

    assert.equal(flushCalled, 1);
    assert.equal(calls.length, 1);
    assert.equal(calls[0]?.["command"], "apply_batch_device_setting");
    assert.deepEqual(calls[0]?.["payload"], {
      target: "all",
      config: { screen_brightness: 75 },
      per_device_patches: {
        "sub-a": { dock_apps: "music,cameras" },
        "sub-b": { dock_apps: "weather,cameras" },
      },
      expected_config_rev: 3,
    });
    assert.equal(store.getKnownDeviceConfigRev("sub-a"), 11);
    assert.equal(store.getKnownDeviceConfigRev("sub-b"), 21);

    store.hostDisconnected();
  });

  it("runConfirmedAction retains confirmModal open with modalError on failure and clears busy", async () => {
    const store = new StudioStore(makeHost());

    store.openConfirm({
      title: "Delete collection?",
      consequence: "Removes collection.",
      confirmLabel: "Delete",
      danger: true,
      onConfirm: async () => {
        throw new Error("Simulated backend rejection");
      },
    });
    assert.equal(store.confirmModal.open, true);

    await store.runConfirmedAction();

    assert.equal(store.confirmModal.open, true);
    assert.equal(store.confirmModal.busy, false);
    assert.match(store.modalError, /Simulated backend rejection/);

    store.hostDisconnected();
  });

  it("FocusSafeDirective syncs via host.requestUpdate() once on blur and repeat() avoids __dup_ collisions", () => {
    // 1. FocusSafeDirective blur sync
    const res = focusSafe("initial") as DirectiveResult<DirectiveClass> & {
      _$litDirective$: new (partInfo: PartInfo) => {
        update(part: Part, props: [unknown]): unknown;
      };
    };
    const inst = new res._$litDirective$({ type: PartType.PROPERTY, name: "value" } as PartInfo);

    let blurHandler: (() => void) | null = null;
    let listenerOpts: AddEventListenerOptions | undefined;
    let requestUpdates = 0;

    const fakeRoot = {
      activeElement: null as unknown,
      host: {
        requestUpdate() {
          requestUpdates += 1;
        },
      },
    };
    const fakeInput = {
      tagName: "INPUT",
      type: "text",
      value: "",
      isConnected: true,
      getRootNode: () => fakeRoot,
      addEventListener(
        evt: string,
        fn: () => void,
        opts?: AddEventListenerOptions,
      ) {
        if (evt === "blur") {
          blurHandler = fn;
          listenerOpts = opts;
        }
      },
    };
    const part = {
      type: PartType.PROPERTY,
      name: "value",
      element: fakeInput,
    } as unknown as Part;

    // Initial write populates `.value`
    assert.equal(inst.update(part, ["hello"]), noChange);
    assert.equal(fakeInput.value, "hello");

    // While focused, background update does not clobber `.value` and registers one-shot blur sync
    fakeRoot.activeElement = fakeInput;
    fakeInput.value = "user typing";
    assert.equal(inst.update(part, ["server update"]), noChange);
    assert.equal(fakeInput.value, "user typing");
    assert.ok(blurHandler !== null);
    assert.equal(listenerOpts?.once, true);

    // Firing blur triggers host.requestUpdate()
    (blurHandler as () => void)();
    assert.equal(requestUpdates, 1);

    // Once blurred, next update applies the server value
    fakeRoot.activeElement = null;
    assert.equal(inst.update(part, ["server update"]), noChange);
    assert.equal(fakeInput.value, "server update");

    // 2. Collision-proof repeat() key deduplication
    const items = ["a", "a__dup_1", "a", "a"];
    const repeatRes = repeat(
      items,
      (x) => x,
      (x) => x,
    ) as { values?: [unknown, (item: string, idx: number) => unknown, unknown] };
    const safeKeyFn = repeatRes.values?.[1];
    assert.equal(typeof safeKeyFn, "function");
    const keys = items.map((item, idx) => safeKeyFn!(item, idx));
    assert.equal(new Set(keys).size, items.length);
    assert.deepEqual(keys, ["a", "a__dup_1", "a__dup_2", "a__dup_3"]);
  });

  it("renderRangeControl protects active pointer drag from background value/readout clobbering", () => {
    let committed: number | null = null;
    const tpl = renderRangeControl({
      id: "brightness-slider",
      min: 0,
      max: 100,
      step: 1,
      value: 50,
      unit: "%",
      onCommit: (v) => {
        committed = v;
      },
    }) as { values?: readonly unknown[] };

    const vals = tpl.values ?? [];
    const readoutDir = vals[0] as DirectiveResult<DirectiveClass> & {
      _$litDirective$: new (partInfo: PartInfo) => {
        update(part: PropertyPart, props: [string]): unknown;
      };
    };
    const rangeDir = vals[9] as DirectiveResult<DirectiveClass> & {
      _$litDirective$: new (partInfo: PartInfo) => {
        update(part: PropertyPart, props: [string]): unknown;
      };
    };
    const handlePointerDown = vals[10] as (ev: { currentTarget: unknown }) => void;
    const handleLiveInput = vals[15] as (ev: { currentTarget: unknown }) => void;
    const handleCommit = vals[16] as (ev: { currentTarget: unknown }) => void;

    assert.equal(typeof handlePointerDown, "function");
    assert.equal(typeof handleLiveInput, "function");
    assert.equal(typeof handleCommit, "function");

    const readoutInst = new readoutDir._$litDirective$({
      type: PartType.PROPERTY,
      name: "textContent",
    } as PartInfo);
    const rangeInst = new rangeDir._$litDirective$({
      type: PartType.PROPERTY,
      name: "value",
    } as PartInfo);

    let ariaValueText = "50%";
    const fakeReadout = {
      textContent: "50%",
      classList: { contains: (c: string) => c === "kv-value" },
      nextElementSibling: null as unknown,
    };
    const fakeInput = {
      value: "50",
      previousElementSibling: fakeReadout,
      setAttribute: (k: string, v: string) => {
        if (k === "aria-valuetext") ariaValueText = v;
      },
    };
    fakeReadout.nextElementSibling = fakeInput;

    const readoutPart = {
      type: PartType.PROPERTY,
      name: "textContent",
      element: fakeReadout,
    } as unknown as PropertyPart;
    const rangePart = {
      type: PartType.PROPERTY,
      name: "value",
      element: fakeInput,
    } as unknown as PropertyPart;

    // Begin pointer drag and move slider to 82
    handlePointerDown({ currentTarget: fakeInput });
    fakeInput.value = "82";
    handleLiveInput({ currentTarget: fakeInput });
    assert.equal(fakeReadout.textContent, "82%");
    assert.equal(ariaValueText, "82%");

    // External live push tries to snap back to 50 while dragging -> must NOT clobber
    rangeInst.update(rangePart, ["50"]);
    readoutInst.update(readoutPart, ["50%"]);
    assert.equal(fakeInput.value, "82");
    assert.equal(fakeReadout.textContent, "82%");

    // Commit ends drag and invokes onCommit(82); subsequent external updates reconcile normally
    handleCommit({ currentTarget: fakeInput });
    assert.equal(committed, 82);

    rangeInst.update(rangePart, ["80"]);
    readoutInst.update(readoutPart, ["80%"]);
    assert.equal(fakeInput.value, "80");
    assert.equal(fakeReadout.textContent, "80%");
  });

  it("defaults bedtime_display to Ambient Clock and renders Bedtime override note + jump action on #card-screensaver", () => {
    const btSpec = DEVICE_PREF_SPECS_CATALOG.find((s) => s.key === "bedtime_display");
    assert.equal(btSpec?.default, "Ambient Clock");

    const collectTemplate = (
      node: unknown,
      out: { strings: string[]; values: unknown[]; clickHandlers: Array<() => void> },
    ): void => {
      if (!node || typeof node !== "object") return;
      if (Array.isArray(node)) {
        for (const item of node) collectTemplate(item, out);
        return;
      }
      const tpl = node as { strings?: readonly string[]; values?: readonly unknown[] };
      if (Array.isArray(tpl.strings) && Array.isArray(tpl.values)) {
        for (let i = 0; i < tpl.strings.length; i += 1) {
          const s = tpl.strings[i] ?? "";
          out.strings.push(s);
          if (i < tpl.values.length) {
            const v = tpl.values[i];
            out.values.push(v);
            if (s.includes('id="btn-open-bedtime-mode"') && typeof v === "function") {
              out.clickHandlers.push(v as () => void);
            }
            collectTemplate(v, out);
          }
        }
      }
    };

    const renderWithBedtime = (bedtimeActive: boolean) => {
      const store = new StudioStore(makeHost());
      const opened: Array<[string, string | undefined]> = [];
      store.openDeviceSection = (section: string, focusId?: string) => {
        opened.push([section, focusId]);
      };
      store.ingestPayload(
        makePayload({
          subentry_id: "sub-desk",
          config: { bedtime_active: bedtimeActive, screensaver_mode: "Always" },
          device_prefs: [
            {
              key: "screensaver_mode",
              label: "Screensaver mode",
              domain: "select",
              section: "display",
              value: "Always",
              options: ["Docked Only", "Always", "Never"],
              group_tier: "behavior",
            },
            {
              key: "bedtime_active",
              label: "Bedtime mode",
              domain: "switch",
              section: "power",
              value: bedtimeActive,
              group_tier: null,
            },
          ],
          system_devices: [makeDevice("sub-desk", "office_assistant", "Office Assistant", 1)],
        }),
        false,
      );
      const out = { strings: [] as string[], values: [] as unknown[], clickHandlers: [] as Array<() => void> };
      collectTemplate(renderDeviceDisplayView(store), out);
      store.hostDisconnected();
      return { out, opened };
    };

    const offRes = renderWithBedtime(false);
    assert.equal(offRes.out.strings.some((s) => s.includes('id="btn-open-bedtime-mode"')), false);
    assert.equal(
      offRes.out.values.some(
        (v) => typeof v === "string" && v.includes("controlling automatic idle display"),
      ),
      false,
    );

    const onRes = renderWithBedtime(true);
    assert.equal(onRes.out.strings.some((s) => s.includes('id="btn-open-bedtime-mode"')), true);
    assert.equal(
      onRes.out.values.some(
        (v) => typeof v === "string" && v.includes("controlling automatic idle display"),
      ),
      true,
    );
    assert.equal(onRes.out.clickHandlers.length, 1);
    onRes.out.clickHandlers[0]?.();
    assert.deepEqual(onRes.opened, [["power", "card-bedtime-mode"]]);
  });

  it("H7: failed Device switch A -> B renders #studio-load-error and never falls through to Device A settings under Device B header", async () => {
    const origHtmlElement = Object.getOwnPropertyDescriptor(globalThis, "HTMLElement");
    const origCustomElements = Object.getOwnPropertyDescriptor(globalThis, "customElements");
    const origDocument = Object.getOwnPropertyDescriptor(globalThis, "document");
    const origCSSStyleSheet = Object.getOwnPropertyDescriptor(globalThis, "CSSStyleSheet");

    class StubHTMLElement {
      isConnected = true;
      shadowRoot: unknown = null;
      attachShadow() {
        return {};
      }
      setAttribute() {}
      removeAttribute() {}
      toggleAttribute() {}
    }
    const registry = new Map<string, unknown>();

    if (!origHtmlElement) {
      Object.defineProperty(globalThis, "HTMLElement", {
        configurable: true,
        value: StubHTMLElement,
      });
    }
    if (!origCustomElements) {
      Object.defineProperty(globalThis, "customElements", {
        configurable: true,
        value: {
          get: (name: string) => registry.get(name),
          define: (name: string, ctor: unknown) => {
            registry.set(name, ctor);
          },
        },
      });
    }
    if (!origDocument) {
      Object.defineProperty(globalThis, "document", {
        configurable: true,
        value: { adoptedStyleSheets: [], title: "" },
      });
    }
    if (!origCSSStyleSheet) {
      Object.defineProperty(globalThis, "CSSStyleSheet", {
        configurable: true,
        value: class {
          replaceSync() {}
        },
      });
    }

    try {
      const mod = (await import("../../src/latter-studio.js")) as unknown as {
        LatterStudio: {
          prototype: {
            render: (this: Record<string, unknown>) => unknown;
            _renderSidebar: (this: Record<string, unknown>) => unknown;
            _renderDeviceNav: (this: Record<string, unknown>) => unknown;
          };
        };
      };

      const flatten = (node: unknown): string => {
        if (node === null || node === undefined) return "";
        if (typeof node === "string" || typeof node === "number" || typeof node === "boolean") {
          return String(node);
        }
        if (Array.isArray(node)) return node.map(flatten).join("");
        if (typeof node === "object") {
          const rec = node as { strings?: readonly string[]; values?: readonly unknown[] };
          if (Array.isArray(rec.strings)) {
            let out = "";
            for (let i = 0; i < rec.strings.length; i += 1) {
              out += rec.strings[i] ?? "";
              if (Array.isArray(rec.values) && i < rec.values.length) {
                out += flatten(rec.values[i]);
              }
            }
            return out;
          }
        }
        return "";
      };

      const store = new StudioStore(makeHost());
      const devA = makeDevice("sub-a", "alpha_dev", "Alpha Panel", 1);
      const devB = makeDevice("sub-b", "beta_dev", "Beta Panel", 1);

      store.ingestPayload(
        makePayload({
          subentry_id: "sub-a",
          title: "Alpha Panel",
          system_devices: [devA, devB],
          config: { kind: "device", screensaver_mode: "Always" },
          device_prefs: [
            {
              key: "screensaver_mode",
              label: "Screensaver mode",
              domain: "select",
              section: "display",
              value: "Always",
              options: ["Docked Only", "Always", "Never"],
              group_tier: "behavior",
            },
          ],
        }),
        false,
      );

      // Simulate Device switch A -> B where subscription / get_state for B failed:
      // store still holds Device A's payload (`state.subentry_id === "sub-a"`) while
      // activeSubentryId is `"sub-b"`, deviceLoading cleared to false, and loadError is set.
      store.currentScope = "device";
      store.currentViewId = "display";
      store.activeSubentryId = "sub-b";
      store.deviceSelected = true;
      store.deviceLoading = false;
      store.loadError = "Timed out loading Beta Panel";

      const fakeEl = {
        store,
        _renderSidebar: () => "",
        _renderDeviceNav: () => "",
      };
      const joined = flatten(mod.LatterStudio.prototype.render.call(fakeEl));

      assert.ok(joined.includes('id="studio-load-error"'), "must render #studio-load-error on failed A->B switch");
      assert.ok(joined.includes("Timed out loading Beta Panel"));
      assert.ok(joined.includes("Beta Panel"), "page subtitle must reflect target Device B");
      assert.equal(
        joined.includes('id="view-display"'),
        false,
        "must NEVER render stale Device A display view under Device B header",
      );
      assert.equal(
        joined.includes("cfg-screensaver_mode"),
        false,
        "must NEVER render Device A controls under Device B header",
      );

      // Also verify mismatched payload without loadError renders #studio-device-loading (still never Device A!)
      store.loadError = "";
      const joinedLoading = flatten(mod.LatterStudio.prototype.render.call(fakeEl));
      assert.ok(joinedLoading.includes('id="studio-device-loading"'));
      assert.equal(joinedLoading.includes('id="view-display"'), false);

      store.hostDisconnected();
    } finally {
      if (!origHtmlElement) delete (globalThis as Record<string, unknown>).HTMLElement;
      if (!origCustomElements) delete (globalThis as Record<string, unknown>).customElements;
      if (!origDocument) delete (globalThis as Record<string, unknown>).document;
      if (!origCSSStyleSheet) delete (globalThis as Record<string, unknown>).CSSStyleSheet;
    }
  });
});
