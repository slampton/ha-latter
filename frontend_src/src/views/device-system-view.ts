/**
 * Device System View (`system`, `D-027`, `D-064`, `D-066`, `D-090`):
 * - Column 1: Diagnostics + collapsed Developer & telemetry drawer + `ESPHome device` / `Device page`.
 * - Column 2: Perimeter security policy, on-device Settings access policy, & write-only PIN
 *   (`focusSafe` + `requestClearSecurityPin`), Replace hardware (lossless Home Assistant
 *   Reconfigure + `Download backup`), & Danger zone.
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderDeviceOfflineBanner,
  renderFirmwareOutdatedBanner,
  renderPrefControlRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../components/controls.js";
import { PROTOCOL_LIMITS } from "../constants.js";
import { localizedSecurityPinPolicyOptions, t } from "../i18n/index.js";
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

const INTERACTIVE_ENTITY_DOMAINS = new Set([
  "update",
  "button",
  "switch",
  "select",
  "number",
]);

function isValidTelemetryState(val: unknown): val is string {
  const s = String(val ?? "").trim();
  return s !== "" && s !== "unknown" && s !== "unavailable";
}

function isInternalNetworkBlobEntity(it: EspHomeEntityItem): boolean {
  return it.key === "rpc_outbox" || it.entity_id.endsWith("_system_rpc_outbox");
}

const SUMMARY_DUPLICATE_KEYS = new Set([
  "wifi_signal",
  "wi_fi_signal",
  "ip_address",
  "mac_address",
  "firmware_version",
  "latter_core",
  "core_rev",
]);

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
  if (mins < 60) {
    const remSec = secs % 60;
    return remSec > 0 ? `${mins}m ${remSec}s` : `${mins}m`;
  }
  const hours = Math.floor(mins / 60);
  if (hours < 24) {
    const remMin = mins % 60;
    return remMin > 0 ? `${hours}h ${remMin}m` : `${hours}h`;
  }
  const days = Math.floor(hours / 24);
  const remHr = hours % 24;
  return remHr > 0 ? `${days}d ${remHr}h` : `${days}d`;
}

export function parseDeviceRuntimeTelemetryRows(
  telemetry: DeviceRuntimeTelemetry | null | undefined,
  hass?: HomeAssistant | null,
  overlay?: Readonly<Record<string, string>> | null,
): DiagnosticsTelemetryRow[] {
  if (!telemetry || typeof telemetry !== "object") return [];
  const rows: DiagnosticsTelemetryRow[] = [];

  const ramFree = telemetry.int_ram_free_kb;
  const ramMin = telemetry.int_ram_min_kb;
  const ramLargest = telemetry.int_ram_largest_kb;
  if (
    (ramFree !== null && ramFree !== undefined && Number.isFinite(Number(ramFree))) ||
    (ramMin !== null && ramMin !== undefined && Number.isFinite(Number(ramMin))) ||
    (ramLargest !== null && ramLargest !== undefined && Number.isFinite(Number(ramLargest)))
  ) {
    const fmtKb = (v: number | null | undefined): string =>
      v !== null && v !== undefined && Number.isFinite(Number(v))
        ? fmtNumber(Number(v), hass, 0)
        : "—";
    rows.push({
      label: t("dev_tools.telem_int_ram", undefined, overlay),
      value: `${fmtKb(ramFree)} / ${fmtKb(ramMin)} / ${fmtKb(ramLargest)} KB`,
    });
  }

  const psramMin = telemetry.psram_min_kb;
  if (psramMin !== null && psramMin !== undefined && Number.isFinite(Number(psramMin)) && Number(psramMin) > 0) {
    rows.push({
      label: t("dev_tools.telem_psram_min", undefined, overlay),
      value: `${fmtNumber(Number(psramMin), hass, 0)} KB`,
    });
  }

  if (typeof telemetry.ble_active === "boolean") {
    rows.push({
      label: t("dev_tools.telem_ble_beacon", undefined, overlay),
      value: telemetry.ble_active
        ? t("common.active", undefined, overlay)
        : t("common.disabled", undefined, overlay),
    });
  }

  const link = telemetry.link;
  if (link && typeof link === "object" && !Array.isArray(link)) {
    const upRaw = link.up_s;
    if (upRaw !== undefined && upRaw !== null && Number.isFinite(Number(upRaw))) {
      rows.push({
        label: t("dev_tools.telem_uptime", undefined, overlay),
        value: formatTelemetryDuration(Number(upRaw)),
      });
    }
    const rstRaw = typeof link.rst === "string" ? link.rst.trim() : "";
    if (rstRaw) {
      rows.push({
        label: t("dev_tools.telem_last_reset", undefined, overlay),
        value: rstRaw,
        code: true,
      });
    }
    const discRaw = link.disc;
    if (discRaw !== undefined && discRaw !== null && Number.isFinite(Number(discRaw))) {
      const btoNum = Number(link.bto ?? 0);
      const btoSuffix =
        Number.isFinite(btoNum) && btoNum > 0
          ? t("dev_tools.telem_beacon_timeouts", { count: fmtNumber(btoNum, hass, 0) }, overlay)
          : "";
      rows.push({
        label: t("dev_tools.telem_wifi_disc", undefined, overlay),
        value: `${fmtNumber(Number(discRaw), hass, 0)}${btoSuffix}`,
      });
    }
    const rssiAvg = link.rssi_avg;
    const rssiMin = link.rssi_min;
    if (
      rssiAvg !== undefined &&
      rssiAvg !== null &&
      rssiMin !== undefined &&
      rssiMin !== null &&
      Number.isFinite(Number(rssiAvg)) &&
      Number.isFinite(Number(rssiMin))
    ) {
      rows.push({
        label: t("dev_tools.telem_wifi_avg_min", undefined, overlay),
        value: `${fmtNumber(Number(rssiAvg), hass, 0)} / ${fmtNumber(Number(rssiMin), hass, 0)} dBm`,
      });
    }
    const haRaw = link.ha;
    if (haRaw !== undefined && haRaw !== null && Number.isFinite(Number(haRaw))) {
      const gapNum = Number(link.gap_s ?? 0);
      const gapSuffix =
        Number.isFinite(gapNum) && gapNum > 0
          ? t("dev_tools.telem_max_gap", { duration: formatTelemetryDuration(gapNum) }, overlay)
          : "";
      rows.push({
        label: t("dev_tools.telem_ha_sessions", undefined, overlay),
        value: `${fmtNumber(Number(haRaw), hass, 0)}${gapSuffix}`,
      });
    }
    const nvsW = link.nvs_w;
    const nvsE = link.nvs_e;
    const nvsMax = link.nvs_max_ms;
    if (
      nvsW !== undefined &&
      nvsW !== null &&
      Number.isFinite(Number(nvsW)) &&
      Number.isFinite(Number(nvsE ?? 0)) &&
      Number.isFinite(Number(nvsMax ?? 0))
    ) {
      rows.push({
        label: t("dev_tools.telem_nvs_writes", undefined, overlay),
        value: t(
          "dev_tools.telem_nvs_value",
          {
            writes: fmtNumber(Number(nvsW), hass, 0),
            erases: fmtNumber(Number(nvsE ?? 0), hass, 0),
            maxMs: fmtNumber(Number(nvsMax ?? 0), hass, 0),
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
  if (
    lastMs !== undefined &&
    nowMs >= lastMs &&
    nowMs - lastMs < DEV_TELEMETRY_REFRESH_DEBOUNCE_MS
  ) {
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

  const networkControlItems = networkItems.filter((it) =>
    INTERACTIVE_ENTITY_DOMAINS.has(it.domain),
  );
  const extraNetworkSensorItems = networkItems.filter(
    (it) =>
      !INTERACTIVE_ENTITY_DOMAINS.has(it.domain) &&
      !isInternalNetworkBlobEntity(it) &&
      !isSummaryDuplicateNetworkEntity(it),
  );
  const batteryControlItems = batteryItems.filter((it) =>
    INTERACTIVE_ENTITY_DOMAINS.has(it.domain),
  );
  const batterySensorItems = batteryItems.filter(
    (it) => !INTERACTIVE_ENTITY_DOMAINS.has(it.domain),
  );

  const findSectionState = (items: readonly EspHomeEntityItem[], key: string): string => {
    const match = items.find((it) => it.key === key || it.entity_id.endsWith(`_${key}`));
    return isValidTelemetryState(match?.state) ? String(match?.state).trim() : "";
  };
  const findNetworkState = (key: string): string => findSectionState(networkItems, key);
  const findBatteryState = (key: string): string => findSectionState(batteryItems, key);

  const winRow = (curDevEntry?.ble_survey_rows || []).find((r) => r.is_winner);
  const bleWinningRssi =
    curDevEntry?.ble_winning_rssi !== null && curDevEntry?.ble_winning_rssi !== undefined
      ? Number(curDevEntry.ble_winning_rssi)
      : winRow && winRow.effective_rssi !== null && winRow.effective_rssi !== undefined
        ? Number(winRow.effective_rssi)
        : null;
  let signalText = store.t("common.unknown");
  if (!isBleOnly) {
    if (curDevEntry?.wifi_rssi !== null && curDevEntry?.wifi_rssi !== undefined) {
      signalText = `${fmtNumber(curDevEntry.wifi_rssi, store.hass, 0)} dBm`;
    } else {
      const rawWifi =
        findNetworkState("wi_fi_signal") ||
        findNetworkState("wifi_signal");
      if (rawWifi) {
        signalText = Number.isFinite(Number(rawWifi))
          ? `${fmtNumber(Number(rawWifi), store.hass, 0)} dBm`
          : rawWifi;
      }
    }
  } else if (bleWinningRssi !== null && Number.isFinite(bleWinningRssi)) {
    signalText = `${fmtNumber(bleWinningRssi, store.hass, 0)} dBm`;
  }

  const hasBattery = Boolean(
    data?.capabilities?.has_battery || curDevEntry?.has_battery || batterySensorItems.length,
  );
  const rawBattLevelState = findBatteryState("battery_level");
  const rawBattLevel =
    curDevEntry?.battery_level !== null &&
    curDevEntry?.battery_level !== undefined &&
    Number.isFinite(Number(curDevEntry.battery_level))
      ? Number(curDevEntry.battery_level)
      : rawBattLevelState !== "" && Number.isFinite(Number(rawBattLevelState))
        ? Number(rawBattLevelState)
        : null;
  const batteryParts: string[] = [];
  if (rawBattLevel !== null) {
    batteryParts.push(fmtPercent(rawBattLevel, store.hass));
  }
  const rawBattVolt = findBatteryState("battery_voltage");
  if (rawBattVolt !== "" && Number.isFinite(Number(rawBattVolt))) {
    batteryParts.push(`${fmtNumber(Number(rawBattVolt), store.hass, 2)} V`);
  }
  const rawChargeState = findBatteryState("battery_charge_state");
  if (rawChargeState) {
    batteryParts.push(rawChargeState);
  } else if (curDevEntry?.is_charging) {
    batteryParts.push(store.t("status.charging"));
  } else if (curDevEntry?.is_usb_connected) {
    batteryParts.push(store.t("status.plugged_in"));
  } else if (rawBattLevel !== null) {
    batteryParts.push(store.t("status.on_battery"));
  }
  const batterySummaryText =
    batteryParts.length > 0 ? batteryParts.join(" • ") : store.t("common.unknown");

  const rawSw = String(
    live.device_sw_version || esp?.device?.sw_version || findNetworkState("firmware_version") || "",
  ).replace(/^v/i, "");
  const fwVersionText = rawSw ? `v${rawSw}` : store.t("common.unknown");
  const modelText = curDevEntry?.model_label || esp?.device?.model || store.t("common.unknown");
  const ipStr = curDevEntry?.ip_address || findNetworkState("ip_address") || "";
  const macStr = esp?.device?.mac || findNetworkState("mac_address") || "";
  const resolvedMaPlayer = String(live.resolved_ma_player || "").trim();
  const maLinkSource = String(live.ma_link_source || "").trim();
  const maUnmatched = live.ma_link_matched === false;
  const showMaDiagRow = !isBleOnly && (Boolean(resolvedMaPlayer) || maUnmatched);
  const maSourceLabel =
    maLinkSource === "sendspin"
      ? store.t("dev_audio.ma_source_sendspin")
      : maLinkSource === "device_registry"
        ? store.t("dev_audio.ma_source_device_registry")
        : maLinkSource === "mac"
          ? store.t("dev_audio.ma_source_mac")
          : maLinkSource === "model"
            ? store.t("dev_audio.ma_source_model")
            : maLinkSource === "direct"
              ? store.t("dev_audio.ma_source_direct")
              : maLinkSource === "manual"
                ? store.t("dev_audio.ma_source_manual")
                : store.t("dev_audio.ma_source_auto");

  const weatherSimPref = store.entity.getPref("weather_sim_condition");
  const runtimeRows = parseDeviceRuntimeTelemetryRows(
    live.telemetry,
    store.hass,
    store.localeOverlay,
  );
  const profilerOn = Boolean(live.telemetry?.profiler_on);
  const hasDeveloperDrawer = !isBleOnly;

  const curPinPolicy = String(cfg.security_pin_policy || "auto");
  const effectivePinPolicy = live.effective_security_pin_policy || curPinPolicy;
  const effectivePinPolicyLabel = store.tPrefOption(
    "security_pin_policy",
    effectivePinPolicy,
  );
  const localizedPinPolicyOptions = localizedSecurityPinPolicyOptions((k, vars) =>
    store.t(k, vars),
  ).map((opt) => ({
    value: opt.value,
    label: store.tPrefOption("security_pin_policy", opt.value) || opt.label,
  }));
  const canAdminSecurity = store.can("security.admin");
  const canWriteDevices = store.can("devices.write");
  const settingsAccessPref = store.entity.getPref("settings_access_policy");
  const settingsAccessSpec = store.entity.getPrefSpec("settings_access_policy");
  const settingsAccessOptions =
    settingsAccessPref?.options && settingsAccessPref.options.length > 0
      ? settingsAccessPref.options
      : settingsAccessSpec?.options && settingsAccessSpec.options.length > 0
        ? settingsAccessSpec.options
        : [];
  const curSettingsAccessPolicy = String(
    settingsAccessPref?.value ??
      cfg.settings_access_policy ??
      settingsAccessSpec?.default ??
      settingsAccessOptions[0] ??
      "",
  );
  const showSettingsAccessPolicy = !isBleOnly;
  const hasDevicePin = store.hasDeviceSecurityPin;
  const hasSystemPin = store.hasSystemSecurityPin;
  const hasPin = store.hasConfiguredSecurityPin;
  const devPinErr = store.fieldErrors["dev-security-pin-input"] || "";
  const pinRequiredWithoutPin =
    !hasPin &&
    (curPinPolicy === "require_pin" ||
      effectivePinPolicy === "require_pin" ||
      (showSettingsAccessPolicy && curSettingsAccessPolicy === "require_pin"));
  const hasOpenInHa = Boolean(links.esphome_device_id || links.latter_device_id);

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
          body: html`${networkControlItems.length
              ? html`<div class="settings-list">
                  ${networkControlItems.map((it) => renderDeviceEntityRow(store, it))}
                </div>`
              : nothing}
            <div class="kv-list">
              ${isBleOnly
                ? html`<div class="kv-row">
                      <span>${store.t("dev_tools.ble_signal")}</span>
                      <strong>${signalText}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${store.t("dev_tools.ble_target")}</span>
                      <strong>
                        ${cfg.ble_target_address
                          ? html`<code>${cfg.ble_target_address}</code>`
                          : store.t("common.unknown")}
                      </strong>
                    </div>`
                : html`<div class="kv-row">
                      <span>${store.t("dev_tools.model")}</span>
                      <strong>${modelText}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${store.t("dev_tools.esphome_node")}</span>
                      <strong>
                        <code id="diag-node-name">
                          ${data?.esphome?.device?.node_name ||
                          cfg.device_slug ||
                          store.t("common.unknown")}
                        </code>
                      </strong>
                    </div>
                    <div class="kv-row">
                      <span>${store.t("dev_tools.firmware_version")}</span>
                      <strong>${fwVersionText}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${store.t("dev_tools.firmware_core")}</span>
                      <strong id="diag-core-rev">
                        ${live.core_rev || store.t("common.unknown")}
                      </strong>
                    </div>
                    ${live.firmware_outdated
                      ? html`<div class="kv-row">
                          <span>${store.t("dev_tools.firmware_status")}</span>
                          <span id="diag-firmware-outdated-badge" class="chip chip-warning">
                            ${store.t("status.firmware_update_required")}
                          </span>
                        </div>`
                      : nothing}
                    <div class="kv-row">
                      <span>${store.t("dev_tools.wifi_signal")}</span>
                      <strong>${signalText}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${store.t("dev_tools.ip_address")}</span>
                      <strong>
                        ${ipStr ? html`<code>${ipStr}</code>` : store.t("common.unknown")}
                      </strong>
                    </div>
                    ${macStr
                      ? html`<div class="kv-row">
                          <span>${store.t("dev_tools.mac_address")}</span>
                          <strong><code>${macStr}</code></strong>
                        </div>`
                      : nothing}
                    ${hasBattery
                      ? html`<div id="diag-battery-row" class="kv-row">
                          <span>${store.t("dev_tools.battery")}</span>
                          <strong>${batterySummaryText}</strong>
                        </div>`
                      : nothing}
                    ${showMaDiagRow
                      ? html`<div id="diag-ma-player-row" class="kv-row">
                          <span>${store.t("dev_tools.ma_builtin_link")}</span>
                          ${resolvedMaPlayer
                            ? html`<strong>
                                <code>${resolvedMaPlayer}</code> (${maSourceLabel})
                              </strong>`
                            : html`<span class="chip chip-warning">
                                ${store.t("dev_tools.ma_unmatched")}
                              </span>`}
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
                    control: html`<button
                      type="button"
                      @click=${() => void store.tools.downloadDeviceDiagnostics()}
                      class="btn btn-secondary btn-compact"
                    >
                      ${store.t("action.download_diagnostics")}
                    </button>`,
                  })
                : nothing}
              ${isBleOnly
                ? renderSettingsRow({
                    label: store.t("dev_tools.backup_row_label"),
                    description: store.t("dev_tools.backup_row_desc"),
                    control: html`<button
                      type="button"
                      @click=${() => void store.tools.exportBackup(store.activeSubentryId)}
                      class="btn btn-secondary btn-compact"
                    >
                      ${store.t("action.download_backup")}
                    </button>`,
                  })
                : nothing}
            </div>
            ${hasDeveloperDrawer
              ? html`<details
                  class="sub-collapsible"
                  @toggle=${(ev: Event) => {
                    handleDeveloperTelemetryDrawerToggle(
                      store,
                      (ev.currentTarget as HTMLDetailsElement).open,
                      isOffline,
                    );
                  }}
                >
                  <summary>${store.t("card.developer_telemetry")}</summary>
                  <div class="card-content">
                    <div class="settings-list">
                      ${weatherSimPref ? renderPrefControlRow(store, weatherSimPref) : nothing}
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
                        onChange: (checked) =>
                          void store.entity.runDeviceAction(
                            checked ? "set_profiler_on" : "set_profiler_off",
                          ),
                      })}
                      ${renderSettingsRow({
                        id: "row-refresh-telemetry",
                        label: store.t("dev_tools.refresh_telemetry_label"),
                        description: store.t("dev_tools.refresh_telemetry_desc"),
                        control: html`<button
                          type="button"
                          id="btn-refresh-telemetry"
                          ?disabled=${isOffline || !store.can("devices.operate")}
                          @click=${() =>
                            void store.entity.runDeviceAction(
                              "request_telemetry",
                              store.t("dev_tools.refresh_telemetry_toast"),
                            )}
                          class="btn btn-secondary btn-compact"
                        >
                          ${store.t("action.refresh")}
                        </button>`,
                      })}
                      ${batteryControlItems.map((it) => renderDeviceEntityRow(store, it))}
                    </div>
                    ${batterySensorItems.length || runtimeRows.length
                      ? html`<div class="kv-list">
                          ${batterySensorItems.map((it) => renderDeviceEntityRow(store, it))}
                          ${runtimeRows.map(
                            (row) => html`<div class="kv-row">
                              <span>${row.label}</span>
                              <strong>
                                ${row.code ? html`<code>${row.value}</code>` : row.value}
                              </strong>
                            </div>`,
                          )}
                        </div>`
                      : nothing}
                  </div>
                </details>`
              : nothing}`,
          footerActions: hasOpenInHa
            ? html`<button
                type="button"
                id="btn-tools-open-in-ha"
                @click=${() => store.openDeviceInHa(isBleOnly)}
                class="btn btn-text"
              >
                ${!isBleOnly && links.esphome_device_id
                  ? store.t("action.open_esphome_device")
                  : store.t("action.open_device_page")}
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
                    description: html`${store.t("dev_tools.pin_policy_desc_prefix")}
                      <strong>${effectivePinPolicyLabel}</strong>.`,
                    disabled: !canWriteDevices,
                    value: curPinPolicy,
                    rawOptions: localizedPinPolicyOptions,
                    onChange: (val) =>
                      store.entity.stageDeviceSetting(
                        "security_pin_policy",
                        val,
                        "cfg-security_pin_policy",
                      ),
                  })}
                  ${showSettingsAccessPolicy
                    ? renderSelectRow({
                        id: "cfg-settings_access_policy",
                        label: store.tPrefLabel(
                          "settings_access_policy",
                          settingsAccessSpec?.label,
                        ),
                        description: store.t("dev_system.settings_access_policy_desc"),
                        disabled: !canWriteDevices,
                        value: settingsAccessOptions.includes(curSettingsAccessPolicy)
                          ? curSettingsAccessPolicy
                          : settingsAccessOptions[0] || "open",
                        rawOptions: settingsAccessOptions.map((opt) => ({
                          value: opt,
                          label: store.tPrefOption("settings_access_policy", opt),
                        })),
                        onChange: (val) =>
                          store.entity.stageDeviceSetting(
                            "settings_access_policy",
                            val,
                            "cfg-settings_access_policy",
                          ),
                      })
                    : nothing}
                  ${pinRequiredWithoutPin
                    ? html`<div id="dev-pin-missing-alert" class="alert alert-warning">
                        <div class="alert-body">
                          <span>${store.t("dev_system.pin_required_warning")}</span>
                        </div>
                      </div>`
                    : nothing}
                  ${renderSettingsRow({
                    forId: "dev-security-pin-input",
                    label: store.t("dev_tools.security_pin_label"),
                    description: store.t("dev_tools.security_pin_desc"),
                    stacked: true,
                    control: html`<div class="input-action-row">
                      <span
                        id="dev-security-pin-status"
                        class="chip ${hasDevicePin ? "chip-success" : ""}"
                      >
                        ${hasDevicePin
                          ? store.t("status.device_pin_configured")
                          : hasSystemPin
                            ? store.t("status.using_system_pin")
                            : store.t("status.pin_not_set")}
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
                        placeholder=${hasDevicePin
                          ? store.t("dev_tools.pin_placeholder_replace")
                          : store.t("dev_tools.pin_placeholder_new")}
                        .value=${focusSafe(store.devicePinDraft)}
                        @input=${(ev: Event) => {
                          if (store.fieldErrors["dev-security-pin-input"]) {
                            store.clearFieldError("dev-security-pin-input");
                          }
                          store.devicePinDraft = (ev.currentTarget as HTMLInputElement).value;
                          store.host.requestUpdate();
                        }}
                      />
                      <button
                        type="button"
                        id="btn-toggle-dev-pin"
                        aria-pressed=${String(store.showDevicePin)}
                        aria-label=${store.showDevicePin
                          ? store.t("action.hide_pin")
                          : store.t("action.show_pin")}
                        @click=${() => {
                          store.showDevicePin = !store.showDevicePin;
                          store.host.requestUpdate();
                        }}
                        class="btn btn-secondary btn-compact pin-toggle-btn"
                      >
                        ${store.showDevicePin
                          ? store.t("action.hide_pin")
                          : store.t("action.show_pin")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${!canAdminSecurity || store.pinBusy || !store.devicePinDraft.trim()}
                        @click=${() => void store.tools.saveSecurityPin("device")}
                        class="btn btn-primary btn-compact"
                      >
                        ${store.t("dev_tools.save_pin")}
                      </button>
                      ${hasDevicePin
                        ? html`<button
                            type="button"
                            ?disabled=${!canAdminSecurity || store.pinBusy}
                            @click=${() => store.tools.requestClearSecurityPin("device")}
                            class="btn btn-danger btn-compact"
                          >
                            ${store.t("dev_tools.clear_pin")}
                          </button>`
                        : html`<button
                            type="button"
                            id=${hasSystemPin ? "btn-manage-system-pin" : "btn-set-system-pin"}
                            @click=${() =>
                              store.openSystemSection("system_tools", "card-perimeter-security")}
                            class="btn btn-secondary btn-compact"
                          >
                            ${hasSystemPin
                              ? store.t("dev_tools.manage_system_pin")
                              : store.t("dev_tools.set_system_pin")}
                          </button>`}
                    </div>
                    ${devPinErr
                      ? html`<span id="dev-security-pin-error" class="field-error-text">
                          ${devPinErr}
                        </span>`
                      : nothing}`,
                  })}`,
              })}
              ${renderCard({
                id: "card-replace-hardware",
                heading: html`<h2 class="card-title">${store.t("card.replace_hardware")}</h2>`,
                contentClass: "stack",
                body: html`<p class="row-description">
                    ${store.t("card.replace_hardware_body")}
                  </p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      id="btn-reconfigure-hardware"
                      @click=${() => store.openDeviceInHa(true)}
                      class="btn btn-secondary"
                    >
                      ${store.t("dev_tools.reconfigure_in_ha")}
                    </button>
                    <button
                      type="button"
                      id="btn-download-device-backup"
                      ?disabled=${!store.can("backup.manage")}
                      @click=${() => void store.tools.exportBackup(store.activeSubentryId)}
                      class="btn btn-text"
                    >
                      ${store.t("action.download_backup")}
                    </button>
                  </div>`,
              })}`
          : nothing}

        ${renderCard({
          heading: html`<h2 class="card-title">${store.t("card.danger_zone")}</h2>`,
          danger: true,
          contentClass: "settings-list",
          body: html`${renderSettingsRow({
              label: store.t("dev_tools.reset_defaults_label"),
              description: isBleOnly
                ? store.t("confirm.reset_ble_tag.body")
                : store.t("dev_tools.reset_defaults_desc"),
              control: html`<button
                type="button"
                ?disabled=${!canAdminSecurity}
                @click=${() => store.tools.openResetDeviceModal()}
                class="btn btn-danger"
              >
                ${store.t("dev_tools.reset_defaults_label")}
              </button>`,
            })}
            ${renderSettingsRow({
              label: store.t("dev_tools.remove_device_label"),
              description: isBleOnly
                ? store.t("dev_tools.remove_ble_tag_desc")
                : store.t("dev_tools.remove_device_desc"),
              control: html`<button
                type="button"
                ?disabled=${!canAdminSecurity}
                @click=${() =>
                  store.tools.requestRemoveDevice(
                    store.activeSubentryId,
                    data?.title || cfg.device_slug || store.t("devices.col_device"),
                  )}
                class="btn btn-danger"
              >
                ${store.t("dev_tools.remove_device_label")}
              </button>`,
            })}`,
        })}
      </div>
    </div>
  </section>`;
}
