/**
 * Entity Slot Lists, Native/Pref Control Row Adapters, & Quick Action Button Grid
 * (`components/controls/entity-adapters.ts`, `D-061`, `D-062`).
 */

import { t } from "../../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { CatalogChoice, EspHomeEntityItem } from "../../types.js";
import { compareLocaleText, entityLabel } from "../../utils/format.js";
import { renderSelectOptions, renderSvgIcon, renderTrashIconButton } from "./aria-helpers.js";
import { renderSortableList } from "./sortable-lists.js";

export interface EntitySlotListOptions {
  id: string;
  items: readonly string[];
  choices: readonly CatalogChoice[] | undefined;
  emptyOptionLabel: string;
  emptyStateText: string;
  selectAriaLabel: string;
  removeAriaLabel: string;
  slotLabel?: (idx: number) => string;
  slotMeta?: (item: string, idx: number) => TemplateResult | typeof nothing;
  extraActions?: (item: string, idx: number) => TemplateResult | typeof nothing;
  stacked?: boolean;
  disabled?: boolean | undefined;
  onReorder?: (fromIndex: number, toIndex: number) => void;
  onChange: (idx: number, value: string) => void;
  onRemove: (idx: number) => void;
}

export function renderEntitySlotList(opts: EntitySlotListOptions): TemplateResult {
  if (!opts.items.length) {
    return html`<div id=${opts.id} class="stack"><p class="empty-state">${opts.emptyStateText}</p></div>`;
  }
  const isDisabled = Boolean(opts.disabled);
  const renderSlotField = (val: string, idx: number, includeLabel = true): TemplateResult => html`<div class="stacked-field list-row-grow">
    ${includeLabel && opts.slotLabel ? html`<span class="field-label">${opts.slotLabel(idx)}</span>` : nothing}
    <select
      aria-label=${opts.selectAriaLabel}
      ?disabled=${isDisabled}
      .value=${live(val)}
      @change=${(ev: Event) => opts.onChange(idx, (ev.currentTarget as HTMLSelectElement).value)}
    >
      ${renderSelectOptions(opts.choices, val, opts.emptyOptionLabel)}
    </select>
    ${opts.slotMeta ? opts.slotMeta(val, idx) : nothing}
  </div>`;

  if (opts.onReorder && !isDisabled) {
    return renderSortableList({
      id: opts.id,
      items: opts.items,
      getKey: (val, idx) => (val ? `ent:${val}` : `empty:${idx}`),
      getLabel: (val, idx) => (opts.slotLabel ? opts.slotLabel(idx) : val || `${opts.selectAriaLabel} ${idx + 1}`),
      onReorder: opts.onReorder,
      renderHeader: opts.stacked
        ? (_val, idx) => (opts.slotLabel ? html`<span class="field-label">${opts.slotLabel(idx)}</span>` : nothing)
        : undefined,
      renderContent: (val, idx) => renderSlotField(val, idx, !opts.stacked),
      renderActions: (val, idx) => html`
        ${opts.extraActions ? opts.extraActions(val, idx) : nothing}
        ${renderTrashIconButton(opts.removeAriaLabel, () => opts.onRemove(idx), isDisabled)}
      `,
    });
  }

  return html`<div id=${opts.id} class="stack">
    ${opts.items.map(
      (val, idx) => html`<div class="list-row">
        ${renderSlotField(val, idx)}
        ${opts.extraActions ? opts.extraActions(val, idx) : nothing}
        ${renderTrashIconButton(opts.removeAriaLabel, () => opts.onRemove(idx), isDisabled)}
      </div>`,
    )}
  </div>`;
}

type QuickActionKind = "find_my" | "voice" | "screensaver" | "hibernate" | "restart" | "other";

const QUICK_ACTION_RANK: Record<QuickActionKind, number> = {
  find_my: 0,
  voice: 1,
  screensaver: 2,
  hibernate: 3,
  restart: 4,
  other: 5,
};

const QUICK_ACTION_PATHS: Record<QuickActionKind, string> = {
  find_my: "M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2m0 18a8 8 0 1 1 8-8 8 8 0 0 1-8 8m0-14a6 6 0 1 0 6 6 6 6 0 0 0-6-6m0 10a4 4 0 1 1 4-4 4 4 0 0 1-4 4m0-6a2 2 0 1 0 2 2 2 2 0 0 0-2-2Z",
  voice: "M12 2a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V5a3 3 0 0 1 3-3m7 9c0 3.53-2.61 6.44-6 6.93V21h-2v-3.07c-3.39-.49-6-3.4-6-6.93h2a5 5 0 0 0 10 0h2Z",
  screensaver: "M20 3H4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h6v2H7v2h10v-2h-3v-2h6a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2m0 13H4V5h16v11M11.2 6.8a3.8 3.8 0 1 0 2.4 6 3.5 3.5 0 0 1-2.4-6m5.3-.6.65 1.65 1.65.65-1.65.65-.65 1.65-.65-1.65-1.65-.65 1.65-.65.65-1.65Z",
  hibernate: "M16.56 5.44l-1.45 1.45A5.969 5.969 0 0 1 18 12a6 6 0 0 1-6 6 6 6 0 0 1-6-6c0-2.17 1.16-4.06 2.88-5.12L7.44 5.44A7.961 7.961 0 0 0 4 12a8 8 0 0 0 8 8 8 8 0 0 0 8-8c0-2.72-1.36-5.12-3.44-6.56M13 3h-2v10h2V3Z",
  restart: "M17.65 6.35A7.958 7.958 0 0 0 12 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08A5.99 5.99 0 0 1 12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35Z",
  other: "M7 2h10l-3.5 7H17l-7 13v-8H6l1-12Z",
};

function quickActionKind(item: EspHomeEntityItem): QuickActionKind {
  const nameLow = (item.name || "").toLowerCase();
  const idTail = item.entity_id.includes(".")
    ? (item.entity_id.split(".", 2)[1] ?? item.entity_id).toLowerCase()
    : item.entity_id.toLowerCase();
  if (item.device_class === "identify" || nameLow.includes("find my") || idTail.endsWith("find_my_device") || idTail.includes("_find_my")) return "find_my";
  if (item.device_class === "restart" || nameLow.includes("restart") || idTail.endsWith("_actions_restart_device")) return "restart";
  if (nameLow.includes("screensaver") || idTail.includes("screensaver")) return "screensaver";
  if (nameLow.includes("hibernate") || idTail.includes("hibernate")) return "hibernate";
  if (nameLow.includes("voice") || nameLow.includes("assist") || idTail.includes("trigger_voice") || idTail.includes("trigger_va")) return "voice";
  return "other";
}

export function sortQuickActionButtons(items: readonly EspHomeEntityItem[]): EspHomeEntityItem[] {
  return items.toSorted((a, b) => {
    const diff = QUICK_ACTION_RANK[quickActionKind(a)] - QUICK_ACTION_RANK[quickActionKind(b)];
    return diff !== 0 ? diff : compareLocaleText(`${a.name || ""} ${a.entity_id}`, `${b.name || ""} ${b.entity_id}`);
  });
}

export function renderQuickActionGrid(
  store: StudioStore,
  buttons: readonly EspHomeEntityItem[],
  forceDisabled = false,
): TemplateResult | typeof nothing {
  if (!buttons.length) return nothing;
  const overlay = store.localeOverlay;
  const canOperate = store.can("devices.operate");
  return html`<div class="quick-action-grid" role="group" aria-label=${t("card.quick_actions", undefined, overlay)}>
    ${sortQuickActionButtons(buttons).map((item) => {
      const kind = quickActionKind(item);
      const label = entityLabel(item.name || item.entity_id);
      const buttonUnavailable = forceDisabled || !canOperate || String(item.state ?? "") === "unavailable";
      const toastMsg =
        kind === "restart"
          ? t("sync.restarting_device", undefined, overlay)
          : kind === "hibernate"
            ? t("sync.hibernating_device", undefined, overlay)
            : t("sync.triggered_action", { label }, overlay);
      return html`<button
        type="button"
        data-entity-id=${item.entity_id}
        ?disabled=${buttonUnavailable}
        @click=${() => {
          if (item.device_command) void store.entity.runDeviceAction(item.device_command, toastMsg);
          else void store.entity.espAction(item.entity_id, "press", undefined, toastMsg);
        }}
        class="btn btn-secondary quick-action-btn"
      >${renderSvgIcon(QUICK_ACTION_PATHS[kind])}<span>${label}</span></button>`;
    })}
  </div>`;
}
