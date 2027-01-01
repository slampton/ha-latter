/**
 * Add / Edit Shortcut Modal (`#latter-shortcut-modal`, `D-047`, `D-062`, `D-080`, `D-111`).
 */

import {
  MAX_PINNED_GRID_PAGES,
  MAX_PINNED_ITEMS,
  NATIVE_DOCK_APP_TOKENS,
  SHORTCUT_ACCENTS_CATALOG,
  SHORTCUT_BADGE_STYLES_CATALOG,
  SHORTCUT_LABEL_MAX,
  SHORTCUT_ROUTES_CATALOG,
} from "../../constants.js";
import {
  clearShortcutEntityOptionsCache,
  getMemoizedAvailableShortcutDomains,
  getMemoizedShortcutEntityOptions as getDomainShortcutEntityOptions,
  shortcutBadgeClass,
  type ShortcutComboboxOption,
} from "../../domain/shortcuts.js";
import { formatHaEntityState, type StudioTranslationKey } from "../../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import {
  isKnownMdiIcon,
  isMdiCatalogLoaded,
  MDI_TOTAL_ICON_COUNT,
  type MdiIconStyleFilter,
  normalizeMdiIconSlug,
  ROUTE_PREVIEW_ICONS,
  searchMdiIcons,
  SHORTCUT_DOMAIN_ACTIONS,
  shortcutDomainLabel,
} from "../../mdi-catalog.js";
import { computePinnedTotalPages } from "../../state/shortcuts-ops.js";
import { isCatalogItemSupported, type StudioStore } from "../../state/store.js";
import type { ShortcutAccent, ShortcutBadgeStyle, ShortcutEntityOption } from "../../types.js";
import { fmtNumber } from "../../utils/format.js";
import {
  canPlaceTile,
  isCustomHexAccent,
  normalizeCustomHexAccent,
  resolveDeviceGridDims,
  resolveTileGridLayout,
  shortcutAccentStyle,
} from "../../utils/tile-grid.js";
import { handleRadioGroupArrowKey } from "../controls/aria-helpers.js";
import { type ComboboxOptionItem, renderEntityCombobox, renderSwitchRow } from "../controls.js";
import { renderLatterDialog } from "./latter-dialog.js";

export { clearShortcutEntityOptionsCache };
export const SHORTCUT_ICON_SEARCH_DEBOUNCE_MS = 120;

export interface ShortcutEntityCatalogEntry {
  id: string;
  name: string;
  domain: string;
  area_name?: string;
  icon?: string;
}

const EMPTY_SHORTCUT_ENTITIES: ReadonlyArray<ShortcutEntityCatalogEntry> = [];

export function getMemoizedShortcutEntityOptions(
  allEntities: readonly ShortcutEntityCatalogEntry[],
  domainFilter: string,
  formatState: (entityId: string) => string,
): ShortcutComboboxOption[] {
  return getDomainShortcutEntityOptions(allEntities as unknown as readonly ShortcutEntityOption[], domainFilter, formatState);
}

const shortcutCustomColorRafByStore = new WeakMap<StudioStore, { rafId: number | null; pendingHex: string | null }>();

function cancelShortcutCustomColorRaf(store: StudioStore): void {
  const st = shortcutCustomColorRafByStore.get(store);
  if (st) {
    if (st.rafId !== null && typeof cancelAnimationFrame === "function") cancelAnimationFrame(st.rafId);
    st.rafId = null;
    st.pendingHex = null;
  }
  store.cancelTransientTimer("shortcut_custom_color_raf");
}

function updateSpanMatrixPreviewDom(
  matrixEl: HTMLElement | null,
  previewW: number,
  previewH: number,
  isPreviewing: boolean,
  badgeText: string,
): void {
  if (!matrixEl) return;
  for (const cell of matrixEl.querySelectorAll<HTMLElement>(".span-matrix-cell")) {
    cell.classList.toggle("is-preview", isPreviewing && Number(cell.dataset.spanW || 0) <= previewW && Number(cell.dataset.spanH || 0) <= previewH);
  }
  const badge = matrixEl.closest(".shortcut-span-field")?.querySelector<HTMLElement>("#shortcut-tile-size-badge");
  if (badge) badge.textContent = badgeText;
}

const iconSearchDebounceByStore = new WeakMap<StudioStore, { timer: ReturnType<typeof setTimeout> | null; committedQuery: string }>();

export function cancelShortcutIconSearchDebounce(store: StudioStore): void {
  const entry = iconSearchDebounceByStore.get(store);
  if (entry) {
    if (entry.timer !== null) {
      clearTimeout(entry.timer);
      entry.timer = null;
    }
    entry.committedQuery = store.shortcutModal.iconSearch;
  }
  store.cancelTransientTimer("shortcut_icon_search");
}

export function scheduleShortcutIconSearchDebounce(
  store: StudioStore,
  rawQuery: string,
  delayMs = SHORTCUT_ICON_SEARCH_DEBOUNCE_MS,
): void {
  let entry = iconSearchDebounceByStore.get(store);
  if (!entry) {
    entry = { timer: null, committedQuery: store.shortcutModal.iconSearch };
    iconSearchDebounceByStore.set(store, entry);
  }
  store.shortcutModal = { ...store.shortcutModal, iconSearch: rawQuery };
  store.cancelTransientTimer("shortcut_icon_search");
  if (entry.timer !== null) clearTimeout(entry.timer);
  entry.timer = setTimeout(() => {
    entry!.timer = null;
    entry!.committedQuery = store.shortcutModal.iconSearch;
    store.cancelTransientTimer("shortcut_icon_search");
    if (store.shortcutModal.open && store.host.isConnected !== false) store.host.requestUpdate();
  }, delayMs);
  store.registerTransientTimer("shortcut_icon_search", () => cancelShortcutIconSearchDebounce(store));
}

const ICON_STYLE_OPTIONS: ReadonlyArray<{ value: MdiIconStyleFilter; labelKey: StudioTranslationKey }> = [
  { value: "all", labelKey: "dialogs.sc_icon_style_all" },
  { value: "solid", labelKey: "dialogs.sc_icon_style_solid" },
  { value: "outline", labelKey: "dialogs.sc_icon_style_outline" },
];
const BADGE_STYLE_LABEL_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  glass: "dialogs.sc_badge_style_glass",
  inverted: "dialogs.sc_badge_style_inverted",
};
const ACCENT_LABEL_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  default: "dialogs.sc_accent_default",
  primary: "dialogs.sc_accent_primary",
  gold: "dialogs.sc_accent_gold",
  green: "dialogs.sc_accent_green",
  red: "dialogs.sc_accent_red",
  orange: "dialogs.sc_accent_orange",
};

let mdiSearchCache: { queryKey: string; styleFilter: MdiIconStyleFilter; loaded: boolean; items: readonly string[]; totalMatches: number } | null = null;

function getCachedMdiSearch(rawQuery: string, styleFilter: MdiIconStyleFilter): { items: readonly string[]; totalMatches: number } {
  const queryKey = String(rawQuery || "").trim().toLowerCase();
  const loaded = isMdiCatalogLoaded();
  if (mdiSearchCache && mdiSearchCache.queryKey === queryKey && mdiSearchCache.styleFilter === styleFilter && mdiSearchCache.loaded === loaded) {
    return { items: mdiSearchCache.items, totalMatches: mdiSearchCache.totalMatches };
  }
  const result = searchMdiIcons(rawQuery, 120, styleFilter);
  mdiSearchCache = { queryKey, styleFilter, loaded, items: result.items, totalMatches: result.totalMatches };
  return result;
}

function humanizeMdiIconLabel(slug: string): string {
  const words = (slug.startsWith("mdi:") ? slug.slice(4) : slug).replace(/[-_]+/g, " ").trim();
  return words ? `${words.charAt(0).toUpperCase()}${words.slice(1)} (${slug})` : slug;
}

export function renderShortcutModalBody(store: StudioStore, close?: () => void): TemplateResult {
  const scModal = store.shortcutModal;
  const onClose = close ?? (() => store.shortcutModal.open && store.entity.closeShortcutModal());
  const scIsDock = scModal.listKey === "dock_items";
  const scTitle = store.t(scModal.editIndex !== null ? (scIsDock ? "dialogs.sc_edit_dock" : "dialogs.sc_edit_pinned") : scIsDock ? "dialogs.sc_add_dock" : "dialogs.sc_add_pinned");

  const devCaps = store.state?.capabilities;
  const availableRoutes = SHORTCUT_ROUTES_CATALOG.filter(
    (r) => !(!scIsDock && r.dockOnly) && !(scIsDock && NATIVE_DOCK_APP_TOKENS.includes(r.token)) && isCatalogItemSupported(r, devCaps),
  );
  const routeGroups: Array<{ group: string; items: typeof availableRoutes }> = [];
  for (const r of availableRoutes) {
    const grpName = r.group || "Apps";
    const found = routeGroups.find((g) => g.group === grpName);
    if (found) found.items.push(r);
    else routeGroups.push({ group: grpName, items: [r] });
  }

  const isRouteTab = scModal.kind === "route";
  const isPageTab = !scIsDock && scModal.kind === "page";
  const isEntityTab = !isRouteTab && !isPageTab;

  const pinnedDims = !scIsDock ? resolveDeviceGridDims(devCaps) : null;
  const pinnedItemsList = !scIsDock ? store.entity.getPinnedItems() : [];
  const pinnedPageTitles = !scIsDock ? store.entity.getPinnedPageTitles() : {};
  const pinnedResolved = pinnedDims ? resolveTileGridLayout(pinnedItemsList, pinnedDims.cols, pinnedDims.rows) : null;
  const pinnedBasePages = pinnedDims ? computePinnedTotalPages(pinnedItemsList, pinnedDims.cols, pinnedDims.rows, 0, pinnedPageTitles) : 1;
  const pinnedTotalPages = pinnedDims
    ? Math.min(
        MAX_PINNED_GRID_PAGES,
        Math.max(
          computePinnedTotalPages(pinnedItemsList, pinnedDims.cols, pinnedDims.rows, store.pinnedExtraPages, pinnedPageTitles),
          scModal.tilePage + 1,
          scModal.pageTarget + 1,
        ),
      )
    : 1;
  const pinnedPageOptions = Array.from({ length: pinnedTotalPages }, (_, idx) => idx);
  const effectivePageTarget = Math.max(0, Math.min(pinnedTotalPages - 1, Math.trunc(scModal.pageTarget || 0)));

  const allShortcutEntities = store.state?.catalog?.shortcut_entities ?? EMPTY_SHORTCUT_ENTITIES;
  const availableDomains = isEntityTab ? getMemoizedAvailableShortcutDomains(allShortcutEntities as unknown as readonly ShortcutEntityOption[]) : [];
  const comboboxOptions: ComboboxOptionItem[] = isEntityTab
    ? getMemoizedShortcutEntityOptions(allShortcutEntities, scModal.entityDomainFilter, (entityId) => formatHaEntityState(store.hass, entityId))
    : [];

  const selectedEntityObj = isEntityTab && scModal.entityTarget ? allShortcutEntities.find((e) => e.id === scModal.entityTarget) || null : null;
  const selectedEntityDomain = selectedEntityObj ? selectedEntityObj.domain : scModal.entityTarget.split(".", 1)[0] || "";
  const availableEntityActions = isEntityTab ? SHORTCUT_DOMAIN_ACTIONS[selectedEntityDomain] || [] : [];

  const effectiveRouteTarget = availableRoutes.some((r) => r.token === scModal.routeTarget)
    ? scModal.routeTarget
    : availableRoutes[0]?.token || scModal.routeTarget;
  const selectedRouteSpec =
    availableRoutes.find((r) => r.token === effectiveRouteTarget) || SHORTCUT_ROUTES_CATALOG.find((r) => r.token === effectiveRouteTarget);

  const formatPageOpt = (pIdx: number): string => {
    const customTitle = pinnedPageTitles[String(pIdx)];
    return customTitle ? store.t("dialogs.sc_page_titled_option", { page: pIdx + 1, title: customTitle }) : store.t("dialogs.pinned_page_slot", { page: pIdx + 1 });
  };

  const autoDefaultLabel = isRouteTab
    ? selectedRouteSpec?.label || store.t("dialogs.sc_default_shortcut")
    : isPageTab
      ? pinnedPageTitles[String(effectivePageTarget)] || store.t("dialogs.pinned_page_slot", { page: effectivePageTarget + 1 })
      : selectedEntityObj?.name || scModal.entityTarget || store.t("dialogs.sc_default_entity_action");
  const autoDefaultIcon = isRouteTab ? ROUTE_PREVIEW_ICONS[effectiveRouteTarget] || "mdi:apps" : isPageTab ? "mdi:folder-open" : selectedEntityObj?.icon || "mdi:flash";

  const iconDebounceEntry = iconSearchDebounceByStore.get(store);
  const activeIconSearchQuery = iconDebounceEntry && iconDebounceEntry.timer !== null ? iconDebounceEntry.committedQuery : scModal.iconSearch;
  if (iconDebounceEntry && iconDebounceEntry.timer === null) iconDebounceEntry.committedQuery = scModal.iconSearch;

  const selectedCustomIcon = normalizeMdiIconSlug(scModal.icon);
  const typedSearchIcon = normalizeMdiIconSlug(activeIconSearchQuery);
  const previewIcon = selectedCustomIcon || (isKnownMdiIcon(typedSearchIcon) ? typedSearchIcon : autoDefaultIcon);
  const hasIconQuery = activeIconSearchQuery.trim().length > 0;
  const { items: filteredMdiIcons, totalMatches: mdiMatchCount } = getCachedMdiSearch(activeIconSearchQuery, scModal.iconStyleFilter);
  const totalIconsText = fmtNumber(MDI_TOTAL_ICON_COUNT, store.hass, 0);
  const previewBadgeClass = shortcutBadgeClass(scModal.badgeStyle, scModal.accent);
  const iconStyleValues = ICON_STYLE_OPTIONS.map((o) => o.value);
  const badgeStyleTokens = SHORTCUT_BADGE_STYLES_CATALOG.map((o) => o.token);
  const activeBadgeStyleToken = scModal.badgeStyle === "inverted" ? "inverted" : "glass";
  const systemCustomColors = store.state?.system_config?.custom_colors || [];
  const allAccentRadioValues = [...SHORTCUT_ACCENTS_CATALOG.map((o) => o.token), ...systemCustomColors.map((c) => c.hex.toUpperCase())];
  const activeAccentToken = scModal.accent || "default";
  const activeAccentInRadios = allAccentRadioValues.includes(activeAccentToken);
  const customHexValue = isCustomHexAccent(scModal.accent) ? normalizeCustomHexAccent(scModal.accent) : "";

  const setIconStyleFilter = (iconStyleFilter: MdiIconStyleFilter): void => {
    cancelShortcutIconSearchDebounce(store);
    store.shortcutModal = { ...store.shortcutModal, iconStyleFilter };
    store.host.requestUpdate();
  };
  const setBadgeStyleToken = (token: string): void => {
    const badgeStyle: ShortcutBadgeStyle = token === "inverted" ? "inverted" : "";
    store.shortcutModal = { ...store.shortcutModal, badgeStyle };
    store.host.requestUpdate();
  };
  const setAccentToken = (token: string): void => {
    const accent: ShortcutAccent = token === "default" ? "" : ((normalizeCustomHexAccent(token) || token) as ShortcutAccent);
    store.shortcutModal = { ...store.shortcutModal, accent };
    store.host.requestUpdate();
  };
  const accentRadioSelector = (val: string): string => {
    const customIdx = systemCustomColors.findIndex((c) => c.hex.toUpperCase() === val.toUpperCase());
    return customIdx >= 0 ? `#shortcut-accent-custom-${customIdx}` : `#shortcut-accent-${val || "default"}`;
  };

  const pageJumpDisabled = !scIsDock && !isPageTab && pinnedTotalPages < 2;
  const tabOrder: ReadonlyArray<"route" | "entity" | "page"> = scIsDock || pageJumpDisabled ? ["route", "entity"] : ["route", "entity", "page"];
  const setShortcutKind = (kind: "route" | "entity" | "page", focusTabEl?: HTMLElement | null): void => {
    store.shortcutModal = { ...store.shortcutModal, kind };
    store.host.requestUpdate();
    if (focusTabEl) requestAnimationFrame(() => focusTabEl.focus());
  };
  const onTypeTabKeyDown = (ev: KeyboardEvent): void => {
    if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight" && ev.key !== "Home" && ev.key !== "End") return;
    ev.preventDefault();
    const tablist = (ev.currentTarget as HTMLElement).parentElement;
    const isRtl = Boolean(tablist) && typeof getComputedStyle === "function" && getComputedStyle(tablist!).direction === "rtl";
    const step = isRtl ? -1 : 1;
    const curIdx = Math.max(0, tabOrder.indexOf(scModal.kind));
    const nextIdx = ev.key === "Home" ? 0 : ev.key === "End" ? tabOrder.length - 1 : (curIdx + (ev.key === "ArrowRight" ? step : -step) + tabOrder.length) % tabOrder.length;
    const nextKind = tabOrder[nextIdx] ?? "route";
    setShortcutKind(nextKind, tablist?.querySelector(`#shortcut-tab-${nextKind}`) as HTMLElement | null);
  };

  return html`<div class="dialog-body">
    <h1 id="latter-shortcut-title" class="dialog-title">${scTitle}</h1>
    <div role="tablist" aria-label=${store.t("dialogs.sc_type_aria")} class="scope-tabs">
      <button type="button" id="shortcut-tab-route" role="tab" aria-selected=${isRouteTab ? "true" : "false"} aria-controls="shortcut-tabpanel" tabindex=${isRouteTab ? "0" : "-1"} @click=${() => setShortcutKind("route")} @keydown=${onTypeTabKeyDown} class="scope-tab ${isRouteTab ? "active" : ""}">
        ${scIsDock ? store.t("dialogs.sc_tab_subpage") : store.t("dialogs.sc_tab_app_page")}
      </button>
      <button type="button" id="shortcut-tab-entity" role="tab" aria-selected=${isEntityTab ? "true" : "false"} aria-controls="shortcut-tabpanel" tabindex=${isEntityTab ? "0" : "-1"} @click=${() => setShortcutKind("entity")} @keydown=${onTypeTabKeyDown} class="scope-tab ${isEntityTab ? "active" : ""}">
        ${store.t("dialogs.sc_tab_entity")}
      </button>
      ${!scIsDock
        ? html`<button type="button" id="shortcut-tab-page" role="tab" aria-selected=${isPageTab ? "true" : "false"} aria-controls="shortcut-tabpanel" tabindex=${isPageTab ? "0" : "-1"} ?disabled=${pageJumpDisabled} title=${pageJumpDisabled ? store.t("dialogs.page_jump_needs_two_pages") : nothing} @click=${() => !pageJumpDisabled && setShortcutKind("page")} @keydown=${onTypeTabKeyDown} class="scope-tab ${isPageTab ? "active" : ""}">
            ${store.t("dialogs.sc_tab_page")}
          </button>`
        : nothing}
    </div>
    ${!scIsDock && pinnedTotalPages < 2 ? html`<p class="row-description">${store.t("dialogs.page_jump_needs_two_pages")}</p>` : nothing}

    <div id="shortcut-tabpanel" role="tabpanel" aria-labelledby=${isRouteTab ? "shortcut-tab-route" : isPageTab ? "shortcut-tab-page" : "shortcut-tab-entity"} class="stack">
      ${isRouteTab
        ? html`<div class="stacked-field">
            <label for="shortcut-route-select">${scIsDock ? store.t("dialogs.sc_target_subpage") : store.t("dialogs.sc_target_app_page")}</label>
            <select id="shortcut-route-select" .value=${live(effectiveRouteTarget)} @change=${(ev: Event) => { store.shortcutModal = { ...store.shortcutModal, routeTarget: (ev.currentTarget as HTMLSelectElement).value }; store.host.requestUpdate(); }}>
              ${routeGroups.map((grp) => html`<optgroup label=${grp.group}>${grp.items.map((item) => html`<option value=${item.token} .selected=${live(item.token === effectiveRouteTarget)}>${item.label}</option>`)}</optgroup>`)}
            </select>
          </div>`
        : isPageTab
          ? html`<div class="stacked-field">
              <label for="shortcut-page-target-select">${store.t("dialogs.sc_target_page_label")}</label>
              <select id="shortcut-page-target-select" .value=${live(String(effectivePageTarget))} @change=${(ev: Event) => { store.shortcutModal = { ...store.shortcutModal, pageTarget: Math.max(0, Math.min(pinnedTotalPages - 1, Number((ev.currentTarget as HTMLSelectElement).value) || 0)) }; store.host.requestUpdate(); }}>
                ${pinnedPageOptions.map((pIdx) => html`<option value=${String(pIdx)} .selected=${live(pIdx === effectivePageTarget)}>${formatPageOpt(pIdx)}</option>`)}
              </select>
            </div>`
          : html`<div class="stacked-field">
              <label for="shortcut-domain-filter">${store.t("dialogs.sc_domain_filter")}</label>
              <select
                id="shortcut-domain-filter"
                .value=${live(scModal.entityDomainFilter)}
                @change=${(ev: Event) => {
                  const nextDom = (ev.currentTarget as HTMLSelectElement).value;
                  const nextList = allShortcutEntities.filter((e) => nextDom === "all" || e.domain === nextDom);
                  const keepEnt = nextList.some((e) => e.id === scModal.entityTarget) ? scModal.entityTarget : nextList[0]?.id || "";
                  const nextAct = SHORTCUT_DOMAIN_ACTIONS[keepEnt.split(".", 1)[0] || nextDom]?.[0]?.action || "";
                  store.shortcutModal = { ...store.shortcutModal, entityDomainFilter: nextDom, entityTarget: keepEnt, action: nextAct, confirm: nextAct === "none" || nextAct === "inspect" ? false : scModal.confirm };
                  store.host.requestUpdate();
                }}
              >
                <option value="all" .selected=${live(scModal.entityDomainFilter === "all")}>${store.t("dialogs.sc_all_domains")}</option>
                ${availableDomains.map((dom) => html`<option value=${dom} .selected=${live(dom === scModal.entityDomainFilter)}>${shortcutDomainLabel(dom, (k) => store.t(k))}</option>`)}
              </select>
            </div>
            <div class="stacked-field">
              <span class="field-label">${store.t("dialogs.shortcut_entity_label")}</span>
              ${renderEntityCombobox({
                id: "shortcut-entity-select",
                value: scModal.entityTarget,
                options: comboboxOptions,
                ariaLabel: store.t("dialogs.shortcut_entity_label"),
                placeholder: store.t("combobox.placeholder"),
                allowClear: false,
                host: store.host,
                overlay: store.localeOverlay,
                onChange: (nextEnt) => {
                  const acts = SHORTCUT_DOMAIN_ACTIONS[nextEnt.split(".", 1)[0] || ""] || [];
                  const nextAct = acts.some((a) => a.action === scModal.action) ? scModal.action : acts[0]?.action || "";
                  store.shortcutModal = { ...store.shortcutModal, entityTarget: nextEnt, action: nextAct, confirm: nextAct === "none" || nextAct === "inspect" ? false : scModal.confirm };
                  store.host.requestUpdate();
                },
              })}
            </div>
            <div class="stacked-field">
              <label for="shortcut-action-select">${store.t("dialogs.sc_action_label")}</label>
              <select id="shortcut-action-select" .value=${live(scModal.action)} @change=${(ev: Event) => { const nextAct = (ev.currentTarget as HTMLSelectElement).value; store.shortcutModal = { ...store.shortcutModal, action: nextAct, confirm: nextAct === "none" || nextAct === "inspect" ? false : scModal.confirm }; store.host.requestUpdate(); }}>
                ${availableEntityActions.map((act) => html`<option value=${act.action} .selected=${live(act.action === scModal.action)}>${store.t(act.labelKey)}</option>`)}
              </select>
            </div>
            ${scModal.action === "none" || scModal.action === "inspect"
              ? nothing
              : renderSwitchRow({
                  id: "shortcut-confirm-switch",
                  label: store.t("dialogs.sc_confirm_label"),
                  description: scIsDock ? store.t("dialogs.sc_confirm_dock_desc") : store.t("dialogs.sc_confirm_pinned_desc"),
                  checked: scModal.confirm,
                  onChange: (confirm) => { store.shortcutModal = { ...store.shortcutModal, confirm }; store.host.requestUpdate(); },
                })}`}
    </div>

    <div class="stacked-field">
      <label for="shortcut-label-input">${store.t("dialogs.sc_custom_label")}</label>
      <input type="text" id="shortcut-label-input" maxlength=${String(SHORTCUT_LABEL_MAX)} placeholder=${autoDefaultLabel} .value=${focusSafe(scModal.label)} @input=${(ev: Event) => { store.shortcutModal = { ...store.shortcutModal, label: (ev.currentTarget as HTMLInputElement).value }; }} />
    </div>

    <div class="stacked-field">
      <label for="shortcut-icon-input">${store.t("dialogs.sc_icon_label")}</label>
      <div class="shortcut-icon-row">
        <span id="shortcut-icon-preview" class=${previewBadgeClass} style=${shortcutAccentStyle(scModal.accent) || nothing} aria-hidden="true">
          <ha-icon .icon=${previewIcon} aria-hidden="true"></ha-icon>
        </span>
        <input type="text" id="shortcut-icon-input" placeholder=${store.t("dialogs.sc_icon_search_placeholder", { total: totalIconsText })} .value=${focusSafe(scModal.iconSearch)} @input=${(ev: Event) => scheduleShortcutIconSearchDebounce(store, (ev.currentTarget as HTMLInputElement).value)} />
        ${scModal.icon || scModal.iconSearch
          ? html`<button type="button" @click=${() => { store.shortcutModal = { ...store.shortcutModal, icon: "", iconSearch: "" }; cancelShortcutIconSearchDebounce(store); store.host.requestUpdate(); }} class="btn btn-text btn-compact">${store.t("action.default_icon")}</button>`
          : nothing}
      </div>
      <div class="shortcut-picker-bar">
        <p class="row-description shortcut-picker-status">
          ${selectedCustomIcon ? store.t("dialogs.sc_icon_selected", { icon: selectedCustomIcon }) : store.t("dialogs.sc_icon_default", { icon: autoDefaultIcon })}
          •
          ${hasIconQuery
            ? mdiMatchCount === 0
              ? store.t("dialogs.sc_icon_no_matches")
              : mdiMatchCount > filteredMdiIcons.length
                ? store.t("dialogs.sc_icon_showing_subset", { shown: fmtNumber(filteredMdiIcons.length, store.hass, 0), total: fmtNumber(mdiMatchCount, store.hass, 0) })
                : mdiMatchCount === 1
                  ? store.t("dialogs.sc_icon_matches_one")
                  : store.t("dialogs.sc_icon_matches_many", { count: fmtNumber(mdiMatchCount, store.hass, 0) })
            : scModal.iconStyleFilter === "all"
              ? store.t("dialogs.sc_icon_popular", { total: totalIconsText })
              : store.t("dialogs.sc_icon_popular_filtered", {
                  style: store.t(scModal.iconStyleFilter === "solid" ? "dialogs.sc_icon_style_solid" : "dialogs.sc_icon_style_outline").toLowerCase(),
                  total: fmtNumber(mdiMatchCount, store.hass, 0),
                })}
        </p>
        <div id="shortcut-icon-style-filter" role="radiogroup" aria-label=${store.t("dialogs.sc_icon_style_aria")} class="segmented shortcut-style-filter">
          ${ICON_STYLE_OPTIONS.map((opt) => {
            const checked = scModal.iconStyleFilter === opt.value;
            return html`<button type="button" id=${`shortcut-icon-style-${opt.value}`} role="radio" aria-checked=${checked ? "true" : "false"} tabindex=${checked ? "0" : "-1"} @click=${() => setIconStyleFilter(opt.value)} @keydown=${(ev: KeyboardEvent) => handleRadioGroupArrowKey(ev, iconStyleValues, scModal.iconStyleFilter, setIconStyleFilter, (v) => `#shortcut-icon-style-${v}`)}>${store.t(opt.labelKey)}</button>`;
          })}
        </div>
      </div>
      <div role="group" aria-label=${store.t("dialogs.sc_mdi_group_aria")} class="mdi-picker-grid">
        ${filteredMdiIcons.map((slug) => {
          const isSelected = selectedCustomIcon === slug;
          return html`<button type="button" title=${slug} aria-label=${humanizeMdiIconLabel(slug)} aria-pressed=${isSelected ? "true" : "false"} @click=${() => { store.shortcutModal = { ...store.shortcutModal, icon: slug }; store.host.requestUpdate(); }} class="mdi-picker-btn ${isSelected ? "selected" : ""}"><ha-icon .icon=${slug} aria-hidden="true"></ha-icon></button>`;
        })}
      </div>
    </div>

    <div class="stacked-field">
      <span id="shortcut-badge-style-label" class="field-label">${store.t("dialogs.sc_badge_style_label")}</span>
      <div id="shortcut-badge-style-group" role="radiogroup" aria-labelledby="shortcut-badge-style-label" class="segmented shortcut-badge-style">
        ${SHORTCUT_BADGE_STYLES_CATALOG.map((item) => {
          const checked = activeBadgeStyleToken === item.token;
          const lblKey = BADGE_STYLE_LABEL_KEYS[item.token];
          return html`<button type="button" id=${`shortcut-badge-style-${item.token}`} role="radio" aria-checked=${checked ? "true" : "false"} tabindex=${checked ? "0" : "-1"} @click=${() => setBadgeStyleToken(item.token)} @keydown=${(ev: KeyboardEvent) => handleRadioGroupArrowKey(ev, badgeStyleTokens, activeBadgeStyleToken, setBadgeStyleToken, (v) => `#shortcut-badge-style-${v || "default"}`)}>${lblKey ? store.t(lblKey) : item.label}</button>`;
        })}
      </div>
    </div>

    <div class="stacked-field">
      <span id="shortcut-accent-label" class="field-label">${store.t("dialogs.sc_accent_label")}</span>
      <div id="shortcut-accent-group" role="radiogroup" aria-labelledby="shortcut-accent-label" class="shortcut-accent-pills">
        ${SHORTCUT_ACCENTS_CATALOG.map((item, idx) => {
          const checked = activeAccentToken === item.token;
          const lblKey = ACCENT_LABEL_KEYS[item.token];
          return html`<button type="button" id=${`shortcut-accent-${item.token}`} role="radio" aria-checked=${checked ? "true" : "false"} tabindex=${checked || (!activeAccentInRadios && idx === 0) ? "0" : "-1"} @click=${() => setAccentToken(item.token)} @keydown=${(ev: KeyboardEvent) => handleRadioGroupArrowKey(ev, allAccentRadioValues, activeAccentInRadios ? activeAccentToken : "default", setAccentToken, accentRadioSelector)} class="accent-pill-btn">
            <span class=${`accent-swatch-dot swatch-${item.token}`} aria-hidden="true"></span>
            <span>${lblKey ? store.t(lblKey) : item.label}</span>
          </button>`;
        })}
        ${systemCustomColors.map((color, idx) => {
          const hexUpper = color.hex.toUpperCase();
          const checked = activeAccentToken === hexUpper;
          return html`<button type="button" id=${`shortcut-accent-custom-${idx}`} role="radio" aria-checked=${checked ? "true" : "false"} tabindex=${checked ? "0" : "-1"} @click=${() => setAccentToken(hexUpper)} @keydown=${(ev: KeyboardEvent) => handleRadioGroupArrowKey(ev, allAccentRadioValues, activeAccentInRadios ? activeAccentToken : "default", setAccentToken, accentRadioSelector)} class="accent-pill-btn">
            <span class="accent-swatch-dot swatch-custom" style="--swatch-color: ${hexUpper};" aria-hidden="true"></span>
            <span>${color.name}</span>
          </button>`;
        })}
      </div>
      <div class="shortcut-custom-accent-row">
        <label for="shortcut-custom-color-hex" class="field-label">${store.t("dialogs.sc_accent_custom_label")}</label>
        <input
          type="color"
          id="shortcut-custom-color-input"
          aria-label=${store.t("dialogs.sc_accent_custom_picker_aria")}
          .value=${live(customHexValue || "#38bdf8")}
          @input=${(ev: Event) => {
            const hex = normalizeCustomHexAccent((ev.currentTarget as HTMLInputElement).value);
            if (!hex) return;
            let st = shortcutCustomColorRafByStore.get(store);
            if (!st) {
              st = { rafId: null, pendingHex: null };
              shortcutCustomColorRafByStore.set(store, st);
            }
            if (hex === (st.pendingHex ?? store.shortcutModal.accent)) return;
            st.pendingHex = hex;
            if (st.rafId === null) {
              const flush = (): void => {
                st!.rafId = null;
                const next = st!.pendingHex;
                st!.pendingHex = null;
                store.cancelTransientTimer("shortcut_custom_color_raf");
                if (next && store.shortcutModal.open && store.host.isConnected !== false) setAccentToken(next);
              };
              if (typeof requestAnimationFrame === "function") {
                store.registerTransientTimer("shortcut_custom_color_raf", () => cancelShortcutCustomColorRaf(store));
                st.rafId = requestAnimationFrame(flush);
              } else flush();
            }
          }}
          @change=${(ev: Event) => {
            cancelShortcutCustomColorRaf(store);
            const hex = normalizeCustomHexAccent((ev.currentTarget as HTMLInputElement).value);
            if (hex) setAccentToken(hex);
          }}
        />
        <input
          type="text"
          id="shortcut-custom-color-hex"
          maxlength="7"
          placeholder="#38BDF8"
          aria-label=${store.t("dialogs.sc_accent_custom_hex_aria")}
          .value=${focusSafe(customHexValue)}
          @input=${(ev: Event) => {
            const hex = normalizeCustomHexAccent((ev.currentTarget as HTMLInputElement).value.trim());
            if (hex) setAccentToken(hex);
          }}
          @change=${(ev: Event) => {
            const inputEl = ev.currentTarget as HTMLInputElement;
            const raw = inputEl.value.trim();
            if (!raw && isCustomHexAccent(store.shortcutModal.accent)) { setAccentToken("default"); return; }
            const hex = normalizeCustomHexAccent(raw);
            if (hex) setAccentToken(hex);
            else inputEl.value = customHexValue;
          }}
        />
      </div>
    </div>

    ${!scIsDock && pinnedDims !== null && pinnedResolved !== null
      ? (() => {
          const selectedCs = Math.max(1, Math.min(pinnedDims.cols, scModal.tileColSpan || 1));
          const selectedRs = Math.max(1, Math.min(pinnedDims.rows, scModal.tileRowSpan || 1));
          const excludeIdx = scModal.editIndex !== null ? scModal.editIndex : -1;
          const spanFitsWithoutReflow = (w: number, h: number): boolean =>
            scModal.tileCol === null ||
            scModal.tileRow === null ||
            canPlaceTile(pinnedResolved, excludeIdx, scModal.tilePage, scModal.tileCol, scModal.tileRow, w, h, pinnedDims.cols, pinnedDims.rows) ||
            canPlaceTile(pinnedResolved, excludeIdx, scModal.tilePage, Math.min(scModal.tileCol, pinnedDims.cols - w), Math.min(scModal.tileRow, pinnedDims.rows - h), w, h, pinnedDims.cols, pinnedDims.rows);

          const matrixCells: Array<{ w: number; h: number }> = [];
          for (let h = 1; h <= pinnedDims.rows; h += 1) {
            for (let w = 1; w <= pinnedDims.cols; w += 1) matrixCells.push({ w, h });
          }
          const selBadge = store.t("dialogs.sc_tile_size_badge", { cols: selectedCs, rows: selectedRs });
          const clearPreview = (ev: Event): void =>
            updateSpanMatrixPreviewDom((ev.currentTarget as HTMLElement).closest("#shortcut-span-matrix") as HTMLElement | null, selectedCs, selectedRs, false, selBadge);
          const showPreview = (ev: Event, w: number, h: number): void =>
            updateSpanMatrixPreviewDom((ev.currentTarget as HTMLElement).closest("#shortcut-span-matrix") as HTMLElement | null, w, h, true, store.t("dialogs.sc_tile_size_badge", { cols: w, rows: h }));

          return html`<div class="shortcut-tile-layout">
            <span class="field-label">${store.t("dialogs.sc_tile_layout_label")}</span>
            <div class="shortcut-tile-layout-row">
              <div class="stacked-field shortcut-span-field">
                <div class="shortcut-span-header">
                  <span id="shortcut-tile-size-label" class="field-label">${store.t("dialogs.sc_tile_size_label")}</span>
                  <span id="shortcut-tile-size-badge" class="chip">${selBadge}</span>
                </div>
                <div id="shortcut-span-matrix" role="group" aria-label=${store.t("dialogs.sc_tile_size_aria", { cols: pinnedDims.cols, rows: pinnedDims.rows })} style="--grid-cols: ${pinnedDims.cols}; --grid-rows: ${pinnedDims.rows};" @mouseleave=${clearPreview} class="span-matrix">
                  ${matrixCells.map(({ w, h }) => html`<button
                    type="button"
                    data-span-w=${String(w)}
                    data-span-h=${String(h)}
                    aria-label=${store.t("dialogs.sc_tile_size_cell_aria", { cols: w, rows: h })}
                    aria-pressed=${w === selectedCs && h === selectedRs ? "true" : "false"}
                    @mouseenter=${(ev: Event) => showPreview(ev, w, h)}
                    @focus=${(ev: Event) => showPreview(ev, w, h)}
                    @blur=${clearPreview}
                    @click=${() => { store.shortcutModal = { ...store.shortcutModal, tileColSpan: w, tileRowSpan: h }; store.host.requestUpdate(); }}
                    class="span-matrix-cell${w <= selectedCs && h <= selectedRs ? " selected" : ""}${!spanFitsWithoutReflow(w, h) ? " would-reflow" : ""}"
                  ></button>`)}
                </div>
                ${!spanFitsWithoutReflow(selectedCs, selectedRs) ? html`<p class="row-description">${store.t("dialogs.sc_span_reflow_hint")}</p>` : nothing}
              </div>

              <div class="stacked-field shortcut-page-field">
                <label for="shortcut-page-select">${store.t("dialogs.sc_page_label")}</label>
                <select
                  id="shortcut-page-select"
                  .value=${live(String(scModal.tilePage))}
                  @change=${(ev: Event) => {
                    const raw = (ev.currentTarget as HTMLSelectElement).value;
                    if (raw === "__new__") {
                      const newIdx = pinnedTotalPages;
                      store.pinnedExtraPages = Math.max(store.pinnedExtraPages, newIdx - pinnedBasePages + 1);
                      store.shortcutModal = { ...store.shortcutModal, tilePage: newIdx, tileCol: null, tileRow: null };
                    } else {
                      const nextPage = Math.max(0, Math.min(pinnedTotalPages - 1, Number(raw) || 0));
                      const moved = nextPage !== scModal.tilePage;
                      store.shortcutModal = { ...store.shortcutModal, tilePage: nextPage, tileCol: moved ? null : scModal.tileCol, tileRow: moved ? null : scModal.tileRow };
                    }
                    store.host.requestUpdate();
                  }}
                >
                  ${pinnedPageOptions.map((pIdx) => html`<option value=${String(pIdx)} .selected=${live(pIdx === scModal.tilePage)}>${formatPageOpt(pIdx)}</option>`)}
                  ${pinnedTotalPages < MAX_PINNED_GRID_PAGES ? html`<option value="__new__" .selected=${live(false)}>${store.t("dialogs.sc_page_new_option")}</option>` : nothing}
                </select>
              </div>
            </div>
          </div>`;
        })()
      : nothing}

    <div class="dialog-actions ${!scIsDock && scModal.editIndex !== null ? "with-secondary" : ""}">
      ${!scIsDock && scModal.editIndex !== null
        ? html`<button type="button" id="shortcut-duplicate-btn" ?disabled=${!store.can("devices.write") || pinnedItemsList.length >= MAX_PINNED_ITEMS} @click=${() => { const editIdx = scModal.editIndex; if (editIdx === null) return; const itemTitle = scModal.label.trim() || autoDefaultLabel; onClose(); store.entity.duplicatePinnedTile(editIdx); store.announcePolite(store.t("dialogs.pinned_duplicated_status", { item: itemTitle })); }} class="btn btn-secondary">${store.t("action.duplicate")}</button>`
        : nothing}
      <div class="dialog-actions-end">
        <button type="button" @click=${onClose} class="btn btn-secondary">${store.t("action.cancel")}</button>
        <button
          type="button"
          id="shortcut-save-btn"
          ?disabled=${!store.can("devices.write")}
          @click=${() => {
            if (!store.shortcutModal.icon.trim() && store.shortcutModal.iconSearch.trim() && !isKnownMdiIcon(normalizeMdiIconSlug(store.shortcutModal.iconSearch))) {
              cancelShortcutIconSearchDebounce(store);
              store.shortcutModal = { ...store.shortcutModal, iconSearch: "" };
            }
            store.entity.saveShortcutModal();
          }}
          class="btn btn-primary"
        >
          ${store.t("action.save_shortcut")}
        </button>
      </div>
    </div>
  </div>`;
}

export function renderShortcutDialog(store: StudioStore): TemplateResult {
  const scModal = store.shortcutModal;
  const close = (): void => { if (store.shortcutModal.open) store.entity.closeShortcutModal(); };
  if (!scModal.open) {
    cancelShortcutIconSearchDebounce(store);
    cancelShortcutCustomColorRaf(store);
    clearShortcutEntityOptionsCache();
  }
  return renderLatterDialog({
    id: "latter-shortcut-modal",
    dialogClass: "shortcut-dialog",
    open: Boolean(scModal.open),
    suspended: store.confirmModal.open,
    labelledBy: "latter-shortcut-title",
    errorMessage: store.modalError,
    politeText: store.politeAnnouncement,
    assertiveText: store.assertiveAnnouncement,
    onRequestClose: close,
    body: scModal.open ? renderShortcutModalBody(store, close) : nothing,
  });
}

export const renderShortcutModalDialog = renderShortcutDialog;
