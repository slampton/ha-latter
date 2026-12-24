/**
 * Group Baseline Drawer (`system_sync` Column 1, `D-048`, `D-050`, `D-063`, `D-064`, `D-069`, `D-071`, `D-072`).
 *
 * Renders the Behavior, Display, and Interface baseline sections with trait-gated
 * spec adapters (`isCatalogItemSupported`) and confirmation-guarded copy-from-Device actions.
 */

import {
  renderHourSelectRow,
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
  TOOLS_ITEMS_CATALOG,
  VIRTUAL_COLLECTION_ALL,
  VIRTUAL_COLLECTION_DEFAULTS,
  VIRTUAL_COLLECTION_UPLOADS,
  WAKE_WORD_BY_CUTOFF_KEY,
  WAKE_WORD_MODELS,
} from "../../constants.js";
import {
  CALENDAR_LOOKAHEAD_OPTIONS,
  localizedRotationLabel,
  SCREENSAVER_ROTATION_OPTIONS,
  SECURITY_PIN_POLICY_OPTIONS,
  WALLPAPER_ROTATION_OPTIONS,
} from "../../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import { isPhotoDynamic } from "../../state/photo-ops.js";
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
  formatWakeWordCutoff,
  formatWakeWordPresetOption,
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
  renderSpecRange(
    key: string,
    currentVal: unknown,
    fallbackBounds?: { min: number; max: number; step: number; unit: string; defaultVal: number },
    labelOverride?: string,
  ): TemplateResult | typeof nothing;
  renderSpecHourSelect(key: string, currentVal: unknown): TemplateResult | typeof nothing;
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
          ${formatWakeWordPresetOption(key, opt, store.tPrefOption(key, opt))}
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

function renderSpecRange(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  caps: DeviceCapabilities,
  fallbackBounds?: { min: number; max: number; step: number; unit: string; defaultVal: number },
  labelOverride?: string,
): TemplateResult | typeof nothing {
  const spec = store.entity.getPrefSpec(key);
  if (spec && !isCatalogItemSupported(spec, caps)) {
    return nothing;
  }
  const min = spec?.min ?? fallbackBounds?.min ?? 0;
  const max = spec?.max ?? fallbackBounds?.max ?? 100;
  const step = spec?.step ?? fallbackBounds?.step ?? 1;
  const unit = spec?.unit ?? fallbackBounds?.unit ?? "";
  const defNum = Number(spec?.default ?? fallbackBounds?.defaultVal ?? min);
  const numVal = Number.isFinite(Number(currentVal)) ? Number(currentVal) : defNum;
  const label = labelOverride || store.tPrefLabel(key, spec?.label);

  return renderRangeRow({
    label,
    ariaLabel: store.t("groups.for_group_aria", { label, group: group.name }),
    value: numVal,
    min,
    max,
    step,
    unit,
    is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
    formatValue: key in WAKE_WORD_BY_CUTOFF_KEY ? formatWakeWordCutoff : undefined,
    hass: store.hass,
    onCommit: (nextVal) =>
      void store.groups.updateGroupBaseline(group.id, { [key]: nextVal }),
  });
}

function renderSpecHourSelect(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  caps: DeviceCapabilities,
): TemplateResult | typeof nothing {
  const spec = store.entity.getPrefSpec(key);
  if (spec && !isCatalogItemSupported(spec, caps)) {
    return nothing;
  }
  const defNum = Number(spec?.default ?? 0);
  const numVal = Number.isFinite(Number(currentVal)) ? Number(currentVal) : defNum;
  const label = store.tPrefLabel(key, spec?.label);

  return renderHourSelectRow({
    label,
    ariaLabel: store.t("groups.for_group_aria", { label, group: group.name }),
    value: numVal,
    is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
    hass: store.hass,
    onCommit: (nextHour) =>
      void store.groups.updateGroupBaseline(group.id, { [key]: nextHour }),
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
  const gid = group.id;
  const cfg = group.device_config || {};
  const { caps } = h;
  const autoBrt = String(cfg.auto_brightness_mode || "Sun Synchronized");
  const wwMode = String(cfg.wake_word_mode || "Docked Only");
  const bleOn = Boolean(cfg.native_ble_tracking);
  const autoSw = cfg.ble_auto_switch !== undefined ? Boolean(cfg.ble_auto_switch) : bleOn;
  const vfm = Boolean(cfg.sync_device_area);
  const handoff = Boolean(cfg.area_handoff);
  const pinPolicy = String(cfg.security_pin_policy || "auto");

  return html`<details class="sub-collapsible" open>
      <summary>${store.t("groups.section_power_brightness")}</summary>
      <div class="card-content settings-list">
        ${h.renderSpecSelect("tap_to_wake", cfg.tap_to_wake)}
        ${h.renderSpecSelect("pickup_to_wake", cfg.pickup_to_wake)}
        ${h.renderSpecSelect("battery_screen_timeout", cfg.battery_screen_timeout)}
        ${h.renderSpecSelect("docked_idle_timeout", cfg.docked_idle_timeout)}
        ${h.renderSpecSelect("battery_hibernate_timeout", cfg.battery_hibernate_timeout)}
        ${h.renderSpecSelect("screensaver_mode", cfg.screensaver_mode)}
        ${h.renderSpecSelect("auto_brightness_mode", cfg.auto_brightness_mode)}
        ${autoBrt === "Disabled"
          ? h.renderSpecRange("manual_brightness", cfg.manual_brightness)
          : html`${h.renderSpecRange(
                "day_brightness",
                cfg.day_brightness,
                undefined,
                autoBrt === "Ambient Light"
                  ? store.t("dev_display.bright_brightness_label")
                  : undefined,
              )}
              ${h.renderSpecRange(
                "night_brightness",
                cfg.night_brightness,
                undefined,
                autoBrt === "Ambient Light"
                  ? store.t("dev_display.dark_brightness_label")
                  : undefined,
              )}`}
        ${autoBrt === "Time Schedule"
          ? html`${h.renderSpecHourSelect("day_start_hour", cfg.day_start_hour)}
              ${h.renderSpecHourSelect("night_start_hour", cfg.night_start_hour)}`
          : nothing}
        ${h.renderSpecSelect("notify_wake_policy", cfg.notify_wake_policy)}
        ${h.renderSpecSwitch("dnd_allow_critical", cfg.dnd_allow_critical)}
        ${h.renderSpecSelect("bedtime_display", cfg.bedtime_display)}
        ${h.renderSpecRange("bedtime_brightness", cfg.bedtime_brightness)}
        ${h.renderSpecSwitch("bedtime_mute_wake_word", cfg.bedtime_mute_wake_word)}
        ${h.renderSpecSwitch("bedtime_schedule", cfg.bedtime_schedule)}
        ${Boolean(cfg.bedtime_schedule)
          ? html`${h.renderSpecHourSelect("bedtime_start_hour", cfg.bedtime_start_hour)}
              ${h.renderSpecHourSelect("bedtime_end_hour", cfg.bedtime_end_hour)}`
          : nothing}
      </div>
    </details>

    <details class="sub-collapsible">
      <summary>${store.t("groups.section_audio_voice")}</summary>
      <div class="card-content settings-list">
        ${h.renderSpecSelect("wake_word_mode", cfg.wake_word_mode)}
        ${wwMode !== "Disabled"
          ? WAKE_WORD_MODELS.map((meta) => {
              const sensSpec = store.entity.getPrefSpec(meta.sensKey);
              const sensVal = String(
                cfg[meta.sensKey] ?? sensSpec?.default ?? "Slightly sensitive",
              );
              return html`${h.renderSpecSelect(meta.sensKey, cfg[meta.sensKey])}
                ${sensVal === "Custom"
                  ? h.renderSpecRange(meta.cutoffKey, cfg[meta.cutoffKey])
                  : nothing}`;
            })
          : nothing}
        ${h.renderSpecSwitch("wake_screen_on_assist", cfg.wake_screen_on_assist)}
        ${h.renderSpecRange("alert_volume", cfg.alert_volume)}
        ${h.renderSpecRange("volume_step_size", cfg.volume_step_size)}
        ${h.renderSpecSwitch("game_sound_effects", cfg.game_sound_effects)}
        ${bleOn && caps.is_roaming_device !== false
          ? html`${renderSwitchRow({
                label: store.tPrefLabel("sync_device_area"),
                ariaLabel: store.t("groups.for_group_aria", {
                  label: store.tPrefLabel("sync_device_area"),
                  group: group.name,
                }),
                checked: vfm,
                onChange: (checked) =>
                  void store.groups.updateGroupBaseline(gid, { sync_device_area: checked }),
              })}
              ${vfm
                ? h.renderSpecRange("area_follow_dwell_s", cfg.area_follow_dwell_s, {
                    min: 3,
                    max: 60,
                    step: 1,
                    unit: "s",
                    defaultVal: 10,
                  })
                : nothing}`
          : nothing}
        ${renderSwitchRow({
          label: store.tPrefLabel("area_handoff"),
          ariaLabel: store.t("groups.for_group_aria", {
            label: store.tPrefLabel("area_handoff"),
            group: group.name,
          }),
          checked: handoff,
          onChange: (checked) =>
            void store.groups.updateGroupBaseline(gid, { area_handoff: checked }),
        })}
      </div>
    </details>

    <details class="sub-collapsible">
      <summary>${store.t("groups.section_presence_security")}</summary>
      <div class="card-content settings-list">
        ${renderSwitchRow({
          label: store.tPrefLabel("native_ble_tracking"),
          ariaLabel: store.t("groups.for_group_aria", {
            label: store.tPrefLabel("native_ble_tracking"),
            group: group.name,
          }),
          checked: bleOn,
          onChange: (checked) =>
            void store.groups.updateGroupBaseline(gid, { native_ble_tracking: checked }),
        })}
        ${bleOn
          ? html`${renderSwitchRow({
                label: store.tPrefLabel("ble_auto_switch"),
                ariaLabel: store.t("groups.for_group_aria", {
                  label: store.tPrefLabel("ble_auto_switch"),
                  group: group.name,
                }),
                checked: autoSw,
                onChange: (checked) =>
                  void store.groups.updateGroupBaseline(gid, { ble_auto_switch: checked }),
              })}
              ${h.renderSpecSelect("ble_beacon_mode", cfg.ble_beacon_mode)}`
          : nothing}
        ${h.renderLabeledSelect(
          "security_pin_policy",
          pinPolicy,
          SECURITY_PIN_POLICY_OPTIONS.map((opt) => ({
            value: opt.value,
            label: store.tPrefOption("security_pin_policy", opt.value),
          })),
          "auto",
        )}
        ${h.renderSpecSelect("settings_access_policy", cfg.settings_access_policy)}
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
        .slice(0, 4)
    : [];
  const groupSsGridCustom = groupSsGridCams.length > 0;

  const sysWallpapers = store.state?.system_wallpapers || [];
  const photoCollections = store.state?.photo_collections || [];

  const buildCompactPoolOptions = (
    excludeDynamic: boolean,
  ): Array<{ value: string; label: string }> => {
    const photos = excludeDynamic
      ? sysWallpapers.filter((wp) => !isPhotoDynamic(wp))
      : sysWallpapers;
    return [
      { value: "off", label: store.t("groups.pool_off") },
      { value: `collection:${VIRTUAL_COLLECTION_ALL}`, label: store.t("groups.pool_all") },
      {
        value: `collection:${VIRTUAL_COLLECTION_DEFAULTS}`,
        label: store.t("groups.pool_defaults"),
      },
      {
        value: `collection:${VIRTUAL_COLLECTION_UPLOADS}`,
        label: store.t("groups.pool_uploads"),
      },
      ...photoCollections.map((c) => ({
        value: `collection:${c.id}`,
        label: store.t("groups.pool_collection_prefix", { name: c.name }),
      })),
      ...photos.map((wp) => ({
        value: `single:${wp.id}`,
        label: store.t("groups.pool_photo_prefix", { name: wp.name || wp.id }),
      })),
    ];
  };

  const wpPoolOptions = buildCompactPoolOptions(false);
  const wpPoolCurrent = encodePoolSelectValue(
    cfg.wallpaper_mode,
    cfg.wallpaper_source,
    cfg.wallpaper_collection,
  );
  const ssPoolOptions = buildCompactPoolOptions(true);
  const ssPoolCurrent = encodePoolSelectValue(
    cfg.screensaver_photo_mode,
    cfg.screensaver_photo_source,
    cfg.screensaver_photo_collection,
  );
  const rotationOptions: Array<{ value: string; label: string }> = WALLPAPER_ROTATION_OPTIONS.map(
    (o) => ({ value: String(o.value), label: localizedRotationLabel((k) => store.t(k), o.value, o.label) }),
  );
  const ssRotationOptions: Array<{ value: string; label: string }> =
    SCREENSAVER_ROTATION_OPTIONS.map((o) => ({
      value: String(o.value),
      label: localizedRotationLabel((k) => store.t(k), o.value, o.label),
    }));

  return html`<details class="sub-collapsible" open>
    <summary>${store.t("groups.section_display")}</summary>
    <div class="card-content settings-list">
      ${renderSettingsRow({
        label: store.t("groups.wallpaper_pool_label"),
        control: html`<select
          aria-label=${store.t("groups.for_group_aria", {
            label: store.t("groups.wallpaper_pool_label"),
            group: group.name,
          })}
          .value=${live(wpPoolCurrent)}
          @change=${(ev: Event) => {
            const raw = (ev.currentTarget as HTMLSelectElement).value;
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
          }}
        >
          ${wpPoolCurrent === "custom"
            ? html`<option value="custom" .selected=${live(true)} disabled>
                ${store.t("groups.pool_custom")}
              </option>`
            : nothing}
          ${wpPoolOptions.map(
            (opt) => html`<option value=${opt.value} .selected=${live(opt.value === wpPoolCurrent)}>
              ${opt.label}
            </option>`,
          )}
        </select>`,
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
              control: html`<select
                aria-label=${store.t("groups.for_group_aria", {
                  label: store.t("groups.screensaver_pool_label"),
                  group: group.name,
                })}
                .value=${live(ssPoolCurrent)}
                @change=${(ev: Event) => {
                  const raw = (ev.currentTarget as HTMLSelectElement).value;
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
                }}
              >
                ${ssPoolCurrent === "custom"
                  ? html`<option value="custom" .selected=${live(true)} disabled>
                      ${store.t("groups.pool_custom")}
                    </option>`
                  : nothing}
                ${ssPoolOptions.map(
                  (opt) => html`<option
                    value=${opt.value}
                    .selected=${live(opt.value === ssPoolCurrent)}
                  >
                    ${opt.label}
                  </option>`,
                )}
              </select>`,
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
                            mode === "custom" ? sysCamerasDisp.slice(0, 4) : [],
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
                        .slice(0, Math.min(4, sysCamerasDisp.length))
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
                                  screensaver_camera_grid_entities: cleaned.slice(0, 4),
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
            control: html`<input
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
              <span class="chip">${customHex}</span>`,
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

  return html`<details class="sub-collapsible" open>
    <summary>${store.t("groups.section_interface")}</summary>
    <div class="card-content settings-list">
      ${h.renderSpecSwitch("home_screen_enabled", cfg.home_screen_enabled)}
      ${h.renderSpecSelect(
        "start_screen",
        cfg.start_screen,
        homeScreenEnabled ? undefined : ["Home"],
      )}
      ${homeScreenEnabled ? h.renderSpecSelect("return_to_home_timeout", cfg.return_to_home_timeout) : nothing}
      ${h.renderSpecSelect("time_format", cfg.time_format)}
      ${homeScreenEnabled
        ? html`${h.renderSpecSwitch("home_show_time", cfg.home_show_time)}
            ${cfg.home_show_time !== false
              ? h.renderSpecSelect("home_clock_tap_action", cfg.home_clock_tap_action)
              : nothing}`
        : nothing}
      ${h.renderSpecSelect("clock_face", cfg.clock_face)}
      ${h.renderSpecSwitch("show_clock_seconds", cfg.show_clock_seconds)}
      ${h.renderSpecSwitch("clock_show_weather", cfg.clock_show_weather)}
      ${h.renderSpecSwitch("clock_show_alarm", cfg.clock_show_alarm)}
      ${homeScreenEnabled
        ? html`${h.renderSpecSwitch("home_show_date", cfg.home_show_date)}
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
      ${h.renderSpecSwitch("show_utc_clock", cfg.show_utc_clock)}
      ${h.renderSpecSelect("calendar_default_tab", cfg.calendar_default_tab)}
      ${h.renderLabeledSelect(
        "calendar_lookahead_days",
        snapCalendarLookaheadDays(cfg.calendar_lookahead_days ?? 30),
        lookaheadOptions,
        "30",
        true,
      )}
      ${h.renderSpecSelect("calendar_week_start", cfg.calendar_week_start)}
      ${h.renderSpecSelect("music_default_tab", cfg.music_default_tab)}
      ${h.renderSpecSelect("album_art_style", cfg.album_art_style)}
      ${h.renderSpecSelect("music_overlay_style", cfg.music_overlay_style)}
      ${h.renderSpecSelect("music_auto_open", cfg.music_auto_open)}
      ${h.renderSpecSelect("album_sort_order", cfg.album_sort_order)}
      ${h.renderSpecSelect("artist_album_sort_order", cfg.artist_album_sort_order)}
      ${h.renderSpecSelect("podcast_sort_order", cfg.podcast_sort_order)}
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
      ${h.hasLatterDevices
        ? html`${renderSettingsRow({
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
            renderSpecRange: (
              key: string,
              currentVal: unknown,
              fallbackBounds?: {
                min: number;
                max: number;
                step: number;
                unit: string;
                defaultVal: number;
              },
              labelOverride?: string,
            ) => renderSpecRange(store, group, key, currentVal, caps, fallbackBounds, labelOverride),
            renderSpecHourSelect: (key: string, currentVal: unknown) =>
              renderSpecHourSelect(store, group, key, currentVal, caps),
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

            ${renderBaselineBehaviorSection(store, group, helpers)}
            ${renderBaselineDisplaySection(store, group, helpers)}
            ${renderBaselineInterfaceSection(store, group, helpers)}

            ${latterDevices.length
              ? html`<div class="settings-list">
                  <h3 class="subsection-title">${store.t("groups.copy_from_device")}</h3>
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
          </div>`;
        })()
      : nothing}
  </details>`;
}
