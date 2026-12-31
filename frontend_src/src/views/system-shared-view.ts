/**
 * System Shared Entities View (`shared_entities`, `D-022`, `D-059`, `D-064`, `D-065`, `D-074`):
 * - Home hub & weather (singleton Weather/Alarm + multi-entity sortable domain boxes)
 * - Calendars & Cameras with pointer/keyboard reordering (`reorderStringListRows`) & native `<select>` pickers
 * - On-demand 600 s camera preview signing (`store.entity.previewCamera`)
 * - Custom colors (`isValidHexColor` swatch guard)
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
import { focusSafe, html, live, nothing, type TemplateResult } from "../lib/lit.js";
import {
  STRING_LIST_MAX_ITEMS,
  type StringListKey,
  type StudioStore,
} from "../state/store.js";
import type { AreaEntityChoice, CatalogChoice, SystemConfig } from "../types.js";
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

function buildStableStringListKeys(items: readonly string[], prefix: string): string[] {
  const counts = new Map<string, number>();
  return items.map((val) => {
    const base = val ? `${prefix}:${val}` : `${prefix}:__empty__`;
    const occ = (counts.get(base) || 0) + 1;
    counts.set(base, occ);
    return occ === 1 ? base : `${base}#${occ}`;
  });
}

function findCatalogChoice(
  choices: readonly CatalogChoice[] | undefined,
  id: string | undefined,
): CatalogChoice | undefined {
  const clean = String(id || "").trim();
  if (!clean || !choices) return undefined;
  return choices.find((c) => c.id === clean);
}

function formatAreaDomainBadge(store: StudioStore, domain: string): string {
  switch (domain) {
    case "scene":
      return store.t("shared.area_domain_scene");
    case "light":
      return store.t("shared.area_domain_light");
    case "cover":
      return store.t("shared.area_domain_cover");
    case "fan":
      return store.t("shared.area_domain_fan");
    case "switch":
    case "input_boolean":
      return store.t("shared.area_domain_switch");
    case "climate":
      return store.t("shared.area_domain_climate");
    case "media_player":
      return store.t("shared.area_domain_media_player");
    default:
      return domain;
  }
}

export function renderSystemSharedView(store: StudioStore): TemplateResult {
  const data = store.state;
  const sc = data?.system_config;
  const cat = data?.catalog || {};
  const cameras = sc?.camera_entities || [];
  const calendars = sc?.calendar_entities || [];
  const customColors = (sc?.custom_colors || []).filter((p) => isValidHexColor(p.hex));
  const noiseRed = sc?.doorbell_noise_reduction || "strong";
  const canWriteSys = store.can("system.write");

  const doorbellFilterOptions = [
    { value: "strong", label: store.t("shared.filter_strong") },
    { value: "light", label: store.t("shared.filter_light") },
    { value: "off", label: store.t("shared.filter_off") },
  ];

  const singletonFields: ReadonlyArray<{
    key: keyof Pick<SystemConfig, "weather_entity">;
    label: string;
    choices: readonly CatalogChoice[] | undefined;
  }> = [
    { key: "weather_entity", label: store.t("shared.weather_label"), choices: cat.weathers },
  ];

  const broadcastSpeakerGroup = {
    key: "broadcast_speakers" as const,
    title: store.t("shared.broadcast_speakers"),
    addLabel: store.t("shared.add_speaker"),
    emptyPlaceholder: store.t("shared.choose_speaker"),
    selectAriaLabel: store.t("shared.speaker_aria"),
    removeAriaLabel: store.t("shared.remove_speaker"),
    icon: ICON_BULLHORN,
    maxItems: STRING_LIST_MAX_ITEMS.broadcast_speakers,
    items: sc?.broadcast_speakers || [],
    choices: cat.ma_speakers,
  };

  const multiDomainGroups: ReadonlyArray<{
    key: Extract<
      StringListKey,
      | "alarm_entities"
      | "thermostat_entities"
      | "lock_entities"
      | "garage_entities"
      | "vacuum_entities"
      | "broadcast_speakers"
    >;
    title: string;
    addLabel: string;
    emptyPlaceholder: string;
    selectAriaLabel: string;
    removeAriaLabel: string;
    icon: string;
    maxItems: number;
    items: readonly string[];
    choices: readonly CatalogChoice[] | undefined;
  }> = [
    {
      key: "alarm_entities",
      title: store.t("shared.security_alarms"),
      addLabel: store.t("shared.add_alarm"),
      emptyPlaceholder: store.t("shared.choose_alarm"),
      selectAriaLabel: store.t("shared.alarm_aria"),
      removeAriaLabel: store.t("shared.remove_alarm"),
      icon: ICON_ALARM,
      maxItems: STRING_LIST_MAX_ITEMS.alarm_entities,
      items: sc?.alarm_entities || [],
      choices: cat.alarms,
    },
    {
      key: "thermostat_entities",
      title: store.t("shared.thermostat_zones"),
      addLabel: store.t("shared.add_zone"),
      emptyPlaceholder: store.t("shared.choose_thermostat"),
      selectAriaLabel: store.t("shared.thermostat_aria"),
      removeAriaLabel: store.t("shared.remove_thermostat"),
      icon: ICON_THERMOSTAT,
      maxItems: STRING_LIST_MAX_ITEMS.thermostat_entities,
      items: sc?.thermostat_entities || [],
      choices: cat.climates,
    },
    {
      key: "lock_entities",
      title: store.t("shared.door_locks"),
      addLabel: store.t("shared.add_lock"),
      emptyPlaceholder: store.t("shared.choose_lock"),
      selectAriaLabel: store.t("shared.lock_aria"),
      removeAriaLabel: store.t("shared.remove_lock"),
      icon: ICON_LOCK,
      maxItems: STRING_LIST_MAX_ITEMS.lock_entities,
      items: sc?.lock_entities || [],
      choices: cat.locks,
    },
    {
      key: "garage_entities",
      title: store.t("shared.garage_doors"),
      addLabel: store.t("shared.add_garage"),
      emptyPlaceholder: store.t("shared.choose_garage"),
      selectAriaLabel: store.t("shared.garage_aria"),
      removeAriaLabel: store.t("shared.remove_garage"),
      icon: ICON_GARAGE,
      maxItems: STRING_LIST_MAX_ITEMS.garage_entities,
      items: sc?.garage_entities || [],
      choices: cat.garages,
    },
    {
      key: "vacuum_entities",
      title: store.t("shared.robot_vacuums"),
      addLabel: store.t("shared.add_vacuum"),
      emptyPlaceholder: store.t("shared.choose_vacuum"),
      selectAriaLabel: store.t("shared.vacuum_aria"),
      removeAriaLabel: store.t("shared.remove_vacuum"),
      icon: ICON_VACUUM,
      maxItems: STRING_LIST_MAX_ITEMS.vacuum_entities,
      items: sc?.vacuum_entities || [],
      choices: cat.vacuums,
    },
  ];

  const renderDomainBox = (g: (typeof multiDomainGroups)[number]): TemplateResult => {
    const configuredCount = g.items.filter((s) => Boolean(String(s || "").trim())).length;
    return html`<div id="hub-domain-${g.key}" class="hub-domain-box">
      <div class="hub-domain-head">
        <span class="hub-domain-title">
          ${renderSvgIcon(g.icon)}
          <span>${g.title}</span>
          ${configuredCount > 0
            ? html`<span class="chip chip-primary">
                ${fmtNumber(configuredCount, store.hass, 0)}
              </span>`
            : html`<span class="hub-domain-empty">
                ${store.t("common.none_configured")}
              </span>`}
        </span>
        <button
          type="button"
          ?disabled=${!canWriteSys || g.items.length >= g.maxItems}
          @click=${() => store.entity.addStringListRow(g.key, "", g.maxItems)}
          class="btn btn-secondary btn-compact"
        >
          ${g.addLabel}
        </button>
      </div>
      ${g.items.length
        ? (() => {
            const itemKeys = buildStableStringListKeys(g.items, "ent");
            return renderSortableList({
              id: `hub-list-${g.key}`,
              ariaLabel: g.title,
              items: g.items,
              overlay: store.localeOverlay,
              getKey: (_val, idx) => itemKeys[idx] ?? `ent:${idx}`,
              getLabel: (val, idx) => {
                const meta = findCatalogChoice(g.choices, val);
                return meta?.name || val || `${g.selectAriaLabel} ${idx + 1}`;
              },
              canMoveItem: () => canWriteSys,
              onReorder: (fromIdx, toIdx) =>
                store.entity.reorderStringListRows(g.key, fromIdx, toIdx),
              renderContent: (val, idx) => {
                const meta = findCatalogChoice(g.choices, val);
                return html`<div class="hub-slot-row">
                  <select
                    aria-label=${g.selectAriaLabel}
                    ?disabled=${!canWriteSys}
                    .value=${live(val)}
                    @change=${(ev: Event) =>
                      store.entity.updateStringListRow(
                        g.key,
                        idx,
                        (ev.currentTarget as HTMLSelectElement).value,
                      )}
                  >
                    ${renderSelectOptions(g.choices, val, g.emptyPlaceholder)}
                  </select>
                  ${meta?.area_name
                    ? html`<span class="hub-slot-meta">
                        <span class="chip">${meta.area_name}</span>
                      </span>`
                    : nothing}
                </div>`;
              },
              renderActions: (_val, idx) =>
                renderTrashIconButton(
                  g.removeAriaLabel,
                  () => store.entity.removeStringListRow(g.key, idx),
                  !canWriteSys,
                ),
            });
          })()
        : nothing}
    </div>`;
  };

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
              ${singletonFields.map((f) => {
                const curVal = String(sc?.[f.key] || "");
                const selectId = `cfg-${f.key}`;
                return renderSettingsRow({
                  label: f.label,
                  forId: selectId,
                  control: html`<select
                    id=${selectId}
                    ?disabled=${!canWriteSys}
                    .value=${live(curVal)}
                    @change=${(ev: Event) =>
                      store.entity.stageSystemSetting(
                        f.key,
                        (ev.currentTarget as HTMLSelectElement).value,
                        selectId,
                      )}
                  >
                    ${renderSelectOptions(f.choices, curVal, store.t("common.none_option"))}
                  </select>`,
                });
              })}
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
              ${(() => {
                const curTts = String(sc?.tts_entity || "");
                return renderSettingsRow({
                  label: store.t("shared.tts_engine_label"),
                  description: store.t("shared.tts_engine_desc"),
                  forId: "cfg-tts_entity",
                  control: html`<select
                    id="cfg-tts_entity"
                    ?disabled=${!canWriteSys}
                    .value=${live(curTts)}
                    @change=${(ev: Event) =>
                      store.entity.stageSystemSetting(
                        "tts_entity",
                        (ev.currentTarget as HTMLSelectElement).value,
                        "cfg-tts_entity",
                      )}
                  >
                    ${renderSelectOptions(
                      cat.tts_engines,
                      curTts,
                      store.t("shared.tts_engine_auto"),
                    )}
                  </select>`,
                });
              })()}
            </div>

            ${renderDomainBox(broadcastSpeakerGroup)}

            ${(() => {
              const phrases = sc?.broadcast_phrases || [];
              const phraseCount = phrases.filter((s) => Boolean(String(s || "").trim())).length;
              return html`<div id="hub-domain-broadcast_phrases" class="hub-domain-box">
                <div class="hub-domain-head">
                  <span class="hub-domain-title">
                    ${renderSvgIcon(ICON_PHRASE)}
                    <span>${store.t("shared.broadcast_phrases")}</span>
                    ${phraseCount > 0
                      ? html`<span class="chip chip-primary">
                          ${fmtNumber(phraseCount, store.hass, 0)}
                        </span>`
                      : html`<span class="hub-domain-empty">
                          ${store.t("common.none_configured")}
                        </span>`}
                  </span>
                  <button
                    type="button"
                    ?disabled=${!canWriteSys ||
                    phrases.length >= STRING_LIST_MAX_ITEMS.broadcast_phrases}
                    @click=${() =>
                      store.entity.addStringListRow(
                        "broadcast_phrases",
                        "",
                        STRING_LIST_MAX_ITEMS.broadcast_phrases,
                      )}
                    class="btn btn-secondary btn-compact"
                  >
                    ${store.t("shared.add_phrase")}
                  </button>
                </div>
                ${phrases.length
                  ? (() => {
                      const phraseKeys = buildStableStringListKeys(phrases, "phrase");
                      return renderSortableList({
                        id: "hub-list-broadcast_phrases",
                        ariaLabel: store.t("shared.broadcast_phrases"),
                        items: phrases,
                        overlay: store.localeOverlay,
                        getKey: (_val, idx) => phraseKeys[idx] ?? `phrase:${idx}`,
                        getLabel: (val, idx) =>
                          val || `${store.t("shared.phrase_aria")} ${idx + 1}`,
                        canMoveItem: () => canWriteSys,
                        onReorder: (fromIdx, toIdx) =>
                          store.entity.reorderStringListRows("broadcast_phrases", fromIdx, toIdx),
                        renderContent: (val, idx) => html`<div class="hub-slot-row">
                          <input
                            type="text"
                            ?disabled=${!canWriteSys}
                            maxlength=${String(PROTOCOL_LIMITS.broadcast_phrase_max_bytes)}
                            aria-label=${`${store.t("shared.phrase_aria")} ${idx + 1}`}
                            placeholder=${store.t("shared.phrase_placeholder")}
                            .value=${focusSafe(val)}
                            @change=${(ev: Event) =>
                              store.entity.updateStringListRow(
                                "broadcast_phrases",
                                idx,
                                (ev.currentTarget as HTMLInputElement).value,
                              )}
                          />
                        </div>`,
                        renderActions: (_val, idx) =>
                          renderTrashIconButton(
                            store.t("shared.remove_phrase"),
                            () => store.entity.removeStringListRow("broadcast_phrases", idx),
                            !canWriteSys,
                          ),
                      });
                    })()
                  : nothing}
              </div>`;
            })()}`,
        })}

        ${renderCard({
          id: "card-calendars",
          handoffActive: store.isHandoffTarget("card-calendars"),
          title: store.t("card.calendars"),
          subtitle: store.t("shared.calendars_subtitle"),
          headerActions: html`<button
            type="button"
            ?disabled=${!canWriteSys || calendars.length >= STRING_LIST_MAX_ITEMS.calendar_entities}
            @click=${() =>
              store.entity.addStringListRow(
                "calendar_entities",
                "",
                STRING_LIST_MAX_ITEMS.calendar_entities,
              )}
            class="btn btn-secondary btn-compact"
          >
            ${store.t("shared.add_calendar")}
          </button>`,
          body: renderEntitySlotList({
            id: "calendars-list",
            items: calendars,
            choices: cat.calendars,
            disabled: !canWriteSys,
            emptyOptionLabel: store.t("shared.choose_calendar"),
            emptyStateText: store.t("shared.empty_calendars"),
            selectAriaLabel: store.t("shared.calendar_aria"),
            removeAriaLabel: store.t("shared.remove_calendar"),
            onReorder: (fromIdx, toIdx) =>
              store.entity.reorderStringListRows("calendar_entities", fromIdx, toIdx),
            onChange: (idx, val) =>
              store.entity.updateStringListRow("calendar_entities", idx, val),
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
          headerActions: html`<button
            type="button"
            ?disabled=${!canWriteSys || cameras.length >= STRING_LIST_MAX_ITEMS.camera_entities}
            @click=${() =>
              store.entity.addStringListRow(
                "camera_entities",
                "",
                STRING_LIST_MAX_ITEMS.camera_entities,
              )}
            class="btn btn-secondary btn-compact"
          >
            ${store.t("shared.add_camera")}
          </button>`,
          contentClass: "stack",
          body: html`<div class="settings-list">
              ${renderSelectRow({
                id: "cfg-doorbell_noise_reduction",
                label: store.t("shared.doorbell_filter_label"),
                description: store.t("shared.doorbell_filter_desc"),
                disabled: !canWriteSys,
                value: noiseRed,
                rawOptions: doorbellFilterOptions,
                onChange: (val) =>
                  store.entity.stageSystemSetting(
                    "doorbell_noise_reduction",
                    val,
                    "cfg-doorbell_noise_reduction",
                  ),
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
              slotLabel: (idx) =>
                idx === 0
                  ? store.t("shared.camera_slot_primary")
                  : store.t("shared.camera_slot_n", { index: idx + 1 }),
              slotMeta: (camId, idx) => {
                const eff = resolveEffectiveCameraConfig(store, camId);
                const meta = eff.meta;
                const chips: TemplateResult[] = [];
                if (eff.label) {
                  chips.push(
                    html`<span class="chip chip-primary">
                      ${store.t("shared.cam_cap_label", { label: eff.label })}
                    </span>`,
                  );
                }
                const kind = String(meta?.stream_kind || "").trim().toLowerCase();
                if (kind === "rtsp") {
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_rtsp")}</span>`);
                } else if (kind === "mjpeg") {
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_mjpeg")}</span>`);
                } else if (kind === "snapshot") {
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_snapshot")}</span>`);
                }
                if (meta?.is_doorbell) {
                  chips.push(
                    html`<span class="chip chip-primary">${store.t("shared.cam_cap_doorbell")}</span>`,
                  );
                }
                if (eff.showListen) {
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_listen")}</span>`);
                }
                if (eff.showTalk) {
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_talk")}</span>`);
                }
                if (eff.showReply) {
                  chips.push(html`<span class="chip">${store.t("shared.cam_cap_reply")}</span>`);
                }
                if (eff.unlockEntity) {
                  const lockMeta =
                    findCatalogChoice(cat.locks, eff.unlockEntity) ||
                    findCatalogChoice(cat.garages, eff.unlockEntity);
                  const targetName = formatCatalogEntityLabel(lockMeta?.name, eff.unlockEntity);
                  chips.push(
                    html`<span class="chip">
                      ${store.t("shared.cam_cap_unlock", { entity: targetName })}
                    </span>`,
                  );
                }
                const primaryHint =
                  idx === 0
                    ? html`<span class="help-text">${store.t("shared.camera_primary_hint")}</span>`
                    : nothing;
                if (chips.length === 0 && primaryHint === nothing) return nothing;
                return html`${chips.length > 0
                    ? html`<span class="hub-slot-meta">${chips}</span>`
                    : nothing}${primaryHint}`;
              },
              extraActions: (camId) => {
                const eff = camId ? resolveEffectiveCameraConfig(store, camId) : null;
                const camChoice = camId ? findCatalogChoice(cat.cameras, camId) : undefined;
                const camName =
                  eff?.label || formatCatalogEntityLabel(camChoice?.name, camId);
                return html`<button
                    type="button"
                    ?disabled=${!camId || !canWriteSys}
                    aria-label=${camName
                      ? store.t("action.configure_item", { item: camName })
                      : nothing}
                    @click=${() => openCameraConfigModal(store, camId)}
                    class="btn btn-text btn-compact"
                  >
                    ${store.t("action.configure")}
                  </button>
                  <button
                    type="button"
                    ?disabled=${!camId}
                    aria-label=${camName
                      ? store.t("shared.preview_camera_aria", { camera: camName })
                      : nothing}
                    @click=${() => void store.entity.previewCamera(camId)}
                    class="btn btn-text btn-compact"
                  >
                    ${store.t("shared.preview")}
                  </button>`;
              },
              onReorder: (fromIdx, toIdx) =>
                store.entity.reorderStringListRows("camera_entities", fromIdx, toIdx),
              onChange: (idx, val) =>
                store.entity.updateStringListRow("camera_entities", idx, val),
              onRemove: (idx) => store.entity.removeStringListRow("camera_entities", idx),
            })}

            ${(() => {
              const replyPhrases = sc?.doorbell_reply_phrases || [];
              const replyCount = replyPhrases.filter((s) => Boolean(String(s || "").trim())).length;
              return html`<div id="hub-domain-doorbell_reply_phrases" class="hub-domain-box">
                <div class="hub-domain-head">
                  <span class="hub-domain-title">
                    ${renderSvgIcon(ICON_PHRASE)}
                    <span>${store.t("shared.doorbell_reply_phrases")}</span>
                    ${replyCount > 0
                      ? html`<span class="chip chip-primary">
                          ${fmtNumber(replyCount, store.hass, 0)}
                        </span>`
                      : html`<span class="hub-domain-empty">
                          ${store.t("common.none_configured")}
                        </span>`}
                  </span>
                  <button
                    type="button"
                    ?disabled=${!canWriteSys ||
                    replyPhrases.length >= STRING_LIST_MAX_ITEMS.doorbell_reply_phrases}
                    @click=${() =>
                      store.entity.addStringListRow(
                        "doorbell_reply_phrases",
                        "",
                        STRING_LIST_MAX_ITEMS.doorbell_reply_phrases,
                      )}
                    class="btn btn-secondary btn-compact"
                  >
                    ${store.t("shared.add_phrase")}
                  </button>
                </div>
                ${replyPhrases.length
                  ? (() => {
                      const replyKeys = buildStableStringListKeys(replyPhrases, "reply");
                      return renderSortableList({
                        id: "hub-list-doorbell_reply_phrases",
                        ariaLabel: store.t("shared.doorbell_reply_phrases"),
                        items: replyPhrases,
                        overlay: store.localeOverlay,
                        getKey: (_val, idx) => replyKeys[idx] ?? `reply:${idx}`,
                        getLabel: (val, idx) =>
                          val || `${store.t("shared.doorbell_reply_aria")} ${idx + 1}`,
                        canMoveItem: () => canWriteSys,
                        onReorder: (fromIdx, toIdx) =>
                          store.entity.reorderStringListRows(
                            "doorbell_reply_phrases",
                            fromIdx,
                            toIdx,
                          ),
                        renderContent: (val, idx) => html`<div class="hub-slot-row">
                          <input
                            type="text"
                            ?disabled=${!canWriteSys}
                            maxlength=${String(PROTOCOL_LIMITS.doorbell_reply_phrase_max_bytes)}
                            aria-label=${`${store.t("shared.doorbell_reply_aria")} ${idx + 1}`}
                            placeholder=${store.t("shared.doorbell_reply_placeholder")}
                            .value=${focusSafe(val)}
                            @change=${(ev: Event) =>
                              store.entity.updateStringListRow(
                                "doorbell_reply_phrases",
                                idx,
                                (ev.currentTarget as HTMLInputElement).value,
                              )}
                          />
                        </div>`,
                        renderActions: (_val, idx) =>
                          renderTrashIconButton(
                            store.t("shared.remove_doorbell_phrase"),
                            () => store.entity.removeStringListRow("doorbell_reply_phrases", idx),
                            !canWriteSys,
                          ),
                      });
                    })()
                  : nothing}
              </div>`;
            })()}

            ${store.cameraPreviewUrl
              ? (() => {
                  const previewId = store.activeCameraPreviewEntity;
                  const previewEff = previewId
                    ? resolveEffectiveCameraConfig(store, previewId)
                    : null;
                  const previewChoice = previewId
                    ? findCatalogChoice(cat.cameras, previewId)
                    : undefined;
                  const previewName =
                    previewEff?.label ||
                    formatCatalogEntityLabel(previewChoice?.name, previewId);
                  return html`<div id="cam-preview-box" class="cam-preview">
                    <div class="input-action-row">
                      <span class="field-label">
                        ${store.t("shared.preview_heading", {
                          entity: previewName,
                        })}
                      </span>
                      <button
                        type="button"
                        @click=${() => void store.entity.previewCamera(previewId, true)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${store.t("action.refresh")}
                      </button>
                      <button
                        type="button"
                        @click=${() => store.entity.closeCameraPreview()}
                        class="btn btn-text btn-compact"
                      >
                        ${store.t("action.close")}
                      </button>
                    </div>
                    <img
                      id="cam-preview-img"
                      src=${store.cameraPreviewUrl}
                      alt=${store.t("shared.camera_preview_alt")}
                    />
                  </div>`;
                })()
              : nothing}`,
          footerActions: html`<button
            type="button"
            id="btn-shared-test-door-speaker"
            @click=${() =>
              store.openSystemSection("system_tools", "card-doorbell-intercom-audio")}
            class="btn btn-text"
          >
            ${store.t("shared.test_door_speaker_link")}
          </button>`,
        })}

        ${(() => {
          const pinnedMap = sc?.area_pinned_entities || {};
          const areaEntitiesMap = cat.area_entities || {};
          const areaOptions = (cat.areas || []).filter((a) => {
            const ents = areaEntitiesMap[a.id];
            const pins = pinnedMap[a.id];
            return (ents && ents.length > 0) || (pins && pins.length > 0);
          });
          const activeAreaId = areaOptions.some((a) => a.id === store.selectedPinnedAreaId)
            ? store.selectedPinnedAreaId
            : areaOptions[0]?.id || "";
          const areaEnts: readonly AreaEntityChoice[] = activeAreaId
            ? areaEntitiesMap[activeAreaId] || []
            : [];
          const entById = new Map(areaEnts.map((e) => [e.id, e]));
          const pinnedIds = activeAreaId ? pinnedMap[activeAreaId] || [] : [];
          const pinnedSet = new Set(pinnedIds);
          const remainingEnts = areaEnts.filter((e) => !pinnedSet.has(e.id));
          const pendingEntId = remainingEnts.some((e) => e.id === store.pendingPinnedAreaEntityId)
            ? store.pendingPinnedAreaEntityId
            : "";

          return renderCard({
            id: "card-area-pinned",
            handoffActive: store.isHandoffTarget("card-area-pinned"),
            title: store.t("card.area_pinned"),
            subtitle: store.t("shared.area_pinned_subtitle"),
            contentClass: "stack",
            body: areaOptions.length
              ? html`<div class="settings-list">
                    ${renderSettingsRow({
                      label: store.t("shared.area_pinned_area_label"),
                      forId: "sys-area-pinned-select",
                      control: html`<select
                        id="sys-area-pinned-select"
                        aria-label=${store.t("shared.area_pinned_select_aria")}
                        .value=${live(activeAreaId)}
                        @change=${(ev: Event) => {
                          store.selectedPinnedAreaId = (
                            ev.currentTarget as HTMLSelectElement
                          ).value;
                          store.pendingPinnedAreaEntityId = "";
                          store.host.requestUpdate();
                        }}
                      >
                        ${areaOptions.map((a) => {
                          const cnt = (pinnedMap[a.id] || []).length;
                          const lbl =
                            cnt > 0
                              ? store.t("shared.area_pinned_count", {
                                  name: a.name,
                                  count: fmtNumber(cnt, store.hass, 0),
                                })
                              : a.name;
                          return html`<option
                            value=${a.id}
                            .selected=${live(a.id === activeAreaId)}
                          >
                            ${lbl}
                          </option>`;
                        })}
                      </select>`,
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
                        onReorder: (fromIdx, toIdx) =>
                          store.entity.reorderAreaPinnedEntities(activeAreaId, fromIdx, toIdx),
                        renderContent: (eid) => {
                          const meta = entById.get(eid);
                          const dom = meta?.domain || eid.split(".", 1)[0] || "";
                          return html`<div class="hub-slot-row">
                            <span>${meta?.name || eid}</span>
                            ${dom
                              ? html`<span class="hub-slot-meta">
                                  <span class="chip">${formatAreaDomainBadge(store, dom)}</span>
                                </span>`
                              : nothing}
                          </div>`;
                        },
                        renderActions: (eid, idx) =>
                          renderTrashIconButton(
                            store.t("shared.area_pinned_remove_aria", {
                              name: entById.get(eid)?.name || eid,
                            }),
                            () => store.entity.removeAreaPinnedEntity(activeAreaId, idx),
                            !canWriteSys,
                          ),
                      })
                    : html`<p class="empty-state">${store.t("shared.area_pinned_empty")}</p>`}
                  ${remainingEnts.length > 0 &&
                  pinnedIds.length < STUDIO_LIMITS.area_pinned_entities_max
                    ? html`<div class="input-action-row">
                        <select
                          id="sys-area-pinned-add"
                          ?disabled=${!canWriteSys}
                          aria-label=${store.t("shared.area_pinned_add_aria")}
                          .value=${live(pendingEntId)}
                          @change=${(ev: Event) => {
                            store.pendingPinnedAreaEntityId = (
                              ev.currentTarget as HTMLSelectElement
                            ).value;
                            store.host.requestUpdate();
                          }}
                        >
                          <option value="" .selected=${live(pendingEntId === "")}>
                            ${store.t("shared.area_pinned_add_placeholder")}
                          </option>
                          ${remainingEnts.map(
                            (e) => html`<option
                              value=${e.id}
                              .selected=${live(e.id === pendingEntId)}
                            >
                              ${`${e.name} (${formatAreaDomainBadge(store, e.domain)})`}
                            </option>`,
                          )}
                        </select>
                        <button
                          type="button"
                          id="btn-area-pinned-add"
                          class="btn btn-secondary btn-compact"
                          ?disabled=${!canWriteSys || !pendingEntId}
                          @click=${() => {
                            if (activeAreaId && pendingEntId) {
                              store.entity.addAreaPinnedEntity(activeAreaId, pendingEntId);
                            }
                          }}
                        >
                          ${store.t("shared.area_pinned_add_btn")}
                        </button>
                      </div>`
                    : nothing}`
              : html`<p class="empty-state">${store.t("shared.area_pinned_no_areas")}</p>`,
          });
        })()}

        ${renderCard({
          id: "card-custom-colors",
          handoffActive: store.isHandoffTarget("card-custom-colors"),
          title: store.t("card.custom_colors"),
          subtitle: store.t("shared.colors_subtitle"),
          headerActions: html`<button
            type="button"
            ?disabled=${!canWriteSys || customColors.length >= STUDIO_LIMITS.custom_colors_max}
            @click=${() => store.tools.openColorWheelModal("system")}
            class="btn btn-secondary btn-compact"
          >
            ${store.t("shared.add_color")}
          </button>`,
          contentClass: "settings-list",
          body: html`<div id="sys-custom-colors-list" class="settings-list">
            ${customColors.length
              ? customColors.map((p) => {
                  const h = p.hex.toUpperCase();
                  const swStyle = `--swatch-color:${h}`;
                  return renderSettingsRow({
                    descId: `custom-color-desc-${h}`,
                    labelHtml: html`<span class="row-label">
                      <span class="swatch" style=${swStyle} aria-hidden="true"></span>
                      ${p.name || h}
                    </span>`,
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
