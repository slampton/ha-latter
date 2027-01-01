/**
 * Lean Eager Shell Stylesheet (`EAGER_STUDIO_STYLES`, `D-061`, `D-078`, `D-111`).
 *
 * Includes strictly the shell, layout, cards, form controls, Managed Devices / Sites data table,
 * chips, status dots, alerts, toasts, and base `<dialog class="studio-dialog">` chrome.
 * Heavy view-specific `DATA_STYLES` and modal-specific `DIALOG_STYLES` are adopted lazily
 * via `ensureLazyRootStyles(...)` when their coarse bundles load.
 * `${FORCED_COLORS_STYLES}` MUST remain the final interpolation (`[STUDIO FORCED-COLORS]`).
 */

import { css } from "../lib/lit.js";
import { CARD_STYLES } from "./cards.js";
import { CONTROL_STYLES } from "./controls.js";
import { LAYOUT_STYLES } from "./layout.js";
import { FORCED_COLORS_STYLES, TOKEN_STYLES } from "./tokens.js";

export const EAGER_DATA_AND_DIALOG_CHROME_STYLES = css`
  .table-wrap {
    position: relative;
    inline-size: 100%;
    overflow-x: auto;
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
  }
  .table-wrap:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }
  table.data-table { inline-size: 100%; border-collapse: collapse; text-align: start; }
  table.data-table th { padding: 0; border-block-end: 1px solid var(--studio-divider); white-space: nowrap; }
  .sort-btn {
    inline-size: 100%;
    padding: var(--studio-space-3);
    border: none;
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    font-size: var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    text-align: start;
    cursor: pointer;
  }
  .sort-btn:hover { color: var(--studio-text); }
  th[aria-sort="ascending"] .sort-btn,
  th[aria-sort="descending"] .sort-btn { color: var(--studio-primary-text); }
  table.data-table td,
  table.data-table tbody th {
    padding: var(--studio-space-3);
    border-block-end: 1px solid var(--studio-divider);
    white-space: nowrap;
    text-align: start;
  }
  table.data-table tbody tr:last-child td,
  table.data-table tbody tr:last-child th { border-block-end: none; }
  table.data-table tbody tr { cursor: pointer; }
  table.data-table tbody tr:hover,
  table.data-table tbody tr:focus-within,
  table.data-table tbody tr:focus-visible { background: var(--studio-hover); }
  th.col-name, td.col-name { font-weight: var(--studio-weight-medium); }
  table.data-table a { color: inherit; text-decoration: none; border-radius: var(--studio-radius-field); }
  table.data-table a:hover { text-decoration: underline; }
  table.data-table a:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
    text-decoration: underline;
  }
  td.col-open { color: var(--studio-text-secondary); text-align: end; }
  :host(:dir(rtl)) .col-open-chevron { display: inline-block; transform: scaleX(-1); }

  .chip {
    display: inline-flex;
    align-items: center;
    gap: var(--studio-space-1);
    min-block-size: var(--studio-chip-min-height);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font-size: var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .chip-primary { background: var(--studio-chip-primary-bg); color: var(--studio-chip-primary-text); }
  .chip-success { background: var(--studio-chip-success-bg); color: var(--studio-chip-success-text); }
  .chip-warning { background: var(--studio-chip-warning-bg); color: var(--studio-chip-warning-text); }
  .chip-error { background: var(--studio-chip-danger-bg); color: var(--studio-chip-danger-text); }

  .status-dot {
    display: inline-block;
    inline-size: 8px;
    block-size: 8px;
    margin-inline-end: var(--studio-space-2);
    border-radius: 50%;
    background: var(--studio-text-disabled);
  }
  .chip > .status-dot { margin-inline-end: var(--studio-space-1); }
  .status-dot.online { background: var(--studio-success); }
  .status-dot.update { background: var(--studio-warning); }

  .empty-state { padding-block: var(--studio-space-3); padding-inline: 0; color: var(--studio-text-secondary); }
  .loading-state {
    display: flex;
    align-items: center;
    gap: var(--studio-space-3);
    padding-block: var(--studio-space-5);
    padding-inline: 0;
    color: var(--studio-text-secondary);
  }
  .loading-state::before {
    content: "";
    inline-size: var(--studio-icon-size-xl);
    block-size: var(--studio-icon-size-xl);
    border: 2px solid var(--studio-divider);
    border-block-start-color: var(--studio-primary);
    border-radius: 50%;
  }
  @media (prefers-reduced-motion: no-preference) {
    .loading-state::before { animation: studio-spin 0.8s linear infinite; }
  }
  .studio-root:not(.is-loading) #studio-loading { display: none; }
  @keyframes studio-spin { to { transform: rotate(360deg); } }

  .alert {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-field);
    background: var(--studio-info-tint);
  }
  .alert-info { background: var(--studio-info-tint); border: 1px solid var(--studio-info); }
  .alert-error { background: var(--studio-error-tint); }
  .alert-warning { background: var(--studio-warning-tint); }
  .alert-body { display: flex; flex-direction: column; gap: var(--studio-space-1); min-inline-size: 0; }
  .alert-list { margin: 0; padding-inline-start: var(--studio-space-5); }

  .toast {
    position: fixed;
    inset: auto;
    inset-inline: 0;
    inset-block-end: var(--studio-space-5);
    margin-inline: auto;
    margin-block: 0;
    border: none;
    inline-size: fit-content;
    z-index: 50;
    display: flex;
    align-items: center;
    gap: var(--studio-space-3);
    max-inline-size: min(560px, calc(100vw - 32px));
    padding-block: var(--studio-space-3);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-field);
    background: var(--studio-toast-bg);
    color: var(--studio-toast-text);
    box-shadow: var(--studio-overlay-shadow);
  }
  .toast.error { background: var(--studio-danger-loud-bg); color: var(--studio-danger-loud-text); }
  .toast .btn-text { color: inherit; }
  .toast .btn-text:hover:not(:disabled) { background: var(--studio-toast-btn-hover); }
  .toast.error .btn-text:hover:not(:disabled) { background: var(--studio-toast-error-btn-hover); }

  dialog.studio-dialog {
    inline-size: min(460px, calc(100vw - 32px));
    max-block-size: calc(100dvh - 32px);
    padding: var(--studio-space-5);
    border: none;
    border-radius: var(--studio-radius-dialog);
    background: var(--studio-surface);
    color: var(--studio-text);
    box-shadow: var(--studio-overlay-shadow);
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-gutter: stable;
  }
  dialog.studio-dialog::backdrop { background: var(--studio-scrim); }
  dialog.studio-dialog.confirm-dialog { inline-size: min(480px, calc(100vw - 32px)); }
  dialog.studio-dialog .sr-only { inset-block-start: 0; inset-inline-start: 0; pointer-events: none; }
  .dialog-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-3);
    container-type: inline-size;
    overscroll-behavior: contain;
  }
  .dialog-header-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
  }
  .dialog-title {
    font-size: var(--studio-font-card-title);
    font-weight: var(--studio-weight-regular);
    line-height: var(--studio-line-height-condensed);
    text-wrap: balance;
  }
  .dialog-text { color: var(--studio-text-secondary); }
  .dialog-actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    margin-block-start: var(--studio-space-2);
  }
  .dialog-actions.with-secondary { justify-content: space-between; }
  .dialog-actions-end {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    margin-inline-start: auto;
  }

  .offscreen,
  .sr-only {
    position: absolute;
    inline-size: 1px;
    block-size: 1px;
    padding: 0;
    margin: 0;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }
`;

export const EAGER_STUDIO_STYLES = css`
  ${TOKEN_STYLES}
  ${LAYOUT_STYLES}
  ${CARD_STYLES}
  ${CONTROL_STYLES}
  ${EAGER_DATA_AND_DIALOG_CHROME_STYLES}
  ${FORCED_COLORS_STYLES}
`;
