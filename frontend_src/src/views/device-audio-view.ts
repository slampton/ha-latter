/**
 * Device Audio View (`audio_voice`, `D-008`, `D-031`, `D-036`, `D-066`, `D-106`):
 * - Column 1: Voice assistant & wake word (hides `Voice Follows Me` & delay when `ble_beacon_enabled` is Off).
 * - Column 2: Two separate cards — `Music playback` (`Default music speaker`, conditional built-in MA pairing
 *   only when unmatched or manually overridden, and `Media Area handoff`) above `Built-in speaker & alerts`
 *   (live `Speaker volume`, `Alert volume`, `Local volume step`, and `Game sound effects`).
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderDeviceOfflineBanner,
  renderPrefControlRow,
  renderRangeRow,
  renderSelectRow,
  renderSettingsRow,
  renderSwitchRow,
} from "../components/controls.js";
import { STUDIO_LIMITS, WAKE_WORD_MODELS } from "../constants.js";
import { html, live, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import { formatWakeWordCutoff, formatWakeWordPresetOption } from "../utils/format.js";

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
  const voicePrimary = voiceItems.filter((it) => {
    if (it.domain === "assist_satellite" || it.domain === "timer_list") return false;
    const k = it.key || (it.entity_id ? it.entity_id.split(".").pop() || "" : "");
    if (
      wwDisabled &&
      (it.key === "wake_word" ||
        it.key === "wake_word_n" ||
        k.endsWith("_wake_word") ||
        k.endsWith("_wake_word_n"))
    ) {
      return false;
    }
    return true;
  });

  const normalizeWakeWordToken = (raw: string): string =>
    raw.trim().toLowerCase().replace(/[\s_-]+/g, "_");
  const activeWakeWords = new Set<string>();
  for (const it of voiceItems) {
    const k = it.key || (it.entity_id ? it.entity_id.split(".").pop() || "" : "");
    if (
      it.key === "wake_word" ||
      it.key === "wake_word_n" ||
      k.endsWith("_wake_word") ||
      k.endsWith("_wake_word_n")
    ) {
      const st = String(it.state ?? "").trim();
      const low = st.toLowerCase();
      if (
        st &&
        low !== "no wake word" &&
        low !== "none" &&
        low !== "unknown" &&
        low !== "unavailable"
      ) {
        activeWakeWords.add(normalizeWakeWordToken(st));
      }
    }
  }

  const sensitivityRows = wwDisabled
    ? []
    : WAKE_WORD_MODELS.flatMap((meta) => {
        const sensPref = store.entity.getPref(meta.sensKey);
        if (!sensPref) return [];
        const cutoffPref = store.entity.getPref(meta.cutoffKey);
        const curSens = String(sensPref.value ?? "slightly_sensitive");
        const opts = sensPref.options || [];
        const label = store.tPrefLabel(meta.sensKey, sensPref.label);
        const isActive = activeWakeWords.has(normalizeWakeWordToken(meta.wakeWordName));
        const selectId = `cfg-${meta.sensKey}`;
        const rows: TemplateResult[] = [
          renderSettingsRow({
            forId: selectId,
            label,
            labelHtml: html`<label for=${selectId} class="row-label row-label-inline">
              <span>${label}</span>
              ${isActive
                ? html`<span class="chip chip-primary">${store.t("dev_audio.ww_active_chip")}</span>`
                : nothing}
            </label>`,
            control: html`<select
              id=${selectId}
              ?disabled=${!canWriteDev}
              .value=${live(curSens)}
              @change=${(ev: Event) =>
                store.entity.stageDeviceSetting(
                  meta.sensKey,
                  (ev.currentTarget as HTMLSelectElement).value,
                  selectId,
                )}
            >
              ${opts.map(
                (opt) => html`<option value=${opt} .selected=${live(opt === curSens)}>
                  ${formatWakeWordPresetOption(meta.sensKey, opt, store.tPrefOption(meta.sensKey, opt))}
                </option>`,
              )}
            </select>`,
          }),
        ];
        if (curSens === "custom" && cutoffPref) {
          const min = cutoffPref.min ?? 77;
          const max = cutoffPref.max ?? 254;
          const step = cutoffPref.step ?? 1;
          const rawNum = Number(cutoffPref.value);
          const cutoffVal = Number.isFinite(rawNum) ? rawNum : min;
          const cutoffLabel = store.tPrefLabel(meta.cutoffKey, cutoffPref.label);
          const cutoffId = `cfg-${meta.cutoffKey}`;
          rows.push(
            renderRangeRow({
              id: cutoffId,
              label: cutoffLabel,
              ariaLabel: cutoffLabel,
              description: store.t("dev_audio.ww_cutoff_desc"),
              disabled: !canWriteDev,
              value: cutoffVal,
              min,
              max,
              step,
              formatValue: formatWakeWordCutoff,
              hass: store.hass,
              onCommit: (val) => store.entity.stageDeviceSetting(meta.cutoffKey, val, cutoffId),
            }),
          );
        }
        return rows;
      });

  const soundPrefs = store.entity.getPrefs([
    "alert_volume",
    "volume_step_size",
    "game_sound_effects",
  ]);
  const soundPrefDesc = (key: string): string | undefined => {
    if (key === "alert_volume") return store.t("dev_audio.alert_volume_desc");
    if (key === "volume_step_size") return store.t("dev_audio.local_volume_step_desc");
    if (key === "game_sound_effects") return store.t("dev_audio.game_sfx_desc");
    return undefined;
  };
  const wakeWordGroup = store.entity.isDevicePrefManagedByGroup("wake_word_mode");

  // Hide `Voice Follows Me` & dwell delay when `ble_beacon_enabled` is Off (Static mode)
  const rawBleEnabled =
    cfg.ble_beacon_enabled ?? store.entity.getPref("ble_beacon_enabled")?.value;
  const showVoiceFollowsMe =
    Boolean(rawBleEnabled) && caps.is_roaming_device !== false;
  const dwellSeconds = Number(cfg.area_follow_dwell_s ?? 10);

  const savedMa = String(cfg.ma_player_entity || "").trim();
  const resolvedMa = String(liveData.resolved_ma_player || "").trim();
  const maLinkSource = String(liveData.ma_link_source || "").trim();
  const maUnmatched = liveData.ma_link_matched === false;
  const isManualMaOverride = maLinkSource === "manual";
  const maPlayersCatalog = data?.catalog?.ma_players;
  const showMaRow = Boolean(
    (maUnmatched || isManualMaOverride) &&
      ((maPlayersCatalog && maPlayersCatalog.length > 0) ||
        resolvedMa ||
        savedMa ||
        maUnmatched),
  );
  const maDescription = maUnmatched
    ? store.t("dev_audio.ma_player_unmatched_desc")
    : store.t("dev_audio.ma_player_manual_desc", { entity: resolvedMa || savedMa });

  const localSpkId = String(
    liveData.local_speaker || data?.speaker_volume?.entity_id || "",
  ).trim();
  const rawSpeakerChoices = data?.catalog?.ma_speakers || [];
  let speakerChoices = rawSpeakerChoices;
  if (localSpkId) {
    const localChoice = rawSpeakerChoices.find((c) => c.id === localSpkId);
    const otherChoices = rawSpeakerChoices.filter((c) => c.id !== localSpkId);
    speakerChoices = localChoice
      ? [localChoice, ...otherChoices]
      : [{ id: localSpkId, name: localSpkId }, ...otherChoices];
  }
  const defaultSpeakerValue = String(cfg.default_speaker || "").trim() || localSpkId;
  const curDevEntry =
    (data?.system_devices || []).find((d) => d.subentry_id === store.activeSubentryId) ||
    (data?.system_devices || []).find((d) => d.is_current);
  const isOffline = curDevEntry?.is_online === false;
  const speakerVolumeItem = data?.speaker_volume
    ? isOffline
      ? { ...data.speaker_volume, state: "unavailable" }
      : data.speaker_volume
    : null;
  const hasDeviceSoundCard = Boolean(speakerVolumeItem) || soundPrefs.length > 0;

  return html`<section id="view-audio_voice">
    ${renderDeviceOfflineBanner(store)}

    <div class="columns">
      <div class="column">
        ${renderCard({
          heading: html`<h2 class="card-title">${store.t("dev_audio.card_voice_wake")}</h2>`,
          headerActions: wakeWordGroup
            ? html`<span class="group-managed-hint">
                ${store.t("dev_common.managed_by_group", { group: wakeWordGroup })}
              </span>`
            : nothing,
          contentClass: "settings-list",
          body: html`${wwModePref
              ? renderPrefControlRow(
                  store,
                  wwModePref,
                  undefined,
                  store.t("dev_audio.wake_word_mode_desc"),
                )
              : nothing}
            ${voicePrimary.map((it) => renderDeviceEntityRow(store, it))}
            ${wakeScreenPref
              ? renderPrefControlRow(
                  store,
                  wakeScreenPref,
                  undefined,
                  store.t("dev_audio.wake_screen_on_assist_desc"),
                )
              : nothing}
            ${showVoiceFollowsMe
              ? html`${renderSwitchRow({
                    rowId: "row-sync-device-area",
                    id: "cfg-sync_device_area",
                    label: store.tPrefLabel("sync_device_area"),
                    description: store.t("dev_audio.vfm_desc"),
                    disabled: !canWriteDev,
                    checked: Boolean(cfg.sync_device_area),
                    onChange: (checked) =>
                      store.entity.stageDeviceSetting(
                        "sync_device_area",
                        checked,
                        "cfg-sync_device_area",
                      ),
                  })}
                  ${cfg.sync_device_area
                    ? renderRangeRow({
                        rowId: "row-area-follow-dwell",
                        id: "cfg-area_follow_dwell_s",
                        label: store.t("dev_audio.vfm_delay_label"),
                        ariaLabel: store.t("dev_audio.vfm_delay_label"),
                        description: store.t("dev_audio.vfm_delay_desc"),
                        disabled: !canWriteDev,
                        value: dwellSeconds,
                        min: STUDIO_LIMITS.area_follow_dwell_min_s,
                        max: STUDIO_LIMITS.area_follow_dwell_max_s,
                        step: 1,
                        unit: "s",
                        hass: store.hass,
                        onCommit: (val) =>
                          store.entity.stageDeviceSetting(
                            "area_follow_dwell_s",
                            val || 10,
                            "cfg-area_follow_dwell_s",
                          ),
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
          heading: html`<h2 class="card-title">
            ${store.t("dev_audio.card_music_playback")}
          </h2>`,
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
              onChange: (val) =>
                store.entity.stageDeviceSetting("default_speaker", val, "cfg-default_speaker"),
            })}
            ${showMaRow
              ? renderSelectRow({
                  rowId: "row-ma-player-entity",
                  id: "cfg-ma_player_entity",
                  label: store.t("dev_audio.ma_player_label"),
                  description: maDescription,
                  descId: "desc-ma-player-entity",
                  disabled: !canWriteDev,
                  value: savedMa,
                  choices: maPlayersCatalog,
                  emptyOptionLabel: store.t("dev_audio.ma_player_auto"),
                  onChange: (val) =>
                    store.entity.stageDeviceSetting(
                      "ma_player_entity",
                      val,
                      "cfg-ma_player_entity",
                    ),
                })
              : nothing}
            ${renderSwitchRow({
              id: "cfg-area_handoff",
              label: store.tPrefLabel("area_handoff"),
              description: store.t("dev_audio.area_handoff_desc"),
              disabled: !canWriteDev,
              checked: Boolean(cfg.area_handoff),
              onChange: (checked) =>
                store.entity.stageDeviceSetting("area_handoff", checked, "cfg-area_handoff"),
            })}`,
        })}
        ${hasDeviceSoundCard
          ? renderCard({
              id: "card-device-sound",
              heading: html`<h2 class="card-title">
                ${store.t("dev_audio.card_device_sound")}
              </h2>`,
              contentClass: "settings-list",
              body: html`${speakerVolumeItem
                  ? renderDeviceEntityRow(
                      store,
                      speakerVolumeItem,
                      store.t("dev_audio.speaker_volume_desc"),
                    )
                  : nothing}
                ${soundPrefs.map((p) =>
                  renderPrefControlRow(store, p, undefined, soundPrefDesc(p.key)),
                )}`,
            })
          : nothing}
      </div>
    </div>
  </section>`;
}
