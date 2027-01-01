/**
 * Sites Console View (`sites_overview`, `v2.0` Multi-Site `[ Devices | Sites | System ]` architecture).
 *
 * Lists all accessible Sites in `session.sites`, shows device counts and active/default status,
 * and allows 1-click site switching into `/latter/sites/<site_id>/devices` (or `/latter/devices` on `primary`).
 */

import { renderCard } from "../components/controls/rows.js";
import { html, nothing, type TemplateResult } from "../lib/lit.js";
import { buildSiteScopedPath } from "../state/routing.js";
import type { StudioStore } from "../state/store.js";
import type { StudioSiteInfo } from "../types.js";
import { fmtNumber } from "../utils/format.js";

export function renderSitesListView(store: StudioStore): TemplateResult {
  const rawSites = store.state?.session?.sites || [];
  const activeSiteId = store.scopeContext.site_id;
  const sites: StudioSiteInfo[] =
    rawSites.length > 0
      ? rawSites
      : [{ id: activeSiteId || "primary", name: "Primary", is_default: true }];
  const activeDevCount = (store.state?.system_devices || []).length;

  const openSite = (ev: MouseEvent, siteId: string): void => {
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
    store.setSiteScope(siteId, true);
  };

  return html`<section id="view-sites_overview" class="view-section">
    ${renderCard({
      id: "card-sites-console",
      title: store.t("view.sites_overview"),
      subtitle: store.t("sites.subtitle"),
      body: html`<div class="table-wrap" tabindex="0">
        <table class="data-table">
          <thead>
            <tr>
              <th scope="col" class="col-name">
                <span class="sort-btn">${store.t("sites.col_site")}</span>
              </th>
              <th scope="col">
                <span class="sort-btn">${store.t("sites.col_id")}</span>
              </th>
              <th scope="col">
                <span class="sort-btn">${store.t("sites.col_devices")}</span>
              </th>
              <th scope="col">
                <span class="sort-btn">${store.t("sites.col_status")}</span>
              </th>
              <th scope="col" class="col-open">
                <span class="sr-only">${store.t("sites.switch_action")}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            ${sites.map((site) => {
              const isActive = site.id === activeSiteId;
              const href = buildSiteScopedPath(site.id, "/devices");
              const count =
                typeof site.device_count === "number"
                  ? fmtNumber(site.device_count, store.hass, 0)
                  : isActive
                    ? fmtNumber(activeDevCount, store.hass, 0)
                    : "—";
              return html`<tr
                data-site-id=${site.id}
                @click=${(ev: MouseEvent) => {
                  const target = ev.target as HTMLElement | null;
                  if (target?.closest("a, button")) return;
                  store.setSiteScope(site.id, true);
                }}
              >
                <th scope="row" class="col-name">
                  <a href=${href} @click=${(ev: MouseEvent) => openSite(ev, site.id)}>
                    ${site.name || site.id}
                  </a>
                </th>
                <td><code>${site.id}</code></td>
                <td>${count}</td>
                <td>
                  ${isActive
                    ? html`<span class="chip chip-primary">${store.t("sites.active_badge")}</span>`
                    : nothing}
                  ${site.is_default
                    ? html`<span class="chip">${store.t("sites.default_badge")}</span>`
                    : nothing}
                </td>
                <td class="col-open">
                  <button
                    type="button"
                    @click=${() => store.setSiteScope(site.id, true)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${store.t("sites.switch_action")}
                  </button>
                </td>
              </tr>`;
            })}
          </tbody>
        </table>
      </div>`,
    })}
  </section>`;
}
