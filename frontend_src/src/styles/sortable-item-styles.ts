/**
 * Compact pill, semantic chip, and dock/shortcut badge styles shared by `<latter-sortable-list>`
 * without over-injecting full `DATA_STYLES` or `DIALOG_STYLES` (`D-111`).
 */

import { css } from "../lib/lit.js";

export const SORTABLE_ITEM_STYLES = css`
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

  .pill-list { display: flex; flex-wrap: wrap; gap: var(--studio-space-2); }
  .pill {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-1);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font: inherit;
    font-size: var(--studio-font-secondary);
    font-weight: var(--studio-weight-medium);
  }
  .pill.enabled {
    border-color: var(--studio-primary);
    background: var(--studio-chip-primary-bg);
    color: var(--studio-chip-primary-text);
  }
  .pill-move {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding: 0;
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .pill-move:hover:not(:disabled) { background: var(--studio-hover); color: var(--studio-primary-text); }
  .pill-move:disabled { opacity: 0.4; cursor: not-allowed; }
  :host(:dir(rtl)) .pill-move { transform: scaleX(-1); }
  .pill-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-inline-size: var(--studio-control-height-compact);
    min-block-size: var(--studio-control-height-compact);
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border: none;
    border-radius: var(--studio-radius-pill);
    background: transparent;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .pill-toggle:disabled { opacity: 0.5; cursor: not-allowed; }
  .pill .drag-handle { border-radius: var(--studio-radius-pill); color: inherit; }

  .dock-row {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    flex-wrap: wrap;
  }
  .dock-row .shortcut-item-info { flex: 1 1 180px; }
  .dock-row .shortcut-item-title,
  .dock-row .shortcut-item-meta { white-space: normal; overflow-wrap: anywhere; }
  .dock-row.shortcut-item-locked { border-style: dashed; background: transparent; }
  .dock-row.shortcut-item-locked .shortcut-icon-badge,
  .dock-row.shortcut-item-hidden .shortcut-icon-badge {
    background: var(--studio-surface-alt);
    color: var(--studio-text-secondary);
  }
  .shortcut-item-info {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
    flex: 1;
  }
  .shortcut-item-title {
    font-weight: var(--studio-weight-medium);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .shortcut-item-meta {
    font-size: var(--studio-font-secondary);
    color: var(--studio-text-secondary);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .shortcut-icon-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    inline-size: var(--studio-control-height-compact);
    block-size: var(--studio-control-height-compact);
    border-radius: var(--studio-radius-pill);
    border: 1px solid var(--studio-badge-glass-border);
    background: var(--studio-badge-glass-bg);
    color: var(--studio-badge-glass-fg);
    flex-shrink: 0;
  }
  .shortcut-icon-badge.accent-primary { background: var(--studio-badge-glass-primary-bg); color: var(--studio-badge-glass-primary-fg); border-color: var(--studio-badge-glass-primary-border); }
  .shortcut-icon-badge.accent-gold { background: var(--studio-badge-glass-gold-bg); color: var(--studio-badge-glass-gold-fg); border-color: var(--studio-badge-glass-gold-border); }
  .shortcut-icon-badge.accent-green { background: var(--studio-badge-glass-green-bg); color: var(--studio-badge-glass-green-fg); border-color: var(--studio-badge-glass-green-border); }
  .shortcut-icon-badge.accent-red { background: var(--studio-badge-glass-red-bg); color: var(--studio-badge-glass-red-fg); border-color: var(--studio-badge-glass-red-border); }
  .shortcut-icon-badge.accent-orange { background: var(--studio-badge-glass-orange-bg); color: var(--studio-badge-glass-orange-fg); border-color: var(--studio-badge-glass-orange-border); }
  .shortcut-icon-badge.accent-custom {
    background: color-mix(in srgb, var(--tile-custom-accent) 18%, var(--studio-surface));
    color: var(--studio-text);
    border-color: color-mix(in srgb, var(--tile-custom-accent) 45%, transparent);
  }
  .shortcut-icon-badge.badge-inverted { background: var(--studio-badge-inv-bg); color: var(--studio-badge-inv-fg); border-color: transparent; }
  .shortcut-icon-badge.badge-inverted.accent-primary { background: var(--studio-badge-inv-primary-bg); color: var(--studio-badge-inv-primary-fg); }
  .shortcut-icon-badge.badge-inverted.accent-gold { background: var(--studio-badge-inv-gold-bg); color: var(--studio-badge-inv-gold-fg); }
  .shortcut-icon-badge.badge-inverted.accent-green { background: var(--studio-badge-inv-green-bg); color: var(--studio-badge-inv-green-fg); }
  .shortcut-icon-badge.badge-inverted.accent-red { background: var(--studio-badge-inv-red-bg); color: var(--studio-badge-inv-red-fg); }
  .shortcut-icon-badge.badge-inverted.accent-orange { background: var(--studio-badge-inv-orange-bg); color: var(--studio-badge-inv-orange-fg); }
  .shortcut-icon-badge.badge-inverted.accent-custom { background: var(--tile-custom-accent); color: var(--tile-custom-accent-fg); }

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
