/**
 * Unified Metadata-Driven Settings Renderer (`components/settings-renderer.ts`, `D-061`, `D-062`, `D-111`).
 *
 * Single declarative `renderBoundSettingRow` engine driving Device preference rows, App Config
 * modal rows, Group baseline drawers, and Batch Controls from `DEVICE_PREF_SPECS_MAP` +
 * `GROUP_ARCHETYPE_CAPABILITIES` (`studio_contract.json`), with automatic `proto_rev`/`proto_caps`
 * gating (`checkPrefProtocolSupport`) and RBAC `store.can(...)` enforcement.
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
import { localizedRotationLabel, localizedRotationOptions, tPrefLabel, tPrefOption } from "../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../lib/lit.js";
import { openPhotoPickerModalOp } from "../state/photo-ops.js";
import { checkPrefProtocolSupport, isCatalogItemSupported, type StudioStore } from "../state/store.js";
import type { DeviceCapabilities, DeviceGroup, DevicePrefItem, SharedControlItem, SystemDeviceEntry } from "../types.js";
import {
  defaultLocaleTimeFormat,
  entityLabel,
  fmtNumber,
  formatCatalogEntityLabel,
  formatWakeWordCutoff,
  formatWakeWordPresetOption,
  hassFirstWeekday,
  isValidHexColor,
  parseBoolPref,
} from "../utils/format.js";
import { isDeviceTime24h } from "./controls/aria-helpers.js";
import { type ComboboxOptionItem, renderEntityCombobox } from "./controls/combobox.js";
import {
  renderHourSelectControl,
  renderHourSelectRow,
  renderRangeControl,
  renderRangeRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "./controls/rows.js";

function deriveMembersHasImu(members: readonly SystemDeviceEntry[]): boolean | undefined {
  if (!members.length) return undefined;
  const hasImu = members.some((m) => m.has_imu === true);
  const noImu = members.some((m) => m.has_imu === false);
  return hasImu && !noImu ? true : !hasImu && noImu ? false : undefined;
}

export function deriveGroupCapabilities(group: DeviceGroup, members: readonly SystemDeviceEntry[]): DeviceCapabilities {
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
      ...(typeof archetype.has_battery === "boolean" ? { has_battery: archetype.has_battery } : {}),
      ...(typeof archetype.has_ble_beacon === "boolean" ? { has_ble_beacon: archetype.has_ble_beacon } : {}),
      ...(typeof archetype.is_roaming_device === "boolean" ? { is_roaming_device: archetype.is_roaming_device } : {}),
      ...(typeof derivedHwJpeg === "boolean" ? { hw_jpeg: derivedHwJpeg } : {}),
      ...(typeof archetype.grid_cols === "number" ? { grid_cols: archetype.grid_cols } : {}),
      ...(typeof archetype.grid_rows === "number" ? { grid_rows: archetype.grid_rows } : {}),
    };
  }
  if (members.length > 0) {
    const isRound = members.some((m) => typeof m.is_round === "boolean") ? members.some((m) => m.is_round === true) : undefined;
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

export type SettingRowBinding =
  | {
      kind: "device";
      pref?: DevicePrefItem | undefined;
      domId?: string | undefined;
      idPrefix?: string | undefined;
      caps?: DeviceCapabilities | undefined;
      excludeOptions?: readonly string[] | undefined;
      fallbackValue?: unknown;
      optionLabel?: ((opt: string) => string) | undefined;
      optionDisabled?: ((opt: string) => boolean) | undefined;
    }
  | {
      kind: "group";
      group: DeviceGroup;
      caps: DeviceCapabilities;
      currentVal?: unknown;
      excludeOptions?: readonly string[] | undefined;
      extraGate?: boolean | undefined;
    }
  | {
      kind: "batch";
      control: SharedControlItem;
      curState: string;
      mixed: boolean;
      staged: boolean;
      statusBadge?: TemplateResult | typeof nothing | undefined;
      formatOptionLabel?: ((opt: string) => string) | undefined;
      controlOnly?: boolean | undefined;
    };

export interface BoundSettingRowOptions {
  rowId?: string | undefined;
  label?: string | undefined;
  description?: string | undefined;
  binding: SettingRowBinding;
}

export function renderBoundSettingRow(
  store: StudioStore,
  key: string,
  opts: BoundSettingRowOptions,
): TemplateResult | typeof nothing {
  const { binding } = opts;
  const overlay = store.localeOverlay;
  const spec = DEVICE_PREF_SPECS_MAP[key];

  if (binding.kind === "batch") {
    const fc = binding.control;
    const disabled = !store.can("groups.write");
    const badge = binding.statusBadge ?? nothing;
    const label = opts.label || store.tPrefLabel(key, entityLabel(fc.name));
    const fmtOpt =
      binding.formatOptionLabel ?? ((opt: string) => formatWakeWordPresetOption(key, opt, tPrefOption(key, opt, overlay)));
    let ctrlTpl: TemplateResult | null = null;

    if (fc.domain === "select" && fc.options?.length) {
      const filtered = fc.options.filter((o) => !(key === "camera_default_view" && o === "pinned"));
      if (filtered.length > 0) {
        const isMixed = binding.mixed && !binding.staged;
        const selectVal = isMixed ? "__mixed__" : binding.curState;
        const needsFallback = !isMixed && Boolean(selectVal) && !filtered.includes(selectVal);
        ctrlTpl = html`${badge}
          <select
            aria-label=${label}
            ?disabled=${disabled}
            .value=${live(selectVal)}
            @change=${(ev: Event) => {
              const val = (ev.currentTarget as HTMLSelectElement).value;
              if (val !== "__mixed__" && key) store.groups.stageBatchSetting(key, val);
            }}
          >
            ${isMixed ? html`<option value="__mixed__" .selected=${live(true)} disabled>${store.t("batch.mixed_badge")}</option>` : nothing}
            ${needsFallback ? html`<option value=${selectVal} .selected=${live(true)} disabled>${fmtOpt(selectVal)}</option>` : nothing}
            ${filtered.map((opt) => html`<option value=${opt} .selected=${live(!isMixed && opt === binding.curState)}>${fmtOpt(opt)}</option>`)}
          </select>`;
      }
    } else if (fc.domain === "switch") {
      ctrlTpl = html`${badge}
        <input
          type="checkbox"
          role="switch"
          aria-label=${label}
          ?disabled=${disabled}
          .checked=${live(!binding.mixed && binding.curState === "on")}
          @change=${(ev: Event) => {
            if (key) store.groups.stageBatchSetting(key, (ev.currentTarget as HTMLInputElement).checked);
          }}
          class="switch"
        />`;
    } else if (fc.domain === "number") {
      const min = fc.min ?? 0;
      const max = fc.max ?? 100;
      const step = fc.step ?? 1;
      const numVal = Number.isFinite(Number(binding.curState)) ? Number(binding.curState) : min;
      const is24h = defaultLocaleTimeFormat(store.hass).startsWith("24");
      const fmtVal =
        key in WAKE_WORD_BY_CUTOFF_KEY
          ? formatWakeWordCutoff
          : key === "screensaver_brightness"
            ? (v: number) => (v <= 0 ? store.t("common.auto") : `${fmtNumber(v, store.hass, 0)}%`)
            : undefined;
      ctrlTpl =
        fc.unit === ":00"
          ? html`${badge}${renderHourSelectControl({
              ariaLabel: label,
              value: numVal,
              is24h,
              disabled,
              hass: store.hass,
              mixed: binding.mixed && !binding.staged,
              mixedLabel: store.t("batch.mixed_badge"),
              onCommit: (raw) => key && store.groups.stageBatchSetting(key, raw),
            })}`
          : html`${badge}${renderRangeControl({
              ariaLabel: label,
              value: numVal,
              min,
              max,
              step,
              unit: fc.unit,
              is24h,
              disabled,
              formatValue: fmtVal,
              hass: store.hass,
              onCommit: (raw) => key && store.groups.stageBatchSetting(key, raw),
            })}`;
    }
    if (!ctrlTpl) return nothing;
    return binding.controlOnly ? ctrlTpl : renderSettingsRow({ id: opts.rowId, label, description: opts.description, control: ctrlTpl });
  }

  if (binding.kind === "group") {
    if (binding.extraGate === false || (spec && !isCatalogItemSupported(spec, binding.caps))) return nothing;
    const dom = spec?.domain ?? "switch";
    const label = opts.label || store.tPrefLabel(key, spec?.label);
    const ariaLabel = store.t("groups.for_group_aria", { label, group: binding.group.name });
    const disabled = !store.can("groups.write");

    if (dom === "switch") {
      const checked = binding.currentVal !== undefined && binding.currentVal !== null ? Boolean(binding.currentVal) : Boolean(spec?.default ?? true);
      return renderSwitchRow({
        label,
        ariaLabel,
        disabled,
        checked,
        onChange: (next) => void store.groups.updateGroupBaseline(binding.group.id, { [key]: next }),
      });
    }
    if (!spec) return nothing;
    const rawOptions = spec.options || [];
    const options = binding.excludeOptions?.length ? rawOptions.filter((opt) => !binding.excludeOptions!.includes(opt)) : rawOptions;
    if (!options.length) return nothing;
    const specDef = String(spec.default ?? options[0]);
    const fallbackVal = options.includes(specDef) ? specDef : String(options[0]);
    const cur = typeof binding.currentVal === "string" && options.includes(binding.currentVal) ? binding.currentVal : fallbackVal;
    return renderSettingsRow({
      id: opts.rowId,
      label,
      description: opts.description,
      control: html`<select
        aria-label=${ariaLabel}
        ?disabled=${disabled}
        .value=${live(cur)}
        @change=${(ev: Event) => void store.groups.updateGroupBaseline(binding.group.id, { [key]: (ev.currentTarget as HTMLSelectElement).value })}
      >
        ${options.map((opt) => html`<option value=${opt} .selected=${live(opt === cur)}>${store.tPrefOption(key, opt)}</option>`)}
      </select>`,
    });
  }

  const pref = binding.pref ?? store.entity.getPref(key);
  const caps = binding.caps ?? store.state?.capabilities;
  if ((!pref && (!spec || !isCatalogItemSupported(spec, caps))) || (spec && binding.caps && !isCatalogItemSupported(spec, binding.caps))) {
    return nothing;
  }
  const controlId = binding.domId || `${binding.idPrefix ?? "cfg-"}${key}`;
  const protoCheck = checkPrefProtocolSupport(
    { min_protocol_rev: pref?.min_protocol_rev ?? spec?.min_protocol_rev, required_cap: pref?.required_cap ?? spec?.required_cap },
    store.state?.live,
    overlay,
  );
  const disabled = !protoCheck.supported || !store.can("devices.write");
  const description = protoCheck.hint ? (opts.description ? `${opts.description} (${protoCheck.hint})` : protoCheck.hint) : opts.description;
  const label = opts.label || tPrefLabel(key, pref?.label || spec?.label || entityLabel(key), overlay);
  const dom = pref?.domain ?? spec?.domain ?? "select";
  const rawVal =
    pref !== undefined
      ? pref.value
      : store.state?.config?.[key] !== undefined
        ? store.state.config[key]
        : binding.fallbackValue !== undefined
          ? binding.fallbackValue
          : key === "time_format"
            ? defaultLocaleTimeFormat(store.hass)
            : key === "calendar_week_start"
              ? hassFirstWeekday(store.hass)
              : spec?.default;

  if (dom === "switch") {
    const isOn = typeof rawVal === "boolean" ? rawVal : parseBoolPref(rawVal, Boolean(spec?.default ?? true));
    return renderSettingsRow({
      id: opts.rowId,
      label,
      forId: controlId,
      description,
      control: html`<input
        type="checkbox"
        id=${controlId}
        role="switch"
        ?disabled=${disabled}
        .checked=${live(isOn)}
        @change=${(ev: Event) => store.entity.stageDeviceSetting(key, (ev.currentTarget as HTMLInputElement).checked, controlId)}
        class="switch"
      />`,
    });
  }

  if (dom === "select") {
    const baseOptions = pref?.options?.length ? pref.options : spec?.options || [];
    const options = binding.excludeOptions?.length ? baseOptions.filter((o) => !binding.excludeOptions!.includes(o)) : baseOptions;
    if (!options.length && !pref) return nothing;
    const rawStr = String(rawVal ?? "");
    const st = !pref && options.length > 0 && (!rawStr || !options.includes(rawStr)) ? String(options[0] ?? rawStr) : rawStr;
    const fmtOpt = binding.optionLabel ?? ((opt: string) => formatWakeWordPresetOption(key, opt, tPrefOption(key, opt, overlay)));
    return renderSettingsRow({
      id: opts.rowId,
      label,
      forId: controlId,
      description,
      control: html`<select
        id=${controlId}
        ?disabled=${disabled}
        .value=${live(st)}
        @change=${(ev: Event) => store.entity.stageDeviceSetting(key, (ev.currentTarget as HTMLSelectElement).value, controlId)}
      >
        ${!options.includes(st) && st !== "" ? html`<option value=${st} .selected=${live(true)} disabled>${fmtOpt(st)}</option>` : nothing}
        ${options.map((opt) => html`<option value=${opt} ?disabled=${Boolean(binding.optionDisabled?.(opt))} .selected=${live(opt === st)}>${fmtOpt(opt)}</option>`)}
      </select>`,
    });
  }

  if (dom === "number") {
    const min = pref?.min ?? spec?.min ?? 0;
    const max = pref?.max ?? spec?.max ?? 100;
    const step = pref?.step ?? spec?.step ?? 1;
    const unit = pref?.unit ?? spec?.unit ?? "";
    const numVal = Number.isFinite(Number(rawVal)) ? Number(rawVal) : min;
    if (unit === ":00") {
      return renderHourSelectRow({
        id: controlId,
        label,
        description,
        value: numVal,
        is24h: isDeviceTime24h(store),
        disabled,
        hass: store.hass,
        onCommit: (raw) => store.entity.stageDeviceSetting(key, raw, controlId),
      });
    }
    if (max - min <= 250) {
      return renderSettingsRow({
        id: opts.rowId,
        label,
        forId: controlId,
        description,
        control: renderRangeControl({
          id: controlId,
          value: numVal,
          min,
          max,
          step,
          unit,
          is24h: isDeviceTime24h(store),
          disabled,
          formatValue: key in WAKE_WORD_BY_CUTOFF_KEY ? formatWakeWordCutoff : undefined,
          hass: store.hass,
          onCommit: (raw) => store.entity.stageDeviceSetting(key, raw, controlId),
        }),
      });
    }
    return renderSettingsRow({
      id: opts.rowId,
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
            if (Number.isFinite(raw)) store.entity.stageDeviceSetting(key, raw, controlId);
          }}
        />
        ${unit ? html`<span class="help-text">${unit}</span>` : nothing}`,
    });
  }
  return nothing;
}

export interface UnifiedDevicePrefRowOptions {
  rowId?: string | undefined;
  labelOverride?: string | undefined;
  description?: string | undefined;
  idPrefix?: string | undefined;
}

export function renderUnifiedDevicePrefRow(
  store: StudioStore,
  pref: DevicePrefItem,
  opts?: UnifiedDevicePrefRowOptions,
): TemplateResult | typeof nothing {
  return renderBoundSettingRow(store, pref.key, {
    rowId: opts?.rowId,
    label: opts?.labelOverride,
    description: opts?.description,
    binding: { kind: "device", pref, idPrefix: opts?.idPrefix },
  });
}

export function renderUnifiedGroupSelect(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  caps: DeviceCapabilities,
  excludeOptions?: readonly string[],
): TemplateResult | typeof nothing {
  return renderBoundSettingRow(store, key, { binding: { kind: "group", group, caps, currentVal, excludeOptions } });
}

export function renderUnifiedGroupSwitch(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  caps: DeviceCapabilities,
  extraGate = true,
): TemplateResult | typeof nothing {
  return renderBoundSettingRow(store, key, { binding: { kind: "group", group, caps, currentVal, extraGate } });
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

export function renderUnifiedBatchPrimitiveControl(ctx: UnifiedBatchPrimitiveContext): TemplateResult | null {
  const res = renderBoundSettingRow(ctx.store, ctx.prefKey, {
    label: ctx.label,
    binding: {
      kind: "batch",
      control: ctx.fc,
      curState: ctx.curState,
      mixed: ctx.mixed,
      staged: ctx.staged,
      statusBadge: ctx.statusBadge,
      formatOptionLabel: ctx.formatOptionLabel,
      controlOnly: true,
    },
  });
  return res === nothing ? null : res;
}

export function renderUnifiedGroupLabeledSelect(
  store: StudioStore,
  group: DeviceGroup,
  key: string,
  currentVal: unknown,
  options: ReadonlyArray<{ value: string; label: string }>,
  defaultVal: string,
  asNumber = false,
): TemplateResult {
  const curStr = currentVal !== undefined && currentVal !== null ? String(currentVal) : defaultVal;
  const hasOption = options.some((o) => o.value === curStr);
  const isOutOfBand = !hasOption && currentVal !== undefined && currentVal !== null && curStr !== "";
  const cur = hasOption || isOutOfBand ? curStr : defaultVal;
  const fallbackLabel =
    isOutOfBand && key.endsWith("_cycle_minutes") && Number.isFinite(Number(cur))
      ? localizedRotationLabel(
          (k, vars) => store.t(k, vars),
          Number(cur),
          store.t("dev_display.rot_custom_minutes", { minutes: fmtNumber(Number(cur), store.hass, 0) }),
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
        void store.groups.updateGroupBaseline(group.id, { [key]: asNumber ? Number(raw) || 0 : raw });
      }}
    >
      ${isOutOfBand ? html`<option value=${cur} .selected=${live(true)} disabled>${fallbackLabel}</option>` : nothing}
      ${options.map((opt) => html`<option value=${opt.value} .selected=${live(opt.value === cur)}>${opt.label}</option>`)}
    </select>`,
  });
}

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
  const activeSet = new Set((typeof currentVal === "string" ? currentVal : defaultCsv).split(",").map((s) => s.trim()).filter(Boolean));
  const label = store.tPrefLabel(key);
  const canWriteGroups = store.can("groups.write");

  const toggleTok = (tok: string): void => {
    const next = new Set(activeSet);
    if (next.has(tok)) {
      const visibleActiveCount = Array.from(activeSet).filter((t) => supportedTokens.has(t)).length;
      if (next.size <= minRequired || (supportedTokens.has(tok) && visibleActiveCount <= minRequired)) {
        const msgKey = key === "tools_items" ? "common.keep_one_tool_enabled" : key === "games_items" ? "common.keep_one_game_enabled" : "common.keep_one_category_enabled";
        store.showToast(store.t(msgKey), true);
        return;
      }
      next.delete(tok);
    } else {
      next.add(tok);
    }
    void store.groups.updateGroupBaseline(group.id, {
      [key]: catalog.map((c) => c.token).filter((t) => next.has(t)).join(","),
    });
  };

  return renderSettingsRow({
    label,
    stacked: true,
    control: html`<div role="group" aria-label=${store.t("groups.for_group_aria", { label, group: group.name })} class="pill-list">
      ${supportedCatalog.map((item) => {
        const on = activeSet.has(item.token);
        return html`<span class="pill ${on ? "enabled" : ""}">
          <button type="button" aria-pressed=${on ? "true" : "false"} ?disabled=${!canWriteGroups} @click=${() => toggleTok(item.token)} class="pill-toggle">${item.label}</button>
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
  if ((mode === "single" || !mode) && src) return `single:${src}`;
  return "off";
}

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
  const canWriteGroups = store.can("groups.write");

  const options: ComboboxOptionItem[] = [];
  if (currentVal === "custom") options.push({ id: "custom", name: store.t("groups.pool_custom") });
  else if (currentVal.startsWith("single:")) {
    const pid = currentVal.slice(7);
    options.push({ id: currentVal, name: store.t("groups.pool_photo_prefix", { name: store.photoKnownMetaCache.get(pid)?.name || pid }) });
  }
  options.push(
    { id: "off", name: store.t("groups.pool_off") },
    { id: `collection:${VIRTUAL_COLLECTION_ALL}`, name: store.t("groups.pool_all") },
    { id: `collection:${VIRTUAL_COLLECTION_DEFAULTS}`, name: store.t("groups.pool_defaults") },
    { id: `collection:${VIRTUAL_COLLECTION_UPLOADS}`, name: store.t("groups.pool_uploads") },
    ...(store.state?.photo_collections || []).map((c) => ({ id: `collection:${c.id}`, name: store.t("groups.pool_collection_prefix", { name: c.name }) })),
  );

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
          const patch = raw.startsWith("collection:")
            ? { [modeKey]: "collection", [colKey]: raw.slice(11), [srcKey]: "" }
            : raw.startsWith("single:")
              ? { [modeKey]: "single", [srcKey]: raw.slice(7), [colKey]: "" }
              : { [modeKey]: "off", [srcKey]: "", [colKey]: "" };
          void store.groups.updateGroupBaseline(gid, patch);
        },
      })}
      <button
        type="button"
        ?disabled=${!canWriteGroups}
        @click=${() => {
          const modeRaw = String(cfg[modeKey] || "off");
          const srcRaw = String(cfg[srcKey] || "");
          const colRaw = String(cfg[colKey] || VIRTUAL_COLLECTION_ALL);
          const idsRaw = Array.isArray(cfg[idsKey]) ? (cfg[idsKey] as string[]) : [];
          openPhotoPickerModalOp(store, target, {
            groupId: gid,
            initialMode: modeRaw === "collection" ? "collection" : "photos",
            initialCollectionId: colRaw || VIRTUAL_COLLECTION_ALL,
            initialSelectedIds: modeRaw === "custom" ? idsRaw : srcRaw ? [srcRaw] : [],
          });
        }}
        class="btn btn-secondary btn-compact"
      >${store.t("photo_picker.choose_photo_btn")}</button>
    </div>`,
  });
}

export function renderUnifiedGroupScreensaverBrightness(store: StudioStore, group: DeviceGroup): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const canWriteGroups = store.can("groups.write");
  const rawSsBri = Number(cfg.screensaver_brightness ?? 0);
  const ssBriVal = Number.isFinite(rawSsBri) && rawSsBri >= 1 ? Math.min(100, Math.max(1, Math.round(rawSsBri))) : 0;
  const ssAutoBrightness = ssBriVal === 0;
  const autoLabel = store.t("dev_display.screensaver_auto_brightness_label");
  return html`${renderSwitchRow({
      label: autoLabel,
      ariaLabel: store.t("groups.for_group_aria", { label: autoLabel, group: group.name }),
      disabled: !canWriteGroups,
      checked: ssAutoBrightness,
      onChange: (checked) => void store.groups.updateGroupBaseline(gid, { screensaver_brightness: checked ? 0 : 20 }),
    })}
    ${!ssAutoBrightness
      ? renderRangeRow({
          label: store.tPrefLabel("screensaver_brightness"),
          ariaLabel: store.t("groups.for_group_aria", { label: store.tPrefLabel("screensaver_brightness"), group: group.name }),
          disabled: !canWriteGroups,
          value: ssBriVal,
          min: 1,
          max: 100,
          step: 1,
          unit: "%",
          is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
          hass: store.hass,
          onCommit: (nextVal) => void store.groups.updateGroupBaseline(gid, { screensaver_brightness: nextVal }),
        })
      : nothing}`;
}

export function renderUnifiedGroupCameraScreensaverRows(store: StudioStore, group: DeviceGroup, caps: DeviceCapabilities): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const canWriteGroups = store.can("groups.write");
  const layout = String(cfg.screensaver_camera_layout ?? "grid") === "single" ? "single" : "grid";
  const sysCameras = store.state?.system_config?.camera_entities || [];
  const camConfigs = store.state?.system_config?.camera_configs || {};
  const camCatalog = new Map((store.state?.catalog?.cameras || []).map((c) => [c.id, c]));
  const camLabel = (entityId: string): string =>
    String(camConfigs[entityId]?.label || "").trim() || formatCatalogEntityLabel(camCatalog.get(entityId)?.name, entityId);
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

  return html`${renderBoundSettingRow(store, "screensaver_camera_layout", {
      binding: { kind: "group", group, caps, currentVal: cfg.screensaver_camera_layout },
    })}
    ${layout === "single" && sysCameras.length > 0
      ? renderSelectRow({
          label: store.t("groups.screensaver_camera_entity_label"),
          ariaLabel: store.t("groups.for_group_aria", { label: store.t("groups.screensaver_camera_entity_label"), group: group.name }),
          disabled: !canWriteGroups,
          value: singleCam,
          rawOptions: [
            { value: "", label: store.t("dev_display.screensaver_camera_single_auto") },
            ...sysCameras.map((id) => ({ value: id, label: camLabel(id) })),
          ],
          onChange: (val) => void store.groups.updateGroupBaseline(gid, { screensaver_camera_entity: val }),
        })
      : nothing}
    ${layout === "grid" && sysCameras.length > 1
      ? html`${renderSelectRow({
            label: store.t("groups.screensaver_camera_grid_label"),
            ariaLabel: store.t("groups.for_group_aria", { label: store.t("groups.screensaver_camera_grid_label"), group: group.name }),
            disabled: !canWriteGroups,
            value: gridCustom ? "custom" : "auto",
            rawOptions: [
              { value: "auto", label: store.t("dev_display.screensaver_camera_grid_auto") },
              { value: "custom", label: store.t("dev_display.screensaver_camera_grid_custom") },
            ],
            onChange: (mode) =>
              void store.groups.updateGroupBaseline(gid, {
                screensaver_camera_grid_entities: mode === "custom" ? sysCameras.slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max) : [],
              }),
          })}
          ${gridCustom
            ? slotKeys.slice(0, Math.min(PROTOCOL_LIMITS.screensaver_camera_grid_max, sysCameras.length)).map((slotKey, slotIdx) => {
                const slotVal = gridCams[slotIdx] || "";
                const otherPicks = new Set(gridCams.filter((_, i) => i !== slotIdx));
                return renderSelectRow({
                  label: store.t(slotKey),
                  ariaLabel: store.t("groups.for_group_aria", { label: store.t(slotKey), group: group.name }),
                  disabled: !canWriteGroups,
                  value: slotVal,
                  rawOptions: [
                    ...(slotIdx > 0 ? [{ value: "", label: store.t("dev_display.screensaver_camera_slot_empty") }] : []),
                    ...sysCameras.map((id) => ({ value: id, label: camLabel(id), disabled: otherPicks.has(id) })),
                  ],
                  onChange: (picked) => {
                    const nextSlots = [...gridCams];
                    while (nextSlots.length <= slotIdx) nextSlots.push("");
                    nextSlots[slotIdx] = picked;
                    const cleaned = nextSlots.filter((id, i, a) => id && sysCameras.includes(id) && a.indexOf(id) === i);
                    void store.groups.updateGroupBaseline(gid, {
                      screensaver_camera_grid_entities: cleaned.slice(0, PROTOCOL_LIMITS.screensaver_camera_grid_max),
                    });
                  },
                });
              })
            : nothing}`
      : nothing}
    ${renderBoundSettingRow(store, "screensaver_camera_clock", {
      binding: { kind: "group", group, caps, currentVal: cfg.screensaver_camera_clock },
    })}`;
}

export function renderUnifiedGroupCustomColorRow(store: StudioStore, group: DeviceGroup): TemplateResult {
  const gid = group.id;
  const cfg = group.device_config || {};
  const canWriteGroups = store.can("groups.write");
  const rawCustomHex = typeof cfg.theme_color_hex === "string" ? cfg.theme_color_hex : null;
  const customHex = isValidHexColor(rawCustomHex) ? String(rawCustomHex).toUpperCase() : "#3898FF";
  return renderSettingsRow({
    label: store.tPrefLabel("theme_color_hex"),
    control: html`<div class="color-inline-group">
      <input
        type="color"
        aria-label=${store.t("groups.for_group_aria", { label: store.tPrefLabel("theme_color_hex"), group: group.name })}
        ?disabled=${!canWriteGroups}
        .value=${live(customHex)}
        @change=${(ev: Event) => {
          const raw = (ev.currentTarget as HTMLInputElement).value.toUpperCase();
          if (isValidHexColor(raw)) void store.groups.updateGroupBaseline(gid, { theme_color_hex: raw });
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
            void store.groups.updateGroupBaseline(gid, { theme_color_hex: raw });
          } else {
            el.value = customHex;
          }
        }}
      />
    </div>`,
  });
}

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
      @change=${(ev: Event) => onChange(Number((ev.currentTarget as HTMLSelectElement).value) || 0)}
    >
      ${!hasMatch
        ? html`<option value=${String(value)} .selected=${live(true)} disabled>
            ${localizedRotationLabel((k, vars) => store.t(k, vars), value, store.t("dev_display.rot_custom_minutes", { minutes: fmtNumber(value, store.hass, 0) }))}
          </option>`
        : nothing}
      ${options.map((opt) => html`<option value=${String(opt.value)} .selected=${live(opt.value === value)}>${opt.label}</option>`)}
    </select>`,
  });
}
