/**
 * Reusable WAI-ARIA 1.2 Searchable Entity Combobox Wrapper (`components/controls/combobox.ts`, `D-062`, `D-111`).
 * Delegates all instance UI state & popover lifecycle to the encapsulated `<latter-entity-combobox>` island.
 */

import { html, type TemplateResult } from "../../lib/lit.js";
import {
  type ComboboxOptionItem,
  type EntityComboboxOptions,
  LatterEntityCombobox,
  matchComboboxOptions,
} from "../islands/latter-entity-combobox.js";

export {
  type ComboboxOptionItem,
  type EntityComboboxOptions,
  LatterEntityCombobox,
  matchComboboxOptions,
};

export function renderEntityCombobox(opts: EntityComboboxOptions): TemplateResult {
  return html`<latter-entity-combobox
    data-combobox-id=${opts.id}
    .config=${opts}
  ></latter-entity-combobox>`;
}
