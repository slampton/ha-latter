/**
 * Device System View (`system`, `D-027`, `D-064`, `D-066`, `D-090`).
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderDeviceOfflineBanner,
  renderFirmwareOutdatedBanner,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../components/controls.js";
import { renderBoundSettingRow } from "../components/settings-renderer.js";
import { PROTOCOL_LIMITS } from "../constants.js";
import {
  localizedSecurityPinPolicyOptions,
  type StudioTranslationKey,
  t,
} from "../i18n/index.js";
import { focusSafe, html, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import type {
  DeviceRuntimeTelemetry,
  EspHomeEntityItem,
  HomeAssistant,
} from "../types.js";
import { fmtNumber, fmtPercent } from "../utils/format.js";

export interface DiagnosticsTelemetryRow {
  label: string;
  value: string;
  code?: boolean;
}

const INTERACTIVE_ENTITY_DOMAINS = new Set(["update", "button", "switch", "select", "number"]);
const SUMMARY_DUPLICATE_KEYS = new Set([
  "wifi_signal",
  "wi_fi_signal",
  "ip_address",
  "mac_address",
  "firmware_version",
  "latter_core",
  "core_rev",
]);

const MA_SOURCE_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  sendspin: "dev_audio.ma_source_sendspin",
  device_registry: "dev_audio.ma_source_device_registry",
  mac: "dev_audio.ma_source_mac",
  model: "dev_audio.ma_source_model",
  direct: "dev_audio.ma_source_direct",
  manual: "dev_audio.ma_source_manual",
};

function isFiniteNum(v: unknown): boolean {
  return v !== null && v !== undefined && Number.isFinite(Number(v));
}

function isSummaryDuplicateNetworkEntity(it: EspHomeEntityItem): boolean {
  if (it.domain === "sensor" && it.device_class === "signal_strength") return true;
  if (it.key && SUMMARY_DUPLICATE_KEYS.has(it.key)) return true;
  return Array.from(SUMMARY_DUPLICATE_KEYS).some((k) => it.entity_id.endsWith(`_${k}`));
}

function formatTelemetryDuration(totalSec: number): string {
  if (!Number.isFinite(totalSec) || totalSec < 0) return "—";
  const secs = Math.round(totalSec);
  if (secs < 60) return `${secs}s`;
  const mins = Math.floor(secs / 60);
  if (mins < 60) return secs % 60 > 0 ? `${mins}m ${secs % 60}s` : `${mins}m`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return mins % 60 > 0 ? `${hours}h ${mins % 60}m` : `${hours}h`;
  const days = Math.floor(hours / 24);
  return hours % 24 > 0 ? `${days}d ${hours % 24}h` : `${days}d`;
}

export function parseDeviceRuntimeTelemetryRows(
  telemetry: DeviceRuntimeTelemetry | null | undefined,
  hass?: HomeAssistant | null,
  overlay?: Readonly<Record<string, string>> | null,
): DiagnosticsTelemetryRow[] {
  if (!telemetry || typeof telemetry !== "object") return [];
  const rows: DiagnosticsTelemetryRow[] = [];
  const fmtInt = (v: unknown): string => (isFiniteNum(v) ? fmtNumber(Number(v), hass, 0) : "—");

  const { int_ram_free_kb: rf, int_ram_min_kb: rm, int_ram_largest_kb: rl, psram_min_kb: pm } = telemetry;
  if (isFiniteNum(rf) || isFiniteNum(rm) || isFiniteNum(rl)) {
    rows.push({
      label: t("dev_tools.telem_int_ram", undefined, overlay),
      value: `${fmtInt(rf)} / ${fmtInt(rm)} / ${fmtInt(rl)} KB`,
    });
  }
  if (isFiniteNum(pm) && Number(pm) > 0) {
    rows.push({ label: t("dev_tools.telem_psram_min", undefined, overlay), value: `${fmtInt(pm)} KB` });
  }
  if (typeof telemetry.ble_active === "boolean") {
    rows.push({
      label: t("dev_tools.telem_ble_beacon", undefined, overlay),
      value: t(telemetry.ble_active ? "common.active" : "common.disabled", undefined, overlay),
    });
  }

  const link = telemetry.link;
  if (link && typeof link === "object" && !Array.isArray(link)) {
    if (isFiniteNum(link.up_s)) {
      rows.push({ label: t("dev_tools.telem_uptime", undefined, overlay), value: formatTelemetryDuration(Number(link.up_s)) });
    }
    const rstRaw = typeof link.rst === "string" ? link.rst.trim() : "";
    if (rstRaw) {
      rows.push({ label: t("dev_tools.telem_last_reset", undefined, overlay), value: rstRaw, code: true });
    }
    if (isFiniteNum(link.disc)) {
      const btoNum = Number(link.bto ?? 0);
      const btoSuffix = Number.isFinite(btoNum) && btoNum > 0
        ? t("dev_tools.telem_beacon_timeouts", { count: fmtNumber(btoNum, hass, 0) }, overlay)
        : "";
      rows.push({ label: t("dev_tools.telem_wifi_disc", undefined, overlay), value: `${fmtInt(link.disc)}${btoSuffix}` });
    }
    if (isFiniteNum(link.rssi_avg) && isFiniteNum(link.rssi_min)) {
      rows.push({
        label: t("dev_tools.telem_wifi_avg_min", undefined, overlay),
        value: `${fmtInt(link.rssi_avg)} / ${fmtInt(link.rssi_min)} dBm`,
      });
    }
    if (isFiniteNum(link.ha)) {
      const gapNum = Number(link.gap_s ?? 0);
      const gapSuffix = Number.isFinite(gapNum) && gapNum > 0
        ? t("dev_tools.telem_max_gap", { duration: formatTelemetryDuration(gapNum) }, overlay)
        : "";
      rows.push({ label: t("dev_tools.telem_ha_sessions", undefined, overlay), value: `${fmtInt(link.ha)}${gapSuffix}` });
    }
    if (isFiniteNum(link.nvs_w) && Number.isFinite(Number(link.nvs_e ?? 0)) && Number.isFinite(Number(link.nvs_max_ms ?? 0))) {
      rows.push({
        label: t("dev_tools.telem_nvs_writes", undefined, overlay),
        value: t(
          "dev_tools.telem_nvs_value",
          {
            writes: fmtInt(link.nvs_w),
            erases: fmtNumber(Number(link.nvs_e ?? 0), hass, 0),
            maxMs: fmtNumber(Number(link.nvs_max_ms ?? 0), hass, 0),
          },
          overlay,
        ),
      });
    }
  }
  return rows;
}

export const DEV_TELEMETRY_REFRESH_DEBOUNCE_MS = 10_000;
const devTelemetryRefreshAtByStore = new WeakMap<StudioStore, Map<string, number>>();

export function handleDeveloperTelemetryDrawerToggle(
  store: StudioStore,
  open: boolean,
  isOffline: boolean,
  nowMs = Date.now(),
): boolean {
  if (!open || isOffline) return false;
  const subentryId = String(store.activeSubentryId || "").trim();
  if (!subentryId) return false;
  let bySubentry = devTelemetryRefreshAtByStore.get(store);
  if (!bySubentry) {
    bySubentry = new Map<string, number>();
    devTelemetryRefreshAtByStore.set(store, bySubentry);
  }
  const lastMs = bySubentry.get(subentryId);
  if (lastMs !== undefined && nowMs >= lastMs && nowMs - lastMs < DEV_TELEMETRY_REFRESH_DEBOUNCE_MS) {
    return false;
  }
  bySubentry.set(subentryId, nowMs);
  void store.entity.runDeviceAction("request_telemetry");
  return true;
}

export function renderDeviceSystemView(store: StudioStore): TemplateResult {
  const data = store.state;
  const cfg = data?.config || {};
  const live = data?.live || {};
  const links = data?.links || {};
  const esp = data?.esphome;
  const isBleOnly = cfg.kind === "ble_tag";

  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  const isOffline = !isBleOnly && curDevEntry?.is_online === false;

  const networkItems = store.entity.getSectionItems("network");
  const batteryItems = store.entity.getSectionItems("battery");
  const networkControlItems = networkItems.filter((it) => INTERACTIVE_ENTITY_DOMAINS.has(it.domain));
  const extraNetworkSensorItems = networkItems.filter(
    (it) =>
      !INTERACTIVE_ENTITY_DOMAINS.has(it.domain) &&
      it.key !== "rpc_outbox" &&
      !it.entity_id.endsWith("_system_rpc_outbox") &&
      !isSummaryDuplicateNetworkEntity(it),
  );
  const batteryControlItems = batteryItems.filter((it) => INTERACTIVE_ENTITY_DOMAINS.has(it.domain));
  const batterySensorItems = batteryItems.filter((it) => !INTERACTIVE_ENTITY_DOMAINS.has(it.domain));

  const findSectionState = (items: readonly EspHomeEntityItem[], key: string): string => {
    const s = String(items.find((it) => it.key === key || it.entity_id.endsWith(`_${key}`))?.state ?? "").trim();
    return s && s !== "unknown" && s !== "unavailable" ? s : "";
  };
  const findNetworkState = (key: string): string => findSectionState(networkItems, key);
  const findBatteryState = (key: string): string => findSectionState(batteryItems, key);

  const winRow = (curDevEntry?.ble_survey_rows || []).find((r) => r.is_winner);
  const bleWinningRssi = isFiniteNum(curDevEntry?.ble_winning_rssi)
    ? Number(curDevEntry!.ble_winning_rssi)
    : isFiniteNum(winRow?.effective_rssi)
      ? Number(winRow!.effective_rssi)
      : null;

  let signalText = store.t("common.unknown");
  if (!isBleOnly) {
    if (isFiniteNum(curDevEntry?.wifi_rssi)) {
      signalText = `${fmtNumber(curDevEntry!.wifi_rssi, store.hass, 0)} dBm`;
    } else {
      const rawWifi = findNetworkState("wi_fi_signal") || findNetworkState("wifi_signal");
      if (rawWifi) signalText = Number.isFinite(Number(rawWifi)) ? `${fmtNumber(Number(rawWifi), store.hass, 0)} dBm` : rawWifi;
    }
  } else if (bleWinningRssi !== null) {
    signalText = `${fmtNumber(bleWinningRssi, store.hass, 0)} dBm`;
  }

  const hasBattery = Boolean(data?.capabilities?.has_battery || curDevEntry?.has_battery || batterySensorItems.length);
  const rawBattLevelState = findBatteryState("battery_level");
  const rawBattLevel = isFiniteNum(curDevEntry?.battery_level)
    ? Number(curDevEntry!.battery_level)
    : rawBattLevelState !== "" && Number.isFinite(Number(rawBattLevelState))
      ? Number(rawBattLevelState)
      : null;
  const batteryParts: string[] = [];
  if (rawBattLevel !== null) batteryParts.push(fmtPercent(rawBattLevel, store.hass));
  const rawBattVolt = findBatteryState("battery_voltage");
  if (rawBattVolt !== "" && Number.isFinite(Number(rawBattVolt))) {
    batteryParts.push(`${fmtNumber(Number(rawBattVolt), store.hass, 2)} V`);
  }
  const rawChargeState = findBatteryState("battery_charge_state");
  if (rawChargeState) batteryParts.push(rawChargeState);
  else if (curDevEntry?.is_charging) batteryParts.push(store.t("status.charging"));
  else if (curDevEntry?.is_usb_connected) batteryParts.push(store.t("status.plugged_in"));
  else if (rawBattLevel !== null) batteryParts.push(store.t("status.on_battery"));

  const rawSw = String(live.device_sw_version || esp?.device?.sw_version || findNetworkState("firmware_version") || "").replace(/^v/i, "");
  const fwVersionText = rawSw ? `v${rawSw}` : store.t("common.unknown");
  const modelText = curDevEntry?.model_label || esp?.device?.model || store.t("common.unknown");
  const ipStr = curDevEntry?.ip_address || findNetworkState("ip_address") || "";
  const macStr = esp?.device?.mac || findNetworkState("mac_address") || "";
  const resolvedMaPlayer = String(live.resolved_ma_player || "").trim();
  const maLinkSource = String(live.ma_link_source || "").trim();
  const showMaDiagRow = !isBleOnly && (Boolean(resolvedMaPlayer) || live.ma_link_matched === false);
  const maSourceLabel = store.t(MA_SOURCE_KEYS[maLinkSource] || "dev_audio.ma_source_auto");

  const weatherSimPref = store.entity.getPref("weather_sim_condition");
  const runtimeRows = parseDeviceRuntimeTelemetryRows(live.telemetry, store.hass, store.localeOverlay);
  const profilerOn = Boolean(live.telemetry?.profiler_on);

  const curPinPolicy = String(cfg.security_pin_policy || "auto");
  const effectivePinPolicy = live.effective_security_pin_policy || curPinPolicy;
  const localizedPinPolicyOptions = localizedSecurityPinPolicyOptions((k, vars) => store.t(k, vars)).map((opt) => ({
    value: opt.value,
    label: store.tPrefOption("security_pin_policy", opt.value) || opt.label,
  }));
  const canAdminSecurity = store.can("security.admin");
  const canWriteDevices = store.can("devices.write");
  const settingsAccessPref = store.entity.getPref("settings_access_policy");
  const curSettingsAccessPolicy = String(
    settingsAccessPref?.value ?? cfg.settings_access_policy ?? store.entity.getPrefSpec("settings_access_policy")?.default ?? "open",
  );
  const hasDevicePin = store.hasDeviceSecurityPin;
  const hasSystemPin = store.hasSystemSecurityPin;
  const devPinErr = store.fieldErrors["dev-security-pin-input"] || "";
  const pinRequiredWithoutPin =
    !store.hasConfiguredSecurityPin &&
    (curPinPolicy === "require_pin" ||
      effectivePinPolicy === "require_pin" ||
      (!isBleOnly && curSettingsAccessPolicy === "require_pin"));
  const hasOpenInHa = Boolean(links.esphome_device_id || links.latter_device_id);
  const kv = (label: string, val: unknown, rowId?: string) =>
    html`<div id=${rowId || nothing} class="kv-row"><span>${label}</span><strong>${val}</strong></div>`;

  return html`<section id="view-system">
    ${renderDeviceOfflineBanner(store)}
    ${renderFirmwareOutdatedBanner(store)}
    <div class="columns">
      <div class="column">
        ${renderCard({
          id: "card-device-diagnostics",
          handoffActive: store.isHandoffTarget("card-device-diagnostics"),
          heading: html`<h2 class="card-title">${store.t("card.diagnostics")}</h2>`,
          contentClass: "stack",
          body: html`${networkControlItems.length ? html`<div class="settings-list">${networkControlItems.map((it) => renderDeviceEntityRow(store, it))}</div>` : nothing}
            <div class="kv-list">
              ${isBleOnly
                ? html`${kv(store.t("dev_tools.ble_signal"), signalText)}
                    ${kv(store.t("dev_tools.ble_target"), cfg.ble_target_address ? html`<code>${cfg.ble_target_address}</code>` : store.t("common.unknown"))}`
                : html`${kv(store.t("dev_tools.model"), modelText)}
                    ${kv(store.t("dev_tools.esphome_node"), html`<code id="diag-node-name">${esp?.device?.node_name || cfg.device_slug || store.t("common.unknown")}</code>`)}
                    ${kv(store.t("dev_tools.firmware_version"), fwVersionText)}
                    <div class="kv-row">
                      <span>${store.t("dev_tools.firmware_core")}</span>
                      <strong id="diag-core-rev">${live.core_rev || store.t("common.unknown")}</strong>
                    </div>
                    ${live.firmware_outdated
                      ? html`<div class="kv-row">
                          <span>${store.t("dev_tools.firmware_status")}</span>
                          <span id="diag-firmware-outdated-badge" class="chip chip-warning">${store.t("status.firmware_update_required")}</span>
                        </div>`
                      : nothing}
                    ${kv(store.t("dev_tools.wifi_signal"), signalText)}
                    ${kv(store.t("dev_tools.ip_address"), ipStr ? html`<code>${ipStr}</code>` : store.t("common.unknown"))}
                    ${macStr ? kv(store.t("dev_tools.mac_address"), html`<code>${macStr}</code>`) : nothing}
                    ${hasBattery ? kv(store.t("dev_tools.battery"), batteryParts.length > 0 ? batteryParts.join(" • ") : store.t("common.unknown"), "diag-battery-row") : nothing}
                    ${showMaDiagRow
                      ? html`<div id="diag-ma-player-row" class="kv-row">
                          <span>${store.t("dev_tools.ma_builtin_link")}</span>
                          ${resolvedMaPlayer
                            ? html`<strong><code>${resolvedMaPlayer}</code> (${maSourceLabel})</strong>`
                            : html`<span class="chip chip-warning">${store.t("dev_tools.ma_unmatched")}</span>`}
                        </div>`
                      : nothing}
                    ${extraNetworkSensorItems.map((it) => renderDeviceEntityRow(store, it))}`}
            </div>
            <div class="settings-list">
              ${links.latter_device_id || links.entry_id
                ? renderSettingsRow({
                    id: "row-diagnostics",
                    label: store.t("dev_tools.diagnostics_file_label"),
                    description: store.t("dev_tools.diagnostics_file_desc"),
                    control: html`<button type="button" @click=${() => void store.tools.downloadDeviceDiagnostics()} class="btn btn-secondary btn-compact">${store.t("action.download_diagnostics")}</button>`,
                  })
                : nothing}
              ${isBleOnly
                ? renderSettingsRow({
                    label: store.t("dev_tools.backup_row_label"),
                    description: store.t("dev_tools.backup_row_desc"),
                    control: html`<button type="button" @click=${() => void store.tools.exportBackup(store.activeSubentryId)} class="btn btn-secondary btn-compact">${store.t("action.download_backup")}</button>`,
                  })
                : nothing}
            </div>
            ${!isBleOnly
              ? html`<details
                  class="sub-collapsible"
                  @toggle=${(ev: Event) => { handleDeveloperTelemetryDrawerToggle(store, (ev.currentTarget as HTMLDetailsElement).open, isOffline); }}
                >
                  <summary>${store.t("card.developer_telemetry")}</summary>
                  <div class="card-content">
                    <div class="settings-list">
                      ${weatherSimPref ? renderBoundSettingRow(store, "weather_sim_condition", { binding: { kind: "device", pref: weatherSimPref } }) : nothing}
                      ${renderSwitchRow({
                        id: "dev-telemetry-profiler",
                        label: store.t("dev_tools.profiler_label"),
                        description: store.t("dev_tools.profiler_desc"),
                        disabled:
                          isOffline ||
                          !store.can("devices.operate") ||
                          store.entity.isDeviceActionPending("set_profiler_on") ||
                          store.entity.isDeviceActionPending("set_profiler_off"),
                        checked: profilerOn,
                        onChange: (checked) => void store.entity.runDeviceAction(checked ? "set_profiler_on" : "set_profiler_off"),
                      })}
                      ${renderSettingsRow({
                        id: "row-refresh-telemetry",
                        label: store.t("dev_tools.refresh_telemetry_label"),
                        description: store.t("dev_tools.refresh_telemetry_desc"),
                        control: html`<button type="button" id="btn-refresh-telemetry" ?disabled=${isOffline || !store.can("devices.operate")} @click=${() => void store.entity.runDeviceAction("request_telemetry", store.t("dev_tools.refresh_telemetry_toast"))} class="btn btn-secondary btn-compact">${store.t("action.refresh")}</button>`,
                      })}
                      ${batteryControlItems.map((it) => renderDeviceEntityRow(store, it))}
                    </div>
                    ${batterySensorItems.length || runtimeRows.length
                      ? html`<div class="kv-list">
                          ${batterySensorItems.map((it) => renderDeviceEntityRow(store, it))}
                          ${runtimeRows.map((row) => kv(row.label, row.code ? html`<code>${row.value}</code>` : row.value))}
                        </div>`
                      : nothing}
                  </div>
                </details>`
              : nothing}`,
          footerActions: hasOpenInHa
            ? html`<button type="button" id="btn-tools-open-in-ha" @click=${() => store.openDeviceInHa(isBleOnly)} class="btn btn-text">
                ${store.t(!isBleOnly && links.esphome_device_id ? "action.open_esphome_device" : "action.open_device_page")}
              </button>`
            : nothing,
        })}
      </div>

      <div class="column">
        ${!isBleOnly
          ? html`${renderCard({
                id: "card-device-security",
                title: store.t("card.perimeter_security"),
                subtitle: store.t("dev_tools.perimeter_subtitle"),
                contentClass: "settings-list",
                body: html`${renderSelectRow({
                    id: "cfg-security_pin_policy",
                    label: store.tPrefLabel("security_pin_policy"),
                    description: html`${store.t("dev_tools.pin_policy_desc_prefix")} <strong>${store.tPrefOption("security_pin_policy", effectivePinPolicy)}</strong>.`,
                    disabled: !canWriteDevices,
                    value: curPinPolicy,
                    rawOptions: localizedPinPolicyOptions,
                    onChange: (val) => store.entity.stageDeviceSetting("security_pin_policy", val, "cfg-security_pin_policy"),
                  })}
                  ${renderBoundSettingRow(store, "settings_access_policy", {
                    description: store.t("dev_system.settings_access_policy_desc"),
                    binding: { kind: "device" },
                  })}
                  ${pinRequiredWithoutPin
                    ? html`<div id="dev-pin-missing-alert" class="alert alert-warning"><div class="alert-body"><span>${store.t("dev_system.pin_required_warning")}</span></div></div>`
                    : nothing}
                  ${renderSettingsRow({
                    forId: "dev-security-pin-input",
                    label: store.t("dev_tools.security_pin_label"),
                    description: store.t("dev_tools.security_pin_desc"),
                    stacked: true,
                    control: html`<div class="input-action-row">
                      <span id="dev-security-pin-status" class="chip ${hasDevicePin ? "chip-success" : ""}">
                        ${store.t(hasDevicePin ? "status.device_pin_configured" : hasSystemPin ? "status.using_system_pin" : "status.pin_not_set")}
                      </span>
                      <input
                        type=${store.showDevicePin ? "text" : "password"}
                        id="dev-security-pin-input"
                        inputmode="numeric"
                        pattern="[0-9]*"
                        maxlength=${String(PROTOCOL_LIMITS.pin_max_digits)}
                        autocomplete="new-password"
                        aria-invalid=${devPinErr ? "true" : nothing}
                        aria-describedby=${devPinErr ? "dev-security-pin-error" : nothing}
                        placeholder=${store.t(hasDevicePin ? "dev_tools.pin_placeholder_replace" : "dev_tools.pin_placeholder_new")}
                        .value=${focusSafe(store.devicePinDraft)}
                        @input=${(ev: Event) => {
                          if (store.fieldErrors["dev-security-pin-input"]) store.clearFieldError("dev-security-pin-input");
                          store.devicePinDraft = (ev.currentTarget as HTMLInputElement).value;
                          store.host.requestUpdate();
                        }}
                      />
                      <button
                        type="button"
                        id="btn-toggle-dev-pin"
                        aria-pressed=${String(store.showDevicePin)}
                        aria-label=${store.t(store.showDevicePin ? "action.hide_pin" : "action.show_pin")}
                        @click=${() => { store.showDevicePin = !store.showDevicePin; store.host.requestUpdate(); }}
                        class="btn btn-secondary btn-compact pin-toggle-btn"
                      >
                        ${store.t(store.showDevicePin ? "action.hide_pin" : "action.show_pin")}
                      </button>
                      <button type="button" ?disabled=${!canAdminSecurity || store.pinBusy || !store.devicePinDraft.trim()} @click=${() => void store.tools.saveSecurityPin("device")} class="btn btn-primary btn-compact">${store.t("dev_tools.save_pin")}</button>
                      ${hasDevicePin
                        ? html`<button type="button" ?disabled=${!canAdminSecurity || store.pinBusy} @click=${() => store.tools.requestClearSecurityPin("device")} class="btn btn-danger btn-compact">${store.t("dev_tools.clear_pin")}</button>`
                        : html`<button type="button" id=${hasSystemPin ? "btn-manage-system-pin" : "btn-set-system-pin"} @click=${() => store.openSystemSection("system_tools", "card-perimeter-security")} class="btn btn-secondary btn-compact">${store.t(hasSystemPin ? "dev_tools.manage_system_pin" : "dev_tools.set_system_pin")}</button>`}
                    </div>
                    ${devPinErr ? html`<span id="dev-security-pin-error" class="field-error-text">${devPinErr}</span>` : nothing}`,
                  })}`,
              })}
              ${renderCard({
                id: "card-replace-hardware",
                heading: html`<h2 class="card-title">${store.t("card.replace_hardware")}</h2>`,
                contentClass: "stack",
                body: html`<p class="row-description">${store.t("card.replace_hardware_body")}</p>
                  <div class="input-action-row">
                    <button type="button" id="btn-reconfigure-hardware" @click=${() => store.openDeviceInHa(true)} class="btn btn-secondary">${store.t("dev_tools.reconfigure_in_ha")}</button>
                    <button type="button" id="btn-download-device-backup" ?disabled=${!store.can("backup.manage")} @click=${() => void store.tools.exportBackup(store.activeSubentryId)} class="btn btn-text">${store.t("action.download_backup")}</button>
                  </div>`,
              })}`
          : nothing}

        ${renderCard({
          heading: html`<h2 class="card-title">${store.t("card.danger_zone")}</h2>`,
          danger: true,
          contentClass: "settings-list",
          body: html`${renderSettingsRow({
              label: store.t("dev_tools.reset_defaults_label"),
              description: store.t(isBleOnly ? "confirm.reset_ble_tag.body" : "dev_tools.reset_defaults_desc"),
              control: html`<button type="button" ?disabled=${!canAdminSecurity} @click=${() => store.tools.openResetDeviceModal()} class="btn btn-danger">${store.t("dev_tools.reset_defaults_label")}</button>`,
            })}
            ${renderSettingsRow({
              label: store.t("dev_tools.remove_device_label"),
              description: store.t(isBleOnly ? "dev_tools.remove_ble_tag_desc" : "dev_tools.remove_device_desc"),
              control: html`<button type="button" ?disabled=${!canAdminSecurity} @click=${() => store.tools.requestRemoveDevice(store.activeSubentryId, data?.title || cfg.device_slug || store.t("devices.col_device"))} class="btn btn-danger">${store.t("dev_tools.remove_device_label")}</button>`,
            })}`,
        })}
      </div>
    </div>
  </section>`;
}
