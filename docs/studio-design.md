# Latter Studio design guide

This guide is the standard for Latter Studio, the admin panel in the Home Assistant sidebar (authored in modular TypeScript under `frontend_src/` on stock `lit` v3.3.3 + `focusSafe` / `live` / duplicate-key-safe `repeat` in `src/lib/lit.ts`, type-checked with mandatory `tsc --noEmit`, and bundled via stock `esbuild` in `frontend_src/build.mjs` into `custom_components/latter/frontend/latter-studio.js`, a hash-pinned lazy `latter-studio-mdi.js` icon-catalog chunk, deterministic `.gz`/`.br` precompressed siblings, and `custom_components/latter/studio/locales/en.json`). Read it before changing Studio. Every change to Studio follows it. The parts that can be checked automatically are enforced by the project's verification checks, named in brackets below (for example `[STUDIO TOKENS]`).

The [decision log](#decision-log) at the end records the standing choices behind this guide.

---

## 1. Purpose and scope

Studio owns three things:

1. **Latter-only settings**: options that exist only in Latter, such as shared entities, remote control groups, BLE calibration, wallpapers, the App Dock, and each Device's Latter settings.
2. **Cross-device actions**: Device groups, staged batch controls, BLE calibration and adoption, backups.
3. **Health and status**: what a Device is doing now and what needs attention.

Raw per-entity controls stay on Home Assistant's device page. Studio shows only a curated set of a Device's entities, in context, and links to Home Assistant for the rest (**Open in Home Assistant**). Studio never duplicates a Home Assistant screen. Clicking **Configure** on the Latter integration card in Home Assistant opens Studio directly (`config_panel_domain=DOMAIN`, D-060), and Studio operates standalone with zero displays configured for BLE Area presence and sensor fusion (D-060).

## 2. The "real feature" rule

Every control in Studio is wired end to end, or it doesn't ship.

- A control reads a real value and writes it through a real handler that has a real effect (a config entry, a subentry, `.storage/latter.site`, a service call, an entity of the bound Device, or a Protocol v1 payload).
- No placeholders, demo values, "coming soon" sections, or settings that are stored but never read.
- **Unknown renders as `—`.** Never show a made-up value ("Online", "Plugged in", "Connected", a hard-coded version) when the real value is unknown. Battery vs. Power status tiles gate strictly on `capabilities.has_battery` (`Plugged in` on non-battery panels), and Firmware tiles gate on real `update.*` entity state (`—` when unknown; D-003, D-066).
- A payload field the UI doesn't read is removed. A command the UI doesn't call is removed.
- If a feature can't be finished, it's removed from Studio until it can.

## 3. Design tokens

Studio matches Home Assistant's own settings pages. Every visual value comes from a token. Tokens are defined **once**, in the `:host` block of `src/styles/tokens.ts` (which composes `STUDIO_STYLES` across `src/styles/{tokens,layout,cards,controls,data,dialogs}.ts`), and each one reads a Home Assistant theme variable with a fallback. No other rule in any stylesheet contains a font size, a pixel spacing value, or a color literal (`[STUDIO TOKENS]`: zero allowed outside `:host`).

Component rules use CSS **logical properties** (`margin-inline-*`, `padding-inline-*`, `inset-inline-*`, `border-inline-*`, `text-align: start`, plus `:host(:dir(rtl))` directional overrides) so right-to-left locales mirror automatically without horizontal drift (D-061).

Markup carries no inline styles (`[STUDIO INLINE STYLES]`). The one exception is a data-driven custom property, set from data on the element that needs it (`style="--signal-pct: 62%"`, `el.style.setProperty("--swatch-color", color)`), and read by a class rule.

### Type scale

| Role | Size / weight | Token | HA variable (matches) |
| :--- | :--- | :--- | :--- |
| Toolbar and page title | 20 / 400 | `--studio-font-title` | `--ha-font-size-xl` (hass-subpage toolbar) |
| Card and dialog title | 24 / 400, tracking -0.012em, line height 1.2 | `--studio-font-card-title` | `--ha-card-header-font-size`, `--ha-font-size-2xl` (ha-card header) |
| Sub-section title | 14 / 500 | `--studio-font-body` | `--ha-font-size-m` |
| Body and row label | 14 / 400, line height 1.6 | `--studio-font-body` | `--ha-font-size-m`, `--ha-line-height-normal` |
| Secondary text | 12 / 400, `--secondary-text-color` | `--studio-font-secondary` | `--ha-font-size-s` (ha-settings-row description) |
| Caption (chips, table heads) | 12 / 500 | `--studio-font-caption` | `--ha-font-size-s` |

Two weights only: `--ha-font-weight-normal` (400) and `--ha-font-weight-medium` (500). Fonts come from `--ha-font-family-body` and, for code, `--ha-font-family-code`. No hard-coded font stacks: the fallback is `inherit`, so a theme's font always wins.

### Spacing

A 4 px grid: **4, 8, 12, 16, 20, 24** (`--studio-space-1` … `-4`, `--studio-space-card-top`, `--studio-space-5`, from `--ha-space-1` … `-6`).

| Use | Value | Matches |
| :--- | :--- | :--- |
| Page padding | 24 (16 on narrow screens) | HA config pages |
| Card header padding | 20 top, 16 sides; 16 to the content | ha-card header (`20 16 24`, content pulled up 8) |
| Card content padding | 16 | ha-card `.card-content` |
| Card actions padding | 8, top divider | ha-card `.card-actions` |
| Gap between cards | 16 | |
| Settings row | min height 56, 8 vertical, no divider (a divider between stacked rows on narrow cards) | ha-settings-row |
| Gap between controls | 8 | |

### Sizes and radii

| Element | Size | Radius | Matches |
| :--- | :--- | :--- | :--- |
| Card | border `--ha-card-border-width` (1) in `--ha-card-border-color` | `--ha-card-border-radius` → `--ha-border-radius-lg` (12) | ha-card |
| Button | 40 high (compact 32), 16 side padding (compact 12), 14 / 500 | `--ha-button-border-radius` → pill | ha-button (`m` and `s`) |
| Text field and select | 40 high, filled: `--ha-color-form-background`, 1 px `--ha-color-border-neutral-loud` underline, 2 px primary underline on focus | `--ha-border-radius-sm` (4) on top, square bottom | ha-input (material appearance) |
| Switch | 48 × 24 outlined track, 18 thumb | pill | ha-switch |
| Dialog | | `--ha-dialog-border-radius` → `--ha-border-radius-3xl` (24) | ha-dialog |
| Inner boxes (list blocks, logs, previews) | 1 px divider border | `--ha-border-radius-md` (8) | |
| Toolbar | `--header-height` (56), `--app-header-border-bottom` | | hass-subpage |

### Colors

Colors come only from Home Assistant theme variables, meeting **WCAG 2.2 AA (`>= 4.5:1`)** text and interactive contrast across light and dark themes (D-061, D-062):

- Surfaces: `--primary-background-color` (page), `--card-background-color` / `--ha-card-background` (cards, dialogs, select and combobox popups), `--secondary-background-color`, `--divider-color`; toolbar `--app-header-background-color`, `--app-header-text-color`, `--sidebar-icon-color`.
- Text: `--primary-text-color`, `--secondary-text-color`, `--disabled-text-color`.
- Accent: `--primary-color`; tints are `rgba(var(--rgb-primary-color), <alpha>)`, never a fixed blue.
- Buttons, as ha-button: accent (main action) `--ha-color-fill-primary-loud-resting` / `--ha-color-on-primary-loud`; filled (secondary) `--ha-color-fill-primary-normal-resting` / `--ha-color-on-primary-normal`; plain (text) `--ha-color-on-primary-normal` with a `--ha-color-fill-primary-quiet-resting` hover; danger `--ha-color-fill-danger-normal-resting` / `--ha-color-on-danger-normal`, and `--ha-color-fill-danger-loud-resting` for a confirmation.
- Chips and active navigation pills: semantic `--ha-color-fill-{primary,success,warning,danger}-normal-resting` paired with `--ha-color-on-{primary,success,warning,danger}-normal` so badge labels maintain `>= 4.5:1` contrast in both light and dark modes (D-061).
- Switch, as ha-switch: off `--ha-color-fill-disabled-quiet-resting` track, `--ha-color-border-neutral-normal` border, `--ha-color-on-neutral-normal` thumb; on `--ha-color-fill-primary-normal-resting` track, `--ha-color-border-primary-loud` border, `--ha-color-on-primary-normal` thumb. The `--ha-switch-*` overrides win.
- Fields: `--ha-color-form-background` (hover `--ha-color-form-background-hover`), `--ha-color-border-neutral-loud`.
- Status: `--success-color`, `--warning-color`, `--error-color`, `--info-color`.

Each of these falls back to the older variable a theme may still set (`--input-fill-color`, `--input-idle-line-color`, `--primary-color`, …), then to a literal.

**Light and dark mode.** Studio sets `color-scheme` from Home Assistant's effective mode (`Boolean(hass.themes?.darkMode)`, reflected as the host's `dark` attribute), so the browser draws native popups (select lists, file and color pickers, scrollbars) in the matching scheme. Select options also get the card background and the primary text color explicitly, because a theme's field fill can be translucent.

Literal colors appear only as token fallbacks inside `:host`. User data (a saved color swatch, a wallpaper thumbnail) is the only exception, and it's set from data, never written in CSS.

### Token block

```css
:host {
  --studio-font-family: var(--ha-font-family-body, inherit);
  --studio-font-code: var(--ha-font-family-code, monospace);
  --studio-font-title: var(--ha-font-size-xl, 20px);
  --studio-font-card-title: var(--ha-card-header-font-size, var(--ha-font-size-2xl, 24px));
  --studio-font-section: var(--ha-font-size-l, 16px);
  --studio-font-body: var(--ha-font-size-m, 14px);
  --studio-font-secondary: var(--ha-font-size-s, 12px);
  --studio-font-caption: var(--ha-font-size-s, 12px);
  --studio-weight-regular: var(--ha-font-weight-normal, 400);
  --studio-weight-medium: var(--ha-font-weight-medium, 500);
  --studio-line-height: var(--ha-line-height-normal, 1.6);
  --studio-space-1 … --studio-space-4: var(--ha-space-1 … -4);   /* 4, 8, 12, 16 */
  --studio-space-card-top: var(--ha-space-5, 20px);
  --studio-space-5: var(--ha-space-6, 24px);
  --studio-radius-card: var(--ha-card-border-radius, var(--ha-border-radius-lg, 12px));
  --studio-radius-control: var(--ha-border-radius-md, 8px);
  --studio-radius-field: var(--ha-border-radius-sm, 4px);
  --studio-radius-button: var(--ha-button-border-radius, var(--ha-border-radius-pill, 9999px));
  --studio-radius-dialog: var(--ha-dialog-border-radius, var(--ha-border-radius-3xl, 24px));
  --studio-control-height: var(--ha-button-height, 40px);
  --studio-control-height-compact: 32px;
  --studio-row-min-height: 56px;
  --studio-header-height: var(--header-height, 56px);
  /* Colors, each reading the HA variable with a fallback: */
  --studio-bg, --studio-surface, --studio-surface-alt, --studio-input-bg, --studio-popup-bg,
  --studio-header-bg, --studio-header-text, --studio-header-icon, --studio-header-border,
  --studio-field-bg, --studio-field-bg-hover, --studio-field-line,
  --studio-divider, --studio-card-border, --studio-card-border-width,
  --studio-text, --studio-text-secondary, --studio-text-disabled,
  --studio-primary, --studio-primary-tint, --studio-primary-tint-strong,
  --studio-btn-accent-*, --studio-btn-tonal-*, --studio-btn-plain-hover, --studio-danger-tonal-*, --studio-danger-loud-*,
  --studio-chip-*-bg, --studio-chip-*-text,
  --studio-switch-track, --studio-switch-border, --studio-switch-thumb, --studio-switch-on-*,
  --studio-success, --studio-warning, --studio-error, --studio-info (+ -tint),
  --studio-toast-bg, --studio-toast-text, --studio-scrollbar-thumb;
  color-scheme: light;   /* :host([dark]) { color-scheme: dark; } */
}
```

The `:host` block holds only declarations (no nested rules and no `}` inside comments), so the check can find where it ends.

## 4. Components

Studio has one implementation of each component. A new pattern is added here first, then built once and reused. Studio builds its own CSS components rather than Home Assistant's internal `ha-*` elements (`ha-card`, `ha-switch`, `ha-select`, `ha-dialog`), with **one explicit render-only carve-out: `<ha-icon>`** is allowed for vector icon glyph rendering (including inside the Shortcut icon picker) with zero shadow-root inspection (D-006, D-062).

- **Card**: header (title and actions on the right) → content → optional footer actions separated by a divider, built by `renderCard()` (`src/components/controls.ts`). A card carries a one-line `.card-subtitle` only when it states a warning, consequence, prerequisite, or multi-Device / System blast radius that the title and controls don't show (D-012, D-024). A card that only lists the Device's own entities (marked `data-entity-card`, such as Sleep & wake) hides when the Device has none of them, as an empty group hides its title.
  ```html
  <div class="card">
    <div class="card-header">
      <div class="card-heading"><h2 class="card-title">…</h2><p class="card-subtitle">…</p></div>
      <div class="card-header-actions">…</div>
    </div>
    <div class="card-content">…</div>
    <div class="card-actions">…</div>
  </div>
  ```
- **Collapsible card**: a native `<details class="card">` whose `<summary>` is the card header. Used for long or advanced content (logs, advanced BLE tuning). Inside a card, a nested collapsible section uses `details.sub-collapsible`.
- **Settings row & range controls**: label and optional description on the interior start, the control on the end; no divider between rows (as ha-settings-row), except between rows stacked in a narrow card. Every Latter option and every curated Device setting goes through `renderSettingsRow()`, `renderSelectRow()`, `renderSwitchRow()`, and `renderRangeRow()` / `renderRangeControl()` (`src/components/controls.ts`), which auto-wire `aria-describedby` (`resolveDescriptionId()`) from the control to `.row-description`. Range sliders update a live `.kv-value` readout and `aria-valuetext` (with unit) on `@input` while committing on `@change`. `.settings-row.stacked` puts a wide control under the label. Multi-slot entity lists (calendars, cameras, remotes, Home Hub domains) use `renderEntitySlotList()`.
- **Searchable entity combobox** (D-062): `renderEntityCombobox()` (`src/components/controls.ts`) provides a reusable WAI-ARIA 1.2 `role="combobox"` (`aria-expanded`, `aria-activedescendant`, ArrowUp/ArrowDown/Home/End/Enter/Escape keyboard navigation, top-80 fuzzy-ranked options across friendly name, Area, and `entity_id` with Area/domain/state chips, and explicit Clear button) that never mutates the committed entity value while typing.
- **Sortable lists & pills** (D-064): `renderSortableList()` and `renderPillList()` (`src/components/controls.ts`) provide pointer drag-and-drop reordering via a `>= 32 px` `≡` `.drag-handle` paired with keyboard-accessible `↑`/`↓` (and `‹`/`›`) move buttons across App Dock, Pinned shortcuts, World clocks, entity slots, and category/tool/game pills—using keyed `repeat()`, `requestAnimationFrame` focus restoration, and polite `aria-live` position announcements.
- **Switch**: one style for every on/off setting, drawn like ha-switch (48 × 24 outlined track, 18 px thumb): `<input type="checkbox" class="switch" role="switch">`.
- **Text field and select**: Home Assistant's filled field: form background, 4 px top corners, a 1 px underline that becomes a 2 px primary line on focus, bound via `focusSafe()` (`src/lib/lit.ts`) so live WebSocket pushes never clobber active typing (D-039, D-062). Native `<select>` keeps its own popup, drawn in Home Assistant's light or dark scheme.
- **Segmented control**: for a small either/or choice that changes the rest of a card (Notifications & announcements: Screen notification or Voice broadcast): `.segmented` with `role="radiogroup"` and `role="radio"` buttons using `aria-checked`.
- **Key/value rows**: `.kv-list` > `.kv-row` (label, value); unknown values show `—`. A row that opens something is a `button.kv-row`.
- **Lists**: `.list-row` (with `.list-row-main` and `.list-row-grow`) for short item lists with actions; `.list-block` for an item with a heading row (`.list-row-head`) and stacked fields (`.stacked-field`, `.field-label`). App Dock rows use non-truncating `.dock-row` rules so app titles and summaries wrap cleanly instead of clipping.
- **Tables**: for lists longer than a few rows: `.table-wrap` > `table.data-table`. Sortable headers are `button.sort-btn` inside a `th` with `aria-sort`. Each row is focusable (`tabindex="0"`) and opens its item on click, Enter or Space.
- **Chips**: one shape, `.chip`, with semantic high-contrast variants `.chip-primary`, `.chip-success`, `.chip-warning`, `.chip-error` (`>= 4.5:1`, no class is neutral). Status dots (`.status-dot`) use the same variants.
- **Empty state**: `<p class="empty-state">` renders a sentence that says what's missing and, where possible, how to add it (for example 0-device **Managed devices** CTAs to **View discovered Devices** and **Configure Area presence**; D-066). Never hidden, except inside an entity-only card, which hides as a whole.
- **Loading state**: `.loading-state`, shown until the first payload arrives and while switching to an unhydrated Device (`store.deviceLoading`); the page is never pre-filled with fake values or stale sibling Device fields. If the first load fails, an `.alert.alert-error` with a Retry button replaces it.
- **Error & offline state**: every failed command shows a sticky/dismissible error toast (`.toast.error`) with the reason, from the one place that sends commands. A persistent problem (a Device health issue, a missing required entity) shows as an inline `.alert` (`.alert-warning`, `.alert-error`) in the card it affects. When a managed display is offline or hibernating, **Device → Overview** renders an `.offline-banner` explaining that saved settings queue in Home Assistant and sync on wake/reconnect, while disabling live Quick actions (D-066).
- **Buttons**: pill-shaped like ha-button. `.btn` plus one variant: `.btn-primary` (accent: the main action), `.btn-secondary` (filled: a tonal primary fill), `.btn-text` (plain), `.btn-danger` (danger fill), `.btn-danger-filled` (loud danger, only inside a confirmation dialog). At most **one primary button per card** (D-009); the page header has no Save button (D-010). Two sizes: regular, and `.btn-compact` (`>= 32 px` touch target) for buttons inside rows. Icon-only buttons are `.btn-icon` (`.btn-icon.danger` for delete) and always have an `aria-label`. Clustered one-tap Device actions at the top of Quick actions use `.quick-action-grid` (`renderQuickActionGrid()`) with tonal `.btn.btn-secondary.quick-action-btn` tiles (icon + Sentence-case action name).
- **Dialogs & confirmations**: native `<dialog class="studio-dialog">`, synchronized with store modal state by `syncStudioDialogs()` (`src/components/dialogs/*`) and `syncDialogElement()`. Esc closes it, focus moves into the dialog on open and returns to the opener on close. All destructive and System-wide mutations route through shared `renderConfirmDialog()` (`src/components/controls.ts`), showing consequence copy, affected Device blast-radius counts, and an inline **Download backup first** button before Restore, Remove, or Reset (`Clear logs` stays instant; D-064).
- **Health**: Studio shows Latter's Home Assistant repairs and nothing else as health: both a Device's Overview and the System's Overview render active Latter repairs as a conditional inline alert banner at the top of the view (hidden when zero issues exist), localized via `localizeRepairIssue()` (`hass.localize`) and linking directly to Home Assistant's Repairs page (and to the affected Device from System Overview). Studio never computes a health warning of its own.
- **Accessibility**: every control has a visible label or an `aria-label` plus automatic `aria-describedby` where row descriptions exist; `<latter-studio>` renders persistent visually-hidden `role="status" aria-live="polite"` and `role="alert" aria-live="assertive"` live regions (quietly announcing inline setting saves and list reorders without noisy visual toasts), promotes `#unified-page-title` to `<h1>` (`tabindex="-1"`), renders sidebar items as `<a href="/latter/...">` links with `aria-current="page"`, and reflects `show-menu` when `narrow || hass.dockedSidebar === "always_hidden"` (D-023, D-062); scope and tab bars expose WAI-ARIA `role="tablist"` and `role="tab"` with `aria-selected` and roving arrow-key focus; toggle pills use `role="group"` with `>= 32 px` targets; the color wheel pairs with a native color input and hex field; animations honor `prefers-reduced-motion`; and danger cards/dialogs convey danger via border and confirm button fill rather than low-contrast red body text.
- **View layout** (D-014): a view is `[wide cards] .columns > .column + .column [wide cards]`. Each `.column` is an independent stack, so cards flow top to bottom in their own column and a short card never leaves a gap beside a tall one. Below 760 px of content width the columns become one (the first column, then the second). Only a card with wide content (a log, a table, a gallery) spans the full width, and it goes first or last in the view. A view's cards are assigned to columns in the template; there is no auto-placing grid.
- **Narrow layouts**: Studio sizes to `100dvh`, `.nav-list` uses a scroll-fade mask, and cards are size containers (`src/styles/layout.ts` and `src/styles/controls.ts`); below 520 px of card width, settings rows and list rows stack (a container query, not a viewport media query), paired with `@media (max-width: 480px)` `.list-row` wrap rules so viewports down to 360 px wide never overflow horizontally (D-023, D-062).

## 5. Navigation

- Two scopes, selected at the top of the sidebar: **Devices** first and the default landing page (the Device list), **System** second (`[STUDIO DEFAULT VIEW]`).
- The URL follows the page, so reload and Back keep it:

  | URL | Page |
  | :--- | :--- |
  | `/latter` or `/latter/devices` | Managed devices list (the default) |
  | `/latter/devices/discovered` | Discovered devices (unbound Latter ESPHome hardware & Bluetooth devices) |
  | `/latter/devices/<subentry_id>` | That Device's Overview |
  | `/latter/devices/<subentry_id>/<page>` | `overview`, `display`, `interface`, `audio`, `power`, `presence`, `system` |
  | `/latter/system/<page>` | `overview`, `shared`, `photos`, `remotes`, `groups`, `presence`, `tools` |

  Studio writes the URL with `history.pushState` and a `location-changed` event, the way Home Assistant's own panels navigate. An unknown path—including a deleted or unknown `/latter/devices/<unknown_id>` route—redirects cleanly (`history.replaceState`) without firing commands for the missing Device (D-023).
- Clicking **Configure** on the Latter integration card in Home Assistant opens `/latter` directly (`config_panel_domain=DOMAIN`, D-060), and the **Visit** link on a Latter Device's Home Assistant device page opens that Device in Studio (`/latter/devices/<subentry_id>`).
- Studio's entry in Home Assistant's sidebar shows the Latter mark, `latter:logo` (D-017). Studio's own toolbar shows only the title, as Home Assistant's toolbars do.
- The page template starts in the Devices state, so nothing flashes before the first render.
- View names are unqualified within their scope and follow Home Assistant **Sentence case** (D-018, D-041, D-061): on the top-level **Devices** lifecycle pages, the compact sidebar shows **Managed** and **Discovered** while the page `<h1>` shows **Managed devices** and **Discovered devices**. On **Managed devices**, the table renders humanized **Model** labels (`model_label`, D-066) and its card header dynamically reflects the active category filter (**All Devices** by default, or **Roaming Devices**, **Latter displays**, etc.), hiding zero-member Device groups and unused specialty categories unless active (D-048). Individual Device pages use concise single-word labels—**Overview**, **Display**, **Interface**, **Audio**, **Power**, **Presence**, and **System** (with a **← Managed** back link)—while System pages are **Overview**, **Shared entities**, **Photos**, **Media & remotes**, **Device groups**, **BLE & Area presence**, and **Tools** (D-020, D-021, D-026, D-041, D-061, D-072, D-090). **Managed** carries a count badge for total managed subentries, while **Discovered** displays a count badge strictly when at least one non-ignored unbound Latter ESPHome Device is waiting for adoption (D-041, D-066). On **Discovered devices**, unbound Latter ESPHome hardware supports **Ignore** / **Restore** (`Ignored (<N>)`), and clicking **Adopt** navigates directly to the newly adopted Device's Overview (`adopted_subentry_id`; D-066).
- **View responsibility split** (full per-card field reference in [`docs/studio.md`](studio.md)):
  - **System → Overview**: conditional top **Needs attention** (Repairs) and **Hardware ready to adopt** banners; Column 1 renders high-level live **Status** tiles (**Managed Devices** distinguishing `Sleeping` battery hibernate, `Away` / `Scanning` trackers, unexpected `Offline`, and discharging `<= 20%` `Low battery`; **Area presence**; **People & roaming**; **System release**; **Open Repairs** & **Check firmware updates** footer links); Column 2 promotes **Area deployment** above the fold (roaming rollup plus active Areas—including clear default-mode sensor Areas and ambient-light-only Areas—with live occupancy, stationed Devices, present/sleeping roaming Devices, remotes, sensors, **Ambient light** chips, and conditional BLE coverage chips) (D-051, D-076, D-094).
  - **System → Photos** (`/latter/system/photos`, D-072): dedicated full-width **Photo library** card with **Upload photos** (multi-file drag-and-drop & interactive pan/zoom crop staging modal), **Import from Media** (Home Assistant `/media` & mounted NAS folder browser with deduplication and 1-click folder-name collection creation), **New collection**, virtual + user collection filters with inline Rename/Delete, live search, `36`/page pagination, **Select** bulk mode, and click-to-edit **Photo editor & crop** modal.
  - **Device → Overview**: conditional **Needs attention**, **Firmware update required** (`#device-firmware-outdated-banner`), and **Device is offline or hibernating** banners; Column 1 renders high-level live **Status** tiles (**Area**, **Battery** / **Power** gated on `caps.has_battery`, **Wi-Fi** / **BLE** signal, **Firmware** gated on real `update.*` state, staying in a compact 2×2 grid on mobile via container queries) above **Quick actions** (action tiles disabled when offline + sleep-safe **Do not disturb** + live **Speaker volume**, with **Open in Home Assistant** & **Download backup** in the card footer), while Column 2 opens with **Assignments** (**Device group** with automatic `Custom` state, **Save custom group**, and **Manage groups**, plus **Assigned person** and **Remote control scope** opening the shared **Remote** modal in 1 click) above **Timers & alarms** (live ringing **Dismiss** alert, locally ticked **Active timer** countdown + **Cancel timer**, locally ticked **Stopwatch** elapsed + **Reset stopwatch**, and collapsed-by-default 0–6-slot 2-way **Alarms**) (D-029, D-048, D-049, D-051, D-053, D-065, D-066, D-077, D-083).
  - **Device → Display vs. Interface** (D-026, D-027, D-034, D-037–D-040, D-047, D-053, D-069, D-071, D-072, D-083): **Display** owns *hardware & OS surface aesthetics* across two balanced columns—Column 1 **Screensaver** (`screensaver_mode`: *Docked only* | *Always* | *Never*, `screensaver_style` including *Photo frame*, conditional Photo Frame pool preview/picker/rotation/shuffle/**Show subtle clock**, **Preview**, and a conditional Bedtime mode override note with 1-click **Configure bedtime mode** jump action to **Power**), **Voice assistant** (visual profile), and **Brightness** (mode-aware descriptions, contextual **Bright brightness** / **Dark brightness** labels with active-Area lux endpoints, live target screen `%` + sensor status, and 1-click **Configure ambient light** jump to **System → BLE & Area presence** where per-Area **Occupancy fusion** and **Ambient light** sub-sections expose `Ambient light range`, `Calibrated` / `Default range` status, and live `0% / 50% midpoint / 100%` perceptual checkpoints), and Column 2 **Colors** (preset/custom color + 3-way adaptive **Glass style**: *Auto* | *Clear* | *Dark*) and **Wallpapers** (compact active pool preview + **Choose wallpaper…** / **Turn off**, rotation interval, dynamic override note for **Home** and/or **Sky & weather** live backgrounds with 1-click jump to **Interface**, and **Manage photo library**)—while **Interface** provides *one-stop Home screen, App Dock, and per-app configuration*: Column 1 renders **Home screen** (**Enable Home screen**, **Start screen** with an inline **Configure** button in Single-App Mode, **Time format**, **Home time tap** + conditional inline **Clock face**, **Home date tap**, **Return to Home timeout**, **Wake greeting**, **Live weather background on Home** + **Sun & Moon** pills, and **Show Activity card** + **Activity card sources** pills), and Column 2 renders **App Dock** when **Enable Home screen** is on (and omits Column 2 cleanly when Single-App Mode is active, since Column 1 already hosts **Start screen** + **Configure**). Clicking **Configure** opens `<dialog id="latter-app-config-modal">` for **Pinned**, **Home hub**, **Cameras** (`camera_default_view`, `camera_framing`, `camera_carousel_interval`, `camera_stream_mode`, `hw_jpeg`-gated `camera_doorbell_popup`, per-Device **Visible cameras** and **Carousel cameras** pill lists, plus **Open shared entities**), **Area control**, **Music** (**Default tab** `music_default_tab`, **Auto-open on play**, **Album art style**, **Overlay style**, + 3 library sort orders), **Remote**, **Sky & weather** (**Live weather background** `weather_app_background` + **Open shared entities** `#card-whole-home`), **Time** (**Time format**, **Local clock label**, **Show UTC clock**, and up to 4 custom-labeled **World clocks**), **Calendar**, **Clock face** (**Clock face** & **Time format**), **Tools** (`tools_items` capability-filtered pills), and **Games** (`games_items` capability-filtered pills).
  - **Device → Audio & Presence**: **Audio** splits Column 2 into **Music playback** (**Default music speaker** with no duplicate Automatic/Built-in choice on speaker-equipped displays and automatic active-Area fallback on speakerless displays, **Media Area handoff** active for both BLE moves and manual on-device Area picks, plus conditional **Built-in speaker pairing** shown only when unmatched or manually overridden; D-008, D-106) above **Built-in speaker & alerts** (`Alert volume`, `Local volume step`, `Game sound effects`, and bound `sound` entities). **Presence** switches between BLE Roaming (`Auto-switch active Area`, `Fallback Area`, battery `BLE beacon mode`) and Static placement (`Assigned Area` synced two-way with Home Assistant's Device Area across both the bound ESPHome Device and child Latter Device; D-032). In Static mode (`not native_ble_tracking`), roaming-only **Voice Follows Me** (`sync_device_area` / dwell on **Audio**) and **BLE identity** (`BLE target address or entity`, `iBeacon UUID`, and `Reference power (1 meter)` on **Presence**; D-043) hide automatically while **Media Area handoff** remains available for manual on-device Area switches (D-008, D-066).
  - **Device → Power & System**: **Power** owns Column 1 **Sleep & wake** (including `docked_idle_timeout` / **Idle screen timeout**) above **Power & battery**, and Column 2 **Do not disturb & notifications** (**Do not disturb**, 4-option **Wake screen on notifications**: *All* | *Warning & critical* | *Critical only* | *Never*, and **Allow critical alerts in Do not disturb**) above **Bedtime mode**; **System** owns **Diagnostics** (Model, node, firmware, deduplicated Wi-Fi signal, curated Battery summary when battery-equipped, IP/MAC, read-only **Built-in speaker Music Assistant link** (`resolved_ma_player` + match source; D-106), extra network sensors, **Open in Home Assistant**, **Download diagnostics**, and the collapsed **Developer & telemetry** drawer including `live.telemetry` and raw `"battery"` telemetry entities), **Security** (Perimeter security policy, **On-device settings access**, and 3-state Device PIN override / System PIN inheritance), **Replace hardware** (guiding admins to subentry **Reconfigure** in Home Assistant Integrations to rebind physical hardware in place while preserving shortcuts, Area rules, and settings; D-060, D-066), and **Danger zone** (D-023, D-027, D-029, D-064, D-068, D-077, D-090, D-093).
  - **System → Device groups**: Column 1 renders **Device groups** (card-header **Create group** button that reveals the creation form on demand above enclosed `.area-presence-box` containers for the 4 built-in hardware presets—**Pocket Carry**, **Handhelds**, **Wearables**, **Wall & Desk Panels**, each exposing a confirmed **Reset preset** button and deterministic archetype capabilities—custom groups with opt-in **Include display settings** and **Include interface & shortcuts** (`src/views/groups/group-baseline-drawer.ts`), and a read-only **Custom (individual settings)** summary box), while Column 2 renders staged, tab-aligned **Batch controls** (`Display`, `Interface`, `Audio`, `Power`, `Presence`, `System` drawers, all collapsed by default) that stage edits across **All Devices**, **Online Devices**, **Roaming Devices**, **Stationary Devices**, any configured Device group, or **Custom** behind **Apply to N Devices** (with confirmation) and **Reset** without mutating saved group baselines (D-021, D-048, D-050, D-055, D-064, D-067, D-090).
  - **System → Tools**: **Notifications & announcements**, **Doorbell & intercom audio** (**Test door speaker reply**, moved out of `Shared entities` so `Cameras & doorbell audio` stays strictly declarative; D-040), **Backup & restore**, **Security & signing** (**System security PIN** and **Rotate signing key**), **Support & diagnostics** (version lockstep summary, **Copy version summary**, **Download System diagnostics**, **Documentation**, and **Report an issue**; D-066), and **System & Device logs**.
- One name per concept: **Device**, **BLE tag**, **Remote controls**, **Device group**, **Screen notification** (on-screen) and **Voice broadcast** (spoken), **Settings** (never "options"), and **Tools**.
- System pages work fully with no Device selected (including 0-display hubs; D-060). A System action that acts on one Device names that Device in the action itself (a picker), never the "selected Device" of another page.

## 6. Content rules

- Use Home Assistant and IT terminology: **System**, **Sites**, **Areas**, **Devices**, **Roles**, **Policies**, **Bridges**. Never "household", "fleet", or "room" (`[STUDIO TERMINOLOGY]`).
- No marketing device names or personal equipment brands in labels or logic; Studio branches on hardware-manifest traits.
- **Sentence case & hybrid typed i18n** (D-061, superseding D-011 and D-013): Titles, navigation items, card and dialog headers, settings-row/key-value/field/switch labels, table headers, tabs, segmented options, buttons, select options, chips, toasts, and error messages all use Home Assistant's native **Sentence case**—capitalizing only the first word plus proper names, acronyms, and canonical IT/Home Assistant nouns (**System**, **Sites**, **Areas**, **Devices**, **Roles**, **Policies**, **Bridges**, **Home Assistant**, **ESPHome**, **Music Assistant**, **App Dock**, **Voice Follows Me**, **Repairs**, **BLE**, **Wi-Fi**, **PIN**, **UTC**, **IMU**, **NVS**). All UI strings, `DevicePrefSpec` labels, and wire-option display labels live in typed `frontend_src/src/i18n/en.ts` and `src/i18n/index.ts` (`StudioTranslationKey`, `EN_STRINGS`, `PREF_LABELS`, `PREF_OPTION_LABELS`), mirrored deterministically by `build.mjs` into `custom_components/latter/studio/locales/en.json` and overlaid at runtime from `studio/locales/<lang>.json` (`locale_strings`) via `t()`, `tPrefLabel()`, and `tPrefOption()` when `hass.locale.language !== "en"`. Repair banners localize through `localizeRepairIssue()` (`hass.localize`), Home Assistant entity states format through `formatHaEntityState()` (`hass.formatEntityState`), and labels built from entity names go through `entityLabel()` (Sentence case preserving acronyms and units). Help text is one short sentence that says what the setting does, not how it's built.
- Show entity IDs only where the user picks or inspects an entity.
- Units, numbers, weekdays, and dates follow the user's Home Assistant settings (`hass.locale`—`language`, `number_format`, `time_format`, `date_format`, `time_zone`, `first_weekday`—and `hass.config.unit_system`), while Device-scoped alarm summaries and hour-of-day sliders (`:00`) honor the Device's own **Time format** (`12-Hour (AM/PM)` vs. `24-Hour`) and fall back to `hass.locale.time_format` on System pages (D-069). Times are relative ("2 min ago") where that reads better. Studio formats them with one set of cached `Intl` helpers (`src/utils/format.ts`): `fmtNumber`, `fmtPercent`, `fmtDistance` (feet or meters by the unit system), `fmtAgo`, `fmtDateTime`, `hassFirstWeekday`, `defaultLocaleTimeFormat`, `formatClockHhMm`, and `formatHourSlot`. The backend sends timestamps as UTC ISO 8601 and never formats them.

## 7. Engineering rules

- Studio is a `panel_custom` web component (`require_admin=True`, `embed_iframe=False`, `config_panel_domain=DOMAIN`), authored in modular TypeScript (`frontend_src/src/**/*.ts`) organized by functional domain cohesion across a Tarjan SCC zero-cycle DAG with 4 coarse directory boundaries (`frontend_src/build/guardrails.mjs` over `esbuild` `metafile.inputs`, paired with acyclic backend `studio/{settings_cleaners,state_gates,panel,payload,commands,system_commands,device_commands}.py` verified by `tools/verify_ha.py`) on stock `lit` (`LitElement`, `css`, `html`, `live`, `focusSafe` directive, and duplicate-key-guarded `repeat` in `src/lib/lit.ts`), type-checked with mandatory `tsc --noEmit` (`erasableSyntaxOnly: true`, `verbatimModuleSyntax: true`), tested via pure unit tests (`node --test` in `frontend_src/test/`) plus real Playwright Chromium & `@axe-core/playwright` WCAG 2.2 AA E2E suites (`frontend_src/e2e/`), and bundled deterministically via stock `esbuild` (`frontend_src/build.mjs`, Node 24+, `engines.node >= 24`) into minified `custom_components/latter/frontend/latter-studio.js`, a hash-pinned lazy `latter-studio-mdi.js` chunk (loaded via dynamic `import()` only when the Shortcut icon picker opens while `CURATED_MDI_ICONS` stays synchronous), deterministic `.gz` (`mtime=0`) + `.br` precompressed siblings, `studio/locales/en.json` emitted directly via Node 24 ESM TypeScript import, and `StaticPathConfig(..., cache_headers=True)` (`studio/panel.py`) (D-023, D-024, D-060, D-062, D-078). It exposes **zero `window.*` globals** and **zero inline `onclick="..."` string attributes**, and renders **only the active view** on each update.
- Cross-repo wire/behavioral contracts (`protocol/latter_v1.json` synced byte-identically into `ha-latter/custom_components/latter/protocol_v1.json` by `esphome-latter-core/tools/gen_protocol.py`) pair with `ha-latter/custom_components/latter/studio_contract.json` (`studio_rev`, `ha_services`, `world_clock_zones`, `world_clock_aliases`, `catalog_ui` route groups & display labels, and 1:1 Sentence-case `device_pref_ui` metadata across all device prefs) via `ha-latter/tools/gen_studio_schema.py` to generate `frontend_src/src/protocol-schema.ts` (`STUDIO_REV`, `ALLOWED_DEVICE_ACTIONS`, `SYSTEM_WS_COMMANDS`, `DEVICE_WS_COMMANDS`, `WORLD_CLOCK_ZONES_CATALOG`, `DEVICE_PREF_SPECS_CATALOG`, `SHORTCUT_BADGE_STYLES_CATALOG`, `SHORTCUT_ACCENTS_CATALOG`) with zero hand-copied duplicates (D-036, D-063, D-072, D-074, D-077, D-080, D-082, D-083, D-084, D-085, D-086, D-087, D-090–D-094).
- Studio talks to Home Assistant through admin-gated `websocket_api` commands (`latter/system/*` and `latter/device/*`, enforced with `15 s` standard and `60 s` import/reset client timeouts), plus Bearer-authenticated multipart wallpaper uploads via `XMLHttpRequest` to `POST /api/latter/wallpaper/upload` (`hass.auth`, streaming up to 15 MB without hitting Home Assistant's 4 MB WebSocket frame limit; `fetch` is never called) (D-025, D-062).
- Every command the UI calls exists in the backend, and every backend command is used by the UI (`[STUDIO COMMANDS]`).
- Mandatory `studio_rev` (checked in `const.py` == `studio_contract.json`) is validated on **all 9** read, subscribe, import/export, reset, and mutation WebSocket endpoints (`studio/commands.py`, returning `"studio_rev_mismatch"` on mismatch). When the backend reports a `studio_rev` mismatch after an integration update, Studio halts reconnect timers and displays a dedicated **"Latter Studio was updated — reload page"** action banner (D-023, D-065, D-072, D-074, D-077, D-080, D-082, D-083, D-084, D-085, D-086, D-087, D-090–D-094).
- The websocket type is the scope: `latter/system/*` never acts on the selected Device (a System command that acts on one Device names it in its own payload; uploaded photo deletion uses canonical System `delete_photo`), and `latter/device/*` acts on the Device named by its required `subentry_id`.
- The backend never acts on a client-chosen `entity_id` or `src` that it hasn't validated. Device entity actions are limited to the bound Device's own entities; batch System edits use staged `apply_batch_device_setting`; camera previews never ship pre-signed in state payloads—instead, Studio calls `mint_camera_preview_url` on demand to mint a `600 s` HMAC-signed `/api/latter/camera/system` snapshot URL (working even on 0-display hubs; D-065); zero-device system wallpaper previews and **Rotate signing key** are signed server-side; and `POST /api/latter/wallpaper/upload` enforces Home Assistant's authenticated admin session (`requires_auth = True` + `hass_user.is_admin`, returning `404` on unknown `subentry_id`).
- Every unauthenticated `GET` Latter HTTP view requires a scoped, expiring HMAC signature (`http/signing.py`, 48 h day-bucketed TTL for Protocol v1 resource URLs and short exact expiry for on-demand streams and `600 s` Studio camera previews), while `POST /api/latter/wallpaper/upload` requires an authenticated admin `Bearer` token (D-025, D-065). Studio never builds or signs a URL itself.
- No Home Assistant frontend internals: no `hass-subpage`, no walking other components' shadow roots, no `localStorage.hassTokens`, no `fetch` with stored tokens.
- Home Assistant's own pages (a device page via **Open in Home Assistant**, Repairs, the Latter integration, logs) open in the same tab with `navigateHaPath()` (the history API and a `location-changed` event, as Home Assistant's panels navigate), so Back returns to Studio. Studio never opens Home Assistant's dialogs or flows itself; it opens the page that has them. System and Device diagnostics downloads use short-lived paths signed by Home Assistant's `auth/sign_path` command.
- Studio uses its own CSS rather than Home Assistant's internal `ha-*` elements (`ha-card`, `ha-switch`, …), which aren't a stable public API; **`<ha-icon>` is the sole allowed Home Assistant custom element** (render-only vector icon display; D-006, D-062).
- Subscription bootstrap, reconnect resync, section gating, and zero-tick timers (D-023, D-031, D-065, D-087): `latter/system/subscribe` responds `{ subscribed: true }` and immediately emits the initial full `type: "state"` event (with `catalog` included dynamically while `pref_specs` and `world_clock_zones` ship statically in generated `protocol-schema.ts`, eliminating duplicate startup `get_state` calls), and Studio listens to `hass.connection` `"ready"` to resync automatically after Home Assistant restarts with exponential backoff (`2 s → 5 s → 15 s → 60 s`). Subsequent `type: "state"` pushes omit `catalog` (unless registry changes), use O(1) `SectionTokenGate` across the 9 `HEAVY_SUBSCRIPTION_SECTIONS` (`discovered_ble_devices`, `system_wallpapers`, `photo_collections`, `ble_area_signatures`, `wallpapers`, `system_controls`, `discovered_latter_devices`, `ignored_latter_devices`, `locale_strings`), and use `SectionHashGate` across the 4 `HASH_GATED_SECTIONS` (`ingestPayload` retains previous slices). `ble_survey_delta` attaches strictly when `survey_subentry_id` is non-empty, filters exclusively to `survey_subentry_id`, and coalesces at `4 Hz` (`250 ms`); `system_log` entries ship only while the Logs view is open; and `LatterTimerEndsSensor` (`sensor.<slug>_timer_ends`, `SensorDeviceClass.TIMESTAMP`) runs with zero `1 Hz` `LatterCoordinator` timer ticks while Studio ticks `live.timer_ends_at` and `live.stopwatch_started_at` locally only while `Device → Overview` is open with an active timer or stopwatch.
- Namespaced store controllers, `config_rev` optimistic concurrency, and staged Batch controls (D-010, D-023, D-024, D-062, D-064): `StudioStore` namespaces mutations under `store.entity.*`, `store.groups.*`, and `store.tools.*`, guards Device state ingestion by monotonic request token and `subentry_id`, and serializes saves per scope (`saveChain`) with monotonic `expected_config_rev` (`system_config_rev` / `device_config_rev`, refreshing state and showing a conflict toast on WebSocket `"conflict"`). Inline System and Device settings apply immediately as they change (D-010, announced quietly via the polite `aria-live` status region) with snapshot-isolated Device switching (`(scope, targetSubentryId, dirtyPatch)`), **except `System → Device groups → Batch controls`**, which stages edits in `batchDraft` behind **Apply to N Devices** and **Reset** (D-064).
- Per-Device **Security** policy (`security_pin_policy`: `auto` | `allow` | `require_pin` | `block`, where `auto` resolves to `require_pin` on stationary panels or when a Home Assistant alarm code is configured, else `allow`), **On-device settings access** (`settings_access_policy`: *Open* | *Require PIN* | *Studio only*), and optional PBKDF2-HMAC-SHA256 Device security PIN overrides (hashed on executor threads, falling back to the System security PIN in **System → Tools → Security & signing** when unset) are configured in Studio, pushed in Protocol v1 `area_context.security_pin_policy`, and enforced server-side (`services/rpc_dispatcher.py` & `protocol_policy.py`) on opening locks, opening garage/gate/door covers, disarming code-less alarms, and PIN-gated on-device settings access. Home Assistant `alarm_control_panel` entities that define `code_format` (`alarm_caps`) validate and forward the alarm PIN directly to Home Assistant for arming/disarming as required by the panel (D-023, D-040, D-090, D-093).
- A change to a Device entity (a select, switch or slider of the bound ESPHome device) shows at once: Studio applies the new state locally, so rows that depend on it appear or hide immediately, and keeps it over incoming payloads until the device reports it (at most 8 s); a failed command puts the old state back. The live subscription pushes when the Device's entities change state. Entity rows re-render from that state, preserve active text focus via `focusSafe()`, and keep keyboard focus on the same control.
- Home Assistant's own Assist satellite selects for a Device (Assistant, Finished Speaking Detection, Wake Word, Wake Word 2) are recognized by their translation key and shown on **Audio** with Latter's voice settings. Home Assistant's Wake Word and Wake Word 2 are the one wake-word control; the firmware has no wake-word select of its own. With Wake word mode Disabled the wake words and their sensitivity hide; the assistant settings stay, because the action button, the Trigger voice assistant button and Home Assistant still start the assistant.

## Decision log

Standing decisions stay in force until a new entry supersedes them. Changing one requires maintainer approval and a new entry naming what it supersedes and why.

> **ADR format (keep lean):** Only add a `D-xxx` entry for **standing design tradeoffs** that future changes must not accidentally undo (never for routine bug fixes or polish). Cap new entries at ~8–12 lines (*Decision, Why, Alternatives*); git history owns file-by-file changelogs.
>
> **Full pre-v0.9.0 rationale:** All verbatim chronological entries (`D-001`–`D-105`) are preserved in [`archive/studio-decisions-v0.9.md`](archive/studio-decisions-v0.9.md). Read Sections 1–7 and the Standing Decisions Index below first; open the archive on demand when modifying a specific `D-xxx`.

### Standing Decisions Index

| ID | Area | Standing Rule ("Do Not Undo") | Status |
| :--- | :--- | :--- | :--- |
| D-001 | Navigation | Studio opens on the Device list; scope switcher shows `Devices` first and `System` second. | Active |
| D-002 | Visuals | Match Home Assistant native settings look, typography, spacing, and theme variables (no distinct Studio branding theme). | Active |
| D-003 | Product | Real-feature rule: every control is wired end-to-end or removed; unknown values render as `—`. | Active (D-066) |
| D-004 | Overview | "People tracked" counts Devices with an assigned person (not all `person.*` entities). | Active |
| D-005 | Security | Uploaded wallpapers live in private `.storage/latter/`, served only via expiring HMAC-signed URLs (never `/config/www`). | Active (D-019, D-025) |
| D-006 | Components | Build components with own tokenized CSS on HA theme variables; `<ha-icon>` is the sole allowed HA element. | Active (D-062) |
| D-008 | Media | Single `area_handoff` setting governs media handoff for both BLE moves and manual Area picks. | Active |
| D-009 | Cards | At most one primary button per card; all other card buttons are secondary, text, or icon. | Active |
| D-010 | Persistence | Settings apply immediately on change (coalesced per scope, `expected_config_rev` optimistic concurrency), except staged `Batch controls` (`Apply to N Devices` / `Reset`). | Active (D-064, supersedes D-007) |
| D-012 | Copy | No redundant descriptive card subtitles except scoped `.card-subtitle` guidance on complex System/multi-step cards. | Active (D-024) |
| D-014 | Layout | Strict two-independent-column card stacks across all 13 two-column views (verified by `guardrails.mjs`). | Active |
| D-015 | Metrics | Follow Home Assistant native component metrics (56 px rows, 40 px controls, 12 px card radius, 24 px dialog radius). | Active |
| D-017 | Chrome | Latter mark belongs in the sidebar icon only, never as a toolbar logo. | Active |
| D-018 | Navigation | View names are unqualified single/short terms within their scope (`Overview`, `Display`, `Interface`, `Audio`, `Power`, `Presence`, `System`). | Active (D-020, D-026) |
| D-019 | Zero-Legacy | No startup migration shims or `BUILTIN_GROUP_PRESET_VERSION` overwrite loops. | Active (D-083) |
| D-021 | Device Groups | 4 built-in sleep-safe Device Groups (`Pocket Carry`, `Handhelds`, `Wearables`, `Wall & Desk Panels`) + automatic `Custom` divergence + opt-in Display/Interface scope + `select.<slug>_device_group`. | Active (D-048, D-050, D-055, D-067, supersedes D-049) |
| D-023 | Architecture | WebSocket-only control plane (`studio_rev` gated on all endpoints), scoped HMAC HTTP views, zero window globals, snapshot-isolated Device switching, perimeter security PIN policy. | Active (D-065, D-093) |
| D-025 | Uploads | Multipart wallpaper uploads require authenticated HA admin Bearer token (`POST /api/latter/wallpaper/upload`). | Active |
| D-031 | Entities | 3-tier entity model & sleep-safe subentry prefs (`EntityCategory.CONFIG` / `DIAGNOSTIC`, zero 1 Hz coordinator ticks via `LatterTimerEndsSensor`). | Active (D-065, D-077, D-087) |
| D-032 | Presence | Static Assigned Area vs BLE Roaming; two-way HA Device Area sync strictly via `areas/sync.py:sync_esphome_device_area`. | Active |
| D-038 | World Clocks | Studio-configured custom city World Clocks (`UTC-12..+14` picker + manual labels) with focus-safe text staging. | Active (D-039) |
| D-041 | Lifecycle | Explicit `Managed` vs `Discovered` (Adopt/Ignore) Device lifecycle split; 1-click ESPHome Latter adoption. | Active (D-066) |
| D-043 | BLE Fabric | Per-scanner antenna trim, multi-spot Area signatures, walk-around calibration (`bleSurveyFrozen`), `sensor_only` fusion mode, 1-click Companion App phone onboarding, `Phone` vs `BLE tag` classification. | Active (D-044, D-045, D-052, D-056, D-058, D-094, D-098) |
| D-053 | Interface | Consolidated `Device → Interface` (`Home screen`, `App dock`, contextual `#latter-app-config-modal`), `Pinned` visual tile-grid editor, per-Area `Pinned` controls in `System → Shared entities`. | Active (D-054, D-069, D-085, D-086, D-101) |
| D-057 | Handoffs | Primary-blue `.handoff-active` highlight for cross-view jump links. | Active |
| D-059 | Home Hub | Multi-entity Home Hub groups (`thermostat`, `lock`, `garage`, `vacuum`), strict garage `cover` filtering, dynamic 0–6 device alarms. | Active (D-102) |
| D-060 | Standalone | Studio works standalone with 0 displays for BLE presence; HA integration `Configure` opens Studio directly (`config_panel_domain`); subentry `Reconfigure` handles hardware rebind. | Active |
| D-061 | i18n & RTL | Hybrid typed `src/i18n/` catalog, HA **Sentence case** (supersedes D-011/D-013), locale formatting, and logical RTL CSS everywhere. | Active |
| D-064 | Controls | Shared `renderConfirmDialog`, pointer + keyboard (`↑`/`↓`) `renderSortableList` / `renderPillList`, WAI-ARIA `renderEntityCombobox`, bottom-of-screen top-layer `Saved` popover. | Active (D-093, D-098) |
| D-065 | Subscriptions | Event-first `latter/system/subscribe`, on-demand `600 s` camera preview signing, `4 Hz` scoped `ble_survey_delta`, 9-section `SectionTokenGate` / `SectionHashGate`. | Active (D-087) |
| D-068 | Bedtime | End-to-end `Bedtime mode` card (`Device → Power`), 24-hour `<select>` schedule pickers, `1–100%` brightness & `bedtime_brightness` sliders. | Active (D-070) |
| D-071 | Cameras | Dedicated `Cameras` native app (`app:cameras`), `hw_jpeg`-gated video prefs, per-camera labels/action/unlock bindings, Pinned camera, zero-resize shared 2×2 `stream_hub`. | Active (D-073, D-091) |
| D-072 | Photos | Dedicated `System → Photos` library & collections, interactive cropper, async HA `/media` import, `Photo Frame` & `Camera View` screensaver controls. | Active (D-099, D-104) |
| D-074 | Broadcast | System & per-Device `Broadcast` speakers + customizable quick phrases; retired `unlock_door` / `call_target`. | Active |
| D-075 | Ambient Light | Area-aware `Ambient Light` brightness mode, multi-sensor `average` & cross-Area illuminance selection, 7-day auto-calibration. | Active (D-094) |
| D-076 | Overview | Two-card `System → Overview` (`Status` + `Area deployment`) with operational `Sleeping` / `Away` / `Low battery` chips. | Active |
| D-077 | Public API | Minimal public `services.yaml` (`notify`, `intercom_broadcast`, `set_active_area`, `set_active_speaker`, `reset_device`, `navigate`, `dump_ble_diagnostics`) vs private `LatterRpcDispatcher`. | Active (D-079) |
| D-078 | Toolchain | Stock `esbuild` + stock `lit` (`live()`, `focusSafe`, `repeat`), mandatory `tsc --noEmit`, lazy `latter-studio-mdi.js` chunk, `.gz`/`.br` siblings, and 4-boundary Tarjan DAG (`guardrails.mjs`; supersedes D-024/D-062 bundler). | Active |
| D-080 | MDI Picker | Solid route preview parity + upgraded MDI picker (weight filter & lazy synonym search). | Active |
| D-081 | Music/MA | `MaBackendAdapter` (native HA `music_assistant` pagination/shuffle/`start_item`), live MA link status, `music_auto_open`, external default-speaker tracking. | Active (D-089, D-106) |
| D-082 | Games | Hardware-matched `imu` / `no_imu` capability gating and dynamic group IMU derivation. | Active |
| D-083 | Contracts | Split `protocol_v1.json` (wire) vs `studio_contract.json` (HA/Studio UI metadata), `MIN_FIRMWARE_CORE_REV` auto-clearing `outdated_firmware` repair, transport-agnostic `async_execute_studio_command()` seam, `1920/1280` media caps. | Active (D-084, D-103) |
| D-087 | Pi 4 Perf | Recorder `_unrecorded_attributes` on presence/occupancy entities, targeted O(1) BLE matchers, shared 2×2 camera grids, lazy drawers & LRU caches. | Active (D-093) |
| D-088 | Web Standards | Baseline Widely Available (`ES2023`): native `<dialog closedby>` + `isDialogSuspended()`, `[popover]`, `<search>`, semantic `<h1..h3>`, WCAG 2.2 AA & `@media (forced-colors: active)`. | Active (D-093) |
| D-090 | Settings Sync | 1:1 System/Device category alignment, `GROUP_DRIFT_EXEMPT_KEYS`, 3-state PIN inheritance (`Device override` / `Using System PIN` / `Not set`), per-model wake-word cutoffs + `Active` badge. | Active (D-093, D-096) |
| D-100 | Voice Lineup | 9-profile Voice Assistant lineup (`Nebula`..`Jazzy`, `Rings` retired; supersedes D-095/D-097). | Active |
| D-103 | Protocol v1 | Public wire contract `protocol_v1.json` (`latter_push_v1`) and backup schema `latter.backup.v1` with version-neutral internals (supersedes `v3` naming). | Active |
| D-105 | Accent Naming | Single-accent naming (`accent_color`, `custom_colors`) end-to-end; `color_profile` / `custom_palettes` retired. | Active |
| D-106 | Audio & MA Pairing | Split `Device → Audio` Column 2 into `Music playback` (`Default music speaker`, `Media Area handoff`) and `Built-in speaker & alerts`; hide `ma_player_entity` on `Audio` when auto-matched (read-only in `System → Diagnostics`) and reject hardware-conflicting MA players (`_conflicts_with_target`); amends D-089. | Active |

**Key Superseded Chains (see archive for full context):** `D-007 → D-010` · `D-011/D-013 → D-061` · `D-024/D-062 → D-078` · `D-049 → D-050` · `D-036/D-063 → D-103` · `D-095/D-097 → D-100`.

### D-106: Separate `Music playback` from `Built-in speaker & alerts`, Conditional Built-in MA Pairing, & Conflict Rejection (`STUDIO_REV` 81)
- **Decision:** Amends D-089 (`B-7`) to eliminate confusion between music playback routing and built-in hardware Sendspin identity: (1) splits **Device → Audio** Column 2 into **Music playback** (**Default music speaker** + **Media Area handoff**, cross-linked from the Music app modal via **Configure music speaker**) and **Built-in speaker & alerts** (`Alert volume`, `Local volume step`, `Game sound effects`); (2) collapses duplicate `"Automatic"` / `"Built-in speaker"` options on speaker-equipped displays while falling back to the active Area's Music Assistant speaker on speakerless displays; (3) hides the low-level **Built-in speaker pairing** (`ma_player_entity`) picker on **Device → Audio** whenever automatic linking succeeds, surfacing the resolved Sendspin link read-only in **Device → System → Diagnostics**; and (4) strictly rejects/filters Music Assistant players whose MAC or Sendspin ID conflicts with the Device (`_conflicts_with_target`) across linking, auto-heal, Repairs, `save_device_config`, and `catalog.ma_players` while deduplicating deterministic built-in Sendspin twins in `_browse_speakers()`.
- **Why:** Putting an always-visible `"Music Assistant player"` dropdown listing every external Area speaker right beneath `"Default speaker"` in a mixed `"Sound & playback"` card misled admins into cross-linking external speakers (e.g. an Area Hi-Fi) as the display's built-in hardware twin, causing split-brain Now Playing labels, broken volume overrides, hidden Area speakers, and duplicate built-in rows.
- **Alternatives:** Keep `ma_player_entity` always visible on `Device → Audio` with copy tweaks alone (still invites accidental cross-linking when ESPHome 2026.12+ Sendspin auto-matching already resolves deterministically); add a second setting redirecting alarms/timers to external speakers (breaks offline alarm reliability when external amps are powered off).
