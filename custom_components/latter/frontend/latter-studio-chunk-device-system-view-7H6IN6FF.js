// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p as de,r as re,s as ue,t as T}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as I,c as S,d as K,e as le}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as n,d,j as oe}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as m,Da as ce,L as ae,N as _,b as se}from"./latter-studio-chunk-chunk-PO635SOY.js";var C=new Set(["update","button","switch","select","number"]);function Ee(e){let i=String(e??"").trim();return i!==""&&i!=="unknown"&&i!=="unavailable"}function Ie(e){return e.key==="rpc_outbox"||e.entity_id.endsWith("_system_rpc_outbox")}var _e=new Set(["wifi_signal","wi_fi_signal","ip_address","mac_address","firmware_version","latter_core","core_rev"]);function Te(e){return e.domain==="sensor"&&e.device_class==="signal_strength"||e.key&&_e.has(e.key)?!0:Array.from(_e).some(i=>e.entity_id.endsWith(`_${i}`))}function me(e){if(!Number.isFinite(e)||e<0)return"\u2014";let i=Math.round(e);if(i<60)return`${i}s`;let s=Math.floor(i/60);if(s<60){let o=i%60;return o>0?`${s}m ${o}s`:`${s}m`}let a=Math.floor(s/60);if(a<24){let o=s%60;return o>0?`${a}h ${o}m`:`${a}h`}let r=Math.floor(a/24),u=a%24;return u>0?`${r}d ${u}h`:`${r}d`}function xe(e,i,s){if(!e||typeof e!="object")return[];let a=[],r=e.int_ram_free_kb,u=e.int_ram_min_kb,o=e.int_ram_largest_kb;if(r!=null&&Number.isFinite(Number(r))||u!=null&&Number.isFinite(Number(u))||o!=null&&Number.isFinite(Number(o))){let p=b=>b!=null&&Number.isFinite(Number(b))?m(Number(b),i,0):"\u2014";a.push({label:_("dev_tools.telem_int_ram",void 0,s),value:`${p(r)} / ${p(u)} / ${p(o)} KB`})}let c=e.psram_min_kb;c!=null&&Number.isFinite(Number(c))&&Number(c)>0&&a.push({label:_("dev_tools.telem_psram_min",void 0,s),value:`${m(Number(c),i,0)} KB`}),typeof e.ble_active=="boolean"&&a.push({label:_("dev_tools.telem_ble_beacon",void 0,s),value:e.ble_active?_("common.active",void 0,s):_("common.disabled",void 0,s)});let l=e.link;if(l&&typeof l=="object"&&!Array.isArray(l)){let p=l.up_s;p!=null&&Number.isFinite(Number(p))&&a.push({label:_("dev_tools.telem_uptime",void 0,s),value:me(Number(p))});let b=typeof l.rst=="string"?l.rst.trim():"";b&&a.push({label:_("dev_tools.telem_last_reset",void 0,s),value:b,code:!0});let $=l.disc;if($!=null&&Number.isFinite(Number($))){let v=Number(l.bto??0),h=Number.isFinite(v)&&v>0?_("dev_tools.telem_beacon_timeouts",{count:m(v,i,0)},s):"";a.push({label:_("dev_tools.telem_wifi_disc",void 0,s),value:`${m(Number($),i,0)}${h}`})}let k=l.rssi_avg,N=l.rssi_min;k!=null&&N!==void 0&&N!==null&&Number.isFinite(Number(k))&&Number.isFinite(Number(N))&&a.push({label:_("dev_tools.telem_wifi_avg_min",void 0,s),value:`${m(Number(k),i,0)} / ${m(Number(N),i,0)} dBm`});let f=l.ha;if(f!=null&&Number.isFinite(Number(f))){let v=Number(l.gap_s??0),h=Number.isFinite(v)&&v>0?_("dev_tools.telem_max_gap",{duration:me(v)},s):"";a.push({label:_("dev_tools.telem_ha_sessions",void 0,s),value:`${m(Number(f),i,0)}${h}`})}let w=l.nvs_w,g=l.nvs_e,P=l.nvs_max_ms;w!=null&&Number.isFinite(Number(w))&&Number.isFinite(Number(g??0))&&Number.isFinite(Number(P??0))&&a.push({label:_("dev_tools.telem_nvs_writes",void 0,s),value:_("dev_tools.telem_nvs_value",{writes:m(Number(w),i,0),erases:m(Number(g??0),i,0),maxMs:m(Number(P??0),i,0)},s)})}return a}var Be=1e4,pe=new WeakMap;function Fe(e,i,s,a=Date.now()){if(!i||s)return!1;let r=String(e.activeSubentryId||"").trim();if(!r)return!1;let u=pe.get(e);u||(u=new Map,pe.set(e,u));let o=u.get(r);return o!==void 0&&a>=o&&a-o<Be?!1:(u.set(r,a),e.entity.runDeviceAction("request_telemetry"),!0)}function Le(e){let i=e.state,s=i?.config||{},a=i?.live||{},r=i?.links||{},u=i?.esphome,o=s.kind==="ble_tag",c=(i?.system_devices||[]).find(t=>t.subentry_id===e.activeSubentryId)||(i?.system_devices||[]).find(t=>t.is_current),l=!o&&c?.is_online===!1,p=e.entity.getSectionItems("network"),b=e.entity.getSectionItems("battery"),$=p.filter(t=>C.has(t.domain)),k=p.filter(t=>!C.has(t.domain)&&!Ie(t)&&!Te(t)),N=b.filter(t=>C.has(t.domain)),f=b.filter(t=>!C.has(t.domain)),w=(t,O)=>{let ne=t.find(ie=>ie.key===O||ie.entity_id.endsWith(`_${O}`));return Ee(ne?.state)?String(ne?.state).trim():""},g=t=>w(p,t),P=t=>w(b,t),v=(c?.ble_survey_rows||[]).find(t=>t.is_winner),h=c?.ble_winning_rssi!==null&&c?.ble_winning_rssi!==void 0?Number(c.ble_winning_rssi):v&&v.effective_rssi!==null&&v.effective_rssi!==void 0?Number(v.effective_rssi):null,R=e.t("common.unknown");if(o)h!==null&&Number.isFinite(h)&&(R=`${m(h,e.hass,0)} dBm`);else if(c?.wifi_rssi!==null&&c?.wifi_rssi!==void 0)R=`${m(c.wifi_rssi,e.hass,0)} dBm`;else{let t=g("wi_fi_signal")||g("wifi_signal");t&&(R=Number.isFinite(Number(t))?`${m(Number(t),e.hass,0)} dBm`:t)}let ve=!!(i?.capabilities?.has_battery||c?.has_battery||f.length),H=P("battery_level"),L=c?.battery_level!==null&&c?.battery_level!==void 0&&Number.isFinite(Number(c.battery_level))?Number(c.battery_level):H!==""&&Number.isFinite(Number(H))?Number(H):null,y=[];L!==null&&y.push(ce(L,e.hass));let q=P("battery_voltage");q!==""&&Number.isFinite(Number(q))&&y.push(`${m(Number(q),e.hass,2)} V`);let Y=P("battery_charge_state");Y?y.push(Y):c?.is_charging?y.push(e.t("status.charging")):c?.is_usb_connected?y.push(e.t("status.plugged_in")):L!==null&&y.push(e.t("status.on_battery"));let be=y.length>0?y.join(" \u2022 "):e.t("common.unknown"),z=String(a.device_sw_version||u?.device?.sw_version||g("firmware_version")||"").replace(/^v/i,""),fe=z?`v${z}`:e.t("common.unknown"),ge=c?.model_label||u?.device?.model||e.t("common.unknown"),G=c?.ip_address||g("ip_address")||"",J=u?.device?.mac||g("mac_address")||"",W=String(a.resolved_ma_player||"").trim(),D=String(a.ma_link_source||"").trim(),ye=a.ma_link_matched===!1,$e=!o&&(!!W||ye),we=D==="sendspin"?e.t("dev_audio.ma_source_sendspin"):D==="device_registry"?e.t("dev_audio.ma_source_device_registry"):D==="mac"?e.t("dev_audio.ma_source_mac"):D==="model"?e.t("dev_audio.ma_source_model"):D==="direct"?e.t("dev_audio.ma_source_direct"):D==="manual"?e.t("dev_audio.ma_source_manual"):e.t("dev_audio.ma_source_auto"),Q=e.entity.getPref("weather_sim_condition"),X=xe(a.telemetry,e.hass,e.localeOverlay),he=!!a.telemetry?.profiler_on,Se=!o,V=String(s.security_pin_policy||"auto"),Z=a.effective_security_pin_policy||V,ke=e.tPrefOption("security_pin_policy",Z),Ne=ae((t,O)=>e.t(t,O)).map(t=>({value:t.value,label:e.tPrefOption("security_pin_policy",t.value)||t.label})),x=e.can("security.admin"),ee=e.can("devices.write"),B=e.entity.getPref("settings_access_policy"),E=e.entity.getPrefSpec("settings_access_policy"),F=B?.options&&B.options.length>0?B.options:E?.options&&E.options.length>0?E.options:[],U=String(B?.value??s.settings_access_policy??E?.default??F[0]??""),te=!o,A=e.hasDeviceSecurityPin,j=e.hasSystemSecurityPin,Pe=e.hasConfiguredSecurityPin,M=e.fieldErrors["dev-security-pin-input"]||"",De=!Pe&&(V==="require_pin"||Z==="require_pin"||te&&U==="Require PIN"),Re=!!(r.esphome_device_id||r.latter_device_id);return n`<section id="view-system">
    ${re(e)}
    ${ue(e)}

    <div class="columns">
      <div class="column">
        ${I({id:"card-device-diagnostics",handoffActive:e.isHandoffTarget("card-device-diagnostics"),heading:n`<h2 class="card-title">${e.t("card.diagnostics")}</h2>`,contentClass:"stack",body:n`${$.length?n`<div class="settings-list">
                  ${$.map(t=>T(e,t))}
                </div>`:d}
            <div class="kv-list">
              ${o?n`<div class="kv-row">
                      <span>${e.t("dev_tools.ble_signal")}</span>
                      <strong>${R}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.ble_target")}</span>
                      <strong>
                        ${s.ble_target_address?n`<code>${s.ble_target_address}</code>`:e.t("common.unknown")}
                      </strong>
                    </div>`:n`<div class="kv-row">
                      <span>${e.t("dev_tools.model")}</span>
                      <strong>${ge}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.esphome_node")}</span>
                      <strong>
                        <code id="diag-node-name">
                          ${i?.esphome?.device?.node_name||s.device_slug||e.t("common.unknown")}
                        </code>
                      </strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.firmware_version")}</span>
                      <strong>${fe}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.firmware_core")}</span>
                      <strong id="diag-core-rev">
                        ${a.core_rev||e.t("common.unknown")}
                      </strong>
                    </div>
                    ${a.firmware_outdated?n`<div class="kv-row">
                          <span>${e.t("dev_tools.firmware_status")}</span>
                          <span id="diag-firmware-outdated-badge" class="chip chip-warning">
                            ${e.t("status.firmware_update_required")}
                          </span>
                        </div>`:d}
                    <div class="kv-row">
                      <span>${e.t("dev_tools.wifi_signal")}</span>
                      <strong>${R}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.ip_address")}</span>
                      <strong>
                        ${G?n`<code>${G}</code>`:e.t("common.unknown")}
                      </strong>
                    </div>
                    ${J?n`<div class="kv-row">
                          <span>${e.t("dev_tools.mac_address")}</span>
                          <strong><code>${J}</code></strong>
                        </div>`:d}
                    ${ve?n`<div id="diag-battery-row" class="kv-row">
                          <span>${e.t("dev_tools.battery")}</span>
                          <strong>${be}</strong>
                        </div>`:d}
                    ${$e?n`<div id="diag-ma-player-row" class="kv-row">
                          <span>${e.t("dev_tools.ma_builtin_link")}</span>
                          ${W?n`<strong>
                                <code>${W}</code> (${we})
                              </strong>`:n`<span class="chip chip-warning">
                                ${e.t("dev_tools.ma_unmatched")}
                              </span>`}
                        </div>`:d}
                    ${k.map(t=>T(e,t))}`}
            </div>
            <div class="settings-list">
              ${r.latter_device_id||r.entry_id?S({id:"row-diagnostics",label:e.t("dev_tools.diagnostics_file_label"),description:e.t("dev_tools.diagnostics_file_desc"),control:n`<button
                      type="button"
                      @click=${()=>{e.tools.downloadDeviceDiagnostics()}}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.download_diagnostics")}
                    </button>`}):d}
              ${o?S({label:e.t("dev_tools.backup_row_label"),description:e.t("dev_tools.backup_row_desc"),control:n`<button
                      type="button"
                      @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.download_backup")}
                    </button>`}):d}
            </div>
            ${Se?n`<details
                  class="sub-collapsible"
                  @toggle=${t=>{Fe(e,t.currentTarget.open,l)}}
                >
                  <summary>${e.t("card.developer_telemetry")}</summary>
                  <div class="card-content">
                    <div class="settings-list">
                      ${Q?de(e,Q):d}
                      ${le({id:"dev-telemetry-profiler",label:e.t("dev_tools.profiler_label"),description:e.t("dev_tools.profiler_desc"),disabled:l||!e.can("devices.operate")||e.entity.isDeviceActionPending("set_profiler_on")||e.entity.isDeviceActionPending("set_profiler_off"),checked:he,onChange:t=>{e.entity.runDeviceAction(t?"set_profiler_on":"set_profiler_off")}})}
                      ${S({id:"row-refresh-telemetry",label:e.t("dev_tools.refresh_telemetry_label"),description:e.t("dev_tools.refresh_telemetry_desc"),control:n`<button
                          type="button"
                          id="btn-refresh-telemetry"
                          ?disabled=${l||!e.can("devices.operate")}
                          @click=${()=>{e.entity.runDeviceAction("request_telemetry",e.t("dev_tools.refresh_telemetry_toast"))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("action.refresh")}
                        </button>`})}
                      ${N.map(t=>T(e,t))}
                    </div>
                    ${f.length||X.length?n`<div class="kv-list">
                          ${f.map(t=>T(e,t))}
                          ${X.map(t=>n`<div class="kv-row">
                              <span>${t.label}</span>
                              <strong>
                                ${t.code?n`<code>${t.value}</code>`:t.value}
                              </strong>
                            </div>`)}
                        </div>`:d}
                  </div>
                </details>`:d}`,footerActions:Re?n`<button
                type="button"
                id="btn-tools-open-in-ha"
                @click=${()=>e.openDeviceInHa(o)}
                class="btn btn-text"
              >
                ${!o&&r.esphome_device_id?e.t("action.open_esphome_device"):e.t("action.open_device_page")}
              </button>`:d})}
      </div>

      <div class="column">
        ${o?d:n`${I({id:"card-device-security",title:e.t("card.perimeter_security"),subtitle:e.t("dev_tools.perimeter_subtitle"),contentClass:"settings-list",body:n`${K({id:"cfg-security_pin_policy",label:e.tPrefLabel("security_pin_policy"),description:n`${e.t("dev_tools.pin_policy_desc_prefix")}
                      <strong>${ke}</strong>.`,disabled:!ee,value:V,rawOptions:Ne,onChange:t=>e.entity.stageDeviceSetting("security_pin_policy",t,"cfg-security_pin_policy")})}
                  ${te?K({id:"cfg-settings_access_policy",label:e.tPrefLabel("settings_access_policy",E?.label),description:e.t("dev_system.settings_access_policy_desc"),disabled:!ee,value:F.includes(U)?U:F[0]||"Open",rawOptions:F.map(t=>({value:t,label:e.tPrefOption("settings_access_policy",t)})),onChange:t=>e.entity.stageDeviceSetting("settings_access_policy",t,"cfg-settings_access_policy")}):d}
                  ${De?n`<div id="dev-pin-missing-alert" class="alert alert-warning">
                        <div class="alert-body">
                          <span>${e.t("dev_system.pin_required_warning")}</span>
                        </div>
                      </div>`:d}
                  ${S({forId:"dev-security-pin-input",label:e.t("dev_tools.security_pin_label"),description:e.t("dev_tools.security_pin_desc"),stacked:!0,control:n`<div class="input-action-row">
                      <span
                        id="dev-security-pin-status"
                        class="chip ${A?"chip-success":""}"
                      >
                        ${A?e.t("status.device_pin_configured"):j?e.t("status.using_system_pin"):e.t("status.pin_not_set")}
                      </span>
                      <input
                        type=${e.showDevicePin?"text":"password"}
                        id="dev-security-pin-input"
                        inputmode="numeric"
                        pattern="[0-9]*"
                        maxlength=${String(se.pin_max_digits)}
                        autocomplete="new-password"
                        aria-invalid=${M?"true":d}
                        aria-describedby=${M?"dev-security-pin-error":d}
                        placeholder=${A?e.t("dev_tools.pin_placeholder_replace"):e.t("dev_tools.pin_placeholder_new")}
                        .value=${oe(e.devicePinDraft)}
                        @input=${t=>{e.fieldErrors["dev-security-pin-input"]&&e.clearFieldError("dev-security-pin-input"),e.devicePinDraft=t.currentTarget.value,e.host.requestUpdate()}}
                      />
                      <button
                        type="button"
                        id="btn-toggle-dev-pin"
                        aria-pressed=${String(e.showDevicePin)}
                        aria-label=${e.showDevicePin?e.t("action.hide_pin"):e.t("action.show_pin")}
                        @click=${()=>{e.showDevicePin=!e.showDevicePin,e.host.requestUpdate()}}
                        class="btn btn-secondary btn-compact pin-toggle-btn"
                      >
                        ${e.showDevicePin?e.t("action.hide_pin"):e.t("action.show_pin")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${!x||e.pinBusy||!e.devicePinDraft.trim()}
                        @click=${()=>{e.tools.saveSecurityPin("device")}}
                        class="btn btn-primary btn-compact"
                      >
                        ${e.t("dev_tools.save_pin")}
                      </button>
                      ${A?n`<button
                            type="button"
                            ?disabled=${!x||e.pinBusy}
                            @click=${()=>e.tools.requestClearSecurityPin("device")}
                            class="btn btn-danger btn-compact"
                          >
                            ${e.t("dev_tools.clear_pin")}
                          </button>`:n`<button
                            type="button"
                            id=${j?"btn-manage-system-pin":"btn-set-system-pin"}
                            @click=${()=>e.openSystemSection("system_tools","card-perimeter-security")}
                            class="btn btn-secondary btn-compact"
                          >
                            ${j?e.t("dev_tools.manage_system_pin"):e.t("dev_tools.set_system_pin")}
                          </button>`}
                    </div>
                    ${M?n`<span id="dev-security-pin-error" class="field-error-text">
                          ${M}
                        </span>`:d}`})}`})}
              ${I({id:"card-replace-hardware",heading:n`<h2 class="card-title">${e.t("card.replace_hardware")}</h2>`,contentClass:"stack",body:n`<p class="row-description">
                    ${e.t("card.replace_hardware_body")}
                  </p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      id="btn-reconfigure-hardware"
                      @click=${()=>e.openDeviceInHa(!0)}
                      class="btn btn-secondary"
                    >
                      ${e.t("dev_tools.reconfigure_in_ha")}
                    </button>
                    <button
                      type="button"
                      id="btn-download-device-backup"
                      ?disabled=${!e.can("backup.manage")}
                      @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
                      class="btn btn-text"
                    >
                      ${e.t("action.download_backup")}
                    </button>
                  </div>`})}`}

        ${I({heading:n`<h2 class="card-title">${e.t("card.danger_zone")}</h2>`,danger:!0,contentClass:"settings-list",body:n`${S({label:e.t("dev_tools.reset_defaults_label"),description:o?e.t("confirm.reset_ble_tag.body"):e.t("dev_tools.reset_defaults_desc"),control:n`<button
                type="button"
                ?disabled=${!x}
                @click=${()=>e.tools.openResetDeviceModal()}
                class="btn btn-danger"
              >
                ${e.t("dev_tools.reset_defaults_label")}
              </button>`})}
            ${S({label:e.t("dev_tools.remove_device_label"),description:o?e.t("dev_tools.remove_ble_tag_desc"):e.t("dev_tools.remove_device_desc"),control:n`<button
                type="button"
                ?disabled=${!x}
                @click=${()=>e.tools.requestRemoveDevice(e.activeSubentryId,i?.title||s.device_slug||e.t("devices.col_device"))}
                class="btn btn-danger"
              >
                ${e.t("dev_tools.remove_device_label")}
              </button>`})}`})}
      </div>
    </div>
  </section>`}export{Be as DEV_TELEMETRY_REFRESH_DEBOUNCE_MS,Fe as handleDeveloperTelemetryDrawerToggle,xe as parseDeviceRuntimeTelemetryRows,Le as renderDeviceSystemView};
