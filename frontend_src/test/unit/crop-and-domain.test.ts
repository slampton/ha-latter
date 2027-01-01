/**
 * Pure Node TypeScript unit tests for non-destructive photo crop math (`crop-math.ts`),
 * alarm wire codecs (`domain/alarms.ts`), world-clock codecs (`domain/world-clocks.ts`),
 * 7,447-icon MDI catalog parity (`mdi-catalog.ts`), and combobox fuzzy ranking.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  cancelShortcutIconSearchDebounce,
  clearShortcutEntityOptionsCache,
  getMemoizedShortcutEntityOptions,
  scheduleShortcutIconSearchDebounce,
} from "../../src/components/dialogs/shortcut-modal.js";
import type { ShortcutEntityOption } from "../../src/types.js";
import { createHeadlessStore } from "./test-harness.js";
import {
  APP_MODAL_TITLE_KEYS,
  DEFAULT_GAMES_ITEMS,
  DEVICE_PREF_SPECS_MAP,
  GAMES_ITEMS_CATALOG,
  HOME_CATEGORIES_CATALOG,
  NATIVE_APP_REGISTRY,
  NATIVE_DOCK_APP_TOKENS,
  NATIVE_DOCK_CONFIG_APP_MAP,
  SHORTCUT_ACCENTS_CATALOG,
  SHORTCUT_BADGE_STYLES_CATALOG,
  START_SCREEN_CONFIG_APP_MAP,
  STUDIO_REV,
  SYSTEM_VIEW_SLUGS,
} from "../../src/constants.js";
import {
  DEFAULT_ALARM_SLOTS,
  formatClockDuration,
  parseAlarmsSummary,
  serializeAlarmsSummary,
} from "../../src/domain/alarms.js";
import {
  fallbackLabelForIana,
  isValidWorldClockZone,
  parseWorldClocksSpec,
  sanitizeClockLabel,
  serializeWorldClocksSpec,
} from "../../src/domain/world-clocks.js";
import {
  CURATED_MDI_ICONS,
  getAllMdiIcons,
  isKnownMdiIcon,
  isMdiCatalogLoaded,
  MDI_TOTAL_ICON_COUNT,
  normalizeMdiIconSlug,
  ROUTE_PREVIEW_ICONS,
  searchMdiIcons,
  shortcutActionLabel,
} from "../../src/mdi-catalog.js";
import { MDI_SEARCH_SYNONYMS, PACKED_MDI_CHUNKS } from "../../src/mdi-chunks.js";
import {
  applyCanvasPanDelta,
  clampNum,
  computeCropSourceRect,
  cropPreviewCanvasSize,
  normalizePhotoCrop,
} from "../../src/utils/crop-math.js";

describe("crop-math, alarms, world-clocks, MDI catalog & combobox ranking", () => {
  it("computes zero-bar focal crop rects and clamps pan deltas across all aspect ratios", () => {
    assert.equal(clampNum(Number.NaN, 1, 3), 1);
    assert.deepEqual(normalizePhotoCrop({ x: -2, y: 5, zoom: 9 }), { x: 0, y: 1, zoom: 3 });
    assert.deepEqual(normalizePhotoCrop(null), { x: 0.5, y: 0.5, zoom: 1 });
    assert.deepEqual(cropPreviewCanvasSize("square"), { width: 260, height: 260 });
    assert.deepEqual(cropPreviewCanvasSize("round"), { width: 260, height: 260 });
    assert.deepEqual(cropPreviewCanvasSize("widescreen"), { width: 320, height: 180 });

    // Wide 1600x900 photo into square 466x466 at zoom 1.0 -> sw=900, sh=900, sx=350, sy=0
    const sq = computeCropSourceRect(1600, 900, 466, 466, { x: 0.5, y: 0.5, zoom: 1 });
    assert.equal(Math.round(sq.sw), 900);
    assert.equal(Math.round(sq.sh), 900);
    assert.equal(Math.round(sq.sx), 350);
    assert.equal(Math.round(sq.sy), 0);

    // Extreme focal points never produce negative offsets or exceed source dimensions
    for (const [srcW, srcH, dstW, dstH] of [
      [1600, 900, 466, 466],
      [900, 1600, 1024, 600],
      [720, 720, 320, 480],
      [0, 0, 260, 260],
    ] as const) {
      for (const fx of [0, 0.25, 0.5, 0.99, 1]) {
        for (const fy of [0, 0.5, 1]) {
          for (const zoom of [1, 1.5, 3]) {
            const r = computeCropSourceRect(srcW, srcH, dstW, dstH, { x: fx, y: fy, zoom });
            const boundW = Math.max(1, srcW);
            const boundH = Math.max(1, srcH);
            assert.ok(r.sx >= 0 && r.sy >= 0);
            assert.ok(r.sw > 0 && r.sh > 0);
            assert.ok(r.sx + r.sw <= boundW + 1e-6);
            assert.ok(r.sy + r.sh <= boundH + 1e-6);
          }
        }
      }
    }

    // Dragging right reveals left side of image (decreases crop.x) and clamps cleanly
    const panned = applyCanvasPanDelta({ x: 0.5, y: 0.5, zoom: 1.5 }, 40, 0, 1600, 900, 260, 260);
    assert.ok(panned.x < 0.5);
    assert.equal(panned.y, 0.5);
    assert.equal(panned.zoom, 1.5);

    // Zero/invalid dimensions fall back to normalized crop without NaN
    const safeZero = applyCanvasPanDelta({ x: 0.4, y: 0.6, zoom: 2 }, 20, 20, 0, 900, 260, 260);
    assert.deepEqual(safeZero, { x: 0.4, y: 0.6, zoom: 2 });
  });

  it("parses and serializes dynamic 0-6 alarms and formats timer/stopwatch durations", () => {
    const parsed = parseAlarmsSummary("6:15|1|1;08:30|0|2;23:45|1|0");
    assert.deepEqual(parsed, [
      { time: "06:15", enabled: true, recurrence: 1 },
      { time: "08:30", enabled: false, recurrence: 2 },
      { time: "23:45", enabled: true, recurrence: 0 },
    ]);
    assert.equal(serializeAlarmsSummary(parsed), "06:15|1|1;08:30|0|2;23:45|1|0");
    assert.deepEqual(parseAlarmsSummary(""), []);
    assert.equal(serializeAlarmsSummary([]), "");

    // Corrupt or out-of-range segments fall back all-or-nothing to DEFAULT_ALARM_SLOTS
    assert.deepEqual(parseAlarmsSummary("25:00|1|1;bad;09:05|1|3"), DEFAULT_ALARM_SLOTS);

    // 6-slot round-trip and >6-slot truncation (MAX_ALARM_SLOTS = 6)
    const sixWire = "06:00|1|1;07:00|0|1;08:00|1|2;09:00|0|2;10:00|1|3;11:00|0|0";
    const sixParsed = parseAlarmsSummary(sixWire);
    assert.equal(sixParsed.length, 6);
    assert.equal(serializeAlarmsSummary(sixParsed), sixWire);
    const sevenParsed = parseAlarmsSummary(`${sixWire};12:00|1|0`);
    assert.equal(sevenParsed.length, 6);
    assert.equal(serializeAlarmsSummary(sevenParsed), sixWire);

    // Unset / undefined falls back to 2-slot DEFAULT_ALARM_SLOTS
    assert.deepEqual(parseAlarmsSummary(undefined), DEFAULT_ALARM_SLOTS);
    assert.equal(DEFAULT_ALARM_SLOTS.length, 2);

    assert.equal(formatClockDuration(0), "00:00");
    assert.equal(formatClockDuration(-15), "00:00");
    assert.equal(formatClockDuration(125), "02:05");
    assert.equal(formatClockDuration(3661), "01:01:01");
  });

  it("validates IANA world clock zones, strips wire delimiters, and enforces 4-slot cap", () => {
    assert.equal(isValidWorldClockZone("America/Los_Angeles"), true);
    assert.equal(isValidWorldClockZone("Asia/Tokyo"), true);
    assert.equal(isValidWorldClockZone("Etc/GMT+12"), true);
    assert.equal(isValidWorldClockZone("UTC"), false);
    assert.equal(isValidWorldClockZone("Etc/UTC"), false);
    assert.equal(isValidWorldClockZone("Etc/GMT+0"), false);
    assert.equal(isValidWorldClockZone("InvalidZone"), false);

    // Strips |, ;, \x1e, \x1f, newlines, and truncates to 32 UTF-8 bytes
    assert.equal(sanitizeClockLabel("  Harbor|Studio;\x1fWest\nWing  "), "Harbor Studio West Wing");
    assert.equal(Buffer.from(sanitizeClockLabel("東京オフィスビルディング東京オフィスビル"), "utf8").length <= 32, true);
    assert.equal(fallbackLabelForIana("America/New_York"), "New York");

    // Allows distinct labels on the same IANA zone while deduplicating identical label+zone pairs
    const spec = [
      "Tokyo HQ|Asia/Tokyo",
      "tokyo hq|Asia/Tokyo",
      "Kyoto Studio|Asia/Tokyo",
      "Pinned|UTC",
      "London|Europe/London",
      "Sydney|Australia/Sydney",
      "Extra Fifth|America/Chicago",
    ].join(";");
    const clocks = parseWorldClocksSpec(spec);
    assert.equal(clocks.length, 4);
    assert.deepEqual(clocks, [
      { label: "Tokyo HQ", iana: "Asia/Tokyo" },
      { label: "Kyoto Studio", iana: "Asia/Tokyo" },
      { label: "London", iana: "Europe/London" },
      { label: "Sydney", iana: "Australia/Sydney" },
    ]);
    assert.equal(
      serializeWorldClocksSpec(clocks),
      "Tokyo HQ|Asia/Tokyo;Kyoto Studio|Asia/Tokyo;London|Europe/London;Sydney|Australia/Sydney",
    );
  });

  it("maintains 7,447-icon MDI firmware parity, solid route preview icons, style filters, synonyms, and STUDIO_REV contract", () => {
    assert.ok(Number.isInteger(STUDIO_REV) && STUDIO_REV >= 1);
    assert.deepEqual(DEVICE_PREF_SPECS_MAP.home_clock_tap_action?.options, [
      "time_app",
      "clock_face",
      "none",
    ]);
    assert.deepEqual(DEVICE_PREF_SPECS_MAP.home_date_tap_action?.options, [
      "day_view",
      "overview",
      "none",
    ]);
    assert.deepEqual(DEVICE_PREF_SPECS_MAP.home_weather_tap_action?.options, [
      "current_weather",
      "forecast_5d",
      "none",
    ]);
    assert.equal(DEVICE_PREF_SPECS_MAP.calendar_lookahead_days?.domain, "select");
    assert.equal(DEVICE_PREF_SPECS_MAP.calendar_lookahead_days?.default, "14");
    assert.deepEqual(DEVICE_PREF_SPECS_MAP.calendar_lookahead_days?.options, [
      "7",
      "14",
      "30",
      "60",
    ]);
    assert.equal(DEVICE_PREF_SPECS_MAP.home_show_battery?.capability, "battery");
    const glassSpec = DEVICE_PREF_SPECS_MAP.glass_style;
    assert.ok(glassSpec);
    assert.equal(glassSpec.domain, "select");
    assert.equal(glassSpec.default, "auto");
    assert.deepEqual(glassSpec.options, ["auto", "clear", "dark"]);
    assert.equal(glassSpec.section, "display");
    assert.equal(glassSpec.group_tier, "display");
    assert.equal(glassSpec.capability, "always");
    assert.equal(DEVICE_PREF_SPECS_MAP.do_not_disturb?.capability, "always");
    assert.equal(DEFAULT_GAMES_ITEMS, "blocks,drop_four,marbles,archery,bricks");
    assert.deepEqual(
      GAMES_ITEMS_CATALOG.map((g) => [g.token, g.capability ?? null]),
      [
        ["blocks", "no_imu"],
        ["drop_four", "no_imu"],
        ["marbles", "imu"],
        ["archery", "imu"],
        ["bricks", null],
      ],
    );
    assert.equal(ROUTE_PREVIEW_ICONS["games:blocks"], "mdi:toy-brick");
    assert.equal(ROUTE_PREVIEW_ICONS["games:bricks"], "mdi:wall");
    assert.equal(ROUTE_PREVIEW_ICONS["games:drop_four"], "mdi:dots-grid");
    assert.equal(ROUTE_PREVIEW_ICONS["games:snake"], undefined);
    assert.equal(ROUTE_PREVIEW_ICONS["games:chomp"], undefined);
    assert.equal(ROUTE_PREVIEW_ICONS["games:2048"], undefined);
    assert.equal(ROUTE_PREVIEW_ICONS["games:memory"], undefined);
    assert.equal(SYSTEM_VIEW_SLUGS.photos, "photos");
    assert.equal(NATIVE_APP_REGISTRY.length, 12);
    assert.equal(new Set(NATIVE_APP_REGISTRY.map((e) => e.id)).size, 12);
    assert.equal(new Set(NATIVE_APP_REGISTRY.map((e) => e.dockToken)).size, 12);
    assert.equal(new Set(NATIVE_APP_REGISTRY.map((e) => e.startScreenLabel)).size, 12);
    assert.deepEqual(
      NATIVE_DOCK_APP_TOKENS,
      NATIVE_APP_REGISTRY.map((e) => e.dockToken),
    );
    for (const entry of NATIVE_APP_REGISTRY) {
      assert.equal(NATIVE_DOCK_CONFIG_APP_MAP[entry.dockToken], entry.id);
      assert.equal(START_SCREEN_CONFIG_APP_MAP[entry.startScreenLabel], entry.id);
      assert.equal(APP_MODAL_TITLE_KEYS[entry.id], entry.modalTitleKey);
    }
    assert.ok(NATIVE_DOCK_APP_TOKENS.includes("app:cameras"));
    assert.ok(NATIVE_DOCK_APP_TOKENS.includes("app:calendar"));
    assert.equal(NATIVE_DOCK_CONFIG_APP_MAP["app:cameras"], "cameras");
    assert.equal(NATIVE_DOCK_CONFIG_APP_MAP["app:weather"], "weather");
    assert.equal(START_SCREEN_CONFIG_APP_MAP.cameras, "cameras");
    assert.equal(START_SCREEN_CONFIG_APP_MAP.weather, "weather");

    assert.deepEqual(
      SHORTCUT_BADGE_STYLES_CATALOG.map((c) => c.token),
      ["glass", "inverted"],
    );
    assert.deepEqual(
      SHORTCUT_ACCENTS_CATALOG.map((c) => c.token),
      ["default", "primary", "gold", "green", "red", "orange"],
    );

    assert.deepEqual(
      HOME_CATEGORIES_CATALOG.map((c) => c.token),
      ["alarm", "intercom", "thermostat", "entry", "vacuum"],
    );
    const intercomCat = HOME_CATEGORIES_CATALOG.find((c) => c.token === "intercom");
    assert.equal(intercomCat?.label, "Broadcast");
    assert.equal(ROUTE_PREVIEW_ICONS["home_hub:intercom"], "mdi:bullhorn");
    assert.equal(ROUTE_PREVIEW_ICONS["home_hub:cameras"], undefined);
    assert.equal(ROUTE_PREVIEW_ICONS["app:cameras"], "mdi:cctv");

    // 1:1 solid route preview parity with firmware `draw_route_icon()` (zero `-outline`)
    assert.equal(ROUTE_PREVIEW_ICONS["music:library"], "mdi:music-box");
    assert.equal(ROUTE_PREVIEW_ICONS["music:info"], "mdi:information");
    assert.equal(ROUTE_PREVIEW_ICONS["cameras:settings"], undefined);
    assert.equal(ROUTE_PREVIEW_ICONS["cameras:grid"], "mdi:view-grid");
    assert.equal(ROUTE_PREVIEW_ICONS["app:time"], "mdi:clock");
    assert.equal(ROUTE_PREVIEW_ICONS["time:clock"], "mdi:clock");
    assert.equal(ROUTE_PREVIEW_ICONS["app:clock"], "mdi:clock");
    assert.equal(ROUTE_PREVIEW_ICONS["time:stopwatch"], "mdi:timer");
    assert.equal(ROUTE_PREVIEW_ICONS["tools:stopwatch"], "mdi:timer");
    assert.equal(ROUTE_PREVIEW_ICONS["app:tools"], "mdi:view-grid");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:display"], "mdi:brightness-6");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:interface"], "mdi:apps");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:audio"], "mdi:volume-high");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:power"], "mdi:power-sleep");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:presence"], "mdi:bluetooth-connect");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:system"], "mdi:cog");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:info"], "mdi:information");
    assert.equal(ROUTE_PREVIEW_ICONS["settings:home"], undefined);
    assert.equal(ROUTE_PREVIEW_ICONS["settings:music"], undefined);
    for (const [route, icon] of Object.entries(ROUTE_PREVIEW_ICONS)) {
      assert.equal(
        icon.endsWith("-outline"),
        false,
        `Route ${route} preview icon must be solid, found ${icon}`,
      );
    }

    assert.ok(PACKED_MDI_CHUNKS.length > 0);
    assert.ok(Object.keys(MDI_SEARCH_SYNONYMS).length >= 80);
    assert.equal(isMdiCatalogLoaded(), true);
    assert.equal(MDI_TOTAL_ICON_COUNT, 7447);
    const allIcons = getAllMdiIcons();
    assert.equal(allIcons.length, MDI_TOTAL_ICON_COUNT);

    for (const curated of CURATED_MDI_ICONS) {
      assert.equal(isKnownMdiIcon(curated), true, `Curated icon missing from pack: ${curated}`);
    }
    for (const [route, icon] of Object.entries(ROUTE_PREVIEW_ICONS)) {
      assert.equal(isKnownMdiIcon(icon), true, `Route ${route} preview icon missing: ${icon}`);
    }

    assert.equal(normalizeMdiIconSlug("mdi-lightbulb_on"), "mdi:lightbulb-on");
    assert.equal(normalizeMdiIconSlug("bullhorn"), "mdi:bullhorn");
    assert.equal(normalizeMdiIconSlug("not valid!!"), "");
    assert.equal(shortcutActionLabel("lock", "unlock"), "Unlock");

    // Item 3: Style filters (`all` | `solid` | `outline`) with accurate counts on empty and queried searches
    const emptyAll = searchMdiIcons("", 50, "all");
    const emptySolid = searchMdiIcons("", 50, "solid");
    const emptyOutline = searchMdiIcons("", 50, "outline");
    assert.equal(emptyAll.items.length, 50);
    assert.equal(emptyAll.totalMatches, MDI_TOTAL_ICON_COUNT);
    assert.equal(emptySolid.items.length, 50);
    assert.equal(emptyOutline.items.length, 50);
    assert.equal(emptySolid.totalMatches + emptyOutline.totalMatches, MDI_TOTAL_ICON_COUNT);
    assert.ok(emptySolid.items.every((slug) => !slug.endsWith("-outline")));
    assert.ok(emptyOutline.items.every((slug) => slug.endsWith("-outline")));

    const bulbSolid = searchMdiIcons("lightbulb", 60, "solid");
    const bulbOutline = searchMdiIcons("lightbulb", 60, "outline");
    assert.ok(bulbSolid.items.includes("mdi:lightbulb"));
    assert.ok(bulbSolid.items.every((slug) => !slug.endsWith("-outline")));
    assert.ok(bulbOutline.items.includes("mdi:lightbulb-outline"));
    assert.ok(bulbOutline.items.every((slug) => slug.endsWith("-outline")));

    const bullhornSearch = searchMdiIcons("bullhorn", 20);
    assert.equal(bullhornSearch.items[0], "mdi:bullhorn");
    assert.ok(bullhornSearch.totalMatches >= 2);

    // Item 3: Bidirectional synonym search with direct slug hits strictly above synonym hits
    const lampSearch = searchMdiIcons("lamp", 120, "all");
    assert.equal(lampSearch.items[0], "mdi:lamp");
    assert.ok(lampSearch.items.includes("mdi:desk-lamp"));
    assert.ok(lampSearch.items.includes("mdi:lightbulb"));
    assert.ok(lampSearch.items.includes("mdi:chandelier"));
    assert.ok(
      lampSearch.items.indexOf("mdi:desk-lamp") < lampSearch.items.indexOf("mdi:lightbulb"),
      "Direct slug hits must rank strictly above synonym matches",
    );

    const acSearch = searchMdiIcons("ac", 40, "all");
    assert.ok(acSearch.items.includes("mdi:air-conditioner"));
    assert.ok(acSearch.items.includes("mdi:thermostat"));

    const trashSearch = searchMdiIcons("trash", 40, "all");
    assert.equal(trashSearch.items[0], "mdi:trash-can");
    assert.ok(trashSearch.items.includes("mdi:delete"));
    assert.ok(trashSearch.items.includes("mdi:recycle"));
    assert.ok(trashSearch.items.indexOf("mdi:trash-can") < trashSearch.items.indexOf("mdi:delete"));

    const petSearch = searchMdiIcons("pet", 30, "all");
    assert.ok(petSearch.items.includes("mdi:dog"));
    assert.ok(petSearch.items.includes("mdi:cat"));
    assert.ok(petSearch.items.includes("mdi:paw"));

    const nightSearch = searchMdiIcons("goodnight", 30, "all");
    assert.ok(nightSearch.items.includes("mdi:weather-night"));
    assert.ok(nightSearch.items.includes("mdi:bed"));
    assert.ok(nightSearch.items.includes("mdi:sleep"));

    const sosSearch = searchMdiIcons("emergency", 30, "all");
    assert.ok(sosSearch.items.includes("mdi:lifebuoy"));
    assert.ok(sosSearch.items.includes("mdi:alarm-light"));
    assert.ok(sosSearch.items.includes("mdi:medical-bag"));

    // Bidirectional synonym: `lightbulb` surfaces `lamp` after direct `lightbulb*` matches
    const reverseLamp = searchMdiIcons("lightbulb", 120, "all");
    assert.equal(reverseLamp.items[0], "mdi:lightbulb");
    assert.ok(reverseLamp.items.includes("mdi:lamp"));
    assert.ok(reverseLamp.items.indexOf("mdi:lightbulb") < reverseLamp.items.indexOf("mdi:lamp"));
  });

  it("memoizes shortcut entity options by (catalogRef, domainFilter) and debounces MDI icon search", async () => {
    clearShortcutEntityOptionsCache();
    const catalogA: ShortcutEntityOption[] = [
      { id: "light.kitchen", name: "Kitchen", domain: "light", area_name: "Kitchen" },
      { id: "switch.fan", name: "Fan", domain: "switch", area_name: "Office" },
    ];
    let formatCalls = 0;
    const fmt = (id: string): string => {
      formatCalls += 1;
      return `state:${id}`;
    };

    const first = getMemoizedShortcutEntityOptions(catalogA, "all", fmt);
    const second = getMemoizedShortcutEntityOptions(catalogA, "all", fmt);
    assert.equal(first, second);
    assert.equal(formatCalls, 2);

    const lightsOnly = getMemoizedShortcutEntityOptions(catalogA, "light", fmt);
    assert.equal(lightsOnly.length, 1);
    assert.equal(lightsOnly[0]?.id, "light.kitchen");
    assert.equal(formatCalls, 3);

    assert.equal(getMemoizedShortcutEntityOptions(catalogA, "light", fmt), lightsOnly);
    assert.equal(formatCalls, 3);

    const catalogB = [...catalogA];
    const refreshed = getMemoizedShortcutEntityOptions(catalogB, "light", fmt);
    assert.notEqual(refreshed, lightsOnly);
    assert.equal(formatCalls, 4);
    clearShortcutEntityOptionsCache();

    const { store, updateCount, resetUpdates } = createHeadlessStore();
    store.shortcutModal = { ...store.shortcutModal, open: true, iconSearch: "" };
    resetUpdates();

    scheduleShortcutIconSearchDebounce(store, "l", 25);
    scheduleShortcutIconSearchDebounce(store, "la", 25);
    scheduleShortcutIconSearchDebounce(store, "lamp", 25);
    assert.equal(store.shortcutModal.iconSearch, "lamp");
    assert.equal(updateCount(), 0);

    await new Promise((r) => setTimeout(r, 45));
    assert.equal(updateCount(), 1);

    resetUpdates();
    scheduleShortcutIconSearchDebounce(store, "sun", 25);
    cancelShortcutIconSearchDebounce(store);
    await new Promise((r) => setTimeout(r, 45));
    assert.equal(updateCount(), 0);
  });
});
