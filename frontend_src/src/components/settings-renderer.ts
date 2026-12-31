/**
 * Unified Metadata-Driven Settings Renderer (`components/settings-renderer.ts`, `D-061`, `D-062`, `D-111`).
 *
 * Single rendering engine driving Device preference rows, Group baseline drawers,
 * and Batch Controls from `DEVICE_PREF_SPECS_MAP` + `GROUP_ARCHETYPE_CAPABILITIES` (`studio_contract.json`),
 * with `proto_rev`/`proto_caps` gating (`checkPrefProtocolSupport`) and RBAC `store.can(...)` checks.
 */

import {
  type CatalogItem,
  DEVICE_PREF_SPECS_MAP,
  GROUP_ARCHETYPE_CAPABILITIES,
  PROTOCOL_LIMITS,
  VIRTUAL_COLLECTION_ALL,
  VIRTUAL_COLLECTION_DEFAULTS,
  VIRTUAL_COLLECTION_UPLOADS,
  WAKE_WORD_BY_CUTOFF_KEY,
} from "../constants.js";
import {
  localizedCalendarLookaheadOptions,
  localizedRotationLabel,
  localizedRotationOptions,
  tPrefLabel,
  tPrefOption,
} from "../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../lib/lit.js";
import {
  checkPrefProtocolSupport,
  isCatalogItemSupported,
  type StudioStore,
} from "../state/store.js";
import type {
  DeviceCapabilities,
  DeviceGroup,
  DevicePrefItem,
  SharedControlItem,
  SystemDeviceEntry,
} from "../types.js";
import {
  defaultLocaleTimeFormat,
  entityLabel,
  fmtNumber,
  formatCatalogEntityLabel,
  formatWakeWordCutoff,
  formatWakeWordPresetOption,
  isValidHexColor,
  snapCalendarLookaheadDays,
} from "../utils/format.js";
import { isDeviceTime24h } from "./controls/aria-helpers.js";
import {
  renderHourSelectControl,
  renderHourSelectRow,
  renderRangeControl,
  renderRangeRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "./controls/rows.js";
import {
  type ComboboxOptionItem,
  renderEntityCombobox,
} from "./controls/combobox.js";

function deriveMembersHasImu(members: readonly SystemDeviceEntry[]): boolean | undefined {
  if (members.length === 0) return undefined;
  const hasImu = members.some((m) => m.has_imu === true);
  const noImu = members.some((m) => m.has_imu === false);
  return hasImu && !noImu ? true : !hasImu && noImu ? false : undefined;
}

/**
 * Derive capability flags for a Device Group strictly from `studio_contract.json`'s
 * `GROUP_ARCHETYPE_CAPABILITIES` table and live group member traits (zero hardcoded group IDs).
 */
export function deriveGroupCapabilities(
  group: DeviceGroup,
  members: readonly SystemDeviceEntry[],
): DeviceCapabilities {
  const archetype = GROUP_ARCHETYPE_CAPABILITIES[group.id];
  if (archetype) {
    const derivedImu = archetype.has_imu === null ? deriveMembersHasImu(members) : archetype.has_imu;
    const derivedHwJpeg =
      archetype.hw_jpeg === null
        ? members.length > 0
          ? members.some((m) => m.hw_jpeg === true)
          : (archetype.default_hw_jpeg ?? true)
        : archetype.hw_jpeg;
    return {
      ...(typeof archetype.is_round === "boolean" ? { is_round: archetype.is_round } : {}),
      ...(derivedImu !== undefined ? { has_imu: derivedImu } : {}),
      ...(typeof archetype.has_battery === "boolean"
        ? { has_battery: archetype.has_battery }
        : {}),
      ...(typeof archetype.has_ble_beacon === "boolean"
        ? { has_ble_beacon: archetype.has_ble_beacon }
        : {}),
      ...(typeof archetype.is_roaming_device === "boolean"
        ? { is_roaming_device: archetype.is_roaming_device }
        : {}),
      ...(typeof derivedHwJpeg === "boolean" ? { hw_jpeg: derivedHwJpeg } : {}),
      ...(typeof archetype.grid_cols === "number" ? { grid_cols: archetype.grid_cols } : {}),
      ...(typeof archetype.grid_rows === "number" ? { grid_rows: archetype.grid_rows } : {}),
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

function combineDescriptionWithHint(
  description: string | undefined,
  hint: string | undefined,
): string | undefined {
  if (!hint) return description;
  return description ? `${description} (${hint})` : hint;
}

export interface UnifiedDevicePrefRowOptions {
  rowId?: string | undefined;
  labelOverride?: string | undefined;
  description?: string | undefined;
  idPrefix?: string | undefined;
}

/**
 * Render a single Device preference control row with automatic protocol-rev / capability gating
 * (`checkPrefProtocolSupport`) and RBAC `devices.write` enforcement.
 */
export function renderUnifiedDevicePrefRow(
  store: StudioStore,
  pref: DevicePrefItem,
  opts?: UnifiedDevicePrefRowOptions,
): TemplateResult | typeof nothing {
  const idPrefix = opts?.idPrefix ?? "cfg-";
  const controlId = `${idPrefix}${pref.key}`;
  const overlay = store.localeOverlay;
  const spec = DEVICE_PREF_SPECS_MAP[pref.key];
  const protoCheck = checkPrefProtocolSupport(
    {
      min_protocol_rev: pref.min_protocol_rev ?? spec?.min_protocol_rev,
      required_cap: pref.required_cap ?? spec?.required_cap,
    },
    store.state?.live,
    overlay,
  );
  const canWrite = store.can("devices.write");
  const disabled = !protoCheck.supported || !canWrite;
  const description = combineDescriptionWithHint(opts?.description, protoCheck.hint);
  const label =
    opts?.labelOverride ||
    tPrefLabel(pref.key, pref.label || entityLabel(pref.key), overlay);
  const dom = pref.domain;
  const val = pref.value;

  if (dom === "switch") {
    const isOn = Boolean(val);
    return renderSettingsRow({
      id: opts?.rowId,
      label,
      forId: controlId,
      description,
      control: html`<input
        type="checkbox"
        id=${controlId}
        role="switch"
        ?disabled=${disabled}
        .checked=${live(isOn)}
        @change=${(ev: Event) => {
          const checked = (ev.currentTarget as HTMLInputElement).checked;
          store.entity.stageDeviceSetting(pref.key, checked, controlId);
        }}
        class="switch"
      />`,
    });
  }

  if (dom === "select") {
    const options = pref.options || [];
    const st = String(val ?? "");
    const hasCurrentOpt = options.includes(st);
    return renderSettingsRow({
      id: opts?.rowId,
      label,
      forId: controlId,
      description,
      control: html`<select
        id=${controlId}
        ?disabled=${disabled}
        .value=${live(st)}
        @change=${(ev: Event) => {
          const nextVal = (ev.currentTarget as HTMLSelectElement).value;
          store.entity.stageDeviceSetting(pref.key, nextVal, controlId);
        }}
      >
        ${!hasCurrentOpt && st !== ""
          ? html`<option value=${st} .selected=${live(true)} disabled>
              ${formatWakeWordPresetOption(pref.key, st, tPrefOption(pref.key, st, overlay))}
            </option>`
          : nothing}
        ${options.map(
          (opt) =>
            html`<option value=${opt} .selected=${live(opt === st)}>
              ${formatWakeWordPresetOption(pref.key, opt, tPrefOption(pref.key, opt, overlay))}
            </option>`,
        )}
      </select>`,
    });
  }

  if (dom === "number") {
    const min = pref.min ?? 0;
    const max = pref.max ?? 100;
    const step = pref.step ?? 1;
    const numVal = Number.isFinite(Number(val)) ? Number(val) : min;
    if (pref.unit === ":00") {
      return renderHourSelectRow({
        id: controlId,
        label,
        description,
        value: numVal,
        is24h: isDeviceTime24h(store),
        disabled,
        hass: store.hass,
        onCommit: (raw) => store.entity.stageDeviceSetting(pref.key, raw, controlId),
      });
    }
    if (max - min <= 250) {
      return renderSettingsRow({
        label,
        forId: controlId,
        description,
        control: renderRangeControl({
          id: controlId,
          value: numVal,
          min,
          max,
          step,
          unit: pref.unit,
          is24h: isDeviceTime24h(store),
          disabled,
          formatValue: pref.key in WAKE_WORD_BY_CUTOFF_KEY ? formatWakeWordCutoff : undefined,
          hass: store.hass,
          onCommit: (raw) => store.entity.stageDeviceSetting(pref.key, raw, controlId),
        }),
      });
    }
    return renderSettingsRow({
      label,
      forId: controlId,
      description,
      control: html`<input
          type="number"
          id=${controlId}
          min=${String(min)}
          max=${String(max)}
          step=${String(step)}
          ?disabled=${disabled}
          .value=${focusSafe(String(numVal))}
          @change=${(ev: Event) => {
            const raw = Number((ev.currentTarget as HTMLInputElement).value);
            if (Number.isFinite(raw)) {
              store.entity.stageDeviceSetting(pref.key, raw, controlId);
            }
          }}
        />
        ${pref.unit ? html`<span class="help-text">${pref.unit}</span>` : nothing}`,
    });
  }

  return nothing;
}

/**
 * Render a schema-driven Group Baseline `<select>` preference row.
 */
export function renderUnifiedGroupSelect(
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
  const disabled = !store.can("groups.write");
  return renderSettingsRow({
    label,
    control: html`<select
      aria-label=${store.t("groups.for_group_aria", { label, group: group.name })}
      ?disabled=${disabled}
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

/**
 * Render a schema-driven Group Baseline switch preference row.
 */
export function renderUnifiedGroupSwitch(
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
    disabled: !store.can("groups.write"),
    checked,
    onChange: (next) => void store.groups.updateGroupBaseline(group.id, { [key]: next }),
  });
}

/**
 * Render a labeled `<select>` row for Group Baseline controls with localized out-of-band fallback.
 */
export function renderUnifiedGroupLabeledSelect(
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
          (k, vars) => store.t(k, vars),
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
      ?disabled=${!store.can("groups.write")}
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

/**
 * Render a schema-driven Group Baseline multi-select pill list with trait filtering and RBAC gating.
 */
export function renderUnifiedGroupPills(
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
  const canWriteGroups = store.can("groups.write");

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
            ?disabled=${!canWriteGroups}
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

function encodeGroupPoolValue(modeVal: unknown, sourceVal: unknown, colVal: unknown): string {
  const mode = String(modeVal || "");
  const src = String(sourceVal || "");
  const col = String(colVal || "");
  if (mode === "custom") return "custom";
  if (mode === "collection" && col) return `collection:${col}`;
  if (mode === "single" && src) return `single:${src}`;
  if (!mode && src) return `single:${src}`;
  return "off";
}

/**
 * Render a unified Group Baseline photo pool combobox + picker trigger row (`wallpaper` or `screensaver`)
 * with RBAC `groups.write` enforcement.
 */
export function renderUnifiedGroupPhotoPoolRow(
  store: StudioStore,
  group: DeviceGroup,
  target: "group_wallpaper" | "group_screensaver",
): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const isSs = target === "group_screensaver";
  const label = store.t(isSs ? "groups.screensaver_pool_label" : "groups.wallpaper_pool_label");
  const modeKey = isSs ? "screensaver_photo_mode" : "wallpaper_mode";
  const srcKey = isSs ? "screensaver_photo_source" : "wallpaper_source";
  const colKey = isSs ? "screensaver_photo_collection" : "wallpaper_collection";
  const idsKey = isSs ? "screensaver_photo_ids" : "wallpaper_favorites";
  const currentVal = encodeGroupPoolValue(cfg[modeKey], cfg[srcKey], cfg[colKey]);
  const photoCollections = store.state?.photo_collections || [];
  const canWriteGroups = store.can("groups.write");

  const options: ComboboxOptionItem[] = [];
  if (currentVal === "custom") {
    options.push({ id: "custom", name: store.t("groups.pool_custom") });
  } else if (currentVal.startsWith("single:")) {
    const pid = currentVal.slice(7);
    const cached = store.photoKnownMetaCache.get(pid);
    options.push({
      id: currentVal,
      name: store.t("groups.pool_photo_prefix", { name: cached?.name || pid }),
    });
  }
  options.push(
    { id: "off", name: store.t("groups.pool_off") },
    { id: `collection:${VIRTUAL_COLLECTION_ALL}`, name: store.t("groups.pool_all") },
    { id: `collection:${VIRTUAL_COLLECTION_DEFAULTS}`, name: store.t("groups.pool_defaults") },
    { id: `collection:${VIRTUAL_COLLECTION_UPLOADS}`, name: store.t("groups.pool_uploads") },
    ...photoCollections.map((c) => ({
      id: `collection:${c.id}`,
      name: store.t("groups.pool_collection_prefix", { name: c.name }),
    })),
  );

  const openPicker = (): void => {
    const modeRaw = String(cfg[modeKey] || "off");
    const srcRaw = String(cfg[srcKey] || "");
    const colRaw = String(cfg[colKey] || VIRTUAL_COLLECTION_ALL);
    const idsRaw = Array.isArray(cfg[idsKey]) ? (cfg[idsKey] as string[]) : [];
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

  return renderSettingsRow({
    label,
    control: html`<div class="input-action-row">
      ${renderEntityCombobox({
        id: `grp-${gid}-${isSs ? "screensaver" : "wallpaper"}-pool`,
        value: currentVal,
        options,
        ariaLabel: store.t("groups.for_group_aria", { label, group: group.name }),
        allowClear: false,
        disabled: !canWriteGroups,
        maxResults: 80,
        host: store.host,
        overlay: store.localeOverlay,
        onChange: (raw) => {
          if (raw === "custom") return;
          if (raw.startsWith("collection:")) {
            void store.groups.updateGroupBaseline(gid, {
              [modeKey]: "collection",
              [colKey]: raw.slice(11),
              [srcKey]: "",
            });
          } else if (raw.startsWith("single:")) {
            void store.groups.updateGroupBaseline(gid, {
              [modeKey]: "single",
              [srcKey]: raw.slice(7),
              [colKey]: "",
            });
          } else {
            void store.groups.updateGroupBaseline(gid, {
              [modeKey]: "off",
              [srcKey]: "",
              [colKey]: "",
            });
          }
        },
      })}
      <button
        type="button"
        ?disabled=${!canWriteGroups}
        @click=${openPicker}
        class="btn btn-secondary btn-compact"
      >
        ${store.t("photo_picker.choose_photo_btn")}
      </button>
    </div>`,
  });
}

/**
 * Render unified Group Baseline screensaver brightness switch + slider with RBAC gating.
 */
export function renderUnifiedGroupScreensaverBrightness(
  store: StudioStore,
  group: DeviceGroup,
): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const canWriteGroups = store.can("groups.write");
  const rawSsBri = Number(cfg.screensaver_brightness ?? 0);
  const ssBriVal =
    Number.isFinite(rawSsBri) && rawSsBri >= 1
      ? Math.min(100, Math.max(1, Math.round(rawSsBri)))
      : 0;
  const ssAutoBrightness = ssBriVal === 0;
  return html`${renderSwitchRow({
      label: store.t("dev_display.screensaver_auto_brightness_label"),
      ariaLabel: store.t("groups.for_group_aria", {
        label: store.t("dev_display.screensaver_auto_brightness_label"),
        group: group.name,
      }),
      disabled: !canWriteGroups,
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
          disabled: !canWriteGroups,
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
}

/**
 * Render unified Group Baseline camera screensaver single/grid selectors with RBAC gating.
 */
export function renderUnifiedGroupCameraScreensaverRows(
  store: StudioStore,
  group: DeviceGroup,
  caps: DeviceCapabilities,
): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const canWriteGroups = store.can("groups.write");
  const layout =
    String(cfg.screensaver_camera_layout ?? "Grid") === "Single" ? "Single" : "Grid";
  const sysCameras = store.state?.system_config?.camera_entities || [];
  const camConfigs = store.state?.system_config?.camera_configs || {};
  const camCatalog = new Map((store.state?.catalog?.cameras || []).map((c) => [c.id, c]));
  const camLabel = (entityId: string): string => {
    const customLbl = String(camConfigs[entityId]?.label || "").trim();
    return customLbl || formatCatalogEntityLabel(camCatalog.get(entityId)?.name, entityId);
  };
  const singleRaw = String(cfg.screensaver_camera_entity || "").trim();
  const singleCam = sysCameras.includes(singleRaw) ? singleRaw : "";
  const gridCams = Array.isArray(cfg.screensaver_camera_grid_entities)
    ? cfg.screensaver_camera_grid_entities
        .map((c) => String(c || "").trim())
        .filter((id, idx, arr) => id && sysCameras.includes(id) && arr.indexOf(id) === idx)
        .slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max)
    : [];
  const gridCustom = gridCams.length > 0;
  const slotKeys = [
    "dev_display.screensaver_camera_slot_0",
    "dev_display.screensaver_camera_slot_1",
    "dev_display.screensaver_camera_slot_2",
    "dev_display.screensaver_camera_slot_3",
  ] as const;

  return html`${renderUnifiedGroupSelect(
      store,
      group,
      "screensaver_camera_layout",
      cfg.screensaver_camera_layout,
      caps,
    )}
    ${layout === "Single" && sysCameras.length > 0
      ? renderSelectRow({
          label: store.t("groups.screensaver_camera_entity_label"),
          ariaLabel: store.t("groups.for_group_aria", {
            label: store.t("groups.screensaver_camera_entity_label"),
            group: group.name,
          }),
          disabled: !canWriteGroups,
          value: singleCam,
          rawOptions: [
            { value: "", label: store.t("dev_display.screensaver_camera_single_auto") },
            ...sysCameras.map((id) => ({ value: id, label: camLabel(id) })),
          ],
          onChange: (val) =>
            void store.groups.updateGroupBaseline(gid, { screensaver_camera_entity: val }),
        })
      : nothing}
    ${layout === "Grid" && sysCameras.length > 1
      ? html`${renderSelectRow({
            label: store.t("groups.screensaver_camera_grid_label"),
            ariaLabel: store.t("groups.for_group_aria", {
              label: store.t("groups.screensaver_camera_grid_label"),
              group: group.name,
            }),
            disabled: !canWriteGroups,
            value: gridCustom ? "custom" : "auto",
            rawOptions: [
              { value: "auto", label: store.t("dev_display.screensaver_camera_grid_auto") },
              { value: "custom", label: store.t("dev_display.screensaver_camera_grid_custom") },
            ],
            onChange: (mode) =>
              void store.groups.updateGroupBaseline(gid, {
                screensaver_camera_grid_entities:
                  mode === "custom"
                    ? sysCameras.slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max)
                    : [],
              }),
          })}
          ${gridCustom
            ? slotKeys
                .slice(0, Math.min(PROTOCOL_LIMITS.screensaver_camera_grid_max, sysCameras.length))
                .map((slotKey, slotIdx) => {
                  const slotVal = gridCams[slotIdx] || "";
                  const otherPicks = new Set(gridCams.filter((_, i) => i !== slotIdx));
                  return renderSelectRow({
                    label: store.t(slotKey),
                    ariaLabel: store.t("groups.for_group_aria", {
                      label: store.t(slotKey),
                      group: group.name,
                    }),
                    disabled: !canWriteGroups,
                    value: slotVal,
                    rawOptions: [
                      ...(slotIdx > 0
                        ? [{ value: "", label: store.t("dev_display.screensaver_camera_slot_empty") }]
                        : []),
                      ...sysCameras.map((id) => ({
                        value: id,
                        label: camLabel(id),
                        disabled: otherPicks.has(id),
                      })),
                    ],
                    onChange: (picked) => {
                      const nextSlots = [...gridCams];
                      while (nextSlots.length <= slotIdx) nextSlots.push("");
                      nextSlots[slotIdx] = picked;
                      const cleaned: string[] = [];
                      for (const id of nextSlots) {
                        if (id && sysCameras.includes(id) && !cleaned.includes(id)) {
                          cleaned.push(id);
                        }
                      }
                      void store.groups.updateGroupBaseline(gid, {
                        screensaver_camera_grid_entities: cleaned.slice(
                          0,
                          PROTOCOL_LIMITS.screensaver_camera_grid_max,
                        ),
                      });
                    },
                  });
                })
            : nothing}`
      : nothing}
    ${renderUnifiedGroupSwitch(
      store,
      group,
      "screensaver_camera_clock",
      cfg.screensaver_camera_clock,
      caps,
    )}`;
}

/**
 * Render unified Group Baseline custom accent hex color picker + input row with RBAC gating.
 */
export function renderUnifiedGroupCustomColorRow(
  store: StudioStore,
  group: DeviceGroup,
): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const canWriteGroups = store.can("groups.write");
  const rawCustomHex =
    typeof cfg.device_custom_color === "string" ? cfg.device_custom_color : null;
  const customHex = isValidHexColor(rawCustomHex)
    ? String(rawCustomHex).toUpperCase()
    : "#3898FF";
  return renderSettingsRow({
    label: store.tPrefLabel("device_custom_color"),
    control: html`<div class="color-inline-group">
      <input
        type="color"
        aria-label=${store.t("groups.for_group_aria", {
          label: store.tPrefLabel("device_custom_color"),
          group: group.name,
        })}
        ?disabled=${!canWriteGroups}
        .value=${live(customHex)}
        @change=${(ev: Event) => {
          const raw = (ev.currentTarget as HTMLInputElement).value.toUpperCase();
          if (isValidHexColor(raw)) {
            void store.groups.updateGroupBaseline(gid, { device_custom_color: raw });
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
        ?disabled=${!canWriteGroups}
        .value=${focusSafe(customHex)}
        @change=${(ev: Event) => {
          const el = ev.currentTarget as HTMLInputElement;
          const raw = el.value.trim().toUpperCase();
          if (isValidHexColor(raw)) {
            el.value = raw;
            void store.groups.updateGroupBaseline(gid, { device_custom_color: raw });
          } else {
            el.value = customHex;
          }
        }}
      />
    </div>`,
  });
}

/**
 * Shared localized rotation interval `<select>` row (Wallpaper & Screensaver).
 */
export function renderRotationSelectRow(opts: {
  store: StudioStore;
  rowId?: string;
  controlId: string;
  label: string;
  value: number;
  values: ReadonlyArray<number>;
  disabled?: boolean;
  onChange: (minutes: number) => void;
}): TemplateResult {
  const { store, rowId, controlId, label, value, values, disabled, onChange } = opts;
  const options = localizedRotationOptions((k, vars) => store.t(k, vars), values);
  const hasMatch = options.some((opt) => opt.value === value);
  return renderSettingsRow({
    ...(rowId ? { id: rowId } : {}),
    label,
    forId: controlId,
    control: html`<select
      id=${controlId}
      ?disabled=${Boolean(disabled)}
      .value=${live(String(value))}
      @change=${(ev: Event) =>
        onChange(Number((ev.currentTarget as HTMLSelectElement).value) || 0)}
    >
      ${!hasMatch
        ? html`<option value=${String(value)} .selected=${live(true)} disabled>
            ${localizedRotationLabel(
              (k, vars) => store.t(k, vars),
              value,
              store.t("dev_display.rot_custom_minutes", {
                minutes: fmtNumber(value, store.hass, 0),
              }),
            )}
          </option>`
        : nothing}
      ${options.map(
        (opt) => html`<option
          value=${String(opt.value)}
          .selected=${live(opt.value === value)}
        >
          ${opt.label}
        </option>`,
      )}
    </select>`,
  });
}

export interface UnifiedBatchPrimitiveContext {
  store: StudioStore;
  fc: SharedControlItem;
  prefKey: string;
  label: string;
  curState: string;
  mixed: boolean;
  staged: boolean;
  statusBadge: TemplateResult | typeof nothing;
  formatOptionLabel: (opt: string) => string;
}

/**
 * Shared metadata-driven primitive renderer for Batch Controls (`select`, `switch`, `number`,
 * `calendar_lookahead_days`) so Batch Controls and Device/Group controls share identical
 * formatting, bounds, and RBAC gating.
 */
export function renderUnifiedBatchPrimitiveControl(
  ctx: UnifiedBatchPrimitiveContext,
): TemplateResult | null {
  const { store, fc, prefKey, label, curState, mixed, staged, statusBadge, formatOptionLabel } =
    ctx;
  const disabled = !store.can("groups.write");

  if (fc.domain === "select" && fc.options && fc.options.length) {
    const filteredOptions = fc.options.filter((opt) => {
      if (prefKey === "camera_default_view" && opt === "Pinned") return false;
      return true;
    });
    if (!filteredOptions.length) return null;
    const selectValue = mixed && !staged ? "__mixed__" : curState;
    const needsFallbackOpt =
      !(mixed && !staged) && Boolean(selectValue) && !filteredOptions.includes(selectValue);
    return html`${statusBadge}
      <select
        aria-label=${label}
        ?disabled=${disabled}
        .value=${live(selectValue)}
        @change=${(ev: Event) => {
          const val = (ev.currentTarget as HTMLSelectElement).value;
          if (val !== "__mixed__" && prefKey) {
            store.groups.stageBatchSetting(prefKey, val);
          }
        }}
      >
        ${mixed && !staged
          ? html`<option value="__mixed__" .selected=${live(true)} disabled>
              ${store.t("batch.mixed_badge")}
            </option>`
          : nothing}
        ${needsFallbackOpt
          ? html`<option value=${selectValue} .selected=${live(true)} disabled>
              ${formatOptionLabel(selectValue)}
            </option>`
          : nothing}
        ${filteredOptions.map((opt) => {
          const optText = formatOptionLabel(opt);
          return html`<option
            value=${opt}
            .selected=${live(!(mixed && !staged) && opt === curState)}
          >
            ${optText}
          </option>`;
        })}
      </select>`;
  }

  if (fc.domain === "switch") {
    const checked = !mixed && curState === "on";
    return html`${statusBadge}
      <input
        type="checkbox"
        role="switch"
        aria-label=${label}
        ?disabled=${disabled}
        .checked=${live(checked)}
        @change=${(ev: Event) => {
          if (prefKey) {
            store.groups.stageBatchSetting(
              prefKey,
              (ev.currentTarget as HTMLInputElement).checked,
            );
          }
        }}
        class="switch"
      />`;
  }

  if (fc.domain === "number" && prefKey === "calendar_lookahead_days") {
    const snapped = String(snapCalendarLookaheadDays(curState));
    const selectValue = mixed && !staged ? "__mixed__" : snapped;
    const lookaheadOpts = localizedCalendarLookaheadOptions((k, vars) => store.t(k, vars));
    return html`${statusBadge}
      <select
        aria-label=${label}
        ?disabled=${disabled}
        .value=${live(selectValue)}
        @change=${(ev: Event) => {
          const raw = (ev.currentTarget as HTMLSelectElement).value;
          if (raw !== "__mixed__" && prefKey) {
            store.groups.stageBatchSetting(prefKey, Number(raw) || 30);
          }
        }}
      >
        ${mixed && !staged
          ? html`<option value="__mixed__" .selected=${live(true)} disabled>
              ${store.t("batch.mixed_badge")}
            </option>`
          : nothing}
        ${lookaheadOpts.map((opt) => {
          const valStr = String(opt.value);
          return html`<option
            value=${valStr}
            .selected=${live(!(mixed && !staged) && valStr === snapped)}
          >
            ${store.t("dev_display.cal_days", { days: fmtNumber(opt.value, store.hass, 0) })}
          </option>`;
        })}
      </select>`;
  }

  if (fc.domain === "number") {
    const min = fc.min ?? 0;
    const max = fc.max ?? 100;
    const step = fc.step ?? 1;
    const numVal = Number.isFinite(Number(curState)) ? Number(curState) : min;
    const formatRangeValue =
      prefKey in WAKE_WORD_BY_CUTOFF_KEY
        ? formatWakeWordCutoff
        : prefKey === "screensaver_brightness"
          ? (v: number) =>
              v <= 0 ? store.t("common.auto") : `${fmtNumber(v, store.hass, 0)}%`
          : undefined;
    return fc.unit === ":00"
      ? html`${statusBadge}
          ${renderHourSelectControl({
            ariaLabel: label,
            value: numVal,
            is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
            disabled,
            hass: store.hass,
            mixed: mixed && !staged,
            mixedLabel: store.t("batch.mixed_badge"),
            onCommit: (raw) => {
              if (prefKey) store.groups.stageBatchSetting(prefKey, raw);
            },
          })}`
      : html`${statusBadge}
          ${renderRangeControl({
            ariaLabel: label,
            value: numVal,
            min,
            max,
            step,
            unit: fc.unit,
            is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
            disabled,
            formatValue: formatRangeValue,
            hass: store.hass,
            onCommit: (raw) => {
              if (prefKey) store.groups.stageBatchSetting(prefKey, raw);
            },
          })}`;
  }

  return null;
}
