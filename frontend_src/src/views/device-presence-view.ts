/**
 * Device BLE & Area Presence View (`presence`, `D-003`, `D-032`, `D-036`, `D-066`).
 */

import {
  renderCard,
  renderDeviceOfflineBanner,
  renderSelectRow,
  renderSwitchRow,
} from "../components/controls.js";
import { renderBoundSettingRow } from "../components/settings-renderer.js";
import { STUDIO_LIMITS } from "../constants.js";
import { focusSafe, html, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import { fmtNumber } from "../utils/format.js";

const METERS_TO_FEET = 3.28084;

function renderNullableNumberField(
  store: StudioStore,
  opts: {
    id: string;
    key: string;
    label: string;
    helpId: string;
    helpText: string;
    placeholder: string;
    valueStr: string;
    min: number;
    max: number;
    step: string;
    disabled: boolean;
    parseAndClamp: (num: number) => { wire: number; display: number };
  },
): TemplateResult {
  return html`<div class="stacked-field">
    <label for=${opts.id}>${opts.label}</label>
    <input
      type="number"
      id=${opts.id}
      ?disabled=${opts.disabled}
      min=${String(opts.min)}
      max=${String(opts.max)}
      step=${opts.step}
      aria-describedby=${opts.helpId}
      placeholder=${opts.placeholder}
      .value=${focusSafe(opts.valueStr)}
      @change=${(ev: Event) => {
        const el = ev.currentTarget as HTMLInputElement;
        const raw = el.value.trim();
        if (raw === "") {
          store.entity.stageDeviceSetting(opts.key, null, opts.id);
          return;
        }
        const num = Number(raw);
        if (!Number.isFinite(num)) {
          el.value = opts.valueStr;
          return;
        }
        const { wire, display } = opts.parseAndClamp(num);
        el.value = String(display);
        store.entity.stageDeviceSetting(opts.key, wire, opts.id);
      }}
    />
    <span id=${opts.helpId} class="help-text">${opts.helpText}</span>
  </div>`;
}

export function renderDevicePresenceView(store: StudioStore): TemplateResult {
  const data = store.state;
  const cfg = data?.config || {};
  const sysCfg = data?.system_config;
  const unitLength = String(store.hass?.config?.unit_system?.length || "").toLowerCase();
  const isImperial = unitLength === "mi" || unitLength === "ft";
  const isBleOnly = cfg.kind === "ble_tag";
  const rawBleEnabled = cfg.ble_beacon_enabled ?? store.entity.getPref("ble_beacon_enabled")?.value;
  const bleTracking = isBleOnly || Boolean(rawBleEnabled);
  const canWriteDev = store.can("devices.write");

  const rawDetectedRef = data?.live?.ble_detected_ref_power;
  const hasDetectedRefPower =
    rawDetectedRef !== null && rawDetectedRef !== undefined && Number.isFinite(Number(rawDetectedRef));
  const refPowerPlaceholder = hasDetectedRefPower
    ? store.t("dev_presence.ref_power_placeholder_detected", { dbm: fmtNumber(Number(rawDetectedRef), store.hass, 0) })
    : store.t("common.auto");
  const refPowerValue =
    cfg.ble_ref_power !== null && cfg.ble_ref_power !== undefined ? String(cfg.ble_ref_power) : "";

  const txStatus = isBleOnly ? data?.live?.ble_transmitter_status : null;
  const txPowerRaw = String(txStatus?.tx_power || "").trim();
  const advModeRaw = String(txStatus?.advertise_mode || "").trim();
  const txPowerNorm = txPowerRaw.toLowerCase().replace(/[^a-z]/g, "");
  const advModeNorm = advModeRaw.toLowerCase().replace(/[^a-z]/g, "");
  const showCompanionPowerTip =
    Boolean(txStatus) && (txPowerNorm === "ultralow" || txPowerNorm === "low" || advModeNorm === "lowpower");

  const bleBeaconPref = store.entity.getPref("ble_beacon_mode");
  const bleBeaconGroup = store.entity.isDevicePrefManagedByGroup("ble_beacon_mode");

  const renderBleTargetAndRefPowerFields = (): TemplateResult => html`<div class="stacked-field">
      <label for="cfg-ble_target_address">${store.t("dev_presence.target_addr_label")}</label>
      <input
        type="text"
        id="cfg-ble_target_address"
        ?disabled=${!canWriteDev}
        spellcheck="false"
        autocorrect="off"
        autocapitalize="none"
        aria-describedby="ble-target-addr-help"
        placeholder=${store.t("dev_presence.target_addr_placeholder")}
        .value=${focusSafe(String(cfg.ble_target_address || ""))}
        @change=${(ev: Event) =>
          store.entity.stageDeviceSetting("ble_target_address", (ev.currentTarget as HTMLInputElement).value.trim(), "cfg-ble_target_address")}
      />
      <span id="ble-target-addr-help" class="help-text">
        ${store.t(isBleOnly ? "dev_presence.target_addr_help_ble_tag" : "dev_presence.target_addr_help")}
      </span>
    </div>
    ${renderNullableNumberField(store, {
      id: "cfg-ble_ref_power",
      key: "ble_ref_power",
      label: store.t("dev_presence.ref_power_label"),
      helpId: "ble-ref-power-help",
      helpText: store.t("dev_presence.ref_power_help"),
      placeholder: refPowerPlaceholder,
      valueStr: refPowerValue,
      min: STUDIO_LIMITS.ble_ref_power_min_dbm,
      max: STUDIO_LIMITS.ble_ref_power_max_dbm,
      step: "1",
      disabled: !canWriteDev,
      parseAndClamp: (num) => {
        const clamped = Math.max(STUDIO_LIMITS.ble_ref_power_min_dbm, Math.min(STUDIO_LIMITS.ble_ref_power_max_dbm, Math.round(num)));
        return { wire: clamped, display: clamped };
      },
    })}`;

  const sysAtten = Number(sysCfg?.ble_attenuation ?? 2.2);
  const sysRadiusM = Number(sysCfg?.ble_max_radius_m ?? 12);
  const sysRadiusDisp = isImperial
    ? `${fmtNumber(Math.round(sysRadiusM * METERS_TO_FEET * 10) / 10, store.hass, 1)} ft`
    : `${fmtNumber(sysRadiusM, store.hass, 1)} m`;
  const sysAwayS = Number(sysCfg?.ble_away_timeout_s ?? 180);
  const devAttenVal =
    cfg.ble_device_attenuation !== null && cfg.ble_device_attenuation !== undefined ? String(cfg.ble_device_attenuation) : "";
  const devRadiusVal =
    cfg.ble_device_max_radius_m !== null && cfg.ble_device_max_radius_m !== undefined
      ? String(isImperial ? Math.round(Number(cfg.ble_device_max_radius_m) * METERS_TO_FEET * 10) / 10 : cfg.ble_device_max_radius_m)
      : "";
  const devAwayVal =
    cfg.ble_device_away_timeout_s !== null && cfg.ble_device_away_timeout_s !== undefined ? String(cfg.ble_device_away_timeout_s) : "";

  return html`<section id="view-presence">
    ${renderDeviceOfflineBanner(store)}
    <div class="columns">
      <div class="column">
        ${renderCard({
          title: store.t("dev_presence.card_area_tracking"),
          headerActions:
            bleBeaconGroup && bleTracking && bleBeaconPref
              ? html`<span class="group-managed-hint">${store.t("dev_common.managed_by_group", { group: bleBeaconGroup })}</span>`
              : nothing,
          footerActions: html`<button type="button" id="btn-presence-open-areas" @click=${() => store.openSystemSection("area_tracking", "card-area-presence")} class="btn btn-text">${store.t("dev_presence.open_area_presence")}</button>`,
          contentClass: "settings-list",
          body: html`${!isBleOnly
              ? renderBoundSettingRow(store, "ble_beacon_enabled", {
                  label: store.t("dev_presence.track_ble_label"),
                  description: store.t("dev_presence.track_ble_desc"),
                  binding: { kind: "device", fallbackValue: Boolean(rawBleEnabled) },
                })
              : nothing}
            ${bleTracking
              ? html`${!isBleOnly
                    ? renderSwitchRow({
                        id: "cfg-ble_auto_switch",
                        label: store.tPrefLabel("ble_auto_switch"),
                        description: store.t("dev_presence.auto_switch_desc"),
                        disabled: !canWriteDev,
                        checked: Boolean(cfg.ble_auto_switch),
                        onChange: (checked) => store.entity.stageDeviceSetting("ble_auto_switch", checked, "cfg-ble_auto_switch"),
                      })
                    : nothing}
                  ${renderSelectRow({
                    id: "cfg-default_area",
                    label: store.t("dev_presence.fallback_area_label"),
                    description: store.t("dev_presence.fallback_area_desc"),
                    disabled: !canWriteDev,
                    value: cfg.default_area,
                    choices: data?.catalog?.areas,
                    emptyOptionLabel: store.t("dev_presence.fallback_area_auto"),
                    onChange: (val) => store.entity.stageDeviceSetting("default_area", val, "cfg-default_area"),
                  })}
                  ${bleBeaconPref
                    ? renderBoundSettingRow(store, "ble_beacon_mode", {
                        description: store.t("dev_presence.ble_beacon_mode_desc"),
                        binding: { kind: "device", pref: bleBeaconPref },
                      })
                    : nothing}`
              : renderSelectRow({
                  id: "cfg-default_area",
                  label: store.t("dev_presence.assigned_area_label"),
                  description: store.t("dev_presence.assigned_area_desc"),
                  disabled: !canWriteDev,
                  value: cfg.default_area,
                  choices: data?.catalog?.areas,
                  emptyOptionLabel: store.t("dev_overview.unassigned_option"),
                  onChange: (val) => store.entity.stageDeviceSetting("default_area", val, "cfg-default_area"),
                })}`,
        })}
      </div>

      <div class="column">
        ${bleTracking
          ? renderCard({
              id: "card-ble-identity",
              handoffActive: store.isHandoffTarget("card-ble-identity"),
              title: store.t("dev_presence.card_ble_identity"),
              contentClass: "stack",
              body: html`${isBleOnly ? renderBleTargetAndRefPowerFields() : nothing}
                ${showCompanionPowerTip
                  ? html`<div id="ble-companion-power-tip" class="alert">
                      <div class="alert-body">
                        <strong>${store.t("dev_presence.companion_low_title")}</strong>
                        <span>
                          ${store.t("dev_presence.companion_low_body", {
                            txPower: txPowerRaw || store.t("dev_presence.companion_default_power"),
                            modeSuffix: advModeRaw ? store.t("dev_presence.companion_mode_suffix", { mode: advModeRaw }) : "",
                            refSuffix: hasDetectedRefPower
                              ? store.t("dev_presence.companion_ref_suffix", { dbm: fmtNumber(Number(rawDetectedRef), store.hass, 0) })
                              : "",
                          })}
                        </span>
                      </div>
                    </div>`
                  : nothing}
                <details class="sub-collapsible">
                  <summary>${store.t("dev_presence.advanced_overrides")}</summary>
                  <div class="stack">
                    ${!isBleOnly
                      ? html`${renderBleTargetAndRefPowerFields()}
                          <div class="stacked-field">
                            <label for="cfg-ble_beacon_uuid">${store.t("dev_presence.ibeacon_uuid_label")}</label>
                            <input
                              type="text"
                              id="cfg-ble_beacon_uuid"
                              ?disabled=${!canWriteDev}
                              spellcheck="false"
                              autocorrect="off"
                              autocapitalize="none"
                              placeholder=${store.t("dev_presence.ibeacon_uuid_placeholder")}
                              .value=${focusSafe(String(cfg.ble_beacon_uuid || ""))}
                              @change=${(ev: Event) =>
                                store.entity.stageDeviceSetting("ble_beacon_uuid", (ev.currentTarget as HTMLInputElement).value.trim(), "cfg-ble_beacon_uuid")}
                            />
                          </div>`
                      : nothing}
                    ${renderNullableNumberField(store, {
                      id: "cfg-ble_device_attenuation",
                      key: "ble_device_attenuation",
                      label: store.t("dev_presence.override_attenuation_label"),
                      helpId: "ble-dev-atten-help",
                      helpText: store.t("dev_presence.override_attenuation_help", { val: fmtNumber(sysAtten, store.hass, 1) }),
                      placeholder: store.t("dev_presence.system_default_placeholder", { val: fmtNumber(sysAtten, store.hass, 1) }),
                      valueStr: devAttenVal,
                      min: STUDIO_LIMITS.ble_attenuation_min,
                      max: STUDIO_LIMITS.ble_attenuation_max,
                      step: "0.1",
                      disabled: !canWriteDev,
                      parseAndClamp: (num) => {
                        const clamped = Math.max(STUDIO_LIMITS.ble_attenuation_min, Math.min(STUDIO_LIMITS.ble_attenuation_max, Math.round(num * 100) / 100));
                        return { wire: clamped, display: clamped };
                      },
                    })}
                    ${renderNullableNumberField(store, {
                      id: "cfg-ble_device_max_radius_m",
                      key: "ble_device_max_radius_m",
                      label: store.t(isImperial ? "dev_presence.override_max_radius_ft_label" : "dev_presence.override_max_radius_label"),
                      helpId: "ble-dev-radius-help",
                      helpText: store.t("dev_presence.override_max_radius_help", { val: sysRadiusDisp }),
                      placeholder: store.t("dev_presence.system_default_placeholder", { val: sysRadiusDisp }),
                      valueStr: devRadiusVal,
                      min: isImperial ? Math.round(STUDIO_LIMITS.ble_max_radius_min_m * METERS_TO_FEET * 10) / 10 : STUDIO_LIMITS.ble_max_radius_min_m,
                      max: isImperial ? Math.round(STUDIO_LIMITS.ble_max_radius_max_m * METERS_TO_FEET) : STUDIO_LIMITS.ble_max_radius_max_m,
                      step: isImperial ? "1" : "0.5",
                      disabled: !canWriteDev,
                      parseAndClamp: (num) => {
                        const rawM = isImperial ? num / METERS_TO_FEET : num;
                        const meters = Math.max(STUDIO_LIMITS.ble_max_radius_min_m, Math.min(STUDIO_LIMITS.ble_max_radius_max_m, Math.round(rawM * 10) / 10));
                        return { wire: meters, display: isImperial ? Math.round(meters * METERS_TO_FEET * 10) / 10 : meters };
                      },
                    })}
                    ${renderNullableNumberField(store, {
                      id: "cfg-ble_device_away_timeout_s",
                      key: "ble_device_away_timeout_s",
                      label: store.t("dev_presence.override_away_timeout_label"),
                      helpId: "ble-dev-away-help",
                      helpText: store.t("dev_presence.override_away_timeout_help", { val: fmtNumber(sysAwayS, store.hass, 0) }),
                      placeholder: store.t("dev_presence.system_default_placeholder", { val: `${fmtNumber(sysAwayS, store.hass, 0)} s` }),
                      valueStr: devAwayVal,
                      min: STUDIO_LIMITS.ble_away_timeout_min_s,
                      max: STUDIO_LIMITS.ble_away_timeout_max_s,
                      step: "15",
                      disabled: !canWriteDev,
                      parseAndClamp: (num) => {
                        const clamped = Math.max(STUDIO_LIMITS.ble_away_timeout_min_s, Math.min(STUDIO_LIMITS.ble_away_timeout_max_s, Math.round(num)));
                        return { wire: clamped, display: clamped };
                      },
                    })}
                  </div>
                </details>`,
            })
          : nothing}
      </div>
    </div>
  </section>`;
}
