/**
 * Encapsulated WAI-ARIA 1.2 Searchable Entity Combobox Island (`<latter-entity-combobox>`, `D-062`, `D-111`).
 *
 * - Owns open/query/activeIndex & top-layer popover positioning per element instance
 * - Cleans up scroll/resize/visualViewport listeners & rAF automatically in `disconnectedCallback()`
 * - Keeps `aria-controls` & `aria-activedescendant` strictly within one open Shadow Root
 */

import { t } from "../../i18n/index.js";
import {
  html,
  LitElement,
  live,
  nothing,
  type PropertyValues,
  repeat,
  type TemplateResult,
} from "../../lib/lit.js";
import { CONTROL_STYLES } from "../../styles/controls.js";
import { ISLAND_BASE_STYLES } from "../../styles/island-base.js";
import { FORCED_COLORS_STYLES } from "../../styles/tokens.js";

export interface ComboboxOptionItem {
  id: string;
  name?: string | undefined;
  domain?: string | undefined;
  area_name?: string | undefined;
  state_label?: string | undefined;
  state_tone?: string | undefined;
  icon?: string | undefined;
}

export interface EntityComboboxOptions {
  id: string;
  value: string | null | undefined;
  options: ReadonlyArray<ComboboxOptionItem> | undefined;
  onChange: (entityId: string) => void;
  onUiChange?: (() => void) | undefined;
  host?: { requestUpdate(): void } | null | undefined;
  ariaLabel?: string | undefined;
  ariaDescribedBy?: string | undefined;
  placeholder?: string | undefined;
  emptyOptionLabel?: string | undefined;
  allowClear?: boolean | undefined;
  disabled?: boolean | undefined;
  maxResults?: number | undefined;
  overlay?: Readonly<Record<string, string>> | null | undefined;
}

const MAX_MATCH_CACHE_PER_OPTIONS = 16;
const MATCH_OPTIONS_CACHE = new WeakMap<
  ReadonlyArray<ComboboxOptionItem>,
  Map<string, { items: ComboboxOptionItem[]; totalMatches: number }>
>();
let comboboxCollator: Intl.Collator | null = null;

function getComboboxCollator(): Intl.Collator {
  if (!comboboxCollator) {
    const lang = typeof navigator !== "undefined" ? navigator.language : undefined;
    try {
      comboboxCollator = new Intl.Collator(lang || undefined, {
        numeric: true,
        sensitivity: "base",
      });
    } catch {
      comboboxCollator = new Intl.Collator(undefined, {
        numeric: true,
        sensitivity: "base",
      });
    }
  }
  return comboboxCollator;
}

function isOrderedSubsequence(needle: string, haystack: string): boolean {
  if (!needle) return true;
  if (needle.length > haystack.length) return false;
  let ni = 0;
  for (let hi = 0; hi < haystack.length && ni < needle.length; hi += 1) {
    if (haystack.charCodeAt(hi) === needle.charCodeAt(ni)) {
      ni += 1;
    }
  }
  return ni === needle.length;
}

export function matchComboboxOptions(
  options: ReadonlyArray<ComboboxOptionItem> | undefined,
  rawQuery: string,
  maxResults = 80,
): { items: ComboboxOptionItem[]; totalMatches: number } {
  const list = options || [];
  const cap = Math.max(1, maxResults);
  const query = String(rawQuery || "").trim().toLowerCase();
  if (!query) {
    return {
      items: list.slice(0, cap),
      totalMatches: list.length,
    };
  }

  let cacheForList = options ? MATCH_OPTIONS_CACHE.get(options) : undefined;
  const cacheKey = `${cap}|${query}`;
  const cached = cacheForList?.get(cacheKey);
  if (cached) {
    return cached;
  }

  const tokens = query.split(/\s+/).filter(Boolean);
  const scored: Array<{ item: ComboboxOptionItem; rank: number; labelLow: string }> = [];

  for (const item of list) {
    const idLow = String(item.id || "").toLowerCase();
    const objIdLow = idLow.includes(".") ? (idLow.split(".", 2)[1] ?? idLow) : idLow;
    const nameLow = String(item.name || item.id || "").toLowerCase();
    const areaLow = String(item.area_name || "").toLowerCase();
    const domLow = String(
      item.domain || (idLow.includes(".") ? (idLow.split(".", 1)[0] ?? "") : ""),
    ).toLowerCase();
    const combined = `${nameLow} ${areaLow} ${idLow} ${domLow}`;

    let matchedAll = true;
    let usedFuzzy = false;
    for (const tok of tokens) {
      if (combined.includes(tok)) {
        continue;
      }
      if (isOrderedSubsequence(tok, `${nameLow} ${idLow}`)) {
        usedFuzzy = true;
        continue;
      }
      matchedAll = false;
      break;
    }
    if (!matchedAll) continue;

    let rank = 4;
    if (!usedFuzzy) {
      if (nameLow === query || idLow === query || objIdLow === query) {
        rank = 0;
      } else if (
        nameLow.startsWith(query) ||
        objIdLow.startsWith(query) ||
        idLow.startsWith(query)
      ) {
        rank = 1;
      } else if (nameLow.includes(query) || areaLow.includes(query)) {
        rank = 2;
      } else {
        rank = 3;
      }
    }
    scored.push({ item, rank, labelLow: nameLow });
  }

  const collator = getComboboxCollator();
  scored.sort(
    (a, b) =>
      a.rank - b.rank ||
      collator.compare(a.labelLow, b.labelLow) ||
      collator.compare(a.item.id, b.item.id),
  );

  const result = {
    items: scored.slice(0, cap).map((s) => s.item),
    totalMatches: scored.length,
  };
  if (options) {
    if (!cacheForList) {
      cacheForList = new Map();
      MATCH_OPTIONS_CACHE.set(options, cacheForList);
    } else if (cacheForList.size >= MAX_MATCH_CACHE_PER_OPTIONS) {
      const oldest = cacheForList.keys().next().value;
      if (oldest !== undefined) cacheForList.delete(oldest);
    }
    cacheForList.set(cacheKey, result);
  }
  return result;
}

function toneToChipClass(tone: string | undefined): string {
  if (tone === "primary") return "chip chip-primary";
  if (tone === "success") return "chip chip-success";
  if (tone === "warning") return "chip chip-warning";
  if (tone === "error") return "chip chip-error";
  return "chip";
}

function hidePopoverSafe(el: HTMLElement): void {
  const popEl = el as HTMLElement & { hidePopover?: () => void };
  if (typeof popEl.hidePopover === "function") {
    try {
      if (!el.matches || el.matches(":popover-open")) {
        popEl.hidePopover();
      }
    } catch {
      // Ignore environments without Popover API or already-hidden popovers.
    }
  }
}

function showPopoverSafe(el: HTMLElement): void {
  const popEl = el as HTMLElement & { showPopover?: () => void };
  if (typeof popEl.showPopover === "function") {
    try {
      if (!el.matches || !el.matches(":popover-open")) {
        popEl.showPopover();
      }
    } catch {
      // Ignore environments without Popover API or disconnected elements.
    }
  }
}

export class LatterEntityCombobox extends LitElement {
  static override shadowRootOptions: ShadowRootInit = {
    ...LitElement.shadowRootOptions,
    delegatesFocus: true,
  };

  static override styles = [ISLAND_BASE_STYLES, CONTROL_STYLES, FORCED_COLORS_STYLES];

  static override properties = {
    config: { attribute: false, noAccessor: true },
    descriptionText: { attribute: false, noAccessor: true },
  };

  private _config: EntityComboboxOptions | null = null;
  private _descriptionText = "";

  get config(): EntityComboboxOptions | null {
    return this._config;
  }
  set config(value: EntityComboboxOptions | null) {
    const prev = this._config;
    this._config = value;
    this.requestUpdate("config", prev);
  }

  get descriptionText(): string {
    return this._descriptionText;
  }
  set descriptionText(value: string) {
    const next = String(value || "");
    if (next === this._descriptionText) return;
    const prev = this._descriptionText;
    this._descriptionText = next;
    this.requestUpdate("descriptionText", prev);
  }

  override connectedCallback(): void {
    if (Object.prototype.hasOwnProperty.call(this, "config")) {
      const val = (this as unknown as Record<string, unknown>).config;
      delete (this as unknown as Record<string, unknown>).config;
      this.config = val as EntityComboboxOptions | null;
    }
    super.connectedCallback();
  }

  private isOpen = false;
  private query = "";
  private activeIndex = 0;
  private lastComboboxId = "";
  private popoverAttached = false;
  private popoverRafId: number | null = null;
  private boundListbox: HTMLElement | null = null;

  private readonly onGlobalScroll = (ev: Event): void => {
    if (ev.target === this.boundListbox) return;
    this.scheduleReposition();
  };

  private readonly onGlobalResize = (): void => {
    this.scheduleReposition();
  };

  override disconnectedCallback(): void {
    this.detachPopoverListeners();
    this.isOpen = false;
    this.query = "";
    this.activeIndex = 0;
    super.disconnectedCallback();
  }

  private scheduleReposition(): void {
    if (!this.popoverAttached || !this.boundListbox) return;
    if (typeof requestAnimationFrame !== "function") {
      this.positionPopover(this.boundListbox);
      return;
    }
    if (this.popoverRafId !== null) return;
    this.popoverRafId = requestAnimationFrame(() => {
      this.popoverRafId = null;
      if (this.popoverAttached && this.boundListbox) {
        this.positionPopover(this.boundListbox);
      }
    });
  }

  private attachPopoverListeners(listbox: HTMLElement): void {
    if (this.popoverAttached && this.boundListbox === listbox) return;
    this.detachPopoverListeners();
    this.popoverAttached = true;
    this.boundListbox = listbox;
    if (typeof globalThis.addEventListener === "function") {
      globalThis.addEventListener("scroll", this.onGlobalScroll, {
        capture: true,
        passive: true,
      });
      globalThis.addEventListener("resize", this.onGlobalResize, { passive: true });
    }
    const vvp =
      typeof globalThis.window !== "undefined" ? globalThis.window.visualViewport : null;
    if (vvp && typeof vvp.addEventListener === "function") {
      vvp.addEventListener("resize", this.onGlobalResize, { passive: true });
      vvp.addEventListener("scroll", this.onGlobalResize, { passive: true });
    }
  }

  private detachPopoverListeners(): void {
    if (this.popoverRafId !== null && typeof cancelAnimationFrame === "function") {
      cancelAnimationFrame(this.popoverRafId);
      this.popoverRafId = null;
    }
    if (this.popoverAttached) {
      if (typeof globalThis.removeEventListener === "function") {
        globalThis.removeEventListener("scroll", this.onGlobalScroll, true);
        globalThis.removeEventListener("resize", this.onGlobalResize);
      }
      const vvp =
        typeof globalThis.window !== "undefined" ? globalThis.window.visualViewport : null;
      if (vvp && typeof vvp.removeEventListener === "function") {
        vvp.removeEventListener("resize", this.onGlobalResize);
        vvp.removeEventListener("scroll", this.onGlobalResize);
      }
    }
    if (this.boundListbox) {
      hidePopoverSafe(this.boundListbox);
      this.boundListbox = null;
    }
    this.popoverAttached = false;
  }

  private positionPopover(listbox: HTMLElement): void {
    if (!listbox.isConnected) {
      this.detachPopoverListeners();
      return;
    }
    const inputWrap = this.renderRoot.querySelector(".combobox-input-wrap") as HTMLElement | null;
    if (!inputWrap || typeof inputWrap.getBoundingClientRect !== "function") return;
    const rect = inputWrap.getBoundingClientRect();
    const gap = 4;
    const margin = 8;
    const vvp =
      typeof globalThis.window !== "undefined" ? globalThis.window.visualViewport : null;
    const vw =
      vvp && vvp.width > 0
        ? vvp.width
        : typeof globalThis.innerWidth === "number" && globalThis.innerWidth > 0
          ? globalThis.innerWidth
          : 1024;
    const vh =
      vvp && vvp.height > 0
        ? vvp.height
        : typeof globalThis.innerHeight === "number" && globalThis.innerHeight > 0
          ? globalThis.innerHeight
          : 768;
    const offsetTop = vvp ? vvp.offsetTop : 0;
    const offsetLeft = vvp ? vvp.offsetLeft : 0;
    const width = Math.min(Math.max(rect.width, 160), Math.max(160, vw - margin * 2));
    const left = Math.max(
      offsetLeft + margin,
      Math.min(rect.left, offsetLeft + vw - width - margin),
    );
    const spaceBelow = Math.max(0, offsetTop + vh - rect.bottom - gap - margin);
    const spaceAbove = Math.max(0, rect.top - (offsetTop + margin) - gap);
    const openAbove = spaceBelow < 180 && spaceAbove > spaceBelow;
    const maxH = Math.max(96, Math.min(280, Math.floor(openAbove ? spaceAbove : spaceBelow)));
    const estHeight = Math.min(maxH, listbox.scrollHeight > 0 ? listbox.scrollHeight : maxH);
    const top = openAbove
      ? Math.max(offsetTop + margin, rect.top - gap - estHeight)
      : Math.min(Math.max(offsetTop + margin, offsetTop + vh - margin - 48), rect.bottom + gap);
    listbox.style.setProperty("--combobox-top", `${Math.round(top)}px`);
    listbox.style.setProperty("--combobox-left", `${Math.round(left)}px`);
    listbox.style.setProperty("--combobox-width", `${Math.round(width)}px`);
    listbox.style.setProperty("--combobox-max-h", `${Math.round(maxH)}px`);
  }

  protected override willUpdate(_changed: PropertyValues): void {
    const nextId = this.config?.id || "";
    if (this.lastComboboxId && this.lastComboboxId !== nextId) {
      this.detachPopoverListeners();
      this.isOpen = false;
      this.query = "";
      this.activeIndex = 0;
    }
    this.lastComboboxId = nextId;
  }

  protected override updated(_changed: PropertyValues): void {
    const listbox = this.renderRoot.querySelector<HTMLElement>("ul[role='listbox']");
    if (!listbox || !this.isOpen) {
      this.detachPopoverListeners();
      if (listbox) hidePopoverSafe(listbox);
      return;
    }
    this.attachPopoverListeners(listbox);
    showPopoverSafe(listbox);
    this.positionPopover(listbox);
    if (typeof queueMicrotask === "function") {
      queueMicrotask(() => {
        if (this.isOpen && this.boundListbox === listbox && listbox.isConnected) {
          this.positionPopover(listbox);
        }
      });
    }
  }

  private scrollActiveIntoView(optionDomId: string): void {
    requestAnimationFrame(() => {
      const li = this.renderRoot.querySelector(
        `#${CSS.escape(optionDomId)}`,
      ) as HTMLElement | null;
      li?.scrollIntoView?.({ block: "nearest" });
    });
  }

  private getClosedDisplayValue(): string {
    const opts = this.config;
    if (!opts) return "";
    const curVal = String(opts.value ?? "").trim();
    if (!curVal) return "";
    const selectedOpt = (opts.options || []).find((o) => o.id === curVal);
    return selectedOpt
      ? selectedOpt.name || selectedOpt.id
      : t("common.missing_suffix", { id: curVal }, opts.overlay);
  }

  private openMenu(inp: HTMLInputElement | null): void {
    const opts = this.config;
    if (!opts || opts.disabled || this.isOpen) return;
    this.isOpen = true;
    this.query = "";
    if (inp) {
      inp.value = "";
    }
    const curVal = String(opts.value ?? "").trim();
    const cap = Math.max(1, opts.maxResults ?? 80);
    const curIdx = curVal
      ? (opts.options || []).slice(0, cap).findIndex((o) => o.id === curVal)
      : -1;
    this.activeIndex = curIdx >= 0 ? curIdx : 0;
    opts.onUiChange?.();
    this.requestUpdate();
  }

  private closeMenu(options?: { restoreFocus?: boolean; selectText?: boolean }): void {
    if (!this.isOpen) return;
    this.isOpen = false;
    this.query = "";
    this.detachPopoverListeners();
    const inp = this.renderRoot.querySelector<HTMLInputElement>("input[role='combobox']");
    const closedDisplayValue = this.getClosedDisplayValue();
    if (inp) {
      inp.value = closedDisplayValue;
      if (options?.restoreFocus) {
        inp.focus?.();
      }
      if (options?.selectText && closedDisplayValue && typeof inp.select === "function") {
        inp.select();
      }
    }
    this.config?.onUiChange?.();
    this.requestUpdate();
  }

  private commitSelection(nextId: string): void {
    const opts = this.config;
    if (!opts) return;
    const curVal = String(opts.value ?? "").trim();
    this.isOpen = false;
    this.query = "";
    this.activeIndex = 0;
    this.detachPopoverListeners();
    if (nextId !== curVal) {
      opts.onChange(nextId);
    }
    opts.onUiChange?.();
    this.requestUpdate();
  }

  protected override render(): TemplateResult | typeof nothing {
    const opts = this.config;
    if (!opts) return nothing;
    const curVal = String(opts.value ?? "").trim();
    const allOptions = opts.options || [];
    const maxResults = opts.maxResults ?? 80;
    const closedDisplayValue = this.getClosedDisplayValue();

    const matched = this.isOpen
      ? matchComboboxOptions(allOptions, this.query, maxResults)
      : { items: [] as ComboboxOptionItem[], totalMatches: 0 };
    const matchedItems = matched.items;
    const totalMatches = matched.totalMatches;
    const clampedActiveIdx =
      this.isOpen && matchedItems.length > 0
        ? Math.max(0, Math.min(matchedItems.length - 1, this.activeIndex))
        : -1;

    const listboxId = `${opts.id}-listbox`;
    const optionDomId = (idx: number): string => `${opts.id}-opt-${idx}`;
    const activeDescendantId =
      this.isOpen && clampedActiveIdx >= 0 ? optionDomId(clampedActiveIdx) : "";

    const onInput = (ev: Event): void => {
      const inp = ev.currentTarget as HTMLInputElement;
      this.isOpen = true;
      this.query = inp.value;
      this.activeIndex = 0;
      opts.onUiChange?.();
      this.requestUpdate();
    };

    const onKeyDown = (ev: KeyboardEvent): void => {
      const inp = ev.currentTarget as HTMLInputElement;
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        if (!this.isOpen) {
          this.openMenu(inp);
          this.scrollActiveIntoView(optionDomId(this.activeIndex));
          return;
        }
        if (matchedItems.length > 0) {
          const nextIdx = (clampedActiveIdx + 1) % matchedItems.length;
          this.activeIndex = nextIdx;
          this.requestUpdate();
          this.scrollActiveIntoView(optionDomId(nextIdx));
        }
        return;
      }
      if (ev.key === "ArrowUp") {
        ev.preventDefault();
        if (!this.isOpen) {
          this.isOpen = true;
          this.query = "";
          inp.value = "";
          const visibleCount = Math.min(allOptions.length, Math.max(1, maxResults));
          const nextIdx = Math.max(0, visibleCount - 1);
          this.activeIndex = nextIdx;
          this.requestUpdate();
          this.scrollActiveIntoView(optionDomId(nextIdx));
          return;
        }
        if (matchedItems.length > 0) {
          const nextIdx = (clampedActiveIdx - 1 + matchedItems.length) % matchedItems.length;
          this.activeIndex = nextIdx;
          this.requestUpdate();
          this.scrollActiveIntoView(optionDomId(nextIdx));
        }
        return;
      }
      if (this.isOpen && ev.key === "Home" && matchedItems.length > 0) {
        ev.preventDefault();
        this.activeIndex = 0;
        this.requestUpdate();
        this.scrollActiveIntoView(optionDomId(0));
        return;
      }
      if (this.isOpen && ev.key === "End" && matchedItems.length > 0) {
        ev.preventDefault();
        const last = matchedItems.length - 1;
        this.activeIndex = last;
        this.requestUpdate();
        this.scrollActiveIntoView(optionDomId(last));
        return;
      }
      if (ev.key === "Enter" && !ev.isComposing && ev.keyCode !== 229) {
        if (this.isOpen) {
          ev.preventDefault();
          ev.stopPropagation();
          const activeItem = clampedActiveIdx >= 0 ? matchedItems[clampedActiveIdx] : undefined;
          if (activeItem) {
            this.commitSelection(activeItem.id);
          }
        }
        return;
      }
      if (ev.key === "Tab" && this.isOpen) {
        this.closeMenu();
        return;
      }
      if (ev.key === "Escape" && this.isOpen) {
        ev.preventDefault();
        ev.stopPropagation();
        this.closeMenu({ selectText: true });
      }
    };

    const onWrapperKeyDown = (ev: KeyboardEvent): void => {
      if (ev.key === "Escape" && this.isOpen) {
        ev.preventDefault();
        ev.stopPropagation();
        this.closeMenu({ restoreFocus: true });
      }
    };

    const onFocusOut = (ev: FocusEvent): void => {
      const wrap = ev.currentTarget as HTMLElement;
      const rel = ev.relatedTarget as Node | null;
      if (rel && wrap.contains(rel)) {
        if (rel instanceof Element && rel.classList.contains("combobox-clear") && this.isOpen) {
          this.closeMenu();
        }
        return;
      }
      if (this.isOpen) {
        this.closeMenu();
      }
    };

    const showClear = opts.allowClear !== false && Boolean(curVal) && !opts.disabled;
    const placeholderText =
      opts.placeholder ||
      (curVal
        ? closedDisplayValue
        : opts.emptyOptionLabel || t("combobox.placeholder", undefined, opts.overlay));

    const shadowDescId = this._descriptionText ? `${opts.id}-shadow-desc` : "";
    return html`<div @focusout=${onFocusOut} @keydown=${onWrapperKeyDown} class="combobox">
      ${shadowDescId
        ? html`<span id=${shadowDescId} class="sr-only">${this._descriptionText}</span>`
        : nothing}
      <div class="combobox-input-wrap">
        <input
          type="text"
          id=${opts.id}
          role="combobox"
          autocomplete="off"
          spellcheck="false"
          aria-autocomplete="list"
          aria-expanded=${this.isOpen ? "true" : "false"}
          aria-controls=${listboxId}
          aria-activedescendant=${activeDescendantId || nothing}
          aria-label=${opts.ariaLabel || nothing}
          aria-describedby=${shadowDescId || nothing}
          placeholder=${placeholderText}
          ?disabled=${Boolean(opts.disabled)}
          .value=${this.isOpen ? live(this.query) : live(closedDisplayValue)}
          @focus=${(ev: Event) => this.openMenu(ev.currentTarget as HTMLInputElement)}
          @click=${(ev: Event) => this.openMenu(ev.currentTarget as HTMLInputElement)}
          @input=${onInput}
          @keydown=${onKeyDown}
        />
        ${showClear
          ? html`<button
              type="button"
              aria-label=${t("combobox.clear", undefined, opts.overlay)}
              @focus=${() => this.closeMenu()}
              @mousedown=${(ev: MouseEvent) => ev.preventDefault()}
              @click=${() => this.commitSelection("")}
              class="combobox-clear"
            >
              ×
            </button>`
          : nothing}
      </div>
      <ul
        id=${listboxId}
        role="listbox"
        popover="manual"
        aria-label=${opts.ariaLabel || t("combobox.placeholder", undefined, opts.overlay)}
        @mousedown=${(ev: MouseEvent) => ev.preventDefault()}
        class="combobox-listbox${this.isOpen ? "" : " hidden"}"
      >
        ${this.isOpen
          ? html`${matchedItems.length === 0
                ? html`<li role="presentation" class="combobox-empty">
                    ${t("combobox.no_matches", undefined, opts.overlay)}
                  </li>`
                : repeat(
                    matchedItems,
                    (item) => item.id,
                    (item, idx) => {
                      const dom =
                        item.domain ||
                        (item.id.includes(".") ? (item.id.split(".", 1)[0] ?? "") : "");
                      const isSel = item.id === curVal;
                      const isAct = idx === clampedActiveIdx;
                      return html`<li
                        id=${optionDomId(idx)}
                        role="option"
                        aria-selected=${isSel ? "true" : "false"}
                        @pointerenter=${() => {
                          if (this.activeIndex !== idx) {
                            this.activeIndex = idx;
                            this.requestUpdate();
                          }
                        }}
                        @mousedown=${(ev: MouseEvent) => ev.preventDefault()}
                        @click=${() => this.commitSelection(item.id)}
                        class="combobox-option${isAct ? " active" : ""}"
                      >
                        <div class="combobox-option-main">
                          <span class="combobox-option-title">${item.name || item.id}</span>
                          <span class="combobox-option-id">${item.id}</span>
                        </div>
                        <span class="combobox-option-chips">
                          ${item.area_name
                            ? html`<span class="chip">${item.area_name}</span>`
                            : nothing}
                          ${dom ? html`<span class="chip">${dom}</span>` : nothing}
                          ${item.state_label
                            ? html`<span class=${toneToChipClass(item.state_tone)}
                                >${item.state_label}</span
                              >`
                            : nothing}
                        </span>
                      </li>`;
                    },
                  )}
              ${totalMatches > matchedItems.length
                ? html`<li role="presentation" class="combobox-footer">
                    ${t(
                      "combobox.showing_top",
                      { shown: matchedItems.length, total: totalMatches },
                      opts.overlay,
                    )}
                  </li>`
                : nothing}`
          : nothing}
      </ul>
      <span role="status" aria-live="polite" class="sr-only">
        ${this.isOpen && matchedItems.length === 0
          ? t("combobox.no_matches", undefined, opts.overlay)
          : ""}
      </span>
    </div>`;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("latter-entity-combobox")) {
  customElements.define("latter-entity-combobox", LatterEntityCombobox);
}
