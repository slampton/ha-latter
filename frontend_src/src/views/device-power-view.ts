/**
 * Device Power View (`power`, `D-014`, `D-027`, `D-036`, `D-066`, `D-068`, `D-091`).
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderDeviceOfflineBanner,
} from "../components/controls.js";
import { renderBoundSettingRow } from "../components/settings-renderer.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import { html, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import type { DevicePrefItem } from "../types.js";

const INTERACTIVE_BATTERY_DOMAINS = new Set(["button", "switch", "select", "number"]);

const POWER_PREF_DESC_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  tap_to_wake: "dev_power.tap_to_wake_desc",
  pickup_to_wake: "dev_power.pickup_to_wake_desc",
  battery_screen_timeout: "dev_power.battery_screen_timeout_desc",
  battery_hibernate_timeout: "dev_power.battery_hibernate_timeout_desc",
  do_not_disturb: "dev_power.do_not_disturb_desc",
  bedtime_active: "dev_power.bedtime_mode_desc",
  bedtime_schedule: "dev_power.bedtime_schedule_desc",
  bedtime_display: "dev_power.bedtime_idle_display_desc",
};

export function renderDevicePowerView(store: StudioStore): TemplateResult {
  const isStationary = store.state?.capabilities?.has_battery === false;
  const sleepPrefs = store.entity.getPrefs([
    "tap_to_wake",
    "pickup_to_wake",
    "battery_screen_timeout",
    "docked_screen_timeout",
    "battery_hibernate_timeout",
  ]);
  const dndPrefs = store.entity.getPrefs(["do_not_disturb", "notify_wake_policy", "dnd_allow_critical"]);
  const bedtimeAllPrefs = store.entity.getPrefs([
    "bedtime_active",
    "bedtime_display",
    "bedtime_brightness",
    "bedtime_mute_wake_word",
    "bedtime_schedule",
    "bedtime_start_hour",
    "bedtime_end_hour",
  ]);
  const bedtimeScheduleOn = Boolean(bedtimeAllPrefs.find((p) => p.key === "bedtime_schedule")?.value);
  const bedtimePrefs = bedtimeAllPrefs.filter(
    (p) => bedtimeScheduleOn || (p.key !== "bedtime_start_hour" && p.key !== "bedtime_end_hour"),
  );

  const batteryItems = store.entity.getSectionItems("battery");
  const batteryControlItems = batteryItems.filter((it) => INTERACTIVE_BATTERY_DOMAINS.has(it.domain));
  const batterySensorItems = batteryItems.filter((it) => !INTERACTIVE_BATTERY_DOMAINS.has(it.domain));
  const allEmpty = !sleepPrefs.length && !dndPrefs.length && !bedtimePrefs.length && !batteryItems.length;
  const sleepGroup =
    store.entity.isDevicePrefManagedByGroup("docked_screen_timeout") ||
    store.entity.isDevicePrefManagedByGroup("tap_to_wake");

  const renderPowerPref = (p: DevicePrefItem) => {
    const descKey = POWER_PREF_DESC_KEYS[p.key];
    const description =
      p.key === "docked_screen_timeout"
        ? store.t(isStationary ? "dev_power.screen_off_timeout_desc" : "dev_power.docked_screen_timeout_desc")
        : descKey
          ? store.t(descKey)
          : undefined;
    return renderBoundSettingRow(store, p.key, {
      label: p.key === "docked_screen_timeout" && isStationary ? store.t("dev_power.screen_off_timeout_label") : undefined,
      description,
      binding: { kind: "device", pref: p },
    });
  };

  return html`<section id="view-power">
    ${renderDeviceOfflineBanner(store)}
    <div class="columns">
      <div class="column">
        ${sleepPrefs.length
          ? html`<div id="card-sleep-wake" class="card${store.isHandoffTarget("card-sleep-wake") ? " handoff-active" : ""}" data-entity-card>
              <div class="card-header">
                <div class="card-heading"><h2 class="card-title">${store.t("dev_power.card_sleep_wake")}</h2></div>
                ${sleepGroup
                  ? html`<div class="card-header-actions"><span class="group-managed-hint">${store.t("dev_common.managed_by_group", { group: sleepGroup })}</span></div>`
                  : nothing}
              </div>
              <div class="card-content settings-list">${sleepPrefs.map(renderPowerPref)}</div>
            </div>`
          : allEmpty
            ? renderCard({ title: store.t("view.power"), body: html`<p class="empty-state">${store.t("dev_power.empty")}</p>` })
            : nothing}
        ${batteryItems.length > 0
          ? renderCard({
              id: "card-power-battery",
              title: store.t("dev_power.card_power_battery"),
              contentClass: "stack",
              body: html`${batteryControlItems.length ? html`<div class="settings-list">${batteryControlItems.map((it) => renderDeviceEntityRow(store, it))}</div>` : nothing}
                ${batterySensorItems.length ? html`<div class="kv-list">${batterySensorItems.map((it) => renderDeviceEntityRow(store, it))}</div>` : nothing}`,
            })
          : nothing}
      </div>
      <div class="column">
        ${dndPrefs.length
          ? renderCard({
              id: "card-dnd-notifications",
              title: store.t("dev_power.card_dnd_notifications"),
              subtitle: store.t("dev_power.card_dnd_notifications_subtitle"),
              contentClass: "settings-list",
              body: html`${dndPrefs.map(renderPowerPref)}`,
            })
          : nothing}
        ${bedtimePrefs.length
          ? renderCard({
              id: "card-bedtime-mode",
              handoffActive: store.isHandoffTarget("card-bedtime-mode"),
              title: store.t("dev_power.card_bedtime"),
              subtitle: store.t("dev_power.card_bedtime_subtitle"),
              contentClass: "settings-list",
              body: html`${bedtimePrefs.map(renderPowerPref)}`,
            })
          : nothing}
      </div>
    </div>
  </section>`;
}
