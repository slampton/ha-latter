/**
 * Lazy-Loaded Encapsulated Pinned Tile-Grid Editor Island (`<latter-pinned-grid-editor>`, `D-111`).
 *
 * Dynamically `import()`ed when the Pinned App Config modal opens, keeping the 1,600-line
 * interactive grid editor out of the initial Studio bundle.
 */

import { nothing, type TemplateResult } from "../../lib/lit.js";
import { CARD_STYLES } from "../../styles/cards.js";
import { CONTROL_STYLES } from "../../styles/controls.js";
import { DATA_STYLES } from "../../styles/data.js";
import { DIALOG_STYLES } from "../../styles/dialogs.js";
import { ISLAND_BASE_STYLES } from "../../styles/island-base.js";
import { FORCED_COLORS_STYLES } from "../../styles/tokens.js";
import { renderPinnedGridEditor } from "../dialogs/pinned-grid-editor.js";
import { StudioIslandElement } from "./studio-island-base.js";

export class LatterPinnedGridEditor extends StudioIslandElement {
  static override styles = [
    ISLAND_BASE_STYLES,
    CARD_STYLES,
    CONTROL_STYLES,
    DATA_STYLES,
    DIALOG_STYLES,
    FORCED_COLORS_STYLES,
  ];

  override disconnectedCallback(): void {
    this.store?.cancelTransientTimer("pinned_grid_drag");
    super.disconnectedCallback();
  }

  protected override render(): TemplateResult | typeof nothing {
    const store = this.store;
    if (!store) return nothing;
    return renderPinnedGridEditor(store);
  }
}

if (
  typeof customElements !== "undefined" &&
  !customElements.get("latter-pinned-grid-editor")
) {
  customElements.define("latter-pinned-grid-editor", LatterPinnedGridEditor);
}
