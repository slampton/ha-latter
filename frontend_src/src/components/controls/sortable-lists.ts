/**
 * Sortable Lists & Pills Wrappers (`components/controls/sortable-lists.ts`, `D-064`, `D-111`).
 * Delegates drag state & polite live announcements to the encapsulated `<latter-sortable-list>` island.
 */

import { html, type TemplateResult } from "../../lib/lit.js";
import {
  LatterSortableList,
  type PillListItem,
  type PillListOptions,
  type SortableListOptions,
} from "../islands/latter-sortable-list.js";

export {
  LatterSortableList,
  type PillListItem,
  type PillListOptions,
  type SortableListOptions,
};

export function renderSortableList<T>(opts: SortableListOptions<T>): TemplateResult {
  return html`<latter-sortable-list
    id=${opts.id}
    mode="list"
    .listOptions=${opts as SortableListOptions<unknown>}
  ></latter-sortable-list>`;
}

export function renderPillList(opts: PillListOptions): TemplateResult {
  return html`<latter-sortable-list
    id=${opts.id}
    mode="pills"
    .pillOptions=${opts}
  ></latter-sortable-list>`;
}
