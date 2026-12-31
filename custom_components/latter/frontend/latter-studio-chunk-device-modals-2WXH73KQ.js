// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{e as m}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as o,d as i,i as u,j as v,o as f,t as y,u as _}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{c as b}from"./latter-studio-chunk-chunk-PO635SOY.js";function T(e){let a=e.resetModal,n=()=>{e.resetModal.open&&!e.resetModal.busy&&e.tools.closeResetDeviceModal()},s=d=>{y(d)||n()},l=_(n,()=>e.resetModal.busy),r=e.state?.config?.kind==="ble_tag";return a.open?o`<dialog
    id="latter-reset-modal"
    aria-labelledby="latter-reset-title"
    aria-describedby="latter-reset-desc"
    closedby=${a.busy?"none":"any"}
    @cancel=${l.onCancel}
    @close=${s}
    @pointerdown=${l.onPointerDown}
    @click=${l.onClick}
    class="studio-dialog confirm-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-reset-title" class="dialog-title">
          ${e.t("confirm.reset_device.title")}
        </h1>
        <span class="chip chip-warning confirm-blast-badge">
          ${e.t("confirm.blast_radius_one")}
        </span>
      </div>
      ${e.modalError?o`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:i}
      <div class="settings-list">
        ${r?i:m({id:"latter-reset-device-settings",label:e.t("confirm.reset_device.device_settings"),description:e.t("confirm.reset_device.device_settings_desc"),disabled:a.busy,checked:a.deviceSettings,onChange:d=>{e.resetModal={...e.resetModal,deviceSettings:d},e.host.requestUpdate()}})}
        ${m({id:"latter-reset-latter-options",label:e.t("confirm.reset_device.latter_options"),description:r?e.t("confirm.reset_ble_tag.latter_desc"):e.t("confirm.reset_device.latter_options_desc"),disabled:a.busy,checked:a.latterOptions,onChange:d=>{e.resetModal={...e.resetModal,latterOptions:d},e.host.requestUpdate()}})}
      </div>
      <p id="latter-reset-desc" class="dialog-text">
        ${r?e.t("confirm.reset_ble_tag.body"):e.t("confirm.reset_device.body")}
      </p>
      <div class="dialog-actions with-secondary">
        <button
          type="button"
          ?disabled=${a.busy||!e.activeSubentryId}
          @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
          class="btn btn-text btn-compact"
        >
          ${e.t("action.download_backup_first")}
        </button>
        <div class="dialog-actions-end">
          <button
            type="button"
            autofocus
            ?disabled=${a.busy}
            @click=${n}
            class="btn btn-secondary"
          >
            ${e.t("action.cancel")}
          </button>
          <button
            type="button"
            id="latter-reset-confirm-btn"
            ?disabled=${a.busy||!e.can("devices.write")||(r||!a.deviceSettings)&&!a.latterOptions}
            @click=${()=>{e.tools.confirmResetDevice()}}
            class="btn btn-danger-filled"
          >
            ${e.t("confirm.reset_device.confirm")}
          </button>
        </div>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`:o`<dialog
      id="latter-reset-modal"
      aria-labelledby="latter-reset-title"
      closedby=${a.busy?"none":"any"}
      @cancel=${l.onCancel}
      @close=${s}
      @pointerdown=${l.onPointerDown}
      @click=${l.onClick}
      class="studio-dialog confirm-dialog"
    >
      ${i}
    </dialog>`}function w(e){let a=e.addBleModal,n=()=>{e.addBleModal.open&&!e.addBleModal.busy&&(e.clearFieldError("ble-custom-name"),e.clearFieldError("ble-custom-addr"),e.tools.closeAddBleModal())},s=t=>{y(t)||n()},l=_(n,()=>e.addBleModal.busy);if(!a.open)return o`<dialog
      id="latter-add-dev-modal"
      aria-labelledby="latter-add-dev-title"
      closedby=${a.busy?"none":"any"}
      @cancel=${l.onCancel}
      @close=${s}
      @pointerdown=${l.onPointerDown}
      @click=${l.onClick}
      class="studio-dialog"
    >
      ${i}
    </dialog>`;let r=e.state?.catalog?.persons||[],d=e.state?.discovered_ble_devices||[],p=e.fieldErrors["ble-custom-name"]||"",g=e.fieldErrors["ble-custom-addr"]||"",M=t=>{let c=!e.addBleModal.name.trim(),$=!e.addBleModal.address.trim();c?e.setFieldError("ble-custom-name",e.t("discovered.add_ble_missing_fields")):e.clearFieldError("ble-custom-name"),$?e.setFieldError("ble-custom-addr",e.t("discovered.add_ble_missing_fields")):e.clearFieldError("ble-custom-addr"),(c||$)&&t.currentTarget?.closest(".dialog-body")?.querySelector(c?"#ble-custom-name":"#ble-custom-addr")?.focus(),e.tools.confirmAddBleModal()};return o`<dialog
    id="latter-add-dev-modal"
    aria-labelledby="latter-add-dev-title"
    closedby=${a.busy?"none":"any"}
    @cancel=${l.onCancel}
    @close=${s}
    @pointerdown=${l.onPointerDown}
    @click=${l.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-add-dev-title" class="dialog-title">${e.t("dialogs.ble_title")}</h1>
      <p class="dialog-text">${e.t("dialogs.ble_body")}</p>
      ${e.modalError?o`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:i}
      <div class="stacked-field">
        <label for="ble-candidate-picker">${e.t("dialogs.ble_discovered_label")}</label>
        <select
          id="ble-candidate-picker"
          .value=${u(a.candidateAddr)}
          @change=${t=>e.tools.selectBleCandidateInModal(t.currentTarget.value)}
        >
          <option value="" .selected=${u(!a.candidateAddr)}>
            ${e.t("dialogs.ble_enter_manually")}
          </option>
          ${a.candidateAddr&&!d.some(t=>(t.target_address||"")===a.candidateAddr)?o`<option value=${a.candidateAddr} .selected=${u(!0)} disabled>
                ${a.candidateAddr}
              </option>`:i}
          ${d.map(t=>{let c=t.target_address||"",$=t.label||`${t.title||c}${t.area_name?` (${t.area_name})`:""}`;return o`<option value=${c} .selected=${u(c===a.candidateAddr)}>
              ${$}
            </option>`})}
        </select>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-name">${e.t("dialogs.ble_name_label")}</label>
        <input
          type="text"
          id="ble-custom-name"
          maxlength=${String(b.device_group_name_max_len)}
          required
          aria-invalid=${p?"true":i}
          aria-describedby=${p?"ble-custom-name-error":i}
          placeholder=${e.t("dialogs.ble_name_placeholder")}
          .value=${v(a.name)}
          @input=${t=>{e.clearFieldError("ble-custom-name"),e.addBleModal={...e.addBleModal,name:t.currentTarget.value}}}
        />
        ${p?o`<span id="ble-custom-name-error" class="field-error-text">${p}</span>`:i}
      </div>
      <div class="stacked-field">
        <label for="ble-custom-addr">${e.t("dialogs.ble_addr_label")}</label>
        <input
          type="text"
          id="ble-custom-addr"
          maxlength=${String(b.entity_id_max_len)}
          required
          aria-invalid=${g?"true":i}
          aria-describedby=${g?"ble-custom-addr-error ble-custom-addr-help":"ble-custom-addr-help"}
          placeholder=${e.t("dialogs.ble_addr_placeholder")}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${v(a.address)}
          @input=${t=>{e.clearFieldError("ble-custom-addr"),e.addBleModal={...e.addBleModal,address:t.currentTarget.value}}}
          class="mono"
        />
        ${g?o`<span id="ble-custom-addr-error" class="field-error-text">${g}</span>`:i}
        <span id="ble-custom-addr-help" class="help-text">${e.t("dialogs.ble_addr_help")}</span>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-person">${e.t("dialogs.ble_person_label")}</label>
        <select
          id="ble-custom-person"
          .value=${u(a.assignedPerson)}
          @change=${t=>{e.addBleModal={...e.addBleModal,assignedPerson:t.currentTarget.value}}}
        >
          ${f(r,a.assignedPerson,e.t("common.unassigned"))}
        </select>
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${a.busy} @click=${n} class="btn btn-secondary">
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          ?disabled=${a.busy||!e.can("devices.write")}
          @click=${M}
          class="btn btn-primary"
        >
          ${e.t("action.add_ble_tag")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}function C(e){let a=e.saveGroupModal,n=()=>{e.saveGroupModal.open&&!e.saveGroupModal.busy&&(e.clearFieldError("save-group-name"),e.groups.closeSaveGroupModal())},s=d=>{y(d)||n()},l=_(n,()=>!!e.saveGroupModal.busy);if(!a.open)return o`<dialog
      id="latter-save-group-modal"
      aria-labelledby="latter-save-group-title"
      closedby=${a.busy?"none":"any"}
      @cancel=${l.onCancel}
      @close=${s}
      @pointerdown=${l.onPointerDown}
      @click=${l.onClick}
      class="studio-dialog"
    >
      ${i}
    </dialog>`;let r=e.fieldErrors["save-group-name"]||"";return o`<dialog
    id="latter-save-group-modal"
    aria-labelledby="latter-save-group-title"
    closedby=${a.busy?"none":"any"}
    @cancel=${l.onCancel}
    @close=${s}
    @pointerdown=${l.onPointerDown}
    @click=${l.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-save-group-title" class="dialog-title">
        ${e.t("dialogs.save_group_title")}
      </h1>
      <p class="dialog-text">${e.t("dialogs.save_group_body")}</p>
      ${e.modalError?o`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:i}
      <div class="stacked-field">
        <label for="save-group-name">${e.t("groups.group_name")}</label>
        <input
          type="text"
          id="save-group-name"
          maxlength=${String(b.device_group_name_max_len)}
          required
          aria-invalid=${r?"true":i}
          aria-describedby=${r?"save-group-name-error":i}
          placeholder=${e.t("dialogs.save_group_name_placeholder")}
          .value=${v(a.name)}
          @input=${d=>{e.clearFieldError("save-group-name"),e.saveGroupModal={...e.saveGroupModal,name:d.currentTarget.value}}}
        />
        ${r?o`<span id="save-group-name-error" class="field-error-text">${r}</span>`:i}
      </div>
      <div class="stacked-field">
        <label for="save-group-desc">${e.t("groups.description_optional")}</label>
        <input
          type="text"
          id="save-group-desc"
          maxlength=${String(b.device_group_desc_max_len)}
          placeholder=${e.t("dialogs.save_group_desc_placeholder")}
          .value=${v(a.description)}
          @input=${d=>{e.saveGroupModal={...e.saveGroupModal,description:d.currentTarget.value}}}
        />
      </div>
      <div class="settings-list">
        ${m({id:"save-group-include-display",label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),checked:!!a.includeDisplay,onChange:d=>{e.saveGroupModal={...e.saveGroupModal,includeDisplay:d},e.host.requestUpdate()}})}
        ${m({id:"save-group-include-interface",label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),checked:!!a.includeInterface,onChange:d=>{e.saveGroupModal={...e.saveGroupModal,includeInterface:d},e.host.requestUpdate()}})}
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${!!a.busy} @click=${n} class="btn btn-secondary">
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          id="latter-save-group-confirm-btn"
          ?disabled=${!!a.busy||!e.can("groups.write")}
          @click=${d=>{e.saveGroupModal.name.trim()?e.clearFieldError("save-group-name"):(e.setFieldError("save-group-name",e.t("groups.enter_name_error")),d.currentTarget?.closest(".dialog-body")?.querySelector("#save-group-name")?.focus()),e.groups.confirmSaveGroupModal()}}
          class="btn btn-primary"
        >
          ${e.t("action.save_group")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}export{w as renderAddBleDialog,T as renderResetDeviceDialog,C as renderSaveGroupDialog};
