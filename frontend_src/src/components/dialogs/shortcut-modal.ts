/**
 * Add / Edit Shortcut Modal (`#latter-shortcut-modal`, `D-047`, `D-062`, `D-080`).
 * - Short-circuits closed `<dialog>` body
 * - Roving-arrow `tablist` + `tabpanel` for Shortcut type
 * - WAI-ARIA `renderEntityCombobox` replacing unbounded entity `<select>` menus
 * - Accessible MDI icon picker with weight filter (`All` | `Solid` | `Outline`),
 *   smart-home synonym search, and live-styled badge style + semantic accent controls
 * - `focusSafe` text inputs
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
import {
  isCatalogItemSupported,
  shortcutBadgeClass,
  type StudioStore,
} from "../../state/store.js";
import type { ShortcutAccent, ShortcutBadgeStyle } from "../../types.js";
import { fmtNumber } from "../../utils/format.js";
import {
  canPlaceTile,
  isCustomHexAccent,
  normalizeCustomHexAccent,
  resolveDeviceGridDims,
  resolveTileGridLayout,
  shortcutAccentStyle,
} from "../../utils/tile-grid.js";
import {
  createDialogBackdropHandlers,
  handleRadioGroupArrowKey,
  isDialogSuspended,
} from "../controls/aria-helpers.js";
import {
  type ComboboxOptionItem,
  renderEntityCombobox,
  renderSwitchRow,
} from "../controls.js";

interface CustomColorRafState {
  rafId: number | null;
  pendingHex: string | null;
}

const shortcutCustomColorRafByStore = new WeakMap<StudioStore, CustomColorRafState>();

function cancelShortcutCustomColorRaf(store: StudioStore): void {
  const st = shortcutCustomColorRafByStore.get(store);
  if (st) {
    if (st.rafId !== null && typeof cancelAnimationFrame === "function") {
      cancelAnimationFrame(st.rafId);
    }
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
  const cells = matrixEl.querySelectorAll<HTMLElement>(".span-matrix-cell");
  for (const cell of cells) {
    const cw = Number(cell.dataset.spanW || 0);
    const ch = Number(cell.dataset.spanH || 0);
    cell.classList.toggle("is-preview", isPreviewing && cw <= previewW && ch <= previewH);
  }
  const badge = matrixEl
    .closest(".shortcut-span-field")
    ?.querySelector<HTMLElement>("#shortcut-tile-size-badge");
  if (badge) {
    badge.textContent = badgeText;
  }
}

export const SHORTCUT_ICON_SEARCH_DEBOUNCE_MS = 120;

export interface ShortcutEntityCatalogEntry {
  id: string;
  name: string;
  domain: string;
  area_name?: string;
  icon?: string;
}

const EMPTY_SHORTCUT_ENTITIES: ReadonlyArray<ShortcutEntityCatalogEntry> = [];

let cachedDomainsCatalogRef: readonly ShortcutEntityCatalogEntry[] | null = null;
let cachedAvailableDomains: string[] = [];

let cachedEntityOptsCatalogRef: readonly ShortcutEntityCatalogEntry[] | null = null;
let cachedEntityOptsDomainFilter = "";
let cachedEntityOpts: ComboboxOptionItem[] = [];

export function clearShortcutEntityOptionsCache(): void {
  cachedDomainsCatalogRef = null;
  cachedAvailableDomains = [];
  cachedEntityOptsCatalogRef = null;
  cachedEntityOptsDomainFilter = "";
  cachedEntityOpts = [];
}

function getMemoizedAvailableDomains(
  allEntities: readonly ShortcutEntityCatalogEntry[],
): string[] {
  if (cachedDomainsCatalogRef === allEntities) {
    return cachedAvailableDomains;
  }
  cachedDomainsCatalogRef = allEntities;
  cachedAvailableDomains = Array.from(new Set(allEntities.map((e) => e.domain))).sort();
  return cachedAvailableDomains;
}

export function getMemoizedShortcutEntityOptions(
  allEntities: readonly ShortcutEntityCatalogEntry[],
  domainFilter: string,
  formatState: (entityId: string) => string,
): ComboboxOptionItem[] {
  if (
    cachedEntityOptsCatalogRef === allEntities &&
    cachedEntityOptsDomainFilter === domainFilter
  ) {
    return cachedEntityOpts;
  }
  const filtered =
    domainFilter === "all"
      ? allEntities
      : allEntities.filter((e) => e.domain === domainFilter);
  const built: ComboboxOptionItem[] = filtered.map((e) => {
    const stateLbl = formatState(e.id);
    return {
      id: e.id,
      name: e.name,
      domain: e.domain,
      area_name: e.area_name,
      icon: e.icon,
      state_label: stateLbl || undefined,
    };
  });
  cachedEntityOptsCatalogRef = allEntities;
  cachedEntityOptsDomainFilter = domainFilter;
  cachedEntityOpts = built;
  return built;
}

interface IconSearchDebounceEntry {
  timer: ReturnType<typeof setTimeout> | null;
  committedQuery: string;
}

const iconSearchDebounceByStore = new WeakMap<StudioStore, IconSearchDebounceEntry>();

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
  store.shortcutModal = {
    ...store.shortcutModal,
    iconSearch: rawQuery,
  };
  store.cancelTransientTimer("shortcut_icon_search");
  if (entry.timer !== null) {
    clearTimeout(entry.timer);
    entry.timer = null;
  }
  entry.timer = setTimeout(() => {
    entry.timer = null;
    entry.committedQuery = store.shortcutModal.iconSearch;
    store.cancelTransientTimer("shortcut_icon_search");
    if (store.shortcutModal.open && store.host.isConnected !== false) {
      store.host.requestUpdate();
    }
  }, delayMs);
  store.registerTransientTimer("shortcut_icon_search", () => {
    cancelShortcutIconSearchDebounce(store);
  });
}

const ICON_STYLE_OPTIONS: ReadonlyArray<{
  value: MdiIconStyleFilter;
  labelKey: StudioTranslationKey;
}> = [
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

interface CachedMdiSearch {
  queryKey: string;
  styleFilter: MdiIconStyleFilter;
  loaded: boolean;
  items: readonly string[];
  totalMatches: number;
}

let mdiSearchCache: CachedMdiSearch | null = null;

function getCachedMdiSearch(
  rawQuery: string,
  styleFilter: MdiIconStyleFilter,
): { items: readonly string[]; totalMatches: number } {
  const queryKey = String(rawQuery || "").trim().toLowerCase();
  const loaded = isMdiCatalogLoaded();
  if (
    mdiSearchCache &&
    mdiSearchCache.queryKey === queryKey &&
    mdiSearchCache.styleFilter === styleFilter &&
    mdiSearchCache.loaded === loaded
  ) {
    return { items: mdiSearchCache.items, totalMatches: mdiSearchCache.totalMatches };
  }
  const result = searchMdiIcons(rawQuery, 120, styleFilter);
  mdiSearchCache = {
    queryKey,
    styleFilter,
    loaded,
    items: result.items,
    totalMatches: result.totalMatches,
  };
  return result;
}

function humanizeMdiIconLabel(slug: string): string {
  const clean = slug.startsWith("mdi:") ? slug.slice(4) : slug;
  const words = clean.replace(/[-_]+/g, " ").trim();
  if (!words) return slug;
  const sentence = words.charAt(0).toUpperCase() + words.slice(1);
  return `${sentence} (${slug})`;
}

export function renderShortcutDialog(store: StudioStore): TemplateResult {
  const scModal = store.shortcutModal;
  const close = (): void => {
    if (store.shortcutModal.open) {
      store.entity.closeShortcutModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close);

  if (!scModal.open) {
    cancelShortcutIconSearchDebounce(store);
    cancelShortcutCustomColorRaf(store);
    clearShortcutEntityOptionsCache();
    return html`<dialog
      id="latter-shortcut-modal"
      aria-labelledby="latter-shortcut-title"
      closedby="any"
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog shortcut-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  const scIsDock = scModal.listKey === "dock_items";
  const scTitle =
    scModal.editIndex !== null
      ? scIsDock
        ? store.t("dialogs.sc_edit_dock")
        : store.t("dialogs.sc_edit_pinned")
      : scIsDock
        ? store.t("dialogs.sc_add_dock")
        : store.t("dialogs.sc_add_pinned");

  const devCaps = store.state?.capabilities;
  const availableRoutes = SHORTCUT_ROUTES_CATALOG.filter((r) => {
    if (!scIsDock && r.dockOnly) return false;
    if (scIsDock && NATIVE_DOCK_APP_TOKENS.includes(r.token)) {
      return false;
    }
    return isCatalogItemSupported(r, devCaps);
  });

  const routeGroups: Array<{ group: string; items: typeof availableRoutes }> = [];
  for (const r of availableRoutes) {
    const grpName = r.group || "Apps";
    const existingGrp = routeGroups.find((g) => g.group === grpName);
    if (existingGrp) {
      existingGrp.items.push(r);
    } else {
      routeGroups.push({ group: grpName, items: [r] });
    }
  }

  const isRouteTab = scModal.kind === "route";
  const isPageTab = !scIsDock && scModal.kind === "page";
  const isEntityTab = !isRouteTab && !isPageTab;

  const pinnedDims = !scIsDock ? resolveDeviceGridDims(devCaps) : null;
  const pinnedItemsList = !scIsDock ? store.entity.getPinnedItems() : [];
  const pinnedPageTitles = !scIsDock ? store.entity.getPinnedPageTitles() : {};
  const pinnedResolved =
    pinnedDims !== null
      ? resolveTileGridLayout(pinnedItemsList, pinnedDims.cols, pinnedDims.rows)
      : null;
  const pinnedBasePages =
    pinnedDims !== null
      ? computePinnedTotalPages(pinnedItemsList, pinnedDims.cols, pinnedDims.rows, 0, pinnedPageTitles)
      : 1;
  const pinnedTotalPages =
    pinnedDims !== null
      ? Math.min(
          MAX_PINNED_GRID_PAGES,
          Math.max(
            computePinnedTotalPages(
              pinnedItemsList,
              pinnedDims.cols,
              pinnedDims.rows,
              store.pinnedExtraPages,
              pinnedPageTitles,
            ),
            scModal.tilePage + 1,
            scModal.pageTarget + 1,
          ),
        )
      : 1;
  const pinnedPageOptions = Array.from({ length: pinnedTotalPages }, (_, idx) => idx);
  const effectivePageTarget = Math.max(
    0,
    Math.min(pinnedTotalPages - 1, Math.trunc(scModal.pageTarget || 0)),
  );

  const allShortcutEntities = store.state?.catalog?.shortcut_entities ?? EMPTY_SHORTCUT_ENTITIES;
  const availableDomains = isEntityTab ? getMemoizedAvailableDomains(allShortcutEntities) : [];
  const comboboxOptions: ComboboxOptionItem[] = isEntityTab
    ? getMemoizedShortcutEntityOptions(
        allShortcutEntities,
        scModal.entityDomainFilter,
        (entityId) => formatHaEntityState(store.hass, entityId),
      )
    : [];

  const selectedEntityObj =
    isEntityTab && scModal.entityTarget
      ? allShortcutEntities.find((e) => e.id === scModal.entityTarget) || null
      : null;
  const selectedEntityDomain = selectedEntityObj
    ? selectedEntityObj.domain
    : scModal.entityTarget.split(".", 1)[0] || "";
  const availableEntityActions = isEntityTab
    ? SHORTCUT_DOMAIN_ACTIONS[selectedEntityDomain] || []
    : [];

  const effectiveRouteTarget = availableRoutes.some((r) => r.token === scModal.routeTarget)
    ? scModal.routeTarget
    : availableRoutes[0]?.token || scModal.routeTarget;
  const selectedRouteSpec =
    availableRoutes.find((r) => r.token === effectiveRouteTarget) ||
    SHORTCUT_ROUTES_CATALOG.find((r) => r.token === effectiveRouteTarget);

  const autoDefaultLabel = isRouteTab
    ? selectedRouteSpec?.label || store.t("dialogs.sc_default_shortcut")
    : isPageTab
      ? pinnedPageTitles[String(effectivePageTarget)] ||
        store.t("dialogs.pinned_page_slot", { page: effectivePageTarget + 1 })
      : selectedEntityObj?.name ||
        scModal.entityTarget ||
        store.t("dialogs.sc_default_entity_action");
  const autoDefaultIcon = isRouteTab
    ? ROUTE_PREVIEW_ICONS[effectiveRouteTarget] || "mdi:apps"
    : isPageTab
      ? "mdi:folder-open"
      : selectedEntityObj?.icon || "mdi:flash";

  const iconDebounceEntry = iconSearchDebounceByStore.get(store);
  const activeIconSearchQuery =
    iconDebounceEntry && iconDebounceEntry.timer !== null
      ? iconDebounceEntry.committedQuery
      : scModal.iconSearch;
  if (iconDebounceEntry && iconDebounceEntry.timer === null) {
    iconDebounceEntry.committedQuery = scModal.iconSearch;
  }

  const selectedCustomIcon = normalizeMdiIconSlug(scModal.icon);
  const typedSearchIcon = normalizeMdiIconSlug(activeIconSearchQuery);
  const previewIcon =
    selectedCustomIcon ||
    (isKnownMdiIcon(typedSearchIcon) ? typedSearchIcon : autoDefaultIcon);
  const hasIconQuery = activeIconSearchQuery.trim().length > 0;
  const { items: filteredMdiIcons, totalMatches: mdiMatchCount } = getCachedMdiSearch(
    activeIconSearchQuery,
    scModal.iconStyleFilter,
  );
  const totalIconsText = fmtNumber(MDI_TOTAL_ICON_COUNT, store.hass, 0);
  const previewBadgeClass = shortcutBadgeClass(scModal.badgeStyle, scModal.accent);
  const iconStyleValues = ICON_STYLE_OPTIONS.map((o) => o.value);
  const badgeStyleTokens = SHORTCUT_BADGE_STYLES_CATALOG.map((o) => o.token);
  const activeBadgeStyleToken = scModal.badgeStyle === "inverted" ? "inverted" : "glass";
  const systemCustomColors = store.state?.system_config?.custom_colors || [];
  const accentTokens = SHORTCUT_ACCENTS_CATALOG.map((o) => o.token);
  const allAccentRadioValues = [
    ...accentTokens,
    ...systemCustomColors.map((c) => c.hex.toUpperCase()),
  ];
  const activeAccentToken = scModal.accent || "default";
  const activeAccentInRadios = allAccentRadioValues.includes(activeAccentToken);
  const customHexValue = isCustomHexAccent(scModal.accent)
    ? normalizeCustomHexAccent(scModal.accent)
    : "";
  const customPickerHex = customHexValue || "#38bdf8";

  const setIconStyleFilter = (nextFilter: MdiIconStyleFilter): void => {
    cancelShortcutIconSearchDebounce(store);
    store.shortcutModal = { ...store.shortcutModal, iconStyleFilter: nextFilter };
    store.host.requestUpdate();
  };

  const setBadgeStyleToken = (token: string): void => {
    const nextStyle: ShortcutBadgeStyle = token === "inverted" ? "inverted" : "";
    store.shortcutModal = { ...store.shortcutModal, badgeStyle: nextStyle };
    store.host.requestUpdate();
  };

  const setAccentToken = (token: string): void => {
    const customHex = normalizeCustomHexAccent(token);
    const nextAccent: ShortcutAccent =
      token === "default"
        ? ""
        : customHex
          ? (customHex as ShortcutAccent)
          : (token as ShortcutAccent);
    store.shortcutModal = { ...store.shortcutModal, accent: nextAccent };
    store.host.requestUpdate();
  };

  const accentRadioSelector = (val: string): string => {
    const customIdx = systemCustomColors.findIndex(
      (c) => c.hex.toUpperCase() === val.toUpperCase(),
    );
    if (customIdx >= 0) return `#shortcut-accent-custom-${customIdx}`;
    return `#shortcut-accent-${val || "default"}`;
  };

  const pageJumpDisabled = !scIsDock && !isPageTab && pinnedTotalPages < 2;
  const tabOrder: ReadonlyArray<"route" | "entity" | "page"> = scIsDock
    ? ["route", "entity"]
    : pageJumpDisabled
      ? ["route", "entity"]
      : ["route", "entity", "page"];

  const setShortcutKind = (
    nextKind: "route" | "entity" | "page",
    focusTabEl?: HTMLElement | null,
  ): void => {
    store.shortcutModal = { ...store.shortcutModal, kind: nextKind };
    store.host.requestUpdate();
    if (focusTabEl) {
      requestAnimationFrame(() => {
        focusTabEl.focus();
      });
    }
  };

  const onTypeTabKeyDown = (ev: KeyboardEvent): void => {
    if (
      ev.key !== "ArrowLeft" &&
      ev.key !== "ArrowRight" &&
      ev.key !== "Home" &&
      ev.key !== "End"
    ) {
      return;
    }
    ev.preventDefault();
    const tablist = (ev.currentTarget as HTMLElement).parentElement;
    const isRtl =
      Boolean(tablist) &&
      typeof getComputedStyle === "function" &&
      getComputedStyle(tablist!).direction === "rtl";
    const step = isRtl ? -1 : 1;
    const curIdx = Math.max(0, tabOrder.indexOf(scModal.kind));
    let nextIdx = curIdx;
    if (ev.key === "Home") {
      nextIdx = 0;
    } else if (ev.key === "End") {
      nextIdx = tabOrder.length - 1;
    } else if (ev.key === "ArrowRight") {
      nextIdx = (curIdx + step + tabOrder.length) % tabOrder.length;
    } else {
      nextIdx = (curIdx - step + tabOrder.length) % tabOrder.length;
    }
    const nextKind = tabOrder[nextIdx] ?? "route";
    const tablistEl = tablist;
    const targetBtn = tablistEl?.querySelector(`#shortcut-tab-${nextKind}`) as HTMLElement | null;
    setShortcutKind(nextKind, targetBtn);
  };

  return html`<dialog
    id="latter-shortcut-modal"
    aria-labelledby="latter-shortcut-title"
    closedby="any"
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog shortcut-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-shortcut-title" class="dialog-title">${scTitle}</h1>
      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${store.modalError}</span></div>
          </div>`
        : nothing}

      <div role="tablist" aria-label=${store.t("dialogs.sc_type_aria")} class="scope-tabs">
        <button
          type="button"
          id="shortcut-tab-route"
          role="tab"
          aria-selected=${isRouteTab ? "true" : "false"}
          aria-controls="shortcut-tabpanel"
          tabindex=${isRouteTab ? "0" : "-1"}
          @click=${() => setShortcutKind("route")}
          @keydown=${onTypeTabKeyDown}
          class="scope-tab ${isRouteTab ? "active" : ""}"
        >
          ${scIsDock ? store.t("dialogs.sc_tab_subpage") : store.t("dialogs.sc_tab_app_page")}
        </button>
        <button
          type="button"
          id="shortcut-tab-entity"
          role="tab"
          aria-selected=${isEntityTab ? "true" : "false"}
          aria-controls="shortcut-tabpanel"
          tabindex=${isEntityTab ? "0" : "-1"}
          @click=${() => setShortcutKind("entity")}
          @keydown=${onTypeTabKeyDown}
          class="scope-tab ${isEntityTab ? "active" : ""}"
        >
          ${store.t("dialogs.sc_tab_entity")}
        </button>
        ${!scIsDock
          ? html`<button
              type="button"
              id="shortcut-tab-page"
              role="tab"
              aria-selected=${isPageTab ? "true" : "false"}
              aria-controls="shortcut-tabpanel"
              tabindex=${isPageTab ? "0" : "-1"}
              ?disabled=${pageJumpDisabled}
              title=${pageJumpDisabled ? store.t("dialogs.page_jump_needs_two_pages") : nothing}
              @click=${() => {
                if (!pageJumpDisabled) setShortcutKind("page");
              }}
              @keydown=${onTypeTabKeyDown}
              class="scope-tab ${isPageTab ? "active" : ""}"
            >
              ${store.t("dialogs.sc_tab_page")}
            </button>`
          : nothing}
      </div>
      ${!scIsDock && pinnedTotalPages < 2
        ? html`<p class="row-description">${store.t("dialogs.page_jump_needs_two_pages")}</p>`
        : nothing}

      <div
        id="shortcut-tabpanel"
        role="tabpanel"
        aria-labelledby=${isRouteTab
          ? "shortcut-tab-route"
          : isPageTab
            ? "shortcut-tab-page"
            : "shortcut-tab-entity"}
        class="stack"
      >
        ${isRouteTab
          ? html`<div class="stacked-field">
              <label for="shortcut-route-select">
                ${scIsDock
                  ? store.t("dialogs.sc_target_subpage")
                  : store.t("dialogs.sc_target_app_page")}
              </label>
              <select
                id="shortcut-route-select"
                .value=${live(effectiveRouteTarget)}
                @change=${(ev: Event) => {
                  const val = (ev.currentTarget as HTMLSelectElement).value;
                  store.shortcutModal = { ...store.shortcutModal, routeTarget: val };
                  store.host.requestUpdate();
                }}
              >
                ${routeGroups.map(
                  (grp) => html`<optgroup label=${grp.group}>
                    ${grp.items.map(
                      (item) => html`<option
                        value=${item.token}
                        .selected=${live(item.token === effectiveRouteTarget)}
                      >
                        ${item.label}
                      </option>`,
                    )}
                  </optgroup>`,
                )}
              </select>
            </div>`
          : isPageTab
            ? html`<div class="stacked-field">
                <label for="shortcut-page-target-select">
                  ${store.t("dialogs.sc_target_page_label")}
                </label>
                <select
                  id="shortcut-page-target-select"
                  .value=${live(String(effectivePageTarget))}
                  @change=${(ev: Event) => {
                    const nextTarget = Math.max(
                      0,
                      Math.min(
                        pinnedTotalPages - 1,
                        Number((ev.currentTarget as HTMLSelectElement).value) || 0,
                      ),
                    );
                    store.shortcutModal = {
                      ...store.shortcutModal,
                      pageTarget: nextTarget,
                    };
                    store.host.requestUpdate();
                  }}
                >
                  ${pinnedPageOptions.map((pIdx) => {
                    const customTitle = pinnedPageTitles[String(pIdx)];
                    const optLabel = customTitle
                      ? store.t("dialogs.sc_page_titled_option", {
                          page: pIdx + 1,
                          title: customTitle,
                        })
                      : store.t("dialogs.pinned_page_slot", { page: pIdx + 1 });
                    return html`<option
                      value=${String(pIdx)}
                      .selected=${live(pIdx === effectivePageTarget)}
                    >
                      ${optLabel}
                    </option>`;
                  })}
                </select>
              </div>`
            : html`<div class="stacked-field">
                <label for="shortcut-domain-filter">
                  ${store.t("dialogs.sc_domain_filter")}
                </label>
                <select
                  id="shortcut-domain-filter"
                  .value=${live(scModal.entityDomainFilter)}
                  @change=${(ev: Event) => {
                    const nextDom = (ev.currentTarget as HTMLSelectElement).value;
                    const nextList = allShortcutEntities.filter(
                      (e) => nextDom === "all" || e.domain === nextDom,
                    );
                    const keepEnt = nextList.some((e) => e.id === scModal.entityTarget)
                      ? scModal.entityTarget
                      : nextList[0]?.id || "";
                    const effDom = keepEnt.split(".", 1)[0] || nextDom;
                    const nextAct = SHORTCUT_DOMAIN_ACTIONS[effDom]?.[0]?.action || "";
                    store.shortcutModal = {
                      ...store.shortcutModal,
                      entityDomainFilter: nextDom,
                      entityTarget: keepEnt,
                      action: nextAct,
                      confirm:
                        nextAct === "none" || nextAct === "inspect" ? false : scModal.confirm,
                    };
                    store.host.requestUpdate();
                  }}
                >
                  <option value="all" .selected=${live(scModal.entityDomainFilter === "all")}>
                    ${store.t("dialogs.sc_all_domains")}
                  </option>
                  ${availableDomains.map(
                    (dom) => html`<option
                      value=${dom}
                      .selected=${live(dom === scModal.entityDomainFilter)}
                    >
                      ${shortcutDomainLabel(dom, (k) => store.t(k))}
                    </option>`,
                  )}
                </select>
              </div>
              <div class="stacked-field">
                <span class="field-label">
                  ${store.t("dialogs.shortcut_entity_label")}
                </span>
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
                    const dom = nextEnt.split(".", 1)[0] || "";
                    const acts = SHORTCUT_DOMAIN_ACTIONS[dom] || [];
                    const nextAct = acts.some((a) => a.action === scModal.action)
                      ? scModal.action
                      : acts[0]?.action || "";
                    store.shortcutModal = {
                      ...store.shortcutModal,
                      entityTarget: nextEnt,
                      action: nextAct,
                      confirm:
                        nextAct === "none" || nextAct === "inspect" ? false : scModal.confirm,
                    };
                    store.host.requestUpdate();
                  },
                })}
              </div>
              <div class="stacked-field">
                <label for="shortcut-action-select">
                  ${store.t("dialogs.sc_action_label")}
                </label>
                <select
                  id="shortcut-action-select"
                  .value=${live(scModal.action)}
                  @change=${(ev: Event) => {
                    const nextAct = (ev.currentTarget as HTMLSelectElement).value;
                    store.shortcutModal = {
                      ...store.shortcutModal,
                      action: nextAct,
                      confirm:
                        nextAct === "none" || nextAct === "inspect" ? false : scModal.confirm,
                    };
                    store.host.requestUpdate();
                  }}
                >
                  ${availableEntityActions.map(
                    (act) => html`<option
                      value=${act.action}
                      .selected=${live(act.action === scModal.action)}
                    >
                      ${store.t(act.labelKey)}
                    </option>`,
                  )}
                </select>
              </div>
              ${scModal.action === "none" || scModal.action === "inspect"
                ? nothing
                : renderSwitchRow({
                    id: "shortcut-confirm-switch",
                    label: store.t("dialogs.sc_confirm_label"),
                    description: scIsDock
                      ? store.t("dialogs.sc_confirm_dock_desc")
                      : store.t("dialogs.sc_confirm_pinned_desc"),
                    checked: scModal.confirm,
                    onChange: (checked) => {
                      store.shortcutModal = { ...store.shortcutModal, confirm: checked };
                      store.host.requestUpdate();
                    },
                  })}`}
      </div>

      <div class="stacked-field">
        <label for="shortcut-label-input">${store.t("dialogs.sc_custom_label")}</label>
        <input
          type="text"
          id="shortcut-label-input"
          maxlength=${String(SHORTCUT_LABEL_MAX)}
          placeholder=${autoDefaultLabel}
          .value=${focusSafe(scModal.label)}
          @input=${(ev: Event) => {
            store.shortcutModal = {
              ...store.shortcutModal,
              label: (ev.currentTarget as HTMLInputElement).value,
            };
          }}
        />
      </div>

      <div class="stacked-field">
        <label for="shortcut-icon-input">${store.t("dialogs.sc_icon_label")}</label>
        <div class="shortcut-icon-row">
          <span
            id="shortcut-icon-preview"
            class=${previewBadgeClass}
            style=${shortcutAccentStyle(scModal.accent) || nothing}
            aria-hidden="true"
          >
            <ha-icon .icon=${previewIcon} aria-hidden="true"></ha-icon>
          </span>
          <input
            type="text"
            id="shortcut-icon-input"
            placeholder=${store.t("dialogs.sc_icon_search_placeholder", {
              total: totalIconsText,
            })}
            .value=${focusSafe(scModal.iconSearch)}
            @input=${(ev: Event) => {
              const raw = (ev.currentTarget as HTMLInputElement).value;
              scheduleShortcutIconSearchDebounce(store, raw);
            }}
          />
          ${scModal.icon || scModal.iconSearch
            ? html`<button
                type="button"
                @click=${() => {
                  store.shortcutModal = {
                    ...store.shortcutModal,
                    icon: "",
                    iconSearch: "",
                  };
                  cancelShortcutIconSearchDebounce(store);
                  store.host.requestUpdate();
                }}
                class="btn btn-text btn-compact"
              >
                ${store.t("action.default_icon")}
              </button>`
            : nothing}
        </div>
        <div class="shortcut-picker-bar">
          <p class="row-description shortcut-picker-status">
            ${selectedCustomIcon
              ? store.t("dialogs.sc_icon_selected", { icon: selectedCustomIcon })
              : store.t("dialogs.sc_icon_default", { icon: autoDefaultIcon })}
            •
            ${hasIconQuery
              ? mdiMatchCount === 0
                ? store.t("dialogs.sc_icon_no_matches")
                : mdiMatchCount > filteredMdiIcons.length
                  ? store.t("dialogs.sc_icon_showing_subset", {
                      shown: fmtNumber(filteredMdiIcons.length, store.hass, 0),
                      total: fmtNumber(mdiMatchCount, store.hass, 0),
                    })
                  : mdiMatchCount === 1
                    ? store.t("dialogs.sc_icon_matches_one")
                    : store.t("dialogs.sc_icon_matches_many", {
                        count: fmtNumber(mdiMatchCount, store.hass, 0),
                      })
              : scModal.iconStyleFilter === "all"
                ? store.t("dialogs.sc_icon_popular", { total: totalIconsText })
                : store.t("dialogs.sc_icon_popular_filtered", {
                    style:
                      scModal.iconStyleFilter === "solid"
                        ? store.t("dialogs.sc_icon_style_solid").toLowerCase()
                        : store.t("dialogs.sc_icon_style_outline").toLowerCase(),
                    total: fmtNumber(mdiMatchCount, store.hass, 0),
                  })}
          </p>
          <div
            id="shortcut-icon-style-filter"
            role="radiogroup"
            aria-label=${store.t("dialogs.sc_icon_style_aria")}
            class="segmented shortcut-style-filter"
          >
            ${ICON_STYLE_OPTIONS.map((opt) => {
              const checked = scModal.iconStyleFilter === opt.value;
              return html`<button
                type="button"
                id=${`shortcut-icon-style-${opt.value}`}
                role="radio"
                aria-checked=${checked ? "true" : "false"}
                tabindex=${checked ? "0" : "-1"}
                @click=${() => setIconStyleFilter(opt.value)}
                @keydown=${(ev: KeyboardEvent) =>
                  handleRadioGroupArrowKey(
                    ev,
                    iconStyleValues,
                    scModal.iconStyleFilter,
                    setIconStyleFilter,
                    (v) => `#shortcut-icon-style-${v}`,
                  )}
              >
                ${store.t(opt.labelKey)}
              </button>`;
            })}
          </div>
        </div>
        <div
          role="group"
          aria-label=${store.t("dialogs.sc_mdi_group_aria")}
          class="mdi-picker-grid"
        >
          ${filteredMdiIcons.map((slug) => {
            const isSelected = selectedCustomIcon === slug;
            return html`<button
              type="button"
              title=${slug}
              aria-label=${humanizeMdiIconLabel(slug)}
              aria-pressed=${isSelected ? "true" : "false"}
              @click=${() => {
                store.shortcutModal = {
                  ...store.shortcutModal,
                  icon: slug,
                };
                store.host.requestUpdate();
              }}
              class="mdi-picker-btn ${isSelected ? "selected" : ""}"
            >
              <ha-icon .icon=${slug} aria-hidden="true"></ha-icon>
            </button>`;
          })}
        </div>
      </div>

      <div class="stacked-field">
        <span id="shortcut-badge-style-label" class="field-label">
          ${store.t("dialogs.sc_badge_style_label")}
        </span>
        <div
          id="shortcut-badge-style-group"
          role="radiogroup"
          aria-labelledby="shortcut-badge-style-label"
          class="segmented shortcut-badge-style"
        >
          ${SHORTCUT_BADGE_STYLES_CATALOG.map((item) => {
            const checked = activeBadgeStyleToken === item.token;
            const lblKey = BADGE_STYLE_LABEL_KEYS[item.token];
            return html`<button
              type="button"
              id=${`shortcut-badge-style-${item.token}`}
              role="radio"
              aria-checked=${checked ? "true" : "false"}
              tabindex=${checked ? "0" : "-1"}
              @click=${() => setBadgeStyleToken(item.token)}
              @keydown=${(ev: KeyboardEvent) =>
                handleRadioGroupArrowKey(
                  ev,
                  badgeStyleTokens,
                  activeBadgeStyleToken,
                  setBadgeStyleToken,
                  (v) => `#shortcut-badge-style-${v || "default"}`,
                )}
            >
              ${lblKey ? store.t(lblKey) : item.label}
            </button>`;
          })}
        </div>
      </div>

      <div class="stacked-field">
        <span id="shortcut-accent-label" class="field-label">
          ${store.t("dialogs.sc_accent_label")}
        </span>
        <div
          id="shortcut-accent-group"
          role="radiogroup"
          aria-labelledby="shortcut-accent-label"
          class="shortcut-accent-pills"
        >
          ${SHORTCUT_ACCENTS_CATALOG.map((item, idx) => {
            const checked = activeAccentToken === item.token;
            const focusable = checked || (!activeAccentInRadios && idx === 0);
            const lblKey = ACCENT_LABEL_KEYS[item.token];
            return html`<button
              type="button"
              id=${`shortcut-accent-${item.token}`}
              role="radio"
              aria-checked=${checked ? "true" : "false"}
              tabindex=${focusable ? "0" : "-1"}
              @click=${() => setAccentToken(item.token)}
              @keydown=${(ev: KeyboardEvent) =>
                handleRadioGroupArrowKey(
                  ev,
                  allAccentRadioValues,
                  activeAccentInRadios ? activeAccentToken : "default",
                  setAccentToken,
                  accentRadioSelector,
                )}
              class="accent-pill-btn"
            >
              <span
                class=${`accent-swatch-dot swatch-${item.token}`}
                aria-hidden="true"
              ></span>
              <span>${lblKey ? store.t(lblKey) : item.label}</span>
            </button>`;
          })}
          ${systemCustomColors.map((color, idx) => {
            const hexUpper = color.hex.toUpperCase();
            const checked = activeAccentToken === hexUpper;
            return html`<button
              type="button"
              id=${`shortcut-accent-custom-${idx}`}
              role="radio"
              aria-checked=${checked ? "true" : "false"}
              tabindex=${checked ? "0" : "-1"}
              @click=${() => setAccentToken(hexUpper)}
              @keydown=${(ev: KeyboardEvent) =>
                handleRadioGroupArrowKey(
                  ev,
                  allAccentRadioValues,
                  activeAccentInRadios ? activeAccentToken : "default",
                  setAccentToken,
                  accentRadioSelector,
                )}
              class="accent-pill-btn"
            >
              <span
                class="accent-swatch-dot swatch-custom"
                style="--swatch-color: ${hexUpper};"
                aria-hidden="true"
              ></span>
              <span>${color.name}</span>
            </button>`;
          })}
        </div>
        <div class="shortcut-custom-accent-row">
          <label for="shortcut-custom-color-hex" class="field-label">
            ${store.t("dialogs.sc_accent_custom_label")}
          </label>
          <input
            type="color"
            id="shortcut-custom-color-input"
            aria-label=${store.t("dialogs.sc_accent_custom_picker_aria")}
            .value=${live(customPickerHex)}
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
                  if (next && store.shortcutModal.open && store.host.isConnected !== false) {
                    setAccentToken(next);
                  }
                };
                if (typeof requestAnimationFrame === "function") {
                  store.registerTransientTimer("shortcut_custom_color_raf", () =>
                    cancelShortcutCustomColorRaf(store),
                  );
                  st.rafId = requestAnimationFrame(flush);
                } else {
                  flush();
                }
              }
            }}
            @change=${(ev: Event) => {
              cancelShortcutCustomColorRaf(store);
              const hex = normalizeCustomHexAccent((ev.currentTarget as HTMLInputElement).value);
              if (hex) {
                setAccentToken(hex);
              }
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
              const raw = (ev.currentTarget as HTMLInputElement).value.trim();
              const hex = normalizeCustomHexAccent(raw);
              if (hex) {
                setAccentToken(hex);
              }
            }}
            @change=${(ev: Event) => {
              const inputEl = ev.currentTarget as HTMLInputElement;
              const raw = inputEl.value.trim();
              if (!raw && isCustomHexAccent(store.shortcutModal.accent)) {
                setAccentToken("default");
                return;
              }
              const hex = normalizeCustomHexAccent(raw);
              if (hex) {
                setAccentToken(hex);
              } else {
                inputEl.value = customHexValue;
              }
            }}
          />
        </div>
      </div>

      ${!scIsDock && pinnedDims !== null && pinnedResolved !== null
        ? (() => {
            const dims = pinnedDims;
            const pageTitles = pinnedPageTitles;
            const resolved = pinnedResolved;
            const basePages = pinnedBasePages;
            const totalPages = pinnedTotalPages;
            const selectedCs = Math.max(1, Math.min(dims.cols, scModal.tileColSpan || 1));
            const selectedRs = Math.max(1, Math.min(dims.rows, scModal.tileRowSpan || 1));
            const excludeIdx = scModal.editIndex !== null ? scModal.editIndex : -1;

            const spanFitsWithoutReflow = (w: number, h: number): boolean => {
              if (scModal.tileCol === null || scModal.tileRow === null) return true;
              if (
                canPlaceTile(
                  resolved,
                  excludeIdx,
                  scModal.tilePage,
                  scModal.tileCol,
                  scModal.tileRow,
                  w,
                  h,
                  dims.cols,
                  dims.rows,
                )
              ) {
                return true;
              }
              const shiftedCol = Math.min(scModal.tileCol, dims.cols - w);
              const shiftedRow = Math.min(scModal.tileRow, dims.rows - h);
              return canPlaceTile(
                resolved,
                excludeIdx,
                scModal.tilePage,
                shiftedCol,
                shiftedRow,
                w,
                h,
                dims.cols,
                dims.rows,
              );
            };

            const selectedWouldReflow = !spanFitsWithoutReflow(selectedCs, selectedRs);
            const matrixCells: Array<{ w: number; h: number }> = [];
            for (let h = 1; h <= dims.rows; h += 1) {
              for (let w = 1; w <= dims.cols; w += 1) {
                matrixCells.push({ w, h });
              }
            }
            const pageOptions = pinnedPageOptions;

            return html`<div class="shortcut-tile-layout">
              <span class="field-label">${store.t("dialogs.sc_tile_layout_label")}</span>
              <div class="shortcut-tile-layout-row">
                <div class="stacked-field shortcut-span-field">
                  <div class="shortcut-span-header">
                    <span id="shortcut-tile-size-label" class="field-label">
                      ${store.t("dialogs.sc_tile_size_label")}
                    </span>
                    <span id="shortcut-tile-size-badge" class="chip">
                      ${store.t("dialogs.sc_tile_size_badge", {
                        cols: selectedCs,
                        rows: selectedRs,
                      })}
                    </span>
                  </div>
                  <div
                    id="shortcut-span-matrix"
                    role="group"
                    aria-label=${store.t("dialogs.sc_tile_size_aria", {
                      cols: dims.cols,
                      rows: dims.rows,
                    })}
                    style="--grid-cols: ${dims.cols}; --grid-rows: ${dims.rows};"
                    @mouseleave=${(ev: Event) => {
                      updateSpanMatrixPreviewDom(
                        ev.currentTarget as HTMLElement,
                        selectedCs,
                        selectedRs,
                        false,
                        store.t("dialogs.sc_tile_size_badge", {
                          cols: selectedCs,
                          rows: selectedRs,
                        }),
                      );
                    }}
                    class="span-matrix"
                  >
                    ${matrixCells.map(({ w, h }) => {
                      const inSelected = w <= selectedCs && h <= selectedRs;
                      const isCurrent = w === selectedCs && h === selectedRs;
                      const wouldReflow = !spanFitsWithoutReflow(w, h);
                      return html`<button
                        type="button"
                        data-span-w=${String(w)}
                        data-span-h=${String(h)}
                        aria-label=${store.t("dialogs.sc_tile_size_cell_aria", {
                          cols: w,
                          rows: h,
                        })}
                        aria-pressed=${isCurrent ? "true" : "false"}
                        @mouseenter=${(ev: Event) => {
                          const matrixEl = (ev.currentTarget as HTMLElement).closest(
                            "#shortcut-span-matrix",
                          ) as HTMLElement | null;
                          updateSpanMatrixPreviewDom(
                            matrixEl,
                            w,
                            h,
                            true,
                            store.t("dialogs.sc_tile_size_badge", { cols: w, rows: h }),
                          );
                        }}
                        @focus=${(ev: Event) => {
                          const matrixEl = (ev.currentTarget as HTMLElement).closest(
                            "#shortcut-span-matrix",
                          ) as HTMLElement | null;
                          updateSpanMatrixPreviewDom(
                            matrixEl,
                            w,
                            h,
                            true,
                            store.t("dialogs.sc_tile_size_badge", { cols: w, rows: h }),
                          );
                        }}
                        @blur=${(ev: Event) => {
                          const matrixEl = (ev.currentTarget as HTMLElement).closest(
                            "#shortcut-span-matrix",
                          ) as HTMLElement | null;
                          updateSpanMatrixPreviewDom(
                            matrixEl,
                            selectedCs,
                            selectedRs,
                            false,
                            store.t("dialogs.sc_tile_size_badge", {
                              cols: selectedCs,
                              rows: selectedRs,
                            }),
                          );
                        }}
                        @click=${() => {
                          store.shortcutModal = {
                            ...store.shortcutModal,
                            tileColSpan: w,
                            tileRowSpan: h,
                          };
                          store.host.requestUpdate();
                        }}
                        class="span-matrix-cell${inSelected ? " selected" : ""}${wouldReflow ? " would-reflow" : ""}"
                      ></button>`;
                    })}
                  </div>
                  ${selectedWouldReflow
                    ? html`<p class="row-description">
                        ${store.t("dialogs.sc_span_reflow_hint")}
                      </p>`
                    : nothing}
                </div>

                <div class="stacked-field shortcut-page-field">
                  <label for="shortcut-page-select">${store.t("dialogs.sc_page_label")}</label>
                  <select
                    id="shortcut-page-select"
                    .value=${live(String(scModal.tilePage))}
                    @change=${(ev: Event) => {
                      const raw = (ev.currentTarget as HTMLSelectElement).value;
                      if (raw === "__new__") {
                        const newIdx = totalPages;
                        store.pinnedExtraPages = Math.max(
                          store.pinnedExtraPages,
                          newIdx - basePages + 1,
                        );
                        store.shortcutModal = {
                          ...store.shortcutModal,
                          tilePage: newIdx,
                          tileCol: null,
                          tileRow: null,
                        };
                      } else {
                        const nextPage = Math.max(0, Math.min(totalPages - 1, Number(raw) || 0));
                        const movedPage = nextPage !== scModal.tilePage;
                        store.shortcutModal = {
                          ...store.shortcutModal,
                          tilePage: nextPage,
                          tileCol: movedPage ? null : scModal.tileCol,
                          tileRow: movedPage ? null : scModal.tileRow,
                        };
                      }
                      store.host.requestUpdate();
                    }}
                  >
                    ${pageOptions.map((pIdx) => {
                      const customTitle = pageTitles[String(pIdx)];
                      const optLabel = customTitle
                        ? store.t("dialogs.sc_page_titled_option", {
                            page: pIdx + 1,
                            title: customTitle,
                          })
                        : store.t("dialogs.pinned_page_slot", { page: pIdx + 1 });
                      return html`<option
                        value=${String(pIdx)}
                        .selected=${live(pIdx === scModal.tilePage)}
                      >
                        ${optLabel}
                      </option>`;
                    })}
                    ${totalPages < MAX_PINNED_GRID_PAGES
                      ? html`<option value="__new__" .selected=${live(false)}>
                          ${store.t("dialogs.sc_page_new_option")}
                        </option>`
                      : nothing}
                  </select>
                </div>
              </div>
            </div>`;
          })()
        : nothing}

      <div class="dialog-actions ${!scIsDock && scModal.editIndex !== null ? "with-secondary" : ""}">
        ${!scIsDock && scModal.editIndex !== null
          ? html`<button
              type="button"
              id="shortcut-duplicate-btn"
              ?disabled=${pinnedItemsList.length >= MAX_PINNED_ITEMS}
              @click=${() => {
                const editIdx = scModal.editIndex;
                if (editIdx === null) return;
                const itemTitle = scModal.label.trim() || autoDefaultLabel;
                close();
                store.entity.duplicatePinnedTile(editIdx);
                store.announcePolite(
                  store.t("dialogs.pinned_duplicated_status", { item: itemTitle }),
                );
              }}
              class="btn btn-secondary"
            >
              ${store.t("action.duplicate")}
            </button>`
          : nothing}
        <div class="dialog-actions-end">
          <button type="button" @click=${close} class="btn btn-secondary">
            ${store.t("action.cancel")}
          </button>
          <button
            type="button"
            id="shortcut-save-btn"
            ?disabled=${!store.can("devices.write")}
            @click=${() => {
              if (
                !store.shortcutModal.icon.trim() &&
                store.shortcutModal.iconSearch.trim() &&
                !isKnownMdiIcon(normalizeMdiIconSlug(store.shortcutModal.iconSearch))
              ) {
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
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}
