/**
 * World Clocks & Time App Configuration Helpers (`#latter-app-config-modal` `time`, `D-038`, `D-039`, `D-064`, `D-111`).
 */

import { MAX_WORLD_CLOCKS, PROTOCOL_LIMITS, WORLD_CLOCK_ZONES_CATALOG } from "../../constants.js";
import {
  isValidWorldClockZone,
  parseWorldClocksSpec,
  sanitizeClockLabel,
  serializeWorldClocksSpec,
  type WorldClockItemView,
} from "../../domain/world-clocks.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import { isImeSafeEnter } from "../controls/aria-helpers.js";
import { renderSettingsRow, renderSortableList, renderTrashIconButton } from "../controls.js";
import { renderBoundSettingRow } from "../settings-renderer.js";

export {
  parseWorldClocksSpec,
  sanitizeClockLabel,
  serializeWorldClocksSpec,
  type WorldClockItemView,
};

const TEXT_INPUT_DEBOUNCE_MS = 600;
const KNOWN_ZONE_SET = new Set(WORLD_CLOCK_ZONES_CATALOG.map((z) => z.iana));

function hostRenderRoot(store: StudioStore): ShadowRoot | null {
  return (store.host as unknown as { renderRoot?: ShadowRoot })?.renderRoot ?? null;
}

export function commitPendingWorldClock(store: StudioStore): boolean {
  if (!store.can("devices.write")) return false;
  const cfg = store.state?.config || {};
  const enabledWorldClocks = parseWorldClocksSpec(
    store.entity.getPref("world_clocks")?.value ?? cfg.world_clocks ?? "",
  );
  if (enabledWorldClocks.length >= MAX_WORLD_CLOCKS) return false;
  const root = hostRenderRoot(store);
  const newLabelEl = root?.getElementById("cfg-world_clock_new_label") as HTMLInputElement | null;
  const zoneSelEl = root?.getElementById("cfg-world_clocks_add") as HTMLSelectElement | null;
  const typedLabel = sanitizeClockLabel(newLabelEl?.value ?? store.worldClockNewLabel);
  const picked = (zoneSelEl?.value ?? store.worldClockNewZone).trim();
  if (!typedLabel || !isValidWorldClockZone(picked)) return false;
  if (enabledWorldClocks.some((it) => it.iana === picked && it.label.toLowerCase() === typedLabel.toLowerCase())) {
    return false;
  }
  store.worldClockNewLabel = "";
  store.worldClockNewZone = "";
  if (newLabelEl) newLabelEl.value = "";
  if (zoneSelEl) zoneSelEl.value = "";
  store.worldClockRowSeq += 1;
  store.worldClockRowKeys.push(`wc-${store.worldClockRowSeq}`);
  store.entity.stageDeviceSetting(
    "world_clocks",
    serializeWorldClocksSpec([...enabledWorldClocks, { label: typedLabel, iana: picked }]),
  );
  return true;
}

export function renderTimeAppConfigBody(store: StudioStore): TemplateResult {
  const canWrite = store.can("devices.write");
  const cfg = store.state?.config || {};
  const localClockLabelValue = sanitizeClockLabel(
    store.entity.getPref("local_clock_label")?.value ?? cfg.local_clock_label ?? "",
  );
  const enabledWorldClocks = parseWorldClocksSpec(
    store.entity.getPref("world_clocks")?.value ?? cfg.world_clocks ?? "",
  );
  const atWorldClockLimit = enabledWorldClocks.length >= MAX_WORLD_CLOCKS;

  while (store.worldClockRowKeys.length < enabledWorldClocks.length) {
    store.worldClockRowSeq += 1;
    store.worldClockRowKeys.push(`wc-${store.worldClockRowSeq}`);
  }
  if (store.worldClockRowKeys.length > enabledWorldClocks.length) {
    store.worldClockRowKeys.length = enabledWorldClocks.length;
  }

  const renderZoneOptions = (selectedIana: string): TemplateResult => html`
    ${selectedIana && !KNOWN_ZONE_SET.has(selectedIana)
      ? html`<option value=${selectedIana} .selected=${live(true)}>${selectedIana}</option>`
      : nothing}
    ${WORLD_CLOCK_ZONES_CATALOG.map(
      (z) => html`<option value=${z.iana} .selected=${live(z.iana === selectedIana)}>${z.label}</option>`,
    )}
  `;

  const updateWorldClocks = (nextItems: WorldClockItemView[], focusId?: string, debounceMs?: number): void => {
    store.entity.stageDeviceSetting("world_clocks", serializeWorldClocksSpec(nextItems), focusId, debounceMs);
  };

  const updateWorldClockItem = (
    idx: number,
    patch: Partial<WorldClockItemView>,
    focusId?: string,
    debounceMs?: number,
    trimLabel = true,
  ): void => {
    const prev = enabledWorldClocks[idx];
    if (!prev) return;
    const nextIana = (patch.iana ?? prev.iana).trim();
    if (!isValidWorldClockZone(nextIana)) return;
    const nextLabel =
      patch.label !== undefined ? sanitizeClockLabel(patch.label, PROTOCOL_LIMITS.clock_label_max_bytes, trimLabel) : prev.label;
    if (!nextLabel.trim()) return;
    const dup = enabledWorldClocks.some(
      (it, i) => i !== idx && it.iana === nextIana && it.label.toLowerCase() === nextLabel.trim().toLowerCase(),
    );
    if (dup) return;
    updateWorldClocks(
      enabledWorldClocks.map((it, i) => (i === idx ? { label: nextLabel.trim(), iana: nextIana } : { ...it })),
      focusId,
      debounceMs,
    );
  };

  const reorderWorldClocks = (fromIdx: number, toIdx: number): void => {
    if (!canWrite || fromIdx < 0 || toIdx < 0 || fromIdx >= enabledWorldClocks.length || toIdx >= enabledWorldClocks.length || fromIdx === toIdx) {
      return;
    }
    const next = [...enabledWorldClocks];
    const [picked] = next.splice(fromIdx, 1);
    if (!picked) return;
    next.splice(toIdx, 0, picked);
    if (store.worldClockRowKeys.length === enabledWorldClocks.length) {
      const [pickedKey] = store.worldClockRowKeys.splice(fromIdx, 1);
      if (pickedKey !== undefined) store.worldClockRowKeys.splice(toIdx, 0, pickedKey);
    }
    updateWorldClocks(next);
  };

  const onAddWorldClock = (): void => {
    if (!canWrite || atWorldClockLimit) return;
    const root = hostRenderRoot(store);
    const newLabelEl = root?.getElementById("cfg-world_clock_new_label") as HTMLInputElement | null;
    const zoneSelEl = root?.getElementById("cfg-world_clocks_add") as HTMLSelectElement | null;
    const typedLabel = sanitizeClockLabel(newLabelEl?.value ?? store.worldClockNewLabel);
    const picked = (zoneSelEl?.value ?? store.worldClockNewZone).trim();
    if (!typedLabel) {
      store.showToast(store.t("dialogs.toast_enter_city"), true);
      newLabelEl?.focus();
      return;
    }
    if (!isValidWorldClockZone(picked)) {
      store.showToast(store.t("dialogs.toast_select_tz"), true);
      zoneSelEl?.focus();
      return;
    }
    if (enabledWorldClocks.some((it) => it.iana === picked && it.label.toLowerCase() === typedLabel.toLowerCase())) {
      store.showToast(store.t("dialogs.toast_dup_world_clock"), true);
      return;
    }
    store.worldClockNewLabel = "";
    store.worldClockNewZone = "";
    if (newLabelEl) newLabelEl.value = "";
    if (zoneSelEl) zoneSelEl.value = "";
    store.worldClockRowSeq += 1;
    store.worldClockRowKeys.push(`wc-${store.worldClockRowSeq}`);
    updateWorldClocks([...enabledWorldClocks, { label: typedLabel, iana: picked }], "btn-world_clock_add");
  };

  const commitCityInput = (el: HTMLInputElement, idx: number, fallback: string, lblId: string, flush: boolean): void => {
    const cleaned = sanitizeClockLabel(el.value);
    if (!cleaned) {
      el.value = fallback;
      store.showToast(store.t("dialogs.toast_city_empty"), true);
      return;
    }
    el.value = cleaned;
    updateWorldClockItem(idx, { label: cleaned }, lblId);
    if (flush) void store.entity.flushAllPendingSettings();
  };

  return html`<div class="settings-list">
    ${renderBoundSettingRow(store, "time_format", {
      description: store.t("dev_interface.time_format_desc"),
      binding: { kind: "device", domId: "cfg-modal-time_format" },
    })}
    ${renderSettingsRow({
      id: "time-local-clock-label",
      label: store.t("dialogs.local_clock_label"),
      forId: "cfg-modal-local_clock_label",
      description: store.t("dialogs.local_clock_desc"),
      control: html`<input
        type="text"
        id="cfg-modal-local_clock_label"
        maxlength=${String(PROTOCOL_LIMITS.clock_label_max_bytes)}
        enterkeyhint="done"
        placeholder=${store.t("dialogs.optional_label_placeholder")}
        ?disabled=${!canWrite}
        .value=${focusSafe(localClockLabelValue)}
        @input=${(ev: Event) =>
          store.entity.stageDeviceSetting(
            "local_clock_label",
            sanitizeClockLabel((ev.currentTarget as HTMLInputElement).value, PROTOCOL_LIMITS.clock_label_max_bytes, false),
            "cfg-modal-local_clock_label",
            TEXT_INPUT_DEBOUNCE_MS,
          )}
        @change=${(ev: Event) => {
          const el = ev.currentTarget as HTMLInputElement;
          el.value = sanitizeClockLabel(el.value);
          store.entity.stageDeviceSetting("local_clock_label", el.value, "cfg-modal-local_clock_label");
        }}
        @keydown=${(ev: KeyboardEvent) => {
          if (!isImeSafeEnter(ev)) return;
          ev.preventDefault();
          const el = ev.currentTarget as HTMLInputElement;
          el.value = sanitizeClockLabel(el.value);
          store.entity.stageDeviceSetting("local_clock_label", el.value, "cfg-modal-local_clock_label");
          void store.entity.flushAllPendingSettings();
        }}
      />`,
    })}
    ${renderBoundSettingRow(store, "show_utc_clock", {
      label: store.t("dialogs.show_utc_label"),
      description: store.t("dialogs.show_utc_desc"),
      binding: { kind: "device", domId: "cfg-modal-show_utc_clock" },
    })}
    ${renderSettingsRow({
      id: "time-world-clocks",
      label: store.t("dialogs.world_clocks_label"),
      description: store.t("dialogs.world_clocks_desc"),
      stacked: true,
      control: html`<div class="stack">
        ${enabledWorldClocks.length > 0
          ? renderSortableList({
              id: "world-clocks-list",
              ariaLabel: store.t("dialogs.world_clocks_aria"),
              items: enabledWorldClocks,
              getKey: (_entry, idx) => store.worldClockRowKeys[idx] || `wc-row-${idx}`,
              getLabel: (entry) => entry.label,
              canMoveItem: () => canWrite,
              onReorder: reorderWorldClocks,
              overlay: store.localeOverlay,
              renderContent: (entry, idx) => {
                const lblId = `cfg-world_clock_${idx + 1}_label`;
                const zoneId = `cfg-world_clock_${idx + 1}_zone`;
                return html`<div class="list-row-main">
                  <div class="stacked-field">
                    <label for=${lblId}>${store.t("dialogs.world_clock_city_label", { index: idx + 1 })}</label>
                    <input
                      type="text"
                      id=${lblId}
                      maxlength=${String(PROTOCOL_LIMITS.clock_label_max_bytes)}
                      enterkeyhint="done"
                      placeholder=${store.t("dialogs.city_label_placeholder")}
                      ?disabled=${!canWrite}
                      .value=${focusSafe(entry.label)}
                      @input=${(ev: Event) => {
                        const liveVal = sanitizeClockLabel((ev.currentTarget as HTMLInputElement).value, PROTOCOL_LIMITS.clock_label_max_bytes, false);
                        if (liveVal.trim()) updateWorldClockItem(idx, { label: liveVal }, lblId, TEXT_INPUT_DEBOUNCE_MS, false);
                      }}
                      @change=${(ev: Event) => commitCityInput(ev.currentTarget as HTMLInputElement, idx, entry.label, lblId, false)}
                      @keydown=${(ev: KeyboardEvent) => {
                        if (!isImeSafeEnter(ev)) return;
                        ev.preventDefault();
                        commitCityInput(ev.currentTarget as HTMLInputElement, idx, entry.label, lblId, true);
                      }}
                    />
                  </div>
                  <div class="stacked-field">
                    <label for=${zoneId}>${store.t("dialogs.world_clock_zone_label", { index: idx + 1 })}</label>
                    <select
                      id=${zoneId}
                      ?disabled=${!canWrite}
                      .value=${live(entry.iana)}
                      @change=${(ev: Event) => updateWorldClockItem(idx, { iana: (ev.currentTarget as HTMLSelectElement).value }, zoneId)}
                    >
                      ${renderZoneOptions(entry.iana)}
                    </select>
                  </div>
                </div>`;
              },
              renderActions: (entry, idx) =>
                renderTrashIconButton(
                  store.t("action.remove_item", { item: `${entry.label} (${entry.iana})` }),
                  () => {
                    if (!canWrite) return;
                    if (idx >= 0 && idx < store.worldClockRowKeys.length) store.worldClockRowKeys.splice(idx, 1);
                    updateWorldClocks(enabledWorldClocks.filter((_, i) => i !== idx));
                  },
                  !canWrite,
                ),
            })
          : nothing}
        <div class="list-row">
          <div class="list-row-main">
            <div class="stacked-field">
              <label for="cfg-world_clock_new_label">${store.t("dialogs.new_city_label")}</label>
              <input
                type="text"
                id="cfg-world_clock_new_label"
                maxlength=${String(PROTOCOL_LIMITS.clock_label_max_bytes)}
                enterkeyhint="done"
                placeholder=${store.t("dialogs.city_label_placeholder")}
                ?disabled=${!canWrite || atWorldClockLimit}
                .value=${focusSafe(store.worldClockNewLabel)}
                @input=${(ev: Event) => {
                  store.worldClockNewLabel = (ev.currentTarget as HTMLInputElement).value;
                  store.host.requestUpdate();
                }}
                @keydown=${(ev: KeyboardEvent) => {
                  if (!isImeSafeEnter(ev)) return;
                  ev.preventDefault();
                  onAddWorldClock();
                }}
              />
            </div>
            <div class="stacked-field">
              <label for="cfg-world_clocks_add">${store.t("dialogs.add_time_zone")}</label>
              <select
                id="cfg-world_clocks_add"
                ?disabled=${!canWrite || atWorldClockLimit}
                .value=${live(store.worldClockNewZone)}
                @change=${(ev: Event) => {
                  store.worldClockNewZone = (ev.currentTarget as HTMLSelectElement).value;
                  store.host.requestUpdate();
                }}
              >
                <option value="" .selected=${live(!store.worldClockNewZone)}>
                  ${atWorldClockLimit ? store.t("dialogs.max_world_clocks") : store.t("dialogs.select_tz_placeholder")}
                </option>
                ${atWorldClockLimit ? nothing : renderZoneOptions(store.worldClockNewZone)}
              </select>
            </div>
          </div>
          <button
            type="button"
            id="btn-world_clock_add"
            ?disabled=${!canWrite || atWorldClockLimit}
            @click=${() => onAddWorldClock()}
            class="btn btn-primary"
          >
            ${store.t("action.add")}
          </button>
        </div>
      </div>`,
    })}
  </div>`;
}
