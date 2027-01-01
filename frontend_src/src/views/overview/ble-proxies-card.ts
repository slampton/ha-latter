/**
 * Device Overview — Nearby BLE Proxies Card (`views/overview/ble-proxies-card.ts`, `D-109`).
 */

import { renderCard } from "../../components/controls.js";
import { html, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { BleSurveyRow, SystemDeviceEntry } from "../../types.js";
import {
  compareLocaleText,
  fmtAgo,
  fmtDistance,
  fmtNumber,
  rssiToPercent,
} from "../../utils/format.js";

const PRIMARY_PROXY_LIMIT = 5;

function isFiniteNum(v: unknown): boolean {
  return v !== null && v !== undefined && Number.isFinite(Number(v));
}

function sortSurveyRows(store: StudioStore, rows: readonly BleSurveyRow[]): BleSurveyRow[] {
  return [...rows].toSorted((a, b) => {
    if (Boolean(a.is_winner) !== Boolean(b.is_winner)) return a.is_winner ? -1 : 1;
    if ((a.is_fresh !== false) !== (b.is_fresh !== false)) return a.is_fresh !== false ? -1 : 1;
    const aRssi = isFiniteNum(a.effective_rssi) ? Number(a.effective_rssi) : -999;
    const bRssi = isFiniteNum(b.effective_rssi) ? Number(b.effective_rssi) : -999;
    if (aRssi !== bRssi) return bRssi - aRssi;
    return compareLocaleText(
      a.area_name || a.scanner_name || a.scanner_source || "",
      b.area_name || b.scanner_name || b.scanner_source || "",
      store.hass,
    );
  });
}

export function renderOverviewBleProxiesCard(
  store: StudioStore,
  opts: { curDevEntry: SystemDeviceEntry | undefined },
): TemplateResult {
  const sortedRows = sortSurveyRows(store, opts.curDevEntry?.ble_survey_rows || []);
  const primaryRows = sortedRows.slice(0, PRIMARY_PROXY_LIMIT);
  const extraRows = sortedRows.slice(PRIMARY_PROXY_LIMIT);

  const renderProxyRow = (row: BleSurveyRow): TemplateResult => {
    const areaLabel = row.area_name || row.scanner_name || row.scanner_source || store.t("common.unknown");
    const proxyLabel = row.scanner_name || row.scanner_source || "";
    const hasRssi = isFiniteNum(row.effective_rssi);
    const rssiNum = hasRssi ? Number(row.effective_rssi) : null;
    const rssiText = hasRssi ? `${fmtNumber(rssiNum, store.hass, 0)} dBm` : store.t("signal.no_reading");
    const distPart = isFiniteNum(row.distance_m) ? ` • ~${fmtDistance(Number(row.distance_m), store.hass)}` : "";
    const metaParts: string[] = [];
    if (proxyLabel && proxyLabel.toLowerCase() !== areaLabel.toLowerCase()) metaParts.push(proxyLabel);
    if (isFiniteNum(row.age_seconds)) {
      metaParts.push(`${fmtAgo(Number(row.age_seconds), store.hass)}${row.is_fresh === false ? store.t("presence_sys.stale_suffix") : ""}`);
    } else if (row.is_fresh === false) {
      metaParts.push(store.t("presence_sys.stale_suffix").trim());
    }
    const sigStyle = `--signal-pct:${hasRssi ? rssiToPercent(rssiNum) : 0}%`;

    return html`<div class="ble-proxy-row">
      <div class="ble-proxy-row-head">
        <span class="ble-proxy-row-title">
          <span class=${row.is_winner ? "status-dot online" : "status-dot"} aria-hidden="true"></span>
          <span>${areaLabel}</span>
          ${row.is_winner ? html`<span class="chip chip-primary">${store.t("dev_overview.closest_badge")}</span>` : nothing}
        </span>
        <span class="ble-proxy-row-metric">${rssiText}${distPart}</span>
      </div>
      ${metaParts.length > 0 ? html`<span class="ble-proxy-row-meta">${metaParts.join(" • ")}</span>` : nothing}
      ${hasRssi
        ? html`<span class="signal-track" aria-hidden="true"><span class="signal-fill${rssiNum !== null && rssiNum < -80 ? " low" : ""}" style=${sigStyle}></span></span>`
        : nothing}
    </div>`;
  };

  return renderCard({
    id: "card-ble-nearby-proxies",
    title: store.t("card.nearby_proxies"),
    headerActions:
      sortedRows.length > 0
        ? html`<span class="chip ${sortedRows.some((r) => r.is_winner) ? "chip-primary" : ""}">
            ${sortedRows.length === 1
              ? store.t("sys_overview.proxies_one")
              : store.t("sys_overview.proxies_many", { count: fmtNumber(sortedRows.length, store.hass, 0) })}
          </span>`
        : nothing,
    contentClass: "stack",
    body:
      sortedRows.length > 0
        ? html`${primaryRows.map(renderProxyRow)}
            ${extraRows.length > 0
              ? html`<details id="overview-more-proxies-drawer" class="sub-collapsible">
                  <summary>${store.t("dev_overview.more_proxies_drawer", { count: fmtNumber(extraRows.length, store.hass, 0) })}</summary>
                  <div class="card-content stack">${extraRows.map(renderProxyRow)}</div>
                </details>`
              : nothing}`
        : html`<div class="stack">
            <p class="empty-state">${store.t("dev_overview.no_nearby_proxies")}</p>
            <div class="input-action-row">
              <button type="button" @click=${() => store.switchView("presence")} class="btn btn-text btn-compact">${store.t("dev_overview.open_in_presence")}</button>
            </div>
          </div>`,
    footerActions:
      sortedRows.length > 0
        ? html`<button type="button" @click=${() => store.switchView("presence")} class="btn btn-text">${store.t("dev_overview.open_in_presence")}</button>`
        : nothing,
  });
}
