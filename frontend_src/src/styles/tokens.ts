/**
 * Latter Studio Design System Tokens (`:host`, `:host([dark])`), RTL Root Reset,
 * Upgrade/Offline Banners, Reduced-Motion Reset, & Composed `STUDIO_STYLES` (`docs/studio-design.md` §3, `D-061`, `D-066`).
 * Literal font sizes, pixel spacing, and colors appear ONLY inside `:host` / `:host([dark])`.
 */

import { css } from "../lib/lit.js";
import { CARD_STYLES } from "./cards.js";
import { CONTROL_STYLES } from "./controls.js";
import { DATA_STYLES } from "./data.js";
import { DIALOG_STYLES } from "./dialogs.js";
import { LAYOUT_STYLES } from "./layout.js";

export const TOKEN_STYLES = css`
  :host {
    /* Typography & spacing scale */
    --studio-font-family: var(--ha-font-family-body, inherit);
    --studio-font-code: var(--ha-font-family-code, monospace);
    --studio-font-title: var(--ha-font-size-xl, 20px);
    --studio-font-section: var(--ha-font-size-l, 16px);
    --studio-font-body: var(--ha-font-size-m, 14px);
    --studio-font-secondary: var(--ha-font-size-s, 12px);
    --studio-font-caption: var(--ha-font-size-s, 12px);
    --studio-input-font-size: inherit;
    --studio-weight-regular: var(--ha-font-weight-normal, 400);
    --studio-weight-medium: var(--ha-font-weight-medium, 500);
    --studio-line-height: var(--ha-line-height-normal, 1.6);
    --studio-line-height-condensed: var(--ha-line-height-condensed, 1.2);
    --studio-font-card-title: var(--ha-card-header-font-size, var(--ha-font-size-2xl, 24px));
    --studio-card-title-tracking: -0.012em;
    --studio-space-1: var(--ha-space-1, 4px);
    --studio-space-2: var(--ha-space-2, 8px);
    --studio-space-3: var(--ha-space-3, 12px);
    --studio-space-4: var(--ha-space-4, 16px);
    --studio-space-card-top: var(--ha-space-5, 20px);
    --studio-space-5: var(--ha-space-6, 24px);

    /* Radii & geometry */
    --studio-radius-card: var(--ha-card-border-radius, var(--ha-border-radius-lg, 12px));
    --studio-radius-control: var(--ha-border-radius-md, 8px);
    --studio-radius-field: var(--ha-border-radius-sm, 4px);
    --studio-radius-button: var(--ha-button-border-radius, var(--ha-border-radius-pill, 9999px));
    --studio-radius-dialog: var(--ha-dialog-border-radius, var(--ha-border-radius-3xl, 24px));
    --studio-radius-pill: var(--ha-border-radius-pill, 9999px);
    --studio-card-border-width: var(--ha-card-border-width, 1px);
    --studio-control-height: var(--ha-button-height, 40px);
    --studio-control-height-compact: 32px;
    --studio-row-min-height: 56px;
    --studio-header-height: var(--header-height, 56px);
    --studio-sidebar-width: 244px;

    /* Surfaces & borders */
    --studio-bg: var(--primary-background-color, #fafafa);
    --studio-surface: var(--ha-card-background, var(--card-background-color, #ffffff));
    --studio-surface-alt: var(--secondary-background-color, #f0f0f0);
    --studio-header-bg: var(--app-header-background-color, var(--sidebar-background-color, #ffffff));
    --studio-header-text: var(--app-header-text-color, var(--primary-text-color, #212121));
    --studio-header-icon: var(--sidebar-icon-color, var(--secondary-text-color, #616161));
    --studio-header-border: var(--app-header-border-bottom, 1px solid var(--divider-color, rgba(0, 0, 0, 0.12)));
    --studio-sidebar-bg: var(--sidebar-background-color, var(--card-background-color, #ffffff));
    --studio-input-bg: var(--input-fill-color, rgba(0, 0, 0, 0.04));
    --studio-field-bg: var(--ha-color-form-background, var(--input-fill-color, #f5f5f5));
    --studio-field-bg-hover: var(--ha-color-form-background-hover, var(--studio-field-bg));
    --studio-field-line: var(--ha-color-border-neutral-loud, var(--input-idle-line-color, rgba(0, 0, 0, 0.42)));
    --studio-popup-bg: var(--card-background-color, #ffffff);
    --studio-divider: var(--divider-color, rgba(0, 0, 0, 0.12));
    --studio-card-border: var(--ha-card-border-color, var(--divider-color, rgba(0, 0, 0, 0.12)));
    --studio-text: var(--primary-text-color, #212121);
    --studio-text-secondary: color-mix(in srgb, var(--secondary-text-color, #5f6368) 78%, var(--primary-text-color, #212121));
    --studio-text-disabled: var(--disabled-text-color, #9e9e9e);
    --studio-primary: var(--primary-color, #007299);
    --studio-primary-text: var(--ha-color-on-primary-normal, color-mix(in srgb, var(--primary-color, #007299) 58%, var(--primary-text-color, #212121)));
    --studio-primary-tint: rgba(var(--rgb-primary-color, 0, 154, 199), 0.12);
    --studio-hover: rgba(var(--rgb-primary-text-color, 33, 33, 33), 0.06);

    /* WCAG 2.2 AA (>= 4.5:1) tonal fill/text pairs for buttons, active nav, & semantic chips */
    --studio-btn-accent-bg: var(--ha-color-fill-primary-loud-resting, #007299);
    --studio-btn-accent-bg-hover: var(--ha-color-fill-primary-loud-hover, var(--studio-btn-accent-bg));
    --studio-btn-accent-text: var(--ha-color-on-primary-loud, var(--text-primary-color, #ffffff));
    --studio-btn-tonal-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-btn-tonal-bg-hover: var(--ha-color-fill-primary-normal-hover, #c2e6f2);
    --studio-btn-tonal-text: var(--ha-color-on-primary-normal, #005b78);
    --studio-btn-plain-hover: var(--ha-color-fill-primary-quiet-resting, var(--studio-primary-tint));
    --studio-nav-active-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-nav-active-text: var(--ha-color-on-primary-normal, #005b78);

    --studio-chip-primary-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-chip-primary-text: var(--ha-color-on-primary-normal, #005b78);
    --studio-chip-success-bg: var(--ha-color-fill-success-normal-resting, #dcf2df);
    --studio-chip-success-text: var(--ha-color-on-success-normal, #1b5e20);
    --studio-chip-warning-bg: var(--ha-color-fill-warning-normal-resting, #fff0d1);
    --studio-chip-warning-text: var(--ha-color-on-warning-normal, #7a4900);
    --studio-chip-danger-bg: var(--ha-color-fill-danger-normal-resting, #fbe4e2);
    --studio-chip-danger-text: var(--ha-color-on-danger-normal, #9e1c13);

    --studio-danger-tonal-bg: var(--ha-color-fill-danger-normal-resting, #fbe4e2);
    --studio-danger-tonal-bg-hover: var(--ha-color-fill-danger-normal-hover, #f5cbc7);
    --studio-danger-tonal-text: var(--ha-color-on-danger-normal, #9e1c13);
    --studio-danger-loud-bg: var(--ha-color-fill-danger-loud-resting, #c62828);
    --studio-danger-loud-bg-hover: var(--ha-color-fill-danger-loud-hover, #ad1f1f);
    --studio-danger-loud-text: var(--ha-color-on-danger-loud, #ffffff);

    /* Per-shortcut badge style & semantic accent tokens (WCAG 2.2 AA >= 4.5:1) */
    --studio-swatch-dot-size: 12px;
    --studio-badge-glass-bg: #e8ecf0;
    --studio-badge-glass-fg: #212121;
    --studio-badge-glass-border: rgba(0, 0, 0, 0.14);
    --studio-badge-glass-primary-bg: var(--ha-color-fill-primary-normal-resting, #d8eff7);
    --studio-badge-glass-primary-fg: var(--ha-color-on-primary-normal, #005b78);
    --studio-badge-glass-primary-border: rgba(0, 114, 153, 0.28);
    --studio-badge-glass-gold-bg: #fef3c7;
    --studio-badge-glass-gold-fg: #78350f;
    --studio-badge-glass-gold-border: rgba(217, 119, 6, 0.32);
    --studio-badge-glass-green-bg: #dcfce7;
    --studio-badge-glass-green-fg: #14532d;
    --studio-badge-glass-green-border: rgba(22, 163, 74, 0.3);
    --studio-badge-glass-red-bg: #fee2e2;
    --studio-badge-glass-red-fg: #991b1b;
    --studio-badge-glass-red-border: rgba(220, 38, 38, 0.3);
    --studio-badge-glass-orange-bg: #ffedd5;
    --studio-badge-glass-orange-fg: #9a3412;
    --studio-badge-glass-orange-border: rgba(234, 88, 12, 0.32);

    --studio-badge-inv-bg: #1f2937;
    --studio-badge-inv-fg: #ffffff;
    --studio-badge-inv-primary-bg: var(--ha-color-fill-primary-loud-resting, #007299);
    --studio-badge-inv-primary-fg: var(--ha-color-on-primary-loud, #ffffff);
    --studio-badge-inv-gold-bg: #f59e0b;
    --studio-badge-inv-gold-fg: #1c1917;
    --studio-badge-inv-green-bg: #15803d;
    --studio-badge-inv-green-fg: #ffffff;
    --studio-badge-inv-red-bg: #c62828;
    --studio-badge-inv-red-fg: #ffffff;
    --studio-badge-inv-orange-bg: #c2410c;
    --studio-badge-inv-orange-fg: #ffffff;

    --studio-accent-dot-primary: var(--primary-color, #007299);
    --studio-accent-dot-gold: #d97706;
    --studio-accent-dot-green: #16a34a;
    --studio-accent-dot-red: #dc2626;
    --studio-accent-dot-orange: #ea580c;

    /* Switch, status, shadows, & scroll masks */
    --studio-switch-track: var(--ha-switch-background-color, var(--ha-color-fill-disabled-quiet-resting, #e0e0e0));
    --studio-switch-border: var(--ha-switch-border-color, var(--ha-color-border-neutral-normal, #7a7a7a));
    --studio-switch-thumb: var(--ha-switch-thumb-background-color, var(--ha-color-on-neutral-normal, #616161));
    --studio-switch-on-track: var(--ha-switch-checked-background-color, var(--ha-color-fill-primary-normal-resting, #d8eff7));
    --studio-switch-on-border: var(--ha-switch-checked-border-color, var(--ha-color-border-primary-loud, var(--primary-color, #009ac7)));
    --studio-switch-on-thumb: var(--ha-switch-checked-thumb-background-color, var(--ha-color-on-primary-normal, #005b78));
    --studio-switch-thumb-shadow: var(--ha-switch-thumb-box-shadow, var(--ha-box-shadow-s, 0 1px 2px rgba(0, 0, 0, 0.3)));
    --studio-toast-bg: var(--primary-text-color, #212121);
    --studio-toast-text: var(--card-background-color, #ffffff);
    --studio-toast-btn-hover: rgba(255, 255, 255, 0.16);
    --studio-toast-error-btn-hover: rgba(255, 255, 255, 0.14);
    --studio-scrollbar-thumb: var(--scrollbar-thumb-color, rgb(140, 140, 140));
    --studio-success: var(--success-color, #2e7d32);
    --studio-warning: var(--warning-color, #ef6c00);
    --studio-error: var(--error-color, #c62828);
    --studio-error-text: var(--ha-color-on-danger-normal, #9e1c13);
    --studio-info: var(--info-color, #0277bd);
    --studio-focus-ring-width: 2px;
    --studio-focus-ring-offset: 2px;
    --studio-focus-ring-offset-tight: 1px;
    --studio-focus-underline-shadow: inset 0 -1px 0 var(--studio-primary-text);
    --studio-error-underline-shadow: inset 0 -1px 0 var(--studio-error-text);
    --studio-tile-selected-shadow: 0 0 0 2px var(--studio-surface), 0 0 0 4px var(--studio-primary-text);
    --studio-warning-tint: color-mix(in srgb, var(--studio-warning) 14%, transparent);
    --studio-error-tint: color-mix(in srgb, var(--studio-error) 14%, transparent);
    --studio-info-tint: color-mix(in srgb, var(--studio-info) 14%, transparent);
    --studio-card-shadow: var(--ha-card-box-shadow, none);
    --studio-handoff-surface: color-mix(in srgb, var(--studio-primary) 8%, var(--studio-surface));
    --studio-handoff-ring: inset 0 0 0 1px var(--studio-primary);
    --studio-card-handoff-shadow: inset 0 0 0 1px var(--studio-primary), var(--studio-card-shadow);
    --studio-overlay-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    --studio-scrim: rgba(0, 0, 0, 0.5);
    --studio-media-bg: var(--secondary-background-color, #000000);
    --studio-photo-badge-bg: rgba(0, 0, 0, 0.68);
    --studio-photo-badge-text: #ffffff;
    --studio-photo-ring-selected: 0 0 0 2px var(--studio-primary);
    --studio-dropzone-bg: color-mix(in srgb, var(--studio-primary) 6%, var(--studio-input-bg));
    /* Visual tile-grid page editor tokens (D-086) */
    --studio-grid-dialog-width: min(740px, calc(100vw - 32px));
    --studio-grid-bezel-w: 6px;
    --studio-grid-bezel-flat-radius: 6px;
    --studio-grid-bezel-border: #2b3038;
    --studio-grid-bezel-shadow: 0 4px 16px rgba(0, 0, 0, 0.14);
    --studio-grid-screen-bg: var(--studio-surface-alt);
    --studio-grid-home-bar-w: 56px;
    --studio-grid-home-bar-h: 4px;
    --studio-grid-pip-size: 5px;
    --studio-grid-pip-active: var(--studio-primary);
    --studio-grid-pip-inactive: var(--studio-divider);
    --studio-grid-tile-gap: 6px;
    --studio-grid-tile-badge-hero: 40px;
    --studio-grid-tile-badge-compact: 26px;
    --studio-grid-tile-action-size: 32px;
    --studio-grid-resize-size: 32px;
    --studio-grid-resize-grip: 10px;
    --studio-grid-border-w: 1px;
    --studio-grid-border-strong-w: 2px;
    --studio-grid-ghost-valid-bg: color-mix(in srgb, var(--studio-primary) 18%, transparent);
    --studio-grid-ghost-valid-border: var(--studio-primary);
    --studio-grid-ghost-invalid-bg: color-mix(in srgb, var(--studio-error) 18%, transparent);
    --studio-grid-ghost-invalid-border: var(--studio-error);
    --studio-grid-empty-hover-bg: color-mix(in srgb, var(--studio-primary) 8%, var(--studio-input-bg));
    --studio-span-cell-size: 32px;
    --studio-span-cell-radius: 6px;
    --studio-icon-size-sm: 14px;
    --studio-icon-size-md: 16px;
    --studio-icon-size-lg: 18px;
    --studio-icon-size-xl: 20px;
    --studio-chip-min-height: 22px;
    --studio-combobox-max-h: 280px;
    --studio-field-width: 260px;
    --studio-field-width-compact: 140px;
    --studio-range-width: 140px;
    --studio-lux-input-width: 76px;
    --studio-content-max-width: 1140px;
    --studio-log-max-height: 380px;
    --studio-cam-preview-max-w: 360px;
    --studio-photo-pool-thumb-size: 48px;
    --studio-photo-picker-thumb-size: 88px;
    --studio-filmstrip-thumb-size: 56px;
    --studio-media-scroll-max-h: 360px;
    --studio-photo-picker-max-h: 320px;
    --studio-mdi-grid-max-h: 168px;
    --studio-color-hex-width: 120px;
    --studio-nav-scroll-mask-dir: to right;
    --studio-nav-scroll-mask: linear-gradient(
      var(--studio-nav-scroll-mask-dir),
      transparent 0,
      #000000 12px,
      #000000 calc(100% - 16px),
      transparent 100%
    );

    display: block;
    min-block-size: calc(100dvh - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
    background: var(--studio-bg);
    color: var(--studio-text);
    font-family: var(--studio-font-family);
    font-size:var(--studio-font-body);
    font-weight: var(--studio-weight-regular);
    line-height: var(--studio-line-height);
    -webkit-tap-highlight-color: transparent;
    color-scheme: light;
    scrollbar-color: var(--studio-scrollbar-thumb) transparent;
    scroll-padding-block-start: calc(var(--studio-header-height) + var(--studio-space-4));
  }
  :host([hidden]) { display: none; }

  :host([dark]) {
    --studio-bg: var(--primary-background-color, #111111);
    --studio-surface: var(--ha-card-background, var(--card-background-color, #1c1c1c));
    --studio-surface-alt: var(--secondary-background-color, #282828);
    --studio-header-bg: var(--app-header-background-color, var(--sidebar-background-color, #1c1c1c));
    --studio-header-text: var(--app-header-text-color, var(--primary-text-color, #e1e1e1));
    --studio-header-icon: var(--sidebar-icon-color, var(--secondary-text-color, #9b9b9b));
    --studio-header-border: var(--app-header-border-bottom, 1px solid var(--divider-color, rgba(225, 225, 225, 0.12)));
    --studio-sidebar-bg: var(--sidebar-background-color, var(--card-background-color, #1c1c1c));
    --studio-input-bg: var(--input-fill-color, rgba(255, 255, 255, 0.05));
    --studio-field-bg: var(--ha-color-form-background, var(--input-fill-color, #363636));
    --studio-field-line: var(--ha-color-border-neutral-loud, var(--input-idle-line-color, rgba(255, 255, 255, 0.42)));
    --studio-popup-bg: var(--card-background-color, #1c1c1c);
    --studio-divider: var(--divider-color, rgba(225, 225, 225, 0.12));
    --studio-card-border: var(--ha-card-border-color, var(--divider-color, rgba(225, 225, 225, 0.12)));
    --studio-text: var(--primary-text-color, #e1e1e1);
    --studio-text-secondary: var(--secondary-text-color, #a8a8a8);
    --studio-text-disabled: var(--disabled-text-color, #6f6f6f);
    --studio-primary: var(--primary-color, #38bdf8);
    --studio-primary-text: var(--ha-color-on-primary-normal, color-mix(in srgb, var(--primary-color, #4fc3f7) 85%, #ffffff));
    --studio-primary-tint: rgba(var(--rgb-primary-color, 56, 189, 248), 0.12);
    --studio-hover: rgba(var(--rgb-primary-text-color, 225, 225, 225), 0.06);

    --studio-btn-accent-bg: var(--ha-color-fill-primary-loud-resting, #006a8e);
    --studio-btn-accent-bg-hover: var(--ha-color-fill-primary-loud-hover, #007da3);
    --studio-btn-accent-text: var(--ha-color-on-primary-loud, #ffffff);
    --studio-btn-tonal-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-btn-tonal-bg-hover: var(--ha-color-fill-primary-normal-hover, #104559);
    --studio-btn-tonal-text: var(--ha-color-on-primary-normal, #7bd6f5);
    --studio-nav-active-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-nav-active-text: var(--ha-color-on-primary-normal, #7bd6f5);

    --studio-chip-primary-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-chip-primary-text: var(--ha-color-on-primary-normal, #7bd6f5);
    --studio-chip-success-bg: var(--ha-color-fill-success-normal-resting, #143619);
    --studio-chip-success-text: var(--ha-color-on-success-normal, #81e287);
    --studio-chip-warning-bg: var(--ha-color-fill-warning-normal-resting, #3b2a07);
    --studio-chip-warning-text: var(--ha-color-on-warning-normal, #ffd166);
    --studio-chip-danger-bg: var(--ha-color-fill-danger-normal-resting, #3d1614);
    --studio-chip-danger-text: var(--ha-color-on-danger-normal, #ff9b93);

    --studio-danger-tonal-bg: var(--ha-color-fill-danger-normal-resting, #3d1614);
    --studio-danger-tonal-bg-hover: var(--ha-color-fill-danger-normal-hover, #4f1d1a);
    --studio-danger-tonal-text: var(--ha-color-on-danger-normal, #ff9b93);
    --studio-danger-loud-bg: var(--ha-color-fill-danger-loud-resting, #c62828);
    --studio-danger-loud-bg-hover: var(--ha-color-fill-danger-loud-hover, #d32f2f);
    --studio-danger-loud-text: var(--ha-color-on-danger-loud, #ffffff);

    --studio-badge-glass-bg: #2c3138;
    --studio-badge-glass-fg: #f1f5f9;
    --studio-badge-glass-border: rgba(255, 255, 255, 0.16);
    --studio-badge-glass-primary-bg: var(--ha-color-fill-primary-normal-resting, #0b3545);
    --studio-badge-glass-primary-fg: var(--ha-color-on-primary-normal, #7bd6f5);
    --studio-badge-glass-primary-border: rgba(56, 189, 248, 0.34);
    --studio-badge-glass-gold-bg: #3d2b08;
    --studio-badge-glass-gold-fg: #fcd34d;
    --studio-badge-glass-gold-border: rgba(251, 191, 36, 0.34);
    --studio-badge-glass-green-bg: #10331e;
    --studio-badge-glass-green-fg: #6ee7b7;
    --studio-badge-glass-green-border: rgba(74, 222, 128, 0.32);
    --studio-badge-glass-red-bg: #3f1515;
    --studio-badge-glass-red-fg: #fca5a5;
    --studio-badge-glass-red-border: rgba(248, 113, 113, 0.34);
    --studio-badge-glass-orange-bg: #411e09;
    --studio-badge-glass-orange-fg: #fdba74;
    --studio-badge-glass-orange-border: rgba(251, 146, 60, 0.34);

    --studio-badge-inv-bg: #f1f5f9;
    --studio-badge-inv-fg: #111827;
    --studio-badge-inv-primary-bg: #38bdf8;
    --studio-badge-inv-primary-fg: #082f49;
    --studio-badge-inv-gold-bg: #fbbf24;
    --studio-badge-inv-gold-fg: #1c1917;
    --studio-badge-inv-green-bg: #4ade80;
    --studio-badge-inv-green-fg: #052e16;
    --studio-badge-inv-red-bg: #f87171;
    --studio-badge-inv-red-fg: #450a0a;
    --studio-badge-inv-orange-bg: #fb923c;
    --studio-badge-inv-orange-fg: #431407;

    --studio-accent-dot-primary: var(--primary-color, #38bdf8);
    --studio-accent-dot-gold: #fbbf24;
    --studio-accent-dot-green: #4ade80;
    --studio-accent-dot-red: #f87171;
    --studio-accent-dot-orange: #fb923c;
    --studio-grid-bezel-border: #464e59;
    --studio-grid-bezel-shadow: 0 6px 20px rgba(0, 0, 0, 0.4);

    --studio-switch-track: var(--ha-switch-background-color, var(--ha-color-fill-disabled-quiet-resting, #202020));
    --studio-switch-border: var(--ha-switch-border-color, var(--ha-color-border-neutral-normal, #7a7a7a));
    --studio-switch-thumb: var(--ha-switch-thumb-background-color, var(--ha-color-on-neutral-normal, #989898));
    --studio-switch-on-track: var(--ha-switch-checked-background-color, var(--ha-color-fill-primary-normal-resting, #0b3545));
    --studio-switch-on-border: var(--ha-switch-checked-border-color, var(--ha-color-border-primary-loud, var(--primary-color, #009ac7)));
    --studio-switch-on-thumb: var(--ha-switch-checked-thumb-background-color, var(--ha-color-on-primary-normal, #7bd6f5));
    --studio-toast-bg: var(--primary-text-color, #e1e1e1);
    --studio-toast-text: var(--card-background-color, #1c1c1c);
    --studio-toast-btn-hover: rgba(0, 0, 0, 0.12);
    --studio-scrollbar-thumb: var(--scrollbar-thumb-color, rgb(110, 110, 110));
    --studio-success: var(--success-color, #43a047);
    --studio-warning: var(--warning-color, #ffa600);
    --studio-error: var(--error-color, #db4437);
    --studio-error-text: var(--ha-color-on-danger-normal, #ff8a80);
    --studio-info: var(--info-color, #039be5);
    color-scheme: dark;
  }
  :host(:dir(rtl)) {
    --studio-nav-scroll-mask-dir: to left;
  }

  * { box-sizing: border-box; }
  .hidden { display: none !important; }
  .studio-root {
    min-block-size: calc(100dvh - env(safe-area-inset-top, 0px) - env(safe-area-inset-bottom, 0px));
    display: flex;
    flex-direction: column;
    background: var(--studio-bg);
  }
  h1, h2, h3, h4, p { margin: 0; }
  code, .mono {
    font-family: var(--studio-font-code);
    font-size:var(--studio-font-secondary);
  }
  a { color: var(--studio-btn-tonal-text); }

  /* Upgrade & offline / sleeping Device banners */
  .studio-rev-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding: var(--studio-space-2) var(--studio-space-4);
    background: var(--studio-chip-warning-bg);
    border-block-end: 1px solid var(--studio-warning);
    color: var(--studio-chip-warning-text);
    z-index: 40;
  }
  .offline-banner,
  .alert.offline-banner {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: var(--studio-space-3);
    padding: var(--studio-space-3) var(--studio-space-4);
    border: 1px solid var(--studio-divider);
    border-inline-start: 4px solid var(--studio-warning);
    border-radius: var(--studio-radius-control);
    background: var(--studio-surface);
    color: var(--studio-text);
  }
  .offline-banner-body {
    display: flex;
    flex-direction: column;
    gap: var(--studio-space-1);
    min-inline-size: 0;
    flex: 1 1 260px;
  }
  .offline-banner-body > span {
    color: var(--studio-text-secondary);
    font-size:var(--studio-font-secondary);
  }

  @media (prefers-reduced-motion: reduce) {
    :host { scroll-behavior: auto; }
  }

  @media (prefers-contrast: more) {
    :host {
      --studio-scrollbar-thumb: CanvasText;
      --studio-divider: rgba(0, 0, 0, 0.36);
      --studio-card-border: rgba(0, 0, 0, 0.36);
      --studio-field-line: rgba(0, 0, 0, 0.72);
    }
    :host([dark]) {
      --studio-divider: rgba(255, 255, 255, 0.36);
      --studio-card-border: rgba(255, 255, 255, 0.36);
      --studio-field-line: rgba(255, 255, 255, 0.72);
    }
  }

  @media (pointer: coarse) {
    :host {
      --studio-input-font-size: max(1rem, 1em);
      --studio-control-height: 44px;
      --studio-control-height-compact: 44px;
      --studio-grid-tile-action-size: 44px;
      --studio-grid-resize-size: 44px;
      --studio-span-cell-size: 44px;
    }
  }
`;

export const FORCED_COLORS_STYLES = css`
  @media (forced-colors: active) {
    select:focus-visible,
    .nav-device-switcher:focus-visible,
    input:focus-visible,
    input[type="text"]:focus-visible,
    input[type="search"]:focus-visible,
    input[type="number"]:focus-visible,
    input[type="time"]:focus-visible,
    input[type="password"]:focus-visible,
    textarea:focus-visible,
    button:focus-visible,
    a:focus-visible,
    summary:focus-visible,
    [tabindex]:focus-visible {
      outline: 2px solid Highlight;
      outline-offset: 2px;
    }
    .scope-tab.active,
    .nav-btn.active,
    .segmented button[aria-checked="true"],
    .pinned-page-tab.active,
    .pinned-page-tab[aria-selected="true"],
    .collection-chip-wrap.active,
    .pill.enabled,
    .photo-tile.selected,
    .photo-picker-item.selected,
    .crop-filmstrip-item.active,
    .accent-pill-btn[aria-checked="true"],
    .mdi-picker-btn.selected,
    .combobox-option.active,
    .combobox-option[aria-selected="true"],
    .span-matrix-cell.selected {
      outline: 2px solid Highlight;
      outline-offset: -2px;
      border-color: Highlight;
    }
    .switch {
      border-color: ButtonText;
    }
    .switch::after {
      border: 2px solid ButtonText;
      background: ButtonText;
    }
    .switch:checked {
      border-color: Highlight;
    }
    .switch:checked::after {
      border-color: Highlight;
      background: Highlight;
    }
    .swatch,
    .accent-swatch-dot {
      forced-color-adjust: none;
    }
    .signal-track,
    .upload-progress {
      border: 1px solid CanvasText;
    }
    .signal-fill,
    .upload-progress::-webkit-progress-value,
    .upload-progress::-moz-progress-bar {
      forced-color-adjust: none;
      background: Highlight;
    }
    .status-dot {
      border: 2px solid CanvasText;
    }
    .status-dot.online,
    .status-dot.update {
      border-color: Highlight;
    }
    .pill.drag-over-before,
    .pill.drag-over-after,
    .sortable-row.dragging,
    .pill.dragging {
      outline: 2px solid Highlight;
    }
    dialog.studio-dialog,
    .toast {
      border: 2px solid CanvasText;
    }
    .pinned-device-screen {
      border-color: CanvasText;
    }
    .pinned-page-tab.drop-target {
      outline: 2px dashed Highlight;
      border-color: Highlight;
    }
    .pinned-grid-tile.tile-accent-custom,
    .shortcut-icon-badge.accent-custom {
      border-color: CanvasText;
    }
    .alert-error,
    .alert-warning,
    .chip,
    .nav-badge,
    .pinned-grid-tile.tile-inverted,
    .pinned-grid-tile.tile-inverted.tile-accent-custom,
    .shortcut-icon-badge.badge-inverted,
    .shortcut-icon-badge.badge-inverted[class*="accent-"],
    .pinned-selection-toolbar,
    .group-managed-hint {
      border: 1px solid CanvasText;
    }
    .handoff-active,
    .card.handoff-active,
    .area-presence-box.handoff-active,
    .calibrate-target-box.handoff-active,
    .pinned-grid-tile.is-selected,
    .pinned-grid-tile.tile-inverted.is-selected,
    .pinned-grid-tile.tile-inverted.tile-accent-custom.is-selected {
      border-color: Highlight;
      outline: 2px solid Highlight;
      outline-offset: -2px;
    }
    .pinned-screen-pip.active {
      background: Highlight;
    }
    .btn,
    .btn-icon {
      border: 1px solid ButtonText;
    }
    .btn:disabled,
    .btn-icon:disabled {
      border-color: GrayText;
      color: GrayText;
    }
  }
`;

export { CARD_STYLES, CONTROL_STYLES, DATA_STYLES, DIALOG_STYLES, LAYOUT_STYLES };

export const STUDIO_STYLES = css`
  ${TOKEN_STYLES}
  ${LAYOUT_STYLES}
  ${CARD_STYLES}
  ${CONTROL_STYLES}
  ${DATA_STYLES}
  ${DIALOG_STYLES}
  ${FORCED_COLORS_STYLES}
`;
