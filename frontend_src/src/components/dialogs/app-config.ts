/**
 * Native App Configuration Modal (`#latter-app-config-modal`, `D-053`, `D-054`, `D-064`, `D-111`).
 */

import {
  APP_MODAL_TITLE_KEYS,
  AREA_CATEGORIES_CATALOG,
  type CatalogItem,
  GAMES_ITEMS_CATALOG,
  HOME_CATEGORIES_CATALOG,
  TOOLS_ITEMS_CATALOG,
} from "../../constants.js";
import type { StudioTranslationKey } from "../../i18n/index.js";
import { html, nothing, type TemplateResult } from "../../lib/lit.js";
import { checkPrefProtocolSupport, isCatalogItemSupported, type StudioStore } from "../../state/store.js";
import type { DeviceCapabilities } from "../../types.js";
import { formatCatalogEntityLabel } from "../../utils/format.js";
import { type PillListItem, renderPillList, renderSelectRow, renderSettingsRow } from "../controls.js";
import { renderBoundSettingRow } from "../settings-renderer.js";
import { renderLatterDialog } from "./latter-dialog.js";
import "./pinned-grid-editor.js";
import { commitPendingWorldClock, renderTimeAppConfigBody } from "./world-clocks.js";

export function buildOrderedPillItems(
  catalog: ReadonlyArray<CatalogItem>,
  enabledTokens: readonly string[],
  caps?: DeviceCapabilities,
): PillListItem[] {
  const supported = catalog.filter((c) => isCatalogItemSupported(c, caps));
  const byToken = new Map(supported.map((c) => [c.token, c]));
  const enabledSet = new Set<string>();
  const out: PillListItem[] = [];
  for (const tok of enabledTokens) {
    const meta = byToken.get(tok);
    if (!meta || enabledSet.has(tok)) continue;
    enabledSet.add(tok);
    out.push({ token: tok, label: meta.label, enabled: true });
  }
  for (const item of supported) {
    if (!enabledSet.has(item.token)) out.push({ token: item.token, label: item.label, enabled: false });
  }
  return out;
}

const withPillWriteGate = (items: PillListItem[], canWrite: boolean): PillListItem[] =>
  canWrite ? items : items.map((it) => ({ ...it, disabled: true }));

function buildEntityPillItems(
  activeIds: readonly string[],
  allIds: readonly string[],
  labelOf: (id: string) => string,
  canWrite: boolean,
): PillListItem[] {
  const activeSet = new Set(activeIds);
  return [
    ...activeIds.map((id) => ({ token: id, label: labelOf(id), enabled: true, disabled: !canWrite })),
    ...allIds.filter((id) => !activeSet.has(id)).map((id) => ({ token: id, label: labelOf(id), enabled: false, disabled: !canWrite })),
  ];
}

function renderBoundModalPref(
  store: StudioStore,
  key: string,
  domId: string,
  caps: DeviceCapabilities | undefined,
  opts?: { label?: string | undefined; description?: string | undefined },
): TemplateResult | typeof nothing {
  return renderBoundSettingRow(store, key, {
    label: opts?.label,
    description: opts?.description,
    binding: { kind: "device", domId, caps },
  });
}

function renderGatedPillRow(
  store: StudioStore,
  opts: {
    rowId?: string | undefined;
    pillId: string;
    label: string;
    description: string;
    items: PillListItem[];
    canWrite: boolean;
    emptyText?: string | undefined;
    onToggle: (tok: string, next: boolean) => void;
    onReorder: (fromIdx: number, toIdx: number) => void;
  },
): TemplateResult {
  return renderSettingsRow({
    id: opts.rowId,
    label: opts.label,
    description: opts.description,
    stacked: true,
    control:
      opts.emptyText !== undefined
        ? html`<p class="empty-state">${opts.emptyText}</p>`
        : renderPillList({
            id: opts.pillId,
            ariaLabel: opts.label,
            items: opts.items,
            onToggle: (tok, next) => opts.canWrite && opts.onToggle(tok, next),
            onReorder: opts.canWrite ? opts.onReorder : undefined,
            overlay: store.localeOverlay,
          }),
  });
}

const MUSIC_PREF_DESCS: Readonly<Partial<Record<string, StudioTranslationKey>>> = {
  music_default_tab: "dialogs.music_default_tab_desc",
  album_art_style: "dialogs.music_album_art_style_desc",
  music_overlay_style: "dialogs.music_overlay_style_desc",
  music_auto_open: "dialogs.music_auto_open_desc",
};

const MUSIC_PREF_KEYS = [
  "music_default_tab",
  "album_art_style",
  "music_overlay_style",
  "music_auto_open",
  "album_sort_order",
  "artist_album_sort_order",
  "podcast_sort_order",
] as const;

const CAMERA_SELECT_PREFS: ReadonlyArray<{ key: string; descKey: StudioTranslationKey }> = [
  { key: "camera_framing", descKey: "dialogs.camera_framing_desc" },
  { key: "camera_carousel_interval", descKey: "dialogs.camera_carousel_interval_desc" },
  { key: "camera_stream_mode", descKey: "dialogs.camera_stream_mode_desc" },
  { key: "camera_hud_timeout", descKey: "dialogs.camera_hud_timeout_desc" },
  { key: "camera_doorbell_popup", descKey: "dialogs.camera_doorbell_popup_desc" },
];

export function renderAppConfigModalBody(store: StudioStore): TemplateResult | typeof nothing {
  const app = store.appConfigModal.app;
  if (!app) return nothing;

  const data = store.state;
  const cfg = data?.config || {};
  const caps = data?.capabilities;
  const canWrite = store.can("devices.write");
  const title = store.t(APP_MODAL_TITLE_KEYS[app]);

  let body: TemplateResult;
  let extraAction: TemplateResult | typeof nothing = nothing;
  let donePrimary = true;

  const handoff = (onClick: () => void) => (): void => {
    store.entity.closeAppConfigModal();
    onClick();
  };

  if (app === "pinned") {
    donePrimary = false;
    body = html`<latter-pinned-grid-editor .store=${store}></latter-pinned-grid-editor>`;
  } else if (app === "home_hub") {
    const sysSpeakers = store.entity.getSystemBroadcastSpeakers();
    const spkCatalogMap = new Map((data?.catalog?.ma_speakers || []).map((s) => [s.id, s]));
    body = html`<div class="settings-list">
      ${renderGatedPillRow(store, {
        pillId: "home-categories-pills",
        label: store.t("dialogs.home_cats_label"),
        description: store.t("dialogs.home_cats_desc"),
        items: withPillWriteGate(buildOrderedPillItems(HOME_CATEGORIES_CATALOG, store.entity.getEnabledHomeCategories(), caps), canWrite),
        canWrite,
        onToggle: (tok, next) => store.entity.toggleHomeCategoryToken(tok, next),
        onReorder: (f, t) => store.entity.reorderHomeCategories(f, t),
      })}
      ${renderGatedPillRow(store, {
        rowId: "home-broadcast-speakers-row",
        pillId: "broadcast-speakers-pills",
        label: store.t("dialogs.broadcast_speakers_label"),
        description: store.t("dialogs.broadcast_speakers_desc"),
        items: buildEntityPillItems(
          store.entity.getBroadcastSpeakers(),
          sysSpeakers,
          (id) => formatCatalogEntityLabel(spkCatalogMap.get(id)?.name, id),
          canWrite,
        ),
        canWrite,
        emptyText: sysSpeakers.length === 0 ? store.t("dialogs.broadcast_speakers_empty_system") : undefined,
        onToggle: (tok, next) => store.entity.toggleBroadcastSpeaker(tok, next),
        onReorder: (f, t) => store.entity.reorderBroadcastSpeakers(f, t),
      })}
      ${renderBoundModalPref(store, "nav_bar_overflow", "cfg-modal-hh-nav_bar_overflow", caps, {
        description: store.t("dialogs.nav_bar_overflow_desc"),
      })}
    </div>`;
    extraAction = html`<button type="button" @click=${handoff(() => store.openSystemSection("shared_entities", "card-whole-home"))} class="btn btn-text">${store.t("action.open_shared_entities")}</button>`;
  } else if (app === "cameras") {
    const sysCameras = store.entity.getSystemCameraEntities();
    const visibleCameras = store.entity.getVisibleCameras();
    const carouselCameras = store.entity.getCarouselCameras();
    const camCatalogMap = new Map((data?.catalog?.cameras || []).map((c) => [c.id, c]));
    const camConfigs = data?.system_config?.camera_configs || {};
    const cameraPillLabel = (id: string): string =>
      String(camConfigs[id]?.label || "").trim() || formatCatalogEntityLabel(camCatalogMap.get(id)?.name, id);
    const pinnedCamera = store.entity.getPinnedCamera();
    const pinnedLabel = pinnedCamera ? cameraPillLabel(pinnedCamera) : "";
    const curDefPref = store.entity.getPref("camera_default_view");
    const effectiveDefPref =
      curDefPref && !pinnedCamera && String(curDefPref.value) === "pinned" ? { ...curDefPref, value: "grid" } : curDefPref;

    body = html`<div class="settings-list">
      ${sysCameras.length > 0
        ? renderSelectRow({
            id: "cfg-modal-camera_pinned_entity",
            label: store.t("dialogs.camera_pinned_label"),
            description: store.t("dialogs.camera_pinned_desc"),
            disabled: !canWrite,
            value: pinnedCamera,
            rawOptions: [
              { value: "", label: store.t("dialogs.camera_pinned_none") },
              ...visibleCameras.map((id) => ({ value: id, label: cameraPillLabel(id) })),
            ],
            onChange: (val) => store.entity.setPinnedCamera(val),
          })
        : nothing}
      ${renderBoundSettingRow(store, "camera_default_view", {
        description: store.t("dialogs.camera_default_view_desc"),
        binding: {
          kind: "device",
          pref: effectiveDefPref,
          domId: "cfg-modal-camera_default_view",
          caps,
          fallbackValue: !pinnedCamera && cfg.camera_default_view === "pinned" ? "grid" : undefined,
          optionDisabled: (opt) => opt === "pinned" && !pinnedCamera,
          optionLabel: (opt) =>
            opt === "pinned" && pinnedCamera
              ? store.t("dialogs.camera_default_pinned_option", { camera: pinnedLabel })
              : store.tPrefOption("camera_default_view", opt),
        },
      })}
      ${CAMERA_SELECT_PREFS.map(({ key, descKey }) =>
        renderBoundModalPref(store, key, `cfg-modal-${key}`, caps, { description: store.t(descKey) }),
      )}
      ${renderGatedPillRow(store, {
        rowId: "camera-visible-row",
        pillId: "camera-visible-pills",
        label: store.t("dialogs.camera_visible_label"),
        description: store.t("dialogs.camera_visible_desc"),
        items: buildEntityPillItems(visibleCameras, sysCameras, cameraPillLabel, canWrite),
        canWrite,
        emptyText: sysCameras.length === 0 ? store.t("dialogs.cameras_empty_system") : undefined,
        onToggle: (tok, next) => store.entity.toggleVisibleCamera(tok, next),
        onReorder: (f, t) => store.entity.reorderVisibleCameras(f, t),
      })}
      ${sysCameras.length > 0
        ? renderGatedPillRow(store, {
            rowId: "camera-carousel-row",
            pillId: "camera-carousel-pills",
            label: store.t("dialogs.camera_carousel_label"),
            description: store.t("dialogs.camera_carousel_desc"),
            items: buildEntityPillItems(carouselCameras, visibleCameras, cameraPillLabel, canWrite),
            canWrite,
            onToggle: (tok, next) => store.entity.toggleCarouselCamera(tok, next),
            onReorder: (f, t) => store.entity.reorderCarouselCameras(f, t),
          })
        : nothing}
    </div>`;
    extraAction = html`<button type="button" id="btn-cameras-open-shared" @click=${handoff(() => store.openSystemSection("shared_entities", "card-cameras-doorbell"))} class="btn btn-text">${store.t("action.open_shared_entities")}</button>`;
  } else if (app === "area") {
    body = html`<div class="settings-list">
      ${renderGatedPillRow(store, {
        pillId: "area-categories-pills",
        label: store.t("dialogs.area_cats_label"),
        description: store.t("dialogs.area_cats_desc"),
        items: withPillWriteGate(buildOrderedPillItems(AREA_CATEGORIES_CATALOG, store.entity.getEnabledAreaCategories(), caps), canWrite),
        canWrite,
        onToggle: (tok, next) => store.entity.toggleAreaCategoryToken(tok, next),
        onReorder: (f, t) => store.entity.reorderAreaCategories(f, t),
      })}
      ${renderBoundModalPref(store, "nav_bar_overflow", "cfg-modal-nav_bar_overflow", caps, {
        description: store.t("dialogs.nav_bar_overflow_desc"),
      })}
    </div>`;
    extraAction = html`<button type="button" id="btn-area-open-pinned" @click=${handoff(() => store.openSystemSection("shared_entities", "card-area-pinned"))} class="btn btn-text">${store.t("dialogs.manage_area_pinned")}</button>`;
  } else if (app === "music") {
    body = html`<div class="settings-list">
      ${MUSIC_PREF_KEYS.map((k) => {
        const descKey = MUSIC_PREF_DESCS[k];
        return renderBoundModalPref(store, k, `cfg-modal-${k}`, caps, { description: descKey ? store.t(descKey) : undefined });
      })}
    </div>`;
    extraAction = html`<button type="button" id="btn-music-open-audio" @click=${handoff(() => store.openDeviceSection("audio_voice", "card-music-playback"))} class="btn btn-text">${store.t("dialogs.configure_music_speaker")}</button>`;
  } else if (app === "remote") {
    const remoteGroups = data?.system_config?.remote_groups || [];
    const curDevEntry = (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId);
    const curRemoteMode = String(cfg.device_remote_group || curDevEntry?.device_remote_group || "area_auto").trim() || "area_auto";
    const remoteModeOptions: Array<{ value: string; label: string }> = [
      { value: "area_auto", label: store.t("dialogs.remote_follow_area") },
      ...remoteGroups.map((g) => ({ value: `group:${g.id}`, label: store.t("dialogs.remote_group_option", { name: g.name }) })),
      { value: "all", label: store.t("dialogs.remote_all_system") },
    ];
    if (!remoteModeOptions.some((o) => o.value === curRemoteMode)) {
      const rawId = curRemoteMode.startsWith("group:") ? curRemoteMode.slice(6) : curRemoteMode;
      remoteModeOptions.push({ value: curRemoteMode, label: store.t("dialogs.remote_missing_group", { id: rawId }) });
    }
    body = html`<div class="settings-list">
      ${renderSelectRow({
        id: "cfg-modal-device_remote_group",
        label: store.t("dialogs.remote_group_label"),
        description: store.t("dialogs.remote_group_desc"),
        disabled: !canWrite,
        value: curRemoteMode,
        rawOptions: remoteModeOptions,
        onChange: (val) => store.entity.stageDeviceSetting("device_remote_group", val, "cfg-modal-device_remote_group"),
      })}
    </div>`;
    extraAction = html`<button type="button" @click=${handoff(() => store.openSystemSection("remotes", "card-remote-groups"))} class="btn btn-text">${store.t("dialogs.manage_remote_groups")}</button>`;
  } else if (app === "weather") {
    body = html`<div class="settings-list">
      ${renderBoundModalPref(store, "weather_app_background", "cfg-modal-weather_app_background", caps, {
        label: store.t("dialogs.weather_bg_label"),
        description: store.t("dialogs.weather_bg_desc"),
      })}
    </div>`;
    extraAction = html`<button type="button" id="btn-weather-open-shared" @click=${handoff(() => store.openSystemSection("shared_entities", "card-whole-home"))} class="btn btn-text">${store.t("action.open_shared_entities")}</button>`;
  } else if (app === "time") {
    donePrimary = false;
    body = renderTimeAppConfigBody(store);
  } else if (app === "clock") {
    body = html`<div class="settings-list">
      ${renderBoundModalPref(store, "clock_face", "cfg-modal-clock_face", caps)}
      ${renderBoundModalPref(store, "time_format", "cfg-modal-time_format", caps)}
      ${renderBoundModalPref(store, "show_clock_seconds", "cfg-modal-show_clock_seconds", caps, { description: store.t("dialogs.show_clock_seconds_desc") })}
      ${renderBoundModalPref(store, "clock_show_weather", "cfg-modal-clock_show_weather", caps, { description: store.t("dialogs.clock_show_weather_desc") })}
      ${renderBoundModalPref(store, "clock_show_alarm", "cfg-modal-clock_show_alarm", caps, { description: store.t("dialogs.clock_show_alarm_desc") })}
    </div>`;
  } else if (app === "calendar") {
    body = html`<div class="settings-list">
      ${renderBoundModalPref(store, "calendar_default_tab", "cfg-modal-calendar_default_tab", caps, { description: store.t("dialogs.calendar_default_tab_desc") })}
      ${renderBoundModalPref(store, "calendar_lookahead_days", "cfg-modal-calendar_lookahead_days", caps, {
        label: store.t("dialogs.calendar_lookahead_label"),
        description: store.t("dialogs.calendar_lookahead_desc"),
      })}
      ${renderBoundModalPref(store, "calendar_week_start", "cfg-modal-calendar_week_start", caps, {
        label: store.t("dialogs.calendar_week_start_label"),
        description: store.t("dialogs.calendar_week_start_desc"),
      })}
    </div>`;
    extraAction = html`<button type="button" @click=${handoff(() => store.openSystemSection("shared_entities", "card-calendars"))} class="btn btn-text">${store.t("action.open_shared_entities")}</button>`;
  } else if (app === "tools") {
    body = html`<div class="settings-list">
      ${renderGatedPillRow(store, {
        pillId: "tools-items-pills",
        label: store.t("dialogs.tools_label"),
        description: store.t("dialogs.tools_desc"),
        items: withPillWriteGate(buildOrderedPillItems(TOOLS_ITEMS_CATALOG, store.entity.getEnabledToolsItems(), caps), canWrite),
        canWrite,
        onToggle: (tok, next) => store.entity.toggleToolItemToken(tok, next),
        onReorder: (f, t) => store.entity.reorderToolsItems(f, t),
      })}
    </div>`;
  } else {
    const gamesProto = checkPrefProtocolSupport({ required_cap: "games" }, data?.live, store.localeOverlay);
    const gamesWritable = canWrite && gamesProto.supported;
    const baseDesc = store.t("dialogs.games_desc");
    body = html`<div class="settings-list">
      ${renderGatedPillRow(store, {
        pillId: "games-items-pills",
        label: store.t("dialogs.games_label"),
        description: gamesProto.hint ? `${baseDesc} (${gamesProto.hint})` : baseDesc,
        items: withPillWriteGate(buildOrderedPillItems(GAMES_ITEMS_CATALOG, store.entity.getEnabledGamesItems(), caps), gamesWritable),
        canWrite: gamesWritable,
        onToggle: (tok, next) => store.entity.toggleGameItemToken(tok, next),
        onReorder: (f, t) => store.entity.reorderGamesItems(f, t),
      })}
    </div>`;
  }

  return html`<div class="dialog-body">
    <h1 id="latter-app-config-title" class="dialog-title">${title}</h1>
    ${body}
    <div class="dialog-actions">
      ${extraAction}
      <button
        type="button"
        id="app-config-done-btn"
        @click=${() => {
          if (app === "time") commitPendingWorldClock(store);
          store.entity.closeAppConfigModal();
        }}
        class="btn ${donePrimary ? "btn-primary" : "btn-secondary"}"
      >
        ${store.t("action.done")}
      </button>
    </div>
  </div>`;
}

export function renderAppConfigDialog(store: StudioStore): TemplateResult {
  const isOpen = store.appConfigModal.open;
  const isPinnedGrid = isOpen && store.appConfigModal.app === "pinned";
  return renderLatterDialog({
    id: "latter-app-config-modal",
    dialogClass: isPinnedGrid ? "grid-editor-dialog" : "shortcut-dialog",
    open: isOpen,
    suspended: store.confirmModal.open,
    labelledBy: "latter-app-config-title",
    errorMessage: store.modalError,
    politeText: store.politeAnnouncement,
    assertiveText: store.assertiveAnnouncement,
    onRequestClose: () => store.appConfigModal.open && store.entity.closeAppConfigModal(),
    body: isOpen ? renderAppConfigModalBody(store) : nothing,
  });
}
