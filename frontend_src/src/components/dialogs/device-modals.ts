/**
 * Device & Group Lifecycle Modals (`#latter-reset-modal`,
 * `#latter-add-dev-modal`, `#latter-save-group-modal`).
 * - Short-circuits closed `<dialog>` shells
 * - Inline "Download backup first" + explicit consequence text on Remove & Reset
 * - `focusSafe` text inputs across BLE tag & Save custom group forms
 */

import { STUDIO_LIMITS } from "../../constants.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../../lib/lit.js";
import type { StudioStore } from "../../state/store.js";
import { renderSelectOptions, renderSwitchRow } from "../controls.js";
import { createDialogBackdropHandlers, isDialogSuspended } from "../controls/aria-helpers.js";

export function renderResetDeviceDialog(store: StudioStore): TemplateResult {
  const rs = store.resetModal;
  const close = (): void => {
    if (store.resetModal.open && !store.resetModal.busy) {
      store.tools.closeResetDeviceModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close, () => store.resetModal.busy);
  const isBleOnly = store.state?.config?.kind === "ble_tag";

  if (!rs.open) {
    return html`<dialog
      id="latter-reset-modal"
      aria-labelledby="latter-reset-title"
      closedby=${rs.busy ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog confirm-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  return html`<dialog
    id="latter-reset-modal"
    aria-labelledby="latter-reset-title"
    aria-describedby="latter-reset-desc"
    closedby=${rs.busy ? "none" : "any"}
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog confirm-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-reset-title" class="dialog-title">
          ${store.t("confirm.reset_device.title")}
        </h1>
        <span class="chip chip-warning confirm-blast-badge">
          ${store.t("confirm.blast_radius_one")}
        </span>
      </div>
      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${store.modalError}</span></div>
          </div>`
        : nothing}
      <div class="settings-list">
        ${!isBleOnly
          ? renderSwitchRow({
              id: "latter-reset-device-settings",
              label: store.t("confirm.reset_device.device_settings"),
              description: store.t("confirm.reset_device.device_settings_desc"),
              disabled: rs.busy,
              checked: rs.deviceSettings,
              onChange: (checked) => {
                store.resetModal = { ...store.resetModal, deviceSettings: checked };
                store.host.requestUpdate();
              },
            })
          : nothing}
        ${renderSwitchRow({
          id: "latter-reset-latter-options",
          label: store.t("confirm.reset_device.latter_options"),
          description: isBleOnly
            ? store.t("confirm.reset_ble_tag.latter_desc")
            : store.t("confirm.reset_device.latter_options_desc"),
          disabled: rs.busy,
          checked: rs.latterOptions,
          onChange: (checked) => {
            store.resetModal = { ...store.resetModal, latterOptions: checked };
            store.host.requestUpdate();
          },
        })}
      </div>
      <p id="latter-reset-desc" class="dialog-text">
        ${isBleOnly
          ? store.t("confirm.reset_ble_tag.body")
          : store.t("confirm.reset_device.body")}
      </p>
      <div class="dialog-actions with-secondary">
        <button
          type="button"
          ?disabled=${rs.busy || !store.activeSubentryId}
          @click=${() => void store.tools.exportBackup(store.activeSubentryId)}
          class="btn btn-text btn-compact"
        >
          ${store.t("action.download_backup_first")}
        </button>
        <div class="dialog-actions-end">
          <button
            type="button"
            autofocus
            ?disabled=${rs.busy}
            @click=${close}
            class="btn btn-secondary"
          >
            ${store.t("action.cancel")}
          </button>
          <button
            type="button"
            id="latter-reset-confirm-btn"
            ?disabled=${rs.busy ||
            !store.can("devices.write") ||
            (isBleOnly ? !rs.latterOptions : !rs.deviceSettings && !rs.latterOptions)}
            @click=${() => void store.tools.confirmResetDevice()}
            class="btn btn-danger-filled"
          >
            ${store.t("confirm.reset_device.confirm")}
          </button>
        </div>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}

export function renderAddBleDialog(store: StudioStore): TemplateResult {
  const modal = store.addBleModal;
  const close = (): void => {
    if (store.addBleModal.open && !store.addBleModal.busy) {
      store.clearFieldError("ble-custom-name");
      store.clearFieldError("ble-custom-addr");
      store.tools.closeAddBleModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close, () => store.addBleModal.busy);

  if (!modal.open) {
    return html`<dialog
      id="latter-add-dev-modal"
      aria-labelledby="latter-add-dev-title"
      closedby=${modal.busy ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  const persons = store.state?.catalog?.persons || [];
  const candidates = store.state?.discovered_ble_devices || [];
  const bleNameErr = store.fieldErrors["ble-custom-name"] || "";
  const bleAddrErr = store.fieldErrors["ble-custom-addr"] || "";

  const onConfirmAddBle = (ev: Event): void => {
    const missingName = !store.addBleModal.name.trim();
    const missingAddr = !store.addBleModal.address.trim();
    if (missingName) {
      store.setFieldError("ble-custom-name", store.t("discovered.add_ble_missing_fields"));
    } else {
      store.clearFieldError("ble-custom-name");
    }
    if (missingAddr) {
      store.setFieldError("ble-custom-addr", store.t("discovered.add_ble_missing_fields"));
    } else {
      store.clearFieldError("ble-custom-addr");
    }
    if (missingName || missingAddr) {
      const bodyEl = (ev.currentTarget as HTMLElement | null)?.closest(".dialog-body");
      const firstInvalid = bodyEl?.querySelector(
        missingName ? "#ble-custom-name" : "#ble-custom-addr",
      ) as HTMLElement | null;
      firstInvalid?.focus();
    }
    void store.tools.confirmAddBleModal();
  };

  return html`<dialog
    id="latter-add-dev-modal"
    aria-labelledby="latter-add-dev-title"
    closedby=${modal.busy ? "none" : "any"}
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-add-dev-title" class="dialog-title">${store.t("dialogs.ble_title")}</h1>
      <p class="dialog-text">${store.t("dialogs.ble_body")}</p>
      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${store.modalError}</span></div>
          </div>`
        : nothing}
      <div class="stacked-field">
        <label for="ble-candidate-picker">${store.t("dialogs.ble_discovered_label")}</label>
        <select
          id="ble-candidate-picker"
          .value=${live(modal.candidateAddr)}
          @change=${(ev: Event) =>
            store.tools.selectBleCandidateInModal((ev.currentTarget as HTMLSelectElement).value)}
        >
          <option value="" .selected=${live(!modal.candidateAddr)}>
            ${store.t("dialogs.ble_enter_manually")}
          </option>
          ${modal.candidateAddr &&
          !candidates.some((c) => (c.target_address || "") === modal.candidateAddr)
            ? html`<option value=${modal.candidateAddr} .selected=${live(true)} disabled>
                ${modal.candidateAddr}
              </option>`
            : nothing}
          ${candidates.map((c) => {
            const addr = c.target_address || "";
            const lbl =
              c.label ||
              `${c.title || addr}${c.area_name ? ` (${c.area_name})` : ""}`;
            return html`<option value=${addr} .selected=${live(addr === modal.candidateAddr)}>
              ${lbl}
            </option>`;
          })}
        </select>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-name">${store.t("dialogs.ble_name_label")}</label>
        <input
          type="text"
          id="ble-custom-name"
          maxlength=${String(STUDIO_LIMITS.device_group_name_max_len)}
          required
          aria-invalid=${bleNameErr ? "true" : nothing}
          aria-describedby=${bleNameErr ? "ble-custom-name-error" : nothing}
          placeholder=${store.t("dialogs.ble_name_placeholder")}
          .value=${focusSafe(modal.name)}
          @input=${(ev: Event) => {
            store.clearFieldError("ble-custom-name");
            store.addBleModal = {
              ...store.addBleModal,
              name: (ev.currentTarget as HTMLInputElement).value,
            };
          }}
        />
        ${bleNameErr
          ? html`<span id="ble-custom-name-error" class="field-error-text">${bleNameErr}</span>`
          : nothing}
      </div>
      <div class="stacked-field">
        <label for="ble-custom-addr">${store.t("dialogs.ble_addr_label")}</label>
        <input
          type="text"
          id="ble-custom-addr"
          maxlength=${String(STUDIO_LIMITS.entity_id_max_len)}
          required
          aria-invalid=${bleAddrErr ? "true" : nothing}
          aria-describedby=${bleAddrErr ? "ble-custom-addr-error ble-custom-addr-help" : "ble-custom-addr-help"}
          placeholder=${store.t("dialogs.ble_addr_placeholder")}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${focusSafe(modal.address)}
          @input=${(ev: Event) => {
            store.clearFieldError("ble-custom-addr");
            store.addBleModal = {
              ...store.addBleModal,
              address: (ev.currentTarget as HTMLInputElement).value,
            };
          }}
          class="mono"
        />
        ${bleAddrErr
          ? html`<span id="ble-custom-addr-error" class="field-error-text">${bleAddrErr}</span>`
          : nothing}
        <span id="ble-custom-addr-help" class="help-text">${store.t("dialogs.ble_addr_help")}</span>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-person">${store.t("dialogs.ble_person_label")}</label>
        <select
          id="ble-custom-person"
          .value=${live(modal.assignedPerson)}
          @change=${(ev: Event) => {
            store.addBleModal = {
              ...store.addBleModal,
              assignedPerson: (ev.currentTarget as HTMLSelectElement).value,
            };
          }}
        >
          ${renderSelectOptions(persons, modal.assignedPerson, store.t("common.unassigned"))}
        </select>
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${modal.busy} @click=${close} class="btn btn-secondary">
          ${store.t("action.cancel")}
        </button>
        <button
          type="button"
          ?disabled=${modal.busy || !store.can("devices.write")}
          @click=${onConfirmAddBle}
          class="btn btn-primary"
        >
          ${store.t("action.add_ble_tag")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}

export function renderSaveGroupDialog(store: StudioStore): TemplateResult {
  const modal = store.saveGroupModal;
  const close = (): void => {
    if (store.saveGroupModal.open && !store.saveGroupModal.busy) {
      store.clearFieldError("save-group-name");
      store.groups.closeSaveGroupModal();
    }
  };
  const onClose = (ev: Event): void => {
    if (isDialogSuspended(ev)) return;
    close();
  };
  const backdrop = createDialogBackdropHandlers(close, () => Boolean(store.saveGroupModal.busy));

  if (!modal.open) {
    return html`<dialog
      id="latter-save-group-modal"
      aria-labelledby="latter-save-group-title"
      closedby=${modal.busy ? "none" : "any"}
      @cancel=${backdrop.onCancel}
      @close=${onClose}
      @pointerdown=${backdrop.onPointerDown}
      @click=${backdrop.onClick}
      class="studio-dialog"
    >
      ${nothing}
    </dialog>`;
  }

  const saveGroupNameErr = store.fieldErrors["save-group-name"] || "";

  return html`<dialog
    id="latter-save-group-modal"
    aria-labelledby="latter-save-group-title"
    closedby=${modal.busy ? "none" : "any"}
    @cancel=${backdrop.onCancel}
    @close=${onClose}
    @pointerdown=${backdrop.onPointerDown}
    @click=${backdrop.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-save-group-title" class="dialog-title">
        ${store.t("dialogs.save_group_title")}
      </h1>
      <p class="dialog-text">${store.t("dialogs.save_group_body")}</p>
      ${store.modalError
        ? html`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${store.modalError}</span></div>
          </div>`
        : nothing}
      <div class="stacked-field">
        <label for="save-group-name">${store.t("groups.group_name")}</label>
        <input
          type="text"
          id="save-group-name"
          maxlength=${String(STUDIO_LIMITS.device_group_name_max_len)}
          required
          aria-invalid=${saveGroupNameErr ? "true" : nothing}
          aria-describedby=${saveGroupNameErr ? "save-group-name-error" : nothing}
          placeholder=${store.t("dialogs.save_group_name_placeholder")}
          .value=${focusSafe(modal.name)}
          @input=${(ev: Event) => {
            store.clearFieldError("save-group-name");
            store.saveGroupModal = {
              ...store.saveGroupModal,
              name: (ev.currentTarget as HTMLInputElement).value,
            };
          }}
        />
        ${saveGroupNameErr
          ? html`<span id="save-group-name-error" class="field-error-text">${saveGroupNameErr}</span>`
          : nothing}
      </div>
      <div class="stacked-field">
        <label for="save-group-desc">${store.t("groups.description_optional")}</label>
        <input
          type="text"
          id="save-group-desc"
          maxlength=${String(STUDIO_LIMITS.device_group_desc_max_len)}
          placeholder=${store.t("dialogs.save_group_desc_placeholder")}
          .value=${focusSafe(modal.description)}
          @input=${(ev: Event) => {
            store.saveGroupModal = {
              ...store.saveGroupModal,
              description: (ev.currentTarget as HTMLInputElement).value,
            };
          }}
        />
      </div>
      <div class="settings-list">
        ${renderSwitchRow({
          id: "save-group-include-display",
          label: store.t("groups.include_display"),
          description: store.t("groups.include_display_desc"),
          checked: Boolean(modal.includeDisplay),
          onChange: (checked) => {
            store.saveGroupModal = {
              ...store.saveGroupModal,
              includeDisplay: checked,
            };
            store.host.requestUpdate();
          },
        })}
        ${renderSwitchRow({
          id: "save-group-include-interface",
          label: store.t("groups.include_interface"),
          description: store.t("groups.include_interface_desc"),
          checked: Boolean(modal.includeInterface),
          onChange: (checked) => {
            store.saveGroupModal = {
              ...store.saveGroupModal,
              includeInterface: checked,
            };
            store.host.requestUpdate();
          },
        })}
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${Boolean(modal.busy)} @click=${close} class="btn btn-secondary">
          ${store.t("action.cancel")}
        </button>
        <button
          type="button"
          id="latter-save-group-confirm-btn"
          ?disabled=${Boolean(modal.busy) || !store.can("groups.write")}
          @click=${(ev: Event) => {
            if (!store.saveGroupModal.name.trim()) {
              store.setFieldError("save-group-name", store.t("groups.enter_name_error"));
              const bodyEl = (ev.currentTarget as HTMLElement | null)?.closest(".dialog-body");
              (bodyEl?.querySelector("#save-group-name") as HTMLElement | null)?.focus();
            } else {
              store.clearFieldError("save-group-name");
            }
            void store.groups.confirmSaveGroupModal();
          }}
          class="btn btn-primary"
        >
          ${store.t("action.save_group")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`;
}
