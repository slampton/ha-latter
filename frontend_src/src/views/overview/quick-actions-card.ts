/**
 * Device Overview — Quick Actions Card (`views/overview/quick-actions-card.ts`, `D-066`).
 */

import {
  renderCard,
  renderDeviceEntityRow,
  renderQuickActionGrid,
  renderSettingsRow,
} from "../../components/controls.js";
import { renderBoundSettingRow } from "../../components/settings-renderer.js";
import type { StudioTranslationKey } from "../../i18n/index.js";
import { html, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { EspHomeEntityItem } from "../../types.js";
import { entityLabel } from "../../utils/format.js";

const QA_LABEL_KEYS: Readonly<Record<string, StudioTranslationKey>> = {
  find_my: "dev_overview.qa_find_my",
  trigger_va: "dev_overview.qa_trigger_va",
  activate_screensaver: "dev_overview.qa_activate_screensaver",
  deactivate_screensaver: "dev_overview.qa_exit_screensaver",
  restart: "dev_overview.qa_restart",
};

function canonicalActionCommand(item: EspHomeEntityItem): string {
  if (item.device_command) return item.device_command;
  if (item.device_class === "identify") return "find_my";
  if (item.device_class === "restart") return "restart";
  const tail = (item.key || item.entity_id.split(".", 2)[1] || "").toLowerCase();
  if (tail === "find_my" || tail.endsWith("_find_my_device") || tail.endsWith("_find_my")) return "find_my";
  if (tail === "trigger_va" || tail.endsWith("_trigger_voice_assistant") || tail.endsWith("_trigger_va")) return "trigger_va";
  if (tail === "activate_screensaver" || tail.endsWith("_activate_screensaver")) return "activate_screensaver";
  if (tail === "deactivate_screensaver" || tail.endsWith("_deactivate_screensaver")) return "deactivate_screensaver";
  if (tail === "hibernate" || tail.endsWith("_hibernate_device") || tail.endsWith("_hibernate")) return "hibernate";
  if (tail === "restart" || tail.endsWith("_actions_restart_device")) return "restart";
  return "";
}

function resolveExternalMusicSpeakerLabel(store: StudioStore, defaultSpkId: string): string {
  const friendlyRaw = store.hass?.states?.[defaultSpkId]?.attributes?.friendly_name;
  if (typeof friendlyRaw === "string" && friendlyRaw.trim()) return friendlyRaw.trim();
  const catName = (store.state?.catalog?.ma_speakers || []).find((s) => s.id === defaultSpkId)?.name || "";
  const idSuffix = ` (${defaultSpkId})`;
  if (catName.endsWith(idSuffix) && catName.slice(0, -idSuffix.length).trim()) {
    return catName.slice(0, -idSuffix.length).trim();
  }
  return catName.trim() || defaultSpkId;
}

export function renderOverviewQuickActionsCard(
  store: StudioStore,
  opts: { isBleOnly: boolean; isOffline: boolean },
): TemplateResult | typeof nothing {
  const { isBleOnly, isOffline } = opts;
  if (isBleOnly) return nothing;
  const data = store.state;
  const cfg = data?.config || {};
  const live = data?.live || {};

  const sectionActionItems = store.entity.getSectionItems("actions");
  const synthesizedButtons: EspHomeEntityItem[] = (data?.quick_actions || []).map((qa) => {
    const cmd = qa.device_command || qa.key;
    const labelKey = QA_LABEL_KEYS[cmd];
    const deviceClass = qa.device_class || (cmd === "find_my" ? "identify" : cmd === "restart" ? "restart" : undefined);
    return {
      entity_id: `cmd:${qa.key}`,
      domain: "button",
      name: labelKey ? store.t(labelKey) : entityLabel(qa.label),
      state: qa.state,
      key: qa.key,
      device_command: qa.device_command,
      ...(deviceClass !== undefined ? { device_class: deviceClass } : {}),
    };
  });
  const synthesizedCmdSet = new Set(synthesizedButtons.map((sb) => canonicalActionCommand(sb)).filter(Boolean));
  const allQuickActionButtons = synthesizedButtons.concat(
    sectionActionItems.filter((it) => it.domain === "button" && (!canonicalActionCommand(it) || !synthesizedCmdSet.has(canonicalActionCommand(it)))),
  );
  const harmlessQuickButtons = allQuickActionButtons.filter((b) => canonicalActionCommand(b) !== "restart");
  const restartButton = allQuickActionButtons.find((b) => canonicalActionCommand(b) === "restart") || null;

  const speakerVolId = data?.speaker_volume?.entity_id || "";
  const otherQuickItemsRaw = sectionActionItems.filter((it) => it.domain !== "button");
  if (data?.speaker_volume && !otherQuickItemsRaw.some((it) => it.entity_id === speakerVolId)) {
    otherQuickItemsRaw.push(data.speaker_volume);
  }
  const localSpkId = String(live.local_speaker || speakerVolId).trim();
  const defaultSpkId = String(cfg.default_speaker || "").trim();
  const speakerVolumeDesc = defaultSpkId && defaultSpkId !== localSpkId
    ? store.t("dev_overview.speaker_volume_desc_remote", { speaker: resolveExternalMusicSpeakerLabel(store, defaultSpkId) })
    : store.t("dev_overview.speaker_volume_desc");

  const dndPref = store.entity.getPref("do_not_disturb");
  const otherQuickItems = isOffline
    ? otherQuickItemsRaw.map((it) => ({ ...it, state: "unavailable" }))
    : otherQuickItemsRaw;
  const hasQuickControls =
    harmlessQuickButtons.length > 0 || Boolean(dndPref) || otherQuickItems.length > 0 || Boolean(restartButton);

  return renderCard({
    id: "card-device-quick-actions",
    title: store.t("card.quick_actions"),
    contentClass: "settings-list",
    body: hasQuickControls
      ? html`${renderQuickActionGrid(store, harmlessQuickButtons, isOffline)}
          ${dndPref ? renderBoundSettingRow(store, "do_not_disturb", { binding: { kind: "device", pref: dndPref } }) : nothing}
          ${otherQuickItems.map((it) =>
            renderDeviceEntityRow(store, it, speakerVolId && it.entity_id === speakerVolId ? speakerVolumeDesc : undefined),
          )}
          ${restartButton
            ? renderSettingsRow({
                id: "row-restart-device",
                label: store.t("dev_overview.restart_device"),
                description: store.t("dev_overview.restart_device_desc"),
                control: html`<button
                  type="button"
                  id="btn-restart-device"
                  data-entity-id=${restartButton.entity_id}
                  ?disabled=${isOffline || !store.can("devices.operate") || String(restartButton.state ?? "") === "unavailable"}
                  @click=${() => store.entity.requestRestartDevice(restartButton)}
                  class="btn btn-danger btn-compact"
                >
                  ${store.t("dev_overview.restart_btn")}
                </button>`,
              })
            : nothing}`
      : html`<p class="empty-state">${store.t("dev_overview.empty_quick_actions")}</p>`,
  });
}
