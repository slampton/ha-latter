/**
 * Device Overview — Timers & Alarms Card (`views/overview/timers-alarms-card.ts`).
 */

import {
  isDeviceTime24h,
  renderCard,
  renderSettingsRow,
} from "../../components/controls.js";
import { DEFAULT_ALARMS_SUMMARY, MAX_ALARM_SLOTS } from "../../constants.js";
import {
  type AlarmSlotView,
  formatClockDuration,
  parseAlarmsSummary,
  serializeAlarmsSummary,
} from "../../domain/alarms.js";
import { focusSafe, html, live, nothing, repeat, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { LiveTimerSlot } from "../../types.js";
import { compareLocaleText, fmtNumber, formatClockHhMm } from "../../utils/format.js";

interface AlarmRowKeyTracker {
  subentryId: string;
  keys: string[];
  seq: number;
}

const ALARM_ROW_KEYS_BY_STORE = new WeakMap<StudioStore, AlarmRowKeyTracker>();

function getAlarmRowTracker(store: StudioStore, count: number): AlarmRowKeyTracker {
  const subentryId = store.activeSubentryId || "";
  let tracker = ALARM_ROW_KEYS_BY_STORE.get(store);
  if (!tracker || tracker.subentryId !== subentryId) {
    tracker = { subentryId, keys: [], seq: 0 };
    ALARM_ROW_KEYS_BY_STORE.set(store, tracker);
  }
  while (tracker.keys.length < count) tracker.keys.push(`alarm-slot-${++tracker.seq}`);
  if (tracker.keys.length > count) tracker.keys.length = count;
  return tracker;
}

function computeSlotCountdownSec(store: StudioStore, slot: LiveTimerSlot): number {
  if (slot.running && slot.ends_at) {
    const endsMs = Date.parse(slot.ends_at);
    if (Number.isFinite(endsMs)) {
      return Math.max(0, Math.ceil((endsMs - store.liveClockNowMs) / 1000));
    }
  }
  return Math.max(0, Math.round(Number(slot.remaining_sec ?? slot.duration_sec ?? 0)));
}

export function renderOverviewTimersAlarmsCard(
  store: StudioStore,
  opts: { isBleOnly: boolean; isOffline: boolean },
): TemplateResult | typeof nothing {
  const { isBleOnly, isOffline } = opts;
  if (isBleOnly) return nothing;
  const data = store.state;
  const cfg = data?.config || {};
  const liveData = data?.live || {};

  const alarmsSummaryPref = store.entity.getPref("alarms_summary");
  const rawAlarms =
    alarmsSummaryPref?.value ?? (cfg.alarms_summary !== undefined ? cfg.alarms_summary : DEFAULT_ALARMS_SUMMARY);
  const alarmSlots = parseAlarmsSummary(rawAlarms);
  const rowTracker = getAlarmRowTracker(store, alarmSlots.length);

  const updateAlarmSlot = (idx: number, patch: Partial<AlarmSlotView>, focusId?: string): void => {
    const cur = alarmSlots[idx];
    if (!cur) return;
    const merged: AlarmSlotView = { ...cur, ...patch };
    if (!/^\d{2}:\d{2}$/.test(merged.time)) return;
    const next = alarmSlots.map((s, i) => (i === idx ? merged : { ...s }));
    store.entity.stageDeviceSetting("alarms_summary", serializeAlarmsSummary(next), focusId);
  };

  const addAlarmSlot = (): void => {
    if (alarmSlots.length >= MAX_ALARM_SLOTS) return;
    rowTracker.keys.push(`alarm-slot-${++rowTracker.seq}`);
    const next = [...alarmSlots.map((s) => ({ ...s })), { time: "08:00", enabled: false, recurrence: 0 }];
    store.entity.stageDeviceSetting("alarms_summary", serializeAlarmsSummary(next), `cfg-alarm_${next.length}_time`);
  };

  const removeAlarmSlot = (idx: number): void => {
    if (idx < 0 || idx >= alarmSlots.length) return;
    rowTracker.keys.splice(idx, 1);
    const next = alarmSlots.filter((_, i) => i !== idx).map((s) => ({ ...s }));
    store.entity.stageDeviceSetting("alarms_summary", serializeAlarmsSummary(next));
  };

  const rawTimerSlots = Array.isArray(liveData.timer_slots) ? liveData.timer_slots : [];
  const activeTimerSlots = rawTimerSlots
    .map((slot, idx) => ({ slot, idx }))
    .filter(({ slot }) =>
      Boolean(
        slot.running ||
          slot.paused ||
          (slot.running === undefined &&
            slot.paused === undefined &&
            (Number(slot.remaining_sec ?? slot.duration_sec ?? 0) > 0 || Boolean(slot.ends_at))),
      ),
    );
  const scalarTimerActive = Boolean(liveData.timer_running || liveData.timer_paused);
  const stopwatchActive = Boolean(liveData.stopwatch_running || liveData.stopwatch_paused);
  const enabledAlarmSlots = alarmSlots
    .filter((s) => s.enabled)
    .toSorted((a, b) => compareLocaleText(a.time, b.time, store.hass));
  const nextEnabledSlot = enabledAlarmSlots[0];
  const alarmsSummaryLabel = nextEnabledSlot
    ? store.t("dev_overview.alarms_enabled_summary", {
        count: fmtNumber(enabledAlarmSlots.length, store.hass, 0),
        nextTime: formatClockHhMm(nextEnabledSlot.time, isDeviceTime24h(store), store.hass),
      })
    : store.t("common.all_off");

  const alarmRecurrenceChoices: ReadonlyArray<{ value: number; label: string }> = [
    { value: 0, label: store.t("dev_overview.alarm_rec_daily") },
    { value: 1, label: store.t("dev_overview.alarm_rec_weekdays") },
    { value: 2, label: store.t("dev_overview.alarm_rec_weekends") },
    { value: 3, label: store.t("dev_overview.alarm_rec_once") },
  ];

  const canOperate = store.can("devices.operate");
  const canWriteDev = store.can("devices.write");
  const renderCancelTimerBtn = (includeId: boolean) => html`<button
    type="button"
    id=${includeId ? "btn-cancel-timer" : nothing}
    ?disabled=${isOffline || !canOperate}
    @click=${() => void store.entity.runDeviceAction("cancel_timer", store.t("dev_overview.cancelled_timer_toast"))}
    class="btn btn-secondary btn-compact"
  >
    ${store.t("dev_overview.cancel_timer")}
  </button>`;

  return renderCard({
    id: "card-device-timers-alarms",
    title: store.t("card.timers_alarms"),
    body: html`${liveData.alarm_ringing
        ? html`<div id="overview-ringing-alert" role="alert" class="alert alert-warning">
            <span>${store.t("dev_overview.ringing_alert_text")}</span>
            <button
              type="button"
              id="btn-dismiss-ringing"
              ?disabled=${isOffline || !canOperate}
              @click=${() => void store.entity.runDeviceAction("dismiss_ringing", store.t("dev_overview.dismissed_ringing_toast"))}
              class="btn btn-secondary btn-compact"
            >
              ${store.t("action.dismiss")}
            </button>
          </div>`
        : nothing}
      <div class="settings-list">
        ${activeTimerSlots.length > 0
          ? activeTimerSlots.map(({ slot, idx }, pos) =>
              renderSettingsRow({
                id: pos === 0 ? "overview-active-timer" : `overview-active-timer-${idx + 1}`,
                label: slot.label || store.t("timers.slot_fallback", { slot: idx + 1 }),
                control: html`<span class="chip ${slot.running ? "chip-primary" : ""}">
                    ${slot.running ? store.t("dev_overview.running") : store.t("dev_overview.paused")}
                  </span>
                  <strong class="kv-value">${formatClockDuration(computeSlotCountdownSec(store, slot))}</strong>
                  ${renderCancelTimerBtn(pos === 0)}`,
              }),
            )
          : renderSettingsRow({
              id: "overview-active-timer",
              label: store.t("dev_overview.active_timer_label"),
              description: scalarTimerActive ? undefined : store.t("dev_overview.no_active_timer"),
              control: scalarTimerActive
                ? html`<span class="chip ${liveData.timer_running ? "chip-primary" : ""}">
                      ${liveData.timer_running ? store.t("dev_overview.running") : store.t("dev_overview.paused")}
                    </span>
                    <strong class="kv-value">${formatClockDuration(store.activeTimerRemainingSec())}</strong>
                    ${renderCancelTimerBtn(true)}`
                : html`<span class="kv-value">${store.t("common.unknown")}</span>`,
            })}
        ${renderSettingsRow({
          id: "overview-stopwatch",
          label: store.t("dev_overview.stopwatch_label"),
          description: stopwatchActive ? undefined : store.t("dev_overview.not_running"),
          control: stopwatchActive
            ? html`<span class="chip ${liveData.stopwatch_running ? "chip-primary" : ""}">
                  ${liveData.stopwatch_running ? store.t("dev_overview.running") : store.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">${formatClockDuration(store.activeStopwatchElapsedSec())}</strong>
                <button
                  type="button"
                  id="btn-reset-stopwatch"
                  ?disabled=${isOffline || !canOperate}
                  @click=${() => void store.entity.runDeviceAction("reset_stopwatch", store.t("dev_overview.reset_stopwatch_toast"))}
                  class="btn btn-secondary btn-compact"
                >
                  ${store.t("dev_overview.reset_stopwatch")}
                </button>`
            : html`<span class="kv-value">${store.t("common.unknown")}</span>`,
        })}
        <details
          id="overview-alarms-drawer"
          class="sub-collapsible summary-row"
          ?open=${store.overviewAlarmsOpen}
          @toggle=${(ev: Event) => { store.overviewAlarmsOpen = (ev.currentTarget as HTMLDetailsElement).open; }}
        >
          <summary>
            <span class="row-label">${store.t("dev_overview.alarms_label")}</span>
            <span class="summary-row-end">
              <span id="overview-alarms-chip" class=${nextEnabledSlot ? "chip chip-primary" : "chip"}>${alarmsSummaryLabel}</span>
              <span class="summary-chevron" aria-hidden="true">▾</span>
            </span>
          </summary>
          <div id="overview-alarms" class="card-content stack">
            <p class="row-description">${store.t("dev_overview.alarms_desc")}</p>
            <div class="stack" role="group" aria-label=${store.t("dev_overview.alarms_group_aria")}>
              ${alarmSlots.length === 0
                ? html`<p class="row-description">${store.t("dev_overview.no_alarms_configured")}</p>`
                : repeat(
                    alarmSlots,
                    (_slot, idx) => rowTracker.keys[idx] ?? `alarm-slot-${idx}`,
                    (slot, idx) => {
                      const timeId = `cfg-alarm_${idx + 1}_time`;
                      const recId = `cfg-alarm_${idx + 1}_recurrence`;
                      const enId = `cfg-alarm_${idx + 1}_enabled`;
                      return html`<div class="list-row">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${timeId}>${store.t("dev_overview.alarm_time_label", { index: idx + 1 })}</label>
                            <input
                              type="time"
                              id=${timeId}
                              step="60"
                              ?disabled=${!canWriteDev}
                              .value=${focusSafe(slot.time)}
                              @change=${(ev: Event) => {
                                const val = (ev.currentTarget as HTMLInputElement).value;
                                if (val) updateAlarmSlot(idx, { time: val.slice(0, 5) }, timeId);
                              }}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${recId}>${store.t("dev_overview.alarm_schedule_label", { index: idx + 1 })}</label>
                            <select
                              id=${recId}
                              ?disabled=${!canWriteDev}
                              .value=${live(String(slot.recurrence))}
                              @change=${(ev: Event) => updateAlarmSlot(idx, { recurrence: Number((ev.currentTarget as HTMLSelectElement).value) }, recId)}
                            >
                              ${alarmRecurrenceChoices.map((opt) => html`<option value=${String(opt.value)} .selected=${live(opt.value === slot.recurrence)}>${opt.label}</option>`)}
                            </select>
                          </div>
                        </div>
                        <label for=${enId} class="inline-switch">
                          <span>${store.t("common.enabled")}</span>
                          <input
                            type="checkbox"
                            id=${enId}
                            ?disabled=${!canWriteDev}
                            .checked=${live(slot.enabled)}
                            @change=${(ev: Event) => updateAlarmSlot(idx, { enabled: (ev.currentTarget as HTMLInputElement).checked }, enId)}
                            role="switch"
                            class="switch"
                          />
                        </label>
                        <button type="button" ?disabled=${!canWriteDev} class="btn btn-secondary btn-compact" @click=${() => removeAlarmSlot(idx)}>${store.t("dev_overview.delete_alarm")}</button>
                      </div>`;
                    },
                  )}
              ${alarmSlots.length < MAX_ALARM_SLOTS
                ? html`<div><button type="button" id="btn-add-alarm" ?disabled=${!canWriteDev} class="btn btn-secondary btn-compact" @click=${() => addAlarmSlot()}>${store.t("dev_overview.add_alarm")}</button></div>`
                : nothing}
            </div>
          </div>
        </details>
      </div>`,
  });
}
