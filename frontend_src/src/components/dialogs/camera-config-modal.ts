/**
 * Per-Camera Options Modal (`#latter-camera-config-modal`, `D-073`, `D-111`).
 */

import { PROTOCOL_LIMITS } from "../../constants.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import type { CameraConfig, CatalogChoice } from "../../types.js";
import { formatCatalogEntityLabel } from "../../utils/format.js";
import { renderSettingsRow, renderSwitchRow } from "../controls.js";
import { renderLatterDialog } from "./latter-dialog.js";

export function resolveEffectiveCameraConfig(
  store: StudioStore,
  cameraId: string,
): {
  label: string;
  showListen: boolean;
  showTalk: boolean;
  showReply: boolean;
  unlockEntity: string;
  meta: CatalogChoice | undefined;
} {
  const meta = (store.state?.catalog?.cameras || []).find((c) => c.id === cameraId);
  const stored = (store.state?.system_config?.camera_configs || {})[cameraId] || {};
  const isDoorbell = Boolean(meta?.is_doorbell);
  const hwAudio = Boolean(meta?.has_audio);
  const hwTalk = Boolean(meta?.has_talkback);
  return {
    label: String(stored.label || "").trim(),
    showListen: typeof stored.show_listen === "boolean" ? stored.show_listen : isDoorbell && hwAudio,
    showTalk: typeof stored.show_talk === "boolean" ? stored.show_talk : isDoorbell && hwTalk,
    showReply: typeof stored.show_reply === "boolean" ? stored.show_reply : isDoorbell && hwTalk,
    unlockEntity: String(stored.unlock_entity || "").trim(),
    meta,
  };
}

export function openCameraConfigModal(store: StudioStore, cameraId: string): void {
  const cleanId = String(cameraId || "").trim();
  if (!cleanId) return;
  store.modalError = "";
  const eff = resolveEffectiveCameraConfig(store, cleanId);
  store.cameraConfigModal = {
    open: true,
    cameraId: cleanId,
    label: eff.label,
    showListen: eff.showListen,
    showTalk: eff.showTalk,
    showReply: eff.showReply,
    unlockEntity: eff.unlockEntity,
  };
  store.host.requestUpdate();
}

export function closeCameraConfigModal(store: StudioStore): void {
  store.modalError = "";
  if (!store.cameraConfigModal.open) return;
  store.cameraConfigModal = { ...store.cameraConfigModal, open: false };
  store.host.requestUpdate();
}

export function saveCameraConfigModal(store: StudioStore): void {
  const m = store.cameraConfigModal;
  const camId = String(m.cameraId || "").trim();
  if (!camId) {
    closeCameraConfigModal(store);
    return;
  }
  const existing = { ...(store.state?.system_config?.camera_configs || {}) };
  const nextEntry: CameraConfig = {
    show_listen: Boolean(m.showListen),
    show_talk: Boolean(m.showTalk),
    show_reply: Boolean(m.showReply),
  };
  const cleanLabel = String(m.label || "")
    .replace(/[|\x1e\x1f\r\n]/g, " ")
    .trim()
    .slice(0, PROTOCOL_LIMITS.camera_name_max_bytes);
  if (cleanLabel) nextEntry.label = cleanLabel;
  const cleanUnlock = String(m.unlockEntity || "").trim();
  if (cleanUnlock.startsWith("lock.") || cleanUnlock.startsWith("cover.")) {
    nextEntry.unlock_entity = cleanUnlock;
  }
  existing[camId] = nextEntry;
  store.entity.stageSystemSetting("camera_configs", existing);
  closeCameraConfigModal(store);
}

export function renderCameraConfigDialog(store: StudioStore): TemplateResult {
  const m = store.cameraConfigModal;
  const isOpen = Boolean(m.open && m.cameraId);
  const close = (): void => closeCameraConfigModal(store);
  if (!isOpen) {
    return renderLatterDialog({
      id: "latter-camera-config-modal",
      open: false,
      suspended: store.confirmModal.open,
      labelledBy: "latter-cam-cfg-title",
      errorMessage: store.modalError,
      onRequestClose: close,
      body: nothing,
    });
  }

  const canWrite = store.can("system.write");
  const shielded = !store.can("privacy.shielded");
  const cat = store.state?.catalog || {};
  const meta = (cat.cameras || []).find((c) => c.id === m.cameraId);
  const haName = formatCatalogEntityLabel(meta?.name, m.cameraId);
  const locks = cat.locks || [];
  const garages = cat.garages || [];
  const hasUnlockChoice =
    !m.unlockEntity ||
    locks.some((l) => l.id === m.unlockEntity) ||
    garages.some((g) => g.id === m.unlockEntity);

  const renderGroup = (label: string, list: readonly CatalogChoice[]): TemplateResult | typeof nothing =>
    list.length
      ? html`<optgroup label=${label}>
          ${list.map(
            (it) => html`<option value=${it.id} .selected=${live(m.unlockEntity === it.id)}>
              ${formatCatalogEntityLabel(it.name, it.id)}
            </option>`,
          )}
        </optgroup>`
      : nothing;

  return renderLatterDialog({
    id: "latter-camera-config-modal",
    open: true,
    suspended: store.confirmModal.open,
    labelledBy: "latter-cam-cfg-title",
    errorMessage: store.modalError,
    politeText: store.politeAnnouncement,
    assertiveText: store.assertiveAnnouncement,
    onRequestClose: close,
    body: html`<div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-cam-cfg-title" class="dialog-title">${store.t("shared.cam_cfg_title")}</h1>
      </div>
      <p class="dialog-text">${haName !== m.cameraId ? `${haName} (${m.cameraId})` : m.cameraId}</p>
      ${shielded
        ? html`<div role="status" class="alert alert-info">
            <div class="alert-body">
              <strong>${store.t("privacy.shield_title")}</strong>
              <span>${store.t("privacy.shield_camera_desc")}</span>
            </div>
          </div>`
        : nothing}
      <div class="settings-list">
        ${renderSettingsRow({
          label: store.t("shared.cam_cfg_label"),
          description: store.t("shared.cam_cfg_label_desc"),
          forId: "cam-cfg-label",
          control: html`<input
            id="cam-cfg-label"
            type="text"
            maxlength=${String(PROTOCOL_LIMITS.camera_name_max_bytes)}
            placeholder=${haName}
            ?disabled=${!canWrite}
            .value=${focusSafe(m.label)}
            @input=${(ev: Event) => {
              store.cameraConfigModal = { ...store.cameraConfigModal, label: (ev.currentTarget as HTMLInputElement).value };
            }}
          />`,
        })}
        ${renderSwitchRow({
          id: "cam-cfg-listen",
          label: store.t("shared.cam_cfg_listen"),
          description: store.t("shared.cam_cfg_listen_desc"),
          disabled: !canWrite,
          checked: m.showListen,
          onChange: (showListen) => {
            store.cameraConfigModal = { ...store.cameraConfigModal, showListen };
            store.host.requestUpdate();
          },
        })}
        ${renderSwitchRow({
          id: "cam-cfg-talk",
          label: store.t("shared.cam_cfg_talk"),
          description: meta?.has_talkback ? store.t("shared.cam_cfg_talk_desc") : store.t("shared.cam_cfg_talk_no_speaker_desc"),
          disabled: !canWrite,
          checked: m.showTalk,
          onChange: (showTalk) => {
            store.cameraConfigModal = { ...store.cameraConfigModal, showTalk };
            store.host.requestUpdate();
          },
        })}
        ${renderSwitchRow({
          id: "cam-cfg-reply",
          label: store.t("shared.cam_cfg_reply"),
          description: store.t("shared.cam_cfg_reply_desc"),
          disabled: !canWrite,
          checked: m.showReply,
          onChange: (showReply) => {
            store.cameraConfigModal = { ...store.cameraConfigModal, showReply };
            store.host.requestUpdate();
          },
        })}
        ${renderSettingsRow({
          label: store.t("shared.cam_cfg_unlock"),
          description: store.t("shared.cam_cfg_unlock_desc"),
          forId: "cam-cfg-unlock",
          control: html`<select
            id="cam-cfg-unlock"
            ?disabled=${!canWrite}
            .value=${live(m.unlockEntity)}
            @change=${(ev: Event) => {
              store.cameraConfigModal = { ...store.cameraConfigModal, unlockEntity: (ev.currentTarget as HTMLSelectElement).value };
              store.host.requestUpdate();
            }}
          >
            <option value="" .selected=${live(!m.unlockEntity)}>${store.t("shared.cam_cfg_unlock_none")}</option>
            ${!hasUnlockChoice && m.unlockEntity
              ? html`<option value=${m.unlockEntity} .selected=${live(true)}>${m.unlockEntity}</option>`
              : nothing}
            ${renderGroup(store.t("shared.door_locks"), locks)}
            ${renderGroup(store.t("shared.garage_doors"), garages)}
          </select>`,
        })}
      </div>
      <div class="dialog-actions">
        <button type="button" @click=${close} class="btn btn-secondary">${store.t("action.cancel")}</button>
        <button id="cam-cfg-save" type="button" ?disabled=${!canWrite} @click=${() => saveCameraConfigModal(store)} class="btn btn-primary">
          ${store.t("action.save")}
        </button>
      </div>
    </div>`,
  });
}
