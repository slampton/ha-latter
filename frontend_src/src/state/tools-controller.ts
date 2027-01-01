/**
 * `store.tools` Controller (`ToolsController`, `D-064`, `D-066`):
 * - Delegates confirmation dialog lifecycle to `CoreStudioStore`
 * - Security PIN, HMAC signing key rotation, System & Device diagnostics, & Support version copy
 * - Modals (`colorWheelModal`, `resetModal`, `addBleModal`)
 * - Discovered `adopt` + `ignore` / `unignore`, announcements, v1 backup/restore, & System/Device logs
 */

import {
  formatWsError,
  isConflictError,
  isStudioRevMismatchError,
} from "../api/ws-client.js";
import { PROTOCOL_LIMITS, STUDIO_LIMITS, STUDIO_REV } from "../constants.js";
import type { StudioTranslationKey } from "../i18n/index.js";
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

  openConfirm(opts: OpenConfirmOptions): void {
    this.store.openConfirm(opts);
  }
  closeConfirm(): void {
    this.store.closeConfirm();
  }
  async runConfirmedAction(): Promise<void> {
    await this.store.runConfirmedAction();
  }

  private async handleCmdError(
    err: unknown,
    fallbackKey: StudioTranslationKey,
    rethrow = false,
  ): Promise<void> {
    if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
    if (isConflictError(err)) {
      await this.store.refreshState();
      this.store.showToast(this.store.t("sync.conflict_reloaded"), true);
      return;
    }
    this.store.showToast(formatWsError(err, this.store.t(fallbackKey)), true);
    if (rethrow) throw err;
  }

  private async mutateSecurityPin(
    fromScope: StudioScope,
    body: { pin?: string; clear?: boolean },
    okKey: StudioTranslationKey,
    errKey: StudioTranslationKey,
    explicitSubentryId?: string,
  ): Promise<void> {
    const targetSubentryId =
      fromScope === "device" ? (explicitSubentryId ?? this.store.activeSubentryId) : "";
    if (fromScope === "device" && !targetSubentryId) return;
    this.store.pinBusy = true;
    this.store.host.requestUpdate();
    try {
      if (targetSubentryId) await this.store.entity.flushDeviceBucket(targetSubentryId);
      else await this.store.entity.flushSystemSettings();
      const expectedSysRev = this.store.state?.system_config_rev ?? 0;
      const res = await this.store.ws.runSystemCommand(
        "set_security_pin",
        {
          ...body,
          ...(targetSubentryId ? { subentry_id: targetSubentryId } : {}),
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
        this.store.activeSubentryId || null,
      );
      this.store.devicePinDraft = "";
      this.store.systemPinDraft = "";
      this.store.showDevicePin = false;
      this.store.showSystemPin = false;
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t(okKey));
    } catch (err) {
      await this.handleCmdError(err, errKey);
    } finally {
      this.store.pinBusy = false;
      this.store.host.requestUpdate();
    }
  }

  async saveSecurityPin(fromScope: StudioScope): Promise<void> {
    const fieldId = fromScope === "device" ? "dev-security-pin-input" : "sys-security-pin-input";
    const rawPin = (
      fromScope === "device" ? this.store.devicePinDraft : this.store.systemPinDraft
    ).trim();
    const pinRe = new RegExp(
      `^\\d{${PROTOCOL_LIMITS.pin_min_digits},${PROTOCOL_LIMITS.pin_max_digits}}$`,
    );
    if (!pinRe.test(rawPin)) {
      const msg = this.store.t("security.pin_format_error");
      this.store.setFieldError(fieldId, msg);
      this.store.showToast(msg, true);
      return;
    }
    this.store.clearFieldError(fieldId);
    await this.mutateSecurityPin(
      fromScope,
      { pin: rawPin },
      "security.pin_saved",
      "security.pin_save_failed",
    );
  }

  async clearSecurityPin(fromScope: StudioScope, explicitSubentryId?: string): Promise<void> {
    await this.mutateSecurityPin(
      fromScope,
      { clear: true },
      "security.pin_cleared",
      "security.pin_clear_failed",
      explicitSubentryId,
    );
  }

  requestClearSecurityPin(fromScope: StudioScope): void {
    const targetSubentryId = fromScope === "device" ? this.store.activeSubentryId : "";
    if (fromScope === "device" && !targetSubentryId) return;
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
      onConfirm: () => this.clearSecurityPin(fromScope, targetSubentryId),
    });
  }

  async rotateSigningKey(): Promise<void> {
    try {
      const expectedSysRev = this.store.state?.system_config_rev ?? 0;
      const res = await this.store.ws.runSystemCommand(
        "rotate_signing_key",
        { ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}) },
        this.store.activeSubentryId || null,
      );
      this.store.entity.clearCameraPreviewCache();
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(this.store.t("security.signing_key_rotated"));
    } catch (err) {
      await this.handleCmdError(err, "security.signing_key_rotate_failed");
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
      onConfirm: () => this.rotateSigningKey(),
    });
  }

  private async downloadDiagnosticsPath(
    rawPath: string,
    errKey: StudioTranslationKey,
  ): Promise<void> {
    try {
      const signedPath = await this.store.ws.signHaPath(rawPath, 300);
      const a = document.createElement("a");
      a.href = signedPath;
      a.download = "";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
      this.store.showToast(formatWsError(err, this.store.t(errKey)), true);
    }
  }

  async downloadDeviceDiagnostics(): Promise<void> {
    const entryId = this.store.state?.links?.entry_id || "";
    const devId = this.store.state?.links?.latter_device_id || "";
    if (!entryId) {
      this.store.showToast(this.store.t("support.diagnostics_unavailable"), true);
      return;
    }
    const path = devId
      ? `/api/diagnostics/config_entry/${encodeURIComponent(entryId)}/device/${encodeURIComponent(devId)}`
      : `/api/diagnostics/config_entry/${encodeURIComponent(entryId)}`;
    await this.downloadDiagnosticsPath(path, "support.diagnostics_failed");
  }

  async downloadSystemDiagnostics(): Promise<void> {
    const entryId = this.store.state?.links?.entry_id || "";
    if (!entryId) {
      this.store.showToast(this.store.t("support.diagnostics_unavailable"), true);
      return;
    }
    await this.downloadDiagnosticsPath(
      `/api/diagnostics/config_entry/${encodeURIComponent(entryId)}`,
      "support.system_diagnostics_failed",
    );
  }

  formatSystemInfoSummary(): string {
    const info = this.store.state?.system_info;
    const haVer = info?.ha_version || this.store.hass?.config?.version || "—";
    const intVer = info?.integration_version || this.store.state?.version || "—";
    const protoRev = info?.supported_protocol_rev
      ? info.min_protocol_rev && info.min_protocol_rev !== info.supported_protocol_rev
        ? `v${info.min_protocol_rev}–v${info.supported_protocol_rev}`
        : `v${info.supported_protocol_rev}`
      : "—";
    const devs = this.store.state?.system_devices || [];
    const displayCount = devs.filter((d) => d.kind !== "ble_tag").length;
    return [
      `Home Assistant: ${haVer}`,
      `Latter integration: v${intVer}`,
      `Protocol v1: ${protoRev}`,
      `Studio contract: rev ${String(info?.studio_rev ?? STUDIO_REV)}`,
      `Managed Devices: ${devs.length} (${displayCount} displays, ${devs.length - displayCount} BLE trackers)`,
    ].join("\n");
  }

  async copySystemInfoSummary(): Promise<void> {
    const root =
      (this.store.host as unknown as { renderRoot?: ShadowRoot }).renderRoot ||
      this.store.host.shadowRoot;
    const ok = await copyTextToClipboard(this.formatSystemInfoSummary(), root);
    this.store.showToast(
      this.store.t(ok ? "support.copied_summary" : "support.copy_summary_failed"),
      !ok,
    );
  }

  openColorWheelModal(targetScope: StudioScope): void {
    const targetSubentryId = targetScope === "device" ? this.store.activeSubentryId : "";
    if (targetScope === "device" && !targetSubentryId) return;
    this.store.modalError = "";
    this.store.clearFieldError("latter-cw-hex");
    const rawDevHex =
      this.store.state?.config?.theme_color_hex ??
      this.store.entity.getPref("theme_color_hex")?.value;
    const initial =
      targetScope === "device" && isValidHexColor(typeof rawDevHex === "string" ? rawDevHex : null)
        ? String(rawDevHex).toUpperCase()
        : defaultThemeHex(this.store.host);
    this.store.colorWheelModal = {
      open: true,
      targetScope,
      targetSubentryId,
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
    this.store.clearFieldError("latter-cw-hex");
    this.store.colorWheelModal = {
      ...this.store.colorWheelModal,
      open: false,
      targetSubentryId: "",
      busy: false,
    };
    this.store.host.requestUpdate();
  }

  async saveColorWheelSelection(): Promise<void> {
    if (this.store.colorWheelModal.busy) return;
    const { targetScope, targetSubentryId } = this.store.colorWheelModal;
    if (targetScope === "device" && !targetSubentryId) return;
    const hex = this.store.colorWheelModal.hex.trim().toUpperCase();
    if (!isValidHexColor(hex)) {
      const msg = this.store.t("color_wheel.invalid_hex");
      this.store.setFieldError("latter-cw-hex", msg);
      this.store.showToast(msg, true);
      return;
    }
    this.store.clearFieldError("latter-cw-hex");
    this.store.modalError = "";
    this.store.colorWheelModal = { ...this.store.colorWheelModal, busy: true };
    this.store.host.requestUpdate();
    try {
      const name = this.store.colorWheelModal.name.trim() || hex;
      const existing: CustomColor[] = [...(this.store.state?.system_config?.custom_colors || [])];
      if (!existing.some((p) => p.hex.toUpperCase() === hex)) {
        if (existing.length >= STUDIO_LIMITS.custom_colors_max) {
          const msg = this.store.t("lists.max_entries_reached", {
            cap: STUDIO_LIMITS.custom_colors_max,
          });
          this.store.modalError = msg;
          this.store.showToast(msg, true);
          return;
        }
        existing.push({ name, hex });
        this.store.entity.stageSystemSetting("custom_colors", existing);
        await this.store.entity.flushSystemSettings({ fromModal: true });
      }
      if (
        !this.store.modalError &&
        targetScope === "device" &&
        targetSubentryId &&
        this.store.activeSubentryId === targetSubentryId
      ) {
        this.store.entity.applyDeviceCustomColor(hex, true);
        await this.store.entity.flushDeviceBucket(targetSubentryId, { fromModal: true });
      }
      if (!this.store.modalError) this.closeColorWheelModal();
    } finally {
      if (this.store.colorWheelModal.busy) {
        this.store.colorWheelModal = { ...this.store.colorWheelModal, busy: false };
        this.store.host.requestUpdate();
      }
    }
  }

  async removeDeviceById(subentryId: string): Promise<void> {
    const subId = String(subentryId || "").trim();
    if (!subId) return;
    try {
      this.store.entity.discardDeviceBucket(subId);
      const expectedSysRev = this.store.state?.system_config_rev ?? 0;
      const res = await this.store.ws.runSystemCommand(
        "remove_device",
        {
          subentry_id: subId,
          ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
        },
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
      await this.handleCmdError(err, "dev_system.remove_failed", true);
    }
  }

  requestRemoveDevice(subentryId: string, title: string): void {
    const subId = String(subentryId || "").trim();
    if (!subId) return;
    const cleanTitle = title || "Device";
    const devEntry = (this.store.state?.system_devices || []).find((d) => d.subentry_id === subId);
    const isBleOnly =
      devEntry?.kind === "ble_tag" ||
      (this.store.state?.subentry_id === subId && this.store.state?.config?.kind === "ble_tag");
    this.openConfirm({
      kind: "remove_device",
      title: this.store.t("confirm.remove_device.title", { title: cleanTitle }),
      consequence: this.store.t(
        isBleOnly ? "confirm.remove_ble_tag.body" : "confirm.remove_device.body",
        { title: cleanTitle },
      ),
      confirmLabel: this.store.t("confirm.remove_device.confirm"),
      danger: true,
      blastRadiusCount: 1,
      onDownloadBackupFirst: () => void this.exportBackup(subId),
      onConfirm: () => this.removeDeviceById(subId),
    });
  }

  openResetDeviceModal(): void {
    if (!this.store.activeSubentryId) return;
    this.store.modalError = "";
    this.store.resetModal = {
      open: true,
      deviceSettings: this.store.state?.config?.kind !== "ble_tag",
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
    if (this.store.resetModal.busy) return;
    const targetSubentryId = this.store.activeSubentryId;
    if (!targetSubentryId || (!this.store.resetModal.deviceSettings && !this.store.resetModal.latterOptions)) {
      return;
    }
    this.store.resetModal = { ...this.store.resetModal, busy: true };
    this.store.host.requestUpdate();
    try {
      this.store.entity.discardDeviceBucket(targetSubentryId);
      const expectedDevRev = this.store.getKnownDeviceConfigRev(targetSubentryId);
      const res = await this.store.ws.resetDevice({
        subentryId: targetSubentryId,
        deviceSettings: this.store.resetModal.deviceSettings,
        latterOptions: this.store.resetModal.latterOptions,
        ...(expectedDevRev > 0 ? { expectedConfigRev: expectedDevRev } : {}),
      });
      this.closeResetDeviceModal();
      if (res && this.store.activeSubentryId === targetSubentryId) {
        this.store.ingestPayload(res, false);
      }
      this.store.showToast(this.store.t("dev_system.reset_toast"));
    } catch (err) {
      this.store.resetModal = { ...this.store.resetModal, busy: false };
      this.store.host.requestUpdate();
      await this.handleCmdError(err, "dev_system.reset_failed");
    }
  }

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
    this.store.addBleModal = {
      ...this.store.addBleModal,
      candidateAddr: addr,
      address: cand ? cand.target_address || addr : this.store.addBleModal.address,
      name: cand?.title || this.store.addBleModal.name,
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
    await this.store.runGuardedCommand(`adopt_latter:${esphomeDeviceId}`, async () => {
      try {
        const expectedSysRev = this.store.state?.system_config_rev ?? 0;
        const res = await this.store.ws.runSystemCommand(
          "add_latter_device",
          {
            esphome_device_id: esphomeDeviceId,
            device_group: deviceGroup || "auto",
            assigned_person: assignedPerson,
            ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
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
        await this.handleCmdError(err, "discovered.adopt_failed");
      }
    });
  }

  async ignoreDiscoveredDevice(esphomeDeviceId: string, title?: string): Promise<void> {
    const cleanId = String(esphomeDeviceId || "").trim();
    if (!cleanId) return;
    await this.store.runGuardedCommand(`ignore_latter:${cleanId}`, async () => {
      try {
        await this.store.entity.flushSystemSettings();
        const expectedSysRev = this.store.state?.system_config_rev ?? 0;
        const res = await this.store.ws.runSystemCommand(
          "ignore_discovered_device",
          {
            esphome_device_id: cleanId,
            ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
          },
          this.store.activeSubentryId || null,
        );
        if (res) this.store.ingestPayload(res, false);
        this.store.showToast(
          this.store.t("discovered.ignored_toast", { title: title || cleanId }),
        );
      } catch (err) {
        await this.handleCmdError(err, "discovered.ignore_failed");
      }
    });
  }

  async unignoreDiscoveredDevice(esphomeDeviceId: string, title?: string): Promise<void> {
    const cleanId = String(esphomeDeviceId || "").trim();
    if (!cleanId) return;
    await this.store.runGuardedCommand(`unignore_latter:${cleanId}`, async () => {
      try {
        await this.store.entity.flushSystemSettings();
        const expectedSysRev = this.store.state?.system_config_rev ?? 0;
        const res = await this.store.ws.runSystemCommand(
          "unignore_discovered_device",
          {
            esphome_device_id: cleanId,
            ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
          },
          this.store.activeSubentryId || null,
        );
        if (res) this.store.ingestPayload(res, false);
        this.store.showToast(
          this.store.t("discovered.restored_toast", { title: title || cleanId }),
        );
      } catch (err) {
        await this.handleCmdError(err, "discovered.restore_failed");
      }
    });
  }

  private async submitBleAdoption(
    name: string,
    targetAddress: string,
    assignedPerson: string,
    bleCategory: string,
    closeModal: boolean,
  ): Promise<void> {
    const expectedSysRev = this.store.state?.system_config_rev ?? 0;
    const res = await this.store.ws.runSystemCommand(
      "add_ble_device",
      {
        name,
        target_address: targetAddress,
        assigned_person: assignedPerson,
        ble_category: bleCategory || "auto",
        ...(expectedSysRev > 0 ? { expected_config_rev: expectedSysRev } : {}),
      },
      this.store.activeSubentryId || null,
    );
    this.store.evictAdoptedBleCandidate(targetAddress);
    if (closeModal) this.closeAddBleModal();
    if (res) {
      this.store.ingestPayload(res, false);
      if (res.adopted_subentry_id) {
        await this.store.switchSystemDevice(res.adopted_subentry_id, "dashboard");
      }
    }
    this.store.showToast(this.store.t("discovered.adopted_toast", { title: name }));
  }

  async quickAdoptBleCandidate(
    title: string,
    targetAddress: string,
    assignedPerson = "",
    bleCategory = "auto",
  ): Promise<void> {
    if (!title || !targetAddress) return;
    await this.store.runGuardedCommand(
      `adopt_ble:${targetAddress.trim().toLowerCase()}`,
      async () => {
        try {
          await this.submitBleAdoption(title, targetAddress, assignedPerson, bleCategory, false);
        } catch (err) {
          await this.handleCmdError(err, "discovered.add_ble_failed");
        }
      },
    );
  }

  async confirmAddBleModal(): Promise<void> {
    if (this.store.addBleModal.busy) return;
    const name = this.store.addBleModal.name.trim();
    const targetAddress = this.store.addBleModal.address.trim();
    if (!name || !targetAddress) {
      this.store.showToast(this.store.t("discovered.add_ble_missing_fields"), true);
      return;
    }
    this.store.addBleModal = { ...this.store.addBleModal, busy: true };
    this.store.host.requestUpdate();
    try {
      await this.submitBleAdoption(
        name,
        targetAddress,
        this.store.addBleModal.assignedPerson,
        this.store.addBleModal.bleCategory,
        true,
      );
    } catch (err) {
      this.store.addBleModal = { ...this.store.addBleModal, busy: false };
      this.store.host.requestUpdate();
      await this.handleCmdError(err, "discovered.add_ble_failed");
    }
  }

  async checkSystemUpdates(): Promise<void> {
    await this.store.runGuardedCommand("check_system_updates", async () => {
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
            if (info.available > 0) {
              const checkedDevices =
                info.checked === 1
                  ? this.store.t("tools.checked_devices_one")
                  : this.store.t("tools.checked_devices_many", { count: info.checked });
              this.store.showToast(
                info.available === 1
                  ? this.store.t("tools.updates_available_one_toast", { checkedDevices })
                  : this.store.t("tools.updates_available_many_toast", {
                      available: info.available,
                      checkedDevices,
                    }),
              );
            } else {
              this.store.showToast(
                info.checked === 1
                  ? this.store.t("tools.updates_up_to_date_one_toast")
                  : this.store.t("tools.updates_up_to_date_many_toast", {
                      checked: info.checked,
                    }),
              );
            }
            return;
          }
        }
        this.store.showToast(this.store.t("tools.updates_finished"));
      } catch (err) {
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
        this.store.showToast(formatWsError(err, this.store.t("tools.updates_failed")), true);
      }
    });
  }

  async sendAnnouncement(): Promise<void> {
    const message = this.store.announceMessage.trim();
    if (!message) {
      const msg = this.store.t("tools.enter_message_error");
      this.store.setFieldError("ann-message", msg);
      this.store.showToast(msg, true);
      return;
    }
    this.store.clearFieldError("ann-message");
    const payload: Record<string, unknown> = {
      mode: this.store.announceMode,
      target_device: this.store.announceTarget || "all",
      message,
    };
    if (this.store.announceMode === "notify") {
      const title = this.store.announceTitle.trim();
      if (!title) {
        const msg = this.store.t("tools.enter_title_error");
        this.store.setFieldError("ann-title", msg);
        this.store.showToast(msg, true);
        return;
      }
      this.store.clearFieldError("ann-title");
      payload.title = title;
      payload.priority = this.store.announcePriority;
      payload.include_camera = this.store.announceIncludeCamera;
    }
    await this.store.runGuardedCommand("send_announcement", async () => {
      try {
        const res = await this.store.ws.runSystemCommand(
          "send_announcement",
          payload,
          this.store.activeSubentryId || null,
        );
        if (res) this.store.ingestPayload(res, false);
        this.store.showToast(
          this.store.t(
            this.store.announceMode === "notify"
              ? "tools.notification_sent"
              : "tools.broadcast_sent",
          ),
        );
      } catch (err) {
        if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
        this.store.showToast(formatWsError(err, this.store.t("tools.announcement_failed")), true);
      }
    });
  }

  async exportBackup(explicitSubentryId?: string, forceScope?: StudioScope): Promise<void> {
    try {
      const dateStr = new Date().toISOString().slice(0, 10);
      const choice = this.store.backupExportScope || "system";
      const deviceId =
        forceScope === "system"
          ? ""
          : explicitSubentryId ||
            (choice.startsWith("device:") ? choice.slice(7) : choice !== "system" ? choice : "");
      if (!deviceId) {
        const { bundle } = await this.store.ws.exportBackup("system");
        triggerJsonDownload(`latter-system-backup-${dateStr}.json`, bundle);
        this.store.showToast(this.store.t("tools.downloaded_system_backup"));
      } else {
        const { bundle } = await this.store.ws.exportBackup("device", deviceId);
        const slug = String(
          bundle.target_device ||
            (explicitSubentryId ? this.store.state?.config?.device_slug || "esphome" : deviceId),
        );
        triggerJsonDownload(`latter-device-${slug}-backup-${dateStr}.json`, bundle);
        this.store.showToast(this.store.t("tools.downloaded_device_backup"));
      }
    } catch (err) {
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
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
    let parsed: unknown;
    try {
      parsed = JSON.parse(await this.store.selectedBackupFile.text()) as unknown;
    } catch {
      throw new Error(this.store.t("tools.backup_invalid_json"));
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      throw new Error(this.store.t("tools.backup_invalid_json"));
    }
    const bundle = parsed as Record<string, unknown>;
    const rawScope = String(bundle.scope || "");
    if (rawScope !== "system" && rawScope !== "device") {
      throw new Error(this.store.t("tools.backup_invalid_scope"));
    }
    const targetId = rawScope === "device" ? this.store.backupRestoreSubentryId || "" : "";
    if (rawScope === "device" && !targetId) {
      this.store.showToast(this.store.t("tools.choose_restore_device"), true);
      return null;
    }
    return { bundle, scope: rawScope, targetId };
  }

  async restoreFromUploadedFile(): Promise<void> {
    try {
      const parsed = await this.parseBackupBundleFile();
      if (!parsed) return;
      const { bundle, scope, targetId } = parsed;
      const expectedRev =
        scope === "system"
          ? (this.store.state?.system_config_rev ?? 0)
          : targetId
            ? this.store.getKnownDeviceConfigRev(targetId)
            : 0;
      const res = await this.store.ws.importBackup({
        scope,
        bundle,
        targetSubentryId: targetId || null,
        selectedSubentryId: this.store.activeSubentryId || null,
        ...(expectedRev > 0 ? { expectedConfigRev: expectedRev } : {}),
      });
      this.store.selectedBackupFile = null;
      this.store.mergeDomRevert({ "input-restore-backup": "" });
      if (res) this.store.ingestPayload(res, false);
      this.store.showToast(
        this.store.t(
          scope === "device" ? "tools.restored_device_backup" : "tools.restored_system_backup",
        ),
      );
    } catch (err) {
      await this.handleCmdError(err, "tools.backup_restore_failed");
    }
  }

  async requestRestoreFromUploadedFile(): Promise<void> {
    try {
      const parsed = await this.parseBackupBundleFile();
      if (!parsed) return;
      const { scope, targetId } = parsed;
      this.openConfirm({
        kind: "restore_backup",
        title: this.store.t("confirm.restore_backup.title"),
        consequence: this.store.t("confirm.restore_backup.body"),
        confirmLabel: this.store.t("confirm.restore_backup.confirm"),
        danger: true,
        blastRadiusCount:
          scope === "device" ? 1 : Math.max(1, (this.store.state?.system_devices || []).length),
        onDownloadBackupFirst: () =>
          void this.exportBackup(scope === "device" ? targetId : undefined, scope),
        onConfirm: () => this.restoreFromUploadedFile(),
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
      if (filter === "latter") return src === "studio" || src === "system" || src.includes("latter");
      if (filter === "errors") return ["WARNING", "WARN", "ERROR", "CRITICAL"].includes(lvl);
      if (filter.startsWith("device:")) {
        const slug = filter.slice(7).toLowerCase();
        return src === slug || String(e.message || "").toLowerCase().includes(slug);
      }
      return true;
    });
    if (!filtered.length) return this.store.t("tools.logs_empty");
    return filtered
      .map((e) => {
        const rawTs = e.ts ?? "";
        const formattedTs = rawTs !== "" ? fmtDateTime(rawTs, this.store.hass) : "";
        return `${formattedTs ? `[${formattedTs}] ` : ""}${String(e.level || "INFO").toUpperCase()} (${String(e.source || "latter")}): ${String(e.message || "")}`;
      })
      .join("\n");
  }

  async copyLogsToClipboard(): Promise<void> {
    const root =
      (this.store.host as unknown as { renderRoot?: ShadowRoot }).renderRoot ||
      this.store.host.shadowRoot;
    const ok = await copyTextToClipboard(this.formatVisibleLogs(), root);
    this.store.showToast(
      this.store.t(ok ? "tools.logs_copied" : "tools.logs_copy_failed"),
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
      if (isStudioRevMismatchError(err) || this.store.studioRevMismatch) return;
      this.store.showToast(formatWsError(err, this.store.t("tools.logs_clear_failed")), true);
    }
  }
}
