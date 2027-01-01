/**
 * Device Interface View (`interface`, `D-026`, `D-035`, `D-047`, `D-053`, `D-064`, `D-069`, `D-085`).
 */

import {
  renderCard,
  renderDeviceOfflineBanner,
  renderPillList,
  renderSettingsRow,
  renderSortableList,
  renderSwitchRow,
  renderTrashIconButton,
} from "../components/controls.js";
import { renderBoundSettingRow } from "../components/settings-renderer.js";
import {
  ACTIVITY_SOURCES_CATALOG,
  GAMES_ITEMS_CATALOG,
  MAX_DOCK_ITEMS,
  NATIVE_DOCK_APP_TOKENS,
  NATIVE_DOCK_CONFIG_APP_MAP,
  START_SCREEN_CONFIG_APP_MAP,
  START_SCREEN_OPTIONS,
  TOOLS_ITEMS_CATALOG,
} from "../constants.js";
import {
  getMemoizedShortcutEntityMap,
  isProtectedNativeDockItem,
  ROUTE_SPEC_MAP,
  shortcutBadgeClass,
} from "../domain/shortcuts.js";
import { parseWorldClocksSpec } from "../domain/world-clocks.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import { html, live, nothing, repeat, type TemplateResult } from "../lib/lit.js";
import { ROUTE_PREVIEW_ICONS, shortcutActionLabel } from "../mdi-catalog.js";
import { isCatalogItemSupported, type StudioStore } from "../state/store.js";
import type { ShortcutItem } from "../types.js";
import {
  defaultLocaleTimeFormat,
  fmtNumber,
  formatCatalogEntityLabel,
  hassFirstWeekday,
  parseBoolPref,
} from "../utils/format.js";
import {
  resolveDeviceGridDims,
  resolveTileGridLayout,
  shortcutAccentStyle,
} from "../utils/tile-grid.js";

function activitySourceLabel(store: StudioStore, token: string, fallback: string): string {
  const key = `dev_interface.activity_src_${token}` as StudioTranslationKey;
  const translated = store.t(key);
  return translated === key ? fallback : translated;
}

export function renderDeviceInterfaceView(store: StudioStore): TemplateResult {
  const data = store.state;
  const cfg = data?.config || {};
  const caps = data?.capabilities || {};
  const remoteGroups = data?.system_config?.remote_groups || [];
  const canWriteDev = store.can("devices.write");

  const resolveBool = (key: string, def = true): boolean =>
    parseBoolPref(store.entity.getPref(key)?.value ?? cfg[key], def);
  const resolveStr = (key: string, def: string): string =>
    String(store.entity.getPref(key)?.value ?? cfg[key] ?? def);

  const homeScreenEnabledPref = store.entity.getPref("home_screen_enabled");
  const homeScreenEnabled = homeScreenEnabledPref
    ? Boolean(homeScreenEnabledPref.value)
    : cfg.home_screen_enabled !== false;

  const startScreenPref = store.entity.getPref("start_screen");
  const rawStartOptions =
    startScreenPref?.options?.length ? startScreenPref.options : START_SCREEN_OPTIONS;
  const rawStartValue = resolveStr("start_screen", homeScreenEnabled ? "home" : "time_app");
  const startScreenValue =
    !homeScreenEnabled && rawStartValue === "home" ? "time_app" : rawStartValue;
  const startScreenConfigApp = !homeScreenEnabled
    ? START_SCREEN_CONFIG_APP_MAP[startScreenValue] || null
    : null;

  const homeClockTapValue = resolveStr("home_clock_tap_action", "time_app");
  const homeShowTimeOn = resolveBool("home_show_time", true);
  const homeShowDateOn = resolveBool("home_show_date", true);
  const homeShowWeatherOn = resolveBool("home_show_weather", true);
  const weatherBgOn = resolveBool("weather_background", true);
  const activityCardOn = cfg.activity_card !== false;

  const enabledSourceTokens = store.entity.getEnabledActivitySources();
  const enabledSourceSet = new Set(enabledSourceTokens);
  const activitySpecMap = new Map(ACTIVITY_SOURCES_CATALOG.map((c) => [c.token, c]));
  const activityPillItems = [
    ...enabledSourceTokens
      .map((tok) => activitySpecMap.get(tok))
      .filter((c): c is (typeof ACTIVITY_SOURCES_CATALOG)[number] => Boolean(c && isCatalogItemSupported(c, caps)))
      .map((c) => ({ token: c.token, label: activitySourceLabel(store, c.token, c.label), enabled: true })),
    ...ACTIVITY_SOURCES_CATALOG
      .filter((c) => !enabledSourceSet.has(c.token) && isCatalogItemSupported(c, caps))
      .map((c) => ({ token: c.token, label: activitySourceLabel(store, c.token, c.label), enabled: false })),
  ];
  const celestialPillItems = (["home_sun", "home_moon"] as const).map((key) => ({
    token: key,
    label: store.tPrefLabel(key, store.entity.getPref(key)?.label),
    enabled: resolveBool(key, true),
  }));

  const dockItems = store.entity.getDockItems();
  const pinnedItems = store.entity.getPinnedItems();
  const enabledHomeCats = store.entity.getEnabledHomeCategories();
  const enabledAreaCats = store.entity.getEnabledAreaCategories();
  const toolSpecMap = new Map(TOOLS_ITEMS_CATALOG.map((t) => [t.token, t]));
  const visibleToolsCount = store.entity
    .getEnabledToolsItems()
    .filter((tok) => { const s = toolSpecMap.get(tok); return s ? isCatalogItemSupported(s, caps) : true; }).length;
  const gameSpecMap = new Map(GAMES_ITEMS_CATALOG.map((g) => [g.token, g]));
  const visibleGamesCount = store.entity
    .getEnabledGamesItems()
    .filter((tok) => { const s = gameSpecMap.get(tok); return s ? isCatalogItemSupported(s, caps) : true; }).length;

  const curDevEntry = (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId);
  const curRemoteMode = String(cfg.device_remote_group || curDevEntry?.device_remote_group || "area_auto").trim() || "area_auto";

  const showUtcClock = resolveBool("show_utc_clock", false);
  const worldClockCount = parseWorldClocksSpec(store.entity.getPref("world_clocks")?.value ?? cfg.world_clocks ?? "").length;

  const clockFaceOpts = store.entity.getPref("clock_face")?.options || store.entity.getPrefSpec("clock_face")?.options || [];
  const clockFaceRaw = resolveStr("clock_face", "minimal_digital");
  const clockFaceVal = store.tPrefOption(
    "clock_face",
    (clockFaceOpts.length > 0 && !clockFaceOpts.includes(clockFaceRaw) ? clockFaceOpts[0] : undefined) ?? clockFaceRaw,
  );

  const rawTimeFmt = store.entity.getPref("time_format")?.value ?? cfg.time_format;
  const effTimeFmt = rawTimeFmt !== undefined && rawTimeFmt !== null && String(rawTimeFmt).trim() !== ""
    ? String(rawTimeFmt)
    : defaultLocaleTimeFormat(store.hass);
  const timeFmtOpts = store.entity.getPref("time_format")?.options || store.entity.getPrefSpec("time_format")?.options || [];
  const resTimeFmt = (timeFmtOpts.length > 0 && !timeFmtOpts.includes(effTimeFmt) ? timeFmtOpts[0] : undefined) ?? effTimeFmt;
  const shortTimeFormat = resTimeFmt.startsWith("24") ? store.t("dev_interface.clock_24h") : store.t("dev_interface.clock_12h");

  const calLookaheadSpec = store.entity.getPrefSpec("calendar_lookahead_days");
  const calLookaheadOpts = store.entity.getPref("calendar_lookahead_days")?.options || calLookaheadSpec?.options || [];
  const calLookaheadRaw = resolveStr("calendar_lookahead_days", String(calLookaheadSpec?.default ?? "14"));
  const calLookaheadDays = calLookaheadOpts.length > 0 && !calLookaheadOpts.includes(calLookaheadRaw)
    ? (calLookaheadOpts[0] ?? "14")
    : calLookaheadRaw;
  const rawWeekStart = store.entity.getPref("calendar_week_start")?.value ?? cfg.calendar_week_start;
  const effWeekStart = rawWeekStart !== undefined && rawWeekStart !== null && String(rawWeekStart).trim() !== ""
    ? String(rawWeekStart)
    : hassFirstWeekday(store.hass);

  const sysCameras = store.entity.getSystemCameraEntities();
  const visibleCameras = store.entity.getVisibleCameras();
  const pinnedCamera = store.entity.getPinnedCamera();
  const camConfigs = data?.system_config?.camera_configs || {};
  const camCatalogMap = new Map((data?.catalog?.cameras || []).map((c) => [c.id, c]));
  const pinnedCamLabel = pinnedCamera
    ? String(camConfigs[pinnedCamera]?.label || "").trim() || formatCatalogEntityLabel(camCatalogMap.get(pinnedCamera)?.name, pinnedCamera)
    : "";
  const camViewRaw = resolveStr("camera_default_view", "grid");
  const camViewVal = camViewRaw === "pinned" && pinnedCamLabel
    ? store.t("dialogs.camera_default_pinned_option", { camera: pinnedCamLabel })
    : store.tPrefOption("camera_default_view", camViewRaw);
  const camFramingVal = store.tPrefOption("camera_framing", resolveStr("camera_framing", "uncropped"));
  const fmtCnt = (n: number) => fmtNumber(n, store.hass, 0);

  const describeNativeDockApp = (routeToken: string): string => {
    switch (routeToken) {
      case "app:pinned": {
        if (!pinnedItems.length) return store.t("dev_interface.pinned_empty_meta");
        const dims = resolveDeviceGridDims(caps);
        const pages = resolveTileGridLayout(pinnedItems, dims.cols, dims.rows).pageCount;
        return store.t("dev_interface.pinned_count_meta", {
          count: fmtCnt(pinnedItems.length),
          shortcutWord: pinnedItems.length === 1 ? store.t("dev_interface.word_shortcut_one") : store.t("dev_interface.word_shortcut_many"),
          pages: fmtCnt(pages),
          pageWord: pages === 1 ? store.t("dev_interface.word_page_one") : store.t("dev_interface.word_page_many"),
        });
      }
      case "app:music":
        return store.t("dev_interface.music_meta", {
          art: store.tPrefOption("album_art_style", resolveStr("album_art_style", "full_screen")),
          albums: store.tPrefOption("album_sort_order", resolveStr("album_sort_order", "alphabetical")),
        });
      case "app:home_hub":
        return enabledHomeCats.length === 1
          ? store.t("dev_interface.categories_enabled_one")
          : store.t("dev_interface.categories_enabled_many", { count: fmtCnt(enabledHomeCats.length) });
      case "app:cameras":
        if (!sysCameras.length) return store.t("dev_interface.cameras_empty_meta");
        return visibleCameras.length === 1
          ? store.t("dev_interface.cameras_meta_one", { view: camViewVal, framing: camFramingVal })
          : store.t("dev_interface.cameras_meta_many", { view: camViewVal, framing: camFramingVal, count: fmtCnt(visibleCameras.length) });
      case "app:area":
        return enabledAreaCats.length === 1
          ? store.t("dev_interface.categories_enabled_one")
          : store.t("dev_interface.categories_enabled_many", { count: fmtCnt(enabledAreaCats.length) });
      case "app:remote":
        return curRemoteMode === "all"
          ? store.t("dev_interface.remote_all")
          : curRemoteMode.startsWith("group:")
            ? remoteGroups.find((g) => g.id === curRemoteMode.slice(6))?.name || curRemoteMode.slice(6)
            : store.t("dev_interface.remote_follow_area");
      case "app:weather":
        return resolveBool("weather_app_background", true)
          ? store.t("dev_interface.weather_meta_live_sky")
          : store.t("dev_interface.weather_meta_wallpaper");
      case "app:time":
        if (showUtcClock && worldClockCount > 0) {
          return worldClockCount === 1
            ? store.t("dev_interface.time_utc_world_one")
            : store.t("dev_interface.time_utc_world_many", { count: fmtCnt(worldClockCount) });
        }
        if (worldClockCount > 0) {
          return worldClockCount === 1
            ? store.t("dev_interface.time_world_one")
            : store.t("dev_interface.time_world_many", { count: fmtCnt(worldClockCount) });
        }
        return showUtcClock ? store.t("dev_interface.time_local_utc") : store.t("dev_interface.time_local");
      case "app:clock":
        return `${clockFaceVal} • ${shortTimeFormat}`;
      case "app:calendar":
        return store.t("dev_interface.calendar_meta", {
          tab: store.tPrefOption("calendar_default_tab", resolveStr("calendar_default_tab", "overview")),
          days: fmtCnt(Number(calLookaheadDays)),
          weekday: store.tPrefOption("calendar_week_start", effWeekStart === "monday" ? "monday" : "sunday"),
        });
      case "app:tools":
        return visibleToolsCount === 1
          ? store.t("dev_interface.tools_enabled_one")
          : store.t("dev_interface.tools_enabled_many", { count: fmtCnt(visibleToolsCount) });
      case "app:games":
        return visibleGamesCount === 1
          ? store.t("dev_interface.games_enabled_one")
          : store.t("dev_interface.games_enabled_many", { count: fmtCnt(visibleGamesCount) });
      default:
        return routeToken;
    }
  };

  const shortcutEntityMap = getMemoizedShortcutEntityMap(data?.catalog?.shortcut_entities);
  const interfaceGroup = store.entity.isDevicePrefManagedByGroup("home_screen_enabled");
  const activeNativeSet = new Set(dockItems.filter((it) => isProtectedNativeDockItem(it)).map((it) => it.target));
  const hiddenNativeApps = NATIVE_DOCK_APP_TOKENS.filter((tok) => !activeNativeSet.has(tok));

  const counts = new Map<string, number>();
  const dockItemKeys = dockItems.map((it) => {
    const base = isProtectedNativeDockItem(it)
      ? `native:${it.target}`
      : `custom:${it.kind}:${it.target}:${it.action}:${it.label}:${it.icon}`;
    const occ = (counts.get(base) || 0) + 1;
    counts.set(base, occ);
    return occ === 1 ? base : `${base}#${occ}`;
  });

  const resolveDockItemPresentation = (item: ShortcutItem): { title: string; meta: string; icon: string } => {
    if (isProtectedNativeDockItem(item)) {
      const spec = ROUTE_SPEC_MAP.get(item.target);
      return { title: spec?.label || item.target, meta: describeNativeDockApp(item.target), icon: ROUTE_PREVIEW_ICONS[item.target] || "mdi:apps" };
    }
    if (item.kind === "route") {
      const spec = ROUTE_SPEC_MAP.get(item.target);
      return {
        title: item.label || spec?.label || item.target,
        meta: store.t("dev_interface.custom_route_meta", { target: spec ? `${spec.group} • ${spec.label}` : item.target }),
        icon: item.icon || ROUTE_PREVIEW_ICONS[item.target] || "mdi:apps",
      };
    }
    const ent = shortcutEntityMap.get(item.target);
    const actLbl = shortcutActionLabel(item.target.split(".", 1)[0] || "", item.action, (k) => store.t(k));
    return {
      title: item.label || ent?.name || item.target,
      meta: store.t(item.confirm ? "dev_interface.custom_entity_confirm_meta" : "dev_interface.custom_entity_tap_meta", {
        action: actLbl,
        target: item.target,
      }),
      icon: item.icon || ent?.icon || "mdi:flash",
    };
  };

  const devBound = (key: string, description?: string) =>
    renderBoundSettingRow(store, key, { description, binding: { kind: "device", caps } });
  const renderInlineClockFaceRow = () => devBound("clock_face", store.t("dev_interface.clock_face_desc"));

  const renderNativeDockActions = (token: string, title: string, checked: boolean, disableToggle: boolean) => {
    const configApp = NATIVE_DOCK_CONFIG_APP_MAP[token];
    return html`${configApp
        ? html`<button type="button" aria-label=${store.t("action.configure_item", { item: title })} @click=${() => store.entity.openAppConfigModal(configApp)} class="btn btn-secondary btn-compact">${store.t("action.configure")}</button>`
        : nothing}
      <input
        type="checkbox"
        role="switch"
        ?disabled=${disableToggle}
        aria-label=${store.t("dev_interface.show_on_dock_aria", { title })}
        .checked=${live(checked)}
        @change=${(ev: Event) => store.entity.toggleNativeDockApp(token, (ev.currentTarget as HTMLInputElement).checked)}
        class="switch"
      />`;
  };

  return html`<section id="view-interface">
    ${renderDeviceOfflineBanner(store)}
    <div class="columns">
      <div class="column">
        ${renderCard({
          id: "card-home-screen",
          handoffActive: store.isHandoffTarget("card-home-screen"),
          heading: html`<h2 class="card-title">${store.t("card.home_screen")}</h2>`,
          headerActions: interfaceGroup
            ? html`<span class="group-managed-hint">${store.t("dev_common.managed_by_group", { group: interfaceGroup })}</span>`
            : nothing,
          contentClass: "settings-list",
          body: html`${devBound("home_screen_enabled", store.t("dev_interface.enable_home_desc"))}
            ${startScreenConfigApp
              ? renderSettingsRow({
                  label: store.tPrefLabel("start_screen"),
                  forId: "cfg-start_screen",
                  description: store.t("dev_interface.start_screen_single_desc"),
                  control: html`<select
                      id="cfg-start_screen"
                      ?disabled=${!canWriteDev}
                      .value=${live(startScreenValue)}
                      @change=${(ev: Event) => store.entity.stageDeviceSetting("start_screen", (ev.currentTarget as HTMLSelectElement).value, "cfg-start_screen")}
                    >
                      ${rawStartOptions
                        .filter((opt) => opt !== "home")
                        .map((opt) => html`<option value=${opt} .selected=${live(opt === startScreenValue)}>${store.tPrefOption("start_screen", opt)}</option>`)}
                    </select>
                    <button type="button" id="btn-configure-start-screen" @click=${() => store.entity.openAppConfigModal(startScreenConfigApp)} class="btn btn-secondary btn-compact">${store.t("action.configure")}</button>`,
                })
              : renderBoundSettingRow(store, "start_screen", {
                  description: homeScreenEnabled ? store.t("dev_interface.start_screen_multi_desc") : store.t("dev_interface.start_screen_single_desc"),
                  binding: {
                    kind: "device",
                    excludeOptions: homeScreenEnabled ? undefined : ["home"],
                    fallbackValue: homeScreenEnabled ? "home" : "time_app",
                  },
                })}
            ${homeScreenEnabled ? devBound("return_to_home_timeout", store.t("dev_interface.return_timeout_desc")) : nothing}
            ${devBound("time_format", store.t("dev_interface.time_format_desc"))}
            ${(!homeScreenEnabled || !homeShowTimeOn) && startScreenValue === "clock_face" ? renderInlineClockFaceRow() : nothing}
            ${homeScreenEnabled
              ? html`<h3 class="subsection-title">${store.t("dev_interface.section_home_elements")}</h3>
                  ${devBound("home_show_time")}
                  ${homeShowTimeOn
                    ? html`${devBound("home_clock_tap_action", store.t("dev_interface.home_clock_tap_desc"))}
                        ${homeClockTapValue === "clock_face" || startScreenValue === "clock_face" ? renderInlineClockFaceRow() : nothing}`
                    : nothing}
                  ${devBound("home_show_date")}
                  ${homeShowDateOn ? devBound("home_date_tap_action", store.t("dev_interface.home_date_tap_desc")) : nothing}
                  ${devBound("home_show_weather")}
                  ${homeShowWeatherOn ? devBound("home_weather_tap_action", store.t("dev_interface.home_weather_tap_desc")) : nothing}
                  ${devBound("home_show_battery")}
                  ${devBound("wake_greeting", store.t("dev_interface.wake_greeting_desc"))}
                  ${renderSwitchRow({
                    id: "cfg-activity_card",
                    label: store.tPrefLabel("activity_card"),
                    description: store.t("dev_interface.activity_card_desc"),
                    disabled: !canWriteDev,
                    checked: activityCardOn,
                    onChange: (checked) => store.entity.stageDeviceSetting("activity_card", checked, "cfg-activity_card"),
                  })}
                  ${activityCardOn
                    ? renderSettingsRow({
                        id: "activity-sources",
                        label: store.tPrefLabel("activity_sources"),
                        description: store.t("dev_interface.activity_sources_desc"),
                        stacked: true,
                        control: renderPillList({
                          id: "activity-sources-pills",
                          ariaLabel: store.tPrefLabel("activity_sources"),
                          items: canWriteDev ? activityPillItems : activityPillItems.map((it) => ({ ...it, disabled: true })),
                          onToggle: (token, nextEnabled) => store.entity.toggleActivitySource(token, nextEnabled),
                          onReorder: canWriteDev ? (fromIdx, toIdx) => store.entity.reorderActivitySources(fromIdx, toIdx) : undefined,
                          overlay: store.localeOverlay,
                        }),
                      })
                    : nothing}
                  <h3 class="subsection-title">${store.t("dev_interface.section_home_background")}</h3>
                  ${devBound("weather_background", store.t("dev_interface.weather_bg_desc"))}
                  ${weatherBgOn
                    ? renderSettingsRow({
                        id: "weather-celestial-bodies",
                        label: store.t("dev_interface.sun_moon_label"),
                        description: store.t("dev_interface.sun_moon_desc"),
                        control: renderPillList({
                          id: "weather-celestial-pills",
                          ariaLabel: store.t("dev_interface.sun_moon_label"),
                          items: canWriteDev ? celestialPillItems : celestialPillItems.map((it) => ({ ...it, disabled: true })),
                          onToggle: (token, nextEnabled) => store.entity.stageDeviceSetting(token, nextEnabled),
                          overlay: store.localeOverlay,
                        }),
                      })
                    : nothing}`
              : nothing}`,
        })}
      </div>

      <div class="column">
        ${homeScreenEnabled
          ? renderCard({
              id: "card-app-dock",
              heading: html`<h2 class="card-title">${store.t("card.app_dock")}</h2>`,
              headerActions: interfaceGroup
                ? html`<span class="group-managed-hint">${store.t("dev_common.managed_by_group", { group: interfaceGroup })}</span>`
                : nothing,
              contentClass: "stack",
              body: html`<p class="row-description">${store.t("dev_interface.app_dock_desc")}</p>
                <div id="dock-shortcuts-container" class="stack">
                  ${renderSortableList({
                    id: "dock-shortcuts-list",
                    ariaLabel: store.t("dev_interface.active_dock_aria"),
                    items: dockItems,
                    rowClass: "dock-row",
                    getKey: (_item, idx) => dockItemKeys[idx] ?? String(idx),
                    getLabel: (item) => resolveDockItemPresentation(item).title,
                    canMoveItem: () => canWriteDev,
                    onReorder: (fromIdx, toIdx) => store.entity.reorderShortcutItems("dock_items", fromIdx, toIdx),
                    renderContent: (item) => {
                      const info = resolveDockItemPresentation(item);
                      return html`<div class="input-action-row">
                        <span class=${shortcutBadgeClass(item.badge_style, item.accent)} style=${shortcutAccentStyle(item.accent) || nothing} aria-hidden="true">
                          <ha-icon .icon=${info.icon} aria-hidden="true"></ha-icon>
                        </span>
                        <div class="shortcut-item-info">
                          <span class="shortcut-item-title">${info.title}</span>
                          <span class="shortcut-item-meta">${info.meta}</span>
                        </div>
                      </div>`;
                    },
                    renderActions: (item, idx) => {
                      const info = resolveDockItemPresentation(item);
                      if (isProtectedNativeDockItem(item)) {
                        return renderNativeDockActions(item.target, info.title, true, !canWriteDev);
                      }
                      return html`<button type="button" ?disabled=${!canWriteDev} aria-label=${store.t("action.edit_item", { item: info.title })} @click=${() => store.entity.openShortcutModal("dock_items", idx)} class="btn btn-secondary btn-compact">${store.t("action.edit")}</button>
                        ${renderTrashIconButton(store.t("action.remove_item", { item: info.title }), () => store.entity.removeShortcutItem("dock_items", idx), !canWriteDev)}`;
                    },
                    overlay: store.localeOverlay,
                  })}
                  <div class="dock-row shortcut-item-locked">
                    <span class="shortcut-icon-badge" aria-hidden="true">
                      <ha-icon .icon=${"mdi:cog"} aria-hidden="true"></ha-icon>
                    </span>
                    <div class="shortcut-item-info">
                      <span class="shortcut-item-title">${store.t("dev_interface.settings_title")}</span>
                      <span class="shortcut-item-meta">${store.t("dev_interface.settings_locked_meta")}</span>
                    </div>
                  </div>
                </div>
                <div class="shortcut-toolbar">
                  <button type="button" id="btn-add-dock-item" ?disabled=${!canWriteDev || dockItems.length >= MAX_DOCK_ITEMS} @click=${() => store.entity.openShortcutModal("dock_items", null)} class="btn btn-secondary">${store.t("action.add_custom_shortcut")}</button>
                  <button type="button" id="btn-reset-dock-items" ?disabled=${!canWriteDev} @click=${() => store.entity.requestResetDockItems()} class="btn btn-text">${store.t("action.reset_default_dock")}</button>
                </div>
                ${hiddenNativeApps.length > 0
                  ? html`<div id="dock-hidden-native-apps" class="stack" role="group" aria-label=${store.t("dev_interface.hidden_from_dock")}>
                      <h3 class="subsection-title">${store.t("dev_interface.hidden_from_dock")}</h3>
                      ${repeat(
                        hiddenNativeApps,
                        (tok) => tok,
                        (tok) => {
                          const displayTitle = ROUTE_SPEC_MAP.get(tok)?.label || tok;
                          return html`<div class="dock-row shortcut-item-hidden">
                            <span class="shortcut-icon-badge" aria-hidden="true">
                              <ha-icon .icon=${ROUTE_PREVIEW_ICONS[tok] || "mdi:apps"} aria-hidden="true"></ha-icon>
                            </span>
                            <div class="shortcut-item-info">
                              <span class="shortcut-item-title">${displayTitle}</span>
                              <span class="shortcut-item-meta">${describeNativeDockApp(tok)}</span>
                            </div>
                            ${renderNativeDockActions(tok, displayTitle, false, !canWriteDev || dockItems.length >= MAX_DOCK_ITEMS)}
                          </div>`;
                        },
                      )}
                    </div>`
                  : nothing}`,
            })
          : nothing}
      </div>
    </div>
  </section>`;
}
