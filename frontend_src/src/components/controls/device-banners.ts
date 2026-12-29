/**
 * Shared Device Offline Banner & Home Assistant Entity Row Renderer (`components/controls/device-banners.ts`).
 *
 * Extracted from `views/device-overview-view.ts` so all `views/device-*-view.ts` modules
 * import strictly downward from `components/controls/*` with zero horizontal view-to-view edges.
 */

import { formatHaEntityState, type StudioTranslationKey } from "../../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { EspHomeEntityItem } from "../../types.js";
import { entityLabel, fmtNumber } from "../../utils/format.js";
import { renderNativeControlRow } from "./entity-adapters.js";
import { renderSettingsRow } from "./rows.js";

/**
 * Shared calm offline / sleeping banner rendered at the top of Device views.
 */
export function renderDeviceOfflineBanner(store: StudioStore): TemplateResult | typeof nothing {
  const data = store.state;
  const cfg = data?.config || {};
  if (cfg.kind === "ble_tag") return nothing;
  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  if (curDevEntry?.is_online !== false) return nothing;
  const sleepExpected = Boolean(data?.live?.is_ble_sleep_expected);
  const hasBattery = data?.capabilities?.has_battery ?? curDevEntry?.has_battery;
  const titleKey: StudioTranslationKey = sleepExpected
    ? "offline.device_sleeping_title"
    : hasBattery === false
      ? "offline.device_banner_title_mains"
      : "offline.device_banner_title";
  return html`<div
    id="device-offline-banner"
    role="region"
    aria-label=${store.t(titleKey)}
    class="alert offline-banner"
  >
    <div class="offline-banner-body">
      <strong>${store.t(titleKey)}</strong>
      <span>${store.t("offline.device_banner_body")}</span>
    </div>
    <span class="chip">
      ${sleepExpected ? store.t("status.sleeping") : store.t("status.offline")}
    </span>
  </div>`;
}

/**
 * Shared warning banner rendered on Device Overview & Device Tools when
 * `live.firmware_outdated` is true (reported `proto_rev < min_protocol_rev`).
 */
export function renderFirmwareOutdatedBanner(
  store: StudioStore,
): TemplateResult | typeof nothing {
  const data = store.state;
  const cfg = data?.config || {};
  if (cfg.kind === "ble_tag") return nothing;
  const live = data?.live;
  if (!live?.firmware_outdated) return nothing;
  const reported =
    live.proto_rev !== null && live.proto_rev !== undefined
      ? String(live.proto_rev)
      : String(live.core_rev || "").trim();
  const required = data?.system_info?.min_protocol_rev
    ? String(data.system_info.min_protocol_rev)
    : "";
  const bodyText =
    reported && required
      ? store.t("firmware.outdated_banner_detail", { reported, required })
      : required
        ? store.t("firmware.outdated_banner_min", { required })
        : store.t("firmware.outdated_banner_body");
  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  const isOffline = curDevEntry?.is_online === false;
  const canInstall = Boolean(live.fw_update_available && live.fw_update_entity);
  return html`<div
    id="device-firmware-outdated-banner"
    role="region"
    aria-label=${store.t("status.firmware_update_required")}
    class="alert alert-warning"
  >
    <div class="alert-body">
      <strong>${store.t("status.firmware_update_required")}</strong>
      <span>${bodyText}</span>
    </div>
    ${reported ? html`<span class="chip chip-warning">${reported}</span>` : nothing}
    ${canInstall
      ? html`<button
          type="button"
          ?disabled=${isOffline}
          @click=${() => void store.entity.triggerHeaderFirmwareUpdate()}
          class="btn btn-primary btn-compact"
        >
          ${store.t("shell.install_update")}
        </button>`
      : html`<button
          type="button"
          @click=${() => store.openDeviceInHa(false)}
          class="btn btn-secondary btn-compact"
        >
          ${store.t("action.open_esphome_device")}
        </button>`}
  </div>`;
}

/**
 * Formats Home Assistant entity `select` options and sensor states via `formatHaEntityState`,
 * while delegating switch, number, button, and update controls to `renderNativeControlRow`.
 */
export function renderDeviceEntityRow(
  store: StudioStore,
  item: EspHomeEntityItem,
  description?: string,
): TemplateResult {
  if (
    item.domain === "switch" ||
    item.domain === "number" ||
    item.domain === "button" ||
    item.domain === "update"
  ) {
    return renderNativeControlRow(store, item, description);
  }

  const label = entityLabel(item.name || item.entity_id);
  const st = String(item.state ?? "");
  const unavailable = st === "unavailable" || st === "unknown";

  if (item.domain === "select") {
    const opts = item.options || [];
    const hasCurrentOpt = opts.includes(st);
    const onChange = (ev: Event): void => {
      void store.entity.espSelect(item.entity_id, (ev.currentTarget as HTMLSelectElement).value);
    };
    return renderSettingsRow({
      label,
      control: html`<select aria-label=${label} ?disabled=${unavailable} .value=${live(st)} @change=${onChange}>
        ${!hasCurrentOpt && (unavailable || st !== "")
          ? html`<option value=${st} .selected=${live(true)} disabled>
              ${unavailable ? store.t("common.unknown") : formatHaEntityState(store.hass, item.entity_id, st)}
            </option>`
          : nothing}
        ${opts.map(
          (opt) =>
            html`<option value=${opt} .selected=${live(opt === st)}>
              ${formatHaEntityState(store.hass, item.entity_id, opt)}
            </option>`,
        )}
      </select>`,
    });
  }

  const displayVal = unavailable
    ? store.t("common.unknown")
    : item.unit && Number.isFinite(Number(st))
      ? `${fmtNumber(Number(st), store.hass)} ${item.unit}`
      : formatHaEntityState(store.hass, item.entity_id, st);

  return html`<div class="kv-row">
    <span>${label}</span>
    <strong>${displayVal}</strong>
  </div>`;
}
