/**
 * Group Baseline Drawer (`system_sync` Column 1, `D-048`, `D-050`, `D-063`, `D-064`, `D-069`, `D-071`, `D-072`).
 *
 * Thin declarative section layout delegating all preference, pill, photo-pool, color, and
 * camera-screensaver primitives to `components/settings-renderer.ts` with uniform RBAC
 * (`store.can("groups.write")`) enforcement.
 */

import {
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../../components/controls.js";
import {
  deriveGroupCapabilities,
  renderUnifiedGroupCameraScreensaverRows,
  renderUnifiedGroupCustomColorRow,
  renderUnifiedGroupLabeledSelect,
  renderUnifiedGroupPhotoPoolRow,
  renderUnifiedGroupPills,
  renderUnifiedGroupScreensaverBrightness,
  renderUnifiedGroupSelect,
  renderUnifiedGroupSwitch,
} from "../../components/settings-renderer.js";
import {
  ACTIVITY_SOURCES_CATALOG,
  AREA_CATEGORIES_CATALOG,
  type CatalogItem,
  DEFAULT_ACTIVITY_SOURCES,
  DEFAULT_AREA_CATEGORIES,
  DEFAULT_DOCK_ROUTES_TOKENS,
  DEFAULT_GAMES_ITEMS,
  DEFAULT_HOME_CATEGORIES,
  DEFAULT_TOOLS_ITEMS,
  GAMES_ITEMS_CATALOG,
  HOME_CATEGORIES_CATALOG,
  TOOLS_ITEMS_CATALOG,
} from "../../constants.js";
import {
  CALENDAR_LOOKAHEAD_VALUES,
  localizedRotationOptions,
  localizedSecurityPinPolicyOptions,
  SCREENSAVER_ROTATION_VALUES,
  WALLPAPER_ROTATION_VALUES,
} from "../../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type {
  DeviceCapabilities,
  DeviceGroup,
  SystemDeviceEntry,
} from "../../types.js";
import {
  fmtNumber,
  formatCatalogEntityLabel,
  snapCalendarLookaheadDays,
} from "../../utils/format.js";

export { deriveGroupCapabilities };

interface BaselineSectionHelpers {
  readonly caps: DeviceCapabilities;
  readonly canWriteGroups: boolean;
  readonly hasLatterDevices: boolean;
  renderSpecSelect(
    key: string,
    currentVal: unknown,
    excludeOptions?: readonly string[],
  ): TemplateResult | typeof nothing;
  renderSpecSwitch(
    key: string,
    currentVal: unknown,
    extraGate?: boolean,
  ): TemplateResult | typeof nothing;
  renderLabeledSelect(
    key: string,
    currentVal: unknown,
    options: ReadonlyArray<{ value: string; label: string }>,
    defaultVal: string,
    asNumber?: boolean,
  ): TemplateResult;
  renderPills(
    key: string,
    currentVal: unknown,
    catalog: ReadonlyArray<CatalogItem>,
    defaultCsv: string,
    minRequired: number,
  ): TemplateResult;
  requestCopyKeys(copyKeys: string[], listLabel: string): void;
}

const BEHAVIOR_SELECT_KEYS = [
  "tap_to_wake",
  "pickup_to_wake",
  "battery_screen_timeout",
  "docked_idle_timeout",
  "battery_hibernate_timeout",
  "screensaver_mode",
  "wake_word_mode",
  "ble_beacon_mode",
] as const;

const CLOCK_SWITCH_KEYS = [
  "show_clock_seconds",
  "clock_show_weather",
  "clock_show_alarm",
  "show_utc_clock",
] as const;

const MUSIC_SELECT_KEYS = [
  "music_default_tab",
  "album_art_style",
  "music_overlay_style",
  "music_auto_open",
  "album_sort_order",
  "artist_album_sort_order",
  "podcast_sort_order",
] as const;

const CAMERA_SELECT_KEYS = [
  "camera_framing",
  "camera_carousel_interval",
  "camera_stream_mode",
  "camera_hud_timeout",
  "camera_doorbell_popup",
] as const;

function requestCopyDeviceIntoGroup(
  store: StudioStore,
  group: DeviceGroup,
  memberCount: number,
  sourceSubentryId: string,
  latterDevices: readonly SystemDeviceEntry[],
  copyKeys?: string[],
  listLabel?: string,
): void {
  const srcDev = latterDevices.find((d) => d.subentry_id === sourceSubentryId);
  const devName = srcDev?.title || sourceSubentryId;
  store.openConfirm({
    kind: "copy_group_baseline",
    title: store.t("groups.confirm_copy_title", { group: group.name }),
    consequence: listLabel
      ? store.t("groups.confirm_copy_list_body", {
          listLabel,
          device: devName,
          group: group.name,
        })
      : store.t("groups.confirm_copy_body", {
          group: group.name,
          device: devName,
        }),
    confirmLabel: store.t("groups.confirm_copy_confirm"),
    danger: false,
    blastRadiusCount: memberCount > 0 ? memberCount : null,
    onConfirm: async () => {
      await store.groups.copyDeviceToGroupBaseline(group.id, sourceSubentryId, copyKeys);
    },
  });
}

function renderBaselineBehaviorSection(
  store: StudioStore,
  group: DeviceGroup,
  h: BaselineSectionHelpers,
): TemplateResult {
  const cfg = group.device_config || {};
  return html`<details class="sub-collapsible" open>
    <summary>${store.t("groups.section_power_wake")}</summary>
    <div class="card-content settings-list">
      ${BEHAVIOR_SELECT_KEYS.map((key) => h.renderSpecSelect(key, cfg[key]))}
    </div>
  </details>`;
}

function renderBaselineDisplaySection(
  store: StudioStore,
  group: DeviceGroup,
  h: BaselineSectionHelpers,
): TemplateResult | typeof nothing {
  if (!group.include_display) return nothing;

  const gid = group.id;
  const cfg = group.device_config || {};
  const accentColor = String(cfg.accent_color || "Steel Blue");
  const groupSsStyle = String(cfg.screensaver_style ?? "Clock Face");
  const missingSingleIds = [
    String(cfg.wallpaper_source || "").trim(),
    String(cfg.screensaver_photo_source || "").trim(),
  ].filter((id) => Boolean(id) && !store.photoKnownMetaCache.has(id));
  if (missingSingleIds.length > 0 && store.ws.hass) {
    queueMicrotask(() => {
      void store.entity.resolvePhotoMetaByIds(missingSingleIds);
    });
  }

  const rotationOptions = localizedRotationOptions(
    (k, vars) => store.t(k, vars),
    WALLPAPER_ROTATION_VALUES,
  ).map((o) => ({ value: String(o.value), label: o.label }));
  const ssRotationOptions = localizedRotationOptions(
    (k, vars) => store.t(k, vars),
    SCREENSAVER_ROTATION_VALUES,
  ).map((o) => ({ value: String(o.value), label: o.label }));

  return html`<details class="sub-collapsible">
    <summary>${store.t("groups.section_display")}</summary>
    <div class="card-content settings-list">
      ${renderUnifiedGroupPhotoPoolRow(store, group, "group_wallpaper")}
      ${h.renderLabeledSelect("wallpaper_cycle_minutes", cfg.wallpaper_cycle_minutes, rotationOptions, "0", true)}
      ${h.renderSpecSelect("wallpaper_scrim", cfg.wallpaper_scrim)}
      ${h.renderSpecSelect("screensaver_style", cfg.screensaver_style)}
      ${groupSsStyle === "Clock Face"
        ? h.renderSpecSelect("screensaver_clock_face", cfg.screensaver_clock_face)
        : nothing}
      ${renderUnifiedGroupScreensaverBrightness(store, group)}
      ${groupSsStyle === "Photo Frame"
        ? html`${renderUnifiedGroupPhotoPoolRow(store, group, "group_screensaver")}
            ${h.renderLabeledSelect("screensaver_cycle_minutes", cfg.screensaver_cycle_minutes, ssRotationOptions, "5", true)}
            ${renderSwitchRow({
              label: store.tPrefLabel("screensaver_shuffle"),
              ariaLabel: store.t("groups.for_group_aria", {
                label: store.tPrefLabel("screensaver_shuffle"),
                group: group.name,
              }),
              disabled: !h.canWriteGroups,
              checked: Boolean(cfg.screensaver_shuffle),
              onChange: (checked) =>
                void store.groups.updateGroupBaseline(gid, { screensaver_shuffle: checked }),
            })}
            ${h.renderSpecSwitch("screensaver_photo_clock", cfg.screensaver_photo_clock)}`
        : nothing}
      ${groupSsStyle === "Camera View"
        ? renderUnifiedGroupCameraScreensaverRows(store, group, h.caps)
        : nothing}
      ${h.renderSpecSelect("accent_color", cfg.accent_color)}
      ${accentColor === "Custom" ? renderUnifiedGroupCustomColorRow(store, group) : nothing}
      ${h.renderSpecSelect("glass_style", cfg.glass_style)}
      ${h.renderSpecSelect("va_visual_profile", cfg.va_visual_profile)}
    </div>
  </details>`;
}

function renderBaselineInterfaceSection(
  store: StudioStore,
  group: DeviceGroup,
  h: BaselineSectionHelpers,
): TemplateResult | typeof nothing {
  if (!group.include_interface) return nothing;

  const gid = group.id;
  const cfg = group.device_config || {};
  const lookaheadOptions = CALENDAR_LOOKAHEAD_VALUES.map((days) => ({
    value: String(days),
    label: store.t("dev_display.cal_days", { days: fmtNumber(days, store.hass, 0) }),
  }));
  const remoteGroups = store.state?.system_config?.remote_groups || [];
  const remoteScopeOptions = [
    { value: "area_auto", label: store.t("groups.remote_match_area") },
    ...remoteGroups.map((rg) => ({
      value: `group:${rg.id}`,
      label: store.t("groups.remote_group_prefix", { name: rg.name }),
    })),
    { value: "all", label: store.t("groups.remote_all_system") },
  ];

  const dockCount = Array.isArray(cfg.dock_items)
    ? cfg.dock_items.length
    : DEFAULT_DOCK_ROUTES_TOKENS.length;
  const pinnedCount = Array.isArray(cfg.pinned_items) ? cfg.pinned_items.length : 0;
  const worldClocksStr = typeof cfg.world_clocks === "string" ? cfg.world_clocks.trim() : "";
  const clockCount = worldClocksStr ? worldClocksStr.split(";").filter(Boolean).length : 0;
  const speakerSubsetCount = Array.isArray(cfg.broadcast_speaker_entities)
    ? cfg.broadcast_speaker_entities.length
    : 0;
  const camVisibleCount = Array.isArray(cfg.camera_visible_entities)
    ? cfg.camera_visible_entities.length
    : 0;
  const homeScreenEnabled = cfg.home_screen_enabled !== false;
  const weatherBgOn = cfg.weather_background !== false;
  const activityCardOn = cfg.activity_card !== false;

  const sysCameras = store.state?.system_config?.camera_entities || [];
  const camConfigs = store.state?.system_config?.camera_configs || {};
  const camCatalogMap = new Map((store.state?.catalog?.cameras || []).map((c) => [c.id, c]));
  const groupCamLabel = (entityId: string): string => {
    const customLbl = String(camConfigs[entityId]?.label || "").trim();
    return customLbl || formatCatalogEntityLabel(camCatalogMap.get(entityId)?.name, entityId);
  };
  const groupPinnedCamRaw = String(cfg.camera_pinned_entity || "").trim();
  const groupPinnedCam = sysCameras.includes(groupPinnedCamRaw) ? groupPinnedCamRaw : "";
  const groupPinnedLabel = groupPinnedCam ? groupCamLabel(groupPinnedCam) : "";
  const camViewSpec = store.entity.getPrefSpec("camera_default_view");
  const camViewOpts = camViewSpec?.options || [];
  const groupCamViewRaw =
    typeof cfg.camera_default_view === "string" && camViewOpts.includes(cfg.camera_default_view)
      ? cfg.camera_default_view
      : String(camViewSpec?.default ?? camViewOpts[0] ?? "Grid");
  const groupCamViewCur =
    groupCamViewRaw === "Pinned" && !groupPinnedCam ? "Grid" : groupCamViewRaw;

  const copyListRows: ReadonlyArray<{
    descId: string;
    label: string;
    description: string;
    buttonLabel: string;
    keys: string[];
  }> = [
    {
      descId: `grp-${gid}-dock-desc`,
      label: store.t("card.app_dock"),
      description:
        dockCount === 1
          ? store.t("groups.dock_baseline_desc_one")
          : store.t("groups.dock_baseline_desc_many", { count: fmtNumber(dockCount, store.hass, 0) }),
      buttonLabel: store.t("groups.copy_dock"),
      keys: ["dock_items"],
    },
    {
      descId: `grp-${gid}-pinned-desc`,
      label: store.t("dialogs.pinned_label"),
      description:
        pinnedCount === 1
          ? store.t("groups.pinned_baseline_desc_one")
          : store.t("groups.pinned_baseline_desc_many", { count: fmtNumber(pinnedCount, store.hass, 0) }),
      buttonLabel: store.t("groups.copy_pinned"),
      keys: ["pinned_items", "pinned_page_titles"],
    },
    {
      descId: `grp-${gid}-clocks-desc`,
      label: store.t("dialogs.world_clocks_label"),
      description:
        clockCount === 1
          ? store.t("groups.clocks_baseline_desc_one")
          : store.t("groups.clocks_baseline_desc_many", { count: fmtNumber(clockCount, store.hass, 0) }),
      buttonLabel: store.t("groups.copy_clocks"),
      keys: ["world_clocks"],
    },
    {
      descId: `grp-${gid}-speakers-desc`,
      label: store.t("dialogs.broadcast_speakers_label"),
      description:
        speakerSubsetCount === 0
          ? store.t("groups.speakers_baseline_desc_all")
          : speakerSubsetCount === 1
            ? store.t("groups.speakers_baseline_desc_one")
            : store.t("groups.speakers_baseline_desc_many", {
                count: fmtNumber(speakerSubsetCount, store.hass, 0),
              }),
      buttonLabel: store.t("groups.copy_speakers"),
      keys: ["broadcast_speaker_entities"],
    },
    {
      descId: `grp-${gid}-cameras-desc`,
      label: store.t("dialogs.app_cameras"),
      description:
        camVisibleCount === 0
          ? store.t("groups.cameras_baseline_desc_all")
          : camVisibleCount === 1
            ? store.t("groups.cameras_baseline_desc_one")
            : store.t("groups.cameras_baseline_desc_many", {
                count: fmtNumber(camVisibleCount, store.hass, 0),
              }),
      buttonLabel: store.t("groups.copy_cameras"),
      keys: ["camera_visible_entities", "camera_carousel_entities", "camera_pinned_entity"],
    },
  ];

  return html`<details class="sub-collapsible">
    <summary>${store.t("groups.section_interface")}</summary>
    <div class="card-content settings-list">
      <h4 class="subsection-title">${store.t("batch.sub_home_screen")}</h4>
      ${h.renderSpecSwitch("home_screen_enabled", cfg.home_screen_enabled)}
      ${h.renderSpecSelect("start_screen", cfg.start_screen, homeScreenEnabled ? undefined : ["Home"])}
      ${homeScreenEnabled ? h.renderSpecSelect("return_to_home_timeout", cfg.return_to_home_timeout) : nothing}
      ${homeScreenEnabled
        ? html`${h.renderSpecSwitch("home_show_time", cfg.home_show_time)}
            ${cfg.home_show_time !== false ? h.renderSpecSelect("home_clock_tap_action", cfg.home_clock_tap_action) : nothing}
            ${h.renderSpecSwitch("home_show_date", cfg.home_show_date)}
            ${cfg.home_show_date !== false ? h.renderSpecSelect("home_date_tap_action", cfg.home_date_tap_action) : nothing}
            ${h.renderSpecSwitch("home_show_weather", cfg.home_show_weather)}
            ${cfg.home_show_weather !== false ? h.renderSpecSelect("home_weather_tap_action", cfg.home_weather_tap_action) : nothing}
            ${h.renderSpecSwitch("home_show_battery", cfg.home_show_battery)}
            ${h.renderSpecSwitch("wake_greeting", cfg.wake_greeting)}
            ${h.renderSpecSwitch("weather_background", cfg.weather_background)}`
        : nothing}
      ${h.renderSpecSwitch("weather_app_background", cfg.weather_app_background)}
      ${homeScreenEnabled && weatherBgOn
        ? html`${h.renderSpecSwitch("home_sun", cfg.home_sun)}
            ${h.renderSpecSwitch("home_moon", cfg.home_moon)}`
        : nothing}
      ${homeScreenEnabled
        ? html`${renderSwitchRow({
              label: store.tPrefLabel("activity_card"),
              ariaLabel: store.t("groups.for_group_aria", {
                label: store.tPrefLabel("activity_card"),
                group: group.name,
              }),
              disabled: !h.canWriteGroups,
              checked: activityCardOn,
              onChange: (checked) =>
                void store.groups.updateGroupBaseline(gid, { activity_card: checked }),
            })}
            ${activityCardOn
              ? h.renderPills("activity_sources", cfg.activity_sources, ACTIVITY_SOURCES_CATALOG, DEFAULT_ACTIVITY_SOURCES, 0)
              : nothing}`
        : nothing}

      <h4 class="subsection-title">${store.t("batch.sub_clock_time")}</h4>
      ${h.renderSpecSelect("time_format", cfg.time_format)}
      ${h.renderSpecSelect("clock_face", cfg.clock_face)}
      ${CLOCK_SWITCH_KEYS.map((key) => h.renderSpecSwitch(key, cfg[key]))}

      <h4 class="subsection-title">${store.t("batch.sub_apps_launchers")}</h4>
      ${h.renderPills("home_categories", cfg.home_categories, HOME_CATEGORIES_CATALOG, DEFAULT_HOME_CATEGORIES, 1)}
      ${h.renderPills("area_categories", cfg.area_categories, AREA_CATEGORIES_CATALOG, DEFAULT_AREA_CATEGORIES, 1)}
      ${h.renderSpecSelect("nav_bar_overflow", cfg.nav_bar_overflow)}
      ${h.renderPills("tools_items", cfg.tools_items, TOOLS_ITEMS_CATALOG, DEFAULT_TOOLS_ITEMS, 1)}
      ${h.renderPills("games_items", cfg.games_items, GAMES_ITEMS_CATALOG, DEFAULT_GAMES_ITEMS, 1)}
      ${h.renderLabeledSelect("device_remote_group", cfg.device_remote_group, remoteScopeOptions, "area_auto")}

      <h4 class="subsection-title">${store.t("batch.sub_calendar")}</h4>
      ${h.renderSpecSelect("calendar_default_tab", cfg.calendar_default_tab)}
      ${h.renderLabeledSelect(
        "calendar_lookahead_days",
        snapCalendarLookaheadDays(cfg.calendar_lookahead_days ?? 30),
        lookaheadOptions,
        "30",
        true,
      )}
      ${h.renderSpecSelect("calendar_week_start", cfg.calendar_week_start)}

      <h4 class="subsection-title">${store.t("batch.sub_music")}</h4>
      ${MUSIC_SELECT_KEYS.map((key) => h.renderSpecSelect(key, cfg[key]))}

      <h4 class="subsection-title">${store.t("batch.sub_cameras")}</h4>
      ${sysCameras.length > 0
        ? renderSelectRow({
            label: store.tPrefLabel("camera_pinned_entity"),
            ariaLabel: store.t("groups.for_group_aria", {
              label: store.tPrefLabel("camera_pinned_entity"),
              group: group.name,
            }),
            disabled: !h.canWriteGroups,
            value: groupPinnedCam,
            rawOptions: [
              { value: "", label: store.t("dialogs.camera_pinned_none") },
              ...sysCameras.map((id) => ({ value: id, label: groupCamLabel(id) })),
            ],
            onChange: (val) =>
              void store.groups.updateGroupBaseline(
                gid,
                val
                  ? { camera_pinned_entity: val }
                  : cfg.camera_default_view === "Pinned"
                    ? { camera_pinned_entity: "", camera_default_view: "Grid" }
                    : { camera_pinned_entity: "" },
              ),
          })
        : nothing}
      ${renderSelectRow({
        label: store.tPrefLabel("camera_default_view", camViewSpec?.label),
        ariaLabel: store.t("groups.for_group_aria", {
          label: store.tPrefLabel("camera_default_view", camViewSpec?.label),
          group: group.name,
        }),
        disabled: !h.canWriteGroups,
        value: groupCamViewCur,
        rawOptions: camViewOpts.map((opt) => ({
          value: opt,
          disabled: opt === "Pinned" && !groupPinnedCam,
          label:
            opt === "Pinned" && groupPinnedCam
              ? store.t("dialogs.camera_default_pinned_option", { camera: groupPinnedLabel })
              : store.tPrefOption("camera_default_view", opt),
        })),
        onChange: (val) =>
          void store.groups.updateGroupBaseline(gid, { camera_default_view: val }),
      })}
      ${CAMERA_SELECT_KEYS.map((key) => h.renderSpecSelect(key, cfg[key]))}

      <h4 class="subsection-title">${store.t("batch.sub_security")}</h4>
      ${h.renderLabeledSelect(
        "security_pin_policy",
        String(cfg.security_pin_policy || "auto"),
        localizedSecurityPinPolicyOptions((k, vars) => store.t(k, vars)).map((opt) => ({
          value: opt.value,
          label: store.tPrefOption("security_pin_policy", opt.value) || opt.label,
        })),
        "auto",
      )}
      ${h.renderSpecSelect("settings_access_policy", cfg.settings_access_policy)}

      ${h.hasLatterDevices
        ? html`<h4 class="subsection-title">${store.t("batch.copy_lists_title")}</h4>
            ${copyListRows.map((row) =>
              renderSettingsRow({
                descId: row.descId,
                label: row.label,
                description: row.description,
                control: html`<button
                  type="button"
                  ?disabled=${!h.canWriteGroups}
                  @click=${() => h.requestCopyKeys(row.keys, row.label)}
                  class="btn btn-secondary btn-compact"
                >
                  ${row.buttonLabel}
                </button>`,
              }),
            )}`
        : nothing}
    </div>
  </details>`;
}

export function renderGroupBaselineDrawer(
  store: StudioStore,
  group: DeviceGroup,
  members: readonly SystemDeviceEntry[],
  latterDevices: readonly SystemDeviceEntry[],
): TemplateResult {
  const gid = group.id;
  const isOpen = store.openGroupIds.has(gid);

  return html`<details
    ?open=${isOpen}
    @toggle=${(ev: Event) => {
      if (ev.target !== ev.currentTarget) return;
      const nextOpen = (ev.currentTarget as HTMLDetailsElement).open;
      const wasOpen = store.openGroupIds.has(gid);
      if (wasOpen !== nextOpen) {
        if (nextOpen) store.openGroupIds.add(gid);
        else store.openGroupIds.delete(gid);
        store.host.requestUpdate();
      }
    }}
    class="sub-collapsible"
  >
    <summary>${store.t("groups.baseline_settings")}</summary>
    ${isOpen
      ? (() => {
          const caps = deriveGroupCapabilities(group, members);
          const canWriteGroups = store.can("groups.write");
          const includeDisplay = Boolean(group.include_display);
          const includeInterface = Boolean(group.include_interface);
          const copySrc =
            store.groupCopySourceDrafts.get(gid) ||
            store.activeSubentryId ||
            latterDevices[0]?.subentry_id ||
            "";

          const helpers: BaselineSectionHelpers = {
            caps,
            canWriteGroups,
            hasLatterDevices: latterDevices.length > 0,
            renderSpecSelect: (key, currentVal, excludeOptions) =>
              renderUnifiedGroupSelect(store, group, key, currentVal, caps, excludeOptions),
            renderSpecSwitch: (key, currentVal, extraGate = true) =>
              renderUnifiedGroupSwitch(store, group, key, currentVal, caps, extraGate),
            renderLabeledSelect: (key, currentVal, options, defaultVal, asNumber = false) =>
              renderUnifiedGroupLabeledSelect(
                store,
                group,
                key,
                currentVal,
                options,
                defaultVal,
                asNumber,
              ),
            renderPills: (key, currentVal, catalog, defaultCsv, minRequired) =>
              renderUnifiedGroupPills(
                store,
                group,
                key,
                currentVal,
                catalog,
                defaultCsv,
                minRequired,
                caps,
              ),
            requestCopyKeys: (copyKeys, listLabel) =>
              requestCopyDeviceIntoGroup(
                store,
                group,
                members.length,
                copySrc,
                latterDevices,
                copyKeys,
                listLabel,
              ),
          };

          return html`<div class="card-content stack">
            <div class="settings-list">
              ${renderSwitchRow({
                descId: `grp-${gid}-include-display-desc`,
                label: store.t("groups.include_display"),
                description: store.t("groups.include_display_desc"),
                ariaLabel: store.t("groups.for_group_aria", {
                  label: store.t("groups.include_display"),
                  group: group.name,
                }),
                disabled: !canWriteGroups,
                checked: includeDisplay,
                onChange: (checked) =>
                  void store.groups.updateGroupScope(gid, { include_display: checked }),
              })}
              ${renderSwitchRow({
                descId: `grp-${gid}-include-interface-desc`,
                label: store.t("groups.include_interface"),
                description: store.t("groups.include_interface_desc"),
                ariaLabel: store.t("groups.for_group_aria", {
                  label: store.t("groups.include_interface"),
                  group: group.name,
                }),
                disabled: !canWriteGroups,
                checked: includeInterface,
                onChange: (checked) =>
                  void store.groups.updateGroupScope(gid, { include_interface: checked }),
              })}
            </div>

            ${latterDevices.length
              ? html`<div class="settings-list">
                  <h4 class="subsection-title">${store.t("groups.copy_from_device")}</h4>
                  ${renderSettingsRow({
                    descId: `grp-${gid}-copy-source-desc`,
                    label: store.t("groups.source_device"),
                    description: store.t("groups.source_device_desc"),
                    control: html`<select
                        aria-label=${store.t("groups.copy_into_aria", { name: group.name })}
                        ?disabled=${!canWriteGroups}
                        .value=${live(copySrc)}
                        @change=${(ev: Event) => {
                          store.groupCopySourceDrafts.set(
                            gid,
                            (ev.currentTarget as HTMLSelectElement).value,
                          );
                          store.host.requestUpdate();
                        }}
                      >
                        ${latterDevices.map(
                          (d) =>
                            html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === copySrc)}>
                              ${d.title}
                            </option>`,
                        )}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!canWriteGroups}
                        @click=${() =>
                          requestCopyDeviceIntoGroup(
                            store,
                            group,
                            members.length,
                            copySrc,
                            latterDevices,
                          )}
                        class="btn btn-secondary btn-compact"
                      >
                        ${store.t("groups.copy_settings")}
                      </button>`,
                  })}
                </div>`
              : nothing}

            ${renderBaselineBehaviorSection(store, group, helpers)}
            ${renderBaselineDisplaySection(store, group, helpers)}
            ${renderBaselineInterfaceSection(store, group, helpers)}
          </div>`;
        })()
      : nothing}
  </details>`;
}
