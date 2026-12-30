/**
 * Cards & Auto-Described Settings / Select / Switch / Range / Hour-Select Rows
 * (`components/controls/rows.ts`, `D-014`, `D-015`, `D-062`, `D-070`).
 */

import { t } from "../../i18n/index.js";
import {
  Directive,
  directive,
  html,
  live,
  noChange,
  nothing,
  PartType,
  type PartInfo,
  type PropertyPart,
  type TemplateResult,
} from "../../lib/lit.js";
import type { CatalogChoice, HomeAssistant } from "../../types.js";
import {
  defaultLocaleTimeFormat,
  fmtNumber,
  formatHourSlot,
} from "../../utils/format.js";
import {
  autoWireDescribedBy,
  renderSelectOptions,
  resolveDescriptionId,
} from "./aria-helpers.js";

const ACTIVE_RANGE_DRAGS = new WeakMap<HTMLInputElement, number>();

export class RangeDragSafeDirective extends Directive {
  constructor(partInfo: PartInfo) {
    super(partInfo);
    if (partInfo.type !== PartType.PROPERTY) {
      throw new Error("rangeDragSafe() must be used on a property binding");
    }
  }

  render(value: string): string {
    return value;
  }

  override update(part: PropertyPart, [value]: [string]): unknown {
    const el = part.element as HTMLInputElement | null;
    if (el && ACTIVE_RANGE_DRAGS.has(el)) {
      return noChange;
    }
    if (el && el.value !== value) {
      el.value = value;
    }
    return noChange;
  }
}

export class RangeReadoutSafeDirective extends Directive {
  constructor(partInfo: PartInfo) {
    super(partInfo);
    if (partInfo.type !== PartType.PROPERTY) {
      throw new Error("rangeReadoutSafe() must be used on a property binding");
    }
  }

  render(text: string): string {
    return text;
  }

  override update(part: PropertyPart, [text]: [string]): unknown {
    const el = part.element as HTMLElement | null;
    const nextEl = el?.nextElementSibling as HTMLInputElement | null;
    if (nextEl && ACTIVE_RANGE_DRAGS.has(nextEl)) {
      return noChange;
    }
    if (el && el.textContent !== text) {
      el.textContent = text;
    }
    return noChange;
  }
}

const rangeDragSafe = directive(RangeDragSafeDirective);
const rangeReadoutSafe = directive(RangeReadoutSafeDirective);

function resolveRowDescId(opts: {
  descId?: string | undefined;
  forId?: string | undefined;
  id?: string | undefined;
  label?: string | undefined;
  scopeKey?: string | undefined;
  hasDescription: boolean;
}): string {
  return resolveDescriptionId({
    hasDescription: opts.hasDescription,
    ...(opts.descId !== undefined ? { descId: opts.descId } : {}),
    ...(opts.forId !== undefined ? { forId: opts.forId } : {}),
    ...(opts.id !== undefined ? { id: opts.id } : {}),
    ...(opts.label !== undefined ? { label: opts.label } : {}),
    ...(opts.scopeKey !== undefined ? { scopeKey: opts.scopeKey } : {}),
  });
}

export interface CardRenderOptions {
  id?: string | undefined;
  title?: string | undefined;
  heading?: TemplateResult | undefined;
  subtitle?: string | undefined;
  headerActions?: TemplateResult | typeof nothing | undefined;
  footerActions?: TemplateResult | typeof nothing | undefined;
  contentClass?: string | undefined;
  danger?: boolean | undefined;
  handoffActive?: boolean | undefined;
  body: unknown;
}

export function renderCard(opts: CardRenderOptions): TemplateResult {
  const headingEl = opts.heading ?? html`<h2 class="card-title">${opts.title || ""}</h2>`;
  const headerInner =
    opts.subtitle || (opts.headerActions && opts.headerActions !== nothing)
      ? html`<div class="card-heading">
            ${headingEl}
            ${opts.subtitle ? html`<p class="card-subtitle">${opts.subtitle}</p>` : nothing}
          </div>
          ${opts.headerActions && opts.headerActions !== nothing
            ? html`<div class="card-header-actions">${opts.headerActions}</div>`
            : nothing}`
      : headingEl;
  const contentCls = opts.contentClass ? `card-content ${opts.contentClass}` : "card-content";
  return html`<div id=${opts.id || nothing} class="card${opts.danger ? " danger" : ""}${opts.handoffActive ? " handoff-active" : ""}">
    <div class="card-header">${headerInner}</div>
    <div class=${contentCls}>${opts.body}</div>
    ${opts.footerActions && opts.footerActions !== nothing
      ? html`<div class="card-actions">${opts.footerActions}</div>`
      : nothing}
  </div>`;
}

export interface SettingsRowOptions {
  id?: string | undefined;
  label?: string | undefined;
  labelHtml?: TemplateResult | undefined;
  forId?: string | undefined;
  description?: string | TemplateResult | typeof nothing | undefined;
  descId?: string | undefined;
  scopeKey?: string | undefined;
  stacked?: boolean | undefined;
  control: unknown;
}

export function renderSettingsRow(opts: SettingsRowOptions): TemplateResult {
  const hasDescription = Boolean(opts.description && opts.description !== nothing);
  const resolvedDescId = resolveRowDescId({
    descId: opts.descId,
    forId: opts.forId,
    id: opts.id,
    label: opts.label,
    scopeKey: opts.scopeKey,
    hasDescription,
  });
  const labelEl =
    opts.labelHtml ??
    (opts.forId
      ? html`<label for=${opts.forId} class="row-label">${opts.label || ""}</label>`
      : html`<span class="row-label">${opts.label || ""}</span>`);
  return html`<div id=${opts.id || nothing} class="settings-row${opts.stacked ? " stacked" : ""}">
    <div class="settings-row-text">
      ${labelEl}
      ${hasDescription
        ? html`<p id=${resolvedDescId} class="row-description">${opts.description}</p>`
        : nothing}
    </div>
    <div class="settings-row-control" ${resolvedDescId ? autoWireDescribedBy(resolvedDescId) : nothing}>
      ${opts.control}
    </div>
  </div>`;
}

export interface SelectRowOptions {
  rowId?: string | undefined;
  id?: string | undefined;
  label: string;
  ariaLabel?: string | undefined;
  description?: string | TemplateResult | typeof nothing | undefined;
  descId?: string | undefined;
  scopeKey?: string | undefined;
  disabled?: boolean | undefined;
  value: string | null | undefined;
  choices?: readonly CatalogChoice[] | undefined;
  emptyOptionLabel?: string | undefined;
  includeEmptyOption?: boolean | undefined;
  rawOptions?: ReadonlyArray<{ value: string; label: string; disabled?: boolean }> | undefined;
  onChange: (value: string) => void;
}

export function renderSelectRow(opts: SelectRowOptions): TemplateResult {
  const cur = String(opts.value ?? "");
  const resolvedDescId = resolveRowDescId({
    descId: opts.descId,
    forId: opts.id,
    id: opts.rowId,
    label: opts.label,
    scopeKey: opts.scopeKey,
    hasDescription: Boolean(opts.description && opts.description !== nothing),
  });
  return renderSettingsRow({
    id: opts.rowId,
    label: opts.label,
    forId: opts.id,
    description: opts.description,
    descId: resolvedDescId || undefined,
    scopeKey: opts.scopeKey,
    control: html`<select
      id=${opts.id || nothing}
      aria-label=${opts.id ? nothing : opts.ariaLabel || opts.label}
      aria-describedby=${resolvedDescId || nothing}
      ?disabled=${Boolean(opts.disabled)}
      .value=${live(cur)}
      @change=${(ev: Event) => opts.onChange((ev.currentTarget as HTMLSelectElement).value)}
    >
      ${opts.rawOptions
        ? opts.rawOptions.map(
            (o) =>
              html`<option value=${o.value} ?disabled=${Boolean(o.disabled)} .selected=${live(o.value === cur)}>
                ${o.label}
              </option>`,
          )
        : renderSelectOptions(
            opts.choices,
            cur,
            opts.emptyOptionLabel,
            undefined,
            opts.includeEmptyOption ?? true,
          )}
    </select>`,
  });
}

export interface SwitchRowOptions {
  rowId?: string | undefined;
  id?: string | undefined;
  label: string;
  ariaLabel?: string | undefined;
  description?: string | TemplateResult | typeof nothing | undefined;
  descId?: string | undefined;
  scopeKey?: string | undefined;
  disabled?: boolean | undefined;
  checked: boolean;
  onChange: (checked: boolean) => void;
}

export function renderSwitchRow(opts: SwitchRowOptions): TemplateResult {
  const resolvedDescId = resolveRowDescId({
    descId: opts.descId,
    forId: opts.id,
    id: opts.rowId,
    label: opts.label,
    scopeKey: opts.scopeKey,
    hasDescription: Boolean(opts.description && opts.description !== nothing),
  });
  return renderSettingsRow({
    id: opts.rowId,
    label: opts.label,
    forId: opts.id,
    description: opts.description,
    descId: resolvedDescId || undefined,
    scopeKey: opts.scopeKey,
    control: html`<input
      type="checkbox"
      id=${opts.id || nothing}
      role="switch"
      aria-label=${opts.id ? nothing : opts.ariaLabel || opts.label}
      aria-describedby=${resolvedDescId || nothing}
      ?disabled=${Boolean(opts.disabled)}
      .checked=${live(opts.checked)}
      @change=${(ev: Event) => opts.onChange((ev.currentTarget as HTMLInputElement).checked)}
      class="switch"
    />`,
  });
}

export interface RangeControlOptions {
  id?: string | undefined;
  ariaLabel?: string | undefined;
  ariaDescribedBy?: string | undefined;
  value: number;
  min: number;
  max: number;
  step?: number | undefined;
  unit?: string | undefined;
  is24h?: boolean | undefined;
  maximumFractionDigits?: number | undefined;
  formatValue?: ((value: number) => string) | undefined;
  disabled?: boolean | undefined;
  hass?: HomeAssistant | null | undefined;
  onCommit: (value: number) => void;
  onInput?: ((value: number) => void) | undefined;
}

export function renderRangeControl(opts: RangeControlOptions): TemplateResult {
  const step = opts.step ?? 1;
  const maxFrac = opts.maximumFractionDigits ?? (Number.isInteger(step) ? 0 : 1);
  const isHourSlot = opts.unit === ":00";
  const resolvedIs24h = opts.is24h ?? defaultLocaleTimeFormat(opts.hass).startsWith("24");
  const unitSuffix =
    !isHourSlot && opts.unit ? (opts.unit === "%" ? "%" : ` ${opts.unit}`) : "";
  const formatVal = (v: number): string =>
    opts.formatValue
      ? opts.formatValue(v)
      : isHourSlot
        ? formatHourSlot(v, resolvedIs24h, opts.hass)
        : `${fmtNumber(v, opts.hass, maxFrac)}${unitSuffix}`;
  const initialText = formatVal(opts.value);

  const handlePointerDown = (ev: Event): void => {
    const inp = ev.currentTarget as HTMLInputElement;
    const raw = Number(inp.value);
    ACTIVE_RANGE_DRAGS.set(inp, Number.isFinite(raw) ? raw : opts.value);
  };

  const handleEndDrag = (ev: Event): void => {
    const inp = ev.currentTarget as HTMLInputElement;
    ACTIVE_RANGE_DRAGS.delete(inp);
  };

  const handleLiveInput = (ev: Event): void => {
    const inp = ev.currentTarget as HTMLInputElement;
    const raw = Number(inp.value);
    if (!Number.isFinite(raw)) return;
    if (ACTIVE_RANGE_DRAGS.has(inp)) {
      ACTIVE_RANGE_DRAGS.set(inp, raw);
    }
    const nextText = formatVal(raw);
    inp.setAttribute("aria-valuetext", nextText);
    const prev = inp.previousElementSibling;
    if (prev && prev.classList.contains("kv-value")) {
      prev.textContent = nextText;
    }
    opts.onInput?.(raw);
  };

  const handleCommit = (ev: Event): void => {
    const inp = ev.currentTarget as HTMLInputElement;
    ACTIVE_RANGE_DRAGS.delete(inp);
    const raw = Number(inp.value);
    if (Number.isFinite(raw)) {
      opts.onCommit(raw);
    }
  };

  return html`<span class="kv-value" .textContent=${rangeReadoutSafe(initialText)}></span>
    <input
      type="range"
      id=${opts.id || nothing}
      aria-label=${opts.ariaLabel || nothing}
      aria-describedby=${opts.ariaDescribedBy || nothing}
      aria-valuetext=${live(initialText)}
      min=${String(opts.min)}
      max=${String(opts.max)}
      step=${String(step)}
      ?disabled=${Boolean(opts.disabled)}
      .value=${rangeDragSafe(String(opts.value))}
      @pointerdown=${handlePointerDown}
      @pointerup=${handleEndDrag}
      @pointercancel=${handleEndDrag}
      @lostpointercapture=${handleEndDrag}
      @blur=${handleEndDrag}
      @input=${handleLiveInput}
      @change=${handleCommit}
    />`;
}

export interface RangeRowOptions extends Omit<RangeControlOptions, "ariaLabel"> {
  rowId?: string | undefined;
  label: string;
  ariaLabel?: string | undefined;
  description?: string | TemplateResult | typeof nothing | undefined;
  descId?: string | undefined;
  scopeKey?: string | undefined;
}

export function renderRangeRow(opts: RangeRowOptions): TemplateResult {
  const resolvedDescId = resolveRowDescId({
    descId: opts.descId,
    forId: opts.id,
    id: opts.rowId,
    label: opts.label,
    scopeKey: opts.scopeKey,
    hasDescription: Boolean(opts.description && opts.description !== nothing),
  });
  return renderSettingsRow({
    id: opts.rowId,
    label: opts.label,
    forId: opts.id,
    description: opts.description,
    descId: resolvedDescId || undefined,
    scopeKey: opts.scopeKey,
    control: renderRangeControl({
      ...opts,
      ariaLabel: opts.id ? undefined : opts.ariaLabel || opts.label,
      ariaDescribedBy: resolvedDescId || opts.ariaDescribedBy,
    }),
  });
}

export interface HourSelectControlOptions {
  id?: string | undefined;
  ariaLabel?: string | undefined;
  ariaDescribedBy?: string | undefined;
  value: number;
  is24h?: boolean | undefined;
  disabled?: boolean | undefined;
  hass?: HomeAssistant | null | undefined;
  mixed?: boolean | undefined;
  mixedLabel?: string | undefined;
  overlay?: Readonly<Record<string, string>> | null | undefined;
  onCommit: (hour: number) => void;
}

export function renderHourSelectControl(opts: HourSelectControlOptions): TemplateResult {
  const resolvedIs24h = opts.is24h ?? defaultLocaleTimeFormat(opts.hass).startsWith("24");
  const normalizedHour = ((Math.round(opts.value) % 24) + 24) % 24;
  const selectValue = opts.mixed ? "__mixed__" : String(normalizedHour);
  return html`<select
    id=${opts.id || nothing}
    aria-label=${opts.ariaLabel || nothing}
    aria-describedby=${opts.ariaDescribedBy || nothing}
    ?disabled=${Boolean(opts.disabled)}
    .value=${live(selectValue)}
    @change=${(ev: Event) => {
      const raw = (ev.currentTarget as HTMLSelectElement).value;
      if (raw === "__mixed__") return;
      const nextHour = Number(raw);
      if (Number.isFinite(nextHour)) {
        opts.onCommit(((Math.round(nextHour) % 24) + 24) % 24);
      }
    }}
  >
    ${opts.mixed
      ? html`<option value="__mixed__" .selected=${live(true)} disabled>
          ${opts.mixedLabel || t("batch.mixed_badge", undefined, opts.overlay)}
        </option>`
      : nothing}
    ${Array.from({ length: 24 }, (_, h) => {
      const valStr = String(h);
      return html`<option value=${valStr} .selected=${live(!opts.mixed && h === normalizedHour)}>
        ${formatHourSlot(h, resolvedIs24h, opts.hass)}
      </option>`;
    })}
  </select>`;
}

export interface HourSelectRowOptions extends Omit<HourSelectControlOptions, "ariaLabel"> {
  rowId?: string | undefined;
  label: string;
  ariaLabel?: string | undefined;
  description?: string | TemplateResult | typeof nothing | undefined;
  descId?: string | undefined;
  scopeKey?: string | undefined;
}

export function renderHourSelectRow(opts: HourSelectRowOptions): TemplateResult {
  const resolvedDescId = resolveRowDescId({
    descId: opts.descId,
    forId: opts.id,
    id: opts.rowId,
    label: opts.label,
    scopeKey: opts.scopeKey,
    hasDescription: Boolean(opts.description && opts.description !== nothing),
  });
  return renderSettingsRow({
    id: opts.rowId,
    label: opts.label,
    forId: opts.id,
    description: opts.description,
    descId: resolvedDescId || undefined,
    scopeKey: opts.scopeKey,
    control: renderHourSelectControl({
      ...opts,
      ariaLabel: opts.id ? undefined : opts.ariaLabel || opts.label,
      ariaDescribedBy: resolvedDescId || opts.ariaDescribedBy,
    }),
  });
}
