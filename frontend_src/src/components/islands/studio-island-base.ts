/**
 * Slim Base Class for State-Owning `LitElement` Views & Editors (`D-111`).
 *
 * - Direct reactive `.store` property with `_upgradeStoreProperty()` for lazy ES module chunks.
 * - Targeted store subscription (`store.subscribe(...)`) when `subscribeToStoreUpdates` is enabled,
 *   without W3C `context-request` overhead or double root+island re-renders.
 * - Native `<dialog>` lifecycle is owned exclusively by `<latter-dialog>`.
 */

import { LitElement } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";

export abstract class StudioIslandElement extends LitElement {
  static override properties = {
    store: { attribute: false, noAccessor: true },
  };

  private _store: StudioStore | null = null;
  private _storeUnsub: (() => void) | null = null;
  private _mounted = false;
  protected subscribeToStoreUpdates = true;

  set store(value: StudioStore | null) {
    const prev = this._store;
    if (prev === value) return;
    this._store = value;
    this._bindStoreSubscription();
    this.requestUpdate("store", prev);
  }

  get store(): StudioStore | null {
    return this._store;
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
    const s = this._store;
    const active = this._mounted || this.isConnected;
    if (s && active && this.subscribeToStoreUpdates) {
      this._storeUnsub = s.subscribe(() => {
        this.requestUpdate();
      });
    }
    this.onStoreBound(active ? s : null);
  }

  protected onStoreBound(_store: StudioStore | null): void {
    // Subclasses can attach targeted high-rate channels (e.g. 4 Hz BLE survey deltas).
  }

  override connectedCallback(): void {
    this._mounted = true;
    this._upgradeStoreProperty();
    super.connectedCallback();
    this._bindStoreSubscription();
  }

  override disconnectedCallback(): void {
    this._mounted = false;
    this._storeUnsub?.();
    this._storeUnsub = null;
    this.onStoreBound(null);
    super.disconnectedCallback();
  }
}
