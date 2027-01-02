/**
 * Group Baseline Drawer (`system_sync` Column 1, `D-048`, `D-050`, `D-063`, `D-064`, `D-069`, `D-071`, `D-072`).
 */

import {
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../../components/controls.js";
import {
  deriveGroupCapabilities,
  renderBoundSettingRow,
  renderUnifiedGroupCameraScreensaverRows,
  renderUnifiedGroupCustomColorRow,
  renderUnifiedGroupLabeledSelect,
  renderUnifiedGroupPhotoPoolRow,
  renderUnifiedGroupPills,
  renderUnifiedGroupScreensaverBrightness,
} from "../../components/settings-renderer.js";
import {
  ACTIVITY_SOURCES_CATALOG,
  AREA_CATEGORIES_CATALOG,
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
  localizedRotationOptions,
  localizedSecurityPinPolicyOptions,
  SCREENSAVER_ROTATION_VALUES,
  WALLPAPER_ROTATION_VALUES,
} from "../../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { DeviceGroup, SystemDeviceEntry } from "../../types.js";
import { fmtNumber, formatCatalogEntityLabel } from "../../utils/format.js";

export { deriveGroupCapabilities };

const BEHAVIOR_KEYS = [
  "tap_to_wake",
  "pickup_to_wake",
  "battery_screen_timeout",
  "docked_screen_timeout",
  "battery_hibernate_timeout",
  "wake_word_mode",
  "ble_beacon_mode",
] as const;

const CLOCK_KEYS = [
  "time_format",
  "clock_face",
  "show_clock_seconds",
  "clock_show_weather",
  "clock_show_alarm",
  "show_utc_clock",
] as const;

const MUSIC_KEYS = [
  "music_default_tab",
  "album_art_style",
  "music_overlay_style",
  "music_auto_open",
  "album_sort_order",
  "artist_album_sort_order",
  "podcast_sort_order",
] as const;

const CAMERA_KEYS = [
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
  const devName = latterDevices.find((d) => d.subentry_id === sourceSubentryId)?.title || sourceSubentryId;
  store.openConfirm({
    kind: "copy_group_baseline",
    title: store.t("groups.confirm_copy_title", { group: group.name }),
    consequence: listLabel
      ? store.t("groups.confirm_copy_list_body", { listLabel, device: devName, group: group.name })
      : store.t("groups.confirm_copy_body", { group: group.name, device: devName }),
    confirmLabel: store.t("groups.confirm_copy_confirm"),
    danger: false,
    blastRadiusCount: memberCount > 0 ? memberCount : null,
    onConfirm: async () => {
      await store.groups.copyDeviceToGroupBaseline(group.id, sourceSubentryId, copyKeys);
    },
  });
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
      if (store.openGroupIds.has(gid) !== nextOpen) {
        if (nextOpen) store.openGroupIds.add(gid);
        else store.openGroupIds.delete(gid);
        store.host.requestUpdate();
      }
    }}
    class="sub-collapsible"
  >
    <summary>${store.t("groups.baseline_settings")}</summary>
    ${!isOpen
      ? nothing
      : (() => {
          const caps = deriveGroupCapabilities(group, members);
          const cfg = group.device_config || {};
          const canWriteGroups = store.can("groups.write");
          const copySrc =
            store.groupCopySourceDrafts.get(gid) ||
            store.activeSubentryId ||
            latterDevices[0]?.subentry_id ||
            "";
          const isStationaryGroup = caps.has_battery === false;
          const bound = (
            key: string,
            val: unknown = cfg[key],
            excludeOptions?: readonly string[],
            extraGate = true,
          ) => {
            const effVal =
              isStationaryGroup && key === "screensaver_mode" && val === "docked_only" ? "always" : val;
            const effExclude =
              isStationaryGroup && key === "screensaver_mode" ? ["docked_only"] : excludeOptions;
            const optionLabel =
              isStationaryGroup && key === "screensaver_mode"
                ? (opt: string) =>
                    opt === "always"
                      ? store.t("dev_display.screensaver_mode_enabled")
                      : store.tPrefOption("screensaver_mode", opt)
                : undefined;
            return renderBoundSettingRow(store, key, {
              label:
                isStationaryGroup && key === "docked_screen_timeout"
                  ? store.t("dev_power.screen_off_timeout_label")
                  : undefined,
              binding: {
                kind: "group",
                group,
                caps,
                currentVal: effVal,
                excludeOptions: effExclude,
                optionLabel,
                extraGate,
              },
            });
          };

          const missingSingleIds = group.include_display
            ? [String(cfg.wallpaper_source || "").trim(), String(cfg.screensaver_photo_source || "").trim()].filter(
                (id) => Boolean(id) && !store.photoKnownMetaCache.has(id),
              )
            : [];
          if (missingSingleIds.length > 0 && store.ws.hass) {
            queueMicrotask(() => { void store.entity.resolvePhotoMetaByIds(missingSingleIds); });
          }

          const rotOpts = (vals: readonly number[]) =>
            localizedRotationOptions((k, vars) => store.t(k, vars), vals).map((o) => ({
              value: String(o.value),
              label: o.label,
            }));
          const groupSsNever = String(cfg.screensaver_mode ?? "docked_only") === "never";
          const groupSsStyle = String(cfg.screensaver_style ?? "clock_face");

          const homeScreenEnabled = cfg.home_screen_enabled !== false;
          const weatherBgOn = cfg.weather_background !== false;
          const activityCardOn = cfg.activity_card !== false;
          const remoteGroups = store.state?.system_config?.remote_groups || [];
          const remoteScopeOptions = [
            { value: "area_auto", label: store.t("groups.remote_match_area") },
            ...remoteGroups.map((rg) => ({
              value: `group:${rg.id}`,
              label: store.t("groups.remote_group_prefix", { name: rg.name }),
            })),
            { value: "all", label: store.t("groups.remote_all_system") },
          ];

          const sysCameras = store.state?.system_config?.camera_entities || [];
          const camConfigs = store.state?.system_config?.camera_configs || {};
          const camCatalogMap = new Map((store.state?.catalog?.cameras || []).map((c) => [c.id, c]));
          const groupCamLabel = (id: string) =>
            String(camConfigs[id]?.label || "").trim() || formatCatalogEntityLabel(camCatalogMap.get(id)?.name, id);
          const groupPinnedCamRaw = String(cfg.camera_pinned_entity || "").trim();
          const groupPinnedCam = sysCameras.includes(groupPinnedCamRaw) ? groupPinnedCamRaw : "";
          const camViewSpec = store.entity.getPrefSpec("camera_default_view");
          const camViewOpts = camViewSpec?.options || [];
          const groupCamViewRaw =
            typeof cfg.camera_default_view === "string" && camViewOpts.includes(cfg.camera_default_view)
              ? cfg.camera_default_view
              : String(camViewSpec?.default ?? camViewOpts[0] ?? "grid");
          const groupCamViewCur = groupCamViewRaw === "pinned" && !groupPinnedCam ? "grid" : groupCamViewRaw;

          const dockCount = Array.isArray(cfg.dock_items) ? cfg.dock_items.length : DEFAULT_DOCK_ROUTES_TOKENS.length;
          const pinnedCount = Array.isArray(cfg.pinned_items) ? cfg.pinned_items.length : 0;
          const wcStr = typeof cfg.world_clocks === "string" ? cfg.world_clocks.trim() : "";
          const clockCount = wcStr ? wcStr.split(";").filter(Boolean).length : 0;
          const spkCount = Array.isArray(cfg.broadcast_speaker_entities) ? cfg.broadcast_speaker_entities.length : 0;
          const camVisCount = Array.isArray(cfg.camera_visible_entities) ? cfg.camera_visible_entities.length : 0;
          const fmtCnt = (n: number) => fmtNumber(n, store.hass, 0);

          const copyListRows = [
            {
              descId: `grp-${gid}-dock-desc`,
              label: store.t("card.app_dock"),
              description: dockCount === 1 ? store.t("groups.dock_baseline_desc_one") : store.t("groups.dock_baseline_desc_many", { count: fmtCnt(dockCount) }),
              buttonLabel: store.t("groups.copy_dock"),
              keys: ["dock_items"],
            },
            {
              descId: `grp-${gid}-pinned-desc`,
              label: store.t("dialogs.pinned_label"),
              description: pinnedCount === 1 ? store.t("groups.pinned_baseline_desc_one") : store.t("groups.pinned_baseline_desc_many", { count: fmtCnt(pinnedCount) }),
              buttonLabel: store.t("groups.copy_pinned"),
              keys: ["pinned_items", "pinned_page_titles"],
            },
            {
              descId: `grp-${gid}-clocks-desc`,
              label: store.t("dialogs.world_clocks_label"),
              description: clockCount === 1 ? store.t("groups.clocks_baseline_desc_one") : store.t("groups.clocks_baseline_desc_many", { count: fmtCnt(clockCount) }),
              buttonLabel: store.t("groups.copy_clocks"),
              keys: ["world_clocks"],
            },
            {
              descId: `grp-${gid}-speakers-desc`,
              label: store.t("dialogs.broadcast_speakers_label"),
              description: spkCount === 0 ? store.t("groups.speakers_baseline_desc_all") : spkCount === 1 ? store.t("groups.speakers_baseline_desc_one") : store.t("groups.speakers_baseline_desc_many", { count: fmtCnt(spkCount) }),
              buttonLabel: store.t("groups.copy_speakers"),
              keys: ["broadcast_speaker_entities"],
            },
            {
              descId: `grp-${gid}-cameras-desc`,
              label: store.t("dialogs.app_cameras"),
              description: camVisCount === 0 ? store.t("groups.cameras_baseline_desc_all") : camVisCount === 1 ? store.t("groups.cameras_baseline_desc_one") : store.t("groups.cameras_baseline_desc_many", { count: fmtCnt(camVisCount) }),
              buttonLabel: store.t("groups.copy_cameras"),
              keys: ["camera_visible_entities", "camera_carousel_entities", "camera_pinned_entity"],
            },
          ];

          return html`<div class="card-content stack">
            <div class="settings-list">
              ${renderSwitchRow({
                descId: `grp-${gid}-include-display-desc`,
                label: store.t("groups.include_display"),
                description: store.t("groups.include_display_desc"),
                ariaLabel: store.t("groups.for_group_aria", { label: store.t("groups.include_display"), group: group.name }),
                disabled: !canWriteGroups,
                checked: Boolean(group.include_display),
                onChange: (checked) => void store.groups.updateGroupScope(gid, { include_display: checked }),
              })}
              ${renderSwitchRow({
                descId: `grp-${gid}-include-interface-desc`,
                label: store.t("groups.include_interface"),
                description: store.t("groups.include_interface_desc"),
                ariaLabel: store.t("groups.for_group_aria", { label: store.t("groups.include_interface"), group: group.name }),
                disabled: !canWriteGroups,
                checked: Boolean(group.include_interface),
                onChange: (checked) => void store.groups.updateGroupScope(gid, { include_interface: checked }),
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
                          store.groupCopySourceDrafts.set(gid, (ev.currentTarget as HTMLSelectElement).value);
                          store.host.requestUpdate();
                        }}
                      >
                        ${latterDevices.map((d) => html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === copySrc)}>${d.title}</option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!canWriteGroups}
                        @click=${() => requestCopyDeviceIntoGroup(store, group, members.length, copySrc, latterDevices)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${store.t("groups.copy_settings")}
                      </button>`,
                  })}
                </div>`
              : nothing}

            <details class="sub-collapsible" open>
              <summary>${store.t("groups.section_power_wake")}</summary>
              <div class="card-content settings-list">${BEHAVIOR_KEYS.map((k) => bound(k))}</div>
            </details>

            ${group.include_display
              ? html`<details class="sub-collapsible">
                  <summary>${store.t("groups.section_display")}</summary>
                  <div class="card-content settings-list">
                    ${renderUnifiedGroupPhotoPoolRow(store, group, "group_wallpaper")}
                    ${renderUnifiedGroupLabeledSelect(store, group, "wallpaper_cycle_minutes", cfg.wallpaper_cycle_minutes, rotOpts(WALLPAPER_ROTATION_VALUES), "0", true)}
                    ${bound("wallpaper_scrim")}
                    ${bound("screensaver_mode")}
                    ${bound("screensaver_timeout", cfg.screensaver_timeout, undefined, !groupSsNever)}
                    ${bound("screensaver_style", cfg.screensaver_style, undefined, !groupSsNever)}
                    ${bound("screensaver_clock_face", cfg.screensaver_clock_face, undefined, !groupSsNever && groupSsStyle === "clock_face")}
                    ${!groupSsNever ? renderUnifiedGroupScreensaverBrightness(store, group) : nothing}
                    ${!groupSsNever && groupSsStyle === "photo_frame"
                      ? html`${renderUnifiedGroupPhotoPoolRow(store, group, "group_screensaver")}
                          ${renderUnifiedGroupLabeledSelect(store, group, "screensaver_cycle_minutes", cfg.screensaver_cycle_minutes, rotOpts(SCREENSAVER_ROTATION_VALUES), "5", true)}
                          ${bound("screensaver_shuffle", Boolean(cfg.screensaver_shuffle))}
                          ${bound("screensaver_photo_clock")}`
                      : nothing}
                    ${!groupSsNever && groupSsStyle === "camera_view" ? renderUnifiedGroupCameraScreensaverRows(store, group, caps) : nothing}
                    ${bound("accent_color")}
                    ${String(cfg.accent_color || "steel_blue") === "custom" ? renderUnifiedGroupCustomColorRow(store, group) : nothing}
                    ${bound("glass_style")}
                    ${bound("va_visual_profile")}
                  </div>
                </details>`
              : nothing}

            ${group.include_interface
              ? html`<details class="sub-collapsible">
                  <summary>${store.t("groups.section_interface")}</summary>
                  <div class="card-content settings-list">
                    <h4 class="subsection-title">${store.t("batch.sub_home_screen")}</h4>
                    ${bound("home_screen_enabled")}
                    ${bound("start_screen", cfg.start_screen, homeScreenEnabled ? undefined : ["home"])}
                    ${bound("return_to_home_timeout", cfg.return_to_home_timeout, undefined, homeScreenEnabled)}
                    ${homeScreenEnabled
                      ? html`${bound("home_show_time")}
                          ${bound("home_clock_tap_action", cfg.home_clock_tap_action, undefined, cfg.home_show_time !== false)}
                          ${bound("home_show_date")}
                          ${bound("home_date_tap_action", cfg.home_date_tap_action, undefined, cfg.home_show_date !== false)}
                          ${bound("home_show_weather")}
                          ${bound("home_weather_tap_action", cfg.home_weather_tap_action, undefined, cfg.home_show_weather !== false)}
                          ${bound("home_show_battery")}
                          ${bound("wake_greeting")}
                          ${bound("weather_background")}`
                      : nothing}
                    ${bound("weather_app_background")}
                    ${homeScreenEnabled && weatherBgOn ? html`${bound("home_sun")}${bound("home_moon")}` : nothing}
                    ${homeScreenEnabled
                      ? html`${bound("activity_card", activityCardOn)}
                          ${activityCardOn
                            ? renderUnifiedGroupPills(store, group, "activity_sources", cfg.activity_sources, ACTIVITY_SOURCES_CATALOG, DEFAULT_ACTIVITY_SOURCES, 0, caps)
                            : nothing}`
                      : nothing}

                    <h4 class="subsection-title">${store.t("batch.sub_clock_time")}</h4>
                    ${CLOCK_KEYS.map((k) => bound(k))}

                    <h4 class="subsection-title">${store.t("batch.sub_apps_launchers")}</h4>
                    ${renderUnifiedGroupPills(store, group, "home_categories", cfg.home_categories, HOME_CATEGORIES_CATALOG, DEFAULT_HOME_CATEGORIES, 1, caps)}
                    ${renderUnifiedGroupPills(store, group, "area_categories", cfg.area_categories, AREA_CATEGORIES_CATALOG, DEFAULT_AREA_CATEGORIES, 1, caps)}
                    ${bound("nav_bar_overflow")}
                    ${renderUnifiedGroupPills(store, group, "tools_items", cfg.tools_items, TOOLS_ITEMS_CATALOG, DEFAULT_TOOLS_ITEMS, 1, caps)}
                    ${renderUnifiedGroupPills(store, group, "games_items", cfg.games_items, GAMES_ITEMS_CATALOG, DEFAULT_GAMES_ITEMS, 1, caps)}
                    ${renderUnifiedGroupLabeledSelect(store, group, "device_remote_group", cfg.device_remote_group, remoteScopeOptions, "area_auto")}

                    <h4 class="subsection-title">${store.t("batch.sub_calendar")}</h4>
                    ${(["calendar_default_tab", "calendar_lookahead_days", "calendar_week_start"] as const).map((k) => bound(k))}

                    <h4 class="subsection-title">${store.t("batch.sub_music")}</h4>
                    ${MUSIC_KEYS.map((k) => bound(k))}

                    <h4 class="subsection-title">${store.t("batch.sub_cameras")}</h4>
                    ${sysCameras.length > 0
                      ? renderSelectRow({
                          label: store.tPrefLabel("camera_pinned_entity"),
                          ariaLabel: store.t("groups.for_group_aria", { label: store.tPrefLabel("camera_pinned_entity"), group: group.name }),
                          disabled: !canWriteGroups,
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
                                : cfg.camera_default_view === "pinned"
                                  ? { camera_pinned_entity: "", camera_default_view: "grid" }
                                  : { camera_pinned_entity: "" },
                            ),
                        })
                      : nothing}
                    ${renderSelectRow({
                      label: store.tPrefLabel("camera_default_view", camViewSpec?.label),
                      ariaLabel: store.t("groups.for_group_aria", { label: store.tPrefLabel("camera_default_view", camViewSpec?.label), group: group.name }),
                      disabled: !canWriteGroups,
                      value: groupCamViewCur,
                      rawOptions: camViewOpts.map((opt) => ({
                        value: opt,
                        disabled: opt === "pinned" && !groupPinnedCam,
                        label:
                          opt === "pinned" && groupPinnedCam
                            ? store.t("dialogs.camera_default_pinned_option", { camera: groupCamLabel(groupPinnedCam) })
                            : store.tPrefOption("camera_default_view", opt),
                      })),
                      onChange: (val) => void store.groups.updateGroupBaseline(gid, { camera_default_view: val }),
                    })}
                    ${CAMERA_KEYS.map((k) => bound(k))}

                    <h4 class="subsection-title">${store.t("batch.sub_security")}</h4>
                    ${renderUnifiedGroupLabeledSelect(
                      store,
                      group,
                      "security_pin_policy",
                      String(cfg.security_pin_policy || "auto"),
                      localizedSecurityPinPolicyOptions((k, vars) => store.t(k, vars)).map((opt) => ({
                        value: opt.value,
                        label: store.tPrefOption("security_pin_policy", opt.value) || opt.label,
                      })),
                      "auto",
                    )}
                    ${bound("settings_access_policy")}

                    ${latterDevices.length
                      ? html`<h4 class="subsection-title">${store.t("batch.copy_lists_title")}</h4>
                          ${copyListRows.map((row) =>
                            renderSettingsRow({
                              descId: row.descId,
                              label: row.label,
                              description: row.description,
                              control: html`<button
                                type="button"
                                ?disabled=${!canWriteGroups}
                                @click=${() => requestCopyDeviceIntoGroup(store, group, members.length, copySrc, latterDevices, row.keys, row.label)}
                                class="btn btn-secondary btn-compact"
                              >
                                ${row.buttonLabel}
                              </button>`,
                            }),
                          )}`
                      : nothing}
                  </div>
                </details>`
              : nothing}
          </div>`;
        })()}
  </details>`;
}
