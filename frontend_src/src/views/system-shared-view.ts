/**
 * System Shared Entities View (`shared_entities`, `D-022`, `D-059`, `D-064`, `D-065`, `D-074`).
 */

import {
  renderCard,
  renderEntitySlotList,
  renderSelectOptions,
  renderSelectRow,
  renderSettingsRow,
  renderSortableList,
  renderSvgIcon,
  renderTrashIconButton,
} from "../components/controls.js";
import {
  openCameraConfigModal,
  resolveEffectiveCameraConfig,
} from "../components/dialogs/camera-config-modal.js";
import { PROTOCOL_LIMITS, STUDIO_LIMITS } from "../constants.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../lib/lit.js";
import {
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
  type StudioStore,
} from "../state/store.js";
import type { AreaEntityChoice, CatalogChoice } from "../types.js";
import { fmtNumber, formatCatalogEntityLabel, isValidHexColor } from "../utils/format.js";

const ICON_ALARM =
  "M12,1L3,5V11C3,16.55 6.84,21.74 12,23C17.16,21.74 21,16.55 21,11V5L12,1M12,7C13.4,7 14.8,8.1 14.8,9.5V11C15.4,11 16,11.6 16,12.3V15.8C16,16.4 15.4,17 14.7,17H9.2C8.6,17 8,16.4 8,15.7V12.2C8,11.6 8.6,11 9.2,11V9.5C9.2,8.1 10.6,7 12,7M12,8.2C11.2,8.2 10.5,8.7 10.5,9.5V11H13.5V9.5C13.5,8.7 12.8,8.2 12,8.2Z";
const ICON_THERMOSTAT =
  "M15,13V5A3,3 0 0,0 9,5V13A5,5 0 1,0 15,13M12,4A1,1 0 0,1 13,5V8H11V5A1,1 0 0,1 12,4Z";
const ICON_LOCK =
  "M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z";
const ICON_GARAGE =
  "M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12M8,15H16V17H8V15M16,18V20H8V18H16Z";
const ICON_VACUUM =
  "M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22A10,10 0 0,1 2,12A10,10 0 0,1 12,2M12,4A8,8 0 0,0 4,12C4,13.38 4.35,14.68 4.97,15.81L18.81,7.82C17.34,5.53 14.84,4 12,4M19.56,9.5L5.72,17.5C7.19,19.62 9.45,21 12,21A8,8 0 0,0 20,13C20,11.75 19.84,10.58 19.56,9.5M12,11A2,2 0 0,1 14,13A2,2 0 0,1 12,15A2,2 0 0,1 10,13A2,2 0 0,1 12,11Z";
const ICON_BULLHORN =
  "M12,8H4A2,2 0 0,0 2,10V14A2,2 0 0,0 4,16H5V20A1,1 0 0,0 6,21H8A1,1 0 0,0 9,20V16H12L17,20V4L12,8M21.5,12C21.5,13.71 20.54,15.26 19,16V8C20.53,8.75 21.5,10.3 21.5,12Z";
const ICON_PHRASE =
  "M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M6,9H18V11H6M14,14H6V12H14M18,8H6V6H18";

const AREA_DOMAIN_BADGE_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  scene: "shared.area_domain_scene",
  light: "shared.area_domain_light",
  cover: "shared.area_domain_cover",
  fan: "shared.area_domain_fan",
  switch: "shared.area_domain_switch",
  input_boolean: "shared.area_domain_switch",
  climate: "shared.area_domain_climate",
  media_player: "shared.area_domain_media_player",
};

const STREAM_KIND_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  rtsp: "shared.cam_cap_rtsp",
  mjpeg: "shared.cam_cap_mjpeg",
  snapshot: "shared.cam_cap_snapshot",
};

function buildStableStringListKeys(items: readonly string[], prefix: string): string[] {
  const counts = new Map<string, number>();
  return items.map((val) => {
    const base = val ? `${prefix}:${val}` : `${prefix}:__empty__`;
    const occ = (counts.get(base) || 0) + 1;
    counts.set(base, occ);
    return occ === 1 ? base : `${base}#${occ}`;
  });
}

function findCatalogChoice(choices: readonly CatalogChoice[] | undefined, id: string | undefined): CatalogChoice | undefined {
  const clean = String(id || "").trim();
  return clean && choices ? choices.find((c) => c.id === clean) : undefined;
}

function formatAreaDomainBadge(store: StudioStore, domain: string): string {
  const key = AREA_DOMAIN_BADGE_KEYS[domain];
  return key ? store.t(key) : domain;
}

interface MultiDomainGroupSpec {
  key: Extract<
    StringListKey,
    | "alarm_entities"
    | "thermostat_entities"
    | "lock_entities"
    | "garage_entities"
    | "vacuum_entities"
    | "broadcast_speakers"
  >;
  titleKey: StudioTranslationKey;
  addKey: StudioTranslationKey;
  emptyKey: StudioTranslationKey;
  ariaKey: StudioTranslationKey;
  removeKey: StudioTranslationKey;
  icon: string;
  items: readonly string[];
  choices: readonly CatalogChoice[] | undefined;
}

export function renderSystemSharedView(store: StudioStore): TemplateResult {
  const sc = store.state?.system_config;
  const cat = store.state?.catalog || {};
  const cameras = sc?.camera_entities || [];
  const calendars = sc?.calendar_entities || [];
  const customColors = (sc?.custom_colors || []).filter((p) => isValidHexColor(p.hex));
  const canWriteSys = store.can("system.write");
  const canPreviewCameras = store.can("privacy.shielded");

  const multiDomainGroups: readonly MultiDomainGroupSpec[] = [
    { key: "alarm_entities", titleKey: "shared.security_alarms", addKey: "shared.add_alarm", emptyKey: "shared.choose_alarm", ariaKey: "shared.alarm_aria", removeKey: "shared.remove_alarm", icon: ICON_ALARM, items: sc?.alarm_entities || [], choices: cat.alarms },
    { key: "thermostat_entities", titleKey: "shared.thermostat_zones", addKey: "shared.add_zone", emptyKey: "shared.choose_thermostat", ariaKey: "shared.thermostat_aria", removeKey: "shared.remove_thermostat", icon: ICON_THERMOSTAT, items: sc?.thermostat_entities || [], choices: cat.climates },
    { key: "lock_entities", titleKey: "shared.door_locks", addKey: "shared.add_lock", emptyKey: "shared.choose_lock", ariaKey: "shared.lock_aria", removeKey: "shared.remove_lock", icon: ICON_LOCK, items: sc?.lock_entities || [], choices: cat.locks },
    { key: "garage_entities", titleKey: "shared.garage_doors", addKey: "shared.add_garage", emptyKey: "shared.choose_garage", ariaKey: "shared.garage_aria", removeKey: "shared.remove_garage", icon: ICON_GARAGE, items: sc?.garage_entities || [], choices: cat.garages },
    { key: "vacuum_entities", titleKey: "shared.robot_vacuums", addKey: "shared.add_vacuum", emptyKey: "shared.choose_vacuum", ariaKey: "shared.vacuum_aria", removeKey: "shared.remove_vacuum", icon: ICON_VACUUM, items: sc?.vacuum_entities || [], choices: cat.vacuums },
  ];

  const broadcastSpeakerGroup: MultiDomainGroupSpec = {
    key: "broadcast_speakers",
    titleKey: "shared.broadcast_speakers",
    addKey: "shared.add_speaker",
    emptyKey: "shared.choose_speaker",
    ariaKey: "shared.speaker_aria",
    removeKey: "shared.remove_speaker",
    icon: ICON_BULLHORN,
    items: sc?.broadcast_speakers || [],
    choices: cat.ma_speakers,
  };

  const renderDomainHead = (icon: string, title: string, configuredCount: number, addLabel: string, disableAdd: boolean, onAdd: () => void) => html`<div class="hub-domain-head">
    <span class="hub-domain-title">
      ${renderSvgIcon(icon)}
      <span>${title}</span>
      ${configuredCount > 0
        ? html`<span class="chip chip-primary">${fmtNumber(configuredCount, store.hass, 0)}</span>`
        : html`<span class="hub-domain-empty">${store.t("common.none_configured")}</span>`}
    </span>
    <button type="button" ?disabled=${disableAdd} @click=${onAdd} class="btn btn-secondary btn-compact">${addLabel}</button>
  </div>`;

  const renderDomainBox = (g: MultiDomainGroupSpec): TemplateResult => {
    const title = store.t(g.titleKey);
    const selectAria = store.t(g.ariaKey);
    const maxItems = STRING_LIST_MAX_ITEMS[g.key];
    const configuredCount = g.items.filter((s) => Boolean(String(s || "").trim())).length;
    const itemKeys = g.items.length ? buildStableStringListKeys(g.items, "ent") : [];
    return html`<div id="hub-domain-${g.key}" class="hub-domain-box">
      ${renderDomainHead(g.icon, title, configuredCount, store.t(g.addKey), !canWriteSys || g.items.length >= maxItems, () => store.entity.addStringListRow(g.key, "", maxItems))}
      ${g.items.length
        ? renderSortableList({
            id: `hub-list-${g.key}`,
            ariaLabel: title,
            items: g.items,
            overlay: store.localeOverlay,
            getKey: (_val, idx) => itemKeys[idx] ?? `ent:${idx}`,
            getLabel: (val, idx) => findCatalogChoice(g.choices, val)?.name || val || `${selectAria} ${idx + 1}`,
            canMoveItem: () => canWriteSys,
            onReorder: (fromIdx, toIdx) => store.entity.reorderStringListRows(g.key, fromIdx, toIdx),
            renderContent: (val, idx) => {
              const meta = findCatalogChoice(g.choices, val);
              return html`<div class="hub-slot-row">
                <select
                  aria-label=${selectAria}
                  ?disabled=${!canWriteSys}
                  .value=${live(val)}
                  @change=${(ev: Event) => store.entity.updateStringListRow(g.key, idx, (ev.currentTarget as HTMLSelectElement).value)}
                >
                  ${renderSelectOptions(g.choices, val, store.t(g.emptyKey))}
                </select>
                ${meta?.area_name ? html`<span class="hub-slot-meta"><span class="chip">${meta.area_name}</span></span>` : nothing}
              </div>`;
            },
            renderActions: (_val, idx) =>
              renderTrashIconButton(store.t(g.removeKey), () => store.entity.removeStringListRow(g.key, idx), !canWriteSys),
          })
        : nothing}
    </div>`;
  };

  const renderPhraseBox = (opts: {
    key: "broadcast_phrases" | "doorbell_reply_phrases";
    prefix: string;
    items: readonly string[];
    maxBytes: number;
    titleKey: StudioTranslationKey;
    ariaKey: StudioTranslationKey;
    placeholderKey: StudioTranslationKey;
    removeKey: StudioTranslationKey;
  }): TemplateResult => {
    const title = store.t(opts.titleKey);
    const ariaBase = store.t(opts.ariaKey);
    const maxItems = STRING_LIST_MAX_ITEMS[opts.key];
    const count = opts.items.filter((s) => Boolean(String(s || "").trim())).length;
    const itemKeys = opts.items.length ? buildStableStringListKeys(opts.items, opts.prefix) : [];
    return html`<div id="hub-domain-${opts.key}" class="hub-domain-box">
      ${renderDomainHead(ICON_PHRASE, title, count, store.t("shared.add_phrase"), !canWriteSys || opts.items.length >= maxItems, () => store.entity.addStringListRow(opts.key, "", maxItems))}
      ${opts.items.length
        ? renderSortableList({
            id: `hub-list-${opts.key}`,
            ariaLabel: title,
            items: opts.items,
            overlay: store.localeOverlay,
            getKey: (_val, idx) => itemKeys[idx] ?? `${opts.prefix}:${idx}`,
            getLabel: (val, idx) => val || `${ariaBase} ${idx + 1}`,
            canMoveItem: () => canWriteSys,
            onReorder: (fromIdx, toIdx) => store.entity.reorderStringListRows(opts.key, fromIdx, toIdx),
            renderContent: (val, idx) => html`<div class="hub-slot-row">
              <input
                type="text"
                ?disabled=${!canWriteSys}
                maxlength=${String(opts.maxBytes)}
                aria-label=${`${ariaBase} ${idx + 1}`}
                placeholder=${store.t(opts.placeholderKey)}
                .value=${focusSafe(val)}
                @change=${(ev: Event) => store.entity.updateStringListRow(opts.key, idx, (ev.currentTarget as HTMLInputElement).value)}
              />
            </div>`,
            renderActions: (_val, idx) =>
              renderTrashIconButton(store.t(opts.removeKey), () => store.entity.removeStringListRow(opts.key, idx), !canWriteSys),
          })
        : nothing}
    </div>`;
  };

  const renderSysEntitySelectRow = (
    key: "weather_entity" | "tts_entity",
    label: string,
    choices: readonly CatalogChoice[] | undefined,
    emptyLabel: string,
    description?: string,
  ) => {
    const curVal = String(sc?.[key] || "");
    const selectId = `cfg-${key}`;
    return renderSelectRow({
      id: selectId,
      label,
      description,
      disabled: !canWriteSys,
      value: curVal,
      choices,
      emptyOptionLabel: emptyLabel,
      onChange: (val) => store.entity.stageSystemSetting(key, val, selectId),
    });
  };

  const pinnedMap = sc?.area_pinned_entities || {};
  const areaEntitiesMap = cat.area_entities || {};
  const areaOptions = (cat.areas || []).filter(
    (a) => (areaEntitiesMap[a.id]?.length || 0) > 0 || (pinnedMap[a.id]?.length || 0) > 0,
  );
  const activeAreaId = areaOptions.some((a) => a.id === store.selectedPinnedAreaId)
    ? store.selectedPinnedAreaId
    : areaOptions[0]?.id || "";
  const areaEnts: readonly AreaEntityChoice[] = activeAreaId ? areaEntitiesMap[activeAreaId] || [] : [];
  const entById = new Map(areaEnts.map((e) => [e.id, e]));
  const pinnedIds = activeAreaId ? pinnedMap[activeAreaId] || [] : [];
  const pinnedSet = new Set(pinnedIds);
  const remainingEnts = areaEnts.filter((e) => !pinnedSet.has(e.id));
  const pendingEntId = remainingEnts.some((e) => e.id === store.pendingPinnedAreaEntityId)
    ? store.pendingPinnedAreaEntityId
    : "";

  return html`<section id="view-shared_entities">
    <div class="columns">
      <div class="column">
        ${renderCard({
          id: "card-whole-home",
          handoffActive: store.isHandoffTarget("card-whole-home"),
          title: store.t("card.home_hub_weather"),
          subtitle: store.t("shared.home_hub_subtitle"),
          contentClass: "stack",
          body: html`<div class="settings-list">
              ${renderSysEntitySelectRow("weather_entity", store.t("shared.weather_label"), cat.weathers, store.t("common.none_option"))}
            </div>
            ${multiDomainGroups.map(renderDomainBox)}`,
        })}

        ${renderCard({
          id: "card-voice-broadcasts",
          handoffActive: store.isHandoffTarget("card-voice-broadcasts"),
          title: store.t("card.voice_broadcasts"),
          subtitle: store.t("shared.voice_broadcasts_subtitle"),
          contentClass: "stack",
          body: html`<div class="settings-list">
              ${renderSysEntitySelectRow("tts_entity", store.t("shared.tts_engine_label"), cat.tts_engines, store.t("shared.tts_engine_auto"), store.t("shared.tts_engine_desc"))}
            </div>
            ${renderDomainBox(broadcastSpeakerGroup)}
            ${renderPhraseBox({
              key: "broadcast_phrases",
              prefix: "phrase",
              items: sc?.broadcast_phrases || [],
              maxBytes: PROTOCOL_LIMITS.broadcast_phrase_max_bytes,
              titleKey: "shared.broadcast_phrases",
              ariaKey: "shared.phrase_aria",
              placeholderKey: "shared.phrase_placeholder",
              removeKey: "shared.remove_phrase",
            })}`,
        })}

        ${renderCard({
          id: "card-calendars",
          handoffActive: store.isHandoffTarget("card-calendars"),
          title: store.t("card.calendars"),
          subtitle: store.t("shared.calendars_subtitle"),
          headerActions: html`<button type="button" ?disabled=${!canWriteSys || calendars.length >= STRING_LIST_MAX_ITEMS.calendar_entities} @click=${() => store.entity.addStringListRow("calendar_entities", "", STRING_LIST_MAX_ITEMS.calendar_entities)} class="btn btn-secondary btn-compact">${store.t("shared.add_calendar")}</button>`,
          body: renderEntitySlotList({
            id: "calendars-list",
            items: calendars,
            choices: cat.calendars,
            disabled: !canWriteSys,
            emptyOptionLabel: store.t("shared.choose_calendar"),
            emptyStateText: store.t("shared.empty_calendars"),
            selectAriaLabel: store.t("shared.calendar_aria"),
            removeAriaLabel: store.t("shared.remove_calendar"),
            onReorder: (fromIdx, toIdx) => store.entity.reorderStringListRows("calendar_entities", fromIdx, toIdx),
            onChange: (idx, val) => store.entity.updateStringListRow("calendar_entities", idx, val),
            onRemove: (idx) => store.entity.removeStringListRow("calendar_entities", idx),
          }),
        })}
      </div>

      <div class="column">
        ${renderCard({
          id: "card-cameras-doorbell",
          handoffActive: store.isHandoffTarget("card-cameras-doorbell"),
          title: store.t("card.cameras_doorbell"),
          subtitle: store.t("shared.cameras_subtitle"),
          headerActions: html`<button type="button" ?disabled=${!canWriteSys || cameras.length >= STRING_LIST_MAX_ITEMS.camera_entities} @click=${() => store.entity.addStringListRow("camera_entities", "", STRING_LIST_MAX_ITEMS.camera_entities)} class="btn btn-secondary btn-compact">${store.t("shared.add_camera")}</button>`,
          contentClass: "stack",
          body: html`<div class="settings-list">
              ${renderSelectRow({
                id: "cfg-doorbell_noise_reduction",
                label: store.t("shared.doorbell_filter_label"),
                description: store.t("shared.doorbell_filter_desc"),
                disabled: !canWriteSys,
                value: sc?.doorbell_noise_reduction || "strong",
                rawOptions: [
                  { value: "strong", label: store.t("shared.filter_strong") },
                  { value: "light", label: store.t("shared.filter_light") },
                  { value: "off", label: store.t("shared.filter_off") },
                ],
                onChange: (val) => store.entity.stageSystemSetting("doorbell_noise_reduction", val, "cfg-doorbell_noise_reduction"),
              })}
            </div>

            ${renderEntitySlotList({
              id: "cameras-list",
              items: cameras,
              choices: cat.cameras,
              disabled: !canWriteSys,
              emptyOptionLabel: store.t("shared.choose_camera"),
              emptyStateText: store.t("shared.empty_cameras"),
              selectAriaLabel: store.t("shared.camera_aria"),
              removeAriaLabel: store.t("shared.remove_camera"),
              stacked: true,
              slotLabel: (idx) => (idx === 0 ? store.t("shared.camera_slot_primary") : store.t("shared.camera_slot_n", { index: idx + 1 })),
              slotMeta: (camId, idx) => {
                const eff = resolveEffectiveCameraConfig(store, camId);
                const meta = eff.meta;
                const chips: TemplateResult[] = [];
                if (eff.label) chips.push(html`<span class="chip chip-primary">${store.t("shared.cam_cap_label", { label: eff.label })}</span>`);
                const kindKey = STREAM_KIND_KEYS[String(meta?.stream_kind || "").trim().toLowerCase()];
                if (kindKey) chips.push(html`<span class="chip">${store.t(kindKey)}</span>`);
                if (meta?.is_doorbell) chips.push(html`<span class="chip chip-primary">${store.t("shared.cam_cap_doorbell")}</span>`);
                if (eff.showListen) chips.push(html`<span class="chip">${store.t("shared.cam_cap_listen")}</span>`);
                if (eff.showTalk) chips.push(html`<span class="chip">${store.t("shared.cam_cap_talk")}</span>`);
                if (eff.showReply) chips.push(html`<span class="chip">${store.t("shared.cam_cap_reply")}</span>`);
                if (eff.unlockEntity) {
                  const lockMeta = findCatalogChoice(cat.locks, eff.unlockEntity) || findCatalogChoice(cat.garages, eff.unlockEntity);
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_unlock", { entity: formatCatalogEntityLabel(lockMeta?.name, eff.unlockEntity) })}</span>`);
                }
                const primaryHint = idx === 0 ? html`<span class="help-text">${store.t("shared.camera_primary_hint")}</span>` : nothing;
                return !chips.length && primaryHint === nothing
                  ? nothing
                  : html`${chips.length ? html`<span class="hub-slot-meta">${chips}</span>` : nothing}${primaryHint}`;
              },
              extraActions: (camId) => {
                const eff = camId ? resolveEffectiveCameraConfig(store, camId) : null;
                const camName = eff?.label || formatCatalogEntityLabel(findCatalogChoice(cat.cameras, camId)?.name, camId);
                return html`<button
                    type="button"
                    ?disabled=${!camId || !canWriteSys}
                    aria-label=${camName ? store.t("action.configure_item", { item: camName }) : nothing}
                    @click=${() => openCameraConfigModal(store, camId)}
                    class="btn btn-text btn-compact"
                  >
                    ${store.t("action.configure")}
                  </button>
                  ${canPreviewCameras
                    ? html`<button
                        type="button"
                        ?disabled=${!camId}
                        aria-label=${camName ? store.t("shared.preview_camera_aria", { camera: camName }) : nothing}
                        @click=${() => void store.entity.previewCamera(camId)}
                        class="btn btn-text btn-compact"
                      >
                        ${store.t("shared.preview")}
                      </button>`
                    : nothing}`;
              },
              onReorder: (fromIdx, toIdx) => store.entity.reorderStringListRows("camera_entities", fromIdx, toIdx),
              onChange: (idx, val) => store.entity.updateStringListRow("camera_entities", idx, val),
              onRemove: (idx) => store.entity.removeStringListRow("camera_entities", idx),
            })}

            ${renderPhraseBox({
              key: "doorbell_reply_phrases",
              prefix: "reply",
              items: sc?.doorbell_reply_phrases || [],
              maxBytes: PROTOCOL_LIMITS.doorbell_reply_phrase_max_bytes,
              titleKey: "shared.doorbell_reply_phrases",
              ariaKey: "shared.doorbell_reply_aria",
              placeholderKey: "shared.doorbell_reply_placeholder",
              removeKey: "shared.remove_doorbell_phrase",
            })}

            ${!canPreviewCameras
              ? html`<div role="status" class="alert alert-info">
                  <div class="alert-body">
                    <strong>${store.t("privacy.shield_title")}</strong>
                    <span>${store.t("privacy.shield_camera_desc")}</span>
                  </div>
                </div>`
              : store.cameraPreviewUrl
                ? (() => {
                    const previewId = store.activeCameraPreviewEntity;
                    const previewEff = previewId ? resolveEffectiveCameraConfig(store, previewId) : null;
                    const previewName =
                      previewEff?.label || formatCatalogEntityLabel(findCatalogChoice(cat.cameras, previewId)?.name, previewId);
                    return html`<div id="cam-preview-box" class="cam-preview">
                      <div class="input-action-row">
                        <span class="field-label">${store.t("shared.preview_heading", { entity: previewName })}</span>
                        <button type="button" @click=${() => void store.entity.previewCamera(previewId, true)} class="btn btn-secondary btn-compact">${store.t("action.refresh")}</button>
                        <button type="button" @click=${() => store.entity.closeCameraPreview()} class="btn btn-text btn-compact">${store.t("action.close")}</button>
                      </div>
                      <img id="cam-preview-img" src=${store.cameraPreviewUrl} alt=${store.t("shared.camera_preview_alt")} />
                    </div>`;
                  })()
                : nothing}`,
          footerActions: html`<button type="button" id="btn-shared-test-door-speaker" @click=${() => store.openSystemSection("system_tools", "card-doorbell-intercom-audio")} class="btn btn-text">${store.t("shared.test_door_speaker_link")}</button>`,
        })}

        ${renderCard({
          id: "card-area-pinned",
          handoffActive: store.isHandoffTarget("card-area-pinned"),
          title: store.t("card.area_pinned"),
          subtitle: store.t("shared.area_pinned_subtitle"),
          contentClass: "stack",
          body: areaOptions.length
            ? html`<div class="settings-list">
                  ${renderSelectRow({
                    id: "sys-area-pinned-select",
                    label: store.t("shared.area_pinned_area_label"),
                    ariaLabel: store.t("shared.area_pinned_select_aria"),
                    value: activeAreaId,
                    rawOptions: areaOptions.map((a) => {
                      const cnt = (pinnedMap[a.id] || []).length;
                      return {
                        value: a.id,
                        label: cnt > 0 ? store.t("shared.area_pinned_count", { name: a.name, count: fmtNumber(cnt, store.hass, 0) }) : a.name,
                      };
                    }),
                    onChange: (val) => {
                      store.selectedPinnedAreaId = val;
                      store.pendingPinnedAreaEntityId = "";
                      store.host.requestUpdate();
                    },
                  })}
                </div>
                ${pinnedIds.length
                  ? renderSortableList({
                      id: "sys-area-pinned-list",
                      ariaLabel: store.t("card.area_pinned"),
                      items: pinnedIds,
                      overlay: store.localeOverlay,
                      getKey: (eid) => `area-pin:${activeAreaId}:${eid}`,
                      getLabel: (eid) => entById.get(eid)?.name || eid,
                      canMoveItem: () => canWriteSys,
                      onReorder: (fromIdx, toIdx) => store.entity.reorderAreaPinnedEntities(activeAreaId, fromIdx, toIdx),
                      renderContent: (eid) => {
                        const meta = entById.get(eid);
                        const dom = meta?.domain || eid.split(".", 1)[0] || "";
                        return html`<div class="hub-slot-row">
                          <span>${meta?.name || eid}</span>
                          ${dom ? html`<span class="hub-slot-meta"><span class="chip">${formatAreaDomainBadge(store, dom)}</span></span>` : nothing}
                        </div>`;
                      },
                      renderActions: (eid, idx) =>
                        renderTrashIconButton(
                          store.t("shared.area_pinned_remove_aria", { name: entById.get(eid)?.name || eid }),
                          () => store.entity.removeAreaPinnedEntity(activeAreaId, idx),
                          !canWriteSys,
                        ),
                    })
                  : html`<p class="empty-state">${store.t("shared.area_pinned_empty")}</p>`}
                ${remainingEnts.length > 0 && pinnedIds.length < STUDIO_LIMITS.area_pinned_entities_max
                  ? html`<div class="input-action-row">
                      <select
                        id="sys-area-pinned-add"
                        ?disabled=${!canWriteSys}
                        aria-label=${store.t("shared.area_pinned_add_aria")}
                        .value=${live(pendingEntId)}
                        @change=${(ev: Event) => {
                          store.pendingPinnedAreaEntityId = (ev.currentTarget as HTMLSelectElement).value;
                          store.host.requestUpdate();
                        }}
                      >
                        <option value="" .selected=${live(pendingEntId === "")}>${store.t("shared.area_pinned_add_placeholder")}</option>
                        ${remainingEnts.map(
                          (e) => html`<option value=${e.id} .selected=${live(e.id === pendingEntId)}>${`${e.name} (${formatAreaDomainBadge(store, e.domain)})`}</option>`,
                        )}
                      </select>
                      <button
                        type="button"
                        id="btn-area-pinned-add"
                        class="btn btn-secondary btn-compact"
                        ?disabled=${!canWriteSys || !pendingEntId}
                        @click=${() => { if (activeAreaId && pendingEntId) store.entity.addAreaPinnedEntity(activeAreaId, pendingEntId); }}
                      >
                        ${store.t("shared.area_pinned_add_btn")}
                      </button>
                    </div>`
                  : nothing}`
            : html`<p class="empty-state">${store.t("shared.area_pinned_no_areas")}</p>`,
        })}

        ${renderCard({
          id: "card-custom-colors",
          handoffActive: store.isHandoffTarget("card-custom-colors"),
          title: store.t("card.custom_colors"),
          subtitle: store.t("shared.colors_subtitle"),
          headerActions: html`<button type="button" ?disabled=${!canWriteSys || customColors.length >= STUDIO_LIMITS.custom_colors_max} @click=${() => store.tools.openColorWheelModal("system")} class="btn btn-secondary btn-compact">${store.t("shared.add_color")}</button>`,
          contentClass: "settings-list",
          body: html`<div id="sys-custom-colors-list" class="settings-list">
            ${customColors.length
              ? customColors.map((p) => {
                  const h = p.hex.toUpperCase();
                  const swStyle = `--swatch-color:${h}`;
                  return renderSettingsRow({
                    descId: `custom-color-desc-${h}`,
                    labelHtml: html`<span class="row-label"><span class="swatch" style=${swStyle} aria-hidden="true"></span>${p.name || h}</span>`,
                    description: html`<code>${h}</code>`,
                    control: renderTrashIconButton(
                      store.t("shared.delete_color_aria", { name: p.name || h }),
                      () => store.entity.deleteCustomColor(h),
                      !canWriteSys,
                    ),
                  });
                })
              : html`<p class="empty-state">${store.t("shared.empty_colors")}</p>`}
          </div>`,
        })}
      </div>
    </div>
  </section>`;
}
