/**
 * Shared Base Class for Encapsulated `LitElement` Feature Islands (`D-111`).
 *
 * - Consumes `StudioStore` via W3C `context-request` (`studioStoreContext`) with optional
 *   direct `.store` property fallback for standalone unit testing.
 * - Handles `_upgradeProperty("store")` so lazy-loaded ES module chunks upgrade cleanly
 *   when `.store` was set before `customElements.define(...)` executed.
 * - Auto-subscribes/unsubscribes to store updates in `connectedCallback()` / `disconnectedCallback()`.
 * - Provides `syncNativeDialog(...)` following Modern Web Guidance `<dialog>` lifecycle rules.
 */

import { ContextConsumer } from "../../lib/context.js";
import { LitElement } from "../../lib/lit.js";
import { type StudioStore, studioStoreContext } from "../../state/store.js";
import type { StudioStoreContext } from "../../state/store-types.js";

export abstract class StudioIslandElement extends LitElement {
  static override properties = {
    store: { attribute: false, noAccessor: true },
  };

  private _explicitStore: StudioStore | null = null;
  private _storeUnsub: (() => void) | null = null;
  private _lastDialogOpener: WeakRef<HTMLElement> | null = null;
  private _suspendedOpener: WeakRef<HTMLElement> | null = null;
  private _wasDialogOpen = false;
  protected subscribeToStoreUpdates = true;

  protected readonly storeConsumer: ContextConsumer<StudioStoreContext> = new ContextConsumer(
    this,
    studioStoreContext,
    () => {
      this._bindStoreSubscription();
    },
  );

  set store(value: StudioStore | null) {
    const prev = this._explicitStore;
    if (prev === value) return;
    this._explicitStore = value;
    this._bindStoreSubscription();
    this.requestUpdate("store", prev);
  }

  get store(): StudioStore | null {
    return (
      this._explicitStore ??
      ((this.storeConsumer.value as StudioStore | undefined) ?? null)
    );
  }

  private _upgradeStoreProperty(): void {
    if (Object.prototype.hasOwnProperty.call(this, "store")) {
      const value = (this as unknown as { store: StudioStore | null }).store;
      delete (this as unknown as Record<string, unknown>).store;
      this.store = value;
    }
  }

  private _bindStoreSubscription(): void {
    this._storeUnsub?.();
    this._storeUnsub = null;
    const s = this.store;
    if (s && this.isConnected && this.subscribeToStoreUpdates) {
      this._storeUnsub = s.subscribe(() => {
        this.requestUpdate();
      });
    }
    this.onStoreBound(this.isConnected ? s : null);
  }

  protected onStoreBound(_store: StudioStore | null): void {
    // Subclasses can override to attach additional per-store channels (e.g. 4 Hz BLE deltas).
  }

  override connectedCallback(): void {
    this._upgradeStoreProperty();
    super.connectedCallback();
    this._bindStoreSubscription();
  }

  override disconnectedCallback(): void {
    const shouldRestoreFocus = this._wasDialogOpen && !this.store?.hasOpenModal;
    const opener = shouldRestoreFocus ? (this._lastDialogOpener?.deref() ?? null) : null;
    this._storeUnsub?.();
    this._storeUnsub = null;
    this.onStoreBound(null);
    this._lastDialogOpener = null;
    this._suspendedOpener = null;
    this._wasDialogOpen = false;
    super.disconnectedCallback();
    if (opener && opener.isConnected && !opener.closest?.("dialog")) {
      try {
        opener.focus({ preventScroll: true });
      } catch {
        opener.focus?.();
      }
    }
  }

  /**
   * Synchronize a native `<dialog>` inside this island's Shadow Root, coordinating cleanly
   * with `store.confirmModal.open` suspension, `returnValue` reset, and opener focus return.
   */
  protected syncNativeDialog(
    dialogId: string,
    wantOpen: boolean,
    suspendedByConfirm: boolean,
  ): HTMLDialogElement | null {
    const dlg = this.renderRoot.querySelector<HTMLDialogElement>(`#${dialogId}`);
    if (!dlg) return null;
    const effectiveOpen = wantOpen && !suspendedByConfirm;

    if (effectiveOpen) {
      if (!this._wasDialogOpen && !dlg.open) {
        const active = this._getDeepActiveElement();
        this._lastDialogOpener =
          active && typeof WeakRef === "function" ? new WeakRef(active) : null;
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
          const suspended = this._suspendedOpener?.deref() ?? null;
          this._suspendedOpener = null;
          if (
            suspended &&
            suspended.isConnected &&
            dlg.contains(suspended) &&
            typeof suspended.focus === "function"
          ) {
            try {
              suspended.focus({ preventScroll: true });
            } catch {
              suspended.focus();
            }
          }
        }
      }
      this._wasDialogOpen = true;
    } else {
      if (dlg.open) {
        if (wantOpen && suspendedByConfirm) {
          const active = this._getDeepActiveElement();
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
      if (!wantOpen && this._wasDialogOpen) {
        this._wasDialogOpen = false;
        this._suspendedOpener = null;
        const opener = this._lastDialogOpener?.deref() ?? null;
        this._lastDialogOpener = null;
        if (opener && opener.isConnected && !opener.closest?.("dialog")) {
          try {
            opener.focus({ preventScroll: true });
          } catch {
            opener.focus?.();
          }
        }
      }
    }

    const s = this.store;
    if (s && effectiveOpen) {
      const politeEl = dlg.querySelector<HTMLElement>("[data-dialog-live-polite]");
      if (politeEl && politeEl.textContent !== s.politeAnnouncement) {
        politeEl.textContent = s.politeAnnouncement;
      }
      const assertiveEl = dlg.querySelector<HTMLElement>("[data-dialog-live-assertive]");
      if (assertiveEl && assertiveEl.textContent !== s.assertiveAnnouncement) {
        assertiveEl.textContent = s.assertiveAnnouncement;
      }
    }
    return dlg;
  }

  private _getDeepActiveElement(): HTMLElement | null {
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
}
