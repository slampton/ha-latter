/**
 * Encapsulated Pointer Drag-and-Drop (`≡`) + Focus-Preserving Keyboard Sortable List & Pill Island
 * (`<latter-sortable-list>`, `D-064`, `D-111`).
 *
 * - Owns drag session & polite reorder announcement per element instance
 * - Cleans up pointer capture, Escape key listener, and rAF automatically in `disconnectedCallback()`
 */

import { t } from "../../i18n/index.js";
import { html, LitElement, live, nothing, repeat, type TemplateResult } from "../../lib/lit.js";
import { CARD_STYLES } from "../../styles/cards.js";
import { CONTROL_STYLES } from "../../styles/controls.js";
import { DATA_STYLES } from "../../styles/data.js";
import { DIALOG_STYLES } from "../../styles/dialogs.js";
import { ISLAND_BASE_STYLES } from "../../styles/island-base.js";
import { FORCED_COLORS_STYLES } from "../../styles/tokens.js";

export interface SortableListOptions<T = unknown> {
  id: string;
  items: readonly T[];
  getKey: (item: T, index: number) => string;
  getLabel: (item: T, index: number) => string;
  renderHeader?: ((item: T, index: number) => unknown) | undefined;
  renderContent: (item: T, index: number) => unknown;
  renderActions?: ((item: T, index: number) => unknown) | undefined;
  onReorder: (fromIndex: number, toIndex: number) => void;
  ariaLabel?: string | undefined;
  rowClass?: string | ((item: T, index: number) => string) | undefined;
  canMoveItem?: ((item: T, index: number) => boolean) | undefined;
  emptyState?: TemplateResult | string | undefined;
  overlay?: Readonly<Record<string, string>> | null | undefined;
}

export interface PillListItem {
  token: string;
  label: string;
  enabled: boolean;
  disabled?: boolean;
}

export interface PillListOptions {
  id: string;
  ariaLabel?: string | undefined;
  items: readonly PillListItem[];
  onToggle: (token: string, nextEnabled: boolean) => void;
  onReorder?: ((fromEnabledIndex: number, toEnabledIndex: number) => void) | undefined;
  overlay?: Readonly<Record<string, string>> | null | undefined;
}

interface SnapshottedDragItem {
  el: HTMLElement;
  idx: number;
  midX: number;
  midY: number;
}

interface ActiveDragSession {
  listId: string;
  pointerId: number;
  orientation: "vertical" | "horizontal";
  fromIndex: number;
  overIndex: number;
  insertAfter: boolean;
  isRtl: boolean;
  itemRects: SnapshottedDragItem[];
  rafId: number | null;
  pendingX: number;
  pendingY: number;
  hasPendingMove: boolean;
  lastMarkedRow: HTMLElement | null;
  lastMarkedAfter: boolean;
  listEl?: HTMLElement | null;
  handleEl?: HTMLElement | null;
  onKeyCancel?: (ev: KeyboardEvent) => void;
}

function clearDragDomClasses(listEl: Element | null): void {
  if (!listEl) return;
  for (const el of listEl.querySelectorAll(".dragging, .drag-over-before, .drag-over-after")) {
    el.classList.remove("dragging", "drag-over-before", "drag-over-after");
  }
}

function computeDropTargetIndex(
  fromIndex: number,
  overIndex: number,
  insertAfter: boolean,
  total: number,
): number {
  let target = insertAfter ? overIndex + 1 : overIndex;
  if (target > fromIndex) {
    target -= 1;
  }
  return Math.max(0, Math.min(total - 1, target));
}

function applyDragHitTest(session: ActiveDragSession, clientX: number, clientY: number): void {
  session.hasPendingMove = false;
  if (!session.itemRects.length) return;

  let bestRow: HTMLElement | null = null;
  let bestIdx = session.fromIndex;
  let bestDist = Infinity;
  let bestAfter = false;

  for (const item of session.itemRects) {
    if (session.orientation === "vertical") {
      const dist = Math.abs(clientY - item.midY);
      if (dist < bestDist) {
        bestDist = dist;
        bestRow = item.el;
        bestIdx = item.idx;
        bestAfter = clientY > item.midY;
      }
    } else {
      const dist = Math.hypot(clientX - item.midX, (clientY - item.midY) * 1.5);
      if (dist < bestDist) {
        bestDist = dist;
        bestRow = item.el;
        bestIdx = item.idx;
        bestAfter = session.isRtl ? clientX < item.midX : clientX > item.midX;
      }
    }
  }

  session.overIndex = bestIdx;
  session.insertAfter = bestAfter;

  const markRow = bestRow && bestIdx !== session.fromIndex ? bestRow : null;
  if (markRow !== session.lastMarkedRow || bestAfter !== session.lastMarkedAfter) {
    if (session.lastMarkedRow) {
      session.lastMarkedRow.classList.remove("drag-over-before", "drag-over-after");
    }
    if (markRow) {
      markRow.classList.add(bestAfter ? "drag-over-after" : "drag-over-before");
    }
    session.lastMarkedRow = markRow;
    session.lastMarkedAfter = bestAfter;
  }
}

export class LatterSortableList extends LitElement {
  static override styles = [
    ISLAND_BASE_STYLES,
    CARD_STYLES,
    CONTROL_STYLES,
    DATA_STYLES,
    DIALOG_STYLES,
    FORCED_COLORS_STYLES,
  ];

  static override properties = {
    mode: { type: String, noAccessor: true },
    listOptions: { attribute: false, noAccessor: true },
    pillOptions: { attribute: false, noAccessor: true },
    descriptionText: { attribute: false, noAccessor: true },
  };

  private _mode: "list" | "pills" = "list";
  private _listOptions: SortableListOptions<unknown> | null = null;
  private _pillOptions: PillListOptions | null = null;
  private _descriptionText = "";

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

  get mode(): "list" | "pills" {
    return this._mode;
  }
  set mode(value: "list" | "pills") {
    const prev = this._mode;
    if (prev === value) return;
    this._mode = value;
    this.requestUpdate("mode", prev);
  }

  get listOptions(): SortableListOptions<unknown> | null {
    return this._listOptions;
  }
  set listOptions(value: SortableListOptions<unknown> | null) {
    const prev = this._listOptions;
    this._listOptions = value;
    this.requestUpdate("listOptions", prev);
  }

  get pillOptions(): PillListOptions | null {
    return this._pillOptions;
  }
  set pillOptions(value: PillListOptions | null) {
    const prev = this._pillOptions;
    this._pillOptions = value;
    this.requestUpdate("pillOptions", prev);
  }

  private _upgradeProp(prop: "mode" | "listOptions" | "pillOptions"): void {
    if (Object.prototype.hasOwnProperty.call(this, prop)) {
      const val = (this as unknown as Record<string, unknown>)[prop];
      delete (this as unknown as Record<string, unknown>)[prop];
      (this as unknown as Record<string, unknown>)[prop] = val;
    }
  }

  override connectedCallback(): void {
    this._upgradeProp("mode");
    this._upgradeProp("listOptions");
    this._upgradeProp("pillOptions");
    super.connectedCallback();
  }

  private activeDrag: ActiveDragSession | null = null;
  private liveStatus = "";

  override disconnectedCallback(): void {
    this.cancelDrag();
    this.liveStatus = "";
    super.disconnectedCallback();
  }

  private detachDragKeyCancel(session: ActiveDragSession | null): void {
    if (
      session?.rafId !== null &&
      session?.rafId !== undefined &&
      typeof cancelAnimationFrame === "function"
    ) {
      cancelAnimationFrame(session.rafId);
      session.rafId = null;
    }
    if (session?.onKeyCancel && typeof globalThis.removeEventListener === "function") {
      globalThis.removeEventListener("keydown", session.onKeyCancel, true);
    }
  }

  private cancelDrag(): void {
    const session = this.activeDrag;
    if (!session) return;
    this.activeDrag = null;
    this.detachDragKeyCancel(session);
    if (session.handleEl) {
      try {
        if (
          typeof session.handleEl.hasPointerCapture === "function" &&
          session.handleEl.hasPointerCapture(session.pointerId)
        ) {
          session.handleEl.releasePointerCapture(session.pointerId);
        }
      } catch {
        // Ignore release errors.
      }
    }
    clearDragDomClasses(session.listEl ?? null);
  }

  private announceReorder(
    itemLabel: string,
    toIndex: number,
    total: number,
    overlay: Readonly<Record<string, string>> | null | undefined,
  ): void {
    const msg = t(
      "common.reordered_status",
      { item: itemLabel, position: toIndex + 1, total },
      overlay,
    );
    this.liveStatus = msg;
    const liveEl = this.renderRoot.querySelector<HTMLElement>("[data-sortable-live]");
    if (liveEl) {
      liveEl.textContent = msg;
    }
  }

  private buildDragHandlers(opts: {
    listId: string;
    orientation: "vertical" | "horizontal";
    idx: number;
    total: number;
    itemLabel: string;
    overlay?: Readonly<Record<string, string>> | null | undefined;
    onReorder: (fromIndex: number, toIndex: number) => void;
  }) {
    const cancelSession = (handleEl: HTMLElement | null, pointerId: number): void => {
      if (
        !this.activeDrag ||
        this.activeDrag.listId !== opts.listId ||
        this.activeDrag.pointerId !== pointerId
      ) {
        return;
      }
      const session = this.activeDrag;
      this.activeDrag = null;
      this.detachDragKeyCancel(session);
      const listEl = handleEl?.closest("[data-sortable-list]") as HTMLElement | null;
      if (handleEl) {
        try {
          if (
            typeof handleEl.hasPointerCapture === "function" &&
            handleEl.hasPointerCapture(pointerId)
          ) {
            handleEl.releasePointerCapture(pointerId);
          }
        } catch {
          // Ignore release errors.
        }
      }
      clearDragDomClasses(listEl);
    };

    const onPointerDown = (ev: PointerEvent): void => {
      if (ev.button !== 0 || opts.total <= 1) return;
      const handle = ev.currentTarget as HTMLElement;
      const rowEl = handle.closest("[data-sortable-index]") as HTMLElement | null;
      const listEl = handle.closest("[data-sortable-list]") as HTMLElement | null;
      if (!rowEl || !listEl) return;
      ev.preventDefault();
      if (this.activeDrag) {
        this.cancelDrag();
      }
      try {
        handle.setPointerCapture(ev.pointerId);
      } catch {
        // Headless test environments may omit setPointerCapture.
      }
      const onKeyCancel = (kev: KeyboardEvent): void => {
        if (kev.key === "Escape") {
          kev.preventDefault();
          kev.stopPropagation();
          cancelSession(handle, ev.pointerId);
        }
      };
      if (typeof globalThis.addEventListener === "function") {
        globalThis.addEventListener("keydown", onKeyCancel, true);
      }
      const rows = Array.from(listEl.querySelectorAll<HTMLElement>(":scope > [data-sortable-index]"));
      const itemRects: SnapshottedDragItem[] = [];
      for (const r of rows) {
        const rIdx = Number(r.dataset.sortableIndex);
        if (!Number.isFinite(rIdx)) continue;
        const rect = r.getBoundingClientRect();
        if (!rect.width && !rect.height) continue;
        itemRects.push({
          el: r,
          idx: rIdx,
          midX: rect.left + rect.width / 2,
          midY: rect.top + rect.height / 2,
        });
      }
      const isRtl =
        opts.orientation === "horizontal" &&
        typeof getComputedStyle === "function" &&
        getComputedStyle(listEl).direction === "rtl";

      this.activeDrag = {
        listId: opts.listId,
        pointerId: ev.pointerId,
        orientation: opts.orientation,
        fromIndex: opts.idx,
        overIndex: opts.idx,
        insertAfter: false,
        isRtl,
        itemRects,
        rafId: null,
        pendingX: ev.clientX,
        pendingY: ev.clientY,
        hasPendingMove: false,
        lastMarkedRow: null,
        lastMarkedAfter: false,
        listEl,
        handleEl: handle,
        onKeyCancel,
      };
      clearDragDomClasses(listEl);
      rowEl.classList.add("dragging");
    };

    const onPointerMove = (ev: PointerEvent): void => {
      if (
        !this.activeDrag ||
        this.activeDrag.listId !== opts.listId ||
        this.activeDrag.pointerId !== ev.pointerId
      ) {
        return;
      }
      const session = this.activeDrag;
      session.pendingX = ev.clientX;
      session.pendingY = ev.clientY;
      session.hasPendingMove = true;
      if (typeof requestAnimationFrame !== "function") {
        applyDragHitTest(session, session.pendingX, session.pendingY);
        return;
      }
      if (session.rafId === null) {
        session.rafId = requestAnimationFrame(() => {
          session.rafId = null;
          if (this.activeDrag === session && session.hasPendingMove) {
            applyDragHitTest(session, session.pendingX, session.pendingY);
          }
        });
      }
    };

    const finishDrag = (ev: PointerEvent, cancelled: boolean): void => {
      if (
        !this.activeDrag ||
        this.activeDrag.listId !== opts.listId ||
        this.activeDrag.pointerId !== ev.pointerId
      ) {
        return;
      }
      const session = this.activeDrag;
      if (!cancelled && session.hasPendingMove) {
        applyDragHitTest(session, session.pendingX, session.pendingY);
      }
      this.activeDrag = null;
      this.detachDragKeyCancel(session);
      const handle = ev.currentTarget as HTMLElement;
      const listEl = handle.closest("[data-sortable-list]") as HTMLElement | null;
      try {
        if (
          typeof handle.hasPointerCapture === "function" &&
          handle.hasPointerCapture(ev.pointerId)
        ) {
          handle.releasePointerCapture(ev.pointerId);
        }
      } catch {
        // Ignore release errors.
      }
      clearDragDomClasses(listEl);
      if (cancelled) return;
      const toIndex = computeDropTargetIndex(
        session.fromIndex,
        session.overIndex,
        session.insertAfter,
        opts.total,
      );
      if (toIndex !== session.fromIndex) {
        opts.onReorder(session.fromIndex, toIndex);
        this.announceReorder(opts.itemLabel, toIndex, opts.total, opts.overlay);
      }
    };

    return {
      onPointerDown,
      onPointerMove,
      onPointerUp: (ev: PointerEvent) => finishDrag(ev, false),
      onPointerCancel: (ev: PointerEvent) => finishDrag(ev, true),
    };
  }

  private triggerKeyboardMove(opts: {
    listId: string;
    itemKey: string;
    itemLabel: string;
    preferredDir: "prev" | "next";
    fromIndex: number;
    toIndex: number;
    total: number;
    overlay?: Readonly<Record<string, string>> | null | undefined;
    onReorder: (fromIndex: number, toIndex: number) => void;
  }): void {
    opts.onReorder(opts.fromIndex, opts.toIndex);
    this.announceReorder(opts.itemLabel, opts.toIndex, opts.total, opts.overlay);

    requestAnimationFrame(() => {
      const listEl = this.renderRoot.querySelector(
        `[data-sortable-list="${CSS.escape(opts.listId)}"]`,
      );
      if (!listEl || !listEl.isConnected) return;
      const itemEl = listEl.querySelector(
        `[data-sortable-key="${CSS.escape(opts.itemKey)}"]`,
      ) as HTMLElement | null;
      if (!itemEl || !itemEl.isConnected) return;
      const sameBtn = itemEl.querySelector(
        `button[data-move-dir="${opts.preferredDir}"]:not(:disabled)`,
      ) as HTMLButtonElement | null;
      if (sameBtn) {
        sameBtn.focus({ preventScroll: true });
        return;
      }
      const altBtn = itemEl.querySelector(
        "button[data-move-dir]:not(:disabled), button:not(:disabled)",
      ) as HTMLButtonElement | null;
      altBtn?.focus({ preventScroll: true });
    });
  }

  private renderListMode(opts: SortableListOptions<unknown>): TemplateResult {
    const total = opts.items.length;
    if (total === 0) {
      return html`<div data-sortable-list=${opts.id} class="sortable-list">
        ${typeof opts.emptyState === "string"
          ? html`<p class="empty-state">${opts.emptyState}</p>`
          : opts.emptyState || nothing}
        <span
          data-sortable-live
          role="status"
          aria-live="polite"
          class="sr-only"
          .textContent=${live(this.liveStatus)}
        ></span>
      </div>`;
    }

    return html`<div
      data-sortable-list=${opts.id}
      role="group"
      aria-label=${opts.ariaLabel || nothing}
      class="sortable-list"
    >
      ${repeat(
        opts.items,
        (item, idx) => String(opts.getKey(item, idx)),
        (item, idx) => {
          const key = String(opts.getKey(item, idx));
          const label = opts.getLabel(item, idx);
          const movable = opts.canMoveItem ? opts.canMoveItem(item, idx) : true;
          const extraCls =
            typeof opts.rowClass === "function"
              ? opts.rowClass(item, idx)
              : opts.rowClass || "";
          const drag = this.buildDragHandlers({
            listId: opts.id,
            orientation: "vertical",
            idx,
            total,
            itemLabel: label,
            overlay: opts.overlay,
            onReorder: opts.onReorder,
          });

          const dragBtn =
            movable && total > 1
              ? html`<button
                  type="button"
                  tabindex="-1"
                  aria-hidden="true"
                  @pointerdown=${drag.onPointerDown}
                  @pointermove=${drag.onPointerMove}
                  @pointerup=${drag.onPointerUp}
                  @pointercancel=${drag.onPointerCancel}
                  @lostpointercapture=${drag.onPointerCancel}
                  class="drag-handle"
                >
                  ≡
                </button>`
              : nothing;

          const actionsEl = html`<div class="sortable-row-actions">
            ${movable && total > 1
              ? html`<button
                    type="button"
                    data-move-dir="prev"
                    aria-label=${t("action.move_up", { item: label }, opts.overlay)}
                    ?disabled=${idx === 0}
                    @click=${() =>
                      this.triggerKeyboardMove({
                        listId: opts.id,
                        itemKey: key,
                        itemLabel: label,
                        preferredDir: "prev",
                        fromIndex: idx,
                        toIndex: idx - 1,
                        total,
                        overlay: opts.overlay,
                        onReorder: opts.onReorder,
                      })}
                    class="btn-icon"
                  >
                    ↑
                  </button>
                  <button
                    type="button"
                    data-move-dir="next"
                    aria-label=${t("action.move_down", { item: label }, opts.overlay)}
                    ?disabled=${idx === total - 1}
                    @click=${() =>
                      this.triggerKeyboardMove({
                        listId: opts.id,
                        itemKey: key,
                        itemLabel: label,
                        preferredDir: "next",
                        fromIndex: idx,
                        toIndex: idx + 1,
                        total,
                        overlay: opts.overlay,
                        onReorder: opts.onReorder,
                      })}
                    class="btn-icon"
                  >
                    ↓
                  </button>`
              : nothing}
            ${opts.renderActions ? opts.renderActions(item, idx) : nothing}
          </div>`;

          if (opts.renderHeader) {
            return html`<div
              data-sortable-key=${key}
              data-sortable-index=${String(idx)}
              class="sortable-row sortable-row-stacked${extraCls ? ` ${extraCls}` : ""}"
            >
              <div class="sortable-row-head">
                ${dragBtn}
                <div class="sortable-row-title">${opts.renderHeader(item, idx)}</div>
                ${actionsEl}
              </div>
              <div class="sortable-row-content">${opts.renderContent(item, idx)}</div>
            </div>`;
          }

          return html`<div
            data-sortable-key=${key}
            data-sortable-index=${String(idx)}
            class="sortable-row${extraCls ? ` ${extraCls}` : ""}"
          >
            ${dragBtn}
            <div class="sortable-row-content">${opts.renderContent(item, idx)}</div>
            ${actionsEl}
          </div>`;
        },
      )}
      <span
        data-sortable-live
        role="status"
        aria-live="polite"
        class="sr-only"
        .textContent=${live(this.liveStatus)}
      ></span>
    </div>`;
  }

  private renderPillsMode(opts: PillListOptions): TemplateResult {
    const enabledItems = opts.items.filter((it) => it.enabled);
    const disabledItems = opts.items.filter((it) => !it.enabled);
    const enabledCount = enabledItems.length;
    const reorderFn = opts.onReorder;
    const canReorder = Boolean(reorderFn && enabledCount > 1);

    const descId = this._descriptionText ? `${opts.id}-shadow-desc` : "";
    return html`<div
      data-sortable-list=${opts.id}
      role="group"
      aria-label=${opts.ariaLabel || nothing}
      aria-describedby=${descId || nothing}
      class="pill-list"
    >
      ${descId
        ? html`<span id=${descId} class="sr-only">${this._descriptionText}</span>`
        : nothing}
      ${repeat(
        enabledItems,
        (item) => item.token,
        (item, idx) => {
          const drag = reorderFn
            ? this.buildDragHandlers({
                listId: opts.id,
                orientation: "horizontal",
                idx,
                total: enabledCount,
                itemLabel: item.label,
                overlay: opts.overlay,
                onReorder: reorderFn,
              })
            : null;

          return html`<span
            data-sortable-key=${item.token}
            data-sortable-index=${canReorder ? String(idx) : nothing}
            class="pill enabled"
          >
            ${canReorder && drag
              ? html`<button
                  type="button"
                  tabindex="-1"
                  aria-hidden="true"
                  @pointerdown=${drag.onPointerDown}
                  @pointermove=${drag.onPointerMove}
                  @pointerup=${drag.onPointerUp}
                  @pointercancel=${drag.onPointerCancel}
                  @lostpointercapture=${drag.onPointerCancel}
                  class="drag-handle"
                >
                  ≡
                </button>`
              : nothing}
            ${canReorder && reorderFn
              ? html`<button
                  type="button"
                  data-move-dir="prev"
                  aria-label=${t("action.move_earlier", { item: item.label }, opts.overlay)}
                  ?disabled=${idx === 0}
                  @click=${() =>
                    this.triggerKeyboardMove({
                      listId: opts.id,
                      itemKey: item.token,
                      itemLabel: item.label,
                      preferredDir: "prev",
                      fromIndex: idx,
                      toIndex: idx - 1,
                      total: enabledCount,
                      overlay: opts.overlay,
                      onReorder: reorderFn,
                    })}
                  class="pill-move"
                >
                  ‹
                </button>`
              : nothing}
            <button
              type="button"
              aria-pressed="true"
              ?disabled=${Boolean(item.disabled)}
              @click=${() => opts.onToggle(item.token, false)}
              class="pill-toggle"
            >
              ${item.label}
            </button>
            ${canReorder && reorderFn
              ? html`<button
                  type="button"
                  data-move-dir="next"
                  aria-label=${t("action.move_later", { item: item.label }, opts.overlay)}
                  ?disabled=${idx === enabledCount - 1}
                  @click=${() =>
                    this.triggerKeyboardMove({
                      listId: opts.id,
                      itemKey: item.token,
                      itemLabel: item.label,
                      preferredDir: "next",
                      fromIndex: idx,
                      toIndex: idx + 1,
                      total: enabledCount,
                      overlay: opts.overlay,
                      onReorder: reorderFn,
                    })}
                  class="pill-move"
                >
                  ›
                </button>`
              : nothing}
          </span>`;
        },
      )}
      ${repeat(
        disabledItems,
        (item) => `off:${item.token}`,
        (item) => html`<span class="pill">
          <button
            type="button"
            aria-pressed="false"
            ?disabled=${Boolean(item.disabled)}
            @click=${() => opts.onToggle(item.token, true)}
            class="pill-toggle"
          >
            ${item.label}
          </button>
        </span>`,
      )}
      <span
        data-sortable-live
        role="status"
        aria-live="polite"
        class="sr-only"
        .textContent=${live(this.liveStatus)}
      ></span>
    </div>`;
  }

  protected override render(): TemplateResult | typeof nothing {
    if (this.mode === "pills" && this.pillOptions) {
      return this.renderPillsMode(this.pillOptions);
    }
    if (this.listOptions) {
      return this.renderListMode(this.listOptions);
    }
    return nothing;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("latter-sortable-list")) {
  customElements.define("latter-sortable-list", LatterSortableList);
}
