// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as p,c as _}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as n,d as s,i as a,j as b,s as P,v as T}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ha as M,b as L,c as k}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var j="https://github.com/slampton/ha-latter",K="https://github.com/slampton/ha-latter/issues";function X(t){let c=t.state,r=c?.system_devices||[],d=r.filter(e=>e.kind!=="ble_tag"),C=r.length-d.length,l=(c?.system_config?.camera_entities||[]).map(e=>String(e||"").trim()).filter(Boolean)[0]||"",H=c?.system_config?.camera_configs||{},R=l?(c?.catalog?.cameras||[]).find(e=>e.id===l):void 0,U=l?String(H[l]?.label||"").trim()||M(R?.name,l):"",w=t.can("intercom.test"),D=t.can("logs.read"),E=t.can("backup.manage"),y=t.can("security.admin"),h=!!(w&&l&&d.length>0),q=l?d.length?t.t("tools_sys.doorbell_desc_ready",{camera:U}):t.t("tools_sys.doorbell_desc_no_dev"):t.t("tools_sys.doorbell_desc_no_cam"),$=t.fieldErrors["ann-title"]||"",m=t.fieldErrors["ann-message"]||"",g=t.fieldErrors["sys-security-pin-input"]||"",v=t.hasSystemSecurityPin,i=t.announceMode==="broadcast",x=d,f=i&&t.announceTarget!=="all"&&t.announceTarget!=="occupied_areas"?"all":t.announceTarget,S=e=>{t.announceMode=e,e==="broadcast"&&t.announceTarget!=="all"&&t.announceTarget!=="occupied_areas"&&(t.announceTarget="all"),t.host.requestUpdate()},o=c?.system_info,F=o?.ha_version||t.hass?.config?.version||t.t("common.unknown"),I=o?.integration_version||c?.version||"",A=I?`v${I}`:t.t("common.unknown"),B=o?.supported_protocol_rev?o.min_protocol_rev&&o.min_protocol_rev!==o.supported_protocol_rev?`v${o.min_protocol_rev}\u2013v${o.supported_protocol_rev}`:`v${o.supported_protocol_rev}`:t.t("common.unknown"),O=`rev ${String(o?.studio_rev??93)}`;return n`<section id="view-system_tools">
    <div class="columns">
      <div class="column">
        ${p({id:"card-notifications-announcements",title:t.t("card.notifications_announcements"),subtitle:t.t("tools_sys.announce_subtitle"),contentClass:"stack",body:n`<div
              role="radiogroup"
              aria-label=${t.t("tools_sys.announce_mode_aria")}
              @keydown=${e=>P(e,["notify","broadcast"],t.announceMode,S,u=>`[data-mode="${u}"]`)}
              class="segmented"
            >
              <button
                type="button"
                data-mode="notify"
                tabindex=${i?"-1":"0"}
                aria-checked=${String(!i)}
                @click=${()=>S("notify")}
                role="radio"
              >
                ${t.t("tools_sys.screen_notification")}
              </button>
              <button
                type="button"
                data-mode="broadcast"
                tabindex=${i?"0":"-1"}
                aria-checked=${String(i)}
                @click=${()=>S("broadcast")}
                role="radio"
              >
                ${t.t("tools_sys.voice_broadcast")}
              </button>
            </div>

            <div class="stacked-field">
              <label for="ann-target">${t.t("tools_sys.target_label")}</label>
              <select
                id="ann-target"
                .value=${a(f)}
                @change=${e=>{t.announceTarget=e.currentTarget.value||"all",t.host.requestUpdate()}}
              >
                <option value="all" .selected=${a(f==="all")}>
                  ${i?t.t("tools_sys.all_broadcast_speakers"):t.t("tools_sys.all_displays")}
                </option>
                <option
                  value="occupied_areas"
                  .selected=${a(f==="occupied_areas")}
                >
                  ${t.t("tools_sys.occupied_areas_only")}
                </option>
                ${i?s:x.map(e=>n`<option
                          value=${e.device_slug}
                          .selected=${a(f===e.device_slug)}
                        >
                          ${t.t("tools_sys.device_prefix",{title:e.title})}
                        </option>`)}
              </select>
            </div>

            ${i?s:n`<div class="stacked-field">
                    <label for="ann-title">${t.t("tools_sys.notification_title")}</label>
                    <input
                      type="text"
                      id="ann-title"
                      maxlength=${String(k.announce_title_max_len)}
                      aria-invalid=${$?"true":s}
                      aria-describedby=${$?"ann-title-error":s}
                      placeholder=${t.t("tools_sys.notification_title_placeholder")}
                      .value=${b(t.announceTitle)}
                      @input=${e=>{t.fieldErrors["ann-title"]&&t.clearFieldError("ann-title"),t.announceTitle=e.currentTarget.value}}
                    />
                    ${$?n`<span id="ann-title-error" class="field-error-text">${$}</span>`:s}
                  </div>
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="ann-priority">${t.t("tools_sys.priority")}</label>
                      <select
                        id="ann-priority"
                        .value=${a(t.announcePriority)}
                        @change=${e=>{t.announcePriority=e.currentTarget.value}}
                      >
                        <option value="normal" .selected=${a(t.announcePriority==="normal")}>
                          ${t.t("tools_sys.priority_normal")}
                        </option>
                        <option value="warning" .selected=${a(t.announcePriority==="warning")}>
                          ${t.t("tools_sys.priority_warning")}
                        </option>
                        <option value="critical" .selected=${a(t.announcePriority==="critical")}>
                          ${t.t("tools_sys.priority_critical")}
                        </option>
                      </select>
                    </div>
                    <label class="inline-switch">
                      <input
                        type="checkbox"
                        role="switch"
                        .checked=${a(t.announceIncludeCamera)}
                        @change=${e=>{t.announceIncludeCamera=e.currentTarget.checked}}
                        class="switch"
                      />
                      <span>${t.t("tools_sys.include_camera")}</span>
                    </label>
                  </div>`}

            <div class="stacked-field">
              <label for="ann-message">${t.t("tools_sys.message")}</label>
              <textarea
                id="ann-message"
                rows="3"
                maxlength=${String(k.announce_message_max_len)}
                aria-invalid=${m?"true":s}
                aria-describedby=${m?"ann-message-error":s}
                placeholder=${t.t("tools_sys.message_placeholder")}
                .value=${b(t.announceMessage)}
                @input=${e=>{t.fieldErrors["ann-message"]&&t.clearFieldError("ann-message"),t.announceMessage=e.currentTarget.value}}
              ></textarea>
              ${m?n`<span id="ann-message-error" class="field-error-text">${m}</span>`:s}
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-send-announcement"
                ?disabled=${!w||t.isCommandPending("send_announcement")}
                @click=${()=>{t.tools.sendAnnouncement()}}
                class="btn btn-primary"
              >
                ${t.t("tools_sys.send_now")}
              </button>
              ${i?n`<button
                    type="button"
                    id="btn-configure-broadcast-speakers"
                    @click=${()=>t.openSystemSection("shared_entities","card-voice-broadcasts")}
                    class="btn btn-text"
                  >
                    ${t.t("tools_sys.configure_broadcast_speakers")}
                  </button>`:s}
            </div>`})}

        ${p({id:"card-doorbell-intercom-audio",handoffActive:t.isHandoffTarget("card-doorbell-intercom-audio"),title:t.t("card.doorbell_intercom_audio"),subtitle:t.t("tools_sys.doorbell_subtitle"),contentClass:"settings-list",body:n`${_({label:t.t("tools_sys.source_device"),forId:"doorbell-test-device",description:t.t("tools_sys.source_device_desc"),control:n`<select
                id="doorbell-test-device"
                ?disabled=${!h}
                .value=${a(t.doorbellTestSubentryId)}
                @change=${e=>{t.doorbellTestSubentryId=e.currentTarget.value,t.host.requestUpdate()}}
              >
                ${d.length?d.map(e=>n`<option
                          value=${e.subentry_id}
                          .selected=${a(e.subentry_id===t.doorbellTestSubentryId)}
                        >
                          ${e.title}
                        </option>`):n`<option value="" .selected=${a(!t.doorbellTestSubentryId)}>
                      ${t.t("tools_sys.no_latter_devices")}
                    </option>`}
              </select>`})}
            ${_({id:"row-doorbell-test-reply",label:t.t("tools_sys.test_door_reply"),forId:"doorbell-test-reply",description:q,stacked:!0,control:n`<div class="input-action-row">
                <input
                  type="text"
                  id="doorbell-test-reply"
                  maxlength=${String(k.doorbell_test_reply_max_len)}
                  placeholder=${t.t("tools_sys.doorbell_reply_placeholder")}
                  ?disabled=${!h}
                  .value=${b(t.doorbellTestReply)}
                  @input=${e=>{t.doorbellTestReply=e.currentTarget.value}}
                />
                <button
                  type="button"
                  id="btn-play-door-speaker"
                  ?disabled=${!h||t.isCommandPending("test_doorbell_speaker")}
                  @click=${()=>{t.entity.testDoorbellSpeaker()}}
                  class="btn btn-primary btn-compact"
                >
                  ${t.t("tools_sys.play_door_speaker")}
                </button>
                ${l?s:n`<button
                      type="button"
                      @click=${()=>t.openSystemSection("shared_entities","card-cameras-doorbell")}
                      class="btn btn-text btn-compact"
                    >
                      ${t.t("action.open_shared_entities")}
                    </button>`}
              </div>`})}`})}

        ${D?n`<details
          id="card-system-logs"
          ?open=${t.logsOpen}
          @toggle=${e=>{t.tools.onToggleLogsDetails(e.currentTarget.open),t.host.requestUpdate()}}
          class="card"
        >
          <summary class="card-header">
            <span class="card-heading">
              <span class="card-title">${t.t("card.system_device_logs")}</span>
            </span>
          </summary>
          ${t.logsOpen?n`<div class="card-content stack">
                <div class="input-action-row">
                  <select
                    aria-label=${t.t("tools_sys.logs_filter_aria")}
                    .value=${a(t.logFilter)}
                    @change=${e=>{t.logFilter=e.currentTarget.value||"all",t.host.requestUpdate()}}
                  >
                    <option value="all" .selected=${a(t.logFilter==="all")}>
                      ${t.t("tools_sys.logs_all")}
                    </option>
                    <option value="latter" .selected=${a(t.logFilter==="latter")}>
                      ${t.t("tools_sys.logs_studio")}
                    </option>
                    <option value="errors" .selected=${a(t.logFilter==="errors")}>
                      ${t.t("tools_sys.logs_errors")}
                    </option>
                    ${r.map(e=>n`<option
                          value=${`device:${e.device_slug}`}
                          .selected=${a(t.logFilter===`device:${e.device_slug}`)}
                        >
                          ${t.t("tools_sys.device_prefix",{title:e.title})}
                        </option>`)}
                  </select>
                  <button
                    type="button"
                    @click=${()=>{t.refreshLogsOnly()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${t.t("tools_sys.refresh_logs")}
                  </button>
                  <button
                    type="button"
                    @click=${()=>{t.tools.copyLogsToClipboard()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${t.t("tools_sys.copy_logs")}
                  </button>
                  <button
                    type="button"
                    id="btn-clear-internal-logs"
                    ?disabled=${!y}
                    @click=${()=>{t.tools.clearInternalLogs()}}
                    class="btn btn-text btn-compact"
                  >
                    ${t.t("tools_sys.clear_logs")}
                  </button>
                  <button
                    type="button"
                    @click=${()=>t.openHaPage("/config/logs")}
                    class="btn btn-text btn-compact"
                  >
                    ${t.t("action.open_ha_logs")}
                  </button>
                </div>
                <pre
                  tabindex="0"
                  role="region"
                  aria-label=${t.t("tools_sys.logs_output_aria")}
                  class="log-output"
                >${t.tools.formatVisibleLogs()}</pre>
              </div>`:s}
        </details>`:s}
      </div>

      <div class="column">
        ${p({id:"card-backup-restore",handoffActive:t.isHandoffTarget("card-backup-restore"),title:t.t("card.backup_restore"),subtitle:t.t("tools_sys.backup_subtitle"),contentClass:"stack",body:n`<div class="stacked-field">
              <label for="bkp-scope-select">${t.t("tools_sys.export_scope")}</label>
              <div class="input-action-row">
                <select
                  id="bkp-scope-select"
                  .value=${a(t.backupExportScope)}
                  @change=${e=>{t.backupExportScope=e.currentTarget.value,t.host.requestUpdate()}}
                >
                  <option value="system" .selected=${a(t.backupExportScope==="system")}>
                    ${t.t("tools_sys.entire_system")}
                  </option>
                  ${r.map(e=>n`<option
                        value=${`device:${e.subentry_id}`}
                        .selected=${a(t.backupExportScope===`device:${e.subentry_id}`)}
                      >
                        ${t.t("tools_sys.device_prefix",{title:e.title})}
                      </option>`)}
                </select>
                <button
                  type="button"
                  id="btn-download-backup"
                  ?disabled=${!E}
                  @click=${()=>{t.tools.exportBackup()}}
                  class="btn btn-secondary"
                >
                  ${t.t("action.download_backup")}
                </button>
              </div>
            </div>

            <div class="stacked-field">
              <label for="input-restore-backup">${t.t("tools_sys.restore_from_backup")}</label>
              <input
                type="file"
                id="input-restore-backup"
                accept=".json,application/json"
                @change=${e=>{let u=e.currentTarget;t.selectedBackupFile=u.files&&u.files[0]?u.files[0]:null,t.host.requestUpdate()}}
              />
            </div>

            <div class="stacked-field">
              <label for="bkp-restore-device">${t.t("tools_sys.target_device_restore")}</label>
              <select
                id="bkp-restore-device"
                .value=${a(t.backupRestoreSubentryId)}
                @change=${e=>{t.backupRestoreSubentryId=e.currentTarget.value,t.host.requestUpdate()}}
              >
                <option value="" .selected=${a(!t.backupRestoreSubentryId)}>
                  ${t.t("tools_sys.auto_system_backup")}
                </option>
                ${r.map(e=>n`<option
                      value=${e.subentry_id}
                      .selected=${a(e.subentry_id===t.backupRestoreSubentryId)}
                    >
                      ${e.title}
                    </option>`)}
              </select>
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-restore-backup"
                ?disabled=${!E||!t.selectedBackupFile}
                @click=${()=>{t.tools.requestRestoreFromUploadedFile()}}
                class="btn btn-primary"
              >
                ${t.t("action.restore_backup")}
              </button>
            </div>`})}

        ${p({id:"card-perimeter-security",handoffActive:t.isHandoffTarget("card-perimeter-security"),title:t.t("card.perimeter_security_signing"),subtitle:t.t("tools_sys.security_signing_subtitle"),contentClass:"settings-list",body:n`${_({forId:"sys-security-pin-input",label:t.t("tools_sys.system_pin_label"),description:t.t("tools_sys.system_pin_desc"),stacked:!0,control:n`<div class="input-action-row">
                <span
                  id="sys-security-pin-status"
                  class="chip ${v?"chip-success":""}"
                >
                  ${v?t.t("status.pin_configured"):t.t("status.pin_not_set")}
                </span>
                <input
                  type=${t.showSystemPin?"text":"password"}
                  id="sys-security-pin-input"
                  inputmode="numeric"
                  pattern="[0-9]*"
                  maxlength=${String(L.pin_max_digits)}
                  autocomplete="new-password"
                  aria-invalid=${g?"true":s}
                  aria-describedby=${g?"sys-security-pin-error":s}
                  placeholder=${v?t.t("tools_sys.pin_replace_placeholder"):t.t("tools_sys.pin_digits_placeholder")}
                  .value=${b(t.systemPinDraft)}
                  @input=${e=>{t.fieldErrors["sys-security-pin-input"]&&t.clearFieldError("sys-security-pin-input"),t.systemPinDraft=e.currentTarget.value,t.host.requestUpdate()}}
                />
                <button
                  type="button"
                  id="btn-toggle-sys-pin"
                  aria-pressed=${String(t.showSystemPin)}
                  aria-label=${t.showSystemPin?t.t("action.hide_pin"):t.t("action.show_pin")}
                  @click=${()=>{t.showSystemPin=!t.showSystemPin,t.host.requestUpdate()}}
                  class="btn btn-secondary btn-compact pin-toggle-btn"
                >
                  ${t.showSystemPin?t.t("action.hide_pin"):t.t("action.show_pin")}
                </button>
                <button
                  type="button"
                  id="btn-save-security-pin"
                  ?disabled=${!y||t.pinBusy||!t.systemPinDraft.trim()}
                  @click=${()=>{t.tools.saveSecurityPin("system")}}
                  class="btn btn-primary btn-compact"
                >
                  ${t.t("tools_sys.save_pin")}
                </button>
                ${v?n`<button
                      type="button"
                      id="btn-clear-security-pin"
                      ?disabled=${!y||t.pinBusy}
                      @click=${()=>t.tools.requestClearSecurityPin("system")}
                      class="btn btn-danger btn-compact"
                    >
                      ${t.t("tools_sys.clear_pin")}
                    </button>`:s}
              </div>
              ${g?n`<span id="sys-security-pin-error" class="field-error-text">${g}</span>`:s}`})}
            ${_({label:t.t("tools_sys.signing_key_label"),description:t.t("tools_sys.signing_key_desc"),control:n`<button
                type="button"
                id="btn-rotate-signing-key"
                ?disabled=${!y}
                @click=${()=>t.tools.requestRotateSigningKey()}
                class="btn btn-secondary btn-compact"
              >
                ${t.t("tools_sys.rotate_signing_key")}
              </button>`})}`})}

        ${p({id:"card-support-diagnostics",handoffActive:t.isHandoffTarget("card-support-diagnostics"),title:t.t("card.support_diagnostics"),subtitle:t.t("card.support_subtitle"),contentClass:"stack",footerActions:n`<a
              href=${j}
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-text"
            >
              ${t.t("support.documentation")}${T(t.t("shell.opens_new_tab"))}
            </a>
            <a
              href=${K}
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-text"
            >
              ${t.t("support.report_issue")}${T(t.t("shell.opens_new_tab"))}
            </a>`,body:n`<div class="kv-list">
              <div class="kv-row">
                <span>${t.t("support.ha_version")}</span>
                <strong>${F}</strong>
              </div>
              <div class="kv-row">
                <span>${t.t("support.integration_version")}</span>
                <strong>${A}</strong>
              </div>
              <div class="kv-row">
                <span>${t.t("support.protocol_rev")}</span>
                <strong>${B}</strong>
              </div>
              <div class="kv-row">
                <span>${t.t("support.studio_rev")}</span>
                <strong>${O}</strong>
              </div>
              <div class="kv-row">
                <span>${t.t("support.managed_devices")}</span>
                <strong>${t.t("support.managed_devices_value",{total:r.length,displays:x.length,trackers:C})}</strong>
              </div>
            </div>
            <div class="input-action-row">
              <button
                type="button"
                id="btn-download-system-diagnostics"
                @click=${()=>{t.tools.downloadSystemDiagnostics()}}
                class="btn btn-primary"
              >
                ${t.t("support.download_system_diagnostics")}
              </button>
              <button
                type="button"
                id="btn-copy-system-info"
                @click=${()=>{t.tools.copySystemInfoSummary()}}
                class="btn btn-secondary"
              >
                ${t.t("support.copy_summary")}
              </button>
            </div>`})}
      </div>
    </div>
  </section>`}export{X as renderSystemToolsView};
