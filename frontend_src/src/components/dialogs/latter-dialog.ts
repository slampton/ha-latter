/**
 * Unified `<latter-dialog>` Custom Element (`src/components/dialogs/latter-dialog.ts`, `D-053`, `D-064`, `D-111`).
 *
 * Single top-layer `<dialog class="studio-dialog">` lifecycle & accessibility engine for all Studio modals:
 * - Light-DOM rendering inside its enclosing ShadowRoot (`createRenderRoot() { return this; }`) so
 *   `aria-labelledby` / `aria-describedby` IDs, `#latter-*-modal` selectors, and `<canvas>` refs work natively.
 * - Coordinates `showModal()` / `close()`, `suspended` (`dataset.suspendedByConfirm`), `WeakRef` opener
 *   focus capture & restoration, `createDialogBackdropHandlers()`, `[data-dialog-live-polite]`,
 *   `[data-dialog-live-assertive]`, and `errorMessage` / `modalError` rendering in one place.
 */

import {
  html,
  LitElement,
  nothing,
  type PropertyValues,
  type TemplateResult,
} from "../../lib/lit.js";
import { createDialogBackdropHandlers, isDialogSuspended } from "../controls/aria-helpers.js";

function getDeepActiveElement(): HTMLElement | null {
  let active: Element | null =
    typeof document !== "undefined" ? document.activeElement : null;
  while (active && active.shadowRoot?.activeElement) {
    active = active.shadowRoot.activeElement;
  }
  if (typeof HTMLElement === "undefined" || !(active instanceof HTMLElement)) {
    return null;
  }
  if (
    typeof document !== "undefined" &&
    (active === document.body || active === document.documentElement)
  ) {
    return null;
  }
  return active;
}

function focusElementSafe(el: HTMLElement | null): void {
  if (!el || !el.isConnected || typeof el.focus !== "function") return;
  if ("disabled" in el && (el as HTMLButtonElement).disabled) return;
  try {
    el.focus({ preventScroll: true });
  } catch {
    el.focus();
  }
}

export class LatterDialog extends LitElement {
  static override properties = {
    dialogId: { attribute: false },
    dialogClass: { attribute: false },
    open: { attribute: false },
    suspended: { attribute: false },
    busy: { attribute: false },
    labelledBy: { attribute: false },
    describedBy: { attribute: false },
    errorMessage: { attribute: false },
    politeText: { attribute: false },
    assertiveText: { attribute: false },
    onRequestClose: { attribute: false },
    onAfterOpenSync: { attribute: false },
    body: { attribute: false },
  };

  declare dialogId: string;
  declare dialogClass: string;
  declare open: boolean;
  declare suspended: boolean;
  declare busy: boolean;
  declare labelledBy: string;
  declare describedBy: string;
  declare errorMessage: string;
  declare politeText: string;
  declare assertiveText: string;
  declare onRequestClose: (() => void) | null;
  declare onAfterOpenSync: (() => void) | null;
  declare body: TemplateResult | typeof nothing;

  private _lastOpener: WeakRef<HTMLElement> | null = null;
  private _suspendedOpener: WeakRef<HTMLElement> | null = null;
  private _wasOpen = false;

  constructor() {
    super();
    this.dialogId = "";
    this.dialogClass = "";
    this.open = false;
    this.suspended = false;
    this.busy = false;
    this.labelledBy = "";
    this.describedBy = "";
    this.errorMessage = "";
    this.politeText = "";
    this.assertiveText = "";
    this.onRequestClose = null;
    this.onAfterOpenSync = null;
    this.body = nothing;
  }

  protected override createRenderRoot(): HTMLElement | DocumentFragment {
    return this;
  }

  override disconnectedCallback(): void {
    const dlg = this._getDialogEl();
    const shouldRestore = this._wasOpen && !this.suspended;
    const opener = shouldRestore ? (this._lastOpener?.deref() ?? null) : null;
    if (dlg?.open && typeof dlg.close === "function") {
      try {
        dlg.close();
      } catch {
        dlg.removeAttribute("open");
      }
    }
    this._lastOpener = null;
    this._suspendedOpener = null;
    this._wasOpen = false;
    super.disconnectedCallback();
    if (opener && opener.isConnected && !opener.closest?.("dialog")) {
      focusElementSafe(opener);
    }
  }

  private _getDialogEl(): HTMLDialogElement | null {
    return this.querySelector<HTMLDialogElement>("dialog.studio-dialog");
  }

  protected override updated(_changed: PropertyValues): void {
    const dlg = this._getDialogEl();
    if (!dlg) return;
    const effectiveOpen = Boolean(this.open && !this.suspended);

    if (effectiveOpen) {
      if (!this._wasOpen && !dlg.open) {
        const active = getDeepActiveElement();
        this._lastOpener =
          active && !dlg.contains(active) && typeof WeakRef === "function"
            ? new WeakRef(active)
            : this._lastOpener;
      }
      if (!dlg.open) {
        const wasSuspended = Boolean(dlg.dataset?.suspendedByConfirm);
        if (wasSuspended) {
          delete dlg.dataset.suspendedByConfirm;
        }
        dlg.returnValue = "";
        if (typeof dlg.showModal === "function") {
          try {
            dlg.showModal();
          } catch {
            dlg.setAttribute("open", "");
          }
        } else {
          dlg.setAttribute("open", "");
        }
        if (wasSuspended) {
          const prevInner = this._suspendedOpener?.deref() ?? null;
          this._suspendedOpener = null;
          if (prevInner && prevInner.isConnected && dlg.contains(prevInner)) {
            focusElementSafe(prevInner);
          }
        }
      }
      this._wasOpen = true;
      this.onAfterOpenSync?.();
    } else {
      if (dlg.open) {
        if (this.open && this.suspended) {
          const active = getDeepActiveElement();
          this._suspendedOpener =
            active && dlg.contains(active) && typeof WeakRef === "function"
              ? new WeakRef(active)
              : null;
          dlg.dataset.suspendedByConfirm = "1";
        }
        if (typeof dlg.close === "function") {
          try {
            dlg.close();
          } catch {
            dlg.removeAttribute("open");
          }
        } else {
          dlg.removeAttribute("open");
        }
      }
      if (!this.open && this._wasOpen) {
        this._wasOpen = false;
        this._suspendedOpener = null;
        const opener = this._lastOpener?.deref() ?? null;
        this._lastOpener = null;
        if (opener && opener.isConnected && !opener.closest?.("dialog")) {
          focusElementSafe(opener);
        }
      }
    }
  }

  protected override render(): TemplateResult {
    const isBusy = Boolean(this.busy);
    const requestClose = (): void => {
      if (this.open && !isBusy && !this.suspended) {
        this.onRequestClose?.();
      }
    };
    const backdrop = createDialogBackdropHandlers(requestClose, () => isBusy);
    const onClose = (ev: Event): void => {
      if (isDialogSuspended(ev)) return;
      requestClose();
    };
    const cls = this.dialogClass
      ? `studio-dialog ${this.dialogClass}`
      : "studio-dialog";

    if (!this.open) {
      return html`<dialog
        id=${this.dialogId || nothing}
        aria-labelledby=${this.labelledBy || nothing}
        aria-describedby=${this.describedBy || nothing}
        closedby=${isBusy ? "none" : "any"}
        @cancel=${backdrop.onCancel}
        @close=${onClose}
        @pointerdown=${backdrop.onPointerDown}
        @click=${backdrop.onClick}
        class=${cls}
      >
        ${nothing}
      </dialog>`;
    }

    const modalError = this.errorMessage;
    return html`<dialog
      id=${this.dialogId || nothing}
      aria-labelledby=${this.labelledBy || nothing}
      aria-describedby=${this.describedBy || nothing}
      closedby=${isBusy ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class=${cls}
    >
      <div
        data-dialog-live-polite
        role="status"
        aria-live="polite"
        aria-atomic="true"
        class="sr-only"
      >
        ${this.politeText}
      </div>
      <div
        data-dialog-live-assertive
        role="alert"
        aria-live="assertive"
        aria-atomic="true"
        class="sr-only"
      >
        ${this.assertiveText}
      </div>
      ${modalError
        ? html`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${modalError}</span></div>
          </div>`
        : nothing}
      ${this.body}
    </dialog>`;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("latter-dialog")) {
  customElements.define("latter-dialog", LatterDialog);
}

export interface RenderLatterDialogOptions {
  id: string;
  dialogClass?: string | undefined;
  open: boolean;
  suspended?: boolean | undefined;
  busy?: boolean | undefined;
  labelledBy: string;
  describedBy?: string | undefined;
  errorMessage?: string | undefined;
  politeText?: string | undefined;
  assertiveText?: string | undefined;
  onRequestClose: () => void;
  onAfterOpenSync?: (() => void) | undefined;
  body: TemplateResult | typeof nothing;
}

export function renderLatterDialog(opts: RenderLatterDialogOptions): TemplateResult {
  return html`<latter-dialog
    .dialogId=${opts.id}
    .dialogClass=${opts.dialogClass || ""}
    .open=${opts.open}
    .suspended=${Boolean(opts.suspended)}
    .busy=${Boolean(opts.busy)}
    .labelledBy=${opts.labelledBy}
    .describedBy=${opts.describedBy || ""}
    .errorMessage=${opts.errorMessage || ""}
    .politeText=${opts.politeText || ""}
    .assertiveText=${opts.assertiveText || ""}
    .onRequestClose=${opts.onRequestClose}
    .onAfterOpenSync=${opts.onAfterOpenSync ?? null}
    .body=${opts.body}
  ></latter-dialog>`;
}
