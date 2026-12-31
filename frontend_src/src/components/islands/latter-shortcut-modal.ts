/**
 * Lazy-Loaded Encapsulated Add/Edit Shortcut Modal Island (`<latter-shortcut-modal>`, `D-080`, `D-111`).
 *
 * Dynamically `import()`ed when the user opens Add/Edit Shortcut, owning its native `<dialog>`,
 * icon-search debounce cleanup, and memoized entity-option cache disposal in `disconnectedCallback()`.
 */

import { nothing, type PropertyValues, type TemplateResult } from "../../lib/lit.js";
import { CARD_STYLES } from "../../styles/cards.js";
import { CONTROL_STYLES } from "../../styles/controls.js";
import { DATA_STYLES } from "../../styles/data.js";
import { DIALOG_STYLES } from "../../styles/dialogs.js";
import { ISLAND_BASE_STYLES } from "../../styles/island-base.js";
import { FORCED_COLORS_STYLES } from "../../styles/tokens.js";
import {
  cancelShortcutIconSearchDebounce,
  clearShortcutEntityOptionsCache,
  renderShortcutDialog,
} from "../dialogs/shortcut-modal.js";
import { StudioIslandElement } from "./studio-island-base.js";

export class LatterShortcutModal extends StudioIslandElement {
  static override styles = [
    ISLAND_BASE_STYLES,
    CARD_STYLES,
    CONTROL_STYLES,
    DATA_STYLES,
    DIALOG_STYLES,
    FORCED_COLORS_STYLES,
  ];

  override disconnectedCallback(): void {
    const store = this.store;
    if (store) {
      cancelShortcutIconSearchDebounce(store);
      store.cancelTransientTimer("shortcut_custom_color_raf");
    }
    clearShortcutEntityOptionsCache();
    super.disconnectedCallback();
  }

  protected override updated(_changed: PropertyValues): void {
    const store = this.store;
    if (!store) return;
    this.syncNativeDialog(
      "latter-shortcut-modal",
      Boolean(store.shortcutModal.open),
      Boolean(store.confirmModal.open),
    );
  }

  protected override render(): TemplateResult | typeof nothing {
    const store = this.store;
    if (!store) return nothing;
    return renderShortcutDialog(store);
  }
}

if (
  typeof customElements !== "undefined" &&
  !customElements.get("latter-shortcut-modal")
) {
  customElements.define("latter-shortcut-modal", LatterShortcutModal);
}
