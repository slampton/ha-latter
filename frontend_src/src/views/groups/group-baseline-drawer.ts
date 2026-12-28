/**
 * Group Baseline Drawer (`system_sync` Column 1, `D-048`, `D-050`, `D-063`, `D-064`, `D-069`, `D-071`, `D-072`).
 *
 * Renders the Behavior, Display, and Interface baseline sections with trait-gated
 * spec adapters (`isCatalogItemSupported`) and confirmation-guarded copy-from-Device actions.
 */

import {
  type ComboboxOptionItem,
  renderEntityCombobox,
  renderRangeRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../../components/controls.js";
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
  PROTOCOL_LIMITS,
  TOOLS_ITEMS_CATALOG,
  VIRTUAL_COLLECTION_ALL,
  VIRTUAL_COLLECTION_DEFAULTS,
  VIRTUAL_COLLECTION_UPLOADS,
} from "../../constants.js";
import {
  CALENDAR_LOOKAHEAD_OPTIONS,
  localizedRotationLabel,
  SCREENSAVER_ROTATION_OPTIONS,
  SECURITY_PIN_POLICY_OPTIONS,
  WALLPAPER_ROTATION_OPTIONS,
} from "../../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import { isCatalogItemSupported, type StudioStore } from "../../state/store.js";
import type {
  DeviceCapabilities,
  DeviceGroup,
  SystemDeviceEntry,
} from "../../types.js";
import {
  defaultLocaleTimeFormat,
  fmtNumber,
  formatCatalogEntityLabel,
  isValidHexColor,
  snapCalendarLookaheadDays,
} from "../../utils/format.js";

interface BaselineSectionHelpers {
  readonly caps: DeviceCapabilities;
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

function deriveMembersHasImu(members: readonly SystemDeviceEntry[]): boolean | undefined {
  if (members.length === 0) return undefined;
  const hasImu = members.some((m) => m.has_imu === true);
  const noImu = members.some((m) => m.has_imu === false);
  return hasImu && !noImu ? true : !hasImu && noImu ? false : undefined;
}

export function deriveGroupCapabilities(
  group: DeviceGroup,
  members: readonly SystemDeviceEntry[],
): DeviceCapabilities {
  if (group.id === "pocket_carry") {
    return {
      is_round: true,
      has_imu: true,
      has_battery: true,
      has_ble_beacon: true,
      is_roaming_device: true,
      hw_jpeg: false,
      grid_cols: 2,
      grid_rows: 3,
    };
  }
  if (group.id === "handhelds") {
    const imu = deriveMembersHasImu(members);
    return {
      is_round: false,
      ...(imu !== undefined ? { has_imu: imu } : {}),
      has_battery: true,
      has_ble_beacon: true,
      is_roaming_device: true,
      hw_jpeg: members.length > 0 ? members.some((m) => m.hw_jpeg === true) : true,
      grid_cols: 2,
      grid_rows: 3,
    };
  }
  if (group.id === "wearables") {
    return {
      is_round: false,
      has_imu: true,
      has_battery: true,
      has_ble_beacon: true,
      is_roaming_device: true,
      hw_jpeg: false,
      grid_cols: 2,
      grid_rows: 3,
    };
  }
  if (group.id === "wall_panels") {
    return {
      is_round: false,
      has_imu: false,
      has_battery: false,
      has_ble_beacon: true,
      is_roaming_device: false,
      hw_jpeg: true,
      grid_cols: 3,
      grid_rows: 3,
    };
  }
  if (members.length > 0) {
    const isRound = members.some((m) => typeof m.is_round === "boolean")
      ? members.some((m) => m.is_round === true)
      : undefined;
    const imu = deriveMembersHasImu(members);
    return {
      ...(isRound !== undefined ? { is_round: isRound } : {}),
      ...(imu !== undefined ? { has_imu: imu } : {}),
      has_battery: members.some((m) => m.has_battery !== false),
      has_ble_beacon: members.some((m) => m.has_ble !== false),
      is_roaming_device: members.some((m) => m.is_roaming !== false),
      hw_jpeg: members.some((m) => m.hw_jpeg === true),
    };
  }
  return { hw_jpeg: true };
}

function renderSpecSelect(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  caps: DeviceCapabilities,
  excludeOptions?: readonly string[],
): TemplateResult | typeof nothing {
  const spec = store.entity.getPrefSpec(key);
  if (!spec || !isCatalogItemSupported(spec, caps)) {
    return nothing;
  }
  const rawOptions = spec.options || [];
  const options =
    excludeOptions && excludeOptions.length > 0
      ? rawOptions.filter((opt) => !excludeOptions.includes(opt))
      : rawOptions;
  if (options.length === 0) return nothing;
  const specDef = String(spec.default ?? options[0]);
  const fallbackVal = options.includes(specDef) ? specDef : String(options[0]);
  const cur =
    typeof currentVal === "string" && options.includes(currentVal) ? currentVal : fallbackVal;
  const label = store.tPrefLabel(key, spec.label);
  return renderSettingsRow({
    label,
    control: html`<select
      aria-label=${store.t("groups.for_group_aria", { label, group: group.name })}
      .value=${live(cur)}
      @change=${(ev: Event) =>
        void store.groups.updateGroupBaseline(group.id, {
          [key]: (ev.currentTarget as HTMLSelectElement).value,
        })}
    >
      ${options.map(
        (opt) => html`<option value=${opt} .selected=${live(opt === cur)}>
          ${store.tPrefOption(key, opt)}
        </option>`,
      )}
    </select>`,
  });
}

function renderSpecSwitch(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  caps: DeviceCapabilities,
  extraGate = true,
): TemplateResult | typeof nothing {
  if (!extraGate) return nothing;
  const spec = store.entity.getPrefSpec(key);
  if (spec && !isCatalogItemSupported(spec, caps)) {
    return nothing;
  }
  const defaultBool = spec ? Boolean(spec.default) : true;
  const checked =
    currentVal !== undefined && currentVal !== null ? Boolean(currentVal) : defaultBool;
  const label = store.tPrefLabel(key, spec?.label);
  return renderSwitchRow({
    label,
    ariaLabel: store.t("groups.for_group_aria", { label, group: group.name }),
    checked,
    onChange: (next) => void store.groups.updateGroupBaseline(group.id, { [key]: next }),
  });
}

function renderBaselineLabeledSelect(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  options: ReadonlyArray<{ value: string; label: string }>,
  defaultVal: string,
  asNumber = false,
): TemplateResult {
  const curStr =
    currentVal !== undefined && currentVal !== null ? String(currentVal) : defaultVal;
  const hasOption = options.some((o) => o.value === curStr);
  const isOutOfBand =
    !hasOption && currentVal !== undefined && currentVal !== null && curStr !== "";
  const cur = hasOption || isOutOfBand ? curStr : defaultVal;
  const fallbackLabel =
    isOutOfBand && key.endsWith("_cycle_minutes") && Number.isFinite(Number(cur))
      ? localizedRotationLabel(
          (k) => store.t(k),
          Number(cur),
          store.t("dev_display.rot_custom_minutes", {
            minutes: fmtNumber(Number(cur), store.hass, 0),
          }),
        )
      : cur;
  const label = store.tPrefLabel(key);
  return renderSettingsRow({
    label,
    control: html`<select
      aria-label=${store.t("groups.for_group_aria", { label, group: group.name })}
      .value=${live(cur)}
      @change=${(ev: Event) => {
        const raw = (ev.currentTarget as HTMLSelectElement).value;
        const val = asNumber ? Number(raw) || 0 : raw;
        void store.groups.updateGroupBaseline(group.id, { [key]: val });
      }}
    >
      ${isOutOfBand
        ? html`<option value=${cur} .selected=${live(true)} disabled>${fallbackLabel}</option>`
        : nothing}
      ${options.map(
        (opt) =>
          html`<option value=${opt.value} .selected=${live(opt.value === cur)}>
            ${opt.label}
          </option>`,
      )}
    </select>`,
  });
}

function renderBaselinePills(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  catalog: ReadonlyArray<CatalogItem>,
  defaultCsv: string,
  minRequired: number,
  caps: DeviceCapabilities,
): TemplateResult {
  const supportedCatalog = catalog.filter((c) => isCatalogItemSupported(c, caps));
  const supportedTokens = new Set(supportedCatalog.map((c) => c.token));
  const csvStr = typeof currentVal === "string" ? currentVal : defaultCsv;
  const activeSet = new Set(
    csvStr
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
  );
  const label = store.tPrefLabel(key);

  const toggleTok = (tok: string): void => {
    const next = new Set(activeSet);
    if (next.has(tok)) {
      const visibleActiveCount = Array.from(activeSet).filter((t) =>
        supportedTokens.has(t),
      ).length;
      if (
        next.size <= minRequired ||
        (supportedTokens.has(tok) && visibleActiveCount <= minRequired)
      ) {
        const msgKey =
          key === "tools_items"
            ? "common.keep_one_tool_enabled"
            : key === "games_items"
              ? "common.keep_one_game_enabled"
              : "common.keep_one_category_enabled";
        store.showToast(store.t(msgKey), true);
        return;
      }
      next.delete(tok);
    } else {
      next.add(tok);
    }
    const ordered = catalog.map((c) => c.token).filter((t) => next.has(t));
    void store.groups.updateGroupBaseline(group.id, { [key]: ordered.join(",") });
  };

  return renderSettingsRow({
    label,
    stacked: true,
    control: html`<div
      role="group"
      aria-label=${store.t("groups.for_group_aria", { label, group: group.name })}
      class="pill-list"
    >
      ${supportedCatalog.map((item) => {
        const on = activeSet.has(item.token);
        return html`<span class="pill ${on ? "enabled" : ""}">
          <button
            type="button"
            aria-pressed=${on ? "true" : "false"}
            @click=${() => toggleTok(item.token)}
            class="pill-toggle"
          >
            ${item.label}
          </button>
        </span>`;
      })}
    </div>`,
  });
}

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

function encodePoolSelectValue(modeVal: unknown, sourceVal: unknown, colVal: unknown): string {
  const mode = String(modeVal || "");
  const src = String(sourceVal || "");
  const col = String(colVal || "");
  if (mode === "custom") return "custom";
  if (mode === "collection" && col) return `collection:${col}`;
  if (mode === "single" && src) return `single:${src}`;
  if (!mode && src) return `single:${src}`;
  return "off";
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
      ${h.renderSpecSelect("tap_to_wake", cfg.tap_to_wake)}
      ${h.renderSpecSelect("pickup_to_wake", cfg.pickup_to_wake)}
      ${h.renderSpecSelect("battery_screen_timeout", cfg.battery_screen_timeout)}
      ${h.renderSpecSelect("docked_idle_timeout", cfg.docked_idle_timeout)}
      ${h.renderSpecSelect("battery_hibernate_timeout", cfg.battery_hibernate_timeout)}
      ${h.renderSpecSelect("screensaver_mode", cfg.screensaver_mode)}
      ${h.renderSpecSelect("wake_word_mode", cfg.wake_word_mode)}
      ${h.renderSpecSelect("ble_beacon_mode", cfg.ble_beacon_mode)}
    </div>
  </details>`;
}

function renderBaselineDisplaySection(
  store: StudioStore,
  group: DeviceGroup,
  h: BaselineSectionHelpers,
): TemplateResult | typeof nothing {
  if (!group.include_display) {
    return nothing;
  }

  const gid = group.id;
  const cfg = group.device_config || {};
  const accentColor = String(cfg.accent_color || "Steel Blue");
  const rawCustomHex =
    typeof cfg.device_custom_color === "string" ? cfg.device_custom_color : null;
  const customHex = isValidHexColor(rawCustomHex)
    ? String(rawCustomHex).toUpperCase()
    : "#3898FF";
  const groupSsStyle = String(cfg.screensaver_style ?? "Clock Face");
  const groupSsCamLayout =
    String(cfg.screensaver_camera_layout ?? "Grid") === "Single" ? "Single" : "Grid";
  const sysCamerasDisp = store.state?.system_config?.camera_entities || [];
  const camConfigsDisp = store.state?.system_config?.camera_configs || {};
  const camCatalogDisp = new Map(
    (store.state?.catalog?.cameras || []).map((c) => [c.id, c]),
  );
  const groupDispCamLabel = (entityId: string): string => {
    const customLbl = String(camConfigsDisp[entityId]?.label || "").trim();
    return customLbl || formatCatalogEntityLabel(camCatalogDisp.get(entityId)?.name, entityId);
  };
  const groupSsSingleCamRaw = String(cfg.screensaver_camera_entity || "").trim();
  const groupSsSingleCam = sysCamerasDisp.includes(groupSsSingleCamRaw)
    ? groupSsSingleCamRaw
    : "";
  const groupSsGridCams = Array.isArray(cfg.screensaver_camera_grid_entities)
    ? cfg.screensaver_camera_grid_entities
        .map((c) => String(c || "").trim())
        .filter((id, idx, arr) => id && sysCamerasDisp.includes(id) && arr.indexOf(id) === idx)
        .slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max)
    : [];
  const groupSsGridCustom = groupSsGridCams.length > 0;

  const photoCollections = store.state?.photo_collections || [];
  const missingSingleIds = [
    String(cfg.wallpaper_source || "").trim(),
    String(cfg.screensaver_photo_source || "").trim(),
  ].filter((id) => Boolean(id) && !store.photoKnownMetaCache.has(id));
  if (missingSingleIds.length > 0 && store.ws.hass) {
    queueMicrotask(() => {
      void store.entity.resolvePhotoMetaByIds(missingSingleIds);
    });
  }

  const buildCompactPoolComboboxOptions = (
    currentVal: string,
  ): ComboboxOptionItem[] => {
    const items: ComboboxOptionItem[] = [];
    if (currentVal === "custom") {
      items.push({ id: "custom", name: store.t("groups.pool_custom") });
    } else if (currentVal.startsWith("single:")) {
      const pid = currentVal.slice(7);
      const cached = store.photoKnownMetaCache.get(pid);
      items.push({
        id: currentVal,
        name: store.t("groups.pool_photo_prefix", { name: cached?.name || pid }),
      });
    }
    items.push(
      { id: "off", name: store.t("groups.pool_off") },
      { id: `collection:${VIRTUAL_COLLECTION_ALL}`, name: store.t("groups.pool_all") },
      { id: `collection:${VIRTUAL_COLLECTION_DEFAULTS}`, name: store.t("groups.pool_defaults") },
      { id: `collection:${VIRTUAL_COLLECTION_UPLOADS}`, name: store.t("groups.pool_uploads") },
      ...photoCollections.map((c) => ({
        id: `collection:${c.id}`,
        name: store.t("groups.pool_collection_prefix", { name: c.name }),
      })),
    );
    return items;
  };

  const wpPoolCurrent = encodePoolSelectValue(
    cfg.wallpaper_mode,
    cfg.wallpaper_source,
    cfg.wallpaper_collection,
  );
  const wpPoolOptions = buildCompactPoolComboboxOptions(wpPoolCurrent);
  const ssPoolCurrent = encodePoolSelectValue(
    cfg.screensaver_photo_mode,
    cfg.screensaver_photo_source,
    cfg.screensaver_photo_collection,
  );
  const ssPoolOptions = buildCompactPoolComboboxOptions(ssPoolCurrent);
  const rotationOptions: Array<{ value: string; label: string }> = WALLPAPER_ROTATION_OPTIONS.map(
    (o) => ({ value: String(o.value), label: localizedRotationLabel((k) => store.t(k), o.value, o.label) }),
  );
  const ssRotationOptions: Array<{ value: string; label: string }> =
    SCREENSAVER_ROTATION_OPTIONS.map((o) => ({
      value: String(o.value),
      label: localizedRotationLabel((k) => store.t(k), o.value, o.label),
    }));

  const openGroupPoolPicker = (target: "group_wallpaper" | "group_screensaver"): void => {
    const isSs = target === "group_screensaver";
    const modeRaw = String(isSs ? cfg.screensaver_photo_mode || "off" : cfg.wallpaper_mode || "off");
    const srcRaw = String(isSs ? cfg.screensaver_photo_source || "" : cfg.wallpaper_source || "");
    const colRaw = String(
      isSs ? cfg.screensaver_photo_collection || VIRTUAL_COLLECTION_ALL : cfg.wallpaper_collection || VIRTUAL_COLLECTION_ALL,
    );
    const idsRaw = Array.isArray(isSs ? cfg.screensaver_photo_ids : cfg.wallpaper_favorites)
      ? ((isSs ? cfg.screensaver_photo_ids : cfg.wallpaper_favorites) as string[])
      : [];
    store.entity.openPhotoPickerModal(target, {
      groupId: gid,
      initialMode: modeRaw === "collection" ? "collection" : "photos",
      initialCollectionId: colRaw || VIRTUAL_COLLECTION_ALL,
      initialSelectedIds:
        modeRaw === "single"
          ? srcRaw
            ? [srcRaw]
            : []
          : modeRaw === "custom"
            ? idsRaw
            : srcRaw
              ? [srcRaw]
              : [],
    });
  };

  return html`<details class="sub-collapsible">
    <summary>${store.t("groups.section_display")}</summary>
    <div class="card-content settings-list">
      ${renderSettingsRow({
        label: store.t("groups.wallpaper_pool_label"),
        forId: `grp-${gid}-wallpaper-pool`,
        control: html`<div class="input-action-row">
          ${renderEntityCombobox({
            id: `grp-${gid}-wallpaper-pool`,
            value: wpPoolCurrent,
            options: wpPoolOptions,
            ariaLabel: store.t("groups.for_group_aria", {
              label: store.t("groups.wallpaper_pool_label"),
              group: group.name,
            }),
            allowClear: false,
            maxResults: 80,
            host: store.host,
            overlay: store.localeOverlay,
            onChange: (raw) => {
              if (raw === "custom") return;
              if (raw.startsWith("collection:")) {
                void store.groups.updateGroupBaseline(gid, {
                  wallpaper_mode: "collection",
                  wallpaper_collection: raw.slice(11),
                  wallpaper_source: "",
                });
              } else if (raw.startsWith("single:")) {
                void store.groups.updateGroupBaseline(gid, {
                  wallpaper_mode: "single",
                  wallpaper_source: raw.slice(7),
                  wallpaper_collection: "",
                });
              } else {
                void store.groups.updateGroupBaseline(gid, {
                  wallpaper_mode: "off",
                  wallpaper_source: "",
                  wallpaper_collection: "",
                });
              }
            },
          })}
          <button
            type="button"
            @click=${() => openGroupPoolPicker("group_wallpaper")}
            class="btn btn-secondary btn-compact"
          >
            ${store.t("photo_picker.choose_photo_btn")}
          </button>
        </div>`,
      })}
      ${h.renderLabeledSelect(
        "wallpaper_cycle_minutes",
        cfg.wallpaper_cycle_minutes,
        rotationOptions,
        "0",
        true,
      )}
      ${h.renderSpecSelect("wallpaper_scrim", cfg.wallpaper_scrim)}
      ${h.renderSpecSelect("screensaver_style", cfg.screensaver_style)}
      ${groupSsStyle === "Clock Face"
        ? h.renderSpecSelect("screensaver_clock_face", cfg.screensaver_clock_face)
        : nothing}
      ${(() => {
        const rawSsBri = Number(cfg.screensaver_brightness ?? 0);
        const ssBriVal = Number.isFinite(rawSsBri) && rawSsBri >= 1
          ? Math.min(100, Math.max(1, Math.round(rawSsBri)))
          : 0;
        const ssAutoBrightness = ssBriVal === 0;
        return html`${renderSwitchRow({
            label: store.t("dev_display.screensaver_auto_brightness_label"),
            ariaLabel: store.t("groups.for_group_aria", {
              label: store.t("dev_display.screensaver_auto_brightness_label"),
              group: group.name,
            }),
            checked: ssAutoBrightness,
            onChange: (checked) =>
              void store.groups.updateGroupBaseline(gid, {
                screensaver_brightness: checked ? 0 : 20,
              }),
          })}
          ${!ssAutoBrightness
            ? renderRangeRow({
                label: store.tPrefLabel("screensaver_brightness"),
                ariaLabel: store.t("groups.for_group_aria", {
                  label: store.tPrefLabel("screensaver_brightness"),
                  group: group.name,
                }),
                value: ssBriVal,
                min: 1,
                max: 100,
                step: 1,
                unit: "%",
                is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
                hass: store.hass,
                onCommit: (nextVal) =>
                  void store.groups.updateGroupBaseline(gid, {
                    screensaver_brightness: nextVal,
                  }),
              })
            : nothing}`;
      })()}
      ${groupSsStyle === "Photo Frame"
        ? html`${renderSettingsRow({
              label: store.t("groups.screensaver_pool_label"),
              forId: `grp-${gid}-screensaver-pool`,
              control: html`<div class="input-action-row">
                ${renderEntityCombobox({
                  id: `grp-${gid}-screensaver-pool`,
                  value: ssPoolCurrent,
                  options: ssPoolOptions,
                  ariaLabel: store.t("groups.for_group_aria", {
                    label: store.t("groups.screensaver_pool_label"),
                    group: group.name,
                  }),
                  allowClear: false,
                  maxResults: 80,
                  host: store.host,
                  overlay: store.localeOverlay,
                  onChange: (raw) => {
                    if (raw === "custom") return;
                    if (raw.startsWith("collection:")) {
                      void store.groups.updateGroupBaseline(gid, {
                        screensaver_photo_mode: "collection",
                        screensaver_photo_collection: raw.slice(11),
                        screensaver_photo_source: "",
                      });
                    } else if (raw.startsWith("single:")) {
                      void store.groups.updateGroupBaseline(gid, {
                        screensaver_photo_mode: "single",
                        screensaver_photo_source: raw.slice(7),
                        screensaver_photo_collection: "",
                      });
                    } else {
                      void store.groups.updateGroupBaseline(gid, {
                        screensaver_photo_mode: "off",
                        screensaver_photo_source: "",
                        screensaver_photo_collection: "",
                      });
                    }
                  },
                })}
                <button
                  type="button"
                  @click=${() => openGroupPoolPicker("group_screensaver")}
                  class="btn btn-secondary btn-compact"
                >
                  ${store.t("photo_picker.choose_photo_btn")}
                </button>
              </div>`,
            })}
            ${h.renderLabeledSelect(
              "screensaver_cycle_minutes",
              cfg.screensaver_cycle_minutes,
              ssRotationOptions,
              "5",
              true,
            )}
            ${renderSwitchRow({
              label: store.tPrefLabel("screensaver_shuffle"),
              ariaLabel: store.t("groups.for_group_aria", {
                label: store.tPrefLabel("screensaver_shuffle"),
                group: group.name,
              }),
              checked: Boolean(cfg.screensaver_shuffle),
              onChange: (checked) =>
                void store.groups.updateGroupBaseline(gid, {
                  screensaver_shuffle: checked,
                }),
            })}
            ${h.renderSpecSwitch("screensaver_photo_clock", cfg.screensaver_photo_clock)}`
        : nothing}
      ${groupSsStyle === "Camera View"
        ? html`${h.renderSpecSelect("screensaver_camera_layout", cfg.screensaver_camera_layout)}
            ${groupSsCamLayout === "Single" && sysCamerasDisp.length > 0
              ? renderSettingsRow({
                  label: store.t("groups.screensaver_camera_entity_label"),
                  control: html`<select
                    aria-label=${store.t("groups.for_group_aria", {
                      label: store.t("groups.screensaver_camera_entity_label"),
                      group: group.name,
                    })}
                    .value=${live(groupSsSingleCam)}
                    @change=${(ev: Event) =>
                      void store.groups.updateGroupBaseline(gid, {
                        screensaver_camera_entity: (ev.currentTarget as HTMLSelectElement).value,
                      })}
                  >
                    <option value="" .selected=${live(groupSsSingleCam === "")}>
                      ${store.t("dev_display.screensaver_camera_single_auto")}
                    </option>
                    ${sysCamerasDisp.map(
                      (entId) => html`<option
                        value=${entId}
                        .selected=${live(groupSsSingleCam === entId)}
                      >
                        ${groupDispCamLabel(entId)}
                      </option>`,
                    )}
                  </select>`,
                })
              : nothing}
            ${groupSsCamLayout === "Grid" && sysCamerasDisp.length > 1
              ? html`${renderSettingsRow({
                    label: store.t("groups.screensaver_camera_grid_label"),
                    control: html`<select
                      aria-label=${store.t("groups.for_group_aria", {
                        label: store.t("groups.screensaver_camera_grid_label"),
                        group: group.name,
                      })}
                      .value=${live(groupSsGridCustom ? "custom" : "auto")}
                      @change=${(ev: Event) => {
                        const mode = (ev.currentTarget as HTMLSelectElement).value;
                        void store.groups.updateGroupBaseline(gid, {
                          screensaver_camera_grid_entities:
                            mode === "custom"
                              ? sysCamerasDisp.slice(
                                  0,
                                  PROTOCOL_LIMITS.screensaver_camera_grid_max,
                                )
                              : [],
                        });
                      }}
                    >
                      <option value="auto" .selected=${live(!groupSsGridCustom)}>
                        ${store.t("dev_display.screensaver_camera_grid_auto")}
                      </option>
                      <option value="custom" .selected=${live(groupSsGridCustom)}>
                        ${store.t("dev_display.screensaver_camera_grid_custom")}
                      </option>
                    </select>`,
                  })}
                  ${groupSsGridCustom
                    ? ([
                        "dev_display.screensaver_camera_slot_0",
                        "dev_display.screensaver_camera_slot_1",
                        "dev_display.screensaver_camera_slot_2",
                        "dev_display.screensaver_camera_slot_3",
                      ] as const)
                        .slice(
                          0,
                          Math.min(
                            PROTOCOL_LIMITS.screensaver_camera_grid_max,
                            sysCamerasDisp.length,
                          ),
                        )
                        .map((slotKey, slotIdx) => {
                          const slotVal = groupSsGridCams[slotIdx] || "";
                          const otherPicks = new Set(
                            groupSsGridCams.filter((_, i) => i !== slotIdx),
                          );
                          return renderSettingsRow({
                            label: store.t(slotKey),
                            control: html`<select
                              aria-label=${store.t("groups.for_group_aria", {
                                label: store.t(slotKey),
                                group: group.name,
                              })}
                              .value=${live(slotVal)}
                              @change=${(ev: Event) => {
                                const picked = (ev.currentTarget as HTMLSelectElement).value;
                                const nextSlots = [...groupSsGridCams];
                                while (nextSlots.length <= slotIdx) {
                                  nextSlots.push("");
                                }
                                nextSlots[slotIdx] = picked;
                                const cleaned: string[] = [];
                                for (const id of nextSlots) {
                                  if (
                                    id &&
                                    sysCamerasDisp.includes(id) &&
                                    !cleaned.includes(id)
                                  ) {
                                    cleaned.push(id);
                                  }
                                }
                                void store.groups.updateGroupBaseline(gid, {
                                  screensaver_camera_grid_entities: cleaned.slice(
                                    0,
                                    PROTOCOL_LIMITS.screensaver_camera_grid_max,
                                  ),
                                });
                              }}
                            >
                              ${slotIdx > 0
                                ? html`<option value="" .selected=${live(slotVal === "")}>
                                    ${store.t("dev_display.screensaver_camera_slot_empty")}
                                  </option>`
                                : nothing}
                              ${sysCamerasDisp.map(
                                (entId) => html`<option
                                  value=${entId}
                                  .selected=${live(slotVal === entId)}
                                  ?disabled=${otherPicks.has(entId)}
                                >
                                  ${groupDispCamLabel(entId)}
                                </option>`,
                              )}
                            </select>`,
                          });
                        },
                      )
                    : nothing}`
              : nothing}
            ${h.renderSpecSwitch("screensaver_camera_clock", cfg.screensaver_camera_clock)}`
        : nothing}
      ${h.renderSpecSelect("accent_color", cfg.accent_color)}
      ${accentColor === "Custom"
        ? renderSettingsRow({
            label: store.tPrefLabel("device_custom_color"),
            control: html`<div class="color-inline-group">
              <input
                type="color"
                aria-label=${store.t("groups.for_group_aria", {
                  label: store.tPrefLabel("device_custom_color"),
                  group: group.name,
                })}
                .value=${live(customHex)}
                @change=${(ev: Event) => {
                  const raw = (ev.currentTarget as HTMLInputElement).value.toUpperCase();
                  if (isValidHexColor(raw)) {
                    void store.groups.updateGroupBaseline(gid, {
                      device_custom_color: raw,
                    });
                  }
                }}
              />
              <input
                type="text"
                maxlength="7"
                placeholder="#RRGGBB"
                spellcheck="false"
                autocorrect="off"
                autocapitalize="none"
                aria-label=${store.t("dialogs.cw_hex_aria")}
                .value=${focusSafe(customHex)}
                @change=${(ev: Event) => {
                  const el = ev.currentTarget as HTMLInputElement;
                  const raw = el.value.trim().toUpperCase();
                  if (isValidHexColor(raw)) {
                    el.value = raw;
                    void store.groups.updateGroupBaseline(gid, {
                      device_custom_color: raw,
                    });
                  } else {
                    el.value = customHex;
                  }
                }}
              />
            </div>`,
          })
        : nothing}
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
  if (!group.include_interface) {
    return nothing;
  }

  const gid = group.id;
  const cfg = group.device_config || {};
  const lookaheadOptions: Array<{ value: string; label: string }> = CALENDAR_LOOKAHEAD_OPTIONS.map(
    (o) => ({
      value: String(o.value),
      label: store.t("dev_display.cal_days", { days: fmtNumber(o.value, store.hass, 0) }),
    }),
  );
  const remoteGroups = store.state?.system_config?.remote_groups || [];
  const remoteScopeOptions: Array<{ value: string; label: string }> = [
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
  const camCatalogMap = new Map(
    (store.state?.catalog?.cameras || []).map((c) => [c.id, c]),
  );
  const groupCamLabel = (entityId: string): string => {
    const customLbl = String(camConfigs[entityId]?.label || "").trim();
    return customLbl || formatCatalogEntityLabel(camCatalogMap.get(entityId)?.name, entityId);
  };
  const groupPinnedCamRaw = String(cfg.camera_pinned_entity || "").trim();
  const groupPinnedCam = sysCameras.includes(groupPinnedCamRaw) ? groupPinnedCamRaw : "";
  const groupPinnedLabel = groupPinnedCam ? groupCamLabel(groupPinnedCam) : "";
  const camViewSpec = store.entity.getPrefSpec("camera_default_view");
  const camViewOpts = camViewSpec?.options || ["Grid", "Single", "Carousel", "Pinned"];
  const groupCamViewRaw =
    typeof cfg.camera_default_view === "string" && camViewOpts.includes(cfg.camera_default_view)
      ? cfg.camera_default_view
      : String(camViewSpec?.default ?? "Grid");
  const groupCamViewCur =
    groupCamViewRaw === "Pinned" && !groupPinnedCam ? "Grid" : groupCamViewRaw;

  return html`<details class="sub-collapsible">
    <summary>${store.t("groups.section_interface")}</summary>
    <div class="card-content settings-list">
      <h4 class="subsection-title">${store.t("batch.sub_home_screen")}</h4>
      ${h.renderSpecSwitch("home_screen_enabled", cfg.home_screen_enabled)}
      ${h.renderSpecSelect(
        "start_screen",
        cfg.start_screen,
        homeScreenEnabled ? undefined : ["Home"],
      )}
      ${homeScreenEnabled ? h.renderSpecSelect("return_to_home_timeout", cfg.return_to_home_timeout) : nothing}
      ${homeScreenEnabled
        ? html`${h.renderSpecSwitch("home_show_time", cfg.home_show_time)}
            ${cfg.home_show_time !== false
              ? h.renderSpecSelect("home_clock_tap_action", cfg.home_clock_tap_action)
              : nothing}
            ${h.renderSpecSwitch("home_show_date", cfg.home_show_date)}
            ${cfg.home_show_date !== false
              ? h.renderSpecSelect("home_date_tap_action", cfg.home_date_tap_action)
              : nothing}
            ${h.renderSpecSwitch("home_show_weather", cfg.home_show_weather)}
            ${cfg.home_show_weather !== false
              ? h.renderSpecSelect("home_weather_tap_action", cfg.home_weather_tap_action)
              : nothing}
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
              checked: activityCardOn,
              onChange: (checked) =>
                void store.groups.updateGroupBaseline(gid, { activity_card: checked }),
            })}
            ${activityCardOn
              ? h.renderPills(
                  "activity_sources",
                  cfg.activity_sources,
                  ACTIVITY_SOURCES_CATALOG,
                  DEFAULT_ACTIVITY_SOURCES,
                  0,
                )
              : nothing}`
        : nothing}

      <h4 class="subsection-title">${store.t("batch.sub_clock_time")}</h4>
      ${h.renderSpecSelect("time_format", cfg.time_format)}
      ${h.renderSpecSelect("clock_face", cfg.clock_face)}
      ${h.renderSpecSwitch("show_clock_seconds", cfg.show_clock_seconds)}
      ${h.renderSpecSwitch("clock_show_weather", cfg.clock_show_weather)}
      ${h.renderSpecSwitch("clock_show_alarm", cfg.clock_show_alarm)}
      ${h.renderSpecSwitch("show_utc_clock", cfg.show_utc_clock)}

      <h4 class="subsection-title">${store.t("batch.sub_apps_launchers")}</h4>
      ${h.renderPills(
        "home_categories",
        cfg.home_categories,
        HOME_CATEGORIES_CATALOG,
        DEFAULT_HOME_CATEGORIES,
        1,
      )}
      ${h.renderPills(
        "area_categories",
        cfg.area_categories,
        AREA_CATEGORIES_CATALOG,
        DEFAULT_AREA_CATEGORIES,
        1,
      )}
      ${h.renderSpecSelect("nav_bar_overflow", cfg.nav_bar_overflow)}
      ${h.renderPills(
        "tools_items",
        cfg.tools_items,
        TOOLS_ITEMS_CATALOG,
        DEFAULT_TOOLS_ITEMS,
        1,
      )}
      ${h.renderPills(
        "games_items",
        cfg.games_items,
        GAMES_ITEMS_CATALOG,
        DEFAULT_GAMES_ITEMS,
        1,
      )}
      ${h.renderLabeledSelect(
        "device_remote_group",
        cfg.device_remote_group,
        remoteScopeOptions,
        "area_auto",
      )}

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
      ${h.renderSpecSelect("music_default_tab", cfg.music_default_tab)}
      ${h.renderSpecSelect("album_art_style", cfg.album_art_style)}
      ${h.renderSpecSelect("music_overlay_style", cfg.music_overlay_style)}
      ${h.renderSpecSelect("music_auto_open", cfg.music_auto_open)}
      ${h.renderSpecSelect("album_sort_order", cfg.album_sort_order)}
      ${h.renderSpecSelect("artist_album_sort_order", cfg.artist_album_sort_order)}
      ${h.renderSpecSelect("podcast_sort_order", cfg.podcast_sort_order)}

      <h4 class="subsection-title">${store.t("batch.sub_cameras")}</h4>
      ${sysCameras.length > 0
        ? renderSelectRow({
            label: store.tPrefLabel("camera_pinned_entity"),
            ariaLabel: store.t("groups.for_group_aria", {
              label: store.tPrefLabel("camera_pinned_entity"),
              group: group.name,
            }),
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
      ${h.renderSpecSelect("camera_framing", cfg.camera_framing)}
      ${h.renderSpecSelect("camera_carousel_interval", cfg.camera_carousel_interval)}
      ${h.renderSpecSelect("camera_stream_mode", cfg.camera_stream_mode)}
      ${h.renderSpecSelect("camera_hud_timeout", cfg.camera_hud_timeout)}
      ${h.renderSpecSelect("camera_doorbell_popup", cfg.camera_doorbell_popup)}

      <h4 class="subsection-title">${store.t("batch.sub_security")}</h4>
      ${h.renderLabeledSelect(
        "security_pin_policy",
        String(cfg.security_pin_policy || "auto"),
        SECURITY_PIN_POLICY_OPTIONS.map((opt) => ({
          value: opt.value,
          label: store.tPrefOption("security_pin_policy", opt.value),
        })),
        "auto",
      )}
      ${h.renderSpecSelect("settings_access_policy", cfg.settings_access_policy)}
      ${h.hasLatterDevices
        ? html`<h4 class="subsection-title">${store.t("batch.copy_lists_title")}</h4>
            ${renderSettingsRow({
              descId: `grp-${gid}-dock-desc`,
              label: store.t("card.app_dock"),
              description:
                dockCount === 1
                  ? store.t("groups.dock_baseline_desc_one")
                  : store.t("groups.dock_baseline_desc_many", {
                      count: fmtNumber(dockCount, store.hass, 0),
                    }),
              control: html`<button
                type="button"
                @click=${() => h.requestCopyKeys(["dock_items"], store.t("card.app_dock"))}
                class="btn btn-secondary btn-compact"
              >
                ${store.t("groups.copy_dock")}
              </button>`,
            })}
            ${renderSettingsRow({
              descId: `grp-${gid}-pinned-desc`,
              label: store.t("dialogs.pinned_label"),
              description:
                pinnedCount === 1
                  ? store.t("groups.pinned_baseline_desc_one")
                  : store.t("groups.pinned_baseline_desc_many", {
                      count: fmtNumber(pinnedCount, store.hass, 0),
                    }),
              control: html`<button
                type="button"
                @click=${() =>
                  h.requestCopyKeys(
                    ["pinned_items", "pinned_page_titles"],
                    store.t("dialogs.pinned_label"),
                  )}
                class="btn btn-secondary btn-compact"
              >
                ${store.t("groups.copy_pinned")}
              </button>`,
            })}
            ${renderSettingsRow({
              descId: `grp-${gid}-clocks-desc`,
              label: store.t("dialogs.world_clocks_label"),
              description:
                clockCount === 1
                  ? store.t("groups.clocks_baseline_desc_one")
                  : store.t("groups.clocks_baseline_desc_many", {
                      count: fmtNumber(clockCount, store.hass, 0),
                    }),
              control: html`<button
                type="button"
                @click=${() =>
                  h.requestCopyKeys(["world_clocks"], store.t("dialogs.world_clocks_label"))}
                class="btn btn-secondary btn-compact"
              >
                ${store.t("groups.copy_clocks")}
              </button>`,
            })}
            ${renderSettingsRow({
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
              control: html`<button
                type="button"
                @click=${() =>
                  h.requestCopyKeys(
                    ["broadcast_speaker_entities"],
                    store.t("dialogs.broadcast_speakers_label"),
                  )}
                class="btn btn-secondary btn-compact"
              >
                ${store.t("groups.copy_speakers")}
              </button>`,
            })}
            ${renderSettingsRow({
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
              control: html`<button
                type="button"
                @click=${() =>
                  h.requestCopyKeys(
                    [
                      "camera_visible_entities",
                      "camera_carousel_entities",
                      "camera_pinned_entity",
                    ],
                    store.t("dialogs.app_cameras"),
                  )}
                class="btn btn-secondary btn-compact"
              >
                ${store.t("groups.copy_cameras")}
              </button>`,
            })}`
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
          const includeDisplay = Boolean(group.include_display);
          const includeInterface = Boolean(group.include_interface);
          const copySrc =
            store.groupCopySourceDrafts.get(gid) ||
            store.activeSubentryId ||
            latterDevices[0]?.subentry_id ||
            "";

          const helpers: BaselineSectionHelpers = {
            caps,
            hasLatterDevices: latterDevices.length > 0,
            renderSpecSelect: (
              key: string,
              currentVal: unknown,
              excludeOptions?: readonly string[],
            ) => renderSpecSelect(store, group, key, currentVal, caps, excludeOptions),
            renderSpecSwitch: (key: string, currentVal: unknown, extraGate = true) =>
              renderSpecSwitch(store, group, key, currentVal, caps, extraGate),
            renderLabeledSelect: (
              key: string,
              currentVal: unknown,
              options: ReadonlyArray<{ value: string; label: string }>,
              defaultVal: string,
              asNumber = false,
            ) =>
              renderBaselineLabeledSelect(
                store,
                group,
                key,
                currentVal,
                options,
                defaultVal,
                asNumber,
              ),
            renderPills: (
              key: string,
              currentVal: unknown,
              catalog: ReadonlyArray<CatalogItem>,
              defaultCsv: string,
              minRequired: number,
            ) =>
              renderBaselinePills(
                store,
                group,
                key,
                currentVal,
                catalog,
                defaultCsv,
                minRequired,
                caps,
              ),
            requestCopyKeys: (copyKeys: string[], listLabel: string) =>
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
