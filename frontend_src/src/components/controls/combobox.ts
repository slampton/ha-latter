/**
 * Reusable WAI-ARIA 1.2 Searchable Entity Combobox (`components/controls/combobox.ts`, `D-062`).
 */

import { t } from "../../i18n/index.js";
import {
  AsyncDirective,
  directive,
  html,
  live,
  noChange,
  nothing,
  PartType,
  repeat,
  type ElementPart,
  type PartInfo,
  type TemplateResult,
} from "../../lib/lit.js";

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

interface ComboboxUiState {
  open: boolean;
  query: string;
  activeIndex: number;
}

interface ComboboxPopoverBinding {
  listbox: HTMLElement;
  onScroll: (ev: Event) => void;
  onResize: () => void;
  rafId: number | null;
}

const COMBOBOX_STATE = new Map<string, ComboboxUiState>();
const ACTIVE_POPOVERS = new Map<string, ComboboxPopoverBinding>();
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

function detachComboboxPopover(id: string): void {
  const binding = ACTIVE_POPOVERS.get(id);
  if (!binding) return;
  ACTIVE_POPOVERS.delete(id);
  if (binding.rafId !== null && typeof cancelAnimationFrame === "function") {
    cancelAnimationFrame(binding.rafId);
    binding.rafId = null;
  }
  if (typeof globalThis.removeEventListener === "function") {
    globalThis.removeEventListener("scroll", binding.onScroll, true);
    globalThis.removeEventListener("resize", binding.onResize);
  }
  const vvp =
    typeof globalThis.window !== "undefined" ? globalThis.window.visualViewport : null;
  if (vvp && typeof vvp.removeEventListener === "function") {
    vvp.removeEventListener("resize", binding.onResize);
    vvp.removeEventListener("scroll", binding.onResize);
  }
  hidePopoverSafe(binding.listbox);
}

function positionComboboxPopover(id: string, listbox: HTMLElement): void {
  if (!listbox.isConnected) {
    detachComboboxPopover(id);
    return;
  }
  const inputWrap = listbox
    .closest(".combobox")
    ?.querySelector(".combobox-input-wrap") as HTMLElement | null;
  if (!inputWrap || typeof inputWrap.getBoundingClientRect !== "function") {
    return;
  }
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

class SyncComboboxPopoverDirective extends AsyncDirective {
  private boundId = "";
  private wasOpen = false;
  private lastQuery = "";

  constructor(partInfo: PartInfo) {
    super(partInfo);
    if (partInfo.type !== PartType.ELEMENT) {
      throw new Error("syncComboboxPopover() must be used as an element directive");
    }
  }

  render(_id: string, _open: boolean, _query: string): typeof nothing {
    return nothing;
  }

  override disconnected(): void {
    if (this.boundId) {
      detachComboboxPopover(this.boundId);
    }
    this.wasOpen = false;
    this.lastQuery = "";
  }

  override update(
    part: ElementPart,
    [id, open, query]: [string, boolean, string],
  ): typeof noChange {
    const listbox = part.element as HTMLElement | null;
    if (this.boundId && this.boundId !== id) {
      detachComboboxPopover(this.boundId);
      this.wasOpen = false;
      this.lastQuery = "";
    }
    this.boundId = id;
    if (!listbox || !open) {
      detachComboboxPopover(id);
      if (listbox) {
        hidePopoverSafe(listbox);
      }
      this.wasOpen = false;
      this.lastQuery = "";
      return noChange;
    }

    const existing = ACTIVE_POPOVERS.get(id);
    const sameListbox = existing?.listbox === listbox;
    if (sameListbox && this.wasOpen && this.lastQuery === query) {
      return noChange;
    }

    if (!sameListbox) {
      detachComboboxPopover(id);
      const binding: ComboboxPopoverBinding = {
        listbox,
        rafId: null,
        onScroll: () => {},
        onResize: () => {},
      };
      const scheduleReposition = (): void => {
        if (ACTIVE_POPOVERS.get(id) !== binding) return;
        if (typeof requestAnimationFrame !== "function") {
          positionComboboxPopover(id, listbox);
          return;
        }
        if (binding.rafId !== null) return;
        binding.rafId = requestAnimationFrame(() => {
          binding.rafId = null;
          if (ACTIVE_POPOVERS.get(id) === binding) {
            positionComboboxPopover(id, listbox);
          }
        });
      };
      binding.onScroll = (ev: Event): void => {
        if (ev.target === listbox) return;
        scheduleReposition();
      };
      binding.onResize = scheduleReposition;
      ACTIVE_POPOVERS.set(id, binding);
      if (typeof globalThis.addEventListener === "function") {
        globalThis.addEventListener("scroll", binding.onScroll, { capture: true, passive: true });
        globalThis.addEventListener("resize", binding.onResize, { passive: true });
      }
      const vvp =
        typeof globalThis.window !== "undefined" ? globalThis.window.visualViewport : null;
      if (vvp && typeof vvp.addEventListener === "function") {
        vvp.addEventListener("resize", binding.onResize, { passive: true });
        vvp.addEventListener("scroll", binding.onResize, { passive: true });
      }
    }

    this.wasOpen = true;
    this.lastQuery = query;
    showPopoverSafe(listbox);
    positionComboboxPopover(id, listbox);
    if (typeof queueMicrotask === "function") {
      queueMicrotask(() => {
        if (ACTIVE_POPOVERS.get(id)?.listbox === listbox && COMBOBOX_STATE.get(id)?.open) {
          positionComboboxPopover(id, listbox);
        }
      });
    }
    return noChange;
  }
}

const syncComboboxPopover = directive(SyncComboboxPopoverDirective);

export function clearComboboxState(id?: string): void {
  if (id !== undefined) {
    detachComboboxPopover(id);
    COMBOBOX_STATE.delete(id);
  } else {
    for (const activeId of [...ACTIVE_POPOVERS.keys()]) {
      detachComboboxPopover(activeId);
    }
    COMBOBOX_STATE.clear();
  }
}

function getComboboxState(id: string): ComboboxUiState {
  let st = COMBOBOX_STATE.get(id);
  if (!st) {
    st = { open: false, query: "", activeIndex: 0 };
    COMBOBOX_STATE.set(id, st);
  }
  return st;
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

export function renderEntityCombobox(opts: EntityComboboxOptions): TemplateResult {
  const ui = getComboboxState(opts.id);
  const curVal = String(opts.value ?? "").trim();
  const allOptions = opts.options || [];
  const maxResults = opts.maxResults ?? 80;
  const selectedOpt = curVal ? allOptions.find((o) => o.id === curVal) : undefined;
  const closedDisplayValue = curVal
    ? selectedOpt
      ? selectedOpt.name || selectedOpt.id
      : t("common.missing_suffix", { id: curVal }, opts.overlay)
    : "";

  const matched = ui.open
    ? matchComboboxOptions(allOptions, ui.query, maxResults)
    : { items: [] as ComboboxOptionItem[], totalMatches: 0 };
  const matchedItems = matched.items;
  const totalMatches = matched.totalMatches;
  const clampedActiveIdx =
    ui.open && matchedItems.length > 0
      ? Math.max(0, Math.min(matchedItems.length - 1, ui.activeIndex))
      : -1;

  const listboxId = `${opts.id}-listbox`;
  const optionDomId = (idx: number): string => `${opts.id}-opt-${idx}`;
  const activeDescendantId =
    ui.open && clampedActiveIdx >= 0 ? optionDomId(clampedActiveIdx) : "";

  const notifyUi = (rootEl?: Element | null): void => {
    opts.onUiChange?.();
    opts.host?.requestUpdate();
    if (!opts.onUiChange && !opts.host && rootEl) {
      const rootNode = typeof rootEl.getRootNode === "function" ? rootEl.getRootNode() : null;
      const hostEl =
        rootNode && "host" in rootNode
          ? ((rootNode as ShadowRoot).host as unknown as { requestUpdate?: () => void })
          : null;
      hostEl?.requestUpdate?.();
    }
  };

  const scrollActiveIntoView = (inputEl: Element | null, nextIdx: number): void => {
    if (!inputEl || nextIdx < 0) return;
    requestAnimationFrame(() => {
      const wrap = inputEl.closest(".combobox");
      const li = wrap?.querySelector(`#${CSS.escape(optionDomId(nextIdx))}`) as HTMLElement | null;
      li?.scrollIntoView?.({ block: "nearest" });
    });
  };

  const closeMenu = (
    sourceEl?: Element | null,
    options?: { restoreFocus?: boolean; selectText?: boolean },
  ): void => {
    if (!ui.open) return;
    ui.open = false;
    ui.query = "";
    detachComboboxPopover(opts.id);
    const wrap = sourceEl?.closest(".combobox") as HTMLElement | null;
    const inp = (
      sourceEl instanceof HTMLInputElement
        ? sourceEl
        : wrap?.querySelector("input[role='combobox']")
    ) as HTMLInputElement | null;
    if (inp) {
      inp.value = closedDisplayValue;
      if (options?.restoreFocus) {
        inp.focus?.();
      }
      if (options?.selectText && closedDisplayValue && typeof inp.select === "function") {
        inp.select();
      }
    }
    notifyUi(sourceEl ?? wrap);
  };

  const commitSelection = (nextId: string, sourceEl?: Element | null): void => {
    ui.open = false;
    ui.query = "";
    ui.activeIndex = 0;
    detachComboboxPopover(opts.id);
    if (nextId !== curVal) {
      opts.onChange(nextId);
    }
    notifyUi(sourceEl);
  };

  const openMenu = (sourceEl: Element | null): void => {
    if (opts.disabled || ui.open) return;
    ui.open = true;
    ui.query = "";
    if (sourceEl instanceof HTMLInputElement) {
      sourceEl.value = "";
    }
    const cap = Math.max(1, maxResults);
    const curIdx = curVal
      ? allOptions.slice(0, cap).findIndex((o) => o.id === curVal)
      : -1;
    ui.activeIndex = curIdx >= 0 ? curIdx : 0;
    notifyUi(sourceEl);
  };

  const onInput = (ev: Event): void => {
    const inp = ev.currentTarget as HTMLInputElement;
    ui.open = true;
    ui.query = inp.value;
    ui.activeIndex = 0;
    notifyUi(inp);
  };

  const onKeyDown = (ev: KeyboardEvent): void => {
    const inp = ev.currentTarget as HTMLInputElement;
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      if (!ui.open) {
        openMenu(inp);
        scrollActiveIntoView(inp, ui.activeIndex);
        return;
      }
      if (matchedItems.length > 0) {
        const nextIdx = (clampedActiveIdx + 1) % matchedItems.length;
        ui.activeIndex = nextIdx;
        notifyUi(inp);
        scrollActiveIntoView(inp, nextIdx);
      }
      return;
    }
    if (ev.key === "ArrowUp") {
      ev.preventDefault();
      if (!ui.open) {
        ui.open = true;
        ui.query = "";
        inp.value = "";
        const visibleCount = Math.min(allOptions.length, Math.max(1, maxResults));
        const nextIdx = Math.max(0, visibleCount - 1);
        ui.activeIndex = nextIdx;
        notifyUi(inp);
        scrollActiveIntoView(inp, nextIdx);
        return;
      }
      if (matchedItems.length > 0) {
        const nextIdx = (clampedActiveIdx - 1 + matchedItems.length) % matchedItems.length;
        ui.activeIndex = nextIdx;
        notifyUi(inp);
        scrollActiveIntoView(inp, nextIdx);
      }
      return;
    }
    if (ui.open && ev.key === "Home" && matchedItems.length > 0) {
      ev.preventDefault();
      ui.activeIndex = 0;
      notifyUi(inp);
      scrollActiveIntoView(inp, 0);
      return;
    }
    if (ui.open && ev.key === "End" && matchedItems.length > 0) {
      ev.preventDefault();
      const last = matchedItems.length - 1;
      ui.activeIndex = last;
      notifyUi(inp);
      scrollActiveIntoView(inp, last);
      return;
    }
    if (ev.key === "Enter" && !ev.isComposing && ev.keyCode !== 229) {
      if (ui.open) {
        ev.preventDefault();
        ev.stopPropagation();
        const activeItem = clampedActiveIdx >= 0 ? matchedItems[clampedActiveIdx] : undefined;
        if (activeItem) {
          commitSelection(activeItem.id, inp);
        }
      }
      return;
    }
    if (ev.key === "Tab" && ui.open) {
      closeMenu(inp);
      return;
    }
    if (ev.key === "Escape") {
      if (ui.open) {
        ev.preventDefault();
        ev.stopPropagation();
        closeMenu(inp, { selectText: true });
      }
    }
  };

  const onWrapperKeyDown = (ev: KeyboardEvent): void => {
    if (ev.key === "Escape" && ui.open) {
      ev.preventDefault();
      ev.stopPropagation();
      closeMenu(ev.currentTarget as Element, { restoreFocus: true });
    }
  };

  const onFocusOut = (ev: FocusEvent): void => {
    const wrap = ev.currentTarget as HTMLElement;
    const rel = ev.relatedTarget as Node | null;
    if (rel && wrap.contains(rel)) {
      if (rel instanceof Element && rel.classList.contains("combobox-clear") && ui.open) {
        closeMenu(wrap);
      }
      return;
    }
    if (ui.open) {
      closeMenu(wrap);
    }
  };

  const showClear = opts.allowClear !== false && Boolean(curVal) && !opts.disabled;
  const placeholderText =
    opts.placeholder ||
    (curVal
      ? closedDisplayValue
      : opts.emptyOptionLabel || t("combobox.placeholder", undefined, opts.overlay));

  return html`<div @focusout=${onFocusOut} @keydown=${onWrapperKeyDown} class="combobox">
    <div class="combobox-input-wrap">
      <input
        type="text"
        id=${opts.id}
        role="combobox"
        autocomplete="off"
        spellcheck="false"
        aria-autocomplete="list"
        aria-expanded=${ui.open ? "true" : "false"}
        aria-controls=${listboxId}
        aria-activedescendant=${activeDescendantId || nothing}
        aria-label=${opts.ariaLabel || nothing}
        aria-describedby=${opts.ariaDescribedBy || nothing}
        placeholder=${placeholderText}
        ?disabled=${Boolean(opts.disabled)}
        .value=${ui.open ? live(ui.query) : live(closedDisplayValue)}
        @focus=${(ev: Event) => openMenu(ev.currentTarget as Element)}
        @click=${(ev: Event) => openMenu(ev.currentTarget as Element)}
        @input=${onInput}
        @keydown=${onKeyDown}
      />
      ${showClear
        ? html`<button
            type="button"
            aria-label=${t("combobox.clear", undefined, opts.overlay)}
            @focus=${(ev: Event) => closeMenu(ev.currentTarget as Element)}
            @mousedown=${(ev: MouseEvent) => ev.preventDefault()}
            @click=${(ev: Event) => commitSelection("", ev.currentTarget as Element)}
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
      ${syncComboboxPopover(opts.id, ui.open, ui.query)}
      class="combobox-listbox${ui.open ? "" : " hidden"}"
    >
      ${ui.open
        ? html`${matchedItems.length === 0
              ? html`<li role="presentation" class="combobox-empty">
                  ${t("combobox.no_matches", undefined, opts.overlay)}
                </li>`
              : repeat(
                  matchedItems,
                  (item) => item.id,
                  (item, idx) => {
                    const dom =
                      item.domain || (item.id.includes(".") ? (item.id.split(".", 1)[0] ?? "") : "");
                    const isSel = item.id === curVal;
                    const isAct = idx === clampedActiveIdx;
                    return html`<li
                      id=${optionDomId(idx)}
                      role="option"
                      aria-selected=${isSel ? "true" : "false"}
                      @pointerenter=${(ev: PointerEvent) => {
                        if (ui.activeIndex !== idx) {
                          ui.activeIndex = idx;
                          notifyUi(ev.currentTarget as Element);
                        }
                      }}
                      @mousedown=${(ev: MouseEvent) => ev.preventDefault()}
                      @click=${(ev: Event) => commitSelection(item.id, ev.currentTarget as Element)}
                      class="combobox-option${isAct ? " active" : ""}"
                    >
                      <div class="combobox-option-main">
                        <span class="combobox-option-title">${item.name || item.id}</span>
                        <span class="combobox-option-id">${item.id}</span>
                      </div>
                      <span class="combobox-option-chips">
                        ${item.area_name ? html`<span class="chip">${item.area_name}</span>` : nothing}
                        ${dom ? html`<span class="chip">${dom}</span>` : nothing}
                        ${item.state_label
                          ? html`<span class=${toneToChipClass(item.state_tone)}>${item.state_label}</span>`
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
      ${ui.open && matchedItems.length === 0
        ? t("combobox.no_matches", undefined, opts.overlay)
        : ""}
    </span>
  </div>`;
}
