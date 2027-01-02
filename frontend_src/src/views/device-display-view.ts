/**
 * Device Display View (`display`, `D-027`, `D-029`, `D-034`, `D-036`, `D-069`, `D-072`, `D-091`).
 */

import {
  renderCard,
  renderDeviceOfflineBanner,
  renderRangeRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../components/controls.js";
import {
  renderBoundSettingRow,
  renderRotationSelectRow,
} from "../components/settings-renderer.js";
import { PROTOCOL_LIMITS } from "../constants.js";
import {
  SCREENSAVER_ROTATION_VALUES,
  WALLPAPER_ROTATION_VALUES,
} from "../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../lib/lit.js";
import { resolveCollectionDisplayName } from "../state/photo-ops.js";
import { isCatalogItemSupported, type StudioStore } from "../state/store.js";
import type { PhotoPoolPreviewSummary } from "../types.js";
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
  preview: PhotoPoolPreviewSummary | undefined,
): { title: string; meta: string } {
  const poolItems = preview?.previews || [];
  const count = preview?.total_count ?? poolItems.length;
  if (mode === "off" || (mode === "single" && !singleSource)) {
    return { title: store.t("common.disabled"), meta: store.t("dev_display.pool_off_meta") };
  }
  if (mode === "single") {
    const found = poolItems[0] || store.photoKnownMetaCache.get(singleSource) || null;
    const name = found?.name || singleSource;
    return { title: name, meta: store.t("dev_display.pool_single_meta", { name }) };
  }
  if (mode === "collection") {
    const colName = preview?.collection_name || resolveCollectionDisplayName(store, collectionId);
    return {
      title: colName,
      meta:
        count === 1
          ? store.t("dev_display.pool_collection_one_meta", { collection: colName })
          : store.t("dev_display.pool_collection_meta", { collection: colName, count: fmtNumber(count, store.hass, 0) }),
    };
  }
  return {
    title:
      count === 1
        ? store.t("dev_display.pool_custom_one_meta")
        : store.t("dev_display.pool_custom_meta", { count: fmtNumber(count, store.hass, 0) }),
    meta:
      count > 0
        ? poolItems.slice(0, 3).map((p) => p.name || p.id).join(", ") + (count > 3 ? "…" : "")
        : store.t("dev_display.pool_off_meta"),
  };
}

function collectPoolThumbs(
  leadUrl: string | undefined,
  preview: PhotoPoolPreviewSummary | undefined,
): string[] {
  const out: string[] = [];
  if (leadUrl) out.push(leadUrl);
  for (const p of preview?.previews || []) {
    if (p.thumb_url && !out.includes(p.thumb_url) && out.length < 3) out.push(p.thumb_url);
  }
  return out;
}

function renderPoolPreviewBox(opts: {
  id?: string;
  thumbs: readonly string[];
  shapeClass: string;
  title: string;
  meta: string;
  actions: TemplateResult;
}): TemplateResult {
  return html`<div id=${opts.id || nothing} class="photo-pool-preview">
    ${opts.thumbs.length > 0
      ? html`<div class="photo-pool-thumbs">
          ${opts.thumbs.map(
            (src) => html`<img src=${src} alt="" loading="lazy" decoding="async" width="48" height="48" class="photo-pool-thumb ${opts.shapeClass}" />`,
          )}
        </div>`
      : nothing}
    <div class="photo-pool-info">
      <span class="photo-pool-title">${opts.title}</span>
      <span class="photo-pool-meta">${opts.meta}</span>
    </div>
    <div class="photo-pool-actions">${opts.actions}</div>
  </div>`;
}

function durationTokenSeconds(raw: unknown): number {
  const s = String(raw || "").trim();
  if (s.endsWith("s")) {
    const n = Number.parseInt(s.slice(0, -1), 10);
    return Number.isFinite(n) && n > 0 ? n : 0;
  }
  if (s.endsWith("_min")) {
    const n = Number.parseInt(s.slice(0, -4), 10);
    return Number.isFinite(n) && n > 0 ? n * 60 : 0;
  }
  return 0;
}

export function renderDeviceDisplayView(store: StudioStore): TemplateResult {
  const data = store.state;
  const cfg = data?.config || {};
  const liveData = data?.live || {};
  const caps = data?.capabilities || {};
  const customColors = (data?.system_config?.custom_colors || []).filter((p) => isValidHexColor(p.hex));
  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  const isOffline = curDevEntry?.is_online === false;
  const shapeClass = String(cfg.display_shape || "square") === "circle" ? "circle" : "";
  const photoPreviews = data?.device_photo_previews || null;
  const canWrite = store.can("devices.write");
  const canOperate = store.can("devices.operate");
  const canViewCamera = store.can("privacy.shielded");

  const isStationary = caps.has_battery === false;
  const ssModePref = store.entity.getPref("screensaver_mode");
  const ssTimeoutPref = store.entity.getPref("screensaver_timeout");
  const ssStylePref = store.entity.getPref("screensaver_style");
  const ssClockFacePref = store.entity.getPref("screensaver_clock_face");
  const ssBrightPref = store.entity.getPref("screensaver_brightness");
  const ssPhotoClockPref = store.entity.getPref("screensaver_photo_clock");
  const ssCamLayoutPref = store.entity.getPref("screensaver_camera_layout");

  const ssModeVal = String(ssModePref?.value ?? cfg.screensaver_mode ?? "docked_only");
  const ssModeBoundPref =
    isStationary && ssModePref && ssModePref.value === "docked_only"
      ? { ...ssModePref, value: "always" }
      : ssModePref;
  const ssNever = ssModeVal === "never";
  const battScreenTimeoutVal = String(
    store.entity.getPref("battery_screen_timeout")?.value ?? cfg.battery_screen_timeout ?? "30s",
  );
  const ssTimeoutVal = String(ssTimeoutPref?.value ?? cfg.screensaver_timeout ?? "1_min");
  const battTimeoutSec = durationTokenSeconds(battScreenTimeoutVal);
  const ssTimeoutSec = durationTokenSeconds(ssTimeoutVal);
  const ssBatteryPreemptLabel =
    !isStationary && ssModeVal === "always" && battTimeoutSec > 0 && ssTimeoutSec > 0 && battTimeoutSec <= ssTimeoutSec
      ? store.tPrefOption("battery_screen_timeout", battScreenTimeoutVal)
      : "";
  const ssStyleVal = String(ssStylePref?.value ?? cfg.screensaver_style ?? "clock_face");
  const ssIsClockFace = !ssNever && ssStyleVal === "clock_face";
  const ssClockFaceVal = String(ssClockFacePref?.value ?? cfg.screensaver_clock_face ?? "match_clock_face");
  const ssMatchesClockFace = ssClockFaceVal === "match_clock_face";
  const ssIsPhotoFrame = !ssNever && ssStyleVal === "photo_frame";
  const ssIsCameraView = !ssNever && ssStyleVal === "camera_view";
  const ssCamLayoutVal =
    String(ssCamLayoutPref?.value ?? cfg.screensaver_camera_layout ?? "grid") === "single"
      ? "single"
      : "grid";

  const visibleCameras = store.entity.getVisibleCameras();
  const camConfigs = data?.system_config?.camera_configs || {};
  const camCatalogMap = new Map((data?.catalog?.cameras || []).map((c) => [c.id, c]));
  const camDisplayLabel = (id: string): string =>
    String(camConfigs[id]?.label || "").trim() || formatCatalogEntityLabel(camCatalogMap.get(id)?.name, id);
  const ssSingleCamRaw = String(cfg.screensaver_camera_entity || "").trim();
  const ssSingleCamVal = visibleCameras.includes(ssSingleCamRaw) ? ssSingleCamRaw : "";
  const ssGridCamsRaw = Array.isArray(cfg.screensaver_camera_grid_entities)
    ? cfg.screensaver_camera_grid_entities
        .map((c) => String(c || "").trim())
        .filter((id, idx, arr) => id && visibleCameras.includes(id) && arr.indexOf(id) === idx)
        .slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max)
    : [];
  const ssGridCustomMode = ssGridCamsRaw.length > 0;

  const rawSsBright = Number(ssBrightPref?.value ?? cfg.screensaver_brightness ?? 0);
  const ssBrightVal =
    Number.isFinite(rawSsBright) && rawSsBright >= 1 ? Math.min(100, Math.max(1, Math.round(rawSsBright))) : 0;
  const ssAutoBrightness = ssBrightVal === 0;
  const ssCycle = Number(cfg.screensaver_cycle_minutes ?? 5);
  const ssPreview = photoPreviews?.screensaver;
  const ssSummary = describePoolSummary(
    store,
    String(cfg.screensaver_photo_mode || "off"),
    String(cfg.screensaver_photo_source || ""),
    String(cfg.screensaver_photo_collection || ""),
    ssPreview,
  );
  const ssPreviewThumbs = collectPoolThumbs(liveData.active_screensaver_photo_thumb_url, ssPreview);
  const ssActive = Boolean(liveData.screensaver_active);
  const hasScreensaverCard = Boolean(ssModePref || ssTimeoutPref || ssStylePref || ssBrightPref);

  const voiceVisualPref = store.entity.getPref("va_visual_profile");
  const bedtimeActive = Boolean(store.entity.getPref("bedtime_active")?.value ?? cfg.bedtime_active);
  const showBedtimeLink =
    bedtimeActive || Boolean(store.entity.getPref("bedtime_schedule")?.value ?? cfg.bedtime_schedule);
  const screensaverGroup = store.entity.isDevicePrefManagedByGroup("screensaver_mode");
  const vaGroup = store.entity.isDevicePrefManagedByGroup("va_visual_profile");
  const displayGroup = store.entity.isDevicePrefManagedByGroup("accent_color");

  const autoBrtPref = store.entity.getPref("auto_brightness_mode");
  const autoBrtState = String(autoBrtPref?.value ?? "").trim();
  const autoBrtOff = autoBrtState === "disabled";
  const autoBrtTimeSchedule = autoBrtState === "time_schedule";
  const autoBrtAmbient = autoBrtState === "ambient_light";
  const dayBriVal = Number(store.entity.getPref("day_brightness")?.value ?? cfg.day_brightness ?? 80);
  const nightBriVal = Number(store.entity.getPref("night_brightness")?.value ?? cfg.night_brightness ?? 20);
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
      const targetScreenPct = computeAmbientScreenBrightnessPct(activeAreaAmbPct, nightBriVal, dayBriVal);
      const liveParams = {
        area: activeAreaName || store.t("common.unknown"),
        lux: activeAreaLux,
        unit: activeAreaLuxUnit,
        level: fmtNumber(activeAreaAmbPct, store.hass, 0),
        screen: fmtNumber(targetScreenPct, store.hass, 0),
      };
      ambientBrightnessSubtitle = activeSensorName
        ? store.t("dev_display.ambient_live_status_sensor", { ...liveParams, sensor: activeSensorName })
        : store.t("dev_display.ambient_live_status", liveParams);
    } else if (activeAreaName && activeAreaName !== "Unassigned") {
      ambientBrightnessSubtitle = store.t("dev_display.ambient_fallback_status", { area: activeAreaName });
    } else {
      ambientBrightnessSubtitle = store.t("dev_display.ambient_unassigned_status");
    }
  }
  const hasActiveAreaLuxBounds = Boolean(
    activeAreaName &&
      activeAreaName !== "Unassigned" &&
      activeAreaRow &&
      activeAreaRow.illuminance_entity !== "disabled" &&
      ((activeAreaRow.illuminance_sensor_choices?.length || 0) > 0 || Boolean(activeAreaRow.illuminance_resolved_entity)),
  );

  const visibleBrightnessPrefs = store.entity
    .getPrefs([
      "auto_brightness_mode",
      "manual_brightness",
      "day_brightness",
      "night_brightness",
      "day_start_hour",
      "night_start_hour",
    ])
    .filter((p) => {
      if (!autoBrtPref) return true;
      if (autoBrtOff && (p.key === "day_brightness" || p.key === "night_brightness")) return false;
      if (!autoBrtOff && p.key === "manual_brightness") return false;
      if (!autoBrtTimeSchedule && (p.key === "day_start_hour" || p.key === "night_start_hour")) return false;
      return true;
    });

  const accentColorPref = store.entity.getPref("accent_color");
  const glassStyleSpec = store.entity.getPrefSpec("glass_style");
  const glassStyleSupported = !glassStyleSpec || isCatalogItemSupported(glassStyleSpec, caps);
  const rawThemeHex = defaultThemeHex(store.host);
  const safeThemeHex = isValidHexColor(rawThemeHex) ? rawThemeHex.toUpperCase() : defaultThemeHex(null);
  const rawCustomHex = cfg.theme_color_hex ?? store.entity.getPref("theme_color_hex")?.value;
  const curHex = isValidHexColor(typeof rawCustomHex === "string" ? rawCustomHex : null)
    ? String(rawCustomHex).toUpperCase()
    : safeThemeHex;
  const swatchStyle = `--swatch-color:${curHex}`;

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
  const wpCycle = Number(cfg.wallpaper_cycle_minutes || 0);
  const wpMode = String(cfg.wallpaper_mode || "off");
  const wpPreview = photoPreviews?.wallpaper;
  const wpPoolCount = wpPreview?.total_count ?? 0;
  const wpFirstPreview = wpPreview?.previews?.[0] || null;
  const wpIsActive = wpMode !== "off" && (wpPoolCount > 0 || Boolean(wpSingleSource));
  const wpSummary = describePoolSummary(
    store,
    wpMode,
    wpSingleSource || wpFirstPreview?.id || liveData.active_wallpaper_id || "",
    String(cfg.wallpaper_collection || ""),
    wpPreview,
  );
  const wpPreviewThumbs = collectPoolThumbs(
    liveData.active_wallpaper_thumb_url || wpFirstPreview?.thumb_url,
    wpPreview,
  );

  const homeOverride = homeScreenEnabled && homeWeatherBgOn;
  const wpOverrideNote = !wpIsActive
    ? ""
    : homeOverride && weatherAppBgOn
      ? store.t("dev_display.wp_override_home_and_weather")
      : homeOverride
        ? store.t("dev_display.wp_override_home_only")
        : weatherAppBgOn
          ? store.t("dev_display.wp_override_weather_only")
          : "";

  const groupHint = (group: string | null) =>
    group ? html`<span class="group-managed-hint">${store.t("dev_common.managed_by_group", { group })}</span>` : nothing;

  return html`<section id="view-display">
    ${renderDeviceOfflineBanner(store)}
    <div class="columns">
      <div class="column">
        ${hasScreensaverCard
          ? renderCard({
              id: "card-screensaver",
              heading: html`<h2 class="card-title">${store.t("card.screensaver")}</h2>`,
              subtitle: bedtimeActive ? store.t("dev_display.bedtime_screensaver_override_note") : undefined,
              headerActions:
                screensaverGroup || showBedtimeLink
                  ? html`${groupHint(screensaverGroup)}
                      ${showBedtimeLink
                        ? html`<button type="button" id="btn-open-bedtime-mode" class="btn btn-secondary btn-compact" @click=${() => store.openDeviceSection("power", "card-bedtime-mode")}>${store.t("dev_display.configure_bedtime_mode")}</button>`
                        : nothing}`
                  : nothing,
              footerActions: html`<button type="button" id="btn-screensaver-sleep-wake" class="btn btn-text" @click=${() => store.openDeviceSection("power", "card-sleep-wake")}>${store.t("dev_display.configure_sleep_wake")}</button>`,
              contentClass: "stack",
              body: html`<div class="settings-list">
                  ${ssModeBoundPref
                    ? renderBoundSettingRow(store, "screensaver_mode", {
                        binding: {
                          kind: "device",
                          pref: ssModeBoundPref,
                          excludeOptions: isStationary ? ["docked_only"] : undefined,
                          optionLabel: isStationary
                            ? (opt) =>
                                opt === "always"
                                  ? store.t("dev_display.screensaver_mode_enabled")
                                  : store.tPrefOption("screensaver_mode", opt)
                            : undefined,
                        },
                      })
                    : nothing}
                  ${!ssNever && ssTimeoutPref
                    ? renderBoundSettingRow(store, "screensaver_timeout", {
                        description: ssBatteryPreemptLabel
                          ? store.t("dev_display.screensaver_timeout_battery_preempt_desc", {
                              batteryTimeout: ssBatteryPreemptLabel,
                            })
                          : store.t("dev_display.screensaver_timeout_desc"),
                        binding: { kind: "device", pref: ssTimeoutPref },
                      })
                    : nothing}
                  ${!ssNever && ssStylePref ? renderBoundSettingRow(store, "screensaver_style", { binding: { kind: "device", pref: ssStylePref } }) : nothing}
                  ${ssIsClockFace && ssClockFacePref
                    ? renderBoundSettingRow(store, "screensaver_clock_face", {
                        binding: {
                          kind: "device",
                          pref: ssClockFacePref,
                          trailingControl: ssMatchesClockFace
                            ? html`<button
                                type="button"
                                aria-label=${store.t("action.configure_item", { item: store.t("dialogs.app_clock") })}
                                id="btn-configure-screensaver-clock-face"
                                @click=${() => store.entity.openAppConfigModal("clock")}
                                class="btn btn-secondary btn-compact"
                              >${store.t("action.configure")}</button>`
                            : nothing,
                        },
                      })
                    : nothing}
                  ${ssIsClockFace
                    ? html`${renderBoundSettingRow(store, "clock_show_weather", {
                          description: store.t("dev_display.ss_clock_show_weather_desc"),
                          binding: { kind: "device", domId: "cfg-ss-clock_show_weather" },
                        })}
                        ${renderBoundSettingRow(store, "clock_show_alarm", {
                          description: store.t("dev_display.ss_clock_show_alarm_desc"),
                          binding: { kind: "device", domId: "cfg-ss-clock_show_alarm" },
                        })}`
                    : nothing}
                  ${!ssNever
                    ? html`${renderSwitchRow({
                          id: "cfg-screensaver_auto_brightness",
                          label: store.t("dev_display.screensaver_auto_brightness_label"),
                          description: store.t("dev_display.screensaver_auto_brightness_desc"),
                          disabled: !canWrite,
                          checked: ssAutoBrightness,
                          onChange: (checked) => store.entity.stageDeviceSetting("screensaver_brightness", checked ? 0 : 20, "cfg-screensaver_auto_brightness"),
                        })}
                        ${!ssAutoBrightness
                          ? renderRangeRow({
                              id: "cfg-screensaver_brightness",
                              label: store.tPrefLabel("screensaver_brightness"),
                              disabled: !canWrite,
                              value: ssBrightVal,
                              min: 1,
                              max: 100,
                              step: 1,
                              unit: "%",
                              is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
                              hass: store.hass,
                              onCommit: (val) => store.entity.stageDeviceSetting("screensaver_brightness", val, "cfg-screensaver_brightness"),
                            })
                          : nothing}`
                    : nothing}
                </div>

                ${ssIsPhotoFrame
                  ? html`<div id="screensaver-photo-frame-section" class="stack">
                      ${renderPoolPreviewBox({
                        thumbs: ssPreviewThumbs,
                        shapeClass,
                        title: store.t("dev_display.screensaver_pool_label"),
                        meta: (ssPreview?.total_count ?? 0) > 0 ? ssSummary.meta : store.t("dev_display.screensaver_pool_empty"),
                        actions: html`<button type="button" id="btn-choose-ss-photos" ?disabled=${!canWrite} @click=${() => store.entity.openPhotoPickerModal("screensaver")} class="btn btn-secondary btn-compact">${store.t("dev_display.screensaver_choose_photos")}</button>`,
                      })}
                      <div class="settings-list">
                        ${renderRotationSelectRow({
                          store,
                          controlId: "cfg-screensaver_cycle_minutes",
                          label: store.tPrefLabel("screensaver_cycle_minutes"),
                          value: ssCycle,
                          values: SCREENSAVER_ROTATION_VALUES,
                          disabled: !canWrite,
                          onChange: (mins) => void store.entity.setScreensaverRotation(mins),
                        })}
                        ${renderSwitchRow({
                          id: "cfg-screensaver_shuffle",
                          label: store.tPrefLabel("screensaver_shuffle"),
                          description: store.t("dev_display.screensaver_shuffle_desc"),
                          disabled: !canWrite,
                          checked: Boolean(cfg.screensaver_shuffle),
                          onChange: (checked) => void store.entity.setScreensaverRotation(ssCycle, checked),
                        })}
                        ${renderBoundSettingRow(store, "screensaver_photo_clock", {
                          description: ssPhotoClockPref ? undefined : store.t("dev_display.screensaver_photo_clock_desc"),
                          binding: { kind: "device", pref: ssPhotoClockPref },
                        })}
                      </div>
                    </div>`
                  : nothing}

                ${ssIsCameraView
                  ? html`<div id="screensaver-camera-view-section" class="stack">
                      ${visibleCameras.length === 0
                        ? html`<div id="screensaver-camera-empty-hint" class="alert">
                            <div class="alert-body"><span>${store.t("dev_display.screensaver_camera_empty")}</span></div>
                            <button type="button" id="btn-ss-configure-cameras" @click=${() => store.openSystemSection("shared_entities", "card-cameras-doorbell")} class="btn btn-secondary btn-compact">${store.t("dev_display.screensaver_camera_configure")}</button>
                          </div>`
                        : nothing}
                      <div class="settings-list">
                        ${renderBoundSettingRow(store, "screensaver_camera_layout", {
                          binding: {
                            kind: "device",
                            optionLabel: (opt) =>
                              store.t(opt === "single" ? "dev_display.screensaver_camera_layout_single" : "dev_display.screensaver_camera_layout_grid"),
                          },
                        })}
                        ${ssCamLayoutVal === "single" && visibleCameras.length > 0
                          ? renderSelectRow({
                              id: "cfg-screensaver_camera_entity",
                              label: store.t("dev_display.screensaver_camera_single_label"),
                              description: store.t("dev_display.screensaver_camera_single_desc"),
                              disabled: !canWrite,
                              value: ssSingleCamVal,
                              rawOptions: [
                                { value: "", label: store.t("dev_display.screensaver_camera_single_auto") },
                                ...visibleCameras.map((id) => ({ value: id, label: camDisplayLabel(id) })),
                              ],
                              onChange: (val) => store.entity.stageDeviceSetting("screensaver_camera_entity", val, "cfg-screensaver_camera_entity"),
                            })
                          : nothing}
                        ${ssCamLayoutVal === "grid" && visibleCameras.length > 1
                          ? html`${renderSelectRow({
                                id: "cfg-screensaver_camera_grid_mode",
                                label: store.t("dev_display.screensaver_camera_grid_label"),
                                disabled: !canWrite,
                                value: ssGridCustomMode ? "custom" : "auto",
                                rawOptions: [
                                  { value: "auto", label: store.t("dev_display.screensaver_camera_grid_auto") },
                                  { value: "custom", label: store.t("dev_display.screensaver_camera_grid_custom") },
                                ],
                                onChange: (mode) =>
                                  store.entity.stageDeviceSetting(
                                    "screensaver_camera_grid_entities",
                                    mode === "custom" ? visibleCameras.slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max) : [],
                                    "cfg-screensaver_camera_grid_mode",
                                  ),
                              })}
                              ${ssGridCustomMode
                                ? ([
                                    "dev_display.screensaver_camera_slot_0",
                                    "dev_display.screensaver_camera_slot_1",
                                    "dev_display.screensaver_camera_slot_2",
                                    "dev_display.screensaver_camera_slot_3",
                                  ] as const)
                                    .slice(0, Math.min(PROTOCOL_LIMITS.screensaver_camera_grid_max, visibleCameras.length))
                                    .map((slotKey, slotIdx) => {
                                      const slotVal = ssGridCamsRaw[slotIdx] || "";
                                      const otherPicks = new Set(ssGridCamsRaw.filter((_, i) => i !== slotIdx));
                                      const ctrlId = `cfg-screensaver_camera_grid_${slotIdx}`;
                                      return renderSelectRow({
                                        id: ctrlId,
                                        label: store.t(slotKey),
                                        disabled: !canWrite,
                                        value: slotVal,
                                        rawOptions: [
                                          ...(slotIdx > 0 ? [{ value: "", label: store.t("dev_display.screensaver_camera_slot_empty") }] : []),
                                          ...visibleCameras.map((id) => ({ value: id, label: camDisplayLabel(id), disabled: otherPicks.has(id) })),
                                        ],
                                        onChange: (picked) => {
                                          const nextSlots = [...ssGridCamsRaw];
                                          while (nextSlots.length <= slotIdx) nextSlots.push("");
                                          nextSlots[slotIdx] = picked;
                                          const cleaned = nextSlots.filter((id, i, arr) => id && visibleCameras.includes(id) && arr.indexOf(id) === i);
                                          store.entity.stageDeviceSetting(
                                            "screensaver_camera_grid_entities",
                                            cleaned.slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max),
                                            ctrlId,
                                          );
                                        },
                                      });
                                    })
                                : nothing}`
                          : nothing}
                        ${renderBoundSettingRow(store, "screensaver_camera_clock", {
                          description: store.t("dev_display.screensaver_camera_clock_desc"),
                          binding: { kind: "device" },
                        })}
                      </div>
                      ${!canViewCamera
                        ? html`<div role="status" class="alert alert-info">
                            <div class="alert-body">
                              <strong>${store.t("privacy.shield_title")}</strong>
                              <span>${store.t("privacy.shield_camera_desc")}</span>
                            </div>
                          </div>`
                        : nothing}
                    </div>`
                  : nothing}

                ${!ssNever && (!ssIsCameraView || canViewCamera)
                  ? html`<div class="settings-list">
                      ${renderSettingsRow({
                        id: "row-screensaver-preview",
                        label: ssActive ? store.t("dev_overview.qa_exit_screensaver") : store.t("dev_display.screensaver_preview_label"),
                        description: ssActive ? store.t("dev_display.screensaver_exit_desc") : undefined,
                        control: html`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${isOffline || !canOperate}
                          @click=${() => {
                            const actionCmd = ssActive ? "deactivate_screensaver" : "activate_screensaver";
                            const actionLabel = ssActive ? store.t("dev_overview.qa_exit_screensaver") : store.t("dev_overview.qa_activate_screensaver");
                            void store.entity.runDeviceAction(actionCmd, store.t("sync.triggered_action", { label: actionLabel }));
                          }}
                          class="btn btn-secondary btn-compact"
                        >
                          ${ssActive ? store.t("dev_display.exit_screensaver_btn") : store.t("dev_display.preview_btn")}
                        </button>`,
                      })}
                    </div>`
                  : nothing}`,
            })
          : nothing}

        ${voiceVisualPref
          ? renderCard({
              heading: html`<h2 class="card-title">${store.t("dev_display.card_voice_assistant")}</h2>`,
              headerActions: groupHint(vaGroup),
              contentClass: "settings-list",
              body: renderBoundSettingRow(store, "va_visual_profile", {
                description: store.t("dev_display.voice_visual_profile_desc"),
                binding: { kind: "device", pref: voiceVisualPref },
              }),
            })
          : nothing}

        ${visibleBrightnessPrefs.length
          ? renderCard({
              id: "card-brightness",
              heading: html`<h2 class="card-title">${store.t("card.brightness")}</h2>`,
              subtitle: bedtimeActive ? store.t("dev_display.bedtime_brightness_override_note") : ambientBrightnessSubtitle,
              headerActions:
                autoBrtAmbient || showBedtimeLink
                  ? html`${showBedtimeLink
                      ? html`<button type="button" id="btn-brightness-bedtime-mode" class="btn btn-secondary btn-compact" @click=${() => store.openDeviceSection("power", "card-bedtime-mode")}>${store.t("dev_display.configure_bedtime_mode")}</button>`
                      : nothing}
                    ${autoBrtAmbient
                      ? html`<button
                          type="button"
                          id="btn-configure-ambient-light"
                          class="btn btn-secondary btn-compact"
                          @click=${() => {
                            if (activeAreaId) store.openFusionAreas.add(activeAreaId);
                            store.openSystemSection("area_tracking", activeAreaId ? `area-box-${activeAreaId}` : "card-area-presence");
                          }}
                        >
                          ${store.t("dev_display.configure_ambient_light")}
                        </button>`
                      : nothing}`
                  : nothing,
              contentClass: "settings-list",
              body: visibleBrightnessPrefs.map((p) => {
                const label =
                  autoBrtAmbient && p.key === "day_brightness"
                    ? store.t("dev_display.bright_brightness_label")
                    : autoBrtAmbient && p.key === "night_brightness"
                      ? store.t("dev_display.dark_brightness_label")
                      : undefined;
                const description =
                  p.key === "auto_brightness_mode"
                    ? store.t(
                        autoBrtAmbient
                          ? "dev_display.auto_brightness_ambient_desc"
                          : autoBrtTimeSchedule
                            ? "dev_display.auto_brightness_schedule_desc"
                            : autoBrtOff
                              ? "dev_display.auto_brightness_disabled_desc"
                              : "dev_display.auto_brightness_sun_desc",
                      )
                    : autoBrtAmbient && p.key === "day_brightness"
                      ? hasActiveAreaLuxBounds
                        ? store.t("dev_display.bright_brightness_area_desc", {
                            lux: formatAmbientLuxValue(Number(activeAreaRow!.illuminance_bright_lux ?? 40), store.hass),
                            unit: activeAreaLuxUnit,
                            area: activeAreaName,
                          })
                        : store.t("dev_display.bright_brightness_desc")
                      : autoBrtAmbient && p.key === "night_brightness"
                        ? hasActiveAreaLuxBounds
                          ? store.t("dev_display.dark_brightness_area_desc", {
                              lux: formatAmbientLuxValue(Number(activeAreaRow!.illuminance_dark_lux ?? 0.5), store.hass),
                              unit: activeAreaLuxUnit,
                              area: activeAreaName,
                            })
                          : store.t("dev_display.dark_brightness_desc")
                        : undefined;
                return renderBoundSettingRow(store, p.key, {
                  label,
                  description,
                  binding: { kind: "device", pref: p },
                });
              }),
            })
          : nothing}
      </div>

      <div class="column">
        ${renderCard({
          heading: html`<h2 class="card-title">${store.t("card.colors")}</h2>`,
          headerActions: groupHint(displayGroup),
          contentClass: "settings-list",
          body: html`${accentColorPref ? renderBoundSettingRow(store, "accent_color", { binding: { kind: "device", pref: accentColorPref } }) : nothing}
            ${renderSettingsRow({
              label: store.t("dev_display.custom_color_label"),
              forId: "dev-custom-color-select",
              description: store.t("dev_display.custom_color_desc"),
              control: html`<span class="swatch" style=${swatchStyle} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  ?disabled=${!canWrite}
                  .value=${live(curHex)}
                  @change=${(ev: Event) => {
                    const val = (ev.currentTarget as HTMLSelectElement).value;
                    if (isValidHexColor(val)) store.entity.applyDeviceCustomColor(val, true);
                  }}
                >
                  ${!customColors.some((p) => p.hex.toUpperCase() === curHex)
                    ? html`<option value=${curHex} .selected=${live(true)}>${store.t("dev_display.current_color_option", { hex: curHex })}</option>`
                    : nothing}
                  ${customColors.map((p) => {
                    const h = p.hex.toUpperCase();
                    return html`<option value=${h} .selected=${live(h === curHex)}>${p.name || h} (${h})</option>`;
                  })}
                </select>
                <button type="button" ?disabled=${!canWrite} @click=${() => store.tools.openColorWheelModal("device")} class="btn btn-secondary btn-compact">${store.t("dev_display.add_color_btn")}</button>`,
            })}
            ${glassStyleSupported
              ? renderBoundSettingRow(store, "glass_style", {
                  description: store.t("dev_display.glass_style_desc"),
                  binding: { kind: "device", caps },
                })
              : nothing}`,
        })}

        ${renderCard({
          id: "card-device-wallpapers",
          heading: html`<h2 class="card-title">${store.t("card.wallpapers")}</h2>`,
          subtitle: store.t("dev_display.wallpapers_subtitle"),
          headerActions: html`${groupHint(displayGroup)}
            <button type="button" id="btn-manage-photo-library" @click=${() => store.openSystemSection("photos")} class="btn btn-text btn-compact">${store.t("dev_display.manage_photo_library")}</button>`,
          contentClass: "stack",
          body: html`${renderPoolPreviewBox({
              id: "wp-status-row",
              thumbs: wpPreviewThumbs,
              shapeClass,
              title: wpSummary.title,
              meta: wpSummary.meta,
              actions: html`<button type="button" id="btn-choose-wallpaper" ?disabled=${!canWrite} @click=${() => store.entity.openPhotoPickerModal("wallpaper")} class="btn btn-primary btn-compact">${store.t("dev_display.choose_wallpaper")}</button>
                ${wpIsActive
                  ? html`<button type="button" id="btn-turn-off-wp" ?disabled=${!canWrite} @click=${() => void store.entity.setDevicePhotoPool({ target: "wallpaper", mode: "off", cycleMinutes: 0 }, store.t("dev_display.turn_off_wallpaper"))} class="btn btn-secondary btn-compact">${store.t("dev_display.turn_off_wallpaper")}</button>`
                  : nothing}`,
            })}
            ${wpMode === "collection" || wpMode === "custom" || wpCycle > 0
              ? html`<div class="settings-list">
                  ${renderRotationSelectRow({
                    store,
                    rowId: "wp-rotation-row",
                    controlId: "cfg-wallpaper_cycle_minutes",
                    label: store.t("dev_display.rotation_interval_label"),
                    value: wpCycle,
                    values: WALLPAPER_ROTATION_VALUES,
                    disabled: !canWrite,
                    onChange: (mins) => void store.entity.setWallpaperRotation(mins),
                  })}
                </div>`
              : nothing}
            <div class="settings-list">
              ${renderBoundSettingRow(store, "wallpaper_scrim", {
                rowId: "wp-scrim-row",
                description: store.t("dev_display.wallpaper_scrim_desc"),
                binding: { kind: "device" },
              })}
            </div>
            ${wpOverrideNote
              ? html`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body"><span>${wpOverrideNote}</span></div>
                  <button type="button" id="btn-wp-open-interface" @click=${() => store.openDeviceSection("interface", "card-home-screen")} class="btn btn-text btn-compact">${store.t("dev_display.open_interface")}</button>
                </div>`
              : nothing}`,
        })}
      </div>
    </div>
  </section>`;
}
