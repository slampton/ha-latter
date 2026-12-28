/**
 * Staged Batch Controls Card (`system_sync` Column 2, `D-050`, `D-055`, `D-064`).
 * - Stages edits in `store.groups.batchDraft` & `Mixed`-safe `store.groups.batchPillDrafts`
 * - Action bar with **Apply to N Devices** (`requestApplyBatchDraft`) + **Reset** (`resetBatchDraft`)
 *   and automatic `Custom` detachment note when grouped Devices are targeted
 */

import {
  type ComboboxOptionItem,
  renderCard,
  renderEntityCombobox,
  renderHourSelectControl,
  renderRangeControl,
  renderSettingsRow,
} from "../../components/controls.js";
import { WAKE_WORD_BY_CUTOFF_KEY } from "../../constants.js";
import {
  CALENDAR_LOOKAHEAD_OPTIONS,
  localizedRotationLabel,
  type StudioTranslationKey,
} from "../../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type {
  DeviceGroup,
  SharedControlItem,
  SystemDeviceEntry,
} from "../../types.js";
import {
  defaultLocaleTimeFormat,
  entityLabel,
  fmtNumber,
  formatWakeWordCutoff,
  formatWakeWordPresetOption,
  isValidHexColor,
  snapCalendarLookaheadDays,
} from "../../utils/format.js";

const BATCH_CATEGORY_META: ReadonlyArray<{
  id: string;
  labelKey: StudioTranslationKey;
}> = [
  { id: "display", labelKey: "batch.cat_display" },
  { id: "interface", labelKey: "batch.cat_interface" },
  { id: "audio", labelKey: "batch.cat_audio" },
  { id: "power", labelKey: "batch.cat_power" },
  { id: "presence", labelKey: "batch.cat_presence" },
  { id: "system", labelKey: "batch.cat_system" },
];

const BATCH_SUBGROUP_LABELS: Readonly<Record<string, StudioTranslationKey>> = {
  brightness: "batch.sub_brightness",
  screensaver: "batch.sub_screensaver",
  colors_wallpapers: "batch.sub_colors_wallpapers",
  voice_visuals: "batch.sub_voice_visuals",
  home_screen: "batch.sub_home_screen",
  clock_time: "batch.sub_clock_time",
  calendar: "batch.sub_calendar",
  music: "batch.sub_music",
  cameras: "batch.sub_cameras",
  weather_sky: "batch.sub_weather_sky",
  apps_launchers: "batch.sub_apps_launchers",
  voice_assistant: "batch.sub_voice_assistant",
  wake_word_sensitivity: "batch.sub_wake_word_sensitivity",
  sound_playback: "batch.sub_sound_playback",
  sleep_wake: "batch.sub_sleep_wake",
  dnd_notifications: "batch.sub_dnd_notifications",
  bedtime: "batch.sub_bedtime",
  area_tracking: "batch.sub_area_tracking",
  security: "batch.sub_security",
};

function shouldShowBatchCutoffControl(
  store: StudioStore,
  cutoffCtrl: SharedControlItem,
  systemControls: readonly SharedControlItem[],
): boolean {
  const prefKey = cutoffCtrl.pref_key || "";
  const meta = WAKE_WORD_BY_CUTOFF_KEY[prefKey];
  if (!meta) return true;
  if (store.batchDraft.has(prefKey)) return true;
  const sensCtrl = systemControls.find((c) => c.pref_key === meta.sensKey);
  if (!sensCtrl) return false;
  const sensEff = store.groups.getEffectiveBatchValue(sensCtrl);
  if (sensEff.staged) return sensEff.value === "Custom";
  if (!sensEff.mixed) return sensEff.value === "Custom";
  return store.groups
    .filteredControlTargets(sensCtrl)
    .some((target) => String(target.state) === "Custom");
}

function formatBatchSelectOptionLabel(
  store: StudioStore,
  prefKey: string,
  opt: string,
  optLabels: Readonly<Record<string, string>>,
): string {
  if (prefKey === "wallpaper_cycle_minutes" || prefKey === "screensaver_cycle_minutes") {
    const mins = Number(opt);
    if (Number.isFinite(mins)) {
      return localizedRotationLabel(
        (k) => store.t(k),
        mins,
        optLabels[opt] ||
          store.t("dev_display.rot_custom_minutes", {
            minutes: fmtNumber(mins, store.hass, 0),
          }),
      );
    }
  }
  if (prefKey === "device_remote_group") {
    if (opt === "area_auto" || opt === "") return store.t("groups.remote_match_area");
    if (opt === "all") return store.t("groups.remote_all_system");
    if (opt.startsWith("group:")) {
      const rgId = opt.slice(6);
      const rg = (store.state?.system_config?.remote_groups || []).find((g) => g.id === rgId);
      return rg
        ? store.t("groups.remote_group_prefix", { name: rg.name })
        : optLabels[opt] || store.t("dialogs.remote_missing_group", { id: rgId });
    }
  }
  const translated = prefKey ? store.tPrefOption(prefKey, opt) : opt;
  const baseText = translated !== opt ? translated : optLabels[opt] || translated;
  return prefKey ? formatWakeWordPresetOption(prefKey, opt, baseText) : baseText;
}

function renderBatchControlRow(
  store: StudioStore,
  fc: SharedControlItem,
  systemControls: readonly SharedControlItem[],
): TemplateResult | typeof nothing {
  const targets = store.groups.filteredControlTargets(fc);
  if (!targets.length) return nothing;
  const prefKey = fc.pref_key || "";
  if (
    prefKey in WAKE_WORD_BY_CUTOFF_KEY &&
    !shouldShowBatchCutoffControl(store, fc, systemControls)
  ) {
    return nothing;
  }

  const eff = store.groups.getEffectiveBatchValue(fc);
  const { value: curState, mixed, staged } = eff;
  const autoBrtCtrl =
    prefKey === "day_brightness" || prefKey === "night_brightness"
      ? systemControls.find((c) => c.pref_key === "auto_brightness_mode")
      : undefined;
  const autoBrtEff = autoBrtCtrl ? store.groups.getEffectiveBatchValue(autoBrtCtrl) : null;
  const isUnanimousAmbient = Boolean(
    autoBrtEff && (autoBrtEff.staged || !autoBrtEff.mixed) && autoBrtEff.value === "Ambient Light",
  );
  const label =
    isUnanimousAmbient && prefKey === "day_brightness"
      ? store.t("dev_display.bright_brightness_label")
      : isUnanimousAmbient && prefKey === "night_brightness"
        ? store.t("dev_display.dark_brightness_label")
        : prefKey
          ? store.tPrefLabel(prefKey, entityLabel(fc.name))
          : entityLabel(fc.name);
  const secTitle = entityLabel(fc.section_title || fc.section);
  const baseDesc =
    targets.length === 1
      ? store.t("batch.row_meta_one", { section: secTitle })
      : store.t("batch.row_meta_many", {
          section: secTitle,
          count: fmtNumber(targets.length, store.hass, 0),
        });
  const extraHint =
    prefKey === "screensaver_brightness"
      ? ` • ${store.t("batch.screensaver_auto_brightness_hint")}`
      : "";
  const desc = mixed
    ? `${baseDesc}${extraHint} • ${store.t("batch.mixed_hint")}`
    : `${baseDesc}${extraHint}`;
  const optLabels = fc.option_labels || {};

  const statusBadge = staged
    ? html`<span class="chip chip-primary">${store.t("batch.staged_badge")}</span>`
    : mixed
      ? html`<span class="chip chip-warning">${store.t("batch.mixed_badge")}</span>`
      : nothing;

  let control: TemplateResult;
  if (
    fc.domain === "select" &&
    (prefKey === "wallpaper_source" || prefKey === "screensaver_photo_source")
  ) {
    const excludeDynamic = prefKey === "screensaver_photo_source";
    const seenIds = new Set<string>();
    const comboOptions: ComboboxOptionItem[] = [
      { id: "__off__", name: optLabels[""] || store.t("groups.pool_off") },
    ];
    for (const opt of fc.options || []) {
      if (!opt || seenIds.has(opt)) continue;
      seenIds.add(opt);
      comboOptions.push({
        id: opt,
        name: formatBatchSelectOptionLabel(store, prefKey, opt, optLabels),
      });
    }
    if (curState && !seenIds.has(curState)) {
      seenIds.add(curState);
      const cached = store.photoKnownMetaCache.get(curState);
      comboOptions.push({ id: curState, name: cached?.name || curState });
    }
    const comboValue = mixed && !staged ? "" : curState ? curState : "__off__";
    control = html`<div class="input-action-row">
      ${statusBadge}
      ${renderEntityCombobox({
        id: `batch-ctrl-${prefKey}`,
        value: comboValue,
        options: comboOptions,
        ariaLabel: label,
        placeholder:
          mixed && !staged
            ? store.t("batch.mixed_badge")
            : optLabels[""] || store.t("groups.pool_off"),
        allowClear: false,
        maxResults: 80,
        host: store.host,
        overlay: store.localeOverlay,
        onChange: (val) => {
          store.groups.stageBatchSetting(prefKey, val === "__off__" ? "" : val);
        },
      })}
      <button
        type="button"
        @click=${() =>
          store.entity.openPhotoPickerModal(
            excludeDynamic ? "batch_screensaver" : "batch_wallpaper",
            {
              singleOnly: true,
              batchKey: prefKey,
              initialSelectedIds: curState ? [curState] : [],
            },
          )}
        class="btn btn-secondary btn-compact"
      >
        ${store.t("photo_picker.choose_photo_btn")}
      </button>
    </div>`;
  } else if (fc.domain === "select" && fc.options && fc.options.length) {
    const filteredOptions = fc.options.filter((opt) => {
      if (prefKey === "camera_default_view" && opt === "Pinned") return false;
      return true;
    });
    if (!filteredOptions.length) return nothing;
    const selectValue = mixed && !staged ? "__mixed__" : curState;
    const needsFallbackOpt =
      !(mixed && !staged) && Boolean(selectValue) && !filteredOptions.includes(selectValue);
    control = html`${statusBadge}
      <select
        aria-label=${label}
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
              ${formatBatchSelectOptionLabel(store, prefKey, selectValue, optLabels)}
            </option>`
          : nothing}
        ${filteredOptions.map((opt) => {
          const optText = formatBatchSelectOptionLabel(store, prefKey, opt, optLabels);
          return html`<option
            value=${opt}
            .selected=${live(!(mixed && !staged) && opt === curState)}
          >
            ${optText}
          </option>`;
        })}
      </select>`;
  } else if (fc.domain === "switch") {
    const checked = !mixed && curState === "on";
    control = html`${statusBadge}
      <input
        type="checkbox"
        role="switch"
        aria-label=${label}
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
  } else if (fc.domain === "number" && prefKey === "calendar_lookahead_days") {
    const snapped = String(snapCalendarLookaheadDays(curState));
    const selectValue = mixed && !staged ? "__mixed__" : snapped;
    control = html`${statusBadge}
      <select
        aria-label=${label}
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
        ${CALENDAR_LOOKAHEAD_OPTIONS.map((opt) => {
          const valStr = String(opt.value);
          return html`<option
            value=${valStr}
            .selected=${live(!(mixed && !staged) && valStr === snapped)}
          >
            ${store.t("dev_display.cal_days", { days: fmtNumber(opt.value, store.hass, 0) })}
          </option>`;
        })}
      </select>`;
  } else if (fc.domain === "number") {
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
    control =
      fc.unit === ":00"
        ? html`${statusBadge}
            ${renderHourSelectControl({
              ariaLabel: label,
              value: numVal,
              is24h: defaultLocaleTimeFormat(store.hass).startsWith("24"),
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
              formatValue: formatRangeValue,
              hass: store.hass,
              onCommit: (raw) => {
                if (prefKey) store.groups.stageBatchSetting(prefKey, raw);
              },
            })}`;
  } else if (fc.domain === "color") {
    const hexVal = isValidHexColor(curState) ? curState.toUpperCase() : "#3898FF";
    control = html`${statusBadge}
      <div class="color-inline-group">
        <input
          type="color"
          aria-label=${label}
          .value=${live(hexVal)}
          @change=${(ev: Event) =>
            store.groups.stageBatchColor(fc, (ev.currentTarget as HTMLInputElement).value)}
        />
        <input
          type="text"
          maxlength="7"
          placeholder=${mixed && !staged ? store.t("batch.mixed_badge") : "#RRGGBB"}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          aria-label=${store.t("dialogs.cw_hex_aria")}
          .value=${focusSafe(mixed && !staged ? "" : hexVal)}
          @change=${(ev: Event) => {
            const el = ev.currentTarget as HTMLInputElement;
            const raw = el.value.trim().toUpperCase();
            if (isValidHexColor(raw)) {
              el.value = raw;
              store.groups.stageBatchColor(fc, raw);
            } else {
              el.value = mixed && !staged ? "" : hexVal;
            }
          }}
        />
      </div>`;
  } else if (fc.domain === "pills" && fc.options && fc.options.length) {
    const pillStates = store.groups.getEffectiveBatchPillStates(fc);
    const hasAnyStaged = pillStates.some((p) => p.staged);
    const hasAnyMixed = pillStates.some((p) => p.state === "mixed");
    const pillBadge = hasAnyStaged
      ? html`<span class="chip chip-primary">${store.t("batch.staged_badge")}</span>`
      : hasAnyMixed
        ? html`<span class="chip chip-warning">${store.t("batch.mixed_badge")}</span>`
        : nothing;

    control = html`<div role="group" aria-label=${label} class="pill-list">
      ${pillBadge}
      ${pillStates.map((pill) => {
        const isOn = pill.state === "on";
        const isMixed = pill.state === "mixed";
        const pillText = isMixed
          ? store.t("batch.mixed_pill_suffix", { label: pill.label })
          : pill.label;
        return html`<span class="pill ${isOn ? "enabled" : ""}">
          <button
            type="button"
            aria-pressed=${isMixed ? "mixed" : isOn ? "true" : "false"}
            @click=${() => store.groups.stageBatchPillToggle(fc, pill.token)}
            class="pill-toggle"
          >
            ${pillText}
          </button>
        </span>`;
      })}
    </div>`;
  } else {
    control = html`${statusBadge}
      <span class="chip">${mixed ? store.t("batch.mixed_badge") : curState}</span>`;
  }

  return renderSettingsRow({
    label,
    description: desc,
    stacked: fc.domain === "pills",
    control,
  });
}

function renderGroupedBatchControls(
  store: StudioStore,
  controls: readonly SharedControlItem[],
  systemControls: readonly SharedControlItem[],
): TemplateResult[] {
  const buckets: Array<{ subgroup: string; rows: TemplateResult[] }> = [];
  const bySubgroup = new Map<string, { subgroup: string; rows: TemplateResult[] }>();

  for (const fc of controls) {
    const row = renderBatchControlRow(store, fc, systemControls);
    if (row === nothing) continue;
    const subId = String(fc.subgroup || "").trim();
    let bucket = bySubgroup.get(subId);
    if (!bucket) {
      bucket = { subgroup: subId, rows: [] };
      bySubgroup.set(subId, bucket);
      buckets.push(bucket);
    }
    bucket.rows.push(row);
  }

  return buckets.map((bucket) => {
    const labelKey = bucket.subgroup ? BATCH_SUBGROUP_LABELS[bucket.subgroup] : undefined;
    return html`<div class="settings-list">
      ${labelKey ? html`<h3 class="subsection-title">${store.t(labelKey)}</h3>` : nothing}
      ${bucket.rows}
    </div>`;
  });
}

function requestBatchListPush(
  store: StudioStore,
  sourceSubentryId: string,
  latterDevices: readonly SystemDeviceEntry[],
  matchingCount: number,
  selectedTargetName: string,
  copyKeys: string[],
  listLabel: string,
): void {
  if (matchingCount <= 1) {
    void store.groups.applyBatchCopyFromDevice(sourceSubentryId, copyKeys);
    return;
  }
  const srcDev = latterDevices.find((d) => d.subentry_id === sourceSubentryId);
  const devTitle = srcDev?.title || sourceSubentryId;
  store.openConfirm({
    kind: "batch_copy_list",
    title: store.t("batch.confirm_push_list_title", {
      listLabel,
      target: selectedTargetName,
    }),
    consequence: store.t("batch.confirm_push_list_body", {
      listLabel,
      device: devTitle,
    }),
    confirmLabel: store.t("batch.confirm_push_list_confirm"),
    danger: false,
    blastRadiusCount: matchingCount,
    onConfirm: async () => {
      await store.groups.applyBatchCopyFromDevice(sourceSubentryId, copyKeys);
    },
  });
}

export function renderBatchControlsCard(
  store: StudioStore,
  groups: readonly DeviceGroup[],
  latterDevices: readonly SystemDeviceEntry[],
  systemControls: readonly SharedControlItem[],
): TemplateResult {
  const validTargetFilters = new Set<string>([
    "all",
    "online",
    "roaming",
    "stationary",
    "group:custom",
    ...groups.map((g) => `group:${g.id}`),
  ]);
  const activeFilter = validTargetFilters.has(store.batchTargetFilter || "all")
    ? store.batchTargetFilter || "all"
    : "all";
  const activeCat = store.batchCategoryFilter || "all";

  const selectedTargetName =
    activeFilter === "all"
      ? store.t("batch.all_latter_devices")
      : activeFilter === "online"
        ? store.t("batch.online_devices")
        : activeFilter === "roaming"
          ? store.t("batch.roaming_devices")
          : activeFilter === "stationary"
            ? store.t("batch.stationary_devices")
            : activeFilter === "group:custom"
              ? store.t("common.custom")
              : groups.find((g) => `group:${g.id}` === activeFilter)?.name ||
                activeFilter.replace(/^group:/, "");

  const matchingDevs = store.groups.matchingBatchDevices();
  const validCopyIds = new Set(latterDevices.map((d) => d.subentry_id));
  const batchCopySrc = validCopyIds.has(store.batchCopySourceSubentryId)
    ? store.batchCopySourceSubentryId
    : validCopyIds.has(store.activeSubentryId)
      ? store.activeSubentryId
      : latterDevices[0]?.subentry_id || "";

  const draftCount = store.groups.batchDraftCount;
  const hasDraft = store.groups.hasBatchDraft;
  const detachCount = store.groups.previewBatchDetachmentCount();
  const applyLabel =
    matchingDevs.length === 1
      ? store.t("batch.apply_to_one")
      : store.t("batch.apply_to_n", { count: fmtNumber(matchingDevs.length, store.hass, 0) });

  const renderBatchCopyListsSection = (): TemplateResult | typeof nothing => {
    if (!latterDevices.length || !matchingDevs.length) {
      return nothing;
    }
    return html`<div class="settings-list">
      <h3 class="subsection-title">${store.t("batch.copy_lists_title")}</h3>
      ${renderSettingsRow({
        forId: "batch-copy-source",
        label: store.t("batch.template_device"),
        description: store.t("batch.template_device_desc", { target: selectedTargetName }),
        control: html`<select
          id="batch-copy-source"
          .value=${live(batchCopySrc)}
          @change=${(ev: Event) => {
            store.batchCopySourceSubentryId = (ev.currentTarget as HTMLSelectElement).value;
            store.host.requestUpdate();
          }}
        >
          ${latterDevices.map(
            (d) =>
              html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === batchCopySrc)}>
                ${d.title}
              </option>`,
          )}
        </select>`,
      })}
      <div class="input-action-row">
        <button
          type="button"
          @click=${() =>
            requestBatchListPush(
              store,
              batchCopySrc,
              latterDevices,
              matchingDevs.length,
              selectedTargetName,
              ["dock_items"],
              store.t("card.app_dock"),
            )}
          class="btn btn-secondary btn-compact"
        >
          ${store.t("batch.push_dock")}
        </button>
        <button
          type="button"
          @click=${() =>
            requestBatchListPush(
              store,
              batchCopySrc,
              latterDevices,
              matchingDevs.length,
              selectedTargetName,
              ["pinned_items", "pinned_page_titles"],
              store.t("dialogs.pinned_label"),
            )}
          class="btn btn-secondary btn-compact"
        >
          ${store.t("batch.push_pinned")}
        </button>
        <button
          type="button"
          @click=${() =>
            requestBatchListPush(
              store,
              batchCopySrc,
              latterDevices,
              matchingDevs.length,
              selectedTargetName,
              ["world_clocks"],
              store.t("dialogs.world_clocks_label"),
            )}
          class="btn btn-secondary btn-compact"
        >
          ${store.t("batch.push_clocks")}
        </button>
      </div>
    </div>`;
  };

  return renderCard({
    id: "card-batch-controls",
    title: store.t("batch.title"),
    subtitle: store.t("batch.subtitle"),
    headerActions: html`${hasDraft
        ? html`<span class="chip chip-primary">
            ${store.t("batch.staged_count", { count: fmtNumber(draftCount, store.hass, 0) })}
          </span>`
        : nothing}
      <select
        id="batch-target-filter"
        aria-label=${store.t("batch.target_filter_aria")}
        .value=${live(activeFilter)}
        @change=${(ev: Event) =>
          store.groups.setBatchTargetFilter((ev.currentTarget as HTMLSelectElement).value || "all")}
      >
        <option value="all" .selected=${live(activeFilter === "all")}>
          ${store.t("batch.all_latter_devices")}
        </option>
        <option value="online" .selected=${live(activeFilter === "online")}>
          ${store.t("batch.online_devices")}
        </option>
        <option value="roaming" .selected=${live(activeFilter === "roaming")}>
          ${store.t("batch.roaming_devices")}
        </option>
        <option value="stationary" .selected=${live(activeFilter === "stationary")}>
          ${store.t("batch.stationary_devices")}
        </option>
        ${groups.map(
          (g) =>
            html`<option
              value=${`group:${g.id}`}
              .selected=${live(activeFilter === `group:${g.id}`)}
            >
              ${g.name}
            </option>`,
        )}
        <option value="group:custom" .selected=${live(activeFilter === "group:custom")}>
          ${store.t("common.custom")}
        </option>
      </select>
      <select
        id="batch-cat-filter"
        aria-label=${store.t("batch.category_filter_aria")}
        .value=${live(activeCat)}
        @change=${(ev: Event) => {
          store.batchCategoryFilter = (ev.currentTarget as HTMLSelectElement).value || "all";
          store.host.requestUpdate();
        }}
      >
        <option value="all" .selected=${live(activeCat === "all")}>
          ${store.t("batch.all_categories")}
        </option>
        ${BATCH_CATEGORY_META.map(
          (cat) =>
            html`<option value=${cat.id} .selected=${live(activeCat === cat.id)}>
              ${store.t(cat.labelKey)}
            </option>`,
        )}
      </select>`,
    contentClass: "stack",
    body: !matchingDevs.length
      ? html`<p class="empty-state">
          ${activeFilter === "all"
            ? store.t("batch.empty_all")
            : store.t("batch.empty_target", { target: selectedTargetName })}
        </p>`
      : html`<div class="help-text">
            ${store.t("batch.target_summary", {
              count: fmtNumber(matchingDevs.length, store.hass, 0),
              names: matchingDevs.map((d) => d.title).join(", "),
            })}
          </div>

          ${hasDraft && detachCount > 0
            ? html`<div role="status" class="alert alert-warning">
                <div class="alert-body">
                  <span>
                    ${detachCount === 1
                      ? store.t("batch.detachment_note_one")
                      : store.t("batch.detachment_note_many", {
                          count: fmtNumber(detachCount, store.hass, 0),
                        })}
                  </span>
                </div>
              </div>`
            : nothing}

          <div id="system-controls-list" class="stack">
            ${activeCat === "all"
              ? BATCH_CATEGORY_META.map((cat) => {
                  const catControls = systemControls.filter((fc) => fc.section === cat.id);
                  const hasAnyRow = catControls.some(
                    (fc) =>
                      store.groups.filteredControlTargets(fc).length > 0 &&
                      (!(fc.pref_key && fc.pref_key in WAKE_WORD_BY_CUTOFF_KEY) ||
                        shouldShowBatchCutoffControl(store, fc, systemControls)),
                  );
                  const hasCopyBlock =
                    cat.id === "interface" &&
                    latterDevices.length > 0 &&
                    matchingDevs.length > 0;
                  if (!hasAnyRow && !hasCopyBlock) return nothing;
                  const isOpen = store.openBatchCategories.has(cat.id);
                  return html`<details
                    ?open=${isOpen}
                    @toggle=${(ev: Event) => {
                      if (ev.target !== ev.currentTarget) return;
                      const nextOpen = (ev.currentTarget as HTMLDetailsElement).open;
                      const wasOpen = store.openBatchCategories.has(cat.id);
                      if (wasOpen !== nextOpen) {
                        if (nextOpen) store.openBatchCategories.add(cat.id);
                        else store.openBatchCategories.delete(cat.id);
                        store.host.requestUpdate();
                      }
                    }}
                    class="sub-collapsible"
                  >
                    <summary>${store.t(cat.labelKey)}</summary>
                    ${isOpen
                      ? (() => {
                          const grouped = renderGroupedBatchControls(
                            store,
                            catControls,
                            systemControls,
                          );
                          const copyBlock =
                            cat.id === "interface" ? renderBatchCopyListsSection() : nothing;
                          return html`<div class="card-content stack">
                            ${grouped}
                            ${copyBlock}
                          </div>`;
                        })()
                      : nothing}
                  </details>`;
                })
              : (() => {
                  const catControls = systemControls.filter((fc) => fc.section === activeCat);
                  const grouped = renderGroupedBatchControls(
                    store,
                    catControls,
                    systemControls,
                  );
                  const copyBlock =
                    activeCat === "interface" ? renderBatchCopyListsSection() : nothing;
                  if (!grouped.length && copyBlock === nothing) {
                    return html`<p class="empty-state">${store.t("batch.empty_category")}</p>`;
                  }
                  return html`${grouped}
                  ${copyBlock}`;
                })()}
          </div>`,
    footerActions: matchingDevs.length
      ? html`<button
            type="button"
            id="btn-batch-reset"
            ?disabled=${!hasDraft || store.groups.batchBusy}
            @click=${() => store.groups.resetBatchDraft()}
            class="btn btn-secondary"
          >
            ${store.t("batch.reset_staged")}
          </button>
          <button
            type="button"
            id="btn-batch-apply"
            ?disabled=${!hasDraft || store.groups.batchBusy}
            @click=${() => store.groups.requestApplyBatchDraft()}
            class="btn btn-primary"
          >
            ${applyLabel}
          </button>`
      : nothing,
  });
}
