/**
 * Title bar, two-pane RTL-safe sidebar shell, navigation badges, & two-column layout (`D-014`).
 */

import { css } from "../lib/lit.js";

export const LAYOUT_STYLES = css`
  .skip-link {
    position: fixed;
    inset-block-start: -100px;
    inset-inline-start: var(--studio-space-3);
    z-index: 60;
    padding-block: var(--studio-space-2);
    padding-inline: var(--studio-space-4);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-btn-accent-bg);
    color: var(--studio-btn-accent-text);
    font-weight: var(--studio-weight-medium);
    text-decoration: none;
    box-shadow: var(--studio-overlay-shadow);
  }
  .skip-link:focus-visible {
    inset-block-start: var(--studio-space-2);
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset);
  }

  header.latter-top-titlebar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-3);
    min-block-size: var(--studio-header-height);
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-3);
    background: var(--studio-header-bg);
    color: var(--studio-header-text);
    border-block-end: var(--studio-header-border);
    position: sticky;
    inset-block-start: 0;
    z-index: 30;
  }
  .titlebar-brand {
    display: flex;
    align-items: center;
    gap: var(--studio-space-3);
    font-size:var(--studio-font-title);
    font-weight: var(--studio-weight-regular);
    user-select: none;
  }
  .titlebar-brand .ha-menu-btn { color: var(--studio-header-icon); display: none; }
  :host([show-menu]) .titlebar-brand .ha-menu-btn { display: inline-flex; }
  .titlebar-title { padding-inline-start: var(--studio-space-3); }
  :host([show-menu]) .titlebar-title { padding-inline-start: 0; }
  .titlebar-actions {
    display: flex;
    align-items: center;
    gap: var(--studio-space-2);
  }

  .app-shell {
    display: grid;
    grid-template-columns: var(--studio-sidebar-width) minmax(0, 1fr);
    min-block-size: calc(100dvh - var(--studio-header-height) - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
  }
  aside.sidebar {
    min-inline-size: 0;
    background: var(--studio-sidebar-bg);
    border-inline-end: 1px solid var(--studio-divider);
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-2);
    padding-block: var(--studio-space-4);
    padding-inline: var(--studio-space-3);
    position: sticky;
    inset-block-start: var(--studio-header-height);
    block-size: calc(100dvh - var(--studio-header-height) - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
    overflow-y: auto;
    scrollbar-gutter: stable;
  }
  .scope-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--studio-space-1);
    padding: var(--studio-space-1);
    background: var(--studio-input-bg);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
  }
  .scope-tab {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-block-size: var(--studio-control-height-compact);
    border: none;
    border-radius: var(--studio-radius-control);
    background: transparent;
    color: var(--studio-text-secondary);
    font: inherit;
    font-weight: var(--studio-weight-medium);
    text-decoration: none;
    cursor: pointer;
  }
  .scope-tab.active {
    background: var(--studio-btn-tonal-bg);
    color: var(--studio-btn-tonal-text);
  }
  .nav-list {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
  }
  .nav-btn {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--studio-space-2);
    inline-size: 100%;
    min-block-size: var(--studio-control-height);
    padding-block: 0;
    padding-inline: var(--studio-space-3);
    border: none;
    border-radius: var(--studio-radius-control);
    background: transparent;
    color: var(--studio-text);
    font: inherit;
    font-weight: var(--studio-weight-medium);
    text-align: start;
    text-decoration: none;
    white-space: nowrap;
    cursor: pointer;
  }
  .nav-btn:hover { background: var(--studio-hover); }
  .nav-btn.active {
    background: var(--studio-nav-active-bg);
    color: var(--studio-nav-active-text);
  }
  .nav-device-context {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: var(--studio-space-2);
    padding-block-end: var(--studio-space-3);
    margin-block-end: var(--studio-space-2);
    border-block-end: 1px solid var(--studio-divider);
  }
  .nav-back-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    inline-size: var(--studio-control-height-compact);
    block-size: var(--studio-control-height-compact);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    text-decoration: none;
    cursor: pointer;
  }
  .nav-back-btn:hover {
    background: var(--studio-hover);
    color: var(--studio-text);
  }
  .nav-back-btn:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset-tight);
    border-color: var(--studio-primary-text);
  }
  .nav-back-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    --mdc-icon-size: var(--studio-icon-size-lg);
  }
  :host(:dir(rtl)) .nav-back-icon {
    transform: scaleX(-1);
  }
  .nav-device-title {
    flex: 1 1 auto;
    min-inline-size: 0;
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-1);
    font-size:var(--studio-font-section);
    font-weight: var(--studio-weight-medium);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .nav-device-switcher {
    flex: 1 1 auto;
    min-inline-size: 0;
    min-block-size: var(--studio-control-height-compact);
    padding-block: var(--studio-space-1);
    padding-inline: var(--studio-space-3);
    border: 1px solid var(--studio-divider);
    border-radius: var(--studio-radius-control);
    background: var(--studio-input-bg);
    color: var(--studio-text);
    font: inherit;
    font-size:var(--studio-input-font-size);
    font-weight: var(--studio-weight-medium);
    cursor: pointer;
  }
  .nav-device-switcher:hover {
    background: var(--studio-hover);
  }
  .nav-device-switcher:focus-visible {
    outline: var(--studio-focus-ring-width) solid var(--studio-primary-text);
    outline-offset: var(--studio-focus-ring-offset-tight);
    border-color: var(--studio-primary-text);
    box-shadow: none;
  }
  .nav-badge {
    min-inline-size: 20px;
    padding-block: 0;
    padding-inline: var(--studio-space-2);
    border-radius: var(--studio-radius-pill);
    background: var(--studio-input-bg);
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-caption);
    font-weight: var(--studio-weight-medium);
    text-align: center;
    font-variant-numeric: tabular-nums;
  }
  .main-area { min-inline-size: 0; }
  .content-wrap {
    max-inline-size: var(--studio-content-max-width);
    margin-block: 0;
    margin-inline: auto;
    padding: var(--studio-space-5);
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-4);
    container-type: inline-size;
    container-name: studio-content;
  }
  .content-wrap > section {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-4);
    min-inline-size: 0;
  }
  .page-title {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: var(--studio-space-2);
    font-size:var(--studio-font-title);
    font-weight: var(--studio-weight-regular);
    text-wrap: balance;
  }
  .page-subtitle {
    color: var(--studio-text-secondary);
    font-weight: var(--studio-weight-regular);
  }
  .is-loading .content-wrap > section { display: none !important; }
  .columns {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--studio-space-4);
    align-items: start;
  }
  .column {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-4);
    min-inline-size: 0;
  }
  @container studio-content (max-width: 760px) {
    .columns { grid-template-columns: minmax(0, 1fr); }
  }
  @media (max-width: 860px) {
    .titlebar-brand .ha-menu-btn { display: inline-flex; }
    .titlebar-title { padding-inline-start: 0; }
    .app-shell { grid-template-columns: minmax(0, 1fr); grid-template-rows: auto 1fr; }
    aside.sidebar {
      align-self: start;
      position: static;
      inset-block-start: auto;
      block-size: auto;
      padding-block: var(--studio-space-2);
      padding-inline: var(--studio-space-3);
      border-inline-end: none;
      border-block-end: 1px solid var(--studio-divider);
    }
    .nav-device-context {
      display: inline-flex;
      flex-direction: row;
      align-items: center;
      gap: var(--studio-space-1);
      flex-shrink: 0;
      padding-block-end: 0;
      margin-block-end: 0;
      padding-inline-end: var(--studio-space-2);
      margin-inline-end: var(--studio-space-1);
      border-block-end: none;
      border-inline-end: 1px solid var(--studio-divider);
    }
    .nav-back-btn {
      border-radius: var(--studio-radius-pill);
    }
    .nav-device-title { display: none; }
    .nav-device-switcher {
      flex: 0 1 auto;
      inline-size: auto;
      max-inline-size: var(--studio-field-width-compact);
      flex-shrink: 0;
      border-radius: var(--studio-radius-pill);
    }
    .nav-list {
      flex-direction: row;
      overflow-x: auto;
      mask-image: var(--studio-nav-scroll-mask);
      scroll-padding-inline: var(--studio-space-2);
      padding-block: var(--studio-space-1);
      padding-inline: var(--studio-space-1);
    }
    .nav-btn {
      inline-size: auto;
      border: 1px solid var(--studio-divider);
      border-radius: var(--studio-radius-pill);
    }
    .content-wrap {
      padding-block: var(--studio-space-4) var(--studio-space-5);
      padding-inline: var(--studio-space-3);
    }
    :host {
      scroll-padding-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
    }
  }
  @media (max-height: 500px) {
    header.latter-top-titlebar {
      position: static;
      inset-block-start: auto;
    }
    aside.sidebar {
      position: static;
      inset-block-start: auto;
      block-size: auto;
    }
    :host {
      scroll-padding-block-start: var(--studio-space-4);
    }
  }
`;
