/**
 * `<latter-studio>` Custom Element — Modular TypeScript + Stock `lit` Shell (`D-023`, `D-061`, `D-062`, `D-078`, `D-111`).
 *
 * - Zero `window.*` property bindings; state is owned per element by `StudioStore`.
 * - Multi-Site `[ Devices | Sites | System ]` scope console & `/latter/sites/<site_id>/...` links.
 * - Lean `EAGER_STUDIO_STYLES` initial CSS; heavy view/dialog styles adopt lazily on first open.
 * - Unified `<latter-dialog>` owns top-layer modal `showModal()`/`close()` and focus return.
 */

import { renderConfirmDialog } from "./components/controls/confirm-dialog.js";
import { renderStudioDialogs } from "./components/dialogs.js";
import { DEVICE_VIEW_SLUGS, SYSTEM_VIEW_SLUGS } from "./constants.js";
import type { StudioTranslationKey } from "./i18n/index.js";
import {
  html,
  LitElement,
  live,
  nothing,
  type PropertyValues,
  type TemplateResult,
} from "./lib/lit.js";
import { CoreStudioStore } from "./state/core-store.js";
import { buildSiteScopedPath } from "./state/routing.js";
import type { StudioStore } from "./state/store.js";
import { EAGER_STUDIO_STYLES } from "./styles/eager-styles.js";
import type { DeviceViewId, HassRoute, HomeAssistant, SystemViewId } from "./types.js";
import { renderActiveView } from "./views/index.js";

const SYSTEM_NAV_ITEMS: ReadonlyArray<{
  viewId: SystemViewId;
  labelKey: StudioTranslationKey;
}> = [
  { viewId: "system_overview", labelKey: "view.system_overview" },
  { viewId: "shared_entities", labelKey: "view.shared_entities" },
  { viewId: "photos", labelKey: "view.photos" },
  { viewId: "remotes", labelKey: "view.remotes" },
  { viewId: "system_sync", labelKey: "view.system_sync" },
  { viewId: "area_tracking", labelKey: "view.area_tracking" },
  { viewId: "system_tools", labelKey: "view.system_tools" },
];

const DEVICE_NAV_ITEMS: ReadonlyArray<{
  viewId: Exclude<DeviceViewId, "select_device_prompt" | "discovered_devices">;
  labelKey: StudioTranslationKey;
  id?: string;
}> = [
  { viewId: "dashboard", labelKey: "view.dashboard" },
  { viewId: "display", labelKey: "view.display", id: "nav-btn-display" },
  { viewId: "interface", labelKey: "view.interface", id: "nav-btn-interface" },
  { viewId: "audio_voice", labelKey: "view.audio_voice", id: "nav-btn-audio_voice" },
  { viewId: "power", labelKey: "view.power", id: "nav-btn-power" },
  { viewId: "presence", labelKey: "view.presence" },
  { viewId: "system", labelKey: "view.device_system" },
];

export class LatterStudio extends LitElement {
  static override styles = EAGER_STUDIO_STYLES;

  readonly store: StudioStore;

  private _narrow = false;
  private _dark: boolean | null = null;
  private _showMenu: boolean | null = null;
  private _route: HassRoute | null = null;
  private _panel: Record<string, unknown> | null = null;
  private _routeInitialized = false;
  private _lastRouteHeadingKey = "";
  private _lastLocaleSig = "";
  private _lastToastSeq = 0;

  constructor() {
    super();
    this.store = new CoreStudioStore(this) as StudioStore;
    this.addController(this.store);
  }

  override requestUpdate(
    name?: PropertyKey,
    oldValue?: unknown,
    options?: unknown,
  ): void {
    super.requestUpdate(name, oldValue, options as never);
    if (name === undefined && this.store?.hasSubscribers) {
      this.store.notifySubscribers();
    }
  }

  private _upgradeProperty(prop: "hass" | "narrow" | "route" | "panel"): void {
    if (Object.prototype.hasOwnProperty.call(this, prop)) {
      const value = this[prop];
      delete (this as unknown as Record<string, unknown>)[prop];
      (this as unknown as Record<string, unknown>)[prop] = value;
    }
  }

  override connectedCallback(): void {
    this._upgradeProperty("hass");
    this._upgradeProperty("narrow");
    this._upgradeProperty("route");
    this._upgradeProperty("panel");
    if (!this._routeInitialized) {
      this._routeInitialized = true;
      this._applyRoute({ subscribe: false });
    } else if (
      typeof globalThis.location?.pathname === "string" &&
      globalThis.location.pathname.startsWith("/latter")
    ) {
      this._applyRoute({ subscribe: false });
    }
    super.connectedCallback();
  }

  override disconnectedCallback(): void {
    this._lastToastSeq = 0;
    super.disconnectedCallback();
  }

  private _syncShowMenu(h: HomeAssistant | null): void {
    const show = this._narrow || h?.dockedSidebar === "always_hidden";
    if (this._showMenu !== show) {
      this._showMenu = show;
      this.toggleAttribute("show-menu", show);
    }
  }

  set hass(h: HomeAssistant | null) {
    const dark = Boolean(h?.themes?.darkMode);
    if (this._dark !== dark) {
      this._dark = dark;
      this.toggleAttribute("dark", dark);
    }
    this._syncShowMenu(h);
    const loc = h?.locale;
    const localeSig = `${loc?.language ?? h?.language ?? ""}|${loc?.time_format ?? ""}|${loc?.number_format ?? ""}|${loc?.date_format ?? ""}|${loc?.first_weekday ?? ""}|${loc?.time_zone ?? ""}|${h?.config?.time_zone ?? ""}|${h?.config?.unit_system?.length ?? ""}`;
    const localeChanged = Boolean(this._lastLocaleSig && this._lastLocaleSig !== localeSig);
    this._lastLocaleSig = localeSig;
    this.store.setHass(h);
    if (localeChanged) {
      this.requestUpdate();
    }
  }

  get hass(): HomeAssistant | null {
    return this.store.hass;
  }

  set narrow(n: boolean) {
    const next = Boolean(n);
    if (this._narrow === next) return;
    this._narrow = next;
    this.toggleAttribute("narrow", next);
    this._syncShowMenu(this.store.hass);
  }

  get narrow(): boolean {
    return this._narrow;
  }

  set panel(p: Record<string, unknown> | null) {
    this._panel = p;
  }

  get panel(): Record<string, unknown> | null {
    return this._panel;
  }

  set route(r: HassRoute | null) {
    const prevPath = this._route?.path ?? null;
    this._route = r;
    if (this._routeInitialized && r && r.path !== prevPath) {
      this._applyRoute();
    }
  }

  get route(): HassRoute | null {
    return this._route;
  }

  private _applyRoute(options?: { subscribe?: boolean }): void {
    this.store.applyRoute(this._route, options);
  }

  private _href(subpath: string): string {
    return buildSiteScopedPath(this.store.activeSiteId, subpath);
  }

  private _onNavLinkClick(ev: MouseEvent, navigate: () => void): void {
    if (
      ev.defaultPrevented ||
      ev.button !== 0 ||
      ev.metaKey ||
      ev.ctrlKey ||
      ev.shiftKey ||
      ev.altKey
    ) {
      return;
    }
    ev.preventDefault();
    navigate();
  }

  private _onRootKeyDown(ev: KeyboardEvent): void {
    if (ev.ctrlKey || ev.metaKey || ev.altKey || ev.key === "Escape" || ev.key === "Tab") {
      return;
    }
    const path = typeof ev.composedPath === "function" ? ev.composedPath() : [];
    const inner = (path[0] ?? ev.target) as Element | null;
    if (!inner || typeof inner.tagName !== "string") return;
    const tag = inner.tagName.toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
      ev.stopPropagation();
    }
  }

  private _onMainFocusOut(ev: FocusEvent): void {
    const path = typeof ev.composedPath === "function" ? ev.composedPath() : [];
    const target = (path[0] ?? ev.target) as Element | null;
    if (!target || typeof target.tagName !== "string") return;
    if (target.getAttribute("role") === "combobox") return;
    const tag = target.tagName.toUpperCase();
    if (tag === "TEXTAREA") {
      void this.store.saves.flushAllPendingSettings();
      return;
    }
    if (tag === "INPUT") {
      const type = String((target as HTMLInputElement).type || "text").toLowerCase();
      if (
        type === "text" ||
        type === "number" ||
        type === "search" ||
        type === "password" ||
        type === "tel" ||
        type === "url" ||
        type === "email"
      ) {
        void this.store.saves.flushAllPendingSettings();
      }
    }
  }

  protected override updated(_changedProperties: PropertyValues): void {
    const root = this.renderRoot as ShadowRoot;
    const toastEl = root.getElementById("studio-toast") as HTMLElement | null;
    const toastSeqChanged = this.store.toastSeq !== this._lastToastSeq;
    this._lastToastSeq = this.store.toastSeq;
    if (toastEl && typeof toastEl.showPopover === "function") {
      try {
        if (toastSeqChanged && toastEl.matches(":popover-open") && typeof toastEl.hidePopover === "function") {
          toastEl.hidePopover();
        }
        if (!toastEl.matches(":popover-open")) {
          toastEl.showPopover();
        }
      } catch {
        // Ignore if toast element is not currently connected to the top layer.
      }
    }

    const titleText = this.store.pageSubtitle
      ? `${this.store.pageTitle} — ${this.store.pageSubtitle}`
      : this.store.pageTitle;
    const nextDocTitle = titleText ? `${titleText} — Latter Studio` : "Latter Studio";
    if (document.title !== nextDocTitle) {
      document.title = nextDocTitle;
    }

    const routeKey = `${this.store.activeSiteId}|${this.store.currentScope}|${this.store.currentViewId}|${this.store.activeSubentryId}`;
    if (this._lastRouteHeadingKey && this._lastRouteHeadingKey !== routeKey) {
      this.store.recordPoliteAnnouncementSilent(titleText);
      const activeEl = root.activeElement as HTMLElement | null;
      const docActive = document.activeElement;
      const shouldFocusHeading =
        Boolean(
          activeEl &&
            (activeEl.classList?.contains("nav-btn") ||
              activeEl.classList?.contains("nav-back-btn") ||
              activeEl.classList?.contains("scope-tab")),
        ) ||
        (!activeEl && (!docActive || docActive === document.body || docActive === this));
      if (shouldFocusHeading && !this.store.hasOpenModal) {
        const headingEl = root.getElementById("unified-page-title") as HTMLElement | null;
        headingEl?.focus?.({ preventScroll: true });
      }
    }
    this._lastRouteHeadingKey = routeKey;

    if (!this.store.hasOpenModal) {
      const politeEl = root.getElementById("studio-live-polite");
      if (politeEl && politeEl.textContent !== this.store.politeAnnouncement) {
        politeEl.textContent = this.store.politeAnnouncement;
      }
    }
  }

  private _renderDeviceNav(): TemplateResult {
    const subId = this.store.activeSubentryId;
    const encodedSub = encodeURIComponent(subId);
    const devTitle = this.store.pageSubtitle || this.store.t("common.unknown");
    const systemDevices = this.store.state?.system_devices || [];
    const items = DEVICE_NAV_ITEMS.filter((item) => this.store.deviceHasView(item.viewId));

    return html`<nav
      id="nav-scope-device"
      aria-label=${this.store.t("nav.device_pages_label")}
      class="nav-list"
    >
      <div class="nav-device-context">
        <a
          href=${this._href("/devices")}
          aria-label=${this.store.t("nav.back_managed")}
          title=${this.store.t("nav.back_managed")}
          @click=${(ev: MouseEvent) =>
            this._onNavLinkClick(ev, () => this.store.openDevicesLanding())}
          class="nav-back-btn"
        >
          <ha-icon icon="mdi:arrow-left" aria-hidden="true" class="nav-back-icon"></ha-icon>
        </a>
        ${systemDevices.length > 1
          ? html`<select
              id="nav-device-switcher"
              class="nav-device-switcher"
              aria-label=${this.store.t("nav.switch_device_aria")}
              .value=${live(subId)}
              @change=${(ev: Event) => {
                const val = (ev.currentTarget as HTMLSelectElement).value;
                if (val && val !== this.store.activeSubentryId) {
                  void this.store.switchToSiblingDevice(val);
                }
              }}
            >
              ${systemDevices.map(
                (d) => html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === subId)}>
                  ${d.title || d.device_slug || d.subentry_id}
                </option>`,
              )}
            </select>`
          : html`<div id="nav-selected-device-label" class="nav-device-title">${devTitle}</div>`}
      </div>
      ${items.map((item) => {
        const active = this.store.currentViewId === item.viewId;
        const slug = DEVICE_VIEW_SLUGS[item.viewId];
        return html`<a
          href=${this._href(`/devices/${encodedSub}/${slug}`)}
          id=${item.id || nothing}
          data-view=${item.viewId}
          aria-current=${active ? "page" : nothing}
          @click=${(ev: MouseEvent) =>
            this._onNavLinkClick(ev, () => this.store.switchView(item.viewId))}
          class="nav-btn ${active ? "active" : ""}"
        >
          <span>${this.store.t(item.labelKey)}</span>
        </a>`;
      })}
    </nav>`;
  }

  private _renderSidebar(): TemplateResult {
    const isDeviceScope = this.store.currentScope === "device";
    const isSitesScope = this.store.currentScope === "sites";
    const isSystemScope = this.store.currentScope === "system";
    const sessionSites = this.store.state?.session?.sites || [];
    const showSitesTab = sessionSites.length > 1 || isSitesScope;
    const deviceCount = (this.store.state?.system_devices || []).length;
    const discoveredLatterCount = (this.store.state?.discovered_latter_devices || []).length;
    const isDeviceListScope =
      !this.store.deviceSelected ||
      this.store.currentViewId === "select_device_prompt" ||
      this.store.currentViewId === "discovered_devices";
    const managedActive =
      isDeviceScope && isDeviceListScope && this.store.currentViewId !== "discovered_devices";
    const discoveredActive = isDeviceScope && this.store.currentViewId === "discovered_devices";

    return html`<aside class="sidebar">
      <nav aria-label=${this.store.t("nav.scope_label")} class="scope-tabs">
        <a
          id="tab-scope-device"
          href=${this._href("/devices")}
          aria-current=${isDeviceScope ? "page" : nothing}
          @click=${(ev: MouseEvent) =>
            this._onNavLinkClick(ev, () => this.store.openDevicesLanding())}
          class="scope-tab ${isDeviceScope ? "active" : ""}"
        >
          ${this.store.t("nav.devices")}
        </a>
        ${showSitesTab
          ? html`<a
              id="tab-scope-sites"
              href="/latter/sites"
              aria-current=${isSitesScope ? "page" : nothing}
              @click=${(ev: MouseEvent) =>
                this._onNavLinkClick(ev, () => this.store.setScope("sites"))}
              class="scope-tab ${isSitesScope ? "active" : ""}"
            >
              ${this.store.t("nav.sites")}
            </a>`
          : nothing}
        <a
          id="tab-scope-system"
          href=${this._href("/system/overview")}
          aria-current=${isSystemScope ? "page" : nothing}
          @click=${(ev: MouseEvent) =>
            this._onNavLinkClick(ev, () => this.store.setScope("system"))}
          class="scope-tab ${isSystemScope ? "active" : ""}"
        >
          ${this.store.t("nav.system")}
        </a>
      </nav>

      ${isSitesScope
        ? html`<nav
            id="nav-scope-sites"
            aria-label=${this.store.t("nav.sites_pages_label")}
            class="nav-list"
          >
            <a
              href="/latter/sites"
              data-view="sites_overview"
              aria-current="page"
              @click=${(ev: MouseEvent) =>
                this._onNavLinkClick(ev, () => this.store.setScope("sites"))}
              class="nav-btn active"
            >
              <span>${this.store.t("view.sites_overview")}</span>
              <span class="nav-badge">${String(sessionSites.length || 1)}</span>
            </a>
          </nav>`
        : isSystemScope
          ? html`<nav
              id="nav-scope-system"
              aria-label=${this.store.t("nav.system_pages_label")}
              class="nav-list"
            >
              ${SYSTEM_NAV_ITEMS.map((item) => {
                const active = this.store.currentViewId === item.viewId;
                const slug = SYSTEM_VIEW_SLUGS[item.viewId];
                return html`<a
                  href=${this._href(`/system/${slug}`)}
                  data-view=${item.viewId}
                  aria-current=${active ? "page" : nothing}
                  @click=${(ev: MouseEvent) =>
                    this._onNavLinkClick(ev, () => this.store.switchView(item.viewId))}
                  class="nav-btn ${active ? "active" : ""}"
                >
                  <span>${this.store.t(item.labelKey)}</span>
                </a>`;
              })}
            </nav>`
          : !isDeviceListScope
            ? this._renderDeviceNav()
            : html`<nav
                id="nav-scope-devices-list"
                aria-label=${this.store.t("nav.devices_list_label")}
                class="nav-list"
              >
                <a
                  href=${this._href("/devices")}
                  data-view="select_device_prompt"
                  aria-current=${managedActive ? "page" : nothing}
                  @click=${(ev: MouseEvent) =>
                    this._onNavLinkClick(ev, () => this.store.openDevicesLanding())}
                  class="nav-btn ${managedActive ? "active" : ""}"
                >
                  <span>${this.store.t("nav.managed")}</span>
                  <span id="nav-system-count" class="nav-badge">
                    ${this.store.state ? String(deviceCount) : this.store.t("common.unknown")}
                  </span>
                </a>
                <a
                  href=${this._href("/devices/discovered")}
                  data-view="discovered_devices"
                  aria-current=${discoveredActive ? "page" : nothing}
                  @click=${(ev: MouseEvent) =>
                    this._onNavLinkClick(ev, () => this.store.openDiscoveredDevices())}
                  class="nav-btn ${discoveredActive ? "active" : ""}"
                >
                  <span>${this.store.t("nav.discovered")}</span>
                  ${discoveredLatterCount > 0
                    ? html`<span id="nav-discovered-count" class="nav-badge">
                        ${String(discoveredLatterCount)}
                      </span>`
                    : nothing}
                </a>
              </nav>`}
    </aside>`;
  }

  protected override render(): TemplateResult {
    const data = this.store.state;
    const isAccessRestricted = this.store.accessRestricted;
    const isInitialLoading =
      !isAccessRestricted &&
      this.store.loading &&
      !data &&
      !this.store.loadError &&
      !this.store.studioRevMismatch;
    const isDevicePendingPayload =
      !isInitialLoading &&
      this.store.currentScope === "device" &&
      this.store.deviceSelected &&
      this.store.deviceLoading;
    const isDevicePayloadMismatched =
      this.store.currentScope === "device" &&
      this.store.deviceSelected &&
      this.store.currentViewId !== "select_device_prompt" &&
      this.store.currentViewId !== "discovered_devices" &&
      data?.subentry_id !== this.store.activeSubentryId;
    const curDevEntry = (data?.system_devices || []).find(
      (d) => d.subentry_id === this.store.activeSubentryId,
    );
    const showHeaderUpdate =
      this.store.can("devices.operate") &&
      this.store.currentScope === "device" &&
      this.store.deviceSelected &&
      !this.store.deviceLoading &&
      !isDevicePayloadMismatched &&
      this.store.currentViewId !== "select_device_prompt" &&
      this.store.currentViewId !== "discovered_devices" &&
      curDevEntry?.is_online !== false &&
      Boolean(data?.live?.fw_update_available && data?.live?.fw_update_entity);
    const sessionSites = data?.session?.sites || [];
    const isReadOnlySession =
      Boolean(data?.session) &&
      !this.store.can("system.write") &&
      !this.store.can("devices.write");

    const subtitle = this.store.pageSubtitle;
    const cm = this.store.confirmModal;
    const modalOpen = this.store.hasOpenModal;

    return html`<div
      id="studio-root"
      @keydown=${(ev: KeyboardEvent) => this._onRootKeyDown(ev)}
      class="studio-root ${isInitialLoading ? "is-loading" : ""}"
    >
      <a
        href="#main-content"
        ?inert=${modalOpen}
        class="skip-link"
        @click=${(ev: Event) => {
          ev.preventDefault();
          const root = this.renderRoot as ShadowRoot;
          (root.getElementById("unified-page-title") ?? root.getElementById("main-content"))?.focus();
        }}
      >
        ${this.store.t("shell.skip_to_main")}
      </a>
      <div
        id="studio-live-polite"
        role="status"
        aria-live="polite"
        aria-atomic="true"
        class="sr-only"
      ></div>
      <div
        id="studio-live-assertive"
        role="alert"
        aria-live="assertive"
        aria-atomic="true"
        class="sr-only"
      >
        ${this.store.assertiveAnnouncement}
      </div>

      ${this.store.studioRevMismatch
        ? html`<div role="status" class="studio-rev-banner">
            <span>${this.store.t("shell.rev_updated_banner")}</span>
            <button
              type="button"
              @click=${() => this.store.reloadPage()}
              class="btn btn-primary btn-compact"
            >
              ${this.store.t("shell.reload_page")}
            </button>
          </div>`
        : nothing}

      <header ?inert=${modalOpen} class="latter-top-titlebar">
        <div class="titlebar-brand">
          <button
            type="button"
            aria-label=${this.store.t("shell.toggle_ha_sidebar")}
            @click=${() => this.store.toggleParentHaSidebar()}
            class="btn-icon ha-menu-btn"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M3 6h18v2H3V6m0 5h18v2H3v-2m0 5h18v2H3v-2Z" />
            </svg>
          </button>
          <span class="titlebar-title">${this.store.t("shell.title")}</span>
        </div>
        <div class="titlebar-actions">
          ${sessionSites.length > 1
            ? html`<select
                id="hdr-site-select"
                aria-label=${this.store.t("shell.site_selector")}
                .value=${live(this.store.scopeContext.site_id)}
                @change=${(ev: Event) =>
                  this.store.setSiteScope((ev.currentTarget as HTMLSelectElement).value)}
              >
                ${sessionSites.map(
                  (site) => html`<option
                    value=${site.id}
                    .selected=${live(site.id === this.store.scopeContext.site_id)}
                  >
                    ${site.name}
                  </option>`,
                )}
              </select>`
            : nothing}
          ${showHeaderUpdate
            ? html`<button
                type="button"
                id="hdr-update-pill"
                @click=${() => void this.store.entity.triggerHeaderFirmwareUpdate()}
                class="btn btn-secondary btn-compact"
              >
                ${this.store.t("shell.install_update")}
              </button>`
            : nothing}
        </div>
      </header>

      ${isReadOnlySession && !isAccessRestricted
        ? html`<div id="studio-readonly-banner" role="status" class="alert alert-info">
            ${this.store.t("session.read_only_hint")}
          </div>`
        : nothing}

      ${isAccessRestricted
        ? html`<main id="main-content" tabindex="-1" class="main-area">
            <div class="content-wrap">
              <section id="studio-access-restricted" class="card">
                <div class="card-header">
                  <div class="card-heading">
                    <h1 id="unified-page-title" tabindex="-1" class="card-title">
                      ${this.store.t("shell.access_restricted_title")}
                    </h1>
                    <p class="card-subtitle">${this.store.t("shell.access_restricted_subtitle")}</p>
                  </div>
                </div>
                <div class="card-content stack">
                  <p>${this.store.t("shell.access_restricted_body")}</p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      id="btn-retry-studio-access"
                      @click=${() => void this.store.refreshState()}
                      class="btn btn-secondary"
                    >
                      ${this.store.t("shell.check_access_again")}
                    </button>
                  </div>
                </div>
              </section>
            </div>
          </main>`
        : html`<div ?inert=${modalOpen} class="app-shell">
        ${this._renderSidebar()}

        <main
          id="main-content"
          tabindex="-1"
          aria-busy=${isInitialLoading ||
          isDevicePendingPayload ||
          (isDevicePayloadMismatched && !this.store.loadError)
            ? "true"
            : nothing}
          class="main-area"
          @focusin=${(ev: FocusEvent) => this.store.onMainFocusIn(ev)}
          @focusout=${(ev: FocusEvent) => this._onMainFocusOut(ev)}
        >
          <div class="content-wrap">
            <h1 id="unified-page-title" tabindex="-1" class="page-title">
              <span>${this.store.pageTitle}</span>
              ${subtitle ? html`<span class="page-subtitle">${subtitle}</span>` : nothing}
            </h1>

            ${isInitialLoading
              ? html`<div id="studio-loading" class="loading-state">
                  ${this.store.t("shell.loading")}
                </div>`
              : nothing}

            ${(!data || isDevicePayloadMismatched) && this.store.loadError
              ? html`<div id="studio-load-error" role="alert" class="alert alert-error">
                  <span id="studio-load-error-text">${this.store.loadError}</span>
                  <button
                    type="button"
                    @click=${() => void this.store.refreshState()}
                    class="btn btn-secondary btn-compact"
                  >
                    ${this.store.t("shell.retry")}
                  </button>
                </div>`
              : nothing}

            ${isDevicePendingPayload || (isDevicePayloadMismatched && !this.store.loadError)
              ? html`<div id="studio-device-loading" class="loading-state">
                  ${this.store.t("shell.loading_device")}
                </div>`
              : data && !isDevicePayloadMismatched
                ? renderActiveView(this.store)
                : nothing}
          </div>
        </main>
      </div>`}

      ${renderStudioDialogs(this.store)}
      ${renderConfirmDialog({
        id: "latter-confirm-modal",
        open: cm.open,
        title: cm.title,
        consequence: cm.consequence,
        blastRadiusCount: cm.blastRadiusCount,
        blastRadiusLabel: cm.blastRadiusLabel || undefined,
        confirmLabel: cm.confirmLabel || this.store.t("action.confirm"),
        cancelLabel: cm.cancelLabel || this.store.t("action.cancel"),
        danger: cm.danger,
        busy: cm.busy,
        errorMessage: this.store.modalError || undefined,
        politeText: this.store.politeAnnouncement,
        assertiveText: this.store.assertiveAnnouncement,
        confirmButtonId: "btn-confirm-modal-accept",
        onConfirm: () => void this.store.runConfirmedAction(),
        onCancel: () => this.store.closeConfirm(),
        onDownloadBackupFirst: cm.onDownloadBackupFirst
          ? () => void cm.onDownloadBackupFirst?.()
          : null,
        overlay: this.store.localeOverlay,
      })}

      ${this.store.toastMessage &&
      (!this.store.hasOpenModal || !this.store.toastIsError || this.store.toastBypassModal)
        ? html`<div
            id="studio-toast"
            popover="manual"
            @focusin=${() => this.store.pauseToastTimer()}
            @focusout=${() => this.store.resumeToastTimer()}
            class="toast ${this.store.toastIsError ? "error" : ""}"
          >
            <span>${this.store.toastMessage}</span>
            ${this.store.toastIsError
              ? html`<button
                  type="button"
                  aria-label=${this.store.t("shell.dismiss_toast")}
                  @click=${() => this.store.dismissToast()}
                  class="btn btn-text btn-compact"
                >
                  ${this.store.t("action.dismiss")}
                </button>`
              : nothing}
          </div>`
        : nothing}
    </div>`;
  }
}

if (!customElements.get("latter-studio")) {
  customElements.define("latter-studio", LatterStudio);
}
