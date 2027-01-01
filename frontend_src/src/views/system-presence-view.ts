/**
 * System BLE & Area presence view (`area_tracking`, `D-044` / `D-045` / `D-046` / `D-058` / `D-064`).
 */

import { guard } from "lit/directives/guard.js";
import { renderCard, renderRangeRow, renderSettingsRow } from "../components/controls.js";
import { StudioIslandElement } from "../components/islands/studio-island-base.js";
import { STUDIO_LIMITS } from "../constants.js";
import { focusSafe, html, live, nothing, repeat, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import { CARD_STYLES } from "../styles/cards.js";
import { CONTROL_STYLES } from "../styles/controls.js";
import { DATA_STYLES } from "../styles/data.js";
import { EAGER_DATA_AND_DIALOG_CHROME_STYLES } from "../styles/eager-styles.js";
import { ISLAND_BASE_STYLES } from "../styles/island-base.js";
import { LAYOUT_STYLES } from "../styles/layout.js";
import { FORCED_COLORS_STYLES } from "../styles/tokens.js";
import type {
  AreaPresenceRow,
  BleAreaSignatureSummary,
  SystemDeviceEntry,
} from "../types.js";
import {
  compareLocaleText,
  computeAmbientMidpointLux,
  fmtAgo,
  fmtDateTime,
  fmtDistance,
  fmtNumber,
  fmtPercent,
  formatAmbientLuxValue,
  rssiToPercent,
} from "../utils/format.js";

const METERS_TO_FEET = 3.28084;

export interface BleCalibrationQuietNotice {
  message: string;
  isWarning: boolean;
}

export function resolveBleCalibrationQuietNotice(
  store: StudioStore,
  dev: SystemDeviceEntry | undefined,
  bleProxyCount: number,
): BleCalibrationQuietNotice {
  const device = dev?.title || store.t("presence_sys.this_device");
  const warn = (message: string): BleCalibrationQuietNotice => ({ message, isWarning: true });
  if (!store.bleLiveStreamActive) return { message: store.t("presence_sys.quiet_stream_paused", { device }), isWarning: false };
  if (bleProxyCount <= 0) return warn(store.t("presence_sys.quiet_no_proxies"));
  if (dev?.kind === "ble_tag") {
    const txState = String(dev.ble_transmitter_state || "").trim();
    if (txState && txState.toLowerCase() !== "transmitting") return warn(store.t("presence_sys.quiet_companion_off", { device, state: txState }));
    if (dev.ble_transmitter_low_power) return warn(store.t("presence_sys.quiet_companion_low_power", { device }));
    return warn(store.t(dev.ble_category === "phone" ? "presence_sys.quiet_phone_general" : "presence_sys.quiet_tag_general", { device }));
  }
  if (dev && dev.is_online === false) {
    return warn(store.t(dev.status_label === "Sleeping" ? "presence_sys.quiet_sleeping" : "presence_sys.quiet_offline", { device }));
  }
  const rawMode = String(dev?.ble_beacon_mode || "").trim();
  const isBatteryRoaming = Boolean(dev?.has_battery && dev.is_roaming);
  const isPluggedIn = Boolean(dev && (dev.is_usb_connected || dev.is_charging));
  if (isPluggedIn && isBatteryRoaming && rawMode !== "always") {
    return warn(store.t("presence_sys.quiet_plugged_in", { device, mode: store.tPrefOption("ble_beacon_mode", rawMode || "handheld_only") }));
  }
  if (!isPluggedIn && isBatteryRoaming && dev?.display_power_state === 2 && (rawMode === "handheld_only" || rawMode === "handheld_screen_off")) {
    return warn(
      store.t(rawMode === "handheld_only" ? "presence_sys.quiet_screen_off_handheld" : "presence_sys.quiet_screen_off_burst", {
        device,
        mode: store.tPrefOption("ble_beacon_mode", rawMode),
      }),
    );
  }
  return warn(store.t(isBatteryRoaming && rawMode !== "always" ? "presence_sys.quiet_roaming_general" : "presence_sys.quiet_always_on_general", { device }));
}

interface GroupedSensorOption {
  entity_id: string;
  name: string;
  available?: boolean | undefined;
  area_name?: string | undefined;
  reading?: string | undefined;
}

function renderGroupedAreaSensorSelect(
  store: StudioStore,
  opts: {
    id?: string | undefined;
    descId: string;
    label: string;
    description: string;
    ariaLabel: string;
    currentVal: string;
    autoLabel: string;
    disabledOptionLabel: string;
    averageLabel?: string | undefined;
    areaChoices: readonly GroupedSensorOption[];
    systemChoices: readonly GroupedSensorOption[];
    onChange: (val: string) => void;
  },
): TemplateResult {
  const areaIds = new Set(opts.areaChoices.map((s) => s.entity_id));
  const otherChoices = opts.systemChoices.filter((s) => s.entity_id && !areaIds.has(s.entity_id));
  const allDisplayed = [...opts.areaChoices, ...otherChoices];
  const nameCounts = new Map<string, number>();
  for (const s of allDisplayed) {
    const n = String(s.name || "").trim();
    if (n) nameCounts.set(n, (nameCounts.get(n) || 0) + 1);
  }
  const fmtOpt = (s: GroupedSensorOption, withArea: boolean): string => {
    const baseName = String(s.name || s.entity_id);
    const prefix = withArea && s.area_name ? `${s.area_name} — ` : "";
    const dup = (nameCounts.get(baseName.trim()) || 0) > 1 ? ` (${s.entity_id})` : "";
    const reading = s.available === false
      ? ` (${store.t("presence_sys.ambient_sensor_unavailable")})`
      : s.reading ? ` (${s.reading})` : "";
    return `${prefix}${baseName}${dup}${reading}`;
  };
  const cur = opts.currentVal;
  const isMissingCustom =
    cur !== "auto" && cur !== "average" && cur !== "disabled" && !allDisplayed.some((s) => s.entity_id === cur);

  return renderSettingsRow({
    descId: opts.descId,
    label: opts.label,
    description: opts.description,
    control: html`<select
      id=${opts.id || nothing}
      aria-label=${opts.ariaLabel}
      .value=${live(cur)}
      @change=${(ev: Event) => opts.onChange((ev.currentTarget as HTMLSelectElement).value)}
    >
      <option value="auto" .selected=${live(cur === "auto")}>${opts.autoLabel}</option>
      ${opts.averageLabel ? html`<option value="average" .selected=${live(cur === "average")}>${opts.averageLabel}</option>` : nothing}
      ${opts.areaChoices.length > 0
        ? html`<optgroup label=${store.t("presence_sys.ambient_group_area")}>
            ${opts.areaChoices.map((s) => html`<option value=${s.entity_id} .selected=${live(cur === s.entity_id)}>${fmtOpt(s, false)}</option>`)}
          </optgroup>`
        : nothing}
      ${otherChoices.length > 0
        ? html`<optgroup label=${store.t("presence_sys.ambient_group_other")}>
            ${otherChoices.map((s) => html`<option value=${s.entity_id} .selected=${live(cur === s.entity_id)}>${fmtOpt(s, true)}</option>`)}
          </optgroup>`
        : nothing}
      ${isMissingCustom
        ? html`<option value=${cur} .selected=${live(true)}>${store.t("common.missing_suffix", { id: cur })}</option>`
        : nothing}
      <option value="disabled" .selected=${live(cur === "disabled")}>${opts.disabledOptionLabel}</option>
    </select>`,
  });
}

function renderLuxBoundField(
  store: StudioStore,
  opts: {
    areaId: string;
    areaName: string;
    label: string;
    errKey: string;
    siblingErrKey: string;
    luxErrId: string;
    currentVal: number;
    min: number;
    max: number;
    violatesCrossBound: (v: number) => boolean;
    onSave: (v: number) => void;
  },
): TemplateResult {
  const err = store.fieldErrors[opts.errKey] || "";
  return html`<label class="lux-bound-field">
    <span>${opts.label}</span>
    <input
      type="number"
      class="lux-number-input"
      min=${String(opts.min)}
      max=${String(opts.max)}
      step="0.1"
      aria-label=${`${opts.label} (${opts.areaName})`}
      aria-invalid=${err ? "true" : nothing}
      aria-describedby=${err ? opts.luxErrId : nothing}
      .value=${focusSafe(String(opts.currentVal))}
      @input=${() => { if (store.fieldErrors[opts.errKey]) store.clearFieldError(opts.errKey); }}
      @change=${(ev: Event) => {
        const el = ev.currentTarget as HTMLInputElement;
        const v = Number(el.value);
        if (!Number.isFinite(v) || v < opts.min || v > opts.max) {
          el.value = String(opts.currentVal);
          store.setFieldError(opts.errKey, store.t("presence_sys.lux_bounds_error"));
          return;
        }
        if (opts.violatesCrossBound(v)) {
          el.value = String(opts.currentVal);
          store.setFieldError(opts.errKey, store.t("presence_sys.lux_bounds_error"));
          store.showToast(store.t("presence_sys.lux_bounds_error"), true);
          return;
        }
        store.clearFieldError(opts.errKey);
        store.clearFieldError(opts.siblingErrKey);
        opts.onSave(v);
      }}
    />
  </label>`;
}

export function renderSystemPresenceView(store: StudioStore): TemplateResult {
  const data = store.state;
  const sysCfg = data?.system_config;
  const unitLength = String(store.hass?.config?.unit_system?.length || "").toLowerCase();
  const isImperial = unitLength === "mi" || unitLength === "ft";
  const presenceRows = data?.live?.area_presence_grid || [];
  const signatures = data?.ble_area_signatures || [];
  const bleDevs = (data?.system_devices || []).filter((d) => d.ble_tracked || d.kind === "ble_tag");
  const activeSurveyDev = store.groups.getActiveSurveyDevice() || bleDevs[0];
  const surveyRows = activeSurveyDev?.ble_survey_rows || [];
  const packetsSeen = activeSurveyDev?.ble_packets_seen ?? 0;

  const sigByArea = new Map<string, BleAreaSignatureSummary>(
    signatures.filter((s) => s.area_id).map((s) => [s.area_id, s]),
  );
  const areaChoices = signatures.length
    ? signatures.map((s) => ({ area_id: s.area_id, area_name: s.area_name }))
    : (data?.catalog?.areas || []).map((a) => ({ area_id: a.id, area_name: a.name }));
  const targetAreaId =
    store.bleCalibrateAreaId && areaChoices.some((a) => a.area_id === store.bleCalibrateAreaId)
      ? store.bleCalibrateAreaId
      : areaChoices[0]?.area_id || "";
  const selectedSig = sigByArea.get(targetAreaId);
  const selectedAreaName =
    selectedSig?.area_name || areaChoices.find((a) => a.area_id === targetAreaId)?.area_name || store.t("presence_sys.this_area");
  const selectedSpots = selectedSig?.spot_count ?? (selectedSig?.has_signature ? 1 : 0);
  const selectedMaxSpots = selectedSig?.max_spots ?? STUDIO_LIMITS.ble_signature_spots_max;
  const calibrateDescription = !areaChoices.length
    ? store.t("presence_sys.cal_desc_no_areas")
    : selectedSig?.has_signature
      ? store.t("presence_sys.cal_desc_add_spot", {
          spots: fmtNumber(selectedSpots, store.hass, 0),
          max: fmtNumber(selectedMaxSpots, store.hass, 0),
          count: fmtNumber(selectedSig.scanner_count, store.hass, 0),
          area: selectedAreaName,
        })
      : selectedSig && !selectedSig.has_ble_proxy
        ? store.t("presence_sys.cal_desc_proxyless", { area: selectedAreaName })
        : store.t("presence_sys.cal_desc_new", { area: selectedAreaName });

  const hasFreshSignal = surveyRows.some(
    (r) => Boolean(r.is_fresh) && r.effective_rssi !== null && r.effective_rssi !== undefined,
  );
  const hasAnyUnsignedPresenceRow = presenceRows.some((row) => !sigByArea.has(row.area_id));
  const surveyAreaSetKey = hasAnyUnsignedPresenceRow
    ? Array.from(new Set(surveyRows.map((sr) => sr.area_id).filter(Boolean))).sort().join(",")
    : "";
  const calibratingKey = store.groups.calibratingAllIlluminance
    ? "*"
    : store.groups.calibratingIlluminanceAreas.size > 0
      ? Array.from(store.groups.calibratingIlluminanceAreas).sort().join(",")
      : "";
  const openFusionKey = store.openFusionAreas.size > 0 ? Array.from(store.openFusionAreas).sort().join(",") : "";
  const areaHandoffKey = store.handoffTargetIds.size > 0 ? Array.from(store.handoffTargetIds).sort().join(",") : "";
  const luxErrorKey = Object.entries(store.fieldErrors)
    .filter(([k]) => k.startsWith("lux-"))
    .map(([k, v]) => `${k}=${v}`)
    .sort()
    .join("|");
  const localeKey = `${unitLength}|${store.hass?.locale?.language || ""}|${store.hass?.locale?.number_format || ""}|${store.hass?.locale?.date_format || ""}|${store.hass?.locale?.time_format || ""}|${store.hass?.config?.time_zone || ""}`;

  const renderAreaPresenceCard = (): TemplateResult => {
    const fusionModeOptions = [
      { val: "weighted", label: store.t("presence_sys.mode_weighted") },
      { val: "any_or", label: store.t("presence_sys.mode_any_or") },
      { val: "ble_only", label: store.t("presence_sys.mode_ble_only") },
      { val: "ble_and_sensor", label: store.t("presence_sys.mode_both") },
      { val: "sensor_only", label: store.t("presence_sys.mode_sensor_only") },
    ];
    const bleSystemActive =
      bleDevs.length > 0 || Number(data?.ble_proxy_count ?? 0) > 0 || signatures.some((s) => s.has_ble_proxy || s.has_signature);
    const toLuxOpt = (s: { entity_id: string; name: string; available?: boolean; area_name?: string; lux_display?: string; unit?: string }): GroupedSensorOption => ({
      entity_id: s.entity_id,
      name: s.name,
      available: s.available,
      area_name: s.area_name,
      reading: s.lux_display ? `${s.lux_display} ${s.unit || "lx"}` : undefined,
    });
    const toClimateOpt = (s: { entity_id: string; name: string; available?: boolean; area_name?: string; value_display?: string }): GroupedSensorOption => ({
      entity_id: s.entity_id,
      name: s.name,
      available: s.available,
      area_name: s.area_name,
      reading: s.value_display,
    });
    const systemLuxSensors = (data?.catalog?.illuminance_sensors || []).map(toLuxOpt);
    const systemTempSensors = (data?.catalog?.temperature_sensors || []).map(toClimateOpt);
    const systemHumSensors = (data?.catalog?.humidity_sensors || []).map(toClimateOpt);

    const rowByArea = new Map<string, AreaPresenceRow>(
      presenceRows.filter((r) => r.area_id).map((r) => [r.area_id, r]),
    );
    interface AreaPresenceEntry {
      areaId: string;
      areaName: string;
      row?: AreaPresenceRow | undefined;
      sig?: BleAreaSignatureSummary | undefined;
    }
    const activeAreas: AreaPresenceEntry[] = presenceRows.map((row) => ({
      areaId: row.area_id,
      areaName: row.area_name,
      row,
      sig: sigByArea.get(row.area_id),
    }));
    const otherAreas: AreaPresenceEntry[] = [];
    for (const sig of signatures) {
      if (!rowByArea.has(sig.area_id)) {
        (sig.has_ble_proxy || sig.has_signature ? activeAreas : otherAreas).push({
          areaId: sig.area_id,
          areaName: sig.area_name,
          sig,
        });
      }
    }
    activeAreas.sort((a, b) => compareLocaleText(a.areaName, b.areaName, store.hass));
    otherAreas.sort((a, b) => compareLocaleText(a.areaName, b.areaName, store.hass));
    const hasAnyLuxSensor = activeAreas.some(({ row }) => {
      const luxEnt = String(row?.illuminance_entity || "auto");
      return luxEnt !== "disabled" && ((row?.illuminance_sensor_choices?.length || 0) > 0 || luxEnt !== "auto");
    });
    const surveyAreaIds = hasAnyUnsignedPresenceRow ? new Set(surveyRows.map((sr) => sr.area_id).filter(Boolean)) : null;

    const renderAreaBox = ({ areaId, areaName, row, sig }: AreaPresenceEntry): TemplateResult => {
      const isOcc = Boolean(row?.is_occupied);
      const confStr = row?.confidence_pct !== null && row?.confidence_pct !== undefined && Number.isFinite(Number(row.confidence_pct))
        ? fmtPercent(Number(row.confidence_pct), store.hass)
        : store.t("common.unknown");
      const floorLabel = String(row?.floor_name || row?.floor_id || sig?.floor_id || "").trim();
      const hasBleProxy = row?.has_ble_proxy !== undefined
        ? Boolean(row.has_ble_proxy)
        : sig
          ? Boolean(sig.has_ble_proxy)
          : Boolean((row?.winning_rssi !== null && row?.winning_rssi !== undefined) || surveyAreaIds?.has(areaId));
      const hasPresenceCapability =
        hasBleProxy || Boolean(sig?.has_signature) || (row?.available_sensors?.length || 0) > 0 || (row?.fusion_sensors?.length || 0) > 0 || isOcc;
      const hasAreaLux =
        (row?.illuminance_sensor_choices?.length || 0) > 0 ||
        Boolean(row?.illuminance_entity && row.illuminance_entity !== "auto" && row.illuminance_entity !== "disabled");

      const parts: string[] = [];
      if (!hasPresenceCapability && hasAreaLux) {
        parts.push(store.t("presence_sys.ambient_light_only_meta"));
        if (row?.illuminance_resolved_name) parts.push(row.illuminance_resolved_name);
      } else {
        const occList = row?.occupant_names || [];
        parts.push(occList.length ? occList.join(", ") : store.t(isOcc ? "presence_sys.occupied_sensor" : "presence_sys.empty"));
        if (row?.winning_rssi !== null && row?.winning_rssi !== undefined) {
          const distance = row.closest_distance_m !== null && row.closest_distance_m !== undefined ? ` (~${fmtDistance(row.closest_distance_m, store.hass)})` : "";
          parts.push(store.t("presence_sys.ble_dbm", { rssi: fmtNumber(row.winning_rssi, store.hass, 0), distance }));
        }
        if (row?.match_method === "signature") parts.push(store.t("presence_sys.signature_match"));
        if (row?.active_sensors?.length) {
          parts.push(row.active_sensors.length === 1 ? store.t("presence_sys.active_sensors_one") : store.t("presence_sys.active_sensors_many", { count: row.active_sensors.length }));
        } else if (row?.available_sensors?.length) {
          parts.push(row.available_sensors.length === 1 ? store.t("presence_sys.clear_sensors_one") : store.t("presence_sys.clear_sensors_many", { count: row.available_sensors.length }));
        }
        if (row?.unavailable_sensors?.length) {
          parts.push(row.unavailable_sensors.length === 1 ? store.t("presence_sys.unavailable_sensors_one") : store.t("presence_sys.unavailable_sensors_many", { count: row.unavailable_sensors.length }));
        }
        if (sig?.has_signature && sig.captured_at) {
          parts.push(store.t("presence_sys.calibrated_meta", { when: fmtDateTime(sig.captured_at, store.hass), samples: fmtNumber(sig.sample_count, store.hass, 0) }));
        } else if (bleDevs.length > 0 && !hasBleProxy && !sig?.has_signature) {
          parts.push(store.t("presence_sys.calibrate_hint"));
        }
      }

      const curMode = row?.fusion_mode || "weighted";
      const luxDisplay = String(row?.illuminance_lux_display || "");
      const luxUnit = String(row?.illuminance_unit || "lx");
      const luxAmbPct = row?.illuminance_ambient_pct !== null && row?.illuminance_ambient_pct !== undefined ? Number(row.illuminance_ambient_pct) : null;
      const areaBoxId = `area-box-${areaId}`;
      const isFusionOpen = store.openFusionAreas.has(areaId);
      const showPresenceMode = hasPresenceCapability || bleSystemActive;
      const showBleModeWarning = !hasBleProxy && !sig?.has_signature && (curMode === "ble_only" || curMode === "ble_and_sensor");
      const luxEntityOuter = String(row?.illuminance_entity || "auto");
      const tempEntityOuter = String(row?.climate_temperature_entity || "auto");
      const humEntityOuter = String(row?.climate_humidity_entity || "auto");
      const climateChipText = [String(row?.climate_temperature_display || ""), String(row?.climate_humidity_display || "")].filter(Boolean).join(" · ");

      const hasLuxDrawerControls = (row?.illuminance_sensor_choices?.length || 0) > 0 || luxEntityOuter !== "auto" || systemLuxSensors.length > 0;
      const hasClimateDrawerControls =
        (row?.climate_temperature_choices?.length || 0) > 0 ||
        (row?.climate_humidity_choices?.length || 0) > 0 ||
        tempEntityOuter !== "auto" ||
        humEntityOuter !== "auto" ||
        systemTempSensors.length > 0 ||
        systemHumSensors.length > 0;
      const hasPresenceDrawerControls = showPresenceMode || (!hasLuxDrawerControls && !hasClimateDrawerControls);
      const drawerSummaryText = store.t(
        hasPresenceDrawerControls && hasLuxDrawerControls && hasClimateDrawerControls
          ? "presence_sys.area_sensors_drawer"
          : hasPresenceDrawerControls && hasLuxDrawerControls
            ? "presence_sys.occupancy_and_ambient_drawer"
            : hasLuxDrawerControls
              ? "presence_sys.ambient_only_drawer"
              : hasClimateDrawerControls && !hasPresenceDrawerControls
                ? "presence_sys.climate_only_drawer"
                : "presence_sys.sensor_threshold_drawer",
      );

      return html`<div id=${areaBoxId} class="area-presence-box${store.isHandoffTarget(areaBoxId) ? " handoff-active" : ""}">
        <div class="area-box-head">
          <h3 id=${`area-box-title-${areaId}`} class="area-box-title">${areaName}</h3>
          <div class="area-box-actions">
            ${sig?.has_signature
              ? html`<button type="button" ?disabled=${!store.can("presence.write")} aria-label=${store.t("presence_sys.clear_signature_aria", { area: areaName })} @click=${() => store.groups.requestClearBleAreaSignature(areaId, areaName)} class="btn btn-text btn-compact">${store.t("presence_sys.clear_signature")}</button>`
              : nothing}
            ${bleDevs.length > 0
              ? html`<button type="button" aria-describedby=${`area-box-title-${areaId}`} @click=${() => store.groups.selectBleCalibrateArea(areaId, true)} class="btn btn-secondary btn-compact">${store.t("presence_sys.calibrate")}</button>`
              : nothing}
          </div>
        </div>

        <div class="area-box-badges">
          ${showPresenceMode
            ? isOcc
              ? html`<span class="chip chip-success">${store.t("presence_sys.occupied_chip", { confidence: confStr })}</span>`
              : html`<span class="chip">${store.t("presence_sys.clear_chip")}</span>`
            : nothing}
          ${floorLabel ? html`<span class="chip">${floorLabel}</span>` : nothing}
          ${sig?.has_signature
            ? html`<span class="chip chip-primary">${(sig.spot_count ?? 1) > 1
                ? store.t("presence_sys.signature_spots_proxies", { spots: fmtNumber(sig.spot_count ?? 1, store.hass, 0), proxies: fmtNumber(sig.scanner_count, store.hass, 0) })
                : sig.scanner_count === 1
                  ? store.t("presence_sys.signature_proxies_one")
                  : store.t("presence_sys.signature_proxies_many", { count: fmtNumber(sig.scanner_count, store.hass, 0) })}</span>`
            : hasBleProxy
              ? html`<span class="chip">${store.t("sys_overview.ble_proxy")}</span>`
              : bleSystemActive
                ? html`<span class="chip chip-warning">${store.t("sys_overview.no_ble_proxy")}</span>`
                : nothing}
          ${luxDisplay && luxAmbPct !== null && Number.isFinite(luxAmbPct)
            ? html`<span class="chip">${store.t("presence_sys.lux_chip", { lux: luxDisplay, unit: luxUnit, level: fmtNumber(luxAmbPct, store.hass, 0) })}</span>`
            : nothing}
          ${climateChipText ? html`<span class="chip">${climateChipText}</span>` : nothing}
        </div>

        <div class="area-box-meta">${parts.join(" • ")}</div>

        ${showPresenceMode
          ? renderSettingsRow({
              label: store.t("presence_sys.presence_mode"),
              descId: showBleModeWarning ? `area-${areaId}-mode-desc` : undefined,
              description: showBleModeWarning ? store.t("presence_sys.sensor_only_mode_warning") : undefined,
              control: html`<select
                aria-label=${store.t("presence_sys.presence_mode_aria", { area: areaName })}
                ?disabled=${!store.can("presence.write")}
                .value=${live(curMode)}
                @change=${(ev: Event) => void store.groups.setAreaFusion(areaId, { mode: (ev.currentTarget as HTMLSelectElement).value })}
              >
                ${fusionModeOptions.map((m) => html`<option value=${m.val} .selected=${live(m.val === curMode)}>${m.label}</option>`)}
              </select>`,
            })
          : nothing}

        <details
          ?open=${isFusionOpen}
          @toggle=${(ev: Event) => {
            const isOpen = (ev.currentTarget as HTMLDetailsElement).open;
            if (store.openFusionAreas.has(areaId) !== isOpen) {
              if (isOpen) store.openFusionAreas.add(areaId);
              else store.openFusionAreas.delete(areaId);
              store.host.requestUpdate();
            }
          }}
          class="sub-collapsible"
        >
          <summary>${drawerSummaryText}</summary>
          ${!isFusionOpen
            ? nothing
            : (() => {
                const chosen = row?.fusion_sensors || [];
                const choices = row?.fusion_sensor_choices ?? [];
                const luxChoices = (row?.illuminance_sensor_choices || []).map(toLuxOpt);
                const luxResolvedName = String(row?.illuminance_resolved_name || row?.illuminance_resolved_entity || "");
                const luxDark = Number(row?.illuminance_dark_lux ?? 0.5);
                const luxBright = Number(row?.illuminance_bright_lux ?? 40);
                const isLuxCalibrated = Boolean(row?.illuminance_calibrated);
                const luxMid = computeAmbientMidpointLux(luxDark, luxBright);
                const luxCurveSummary = store.t("presence_sys.ambient_curve_summary", {
                  dark: formatAmbientLuxValue(luxDark, store.hass),
                  mid: formatAmbientLuxValue(luxMid, store.hass),
                  bright: formatAmbientLuxValue(luxBright, store.hass),
                  unit: luxUnit,
                });
                const visibleSubsections = Number(hasPresenceDrawerControls) + Number(hasLuxDrawerControls) + Number(hasClimateDrawerControls);
                const tempResolvedName = String(row?.climate_temperature_resolved_name || row?.climate_temperature_resolved_entity || "");
                const humResolvedName = String(row?.climate_humidity_resolved_name || row?.climate_humidity_resolved_entity || "");
                const darkErrKey = `lux-dark-${areaId}`;
                const brightErrKey = `lux-bright-${areaId}`;
                const luxBoundsErr = store.fieldErrors[darkErrKey] || store.fieldErrors[brightErrKey] || "";
                const luxErrId = `lux-err-${areaId}`;

                return html`<div class="card-content settings-list">
                  ${hasPresenceDrawerControls && visibleSubsections > 1 ? html`<h4 class="subsection-title">${store.t("presence_sys.subsection_occupancy")}</h4>` : nothing}
                  ${hasPresenceDrawerControls
                    ? html`${renderRangeRow({
                          id: `fusion-threshold-${areaId}`,
                          label: store.t("presence_sys.occupied_at"),
                          ariaLabel: store.t("presence_sys.occupied_at"),
                          description: store.t(curMode === "weighted" ? "presence_sys.occupied_at_weighted_desc" : "presence_sys.occupied_at_other_desc"),
                          value: Number(row?.fusion_threshold_pct ?? 50),
                          min: STUDIO_LIMITS.fusion_threshold_min_pct,
                          max: STUDIO_LIMITS.fusion_threshold_max_pct,
                          step: 5,
                          unit: "%",
                          disabled: curMode !== "weighted",
                          hass: store.hass,
                          onCommit: (nextVal) => void store.groups.setAreaFusion(areaId, { threshold_pct: nextVal }),
                        })}
                        ${renderSettingsRow({
                          descId: `area-${areaId}-sensors-desc`,
                          label: store.t("presence_sys.sensors_that_count"),
                          description: chosen.length
                            ? store.t("presence_sys.sensors_selected_desc", { selected: chosen.length, total: choices.length })
                            : store.t("presence_sys.sensors_all_desc"),
                          stacked: true,
                          control: choices.length
                            ? html`<div role="group" aria-label=${store.t("presence_sys.sensors_group_aria", { area: areaName })} class="pill-list">
                                ${choices.map((s) => {
                                  const on = chosen.includes(s.entity_id);
                                  const nextSensors = on ? chosen.filter((x) => x !== s.entity_id) : chosen.concat([s.entity_id]);
                                  return html`<span class="pill ${on ? "enabled" : ""}">
                                    <button type="button" aria-pressed=${String(on)} title=${s.entity_id} @click=${() => void store.groups.setAreaFusion(areaId, { sensors: nextSensors })} class="pill-toggle">${on ? "✓ " : ""}${s.name}</button>
                                  </span>`;
                                })}
                              </div>`
                            : html`<p class="empty-state">${store.t("presence_sys.no_area_sensors")}</p>`,
                        })}`
                    : nothing}

                  ${hasLuxDrawerControls && visibleSubsections > 1 ? html`<h4 class="subsection-title">${store.t("presence_sys.subsection_ambient_light")}</h4>` : nothing}
                  ${hasLuxDrawerControls
                    ? html`${renderGroupedAreaSensorSelect(store, {
                          descId: `area-${areaId}-lux-sensor-desc`,
                          label: store.t("presence_sys.ambient_sensor"),
                          description: store.t(
                            luxEntityOuter === "disabled"
                              ? "presence_sys.ambient_sensor_disabled_desc"
                              : luxEntityOuter === "average"
                                ? "presence_sys.ambient_sensor_average_desc"
                                : "presence_sys.ambient_sensor_desc",
                          ),
                          ariaLabel: store.t("presence_sys.ambient_sensor_aria", { area: areaName }),
                          currentVal: luxEntityOuter,
                          autoLabel: luxResolvedName && luxEntityOuter === "auto"
                            ? store.t("presence_sys.ambient_sensor_auto", { sensor: luxResolvedName })
                            : store.t("presence_sys.ambient_sensor_auto_none"),
                          averageLabel: luxChoices.length >= 2 || luxEntityOuter === "average"
                            ? store.t("presence_sys.ambient_sensor_average", { count: luxChoices.length })
                            : undefined,
                          disabledOptionLabel: store.t("presence_sys.ambient_sensor_disabled"),
                          areaChoices: luxChoices,
                          systemChoices: systemLuxSensors,
                          onChange: (entity_id) => void store.groups.setAreaIlluminance(areaId, { entity_id }),
                        })}
                        ${luxEntityOuter !== "disabled"
                          ? renderSettingsRow({
                              descId: `area-${areaId}-lux-cal-desc`,
                              label: store.t("presence_sys.ambient_range_label"),
                              labelHtml: html`<span class="row-label row-label-inline">
                                <span>${store.t("presence_sys.ambient_range_label")}</span>
                                <span class="chip ${isLuxCalibrated ? "chip-primary" : ""}">
                                  ${store.t(isLuxCalibrated ? "presence_sys.ambient_calibrated_chip" : "presence_sys.ambient_default_range_chip")}
                                </span>
                              </span>`,
                              description: `${luxCurveSummary} ${store.t(luxEntityOuter === "average" ? "presence_sys.ambient_calibration_average_desc" : "presence_sys.ambient_calibration_desc")}`,
                              stacked: true,
                              control: html`<div class="stack">
                                <div class="lux-bounds-row">
                                  ${renderLuxBoundField(store, {
                                    areaId,
                                    areaName,
                                    label: store.t("presence_sys.ambient_dark_lux", { unit: luxUnit }),
                                    errKey: darkErrKey,
                                    siblingErrKey: brightErrKey,
                                    luxErrId,
                                    currentVal: luxDark,
                                    min: STUDIO_LIMITS.illuminance_dark_lux_min,
                                    max: STUDIO_LIMITS.illuminance_dark_lux_max,
                                    violatesCrossBound: (v) => v >= luxBright,
                                    onSave: (dark_lux) => void store.groups.setAreaIlluminance(areaId, { dark_lux }),
                                  })}
                                  ${renderLuxBoundField(store, {
                                    areaId,
                                    areaName,
                                    label: store.t("presence_sys.ambient_bright_lux", { unit: luxUnit }),
                                    errKey: brightErrKey,
                                    siblingErrKey: darkErrKey,
                                    luxErrId,
                                    currentVal: luxBright,
                                    min: STUDIO_LIMITS.illuminance_bright_lux_min,
                                    max: STUDIO_LIMITS.illuminance_bright_lux_max,
                                    violatesCrossBound: (v) => v <= luxDark,
                                    onSave: (bright_lux) => void store.groups.setAreaIlluminance(areaId, { bright_lux }),
                                  })}
                                  <button type="button" ?disabled=${store.groups.isCalibratingIlluminance(areaId)} class="btn btn-secondary btn-compact" @click=${() => void store.groups.calibrateAreaIlluminance(areaId)}>
                                    ${store.t(store.groups.isCalibratingIlluminance(areaId) ? "presence_sys.calibrating_lux" : "presence_sys.calibrate_lux_btn")}
                                  </button>
                                </div>
                                ${luxBoundsErr ? html`<span id=${luxErrId} class="field-error-text">${luxBoundsErr}</span>` : nothing}
                              </div>`,
                            })
                          : nothing}`
                    : nothing}

                  ${hasClimateDrawerControls && visibleSubsections > 1 ? html`<h4 class="subsection-title">${store.t("presence_sys.subsection_climate")}</h4>` : nothing}
                  ${hasClimateDrawerControls
                    ? html`${renderGroupedAreaSensorSelect(store, {
                          id: `area-${areaId}-temp-sensor`,
                          descId: `area-${areaId}-temp-sensor-desc`,
                          label: store.t("presence_sys.climate_temp_sensor"),
                          description: store.t("presence_sys.climate_temp_desc"),
                          ariaLabel: store.t("presence_sys.climate_temp_aria", { area: areaName }),
                          currentVal: tempEntityOuter,
                          autoLabel: tempResolvedName && tempEntityOuter === "auto"
                            ? store.t("presence_sys.climate_sensor_auto", { sensor: tempResolvedName })
                            : store.t("presence_sys.climate_sensor_auto_none"),
                          disabledOptionLabel: store.t("presence_sys.climate_temp_disabled"),
                          areaChoices: (row?.climate_temperature_choices || []).map(toClimateOpt),
                          systemChoices: systemTempSensors,
                          onChange: (temperature_entity) => void store.groups.setAreaClimate(areaId, { temperature_entity }),
                        })}
                        ${renderGroupedAreaSensorSelect(store, {
                          id: `area-${areaId}-hum-sensor`,
                          descId: `area-${areaId}-hum-sensor-desc`,
                          label: store.t("presence_sys.climate_humidity_sensor"),
                          description: store.t("presence_sys.climate_humidity_desc"),
                          ariaLabel: store.t("presence_sys.climate_humidity_aria", { area: areaName }),
                          currentVal: humEntityOuter,
                          autoLabel: humResolvedName && humEntityOuter === "auto"
                            ? store.t("presence_sys.climate_sensor_auto", { sensor: humResolvedName })
                            : store.t("presence_sys.climate_sensor_auto_none"),
                          disabledOptionLabel: store.t("presence_sys.climate_humidity_disabled"),
                          areaChoices: (row?.climate_humidity_choices || []).map(toClimateOpt),
                          systemChoices: systemHumSensors,
                          onChange: (humidity_entity) => void store.groups.setAreaClimate(areaId, { humidity_entity }),
                        })}`
                    : nothing}
                </div>`;
              })()}
        </details>
      </div>`;
    };

    return renderCard({
      id: "card-area-presence",
      handoffActive: store.isHandoffTarget("card-area-presence"),
      title: store.t("card.area_presence_sensors"),
      subtitle: store.t("presence_sys.area_card_subtitle"),
      headerActions: hasAnyLuxSensor
        ? html`<button type="button" ?disabled=${!store.can("presence.write") || store.groups.isCalibratingIlluminance()} class="btn btn-secondary btn-compact" @click=${() => void store.groups.calibrateAreaIlluminance()}>
            ${store.t(store.groups.calibratingAllIlluminance ? "presence_sys.calibrating_lux" : "presence_sys.calibrate_all_lux")}
          </button>`
        : nothing,
      body: html`<div id="area-presence-grid-box" class="stack">
        ${activeAreas.length
          ? repeat(activeAreas, (item) => item.areaId, renderAreaBox)
          : otherAreas.length === 0
            ? html`<p class="empty-state">${store.t("presence_sys.empty_areas")}</p>`
            : nothing}
        ${otherAreas.length > 0
          ? html`<details
              id="other-areas-presence-drawer"
              ?open=${store.otherAreasPresenceOpen}
              @toggle=${(ev: Event) => {
                if (ev.target !== ev.currentTarget) return;
                const isOpen = (ev.currentTarget as HTMLDetailsElement).open;
                if (store.otherAreasPresenceOpen !== isOpen) {
                  store.otherAreasPresenceOpen = isOpen;
                  store.host.requestUpdate();
                }
              }}
              class="sub-collapsible"
            >
              <summary>${store.t("presence_sys.other_areas_drawer", { count: otherAreas.length })}</summary>
              ${store.otherAreasPresenceOpen ? html`<div class="card-content stack">${repeat(otherAreas, (item) => item.areaId, renderAreaBox)}</div>` : nothing}
            </details>`
          : nothing}
      </div>`,
    });
  };

  return html`<section id="view-area_tracking">
    <div class="columns">
      <div class="column">
        ${guard(
          [
            presenceRows,
            signatures,
            bleDevs.length > 0,
            data?.ble_proxy_count,
            data?.catalog?.illuminance_sensors,
            calibratingKey,
            openFusionKey,
            store.otherAreasPresenceOpen,
            areaHandoffKey,
            luxErrorKey,
            surveyAreaSetKey,
            store.localeOverlay,
            localeKey,
          ],
          renderAreaPresenceCard,
        )}
      </div>

      <div class="column">
        ${renderCard({
          id: "card-ble-calibration",
          title: store.t("card.ble_calibration"),
          subtitle: store.t("presence_sys.calibration_subtitle"),
          headerActions: bleDevs.length > 0
            ? html`<button type="button" id="btn-toggle-ble-stream" aria-pressed=${String(store.bleLiveStreamActive)} @click=${() => store.groups.toggleBleLiveStream(!store.bleLiveStreamActive)} class="btn btn-secondary btn-compact">
                ${store.t(store.bleLiveStreamActive ? "presence_sys.pause_stream" : "presence_sys.resume_stream")}
              </button>`
            : nothing,
          footerActions: bleDevs.length === 0
            ? html`<button type="button" @click=${() => store.openDiscoveredDevices("card-discovered-ble")} class="btn btn-secondary">${store.t("presence_sys.open_discovered")}</button>`
            : nothing,
          contentClass: "stack",
          body: bleDevs.length === 0
            ? html`<p class="empty-state">${store.t("presence_sys.empty_ble_devices")}</p>`
            : html`<div id="ble-calibrate-target-box" class="calibrate-target-box${store.bleCalibrateHandoffActive ? " handoff-active" : ""}">
                  ${store.bleCalibrateHandoffActive
                    ? html`<div id="ble-calibrate-handoff-banner" class="calibrate-handoff-banner">
                        <span>${store.t("presence_sys.handoff_ready", { area: selectedAreaName, device: activeSurveyDev?.title || store.t("presence_sys.your_device") })}</span>
                        <button type="button" @click=${() => { store.bleCalibrateHandoffActive = false; store.host.requestUpdate(); }} class="btn btn-text btn-compact">${store.t("action.dismiss")}</button>
                      </div>`
                    : nothing}

                  ${renderSettingsRow({
                    forId: "ble-survey-device-picker",
                    label: store.t("presence_sys.carried_device"),
                    description: store.t("presence_sys.carried_device_desc"),
                    control: html`<select
                      id="ble-survey-device-picker"
                      .value=${live(activeSurveyDev?.subentry_id || "")}
                      @change=${(ev: Event) => store.groups.selectBleSurveyDevice((ev.currentTarget as HTMLSelectElement).value)}
                    >
                      ${bleDevs.map(
                        (d) => html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === activeSurveyDev?.subentry_id)}>${d.title} (${d.active_area_name || store.t("common.unassigned")})</option>`,
                      )}
                    </select>`,
                  })}

                  ${hasFreshSignal
                    ? html`<div id="ble-calibration-signal-alert" class="alert">
                        <div class="alert-body">
                          <span>${store.t("presence_sys.live_signal_active")}<strong>${activeSurveyDev?.active_area_name || store.t("common.unassigned")}</strong>${store.t("presence_sys.packets_observed", { count: fmtNumber(packetsSeen, store.hass, 0) })}</span>
                        </div>
                      </div>`
                    : (() => {
                        const quietNotice = resolveBleCalibrationQuietNotice(
                          store,
                          activeSurveyDev,
                          data?.ble_proxy_count !== undefined ? Number(data.ble_proxy_count) : 1,
                        );
                        return html`<div id="ble-calibration-signal-alert" class="alert${quietNotice.isWarning ? " alert-warning" : ""}">
                          <div class="alert-body"><span>${quietNotice.message}</span></div>
                        </div>`;
                      })()}

                  ${renderSettingsRow({
                    forId: "ble-calibrate-area-select",
                    label: store.t("presence_sys.standing_in_area"),
                    description: calibrateDescription,
                    stacked: true,
                    control: html`<div class="input-action-row">
                      <select
                        id="ble-calibrate-area-select"
                        .value=${live(targetAreaId)}
                        @change=${(ev: Event) => store.groups.selectBleCalibrateArea((ev.currentTarget as HTMLSelectElement).value)}
                      >
                        ${areaChoices.length
                          ? areaChoices.map((a) => {
                              const aSig = sigByArea.get(a.area_id);
                              const aSpots = aSig?.spot_count ?? (aSig?.has_signature ? 1 : 0);
                              const suffix = aSig?.has_signature
                                ? aSpots > 1 ? store.t("presence_sys.suffix_spots", { spots: fmtNumber(aSpots, store.hass, 0) }) : store.t("presence_sys.suffix_saved")
                                : aSig && !aSig.has_ble_proxy ? store.t("presence_sys.suffix_no_proxy") : "";
                              return html`<option value=${a.area_id} .selected=${live(a.area_id === targetAreaId)}>${a.area_name}${suffix}</option>`;
                            })
                          : html`<option value="" .selected=${live(!targetAreaId)}>${store.t("presence_sys.no_ha_areas_option")}</option>`}
                      </select>
                      <button
                        id="btn-capture-area-signature"
                        type="button"
                        ?disabled=${!store.can("presence.write") || !activeSurveyDev || !targetAreaId || store.isCommandPending("capture_ble_area_signature")}
                        @click=${() => void store.groups.captureBleAreaSignature(targetAreaId)}
                        class="btn btn-primary"
                      >
                        ${store.t(selectedSig?.has_signature ? "presence_sys.add_spot_btn" : "presence_sys.calibrate_area_btn")}
                      </button>
                    </div>`,
                  })}
                </div>

                <h3 class="subsection-title">${store.t("presence_sys.nearby_proxies")}</h3>
                ${surveyRows.length
                  ? repeat(
                      surveyRows,
                      (row, idx) => `${row.area_id}::${row.scanner_source || idx}`,
                      (row) => {
                        const scannerSrc = row.scanner_source || "";
                        const scannerBadge = row.scanner_name || scannerSrc || store.t("sys_overview.ble_proxy");
                        const sigStyle = `--signal-pct:${rssiToPercent(row.effective_rssi)}%`;
                        const offVal = Number(row.offset_db || 0);
                        const offTxt = `${offVal >= 0 ? "+" : ""}${fmtNumber(offVal, store.hass, 1)} dB`;
                        const effTxt = row.effective_rssi !== null && row.effective_rssi !== undefined
                          ? `${fmtNumber(row.effective_rssi, store.hass, 0)} dBm`
                          : store.t("signal.no_reading");
                        const distPart = row.distance_m !== null && row.distance_m !== undefined ? ` • ~${fmtDistance(row.distance_m, store.hass)}` : "";
                        const agePart = row.age_seconds !== null && row.age_seconds !== undefined
                          ? ` • ${fmtAgo(row.age_seconds, store.hass)}${row.is_fresh === false ? store.t("presence_sys.stale_suffix") : ""}`
                          : "";
                        const hasRate = row.packet_rate_hz !== null && row.packet_rate_hz !== undefined && Number.isFinite(Number(row.packet_rate_hz)) && Number(row.packet_rate_hz) > 0;
                        const ratePart = hasRate ? store.t("presence_sys.rate_suffix", { rate: fmtNumber(Number(row.packet_rate_hz), store.hass, 1) }) : "";
                        const isLowRate = Boolean(row.is_fresh) && hasRate && (row.packet_count ?? 0) >= 2 && Number(row.packet_rate_hz) < 0.25;
                        const trimPart = Math.abs(offVal) >= 0.1 ? store.t("presence_sys.trim_suffix", { offset: offTxt }) : "";
                        const isTrimOpen = Boolean(scannerSrc) && store.openProxyTrims.has(scannerSrc);
                        const canWritePresence = store.can("presence.write");

                        return html`<div class="signal-row ${row.is_winner ? "winner" : ""}">
                          <div class="signal-row-head">
                            <span class="signal-row-title">
                              <span class="row-label">${row.area_name || store.t("presence_sys.unassigned_proxy")}</span>
                              <span class="chip">${scannerBadge}</span>
                              ${!row.area_name
                                ? html`<button type="button" @click=${() => store.openHaPage("/config/devices/dashboard")} class="btn btn-text btn-compact">${store.t("presence_sys.assign_area_in_ha")}</button>`
                                : nothing}
                              ${isLowRate ? html`<span class="chip chip-warning">${store.t("presence_sys.low_rate_chip")}</span>` : nothing}
                              ${row.is_winner ? html`<span class="chip chip-primary">${store.t("presence_sys.active_winner")}</span>` : nothing}
                            </span>
                            <span class="signal-meta">${effTxt}${distPart}${agePart}${ratePart}${trimPart}</span>
                          </div>
                          <div class="signal-track" aria-hidden="true"><div class="signal-fill" style=${sigStyle}></div></div>
                          ${scannerSrc
                            ? html`<details
                                ?open=${isTrimOpen}
                                @toggle=${(ev: Event) => {
                                  const isOpen = (ev.currentTarget as HTMLDetailsElement).open;
                                  if (store.openProxyTrims.has(scannerSrc) !== isOpen) {
                                    if (isOpen) store.openProxyTrims.add(scannerSrc);
                                    else store.openProxyTrims.delete(scannerSrc);
                                    store.host.requestUpdate();
                                  }
                                }}
                                class="sub-collapsible proxy-trim-details"
                              >
                                <summary>${store.t("presence_sys.antenna_trim")}</summary>
                                ${isTrimOpen
                                  ? html`<div class="proxy-trim-body">
                                      <span class="help-text">${store.t("presence_sys.antenna_trim_help", {
                                        raw: row.raw_rssi !== null && row.raw_rssi !== undefined ? `${fmtNumber(row.raw_rssi, store.hass, 0)} dBm` : store.t("common.unknown"),
                                        offset: offTxt,
                                      })}</span>
                                      <div class="input-action-row">
                                        <button type="button" ?disabled=${!canWritePresence} aria-label=${store.t("presence_sys.minus_one_db_aria", { proxy: scannerBadge })} @click=${() => void store.groups.setBleScannerOffset(scannerSrc, offVal - 1)} class="btn btn-secondary btn-compact">${store.t("presence_sys.minus_one_db")}</button>
                                        <button type="button" ?disabled=${!canWritePresence} aria-label=${store.t("presence_sys.plus_one_db_aria", { proxy: scannerBadge })} @click=${() => void store.groups.setBleScannerOffset(scannerSrc, offVal + 1)} class="btn btn-secondary btn-compact">${store.t("presence_sys.plus_one_db")}</button>
                                        <button type="button" ?disabled=${!canWritePresence} aria-label=${store.t("presence_sys.reset_trim_aria", { proxy: scannerBadge })} @click=${() => void store.groups.setBleScannerOffset(scannerSrc, 0)} class="btn btn-text btn-compact">${store.t("action.reset")}</button>
                                      </div>
                                    </div>`
                                  : nothing}
                              </details>`
                            : nothing}
                        </div>`;
                      },
                    )
                  : html`<p class="empty-state">${store.t("presence_sys.empty_survey")}</p>`}`,
        })}

        ${guard(
          [
            store.advancedBleOpen,
            sysCfg?.ble_away_timeout_s,
            sysCfg?.ble_max_radius_m,
            sysCfg?.ble_max_velocity_mps,
            sysCfg?.ble_attenuation,
            isImperial,
            store.localeOverlay,
          ],
          () => {
            const rawRadiusM = Number(sysCfg?.ble_max_radius_m ?? 12);
            const rawVelMps = Number(sysCfg?.ble_max_velocity_mps ?? 3.5);
            const advSpecs = [
              {
                id: "sys-ble_away_timeout_s",
                key: "ble_away_timeout_s" as const,
                label: store.t("presence_sys.away_timeout"),
                description: store.t("presence_sys.away_timeout_desc"),
                displayVal: Number(sysCfg?.ble_away_timeout_s ?? 180),
                min: STUDIO_LIMITS.ble_away_timeout_min_s,
                max: STUDIO_LIMITS.ble_away_timeout_max_s,
                step: "15",
                parse: (v: number) => {
                  const clamped = Math.max(STUDIO_LIMITS.ble_away_timeout_min_s, Math.min(STUDIO_LIMITS.ble_away_timeout_max_s, Math.round(v)));
                  return { wire: clamped, disp: clamped };
                },
              },
              {
                id: "sys-ble_max_radius_m",
                key: "ble_max_radius_m" as const,
                label: store.t(isImperial ? "presence_sys.max_radius_ft" : "presence_sys.max_radius"),
                description: store.t(isImperial ? "presence_sys.max_radius_ft_desc" : "presence_sys.max_radius_desc"),
                displayVal: isImperial ? Math.round(rawRadiusM * METERS_TO_FEET * 10) / 10 : rawRadiusM,
                min: isImperial ? Math.round(STUDIO_LIMITS.ble_max_radius_min_m * METERS_TO_FEET * 10) / 10 : STUDIO_LIMITS.ble_max_radius_min_m,
                max: isImperial ? Math.round(STUDIO_LIMITS.ble_max_radius_max_m * METERS_TO_FEET) : STUDIO_LIMITS.ble_max_radius_max_m,
                step: isImperial ? "1" : "0.5",
                parse: (v: number) => {
                  const m = Math.max(STUDIO_LIMITS.ble_max_radius_min_m, Math.min(STUDIO_LIMITS.ble_max_radius_max_m, Math.round((isImperial ? v / METERS_TO_FEET : v) * 100) / 100));
                  return { wire: m, disp: isImperial ? Math.round(m * METERS_TO_FEET * 10) / 10 : m };
                },
              },
              {
                id: "sys-ble_max_velocity_mps",
                key: "ble_max_velocity_mps" as const,
                label: store.t(isImperial ? "presence_sys.max_speed_fps" : "presence_sys.max_speed"),
                description: store.t(isImperial ? "presence_sys.max_speed_fps_desc" : "presence_sys.max_speed_desc"),
                displayVal: isImperial ? Math.round(rawVelMps * METERS_TO_FEET * 10) / 10 : rawVelMps,
                min: isImperial ? Math.round(STUDIO_LIMITS.ble_max_velocity_min_mps * METERS_TO_FEET * 10) / 10 : STUDIO_LIMITS.ble_max_velocity_min_mps,
                max: isImperial ? Math.round(STUDIO_LIMITS.ble_max_velocity_max_mps * METERS_TO_FEET) : STUDIO_LIMITS.ble_max_velocity_max_mps,
                step: "0.5",
                parse: (v: number) => {
                  const mps = Math.max(STUDIO_LIMITS.ble_max_velocity_min_mps, Math.min(STUDIO_LIMITS.ble_max_velocity_max_mps, Math.round((isImperial ? v / METERS_TO_FEET : v) * 100) / 100));
                  return { wire: mps, disp: isImperial ? Math.round(mps * METERS_TO_FEET * 10) / 10 : mps };
                },
              },
              {
                id: "sys-ble_attenuation",
                key: "ble_attenuation" as const,
                label: store.t("presence_sys.attenuation"),
                description: store.t("presence_sys.attenuation_desc"),
                displayVal: Number(sysCfg?.ble_attenuation ?? 2.2),
                min: STUDIO_LIMITS.ble_attenuation_min,
                max: STUDIO_LIMITS.ble_attenuation_max,
                step: "0.1",
                parse: (v: number) => {
                  const clamped = Math.max(STUDIO_LIMITS.ble_attenuation_min, Math.min(STUDIO_LIMITS.ble_attenuation_max, Math.round(v * 100) / 100));
                  return { wire: clamped, disp: clamped };
                },
              },
            ];

            return html`<details
              id="card-advanced-ble-settings"
              ?open=${store.advancedBleOpen}
              @toggle=${(ev: Event) => {
                const isOpen = (ev.currentTarget as HTMLDetailsElement).open;
                if (store.advancedBleOpen !== isOpen) {
                  store.advancedBleOpen = isOpen;
                  store.host.requestUpdate();
                }
              }}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading">
                  <span class="card-title">${store.t("card.advanced_ble")}</span>
                  <span class="card-subtitle">${store.t("presence_sys.advanced_subtitle")}</span>
                </span>
              </summary>
              ${store.advancedBleOpen
                ? html`<div class="card-content settings-list">
                    ${advSpecs.map((sp) =>
                      renderSettingsRow({
                        forId: sp.id,
                        label: sp.label,
                        description: sp.description,
                        control: html`<input
                          type="number"
                          id=${sp.id}
                          min=${String(sp.min)}
                          max=${String(sp.max)}
                          step=${sp.step}
                          .value=${focusSafe(String(sp.displayVal))}
                          @change=${(ev: Event) => {
                            const el = ev.currentTarget as HTMLInputElement;
                            const val = Number(el.value);
                            if (!Number.isFinite(val)) {
                              el.value = String(sp.displayVal);
                              return;
                            }
                            const { wire, disp } = sp.parse(val);
                            el.value = String(disp);
                            store.entity.stageSystemSetting(sp.key, wire, sp.id);
                          }}
                        />`,
                      }),
                    )}
                  </div>`
                : nothing}
            </details>`;
          },
        )}
      </div>
    </div>
  </section>`;
}

export class LatterSystemPresenceView extends StudioIslandElement {
  static override styles = [
    ISLAND_BASE_STYLES,
    LAYOUT_STYLES,
    CARD_STYLES,
    CONTROL_STYLES,
    EAGER_DATA_AND_DIALOG_CHROME_STYLES,
    DATA_STYLES,
    FORCED_COLORS_STYLES,
  ];

  private bleDeltaUnsub: (() => void) | null = null;

  protected override onStoreBound(store: StudioStore | null): void {
    this.bleDeltaUnsub?.();
    this.bleDeltaUnsub = null;
    if (!store || !this.isConnected) return;
    this.bleDeltaUnsub = store.subscribeBleSurveyDelta(() => this.requestUpdate());
  }

  override disconnectedCallback(): void {
    this.bleDeltaUnsub?.();
    this.bleDeltaUnsub = null;
    super.disconnectedCallback();
  }

  protected override firstUpdated(): void {
    if (this.store?.pendingScrollCardId) this.store.host.requestUpdate();
  }

  protected override render(): TemplateResult | typeof nothing {
    return this.store ? renderSystemPresenceView(this.store) : nothing;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("latter-system-presence-view")) {
  customElements.define("latter-system-presence-view", LatterSystemPresenceView);
}
