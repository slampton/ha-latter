/**
 * `store.tools` Controller (`ToolsController`, `D-064`, `D-066`):
 * - Shared confirmation dialog orchestration (`confirmModal`, `openConfirm`, `closeConfirm`, `runConfirmedAction`)
 * - Security PIN, HMAC signing key rotation, System & Device diagnostics, & Support version copy
 * - Modals (`colorWheelModal.painted`, `resetModal`, `addBleModal`)
 * - Discovered `adopt` (with post-adopt jump to `adopted_subentry_id`) + `ignore` / `unignore`
 * - Announcements, strict v1 backup/restore, & timezone-formatted System/Device logs
 */

import { formatWsError } from "../api/ws-client.js";
import { STUDIO_REV } from "../constants.js";
import type { CustomColor, StudioScope } from "../types.js";
import {
  copyTextToClipboard,
  defaultThemeHex,
  fmtDateTime,
  isValidHexColor,
  triggerJsonDownload,
} from "../utils/format.js";
import {
  type ConfirmModalState,
  emptyConfirmModalState,
  type OpenConfirmOptions,
  type StudioStoreContext,
  type ToolsControllerContract,
} from "./store-types.js";

export { type ConfirmModalState, emptyConfirmModalState, type OpenConfirmOptions };

export class ToolsController implements ToolsControllerContract {
  private readonly store: StudioStoreContext;

  constructor(store: StudioStoreContext) {
    this.store = store;
  }

  // ---------- Shared Confirmation Dialog (`D-064`) ----------

  openConfirm(opts: OpenConfirmOptions): void {
    this.store.modalError = "";
    this.store.confirmModal = {
      open: true,
      kind: opts.kind || "confirm",
      title: opts.title,
      consequence: opts.consequence,
      confirmLabel: opts.confirmLabel,
      cancelLabel: opts.cancelLabel || this.store.t("action.cancel"),
      danger: opts.danger !== false,
      blastRadiusCount: opts.blastRadiusCount ?? null,
      blastRadiusLabel: opts.blastRadiusLabel || "",
      busy: false,
      onConfirm: opts.onConfirm,
      onDownloadBackupFirst: opts.onDownloadBackupFirst ?? null,
    };
    this.store.host.requestUpdate();
  }

  closeConfirm(): void {
    if (this.store.confirmModal.busy) return;
    this.store.modalError = "";
    this.store.confirmModal = emptyConfirmModalState();
    this.store.host.requestUpdate();
  }

  async runConfirmedAction(): Promise<void> {
    const action = this.store.confirmModal.onConfirm;
    if (!action || this.store.confirmModal.busy) return;
    this.store.modalError = "";
    this.store.confirmModal = { ...this.store.confirmModal, busy: true };
    this.store.host.requestUpdate();
    try {
      await action();
      if (!this.store.modalError) {
        this.store.confirmModal = emptyConfirmModalState();
      }
    } catch (err) {
      if (!this.store.modalError) {
        this.store.showToast(formatWsError(err, this.store.t("confirm.action_failed")), true);
      }
    } finally {
      if (this.store.confirmModal.busy) {
        this.store.confirmModal = { ...this.store.confirmModal, busy: false };
      }
      this.store.host.requestUpdate();
    }
  }

  // ---------- Security PIN & Signing Key Rotation ----------

  async saveSecurityPin(fromScope: StudioScope): Promise<void> {
    const rawPin = (
      fromScope === "device" ? this.store.devicePinDraft : this.store.systemPinDraft
    ).trim();
    if (!/^\d{4,12}$/.test(rawPin)) {
      this.store.showToast(this.store.t("security.pin_format_error"), true);
      return;
    }
    const targetSubentryId = fromScope === "device" ? this.store.activeSubentryId : "";
    this.store.pinBusy = true;
    this.store.host.requestUpdate();
    try {
      if (targetSubentryId) {
        await this.store.entity.flushDeviceBucket(targetSubentryId);
      } else {
        await this.store.entity.flushSystemSettings();
      }
      const payload: Record<string, unknown> = { pin: rawPin };
      if (targetSubentryId) payload.subentry_id = targetSubentryId;
      const res = await this.store.ws.runSystemCommand(
        "set_security_pin",
        payload,
        this.store.activeSubentryId || null,
      );
      this.store.devicePinDraft = "";
      this.store.systemPinDraft = "";
      this.store.showDevicePin = false;
      this.store.showSystemPin = false;
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("security.pin_saved"));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("security.pin_save_failed")), true);
    } finally {
      this.store.pinBusy = false;
      this.store.host.requestUpdate();
    }
  }

  async clearSecurityPin(fromScope: StudioScope): Promise<void> {
    const targetSubentryId = fromScope === "device" ? this.store.activeSubentryId : "";
    this.store.pinBusy = true;
    this.store.host.requestUpdate();
    try {
      if (targetSubentryId) {
        await this.store.entity.flushDeviceBucket(targetSubentryId);
      } else {
        await this.store.entity.flushSystemSettings();
      }
      const payload: Record<string, unknown> = { clear: true };
      if (targetSubentryId) payload.subentry_id = targetSubentryId;
      const res = await this.store.ws.runSystemCommand(
        "set_security_pin",
        payload,
        this.store.activeSubentryId || null,
      );
      this.store.devicePinDraft = "";
      this.store.systemPinDraft = "";
      this.store.showDevicePin = false;
      this.store.showSystemPin = false;
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("security.pin_cleared"));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("security.pin_clear_failed")), true);
    } finally {
      this.store.pinBusy = false;
      this.store.host.requestUpdate();
    }
  }

  requestClearSecurityPin(fromScope: StudioScope): void {
    const displayCount =
      fromScope === "system"
        ? (this.store.state?.system_devices || []).filter((d) => d.kind !== "ble_tag").length
        : 1;
    const bodyKey =
      fromScope === "device" && this.store.hasSystemSecurityPin
        ? "confirm.clear_device_pin.body"
        : "confirm.clear_pin.body";
    this.openConfirm({
      kind: "clear_pin",
      title: this.store.t("confirm.clear_pin.title"),
      consequence: this.store.t(bodyKey),
      confirmLabel: this.store.t("confirm.clear_pin.confirm"),
      danger: true,
      blastRadiusCount: displayCount > 0 ? displayCount : null,
      onConfirm: async () => {
        await this.clearSecurityPin(fromScope);
      },
    });
  }

  async rotateSigningKey(): Promise<void> {
    try {
      const res = await this.store.ws.runSystemCommand(
        "rotate_signing_key",
        {},
        this.store.activeSubentryId || null,
      );
      this.store.entity.clearCameraPreviewCache();
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("security.signing_key_rotated"));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("security.signing_key_rotate_failed")), true);
    }
  }

  requestRotateSigningKey(): void {
    const displayCount = (this.store.state?.system_devices || []).filter(
      (d) => d.kind !== "ble_tag",
    ).length;
    this.openConfirm({
      kind: "rotate_signing_key",
      title: this.store.t("confirm.rotate_signing_key.title"),
      consequence: this.store.t("confirm.rotate_signing_key.body"),
      confirmLabel: this.store.t("confirm.rotate_signing_key.confirm"),
      danger: true,
      blastRadiusCount: displayCount > 0 ? displayCount : null,
      onConfirm: async () => {
        await this.rotateSigningKey();
      },
    });
  }

  // ---------- Diagnostics & Support Card (`D-066`) ----------

  private resolveConfigEntryId(): string {
    return this.store.state?.links?.entry_id || "";
  }

  private async triggerSignedPathDownload(rawPath: string): Promise<void> {
    const signedPath = await this.store.ws.signHaPath(rawPath, 300);
    const a = document.createElement("a");
    a.href = signedPath;
    a.download = "";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  }

  async downloadDeviceDiagnostics(): Promise<void> {
    const entryId = this.resolveConfigEntryId();
    const latterDeviceId = this.store.state?.links?.latter_device_id || "";
    if (!entryId) {
      this.store.showToast(this.store.t("support.diagnostics_unavailable"), true);
      return;
    }
    const rawPath = latterDeviceId
      ? `/api/diagnostics/config_entry/${encodeURIComponent(entryId)}/device/${encodeURIComponent(latterDeviceId)}`
      : `/api/diagnostics/config_entry/${encodeURIComponent(entryId)}`;
    try {
      await this.triggerSignedPathDownload(rawPath);
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("support.diagnostics_failed")), true);
    }
  }

  async downloadSystemDiagnostics(): Promise<void> {
    const entryId = this.resolveConfigEntryId();
    if (!entryId) {
      this.store.showToast(this.store.t("support.diagnostics_unavailable"), true);
      return;
    }
    const rawPath = `/api/diagnostics/config_entry/${encodeURIComponent(entryId)}`;
    try {
      await this.triggerSignedPathDownload(rawPath);
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("support.system_diagnostics_failed")), true);
    }
  }

  formatSystemInfoSummary(): string {
    const info = this.store.state?.system_info;
    const haVer = info?.ha_version || this.store.hass?.config?.version || "—";
    const intVer = info?.integration_version || this.store.state?.version || "—";
    const coreRev = info?.min_firmware_core_rev
      ? String(info.min_firmware_core_rev)
      : "—";
    const studioRev = String(info?.studio_rev ?? STUDIO_REV);
    const devs = this.store.state?.system_devices || [];
    const displayCount = devs.filter((d) => d.kind !== "ble_tag").length;
    const bleTagCount = devs.filter((d) => d.kind === "ble_tag").length;
    return [
      `Home Assistant: ${haVer}`,
      `Latter integration: v${intVer}`,
      `Minimum firmware core: ${coreRev}`,
      `Studio contract: rev ${studioRev}`,
      `Managed Devices: ${devs.length} (${displayCount} displays, ${bleTagCount} BLE trackers)`,
    ].join("\n");
  }

  async copySystemInfoSummary(): Promise<void> {
    const root =
      (this.store.host as unknown as { renderRoot?: ShadowRoot }).renderRoot ||
      this.store.host.shadowRoot;
    const ok = await copyTextToClipboard(this.formatSystemInfoSummary(), root);
    this.store.showToast(
      ok ? this.store.t("support.copied_summary") : this.store.t("support.copy_summary_failed"),
      !ok,
    );
  }

  // ---------- Color Wheel Modal (per-store `painted` flag) ----------

  openColorWheelModal(targetScope: StudioScope): void {
    this.store.modalError = "";
    const initial =
      targetScope === "device" && isValidHexColor(this.store.state?.config?.device_custom_color)
        ? String(this.store.state?.config?.device_custom_color).toUpperCase()
        : defaultThemeHex(this.store.host);
    this.store.colorWheelModal = {
      open: true,
      targetScope,
      hex: initial,
      name: "",
      busy: false,
      painted: this.store.colorWheelModal.painted,
    };
    this.store.host.requestUpdate();
  }

  closeColorWheelModal(): void {
    this.store.cancelTransientTimer("color_wheel_raf");
    this.store.modalError = "";
    this.store.colorWheelModal = {
      ...this.store.colorWheelModal,
      open: false,
      busy: false,
    };
    this.store.host.requestUpdate();
  }

  async saveColorWheelSelection(): Promise<void> {
    const hex = this.store.colorWheelModal.hex.trim().toUpperCase();
    if (!isValidHexColor(hex)) {
      this.store.showToast(this.store.t("color_wheel.invalid_hex"), true);
      return;
    }
    this.store.modalError = "";
    this.store.colorWheelModal = { ...this.store.colorWheelModal, busy: true };
    this.store.host.requestUpdate();
    try {
      const name = this.store.colorWheelModal.name.trim() || hex;
      const existing: CustomColor[] = [
        ...(this.store.state?.system_config?.custom_colors || []),
      ];
      if (!existing.some((p) => p.hex.toUpperCase() === hex)) {
        existing.push({ name, hex });
        this.store.entity.stageSystemSetting("custom_colors", existing);
        await this.store.entity.flushSystemSettings();
      }
      if (
        !this.store.modalError &&
        this.store.colorWheelModal.targetScope === "device" &&
        this.store.activeSubentryId
      ) {
        this.store.entity.applyDeviceCustomColor(hex, true);
        await this.store.entity.flushDeviceBucket(this.store.activeSubentryId);
      }
      if (!this.store.modalError) {
        this.closeColorWheelModal();
      }
    } finally {
      if (this.store.colorWheelModal.busy) {
        this.store.colorWheelModal = { ...this.store.colorWheelModal, busy: false };
        this.store.host.requestUpdate();
      }
    }
  }

  // ---------- Remove & Reset Device Modals ----------

  async removeDeviceById(subentryId: string): Promise<void> {
    const subId = String(subentryId || "").trim();
    if (!subId) return;
    try {
      this.store.entity.discardDeviceBucket(subId);
      const res = await this.store.ws.runSystemCommand(
        "remove_device",
        { subentry_id: subId },
        this.store.activeSubentryId || null,
      );
      if (this.store.activeSubentryId === subId) {
        this.store.onActiveDeviceChanged(subId, "", { discardPrevPending: true });
        this.store.currentScope = "device";
        this.store.currentViewId = "select_device_prompt";
        this.store.syncUrl(true);
      }
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("dev_system.removed_toast"));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("dev_system.remove_failed")), true);
      throw err;
    }
  }

  requestRemoveDevice(subentryId: string, title: string): void {
    const subId = String(subentryId || "").trim();
    if (!subId) return;
    const cleanTitle = title || "Device";
    this.openConfirm({
      kind: "remove_device",
      title: this.store.t("confirm.remove_device.title", { title: cleanTitle }),
      consequence: this.store.t("confirm.remove_device.body", { title: cleanTitle }),
      confirmLabel: this.store.t("confirm.remove_device.confirm"),
      danger: true,
      blastRadiusCount: 1,
      onDownloadBackupFirst: () => {
        void this.exportBackup(subId);
      },
      onConfirm: async () => {
        await this.removeDeviceById(subId);
      },
    });
  }

  openResetDeviceModal(): void {
    if (!this.store.activeSubentryId) return;
    this.store.modalError = "";
    const isBleTag = this.store.state?.config?.kind === "ble_tag";
    this.store.resetModal = {
      open: true,
      deviceSettings: !isBleTag,
      latterOptions: true,
      busy: false,
    };
    this.store.host.requestUpdate();
  }

  closeResetDeviceModal(): void {
    this.store.modalError = "";
    this.store.resetModal = { ...this.store.resetModal, open: false, busy: false };
    this.store.host.requestUpdate();
  }

  async confirmResetDevice(): Promise<void> {
    const targetSubentryId = this.store.activeSubentryId;
    if (!targetSubentryId) return;
    if (!this.store.resetModal.deviceSettings && !this.store.resetModal.latterOptions) return;
    this.store.resetModal = { ...this.store.resetModal, busy: true };
    this.store.host.requestUpdate();
    try {
      this.store.entity.discardDeviceBucket(targetSubentryId);
      const res = await this.store.ws.resetDevice({
        subentryId: targetSubentryId,
        deviceSettings: this.store.resetModal.deviceSettings,
        latterOptions: this.store.resetModal.latterOptions,
      });
      this.closeResetDeviceModal();
      if (res && this.store.activeSubentryId === targetSubentryId) {
        this.store.ingestPayload(res, false);
      }
      this.store.showToast(this.store.t("dev_system.reset_toast"));
    } catch (err) {
      this.store.resetModal = { ...this.store.resetModal, busy: false };
      this.store.showToast(formatWsError(err, this.store.t("dev_system.reset_failed")), true);
      this.store.host.requestUpdate();
    }
  }

  // ---------- Discovered Devices: Adopt, Ignore, & Add BLE Tag ----------

  openAddBleModal(prefill?: { name?: string; address?: string }): void {
    this.store.modalError = "";
    this.store.addBleModal = {
      open: true,
      candidateAddr: prefill?.address || "",
      name: prefill?.name || "",
      address: prefill?.address || "",
      assignedPerson: "",
      bleCategory: "auto",
      busy: false,
    };
    this.store.host.requestUpdate();
  }

  closeAddBleModal(): void {
    this.store.modalError = "";
    this.store.addBleModal = { ...this.store.addBleModal, open: false, busy: false };
    this.store.host.requestUpdate();
  }

  selectBleCandidateInModal(addr: string): void {
    const cand = (this.store.state?.discovered_ble_devices || []).find(
      (c) => c.target_address === addr,
    );
    const candAddr = cand ? cand.target_address || addr : addr;
    const candTitle = cand ? cand.title || "" : "";
    this.store.addBleModal = {
      ...this.store.addBleModal,
      candidateAddr: addr,
      address: cand ? candAddr : this.store.addBleModal.address,
      name: candTitle || this.store.addBleModal.name,
    };
    this.store.host.requestUpdate();
  }

  async adoptLatterDevice(
    esphomeDeviceId: string,
    title: string,
    deviceGroup = "auto",
    assignedPerson = "",
  ): Promise<void> {
    if (!esphomeDeviceId) return;
    try {
      const res = await this.store.ws.runSystemCommand(
        "add_latter_device",
        {
          esphome_device_id: esphomeDeviceId,
          device_group: deviceGroup || "auto",
          assigned_person: assignedPerson,
        },
        this.store.activeSubentryId || null,
      );
      this.store.discoveredLatterGroupDrafts.delete(esphomeDeviceId);
      this.store.discoveredLatterPersonDrafts.delete(esphomeDeviceId);
      if (res) {
        this.store.ingestPayload(res, false);
        if (res.adopted_subentry_id) {
          await this.store.switchSystemDevice(res.adopted_subentry_id, "dashboard");
        }
      }
      this.store.showToast(
        this.store.t("discovered.adopted_toast", { title: title || "Device" }),
      );
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("discovered.adopt_failed")), true);
    }
  }

  async ignoreDiscoveredDevice(esphomeDeviceId: string, title?: string): Promise<void> {
    const cleanId = String(esphomeDeviceId || "").trim();
    if (!cleanId) return;
    try {
      await this.store.entity.flushSystemSettings();
      const res = await this.store.ws.runSystemCommand(
        "ignore_discovered_device",
        { esphome_device_id: cleanId },
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(
        this.store.t("discovered.ignored_toast", { title: title || cleanId }),
      );
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("discovered.ignore_failed")), true);
    }
  }

  async unignoreDiscoveredDevice(esphomeDeviceId: string, title?: string): Promise<void> {
    const cleanId = String(esphomeDeviceId || "").trim();
    if (!cleanId) return;
    try {
      await this.store.entity.flushSystemSettings();
      const res = await this.store.ws.runSystemCommand(
        "unignore_discovered_device",
        { esphome_device_id: cleanId },
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(
        this.store.t("discovered.restored_toast", { title: title || cleanId }),
      );
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("discovered.restore_failed")), true);
    }
  }

  async quickAdoptBleCandidate(
    title: string,
    targetAddress: string,
    assignedPerson = "",
    bleCategory = "auto",
  ): Promise<void> {
    if (!title || !targetAddress) return;
    try {
      const res = await this.store.ws.runSystemCommand(
        "add_ble_device",
        {
          name: title,
          target_address: targetAddress,
          assigned_person: assignedPerson,
          ble_category: bleCategory || "auto",
        },
        this.store.activeSubentryId || null,
      );
      this.store.evictAdoptedBleCandidate(targetAddress);
      if (res) {
        this.store.ingestPayload(res, false);
        if (res.adopted_subentry_id) {
          await this.store.switchSystemDevice(res.adopted_subentry_id, "dashboard");
        }
      }
      this.store.showToast(this.store.t("discovered.adopted_toast", { title }));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("discovered.add_ble_failed")), true);
    }
  }

  async confirmAddBleModal(): Promise<void> {
    const name = this.store.addBleModal.name.trim();
    const targetAddress = this.store.addBleModal.address.trim();
    if (!name || !targetAddress) {
      this.store.showToast(this.store.t("discovered.add_ble_missing_fields"), true);
      return;
    }
    this.store.addBleModal = { ...this.store.addBleModal, busy: true };
    this.store.host.requestUpdate();
    try {
      const res = await this.store.ws.runSystemCommand(
        "add_ble_device",
        {
          name,
          target_address: targetAddress,
          assigned_person: this.store.addBleModal.assignedPerson,
          ble_category: this.store.addBleModal.bleCategory || "auto",
        },
        this.store.activeSubentryId || null,
      );
      this.store.evictAdoptedBleCandidate(targetAddress);
      this.closeAddBleModal();
      if (res) {
        this.store.ingestPayload(res, false);
        if (res.adopted_subentry_id) {
          await this.store.switchSystemDevice(res.adopted_subentry_id, "dashboard");
        }
      }
      this.store.showToast(this.store.t("discovered.adopted_toast", { title: name }));
    } catch (err) {
      this.store.addBleModal = { ...this.store.addBleModal, busy: false };
      this.store.showToast(formatWsError(err, this.store.t("discovered.add_ble_failed")), true);
      this.store.host.requestUpdate();
    }
  }

  // ---------- Firmware Updates, Announcements, Backup & Restore, & Logs ----------

  async checkSystemUpdates(): Promise<void> {
    this.store.showToast(this.store.t("tools.checking_updates"));
    try {
      const res = await this.store.ws.runSystemCommand(
        "check_system_updates",
        {},
        this.store.activeSubentryId || null,
      );
      if (res) {
        this.store.ingestPayload(res, false);
        const info = res.update_check;
        if (info) {
          this.store.showToast(
            info.available > 0
              ? this.store.t("tools.updates_available_toast", {
                  available: info.available,
                  checked: info.checked,
                })
              : this.store.t("tools.updates_up_to_date_toast", { checked: info.checked }),
          );
          return;
        }
      }
      this.store.showToast(this.store.t("tools.updates_finished"));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("tools.updates_failed")), true);
    }
  }

  async sendAnnouncement(): Promise<void> {
    const message = this.store.announceMessage.trim();
    if (!message) {
      this.store.showToast(this.store.t("tools.enter_message_error"), true);
      return;
    }
    const payload: Record<string, unknown> = {
      mode: this.store.announceMode,
      target_device: this.store.announceTarget || "all",
      message,
    };
    if (this.store.announceMode === "notify") {
      const title = this.store.announceTitle.trim();
      if (!title) {
        this.store.showToast(this.store.t("tools.enter_title_error"), true);
        return;
      }
      payload.title = title;
      payload.priority = this.store.announcePriority;
      payload.include_camera = this.store.announceIncludeCamera;
    }
    try {
      const res = await this.store.ws.runSystemCommand(
        "send_announcement",
        payload,
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(
        this.store.announceMode === "notify"
          ? this.store.t("tools.notification_sent")
          : this.store.t("tools.broadcast_sent"),
      );
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("tools.announcement_failed")), true);
    }
  }

  async exportBackup(explicitSubentryId?: string, forceScope?: StudioScope): Promise<void> {
    try {
      const dateStr = new Date().toISOString().slice(0, 10);
      if (forceScope === "system") {
        const { bundle } = await this.store.ws.exportBackup("system");
        triggerJsonDownload(`latter-system-backup-${dateStr}.json`, bundle);
        this.store.showToast(this.store.t("tools.downloaded_system_backup"));
        return;
      }
      if (explicitSubentryId) {
        const { bundle } = await this.store.ws.exportBackup("device", explicitSubentryId);
        const slug = String(
          bundle.target_device || this.store.state?.config?.device_slug || "esphome",
        );
        triggerJsonDownload(`latter-device-${slug}-backup-${dateStr}.json`, bundle);
        this.store.showToast(this.store.t("tools.downloaded_device_backup"));
        return;
      }
      const choice = this.store.backupExportScope || "system";
      const deviceId = choice.startsWith("device:")
        ? choice.slice(7)
        : choice !== "system"
          ? choice
          : "";
      if (!deviceId) {
        const { bundle } = await this.store.ws.exportBackup("system");
        triggerJsonDownload(`latter-system-backup-${dateStr}.json`, bundle);
        this.store.showToast(this.store.t("tools.downloaded_system_backup"));
      } else {
        const { bundle } = await this.store.ws.exportBackup("device", deviceId);
        const slug = String(bundle.target_device || deviceId);
        triggerJsonDownload(`latter-device-${slug}-backup-${dateStr}.json`, bundle);
        this.store.showToast(this.store.t("tools.downloaded_device_backup"));
      }
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("tools.backup_export_failed")), true);
    }
  }

  private async parseBackupBundleFile(): Promise<{
    bundle: Record<string, unknown>;
    scope: StudioScope;
    targetId: string;
  } | null> {
    if (!this.store.selectedBackupFile) {
      this.store.showToast(this.store.t("tools.choose_backup_file"), true);
      return null;
    }
    const text = await this.store.selectedBackupFile.text();
    const parsed = JSON.parse(text) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error("Invalid backup JSON format");
    }
    const bundle = parsed as Record<string, unknown>;
    const rawScope = String(bundle.scope || "");
    if (rawScope !== "system" && rawScope !== "device") {
      throw new Error("Backup file is missing a valid 'system' or 'device' scope");
    }
    const scope: StudioScope = rawScope;
    const targetId = scope === "device" ? this.store.backupRestoreSubentryId || "" : "";
    if (scope === "device" && !targetId) {
      this.store.showToast(this.store.t("tools.choose_restore_device"), true);
      return null;
    }
    return { bundle, scope, targetId };
  }

  async restoreFromUploadedFile(): Promise<void> {
    try {
      const parsed = await this.parseBackupBundleFile();
      if (!parsed) return;
      const { bundle, scope, targetId } = parsed;
      const res = await this.store.ws.importBackup({
        scope,
        bundle,
        targetSubentryId: targetId || null,
        selectedSubentryId: this.store.activeSubentryId || null,
      });
      this.store.selectedBackupFile = null;
      this.store.mergeDomRevert({ "input-restore-backup": "" });
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(
        scope === "device"
          ? this.store.t("tools.restored_device_backup")
          : this.store.t("tools.restored_system_backup"),
      );
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("tools.backup_restore_failed")), true);
    }
  }

  async requestRestoreFromUploadedFile(): Promise<void> {
    try {
      const parsed = await this.parseBackupBundleFile();
      if (!parsed) return;
      const { scope, targetId } = parsed;
      const blastCount =
        scope === "device"
          ? 1
          : Math.max(1, (this.store.state?.system_devices || []).length);
      this.openConfirm({
        kind: "restore_backup",
        title: this.store.t("confirm.restore_backup.title"),
        consequence: this.store.t("confirm.restore_backup.body"),
        confirmLabel: this.store.t("confirm.restore_backup.confirm"),
        danger: true,
        blastRadiusCount: blastCount,
        onDownloadBackupFirst: () => {
          void this.exportBackup(scope === "device" ? targetId : undefined, scope);
        },
        onConfirm: async () => {
          await this.restoreFromUploadedFile();
        },
      });
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("tools.backup_restore_failed")), true);
    }
  }

  onToggleLogsDetails(open: boolean): void {
    if (this.store.logsOpen === open) return;
    this.store.logsOpen = open;
    this.store.host.requestUpdate();
    void this.store.ensureSubscription(false);
  }

  formatVisibleLogs(): string {
    const entries = this.store.state?.internal_logs || [];
    const filter = this.store.logFilter || "all";
    const filtered = entries.filter((e) => {
      const lvl = String(e.level || "").toUpperCase();
      const src = String(e.source || "").toLowerCase();
      if (filter === "latter") {
        return src === "studio" || src === "system" || src.includes("latter");
      }
      if (filter === "errors") {
        return lvl === "WARNING" || lvl === "WARN" || lvl === "ERROR" || lvl === "CRITICAL";
      }
      if (filter.startsWith("device:")) {
        const slug = filter.slice(7).toLowerCase();
        return src === slug || String(e.message || "").toLowerCase().includes(slug);
      }
      return true;
    });
    if (!filtered.length) return "No events logged yet.";
    return filtered
      .map((e) => {
        const rawTs = e.ts ?? "";
        const formattedTs = rawTs !== "" ? fmtDateTime(rawTs, this.store.hass) : "";
        const lvl = String(e.level || "INFO").toUpperCase();
        const src = String(e.source || "latter");
        return `${formattedTs ? `[${formattedTs}] ` : ""}${lvl} (${src}): ${String(e.message || "")}`;
      })
      .join("\n");
  }

  async copyLogsToClipboard(): Promise<void> {
    const root =
      (this.store.host as unknown as { renderRoot?: ShadowRoot }).renderRoot ||
      this.store.host.shadowRoot;
    const ok = await copyTextToClipboard(this.formatVisibleLogs(), root);
    this.store.showToast(
      ok ? this.store.t("tools.logs_copied") : this.store.t("tools.logs_copy_failed"),
      !ok,
    );
  }

  async clearInternalLogs(): Promise<void> {
    try {
      const res = await this.store.ws.runSystemCommand(
        "clear_internal_logs",
        {},
        this.store.activeSubentryId || null,
      );
      if (res) this.store.ingestPayload(res, true);
      this.store.showToast(this.store.t("tools.logs_cleared"));
    } catch (err) {
      this.store.showToast(formatWsError(err, this.store.t("tools.logs_clear_failed")), true);
    }
  }
}
