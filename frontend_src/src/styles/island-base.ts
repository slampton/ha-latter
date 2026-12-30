/**
 * Shared Shadow DOM base reset for encapsulated `LitElement` Studio islands (`D-111`).
 * Inherits all `--studio-*` custom properties & `color-scheme` from `<latter-studio>`.
 */

import { css } from "../lib/lit.js";

export const ISLAND_BASE_STYLES = css`
  :host {
    display: block;
    box-sizing: border-box;
    min-inline-size: 0;
  }
  :host([hidden]) {
    display: none;
  }
  * {
    box-sizing: border-box;
  }
  .hidden {
    display: none !important;
  }
  h1,
  h2,
  h3,
  h4,
  p {
    margin: 0;
  }
  code,
  .mono {
    font-family: var(--studio-font-code);
    font-size: var(--studio-font-secondary);
  }
  a {
    color: var(--studio-btn-tonal-text);
  }
  dialog:modal,
  dialog::backdrop {
    overscroll-behavior: contain;
  }
`;
