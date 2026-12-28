/**
 * Device Display View (`display`, `D-027`, `D-029`, `D-034`, `D-036`, `D-069`, `D-072`, `D-091`):
 * Hardware & OS surface aesthetics across screens:
 * - Column 1: Screensaver (`screensaver_mode`, `screensaver_style`, `screensaver_brightness`,
 *   conditional Photo Frame pool preview / rotation / shuffle / `screensaver_photo_clock`, Preview),
 *   Voice assistant, & Brightness.
 * - Column 2: Colors & Wallpapers (compact active pool preview + Choose wallpaper… / Turn off,
 *   rotation interval, `wallpaper_scrim`, clear Home + Sky & weather live-background override note,
 *   & Manage photo library).
 */

import {
  renderCard,
  renderDeviceOfflineBanner,
  renderPrefControlRow,
  renderRangeRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../components/controls.js";
import { PROTOCOL_LIMITS } from "../constants.js";
import {
  localizedRotationLabel,
  SCREENSAVER_ROTATION_OPTIONS,
  WALLPAPER_ROTATION_OPTIONS,
} from "../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../lib/lit.js";
import {
  resolveCollectionDisplayName,
  resolvePoolPhotos,
} from "../state/photo-ops.js";
import { isCatalogItemSupported, type StudioStore } from "../state/store.js";
import type { PhotoItem } from "../types.js";
import {
  computeAmbientScreenBrightnessPct,
  defaultLocaleTimeFormat,
  defaultThemeHex,
  fmtNumber,
  formatAmbientLuxValue,
  formatCatalogEntityLabel,
  isValidHexColor,
  parseBoolPref,
} from "../utils/format.js";

function describePoolSummary(
  store: StudioStore,
  mode: string,
  singleSource: string,
  collectionId: string,
  poolPhotos: readonly PhotoItem[],
  allPhotos: readonly PhotoItem[],
): { title: string; meta: string } {
  if (mode === "off" || (mode === "single" && !singleSource)) {
    return {
      title: store.t("common.disabled"),
      meta: store.t("dev_display.pool_off_meta"),
    };
  }
  if (mode === "single") {
    const found =
      poolPhotos[0] || allPhotos.find((p) => p.id === singleSource) || null;
    const name = found?.name || singleSource;
    return {
      title: name,
      meta: store.t("dev_display.pool_single_meta", { name }),
    };
  }
  if (mode === "collection") {
    const colName = resolveCollectionDisplayName(store, collectionId);
    const count = poolPhotos.length;
    return {
      title: colName,
      meta:
        count === 1
          ? store.t("dev_display.pool_collection_one_meta", { collection: colName })
          : store.t("dev_display.pool_collection_meta", {
              collection: colName,
              count: fmtNumber(count, store.hass, 0),
            }),
    };
  }
  const count = poolPhotos.length;
  return {
    title:
      count === 1
        ? store.t("dev_display.pool_custom_one_meta")
        : store.t("dev_display.pool_custom_meta", {
            count: fmtNumber(count, store.hass, 0),
          }),
    meta:
      count > 0
        ? poolPhotos
            .slice(0, 3)
            .map((p) => p.name || p.id)
            .join(", ") + (count > 3 ? "…" : "")
        : store.t("dev_display.pool_off_meta"),
  };
}

export function renderDeviceDisplayView(store: StudioStore): TemplateResult {
  const data = store.state;
  const cfg = data?.config || {};
  const liveData = data?.live || {};
  const customColors = (data?.system_config?.custom_colors || []).filter((p) =>
    isValidHexColor(p.hex),
  );
  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  const isOffline = curDevEntry?.is_online === false;
  const shapeClass = String(cfg.display_shape || "square") === "circle" ? "circle" : "";

  const allPhotos =
    (data?.wallpapers && data.wallpapers.length > 0
      ? data.wallpapers
      : data?.system_wallpapers) || [];

  // Screensaver card
  const ssModePref = store.entity.getPref("screensaver_mode");
  const ssStylePref = store.entity.getPref("screensaver_style");
  const ssClockFacePref = store.entity.getPref("screensaver_clock_face");
  const ssBrightPref = store.entity.getPref("screensaver_brightness");
  const ssPhotoClockPref = store.entity.getPref("screensaver_photo_clock");
  const ssCamLayoutPref = store.entity.getPref("screensaver_camera_layout");
  const ssCamClockPref = store.entity.getPref("screensaver_camera_clock");
  const clockShowWeatherPref = store.entity.getPref("clock_show_weather");
  const clockShowAlarmPref = store.entity.getPref("clock_show_alarm");

  const ssModeVal = String(ssModePref?.value ?? cfg.screensaver_mode ?? "Docked Only");
  const ssNever = ssModeVal === "Never";
  const ssStyleVal = String(ssStylePref?.value ?? cfg.screensaver_style ?? "Clock Face");
  const ssIsClockFace = !ssNever && ssStyleVal === "Clock Face";
  const ssIsPhotoFrame = !ssNever && ssStyleVal === "Photo Frame";
  const ssIsCameraView = !ssNever && ssStyleVal === "Camera View";
  const ssCamLayoutVal =
    String(ssCamLayoutPref?.value ?? cfg.screensaver_camera_layout ?? "Grid") === "Single"
      ? "Single"
      : "Grid";
  const ssCamClockOn = parseBoolPref(
    ssCamClockPref?.value ?? cfg.screensaver_camera_clock,
    false,
  );
  const visibleCameras = store.entity.getVisibleCameras();
  const camConfigs = data?.system_config?.camera_configs || {};
  const camCatalogMap = new Map(
    (data?.catalog?.cameras || []).map((c) => [c.id, c]),
  );
  const camDisplayLabel = (entityId: string): string => {
    const customLbl = String(camConfigs[entityId]?.label || "").trim();
    return customLbl || formatCatalogEntityLabel(camCatalogMap.get(entityId)?.name, entityId);
  };
  const ssSingleCamRaw = String(cfg.screensaver_camera_entity || "").trim();
  const ssSingleCamVal = visibleCameras.includes(ssSingleCamRaw) ? ssSingleCamRaw : "";
  const ssGridCamsRaw = Array.isArray(cfg.screensaver_camera_grid_entities)
    ? cfg.screensaver_camera_grid_entities
        .map((c) => String(c || "").trim())
        .filter((id, idx, arr) => id && visibleCameras.includes(id) && arr.indexOf(id) === idx)
        .slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max)
    : [];
  const ssGridCustomMode = ssGridCamsRaw.length > 0;
  const clockShowWeatherOn = parseBoolPref(
    clockShowWeatherPref?.value ?? cfg.clock_show_weather,
    true,
  );
  const clockShowAlarmOn = parseBoolPref(
    clockShowAlarmPref?.value ?? cfg.clock_show_alarm,
    true,
  );
  const rawSsBright = Number(ssBrightPref?.value ?? cfg.screensaver_brightness ?? 0);
  const ssBrightVal = Number.isFinite(rawSsBright) && rawSsBright >= 1
    ? Math.min(100, Math.max(1, Math.round(rawSsBright)))
    : 0;
  const ssAutoBrightness = ssBrightVal === 0;
  const ssPhotoClockOn = parseBoolPref(
    ssPhotoClockPref?.value ?? cfg.screensaver_photo_clock,
    false,
  );

  const ssModePool = String(cfg.screensaver_photo_mode || "off");
  const ssSingleSource = String(cfg.screensaver_photo_source || "");
  const ssCollection = String(cfg.screensaver_photo_collection || "");
  const ssCustomIds = Array.isArray(cfg.screensaver_photo_ids) ? cfg.screensaver_photo_ids : [];
  const ssCycle = Number(cfg.screensaver_cycle_minutes ?? 5);
  const ssShuffle = Boolean(cfg.screensaver_shuffle);

  const ssPoolPhotos = resolvePoolPhotos(
    allPhotos,
    ssModePool,
    ssSingleSource,
    ssCollection,
    ssCustomIds,
    { excludeDynamic: true },
  );
  const ssSummary = describePoolSummary(
    store,
    ssModePool,
    ssSingleSource,
    ssCollection,
    ssPoolPhotos,
    allPhotos,
  );
  const ssPreviewThumbs: string[] = [];
  if (liveData.active_screensaver_photo_thumb_url) {
    ssPreviewThumbs.push(liveData.active_screensaver_photo_thumb_url);
  }
  for (const p of ssPoolPhotos) {
    const u = p.thumb_url || "";
    if (u && !ssPreviewThumbs.includes(u) && ssPreviewThumbs.length < 3) {
      ssPreviewThumbs.push(u);
    }
  }

  const ssActive = Boolean(liveData.screensaver_active);
  const hasScreensaverCard = Boolean(ssModePref || ssStylePref || ssBrightPref);

  // Voice assistant card
  const voiceVisualPref = store.entity.getPref("va_visual_profile");
  const bedtimeActive = Boolean(
    store.entity.getPref("bedtime_active")?.value ?? cfg.bedtime_active,
  );
  const bedtimeScheduled = Boolean(
    store.entity.getPref("bedtime_schedule")?.value ?? cfg.bedtime_schedule,
  );
  const showBedtimeLink = bedtimeActive || bedtimeScheduled;
  const screensaverGroup = store.entity.isDevicePrefManagedByGroup("screensaver_mode");
  const vaGroup = store.entity.isDevicePrefManagedByGroup("va_visual_profile");
  const displayGroup = store.entity.isDevicePrefManagedByGroup("accent_color");

  // Brightness card
  const autoBrtPref = store.entity.getPref("auto_brightness_mode");
  const autoBrtState = String(autoBrtPref?.value ?? "").trim();
  const autoBrtOff = autoBrtState === "Disabled";
  const autoBrtTimeSchedule = autoBrtState === "Time Schedule";
  const autoBrtAmbient = autoBrtState === "Ambient Light";
  const dayBriVal = Number(store.entity.getPref("day_brightness")?.value ?? cfg.day_brightness ?? 80);
  const nightBriVal = Number(
    store.entity.getPref("night_brightness")?.value ?? cfg.night_brightness ?? 20,
  );
  const activeAreaId = String(liveData.active_area_id || "").trim();
  const activeAreaName = String(liveData.active_area_name || "").trim();
  const activeAreaLux = String(liveData.active_area_lux_display || "").trim();
  const activeAreaLuxUnit = String(liveData.active_area_illuminance_unit || "lx").trim() || "lx";
  const activeAreaRow = activeAreaId
    ? (liveData.area_presence_grid || []).find((r) => r.area_id === activeAreaId)
    : undefined;
  const activeSensorName = String(
    liveData.active_area_illuminance_name || activeAreaRow?.illuminance_resolved_name || "",
  ).trim();
  const activeAreaAmbPct =
    liveData.active_area_ambient_pct !== null && liveData.active_area_ambient_pct !== undefined
      ? Number(liveData.active_area_ambient_pct)
      : null;
  let ambientBrightnessSubtitle: string | undefined;
  if (autoBrtAmbient) {
    if (activeAreaLux && activeAreaAmbPct !== null && Number.isFinite(activeAreaAmbPct)) {
      const targetScreenPct = computeAmbientScreenBrightnessPct(
        activeAreaAmbPct,
        nightBriVal,
        dayBriVal,
      );
      const liveParams = {
        area: activeAreaName || store.t("common.unknown"),
        lux: activeAreaLux,
        unit: activeAreaLuxUnit,
        level: fmtNumber(activeAreaAmbPct, store.hass, 0),
        screen: fmtNumber(targetScreenPct, store.hass, 0),
      };
      ambientBrightnessSubtitle = activeSensorName
        ? store.t("dev_display.ambient_live_status_sensor", {
            ...liveParams,
            sensor: activeSensorName,
          })
        : store.t("dev_display.ambient_live_status", liveParams);
    } else if (activeAreaName && activeAreaName !== "Unassigned") {
      ambientBrightnessSubtitle = store.t("dev_display.ambient_fallback_status", {
        area: activeAreaName,
      });
    } else {
      ambientBrightnessSubtitle = store.t("dev_display.ambient_unassigned_status");
    }
  }
  const hasActiveAreaLuxBounds = Boolean(
    activeAreaName &&
      activeAreaName !== "Unassigned" &&
      activeAreaRow &&
      activeAreaRow.illuminance_entity !== "disabled" &&
      ((activeAreaRow.illuminance_sensor_choices?.length || 0) > 0 ||
        Boolean(activeAreaRow.illuminance_resolved_entity)),
  );

  const brightnessPrefs = store.entity.getPrefs([
    "auto_brightness_mode",
    "manual_brightness",
    "day_brightness",
    "night_brightness",
    "day_start_hour",
    "night_start_hour",
  ]);
  const visibleBrightnessPrefs = brightnessPrefs.filter((p) => {
    if (autoBrtPref) {
      if (autoBrtOff && (p.key === "day_brightness" || p.key === "night_brightness")) {
        return false;
      }
      if (!autoBrtOff && p.key === "manual_brightness") {
        return false;
      }
      if (!autoBrtTimeSchedule && (p.key === "day_start_hour" || p.key === "night_start_hour")) {
        return false;
      }
    }
    return true;
  });

  // Column 2: Colors card (`isValidHexColor` validation) & Glass style
  const caps = data?.capabilities || {};
  const accentColorPref = store.entity.getPref("accent_color");
  const glassStyleSpec = store.entity.getPrefSpec("glass_style");
  const glassStyleSupported = !glassStyleSpec || isCatalogItemSupported(glassStyleSpec, caps);
  const glassStylePref = glassStyleSupported ? store.entity.getPref("glass_style") : undefined;
  const glassStyleOptions =
    glassStylePref?.options && glassStylePref.options.length > 0
      ? glassStylePref.options
      : glassStyleSpec?.options && glassStyleSpec.options.length > 0
        ? glassStyleSpec.options
        : ["Auto", "Clear", "Dark"];
  const rawGlassStyle = String(
    glassStylePref?.value ?? cfg.glass_style ?? glassStyleSpec?.default ?? "Auto",
  );
  const glassStyleValue = glassStyleOptions.includes(rawGlassStyle)
    ? rawGlassStyle
    : String(glassStyleSpec?.default ?? "Auto");
  const rawThemeHex = defaultThemeHex(store.host);
  const safeThemeHex = isValidHexColor(rawThemeHex)
    ? rawThemeHex.toUpperCase()
    : defaultThemeHex(null);
  const curHex = isValidHexColor(cfg.device_custom_color)
    ? String(cfg.device_custom_color).toUpperCase()
    : safeThemeHex;
  const swatchStyle = `--swatch-color:${curHex}`;

  // Column 2: Wallpaper card + clear Home & Sky & weather override note (`D-069`, `D-072`)
  const homeScreenEnabled =
    (store.entity.getPref("home_screen_enabled")?.value ?? cfg.home_screen_enabled) !== false;
  const homeWeatherBgOn = parseBoolPref(
    store.entity.getPref("weather_background")?.value ?? cfg.weather_background,
    true,
  );
  const weatherAppBgOn = parseBoolPref(
    store.entity.getPref("weather_app_background")?.value ?? cfg.weather_app_background,
    true,
  );

  const wpSingleSource = String(cfg.wallpaper_source || "");
  const wpCollection = String(cfg.wallpaper_collection || "");
  const wpCustomIds = Array.isArray(cfg.wallpaper_favorites) ? cfg.wallpaper_favorites : [];
  const wpCycle = Number(cfg.wallpaper_cycle_minutes || 0);
  const wpMode = String(cfg.wallpaper_mode || "off");

  const wpPoolPhotos = resolvePoolPhotos(
    allPhotos,
    wpMode,
    wpSingleSource,
    wpCollection,
    wpCustomIds,
  );
  const wpActiveItem =
    allPhotos.find((w) => w.id === liveData.active_wallpaper_id) ||
    wpPoolPhotos[0] ||
    null;
  const wpIsActive = wpMode !== "off" && (Boolean(wpActiveItem) || wpPoolPhotos.length > 0);
  const wpSummary = describePoolSummary(
    store,
    wpMode,
    wpSingleSource || wpActiveItem?.id || "",
    wpCollection,
    wpPoolPhotos,
    allPhotos,
  );

  const wpPreviewThumbs: string[] = [];
  if (liveData.active_wallpaper_thumb_url) {
    wpPreviewThumbs.push(liveData.active_wallpaper_thumb_url);
  } else if (wpActiveItem?.thumb_url) {
    wpPreviewThumbs.push(wpActiveItem.thumb_url);
  }
  for (const p of wpPoolPhotos) {
    const u = p.thumb_url || "";
    if (u && !wpPreviewThumbs.includes(u) && wpPreviewThumbs.length < 3) {
      wpPreviewThumbs.push(u);
    }
  }

  let wpOverrideNote = "";
  if (wpIsActive) {
    const homeOverride = homeScreenEnabled && homeWeatherBgOn;
    if (homeOverride && weatherAppBgOn) {
      wpOverrideNote = store.t("dev_display.wp_override_home_and_weather");
    } else if (homeOverride) {
      wpOverrideNote = store.t("dev_display.wp_override_home_only");
    } else if (weatherAppBgOn) {
      wpOverrideNote = store.t("dev_display.wp_override_weather_only");
    }
  }

  const wpScrimPref = store.entity.getPref("wallpaper_scrim");
  const wpScrimSpec = store.entity.getPrefSpec("wallpaper_scrim");
  const wpScrimOptions =
    wpScrimPref?.options && wpScrimPref.options.length > 0
      ? wpScrimPref.options
      : wpScrimSpec?.options && wpScrimSpec.options.length > 0
        ? wpScrimSpec.options
        : ["Light", "Medium", "Dark"];
  const rawWpScrim = String(wpScrimPref?.value ?? cfg.wallpaper_scrim ?? wpScrimSpec?.default ?? "Medium");
  const wpScrimVal = wpScrimOptions.includes(rawWpScrim) ? rawWpScrim : "Medium";

  return html`<section id="view-display">
    ${renderDeviceOfflineBanner(store)}

    <div class="columns">
      <div class="column">
        ${hasScreensaverCard
          ? renderCard({
              id: "card-screensaver",
              heading: html`<h2 class="card-title">${store.t("card.screensaver")}</h2>`,
              subtitle: bedtimeActive
                ? store.t("dev_display.bedtime_screensaver_override_note")
                : undefined,
              headerActions:
                screensaverGroup || showBedtimeLink
                  ? html`${screensaverGroup
                      ? html`<span class="group-managed-hint">
                          ${store.t("dev_common.managed_by_group", { group: screensaverGroup })}
                        </span>`
                      : nothing}
                    ${showBedtimeLink
                      ? html`<button
                          type="button"
                          id="btn-open-bedtime-mode"
                          class="btn btn-secondary btn-compact"
                          @click=${() => store.openDeviceSection("power", "card-bedtime-mode")}
                        >
                          ${store.t("dev_display.configure_bedtime_mode")}
                        </button>`
                      : nothing}`
                  : nothing,
              footerActions: html`<button
                type="button"
                id="btn-screensaver-sleep-wake"
                class="btn btn-text"
                @click=${() => store.openDeviceSection("power", "card-sleep-wake")}
              >
                ${store.t("dev_display.configure_sleep_wake")}
              </button>`,
              contentClass: "stack",
              body: html`<div class="settings-list">
                  ${ssModePref ? renderPrefControlRow(store, ssModePref) : nothing}
                  ${!ssNever && ssStylePref ? renderPrefControlRow(store, ssStylePref) : nothing}
                  ${ssIsClockFace && ssClockFacePref
                    ? renderPrefControlRow(store, ssClockFacePref)
                    : nothing}
                  ${ssIsClockFace
                    ? html`${renderSwitchRow({
                          id: "cfg-ss-clock_show_weather",
                          label: store.tPrefLabel("clock_show_weather"),
                          description: store.t("dev_display.ss_clock_show_weather_desc"),
                          checked: clockShowWeatherOn,
                          onChange: (checked) =>
                            store.entity.stageDeviceSetting(
                              "clock_show_weather",
                              checked,
                              "cfg-ss-clock_show_weather",
                            ),
                        })}
                        ${renderSwitchRow({
                          id: "cfg-ss-clock_show_alarm",
                          label: store.tPrefLabel("clock_show_alarm"),
                          description: store.t("dev_display.ss_clock_show_alarm_desc"),
                          checked: clockShowAlarmOn,
                          onChange: (checked) =>
                            store.entity.stageDeviceSetting(
                              "clock_show_alarm",
                              checked,
                              "cfg-ss-clock_show_alarm",
                            ),
                        })}`
                    : nothing}
                  ${!ssNever
                    ? html`${renderSwitchRow({
                          id: "cfg-screensaver_auto_brightness",
                          label: store.t("dev_display.screensaver_auto_brightness_label"),
                          description: store.t("dev_display.screensaver_auto_brightness_desc"),
                          checked: ssAutoBrightness,
                          onChange: (checked) =>
                            store.entity.stageDeviceSetting(
                              "screensaver_brightness",
                              checked ? 0 : 20,
                              "cfg-screensaver_auto_brightness",
                            ),
                        })}
                        ${!ssAutoBrightness
                          ? renderRangeRow({
                              id: "cfg-screensaver_brightness",
                              label: store.tPrefLabel("screensaver_brightness"),
                              value: ssBrightVal,
                              min: 1,
                              max: 100,
                              step: 1,
                              unit: "%",
                              is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
                              hass: store.hass,
                              onCommit: (val) =>
                                store.entity.stageDeviceSetting(
                                  "screensaver_brightness",
                                  val,
                                  "cfg-screensaver_brightness",
                                ),
                            })
                          : nothing}`
                    : nothing}
                </div>

                ${ssIsPhotoFrame
                  ? html`<div id="screensaver-photo-frame-section" class="stack">
                      <div class="photo-pool-preview">
                        ${ssPreviewThumbs.length > 0
                          ? html`<div class="photo-pool-thumbs">
                              ${ssPreviewThumbs.map(
                                (src) => html`<img
                                  src=${src}
                                  alt=""
                                  loading="lazy"
                                  decoding="async"
                                  width="48"
                                  height="48"
                                  class="photo-pool-thumb ${shapeClass}"
                                />`,
                              )}
                            </div>`
                          : nothing}
                        <div class="photo-pool-info">
                          <span class="photo-pool-title">
                            ${store.t("dev_display.screensaver_pool_label")}
                          </span>
                          <span class="photo-pool-meta">
                            ${ssPoolPhotos.length > 0
                              ? ssSummary.meta
                              : store.t("dev_display.screensaver_pool_empty")}
                          </span>
                        </div>
                        <div class="photo-pool-actions">
                          <button
                            type="button"
                            id="btn-choose-ss-photos"
                            @click=${() => store.entity.openPhotoPickerModal("screensaver")}
                            class="btn btn-secondary btn-compact"
                          >
                            ${store.t("dev_display.screensaver_choose_photos")}
                          </button>
                        </div>
                      </div>

                      <div class="settings-list">
                        ${renderSettingsRow({
                          label: store.tPrefLabel("screensaver_cycle_minutes"),
                          forId: "cfg-screensaver_cycle_minutes",
                          control: html`<select
                            id="cfg-screensaver_cycle_minutes"
                            .value=${live(String(ssCycle))}
                            @change=${(ev: Event) =>
                              void store.entity.setScreensaverRotation(
                                Number((ev.currentTarget as HTMLSelectElement).value) || 0,
                              )}
                          >
                            ${!SCREENSAVER_ROTATION_OPTIONS.some((opt) => opt.value === ssCycle)
                              ? html`<option value=${String(ssCycle)} .selected=${live(true)} disabled>
                                  ${localizedRotationLabel(
                                    (k) => store.t(k),
                                    ssCycle,
                                    store.t("dev_display.rot_custom_minutes", {
                                      minutes: fmtNumber(ssCycle, store.hass, 0),
                                    }),
                                  )}
                                </option>`
                              : nothing}
                            ${SCREENSAVER_ROTATION_OPTIONS.map(
                              (opt) => html`<option
                                value=${String(opt.value)}
                                .selected=${live(opt.value === ssCycle)}
                              >
                                ${localizedRotationLabel((k) => store.t(k), opt.value, opt.label)}
                              </option>`,
                            )}
                          </select>`,
                        })}
                        ${renderSwitchRow({
                          id: "cfg-screensaver_shuffle",
                          label: store.tPrefLabel("screensaver_shuffle"),
                          description: store.t("dev_display.screensaver_shuffle_desc"),
                          checked: ssShuffle,
                          onChange: (checked) =>
                            void store.entity.setScreensaverRotation(ssCycle, checked),
                        })}
                        ${ssPhotoClockPref
                          ? renderPrefControlRow(store, ssPhotoClockPref)
                          : renderSwitchRow({
                              id: "cfg-screensaver_photo_clock",
                              label: store.tPrefLabel("screensaver_photo_clock"),
                              description: store.t("dev_display.screensaver_photo_clock_desc"),
                              checked: ssPhotoClockOn,
                              onChange: (checked) =>
                                store.entity.stageDeviceSetting(
                                  "screensaver_photo_clock",
                                  checked,
                                  "cfg-screensaver_photo_clock",
                                ),
                            })}
                      </div>
                    </div>`
                  : nothing}

                ${ssIsCameraView
                  ? html`<div id="screensaver-camera-view-section" class="stack">
                      ${visibleCameras.length === 0
                        ? html`<div id="screensaver-camera-empty-hint" class="alert">
                            <div class="alert-body">
                              <span>${store.t("dev_display.screensaver_camera_empty")}</span>
                            </div>
                            <button
                              type="button"
                              id="btn-ss-configure-cameras"
                              @click=${() =>
                                store.openSystemSection("shared_entities", "card-cameras-doorbell")}
                              class="btn btn-secondary btn-compact"
                            >
                              ${store.t("dev_display.screensaver_camera_configure")}
                            </button>
                          </div>`
                        : nothing}

                      <div class="settings-list">
                        ${renderSettingsRow({
                          label: store.tPrefLabel("screensaver_camera_layout"),
                          forId: "cfg-screensaver_camera_layout",
                          control: html`<select
                            id="cfg-screensaver_camera_layout"
                            .value=${live(ssCamLayoutVal)}
                            @change=${(ev: Event) =>
                              store.entity.stageDeviceSetting(
                                "screensaver_camera_layout",
                                (ev.currentTarget as HTMLSelectElement).value,
                                "cfg-screensaver_camera_layout",
                              )}
                          >
                            <option value="Grid" .selected=${live(ssCamLayoutVal === "Grid")}>
                              ${store.t("dev_display.screensaver_camera_layout_grid")}
                            </option>
                            <option value="Single" .selected=${live(ssCamLayoutVal === "Single")}>
                              ${store.t("dev_display.screensaver_camera_layout_single")}
                            </option>
                          </select>`,
                        })}

                        ${ssCamLayoutVal === "Single" && visibleCameras.length > 0
                          ? renderSettingsRow({
                              label: store.t("dev_display.screensaver_camera_single_label"),
                              description: store.t("dev_display.screensaver_camera_single_desc"),
                              forId: "cfg-screensaver_camera_entity",
                              control: html`<select
                                id="cfg-screensaver_camera_entity"
                                .value=${live(ssSingleCamVal)}
                                @change=${(ev: Event) =>
                                  store.entity.stageDeviceSetting(
                                    "screensaver_camera_entity",
                                    (ev.currentTarget as HTMLSelectElement).value,
                                    "cfg-screensaver_camera_entity",
                                  )}
                              >
                                <option value="" .selected=${live(ssSingleCamVal === "")}>
                                  ${store.t("dev_display.screensaver_camera_single_auto")}
                                </option>
                                ${visibleCameras.map(
                                  (entId) => html`<option
                                    value=${entId}
                                    .selected=${live(ssSingleCamVal === entId)}
                                  >
                                    ${camDisplayLabel(entId)}
                                  </option>`,
                                )}
                              </select>`,
                            })
                          : nothing}

                        ${ssCamLayoutVal === "Grid" && visibleCameras.length > 1
                          ? html`${renderSettingsRow({
                                label: store.t("dev_display.screensaver_camera_grid_label"),
                                forId: "cfg-screensaver_camera_grid_mode",
                                control: html`<select
                                  id="cfg-screensaver_camera_grid_mode"
                                  .value=${live(ssGridCustomMode ? "custom" : "auto")}
                                  @change=${(ev: Event) => {
                                    const mode = (ev.currentTarget as HTMLSelectElement).value;
                                    store.entity.stageDeviceSetting(
                                      "screensaver_camera_grid_entities",
                                      mode === "custom"
                                        ? visibleCameras.slice(
                                            0,
                                            PROTOCOL_LIMITS.screensaver_camera_grid_max,
                                          )
                                        : [],
                                      "cfg-screensaver_camera_grid_mode",
                                    );
                                  }}
                                >
                                  <option value="auto" .selected=${live(!ssGridCustomMode)}>
                                    ${store.t("dev_display.screensaver_camera_grid_auto")}
                                  </option>
                                  <option value="custom" .selected=${live(ssGridCustomMode)}>
                                    ${store.t("dev_display.screensaver_camera_grid_custom")}
                                  </option>
                                </select>`,
                              })}
                              ${ssGridCustomMode
                                ? ([
                                    "dev_display.screensaver_camera_slot_0",
                                    "dev_display.screensaver_camera_slot_1",
                                    "dev_display.screensaver_camera_slot_2",
                                    "dev_display.screensaver_camera_slot_3",
                                  ] as const)
                                    .slice(
                                      0,
                                      Math.min(
                                        PROTOCOL_LIMITS.screensaver_camera_grid_max,
                                        visibleCameras.length,
                                      ),
                                    )
                                    .map((slotKey, slotIdx) => {
                                      const slotVal = ssGridCamsRaw[slotIdx] || "";
                                      const otherPicks = new Set(
                                        ssGridCamsRaw.filter((_, i) => i !== slotIdx),
                                      );
                                      return renderSettingsRow({
                                        label: store.t(slotKey),
                                        forId: `cfg-screensaver_camera_grid_${slotIdx}`,
                                        control: html`<select
                                          id=${`cfg-screensaver_camera_grid_${slotIdx}`}
                                          .value=${live(slotVal)}
                                          @change=${(ev: Event) => {
                                            const picked = (
                                              ev.currentTarget as HTMLSelectElement
                                            ).value;
                                            const nextSlots = [...ssGridCamsRaw];
                                            while (nextSlots.length <= slotIdx) {
                                              nextSlots.push("");
                                            }
                                            nextSlots[slotIdx] = picked;
                                            const cleaned: string[] = [];
                                            for (const id of nextSlots) {
                                              if (
                                                id &&
                                                visibleCameras.includes(id) &&
                                                !cleaned.includes(id)
                                              ) {
                                                cleaned.push(id);
                                              }
                                            }
                                            store.entity.stageDeviceSetting(
                                              "screensaver_camera_grid_entities",
                                              cleaned.slice(
                                                0,
                                                PROTOCOL_LIMITS.screensaver_camera_grid_max,
                                              ),
                                              `cfg-screensaver_camera_grid_${slotIdx}`,
                                            );
                                          }}
                                        >
                                          ${slotIdx > 0
                                            ? html`<option
                                                value=""
                                                .selected=${live(slotVal === "")}
                                              >
                                                ${store.t(
                                                  "dev_display.screensaver_camera_slot_empty",
                                                )}
                                              </option>`
                                            : nothing}
                                          ${visibleCameras.map(
                                            (entId) => html`<option
                                              value=${entId}
                                              .selected=${live(slotVal === entId)}
                                              ?disabled=${otherPicks.has(entId)}
                                            >
                                              ${camDisplayLabel(entId)}
                                            </option>`,
                                          )}
                                        </select>`,
                                      });
                                    },
                                  )
                                : nothing}`
                          : nothing}

                        ${renderSwitchRow({
                          id: "cfg-screensaver_camera_clock",
                          label: store.tPrefLabel("screensaver_camera_clock"),
                          description: store.t("dev_display.screensaver_camera_clock_desc"),
                          checked: ssCamClockOn,
                          onChange: (checked) =>
                            store.entity.stageDeviceSetting(
                              "screensaver_camera_clock",
                              checked,
                              "cfg-screensaver_camera_clock",
                            ),
                        })}
                      </div>
                    </div>`
                  : nothing}

                ${!ssNever
                  ? html`<div class="settings-list">
                      ${renderSettingsRow({
                        id: "row-screensaver-preview",
                        label: ssActive
                          ? store.t("dev_overview.qa_exit_screensaver")
                          : store.t("dev_display.screensaver_preview_label"),
                        description: ssActive
                          ? store.t("dev_display.screensaver_exit_desc")
                          : undefined,
                        control: html`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${isOffline}
                          @click=${() => {
                            const actionCmd = ssActive
                              ? "deactivate_screensaver"
                              : "activate_screensaver";
                            const actionLabel = ssActive
                              ? store.t("dev_overview.qa_exit_screensaver")
                              : store.t("dev_overview.qa_activate_screensaver");
                            void store.entity.runDeviceAction(
                              actionCmd,
                              store.t("sync.triggered_action", { label: actionLabel }),
                            );
                          }}
                          class="btn btn-secondary btn-compact"
                        >
                          ${ssActive
                            ? store.t("dev_display.exit_screensaver_btn")
                            : store.t("dev_display.preview_btn")}
                        </button>`,
                      })}
                    </div>`
                  : nothing}`,
            })
          : nothing}

        ${voiceVisualPref
          ? renderCard({
              heading: html`<h2 class="card-title">
                ${store.t("dev_display.card_voice_assistant")}
              </h2>`,
              headerActions: vaGroup
                ? html`<span class="group-managed-hint">
                    ${store.t("dev_common.managed_by_group", { group: vaGroup })}
                  </span>`
                : nothing,
              contentClass: "settings-list",
              body: renderPrefControlRow(
                store,
                voiceVisualPref,
                undefined,
                store.t("dev_display.voice_visual_profile_desc"),
              ),
            })
          : nothing}

        ${visibleBrightnessPrefs.length
          ? renderCard({
              id: "card-brightness",
              heading: html`<h2 class="card-title">${store.t("card.brightness")}</h2>`,
              subtitle: bedtimeActive
                ? store.t("dev_display.bedtime_brightness_override_note")
                : ambientBrightnessSubtitle,
              headerActions:
                autoBrtAmbient || showBedtimeLink
                  ? html`${showBedtimeLink
                      ? html`<button
                          type="button"
                          id="btn-brightness-bedtime-mode"
                          class="btn btn-secondary btn-compact"
                          @click=${() => store.openDeviceSection("power", "card-bedtime-mode")}
                        >
                          ${store.t("dev_display.configure_bedtime_mode")}
                        </button>`
                      : nothing}
                    ${autoBrtAmbient
                      ? html`<button
                          type="button"
                          id="btn-configure-ambient-light"
                          class="btn btn-secondary btn-compact"
                          @click=${() => {
                            if (activeAreaId) {
                              store.openFusionAreas.add(activeAreaId);
                            }
                            store.openSystemSection(
                              "area_tracking",
                              activeAreaId ? `area-box-${activeAreaId}` : "card-area-presence",
                            );
                          }}
                        >
                          ${store.t("dev_display.configure_ambient_light")}
                        </button>`
                      : nothing}`
                  : nothing,
              contentClass: "settings-list",
              body: visibleBrightnessPrefs.map((p) => {
                const labelOverride =
                  autoBrtAmbient && p.key === "day_brightness"
                    ? store.t("dev_display.bright_brightness_label")
                    : autoBrtAmbient && p.key === "night_brightness"
                      ? store.t("dev_display.dark_brightness_label")
                      : undefined;
                let rowDesc: string | undefined;
                if (p.key === "auto_brightness_mode") {
                  if (autoBrtAmbient) {
                    rowDesc = store.t("dev_display.auto_brightness_ambient_desc");
                  } else if (autoBrtTimeSchedule) {
                    rowDesc = store.t("dev_display.auto_brightness_schedule_desc");
                  } else if (autoBrtOff) {
                    rowDesc = store.t("dev_display.auto_brightness_disabled_desc");
                  } else {
                    rowDesc = store.t("dev_display.auto_brightness_sun_desc");
                  }
                } else if (autoBrtAmbient && p.key === "day_brightness") {
                  rowDesc = hasActiveAreaLuxBounds
                    ? store.t("dev_display.bright_brightness_area_desc", {
                        lux: formatAmbientLuxValue(
                          Number(activeAreaRow!.illuminance_bright_lux ?? 40),
                          store.hass,
                        ),
                        unit: activeAreaLuxUnit,
                        area: activeAreaName,
                      })
                    : store.t("dev_display.bright_brightness_desc");
                } else if (autoBrtAmbient && p.key === "night_brightness") {
                  rowDesc = hasActiveAreaLuxBounds
                    ? store.t("dev_display.dark_brightness_area_desc", {
                        lux: formatAmbientLuxValue(
                          Number(activeAreaRow!.illuminance_dark_lux ?? 0.5),
                          store.hass,
                        ),
                        unit: activeAreaLuxUnit,
                        area: activeAreaName,
                      })
                    : store.t("dev_display.dark_brightness_desc");
                }
                return renderPrefControlRow(store, p, labelOverride, rowDesc);
              }),
            })
          : nothing}
      </div>

      <div class="column">
        ${renderCard({
          heading: html`<h2 class="card-title">${store.t("card.colors")}</h2>`,
          headerActions: displayGroup
            ? html`<span class="group-managed-hint">
                ${store.t("dev_common.managed_by_group", { group: displayGroup })}
              </span>`
            : nothing,
          contentClass: "settings-list",
          body: html`${accentColorPref ? renderPrefControlRow(store, accentColorPref) : nothing}
            ${renderSettingsRow({
              label: store.t("dev_display.custom_color_label"),
              forId: "dev-custom-color-select",
              description: store.t("dev_display.custom_color_desc"),
              control: html`<span class="swatch" style=${swatchStyle} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  .value=${live(curHex)}
                  @change=${(ev: Event) => {
                    const val = (ev.currentTarget as HTMLSelectElement).value;
                    if (isValidHexColor(val)) {
                      store.entity.applyDeviceCustomColor(val, true);
                    }
                  }}
                >
                  ${!customColors.length
                    ? html`<option value=${curHex} .selected=${live(true)}>
                        ${store.t("dev_display.current_color_option", { hex: curHex })}
                      </option>`
                    : html`
                        ${!customColors.some((p) => p.hex.toUpperCase() === curHex)
                          ? html`<option value=${curHex} .selected=${live(true)}>
                              ${store.t("dev_display.current_color_option", { hex: curHex })}
                            </option>`
                          : nothing}
                        ${customColors.map((p) => {
                          const h = p.hex.toUpperCase();
                          return html`<option value=${h} .selected=${live(h === curHex)}>
                            ${p.name || h} (${h})
                          </option>`;
                        })}
                      `}
                </select>
                <button
                  type="button"
                  @click=${() => store.tools.openColorWheelModal("device")}
                  class="btn btn-secondary btn-compact"
                >
                  ${store.t("dev_display.add_color_btn")}
                </button>`,
            })}
            ${glassStyleSupported && (glassStylePref || glassStyleSpec)
              ? renderSettingsRow({
                  label: store.tPrefLabel("glass_style", glassStyleSpec?.label),
                  forId: "cfg-glass_style",
                  description: store.t("dev_display.glass_style_desc"),
                  control: html`<select
                    id="cfg-glass_style"
                    .value=${live(glassStyleValue)}
                    @change=${(ev: Event) =>
                      store.entity.stageDeviceSetting(
                        "glass_style",
                        (ev.currentTarget as HTMLSelectElement).value,
                        "cfg-glass_style",
                      )}
                  >
                    ${glassStyleOptions.map(
                      (opt) => html`<option value=${opt} .selected=${live(opt === glassStyleValue)}>
                        ${store.tPrefOption("glass_style", opt)}
                      </option>`,
                    )}
                  </select>`,
                })
              : nothing}`,
        })}

        ${renderCard({
          id: "card-device-wallpapers",
          heading: html`<h2 class="card-title">${store.t("card.wallpapers")}</h2>`,
          subtitle: store.t("dev_display.wallpapers_subtitle"),
          headerActions: html`${displayGroup
              ? html`<span class="group-managed-hint">
                  ${store.t("dev_common.managed_by_group", { group: displayGroup })}
                </span>`
              : nothing}
            <button
              type="button"
              id="btn-manage-photo-library"
              @click=${() => store.openSystemSection("photos")}
              class="btn btn-text btn-compact"
            >
              ${store.t("dev_display.manage_photo_library")}
            </button>`,
          contentClass: "stack",
          body: html`<div id="wp-status-row" class="photo-pool-preview">
              ${wpPreviewThumbs.length > 0
                ? html`<div class="photo-pool-thumbs">
                    ${wpPreviewThumbs.map(
                      (src) => html`<img
                        src=${src}
                        alt=""
                        loading="lazy"
                        decoding="async"
                        width="48"
                        height="48"
                        class="photo-pool-thumb ${shapeClass}"
                      />`,
                    )}
                  </div>`
                : nothing}
              <div class="photo-pool-info">
                <span class="photo-pool-title">${wpSummary.title}</span>
                <span class="photo-pool-meta">${wpSummary.meta}</span>
              </div>
              <div class="photo-pool-actions">
                <button
                  type="button"
                  id="btn-choose-wallpaper"
                  @click=${() => store.entity.openPhotoPickerModal("wallpaper")}
                  class="btn btn-primary btn-compact"
                >
                  ${store.t("dev_display.choose_wallpaper")}
                </button>
                ${wpIsActive
                  ? html`<button
                      type="button"
                      id="btn-turn-off-wp"
                      @click=${() =>
                        void store.entity.setDevicePhotoPool(
                          { target: "wallpaper", mode: "off", cycleMinutes: 0 },
                          store.t("dev_display.turn_off_wallpaper"),
                        )}
                      class="btn btn-secondary btn-compact"
                    >
                      ${store.t("dev_display.turn_off_wallpaper")}
                    </button>`
                  : nothing}
              </div>
            </div>

            ${wpMode === "collection" || wpMode === "custom" || wpCycle > 0
              ? html`<div class="settings-list">
                  ${renderSettingsRow({
                    id: "wp-rotation-row",
                    label: store.t("dev_display.rotation_interval_label"),
                    forId: "cfg-wallpaper_cycle_minutes",
                    control: html`<select
                      id="cfg-wallpaper_cycle_minutes"
                      .value=${live(String(wpCycle))}
                      @change=${(ev: Event) =>
                        void store.entity.setWallpaperRotation(
                          Number((ev.currentTarget as HTMLSelectElement).value) || 0,
                        )}
                    >
                      ${!WALLPAPER_ROTATION_OPTIONS.some((opt) => opt.value === wpCycle)
                        ? html`<option value=${String(wpCycle)} .selected=${live(true)} disabled>
                            ${localizedRotationLabel(
                              (k) => store.t(k),
                              wpCycle,
                              store.t("dev_display.rot_custom_minutes", {
                                minutes: fmtNumber(wpCycle, store.hass, 0),
                              }),
                            )}
                          </option>`
                        : nothing}
                      ${WALLPAPER_ROTATION_OPTIONS.map(
                        (opt) => html`<option
                          value=${String(opt.value)}
                          .selected=${live(opt.value === wpCycle)}
                        >
                          ${localizedRotationLabel((k) => store.t(k), opt.value, opt.label)}
                        </option>`,
                      )}
                    </select>`,
                  })}
                </div>`
              : nothing}

            <div class="settings-list">
              ${renderSettingsRow({
                id: "wp-scrim-row",
                label: store.tPrefLabel("wallpaper_scrim", wpScrimSpec?.label),
                description: store.t("dev_display.wallpaper_scrim_desc"),
                forId: "cfg-wallpaper_scrim",
                control: html`<select
                  id="cfg-wallpaper_scrim"
                  .value=${live(wpScrimVal)}
                  @change=${(ev: Event) =>
                    store.entity.stageDeviceSetting(
                      "wallpaper_scrim",
                      (ev.currentTarget as HTMLSelectElement).value,
                      "cfg-wallpaper_scrim",
                    )}
                >
                  ${wpScrimOptions.map(
                    (opt) => html`<option value=${opt} .selected=${live(opt === wpScrimVal)}>
                      ${store.tPrefOption("wallpaper_scrim", opt)}
                    </option>`,
                  )}
                </select>`,
              })}
            </div>

            ${wpOverrideNote
              ? html`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body">
                    <span>${wpOverrideNote}</span>
                  </div>
                  <button
                    type="button"
                    id="btn-wp-open-interface"
                    @click=${() => store.openDeviceSection("interface", "card-home-screen")}
                    class="btn btn-text btn-compact"
                  >
                    ${store.t("dev_display.open_interface")}
                  </button>
                </div>`
              : nothing}`,
        })}
      </div>
    </div>
  </section>`;
}
