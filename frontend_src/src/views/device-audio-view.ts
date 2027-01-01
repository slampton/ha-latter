/**
 * Device Audio View (`audio_voice`, `D-008`, `D-031`, `D-036`, `D-066`, `D-106`).
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderDeviceOfflineBanner,
  renderRangeRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../components/controls.js";
import { renderBoundSettingRow } from "../components/settings-renderer.js";
import { STUDIO_LIMITS, WAKE_WORD_MODELS } from "../constants.js";
import type { StudioTranslationKey } from "../i18n/index.js";
import { html, live, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import { formatWakeWordPresetOption } from "../utils/format.js";

const SOUND_DESC_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  alert_volume: "dev_audio.alert_volume_desc",
  volume_step_size: "dev_audio.local_volume_step_desc",
  game_sound_effects: "dev_audio.game_sfx_desc",
};

export function renderDeviceAudioView(store: StudioStore): TemplateResult {
  const data = store.state;
  const cfg = data?.config || {};
  const caps = data?.capabilities || {};
  const liveData = data?.live || {};
  const canWriteDev = store.can("devices.write");

  const wwModePref = store.entity.getPref("wake_word_mode");
  const wwDisabled = wwModePref ? String(wwModePref.value) === "disabled" : false;
  const wakeScreenPref = store.entity.getPref("wake_screen_on_assist");
  const voiceItems = store.entity.getSectionItems("voice");
  const isWakeWordItem = (it: (typeof voiceItems)[number]): boolean => {
    const k = it.key || (it.entity_id ? it.entity_id.split(".").pop() || "" : "");
    return it.key === "wake_word" || it.key === "wake_word_n" || k.endsWith("_wake_word") || k.endsWith("_wake_word_n");
  };
  const voicePrimary = voiceItems.filter(
    (it) => it.domain !== "assist_satellite" && it.domain !== "timer_list" && !(wwDisabled && isWakeWordItem(it)),
  );

  const normalizeWakeWordToken = (raw: string): string => raw.trim().toLowerCase().replace(/[\s_-]+/g, "_");
  const activeWakeWords = new Set<string>();
  for (const it of voiceItems) {
    if (!isWakeWordItem(it)) continue;
    const st = String(it.state ?? "").trim();
    const low = st.toLowerCase();
    if (st && low !== "no wake word" && low !== "none" && low !== "unknown" && low !== "unavailable") {
      activeWakeWords.add(normalizeWakeWordToken(st));
    }
  }

  const sensitivityRows = wwDisabled
    ? []
    : WAKE_WORD_MODELS.flatMap((meta) => {
        const sensPref = store.entity.getPref(meta.sensKey);
        if (!sensPref) return [];
        const cutoffPref = store.entity.getPref(meta.cutoffKey);
        const curSens = String(sensPref.value ?? "slightly_sensitive");
        const label = store.tPrefLabel(meta.sensKey, sensPref.label);
        const isActive = activeWakeWords.has(normalizeWakeWordToken(meta.wakeWordName));
        const selectId = `cfg-${meta.sensKey}`;
        const sensRow = isActive
          ? renderSettingsRow({
              forId: selectId,
              label,
              labelHtml: html`<label for=${selectId} class="row-label row-label-inline">
                <span>${label}</span>
                <span class="chip chip-primary">${store.t("dev_audio.ww_active_chip")}</span>
              </label>`,
              control: html`<select
                id=${selectId}
                ?disabled=${!canWriteDev}
                .value=${live(curSens)}
                @change=${(ev: Event) => store.entity.stageDeviceSetting(meta.sensKey, (ev.currentTarget as HTMLSelectElement).value, selectId)}
              >
                ${(sensPref.options || []).map(
                  (opt) => html`<option value=${opt} .selected=${live(opt === curSens)}>
                    ${formatWakeWordPresetOption(meta.sensKey, opt, store.tPrefOption(meta.sensKey, opt))}
                  </option>`,
                )}
              </select>`,
            })
          : renderBoundSettingRow(store, meta.sensKey, { binding: { kind: "device", pref: sensPref } });

        const rows: Array<TemplateResult | typeof nothing> = [sensRow];
        if (curSens === "custom" && cutoffPref) {
          rows.push(
            renderBoundSettingRow(store, meta.cutoffKey, {
              description: store.t("dev_audio.ww_cutoff_desc"),
              binding: { kind: "device", pref: cutoffPref },
            }),
          );
        }
        return rows.filter((r): r is TemplateResult => r !== nothing);
      });

  const soundPrefs = store.entity.getPrefs(["alert_volume", "volume_step_size", "game_sound_effects"]);
  const wakeWordGroup = store.entity.isDevicePrefManagedByGroup("wake_word_mode");
  const rawBleEnabled = cfg.ble_beacon_enabled ?? store.entity.getPref("ble_beacon_enabled")?.value;
  const showVoiceFollowsMe = Boolean(rawBleEnabled) && caps.is_roaming_device !== false;

  const savedMa = String(cfg.ma_player_entity || "").trim();
  const resolvedMa = String(liveData.resolved_ma_player || "").trim();
  const maUnmatched = liveData.ma_link_matched === false;
  const isManualMaOverride = String(liveData.ma_link_source || "").trim() === "manual";
  const maPlayersCatalog = data?.catalog?.ma_players;
  const showMaRow = Boolean(
    (maUnmatched || isManualMaOverride) && (maPlayersCatalog?.length || resolvedMa || savedMa || maUnmatched),
  );

  const localSpkId = String(liveData.local_speaker || data?.speaker_volume?.entity_id || "").trim();
  const rawSpeakerChoices = data?.catalog?.ma_speakers || [];
  const speakerChoices = localSpkId
    ? [
        rawSpeakerChoices.find((c) => c.id === localSpkId) || { id: localSpkId, name: localSpkId },
        ...rawSpeakerChoices.filter((c) => c.id !== localSpkId),
      ]
    : rawSpeakerChoices;
  const defaultSpeakerValue = String(cfg.default_speaker || "").trim() || localSpkId;
  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  const isOffline = curDevEntry?.is_online === false;
  const speakerVolumeItem = data?.speaker_volume
    ? isOffline ? { ...data.speaker_volume, state: "unavailable" } : data.speaker_volume
    : null;

  return html`<section id="view-audio_voice">
    ${renderDeviceOfflineBanner(store)}
    <div class="columns">
      <div class="column">
        ${renderCard({
          heading: html`<h2 class="card-title">${store.t("dev_audio.card_voice_wake")}</h2>`,
          headerActions: wakeWordGroup
            ? html`<span class="group-managed-hint">${store.t("dev_common.managed_by_group", { group: wakeWordGroup })}</span>`
            : nothing,
          contentClass: "settings-list",
          body: html`${wwModePref
              ? renderBoundSettingRow(store, "wake_word_mode", {
                  description: store.t("dev_audio.wake_word_mode_desc"),
                  binding: { kind: "device", pref: wwModePref },
                })
              : nothing}
            ${voicePrimary.map((it) => renderDeviceEntityRow(store, it))}
            ${wakeScreenPref
              ? renderBoundSettingRow(store, "wake_screen_on_assist", {
                  description: store.t("dev_audio.wake_screen_on_assist_desc"),
                  binding: { kind: "device", pref: wakeScreenPref },
                })
              : nothing}
            ${showVoiceFollowsMe
              ? html`${renderSwitchRow({
                    rowId: "row-sync-device-area",
                    id: "cfg-sync_device_area",
                    label: store.tPrefLabel("sync_device_area"),
                    description: store.t("dev_audio.vfm_desc"),
                    disabled: !canWriteDev,
                    checked: Boolean(cfg.sync_device_area),
                    onChange: (checked) => store.entity.stageDeviceSetting("sync_device_area", checked, "cfg-sync_device_area"),
                  })}
                  ${cfg.sync_device_area
                    ? renderRangeRow({
                        rowId: "row-area-follow-dwell",
                        id: "cfg-area_follow_dwell_s",
                        label: store.t("dev_audio.vfm_delay_label"),
                        ariaLabel: store.t("dev_audio.vfm_delay_label"),
                        description: store.t("dev_audio.vfm_delay_desc"),
                        disabled: !canWriteDev,
                        value: Number(cfg.area_follow_dwell_s ?? 10),
                        min: STUDIO_LIMITS.area_follow_dwell_min_s,
                        max: STUDIO_LIMITS.area_follow_dwell_max_s,
                        step: 1,
                        unit: "s",
                        hass: store.hass,
                        onCommit: (val) => store.entity.stageDeviceSetting("area_follow_dwell_s", val || 10, "cfg-area_follow_dwell_s"),
                      })
                    : nothing}`
              : nothing}
            ${sensitivityRows.length
              ? html`<details class="sub-collapsible">
                  <summary>${store.t("dev_audio.ww_sensitivity_summary")}</summary>
                  <div class="card-content settings-list">
                    <p class="help-text">${store.t("dev_audio.ww_sensitivity_hint")}</p>
                    ${sensitivityRows}
                  </div>
                </details>`
              : nothing}`,
        })}
      </div>

      <div class="column">
        ${renderCard({
          id: "card-music-playback",
          handoffActive: store.isHandoffTarget("card-music-playback"),
          heading: html`<h2 class="card-title">${store.t("dev_audio.card_music_playback")}</h2>`,
          contentClass: "settings-list",
          body: html`${renderSelectRow({
              id: "cfg-default_speaker",
              label: store.t("dev_audio.default_speaker_label"),
              description: store.t("dev_audio.default_speaker_desc"),
              disabled: !canWriteDev,
              value: defaultSpeakerValue,
              choices: speakerChoices,
              includeEmptyOption: !localSpkId,
              emptyOptionLabel: store.t("dev_audio.default_speaker_area_auto"),
              onChange: (val) => store.entity.stageDeviceSetting("default_speaker", val, "cfg-default_speaker"),
            })}
            ${showMaRow
              ? renderSelectRow({
                  rowId: "row-ma-player-entity",
                  id: "cfg-ma_player_entity",
                  label: store.t("dev_audio.ma_player_label"),
                  description: maUnmatched
                    ? store.t("dev_audio.ma_player_unmatched_desc")
                    : store.t("dev_audio.ma_player_manual_desc", { entity: resolvedMa || savedMa }),
                  descId: "desc-ma-player-entity",
                  disabled: !canWriteDev,
                  value: savedMa,
                  choices: maPlayersCatalog,
                  emptyOptionLabel: store.t("dev_audio.ma_player_auto"),
                  onChange: (val) => store.entity.stageDeviceSetting("ma_player_entity", val, "cfg-ma_player_entity"),
                })
              : nothing}
            ${renderSwitchRow({
              id: "cfg-area_handoff",
              label: store.tPrefLabel("area_handoff"),
              description: store.t("dev_audio.area_handoff_desc"),
              disabled: !canWriteDev,
              checked: Boolean(cfg.area_handoff),
              onChange: (checked) => store.entity.stageDeviceSetting("area_handoff", checked, "cfg-area_handoff"),
            })}`,
        })}
        ${speakerVolumeItem || soundPrefs.length > 0
          ? renderCard({
              id: "card-device-sound",
              heading: html`<h2 class="card-title">${store.t("dev_audio.card_device_sound")}</h2>`,
              contentClass: "settings-list",
              body: html`${speakerVolumeItem ? renderDeviceEntityRow(store, speakerVolumeItem, store.t("dev_audio.speaker_volume_desc")) : nothing}
                ${soundPrefs.map((p) =>
                  renderBoundSettingRow(store, p.key, {
                    description: SOUND_DESC_KEYS[p.key] ? store.t(SOUND_DESC_KEYS[p.key]!) : undefined,
                    binding: { kind: "device", pref: p },
                  }),
                )}`,
            })
          : nothing}
      </div>
    </div>
  </section>`;
}
