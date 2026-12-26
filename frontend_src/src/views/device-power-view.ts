/**
 * Device Power View (`power`, `D-014`, `D-027`, `D-036`, `D-066`, `D-068`, `D-091`):
 * - Column 1: Sleep & wake (`tap_to_wake`, `pickup_to_wake`, `battery_screen_timeout`,
 *   `docked_idle_timeout` always visible, `battery_hibernate_timeout`) + Power & battery telemetry.
 * - Column 2: Do not disturb & notifications (`do_not_disturb`, `notify_wake_policy`,
 *   `dnd_allow_critical`) + Bedtime mode (`bedtime_active`, `bedtime_display`, `bedtime_brightness`,
 *   `bedtime_mute_wake_word`, schedule).
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderDeviceOfflineBanner,
  renderPrefControlRow,
} from "../components/controls.js";
import { html, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";

const INTERACTIVE_BATTERY_DOMAINS = new Set([
  "button",
  "switch",
  "select",
  "number",
]);

export function renderDevicePowerView(store: StudioStore): TemplateResult {
  const data = store.state;
  const isStationary = data?.capabilities?.has_battery === false;

  const sleepPrefs = store.entity.getPrefs([
    "tap_to_wake",
    "pickup_to_wake",
    "battery_screen_timeout",
    "docked_idle_timeout",
    "battery_hibernate_timeout",
  ]);

  const dndPrefs = store.entity.getPrefs([
    "do_not_disturb",
    "notify_wake_policy",
    "dnd_allow_critical",
  ]);

  const bedtimeAllPrefs = store.entity.getPrefs([
    "bedtime_active",
    "bedtime_display",
    "bedtime_brightness",
    "bedtime_mute_wake_word",
    "bedtime_schedule",
    "bedtime_start_hour",
    "bedtime_end_hour",
  ]);
  const bedtimeScheduleOn = Boolean(
    bedtimeAllPrefs.find((p) => p.key === "bedtime_schedule")?.value,
  );
  const bedtimePrefs = bedtimeAllPrefs.filter(
    (p) =>
      bedtimeScheduleOn ||
      (p.key !== "bedtime_start_hour" && p.key !== "bedtime_end_hour"),
  );

  const batteryItems = store.entity.getSectionItems("battery");
  const batteryControlItems = batteryItems.filter((it) =>
    INTERACTIVE_BATTERY_DOMAINS.has(it.domain),
  );
  const batterySensorItems = batteryItems.filter(
    (it) => !INTERACTIVE_BATTERY_DOMAINS.has(it.domain),
  );
  const showBatteryCard = batteryItems.length > 0;

  const allEmpty =
    !sleepPrefs.length && !dndPrefs.length && !bedtimePrefs.length && !showBatteryCard;

  return html`<section id="view-power">
    ${renderDeviceOfflineBanner(store)}

    <div class="columns">
      <div class="column">
        ${sleepPrefs.length
          ? html`<div class="card" data-entity-card>
              <div class="card-header">
                <h2 class="card-title">${store.t("dev_power.card_sleep_wake")}</h2>
              </div>
              <div class="card-content settings-list">
                ${sleepPrefs.map((p) =>
                  renderPrefControlRow(
                    store,
                    p,
                    p.key === "docked_idle_timeout" && isStationary
                      ? store.t("dev_power.idle_screen_timeout_label")
                      : undefined,
                  ),
                )}
              </div>
            </div>`
          : allEmpty
            ? renderCard({
                title: store.t("view.power"),
                body: html`<p class="empty-state">${store.t("dev_power.empty")}</p>`,
              })
            : nothing}
        ${showBatteryCard
          ? renderCard({
              id: "card-power-battery",
              title: store.t("dev_power.card_power_battery"),
              contentClass: "stack",
              body: html`${batteryControlItems.length
                  ? html`<div class="settings-list">
                      ${batteryControlItems.map((it) => renderDeviceEntityRow(store, it))}
                    </div>`
                  : nothing}
                ${batterySensorItems.length
                  ? html`<div class="kv-list">
                      ${batterySensorItems.map((it) => renderDeviceEntityRow(store, it))}
                    </div>`
                  : nothing}`,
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
              body: html`${dndPrefs.map((p) => renderPrefControlRow(store, p))}`,
            })
          : nothing}
        ${bedtimePrefs.length
          ? renderCard({
              id: "card-bedtime-mode",
              handoffActive: store.isHandoffTarget("card-bedtime-mode"),
              title: store.t("dev_power.card_bedtime"),
              subtitle: store.t("dev_power.card_bedtime_subtitle"),
              contentClass: "settings-list",
              body: html`${bedtimePrefs.map((p) => renderPrefControlRow(store, p))}`,
            })
          : nothing}
      </div>
    </div>
  </section>`;
}
