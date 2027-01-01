/**
 * Shared Device Offline Banner & Home Assistant Entity Row Renderer (`components/controls/device-banners.ts`).
 *
 * Extracted from `views/device-overview-view.ts` so all `views/device-*-view.ts` modules
 * import strictly downward from `components/controls/*` with zero horizontal view-to-view edges.
 */

import { formatHaEntityState, type StudioTranslationKey } from "../../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { EspHomeEntityItem } from "../../types.js";
import { entityLabel, fmtNumber } from "../../utils/format.js";
import { isDeviceTime24h } from "./aria-helpers.js";
import { renderRangeControl, renderSettingsRow } from "./rows.js";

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
 * Renders Home Assistant / ESPHome entity rows across `switch`, `number`, `button`, `update`,
 * `select` (formatted via `formatHaEntityState`), and read-only sensor `kv-row` fallbacks.
 */
export function renderDeviceEntityRow(
  store: StudioStore,
  item: EspHomeEntityItem,
  description?: string,
): TemplateResult {
  const label = entityLabel(item.name || item.entity_id);
  const dom = item.domain;
  const st = String(item.state ?? "");
  const unavailable = st === "unavailable" || st === "unknown";
  const disabled = unavailable || !store.can("devices.operate");

  if (dom === "switch") {
    return renderSettingsRow({
      label,
      control: html`<input
        type="checkbox"
        role="switch"
        aria-label=${label}
        ?disabled=${disabled}
        .checked=${live(st === "on")}
        @change=${(ev: Event) => {
          const checked = (ev.currentTarget as HTMLInputElement).checked;
          void store.entity.espAction(item.entity_id, checked ? "turn_on" : "turn_off", checked ? "on" : "off");
        }}
        class="switch"
      />`,
    });
  }

  if (dom === "number") {
    const min = item.min ?? 0;
    const max = item.max ?? 100;
    const step = item.step ?? 1;
    const numVal = Number.isFinite(Number(st)) ? Number(st) : min;
    const commitNumber = (raw: number): void => void store.entity.espNumber(item.entity_id, raw);
    if (max - min <= 250) {
      return renderSettingsRow({
        label,
        ...(description ? { description } : {}),
        control: renderRangeControl({
          ariaLabel: label,
          value: numVal,
          min,
          max,
          step,
          unit: item.unit,
          is24h: isDeviceTime24h(store),
          disabled,
          hass: store.hass,
          onCommit: commitNumber,
        }),
      });
    }
    return renderSettingsRow({
      label,
      control: html`<input
          type="number"
          aria-label=${label}
          min=${String(min)}
          max=${String(max)}
          step=${String(step)}
          ?disabled=${disabled}
          .value=${focusSafe(String(numVal))}
          @change=${(ev: Event) => {
            const raw = Number((ev.currentTarget as HTMLInputElement).value);
            if (Number.isFinite(raw)) commitNumber(raw);
          }}
        />
        ${item.unit ? html`<span class="help-text">${item.unit}</span>` : nothing}`,
    });
  }

  if (dom === "button") {
    const buttonDisabled = st === "unavailable" || !store.can("devices.operate");
    const toastMsg = label.toLowerCase().includes("restart")
      ? store.t("sync.restarting_device")
      : store.t("sync.triggered_action", { label });
    return renderSettingsRow({
      label,
      control: html`<button
        type="button"
        ?disabled=${buttonDisabled}
        @click=${() => {
          if (item.device_command) void store.entity.runDeviceAction(item.device_command, toastMsg);
          else void store.entity.espAction(item.entity_id, "press", undefined, toastMsg);
        }}
        class="btn btn-secondary btn-compact"
      >${store.t("action.run")}</button>`,
    });
  }

  if (dom === "update") {
    const hasUpdate = !disabled && st === "on";
    const devs = store.state?.system_devices || [];
    const curDevEntry = devs.find((d) => d.subentry_id === store.activeSubentryId) || devs.find((d) => d.is_current);
    const statusText = disabled
      ? store.t("common.unknown")
      : hasUpdate
        ? store.t("status.update")
        : store.t("status.up_to_date");
    return renderSettingsRow({
      label,
      control: html`<span class="chip ${hasUpdate ? "chip-warning" : ""}">${statusText}</span>
        ${hasUpdate
          ? html`<button
              type="button"
              ?disabled=${curDevEntry?.is_online === false || !store.can("devices.operate")}
              @click=${() => void store.entity.espAction(item.entity_id, "install")}
              class="btn btn-primary btn-compact"
            >${store.t("action.install")}</button>`
          : nothing}`,
    });
  }

  if (dom === "select") {
    const opts = item.options || [];
    const hasCurrentOpt = opts.includes(st);
    const onChange = (ev: Event): void => {
      void store.entity.espSelect(item.entity_id, (ev.currentTarget as HTMLSelectElement).value);
    };
    return renderSettingsRow({
      label,
      control: html`<select aria-label=${label} ?disabled=${disabled} .value=${live(st)} @change=${onChange}>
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
