/**
 * Discovered Devices View (`discovered_devices`, `D-041`, `D-066`).
 */

import { renderCard, renderSettingsRow } from "../components/controls.js";
import { renderExternalLinkHint } from "../components/controls/aria-helpers.js";
import { focusSafe, html, live, nothing, repeat, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import type { CatalogChoice, DiscoveredBleCandidate, DiscoveredLatterDevice } from "../types.js";
import { compareLocaleText, entityLabel, fmtNumber } from "../utils/format.js";

const WEB_INSTALLER_URL = "https://slampton.github.io/esphome-latter-core/";
const GETTING_STARTED_URL = "https://github.com/slampton/ha-latter/blob/main/docs/getting-started.md";

export const DISCOVERED_BLE_PAGE_SIZE = 30;
const DISCOVERED_BLE_SEARCH_DEBOUNCE_MS = 120;
const bleVisibleLimitByStore = new WeakMap<StudioStore, number>();

interface BleSearchDebounceEntry {
  timer: ReturnType<typeof setTimeout> | null;
  committedQuery: string;
}

const bleSearchDebounceByStore = new WeakMap<StudioStore, BleSearchDebounceEntry>();

function cancelDiscoveredBleSearchDebounce(store: StudioStore): void {
  const entry = bleSearchDebounceByStore.get(store);
  if (entry) {
    if (entry.timer !== null) clearTimeout(entry.timer);
    entry.timer = null;
    entry.committedQuery = store.discoveredBleSearch;
  }
  store.cancelTransientTimer("discovered_ble_search");
}

function scheduleDiscoveredBleSearchDebounce(store: StudioStore, rawQuery: string): void {
  let entry = bleSearchDebounceByStore.get(store);
  if (!entry) {
    entry = { timer: null, committedQuery: store.discoveredBleSearch };
    bleSearchDebounceByStore.set(store, entry);
  }
  store.discoveredBleSearch = rawQuery;
  bleVisibleLimitByStore.delete(store);
  store.cancelTransientTimer("discovered_ble_search");
  if (entry.timer !== null) clearTimeout(entry.timer);
  entry.timer = setTimeout(() => {
    entry.timer = null;
    entry.committedQuery = store.discoveredBleSearch;
    store.cancelTransientTimer("discovered_ble_search");
    if (store.host.isConnected !== false) store.host.requestUpdate();
  }, DISCOVERED_BLE_SEARCH_DEBOUNCE_MS);
  store.registerTransientTimer("discovered_ble_search", () => cancelDiscoveredBleSearchDebounce(store));
}

function candidateTitle(store: StudioStore, c: DiscoveredBleCandidate): string {
  return c.title || c.target_address || store.t("status.ble_tag");
}

export function discoveredBleCandidateKey(store: StudioStore, c: DiscoveredBleCandidate): string {
  return (c.target_address || candidateTitle(store, c)).toLowerCase();
}

export function discoveredLatterDeviceKey(d: DiscoveredLatterDevice): string {
  return d.esphome_device_id || d.node_name || d.title;
}

function compareBleCandidates(
  store: StudioStore,
  a: DiscoveredBleCandidate,
  b: DiscoveredBleCandidate,
  sortMode: "name" | "rssi" | "area",
): number {
  if (sortMode === "rssi") {
    const aHas = a.rssi !== null && a.rssi !== undefined;
    const bHas = b.rssi !== null && b.rssi !== undefined;
    if (aHas !== bHas) return aHas ? -1 : 1;
    if (aHas && bHas && a.rssi !== b.rssi) return Number(b.rssi) - Number(a.rssi);
  } else if (sortMode === "area") {
    const aArea = String(a.area_name || "").trim();
    const bArea = String(b.area_name || "").trim();
    if (Boolean(aArea) !== Boolean(bArea)) return aArea ? -1 : 1;
    if (aArea && bArea) {
      const areaCmp = compareLocaleText(aArea, bArea, store.hass);
      if (areaCmp !== 0) return areaCmp;
    }
  }
  return (
    compareLocaleText(candidateTitle(store, a), candidateTitle(store, b), store.hass) ||
    compareLocaleText(a.target_address || "", b.target_address || "", store.hass)
  );
}

function describeLatterMeta(store: StudioStore, d: DiscoveredLatterDevice): { title: string; meta: string } {
  const title = d.title || d.node_name || store.t("discovered.default_latter_title");
  const parts = [d.model_label || store.t("discovered.default_latter_model")];
  if (d.node_name) parts.push(store.t("discovered.meta_node", { node: d.node_name }));
  if (d.area_name) parts.push(store.t("discovered.meta_area", { area: d.area_name }));
  return { title, meta: parts.join(" • ") };
}

function renderPersonSelect(
  store: StudioStore,
  persons: readonly CatalogChoice[],
  title: string,
  curPerson: string,
  onPick: (val: string) => void,
): TemplateResult {
  return html`<select
    aria-label=${store.t("discovered.person_select_aria", { title })}
    .value=${live(curPerson)}
    @change=${(ev: Event) => onPick((ev.currentTarget as HTMLSelectElement).value || "")}
  >
    <option value="" .selected=${live(!curPerson)}>${store.t("common.no_person")}</option>
    ${persons.map((p) => html`<option value=${p.id} .selected=${live(curPerson === p.id)}>${store.t("discovered.person_prefix", { name: p.name })}</option>`)}
  </select>`;
}

export function renderDevicesDiscoveredView(store: StudioStore): TemplateResult {
  const data = store.state;
  const latterCandidates = data?.discovered_latter_devices || [];
  const ignoredLatter = data?.ignored_latter_devices || [];
  const isPaused = Boolean(store.discoveredBlePaused);
  const bleCandidates =
    isPaused && Array.isArray(store.discoveredBleFrozenSnapshot)
      ? store.discoveredBleFrozenSnapshot
      : data?.discovered_ble_devices || [];
  const groups = data?.device_groups || [];
  const persons = data?.catalog?.persons || [];
  const groupNameMap = new Map(
    groups.filter((g) => g?.id).map((g) => [g.id, g.name || entityLabel(g.id.replace(/_/g, " "))]),
  );

  const kindFilter = store.discoveredBleKindFilter || "all";
  const sortMode = store.discoveredBleSort || "name";
  const bleSearchEntry = bleSearchDebounceByStore.get(store);
  const rawBleSearch =
    bleSearchEntry && bleSearchEntry.timer !== null ? bleSearchEntry.committedQuery : store.discoveredBleSearch;
  if (bleSearchEntry && bleSearchEntry.timer === null) bleSearchEntry.committedQuery = store.discoveredBleSearch;
  const query = (rawBleSearch || "").trim().toLowerCase();

  const filteredBle = bleCandidates
    .filter((c) => {
      if (kindFilter === "tracker" && !c.is_tracker) return false;
      if (kindFilter === "named" && c.is_tracker) return false;
      return !query || [c.title, c.target_address, c.kind, c.area_name].filter(Boolean).join(" ").toLowerCase().includes(query);
    })
    .toSorted((a, b) => compareBleCandidates(store, a, b, sortMode));

  const visibleBleLimit = bleVisibleLimitByStore.get(store) ?? DISCOVERED_BLE_PAGE_SIZE;
  const visibleBle = filteredBle.slice(0, visibleBleLimit);
  const remainingBleCount = Math.max(0, filteredBle.length - visibleBle.length);
  const canWriteDev = store.can("devices.write");

  return html`<section id="view-discovered_devices">
    ${renderCard({
      id: "card-discovered-latter",
      handoffActive: store.isHandoffTarget("card-discovered-latter"),
      title: store.t("discovered.latter_devices"),
      headerActions: html`<button type="button" @click=${() => store.openHaPage("/config/integrations/integration/latter")} class="btn btn-secondary">${store.t("action.open_integration")}</button>`,
      contentClass: "stack",
      body: html`<div id="latter-adopt-table-box" class="settings-list">
          ${latterCandidates.length
            ? repeat(
                latterCandidates,
                (d) => discoveredLatterDeviceKey(d),
                (d) => {
                  const { title, meta } = describeLatterMeta(store, d);
                  const autoGroupLabel = d.default_group && d.default_group !== "custom"
                    ? store.t("discovered.auto_group_option", {
                        group: groupNameMap.get(d.default_group) || entityLabel(d.default_group.replace(/_/g, " ")),
                      })
                    : store.t("discovered.auto_group_pending");
                  const curGrp = store.discoveredLatterGroupDrafts.get(d.esphome_device_id) || "auto";
                  const curPerson = store.discoveredLatterPersonDrafts.get(d.esphome_device_id) || "";
                  const latterBusy =
                    store.isCommandPending(`adopt_latter:${d.esphome_device_id}`) ||
                    store.isCommandPending(`ignore_latter:${d.esphome_device_id}`);

                  return renderSettingsRow({
                    descId: `disc-latter-desc-${d.esphome_device_id}`,
                    label: title,
                    description: meta,
                    control: html`<select
                        aria-label=${store.t("discovered.group_select_aria", { title })}
                        .value=${live(curGrp)}
                        @change=${(ev: Event) => {
                          store.discoveredLatterGroupDrafts.set(d.esphome_device_id, (ev.currentTarget as HTMLSelectElement).value || "auto");
                          store.host.requestUpdate();
                        }}
                      >
                        <option value="auto" .selected=${live(curGrp === "auto")}>${store.t("discovered.group_prefix", { name: autoGroupLabel })}</option>
                        <option value="custom" .selected=${live(curGrp === "custom")}>${store.t("discovered.group_prefix", { name: store.t("common.custom") })}</option>
                        ${groups.map((g) => html`<option value=${g.id} .selected=${live(curGrp === g.id)}>${store.t("discovered.group_prefix", { name: g.name })}</option>`)}
                      </select>
                      ${renderPersonSelect(store, persons, title, curPerson, (val) => {
                        store.discoveredLatterPersonDrafts.set(d.esphome_device_id, val);
                        store.host.requestUpdate();
                      })}
                      <button
                        type="button"
                        ?disabled=${latterBusy || !canWriteDev}
                        aria-label=${store.t("discovered.adopt_aria", { title })}
                        @click=${() =>
                          void store.tools.adoptLatterDevice(
                            d.esphome_device_id,
                            title,
                            store.discoveredLatterGroupDrafts.get(d.esphome_device_id) || "auto",
                            store.discoveredLatterPersonDrafts.get(d.esphome_device_id) || "",
                          )}
                        class="btn btn-secondary btn-compact"
                      >
                        ${store.t("action.adopt")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${latterBusy || !canWriteDev}
                        aria-label=${store.t("discovered.ignore_aria", { title })}
                        @click=${() => void store.tools.ignoreDiscoveredDevice(d.esphome_device_id, title)}
                        class="btn btn-text btn-compact"
                      >
                        ${store.t("action.ignore")}
                      </button>`,
                  });
                },
              )
            : html`<div class="stack">
                <p class="empty-state">${store.t("discovered.empty_latter")}</p>
                <div class="input-action-row">
                  <a href=${WEB_INSTALLER_URL} target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-compact">
                    ${store.t("discovered.web_installer")}${renderExternalLinkHint(store.t("shell.opens_new_tab"))}
                  </a>
                  <a href=${GETTING_STARTED_URL} target="_blank" rel="noopener noreferrer" class="btn btn-text btn-compact">
                    ${store.t("discovered.getting_started")}${renderExternalLinkHint(store.t("shell.opens_new_tab"))}
                  </a>
                </div>
              </div>`}
        </div>
        ${ignoredLatter.length > 0
          ? html`<details
              id="discovered-ignored-drawer"
              class="sub-collapsible summary-row"
              ?open=${store.discoveredIgnoredOpen}
              @toggle=${(ev: Event) => {
                const isOpen = (ev.currentTarget as HTMLDetailsElement).open;
                if (store.discoveredIgnoredOpen !== isOpen) {
                  store.discoveredIgnoredOpen = isOpen;
                  store.host.requestUpdate();
                }
              }}
            >
              <summary>
                <span class="row-label">${store.t("discovered.ignored_count", { count: fmtNumber(ignoredLatter.length, store.hass, 0) })}</span>
                <span class="summary-row-end"><span class="summary-chevron" aria-hidden="true">▾</span></span>
              </summary>
              ${store.discoveredIgnoredOpen
                ? html`<div class="card-content settings-list">
                    ${repeat(
                      ignoredLatter,
                      (d) => `ignored::${discoveredLatterDeviceKey(d)}`,
                      (d) => {
                        const { title, meta } = describeLatterMeta(store, d);
                        return renderSettingsRow({
                          descId: `disc-ignored-desc-${d.esphome_device_id}`,
                          label: title,
                          description: meta,
                          control: html`<button
                            type="button"
                            ?disabled=${!canWriteDev || store.isCommandPending(`unignore_latter:${d.esphome_device_id}`)}
                            aria-label=${store.t("discovered.restore_aria", { title })}
                            @click=${() => void store.tools.unignoreDiscoveredDevice(d.esphome_device_id, title)}
                            class="btn btn-secondary btn-compact"
                          >
                            ${store.t("action.unignore")}
                          </button>`,
                        });
                      },
                    )}
                  </div>`
                : nothing}
            </details>`
          : nothing}`,
    })}

    ${renderCard({
      id: "card-discovered-ble",
      handoffActive: store.isHandoffTarget("card-discovered-ble"),
      title: store.t("discovered.bluetooth_devices"),
      subtitle: store.t("discovered.bt_subtitle"),
      headerActions: html`<search>
          <input
            type="search"
            id="discovered-ble-search"
            aria-label=${store.t("discovered.search_ble_aria")}
            placeholder=${store.t("discovered.search_ble_placeholder")}
            .value=${focusSafe(store.discoveredBleSearch)}
            @input=${(ev: Event) => scheduleDiscoveredBleSearchDebounce(store, (ev.currentTarget as HTMLInputElement).value)}
          />
        </search>
        <select
          id="discovered-ble-filter"
          aria-label=${store.t("discovered.filter_ble_aria")}
          .value=${live(kindFilter)}
          @change=${(ev: Event) => {
            const val = (ev.currentTarget as HTMLSelectElement).value;
            store.discoveredBleKindFilter = val === "tracker" || val === "named" ? val : "all";
            bleVisibleLimitByStore.delete(store);
            store.host.requestUpdate();
          }}
        >
          <option value="all" .selected=${live(kindFilter === "all")}>${store.t("discovered.all_ble")}</option>
          <option value="tracker" .selected=${live(kindFilter === "tracker")}>${store.t("discovered.phones_trackers")}</option>
          <option value="named" .selected=${live(kindFilter === "named")}>${store.t("discovered.named_ble")}</option>
        </select>
        <select
          id="discovered-ble-sort"
          aria-label=${store.t("discovered.sort_ble_aria")}
          .value=${live(sortMode)}
          @change=${(ev: Event) => {
            const val = (ev.currentTarget as HTMLSelectElement).value;
            store.discoveredBleSort = val === "rssi" || val === "area" ? val : "name";
            bleVisibleLimitByStore.delete(store);
            store.host.requestUpdate();
          }}
        >
          <option value="name" .selected=${live(sortMode === "name")}>${store.t("discovered.sort_name")}</option>
          <option value="rssi" .selected=${live(sortMode === "rssi")}>${store.t("discovered.sort_rssi")}</option>
          <option value="area" .selected=${live(sortMode === "area")}>${store.t("discovered.sort_area")}</option>
        </select>
        <button type="button" id="btn-pause-discovered-ble" aria-pressed=${String(isPaused)} @click=${() => store.toggleDiscoveredBlePause()} class="btn btn-secondary">
          ${store.t(isPaused ? "discovered.resume_list" : "discovered.pause_list")}
        </button>
        <button type="button" ?disabled=${!canWriteDev} @click=${() => store.tools.openAddBleModal()} class="btn btn-primary">${store.t("action.add_ble_tag")}</button>`,
      contentClass: "settings-list",
      body: html`<div id="ble-adopt-table-box" class="settings-list">
        ${isPaused ? html`<p class="help-text">${store.t("discovered.paused_hint", { count: fmtNumber(filteredBle.length, store.hass, 0) })}</p>` : nothing}
        ${visibleBle.length
          ? html`${repeat(
                visibleBle,
                (c) => discoveredBleCandidateKey(store, c),
                (c, idx) => {
                  const title = candidateTitle(store, c);
                  const addr = c.target_address || "";
                  const addrKey = (addr || title).toLowerCase();
                  const curPerson = store.discoveredBlePersonDrafts.get(addrKey) || "";
                  const kindLabel = c.kind || store.t("discovered.default_ble_kind");
                  const meta = [kindLabel, ...(addr && !kindLabel.toLowerCase().includes(addr.toLowerCase()) ? [addr] : [])];
                  if (c.rssi !== null && c.rssi !== undefined) meta.push(`${fmtNumber(c.rssi, store.hass, 0)} dBm`);
                  if (c.area_name) meta.push(store.t("discovered.meta_nearest_area", { area: c.area_name }));

                  return renderSettingsRow({
                    descId: `disc-ble-desc-${idx}-${addrKey.replace(/[^a-z0-9]+/g, "-").slice(0, 24)}`,
                    label: title,
                    description: meta.join(" • "),
                    control: html`${renderPersonSelect(store, persons, title, curPerson, (val) => {
                        store.discoveredBlePersonDrafts.set(addrKey, val);
                        store.host.requestUpdate();
                      })}
                      <button
                        type="button"
                        ?disabled=${!canWriteDev || store.isCommandPending(`adopt_ble:${addr.trim().toLowerCase()}`)}
                        aria-label=${store.t("discovered.adopt_aria", { title })}
                        @click=${() => void store.tools.quickAdoptBleCandidate(title, addr, store.discoveredBlePersonDrafts.get(addrKey) || "")}
                        class="btn btn-secondary btn-compact"
                      >
                        ${store.t("action.adopt")}
                      </button>`,
                  });
                },
              )}
              ${filteredBle.length > DISCOVERED_BLE_PAGE_SIZE
                ? html`<div class="input-action-row">
                    <span class="row-description">
                      ${store.t("photos.page_status", {
                        start: fmtNumber(1, store.hass, 0),
                        end: fmtNumber(visibleBle.length, store.hass, 0),
                        total: fmtNumber(filteredBle.length, store.hass, 0),
                      })}
                    </span>
                    ${remainingBleCount > 0
                      ? html`<button
                          type="button"
                          id="btn-discovered-ble-show-more"
                          @click=${() => { bleVisibleLimitByStore.set(store, visibleBleLimit + DISCOVERED_BLE_PAGE_SIZE); store.host.requestUpdate(); }}
                          class="btn btn-secondary btn-compact"
                        >
                          ${store.t("discovered.show_more", { more: fmtNumber(remainingBleCount, store.hass, 0) })}
                        </button>`
                      : nothing}
                    ${visibleBleLimit > DISCOVERED_BLE_PAGE_SIZE
                      ? html`<button
                          type="button"
                          id="btn-discovered-ble-show-fewer"
                          @click=${() => { bleVisibleLimitByStore.delete(store); store.host.requestUpdate(); }}
                          class="btn btn-text btn-compact"
                        >
                          ${store.t("discovered.show_fewer")}
                        </button>`
                      : nothing}
                  </div>`
                : nothing}`
          : html`<p class="empty-state">${store.t(bleCandidates.length ? "discovered.empty_ble_filtered" : "discovered.empty_ble_none")}</p>`}
      </div>`,
    })}
  </section>`;
}
