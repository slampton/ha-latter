/**
 * Pure Node TypeScript unit tests for Studio i18n catalogs, UTF-8 byte truncation,
 * locale-aware formatting, Sentence-case humanizers, and telemetry row parsers.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import {
  buildStudioEnLocaleCatalog,
  EN_STRINGS,
  NON_PREF_LABELS,
  PREF_OPTION_LABELS,
} from "../../src/i18n/en.js";
import {
  formatHaEntityState,
  localizeRepairIssue,
  registerStudioEnCatalog,
  t,
  tPrefLabel,
  tPrefOption,
} from "../../src/i18n/index.js";
import {
  DEVICE_PREF_SPECS_CATALOG,
  DEVICE_PREF_SPECS_MAP,
} from "../../src/protocol-schema.js";

registerStudioEnCatalog({
  strings: EN_STRINGS,
  nonPrefLabels: NON_PREF_LABELS,
  prefSpecMap: DEVICE_PREF_SPECS_MAP,
  prefOptionLabels: PREF_OPTION_LABELS,
});
import {
  createDialogBackdropHandlers,
  isImeSafeEnter,
} from "../../src/components/controls/aria-helpers.js";
import type { HomeAssistant } from "../../src/types.js";
import {
  catalogFriendlyName,
  compareLocaleText,
  computeAmbientMidpointLux,
  computeAmbientScreenBrightnessPct,
  copyTextToClipboard,
  defaultLocaleTimeFormat,
  entityLabel,
  fmtAgo,
  fmtDateTime,
  fmtDistance,
  fmtNumber,
  fmtPercent,
  formatAmbientLuxValue,
  formatCatalogEntityLabel,
  formatClockHhMm,
  formatHourSlot,
  formatWakeWordCutoff,
  formatWakeWordPresetOption,
  hassFirstWeekday,
  hsvToHex,
  issueMessage,
  isValidHexColor,
  rssiToPercent,
  truncateUtf8Bytes,
} from "../../src/utils/format.js";

function utf8ByteLength(value: string): number {
  return new TextEncoder().encode(value).length;
}

describe("i18n catalogs, UTF-8 byte bounds, locale formatters & telemetry parsers", () => {
  it("keeps EN_STRINGS non-empty, collision-free, and consistent with buildStudioEnLocaleCatalog()", () => {
    const enKeys = Object.keys(EN_STRINGS);
    assert.ok(enKeys.length > 0);
    for (const [k, v] of Object.entries(EN_STRINGS)) {
      assert.ok(k.length > 0, "Empty key in EN_STRINGS");
      assert.equal(typeof v, "string", `Non-string value in EN_STRINGS for ${k}`);
      assert.ok(v.length > 0, `Empty translation string in EN_STRINGS for ${k}`);
      assert.equal(
        k.startsWith("pref.") || k.startsWith("pref_option."),
        false,
        `EN_STRINGS key must not collide with pref/pref_option namespace: ${k}`,
      );
    }

    const expectedCatalog = buildStudioEnLocaleCatalog();
    assert.equal(
      Object.keys(expectedCatalog).length,
      enKeys.length +
        DEVICE_PREF_SPECS_CATALOG.length +
        Object.keys(NON_PREF_LABELS).length +
        Object.keys(PREF_OPTION_LABELS).length,
    );
  });

  it("interpolates t(), tPrefLabel(), and tPrefOption() with runtime overlays and Sentence case", () => {
    const frOverlay = {
      "action.cancel": "Annuler",
      "confirm.blast_radius_many": "Affecte {count} appareils",
      "pref.clock_face": "Cadran d'horloge",
      "pref_option.minimal_digital": "Numérique minimal",
      "pref_option.clock_face.minimal_digital": "Cadran numérique épuré",
    };

    assert.equal(t("action.cancel"), "Cancel");
    assert.equal(t("support.protocol_rev"), "Protocol v1 revision");
    assert.equal(t("status.firmware_update_required"), "Firmware update required");
    assert.equal(t("dev_tools.firmware_core"), "Firmware core");
    assert.equal(
      t("dev_tools.profiler_desc"),
      "Streams frame, power, and link diagnostics to ESPHome logs. Automatically turns off after 24 hours.",
    );
    assert.equal(t("action.cancel", undefined, frOverlay), "Annuler");
    assert.equal(
      t("confirm.blast_radius_many", { count: 4 }, frOverlay),
      "Affecte 4 appareils",
    );
    assert.equal(
      t("presence_sys.lux_chip", { lux: "18.5", unit: "lx", level: 64 }),
      "18.5 lx (64%)",
    );

    assert.equal(tPrefLabel("clock_face"), "Clock face");
    assert.equal(tPrefLabel("clock_face", "Fallback", frOverlay), "Cadran d'horloge");
    assert.equal(tPrefLabel("bedtime_brightness"), "Bedtime brightness");
    assert.equal(tPrefLabel("screensaver_mode"), "Screensaver mode");
    assert.equal(tPrefLabel("screensaver_photo_clock"), "Show subtle clock");
    assert.equal(tPrefLabel("weather_background"), "Live weather background on Home");
    assert.equal(tPrefLabel("weather_app_background"), "Live weather background");
    assert.equal(tPrefLabel("camera_default_view"), "Default view");
    assert.equal(tPrefLabel("camera_doorbell_popup"), "Doorbell ring popup");
    assert.equal(tPrefLabel("do_not_disturb"), "Do not disturb");
    assert.equal(tPrefLabel("music_auto_open"), "Auto-open on play");
    assert.equal(tPrefLabel("glass_style"), "Glass style");
    assert.equal(tPrefLabel("ble_beacon_enabled"), "Track Area with BLE proxies");
    assert.equal(tPrefLabel("theme_color_hex"), "Custom color");
    assert.equal(tPrefLabel("tools_items"), "Enabled tools");
    assert.equal(tPrefLabel("games_items"), "Enabled games");
    assert.equal(tPrefLabel("ble_auto_switch"), "Auto-switch active Area");
    assert.equal(tPrefLabel("custom_unknown_pref"), "Custom unknown pref");
    assert.equal(tPrefLabel("", "Fallback label"), "Fallback label");

    assert.equal(
      tPrefOption("clock_face", "minimal_digital", frOverlay),
      "Cadran numérique épuré",
    );
    assert.equal(tPrefOption("other_pref", "minimal_digital", frOverlay), "Numérique minimal");
    assert.equal(tPrefOption("clock_face", "minimal_digital"), "Minimal digital");
    assert.equal(tPrefOption("screensaver_style", "photo_frame"), "Photo frame");
    assert.equal(tPrefOption("screensaver_mode", "docked_only"), "Docked only");
    assert.equal(tPrefOption("camera_stream_mode", "low_bandwidth"), "Low bandwidth");
    assert.equal(tPrefOption("camera_carousel_interval", "60s"), "60 seconds");
    assert.equal(tPrefOption("auto_brightness_mode", "ambient_light"), "Ambient light");
    assert.equal(tPrefOption("music_auto_open", "now_playing"), "Now playing");
    assert.equal(tPrefOption("music_auto_open", "lyrics"), "Lyrics");
    assert.equal(tPrefOption("music_auto_open", "off"), "Off");
    assert.equal(tPrefOption("glass_style", "auto"), "Auto");
    assert.equal(tPrefOption("glass_style", "clear"), "Clear");
    assert.equal(tPrefOption("glass_style", "dark"), "Dark");
    assert.equal(tPrefOption("security_pin_policy", "auto"), "Auto (recommended)");
    assert.equal(tPrefOption("calendar_lookahead_days", "7"), "7 days");
    assert.equal(tPrefOption("calendar_lookahead_days", "14"), "14 days");
    assert.equal(tPrefOption("calendar_lookahead_days", "30"), "30 days");
    assert.equal(tPrefOption("calendar_lookahead_days", "60"), "60 days");
  });

  it("truncates UTF-8 strings strictly on codepoint boundaries across ASCII, Latin, CJK, and surrogates", () => {
    assert.equal(truncateUtf8Bytes("", 16), "");
    assert.equal(truncateUtf8Bytes("Harbor Studio", 0), "");
    assert.equal(truncateUtf8Bytes("Harbor Studio", -4), "");
    assert.equal(truncateUtf8Bytes("Harbor Studio", 13), "Harbor Studio");
    assert.equal(truncateUtf8Bytes("Harbor Studio", 6), "Harbor");

    // 2-byte accented Latin ("Café" = 5 bytes: C, a, f, C3 A9)
    assert.equal(truncateUtf8Bytes("Café", 4), "Caf");
    assert.equal(truncateUtf8Bytes("Café", 5), "Café");

    // 3-byte CJK ("東京タワー" = 5 * 3 = 15 bytes)
    const cjk = "東京タワー";
    for (let cap = 1; cap <= 16; cap += 1) {
      const cut = truncateUtf8Bytes(cjk, cap);
      assert.ok(utf8ByteLength(cut) <= cap);
      assert.equal(/[\uD800-\uDFFF\uFFFD]/.test(cut), false);
    }
    assert.equal(truncateUtf8Bytes(cjk, 6), "東京");
    assert.equal(truncateUtf8Bytes(cjk, 8), "東京");
    assert.equal(truncateUtf8Bytes(cjk, 9), "東京タ");

    // 4-byte astral emoji & surrogate pairs ("🎵🎧🎹" = 12 bytes)
    const emoji = "🎵🎧🎹";
    assert.equal(truncateUtf8Bytes(emoji, 3), "");
    assert.equal(truncateUtf8Bytes(emoji, 4), "🎵");
    assert.equal(truncateUtf8Bytes(emoji, 7), "🎵");
    assert.equal(truncateUtf8Bytes(emoji, 8), "🎵🎧");
    assert.equal(/[\uD800-\uDFFF]/.test(truncateUtf8Bytes("A🎵B", 4)), false);
    assert.equal(truncateUtf8Bytes("A🎵B", 4), "A");
    assert.equal(truncateUtf8Bytes("A🎵B", 5), "A🎵");
  });

  it("resolves defaultLocaleTimeFormat, formatClockHhMm, formatHourSlot, and hassFirstWeekday", () => {
    const hass24 = { locale: { time_format: "24" } } as unknown as HomeAssistant;
    const hass12 = { locale: { time_format: "am_pm" } } as unknown as HomeAssistant;
    const hassDe = { locale: { language: "de-DE", time_format: "language" } } as unknown as HomeAssistant;
    const hassUs = { locale: { language: "en-US", time_format: "language" } } as unknown as HomeAssistant;

    assert.equal(defaultLocaleTimeFormat(hass24), "24h");
    assert.equal(defaultLocaleTimeFormat(hass12), "12h");
    assert.equal(defaultLocaleTimeFormat(hassDe), "24h");
    assert.equal(defaultLocaleTimeFormat(hassUs), "12h");
    assert.equal(defaultLocaleTimeFormat(null), "12h");

    assert.equal(formatClockHhMm("00:05", false), "12:05 AM");
    assert.equal(formatClockHhMm("12:30", false), "12:30 PM");
    assert.equal(formatClockHhMm("19:45", false), "7:45 PM");
    assert.equal(formatClockHhMm("7:05", true), "07:05");
    assert.equal(formatClockHhMm("", false), "—");
    assert.equal(formatClockHhMm("99:00", true), "99:00");

    assert.equal(formatHourSlot(0, false), "12:00 AM");
    assert.equal(formatHourSlot(12, false), "12:00 PM");
    assert.equal(formatHourSlot(22, false), "10:00 PM");
    assert.equal(formatHourSlot(7, true), "07:00");
    assert.equal(formatHourSlot(undefined, true), "—");
    assert.equal(formatHourSlot("invalid", true), "—");

    assert.equal(
      hassFirstWeekday({ locale: { first_weekday: "monday" } } as unknown as HomeAssistant),
      "monday",
    );
    assert.equal(
      hassFirstWeekday({ locale: { first_weekday: "sunday" } } as unknown as HomeAssistant),
      "sunday",
    );
  });

  it("formats numbers, distances (metric/imperial), relative times, entity labels, and issue messages", () => {
    const metricHass = {
      locale: { language: "en-US", number_format: "comma_decimal" },
      config: { unit_system: { length: "km" }, time_zone: "UTC" },
    } as unknown as HomeAssistant;
    const imperialHass = {
      locale: { language: "en-US", number_format: "comma_decimal" },
      config: { unit_system: { length: "mi" }, time_zone: "UTC" },
    } as unknown as HomeAssistant;

    assert.equal(fmtNumber(1234.56, metricHass, 1), "1,234.6");
    assert.equal(fmtNumber(null, metricHass), "—");
    assert.equal(fmtPercent(82, metricHass), "82%");
    assert.equal(fmtDistance(3.0, metricHass), "3 m");
    assert.match(fmtDistance(3.0, imperialHass), /9\.8\s*ft/);
    assert.equal(fmtDistance(null, imperialHass), "—");
    assert.ok(fmtAgo(120, metricHass).includes("2"));
    assert.ok(fmtDateTime("2026-11-20T15:04:05Z", metricHass).length > 8);

    assert.equal(entityLabel("ble signal strength (dBm)"), "BLE signal strength (dBm)");
    assert.equal(entityLabel("wi-fi reconnect delay (ms)"), "Wi-Fi reconnect delay (ms)");
    assert.equal(entityLabel("esphome pin code"), "ESPHome PIN code");
    assert.equal(entityLabel(""), "—");

    assert.equal(
      catalogFriendlyName(
        "Kitchen Camera Medium resolution channel (camera.kitchen_camera_medium_resolution_channel)",
        "camera.kitchen_camera_medium_resolution_channel",
      ),
      "Kitchen Camera Medium resolution channel",
    );
    assert.equal(
      catalogFriendlyName("Porch (East) (camera.porch_east) (unavailable)", "camera.porch_east"),
      "Porch (East)",
    );
    assert.equal(
      catalogFriendlyName("camera.foo (camera.foo)", "camera.foo"),
      "camera.foo",
    );
    assert.equal(
      catalogFriendlyName("Courtyard Wide Channel", "camera.courtyard"),
      "Courtyard Wide Channel",
    );
    assert.equal(
      catalogFriendlyName("Alex (sensor.latter_system_alex_current_area)", "person.alex"),
      "Alex",
    );
    assert.equal(
      formatCatalogEntityLabel(
        "Kitchen Camera Medium resolution channel (camera.kitchen_camera_medium_resolution_channel)",
        "camera.kitchen_camera_medium_resolution_channel",
      ),
      "Kitchen Camera Medium resolution channel",
    );
    assert.equal(
      formatCatalogEntityLabel("camera.foo (camera.foo)", "camera.foo"),
      "camera.foo",
    );

    assert.equal(rssiToPercent(-35), 100);
    assert.equal(rssiToPercent(-65), 50);
    assert.equal(rssiToPercent(-95), 0);
    assert.equal(rssiToPercent(null), 0);

    assert.equal(isValidHexColor("#38BDF8"), true);
    assert.equal(isValidHexColor("#38bdf8"), true);
    assert.equal(isValidHexColor("38bdf8"), false);
    assert.equal(isValidHexColor("#12345G"), false);
    assert.equal(hsvToHex(0, 1, 1), "#FF0000");

    const repairHass = {
      states: {
        "lock.front_entry": {
          entity_id: "lock.front_entry",
          state: "locked",
          attributes: {},
        },
      },
      localize: (key: string, ...args: unknown[]) => {
        if (key === "component.latter.issues.outdated_firmware.description") {
          const vars = (args[0] || {}) as Record<string, string>;
          return `Update firmware (${vars.detail || "outdated"})`;
        }
        return "";
      },
      formatEntityState: () => "Locked",
    } as unknown as HomeAssistant;

    assert.equal(
      issueMessage(
        { kind: "outdated_firmware", detail: "Protocol rev 0 < 1" },
        repairHass,
      ),
      "Update firmware (Protocol rev 0 < 1)",
    );
    assert.equal(
      localizeRepairIssue(null, "outdated_firmware", {
        detail: "Protocol rev 0 < 1",
      }),
      "Firmware update required (Protocol rev 0 < 1). Update the Device firmware in ESPHome.",
    );
    assert.equal(
      localizeRepairIssue(null, "outdated_firmware"),
      "Firmware Protocol v1 revision is below the minimum required by this Latter release. Update the Device firmware in ESPHome.",
    );
    assert.equal(
      localizeRepairIssue(null, "integration_update_recommended", {
        detail: "Protocol rev 2 > 1",
      }),
      "Integration update recommended (Protocol rev 2 > 1). Update the Latter integration in HACS.",
    );
    assert.equal(
      localizeRepairIssue(null, "ble_no_proxies"),
      "BLE Area tracking is on, but no Bluetooth proxy is assigned to an Area.",
    );
    assert.equal(formatHaEntityState(repairHass, "lock.front_entry"), "Locked");
    assert.equal(formatHaEntityState(null, "lock.missing"), "—");
  });

  it("sorts naturally with Intl.Collator and validates IME-safe Enter & dialog backdrop dismissal", () => {
    const unsorted = ["Light 10", "light 2", "Alpha", "beta"];
    assert.deepEqual(
      unsorted.toSorted((a, b) => compareLocaleText(a, b, { locale: { language: "en" } } as HomeAssistant)),
      ["Alpha", "beta", "light 2", "Light 10"],
    );

    assert.equal(isImeSafeEnter({ key: "Enter", isComposing: false } as KeyboardEvent), true);
    assert.equal(isImeSafeEnter({ key: "Enter", isComposing: true } as KeyboardEvent), false);
    assert.equal(isImeSafeEnter({ key: "Enter", keyCode: 229 } as KeyboardEvent), false);
    assert.equal(isImeSafeEnter({ key: "a", isComposing: false } as KeyboardEvent), false);

    let closedCount = 0;
    let busy = false;
    const handlers = createDialogBackdropHandlers(() => {
      closedCount += 1;
    }, () => busy);
    const dlg = {
      getBoundingClientRect: () => ({
        left: 100,
        right: 300,
        top: 100,
        bottom: 300,
        width: 200,
        height: 200,
      }),
    } as unknown as Element;

    // Click inside dialog box -> no close
    handlers.onPointerDown({
      target: dlg,
      currentTarget: dlg,
      clientX: 150,
      clientY: 150,
    } as unknown as PointerEvent);
    handlers.onClick({
      target: dlg,
      currentTarget: dlg,
      clientX: 150,
      clientY: 150,
    } as unknown as MouseEvent);
    assert.equal(closedCount, 0);

    // Drag from inside dialog out to backdrop -> no close
    handlers.onPointerDown({
      target: dlg,
      currentTarget: dlg,
      clientX: 150,
      clientY: 150,
    } as unknown as PointerEvent);
    handlers.onClick({
      target: dlg,
      currentTarget: dlg,
      clientX: 10,
      clientY: 10,
    } as unknown as MouseEvent);
    assert.equal(closedCount, 0);

    // Pointerdown & click both outside on backdrop -> closes when not busy
    handlers.onPointerDown({
      target: dlg,
      currentTarget: dlg,
      clientX: 10,
      clientY: 10,
    } as unknown as PointerEvent);
    handlers.onClick({
      target: dlg,
      currentTarget: dlg,
      clientX: 10,
      clientY: 10,
    } as unknown as MouseEvent);
    assert.equal(closedCount, 1);

    // Busy blocks backdrop close
    busy = true;
    handlers.onPointerDown({
      target: dlg,
      currentTarget: dlg,
      clientX: 10,
      clientY: 10,
    } as unknown as PointerEvent);
    handlers.onClick({
      target: dlg,
      currentTarget: dlg,
      clientX: 10,
      clientY: 10,
    } as unknown as MouseEvent);
    assert.equal(closedCount, 1);
  });

  it("handles locale-safe ft/YMD/ago formatting and optional hass clock formatting", () => {
    // 1. `length: "ft"` with English `space_comma` must keep English unit ("ft"), never French ("pi")
    const enSpaceCommaFt = {
      locale: { language: "en-US", number_format: "space_comma" },
      config: { unit_system: { length: "ft" }, time_zone: "UTC" },
    } as unknown as HomeAssistant;
    const dist = fmtDistance(3.0, enSpaceCommaFt);
    assert.match(dist, /9,8\s*ft/i);
    assert.equal(/\bpi\b/i.test(dist), false);

    // 2. `date_format: "YMD"` with English `am_pm` emits ISO `YYYY-MM-DD` + English AM/PM (not Swedish fm/em)
    const enYmdAmPm = {
      locale: { language: "en-US", date_format: "YMD", time_format: "am_pm", time_zone: "server" },
      config: { unit_system: { length: "km" }, time_zone: "UTC" },
    } as unknown as HomeAssistant;
    const dtStr = fmtDateTime("2026-11-20T15:04:05Z", enYmdAmPm);
    assert.ok(dtStr.startsWith("2026-11-20 "), `Expected ISO YMD prefix, got: ${dtStr}`);
    assert.match(dtStr, /PM/i);
    assert.equal(/\b(?:fm|em)\b/i.test(dtStr), false);

    // 3. `fmtAgo` promotes boundary values cleanly (3599s -> 1 hour ago, 86399s -> yesterday / 1 day ago)
    const enHass = { locale: { language: "en-US" } } as unknown as HomeAssistant;
    assert.match(fmtAgo(3599, enHass), /1\s+hour\s+ago/i);
    assert.match(fmtAgo(86399, enHass), /yesterday|1\s+day\s+ago/i);

    // 4. `formatClockHhMm` / `formatHourSlot` accept optional `hass`
    assert.match(formatClockHhMm("19:45", false, enHass), /7:45\s*PM/i);
    assert.match(formatHourSlot(22, false, enHass), /10:00\s*PM/i);
    assert.equal(formatClockHhMm("07:05", true, enHass), "07:05");
  });

  it("formats wake-word quantized cutoffs and per-model preset weight labels accurately", () => {
    assert.equal(formatWakeWordCutoff(252), "252 (0.988)");
    assert.equal(formatWakeWordCutoff(217), "217 (0.851)");
    assert.equal(formatWakeWordCutoff(50), "77 (0.302)");
    assert.equal(formatWakeWordCutoff(255), "254 (0.996)");
    assert.equal(formatWakeWordCutoff(Number.NaN), "77 (0.302)");

    const expected: Array<[string, [number, number, number]]> = [
      ["ww_sens_okay_nabu", [217, 176, 143]],
      ["ww_sens_hey_jarvis", [247, 235, 212]],
      ["ww_sens_hey_mycroft", [253, 242, 237]],
    ];
    for (const [prefKey, [s, m, v]] of expected) {
      assert.equal(
        formatWakeWordPresetOption(prefKey, "slightly_sensitive", "Slightly sensitive"),
        `Slightly sensitive (${(s / 255).toFixed(3)} · ${s})`,
      );
      assert.equal(
        formatWakeWordPresetOption(prefKey, "moderately_sensitive", "Moderately sensitive"),
        `Moderately sensitive (${(m / 255).toFixed(3)} · ${m})`,
      );
      assert.equal(
        formatWakeWordPresetOption(prefKey, "very_sensitive", "Very sensitive"),
        `Very sensitive (${(v / 255).toFixed(3)} · ${v})`,
      );
      assert.equal(formatWakeWordPresetOption(prefKey, "custom", "Custom"), "Custom");
    }
    assert.equal(
      formatWakeWordPresetOption("clock_face", "slightly_sensitive", "Slightly sensitive"),
      "Slightly sensitive",
    );
  });

  it("computes logarithmic ambient midpoint lux, formats lux values, and mirrors firmware target screen brightness", () => {
    const enHass = { locale: { language: "en-US" } } as unknown as HomeAssistant;
    const defaultMid = computeAmbientMidpointLux(0.5, 40);
    assert.ok(Math.abs(defaultMid - 5.86396) < 0.01, `Expected ~5.86 lx, got ${defaultMid}`);
    assert.equal(formatAmbientLuxValue(defaultMid, enHass), "5.9");
    assert.equal(computeAmbientMidpointLux(1, 400), 20);
    assert.equal(formatAmbientLuxValue(20, enHass), "20");
    assert.equal(formatAmbientLuxValue(0.02, enHass), "0");
    assert.equal(formatAmbientLuxValue(0.8, enHass), "0.8");

    assert.equal(computeAmbientScreenBrightnessPct(64, 35, 90), 70);
    assert.equal(computeAmbientScreenBrightnessPct(0, 20, 80), 20);
    assert.equal(computeAmbientScreenBrightnessPct(100, 20, 80), 80);
    assert.equal(computeAmbientScreenBrightnessPct(50, 80, 20), 50);
  });

  it("M27: formats entityLabel() in Sentence case while preserving acronyms and HA nouns", () => {
    assert.equal(entityLabel("Battery Voltage"), "Battery voltage");
    assert.equal(entityLabel("Battery Level"), "Battery level");
    assert.equal(entityLabel("Wi-Fi Signal Strength"), "Wi-Fi signal strength");
    assert.equal(entityLabel("BLE Beacon Power"), "BLE beacon power");
    assert.equal(entityLabel("ESPHome PIN Lock"), "ESPHome PIN lock");
    assert.equal(entityLabel("LED Ring Brightness"), "LED ring brightness");
    assert.equal(entityLabel("UTC Offset Sync"), "UTC offset sync");
    assert.equal(entityLabel("IMU Wake Sensitivity"), "IMU wake sensitivity");
    assert.equal(entityLabel("NVS Write Count"), "NVS write count");
    assert.equal(entityLabel("Home Assistant Area Device"), "Home Assistant Area Device");
    assert.equal(entityLabel("Music Assistant Speaker"), "Music Assistant speaker");
    assert.equal(entityLabel("System Signal (dBm)"), "System signal (dBm)");
  });

  it("H14: copyTextToClipboard mounts fallback textarea on document.body (not ShadowRoot) and calls setSelectionRange", async () => {
    const origNav = Object.getOwnPropertyDescriptor(globalThis, "navigator");
    const origDoc = Object.getOwnPropertyDescriptor(globalThis, "document");

    const bodyChildren: unknown[] = [];
    const shadowChildren: unknown[] = [];
    const dialogChildren: unknown[] = [];
    let execCopyCount = 0;
    let selectionArgs: [number, number] | null = null;
    let selectCalled = 0;
    let prevFocusRestored = 0;

    const makeMockTa = () => ({
      className: "",
      tabIndex: 0,
      readOnly: false,
      value: "",
      attrs: new Map<string, string>(),
      setAttribute(k: string, v: string) {
        this.attrs.set(k, v);
      },
      focus() {},
      select() {
        selectCalled += 1;
      },
      setSelectionRange(start: number, end: number) {
        selectionArgs = [start, end];
      },
    });

    const mockOpenDialog = {
      appendChild(node: unknown) {
        dialogChildren.push(node);
      },
      removeChild(node: unknown) {
        const idx = dialogChildren.indexOf(node);
        if (idx >= 0) dialogChildren.splice(idx, 1);
      },
    };

    const prevActiveEl = {
      focus() {
        prevFocusRestored += 1;
      },
    };

    let activeOpenDialog: typeof mockOpenDialog | null = null;
    const mockShadowRoot = {
      activeElement: prevActiveEl,
      querySelector(sel: string) {
        return sel === "dialog[open]" ? activeOpenDialog : null;
      },
      appendChild(node: unknown) {
        shadowChildren.push(node);
      },
      removeChild(node: unknown) {
        const idx = shadowChildren.indexOf(node);
        if (idx >= 0) shadowChildren.splice(idx, 1);
      },
    };

    let mountedOnBody = 0;
    let mountedOnDialog = 0;
    const mockBody = {
      appendChild(node: unknown) {
        mountedOnBody += 1;
        bodyChildren.push(node);
      },
      removeChild(node: unknown) {
        const idx = bodyChildren.indexOf(node);
        if (idx >= 0) bodyChildren.splice(idx, 1);
      },
    };
    const origDialogAppend = mockOpenDialog.appendChild.bind(mockOpenDialog);
    mockOpenDialog.appendChild = (node: unknown) => {
      mountedOnDialog += 1;
      origDialogAppend(node);
    };

    Object.defineProperty(globalThis, "navigator", {
      configurable: true,
      value: {},
    });
    Object.defineProperty(globalThis, "document", {
      configurable: true,
      value: {
        body: mockBody,
        activeElement: null,
        querySelector: () => null,
        createElement: (tag: string) => {
          assert.equal(tag, "textarea");
          return makeMockTa();
        },
        execCommand: (cmd: string) => {
          if (cmd === "copy") execCopyCount += 1;
          return cmd === "copy";
        },
      },
    });

    try {
      // 1. No <dialog[open]>: mounts on document.body (never ShadowRoot), calls select + setSelectionRange
      const ok1 = await copyTextToClipboard("Latter v0.9.0", mockShadowRoot as unknown as ParentNode);
      assert.equal(ok1, true);
      assert.equal(mountedOnBody, 1);
      assert.equal(shadowChildren.length, 0);
      assert.equal(bodyChildren.length, 0);
      assert.equal(selectCalled, 1);
      assert.deepEqual(selectionArgs, [0, "Latter v0.9.0".length]);
      assert.equal(execCopyCount, 1);
      assert.equal(prevFocusRestored, 1);

      // 2. Open <dialog[open]> inside ShadowRoot: mounts inside top-layer dialog instead of inert body
      activeOpenDialog = mockOpenDialog;
      selectionArgs = null;
      const ok2 = await copyTextToClipboard("rev 86", mockShadowRoot as unknown as ParentNode);
      assert.equal(ok2, true);
      assert.equal(mountedOnBody, 1);
      assert.equal(mountedOnDialog, 1);
      assert.equal(dialogChildren.length, 0);
      assert.deepEqual(selectionArgs, [0, "rev 86".length]);
    } finally {
      if (origNav) Object.defineProperty(globalThis, "navigator", origNav);
      if (origDoc) Object.defineProperty(globalThis, "document", origDoc);
    }
  });
});
